"""
AI Training Scene.

Key flows:
- Real/manual shot: original training flow
- Right click: one synthetic/manual round
- F1: stable auto-training state machine with visible steps and delays

Important behavior:
- During clean-capture/photo, HUD/markers/cursor are hidden
- Synthetic holes remain visible during clean-capture and review
- Auto-training waits between the phases instead of rushing
"""

from __future__ import annotations

import math
import os
import random
import time
from typing import Any

import pygame

try:
    import cv2
except Exception:
    cv2 = None

try:
    import numpy as np
except Exception:
    np = None

from src.engine.ai.runtime import get_ai_runtime
from src.engine.ai.diagnostics import RoundRecord
from src.engine.ai.space_mapper import project_screen_point
from src.engine.audio.audio_peak_detector import audio_peak_detector
from src.engine.camera.camera_manager import camera_manager
from src.engine.camera.hit_scanner import hit_scanner
from src.engine.input.hit_input import hit_input
from src.engine.scene import Scene, SceneSwitch
from src.engine.settings import load_viewport_rect
from src.engine.synthetic.synthetic_hole_overlay import SyntheticHoleOverlay
from src.engine.visual.hit_visualizer import hit_visualizer

BG_WHITE = (248, 248, 248)
BG_BLACK = (18, 18, 18)
CYAN = (80, 220, 255)
YELLOW = (255, 210, 70)
ORANGE = (255, 150, 80)
GREEN = (120, 255, 120)
RED = (255, 110, 110)
CLICK_COLOR = RED
HUD_BG = (0, 0, 0, 120)
GRID_LINE = (222, 222, 222)
WHITE = (240, 240, 240)
SOFT_WHITE = (210, 210, 210)

# Projected F2 must leave enough time for the camera/CV worker to settle before
# the next labelled sample. Live measurements on the 4K camera are around
# 1.5-2.0 s per shot; the old 50 ms cadence flooded the async pipeline.
AUTO_HEADLESS_ITERATION_GAP_S = 3.0
# Camera/projector transport can lag the synthetic reveal by several frames.
# The first post frame observed at +56 ms still contained no visible hole.
SYNTHETIC_MIN_CAMERA_FRAMES_AFTER_REVEAL = 12
# Live camera captures showed that the first visible projected hole can arrive
# roughly a second after the synthetic reveal even when several camera frames
# have already advanced. Do not score earlier frames as a miss.
SYNTHETIC_MIN_SETTLE_SECONDS = 1.0


# ------------------------------------------------------------------
# Sampling mode functions for auto-training hole placement
# ------------------------------------------------------------------

def _sample_center_bias(vp: pygame.Rect, margin: int = 12) -> tuple[int, int]:
    """Current default: uniform random within viewport with margin."""
    x = random.randint(vp.left + margin, max(vp.left + margin, vp.right - margin))
    y = random.randint(vp.top + margin, max(vp.top + margin, vp.bottom - margin))
    return x, y


def _sample_uniform(vp: pygame.Rect, margin: int = 12) -> tuple[int, int]:
    """Uniform random across full viewport with margin."""
    x = random.randint(vp.left + margin, max(vp.left + margin, vp.right - margin))
    y = random.randint(vp.top + margin, max(vp.top + margin, vp.bottom - margin))
    return x, y


def _sample_edge_bias(vp: pygame.Rect, margin: int = 12) -> tuple[int, int]:
    """>=60% of targets within 15% of viewport edge."""
    edge_zone = 0.15
    if random.random() < 0.65:
        # Place near an edge
        edge = random.choice(["top", "bottom", "left", "right"])
        ew = max(1, int(vp.w * edge_zone))
        eh = max(1, int(vp.h * edge_zone))
        if edge == "top":
            x = random.randint(vp.left + margin, max(vp.left + margin, vp.right - margin))
            y = random.randint(vp.top + margin, min(vp.top + margin + eh, max(vp.top + margin, vp.bottom - margin)))
        elif edge == "bottom":
            y_min = max(vp.top + margin, vp.bottom - margin - eh)
            x = random.randint(vp.left + margin, max(vp.left + margin, vp.right - margin))
            y = random.randint(y_min, max(y_min, vp.bottom - margin))
        elif edge == "left":
            x = random.randint(vp.left + margin, min(vp.left + margin + ew, max(vp.left + margin, vp.right - margin)))
            y = random.randint(vp.top + margin, max(vp.top + margin, vp.bottom - margin))
        else:  # right
            x_min = max(vp.left + margin, vp.right - margin - ew)
            x = random.randint(x_min, max(x_min, vp.right - margin))
            y = random.randint(vp.top + margin, max(vp.top + margin, vp.bottom - margin))
    else:
        # Place anywhere (uniform)
        x = random.randint(vp.left + margin, max(vp.left + margin, vp.right - margin))
        y = random.randint(vp.top + margin, max(vp.top + margin, vp.bottom - margin))
    return x, y


def _sample_corners(vp: pygame.Rect, margin: int = 12) -> tuple[int, int]:
    """Distribute across four quadrants, each within 25% of corner."""
    qw = max(1, int(vp.w * 0.25))
    qh = max(1, int(vp.h * 0.25))
    corner = random.choice(["tl", "tr", "bl", "br"])
    if corner == "tl":
        x = random.randint(vp.left + margin, min(vp.left + margin + qw, max(vp.left + margin, vp.right - margin)))
        y = random.randint(vp.top + margin, min(vp.top + margin + qh, max(vp.top + margin, vp.bottom - margin)))
    elif corner == "tr":
        x_min = max(vp.left + margin, vp.right - margin - qw)
        x = random.randint(x_min, max(x_min, vp.right - margin))
        y = random.randint(vp.top + margin, min(vp.top + margin + qh, max(vp.top + margin, vp.bottom - margin)))
    elif corner == "bl":
        x = random.randint(vp.left + margin, min(vp.left + margin + qw, max(vp.left + margin, vp.right - margin)))
        y_min = max(vp.top + margin, vp.bottom - margin - qh)
        y = random.randint(y_min, max(y_min, vp.bottom - margin))
    else:  # br
        x_min = max(vp.left + margin, vp.right - margin - qw)
        x = random.randint(x_min, max(x_min, vp.right - margin))
        y_min = max(vp.top + margin, vp.bottom - margin - qh)
        y = random.randint(y_min, max(y_min, vp.bottom - margin))
    return x, y


SAMPLING_MODES: dict[str, Any] = {
    "center_bias": _sample_center_bias,
    "center": _sample_center_bias,
    "uniform": _sample_uniform,
    "full_uniform": _sample_uniform,
    "edge_bias": _sample_edge_bias,
    "edge": _sample_edge_bias,
    "corners": _sample_corners,
    "corner": _sample_corners,
}


class AITrainingScene(Scene):
    wants_hit_scanning = True
    wants_camera_preview = False

    @property
    def precision_flash(self) -> str:
        # A black projected field cannot show a multiplicatively darkened hole.
        # In F2 only, briefly light the field and redraw the synthetic stamp on
        # top of that white flash so the camera receives a usable hole image.
        if (self.auto_training_enabled and self.auto_headless
                and self.MODE_NAMES[self.bg_mode_index] == "black"):
            return "on"
        return "auto"

    def render_after_precision_flash(self, screen: pygame.Surface) -> None:
        """Keep synthetic holes visible over the precision flash on black F2 rounds."""
        if not (self.auto_training_enabled and self.auto_headless
                and self.MODE_NAMES[self.bg_mode_index] == "black"):
            return
        overlay = self.synthetic_overlay
        if overlay is None or not overlay._holes:
            return
        frame = pygame.surfarray.array3d(screen).swapaxes(0, 1)
        composed = overlay.composite_on(frame).swapaxes(0, 1)
        pygame.surfarray.blit_array(screen, composed)

    @property
    def suppress_overlays(self) -> bool:
        """Suppress HUD/overlays during auto-calibration."""
        return self._auto_cal_phase is not None

    MODE_NAMES = [
        "white", "white_grid", "coord_grid", "gray", "black", "checker", "checker_anim", "bubbles",
        # Game-like and pastel photo content; append only to preserve saved indices.
        "images", "dark_scene", "scroll_landscape", "moving_targets", "pastel_images",
    ]

    def __init__(self, bg_color=None, **kwargs) -> None:
        super().__init__()
        self.runtime = get_ai_runtime()
        self._bubbles: list[dict] = []
        # Test content: hole profile (F8), shot effects (F7), freeze at shot (F6),
        # extra background modes. Defaults: co2 real stamps, effects off, freeze on.
        from src.engine.scenes.ai_training_content import AITrainingContent
        self._content = AITrainingContent(
            hole_profile=str(os.environ.get("SKJUTBANA_AI_HOLE_PROFILE") or
                             self.runtime.settings.get("ai_synthetic_hole_profile", "co2"))
            if isinstance(getattr(self.runtime, "settings", None), dict) else "co2"
        )

        if isinstance(bg_color, (tuple, list)) and len(bg_color) >= 3:
            brightness = sum(int(c) for c in bg_color[:3]) / 3.0
            self.bg_mode_index = 1 if brightness < 96 else 0
        else:
            self.bg_mode_index = 0

        self.font: pygame.font.Font | None = None
        self.small: pygame.font.Font | None = None
        self.tiny: pygame.font.Font | None = None
        self.viewport: pygame.Rect | None = None

        self.awaiting_click = False
        self.ranked_candidates: list[dict[str, Any]] = []
        self.clicked_camera_xy: tuple[float, float] | None = None
        self.last_learning_result: dict[str, Any] | None = None
        self.status_message = ""

        self._pending_click_camera: tuple[float, float] | None = None
        self._pending_click_phase: str | None = None
        self._pending_wait_frames: int = 0

        self._reviewing = False
        self._review_pre_surface: pygame.Surface | None = None
        self._review_post_surface: pygame.Surface | None = None

        self.t = 0.0
        self._animation_frozen = False
        self._last_peak_ts = 0.0

        self.synthetic_overlay: SyntheticHoleOverlay | None = None
        self._overlay_size: tuple[int, int] = (0, 0)

        # Cursor state (avoid blinking by only toggling when the desired state changes).
        self._cursor_visible = True
        self._handled_shot_peak_ts = 0.0

        # Synthetic scheduling / settle timing.
        self.synthetic_trigger_delay_s = 0.20
        self.background_settle_delay_s = 0.25
        self.background_settle_until_ts = 0.0
        self.synthetic_trigger_pending = False
        self.synthetic_trigger_batch_mode = False
        self.synthetic_trigger_screen_xy: tuple[int, int] | None = None
        self.synthetic_trigger_ready_ts = 0.0

        # Shot timing model. The audio event is not the exact instant at which
        # the pellet reaches the paper. With the microphone near the target,
        # pellet flight time, audio-buffer detection, projector refresh and a
        # 30 FPS camera all contribute. The synthetic hole is therefore
        # revealed shortly after the registered audio peak and the round is not
        # evaluated until several unique camera frames have observed it.
        self.synthetic_hole_delay_s = 0.025
        self.synthetic_min_camera_frames_after_reveal = SYNTHETIC_MIN_CAMERA_FRAMES_AFTER_REVEAL
        self.synthetic_detection_timeout_s = 1.80
        self.synthetic_reveal_pending = False
        self.synthetic_reveal_ready_ts = 0.0
        self.synthetic_reveal_ts = 0.0
        self.synthetic_reveal_camera_ts = 0.0
        self.synthetic_post_frames_at_reveal = 0
        self.synthetic_camera_frames_after_reveal = 0
        self.synthetic_last_counted_camera_ts = 0.0

        # The synthetic hole must not be rendered until AFTER the audio event.
        self.synthetic_pending_hole_spec: dict[str, Any] | None = None
        self._last_synthetic_hole_provenance: dict[str, Any] | None = None

        # Single synthetic round (right click).
        self.single_synth_round_active = False
        self.single_target_screen_xy: tuple[int, int] | None = None

        # Auto-training configuration.
        self.auto_training_enabled = False
        self.auto_headless = False  # F2: no visuals, no delays, just train
        self.auto_target_iterations = 100
        self.auto_iteration = 0
        self.auto_target_screen_xy: tuple[int, int] | None = None
        self.auto_active_hole_id: str | None = None
        self.auto_last_trigger_ts = 0.0
        self.auto_min_trigger_gap_s = 0.08

        # Auto-training flow state.
        self.auto_phase = "idle"  # idle / waiting_markers / waiting_review / waiting_next
        self.auto_click_delay_s = 1.0
        self.auto_review_delay_s = 1.0
        self.auto_next_iteration_delay_s = 0.5
        self.auto_click_ready_ts = 0.0
        self.auto_review_ready_ts = 0.0
        self.auto_next_iteration_ts = 0.0

        # Auto stats / report.
        self.auto_report_visible = False
        self.auto_report_lines: list[str] = []
        self.round_records: list[RoundRecord] = []
        self.current_round_id: int = 0

        # Auto-calibration state
        self._auto_cal_phase: str | None = None
        self._auto_cal_start_ts: float = 0.0
        self._auto_cal_settle_s: float = 0.6
        self._auto_cal_attempts: int = 0
        self._auto_cal_max_attempts: int = 8
        self._auto_cal_result: str = ""
        self._calibrator: "ArucoCalibrator | None" = None
        self._ref_white_gray = None
        self._ref_black_gray = None

    # ------------------------------------------------------------------
    # Basic helpers
    # ------------------------------------------------------------------
    def _set_cursor_visible(self, visible: bool) -> None:
        visible = bool(visible)
        if visible != self._cursor_visible:
            pygame.mouse.set_visible(visible)
            self._cursor_visible = visible

    def _reset_auto_stats(self) -> None:
        self.round_records = []
        self.current_round_id = 0

    def on_enter(self) -> None:
        self.font = pygame.font.Font(None, 34)
        self.small = pygame.font.Font(None, 24)
        self.tiny = pygame.font.Font(None, 18)
        self.report_title_font = pygame.font.Font(None, 28)
        self.report_font = pygame.font.Font(None, 19)
        self.viewport = load_viewport_rect()
        self.runtime = get_ai_runtime()
        self._reset_shot_state(clear_synthetic=True)
        self._last_peak_ts = audio_peak_detector.last_peak_ts
        self._handled_shot_peak_ts = 0.0
        self._set_cursor_visible(True)

        # Clear all stale state from previous session
        self._hard_reset_detection_state()

        # Start auto-calibration
        self._auto_cal_phase = "show_markers"
        self._auto_cal_start_ts = time.time()
        self._auto_cal_attempts = 0
        self._auto_cal_result = ""
        try:
            from src.engine.camera.aruco_calibrator import ArucoCalibrator
            self._calibrator = ArucoCalibrator(self.viewport)
            if not self._calibrator.available:
                print("[AUTO-CAL] ArUco not available")
                self._auto_cal_result = "ArUco saknas — kalibrering ej verifierad"
                self._auto_cal_phase = None
            else:
                print("[AUTO-CAL] Starting auto-calibration...")
        except Exception as exc:
            print(f"[AUTO-CAL] Init failed: {exc}")
            self._auto_cal_result = f"Autokalibrering kunde inte starta: {type(exc).__name__}"
            self._auto_cal_phase = None

    def on_exit(self) -> None:
        self._live_unsubscribe()
        self._set_cursor_visible(True)
        # Clear visual markers so they don't persist to next scene
        hit_visualizer.clear_all()
        hit_scanner.reset_hole_map()

    def _hard_reset_detection_state(self) -> None:
        """Clear ALL detection/tracking/AI/visual state for a fresh start.

        Called when entering the scene or starting a new benchmark.
        Ensures ZERO stale state leaks between runs.
        Only AI memory (positives/negatives) is preserved — that's the
        learned knowledge we want to keep.
        """
        # --- Hit scanner ---
        old_holes = len(hit_scanner.known_holes)
        old_tracks = len(hit_scanner._active_tracks)
        hit_scanner.reset_hole_map()  # known_holes + _active_tracks
        hit_scanner.last_candidates = []
        hit_scanner.last_stable_tracks = []
        hit_scanner.last_best_candidate = None
        hit_scanner.last_event_debug = {}
        hit_scanner.last_window_debug = {}
        hit_scanner.pre_shot_snapshot = None
        hit_scanner.pre_shot_snapshot_ts = 0.0
        hit_scanner.audio_events.clear()
        hit_scanner._diag_shot_id = 0
        hit_scanner._diag_frame_count = 0
        # Don't clear frame_history — camera needs continuous history
        # Don't clear audio_event_count — audio_peak_detector tracks this

        # --- AI Runtime ---
        self.runtime._latest_candidates = []
        self.runtime._shot_detected = False
        self.runtime._post_shot_frames = []
        self.runtime._pre_shot_gray = None
        self.runtime._post_shot_gray = None
        self.runtime._pre_shot_ts = 0.0
        self.runtime._shot_ts = 0.0
        self.runtime._last_audio_count = getattr(hit_scanner, 'audio_event_count', 0)
        # Reset through AIRuntime so every current and future diagnostics
        # counter is initialized. Replacing the dict with the old three-key
        # layout caused KeyError when candidate patch statistics were updated.
        self.runtime.reset_session_stats()

        # --- Visual markers ---
        hit_visualizer.clear_all()

        # --- Hit input queue ---
        hit_input.queue.clear()

        # --- Scene state ---
        self._reset_shot_state(clear_synthetic=True)
        self._reset_auto_stats()
        self.runtime.funnel.clear()
        self.auto_report_visible = False
        self.auto_report_lines = []
        self.auto_training_enabled = False
        self.auto_phase = "idle"

        print(f"[RESET] Full reset: {old_holes} holes, {old_tracks} tracks cleared. Clean state.")

    # ------------------------------------------------------------------
    # Auto-calibration (delegates to ArucoCalibrator engine)
    # ------------------------------------------------------------------
    def _render_aruco_markers(self, screen: pygame.Surface) -> None:
        """Draw ArUco markers on screen for camera to see. No text — clean image only."""
        if self._calibrator is not None:
            self._calibrator.render_markers(screen)

    def _validate_saved_calibration_from_recent_frames(self, fallback_frame):
        """Validate the saved map from median marker positions across recent frames."""
        from src.engine.input.hit_input import hit_input

        ring = camera_manager.get_ring_snapshot()
        since = float(getattr(self, "_auto_cal_start_ts", 0.0) or 0.0) - 0.1
        frames = [cf for cf in ring if cf.timestamp >= since]
        frames = frames[-24:]
        if len(frames) > 12:
            stride = max(1, len(frames) // 12)
            frames = frames[::stride][-12:]
        observations: dict[int, list[np.ndarray]] = {}
        for cf in frames:
            try:
                corners, ids, _ = self._calibrator.detect_markers(cf.frame_bgr)
            except Exception:
                continue
            if ids is None:
                continue
            for index, marker_id in enumerate(ids.flatten()):
                center = np.mean(corners[index][0], axis=0)
                if center.shape == (2,) and np.isfinite(center).all():
                    observations.setdefault(int(marker_id), []).append(center)

        # Require repeated observations for each marker. Fall back to the one
        # current frame only when the camera ring has not accumulated enough.
        observed = {
            marker_id: np.median(np.stack(points), axis=0).tolist()
            for marker_id, points in observations.items() if len(points) >= 3
        }
        if len(observed) < 8:
            check = self._calibrator.validate_existing(fallback_frame, hit_input)
            return check, 1
        return self._calibrator.validate_points(observed, hit_input), len(frames)

    def _try_auto_calibrate(self) -> bool:
        """Try to detect markers and compute homography. Returns True if successful."""
        if self._calibrator is None or not self._calibrator.available:
            print(f"[AUTO-CAL] attempt {self._auto_cal_attempts}: calibrator unavailable")
            return False

        frame_bgr = camera_manager.get_latest_frame()
        if frame_bgr is None:
            # Was silent; 2026-11-18 all 8 attempts failed this way in the live async loop.
            print(f"[AUTO-CAL] attempt {self._auto_cal_attempts}: no camera frame "
                  f"(running={getattr(camera_manager, 'running', None)})")
            return False

        result = self._calibrator.detect_and_calibrate(frame_bgr)
        if not result.success:
            print(f"[AUTO-CAL] attempt {self._auto_cal_attempts}: {result.message}")
            return False

        # Never silently replace a validated lens-model calibration (saved by
        # `bench calibration-check --distortion --save`): the fresh plain fit
        # would drop it.  Otherwise back up settings before overwriting.
        from src.engine.settings import load_camera_calibration
        current = load_camera_calibration() or {}
        if current.get("camera_distortion"):
            print(f"[AUTO-CAL] fresh fit OK ({result.message}) but NOT saved: existing calibration has a "
                  "validated lens model; recalibrate with `python3 -m automation.bench calibration-check "
                  "--distortion --save`")
            self._auto_cal_result = "Kalibrering behållen (linsmodell skyddad)"
            # The kept calibration can drift silently (2026-11-19: 6.4 px ≈ 4 mm after re-papering /
            # projector restart dropped live accuracy 14 -> 5 of ~80). Validate it against the markers
            # that are on screen right now and warn loudly; never overwrite here.
            try:
                from src.engine.input.hit_input import hit_input
                check, validation_frames = self._validate_saved_calibration_from_recent_frames(frame_bgr)
                errors = sorted(float(r["error_camera_px"]) for r in (check.get("points") or [])
                                if isinstance(r, dict) and r.get("error_camera_px") is not None)
                median = float(np.median(errors)) if errors and np is not None else float("inf")
                p90 = float(np.percentile(errors, 90)) if errors and np is not None else float("inf")
                # A single misdetected marker can fail the calibrator's strict
                # max-error check even when the saved lens-aware map agrees
                # across the projected board. F2 needs distributed, robust
                # agreement; use per-marker temporal medians, while retaining
                # the strict single-frame check for reporting.
                robust_pass = (
                    bool(check.get("distributed_coverage"))
                    and len(errors) >= 12
                    and median <= 2.5
                    and p90 <= 5.5
                )
                print(
                    f"[AUTO-CAL] robust marker validation: frames={validation_frames} n={len(errors)} "
                    f"median={median:.2f}px p90={p90:.2f}px "
                    f"max={max(errors, default=float('inf')):.2f}px "
                    f"strict={check.get('status')}"
                )
                if not check.get("passed") and not robust_pass:
                    self._auto_cal_result = ("VARNING: sparad kalibrering klarade inte markörkontrollen — kör "
                                             "python3 -m automation.bench calibration-check --distortion --save")
                    print(f"[AUTO-CAL WARNING] {self._auto_cal_result}")
                elif robust_pass:
                    self._auto_cal_result = (
                        f"Kalibrering behållen (linsmodell skyddad; robust markörkontroll "
                        f"n={len(errors)}, median={median:.2f}px, p90={p90:.2f}px)"
                    )
            except Exception as exc:
                print(f"[AUTO-CAL] calibration validation failed: {exc}")
                self._auto_cal_result = f"VARNING: kalibrering kunde inte verifieras ({type(exc).__name__})"
            return True
        try:
            import shutil
            from pathlib import Path
            backup_dir = Path("/data/skjutbana/backups")
            backup_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2("content/settings.json",
                         backup_dir / f"settings.backup_{time.strftime('%Y%m%dT%H%M%S')}_ai_autocal.json")
        except Exception as exc:
            print(f"[AUTO-CAL] backup failed ({exc}); calibration NOT saved")
            self._auto_cal_result = "Kalibrering ej sparad (backup misslyckades)"
            return True
        self._calibrator.save_and_apply(result)
        print(f"[AUTO-CAL] SUCCESS: {result.message}")
        self._auto_cal_result = f"Kalibrering klar: {result.message}"
        return True

    def _build_board_reference(self) -> None:
        """
        Build board reference from white + black exposures.

        White exposure: shows the board as the camera sees it with full projector light.
        Black exposure: shows the board with no projector light (only ambient + LED).

        The difference reveals:
        - High delta pixels = projector-lit surface (paper) — these are the "active" area
        - Low delta pixels = tape/patches/shadows that don't change with projection

        We use the white exposure as scene_reference (best for subtract-based diff)
        and build a mask of "static artifacts" that the detector can ignore.
        """
        if self._ref_white_gray is None:
            print("[AUTO-CAL] No white reference, skipping board reference")
            return

        # White reference = scene reference for hit_scanner
        hit_scanner.scene_reference_gray = self._ref_white_gray.copy()
        hit_scanner.debug_frames["scene_reference"] = self._ref_white_gray
        print(f"[AUTO-CAL] Scene reference set from white exposure: {self._ref_white_gray.shape}")

        if self._ref_black_gray is not None and self._ref_black_gray.shape == self._ref_white_gray.shape:
            if cv2 is not None and np is not None:
                response = cv2.absdiff(self._ref_white_gray, self._ref_black_gray)
                hit_scanner.surface_reference_gray = self._ref_black_gray.copy()
                hit_scanner.debug_frames["surface_reference"] = self._ref_black_gray
                hit_scanner.debug_frames["projector_response"] = response

                # Rebuild artifact suppression mask
                hit_scanner._rebuild_artifact_mask()

                active_pixels = int(np.count_nonzero(response > 15))
                total_pixels = int(response.size)
                pct = 100.0 * active_pixels / max(1, total_pixels)
                mean_response = float(np.mean(response))
                print(f"[AUTO-CAL] Board map: {pct:.0f}% projector-active, "
                      f"mean_response={mean_response:.1f}, shape={response.shape}")
        else:
            print("[AUTO-CAL] No black reference, using white-only scene reference")

    def _update_auto_calibration(self) -> None:
        """State machine for auto-calibration during scene startup."""
        if self._auto_cal_phase is None:
            return

        now = time.time()

        if self._auto_cal_phase == "show_markers":
            self._auto_cal_phase = "wait_settle"
            self._auto_cal_start_ts = now
            return

        if self._auto_cal_phase == "wait_settle":
            if now - self._auto_cal_start_ts < self._auto_cal_settle_s:
                return
            self._auto_cal_phase = "capture"
            return

        if self._auto_cal_phase == "capture":
            self._auto_cal_attempts += 1
            if self._try_auto_calibrate():
                # Success — now capture board reference with multi-exposure
                self._auto_cal_phase = "ref_white_settle"
                self._auto_cal_start_ts = now
                self._ref_white_gray = None
                self._ref_black_gray = None
                print("[AUTO-CAL] Calibration done, capturing board reference (white)...")
                return
            if self._auto_cal_attempts >= self._auto_cal_max_attempts:
                print(f"[AUTO-CAL] FAILED after {self._auto_cal_attempts} attempts")
                self._auto_cal_result = "Autokalibrering misslyckades — kör manuellt via menyn"
                self._auto_cal_phase = None
                self.status_message = self._auto_cal_result
                self.viewport = load_viewport_rect()
                return
            return

        # --- Multi-exposure board reference: white → capture → black → capture → mask ---

        if self._auto_cal_phase == "ref_white_settle":
            # Projector showing white — wait for settle
            if now - self._auto_cal_start_ts < 0.5:
                return
            self._auto_cal_phase = "ref_white_capture"
            return

        if self._auto_cal_phase == "ref_white_capture":
            try:
                frame_bgr = camera_manager.get_latest_frame()
                if frame_bgr is not None and cv2 is not None:
                    self._ref_white_gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
                    print(f"[AUTO-CAL] White reference captured: {self._ref_white_gray.shape}")
            except Exception as exc:
                print(f"[AUTO-CAL] White capture failed: {exc}")
            # Switch to black
            self._auto_cal_phase = "ref_black_settle"
            self._auto_cal_start_ts = now
            print("[AUTO-CAL] Capturing board reference (black)...")
            return

        if self._auto_cal_phase == "ref_black_settle":
            if now - self._auto_cal_start_ts < 0.5:
                return
            self._auto_cal_phase = "ref_black_capture"
            return

        if self._auto_cal_phase == "ref_black_capture":
            try:
                frame_bgr = camera_manager.get_latest_frame()
                if frame_bgr is not None and cv2 is not None:
                    self._ref_black_gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
                    print(f"[AUTO-CAL] Black reference captured: {self._ref_black_gray.shape}")
            except Exception as exc:
                print(f"[AUTO-CAL] Black capture failed: {exc}")

            # Build board mask and scene reference
            self._build_board_reference()

            self._auto_cal_phase = None
            self.status_message = self._auto_cal_result
            self.viewport = load_viewport_rect()
            return

        if self._auto_cal_phase == "done":
            self._auto_cal_phase = None
            self.status_message = self._auto_cal_result
            self.viewport = load_viewport_rect()
            return

    def _reset_shot_state(self, *, clear_synthetic: bool = False) -> None:
        self.awaiting_click = False
        self.ranked_candidates = []
        self.clicked_camera_xy = None
        self.last_learning_result = None
        self._animation_frozen = False
        self._reviewing = False
        self._review_pre_surface = None
        self._review_post_surface = None
        self._pending_click_camera = None
        self._pending_click_phase = None
        self._pending_wait_frames = 0
        self._last_peak_ts = audio_peak_detector.last_peak_ts
        self._handled_shot_peak_ts = 0.0

        self.synthetic_trigger_pending = False
        self.synthetic_trigger_batch_mode = False
        self.synthetic_trigger_screen_xy = None
        self.synthetic_trigger_ready_ts = 0.0
        self.synthetic_pending_hole_spec = None
        self.synthetic_reveal_pending = False
        self.synthetic_reveal_ready_ts = 0.0
        self.synthetic_reveal_ts = 0.0
        self.synthetic_reveal_camera_ts = 0.0
        self.synthetic_post_frames_at_reveal = 0
        self.synthetic_camera_frames_after_reveal = 0
        self.synthetic_last_counted_camera_ts = 0.0

        self.single_synth_round_active = False
        self.single_target_screen_xy = None

        if clear_synthetic and self.synthetic_overlay is not None:
            self.synthetic_overlay.clear()
            self.auto_active_hole_id = None
            self.auto_target_screen_xy = None

        self._set_cursor_visible(True)

    def _ensure_overlay(self, screen: pygame.Surface) -> SyntheticHoleOverlay:
        size = (screen.get_width(), screen.get_height())
        if self.synthetic_overlay is None or self._overlay_size != size:
            self.synthetic_overlay = SyntheticHoleOverlay(size[0], size[1], rng_seed=42)
            self._overlay_size = size
        return self.synthetic_overlay

    def _clear_synthetic_holes(self) -> None:
        if self.synthetic_overlay is not None:
            self.synthetic_overlay.clear()
        self.auto_active_hole_id = None
        self.auto_target_screen_xy = None
        self.single_target_screen_xy = None

    def _enter_review(self, click_camera_xy: tuple[float, float], fresh_post_gray=None) -> None:
        self._reviewing = True
        self._review_pre_surface = None
        self._review_post_surface = None

        gray_pre = self.runtime.pre_shot_gray
        gray_post = fresh_post_gray if fresh_post_gray is not None else self.runtime.post_shot_gray

        # Compute pre-shot offset for diagnostic images
        pre_ts = getattr(self.runtime, '_pre_shot_ts', 0.0)
        shot_ts = getattr(self.runtime, '_shot_ts', 0.0)
        pre_offset_ms = (shot_ts - pre_ts) * 1000 if (pre_ts > 0 and shot_ts > 0) else -1
        has_pre = gray_pre is not None
        has_post = gray_post is not None
        shapes_match = (has_pre and has_post and gray_pre.shape == gray_post.shape)

        if gray_post is None:
            return

        ix, iy = int(round(click_camera_xy[0])), int(round(click_camera_xy[1]))
        h, w = gray_post.shape[:2]
        patch_r = 80
        x0, y0 = max(0, ix - patch_r), max(0, iy - patch_r)
        x1, y1 = min(w, ix + patch_r + 1), min(h, iy + patch_r + 1)
        if x1 <= x0 or y1 <= y0:
            return

        post_patch = gray_post[y0:y1, x0:x1]
        self._review_post_surface = self._gray_patch_to_surface(post_patch)

        pre_patch = None
        if gray_pre is not None and gray_pre.shape == gray_post.shape:
            pre_patch = gray_pre[y0:y1, x0:x1]
            self._review_pre_surface = self._gray_patch_to_surface(pre_patch)

        # Save diagnostic images (pre/post/diff/gif) for offline analysis
        self._save_shot_diagnostic(
            click_camera_xy, pre_patch, post_patch, pre_offset_ms)

    def _save_shot_diagnostic(
        self,
        click_camera_xy: tuple[float, float],
        pre_patch,
        post_patch,
        pre_age_ms: float,
    ) -> None:
        """Save pre/post/diff images + animated GIF for offline analysis."""
        if os.environ.get("SKJUTBANA_TRAINING_SKIP_DIAG_SAVES") == "1":
            return   # measurement-only control arm (main-loop stall study); default off
        if cv2 is None or np is None:
            print("[SHOT-DIAG] cv2/numpy not available, skipping")
            return
        if post_patch is None:
            print("[SHOT-DIAG] No post_patch, skipping")
            return
        if post_patch.size == 0:
            print("[SHOT-DIAG] Empty post_patch, skipping")
            return
        try:
            from pathlib import Path

            diag_dir = Path("content/ai/shot_diag")
            diag_dir.mkdir(parents=True, exist_ok=True)

            # Sequential numbering
            existing = sorted(diag_dir.glob("shot_*.gif")) + sorted(diag_dir.glob("shot_*_post*.png"))
            next_num = 1
            for f in existing:
                try:
                    num = int(f.stem.split("_")[1])
                    next_num = max(next_num, num + 1)
                except (ValueError, IndexError):
                    pass

            base = f"shot_{next_num:04d}"
            ix, iy = int(round(click_camera_xy[0])), int(round(click_camera_xy[1]))

            # Scale up 3x for visibility
            scale = 3
            post_big = cv2.resize(post_patch, None, fx=scale, fy=scale, interpolation=cv2.INTER_NEAREST)

            # Draw crosshair at center of patch (where the click was)
            ph, pw = post_big.shape[:2]
            cx, cy = pw // 2, ph // 2

            # Save post
            post_marked = cv2.cvtColor(post_big, cv2.COLOR_GRAY2BGR)
            cv2.drawMarker(post_marked, (cx, cy), (0, 0, 255), cv2.MARKER_CROSS, 20, 2)
            cv2.putText(post_marked, "POST", (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
            cv2.imwrite(str(diag_dir / f"{base}_post.png"), post_marked)

            if pre_patch is not None and pre_patch.size > 0 and pre_patch.shape == post_patch.shape:
                pre_big = cv2.resize(pre_patch, None, fx=scale, fy=scale, interpolation=cv2.INTER_NEAREST)

                # Save pre
                pre_marked = cv2.cvtColor(pre_big, cv2.COLOR_GRAY2BGR)
                cv2.drawMarker(pre_marked, (cx, cy), (0, 255, 0), cv2.MARKER_CROSS, 20, 2)
                cv2.putText(pre_marked, f"PRE (-{pre_age_ms:.0f}ms)", (8, 22),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
                cv2.imwrite(str(diag_dir / f"{base}_pre.png"), pre_marked)

                # Save diff (amplified)
                diff = cv2.absdiff(pre_big, post_big)
                diff_color = cv2.applyColorMap(
                    cv2.normalize(diff, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8),
                    cv2.COLORMAP_JET,
                )
                cv2.drawMarker(diff_color, (cx, cy), (255, 255, 255), cv2.MARKER_CROSS, 20, 2)
                cv2.putText(diff_color, "DIFF", (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
                cv2.imwrite(str(diag_dir / f"{base}_diff.png"), diff_color)

                # Create animated GIF: pre → post → diff, 500ms per frame
                try:
                    from PIL import Image
                    frames = []
                    for img_bgr in [pre_marked, post_marked, diff_color]:
                        img_rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)
                        frames.append(Image.fromarray(img_rgb))
                    if frames:
                        frames[0].save(
                            str(diag_dir / f"{base}.gif"),
                            save_all=True,
                            append_images=frames[1:],
                            duration=500,
                            loop=0,
                        )
                except ImportError:
                    print("[SHOT-DIAG] PIL not installed, GIF skipped (PNG:s still saved)")
            else:
                # No pre-shot — save post only with warning
                cv2.putText(post_marked, "NO PRE-SHOT", (8, ph - 12),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 1)
                cv2.imwrite(str(diag_dir / f"{base}_post_only.png"), post_marked)

            print(f"[SHOT-DIAG] Saved {base} to content/ai/shot_diag/ at ({ix},{iy})")
        except Exception as exc:
            import traceback
            print(f"[SHOT-DIAG] Save failed: {exc}")
            traceback.print_exc()

    @staticmethod
    def _gray_patch_to_surface(patch) -> pygame.Surface | None:
        if patch is None or patch.size == 0:
            return None
        try:
            if cv2 is not None:
                rgb = cv2.cvtColor(patch, cv2.COLOR_GRAY2RGB)
            else:
                rgb = np.stack([patch, patch, patch], axis=-1)
            h, w = rgb.shape[:2]
            return pygame.image.frombuffer(rgb.tobytes(), (w, h), "RGB")
        except Exception:
            return None

    @staticmethod
    def _save_hole_image(click_camera_xy, post_gray, hole_type: str = "hole", metadata: dict | None = None) -> None:
        """Save the raw post-shot patch as a grayscale PNG with sidecar JSON metadata."""
        if os.environ.get("SKJUTBANA_TRAINING_SKIP_DIAG_SAVES") == "1":
            return   # measurement-only control arm (main-loop stall study); default off
        if post_gray is None or np is None:
            return
        try:
            from pathlib import Path
            import json as _json

            ix, iy = int(round(click_camera_xy[0])), int(round(click_camera_xy[1]))
            h, w = post_gray.shape[:2]
            patch_r = 64  # 128x128 patch
            x0, y0 = max(0, ix - patch_r), max(0, iy - patch_r)
            x1, y1 = min(w, ix + patch_r), min(h, iy + patch_r)

            if x1 <= x0 or y1 <= y0:
                return

            patch = post_gray[y0:y1, x0:x1]
            if patch.size == 0:
                return

            holes_dir = Path("content/ai/holes")
            holes_dir.mkdir(parents=True, exist_ok=True)

            prefix = str(hole_type) + "_"
            existing = sorted(holes_dir.glob(f"{prefix}*.png"))
            next_num = 1
            for f in existing:
                try:
                    num = int(f.stem.replace(prefix, ""))
                    next_num = max(next_num, num + 1)
                except ValueError:
                    pass

            base_name = f"{prefix}{next_num:07d}"
            png_path = holes_dir / f"{base_name}.png"

            if cv2 is not None:
                cv2.imwrite(str(png_path), patch)
            else:
                rgb = np.stack([patch, patch, patch], axis=-1)
                surf = pygame.image.frombuffer(rgb.tobytes(), (rgb.shape[1], rgb.shape[0]), "RGB")
                pygame.image.save(surf, str(png_path))

            # Save sidecar JSON metadata
            meta = dict(metadata) if metadata else {}
            meta["image_file"] = f"{base_name}.png"
            meta["image_type"] = hole_type
            meta["gt_camera_x"] = float(click_camera_xy[0])
            meta["gt_camera_y"] = float(click_camera_xy[1])
            meta["patch_size"] = [int(patch.shape[1]), int(patch.shape[0])]
            json_path = holes_dir / f"{base_name}.json"
            json_path.write_text(_json.dumps(meta, indent=2), encoding="utf-8")
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Round logging & record building
    # ------------------------------------------------------------------
    def _log_round_state(self, round_id: int, state: str) -> None:
        # Only log in non-headless mode to avoid terminal spam during F2
        if not self.auto_headless:
            print(f"[ROUND {round_id}] {state}")

    def _build_round_record(self, ranked_candidates: list[dict[str, Any]], raw_count: int | None = None) -> None:
        """Build and append a RoundRecord from current state. Single source of truth."""
        if not self.auto_training_enabled or self.auto_target_screen_xy is None:
            return

        self.current_round_id += 1
        rid = self.current_round_id

        # Ground truth
        gt_sx = float(self.auto_target_screen_xy[0])
        gt_sy = float(self.auto_target_screen_xy[1])
        projected = project_screen_point(gt_sx, gt_sy)
        gt_cx, gt_cy = float(projected.camera_x), float(projected.camera_y)

        match_radius = float(self.runtime.settings.get("click_match_radius_px", 42.0))

        # Candidate counts:
        # raw = from hit_scanner (after contour filtering but before AI noise rejection)
        # ranked = after noise rejection + AI ranking (what the user/auto-click sees)
        if raw_count is None:   # the round's own raw list (runtime.latest_candidates first), see _complete_round
            raw_count = getattr(self, "_last_raw_candidate_count", None)
        if raw_count is None:
            raw_count = len(list(hit_scanner.last_candidates)) if hasattr(hit_scanner, "last_candidates") else 0
        ranked_count = len(ranked_candidates)

        # Detection results
        nearest_dist = 9999.0
        nearest_rank = 999
        for cand in ranked_candidates:
            cx = float(cand.get("camera_x", 0.0))
            cy = float(cand.get("camera_y", 0.0))
            d = math.hypot(cx - gt_cx, cy - gt_cy)
            if d < nearest_dist:
                nearest_dist = d
                nearest_rank = int(cand.get("rank", 999))

        found = nearest_dist <= match_radius
        top1_correct = found and nearest_rank == 1
        top3_correct = found and nearest_rank <= 3

        # AI guess pre-facit (top-1 candidate before training click)
        ai_guess_cx = 0.0
        ai_guess_cy = 0.0
        ai_guess_dist = 9999.0
        ai_guess_correct = False
        if ranked_candidates:
            top = ranked_candidates[0]
            ai_guess_cx = float(top.get("camera_x", 0.0))
            ai_guess_cy = float(top.get("camera_y", 0.0))
            ai_guess_dist = math.hypot(ai_guess_cx - gt_cx, ai_guess_cy - gt_cy)
            ai_guess_correct = ai_guess_dist <= match_radius

        rec = RoundRecord(
            round_id=rid,
            timestamp=time.time(),
            gt_screen_x=gt_sx,
            gt_screen_y=gt_sy,
            gt_camera_x=gt_cx,
            gt_camera_y=gt_cy,
            candidate_count_raw=raw_count,
            candidate_count_ranked=ranked_count,
            found=found,
            top1_correct=top1_correct,
            top3_correct=top3_correct,
            nearest_dist=nearest_dist,
            ai_guess_camera_x=ai_guess_cx,
            ai_guess_camera_y=ai_guess_cy,
            ai_guess_dist_to_gt=ai_guess_dist,
            ai_guess_correct=ai_guess_correct,
            sampling_mode=self.runtime.sampling_mode,
            match_radius_px=match_radius,
            background_mode=self.MODE_NAMES[self.bg_mode_index],
        )
        self.round_records.append(rec)
        self._log_round_state(rid, "candidates_ranked")

    # ------------------------------------------------------------------
    # Auto report (all stats from round_records — single source of truth)
    # ------------------------------------------------------------------
    def _build_auto_report(self) -> None:
        records = self.round_records
        total = len(records)

        # --- 5.4: Session summary logging + mismatch check ---
        funnel_count = len(self.runtime.funnel.shots)
        print(f"[SESSION END] round_id={self.current_round_id}, round_records={total}, funnel_shots={funnel_count}")
        if not (self.current_round_id == total == funnel_count):
            print(f"[MISMATCH] round_id={self.current_round_id}, records={total}, funnel={funnel_count}")

        if total == 0:
            self.auto_report_lines = ["Autoträning klar", "", "Inga rundor loggade."]
            self.auto_report_visible = True
            return

        # Core stats from round_records
        found = sum(1 for r in records if r.found)
        top1 = sum(1 for r in records if r.top1_correct)
        top3 = sum(1 for r in records if r.top3_correct)
        missed = total - found
        dists = [r.nearest_dist for r in records if r.nearest_dist < 9000]
        avg_dist = sum(dists) / len(dists) if dists else 0.0

        # AI guess pre-facit stats
        records_with_cands = [r for r in records if r.candidate_count_ranked > 0]
        ai_correct = sum(1 for r in records if r.ai_guess_correct)
        ai_dists = [r.ai_guess_dist_to_gt for r in records_with_cands if r.ai_guess_dist_to_gt < 9000]
        ai_avg_dist = sum(ai_dists) / len(ai_dists) if ai_dists else 0.0

        # Candidate count stats
        raw_counts = [r.candidate_count_raw for r in records]
        avg_cands = sum(raw_counts) / len(raw_counts) if raw_counts else 0.0
        min_cands = min(raw_counts) if raw_counts else 0
        max_cands = max(raw_counts) if raw_counts else 0
        zero_cands = sum(1 for c in raw_counts if c == 0)
        over_50 = sum(1 for c in raw_counts if c > 50)
        over_100 = sum(1 for c in raw_counts if c > 100)
        over_200 = sum(1 for c in raw_counts if c > 200)

        lines: list[str] = [
            f"Autoträning klar — {time.strftime('%Y-%m-%d %H:%M')}",
            f"Bakgrund: {self.MODE_NAMES[self.bg_mode_index]} | Sampling: {self.runtime.sampling_mode} | {total} rundor"
            f" | {self._content.status_text()}",
            "",
            f"Iterationer: {total}",
            f"Hittade hålet: {found}/{total} ({100.0 * found / total:.1f}%)",
            f"Top-1 rätt: {top1}/{total} ({100.0 * top1 / total:.1f}%)",
            f"Top-3 rätt: {top3}/{total} ({100.0 * top3 / total:.1f}%)",
            f"Missade: {missed}/{total}",
            f"Medelavstånd närmaste: {avg_dist:.1f} px" if dists else "Medelavstånd: n/a",
            "",
            "--- AI-gissning (före facit) ---",
            f"AI guess correct: {ai_correct}/{total} ({100.0 * ai_correct / total:.1f}%)",
            f"AI guess medelavstånd: {ai_avg_dist:.1f} px" if ai_dists else "AI guess medelavstånd: n/a",
        ]

        # First-100 vs Last-100 comparison (only if >= 200 rounds)
        if total >= 200:
            first100 = records[:100]
            last100 = records[-100:]
            f_found = sum(1 for r in first100 if r.found)
            l_found = sum(1 for r in last100 if r.found)
            f_top1 = sum(1 for r in first100 if r.top1_correct)
            l_top1 = sum(1 for r in last100 if r.top1_correct)
            f_ai = sum(1 for r in first100 if r.ai_guess_correct)
            l_ai = sum(1 for r in last100 if r.ai_guess_correct)
            f_dists = [r.nearest_dist for r in first100 if r.nearest_dist < 9000]
            l_dists = [r.nearest_dist for r in last100 if r.nearest_dist < 9000]
            f_avg = sum(f_dists) / len(f_dists) if f_dists else 0.0
            l_avg = sum(l_dists) / len(l_dists) if l_dists else 0.0
            lines += [
                "",
                "--- Första 100 vs Sista 100 ---",
                f"  Found:     {f_found} → {l_found}",
                f"  Top-1:     {f_top1} → {l_top1}",
                f"  AI guess:  {f_ai} → {l_ai}",
                f"  Avg dist:  {f_avg:.1f} → {l_avg:.1f} px",
            ]

        # Candidate count stats
        lines += [
            "",
            "--- Kandidatstatistik ---",
            f"Medel: {avg_cands:.1f} | Min: {min_cands} | Max: {max_cands}",
            f"Noll-kandidat-rundor: {zero_cands}",
            f">50: {over_50} | >100: {over_100} | >200: {over_200}",
        ]

        # Block statistics per 100 shots (only if > 100 rounds)
        if total > 100:
            import math as _math
            n_blocks = _math.ceil(total / 100)
            lines += ["", "--- Blockstatistik (per 100 skott) ---"]
            lines.append("Block  Found  Top1  Top3  AIguess  AvgDist")
            for b in range(n_blocks):
                start = b * 100
                end = min(start + 100, total)
                block = records[start:end]
                b_found = sum(1 for r in block if r.found)
                b_top1 = sum(1 for r in block if r.top1_correct)
                b_top3 = sum(1 for r in block if r.top3_correct)
                b_ai = sum(1 for r in block if r.ai_guess_correct)
                b_dists = [r.nearest_dist for r in block if r.nearest_dist < 9000]
                b_avg = sum(b_dists) / len(b_dists) if b_dists else 0.0
                block_label = f"{start + 1}-{end}"
                lines.append(f"  {block_label:<8} {b_found:>4}  {b_top1:>4}  {b_top3:>4}  {b_ai:>7}  {b_avg:>7.1f}")

        # Funnel diagnostics summary
        lines += self._live_report_lines()
        artefact = self._live_write_artifacts()
        if artefact:
            lines.append(f"Körning sparad: {artefact}")

        funnel_lines = self.runtime.funnel.format_summary_lines()
        lines += ["", "--- Funnel-diagnostik ---"] + funnel_lines

        lines.append("")
        lines.append("Klicka eller tryck en tangent för att stänga rapporten.")

        self.auto_report_lines = lines
        self.auto_report_visible = True

        # Save CSV report with round_records as source of truth
        try:
            bg_mode = self.MODE_NAMES[self.bg_mode_index]
            n_rounds = len(self.round_records)
            csv_label = f"bench_{bg_mode}_{n_rounds}r"
            csv_path = self.runtime.funnel.save_csv(csv_label, round_records=self.round_records)
            if csv_path:
                self.auto_report_lines.insert(-1, f"CSV sparad: {csv_path.name}")
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Synthetic shot setup / firing
    # ------------------------------------------------------------------
    def _toggle_auto_training(self, headless: bool = False) -> None:
        # F2 labels each projected synthetic hole through the saved screen→camera
        # mapping. Never collect or learn those labels until this scene's ArUco
        # calibration was freshly accepted or its validated lens-aware mapping
        # passed the on-screen marker check.
        if not self.auto_training_enabled:
            calibration_result = str(getattr(self, "_auto_cal_result", ""))
            calibration_ok = calibration_result.startswith(("Kalibrering klar:", "Kalibrering behållen"))
            if not calibration_ok:
                detail = calibration_result or "ingen verifierad kamerakalibrering"
                self.status_message = f"Autoträning spärrad: {detail}. Kalibrera kameran först."
                print(f"[AI-TEST] F2 blocked: {self.status_message}")
                return
        was_headless = self.auto_headless
        self.auto_training_enabled = not self.auto_training_enabled
        self.auto_headless = headless if self.auto_training_enabled else was_headless
        self.auto_report_visible = False
        self.auto_report_lines = []

        if self.auto_training_enabled:
            self._hard_reset_detection_state()
            # Re-enable after reset (reset clears these)
            self.auto_training_enabled = True
            self.auto_headless = headless
            self.auto_iteration = 0
            # live-emission scoring and AR15 bursts for every auto run
            self._live = None
            self._live_subscribe()
            # F2 = matrix run: the same number of rounds on every background
            # (total rounds stay auto_target_iterations, e.g. from startAITraining)
            self._matrix_modes = list(range(len(self.MODE_NAMES))) if headless else None
            if headless:
                per_bg = max(1, int(self.auto_target_iterations) // len(self.MODE_NAMES))
                self.auto_target_iterations = per_bg * len(self.MODE_NAMES)
            self.auto_phase = "waiting_next"
            self.auto_next_iteration_ts = time.time() + 0.2
            mode_label = "headless" if headless else "visuell"
            self.status_message = f"Autoträning startad ({mode_label}, F1/F2 stoppar)."
        else:
            self.auto_phase = "idle"
            self.status_message = "Autoträning stoppad."
            self._reset_shot_state(clear_synthetic=True)
            if was_headless:
                # Keep F2 visually clean after a stop; stale candidates must
                # not remain projected as hundreds of crosses.
                hit_visualizer.clear_all()

    def _choose_auto_screen_point(self, vp: pygame.Rect) -> tuple[int, int]:
        mode = self.runtime.sampling_mode
        sampler = SAMPLING_MODES.get(mode)
        if sampler is None:
            print(f"[AI-TRAINING] Unknown sampling_mode '{mode}', using center_bias")
            sampler = _sample_center_bias
        return sampler(vp)

    def _start_auto_iteration(self, screen: pygame.Surface) -> None:
        if self.auto_iteration >= self.auto_target_iterations:
            self.auto_training_enabled = False
            self.auto_phase = "idle"
            self._build_auto_report()
            return

        matrix = getattr(self, "_matrix_modes", None)
        if matrix:
            per_bg = max(1, self.auto_target_iterations // len(matrix))
            wanted = matrix[min(self.auto_iteration // per_bg, len(matrix) - 1)]
            if wanted != self.bg_mode_index:
                # switch background between rounds and let the camera settle
                self.bg_mode_index = wanted
                self.background_settle_until_ts = time.time() + max(self.background_settle_delay_s, 0.6)
        self._log_round_state(self.current_round_id + 1, "round_started")
        self._live_round_start()
        vp = self.viewport or pygame.Rect(0, 0, screen.get_width(), screen.get_height())
        target_xy = self._choose_auto_screen_point(vp)
        if self._trigger_synthetic_shot_at(screen, target_xy, batch_mode=True):
            self.auto_phase = "waiting_fire"

    def _trigger_synthetic_shot_at(
        self,
        screen: pygame.Surface,
        screen_xy: tuple[int, int],
        *,
        batch_mode: bool,
    ) -> bool:
        now = time.time()
        if now - self.auto_last_trigger_ts < self.auto_min_trigger_gap_s:
            return False

        overlay = self._ensure_overlay(screen)
        if not batch_mode:
            self._clear_synthetic_holes()

        sx = int(round(screen_xy[0]))
        sy = int(round(screen_xy[1]))

        if batch_mode:
            self.auto_target_screen_xy = (sx, sy)
        else:
            self.single_synth_round_active = True
            self.single_target_screen_xy = (sx, sy)

        # Hole profile (F8): co2/airgun = measured real-hole stamp (multiplicative
        # darkening, radius = equivalent screen-px core radius); legacy = old
        # procedural kinds. Falls back to legacy when the stamp library is missing.
        hole_kind, radius_px = self._content.choose_hole(random)
        self._last_selected_hole_profile = getattr(self._content, "last_selected_profile", self._content.effective_hole_profile())

        # Store the hole, but do NOT render it yet. The real-world sequence is:
        # audio peak / pre-shot snapshot first, then the physical hole appears
        # in the following camera frames. The old order rendered the hole about
        # 200 ms before the audio event, poisoning both temporal detection and
        # AI training on animated backgrounds.
        self.synthetic_pending_hole_spec = {
            "x": sx,
            "y": sy,
            "kind": hole_kind,
            "radius_px": radius_px,
            "strength": self._content.hole_strength(random),
            "opacity": random.uniform(0.94, 1.0),
        }

        if batch_mode:
            self._log_round_state(self.current_round_id + 1, "hole_scheduled")
            self._object_targets = []
            self._add_object_target((sx, sy))

        # Hide cursor before the camera sees the setup.
        self._set_cursor_visible(False)

        self.synthetic_trigger_pending = True
        self.synthetic_trigger_batch_mode = batch_mode
        self.synthetic_trigger_screen_xy = (sx, sy)
        self.synthetic_trigger_ready_ts = max(
            now + self.synthetic_trigger_delay_s,
            self.background_settle_until_ts,
        )

        if batch_mode:
            self.status_message = (
                f"Autoträning {self.auto_iteration + 1}/{self.auto_target_iterations}: "
                "väntar på kamerasettling..."
            )
        else:
            self.status_message = "Syntetisk runda förbereds..."
        return True

    def _flash_reference_pending(self, now: float) -> bool:
        """Black F2 rounds: hold the synthetic shot until the precision flash has a valid reference.

        The engine only flashes a burst when a reference flash exists; the policy turns on (and resets the
        reference) when a black round starts, so a shot fired right away got no flash and the post frames
        fell back to camera_ring_after_projector_settle (F2 run 2026-11-24).  Bounded wait, then proceed.
        """
        if self.precision_flash != "on":
            return False
        try:
            from src.engine.precision_flash import get_controller
            controller = get_controller()
        except Exception:
            return False
        if controller is None or not getattr(controller, "enabled", False) or getattr(controller, "reference", None) is not None:
            self._flash_ref_wait_since = None
            return False
        since = getattr(self, "_flash_ref_wait_since", None)
        if since is None:
            self._flash_ref_wait_since = since = now
        if now - since > float(self.runtime.settings.get("f2_flash_reference_wait_s", 6.0)):
            print("[AI-TRAINING] F2 black round: no valid precision-flash reference after wait; shot proceeds", flush=True)
            self._flash_ref_wait_since = None
            return False
        return True

    def _fire_pending_synthetic_shot(self) -> bool:
        if not self.synthetic_trigger_pending:
            return False

        batch_mode = self.synthetic_trigger_batch_mode
        event_ts = time.time()
        if self._flash_reference_pending(event_ts):
            self.synthetic_trigger_ready_ts = event_ts + 0.1   # retry; the reference flash needs a quiet range
            return False
        self._flash_ref_wait_since = None

        # Same path as a real shot: the event is queued in the audio detector and
        # dispatched by the live loop (shot-critical controller -> HitScanner ->
        # emission / precision flash).  Previously HitScanner was called directly,
        # bypassing audio dispatch timing and double-shot handling.
        # Rig timing realism: here the hole becomes visible ~reveal delay + one frame +
        # projector latency (~40 ms) AFTER this call, while a real pellet hole appears
        # ~15-25 ms after the audio peak.  Stamp the audio event later by the difference
        # so PRE/POST timing relative to the peak matches physics (measured 2026-11-18:
        # without it the hole first showed 0.17-0.33 s after the peak vs ~0.10-0.15 s
        # physically).  PRE (>= 0.08 s before the peak) still cannot contain the hole.
        peak_ts = event_ts + self._audio_align_s()
        if audio_peak_detector.inject_synthetic_event(peak_ts) is None:
            # rejected by the audio cooldown, exactly like a real peak: retry next frame
            self.synthetic_trigger_ready_ts = event_ts + 0.02
            return False
        self._live_round_shot(peak_ts, self.synthetic_trigger_screen_xy)
        self._schedule_burst(event_ts)

        self.synthetic_trigger_pending = False
        self._animation_frozen = True

        # Do not reveal the hole in the same update call as the audio event. A
        # short delay models the remaining pellet travel/audio-block latency and
        # guarantees that HitScanner's pre-shot snapshot cannot contain the new
        # hole. The reveal itself is handled by _reveal_pending_synthetic_hole.
        self.synthetic_reveal_pending = True
        self.synthetic_reveal_ready_ts = event_ts + self.synthetic_hole_delay_s
        self.synthetic_reveal_ts = 0.0
        self.synthetic_reveal_camera_ts = float(self.runtime.latest_camera_frame_ts)
        self.synthetic_post_frames_at_reveal = int(self.runtime.post_shot_frame_count)
        self.synthetic_camera_frames_after_reveal = 0
        self.synthetic_last_counted_camera_ts = self.synthetic_reveal_camera_ts

        self._last_peak_ts = peak_ts
        self.auto_last_trigger_ts = event_ts

        if batch_mode:
            self.auto_phase = "waiting_reveal"
            self._log_round_state(self.current_round_id + 1, "shot_triggered")
            self.status_message = (
                f"Autoträning {self.auto_iteration + 1}/{self.auto_target_iterations}: "
                "ljudtrigger registrerad, väntar på kulans träff..."
            )
        else:
            self.status_message = "Ljudtrigger registrerad, väntar på syntetisk träff..."

        return True

    def _reveal_pending_synthetic_hole(self) -> bool:
        """Render the pending hole after the audio event and start frame wait."""
        if not self.synthetic_reveal_pending:
            return False
        spec = self.synthetic_pending_hole_spec
        if spec is None or self.synthetic_overlay is None:
            self.synthetic_reveal_pending = False
            self.status_message = "Syntetiskt skott saknade håldata."
            self.auto_training_enabled = False
            self.auto_phase = "idle"
            self._set_cursor_visible(True)
            return False

        self.synthetic_pending_hole_spec = None
        self.synthetic_reveal_pending = False
        self.synthetic_reveal_ts = time.time()
        self.synthetic_reveal_camera_ts = float(self.runtime.latest_camera_frame_ts)
        self.synthetic_post_frames_at_reveal = int(self.runtime.post_shot_frame_count)
        self.synthetic_camera_frames_after_reveal = 0
        self.synthetic_last_counted_camera_ts = self.synthetic_reveal_camera_ts

        self.auto_active_hole_id = self.synthetic_overlay.add_hole(
            int(spec["x"]),
            int(spec["y"]),
            kind=str(spec["kind"]),
            radius_px=float(spec["radius_px"]),
            strength=float(spec["strength"]),
            opacity=float(spec["opacity"]),
        )
        rendered_hole = self.synthetic_overlay._holes.get(self.auto_active_hole_id)
        self._last_synthetic_hole_provenance = {
            "profile": getattr(self, "_last_selected_hole_profile", self._content.effective_hole_profile()),
            "kind": str(spec["kind"]), "radius_px": float(spec["radius_px"]),
            "strength": float(spec["strength"]), "opacity": float(spec["opacity"]),
            "rotation_deg": float(rendered_hole.rotation_deg) if rendered_hole else None,
            "stamp_seed": int(rendered_hole.seed) if rendered_hole else None,
        }
        # Optional game shot reactions (F7, default off).
        self._content.on_hole_revealed(int(spec["x"]), int(spec["y"]))
        batch_mode = self.synthetic_trigger_batch_mode
        if batch_mode:
            self._log_round_state(self.current_round_id + 1, "hole_revealed_after_peak")
            self.auto_phase = "waiting_detection"
        print(
            f"[AI SYNTH] peak={self._last_peak_ts:.6f} reveal={self.synthetic_reveal_ts:.6f} "
            f"delay_ms={(self.synthetic_reveal_ts - self._last_peak_ts) * 1000.0:.1f} "
            f"screen=({int(spec['x'])},{int(spec['y'])}) kind={spec['kind']}"
        )
        self.status_message = (
            f"Autoträning {self.auto_iteration + 1}/{self.auto_target_iterations}: "
            "träff visad, väntar på kamerabilder..."
            if batch_mode else "Syntetisk träff visad, väntar på kamerabilder..."
        )
        return True

    def _update_synthetic_camera_progress(self) -> None:
        """Count unique camera frames observed after the synthetic hole appeared.

        This deliberately does not depend on AIRuntime's bounded post-shot list.
        That list may already contain frames, may reach its size limit, or the
        scanner may close the shot context before the training scene evaluates
        it. The monotonically increasing camera timestamp is the authoritative
        signal that a genuinely new image has reached the application.
        """
        if self.synthetic_reveal_ts <= 0.0:
            return
        camera_ts = float(self.runtime.latest_camera_frame_ts)
        if camera_ts <= 0.0:
            return
        if camera_ts > self.synthetic_last_counted_camera_ts + 1e-6:
            self.synthetic_camera_frames_after_reveal += 1
            self.synthetic_last_counted_camera_ts = camera_ts

    def _synthetic_camera_window_ready(self, now: float) -> bool:
        """Return True after enough new camera frames, or after timeout."""
        if self.synthetic_reveal_ts <= 0.0:
            return False
        self._update_synthetic_camera_progress()
        frames_ready = self.synthetic_camera_frames_after_reveal >= self.synthetic_min_camera_frames_after_reveal
        time_ready = now - self.synthetic_reveal_ts >= SYNTHETIC_MIN_SETTLE_SECONDS
        if frames_ready and time_ready:
            return True
        # Timeout is independent of runtime.has_new_shot. Otherwise a scanner
        # timeout could make the training scene wait forever.
        return now - self.synthetic_reveal_ts >= self.synthetic_detection_timeout_s

    # ------------------------------------------------------------------
    # Shot bursts (AR15 doubles/strings) and live-emission scoring
    # ------------------------------------------------------------------
    # The game receives hits through hit_input (push_camera_hit, or the precision
    # flash).  These helpers record exactly those deliveries and score them
    # against the synthetic ground truth in millimetres, separately from the AI
    # candidate-ranking statistics above.
    BURST_GAPS_S = {"double": (0.15, 0.30), "string3": (0.25, 0.50)}

    def _live_state(self) -> dict:
        state = getattr(self, "_live", None)
        if state is None:
            state = self._live = dict(rounds=[], hits=[], burst_queue=[], subscribed=False)
        return state

    def _live_subscribe(self) -> None:
        state = self._live_state()
        if not state["subscribed"]:
            hit_input.subscribe(self._on_live_hit)
            state["subscribed"] = True

    def _live_unsubscribe(self) -> None:
        state = self._live_state()
        if state["subscribed"]:
            hit_input.unsubscribe(self._on_live_hit)
            state["subscribed"] = False

    def _on_live_hit(self, event) -> None:
        if getattr(event, "source", None) != "camera":
            return
        self._live_state()["hits"].append(dict(
            ts=float(getattr(event, "timestamp", time.time())),
            peak_ts=getattr(event, "shot_peak_ts", None),
            shot_id=getattr(event, "shot_id", None),
            scanner_state=getattr(event, "shot_scanner_state", None),
            screen_x=float(event.screen_x), screen_y=float(event.screen_y),
            camera_x=float(event.camera_x), camera_y=float(event.camera_y)))

    def _live_round_start(self) -> None:
        if not self.auto_training_enabled:
            return
        self._live_state()["rounds"].append(dict(start=time.time(), shots=[],
                                                 background=self.MODE_NAMES[self.bg_mode_index]))

    def _live_round_shot(self, fire_ts: float, screen_xy) -> None:
        state = self._live_state()
        if not self.auto_training_enabled or not state["rounds"] or screen_xy is None:
            return
        projected = project_screen_point(float(screen_xy[0]), float(screen_xy[1]))
        for t in (getattr(self, "_object_targets", None) or []):
            if abs(t["hole"][0] - float(screen_xy[0])) < 0.5 and abs(t["hole"][1] - float(screen_xy[1])) < 0.5:
                t["fire_ts"] = float(fire_ts)
                self._all_object_targets = getattr(self, "_all_object_targets", []) + [t]
        state["rounds"][-1]["shots"].append(dict(
            fire_ts=float(fire_ts), screen_x=float(screen_xy[0]), screen_y=float(screen_xy[1]),
            camera_x=float(projected.camera_x), camera_y=float(projected.camera_y)))

    def _schedule_burst(self, first_ts: float) -> None:
        """Plan extra shots of a double/string after the first one (auto rounds only)."""
        state = self._live_state()
        state["burst_queue"] = []
        if not (self.auto_training_enabled and self.synthetic_trigger_batch_mode):
            return
        # One labelled F2 round represents one known synthetic impact. Bursts
        # overlap camera processing and make the per-round ground truth
        # ambiguous; manual/visible auto rounds retain their burst simulation.
        if self.auto_headless:
            return
        mix = self.runtime.settings.get("burst_mix", {"single": 0.5, "double": 0.3, "string3": 0.2})
        kinds, weights = zip(*[(k, float(v)) for k, v in mix.items() if k in ("single", "double", "string3")])
        kind = random.choices(kinds, weights=weights, k=1)[0]
        extra = {"single": 0, "double": 1, "string3": 2}[kind]
        spec = dict(self.synthetic_pending_hole_spec or {})
        vp = self.viewport or pygame.Rect(0, 0, 800, 600)
        t = first_ts
        for _ in range(extra):
            t += random.uniform(*self.BURST_GAPS_S[kind])
            x, y = self._choose_auto_screen_point(vp)
            state["burst_queue"].append(dict(fire_ts=t, xy=(int(x), int(y)), spec=dict(spec, x=int(x), y=int(y)),
                                             fired=False, revealed=False, reveal_ts=None))
            self._add_object_target((int(x), int(y)))
        if state["rounds"]:
            state["rounds"][-1]["burst"] = kind

    # ------------------------------------------------------------------
    # Game object hint (test of the OBJECT path): SKJUTBANA_AI_TEST_OBJECT_HINT_PX=<screen px radius>
    # gives every scheduled hole a square target region around an aim point drawn uniformly within
    # radius/2 of the hole BEFORE the shot (like a game target the shooter aims at).
    # SKJUTBANA_AI_TEST_OBJECT_MODE=regions (search regions only) | object_hit (OBJECT_HIT query).
    # ------------------------------------------------------------------
    def _object_hint_px(self) -> float:
        try:
            return max(0.0, float(os.environ.get("SKJUTBANA_AI_TEST_OBJECT_HINT_PX", "0") or 0))
        except ValueError:
            return 0.0

    def _add_object_target(self, screen_xy) -> None:
        r = self._object_hint_px()
        if r <= 0:
            return
        targets = getattr(self, "_object_targets", None)
        if targets is None:
            targets = self._object_targets = []
        ang, dist = random.uniform(0, 2 * math.pi), random.uniform(0, r / 2.0)
        aim = (float(screen_xy[0]) + dist * math.cos(ang), float(screen_xy[1]) + dist * math.sin(ang))
        self._object_seq = getattr(self, "_object_seq", 0) + 1
        targets.append(dict(id=f"aitest_{self._object_seq}", aim=aim, hole=(float(screen_xy[0]), float(screen_xy[1]))))
        self._ensure_object_listener()

    def get_hit_regions(self):
        r = self._object_hint_px()
        targets = getattr(self, "_object_targets", None) or []
        if r <= 0 or not targets:
            return ()
        from src.engine.input.hit_regions import HitRegion, object_hit_regions
        vp = self.viewport or pygame.Rect(0, 0, 800, 600)
        regions = tuple(HitRegion(object_id=t["id"], x=t["aim"][0] - vp.x - r, y=t["aim"][1] - vp.y - r,
                                  width=2 * r, height=2 * r, role="target") for t in targets)
        if os.environ.get("SKJUTBANA_AI_TEST_OBJECT_MODE", "regions") == "object_hit":
            return object_hit_regions(regions)
        return regions

    def _ensure_object_listener(self) -> None:
        if getattr(self, "_object_listener", None) is not None:
            return
        from src.engine.events.event_bus import event_bus
        self._object_results = []

        def on_event(message):
            if message.get("event") != "physical.object_result":
                return
            data = message.get("data") or {}
            dec = data.get("object_decision") or {}
            hyp = dec.get("hypothesis") or {}
            self._object_results.append(dict(ts=float(message.get("timestamp", time.time())),
                                             shot_id=data.get("shot_id"), state=dec.get("state"),
                                             object_id=dec.get("object_id"), reason=dec.get("reason"),
                                             camera_xy=hyp.get("camera_xy")))
        self._object_listener = on_event
        event_bus.subscribe(on_event)

    def _object_report_lines(self) -> list[str]:
        results = list(getattr(self, "_object_results", []) or [])
        if not results:
            return []
        from collections import Counter
        states = Counter(r["state"] for r in results)
        fired = {t["id"]: t for t in (getattr(self, "_all_object_targets", []) or [])}
        correct = wrong = 0
        hit_targets = set()
        for r in results:
            if r["state"] != "OBJECT_HIT":
                continue
            t = fired.get(r["object_id"])
            if t is not None and 0.0 <= r["ts"] - t.get("fire_ts", -1e9) <= 3.0:
                correct += 1
                hit_targets.add(t["id"])
            else:
                wrong += 1
        lines = ["--- Objektläge (målområde ±%.0f px, %s) ---" % (
                     self._object_hint_px(), os.environ.get("SKJUTBANA_AI_TEST_OBJECT_MODE", "regions")),
                 "Objektbeslut: " + ", ".join(f"{k}={v}" for k, v in sorted(states.items(), key=str)),
                 f"OBJECT_HIT rätt objekt: {correct} | fel objekt: {wrong} | skjutna mål med rätt objektträff: "
                 f"{len(hit_targets)}/{len(fired)}"]
        self._object_summary = dict(correct=correct, wrong=wrong, targets=len(fired), hit_targets=len(hit_targets),
                                    states=dict(states), results=results)
        return lines

    def _audio_align_s(self) -> float:
        """Synthetic audio timestamp offset (s) aligning the projected hole with physics."""
        try:
            return float(self.runtime.settings.get("synthetic_audio_align_s", 0.06))
        except Exception:
            return 0.06

    def _burst_busy(self) -> bool:
        return any(not item["revealed"] for item in self._live_state()["burst_queue"])

    def _process_burst_queue(self, now: float) -> None:
        for item in self._live_state()["burst_queue"]:
            if not item["fired"] and now >= item["fire_ts"]:
                peak_ts = now + self._audio_align_s()     # same rig-latency alignment as the first shot
                if audio_peak_detector.inject_synthetic_event(peak_ts) is None:
                    continue                      # audio cooldown, retry next frame (as for a real shot)
                item["fired"], item["reveal_ts"] = True, now + self.synthetic_hole_delay_s
                self._last_peak_ts = peak_ts
                self._live_round_shot(peak_ts, item["xy"])
            if item["fired"] and not item["revealed"] and now >= item["reveal_ts"] and not self.synthetic_reveal_pending:
                item["revealed"] = True
                self.synthetic_pending_hole_spec = item["spec"]
                self.synthetic_reveal_pending = True
                self._reveal_pending_synthetic_hole()

    def _live_score(self) -> dict:
        """Match game-delivered camera hits to synthetic holes per round (screen space, mm)."""
        state = self._live_state()
        rounds = state["rounds"]
        vp = self.viewport or pygame.Rect(0, 0, 800, 600)
        try:
            from src.engine.settings import load_viewport_physical_width_cm
            px_per_mm = vp.w / (float(load_viewport_physical_width_cm()) * 10.0)
        except Exception:
            px_per_mm = vp.w / 1000.0
        radius_mm = float(self.runtime.settings.get("live_match_radius_mm", 5.0))
        holes = hits_ok = false_hits = 0
        errors_mm, by_bg = [], {}
        for i, rnd in enumerate(rounds):
            start = rnd["start"]
            end = rounds[i + 1]["start"] if i + 1 < len(rounds) else float("inf")
            # assign by shot time (peak) when known, else by arrival time
            mine = [h for h in state["hits"]
                    if start <= float(h["peak_ts"] if h["peak_ts"] is not None else h["ts"]) < end]
            used = set()
            pairs = sorted((math.hypot(h["screen_x"] - s["screen_x"], h["screen_y"] - s["screen_y"]) / px_per_mm, hi, si)
                           for hi, h in enumerate(mine) for si, s in enumerate(rnd["shots"]))
            matched = {}
            for dist, hi, si in pairs:
                if dist > radius_mm or hi in used or si in matched:
                    continue
                used.add(hi); matched[si] = dist
            bg = by_bg.setdefault(rnd["background"], dict(holes=0, hits=0, false=0))
            holes += len(rnd["shots"]); hits_ok += len(matched); false_hits += len(mine) - len(used)
            bg["holes"] += len(rnd["shots"]); bg["hits"] += len(matched); bg["false"] += len(mine) - len(used)
            errors_mm += list(matched.values())
        errors_mm.sort()
        return dict(holes=holes, hits=hits_ok, false=false_hits, radius_mm=radius_mm,
                    median_error_mm=errors_mm[len(errors_mm) // 2] if errors_mm else None, by_background=by_bg)

    def _live_report_lines(self) -> list[str]:
        s = self._live_score()
        if not s["holes"]:
            return []
        pct = 100.0 * s["hits"] / s["holes"]
        lines = ["", f"--- Spelets träffar (live-väg, ±{s['radius_mm']:.0f} mm) ---",
                 f"Rätt: {s['hits']}/{s['holes']} ({pct:.1f}%) | Missade: {s['holes'] - s['hits']} | "
                 f"Falska/extra: {s['false']}",
                 f"Medianfel: {s['median_error_mm']:.1f} mm" if s["median_error_mm"] is not None else "Medianfel: n/a"]
        if len(s["by_background"]) > 1:
            for bg, v in s["by_background"].items():
                lines.append(f"  {bg:<16} {v['hits']:>3}/{v['holes']:<3} falska {v['false']}")
        lines += self._object_report_lines()
        return lines

    def _live_write_artifacts(self) -> str | None:
        """Write rounds/hits (and GT for an active source recording) outside the repo."""
        import json
        from pathlib import Path
        state = self._live_state()
        if not state["rounds"]:
            return None
        root = Path("/data/skjutbana/ai_test_runs")
        try:
            root.mkdir(parents=True, exist_ok=True)
            path = root / f"ai_test_{time.strftime('%Y%m%dT%H%M%S')}.json"
            path.write_text(json.dumps(dict(score=self._live_score(), object=getattr(self, "_object_summary", None), rounds=state["rounds"], hits=state["hits"],
                                            evidence_level="OPTICAL_PROJECTED_SYNTHETIC_HOLES_LIVE_PATH"), indent=1))
        except Exception as exc:
            print(f"[AI-TEST] could not write run artefacts: {exc}")
            return None
        try:   # make an active source recording replayable with ground truth
            from src.engine.source_recording import get_source_recorder
            recorder = get_source_recorder()
            directory = getattr(recorder, "directory", None) if recorder is not None else None
            if directory is not None:
                with open(Path(directory) / "ground_truth.jsonl", "a") as gt, \
                        open(Path(directory) / "synthetic_audio.jsonl", "a") as audio:
                    for rnd in state["rounds"]:
                        for shot in rnd["shots"]:
                            gt.write(json.dumps(dict(wall_ts=shot["fire_ts"], camera_x=shot["camera_x"],
                                                     camera_y=shot["camera_y"], background=rnd["background"],
                                                     truth_source="AI_TEST_PROJECTED_SYNTHETIC_HOLE")) + "\n")
                            audio.write(json.dumps(dict(wall_ts=shot["fire_ts"], amplitude=0.85)) + "\n")
        except Exception as exc:
            print(f"[AI-TEST] could not append ground truth to the recording: {exc}")
        return str(path)

    # ------------------------------------------------------------------
    # Scene events
    # ------------------------------------------------------------------
    def handle_event(self, event: pygame.event.Event):
        # During auto-calibration, only allow ESC to abort
        if self._auto_cal_phase is not None:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                self._auto_cal_phase = None
                self._auto_cal_result = "Autokalibrering avbruten."
                self.status_message = self._auto_cal_result
                from src.engine.scenes.menu import MenuScene
                return SceneSwitch(MenuScene())
            return None

        if self.auto_report_visible:
            if event.type in (pygame.MOUSEBUTTONDOWN, pygame.KEYDOWN):
                self.auto_report_visible = False
                self.auto_report_lines = []
                self._reset_shot_state(clear_synthetic=True)
                self.auto_headless = False
                hit_visualizer.clear_all()
                self.status_message = ""
            return None

        if self._reviewing:
            if event.type in (pygame.MOUSEBUTTONDOWN, pygame.KEYDOWN):
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    from src.engine.scenes.menu import MenuScene
                    return SceneSwitch(MenuScene())
                self._reset_shot_state(clear_synthetic=True)
                return None
            return None

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                from src.engine.scenes.menu import MenuScene
                return SceneSwitch(MenuScene())

            if event.key == pygame.K_F1:
                self._toggle_auto_training(headless=False)
                return None

            if event.key == pygame.K_F2:
                self._toggle_auto_training(headless=True)
                return None

            if event.key == pygame.K_TAB:
                self.bg_mode_index = (self.bg_mode_index + 1) % len(self.MODE_NAMES)
                self.background_settle_until_ts = time.time() + self.background_settle_delay_s
                self.status_message = "Bakgrund bytt – vänta ett ögonblick innan skott."
                return None

            # Test-content toggles (F3/F4 are taken by the v2223 cursor patch).
            if event.key == pygame.K_F6:
                on = self._content.toggle_freeze()
                self.status_message = f"Frys vid skott: {'PÅ' if on else 'AV'} (F6)"
                return None

            if event.key == pygame.K_F7:
                self.status_message = f"Skotteffekter: {self._content.cycle_effects()} (F7)"
                return None

            if event.key == pygame.K_F8:
                self._content.cycle_hole_profile()
                self.status_message = f"Hålprofil: {self._content.effective_hole_profile()} (F8)"
                return None

            if event.key == pygame.K_r:
                self.runtime.memory.reset()
                self._hard_reset_detection_state()
                self.auto_phase = "idle"
                self.status_message = "AI + detektion nollställd."
                return None

            if event.key == pygame.K_SPACE and not self.awaiting_click:
                self._on_shot_detected()
                return None

        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                if self.awaiting_click:
                    self._on_training_click(event.pos)
                return None

            if event.button == 3:
                if (not self.awaiting_click and not self._reviewing and not self.synthetic_trigger_pending and
                        not self.auto_training_enabled and not self.auto_report_visible):
                    screen = pygame.display.get_surface()
                    if screen is not None:
                        self._trigger_synthetic_shot_at(screen, event.pos, batch_mode=False)
                return None

        return None

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------
    def update(self, dt: float):
        # Auto-calibration runs first, blocks everything else
        if self._auto_cal_phase is not None:
            self._update_auto_calibration()
            return

        current_peak_ts = audio_peak_detector.last_peak_ts
        if current_peak_ts > self._last_peak_ts and not self._animation_frozen:
            self._animation_frozen = True
            self._last_peak_ts = current_peak_ts

        if not self._animation_frozen:
            self.t += dt

        now = time.time()

        # Stable auto-training state machine.
        if self.auto_training_enabled:
            if self.auto_phase == "waiting_next" and not self.awaiting_click and not self._reviewing and not self.synthetic_trigger_pending:
                # Thaw animation between rounds so checker/bubbles keep moving.
                if self._animation_frozen:
                    self._animation_frozen = False
                if now >= self.auto_next_iteration_ts:
                    screen = pygame.display.get_surface()
                    if screen is not None:
                        self._start_auto_iteration(screen)

            elif self.auto_phase == "waiting_fire":
                # Waiting for the scheduled audio event; keep animation alive.
                if self._animation_frozen:
                    self._animation_frozen = False

            elif self.auto_phase == "waiting_reveal":
                # Audio has fired. Keep the scene frozen until the delayed hole
                # reveal so the pre-shot and post-shot states are well defined.
                pass

            elif self.auto_phase == "waiting_markers" and self.awaiting_click:
                click_ready = now >= self.auto_click_ready_ts if not self.auto_headless else True
                if click_ready and self.auto_target_screen_xy is not None:
                    self._on_training_click(self.auto_target_screen_xy)
                    # _on_training_click starts clean capture. Next visible phase is review.
                    self.auto_phase = "waiting_review"

            elif self.auto_phase == "waiting_review" and self._reviewing:
                if self.auto_headless:
                    # Headless: skip review immediately
                    review_ready = True
                else:
                    review_ready = now >= self.auto_review_ready_ts
                if review_ready:
                    # Auto-dismiss review after it has been visible for 1 second.
                    self._reviewing = False
                    self._review_pre_surface = None
                    self._review_post_surface = None
                    self.clicked_camera_xy = None
                    self.awaiting_click = False
                    self._set_cursor_visible(True)
                    if self.auto_iteration >= self.auto_target_iterations:
                        self.auto_training_enabled = False
                        self.auto_phase = "idle"
                        self._build_auto_report()
                    else:
                        delay = (AUTO_HEADLESS_ITERATION_GAP_S if self.auto_headless
                                 else self.auto_next_iteration_delay_s)
                        self.auto_next_iteration_ts = now + delay
                        self.auto_phase = "waiting_next"

        if self.synthetic_trigger_pending and now >= self.synthetic_trigger_ready_ts:
            self._fire_pending_synthetic_shot()

        if self.synthetic_reveal_pending and now >= self.synthetic_reveal_ready_ts:
            self._reveal_pending_synthetic_hole()

        self._process_burst_queue(now)

        # Synthetic rounds must advance even if HitScanner has already closed
        # its shot context. Previously this logic lived behind
        # runtime.has_new_shot, so a scanner timeout could leave the UI stuck on
        # "väntar på kamerabilder..." forever.
        synthetic_waiting = bool(
            (self.auto_training_enabled or self.single_synth_round_active)
            and self.synthetic_reveal_ts > 0.0
            and not self.awaiting_click
            and not self._reviewing
            and (self.auto_phase == "waiting_detection" or self.single_synth_round_active)
            and not self._burst_busy()          # all shots of a double/string fired and visible
        )
        if synthetic_waiting and self._synthetic_camera_window_ready(now):
            if audio_peak_detector.last_peak_ts > self._handled_shot_peak_ts:
                self._handled_shot_peak_ts = audio_peak_detector.last_peak_ts
                self._on_shot_detected()

        if (
            not synthetic_waiting
            and not self.awaiting_click
            and not self._reviewing
            and self.runtime.has_new_shot
            and audio_peak_detector.last_peak_ts > self._handled_shot_peak_ts
        ):
            # Wait for candidates to appear — hit_scanner needs a few frames
            # to detect and track the hole after audio peak.
            candidates = list(self.runtime.latest_candidates)
            if not candidates:
                candidates = list(hit_scanner.last_candidates)

            # Do not evaluate a synthetic round merely because one early
            # scanner iteration produced no candidates. First wait until the
            # delayed hole has been revealed and at least four unique camera
            # frames have passed. This accounts for pellet/audio timing, camera
            # FPS, USB buffering and the program/render loop.
            is_synthetic_round = bool(
                self.auto_training_enabled or self.single_synth_round_active
            )
            if is_synthetic_round:
                ready = self._synthetic_camera_window_ready(now)
            else:
                peak_age = now - audio_peak_detector.last_peak_ts
                ready = bool(candidates) or peak_age >= 1.5

            if ready:
                self._handled_shot_peak_ts = audio_peak_detector.last_peak_ts
                self._on_shot_detected()

        if self._pending_click_phase == "wait_frame":
            self._pending_wait_frames += 1
            needed = 1 if getattr(self, 'auto_headless', False) else 5
            if self._pending_wait_frames >= needed:
                self._pending_click_phase = "capture"
        elif self._pending_click_phase == "capture":
            self._do_clean_capture()

    # ------------------------------------------------------------------
    # Shot / click / learning
    # ------------------------------------------------------------------
    def _do_clean_capture(self) -> None:
        # Important: during clean capture, the cursor must stay hidden.
        self._set_cursor_visible(False)

        click_camera = self._pending_click_camera
        self._pending_click_phase = None
        self._pending_click_camera = None
        self._pending_wait_frames = 0

        if click_camera is None:
            self._set_cursor_visible(True)
            return

        clean_post_gray = None
        try:
            # Use capture_fresh_frame for a guaranteed-current image.
            # This flushes the camera buffer and reads what the camera sees RIGHT NOW
            # (after HUD/markers have been hidden for 5 frames).
            frame_bgr = camera_manager.capture_fresh_frame()
            if frame_bgr is not None and cv2 is not None:
                clean_post_gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
        except Exception:
            pass

        # Fallback to ring buffer latest if fresh capture failed
        if clean_post_gray is None:
            try:
                frame_bgr = camera_manager.get_latest_frame()
                if frame_bgr is not None and cv2 is not None:
                    clean_post_gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
            except Exception:
                pass

        post_gray = clean_post_gray if clean_post_gray is not None else self.runtime.post_shot_gray
        pre_gray = self.runtime.pre_shot_gray

        # Freeze learning in benchmark mode — measure only, don't train
        is_benchmark = bool(self.runtime.settings.get("benchmark_mode", False))
        result = self.runtime.learn_from_click(
            click_camera_xy=click_camera,
            shown_candidates=self.ranked_candidates,
            gray_pre=pre_gray,
            gray_post=post_gray,
            freeze=is_benchmark,
        )
        self.last_learning_result = result

        if not is_benchmark:
            self.runtime.study_click_area(
                click_camera_xy=click_camera,
                gray_pre=pre_gray,
                gray_post=post_gray,
            )

        # Save hole image to build training image bank
        if self.runtime.settings.get("save_hole_images", True):
            is_synthetic = self.auto_training_enabled or self.single_synth_round_active
            hole_type = "synt" if is_synthetic else "hole"

            # Build rich metadata for offline training
            gt_screen_xy = self.auto_target_screen_xy or self.single_target_screen_xy
            import time as _meta_time
            session_id = _meta_time.strftime("%Y-%m-%d")
            run_id = self.runtime.session_stats.get("shots_seen", 0)

            meta: dict[str, Any] = {
                "session_id": session_id,
                "run_id": run_id,
                "round_id": self.auto_iteration if self.auto_training_enabled else run_id,
                "background_mode": self.MODE_NAMES[self.bg_mode_index],
                "lighting_mode": "unknown",
                "clean_mode": True,
                "headless_mode": self.auto_headless,
                "auto_training": self.auto_training_enabled,
                "match_radius_px": float(self.runtime.settings.get("click_match_radius_px", 42.0)),
            }

            # GT coordinates
            if gt_screen_xy is not None:
                meta["gt_screen_x"] = float(gt_screen_xy[0])
                meta["gt_screen_y"] = float(gt_screen_xy[1])

            # Candidate counts (raw from hit_scanner, ranked = after funnel)
            raw_count = getattr(self, "_last_raw_candidate_count", None)
            if raw_count is None:
                raw_count = len(list(hit_scanner.last_candidates)) if hasattr(hit_scanner, "last_candidates") else 0
            meta["candidate_count_raw"] = raw_count
            meta["candidate_count_ranked"] = len(self.ranked_candidates)

            # Training result
            if result:
                meta["positive_added"] = result.get("positive_added", False)
                meta["nearest_candidate_dist"] = round(result.get("nearest_distance", 9999.0), 1)
                meta["nearest_candidate_index"] = result.get("nearest_index")
                meta["total_positives"] = result.get("total_positives", 0)
                meta["total_negatives"] = result.get("total_negatives", 0)

            # Top candidate info + GT comparison (AI's guess BEFORE training)
            match_radius = float(self.runtime.settings.get("click_match_radius_px", 42.0))
            if self.ranked_candidates:
                top = self.ranked_candidates[0]
                top_x = float(top.get("camera_x", 0.0))
                top_y = float(top.get("camera_y", 0.0))
                top_dist = math.hypot(top_x - click_camera[0], top_y - click_camera[1])
                meta["ai_guess_camera_x"] = round(top_x, 1)
                meta["ai_guess_camera_y"] = round(top_y, 1)
                meta["ai_guess_score"] = round(float(top.get("combined_score", top.get("score", 0.0))), 3)
                meta["ai_guess_ai_score"] = round(float(top.get("ai_score", 0.5)), 3)
                meta["ai_guess_dist_to_gt"] = round(top_dist, 1)
                meta["ai_guess_correct"] = top_dist <= match_radius
                meta["top1_correct"] = top_dist <= match_radius
                meta["found_within_match_radius"] = any(
                    math.hypot(float(c.get("camera_x", 0)) - click_camera[0],
                               float(c.get("camera_y", 0)) - click_camera[1]) <= match_radius
                    for c in self.ranked_candidates
                )
                meta["top3_correct"] = any(
                    math.hypot(float(c.get("camera_x", 0)) - click_camera[0],
                               float(c.get("camera_y", 0)) - click_camera[1]) <= match_radius
                    for c in self.ranked_candidates[:3]
                )

            self._save_hole_image(click_camera, post_gray, hole_type=hole_type, metadata=meta)

        self._enter_review(click_camera, post_gray)

        if self.auto_training_enabled:
            self.auto_iteration += 1
            self._log_round_state(self.current_round_id, "round_completed")
            self.status_message = f"Autoträning: iteration {self.auto_iteration}/{self.auto_target_iterations} klar."
            self.auto_review_ready_ts = time.time() + self.auto_review_delay_s
            self.auto_phase = "waiting_review"
        else:
            # Manual/right-click round: review stays until user dismisses.
            self._set_cursor_visible(True)

    def _on_shot_detected(self) -> None:
        # Use runtime's snapshot of candidates (frozen at shot detection time)
        # instead of hit_scanner.last_candidates which may have been cleared.
        all_candidates = list(self.runtime.latest_candidates)
        self._last_raw_candidate_count = None
        if not all_candidates:
            # Fallback: try hit_scanner directly (in case runtime missed it)
            all_candidates = list(hit_scanner.last_candidates)
        if not all_candidates:
            self.status_message = "Skott detekterat men inga kandidater."
            if self.auto_training_enabled:
                # Record a missed round (zero candidates)
                self.current_round_id += 1
                rid = self.current_round_id
                gt_sx = float(self.auto_target_screen_xy[0]) if self.auto_target_screen_xy else 0.0
                gt_sy = float(self.auto_target_screen_xy[1]) if self.auto_target_screen_xy else 0.0
                gt_cx, gt_cy = 0.0, 0.0
                if self.auto_target_screen_xy:
                    projected = project_screen_point(gt_sx, gt_sy)
                    gt_cx, gt_cy = float(projected.camera_x), float(projected.camera_y)
                self.round_records.append(RoundRecord(
                    round_id=rid,
                    timestamp=time.time(),
                    gt_screen_x=gt_sx, gt_screen_y=gt_sy,
                    gt_camera_x=gt_cx, gt_camera_y=gt_cy,
                    candidate_count_raw=0, candidate_count_ranked=0,
                    found=False, top1_correct=False, top3_correct=False,
                    nearest_dist=9999.0,
                    ai_guess_dist_to_gt=9999.0, ai_guess_correct=False,
                    sampling_mode=self.runtime.sampling_mode,
                    match_radius_px=float(self.runtime.settings.get("click_match_radius_px", 42.0)),
                    background_mode=self.MODE_NAMES[self.bg_mode_index],
                ))
                self._log_round_state(rid, "round_completed (no candidates)")
                self.auto_iteration += 1
                if self.auto_iteration >= self.auto_target_iterations:
                    self.auto_training_enabled = False
                    self.auto_phase = "idle"
                    self._build_auto_report()
                else:
                    self.auto_next_iteration_ts = time.time() + self.auto_next_iteration_delay_s
                    self.auto_phase = "waiting_next"
            else:
                self._set_cursor_visible(True)
            return

        # Determine ground truth for funnel diagnostics
        gt_xy = None
        if self.auto_training_enabled and self.auto_target_screen_xy is not None:
            projected = project_screen_point(
                float(self.auto_target_screen_xy[0]),
                float(self.auto_target_screen_xy[1]),
            )
            gt_xy = (projected.camera_x, projected.camera_y)

        # Use full funnel pipeline: reject noise → rank → diagnostics
        # Use same match radius as UI report for consistency
        match_radius = float(self.runtime.settings.get("click_match_radius_px", 42.0))
        self.ranked_candidates, diag = self.runtime.rank_with_funnel(
            all_candidates, gt_xy=gt_xy, limit=self.runtime.candidate_limit, match_radius_px=match_radius,
        )
        self.awaiting_click = True
        self.clicked_camera_xy = None
        self._last_raw_candidate_count = len(all_candidates)
        self._build_round_record(self.ranked_candidates, raw_count=len(all_candidates))

        # Log GT distance when ground truth is known (auto-training)
        if gt_xy is not None and self.ranked_candidates:
            top = self.ranked_candidates[0]
            top_dist = math.hypot(float(top.get("camera_x", 0)) - gt_xy[0],
                                  float(top.get("camera_y", 0)) - gt_xy[1])
            # Find best (nearest to GT) and its rank
            best_dist = float("inf")
            best_rank = -1
            for c in self.ranked_candidates:
                d = math.hypot(float(c.get("camera_x", 0)) - gt_xy[0],
                               float(c.get("camera_y", 0)) - gt_xy[1])
                if d < best_dist:
                    best_dist = d
                    best_rank = int(c.get("rank", -1))
            found = best_dist <= match_radius
            top1_ok = top_dist <= match_radius
            print(f"[SHOT #{hit_scanner._diag_shot_id}] GT: "
                  f"top1_dist={top_dist:.0f}px best_dist={best_dist:.0f}px(rank#{best_rank}) "
                  f"found={'YES' if found else 'no'} top1={'YES' if top1_ok else 'no'} "
                  f"(radius={match_radius:.0f})")
        elif gt_xy is not None and not self.ranked_candidates:
            print(f"[SHOT #{hit_scanner._diag_shot_id}] GT: no candidates — miss")

        if self.auto_training_enabled:
            self.auto_click_ready_ts = time.time() + self.auto_click_delay_s
            self.auto_phase = "waiting_markers"
            self.status_message = (
                f"Autoträning {self.auto_iteration + 1}/{self.auto_target_iterations}: "
                f"{len(self.ranked_candidates)} kandidater hittade, auto-klick om {self.auto_click_delay_s:.1f} s."
            )
            self._set_cursor_visible(False)
        else:
            self.status_message = f"Skott! {len(self.ranked_candidates)} kandidater. Klicka var du träffade."
            self._set_cursor_visible(True)

    def _on_training_click(self, screen_pos: tuple[int, int]) -> None:
        # Hide mouse immediately after click so only the projected world remains for photo/capture.
        self._set_cursor_visible(False)

        if self.auto_training_enabled:
            self._log_round_state(self.current_round_id, "selection_made")

        projected = project_screen_point(float(screen_pos[0]), float(screen_pos[1]))
        click_camera = (projected.camera_x, projected.camera_y)
        self.clicked_camera_xy = click_camera
        self._pending_click_camera = click_camera
        self._pending_click_phase = "clean_render"
        self.awaiting_click = False

    # ------------------------------------------------------------------
    # Render
    # ------------------------------------------------------------------
    def render(self, screen: pygame.Surface) -> None:
        # During auto-calibration, show ArUco markers (or clean bg for ref capture)
        if self._auto_cal_phase is not None and self._auto_cal_phase != "done":
            if self._auto_cal_phase in ("ref_white_settle", "ref_white_capture"):
                # Clean white — NO text, NO HUD, just pure white in viewport
                vp = self.viewport or pygame.Rect(0, 0, screen.get_width(), screen.get_height())
                screen.fill((30, 30, 30))
                pygame.draw.rect(screen, (248, 248, 248), vp)
            elif self._auto_cal_phase in ("ref_black_settle", "ref_black_capture"):
                # Clean black — NO text, NO HUD
                vp = self.viewport or pygame.Rect(0, 0, screen.get_width(), screen.get_height())
                screen.fill((0, 0, 0))
            else:
                self._render_aruco_markers(screen)
            return

        overlay = self._ensure_overlay(screen)
        mode = self.MODE_NAMES[self.bg_mode_index]
        vp = self.viewport or pygame.Rect(0, 0, screen.get_width(), screen.get_height())

        screen.fill((30, 30, 30))
        self._render_background(screen, mode, vp)

        # Synthetic holes must remain visible even in clean capture / review.
        if overlay is not None:
            composed = overlay.composite_on(pygame.surfarray.array3d(screen).swapaxes(0, 1))
            composed = composed.swapaxes(0, 1)
            pygame.surfarray.blit_array(screen, composed)

        # Clean render for photo/capture: show only world + synthetic holes.
        if self._pending_click_phase in ("clean_render", "wait_frame", "capture"):
            self._set_cursor_visible(False)
            if self._pending_click_phase == "clean_render":
                self._pending_click_phase = "wait_frame"
                self._pending_wait_frames = 0
            return

        # Headless mode: only show progress counter, no candidates/review/HUD
        if self.auto_headless:
            # No on-board progress text: a counter that changes between rounds is
            # projected onto the board and was detected as a "new hole" (5/30 wrong
            # emissions in the 2026-11-18 AI-test replay).  Progress goes to stdout.
            if self.auto_training_enabled and self.auto_iteration != getattr(self, "_last_progress_print", -1):
                self._last_progress_print = self.auto_iteration
                if self.auto_iteration % 10 == 0:
                    print(f"[AI-TEST] headless {self.auto_iteration}/{self.auto_target_iterations}", flush=True)
            return

        self._render_candidates(screen, vp)
        self._render_click_feedback(screen)

        if self._reviewing:
            self._render_review(screen, vp)

        self._render_hud(screen, mode, vp)

        if self.auto_report_visible:
            self._render_auto_report(screen, vp)

    def _render_auto_report(self, screen: pygame.Surface, vp: pygame.Rect) -> None:
        lines = self.auto_report_lines or ["Autoträning klar"]
        width = min(780, max(480, vp.w - 60))
        line_h = 20
        title_h = 26
        height = 40 + title_h + (len(lines) - 1) * line_h
        # Clamp height to viewport
        max_h = vp.h - 40
        if height > max_h:
            height = max_h
        panel_rect = pygame.Rect(0, 0, width, height)
        panel_rect.center = vp.center

        panel = pygame.Surface(panel_rect.size, pygame.SRCALPHA)
        panel.fill((0, 0, 0, 220))
        pygame.draw.rect(panel, (160, 160, 160), panel.get_rect(), 2)
        screen.blit(panel, panel_rect.topleft)

        y = panel_rect.y + 14
        max_y = panel_rect.bottom - 10
        for i, line in enumerate(lines):
            if y >= max_y:
                break
            if i == 0:
                font = self.report_title_font or self.small
                color = ORANGE
                step = title_h
            else:
                font = self.report_font or self.tiny
                color = WHITE
                step = line_h
            if font is None:
                continue
            # Section headers get a slightly brighter color
            if line.startswith("---"):
                color = CYAN
            surf = font.render(line, True, color)
            x = panel_rect.centerx - surf.get_width() // 2
            screen.blit(surf, (x, y))
            y += step

    def _render_review(self, screen: pygame.Surface, vp: pygame.Rect) -> None:
        zoom = 3
        gap = 24
        pre = self._review_pre_surface
        post = self._review_post_surface
        if post is None:
            return

        pw, ph = post.get_size()
        scaled_w, scaled_h = pw * zoom, ph * zoom
        label_h = 22
        total_w = scaled_w * 2 + gap if pre is not None else scaled_w
        total_h = scaled_h + label_h + 30

        panel_rect = pygame.Rect(0, 0, total_w + 40, total_h + 20)
        panel_rect.center = (vp.centerx, vp.centery)
        panel = pygame.Surface(panel_rect.size, pygame.SRCALPHA)
        panel.fill((0, 0, 0, 200))
        pygame.draw.rect(panel, (120, 120, 120), panel.get_rect(), 2)
        screen.blit(panel, panel_rect.topleft)

        x_start = panel_rect.x + 20
        y_start = panel_rect.y + 10

        if pre is not None:
            scaled_pre = pygame.transform.scale(pre, (scaled_w, scaled_h))
            screen.blit(scaled_pre, (x_start, y_start + label_h))
            pygame.draw.rect(screen, CYAN, (x_start, y_start + label_h, scaled_w, scaled_h), 2)
            cx_pre = x_start + scaled_w // 2
            cy_pre = y_start + label_h + scaled_h // 2
            pygame.draw.line(screen, CYAN, (cx_pre - 10, cy_pre), (cx_pre + 10, cy_pre), 1)
            pygame.draw.line(screen, CYAN, (cx_pre, cy_pre - 10), (cx_pre, cy_pre + 10), 1)
            if self.tiny:
                label = self.tiny.render("FÖRE skott", True, CYAN)
                screen.blit(label, (x_start, y_start))

        post_x = x_start + (scaled_w + gap if pre is not None else 0)
        scaled_post = pygame.transform.scale(post, (scaled_w, scaled_h))
        screen.blit(scaled_post, (post_x, y_start + label_h))
        pygame.draw.rect(screen, ORANGE, (post_x, y_start + label_h, scaled_w, scaled_h), 2)
        cx_post = post_x + scaled_w // 2
        cy_post = y_start + label_h + scaled_h // 2
        pygame.draw.line(screen, ORANGE, (cx_post - 10, cy_post), (cx_post + 10, cy_post), 1)
        pygame.draw.line(screen, ORANGE, (cx_post, cy_post - 10), (cx_post, cy_post + 10), 1)

        if self.tiny:
            label = self.tiny.render("EFTER skott", True, ORANGE)
            screen.blit(label, (post_x, y_start))
            hint = self.tiny.render("Klicka eller tryck för att fortsätta", True, WHITE)
            hint_rect = hint.get_rect(centerx=panel_rect.centerx, top=y_start + label_h + scaled_h + 6)
            screen.blit(hint, hint_rect)

    def _render_background(self, screen: pygame.Surface, mode: str, vp: pygame.Rect) -> None:
        # Content clock: stops at the shot only while "freeze at shot" (F6) is on.
        self._content.tick(self._animation_frozen)
        if self._content.render_background(self, screen, mode, vp):
            pass
        elif mode == "black":
            pygame.draw.rect(screen, BG_BLACK, vp)
        elif mode == "gray":
            pygame.draw.rect(screen, (128, 128, 128), vp)
        elif mode == "white_grid":
            pygame.draw.rect(screen, BG_WHITE, vp)
            for x in range(vp.left, vp.right, 48):
                pygame.draw.line(screen, GRID_LINE, (x, vp.top), (x, vp.bottom), 1)
            for y in range(vp.top, vp.bottom, 48):
                pygame.draw.line(screen, GRID_LINE, (vp.left, y), (vp.right, y), 1)
        elif mode == "coord_grid":
            self._draw_coord_grid(screen, vp)
        elif mode == "checker":
            self._draw_checker_static(screen, vp)
        elif mode == "checker_anim":
            self._draw_checker_anim(screen, vp)
        elif mode == "bubbles":
            self._draw_bubbles(screen, vp)
        else:
            pygame.draw.rect(screen, BG_WHITE, vp)

        # Shot reactions (F7) are projected content: drawn here, BEFORE the hole
        # overlay is composited in render(), so holes darken them like real holes
        # and screen shake never moves a (physical) hole.
        self._content.draw_projected_effects(screen, vp, self.small)

        pygame.draw.rect(screen, (0, 180, 0), vp, 2)

    def _draw_coord_grid(self, screen: pygame.Surface, vp: pygame.Rect) -> None:
        """Fine grid with coordinate labels (A1, B2, etc.) for verifying pre/post alignment."""
        pygame.draw.rect(screen, BG_WHITE, vp)
        cell = 32  # Fine grid
        label_font = self.tiny or pygame.font.Font(None, 14)
        label_color = (180, 180, 180)
        line_color = (210, 210, 210)

        # Draw grid lines
        for x in range(vp.left, vp.right + 1, cell):
            pygame.draw.line(screen, line_color, (x, vp.top), (x, vp.bottom), 1)
        for y in range(vp.top, vp.bottom + 1, cell):
            pygame.draw.line(screen, line_color, (vp.left, y), (vp.right, y), 1)

        # Draw coordinate labels in each cell
        col = 0
        for x in range(vp.left, vp.right - cell + 1, cell):
            row = 0
            col_letter = chr(65 + (col % 26))  # A-Z
            for y in range(vp.top, vp.bottom - cell + 1, cell):
                label = f"{col_letter}{row}"
                surf = label_font.render(label, True, label_color)
                screen.blit(surf, (x + 2, y + 1))
                row += 1
            col += 1

    def _draw_checker_static(self, screen: pygame.Surface, vp: pygame.Rect) -> None:
        cell = 40
        colors = [(220, 220, 220), (60, 60, 60)]
        for row, y in enumerate(range(vp.top, vp.bottom, cell)):
            for col, x in enumerate(range(vp.left, vp.right, cell)):
                color = colors[(row + col) % 2]
                rect = pygame.Rect(x, y, min(cell, vp.right - x), min(cell, vp.bottom - y))
                pygame.draw.rect(screen, color, rect)

    def _draw_checker_anim(self, screen: pygame.Surface, vp: pygame.Rect) -> None:
        cell = 40
        colors = [(220, 220, 220), (60, 60, 60)]
        if not self._content.is_frozen(self._animation_frozen):
            # Content clock instead of self.t so "freeze at shot: off" keeps moving.
            offset = int(self._content.clock * 60) % (cell * 2)
            self._checker_frozen_offset = offset
        else:
            offset = getattr(self, "_checker_frozen_offset", 0)

        for y in range(vp.top - cell, vp.bottom + cell, cell):
            for x in range(vp.left - cell, vp.right + cell, cell):
                ax = x + offset
                ay = y + offset
                row = (ay - vp.top) // cell
                col = (ax - vp.left) // cell
                color = colors[(row + col) % 2]
                rect = pygame.Rect(ax, ay, cell, cell).clip(vp)
                if rect.w > 0 and rect.h > 0:
                    pygame.draw.rect(screen, color, rect)

    def _draw_bubbles(self, screen: pygame.Surface, vp: pygame.Rect) -> None:
        pygame.draw.rect(screen, BG_WHITE, vp)

        if not self._bubbles:
            for _ in range(15):
                speed = random.uniform(0.06, 0.25)
                angle = random.uniform(0.0, 2.0 * math.pi)
                self._bubbles.append(
                    {
                        "x": random.uniform(0.1, 0.9),
                        "y": random.uniform(0.1, 0.9),
                        "r": random.uniform(0.03, 0.08),
                        "dx": math.cos(angle) * speed,
                        "dy": math.sin(angle) * speed,
                        "color": (
                            random.randint(40, 220),
                            random.randint(40, 220),
                            random.randint(40, 220),
                        ),
                        "shape": random.choice(["circle", "rect", "triangle"]),
                    }
                )

        if not self._content.is_frozen(self._animation_frozen):
            dt = 1.0 / 60.0
            for b in self._bubbles:
                b["x"] += b["dx"] * dt
                b["y"] += b["dy"] * dt

                if b["x"] < 0.05 or b["x"] > 0.95:
                    b["dx"] *= -1.0
                    b["dx"] += random.uniform(-0.02, 0.02)
                    b["dy"] += random.uniform(-0.01, 0.01)
                    b["x"] = max(0.05, min(0.95, b["x"]))

                if b["y"] < 0.05 or b["y"] > 0.95:
                    b["dy"] *= -1.0
                    b["dy"] += random.uniform(-0.02, 0.02)
                    b["dx"] += random.uniform(-0.01, 0.01)
                    b["y"] = max(0.05, min(0.95, b["y"]))

        for b in self._bubbles:
            cx = int(vp.left + b["x"] * vp.w)
            cy = int(vp.top + b["y"] * vp.h)
            r = int(b["r"] * min(vp.w, vp.h))
            color = b["color"]

            if b["shape"] == "circle":
                pygame.draw.circle(screen, color, (cx, cy), r)
                pygame.draw.circle(screen, (30, 30, 30), (cx, cy), r, 2)
            elif b["shape"] == "rect":
                rect = pygame.Rect(cx - r, cy - r, r * 2, r * 2)
                pygame.draw.rect(screen, color, rect)
                pygame.draw.rect(screen, (30, 30, 30), rect, 2)
            else:
                points = [(cx, cy - r), (cx + r, cy + r), (cx - r, cy + r)]
                pygame.draw.polygon(screen, color, points)
                pygame.draw.polygon(screen, (30, 30, 30), points, 2)

    def _render_candidates(self, screen: pygame.Surface, vp: pygame.Rect) -> None:
        if not self.awaiting_click or not self.ranked_candidates:
            return

        for cand in self.ranked_candidates:
            rank = int(cand.get("rank", 99))
            cam_x = cand.get("camera_x", 0.0)
            cam_y = cand.get("camera_y", 0.0)

            try:
                sx, sy = hit_input._canonical_camera_to_screen(cam_x, cam_y)
            except Exception:
                continue

            if not (math.isfinite(sx) and math.isfinite(sy)):
                continue

            ix, iy = int(round(sx)), int(round(sy))

            if rank == 1:
                color = ORANGE
                radius = 18
                width = 3
            elif rank <= 3:
                color = YELLOW
                radius = 14
                width = 2
            else:
                color = CYAN
                radius = 10
                width = 2

            pygame.draw.circle(screen, color, (ix, iy), radius, width)
            pygame.draw.line(screen, color, (ix - radius - 4, iy), (ix + radius + 4, iy), 1)
            pygame.draw.line(screen, color, (ix, iy - radius - 4), (ix, iy + radius + 4), 1)

            if self.small is not None:
                label = self.small.render(str(rank), True, color)
                screen.blit(label, (ix + radius + 4, iy - 10))

            if self.tiny is not None:
                ai_score = cand.get("ai_score", 0.0)
                combined = cand.get("combined_score", 0.0)
                score_text = f"ai:{ai_score:.2f} c:{combined:.2f}"
                score_surf = self.tiny.render(score_text, True, color)
                screen.blit(score_surf, (ix + radius + 4, iy + 6))

    def _render_click_feedback(self, screen: pygame.Surface) -> None:
        if self.clicked_camera_xy is None:
            return

        try:
            sx, sy = hit_input._canonical_camera_to_screen(
                self.clicked_camera_xy[0],
                self.clicked_camera_xy[1],
            )
        except Exception:
            return

        ix, iy = int(round(sx)), int(round(sy))
        pygame.draw.circle(screen, CLICK_COLOR, (ix, iy), 16, 3)
        pygame.draw.line(screen, CLICK_COLOR, (ix - 22, iy), (ix + 22, iy), 2)
        pygame.draw.line(screen, CLICK_COLOR, (ix, iy - 22), (ix, iy + 22), 2)

    def _render_hud(self, screen: pygame.Surface, mode: str, vp: pygame.Rect) -> None:
        if self.font is None or self.small is None or self.tiny is None:
            return

        sw, sh = screen.get_size()
        is_dark = mode == "black"

        top_bar = pygame.Surface((sw, 36), pygame.SRCALPHA)
        top_bar.fill(HUD_BG)
        screen.blit(top_bar, (0, 0))

        mode_label = {
            "white": "Vit",
            "white_grid": "Vit + rutnät",
            "coord_grid": "Koordinatrutnät",
            "gray": "Grå",
            "black": "Svart",
            "checker": "Rutmönster",
            "checker_anim": "Rutmönster (video)",
            "bubbles": "Bubblor",
            "images": "Bildspel",
            "dark_scene": "Mörk scen",
            "scroll_landscape": "Rullande landskap",
            "moving_targets": "Rörliga mål",
        }.get(mode, mode)

        summary = self.runtime.memory.summary()
        header = (
            f"AI-träning • {mode_label} • "
            f"{summary['positive_count']} pos / {summary['negative_count']} neg"
        )
        screen.blit(self.small.render(header, True, WHITE), (12, 8))
        content_surf = self.tiny.render(self._content.status_text(), True, WHITE, (0, 0, 0))
        screen.blit(content_surf, (12, 40))

        if self.awaiting_click:
            status_text = "KLICKA var du träffade"
            status_color = YELLOW
        elif self.auto_training_enabled:
            status_text = f"AUTO {self.auto_iteration}/{self.auto_target_iterations}"
            status_color = ORANGE
        else:
            status_text = "Skjut..."
            status_color = GREEN

        status_surf = self.small.render(status_text, True, status_color)
        screen.blit(status_surf, (sw - status_surf.get_width() - 16, 8))

        if self.status_message:
            bot_bar = pygame.Surface((sw, 28), pygame.SRCALPHA)
            bot_bar.fill(HUD_BG)
            screen.blit(bot_bar, (0, sh - 28))
            screen.blit(self.tiny.render(self.status_message, True, WHITE), (12, sh - 24))

        help_text = (
            "TAB=bakgr. HÖGERKL=synt. runda SPACE=skott F1=auto "
            "F6=frys F7=effekter F8=hålprofil R=nollst. ESC=tillbaka"
        )
        help_surf = self.tiny.render(
            help_text,
            True,
            SOFT_WHITE if not is_dark else (140, 140, 140),
        )
        screen.blit(help_surf, (sw - help_surf.get_width() - 12, sh - 48))

        if self.auto_training_enabled:
            recs = self.round_records
            _found = sum(1 for r in recs if r.found)
            _top1 = sum(1 for r in recs if r.top1_correct)
            _top3 = sum(1 for r in recs if r.top3_correct)
            _miss = len(recs) - _found
            stats_text = (
                f"Hittat: {_found}  "
                f"Top-1: {_top1}  "
                f"Top-3: {_top3}  "
                f"Miss: {_miss}"
            )
            stats_surf = self.tiny.render(stats_text, True, ORANGE)
            screen.blit(stats_surf, (12, sh - 48))
