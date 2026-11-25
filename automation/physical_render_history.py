"""Opt-in engine presentation history; no hit decisions, camera reader or game code.

Screen pixels are copied while the engine still owns the presented surface.
Only bounded references are bound at audio dispatch. Hashing, deduplication and
artifact I/O use a background worker and the existing PhysicalTraceRecorder.
CPU presentation times do not certify projector photons or camera exposure.
"""
from __future__ import annotations

from collections import deque
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import threading
import time

import numpy as np

from automation.physical_gt_capture import atomic, checked

SCHEMA='physical_render_history_v1'
FRAME_SCHEMA='physical_render_content_v1'
MAX_PIXELS=1920*1080
MAX_BYTES=64*1024*1024
MAX_FRAMES=120          # buckets (BUCKET_S each) -> ~6 s of presentation history
BUCKET_S=0.05
MAX_EVENTS=20
POST_CONTEXT_S=.35


def copy_render_pixels(screen):
    """One immutable BGR copy; native Pygame/CV conversion avoids strided Python work."""
    import pygame
    import cv2
    w,h=screen.get_size()
    rgba=np.frombuffer(pygame.image.tobytes(screen,'RGBA'),dtype=np.uint8).reshape(h,w,4)
    pixels=cv2.cvtColor(rgba,cv2.COLOR_RGBA2BGR)
    pixels.setflags(write=False)
    return pixels


def renderer_status(scene):
    """Do not mistake an external game's launcher window for projected content."""
    chain=[];seen=set();instances=[]
    while scene is not None and id(scene) not in seen:
        seen.add(id(scene));instances.append(id(scene));chain.append(type(scene).__module__+'.'+type(scene).__name__)
        if getattr(scene,'shot_input_mode',None)=='SHOT_ONLY' or getattr(scene,'process',None) is not None:
            return dict(status='UNAVAILABLE',reason='SHOT_ONLY_OR_EXTERNAL_RENDERER',owners=chain,instances=instances)
        scene=getattr(scene,'inner',None) or getattr(scene,'game',None)
    return dict(status='AVAILABLE',reason='ENGINE_SURFACE_ONLY_NOT_PHOTON_CERTIFIED',owners=chain,instances=instances)


def prepare(capture):
    capture=checked(capture);root=capture/'render_history';root.mkdir(exist_ok=False)
    config=dict(schema=SCHEMA,capture_path=str(capture),max_pixels=MAX_PIXELS,
        max_bytes=MAX_BYTES,max_frames=MAX_FRAMES,max_events=MAX_EVENTS,post_context_s=POST_CONTEXT_S,
        capture_play_sha256=hashlib.sha256((capture/'play.json').read_bytes()).hexdigest(),
        live_authority=False,projectile_truth=False,
        timing='CPU_FLIP_CALL_RETURN_NOT_PHOTON_EXPOSURE; audio is receipt-anchored estimate')
    config['source_sha256']={p:hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in
        (__file__,'src/engine/physical_trace.py','src/engine/shot_async_v2224.py','automation/physical_collection.py')}
    atomic(root/'config.json',config)
    atomic(root/'manifest.json',dict(**config,status='PREPARED',shots=[]))
    return root


def frame_binding(meta,audio):
    mono=audio.get('trigger_receipt_estimate_monotonic')
    good=type(mono) in (float,int) and math.isfinite(mono)
    delta=(meta['flip_end_monotonic']-mono)*1000 if good else None
    return dict(**meta,delta_ms_to_audio_estimate=delta,
        relative_to_audio_estimate=('BEFORE' if delta<=0 else 'AFTER') if good else 'UNAVAILABLE',
        exposure_at_impact_certified=False)


class RenderHistoryCapture:
    """Small bounded research recorder around existing render/freeze ownership."""
    def __init__(self,root,*,writer=None):
        self.root=checked(root);self.config=json.loads((self.root/'config.json').read_text())
        c=self.config
        if c.get('schema')!=SCHEMA or c.get('live_authority') is not False:raise ValueError('render config required')
        capture=checked(c['capture_path'])
        if self.root!=capture/'render_history' or hashlib.sha256((capture/'play.json').read_bytes()).hexdigest()!=c['capture_play_sha256']:
            raise ValueError('render capture binding mismatch')
        if json.loads((self.root/'manifest.json').read_text()).get('status')!='PREPARED':raise ValueError('fresh render capture required')
        from src.engine.physical_trace import PhysicalTraceRecorder
        self.writer=writer or PhysicalTraceRecorder(self.root,enabled=True,writer_workers=1,
            queue_maxsize=4,max_queued_bytes=MAX_PIXELS*3*2)
        self.pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix='render-history')
        self.ring=deque();self.bytes=0;self.seq=0;self.pending=[];self.futures=[];self.seen=set()
        self.manifest=dict(**c,status='RUNNING',shots=[]);self.closed=False;self.failed=False
        self.contents={};self.owner=threading.get_ident();self.scene_key=None;self.warnings=set()
        self.future_rows={}
        atomic(self.root/'manifest.json',self.manifest)

    def _main(self):
        if threading.get_ident()!=self.owner:raise RuntimeError('Pygame/history requires main thread')

    def _warn(self,reason):
        if reason not in self.warnings:
            print('[RENDER-CAPTURE WARNING] '+reason,flush=True);self.warnings.add(reason)

    def call(self,method,*args):
        """Optional diagnostic failures cannot alter detector/game dispatch."""
        try:getattr(self,method)(*args)
        except Exception as exc:
            self.failed=True;self._warn('DIAGNOSTIC_DISABLED '+repr(exc))

    def presented(self,screen,scene,flip_start,flip_end,wall):
        self._main()
        if self.closed or self.failed:return
        info=renderer_status(scene);self.seq+=1
        key=(id(scene),tuple(info['instances']))
        if key!=self.scene_key:
            # Never bridge unrelated presentation owners or lose the boundary silently.
            self.ring.clear();self.bytes=0;self.scene_key=key
            for job in self.pending:job['row']['missing'].append('PRESENTATION_OWNER_CHANGED')
        if info['status']!='AVAILABLE':
            for job in self.pending:job['row']['missing'].append(info['reason'])
            self.ring.clear();self.bytes=0;self._warn(info['reason']);return
        w,h=screen.get_size()
        if w*h>MAX_PIXELS:
            for job in self.pending:job['row']['missing'].append('RENDER_SIZE_EXCEEDS_BOUNDED_CAPTURE')
            self.ring.clear();self.bytes=0;self._warn('RENDER_SIZE_EXCEEDS_BOUNDED_CAPTURE');return
        started=time.perf_counter()
        # Owned copy BEFORE a later render mutates the screen; hashes/writes deferred.
        pixels=copy_render_pixels(screen)
        meta=dict(render_id=self.seq,flip_start_monotonic=flip_start,flip_end_monotonic=flip_end,
            flip_return_wall_ts=wall,copy_ms=(time.perf_counter()-started)*1000,
            render_size=[w,h],renderer=info,scene_generation=id(scene),
            coordinate_space='PYGAME_CLIENT_PIXELS',photon_timing_verified=False)
        entry=(meta,pixels);self.ring.append(entry);self.bytes+=pixels.nbytes
        while len(self.ring)>MAX_FRAMES or self.bytes>MAX_BYTES:
            self.bytes-=self.ring.popleft()[1].nbytes
        for job in self.pending:
            if flip_end<=job['end_monotonic'] and job['scene_key']==key:
                if sum(p.nbytes for _,p in job['frames'])+pixels.nbytes<=MAX_BYTES and len(job['frames'])<MAX_FRAMES:
                    job['frames'].append(entry)
                else:job['row']['missing'].append('EVENT_IMAGE_MEMORY_BOUND')
        self.poll(flip_end)

    def observe(self,scanner,registry,mapper,scene):
        self._main()
        if self.closed or self.failed:return
        self.poll(time.monotonic())
        for event in list(scanner.audio_events):
            sid=getattr(event,'shot_id',None)
            if type(sid) is not int or sid<=0 or sid in self.seen:continue
            if len(self.seen)>=MAX_EVENTS:
                self._warn('EVENT_LIMIT_REACHED');break
            self.seen.add(sid)
            now=time.monotonic();status=renderer_status(scene)
            audio=deepcopy((getattr(event,'audio_trigger',{}) or {}).get('diagnostics',{}).get('acquisition') or {})
            context=deepcopy(registry.game_context(sid))
            h=getattr(mapper,'homography',None)
            calibration=dict(camera_to_screen=h.tolist() if isinstance(h,np.ndarray) else None,
                calibration=deepcopy(getattr(mapper,'calibration_data',{})),
                active_method=(context or {}).get('transform_method'),
                matrix_semantics='SAVED_HOMOGRAPHY_NOT_ASSUMED_ACTIVE_FOR_SCANPORT',
                binding='AT_AUDIO_DISPATCH_SAME_MAIN_THREAD_NOT_EXPOSURE',physical_transfer_available=False)
            row=dict(schema=SCHEMA,shot_id=sid,peak_ts=event.peak_ts,audio_acquisition=audio,
                bound_monotonic=now,renderer=status,shot_game_context=context,calibration=calibration,
                post_context_end_monotonic=now+POST_CONTEXT_S,
                window_semantics='BOUNDED_CPU_HISTORY_PLUS_POST_DISPATCH_CONTEXT_NOT_LIVE_EVIDENCE',
                camera_trace_ref=f'object_crops/shots/shot_{sid:08d}/trace.json',
                live_authority=False,projectile_truth=False,selected_render_at_physical_impact=None,
                physical_projection_identity_certified=False,missing=[],frames=[],status='PENDING')
            if status['status']!='AVAILABLE':row['missing'].append(status['reason'])
            if context is None:row['missing'].append('FROZEN_SHOT_GEOMETRY_UNAVAILABLE')
            frames=list(self.ring) if status['status']=='AVAILABLE' and self.scene_key and self.scene_key[0]==id(scene) else []
            if not frames:row['missing'].append('PRESENTED_HISTORY_UNAVAILABLE')
            if len(self.pending)+len(self.futures)>=2:
                row.update(status='UNAVAILABLE');row['missing'].append('BACKGROUND_BACKLOG_BOUND')
                # Metadata-only jobs remain bounded by MAX_EVENTS. Preserve the
                # rejected event off-thread too, even if finalization is interrupted.
                self._submit(dict(row=row,frames=[]))
                self._warn('BACKGROUND_BACKLOG_BOUND');continue
            self.pending.append(dict(row=row,frames=frames,scene_key=self.scene_key,end_monotonic=now+POST_CONTEXT_S))

    def poll(self,now):
        self._main()
        for f in list(self.futures):
            if not f.done():continue
            self.futures.remove(f);pending_row=self.future_rows.pop(f)
            try:row=f.result()
            except Exception as exc:
                self.failed=True;self._warn('ARTIFACT_WRITE_FAILED '+repr(exc))
                row=pending_row;row.update(status='UNAVAILABLE',error=repr(exc));row['missing'].append('ARTIFACT_WRITE_FAILED')
            if row.get('error'):
                self.failed=True;self._warn('ARTIFACT_WRITE_FAILED '+row['error'])
            self.manifest['shots'].append(row)
        for job in list(self.pending):
            if now>=job['end_monotonic']:
                self.pending.remove(job);self._submit(job)

    def _submit(self,job):
        f=self.pool.submit(self._persist_guarded,job);self.futures.append(f);self.future_rows[f]=job['row']

    def _persist_guarded(self,job):
        try:return self._persist(job)
        except Exception as exc:
            row=job['row'];row.update(status='UNAVAILABLE',error=repr(exc))
            row['missing']=sorted(set(row['missing']+['ARTIFACT_WRITE_FAILED']))
            # If even this fails, poll/close still preserve the shot in the manifest.
            atomic(self.root/f'shot_{row["shot_id"]:08d}.json',row)
            return row

    def _persist(self,job):
        row=job['row'];frames=job['frames'];start=time.perf_counter()
        for meta,pixels in frames:
            sha=hashlib.sha256(pixels.tobytes()).hexdigest()
            if sha not in self.contents:
                path=self.root/'frames'/f'{sha}.npy'
                md=dict(schema=FRAME_SCHEMA,shot_id=None,role='ENGINE_RENDER_CONTENT',
                    live_authority=False,projectile_truth=False,coordinate_space='PYGAME_CLIENT_PIXELS')
                if not self.writer.enqueue_render_frame(path,pixels,md) or not self.writer.flush(timeout=30):
                    raise OSError('bounded render image writer failed')
                info=json.loads(path.with_suffix('.json').read_text())
                if info['pixel_sha256']!=sha:raise ValueError('render pixels changed after binding')
                self.contents[sha]=dict(path=str(path.relative_to(self.root)),image_sha256=info['image_sha256'],
                    metadata_sha256=hashlib.sha256(path.with_suffix('.json').read_bytes()).hexdigest(),
                    pixel_sha256=sha,writer_ms=info['writer_ms'])
            row['frames'].append(dict(frame_binding(meta,row['audio_acquisition']),
                **self.contents[sha]))
        row['presentations_before_audio_estimate']=sum(f['relative_to_audio_estimate']=='BEFORE' for f in row['frames'])
        row['presentations_after_audio_estimate']=sum(f['relative_to_audio_estimate']=='AFTER' for f in row['frames'])
        row['audio_alignment_available']=bool(row['frames']) and all(f['relative_to_audio_estimate']!='UNAVAILABLE' for f in row['frames'])
        row['post_window_elapsed']=not row.pop('interrupted',False)
        row['post_presentations_retained']=sum(f['flip_end_monotonic']>row['bound_monotonic'] for f in row['frames'])
        if not row['post_window_elapsed']:row['missing'].append('INTERRUPTED_POST_PRESENTATION_WINDOW')
        row['missing']=sorted(set(row['missing']))
        row['status']='AVAILABLE_CPU_HISTORY' if frames and not row['missing'] else 'INCOMPLETE' if frames else 'UNAVAILABLE'
        row['background_ms']=(time.perf_counter()-start)*1000
        atomic(self.root/f'shot_{row["shot_id"]:08d}.json',row)
        return row

    def close(self):
        self._main()
        if self.closed:return
        for job in self.pending:
            job['row']['interrupted']=True
            self._submit(job)
        self.pending.clear();self.pool.shutdown(wait=True);self.poll(float('inf'))
        metrics=self.writer.shutdown(timeout=30)
        self.closed=True
        self.manifest.update(status='INCOMPLETE' if self.failed or any(r['status']!='AVAILABLE_CPU_HISTORY' for r in self.manifest['shots']) else
            'CLOSED' if self.manifest['shots'] else 'NO_CAPTURED_EVENTS',
            writer=metrics,unique_images=len(self.contents),warnings=sorted(self.warnings))
        atomic(self.root/'manifest.json',self.manifest)
        self.ring.clear();self.bytes=0


def from_environment():
    root=os.environ.get('SKJUTBANA_RENDER_HISTORY_ROOT')
    return RenderHistoryCapture(root) if root else None


def audit(capture):
    """Read-only audit: saved pixels/sidecars only, never today's display/calibration."""
    capture=checked(capture);root=checked(capture/'render_history')
    if root!=capture/'render_history' or (root/'manifest.json').is_symlink():
        raise ValueError('render root/manifest symlink refused')
    manifest=json.loads((root/'manifest.json').read_text())
    if manifest.get('schema')!=SCHEMA or Path(manifest['capture_path'])!=capture:
        raise ValueError('render manifest binding mismatch')
    if hashlib.sha256((capture/'play.json').read_bytes()).hexdigest()!=manifest['capture_play_sha256']:
        raise ValueError('capture play identity changed')
    rows=[];validated={};by_id={r['shot_id']:r for r in manifest.get('shots',[])}
    # IDs are bounded by the recorder; direct filenames also recover completed
    # sidecars after interruption before final manifest publication.
    import re
    for path in sorted(root.iterdir()):
        if not re.fullmatch(r'shot_\d{8}\.json',path.name):continue
        sid=int(path.stem[5:])
        if path.is_symlink():raise ValueError('shot symlink refused')
        row=json.loads(path.read_text())
        if row['shot_id']!=sid or row['schema']!=SCHEMA:raise ValueError('shot identity mismatch')
        by_id[sid]=row
    for sid,row in sorted(by_id.items()):
        if row.get('live_authority') is not False or row.get('projectile_truth') is not False:
            raise ValueError('research-only boundary missing')
        for f in row['frames']:
            raw=root/f['path'];image=checked(raw)
            if not image.is_relative_to(root) or raw.is_symlink():raise ValueError('image escapes render root')
            signature=(f['image_sha256'],f['pixel_sha256'],f['metadata_sha256'],tuple(f['render_size']))
            if image in validated:
                if validated[image]!=signature:raise ValueError('inconsistent reused content identity')
                continue
            sidecar=image.with_suffix('.json')
            if sidecar.is_symlink():raise ValueError('metadata symlink refused')
            a=np.load(image,allow_pickle=False)
            md=json.loads(sidecar.read_text())
            if (hashlib.sha256(image.read_bytes()).hexdigest()!=f['image_sha256'] or
                hashlib.sha256(a.tobytes()).hexdigest()!=f['pixel_sha256'] or
                hashlib.sha256(sidecar.read_bytes()).hexdigest()!=f['metadata_sha256'] or
                md.get('schema')!=FRAME_SCHEMA or md.get('coordinate_space')!='PYGAME_CLIENT_PIXELS' or
                md.get('role')!='ENGINE_RENDER_CONTENT' or md.get('live_authority') is not False or
                md.get('projectile_truth') is not False or md.get('shot_id') is not None or
                a.dtype!=np.uint8 or a.ndim!=3 or a.shape[2]!=3 or
                list(a.shape)!=md.get('shape') or list(a.shape[:2][::-1])!=f['render_size']):
                raise ValueError('render source hash/schema mismatch')
            validated[image]=signature
        rows.append(dict(shot_id=sid,status=row['status'],presentations=len(row['frames']),
            unique_images=len({f['pixel_sha256'] for f in row['frames']}),
            presentations_before_audio_estimate=row.get('presentations_before_audio_estimate'),
            audio_alignment_available=row.get('audio_alignment_available',False),
            missing=row['missing'],physical_projection_identity_certified=False))
    return dict(schema=SCHEMA,capture=str(capture),manifest_status=manifest['status'],shots=rows,
        live_authority=False,projectile_truth=False)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--capture',required=True,type=Path)
    a=p.parse_args();print(json.dumps(audit(a.capture),indent=2))


if __name__=='__main__':main()


# The live nuisance adapter reuses this module's copy/renderer ownership and the
# existing flip hook. Persistent image logging remains RenderHistoryCapture's job.
_MASK_HISTORY = None


class RenderChangeHistory:
    """Bounded CPU dirty-pixel history, never an exposure/impact oracle."""
    def __init__(self, config):
        self.config = config
        self.live = config.get('mapping') == 'live_calibration'
        self.mapping_hash = None
        self.calibration = None
        self.maps = {}
        if self.live:
            self._refresh_calibration()
        else:
            raw = Path(config['polynomial_path']).read_bytes()
            if hashlib.sha256(raw).hexdigest() != config['polynomial_sha256']:
                raise ValueError('render polynomial hash mismatch')
            self.poly = np.load(config['polynomial_path'], allow_pickle=False)
            if self.poly.shape != (10, 2) or not np.isfinite(self.poly).all():
                raise ValueError('expected lab cubic 10x2 coefficients')
            if config.get('placement_verified') is not True:
                raise ValueError('explicit measured projector/client placement required')
        self.ring = deque()
        self.previous = None
        self.owner_key = None
        self.bytes = 0
        self.failed = None

    def _refresh_calibration(self):
        from src.engine.input.hit_input import hit_input
        from src.engine import lens_model
        cal = hit_input.calibration_data or {}
        digest = hashlib.sha256(json.dumps(cal, sort_keys=True, allow_nan=False).encode()).hexdigest()
        if digest == self.mapping_hash:
            return
        frozen = deepcopy(cal)
        window = frozen['setup_at_calibration']['window']
        placement = dict(size=window['client_surface_size'], position=window['sdl_desktop_position'],
                         window_size=window['sdl_window_size'], display_index=window['display_index'])
        shape = list(reversed(frozen['camera_frame_size']))
        model = lens_model.parse(frozen)
        h = np.asarray(frozen['homography'], dtype=np.float64)
        if h.shape != (3, 3) or not np.isfinite(h).all() or abs(np.linalg.det(h)) < 1e-15:
            raise ValueError('invalid live calibration homography')
        self.calibration, self.model, self.homography = frozen, model, h
        self.placement, self.camera_shape = placement, shape
        self.mapping_hash = digest
        self.maps.clear()
        # A new mapping requires a new complete presentation interval.
        if hasattr(self, 'ring'):
            self.ring.clear(); self.previous = None; self.bytes = 0

    def _live_maps(self, bounds, camera_shape):
        import cv2
        from src.engine import lens_model
        key = (tuple(bounds), tuple(camera_shape))
        if key not in self.maps:
            x0,y0,x1,y1 = bounds
            height = min(camera_shape[0],y1+40) - max(0,y0-40)
            width = min(camera_shape[1],x1+40) - max(0,x0-40)
            if height <= 0 or width <= 0 or height*width*8 > 16*1024*1024:
                raise ValueError('live mapping tile size bound exceeded')
            yy,xx = np.mgrid[max(0,y0-40):min(camera_shape[0],y1+40),
                             max(0,x0-40):min(camera_shape[1],x1+40)]
            points = np.column_stack((xx.ravel(), yy.ravel())).astype(np.float64)
            # Integer coordinates are camera pixel centres, as in HitInput.
            mapped = (lens_model.map_camera_points(self.model, points) if self.model is not None else
                      cv2.perspectiveTransform(points.reshape(-1,1,2), self.homography).reshape(-1,2))
            if not np.isfinite(mapped).all():
                raise ValueError('nonfinite live calibration mapping')
            maps = tuple(mapped[:,i].reshape(xx.shape).astype(np.float32) for i in (0,1))
            for m in maps: m.setflags(write=False)
            # Bound cache independently of presentation history (one tile up to 16 MiB).
            if sum(m.nbytes for m in maps) > 16*1024*1024:
                raise ValueError('live mapping tile size bound exceeded')
            if len(self.maps) >= 4: self.maps.pop(next(iter(self.maps)))
            self.maps[key] = maps
        return self.maps[key]

    def call(self, method, *args):
        try:
            getattr(self, method)(*args)
        except Exception as exc:
            self.failed = repr(exc)
            self.ring.clear()
            self.previous = None
            self.bytes = 0          # accounting must restart with the ring (recovery would otherwise starve it)

    def presented(self, screen, scene, flip_start, flip_end, wall):
        from pygame._sdl2.video import Window
        from src.engine.display_window import display_window
        window = display_window()
        placement = dict(size=list(screen.get_size()), position=list(window.position),
                         window_size=list(window.size), display_index=int(window.display_index))
        if self.live:
            self._refresh_calibration()
        if placement != (self.placement if self.live else self.config['sdl_window']):
            raise ValueError(f'live SDL placement/size differs from verified mapping: live={placement} '
                             f'expected={self.placement if self.live else self.config["sdl_window"]}')
        info = renderer_status(scene)
        if info['status'] != 'AVAILABLE':
            raise ValueError(info['reason'])
        pixels = copy_render_pixels(screen)
        self.append(pixels, (id(scene), tuple(info['instances'])),
                    wall - (flip_end-flip_start), wall)
        # Recover after a transient failure (e.g. frames presented before the startup calibration moved the window
        # to its calibrated place): the ring restarted empty at the failure, so any query window that overlaps the
        # failure still fails closed as incomplete_presented_window.
        self.failed = None

    def append(self, pixels, owner, start, end):
        if pixels.shape[0]*pixels.shape[1] > MAX_PIXELS:
            raise ValueError('render size bound exceeded')
        if self.owner_key != owner or (self.previous is not None and self.previous.shape != pixels.shape):
            self.ring.clear(); self.bytes = 0; self.previous = None
        self.owner_key = owner
        dirty = np.ones(pixels.shape[:2], bool) if self.previous is None else np.any(pixels != self.previous, axis=2)
        self.previous = pixels
        _clear_test_holes(dirty)
        # Coalesce presentations into >= BUCKET_S buckets (union of changes, earliest start, latest end): an uncapped
        # render loop during a pending shot otherwise evicted the window (incomplete_presented_window).
        if self.ring and float(start) - self.ring[-1][0] < BUCKET_S:
            s0, _e0, d0 = self.ring.pop()
            self.bytes -= d0.nbytes
            dirty = d0 | dirty
            start = s0
        dirty.setflags(write=False)
        self.ring.append((float(start), float(end), dirty))
        self.bytes += dirty.nbytes
        while len(self.ring) > MAX_FRAMES or self.bytes + pixels.nbytes > MAX_BYTES:
            self.bytes -= self.ring.popleft()[2].nbytes

    def mask(self, pre, post, bounds, camera_shape, mapping_hash=None):
        import cv2
        c = self.config
        diagnostics = dict(enabled=True, status='UNAVAILABLE', timing='CPU_NOT_EXPOSURE',
            mapping='live_calibration' if self.live else 'polynomial',
            mapping_hash=self.mapping_hash if self.live else c['polynomial_sha256'],
            polynomial_sha256=c.get('polynomial_sha256'), projector_client_origin=c.get('projector_client_origin'),
            timing_guard_s=c['timing_guard_s'], camera_dilation_px=40)
        if self.failed:
            return None, dict(diagnostics, reason=self.failed)
        if self.live:
            try:
                self._refresh_calibration()
            except Exception as exc:
                return None, dict(diagnostics, reason=repr(exc))
            diagnostics['mapping_hash'] = self.mapping_hash
            if mapping_hash is not None and mapping_hash != self.mapping_hash:
                return None, dict(diagnostics, reason='query_mapping_changed')
        if list(camera_shape) != (self.camera_shape if self.live else c['camera_shape']):
            return None, dict(diagnostics, reason='camera_geometry_mismatch')
        # Include the presentation active at PRE and every intermediate transition,
        # even if content changes then returns to its original value.
        lo = pre - c['timing_guard_s']
        if not self.ring or self.ring[0][1] > lo or self.ring[-1][1] < post:
            return None, dict(diagnostics, reason='incomplete_presented_window')
        rows = [r for r in self.ring if r[1] >= lo and r[0] <= post]
        dirty = np.zeros(self.previous.shape[:2], np.uint8)
        for _, _, change in rows:
            dirty |= change
        x0,y0,x1,y1 = bounds
        if self.live:
            try:
                mx, my = self._live_maps(bounds, camera_shape)
            except Exception as exc:
                return None, dict(diagnostics, reason=repr(exc))
        else:
            height = min(camera_shape[0],y1+40) - max(0,y0-40)
            width = min(camera_shape[1],x1+40) - max(0,x0-40)
            if height <= 0 or width <= 0 or height*width*8 > 16*1024*1024:
                raise ValueError('live mapping tile size bound exceeded')
            yy,xx = np.mgrid[max(0,y0-40):min(camera_shape[0],y1+40),
                             max(0,x0-40):min(camera_shape[1],x1+40)].astype(np.float32)
            # Lab's camera pixel normalization and polynomial basis, explicitly fixed.
            x = (xx-2200)/700; y = (yy-1350)/400
            terms = [x**i*y**j for i in range(4) for j in range(4-i)]
            mx = sum(f*self.poly[k,0] for k,f in enumerate(terms)) - c['projector_client_origin'][0]
            my = sum(f*self.poly[k,1] for k,f in enumerate(terms)) - c['projector_client_origin'][1]
        changed = cv2.remap(dirty, mx.astype(np.float32), my.astype(np.float32),
                            cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=1)
        # Filters inspect neighbourhoods. Exclude their support before top-K,
        # so a strong animated edge cannot crowd out stable candidates.
        changed = cv2.dilate(changed, np.ones((81,81), np.uint8))
        oy,ox = y0-max(0,y0-40), x0-max(0,x0-40)
        valid = changed[oy:oy+y1-y0, ox:ox+x1-x0] == 0
        return valid, dict(diagnostics, status='AVAILABLE', presentations=len(rows),
                           excluded_pixels=int(np.count_nonzero(~valid)), pixels=int(valid.size))

    def close(self):
        global _MASK_HISTORY
        self.ring.clear(); self.previous = None; self.bytes = 0
        self.maps.clear()
        if _MASK_HISTORY is self:
            _MASK_HISTORY = None


def _clear_test_holes(dirty) -> None:
    """Projected automation test holes (src/engine/test_shots.py) emulate PHYSICAL holes: a real hole is never render
    content, so their discs never count as presented change.  No-op unless test shots were drawn."""
    try:
        from src.engine.test_shots import test_shots, RADIUS
    except Exception:
        return
    holes = getattr(test_shots, "holes", None)
    if not holes:
        return
    h, w = dirty.shape
    r = int(RADIUS) + 2
    for x, y in holes:
        cx, cy = int(round(x)), int(round(y))
        x0, x1, y0, y1 = max(0, cx - r), min(w, cx + r + 1), max(0, cy - r), min(h, cy + r + 1)
        if x0 < x1 and y0 < y1:
            dirty[y0:y1, x0:x1] = False


def start_mask_history():
    global _MASK_HISTORY
    source = os.environ['SKJUTBANA_RENDER_MASK_CONFIG']
    config = (dict(mapping='live_calibration', timing_guard_s=.15) if source == 'live'
              else json.loads(Path(source).read_text()))
    if config.get('mapping') == 'live_calibration':
        config.setdefault('timing_guard_s', .15)
    guard = config['timing_guard_s']
    if not isinstance(guard, (float,int)) or not math.isfinite(guard) or not .0 <= guard <= 1.:
        raise ValueError('timing guard must be finite, 0..1 seconds')
    _MASK_HISTORY = RenderChangeHistory(config)
    return _MASK_HISTORY


def dense_render_mask(pre, post, bounds, camera_shape, mapping_hash=None):
    if _MASK_HISTORY is None:
        return None, dict(enabled=True, status='UNAVAILABLE', reason='no_presented_history')
    return _MASK_HISTORY.mask(pre, post, bounds, camera_shape, mapping_hash)


def render_mask_mapping_hash():
    if _MASK_HISTORY is None or not _MASK_HISTORY.live:
        return None
    try:
        _MASK_HISTORY._refresh_calibration()
        return _MASK_HISTORY.mapping_hash
    except Exception:
        return 'unavailable_live_calibration'
