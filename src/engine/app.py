from __future__ import annotations

import os
import sys
import pygame
from pygame._sdl2.video import Window

from config import SCREEN_WIDTH, SCREEN_HEIGHT, FPS
from src.engine import process_shutdown
from src.engine.audio.audio_peak_detector import audio_peak_detector
from src.engine.camera.camera_manager import camera_manager
from src.engine.camera.hit_scanner import hit_scanner
from src.engine.communication.communication_server import (
    AutomationCommand,
    CommunicationServer,
)
from src.engine.output.led_service import led_service
from src.engine.output.led_types import LedConnectionConfig, RgbColor
from src.engine.scenes.automation_ai_training import AutomationAITrainingScene
from src.engine.scenes.loading import LoadingScene
from src.engine.settings import load_led_settings


AUTOMATION_EVENT = pygame.event.custom_type()


class App:
    def __init__(self) -> None:
        # Hypothesis (default off, 2026-11-19): OpenCV's process-wide thread pool (4 on this
        # 4-core host) competes with camera decode, rendering and the CV worker; live worker CPU
        # was +100 ms and elapsed +300 ms vs offline. SKJUTBANA_CV2_THREADS=<n> sets it at startup.
        _cv_threads = os.environ.get("SKJUTBANA_CV2_THREADS")
        if _cv_threads:
            try:
                import cv2 as _cv2
                _cv2.setNumThreads(int(_cv_threads))
                print(f"[PERF] cv2.setNumThreads({int(_cv_threads)}) -> {_cv2.getNumThreads()}", flush=True)
            except Exception as exc:
                print(f"[PERF] SKJUTBANA_CV2_THREADS ignored: {exc}", flush=True)
        self._exit_guard = process_shutdown.active
        if self._exit_guard is not None:
            self._exit_guard.app = self  # also covers partially initialized apps
        # Dedicated optical research process; no mixed shot/GT capture ownership.
        optical = os.environ.get('SKJUTBANA_OPTICAL_LAB') == '1'
        if optical and any(os.environ.get(k) for k in ('SKJUTBANA_GT_CAPTURE_ROOT',
                'SKJUTBANA_PHYSICAL_CAPTURE_BINDING','SKJUTBANA_OBJECT_CROP_ROOT')):
            raise ValueError('optical lab cannot share physical shot capture')
        # This window presents CPU surfaces. SDL's hidden OpenGL texture
        # presenter conflicts with standalone EGL prop rendering: flip() can
        # leave the intro visible while game input continues behind it.
        os.environ['SDL_FRAMEBUFFER_ACCELERATION'] = '0'
        pygame.init()

        self.base_caption = "Skjutbana"
        pygame.display.set_caption(self.base_caption)
        from src.engine import display_guard as displays
        target_display=displays.projector_display_index()
        displays.desktop_preview=target_display is None
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT),display=target_display or 0)

        # Create the SDL2 wrapper once and reuse it for window automation.
        from src.engine.display_window import display_window
        self._automation_window = display_window()   # one kept-alive wrapper (pygame pg_window pointer)
        if displays.desktop_preview:
            displays.center_on_primary()
            pygame.mouse.set_visible(True)
            print('[DISPLAY] No projector display: keyboard/mouse preview on first screen',flush=True)

        self.clock = pygame.time.Clock()
        self.running = True

        self.communication_server = CommunicationServer()
        self.communication_server.start()

        camera_manager.start()
        if not optical:
            audio_peak_detector.start()

        self._init_led_runtime()

        if optical:
            from src.engine.scene import Scene
            self.scene = Scene()  # No game or calibration scene runs optical probes.
        else:
            self.scene = LoadingScene()
        self.scene.on_enter()

        self._sync_runtime_services(force=True)
        self._apply_scene_led()
        self._update_window_caption()

        if not optical:
            from src.engine.voice_control import VoiceController
            self.voice = VoiceController(self)

    def _init_led_runtime(self) -> None:
        led_data = load_led_settings()
        config = LedConnectionConfig(
            enabled=bool(led_data.get("enabled", False)),
            device_id=str(led_data.get("device_id", "")),
            ip_address=str(led_data.get("ip_address", "")),
            local_key=str(led_data.get("local_key", "")),
            version=float(led_data.get("version", 3.3)),
            default_mode=str(led_data.get("default_mode", "colour")),
            default_brightness=int(led_data.get("default_brightness", 1000)),
            default_temperature=int(led_data.get("default_temperature", 500)),
            default_colour=RgbColor(
                *led_data.get("default_colour", [255, 255, 255])
            ),
        )

        try:
            led_service.configure(config)
            led_service.start()
        except Exception:
            pass

    def _apply_scene_led(self) -> None:
        try:
            scene_led_enabled = bool(
                getattr(self.scene, "scene_led_enabled", False)
            )
            scene_led_color = tuple(
                getattr(self.scene, "scene_led_color", (255, 255, 255))
            )

            if scene_led_enabled:
                led_service.show_color(RgbColor(*scene_led_color))
            else:
                led_service.turn_off()
        except Exception:
            # LED must never be able to crash the app.
            pass

    def quit(self) -> None:
        if hasattr(self, "voice"):
            self.voice.close()
        self.running = False

    def close_for_exit(self) -> None:
        """Stop inputs and save buffered data within the supervisor's deadline."""
        if hasattr(self, "voice"):
            self.voice.close()
        from src.engine.shot_async_v2224 import _shutdown_workers

        def attempt(name, function):
            try:
                return function()
            except Exception as exc:
                print(f"[shutdown] {name} failed: {exc}", file=sys.stderr, flush=True)

        if getattr(self, "communication_server", None) is not None:
            attempt("communication", self.communication_server.stop)
        attempt("audio", audio_peak_detector.stop_for_exit)
        attempt("camera", camera_manager.stop_for_exit)
        recorder = getattr(sys.modules.get("src.engine.source_recording"), "_RECORDER", None)
        if recorder is not None:
            attempt("source recording", recorder.stop_for_exit)
        if getattr(self, "scene", None) is not None:
            attempt("scene", self.scene.on_exit)
        attempt("LED", led_service.stop)
        attempt("workers", _shutdown_workers)
        attempt("scanner", hit_scanner.disable)
        trace = sys.modules.get("src.engine.physical_trace")
        primary = getattr(trace, "_RECORDER", None)
        secondary = getattr(trace, "_OBJECT_RECORDER", None)
        for recorder in (primary, secondary if secondary is not primary else None):
            if recorder is not None:
                report = attempt("physical trace", recorder.stop_for_exit)
                print("[PHYSICAL-TRACE] SHUTDOWN", report, flush=True)
        attempt("pygame", pygame.quit)

    def run(self) -> None:
        while self.running and (self._exit_guard is None or not self._exit_guard.requested):
            dt = self.clock.tick(FPS) / 1000.0

            camera_manager.update()
            audio_peak_detector.update()

            # Convert external TCP/JSON commands into internal Pygame events.
            self._post_automation_events()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.quit()
                    break

                from src.engine.screensaver import screensaver
                if event.type == AUTOMATION_EVENT:
                    screensaver.poke()
                    self._handle_automation_event(event)
                    continue
                if screensaver.consume(event):
                    continue        # this input only woke the menu from the screensaver

                switch = self.scene.handle_event(event)
                if switch:
                    self._switch_to(switch.new_scene)
                    break

            if not self.running:
                break

            switch = self.scene.update(dt)
            if switch:
                self._switch_to(switch.new_scene)

            hit_scanner.update(dt)
            self._update_window_caption()
            self.scene.render(self.screen)
            from src.engine import display_floor
            display_floor.apply(self.screen, self.scene)
            from src.engine.screensaver import screensaver
            screensaver.render(self.screen, self.scene)
            pygame.display.flip()

        if self._exit_guard is not None:
            self._exit_guard.begin_cleanup()
            return
        self.scene.on_exit()
        hit_scanner.disable()

        try:
            led_service.stop()
        except Exception:
            pass

        audio_peak_detector.stop()
        camera_manager.stop()
        self.communication_server.stop()
        pygame.quit()

    # =====================================================
    # AUTOMATION
    # =====================================================

    def _post_automation_events(self) -> None:
        """Move queued TCP commands into Pygame's main-thread event queue."""
        if hasattr(self, "voice"):
            self.voice.tick()
        for command in self.communication_server.poll_commands():
            pygame.event.post(
                pygame.event.Event(
                    AUTOMATION_EVENT,
                    automation_command=command,
                )
            )

    def _handle_automation_event(self, event: pygame.event.Event) -> None:
        command: AutomationCommand = event.automation_command

        optical = getattr(self, '_optical_lab', None)
        if optical is not None:
            if command.command == 'setWindowPos' and not optical.active:
                self._handle_set_window_pos(command)
            else:
                try:
                    optical.command(command)
                except Exception as exc:
                    command.reply_error(str(exc))
            return

        if command.command == "setWindowPos":
            self._handle_set_window_pos(command)
            return

        if command.command in ("voiceStatus", "voiceConfig", "voiceTest"):
            try:
                if not hasattr(self, "voice"):
                    raise ValueError("Voice unavailable in this process")
                if command.command == "voiceConfig":
                    self.voice.configure(command.args)
                elif command.command == "voiceTest":
                    self.voice.test_text(command.args["text"])
                command.reply_success(self.voice.status())
            except (ValueError, TypeError, KeyError) as exc:
                command.reply_error(str(exc))
            return

        if command.command == "startGame":
            self._handle_start_game(command)
            return

        if command.command == "startAITraining":
            self._handle_start_ai_training(command)
            return

        if command.command == "keyPress":
            self._handle_key_press(command)
            return

        if command.command == "mouseClick":
            args = command.args
            if not isinstance(args, dict) or any(type(args.get(k)) is not int for k in ("x", "y")):
                command.reply_error("mouseClick requires integer window coordinates x and y")
                return
            pos = (args["x"], args["y"])
            if not self.screen.get_rect().collidepoint(pos):
                command.reply_error("mouseClick outside the game window")
                return
            for kind in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
                pygame.event.post(pygame.event.Event(kind, button=1, pos=pos, automation=True))
            command.reply_success({"queued": True, "pos": list(pos)})
            return

        if command.command == "latencyCheck":
            # A dark bar sweeping over white (no flashing) -> render-to-camera latency per camera frame.
            from src.engine.board_audit import board_audit
            from src.engine.settings import load_viewport_rect
            try:
                vx, vy, vw, vh = [float(v) for v in load_viewport_rect()]
                args = command.args if isinstance(command.args, dict) else {}
                command.reply_success(board_audit.request(str(args.get("label", "latency")), viewport=(vw, vh),
                                                          pattern="sweep", origin=(vx, vy)))
            except Exception as exc:
                command.reply_error(str(exc))
            return
        if command.command == "illumResults":
            from src.engine.illum_assist import illum_assist, mode as illum_mode
            args = command.args if isinstance(command.args, dict) else {}
            res = list(illum_assist.results)
            if args.get("clear", True):
                illum_assist.results.clear()
            command.reply_success({"mode": illum_mode(), "state": illum_assist.state,
                                   "has_reference": illum_assist.ref is not None, "results": res})
            return
        if command.command == "cameraStats":
            # Measurement only: frame rate and largest gap of the hit-detection camera over the last N seconds
            # (e.g. to check that another USB device does not starve it).
            import time as _t
            from src.engine.camera.camera_manager import camera_manager
            args = command.args if isinstance(command.args, dict) else {}
            win = float(args.get("seconds", 5.0))
            now = _t.time()
            ts = sorted(f.timestamp for f in camera_manager.get_ring_snapshot() if f.timestamp >= now - win)
            gaps = [b - a for a, b in zip(ts, ts[1:])]
            command.reply_success({"frames": len(ts), "fps": round(len(ts) / win, 2),
                                   "max_gap_ms": round(max(gaps) * 1000, 1) if gaps else None,
                                   "gaps_over_80ms": sum(g > 0.08 for g in gaps)})
            return
        if command.command == "cameraSnapshot":
            # Measurement only: save the newest hit-camera frame (orientation as the detector sees it) to a JPEG.
            import cv2
            from src.engine.camera.camera_manager import camera_manager
            args = command.args if isinstance(command.args, dict) else {}
            ring = camera_manager.get_ring_snapshot()
            if not ring:
                command.reply_error("no camera frame")
                return
            path = str(args.get("path") or "/tmp/skjutbana_camera_snapshot.jpg")
            cv2.imwrite(path, ring[-1].frame_bgr, [cv2.IMWRITE_JPEG_QUALITY, 90])
            command.reply_success({"path": path, "timestamp": ring[-1].timestamp})
            return
        if command.command == "appStatus":
            # What the app is doing (for the nightly job: run only when idle in the menu, no recent shot).
            import time as _t
            scene = self.scene
            inner = getattr(scene, "inner", None) or scene
            game = getattr(inner, "game", None)
            try:
                from src.engine.audio.audio_peak_detector import audio_peak_detector
                last_peak = float(getattr(audio_peak_detector, "last_peak_ts", 0.0) or 0.0)
            except Exception:
                last_peak = 0.0
            command.reply_success({"scene": type(scene).__name__, "game_active": game is not None,
                                   "game": type(game).__name__ if game is not None else None,
                                   "game_phase": getattr(game, "phase", None),  # read-only test readiness
                                   "seconds_since_shot": round(_t.time() - last_peak, 1) if last_peak else None})
            return
        if command.command == "cameraToGame":
            # Measurement only: the live camera->game mapping for a list of camera points.
            from src.engine.board_audit import _camera_to_game
            args = command.args if isinstance(command.args, dict) else {}
            pts = args.get("points") or []
            out = []
            for p in pts:
                g = _camera_to_game(float(p[0]), float(p[1]))
                out.append(None if g is None else [round(float(g[0]), 4), round(float(g[1]), 4)])
            command.reply_success({"points": out})
            return
        if command.command == "colorCheck":
            # Colour patches (seed>=0) or white (seed<0) over the viewport -> camera green per patch (colour model).
            from src.engine.board_audit import board_audit
            from src.engine.settings import load_viewport_rect
            try:
                vx, vy, vw, vh = [float(v) for v in load_viewport_rect()]
                args = command.args if isinstance(command.args, dict) else {}
                board_audit.color_seed = int(args.get("seed", 0))
                command.reply_success(board_audit.request(str(args.get("label", "colors")), viewport=(vw, vh),
                                                          pattern="colors", origin=(vx, vy)))
            except Exception as exc:
                command.reply_error(str(exc))
            return
        if command.command == "geometryCheck":
            # Dot grid over the calibrated game viewport -> camera median frame (measurement of the mapping only).
            from src.engine.board_audit import board_audit
            from src.engine.settings import load_viewport_rect
            try:
                vx, vy, vw, vh = [float(v) for v in load_viewport_rect()]
                args = command.args if isinstance(command.args, dict) else {}
                label = str(args.get("label", "geometry"))
                # default 13x9 at phase 0.37: positions the 16x12 calibration grid never uses
                grid = (int(args.get("nx", 13)), int(args.get("ny", 9)), float(args.get("phase", 0.37)))
                command.reply_success(board_audit.request(label, viewport=(vw, vh), pattern="dots",
                                                         origin=(vx, vy), grid=grid, game_points=args.get("points")))
            except Exception as exc:
                command.reply_error(str(exc))
            return
        if command.command in ("boardAudit", "boardAuditResult"):
            from src.engine.board_audit import board_audit   # white inspection -> new holes vs engine records
            try:
                if command.command == "boardAudit":
                    args = command.args if isinstance(command.args, dict) else {}
                    vp = getattr(self.scene, "viewport", None) or getattr(getattr(self.scene, "inner", None), "viewport", None)
                    size = (float(vp.w), float(vp.h)) if vp is not None and hasattr(vp, "w") else None
                    command.reply_success(board_audit.request(str(args.get("label", "audit")), viewport=size))
                else:
                    res = board_audit.last_result or {}
                    command.reply_success({"state": board_audit.state, "dir": res.get("dir"),
                                           "summary": res.get("summary"), "error": res.get("error")})
            except Exception as exc:
                command.reply_error(str(exc))
            return
        if command.command in ("testShot", "testShotResults", "clearTestHoles"):
            from src.engine.test_shots import test_shots   # projected play-test shots (automation only)
            try:
                if command.command == "testShot":
                    command.reply_success(test_shots.request(self.scene, command.args if isinstance(command.args, dict) else {}))
                elif command.command == "testShotResults":
                    command.reply_success({"results": test_shots.results()})
                else:
                    test_shots.clear_holes(); command.reply_success({"cleared": True})
            except Exception as exc:
                command.reply_error(f"{command.command} failed: {exc}")
            return

        command.reply_error(f"Unknown command: {command.command}")

    def _auto_board_audit(self, old_scene, new_scene) -> None:
        """Real-session mode (SKJUTBANA_BOARD_AUDIT=1): white board photo when a game starts and when it is left,
        so every game's real round labels itself.  Games that run their own audits (board_audit_managed) are skipped."""
        try:
            from src.engine.board_audit import board_audit, enabled
            if not enabled():
                return
            def game_of(scene):
                inner = getattr(scene, "inner", None) or scene
                return getattr(inner, "game", None)
            from src.engine.settings import load_viewport_rect
            vp = load_viewport_rect()
            size = (float(vp.w), float(vp.h))
            old_game, new_game = game_of(old_scene), game_of(new_scene)
            if old_game is not None and (not getattr(old_game, "board_audit_managed", False)
                                         or getattr(old_game, "board_audit_dirty", False)):
                # a managed game left mid-round (shots since its own last audit) still gets its end photo
                board_audit.request_when_ready("round_end", size)
            elif new_game is not None and not getattr(new_game, "board_audit_managed", False):
                board_audit.request_when_ready("round_start", size)
        except Exception as exc:
            print(f"[BOARD-AUDIT] auto audit skipped: {exc}", flush=True)

    def _handle_start_game(self, command):
        """Queued main-thread start of a registered menu game."""
        try:
            args = command.args
            item_id = args['id'] if isinstance(args, dict) else args[0] if isinstance(args, list) and len(args) == 1 else None
            if not isinstance(item_id, str) or not item_id: raise ValueError('Expected {"id": "menu_game_id"}')
            from src.engine.scene_factory import game_scene_from_menu_id
            scene = game_scene_from_menu_id(item_id)
            self._switch_to(scene)
        except Exception as exc:
            command.reply_error(f'startGame failed: {exc}')
            return
        command.reply_success({'id': item_id})

    def _handle_set_window_pos(self, command: AutomationCommand) -> None:
        """Handle send_command('setWindowPos', [x, y])."""
        args = command.args

        try:
            if isinstance(args, list):
                if len(args) != 2:
                    raise ValueError("Expected exactly two arguments")
                x = int(args[0])
                y = int(args[1])
            elif isinstance(args, dict):
                x = int(args["x"])
                y = int(args["y"])
            else:
                raise ValueError("Unsupported args format")
        except (KeyError, IndexError, TypeError, ValueError):
            command.reply_error(
                "setWindowPos requires two integer arguments: [x, y]"
            )
            return

        try:
            self._automation_window.position = (x, y)
        except Exception as exc:
            command.reply_error(f"Could not move Pygame window: {exc}")
            return

        print(f"[Automation] setWindowPos({x}, {y})")
        from src.engine.startup_calibration import auto_calibration, MOVE_DEBOUNCE_S
        auto_calibration.request('setWindowPos', delay_s=MOVE_DEBOUNCE_S)   # projection moved -> recalibrate
        command.reply_success({"x": x, "y": y})

    def _handle_start_ai_training(self, command: AutomationCommand) -> None:
        """
        Create a fresh automation-enabled AI training scene.

        This only opens the scene and starts its normal calibration. F2 is NOT
        sent here. The external automation waits for
        aiTraining.waitingForFirstShot and then sends keyPress(F2).
        """
        args = command.args

        try:
            iterations = None
            if isinstance(args, list):
                if len(args) not in (1, 2):
                    raise ValueError("Expected background and optional iteration count")
                background_value = args[0]
                if len(args) == 2:
                    iterations = int(args[1])
            elif isinstance(args, dict):
                background_value = args["background"]
                if args.get("iterations") is not None:
                    iterations = int(args["iterations"])
            else:
                raise ValueError("Unsupported args format")

            background_index, background_name = self._resolve_ai_background(
                background_value
            )
            if iterations is not None and not 1 <= iterations <= 10000:
                raise ValueError("iterations must be between 1 and 10000")
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            command.reply_error(
                "startAITraining requires a valid background and optional iteration count: "
                f"{exc}"
            )
            return

        try:
            new_scene = AutomationAITrainingScene()
            new_scene.bg_mode_index = background_index
            if iterations is not None:
                new_scene.auto_target_iterations = int(iterations)
            self._switch_to(new_scene)
        except Exception as exc:
            command.reply_error(f"Could not start AI training scene: {exc}")
            return

        print(
            f"[Automation] startAITraining({background_name}, "
            f"iterations={int(new_scene.auto_target_iterations)})"
        )
        command.reply_success(
            {
                "background_number": background_index + 1,
                "background": background_name,
                "iterations": int(new_scene.auto_target_iterations),
                "scene_started": True,
            }
        )

    def _handle_key_press(self, command: AutomationCommand) -> None:
        """Inject a normal Pygame KEYDOWN + KEYUP pair into the event queue."""
        args = command.args

        try:
            if isinstance(args, list):
                if len(args) != 1:
                    raise ValueError("Expected one key argument")
                key_name = str(args[0])
            elif isinstance(args, dict):
                key_name = str(args["key"])
            else:
                raise ValueError("Unsupported args format")

            key_code = self._resolve_pygame_key(key_name)
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            command.reply_error(f"keyPress requires a valid key name: {exc}")
            return

        pygame.event.post(
            pygame.event.Event(
                pygame.KEYDOWN,
                key=key_code,
                mod=pygame.KMOD_NONE,
                unicode="",
                automation=True,
            )
        )
        pygame.event.post(
            pygame.event.Event(
                pygame.KEYUP,
                key=key_code,
                mod=pygame.KMOD_NONE,
                automation=True,
            )
        )

        print(f"[Automation] keyPress({key_name.upper()})")
        command.reply_success(
            {
                "key": key_name.upper(),
                "key_code": int(key_code),
            }
        )

    @staticmethod
    def _resolve_pygame_key(key_name: str) -> int:
        normalized = key_name.strip().upper()
        key_map = {
            "F1": pygame.K_F1,
            "F2": pygame.K_F2,
            "F3": pygame.K_F3,
            "F4": pygame.K_F4,
            "F5": pygame.K_F5,
            "F6": pygame.K_F6,
            "F7": pygame.K_F7,
            "F8": pygame.K_F8,
            "F9": pygame.K_F9,
            "F10": pygame.K_F10,
            "F11": pygame.K_F11,
            "F12": pygame.K_F12,
            "ESC": pygame.K_ESCAPE,
            "ESCAPE": pygame.K_ESCAPE,
            "ENTER": pygame.K_RETURN,
            "RETURN": pygame.K_RETURN,
            "SPACE": pygame.K_SPACE,
            "TAB": pygame.K_TAB,
            "UP": pygame.K_UP,
            "DOWN": pygame.K_DOWN,
            "LEFT": pygame.K_LEFT,
            "RIGHT": pygame.K_RIGHT,
            "PAGE_UP": pygame.K_PAGEUP,
            "PAGE_DOWN": pygame.K_PAGEDOWN,
            "PAGEUP": pygame.K_PAGEUP,
            "PAGEDOWN": pygame.K_PAGEDOWN,
            "PGUP": pygame.K_PAGEUP,
            "PGDN": pygame.K_PAGEDOWN,
        }

        if normalized in key_map:
            return key_map[normalized]

        if len(normalized) == 1:
            attr_name = f"K_{normalized.lower()}"
            if hasattr(pygame, attr_name):
                return int(getattr(pygame, attr_name))

        raise ValueError(f"Unknown key '{key_name}'")

    @staticmethod
    def _resolve_ai_background(value) -> tuple[int, str]:
        mode_names = AutomationAITrainingScene.MODE_NAMES

        if isinstance(value, bool):
            raise ValueError("Boolean is not a valid background")

        if isinstance(value, int):
            if value < 1 or value > len(mode_names):
                raise ValueError(f"Background number must be 1-{len(mode_names)}")
            index = value - 1
            return index, mode_names[index]

        if isinstance(value, str):
            normalized = value.strip().lower()
            try:
                number = int(normalized)
            except ValueError:
                number = None

            if number is not None:
                return App._resolve_ai_background(number)

            if normalized in mode_names:
                index = mode_names.index(normalized)
                return index, mode_names[index]

        raise ValueError(f"Unknown background '{value}'")

    # =====================================================
    # EXISTING APP FUNCTIONALITY
    # =====================================================

    def _sync_runtime_services(self, force: bool = False) -> None:
        from src.engine.display_guard import desktop_preview
        wants_scanning = bool(
            getattr(self.scene, "wants_hit_scanning", False)
        ) and desktop_preview is not True

        if wants_scanning:
            if force or not hit_scanner.enabled:
                hit_scanner.enable()
        else:
            hit_scanner.disable()

    def _update_window_caption(self) -> None:
        if (
            hit_scanner.enabled
            and hit_scanner.state != hit_scanner.STATE_OFF
        ):
            caption = f"{self.base_caption} (Scanning)"
        else:
            caption = self.base_caption

        pygame.display.set_caption(caption)

    def _switch_to(self, new_scene) -> None:
        old_scene = self.scene
        self.scene.on_exit()
        self.scene = new_scene
        self.scene.on_enter()
        self._auto_board_audit(old_scene, new_scene)
        if hasattr(self, "voice"):
            self.voice.bind(self.scene)
        self._sync_runtime_services(force=True)
        self._apply_scene_led()
        self._update_window_caption()
