"""Skjutbanan adapter for the standalone ModernGL trench game.

Microphone trigger -> shot freeze + muzzle flash in the 3D game; the new hole is found through the CAMERA
(infinite_trench_holes.py) and its game XY is sent to the 3D game, which resolves it against its frozen shot frame
(2026-11-29).  SKYTTEGRAV_VERDICT=click (debug without the projector) or manual keeps the old adjudication.
"""
from __future__ import annotations

import json
import math
import os
import queue
import subprocess
import threading
import sys
import tempfile
import time
from pathlib import Path

import pygame

from src.engine.audio.audio_peak_detector import audio_peak_detector
from src.engine.scene import SceneSwitch


class InfiniteTrenchGame:
    shot_input_mode = "SHOT_ONLY"
    wants_hit_scanning = False
    wants_mouse_simulated_hits = False

    def __init__(self, game_root, viewport):
        from src.engine.display_guard import desktop_preview
        self.desktop_preview=desktop_preview is True
        self.game_dir = (Path(game_root) / "3d").resolve()
        self.viewport = viewport.copy()
        self.process = None
        self.font = None
        self.log_path = None
        self._sent_holes = None
        from content.games.infinite_trench_holes import FlashHoleFinder
        self.hole_finder = FlashHoleFinder(self.viewport.width, self.viewport.height)
        self._detect_queue = []          # shot times (monotonic) waiting for the lit window to pass
        self._detect_thread = None
        self._detect_result = None
        self._bridge_events = queue.Queue(maxsize=64)
        self._bridge_reader = None
        self._reference_epoch = -1
        self._reference_ready = os.environ.get('SKYTTEGRAV_VERDICT', 'camera') != 'camera'
        self._pending_truth = {}
        self._bridge_protocol_error = False

    def on_enter(self):
        script = self.game_dir / "skjutbana_bridge.py"
        if not script.is_file():
            raise FileNotFoundError(script)
        self.font = pygame.font.Font(None, 27)
        audio_peak_detector.subscribe(self._on_audio_peak)
        # A new game = a patched board: projected test holes from an earlier game are removed (2026-11-29).
        try:
            from src.engine.test_shots import test_shots
            test_shots.clear_holes()
        except Exception:
            pass
        self.hole_finder.reset()
        self._detect_queue.clear()
        # Calibrate like at app start BEFORE the 3D window covers the markers (Jimmy 2026-11-29); the 3D process
        # starts when the calibration is done (or after a timeout / when auto-calibration is disabled).
        self._launch_deadline = time.monotonic() + 12.0
        self._launch_pending = True
        try:
            from src.engine.startup_calibration import auto_calibration
            if auto_calibration.enabled() and not self.desktop_preview:
                auto_calibration.request("game_start", delay_s=0.3)
                print("[SKYTTEGRAV] kalibrerar före 3D-start", flush=True)
        except Exception as exc:
            print(f"[SKYTTEGRAV] kalibrering ej startad: {exc!r}", flush=True)

    def _calibration_idle(self):
        try:
            from src.engine.startup_calibration import auto_calibration
            return auto_calibration.pending_reason is None
        except Exception:
            return True

    def _launch(self):
        self._launch_pending = False
        if not self.desktop_preview:threading.Thread(target=self.hole_finder.prepare, name="skyttegrav-area", daemon=True).start()
        self._launched_at = time.monotonic()
        self._reference_done = False
        script = self.game_dir / "skjutbana_bridge.py"
        log_dir = Path("/data/skjutbana")
        if not log_dir.is_dir() or not os.access(log_dir, os.W_OK):
            log_dir = Path(tempfile.gettempdir())

        self.log_path = log_dir / "skyttegrav_3d_bridge.log"
        logfile = open(self.log_path, "w", encoding="utf-8")

        # Open the 3D window where the Skjutbana window is (the projector), not where SDL puts
        # a new window by default (the operator's primary monitor) - bug test 2026-11-25.
        env = os.environ.copy()
        if self.desktop_preview:env['SKYTTEGRAV_DESKTOP_PREVIEW']='1'
        # Shot-freeze frame log (Skyttegraven auto-detect plan, step 1).
        env.setdefault("SKYTTEGRAV_SHOT_LOG", str(log_dir / "skyttegrav_shots.jsonl"))
        self.shot_log_path = env["SKYTTEGRAV_SHOT_LOG"]
        try:
            from pygame._sdl2.video import Window
            from src.engine.display_window import display_window
            x, y = display_window().position
            env["SDL_VIDEO_WINDOW_POS"] = f"{int(x)},{int(y)}"
            # Exactly the calibrated game viewport every other Skjutbana game draws in (2026-11-29): same size and
            # place on the board, so 3D window pixels are game coordinates and the board calibration applies.
            vp = self.viewport
            env["SKYTTEGRAV_WINDOW"] = f"{int(x) + vp.left},{int(y) + vp.top},{vp.width},{vp.height}"
        except Exception:
            pass

        try:
            self.process = subprocess.Popen(
                [sys.executable, "-u", str(script)],
                cwd=str(self.game_dir),
                env=env,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                bufsize=0,
                start_new_session=True,
            )
        except BaseException:
            logfile.close()
            raise

        process = self.process
        def read_bridge():
            # Existing stdout also carries explicit timing/ownership replies.
            # The reader never mutates the finder or scene; update owns those.
            try:
                for raw in process.stdout:
                    line = raw.decode('utf-8', errors='replace')
                    logfile.write(line)
                    logfile.flush()
                    if line.startswith('[SKYTTEGRAV-CONTROL] '):
                        try:
                            self._bridge_events.put_nowait(json.loads(line.split('] ', 1)[1]))
                        except (ValueError, queue.Full):
                            self._bridge_protocol_error = True
            finally:
                self._bridge_protocol_error = True
                process.stdout.close()
                logfile.close()
        self._bridge_reader = threading.Thread(target=read_bridge, name='skyttegrav-replies', daemon=True)
        self._bridge_reader.start()

        os.set_blocking(self.process.stdin.fileno(), False)

        print("[SKYTTEGRAV] shot_input_mode=SHOT_ONLY")
        print("[SKYTTEGRAV] Kamera mäter hålet under flamman; HitScanner används inte.")
        print(f"[SKYTTEGRAV] Logg: {self.log_path}")

    def _send(self, command):
        if self.process is None or self.process.poll() is not None:
            return False
        try:
            os.write(self.process.stdin.fileno(), command.encode("ascii"))
            return True
        except (BlockingIOError, BrokenPipeError, OSError):
            return False

    def _on_audio_peak(self, event):
        if self.desktop_preview:return
        # Called by AudioPeakDetector in Skjutbanan's main thread.
        # No fabricated game coordinates or image verification.
        # Send the peak's own time (wall clock -> CLOCK_MONOTONIC, shared by both processes) so the 3D
        # process can rewind its picture relative to the shot, not to this main-thread dispatch.
        if not self._reference_ready or self._bridge_protocol_error:
            return
        now_mono = time.monotonic()
        try:
            shot_mono = now_mono - max(0.0, time.time() - float(event.timestamp))
        except (TypeError, ValueError, AttributeError):
            shot_mono = now_mono
        if not now_mono - 0.4 <= shot_mono <= now_mono:
            shot_mono = now_mono
        if self._send(f"SHOT {shot_mono:.9f}\n"):
            # The hole is looked for through the CAMERA under the muzzle flash (step 3); the 3D game only resolves
            # the camera's game XY against its frozen shot frame.
            if not self._detect_queue or shot_mono - self._detect_queue[-1][0] > 0.5:
                truth = None
                try:                               # projected test shot: its known point, for the log only
                    from src.engine.test_shots import test_shots
                    if test_shots.holes:
                        hx, hy = test_shots.holes[-1]
                        truth = [round(hx - self.viewport.left, 1), round(hy - self.viewport.top, 1)]
                except Exception:
                    pass
                # A successful pipe write is not shot acceptance. Only the
                # bridge's acknowledgement may schedule a measurement.
                self._pending_truth[round(shot_mono, 6)] = truth
                self._pending_truth = dict(list(self._pending_truth.items())[-32:])

    def on_exit(self):
        audio_peak_detector.unsubscribe(self._on_audio_peak)

        if self.process is None:
            return

        if self.process.poll() is None:
            self._send("QUIT\n")
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.terminate()
                try:
                    self.process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait()

        if self.process.stdin:
            self.process.stdin.close()
        self.process = None
        if self._bridge_reader is not None:
            self._bridge_reader.join(timeout=0.5)

    def handle_event(self, event):
        return None

    def _forward_test_holes(self):
        # Projected test holes (automation testShot) are drawn by the 3D process as its top HUD layer; the
        # Skjutbana window that also draws them is hidden behind the 3D window.  Game-local coordinates.
        try:
            from src.engine.test_shots import test_shots
            holes = tuple((round(x - self.viewport.left, 2), round(y - self.viewport.top, 2))
                          for x, y in test_shots.holes)
        except Exception:
            return
        if holes != self._sent_holes and self._send("HOLES " + " ".join(f"{x}:{y}" for x, y in holes) + "\n"):
            self._sent_holes = holes

    def request_reference(self):
        """Muzzle light without a shot: the camera's reference for the old holes on the paper."""
        now = time.monotonic()
        self._reference_ready = False
        self._send(f"REFLASH {now:.6f}\n")

    def _drain_bridge_events(self):
        while True:
            try:
                event = self._bridge_events.get_nowait()
            except queue.Empty:
                break
            kind = event.get('kind')
            epoch = int(event.get('epoch', -1))
            if kind == 'reference_needed':
                self._reference_epoch = epoch
                self._reference_ready = False
                self._detect_queue.clear()
                self._pending_truth.clear()
                self._reference_retry_at = None
            elif kind == 'reference_started' and epoch == self._reference_epoch:
                started = float(event['monotonic'])
                self._detect_queue.append((started, None, 'reference', epoch))
                # Reference flashes must survive source-window recording too.
                try:
                    from src.engine.source_recording import get_source_recorder
                    recorder = get_source_recorder()
                    if recorder is not None:
                        recorder.note_trigger(time.time() - (time.monotonic() - started), source='trench_reference')
                except Exception as exc:
                    print(f'[SKYTTEGRAV] reference recording trigger failed: {exc!r}', flush=True)
            elif kind == 'reference_ready' and epoch == self._reference_epoch:
                self._reference_ready = True
            elif kind == 'shot_accepted' and epoch == self._reference_epoch and self._reference_ready:
                started = float(event['monotonic'])
                truth = self._pending_truth.pop(round(started, 6), None)
                self._detect_queue.append((started, truth, 'shot', epoch))
            print('[SKYTTEGRAV-CONTROL] ' + json.dumps(event), flush=True)

    def _shot_targets(self, shot_mono, *, props=False):
        """Enemy hit parts (game px circles) of the frozen shot frame, from the 3D game's shot log."""
        path = getattr(self, "shot_log_path", None)
        if not path:
            return None
        try:
            with open(path, encoding="utf-8") as fh:
                lines = fh.readlines()[-60:]
        except OSError:
            return None
        for line in reversed(lines):
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if "enemies" in rec and abs(float(rec.get("shot_monotonic", 0)) - shot_mono) < 0.05:
                w, h = self.viewport.width, self.viewport.height
                if props:
                    if rec.get('accepted') is not True or rec.get('width')!=w or rec.get('height')!=h:return []
                    return [(p['x'],p['y'],p['r']) for p in rec.get('props',[])]
                return [(p["x"], p["y"], p["r"]) for parts in rec["enemies"].values() for p in parts
                        if -p["r"] <= p["x"] <= w + p["r"] and -p["r"] <= p["y"] <= h + p["r"]]
        return None

    def _shot_render(self, shot_mono):
        from content.games.infinite_trench_holes import LENIENT_CHANGE_ENABLED, read_frozen_render
        if not LENIENT_CHANGE_ENABLED or not getattr(self, 'shot_log_path', None):
            return None
        try:
            with open(self.shot_log_path, encoding='utf-8') as fh:
                records = [json.loads(line) for line in fh.readlines()[-60:] if line.strip()]
            matches = [r for r in records if r.get('accepted') is True
                       and abs(float(r.get('shot_monotonic', 0)) - shot_mono) < .001]
            if len(matches) == 1:
                return read_frozen_render(matches[0], shot_mono, self.viewport.width, self.viewport.height)
        except (OSError, ValueError, TypeError):
            pass
        return None

    def _step_detection(self):
        from content.games.infinite_trench_holes import READY_AFTER_S, REF_READY_AFTER_S
        if self._detect_thread is not None:
            if self._detect_thread.is_alive():
                return
            shot_mono, truth, res, kind, epoch = self._detect_result
            self._detect_thread = None
            if epoch != self._reference_epoch:
                return  # restart while a previous generation was computing
            if kind == "reference":
                print("[SKYTTEGRAV-DETECT] " + json.dumps(dict(reference=True, shot_monotonic=shot_mono,
                                                               epoch=epoch, **res)), flush=True)
                if res.get("status") != "REFERENCE":
                    self._reference_retry_at = time.monotonic() + 3.0   # 3D game not ready yet: try again
                else:
                    self._reference_retry_at = None
                    if not self._send(f'REFERENCE_READY {epoch}\n'):
                        self._reference_retry_at = time.monotonic() + 3.0
                return
            if res.get("status") in ("HOLE", "CHANGE"):
                self._send(f"DETECT {res['x']:.2f} {res['y']:.2f} {res['score']:.1f} {shot_mono:.6f}\n")
            else:
                self._send(f"DETECT NONE 0 0 {shot_mono:.6f}\n")
            if res.get('status') in ('NO_FLASH', 'NO_FRAMES', 'NO_CALIBRATION', 'ERROR'):
                self.request_reference()  # an unmeasured hole must be in the next reference
            err = None
            if truth and res.get("status") in ("HOLE", "CHANGE"):
                err = round(math.hypot(res["x"] - truth[0], res["y"] - truth[1]), 1)
            print("[SKYTTEGRAV-DETECT] " + json.dumps(dict(shot_monotonic=round(shot_mono, 4), test_hole=truth,
                                                           error_px=err, **res)), flush=True)
            return
        if self._detect_queue and time.monotonic() >= self._detect_queue[0][0] + (
                REF_READY_AFTER_S if self._detect_queue[0][2] == "reference" else READY_AFTER_S):
            shot_mono, truth, kind, epoch = self._detect_queue.pop(0)

            def work():
                try:
                    targets = None if kind == "reference" else self._shot_targets(shot_mono)
                    secondary=None if kind=='reference' else self._shot_targets(shot_mono,props=True)
                    res = self.hole_finder.find(shot_mono, reference=(kind == "reference"), targets=targets,secondary_targets=secondary,render_frame=self._shot_render(shot_mono))
                except Exception as exc:
                    res = dict(status="ERROR", error=f"{type(exc).__name__}: {exc}")
                self._detect_result = (shot_mono, truth, res, kind, epoch)

            self._detect_thread = threading.Thread(target=work, name="skyttegrav-hole-finder", daemon=True)
            self._detect_thread.start()

    def update(self, dt):
        if getattr(self, "_launch_pending", False):
            if self._calibration_idle() or time.monotonic() > self._launch_deadline:
                self._launch()
            return None
        self._forward_test_holes()
        self._drain_bridge_events()
        retry = getattr(self, "_reference_retry_at", None)
        if retry is not None and time.monotonic() > retry and not self._detect_queue:
            self._reference_retry_at = None
            self.request_reference()
        self._step_detection()
        if self.process is not None and self.process.poll() is not None:
            print(f"[SKYTTEGRAV] Spelprocess avslutades: {self.process.returncode}")
            from src.engine.scenes.menu import MenuScene
            return SceneSwitch(MenuScene())
        return None

    def render(self, screen):
        if self.font:
            lines = (
                "Den oandliga skyttegraven - 3D",
                "Skottlage: SHOT_ONLY",
                "Mikrofontrigger utan traffkoordinat",
                "MANUELL: SPACE = TRAFF, M = BOM",
                "ESC = aterga till menyn",
            )
            y = self.viewport.top + 30
            for line in lines:
                surface = self.font.render(line, True, (230, 230, 230))
                screen.blit(surface, (self.viewport.left + 20, y))
                y += 32

    def get_hit_regions(self):
        return ()


def create_game(game_root, viewport):
    return InfiniteTrenchGame(game_root, viewport)
