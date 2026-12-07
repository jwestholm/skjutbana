"""Ljusjakten: bright pre-rendered ceramics, frozen OBJECT targets and post-decision break effects."""
from __future__ import annotations
from dataclasses import replace
from copy import deepcopy
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import random
from src.engine.seeds import seeded_rng
import time
import uuid
from types import SimpleNamespace as S_hit
import pygame
from src.engine.events import event_bus
from src.engine.game_objects import ObjectManager, ObjectGeometry, HitShapeSpec, make_breakable_object
from src.engine.game_objects.events import EffectAction, ReactionRule
from src.engine.audio.audio_peak_detector import audio_peak_detector
from src.engine.input.hit_regions import object_hit_regions, hit_context_snapshot_for_shot, object_hit_registry_v2223
from src.engine.input.hit_input import hit_input
from src.engine.settings import load_range_projection_settings
from content.games.light_room_art import LightRoomArt
from content.games.home_room_art import room_art
from content.games.light_room_audio import build_sounds
from content.games.pang_damage import DamageLedger, fmt_sek, invoice_rows
from content.games.pang_sounds import PangSounds, material_key

BACKGROUND = (255, 255, 192)
PALETTE = ((160, 240, 205), (150, 240, 245), (220, 245, 150))
INK = (32, 66, 65)
BREAK_FPS = 20
RESULT_DWELL_S = .95
OBJECTS_PER_ROOM = 10
PRE_SETTLE_S = 1.7  # >=1.5 s plus 0.2 s projector/camera-receipt guard


def _log_event(tag,data,summary=None):
    """Keep audit-compatible events in a bounded file, not the terminal."""
    line='[LAMP-'+tag+'] '+json.dumps(data)
    state=Path(os.environ.get('XDG_STATE_HOME',str(Path.home()/'.local/state')))
    path=Path(os.environ.get('SKJUTBANA_PANG_LOG',str(state/'skjutbana/pang.log'))).expanduser().absolute()
    logger=logging.getLogger('skjutbana.pang.events');logger.setLevel(logging.INFO);logger.propagate=False
    try:
        own=[h for h in logger.handlers if getattr(h,'_pang_event_handler',False)]
        if not any(h.baseFilename==str(path) for h in own):
            for handler in own:logger.removeHandler(handler);handler.close()
            path.parent.mkdir(parents=True,exist_ok=True)
            handler=RotatingFileHandler(path,maxBytes=2*1024*1024,backupCount=3,encoding='utf-8')
            handler._pang_event_handler=True;logger.addHandler(handler)
        logger.info(line)
    except OSError:
        if not getattr(_log_event,'_warned',False):
            print('[PANG] Kunde inte skriva detaljloggen.',flush=True);_log_event._warned=True
    if os.environ.get('SKJUTBANA_PANG_DEBUG')=='1':print(line,flush=True)
    elif summary:print('[PANG] '+summary,flush=True)


class LightTargetsGame:
    owns_hit_presentation = True
    # The sweep starts as soon as the object path has given up (illum_wants_measure waits while it decides);
    # 0.5 s is only the floor. Was a fixed 1.3 s after the shot (Jimmy 2026-12-03: "långsam").
    illum_settle_s = 0.5
    illum_ignore_scanner_events = True   # PANG never uses the legacy scanner's verdict (object path + scan only)
    illum_diagnostics = False            # no onset/quiet-change witnesses (dart diagnostics, ~2.5 s of analysis)
    # Faster sweep (Jimmy 2026-12-02: the grey band is slow): 0.9 s with a wider band keeps ~the same lit time
    # per pixel as the engine default (1.5 s, band 0.40).
    illum_scan_s = float(os.environ.get('SKJUTBANA_PANG_SCAN_S', '.65'))
    # the band's drawn position is logged per frame now, so a smaller guard at its soft edge keeps 4+ lit frames
    illum_select_margin = float(os.environ.get('SKJUTBANA_PANG_SCAN_MARGIN', '.045'))
    # a light band instead of dark grey 150 on the pale rooms: a gentle light sweep, more light on the holes
    illum_level = int(os.environ.get('SKJUTBANA_PANG_SCAN_LEVEL', '200'))
    illum_scan_band = float(os.environ.get('SKJUTBANA_PANG_SCAN_BAND', '.85'))
    # The band lights the whole viewport, so its outer edge does not sway: 6 camera px instead of 15 keeps the scan
    # seeing holes near the edges (live 2026-12-02: 15 px missed y 566/574, y 8, x 5; 6 px found them, 0/3 controls false).
    illum_edge_margin_px = 6
    SCAN_FAINT_MIN = .06   # the engine's own scan threshold
    SCAN_EXTRA_S = 6.0     # extra wait while the engine scan still works on the shot (bounded)
    SCAN_MIN_DARKENING = .15
    SCAN_MAX_MASS = 30.
    # One physical shot gives 2-4 audio peaks (echo/second report, 0.06-0.4 s apart in the first real round
    # 2026-12-02). A later peak truncates the first query (0-1 POST frames -> UNKNOWN) while its own query sees
    # the hole: a sure object hit from a peak within FOLLOW_S of the active one decides this shot.
    FOLLOW_S = .6
    # ... and the engine keeps measuring the first peak through echoes within PAIR_S (one shot per turn here).
    PAIR_S = float(os.environ.get('SKJUTBANA_PANG_PAIR_S', '.45'))
    # The reaction may show once the object path has decided, but never before peak + REACTION_HOLD_S.
    REACTION_HOLD_S = float(os.environ.get('SKJUTBANA_PANG_REACTION_HOLD_S', '.4'))
    # Whole-frame brightness (engine display gamma). The engine default 0.5 lifts dark tones for every game, but
    # PANG already floors its props to the camera-safe level in the shader, so 0.5 washed the rooms out (Jimmy,
    # first real round 2026-12-02: "väldigt ljust ... syns knappt vad det är"). L cycles the level in play.
    LIGHT_LEVELS = ((1.0, 'normal'), (.75, 'ljusare'), (.5, 'ljusast'))
    # Prop colour: the shader lifts every prop (paintings too) toward a camera-safe level so the object path sees
    # holes; lower = truer colours, fewer instant object-path decisions (more scans). K cycles in play.
    COLOR_LEVELS = ((74., 'ljus'), (60., 'mellan'), (48., 'stark'))

    @property
    def display_gamma(self):
        return self.LIGHT_LEVELS[self._light % len(self.LIGHT_LEVELS)][0]

    def _object_query_unsure(self):
        try:
            snap=hit_context_snapshot_for_shot(int(self.active_shot or 0))
            q=getattr(snap,'object_query',None)
            if q is None or not getattr(q,'final',False):return False
            return ((getattr(q,'result',None) or {}).get('object_decision') or {}).get('state')!='OBJECT_HIT'
        except Exception:return False

    def illum_wants_measure(self,peak_ts):
        """Engine hook: scan only when it decides something. A shot the object path already awarded needs
        no pass; undecided -> wait (None); everything else (a pending wall/miss decision, or a peak this game
        ignored, whose stray hole the reference must absorb) -> scan."""
        if self._scan_wait is not None and abs(self._scan_wait['peak']-peak_ts)<.5:return True
        if self.phase=='waiting' and self.active_peak is not None and abs(self.active_peak-peak_ts)<.5:
            # The object path has decided "no object" but its result is still queued for publication (worker
            # readiness, 0-0.2 s): start the sweep now (Jimmy 2026-12-03: a missed shot must be found faster).
            return True if self._object_query_unsure() else None
        decided=self._object_decided
        if decided is not None and abs(decided-peak_ts)<.5:return False
        return True

    @property
    def illum_assist(self):
        """Engine scan after every shot (soft grey band, top -> bottom): finds holes in walls/floor/ceiling too."""
        on=getattr(getattr(self,'art',None),'shared_props',False) and os.environ.get('SKJUTBANA_PANG_SCAN','1')!='0'
        return 'scan' if on else 'off'
    shot_critical_updates_required = True  # timers run, but pending render is immutable
    # Detectors this game needs (src/engine/detection_needs.py): the object path + the engine scan decide every
    # shot; the generic legacy camera path and the SHADOW research models are never used here (they stalled the
    # main loop and invalidated scans, measured 2026-12-03).
    detectors = {"legacy": False, "shadows": False}
    # Real-session mode (SKJUTBANA_BOARD_AUDIT=1): a white board photo before the first and after the last shot of
    # every round (not only on scene enter/exit), so each real shot gets exact truth (Jimmy 2026-12-03).
    board_audit_managed = True
    AUDIT_GIVE_UP_S = 12.
    hit_precision = 'OBJECT'
    precision_flash = 'off'

    def __init__(self, game_root, viewport):
        self.viewport = viewport.copy()
        self.object_highlight=os.environ.get('SKJUTBANA_PANG_OBJECT_HIGHLIGHT',
            os.environ.get('SKJUTBANA_PANG_OBJECT_GLOW','0'))=='1'
        self.precision_glow=dict(color=(255,248,175),halo_color=(248,244,214),halo_mix=.82,
            radius_px=12,pastel_mix=.45,reference_s=.60,reference_frames=3,
            measurement_s=.80,min_interval_s=2.)
        self._glow_ready=False;self._glow_regions=();self._glow_state='show_targets'
        self.manager = ObjectManager()
        self.rng = seeded_rng('pang')   # SKJUTBANA_SEED -> same rooms/layouts every run (measurements)
        self.owner = 'light_targets:' + uuid.uuid4().hex
        self.players = 1
        self.shots_per_player = 5
        self.scores = [0, 0]
        self.used = [0, 0]
        self.streak = 0
        self.player = 0
        self.token = 0
        self.phase = 'intro'
        self.phase_at = time.monotonic()
        self._audit_label=None;self._audit_started=False;self._audit_asked=0.
        self.board_audit_dirty=False   # shots since the last audit (engine: audit on scene exit when True)
        self.presented_ts = None
        self.presented_mono = None
        self.active_shot = None
        self.active_peak = None
        self._frozen = None
        self._last_frame = None
        self._render_key = None
        self._seen = set()
        self._slots = []
        self._last_slot = None
        self._subscribed = False
        self.feedback = ''
        self.font = None
        self.big = None
        self.art = None
        self.items = []
        self._challenge=None
        self._variety_entities=set();self._live_mono=None;self._scan_wait=None;self._object_decided=None;self._scan_seq=0;self._known_holes=[]
        # Score = what the damage costs, in kronor (game rule, see pang_damage.py).
        self.ledgers=[DamageLedger(),DamageLedger()];self._last_damage=None;self._popups=[]
        self.broken_ids = set()
        self.reaction_at = None
        self.reaction_wall_ts = None
        self._reaction_visible = False
        self._reaction_presented = False
        self._reaction_start_mono = None
        self._effect_ids = set()
        self.effect_sides = {}
        self._effects_before = 0
        self.layout_id = 0
        self._anchor_uses = {}
        self._recent_rooms=[];self._recent_positions=[]
        self._history_path=Path(os.environ.get('SKJUTBANA_PANG_ROOM_HISTORY',os.path.expanduser('~/.local/state/skjutbana/pang_room_recent.json')))
        self._history_loaded=False
        self.ready_wall_ts = None
        self.sound_enabled = True
        try:self._light=int(os.environ.get('SKJUTBANA_PANG_LIGHT','0'))
        except ValueError:self._light=0
        self._forced_room=None
        try:self._color=int(os.environ.get('SKJUTBANA_PANG_COLOR','0'))
        except ValueError:self._color=0
        self._sounds = {};self._crash=None;self._crash_key=None
        self._cue = None
        self._sfx = None
        self._clear_bonus = 0
        self._impact_xy = None
        self.last_outcome = None

    def on_enter(self):
        if self._subscribed: return
        self.font = pygame.font.Font(None, 23)
        self.big = pygame.font.Font(None, 38)
        self.art = room_art(self.viewport.size,natural=self._uses_glow())
        self._load_room_history()
        self._sounds = build_sounds()
        try:self._crash=PangSounds()
        except Exception:self._crash=None
        event_bus.subscribe(self._on_object_event)
        hit_input.subscribe(self._on_hit)
        self._subscribed = True

    def on_exit(self):
        if self.art is not None and hasattr(self.art,'close'):self.art.close()
        for sound in self._sounds.values():
            sound.stop()
        self._sounds.clear()
        if getattr(self,'_crash',None) is not None:
            for variants in self._crash.sounds.values():
                for sound in variants:sound.stop()
        object_hit_registry_v2223.cancel_object_queries(self.owner, 'light_targets_exit')
        if self._subscribed:
            event_bus.unsubscribe(self._on_object_event)
            hit_input.unsubscribe(self._on_hit)
            self._subscribed = False

    def start(self):
        object_hit_registry_v2223.cancel_object_queries(self.owner, 'light_targets_restart')
        self.owner = 'light_targets:' + uuid.uuid4().hex
        self._seen.clear()
        self.scores = [0, 0]; self.used = [0, 0];self.last_outcome=None
        self.ledgers=[DamageLedger(),DamageLedger()];self._last_damage=None;self._popups=[];self._known_holes=[];self._scan_wait=None
        self.player = 0; self.streak = 0; self._slots = []
        self._challenge=None
        if _audit_enabled():self._request_audit('round_start')   # baseline before the 1st shot (holes may be patched)
        self._next_target()

    def _request_audit(self,label):
        self._audit_label,self._audit_started,self._audit_asked=label,False,time.monotonic()

    def _audit_busy(self):
        """Drive a pending board audit (measurement only). True while it is still to be taken."""
        if self._audit_label is None:return False
        from src.engine.board_audit import board_audit
        if not self._audit_started:
            vp=(float(self.viewport.w),float(self.viewport.h))
            if board_audit.request(self._audit_label,viewport=vp).get('started'):
                self._audit_started=True;self.board_audit_dirty=False
            elif time.monotonic()-self._audit_asked>self.AUDIT_GIVE_UP_S:   # never block the game on it
                print(f'[BOARD-AUDIT] PANG {self._audit_label} skipped (engine busy)',flush=True)
                self._audit_label=None;return False
            return True
        if board_audit.state=='idle':
            self._audit_label=None;self._audit_started=False;self._render_key=None
            return False
        return True

    @property
    def object_highlight(self):
        return self.precision_flash == "object_glow"

    @object_highlight.setter
    def object_highlight(self, enabled):
        if not isinstance(enabled, bool):
            raise ValueError("object_highlight requires a boolean")
        self.precision_flash = "object_glow" if enabled else "off"

    def _uses_glow(self):
        from src.engine.precision_flash import resolve_policy
        return self.precision_flash=='object_glow' and resolve_policy(self)[0]

    def get_precision_glow_context(self):
        if not self._uses_glow() or not self.items or self.phase not in ('settling','live','waiting') or self.presented_ts is None:return None
        settings=load_range_projection_settings();width_mm=10.*float(settings.get('viewport_physical_width_cm',90))
        height_mm=10.*float(settings.get('viewport_physical_height_cm',width_mm/10*self.viewport.h/self.viewport.w))
        return dict(key=self.owner+':'+str(self.layout_id)+':'+str(self.token),viewport=list(self.viewport),
            regions=self._glow_regions,active_regions=tuple(self.manager.get_hit_regions()),mm_per_px=(width_mm/self.viewport.w,height_mm/self.viewport.h))

    def on_precision_glow_state(self,state):
        self._glow_ready=bool(state.get('ready'));self._glow_state=str(state.get('state','unknown'))
        if self.phase == 'settling' and self._glow_state.startswith('invalid_glow_context:'):
            self.phase = 'unsupported'
            self.feedback = 'Objektbelysningen kan inte visas i rummet.'
            self._render_key = None
        if self.phase in ('settling','live','waiting'):self._render_key=None

    def _load_room_history(self):
        if self._history_loaded:return
        self._history_loaded=True
        try:
            data=json.loads(self._history_path.read_text())
            if data.get('schema')!='pang-room-history-1':return
            self._recent_rooms=[str(r) for r in data.get('rooms',[])][-12:]
            self._recent_positions=[(float(x),float(y)) for x,y in data.get('positions',[])][-96:]
            self._recent_positions=[(x,y) for x,y in self._recent_positions if 0<=x<=1 and 0<=y<=1]
        except (OSError,ValueError,TypeError):pass

    def _remember_room(self):
        if not self.art.rooms:return
        self._recent_rooms=(self._recent_rooms+[self.art.room_id])[-12:]
        self._recent_positions=(self._recent_positions+[(i['geometry'].center[0]/self.viewport.w,
            i['geometry'].center[1]/self.viewport.h) for i in self.items])[-96:]
        tmp=None
        try:
            self._history_path.parent.mkdir(parents=True,exist_ok=True)
            tmp=self._history_path.with_name(self._history_path.name+'.'+uuid.uuid4().hex+'.tmp')
            tmp.write_text(json.dumps(dict(schema='pang-room-history-1',rooms=self._recent_rooms,positions=self._recent_positions)))
            os.replace(tmp,self._history_path)
        except OSError as exc:
            print('[PANG-ROOM] history not saved: '+str(exc),flush=True)
            if tmp is not None:
                try:tmp.unlink(missing_ok=True)
                except OSError:pass

    def _choose_room_layout(self):
        if not self.art.rooms:return self._choose_layout()
        forced,self._forced_room=self._forced_room,None
        if forced is not None:
            self.art.select_room(forced);items=self._choose_layout()
            if items:return items
        recent=self._recent_rooms
        # Prefer another template, then an unused furnishing, then oldest use.
        candidates=sorted(self.art.rooms,key=lambda r:(
            r['template'] in [s.rsplit('_',1)[0] for s in recent[-2:]],
            r['id'] in recent[-4:],
            max((i for i,s in enumerate(recent) if s==r['id']),default=-1),self.rng.random()))
        for room in candidates:
            self.art.select_room(room)
            items=self._choose_layout()
            if items:return items
        return []

    def _choose_layout(self):
        w,h=self.viewport.size
        if getattr(self.art,'room_spec',{}).get('camera'):return self.art.authored_layout(self.rng)
        if w<640 or h<480:return []
        if self.art.rooms and not self.art.natural:
            import numpy as np
            from content.games.light_room_safety import camera_proxy
            plate_dn=camera_proxy(pygame.surfarray.array3d(self.art._plate))
        shared=getattr(self.art,'shared_props',False)
        base=[k for k in (('vase','bottle','plant') if self.art.rooms else ('vase','jar','bowl','bottle','lamp')) if k in self.art.objects]
        allowed=getattr(self.art,'room_spec',{}).get('kinds',tuple(self.art.objects))
        base=[k for k in base if k in allowed]
        if shared:
            base=list(self.art.room_spec.get('required_kinds',()))
        extras=[k for k in self.art.objects if k not in base and k in allowed]
        supports={'books':('shelf',),'tv':(('tv_bench',) if self.art.rooms else ('table','bench')),'lamp':('table','bench','shelf'),
                  'clock':('shelf','sill','table','bench'),'mug':('shelf','sill','table','bench'),'frame':('shelf','sill','table','bench')}
        # Place constrained items first, then backtrack locally if a wide object
        # blocks a later anchor. Shared props retain their real dimensions.
        unplaceable=set()
        for _ in range(32):
            eligible=[k for k in extras if k not in unplaceable]
            chosen_base=list(base)
            if shared:
                # A random optional kind may have no legal bay at this range.
                # Resample it with the rest of the attempt instead of making
                # one impossible pick veto all 32 layouts.
                chosen_base+=self.rng.sample(eligible,min(max(0,3-len(base)),len(eligible)))
            available=[k for k in eligible if k not in chosen_base]
            extra=[k for k in ('tv','books') if k in available]
            pool=[k for k in available if k not in extra]
            extra+=self.rng.sample(pool,min(len(pool),OBJECTS_PER_ROOM-len(chosen_base)-len(extra)))
            order=chosen_base+extra
            order+=[self.rng.choice(getattr(self.art,'room_spec',{}).get('repeat_kinds',base)) for _ in range(OBJECTS_PER_ROOM-len(order))]
            self.rng.shuffle(order)
            order.sort(key=lambda k:sum(a['support'] in self.art.objects[k]['supports'] for a in self.art.manifest['anchors']) if shared else len(supports.get(k,range(8))))
            choices=[]
            for kind in order:
                candidates=[]
                for anchor in self.art.manifest['anchors']:
                    if shared:
                        anchor=self.art.placement_anchor(kind,anchor)
                        if anchor is None:continue
                    if shared and anchor['support'] not in self.art.objects[kind]['supports']:continue
                    if kind in supports and anchor['support'] not in supports[kind]:continue
                    if self.art.rooms and not shared and anchor['support']=='tv_bench' and kind!='tv':continue
                    if self.art.rooms and kind=='bowl' and anchor['support']=='floor':continue
                    factor={'bowl':.68,'lamp':.95,'bottle':1.04,'tv':.82,'books':.85}.get(kind,1.)
                    for size in ([1.] if shared else self.rng.sample([.82,.96,1.08],3)):
                        if shared:g=self.art.geometry(kind,anchor)
                        else:
                            height=max(78,min(132,min(124,h*.21)*factor*size))
                            if self.art.rooms:
                                metres={'vase':.46,'jar':.33,'bowl':.24,'bottle':.40,'lamp':.52,'tv':.85,'books':.31,'plant':.55,'clock':.29,'mug':(.22 if self.art.natural else .34),'frame':.28}[kind]
                                minimum=60 if kind in ('books','bottle','vase') else 40
                                height=max(minimum,min(125,h*anchor['unit_height']*metres*size))
                            g=self.art.geometry(kind,anchor,height)
                        if g.x<w*.075 or g.right>w*.93 or g.y<(72 if shared else 104) or g.bottom>h*.94:continue
                        if shared and not self.art.placement_is_visible(kind,anchor,g):continue
                        lighting_cost=0.
                        if self.art.rooms and not self.art.natural:
                            area=pygame.Rect(g.aabb).inflate(24,24).clip(pygame.Rect(0,104,w,h-104))
                            patch=plate_dn[area.x:area.right,area.y:area.bottom]
                            # A game may choose naturally bright display bays. This
                            # is spawn geometry, never a detector/known-hole veto.
                            lighting_cost=8.*float(np.maximum(124-patch,0).mean())/30.
                        cx,cy=g.center[0]/w,g.center[1]/h
                        wear=sum(max(0,1-((cx-x)**2+(cy-y)**2)**.5/.13) for x,y in self._recent_positions)
                        candidates.append((self._anchor_uses.get(str(self.art.room_id)+anchor['id'],0)+wear+lighting_cost+self.rng.random()*1.2,
                            dict(kind=kind,geometry=g,anchor=anchor,parts={})))
                choices.append([item for _,item in sorted(candidates,key=lambda c:c[0])])
                if shared and not candidates:unplaceable.add(kind)
            if shared:
                if any(k in unplaceable for k in base):return []
                if any(not c for c in choices):continue
                # Dedicated appliance/furniture bays have fewer real choices
                # than their nominal support type ('floor') suggests.
                ranked=sorted(zip(order,choices),key=lambda pair:len(pair[1]))
                order=[pair[0] for pair in ranked];choices=[pair[1] for pair in ranked]
            budget=[600];items=[];used=set()
            def place(index):
                if index==len(order):return True
                for item in choices[index]:
                    budget[0]-=1
                    if budget[0]<0:return False
                    aid=item['anchor']['id'];rect=pygame.Rect(item['geometry'].aabb)
                    if aid in used or any(rect.inflate(10,10).colliderect(pygame.Rect(i['geometry'].aabb)) for i in items):continue
                    used.add(aid);items.append(item)
                    if place(index+1):return True
                    items.pop();used.remove(aid)
                return False
            if place(0):return items
        return []

    def _arm_shot(self):
        object_hit_registry_v2223.cancel_object_queries(self.owner,'light_targets_surface_changed')
        self.token+=1;self.active_shot=None;self.active_peak=None;self.ready_wall_ts=None
        self.presented_ts=None;self.presented_mono=None;self._frozen=None;self._last_frame=None
        self._glow_ready=False;self._glow_state='show_targets'
        self.reaction_at=None;self.reaction_wall_ts=None;self._reaction_start_mono=None
        self._reaction_visible=False;self._reaction_presented=False;self._effect_ids=set()
        self._cue=None;self._sfx=None;self._clear_bonus=0;self._impact_xy=None;self._settle_logged=False
        self.phase='ambient' if getattr(self.art,'has_ambient',lambda:False)() else 'settling';self.phase_at=time.monotonic()
        for obj in self.manager.objects:obj.metadata['lamp_token']=self.token
        _log_event('TARGET',dict(owner=self.owner,token=self.token,layout_id=self.layout_id,
            player=self.player+1,shape='visible_part_alpha_polygons',game_version='shared-home-rooms-1' if getattr(self.art,'shared_props',False) else 'polyhaven-object-glow-8' if self.art.natural else 'polyhaven-rooms-7',room_id=self.art.room_id,room_distance_m=getattr(self.art,'distance_m',None),
            asset_manifest_sha256=self.art.manifest_sha256,
            objects=[dict(entity_id=i['entity_id'],kind=i['kind'],support=i['anchor']['support'],
                anchor_id=i['anchor']['id'],geometry=list(i['geometry'].aabb),parts=i['parts']) for i in self.items],
            wall_ts=time.time()),summary=f'Rum {self.art.room_template} | spelare {self.player+1} | {self.used[self.player]}/{self.shots_per_player} skott')

    def _next_target(self):
        # A fresh room is created at a new player/cleared room, not on every shot.
        object_hit_registry_v2223.cancel_object_queries(self.owner,'light_targets_new_room')
        if self.players==2 and self.player==1 and self._challenge is not None and self._forced_room is None:
            room,self.items=deepcopy(self._challenge)
            self.art.select_room(room)
        else:self.items=self._choose_room_layout()
        if not self.items:
            self.phase='unsupported';self.feedback='För liten säker spelyta – välj minst 640 × 480.';return
        if self.players==2 and self.player==0 and self._challenge is None:
            self._challenge=deepcopy((self.art.room_spec,self.items))
        self._variety_entities=set()
        self.layout_id+=1;self.manager=ObjectManager();self.broken_ids=set();self.effect_sides={}
        self._fallen_pending=[];self._fall_charged=set()
        # Things that fall (support broke, or knocked down with a shot part) are charged as "nedfallen".
        self.manager.events.subscribe(lambda e:self._fallen_pending.append(e.payload.get('entity_id')) if e.event_type in ('prop.support_lost','prop.knocked_down') else None)
        w=self.viewport.w
        width_cm=max(1,float(load_range_projection_settings().get('viewport_physical_width_cm',90)))
        touch=2.25*w/(width_cm*10)
        for index,item in enumerate(self.items):
            kind=item['kind'];entity=f'{kind}_{self.layout_id}_{index+1}';item['entity_id']=entity
            anchor=item['anchor'];aid=str(self.art.room_id)+anchor['id'];self._anchor_uses[aid]=self._anchor_uses.get(aid,0)+1
            if getattr(self.art,'shared_props',False):continue
            for part,spec in self.art.objects[kind]['parts'].items():
                pieces=[HitShapeSpec.polygon(p) for p in spec['polygons']]
                shape=pieces[0] if len(pieces)==1 else HitShapeSpec.union(*pieces)
                shape=replace(shape,touch_radius=touch)
                oid=entity+':'+part;item['parts'][part]=oid
                obj=make_breakable_object(oid,replace(item['geometry']),shape=shape,owner=self.owner,
                    entity_id=entity,part_id=part,break_effect='part_'+spec['motion'],break_sound=spec['cue'])
                if spec['detach']:
                    obj.reactions.append(ReactionRule.on('object.broken',EffectAction.break_parts(*spec['detach']),once=True))
                obj.metadata.update(lamp_owner=self.owner,player=self.player+1,sprite_kind=kind,
                    points=spec['points'],support=anchor['support'],asset_schema=self.art.manifest['schema'],
                    asset_manifest_sha256=self.art.manifest_sha256)
                self.manager.add(obj)
        if getattr(self.art,'shared_props',False):
            self.art.bind(self.manager,self.items,self.owner)
            for obj in self.manager.objects:obj.metadata.update(lamp_owner=self.owner,player=self.player+1)
        self.target=self.items[0]['geometry'];self.color=PALETTE[self.layout_id%len(PALETTE)]
        self._glow_regions=deepcopy(tuple(self.manager.get_hit_regions()))
        self._glow_ready=False;self._glow_state="show_targets"
        self.art.prepare_round(self.items)
        self._remember_room();self._arm_shot()

    def entity_states(self):
        states={}
        for item in self.items:
            objects=[self.manager.get(oid) for oid in item['parts'].values()]
            alive=sum(bool(o and o.active) for o in objects)
            damaged=any(o and (o.metadata.get('prop_impacts') or any(layer.current<layer.maximum for layer in o.damage_model.layers)) for o in objects)
            states[item['entity_id']]='intact' if alive==len(objects) and not damaged else 'hit' if alive else 'broken'
        return states

    def get_hit_regions(self):
        if self.phase not in ('live', 'waiting'): return ()
        regions = tuple(replace(r, metadata={**r.metadata, 'lamp_owner':self.owner,
                           'lamp_token':self.token}) for r in self.manager.get_hit_regions())
        return object_hit_regions(regions, owner=self.owner, evidence_method='object_glow' if self.art.natural else 'dense', top_k=3, pair_s=self.PAIR_S,
            margin_camera_px=36, surface_after_ts=self.presented_ts, require_presented_surface=True)

    def on_frame_presented(self, timestamp):
        if self.phase in ('settling', 'live') and self._last_frame is not None and self.presented_ts is None:
            self.presented_ts = float(timestamp)
            self.presented_mono = time.monotonic()
            if self._uses_glow():self._glow_regions=deepcopy(tuple(self.manager.get_hit_regions()))
            _log_event('PRESENTED',dict(owner=self.owner,token=self.token,wall_ts=self.presented_ts))
        if self.phase == 'result' and self.active_shot is not None and self._reaction_visible and not self._reaction_presented:
            snap = hit_context_snapshot_for_shot(self.active_shot)
            if snap is not None:
                snap.object_gameplay.update(reaction_presented_ts=timestamp)
                self._reaction_presented = True
        if self.phase=='result' and self._reaction_visible and not self._reaction_presented:
            self._reaction_presented=True  # simulated preview has no scanner snapshot
        if self.phase=='result' and self._reaction_visible and self._sfx is None:
            crash=self._crash.get(self._crash_key) if self.sound_enabled and self._crash is not None and getattr(self,'_crash_key',None) else None
            sound=crash or (self._sounds.get(self._cue) if self.sound_enabled else None)
            if sound is not None:
                # holdoff: the speaker's crash must never be queued as the next shot.
                self._sfx=audio_peak_detector.play_feedback(sound,owner=self.owner,shot_id=int(self.active_shot or 0),
                    cue=self._crash_key if crash else self._cue,holdoff_s=self.SOUND_HOLDOFF_S)
            else:self._sfx={'status':'MUTED_OR_UNAVAILABLE'}
            _log_event('REACTION',dict(owner=self.owner,shot_id=self.active_shot,
                presented_ts=float(timestamp),effects=sorted(self._effect_ids),sound=self._sfx))

    def on_object_shot_frozen(self, snapshot):
        if self.phase != 'live' or self.active_shot is not None: return
        if self.ready_wall_ts is not None and snapshot.peak_ts < self.ready_wall_ts:
            return  # delayed game-feedback/old-window audio cannot take a new attempt
        self._effects_before=len(self.manager.effect_requests)
        self.active_shot = int(snapshot.shot_id); self.active_peak = float(snapshot.peak_ts)
        self.phase = 'waiting'; self.phase_at = time.monotonic()
        _log_event('SHOT',dict(owner=self.owner,token=self.token,shot_id=self.active_shot,peak_ts=self.active_peak))
        self._frozen = self._last_frame.copy() if self._last_frame is not None else None

    def _on_object_event(self, message):
        if message.get('event') != 'physical.object_result': return
        result = message['data']; sid = int(result.get('shot_id', 0))
        if not result.get('final', False) or self.active_shot is None or self.phase != 'waiting' or sid in self._seen: return
        if result.get('gameplay_owner') is False or result.get('paired_follower_of'): return
        follower = sid != self.active_shot
        if follower:
            peak=float(result.get('peak_ts') or 0.)
            if self.active_peak is None or not (0. < peak-self.active_peak <= self.FOLLOW_S): return
        snap = hit_context_snapshot_for_shot(sid)
        if snap is None or not any(r.metadata.get('lamp_owner') == self.owner and
                                  r.metadata.get('lamp_token') == self.token for r in snap.game_regions): return
        resolution, hypothesis = self.manager.resolve_object_query(result)
        if hypothesis is None and result.get('evidence_method')=='object_glow' and result.get('object_decision',{}).get('state')=='NO_OBJECT_HIT':
            hypothesis=result['object_decision'].get('hypothesis')
        hit = bool(resolution is not None and resolution.interactions)
        if follower and not hit:return       # only a sure hit from a follower peak replaces the shot's decision
        self._seen.add(sid)
        if follower:
            self._seen.add(self.active_shot);self._scan_wait=None
            result=dict(result,via_follower_of=self.active_shot);sid=self.active_shot
        decision = result.get('object_decision', {}).get('state', 'UNKNOWN')
        outcome = 'HIT' if hit else ('MISS' if decision == 'NO_OBJECT_HIT' else 'UNKNOWN')
        snap.object_gameplay = dict(owner=self.owner, accepted=True, result=outcome, reaction_expected=True,
                                    player=self.player+1, token=self.token)
        if outcome!='HIT' and self.illum_assist=='scan' and not getattr(self,'_baseline_ok',True):
            self._finish('UNKNOWN',sid,dict(result,reason='scan_baseline_unverified'),hypothesis);return
        if outcome!='HIT' and self.illum_assist=='scan':
            # No prop hit: the hole may be in a wall/floor/ceiling. The scan pass decides (or times out).
            self._scan_wait=dict(sid=sid,peak=float(result.get('peak_ts') or self.active_peak or 0.),result=result,
                                 hypothesis=hypothesis,outcome=outcome,deadline=time.monotonic()+5.5)
            return
        self._object_decided=float(self.active_peak or result.get('peak_ts') or 0.)  # awarded without a scan
        self._finish(outcome, sid, result, hypothesis)

    def _poll_scan(self):
        """Decide a waiting shot from the engine scan: new hole -> prop, room surface or miss."""
        wait=self._scan_wait
        try:
            from src.engine.illum_assist import illum_assist
            self._scan_seq,results=illum_assist.results_since(self._scan_seq)
        except Exception:results=[]
        found=next((r for r in results if r.get('kind')=='measure' and r.get('peak_ts') and abs(float(r['peak_ts'])-wait['peak'])<=.5),None)
        if found is None:
            now=time.monotonic()
            if now<wait['deadline']:return
            # Live 2026-12-02: the analysis took 2.4 s under detector load and landed 50 ms after the
            # deadline -> a wall hit became UNKNOWN. Keep waiting (bounded) while the scan still works on it.
            try:busy=illum_assist.working_on(wait['peak'])
            except Exception:busy=False
            if busy and now<wait['deadline']+self.SCAN_EXTRA_S:return
        self._scan_wait=None
        valid=bool(found and found.get('valid') and not found.get('error'))
        cands=[h for h in (found or {}).get('holes') or [] if h.get('game_xy')] if valid else []
        cands=[h for h in cands if all((h['game_xy'][0]-k[0])**2+(h['game_xy'][1]-k[1])**2>36 for k in self._known_holes)]
        # A hole (or a pellet through paper) is nearly black under the band: take the darkest new spot, not the
        # largest (live 2026-12-02: a faint noise blob, darkening 0.072, beat the real hole at 0.10 on size).
        # A pellet hole is nearly black under the band (real 2026-12-02: darkening 0.30-0.37, mass 8-12; test dots
        # 0.20-0.26). Faint band-edge rows (0.07-0.13) and big smears (text, mass 40+) are not holes: a no-hole
        # control was awarded a wall hit from two 0.07-0.09 spots (live 2026-12-03).
        # Faint compact spots (0.06-0.15) are not awarded, but they are not proof of a miss either: real
        # 2026-12-03 evening, 3 hits inside objects (board audit) came back at 0.078/0.113/0.129 and were called
        # MISS. A valid pass with only such spots is UNKNOWN (re-shoot), never MISS and never an award.
        faint=[h for h in cands if self.SCAN_FAINT_MIN<=float(h.get('peak',0.) or 0.)<self.SCAN_MIN_DARKENING
               and float(h.get('mass',0.) or 0.)<=self.SCAN_MAX_MASS]
        cands=[h for h in cands if float(h.get('peak',1.) or 0.)>=self.SCAN_MIN_DARKENING and float(h.get('mass',0.) or 0.)<=self.SCAN_MAX_MASS]
        cands.sort(key=lambda h:-float(h.get('peak') or 0.))
        holes=[h['game_xy'] for h in cands]
        result=dict(wait['result'],scan=dict(found=found is not None,holes=holes[:3],valid=valid,
                    faint=[[round(float(v),1) for v in h['game_xy']]+[round(float(h.get('peak') or 0.),3)] for h in faint[:3]]))
        if not holes:
            # The scan is blind ~15-25 px inside the viewport edge (lit-edge margin, live 2026-12-02: holes at
            # y 566/574, y 8, x 5 not found). There the object path's own physical XY decides, if it saw a hole.
            edge=self._edge_object_xy(wait['result']) if valid else None
            if edge is not None:
                self._resolve_point(edge[0],edge[1],wait['sid'],dict(result,evidence_method='object_edge'),simulated=False);return
            # Only a valid pass that saw no new hole is a miss; a missing or invalid pass proves nothing
            # (live 2026-12-02: 2 lit frames under load -> a rug hit was called MISS).
            outcome=('UNKNOWN' if faint else 'MISS') if valid else wait['outcome']
            if valid and faint:result['reason']='scan_faint_candidate'
            self._finish(outcome,wait['sid'],result,wait['hypothesis']);return
        x,y=holes[0]
        self._resolve_point(x,y,wait['sid'],result,simulated=False)

    SCAN_EDGE_BLIND = 28.

    def _edge_object_xy(self,result):
        """The object path's physical hole XY when it lies where the scan cannot see (near the viewport edge)."""
        if (result or {}).get('status')!='PHYSICAL_HIT':return None
        xy=((result.get('hypotheses') or [{}])[0] or {}).get('game_xy')
        if not xy:return None
        x,y=float(xy[0]),float(xy[1]);w,h=self.viewport.size
        if not(0<=x<w and 0<=y<h) or min(x,y,w-x,h-y)>=self.SCAN_EDGE_BLIND:return None
        return x,y

    def _resolve_point(self,x,y,sid,result,simulated):
        """One exact game point -> a single prop part, a room surface, or a miss."""
        hits=self.manager._current_hits(x,y);only=None
        if len(hits)>1:
            owner=getattr(self.art,'visible_object_at',lambda *_:None)(x,y)
            if owner in {h.get('object_id') for h in hits}:hits=[h for h in hits if h.get('object_id')==owner];only=[owner]
        if len(hits)==1:
            resolution=self.manager.resolve_hit(S_hit(game_x=x,game_y=y,is_simulated=True,shot_id=sid),active_only=True,only_object_ids=only)
            oid=resolution.interactions[0].object_id if resolution.interactions else None
            self._finish('HIT' if oid else 'MISS',sid,dict(result or {},object_decision=dict(object_id=oid),evidence_method=(result or {}).get('evidence_method') or 'illum_scan'),
                         dict(game_xy=[x,y]),simulated=simulated);return
        if len(hits)>1:
            self._finish('UNKNOWN',sid,dict(result or {},reason='scan_part_seam'),dict(game_xy=[x,y]),simulated=simulated);return
        surface=getattr(self.art,'surface_at',lambda *_:None)(x,y)
        if surface:
            self._finish('HIT',sid,dict(result or {},object_decision=dict(object_id=None),surface=dict(kind=surface,xy=[x,y])),dict(game_xy=[x,y]),simulated=simulated)
        else:self._finish('MISS',sid,result,dict(game_xy=[x,y]),simulated=simulated)

    def _on_hit(self, hit):
        if self.phase!='live' or not getattr(hit,'is_simulated',False):return
        # Even the preview never resolves a part seam using arbitrary depth/order.
        hits=self.manager._current_hits(hit.game_x,hit.game_y)
        self._effects_before=len(self.manager.effect_requests)
        if not hits and getattr(self.art,'surface_at',lambda *_:None)(hit.game_x,hit.game_y):
            self._resolve_point(hit.game_x,hit.game_y,None,None,simulated=True);return
        if len(hits)!=1:
            self._finish('MISS' if not hits else 'UNKNOWN',None,None,None,simulated=True);return
        resolution=self.manager.resolve_hit(hit,active_only=True)
        oid=resolution.interactions[0].object_id if resolution.interactions else None
        self._finish('HIT' if oid else 'MISS',None,dict(object_decision=dict(object_id=oid)),
                     dict(game_xy=[hit.game_x,hit.game_y]),simulated=True)

    def _finish(self, outcome, sid, result, hypothesis, simulated=False):
        self.phase = 'result'; self.phase_at = time.monotonic();self.last_outcome=outcome
        # Even an early positive decision must not alter the protected POST projection.
        hold = 0.0 if simulated or self.active_peak is None or (result or {}).get('evidence_method')=='object_glow' else max(0.0, self.active_peak + self.REACTION_HOLD_S - time.time())
        self.reaction_at = self.phase_at + hold
        self.reaction_wall_ts = time.time() + hold
        self._reaction_visible=False;self._reaction_presented=False;self._reaction_start_mono=None
        requests=self.manager.effect_requests[self._effects_before:]
        self._effect_ids={e.object_id for e in requests if e.payload.get('kind')=='spawn_effect'}
        self.broken_ids={o.object_id for o in self.manager.objects if not o.visible or (getattr(self.art,'shared_props',False) and not o.active)}
        oid=(result or {}).get('object_decision',{}).get('object_id') if outcome=='HIT' else None
        obj=self.manager.get(oid) if oid else None
        xy=(hypothesis or {}).get('game_xy')
        if xy is not None and outcome in ('HIT','MISS') and not simulated:self._known_holes.append(tuple(xy))  # scan must not recount it
        self._impact_xy=tuple(xy) if outcome=='HIT' and xy is not None else None
        side=-1 if obj is not None and xy is not None and xy[0]<obj.geometry.center[0] else 1
        self.effect_sides.update({part:side for part in self._effect_ids})
        cues=[e.payload.get('name') for e in requests if e.payload.get('kind')=='play_sound']
        self._cue=next((cue for cue in ('shatter','topple','petal') if cue in cues),None)
        if outcome=='HIT' and obj is not None and getattr(self.art,'shared_props',False):
            self._cue='shatter' if self.art.objects[obj.metadata['sprite_kind']]['parts'][obj.part_id]['material'] in ('glass','ceramic') else 'topple'
        if outcome in ('MISS','UNKNOWN'):self._cue='miss' if outcome=='MISS' else 'unknown'
        self._crash_key=None
        if outcome=='HIT' and getattr(self.art,'shared_props',False):
            surface=(result or {}).get('surface')
            if surface:self._crash_key=material_key(None,None,None,True,surface=surface['kind'],template=self.art.room_template)
            elif obj is not None:
                part=self.art.objects[obj.metadata['sprite_kind']]['parts'][obj.part_id]
                self._crash_key=material_key(obj.metadata.get('prop_kind'),obj.part_id,part.get('material'),obj.damage_model.depleted)
        new_item=bool(outcome=='HIT' and obj is not None and obj.damage_model.depleted and obj.entity_id not in self._variety_entities)
        if new_item:self._variety_entities.add(obj.entity_id)
        if self._frozen is None and self._last_frame is not None:
            self._frozen = self._last_frame.copy()
        object_hit_registry_v2223.cancel_object_queries(self.owner, 'light_targets_decision_complete')
        self.board_audit_dirty=True   # every fired shot leaves a hole (UNKNOWN too)
        if outcome!='UNKNOWN':self.used[self.player] += 1
        if outcome == 'HIT':
            self.streak += 1;damage=[];surface=(result or {}).get('surface')
            if obj is None and surface and getattr(self.art,'shared_props',False):
                ledger=self.ledgers[self.player];shot=self.used[self.player]
                damage=ledger.charge_surface(self.art.room_template,surface['kind'],shot,tuple(surface['xy']))
                points=sum(line.sek for line in damage);self.scores[self.player]=ledger.total
                self.art.surface_scars.append(tuple(surface['xy']));self._add_popups(damage,surface['xy'])
            elif obj is not None and getattr(self.art,'shared_props',False):
                ledger=self.ledgers[self.player];shot=self.used[self.player];spec=self.art.objects[obj.metadata['sprite_kind']]
                damage=ledger.charge_hit(obj,spec,shot)+ledger.sync(self.manager.objects,self.art.objects,shot,'Följdskada')
                points=sum(line.sek for line in damage);self.scores[self.player]=ledger.total
                self._add_popups(damage,xy)
            else:
                points=int(obj.metadata.get('points',100) if obj else 100)+25*min(self.streak-1,4)+(50 if new_item else 0)
                self.scores[self.player]+=points
            part_label={'body':'KROSSAT!','base':'KROSSAT!','neck':'HALSEN!','flower':'BLOMMAN!','lid':'LOCKET!','rim':'KANTEN!','shade':'LAMPSKÄRMEN!','screen':'SKÄRMEN SPRACK!','face':'GLASET SPRACK!','stand':'TV-FOTEN!','foliage':'BLADEN!','left':'BOKEN FÖLL!','middle':'BOKEN FÖLL!','right':'BOKEN FÖLL!','handle':'HANDTAGET!'}.get(obj.part_id if obj else '', 'TRÄFF!')
            if obj is not None and getattr(self.art,'shared_props',False):
                material=self.art.objects[obj.metadata['sprite_kind']]['parts'][obj.part_id]['material']
                if not obj.damage_model.depleted:part_label='BULA!' if material=='metal' else 'TRÄFF!'
                elif material=='metal':part_label='BUCKLAD!'
            if self.art.manifest.get('asset_provider')=='polyhaven':
                if obj and obj.part_id=='flower':part_label='BLADEN!'
                if obj and obj.metadata.get('sprite_kind')=='jar' and obj.part_id=='lid':part_label='MYNNINGEN!'
                if obj and obj.part_id=='stand':part_label='TV-BASEN!'
                if obj and obj.metadata.get('sprite_kind')=='bowl' and obj.part_id=='rim':part_label='LOCKET!'
                if obj and obj.metadata.get('sprite_kind')=='mug' and obj.part_id=='handle':part_label='HANDTAG/FÄSTE!'
            label=part_label if part_label=='TRÄFF!' else 'TRÄFF! '+part_label
            if damage:
                top=max(damage,key=lambda line:line.sek);self._last_damage=top
                self.feedback=f'{label} {top.item} +{fmt_sek(points)}'+(f' (+{len(damage)-1} till)' if len(damage)>1 else '')
            elif getattr(self.art,'shared_props',False):self.feedback=f'{label} +0 kr'
            else:
                self.feedback=f'{label} +{points}  KOMBO ×{self.streak}'
                if new_item:self.feedback+=' • NY PRYL'
        elif outcome == 'MISS':
            self.streak = 0; points = 0; self.feedback = 'MISS – ingen verifierad målträff'
            distance=(result or {}).get('object_decision',{}).get('distance_mm')
            if distance is not None:self.feedback=f'MISS – {distance:.1f} mm från objektet'
        else:
            points = 0; self.feedback = 'OSÄKERT ? – skottet räknas inte, försök igen'
        _log_event('RESULT',dict(owner=self.owner, token=self.token, shot_id=sid,
            shot_peak_ts=self.active_peak, player=self.player+1, outcome=outcome, points=points,
            shots_used=self.used[self.player], source='SIMULATED' if simulated else 'OBJECT',
            hypothesis_xy=(hypothesis or {}).get('camera_xy'), miss_distance_mm=(result or {}).get('object_decision',{}).get('distance_mm') if outcome=='MISS' else None, reason=(result or {}).get('reason'),
            game_version='shared-home-rooms-1' if getattr(self.art,'shared_props',False) else 'polyhaven-object-glow-8' if self.art.natural else 'polyhaven-rooms-7',room_id=self.art.room_id,object_id=oid,entity_id=obj.entity_id if obj else None,
            part_id=obj.part_id if obj else None,impact_game_xy=xy,effect_side=side,damage_sek=self.scores[self.player] if getattr(self.art,'shared_props',False) else None,
            broken_object_ids=sorted(self.broken_ids), reaction_not_before_wall_ts=self.reaction_wall_ts,
            wall_ts=time.time()),summary=f'P{self.player+1}: {self.feedback} ({self.used[self.player]}/{self.shots_per_player} skott)')

    def update(self, dt):
        now = time.monotonic()
        auditing=self._audit_busy()
        if self.phase=='ambient' and now-self.phase_at>=1.2 and getattr(self.art,'reaction_complete',lambda:True)():
            self.phase='settling';self.phase_at=now;self.presented_ts=None;self.presented_mono=None
            self._render_key=None
        if self.phase == 'settling' and not auditing and self.presented_ts is not None and self.presented_mono is not None and now-self.presented_mono >= PRE_SETTLE_S and (not self._uses_glow() or self._glow_ready) and not self._sound_holdoff_active() and (self._scan_ready() or now-self.phase_at>=self.SCAN_READY_MAX_S):
            self.phase = 'live';self.ready_wall_ts=time.time();self._live_mono=now
            # SKJUT! without a confirmed scan reference (12 s fallback): the engine will not measure this shot, so
            # a wall/floor/miss decision is UNKNOWN at once instead of a 7 s wait (and never from a stale baseline).
            self._baseline_ok=self._scan_ready()
        elif self.phase=='settling' and now-self.phase_at>15. and not getattr(self,'_settle_logged',False):
            # Live 2026-12-03: settling never reached SKJUT! (>16 s, cause unknown). Log every gate once.
            self._settle_logged=True
            try:
                from src.engine.illum_assist import illum_assist as _ia
                ia=dict(state=_ia.state,ref=_ia.ref is not None,ref_checked=bool(_ia.ref_checked))
            except Exception as exc:ia=dict(error=type(exc).__name__)
            print('[PANG] SETTLE-STUCK '+json.dumps(dict(token=self.token,since_arm=round(now-self.phase_at,1),
                presented=self.presented_ts is not None,since_presented=None if self.presented_mono is None else round(now-self.presented_mono,1),
                glow=self._uses_glow(),glow_ready=self._glow_ready,holdoff_s=round(float(getattr(audio_peak_detector,'_input_holdoff_until',0.) or 0.)-time.time(),2),
                scan_ready=self._scan_ready(),auditing=auditing,audit_label=self._audit_label,illum=ia,reaction=getattr(self.art,'reaction_complete',lambda:True)())),flush=True)
        elif self.phase == 'waiting' and self._scan_wait is not None:
            self._poll_scan()
        elif self.phase == 'waiting' and now-self.phase_at > (8.5 if self._uses_glow() else 7. if self.illum_assist=='scan' else 4):
            # Engine result lost/cancelled: explicitly UNKNOWN, never an invented miss.
            self._finish('UNKNOWN', self.active_shot, dict(reason='game_wait_timeout'), None)
        elif self.phase == 'result' and self._reaction_start_mono is not None and now-self._reaction_start_mono >= self._result_dwell() and getattr(self.art,'reaction_complete',lambda:True)():
            # A player always gets to fire every shot they have.
            if self.used[self.player] >= self.shots_per_player:
                if self.player+1 < self.players:
                    self.player += 1; self.streak = 0; self._next_target()
                else:
                    self.phase = 'finished'
                    if _audit_enabled():self._request_audit('round_end')   # after the last shot -> exact truth
            elif not any(o.active for o in self.manager.objects):self._next_target()
            else:self._arm_shot()
        return None

    SCAN_READY_MAX_S = 12.

    def _scan_ready(self):
        """No SKJUT! while the engine still takes its reference passes (a band sweeping during a shot spoils the
        object path; live 2026-12-02 every shot then became UNKNOWN). Bounded by SCAN_READY_MAX_S."""
        if self.illum_assist!='scan':return True
        try:
            from src.engine.illum_assist import illum_assist
            return illum_assist.ref is not None and bool(illum_assist.ref_checked)
        except Exception:return False      # fail closed (Codex 2026-12-03); SCAN_READY_MAX_S still bounds SKJUT!

    def _sound_holdoff_active(self):
        """Never show SKJUT! while our own crash sound still blocks shot input (a real shot would be dropped)."""
        try:return time.time()<float(getattr(audio_peak_detector,'_input_holdoff_until',0.) or 0.)
        except Exception:return False

    def _result_dwell(self):
        if self.last_outcome=='MISS':return .65
        if self.last_outcome=='UNKNOWN':return 1.
        return 3. if getattr(self.art,'has_ambient',lambda:False)() else 2. if getattr(self.art,'shared_props',False) else RESULT_DWELL_S

    def _sync_destruction_goal(self):
        """Score explicit post-decision physics consequences, never extra shots."""
        destroyed={o.entity_id for o in self.manager.objects if o.damage_model and o.damage_model.depleted}
        self._variety_entities.update(destroyed)
        if not getattr(self.art,'shared_props',False):return
        ledger=self.ledgers[self.player]
        new=ledger.sync(self.manager.objects,self.art.objects,self.used[self.player],'Kedjereaktion')
        fallen,self._fallen_pending=list(getattr(self,'_fallen_pending',[])),[]
        for entity in fallen:
            if entity is None or entity in self._fall_charged:continue
            self._fall_charged.add(entity)
            objs=[o for o in self.manager.objects if o.entity_id==entity and o.metadata.get('sprite_kind') in self.art.objects]
            if objs:new+=ledger.charge_fall(objs,self.art.objects[objs[0].metadata['sprite_kind']],self.used[self.player])
        if not new:return
        points=sum(line.sek for line in new);self.scores[self.player]=ledger.total
        self._add_popups(new,None)
        self._play_chain_sounds(new)
        top=max(new,key=lambda line:line.sek);self._last_damage=top
        more=f' och {len(new)-1} till' if len(new)>1 else ''    # the sum is not the top item's price
        self.feedback=f'KEDJEREAKTION! {top.item}{more} +{fmt_sek(points)}'
        _log_event('CHAIN',dict(owner=self.owner,token=self.token,source='GAME_RULE',damage=[dict(item=l.item,action=l.action,sek=l.sek) for l in new],damage_sek=points,total_sek=ledger.total),summary=self.feedback)

    @property
    def voice_commands(self):
        commands = {"växla spelljud": "m"}
        if self.phase in ("intro", "finished", "unsupported"):
            commands.update({"starta": "return", "en spelare": "1", "två spelare": "2",
                             "fem skott": "5", "tio skott": "0"})
        return commands

    @property
    def wants_mouse_simulated_hits(self):
        return self.phase == 'live' and self.active_shot is None

    def handle_event(self, event):
        if event.type==pygame.MOUSEBUTTONDOWN and event.button==1 and self.phase in ('intro','finished'):
            self.start();return None
        if event.type != pygame.KEYDOWN:return None
        # The mode is chosen in the intro.  Toggling it during settling used
        # to cancel the glow context and silently start a non-glow room, so
        # shots then arrived with no object regions.  Keep the active round's
        # hit policy and target layout frozen once play has begun.
        if event.key==pygame.K_g and self.phase in ('intro','finished','unsupported'):
            self.object_highlight = not self.object_highlight
            if hasattr(self.art,'close'):self.art.close()
            self.art=room_art(self.viewport.size,natural=self._uses_glow())
            if self.phase == 'unsupported':
                self.phase = 'intro'
                self.feedback = ''
                self._intro_preview = None
            self._last_frame=None;self._render_key=None
            return None
        if event.key==pygame.K_k:
            self._color=(self._color+1)%len(self.COLOR_LEVELS);self._render_key=None
            return None
        if event.key==pygame.K_l:
            self._light=(self._light+1)%len(self.LIGHT_LEVELS);self._render_key=None
            return None
        if event.key==pygame.K_m:
            self.sound_enabled=not self.sound_enabled
            if not self.sound_enabled:
                for sound in self._sounds.values():sound.stop()
                if self._crash is not None:
                    for variants in self._crash.sounds.values():
                        for sound in variants:sound.stop()
            return None
        if event.key in (pygame.K_LEFT,pygame.K_RIGHT):
            self._browse_room(1 if event.key==pygame.K_RIGHT else -1);return None
        if self.phase in ('intro', 'finished', 'unsupported'):
            if getattr(self.art,'shared_props',False) and event.key in (pygame.K_PLUS,pygame.K_EQUALS,pygame.K_KP_PLUS,pygame.K_MINUS,pygame.K_KP_MINUS):
                delta=-5. if event.key in (pygame.K_MINUS,pygame.K_KP_MINUS) else 5.
                self.art.distance_m=max(40.,min(100.,self.art.distance_m+delta));self._render_key=None
                return None
            if event.key in (pygame.K_1, pygame.K_2): self.players = 1 if event.key == pygame.K_1 else 2
            elif event.key in (pygame.K_5, pygame.K_0): self.shots_per_player = 5 if event.key == pygame.K_5 else 10
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE): self.start()
        return None

    POPUP_S=1.4
    ROOM_SV={'living':'Vardagsrum','kitchen':'Kök','study':'Arbetsrum','bathroom':'Badrum','bedroom':'Sovrum','hall':'Hall','utility':'Tvättstuga'}

    def _browse_room(self,step):
        """← / → (Jimmy 2026-12-02): pick the room. Before a round it is used when the round starts; in play it
        switches at once while the current player has not fired in this room yet."""
        rooms=list(getattr(self.art,'rooms',None) or [])
        if not rooms:return
        ids=[r['id'] for r in rooms];cur=(self._forced_room or {}).get('id') or getattr(self.art,'room_id',None)
        room=rooms[((ids.index(cur) if cur in ids else -1)+step)%len(rooms)]
        name=self.ROOM_SV.get(room.get('template'),room.get('template'))
        if self.phase in ('intro','finished','unsupported'):
            self._forced_room=room;self.art.select_room(room);self._intro_preview=self.art.background
            self.phase='intro' if self.phase=='unsupported' else self.phase
            self.feedback=f'Rum: {name}';self._render_key=None;return
        if self.phase in ('ambient','settling','live') and self.active_shot is None and self.used[self.player]==0:
            self._forced_room=room
            if self.player==0:self._challenge=None             # player 2 gets the room player 1 chose
            self._next_target();self._render_key=None;self.feedback=f'Rum: {name}';return
        self.feedback='Byt rum med pilarna före första skottet';self._render_key=None
    SOUND_HOLDOFF_S=.35

    def _play_chain_sounds(self,lines):
        """Things breaking in a chain reaction make their own crash (max two at once)."""
        if not self.sound_enabled or self._crash is None or self.phase!='result':return
        keys=[]
        for line in sorted(lines,key=lambda l:-l.sek):
            obj=self.manager.get(line.object_id) if line.object_id else None
            if obj is None or obj.metadata.get('sprite_kind') not in self.art.objects:continue
            part=self.art.objects[obj.metadata['sprite_kind']]['parts'].get(obj.part_id,{})
            key=material_key(obj.metadata.get('prop_kind'),obj.part_id,part.get('material'),True)
            if key not in keys:keys.append(key)
        for key in keys[:2]:
            sound=self._crash.get(key)
            if sound is not None:audio_peak_detector.play_feedback(sound,owner=self.owner,shot_id=int(self.active_shot or 0),cue='chain_'+key,holdoff_s=self.SOUND_HOLDOFF_S)
    READY_FLASH_S=1.5

    def _add_popups(self,lines,impact_xy):
        """Price tags rise from what broke and fade after ~1.4 s (shown once the reaction plays)."""
        now=time.monotonic()
        for i,line in enumerate(sorted(lines,key=lambda l:-l.sek)[:4]):
            xy=line.xy or impact_xy or (self.viewport.w/2,self.viewport.h/2)
            if i==0 and impact_xy is not None:xy=impact_xy
            self._popups.append(dict(text=f'+{fmt_sek(line.sek)}',item=line.item,xy=(float(xy[0]),float(xy[1])),t0=now+.12*i,big=line.sek>=1000))

    def _draw_popups(self,surf,now):
        alive=[]
        for pop in self._popups:
            age=now-pop['t0']
            if age>self.POPUP_S:continue
            alive.append(pop)
            if age<0:continue
            u=age/self.POPUP_S;alpha=int(255*min(1.,(1-u)/.35));scale=1.+.25*max(0.,1-age/.12)
            font=self._popup_fonts[1 if pop['big'] else 0]
            price=font.render(pop['text'],True,(255,226,90));name=self.font.render(pop['item'],True,(255,255,255))
            if scale!=1.:price=pygame.transform.smoothscale(price,(round(price.get_width()*scale),round(price.get_height()*scale)))
            x,y=pop['xy'];y-=24+60*u
            w=max(price.get_width(),name.get_width())+16;h=price.get_height()+name.get_height()+6
            box=pygame.Surface((w,h),pygame.SRCALPHA);box.fill((20,20,24,int(170*alpha/255)))
            box.blit(price,price.get_rect(midtop=(w//2,2)));box.blit(name,name.get_rect(midtop=(w//2,price.get_height()+3)))
            box.set_alpha(alpha)
            rect=box.get_rect(center=(round(x),round(y)));rect.clamp_ip(pygame.Rect(0,66,self.viewport.w,self.viewport.h-66))
            surf.blit(box,rect)
        self._popups=alive

    @property
    def _popup_fonts(self):
        fonts=getattr(self,'_popup_font_cache',None)
        if fonts is None:fonts=self._popup_font_cache=(_invoice_font(26,True),_invoice_font(34,True))
        return fonts

    def _render_invoices(self,surf):
        totals=[self.ledgers[i].total for i in range(self.players)];best=max(totals)
        margin=24;top=70;count=self.players;width=(self.viewport.w-margin*(count+1))//count
        title=self.big.render('KLART! Här är räkningen' if count==1 else f'KLART! Dyrast: Spelare {totals.index(best)+1}',True,(245,245,245))
        surf.blit(title,title.get_rect(center=(self.viewport.w//2,36)))
        for i in range(count):
            rect=pygame.Rect(margin+i*(width+margin),top,width,self.viewport.h-top-56)
            render_invoice(surf,rect,self.ledgers[i],f'Spelare {i+1}',f'{self.token or 0:04d}-{i+1}' if isinstance(self.token,int) else f'{i+1:04d}',winner=count>1 and totals[i]==best and best>0)
        hint=self.font.render('ENTER eller klick för ny runda · 1 / 2 spelare · ESC tillbaka',True,(210,215,215))
        surf.blit(hint,hint.get_rect(center=(self.viewport.w//2,self.viewport.h-26)))

    def render(self, screen):
        now = time.monotonic()
        hold_result = self.phase == 'result' and self.reaction_at is not None and now < self.reaction_at
        if (self.phase == 'waiting' or hold_result) and self._frozen is not None:
            screen.blit(self._frozen, self.viewport.topleft); return
        meshes=getattr(self.art,'_meshes',None)
        floor=self.COLOR_LEVELS[self._color%len(self.COLOR_LEVELS)][0]
        if meshes is not None and getattr(meshes,'camera_floor',floor)!=floor:
            meshes.camera_floor=floor;self._render_key=None
        effect_frame=None
        if self.phase=='ambient':effect_frame=int((now-self.phase_at)*BREAK_FPS)
        if self.phase=='result' and self.reaction_at is not None:
            if self._reaction_start_mono is None:self._reaction_start_mono=now
            effect_frame=int(max(0.0,now-self._reaction_start_mono)*BREAK_FPS)
            self._reaction_visible=True
        # Mesh physics follows actual presentation time. The 20fps integer is
        # only a legacy sprite/impact-animation index, not a 3D frame-rate cap.
        animation_key=now if effect_frame is not None and getattr(self.art,'room_spec',{}).get('camera') else effect_frame
        ready_age=now-self._live_mono if self.phase=='live' and self._live_mono is not None else None
        ready_frame=int(ready_age*30) if ready_age is not None and ready_age<self.READY_FLASH_S else -1
        key = (self.phase, self.token, self.players, self.shots_per_player, self.player, tuple(self.scores), tuple(self.used), self.feedback, animation_key,self.sound_enabled,ready_frame)
        if key == self._render_key and self._last_frame is not None:
            screen.blit(self._last_frame, self.viewport.topleft); return
        surf = pygame.Surface(self.viewport.size); surf.fill(BACKGROUND)
        if self.phase in ('intro', 'finished', 'unsupported'):
            title = 'PANG! • HA SÖNDER RUMMET' if self.phase == 'intro' else ('KLART! ' + ' / '.join(f'Spelare {i+1}: {self.scores[i]}' for i in range(self.players)))
            if self.phase == 'unsupported': title = self.feedback
            if self.phase=='finished' and self.items and self._forced_room is None:
                self.art.render(surf,self.items,self.broken_ids,effect_sides=self.effect_sides)
            else:
                preview=getattr(self,'_intro_preview',None)
                if preview is None:
                    from pathlib import Path
                    path=Path(__file__).resolve().parents[2]/'assets/props/home_furniture/pang_preview.png'
                    preview=pygame.transform.smoothscale(pygame.image.load(str(path)),self.viewport.size) if path.is_file() else self.art.background
                    self._intro_preview=preview
                surf.blit(preview,(0,0))
            shade=pygame.Surface(self.viewport.size,pygame.SRCALPHA);shade.fill((0,0,0,125));surf.blit(shade,(0,0))
            if self.phase=='finished' and getattr(self.art,'shared_props',False) and any(l.lines for l in self.ledgers[:self.players]):
                self._render_invoices(surf)
                self._last_frame=surf;self._render_key=key;screen.blit(surf,self.viewport.topleft);return
            lines=[('PANG!' if self.phase=='intro' else title,self.big,(245,245,245)),
                   (f'{self.shots_per_player} skott – gör så dyr skada som möjligt',self.font,(245,245,245)),
                   (f'{self.players} spelare · ENTER eller klick för att starta',self.font,(80,205,225))]
            if self.phase == 'unsupported' and self._glow_state.startswith('invalid_glow_context:'):
                lines = [(title, self.font, (245, 245, 245)),
                         ('G för vanligt läge · pilarna byter rum', self.font, (80, 205, 225))]
            if self._forced_room is not None:
                lines.append((f'Rum: {self.ROOM_SV.get(self._forced_room.get("template"),"?")}   (pilarna byter)',self.font,(245,225,120)))
            cy=self.viewport.h//2-65
            for i,(text,font,color) in enumerate(lines):
                rendered=font.render(text,True,color);surf.blit(rendered,rendered.get_rect(center=(self.viewport.w//2,cy+i*44)))
            hint=self.font.render('1 / 2 spelare   ·   pilar: rum   ·   − / + avstånd   ·   M ljud   ·   ESC tillbaka',True,(210,215,215))
            surf.blit(hint,hint.get_rect(center=(self.viewport.w//2,self.viewport.h-38)))
        else:
            self.art.render(surf,self.items,self.broken_ids,self._effect_ids if self.phase=='result' else (),effect_frame,self.effect_sides)
            if self.phase=='result' and effect_frame is not None:self._sync_destruction_goal()
            if self._popups and effect_frame is not None:
                if self._reaction_start_mono is not None:
                    for pop in self._popups:pop['t0']=max(pop['t0'],self._reaction_start_mono) if pop.get('wait',True) else pop['t0']
                    for pop in self._popups:pop['wait']=False
                self._draw_popups(surf,now)
            if self.phase=='result' and self._impact_xy is not None and effect_frame is not None and effect_frame<4:
                pygame.draw.circle(surf,(255,234,154),tuple(round(v) for v in self._impact_xy),10+5*effect_frame,3)
            status = 'SKJUT!' if self.phase == 'live' else ('SCANNAR…' if self.phase in ('ambient','settling') else self.feedback)
            states=self.entity_states()
            money=getattr(self.art,'shared_props',False)
            score=f'Skada: {fmt_sek(self.scores[self.player])}' if money else f'{self.scores[self.player]} p'
            header=f'PANG! P{self.player+1} • skott {self.used[self.player]}/{self.shots_per_player} • {score}'
            colors={'HIT':((35,140,80),(255,255,245)),'MISS':((235,165,45),INK),'UNKNOWN':((40,90,160),(255,255,245))}
            banner,text=colors.get(self.last_outcome,((192,196,190),INK)) if self.phase=='result' else ((192,196,190),INK)
            if ready_frame>=0:
                # "SKJUT!" flash, only in the HUD banner (never over targets while shots are accepted).
                u=min(1.,ready_age/self.READY_FLASH_S);k=max(0.,1.-u)**.7
                banner=tuple(round(a*k+b*(1-k)) for a,b in zip((40,175,75),banner));text=(255,255,255) if k>.35 else text
            pygame.draw.rect(surf,banner,(0,0,self.viewport.w,64))
            if ready_frame>=0 and k>.02:
                big=self._popup_fonts[1];label=big.render('SKJUT!',True,(255,255,255));label.set_alpha(round(255*min(1.,k*1.6)))
                surf.blit(label,label.get_rect(center=(self.viewport.w//2,32)))
            if self._uses_glow() and self.phase=='settling':status='VISA MÅLEN – '+{'show_targets':'titta på målen','ready':'referens klar','measuring':'mäter','no_frames':'kamerabilder saknas'}.get(self._glow_state,'väntar på stabil mätbild')
            if self.art.rooms and self.phase!='result':status+=' • '+self.ROOM_SV.get(self.art.room_template,self.art.room_template)
            if getattr(self.art,'shared_props',False) and self.phase!='result':status+=f' • {"skala " if self.art.room_spec.get("camera") else ""}{self.art.distance_m:g} m'
            if self.phase=='live' and self.last_outcome:status+=' • senast '+{'HIT':'TRÄFF','MISS':'MISS','UNKNOWN':'OSÄKERT'}[self.last_outcome]
            surf.blit(self.font.render(header,True,text),(18,4))
            surf.blit(self.font.render(status,True,text),(18,24))
            counts=f'{len(self.items)} saker i rummet'
            if self.phase!='result':surf.blit(self.font.render(counts,True,text),(self.viewport.w-310,44))
            sound_label='M: ljud på' if self.sound_enabled else 'M: tyst'
            if self._last_damage is not None:surf.blit(self.font.render(f'Senast: {self._last_damage.item} {fmt_sek(self._last_damage.sek)}',True,text),(18,44))
            surf.blit(self.font.render(sound_label,True,text),(self.viewport.w-116,4))
            light_label='L: ljus '+self.LIGHT_LEVELS[self._light%len(self.LIGHT_LEVELS)][1]
            surf.blit(self.font.render(light_label,True,text),(self.viewport.w-116-max(0,self.font.size(light_label)[0]-100),24))
            color_label='K: färg '+self.COLOR_LEVELS[self._color%len(self.COLOR_LEVELS)][1]
            surf.blit(self.font.render(color_label,True,text),(self.viewport.w-116-max(0,self.font.size(color_label)[0]-100),44))
        self._last_frame = surf
        self._render_key = key
        screen.blit(surf,self.viewport.topleft)


def _invoice_font(size,bold=False):
    try:return pygame.font.SysFont('dejavusans,liberationsans,arial',size,bold=bold)
    except Exception:return pygame.font.Font(None,size+6)


def render_invoice(surf,rect,ledger,customer,number,winner=False):
    """A paper 'fakturaspecifikation' for one player's damage (game presentation only)."""
    paper=(250,248,240);ink=(30,32,34);soft=(110,112,110);red=(170,30,30)
    small=_invoice_font(max(12,rect.w//42));body=_invoice_font(max(14,rect.w//34));big=_invoice_font(max(18,rect.w//22),True)
    line_h=body.get_height()+3;head_h=big.get_height()+2*small.get_height()+30;foot_h=small.get_height()+big.get_height()+24
    rows=invoice_rows(ledger,limit=max(4,(rect.h-head_h-foot_h-30)//line_h))
    rect=pygame.Rect(rect.x,rect.y,rect.w,min(rect.h,head_h+len(rows)*line_h+foot_h+30))  # paper fits its rows
    pygame.draw.rect(surf,(0,0,0),rect.move(6,6),border_radius=6);pygame.draw.rect(surf,paper,rect,border_radius=6)
    x=rect.x+rect.w//18;w=rect.w-2*(rect.w//18);y=rect.y+14
    surf.blit(big.render('FAKTURA',True,ink),(x,y))
    right=small.render(f'Nr {number}  ·  Förfallodag: 30 dagar',True,soft);surf.blit(right,(x+w-right.get_width(),y+6))
    y+=big.get_height()+2;surf.blit(small.render(f'Skadespecifikation · Kund: {customer} · PANG! Skadeservice AB',True,soft),(x,y))
    y+=small.get_height()+8;pygame.draw.line(surf,ink,(x,y),(x+w,y),2);y+=6
    cols=(x,x+int(w*.58),x+int(w*.78));surf.blit(small.render('Benämning',True,soft),(cols[0],y));surf.blit(small.render('Åtgärd',True,soft),(cols[1],y))
    amount=small.render('Belopp',True,soft);surf.blit(amount,(x+w-amount.get_width(),y));y+=small.get_height()+4
    for item,action,count,sek in rows:
        name=item if count==1 else f'{item} ×{count}'
        while body.size(name)[0]>cols[1]-cols[0]-8 and len(name)>4:name=name[:-2]
        surf.blit(body.render(name,True,ink),(cols[0],y));surf.blit(small.render(action,True,soft),(cols[1],y+2))
        value=body.render(fmt_sek(sek),True,ink);surf.blit(value,(x+w-value.get_width(),y));y+=line_h
    y+=4;pygame.draw.line(surf,ink,(x,y),(x+w,y),1);y+=6
    total=ledger.total;vat=round(total*.2)
    for label,value,font,color in (('varav moms 25 %',fmt_sek(vat),small,soft),('ATT BETALA',fmt_sek(total),big,red if winner else ink)):
        a=font.render(label,True,color);b=font.render(value,True,color);surf.blit(a,(x,y));surf.blit(b,(x+w-b.get_width(),y));y+=font.get_height()+2
    if winner:
        # Rubber stamp between the label and the amount, clear of the rows above.
        stamp=pygame.transform.rotate(big.render('DYRAST!',True,red),10)
        surf.blit(stamp,stamp.get_rect(center=(x+w//2,y-big.get_height()//2-2)))


def create_game(game_root, viewport):
    return LightTargetsGame(game_root, viewport)


def _audit_enabled() -> bool:
    try:
        from src.engine.board_audit import enabled
        return enabled()
    except Exception:
        return False
