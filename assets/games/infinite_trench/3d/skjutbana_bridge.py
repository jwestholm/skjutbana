"""IPC bridge: Skjutbanan audio peaks -> MANUELL shot trigger.

Never creates physical coordinates. Never queues shots during MARKERA.

Shot freeze with rewind (Skyttegraven auto-detect plan, step 1, 2026-11-29):
the bridge keeps ~0.9 s of finished 3D pictures (GPU textures) together with
the FrozenEnemyFrame and camera pose that produced each one. On SHOT a short
bullet-time starts (Jimmy: "fienden blir lite rädd och stannar till" is more
natural than a teleport): for `HOLD_S` both picture and game logic stand still,
and the window shows the picture that was on the screen `REWIND_S` before the
shot - what the camera's PRE frames saw - so the camera sees the same picture
before and after the shot and only the hole differs. Then the game continues
from its state at the shot. The freeze is timed and independent of MARKERA
(the manual verdict stays only until automatic detection replaces it). That picture's FrozenEnemyFrame becomes the shot frame, and one JSON
line (shot time, camera pose, enemy screen silhouettes) goes to the shot log.
SKYTTEGRAV_SHOT_FREEZE=0 restores the old behaviour (live picture).
"""
from __future__ import annotations

import json
import math
import os
import queue
import sys
import threading
import time

from trench_3d_test import Trench
from hud_overlay import HudOverlay, flash_growth, flash_level, flash_regions, flash_total_s, FLASH_ENABLED, FLASH_DELAY_S, FLASH_RAMP_S, FLASH_FULL_S, FLASH_FADE_S

FREEZE_ENABLED = os.environ.get("SKYTTEGRAV_SHOT_FREEZE", "1") != "0"
REWIND_S = float(os.environ.get("SKYTTEGRAV_REWIND_S", "0.28"))  # same as Balloons hit_freeze
# Who decides HIT/MISS after the freeze (2026-11-29):
#   camera (default) - Skjutbana finds the new hole through the camera under the muzzle flash and sends its game
#                      XY ("DETECT x y score shot"); resolved here against the frozen shot frame.
#   click            - debug without the projector: the mouse test shot's known point instead of the camera.
#   manual           - the old operator keys SPACE = TRÄFF, M = BOM.
DESKTOP_PREVIEW = os.environ.get('SKYTTEGRAV_DESKTOP_PREVIEW') == '1'
VERDICT = os.environ.get("SKYTTEGRAV_VERDICT", "click" if DESKTOP_PREVIEW else "camera")
DETECT_TIMEOUT_S = 2.5     # after the freeze; no camera answer -> BOM (logged as timeout)
# Play-test without a gun (automation only, default off): a left click in the 3D window asks
# Skjutbana for a projected test shot at that point (synthetic hole + synthetic audio peak through
# the normal live path, src/engine/test_shots.py). Window pixels are game coordinates.
MOUSE_TESTSHOT = os.environ.get("SKYTTEGRAV_MOUSE_TESTSHOT", "") == "1"
HOLD_S = float(os.environ.get("SKYTTEGRAV_HOLD_S", "0.75"))     # bullet-time length (covers the muzzle flash)
RING_S = 0.9            # history kept
RING_STEP_S = 0.030     # store at most ~33 pictures/s (VRAM: 30 x 8 MB at 1080p)
RING_SLOTS = 32


class ShotFreeze:
    """Fixed pool of GPU textures; one entry per stored presented picture."""

    def __init__(self, ctx):
        self.ctx = ctx
        self.size = None
        self.slots = []          # [texture, framebuffer]
        self.entries = []        # dicts: ts, slot, frame, eye
        self.next_slot = 0
        self.last_store = 0.0
        self.frozen = None       # entry shown during the bullet-time
        self.until = 0.0
        self.started = 0.0
        self.flash = []          # glow discs for this freeze

    def _ensure(self, w, h):
        if self.size == (w, h):
            return
        self.release()
        self.size = (w, h)
        for _ in range(RING_SLOTS):
            tex = self.ctx.texture((w, h), 4)
            self.slots.append((tex, self.ctx.framebuffer(color_attachments=[tex])))

    def store(self, w, h, frame, eye):
        now = time.monotonic()
        if self.frozen is not None or frame is None or now - self.last_store < RING_STEP_S:
            return
        self._ensure(w, h)
        slot = self.next_slot
        self.next_slot = (slot + 1) % RING_SLOTS
        self.entries = [e for e in self.entries if e["slot"] != slot and e["ts"] >= now - RING_S]
        self.ctx.copy_framebuffer(self.slots[slot][1], self.ctx.screen)
        self.entries.append(dict(ts=now, slot=slot, frame=frame,
                                 eye=tuple(float(v) for v in eye)))
        self.last_store = now

    def entry_at(self, t):
        if not self.entries:
            return None
        older = [e for e in self.entries if e["ts"] <= t]
        return older[-1] if older else self.entries[0]

    @property
    def active(self):
        if self.frozen is not None and time.monotonic() >= self.until:
            self.frozen = None
        return self.frozen is not None

    def draw_frozen(self):
        if self.frozen is None or self.size is None:
            return False
        self.ctx.copy_framebuffer(self.ctx.screen, self.slots[self.frozen["slot"]][1])
        return True

    def release(self):
        for tex, fbo in self.slots:
            fbo.release()
            tex.release()
        self.slots, self.entries, self.size, self.frozen = [], [], None, None


def enemy_silhouettes(frame):
    """Project the frame's hit spheres to screen circles (top-left pixels)."""
    import numpy as np
    mat = np.asarray(frame.view_projection, dtype="f8")
    f = 1.0 / math.tan(math.radians(80.0) / 2)  # CAMERA_VERTICAL_FOV
    out = {}
    for enemy_id, part, center, radius in frame.hit_spheres:
        clip = mat @ np.array([center[0], center[1], center[2], 1.0])
        if clip[3] <= 1e-3:
            continue
        x = (clip[0] / clip[3] * 0.5 + 0.5) * frame.width
        y = (0.5 - clip[1] / clip[3] * 0.5) * frame.height
        r = radius * f * frame.height * 0.5 / clip[3]
        out.setdefault(str(enemy_id), []).append(
            dict(part=part, x=round(float(x), 1), y=round(float(y), 1), r=round(float(r), 1)))
    return out


class SkjutbanaTrench(Trench):
    def __init__(self):
        super().__init__()

        self.external_shots = queue.Queue(maxsize=1)
        self.external_exit = threading.Event()
        self.shot_freeze = ShotFreeze(self.ctx) if FREEZE_ENABLED else None
        self.shot_log_path = os.environ.get("SKYTTEGRAV_SHOT_LOG") or None
        self.shot_count = 0
        self.mode_label = {"camera": "KAMERA", "click": "TEST-KLICK"}.get(VERDICT)   # None = MANUELL keys
        if DESKTOP_PREVIEW:self.mode_label='SKÄRM'
        self.hud = HudOverlay(self.ctx)
        self.test_holes = []     # window px; from Skjutbana testShot (automation only)
        self._reference_epoch = 0
        self._reference_ready = VERDICT != 'camera'
        self._verdict_frame = None

        if not self.set_manual_mode(not DESKTOP_PREVIEW):
            raise RuntimeError("Kunde inte aktivera MANUELL")

        if VERDICT == 'camera' and not DESKTOP_PREVIEW:
            self._need_reference('game_start')

        threading.Thread(
            target=self._read_commands,
            name="skjutbana-shot-input",
            daemon=True,
        ).start()

        print(f"[BRIDGE] MANUELL + SHOT_ONLY aktiv; shot_freeze={'PÅ' if FREEZE_ENABLED else 'AV'} "
              f"rewind_s={REWIND_S} hold_s={HOLD_S} verdict={VERDICT} mouse_testshot={MOUSE_TESTSHOT} log={self.shot_log_path}", flush=True)

    def _read_commands(self):
        for line in sys.stdin:
            message = line.strip()

            if message == "QUIT":
                self.external_exit.set()
                return

            if message.startswith("REFLASH"):
                self._reference_requested = True  # handled by the game thread
                continue

            if message.startswith('REFERENCE_READY '):
                try:
                    self._reference_ack = int(message.split()[1])
                except (ValueError, IndexError):
                    pass
                continue

            if message.startswith("DETECT "):
                parts = message.split()
                try:
                    xy = None if parts[1] == "NONE" else (float(parts[1]), float(parts[2]))
                    self.detect_msg = (float(parts[4]), xy, float(parts[3]) if xy else None)
                except (ValueError, IndexError):
                    pass
                continue

            if message.startswith("HOLES"):
                holes = []
                for item in message[5:].split():
                    try:
                        x, y = item.split(":")
                        holes.append((float(x), float(y)))
                    except ValueError:
                        pass
                self.test_holes = holes
                continue

            if not message.startswith("SHOT "):
                continue

            try:
                triggered_at = float(message.split()[1])
            except (ValueError, IndexError):
                continue

            # Reject old IPC messages and all events received
            # while waiting for manual adjudication.
            if time.monotonic() - triggered_at > 0.5:
                continue
            if self.demo_pending or not self.demo_shot_ready:
                continue
            if VERDICT == 'camera' and not self._reference_ready:
                continue
            if not self.demo_mode or not self.running:
                continue

            try:
                self.external_shots.put_nowait(triggered_at)
            except queue.Full:
                pass

        self.external_exit.set()

    # Called by Trench._draw_game before status text and flip.
    def before_present(self, w, h, eye):
        if self.shot_freeze is not None:
            self.shot_freeze.store(w, h, self.last_enemy_frame, eye)
        self.hud.draw_holes(self.test_holes, w, h)       # after the store: holes are drawn fresh every frame
        if MOUSE_TESTSHOT and self.last_enemy_frame is not None and time.monotonic() > getattr(self, "_aim_dump_at", 0):
            # test automation only: where the enemies are on screen right now (to aim projected test shots)
            self._aim_dump_at = time.monotonic() + 0.1
            try:
                tmp = "/tmp/skyttegrav_enemies_now.json.tmp"
                with open(tmp, "w") as fh:
                    json.dump(dict(t=time.monotonic(), enemies=enemy_silhouettes(self.last_enemy_frame)), fh)
                os.replace(tmp, "/tmp/skyttegrav_enemies_now.json")
            except OSError:
                pass

    def _draw_game(self):
        sf = self.shot_freeze
        if sf is None or not sf.active:
            if getattr(self, "cursor_hidden", False):
                import pygame
                pygame.mouse.set_visible(True)      # flash over, shot registered: test crosshair back
                self.cursor_hidden = False
            return super()._draw_game()
        import pygame
        ww, hh = pygame.display.get_surface().get_size()
        if (ww, hh) != sf.size or not sf.draw_frozen():
            sf.frozen = None
            return super()._draw_game()
        age = time.monotonic() - sf.started
        if getattr(sf, "scan", False):
            self.hud.draw_scan(age, ww, hh)              # reference read of the board
        else:
            self.hud.draw_flame(age, ww, hh, seed=1.3)   # same flame every shot: it cancels in the camera reference
        # Same status card as the live picture before the shot (the frozen texture has none), so the camera
        # sees an identical picture; measured 2026-11-29: the MARKERA card was the only PRE/frozen difference.
        from trench_3d_test import SEED
        label = getattr(self, "mode_label", None) or "MANUELL"
        self.death_screen.draw_status((label + " | B = läge | S = ny bana | seed " + str(SEED),), ww, hh)
        self.hud.draw_holes(self.test_holes, ww, hh)
        pygame.display.flip()
        # No _manual_frame_presented(): the shot frame stays the rewound one.

    def _update_game(self, dt):
        # Bullet-time: game time stands still; the run loop's dt restarts from
        # the real clock, so the game resumes from its state at the shot.
        if VERDICT == 'camera' and not self._reference_ready and self.arcade.alive:
            self.last_dt = 0.0  # no enemy attack while startup/restart reference is pending
            return None
        if self.shot_freeze is not None and self.shot_freeze.active:
            self.last_dt = 0.0
            return None
        return super()._update_game(dt)

    def _freeze_for_shot(self, triggered_at):
        """Choose the rewound picture and make its pose the presented frame."""
        sf = self.shot_freeze
        if sf is None:
            return None
        entry = sf.entry_at(triggered_at - REWIND_S)
        if entry is None:
            return None
        self.demo_presented_frame = entry["frame"]
        self.demo_presented_eye = entry["eye"]
        return entry

    def _log_shot(self, triggered_at, entry, accepted):
        self.shot_count += 1
        now = time.monotonic()
        rec = dict(shot=self.shot_count, shot_monotonic=round(triggered_at, 4),
                   bridge_lag_ms=round((now - triggered_at) * 1000, 1), accepted=bool(accepted),
                   rewind_s=REWIND_S, hold_s=HOLD_S, freeze=entry is not None, targets=list(getattr(self, "demo_targets", ())))
        if entry is not None:
            fr = entry["frame"]
            rec.update(frame_monotonic=round(entry["ts"], 4),
                       frame_age_ms=round((triggered_at - entry["ts"]) * 1000, 1),
                       width=fr.width, height=fr.height, route_m=round(fr.route_m, 3),
                       eye=[round(v, 4) for v in entry["eye"]],
                       view_projection=[[round(v, 6) for v in row] for row in fr.view_projection],
                       enemies=enemy_silhouettes(fr))
            from field_props import projected_prop_regions
            rec['props']=projected_prop_regions(fr)
            sf = self.shot_freeze
            if sf is not None and sf.frozen is entry:
                t0 = sf.started
                rec.update(freeze_start_monotonic=round(t0, 4), freeze_end_monotonic=round(sf.until, 4),
                           flash=dict(enabled=FLASH_ENABLED, regions=sf.flash,
                                      ramp_start=round(t0 + FLASH_DELAY_S, 4),
                                      full_start=round(t0 + FLASH_DELAY_S + FLASH_RAMP_S, 4),
                                      fade_start=round(t0 + FLASH_DELAY_S + FLASH_RAMP_S + FLASH_FULL_S, 4),
                                      end=round(t0 + flash_total_s(), 4)))
        if (accepted and entry is not None and self.shot_log_path
                and os.environ.get('SKYTTEGRAV_LENIENT_CHANGE') == '1'):
            try:
                import hashlib
                from pathlib import Path
                import numpy as np
                import cv2
                w, h = self.shot_freeze.size
                raw = self.shot_freeze.slots[entry['slot']][1].read(components=3, alignment=1)
                rgb = np.frombuffer(raw, np.uint8).reshape(h, w, 3)[::-1]
                ok, encoded = cv2.imencode('.png', rgb[:, :, ::-1])
                if not ok:
                    raise ValueError('render PNG encoding failed')
                data = encoded.tobytes()
                digest = hashlib.sha256(data).hexdigest()
                directory = Path(str(self.shot_log_path) + '.renders')
                directory.mkdir(parents=True, exist_ok=True)
                path = directory / (digest + '.png')
                try:
                    with path.open('xb') as fh:
                        fh.write(data)
                except FileExistsError:
                    pass
                rec['clean_render'] = dict(path=str(path.resolve()), sha256=digest,
                    frame_monotonic=rec['frame_monotonic'], kind='frozen_rgb_before_hud_v1')
            except Exception as exc:
                rec['clean_render_error'] = str(exc)
        rec["holes"] = [list(h) for h in self.test_holes]
        print(f"[BRIDGE] SHOT {self.shot_count} freeze={rec['freeze']} "
              f"age_ms={rec.get('frame_age_ms')} lag_ms={rec['bridge_lag_ms']} "
              f"targets={rec['targets']} enemies={list(rec.get('enemies', {}))}", flush=True)
        if self.shot_log_path:
            try:
                with open(self.shot_log_path, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(rec) + "\n")
            except OSError as exc:
                print(f"[BRIDGE] shot log failed: {exc}", flush=True)

    def _request_test_shot(self, x, y):
        try:
            import importlib.util
            from pathlib import Path
            path = Path(__file__).resolve().parents[4] / "src/engine/communication/tcp_network_handler.py"
            spec = importlib.util.spec_from_file_location("skjutbana_tcp_client", path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            reply = mod.send_command("testShot", {"mode": "xy", "x": float(x), "y": float(y)})
            print(f"[BRIDGE] mouse testShot ({x},{y}) -> {reply.get('success')}", flush=True)
        except Exception as exc:
            print(f"[BRIDGE] mouse testShot failed: {type(exc).__name__}: {exc}", flush=True)

    def _frozen_lookup(self, x, y, frame):
        """Like EnemyDirector.resolve_frozen_hit (nearest hit sphere, then mesh occlusion) but without side
        effects: the verdict itself goes through decide_demo_shot, which eliminates the enemy."""
        from enemy_system import ray_from_screen, ray_sphere
        self._lookup_reason = 'outside_frozen_spheres'
        origin, direction = ray_from_screen(x, y, frame.width, frame.height, frame.view_projection)
        nearest = None
        for enemy_id, part, point, r in frame.hit_spheres:
            agent = self.enemies.active.get(enemy_id)
            if agent is None or agent.dead:
                continue
            t = ray_sphere(origin, direction, point, r)
            if t is None or t > 150:
                continue
            if nearest is None or t < nearest[0]:
                nearest = (t, agent, part)
        if nearest is None:
            return None
        t, agent, part = nearest
        if self._enemy_shot_occluded(agent, t, origin, direction, route_at_shot=frame.route_m,
                                     enemy_route_at_shot=dict(frame.actor_routes).get(agent.spec.enemy_id),
                                     meshes_at_shot=getattr(frame, "world_shot_meshes", None)):
            self._lookup_reason = 'occluded'
            return None
        self._lookup_reason = 'hit'
        return (agent.spec.enemy_id, part)

    def _verdict(self, xy, source, score=None):
        """Resolve a game XY (camera-found hole, or the debug click) against the frozen shot frame -> TRÄFF/BOM."""
        click = getattr(self, "last_click", None)
        if click is not None and abs(click[2] - getattr(self, "last_shot_at", 0.0)) > 1.5:
            click = None
        # Normal rendering resumes after the light and overwrites
        # demo_presented_frame. Resolve against the immutable accepted snapshot.
        frame = self._verdict_frame
        self._lookup_reason = 'no_hole' if xy is None else 'no_shot_frame'
        hit = self._frozen_lookup(xy[0], xy[1], frame) if (xy is not None and frame is not None) else None
        if hit and hit[0] in self.enemies.active:
            self.demo_targets = (hit[0],)
            self.demo_target_agent = self.enemies.active[hit[0]]
        ok = self.decide_demo_shot(bool(hit))
        prop_hit=None;prop_obj=None
        props=getattr(self,'field_props',None)
        if ok and not hit and props is not None and xy is not None and frame is not None:
            from enemy_system import ray_from_screen
            origin,direction=ray_from_screen(xy[0],xy[1],frame.width,frame.height,frame.view_projection)
            # The accepted XY and immutable shot frame are unchanged. Damage
            # releases only after decide_demo_shot closed its protected window.
            obj=props.hit(xy[0],xy[1],frame,origin,direction)
            if obj is not None:
                prop_obj=obj
                prop_hit=dict(instance_id=obj.entity_id,part_id=obj.part_id,kind=obj.metadata['prop_kind'],state=obj.state)
                self.hit_notification='TRÄFF: '+obj.metadata['prop_kind'].replace('_',' ').upper()
        self.last_click = None
        self.detect_msg = None
        self._verdict_frame = None
        rec = dict(verdict="TRÄFF" if hit else "BOM", hit=list(hit) if hit else None, source=source,
                   xy=[round(v, 1) for v in xy] if xy else None, score=score,
                   test_click=[round(v, 1) for v in click[:2]] if click else None,
                   shot_monotonic=round(getattr(self, "last_shot_at", 0.0), 4), ok=ok,
                   lookup_reason=self._lookup_reason,
                   frame_monotonic=getattr(self, '_verdict_frame_ts', None))
        if prop_hit is not None:rec['prop_hit']=prop_hit
        from field_props import scene_shot_outcome
        self.last_scene_shot=scene_shot_outcome(frame,xy,source,enemy=hit,prop=prop_obj)
        rec['scene_hit']=self.last_scene_shot
        if xy is not None and click is not None:
            rec["click_error_px"] = round(math.hypot(xy[0] - click[0], xy[1] - click[1]), 1)
        print("[BRIDGE] VERDICT " + json.dumps(rec, ensure_ascii=False), flush=True)
        if self.shot_log_path:
            try:
                with open(self.shot_log_path, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            except OSError:
                pass

    def _control(self, kind, **fields):
        print('[SKYTTEGRAV-CONTROL] ' + json.dumps(dict(kind=kind, epoch=self._reference_epoch, **fields)),
              flush=True)

    def _need_reference(self, reason):
        self._reference_epoch += 1
        self._reference_ready = False
        self._reference_ack = None
        self.reflash_request = time.monotonic()
        self._reference_not_before = self.reflash_request + 0.35
        self.detect_msg = None
        self.mode_label = 'REFERENS - VÄNTA'
        self._control('reference_needed', reason=reason)

    def restart_world(self, new_seed=None):
        result = super().restart_world(new_seed)
        if result and VERDICT == 'camera' and hasattr(self, 'shot_freeze'):
            self._verdict_frame = None
            sf = self.shot_freeze
            if sf is not None:
                sf.frozen = None
                sf.entries.clear()  # never use a death/previous-world texture
                sf.last_store = 0.0
            while not self.external_shots.empty():
                try:
                    self.external_shots.get_nowait()
                except queue.Empty:
                    break
            self._need_reference('restart')
        return result

    def _step_reflash(self):
        """Reference flash for the camera (no shot): freeze on the current picture and show the muzzle light."""
        req = getattr(self, "reflash_request", None)
        sf = self.shot_freeze
        if (req is None or sf is None or sf.active or self.demo_pending
                or not self.arcade.alive or self.paused or not self.demo_shot_ready
                or time.monotonic() < getattr(self, '_reference_not_before', 0.0)):
            return
        entry = sf.entry_at(time.monotonic())
        if entry is None:
            return
        self.reflash_request = None
        import pygame
        sf.frozen = entry
        sf.started = time.monotonic()
        from hud_overlay import SCAN_S
        sf.until = sf.started + SCAN_S + 0.10           # reference = scan top -> bottom (Jimmy 2026-11-29)
        sf.flash = []
        sf.scan = True
        pygame.mouse.set_visible(False)
        self.cursor_hidden = True
        print(f"[BRIDGE] REFLASH lag_ms={(sf.started - req) * 1000:.0f}", flush=True)
        self._control('reference_started', monotonic=sf.started)

    def _step_verdict(self):
        if not self.demo_pending or (self.shot_freeze is not None and self.shot_freeze.active):
            return
        if VERDICT == "click":
            click = getattr(self, "last_click", None)
            self._verdict(click[:2] if click else None, "click")
        elif VERDICT == "camera":
            msg = getattr(self, "detect_msg", None)
            if msg is not None and abs(msg[0] - getattr(self, "last_shot_at", 0.0)) < 0.3:
                self._verdict(msg[1], "camera" if msg[1] else "camera_no_hole", msg[2])
            elif time.monotonic() > getattr(self, "last_shot_at", 0.0) + HOLD_S + DETECT_TIMEOUT_S:
                self._verdict(None, "camera_timeout")

    def handle(self):
        if MOUSE_TESTSHOT:
            import pygame
            for ev in pygame.event.get(pygame.MOUSEBUTTONDOWN):
                if ev.button == 1 and not self.demo_pending:
                    self.last_click = (float(ev.pos[0]), float(ev.pos[1]), time.monotonic())
                    threading.Thread(target=self._request_test_shot, args=ev.pos, daemon=True).start()
        super().handle()

        if self.external_exit.is_set():
            self.running = False
            self._manual_cancel()
            return

        if not self.running:
            return

        if getattr(self, '_reference_requested', False) and not self.demo_pending:
            self._reference_requested = False
            self._need_reference('requested')
        if getattr(self, '_reference_ack', None) == self._reference_epoch:
            self._reference_ack = None
            self._reference_ready = True
            self.mode_label = 'KAMERA'
            self._control('reference_ready')

        self._step_verdict()
        self._step_reflash()

        # Maximum one trigger per game frame.
        # Discard stale triggers; never replay after SPACE/M.
        try:
            triggered_at = self.external_shots.get_nowait()
        except queue.Empty:
            return

        if time.monotonic() - triggered_at > 0.5:
            return

        if self.demo_mode and not self.demo_pending and (VERDICT != 'camera' or self._reference_ready):
            self.last_shot_at = triggered_at
            entry = self._freeze_for_shot(triggered_at)
            accepted = self.begin_demo_shot()
            if accepted:
                self._verdict_frame = self.demo_presented_frame
                self._verdict_frame_ts = entry['ts'] if entry is not None else None
            if accepted and entry is not None:
                sf = self.shot_freeze
                sf.frozen = entry
                sf.scan = False
                sf.started = time.monotonic()
                sf.until = sf.started + max(HOLD_S, flash_total_s() + 0.05 if FLASH_ENABLED else 0.0)
                fr = entry["frame"]
                sf.flash = flash_regions(enemy_silhouettes(fr), fr.width, fr.height)
                import pygame
                pygame.mouse.set_visible(False)         # the test crosshair must not look like a hole to the camera
                self.cursor_hidden = True
            self._log_shot(triggered_at, entry if accepted else None, accepted)
            if accepted:
                self._control('shot_accepted', monotonic=triggered_at)
                print("[BRIDGE] SHOT_ONLY -> MARKERA", flush=True)

    def run(self):
        try:
            super().run()
        finally:
            for obj in (self.shot_freeze, self.hud):
                try:
                    if obj is not None:
                        obj.release()
                except Exception:
                    pass


if __name__ == "__main__":
    SkjutbanaTrench().run()
