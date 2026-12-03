from __future__ import annotations

import os
import time
from collections import deque
from dataclasses import dataclass, field

import cv2
from src.engine.camera.detector_luma import detector_gray as _detector_gray
import numpy as np

from src.engine.audio.audio_peak_detector import AudioPeakEvent, audio_peak_detector
from src.engine.camera.camera_manager import camera_manager
from src.engine.input.hit_input import hit_input
from src.engine.settings import (
    load_camera_calibration,
    load_content_rect,
    load_scanport_rect,
    load_viewport_rect,
)


@dataclass
class ScanportFrame:
    timestamp: float
    gray: np.ndarray


@dataclass
class AudioShotEvent:
    shot_id: int
    peak_ts: float
    created_at: float
    state: str = "pending"
    emitted: bool = False
    matched_track_id: int | None = None
    matched_hole_id: int | None = None
    confidence: float = 0.0
    note: str = ""
    audio_trigger: dict = field(default_factory=dict)
    lifecycle_state: str = "PENDING"
    created_monotonic: float = 0.0
    decision_deadline_monotonic: float = 0.0


@dataclass
class HoleTrack:
    track_id: int
    camera_x: float
    camera_y: float
    created_at: float
    first_seen_ts: float
    last_seen_ts: float
    hits: int = 1
    best_score: float = 0.0
    emitted: bool = False
    missed_frames: int = 0
    state: str = "tentative"
    last_candidate: dict[str, float] = field(default_factory=dict)


@dataclass
class HoleEntry:
    hole_id: int
    camera_x: float
    camera_y: float
    score: float
    first_seen_ts: float
    last_seen_ts: float
    hit_count: int = 1


def select_pre_background_frame_v1(ring, peak_ts: float, *, target_offset_s: float = 0.50,
                                   latest_safe_offset_s: float = 0.20):
    """Choose a receive-timestamped frame before a conservative PRE cutoff.

    CameraFrame.timestamp is application receive time, not exposure time. This
    prevents an obvious future-frame leak in the fallback reference path; it
    does not certify exposure-time causality.
    """
    cutoff = float(peak_ts) - max(0.0, float(latest_safe_offset_s))
    target = float(peak_ts) - max(0.0, float(target_offset_s))
    eligible = [cf for cf in ring if float(getattr(cf, "timestamp", float("inf"))) <= cutoff]
    return min(eligible, key=lambda cf: abs(float(cf.timestamp) - target)) if eligible else None


class HitScanner:
    STATE_OFF = "OFF"
    STATE_ARMING = "ARMING"
    STATE_ACTIVE = "ACTIVE"

    def __init__(self) -> None:
        self.enabled = False
        self.state = self.STATE_OFF
        self.arm_duration_s = 1.0
        self.arm_until_ts = 0.0
        self.last_emit_ts = 0.0
        self.global_emit_cooldown_s = 0.0

        self.last_audio_event_ts = 0.0
        self.audio_event_count = 0
        self._audio_subscribed = False
        self._last_frame_ts: float | None = None

        self.frame_history: deque[ScanportFrame] = deque(maxlen=360)
        self.audio_events: deque[AudioShotEvent] = deque(maxlen=128)
        self._next_shot_id = 1
        self._next_track_id = 1
        self._next_hole_id = 1

        self.association_lead_s = 0.08
        self.association_lag_s = 1.5
        self.event_timeout_s = 2.0
        self.track_confirm_frames = 3
        self.track_confirm_span_s = 0.09
        self.track_drop_after_missed_frames = 5
        self.track_merge_radius_px = 12.0

        self.recent_bg_min_age_s = 0.18
        self.recent_bg_max_age_s = 1.20
        self.max_background_frames = 12

        self.min_area = 2.0
        self.max_area = 900.0
        self.min_radius = 0.8
        self.max_radius = 35.0
        self.min_circularity = 0.02
        self.border_margin = 3

        self.min_change_threshold = 5.0
        self.min_blackhat_threshold = 5.0
        self.min_score_threshold = 3.5
        self.patch_radius = 10
        self.inner_radius = 2
        self.outer_radius = 7
        self.min_center_darkening = 2.0
        self.min_local_contrast_gain = 0.6
        self.min_persistent_post_frames = 3

        # Diff mode: "subtract" (original, detects darkening only — better for
        # projected images where holes appear darker) or "absdiff" (detects both
        # brighter and darker changes — needed if LED backlight makes holes bright).
        # Default: subtract (proven to find 4/5 air rifle holes).
        self.diff_mode = "subtract"

        self.duplicate_radius_px = 18.0
        self.rehit_radius_px = 12.0
        self.rehit_gain_required = 4.0
        self.max_known_holes = 512
        self.known_holes: list[dict[str, float]] = []
        self.candidate_limit: int = 200

        self._active_tracks: dict[int, HoleTrack] = {}

        self.scene_reference_gray: np.ndarray | None = None
        self.surface_reference_gray: np.ndarray | None = None
        self.artifact_suppression_mask: np.ndarray | None = None  # 0=artifact, 255=active
        self.reference_capture_frames_needed = 6
        self.reference_capture_kind: str | None = None
        self.reference_capture_buffer: list[np.ndarray] = []

        # Diagnostic logging for debugging missed shots.
        # Set hit_scanner.shot_diag_enabled = True for verbose per-frame logging.
        self.shot_diag_enabled = False
        self._diag_shot_id = 0
        self._diag_frame_count = 0  # frames since last audio event

        # Pre-shot snapshot: captured at audio peak time, before new frames
        # are added to frame_history. This is the authoritative pre-shot.
        self.pre_shot_snapshot: np.ndarray | None = None
        self.pre_shot_snapshot_ts: float = 0.0
        self._pre_shot_snapshot_source = "UNAVAILABLE"
        self._pre_shot_snapshot_timestamp_semantics = "UNAVAILABLE"

        self.last_status = "off"
        self.debug_frames: dict[str, np.ndarray] = {}
        self.last_candidates: list[dict[str, float]] = []
        self.last_stable_tracks: list[HoleTrack] = []
        self.last_threshold_value: float = 0.0
        self.last_change_threshold_value: float = 0.0
        self.last_vote_threshold_value: float = 0.0
        self.last_window_debug: dict[str, float] = {}
        self.last_best_candidate: dict[str, float] | None = None
        self.last_event_debug: dict[str, float | str] = {}

    # ------------------------------------------------------------------
    # Public control API
    # ------------------------------------------------------------------

    def enable(self) -> None:
        self.enabled = True
        self.state = self.STATE_ARMING
        self.arm_until_ts = time.time() + self.arm_duration_s
        self.last_emit_ts = 0.0
        self.last_audio_event_ts = 0.0
        self.audio_event_count = 0
        self._last_frame_ts = None
        if not self._audio_subscribed:
            audio_peak_detector.subscribe(self._on_audio_peak)
            self._audio_subscribed = True
        self.frame_history.clear()
        self.audio_events.clear()
        self._active_tracks.clear()
        self.reference_capture_buffer.clear()
        self.reference_capture_kind = None
        self.debug_frames.clear()
        self.last_candidates = []
        self.last_stable_tracks = []
        self.last_threshold_value = 0.0
        self.last_change_threshold_value = 0.0
        self.last_vote_threshold_value = 0.0
        self.last_window_debug = {}
        self.last_best_candidate = None
        self.last_event_debug = {}
        self.last_status = "arming"

    def disable(self) -> None:
        self.enabled = False
        self.state = self.STATE_OFF
        if self._audio_subscribed:
            audio_peak_detector.unsubscribe(self._on_audio_peak)
            self._audio_subscribed = False
        self.frame_history.clear()
        for event in self.audio_events:
            if event.state == "pending":
                event.lifecycle_state = "CANCELLED"
                event.note = "scanner_disabled"
        self.audio_events.clear()
        self._active_tracks.clear()
        self.reference_capture_buffer.clear()
        self.reference_capture_kind = None
        self.debug_frames.clear()
        self.last_candidates = []
        self.last_stable_tracks = []
        self.last_threshold_value = 0.0
        self.last_change_threshold_value = 0.0
        self.last_vote_threshold_value = 0.0
        self.last_window_debug = {}
        self.last_best_candidate = None
        self.last_event_debug = {}
        self.audio_event_count = 0
        self.last_status = "off"

    def request_scene_reference(self) -> None:
        self.reference_capture_kind = "scene"
        self.reference_capture_buffer.clear()

    def capture_scene_reference(self) -> None:
        self.request_scene_reference()

    def capture_surface_refresh(self, reset_holes: bool = False) -> None:
        self.reference_capture_kind = "surface"
        self.reference_capture_buffer.clear()
        if reset_holes:
            self.reset_hole_map()

    def reset_hole_map(self) -> None:
        self.known_holes.clear()
        self._active_tracks.clear()

    # ------------------------------------------------------------------
    # Runtime
    # ------------------------------------------------------------------

    def update(self, dt: float) -> None:
        del dt
        if not self.enabled or self.state == self.STATE_OFF:
            self.last_candidates = []
            self.last_stable_tracks = []
            return
        from src.engine import detection_needs
        if not detection_needs.enabled("legacy"):
            self._bookkeeping_only_update()
            return
        self._bookkeeping_only = False

        # Ingest ALL new frames from camera ring buffer into history.
        # The reader thread timestamps each frame at cap.read() time,
        # giving us accurate timestamps independent of main loop rate.
        new_frames = camera_manager.get_new_frames_since_last_pickup()
        if new_frames:
            for cf in new_frames:
                gray_f = _detector_gray(cf.frame_bgr)
                self.frame_history.append(ScanportFrame(timestamp=cf.timestamp, gray=gray_f))
            # Use the newest frame for detection
            frame_bgr = new_frames[-1].frame_bgr
            frame_ts = new_frames[-1].timestamp
            # Already converted in ingestion. Retain the independent detection
            # buffer so debug/detection consumers cannot mutate history pixels.
            gray = gray_f.copy()
            self.debug_frames["camera_gray"] = gray
            self._last_frame_ts = frame_ts
            is_new_frame = True
        else:
            # No new frames this cycle
            frame_bgr = camera_manager.get_latest_frame()
            if frame_bgr is None:
                # Research-only policy: permit the existing resolver to advance
                # from already observed tracks during camera loss. It can emit a
                # previously ready track, so this behavior remains opt-in.
                if os.environ.get("SKJUTBANA_RESOLVE_WITHOUT_CAMERA") == "1":
                    now = time.time()
                    emitted_now = self._resolve_audio_events(now)
                    self._prune_finished_events(now)
                    self._prune_old_holes(now)
                    self._refresh_debug_views()
                else:
                    emitted_now = 0
                if (os.environ.get("SKJUTBANA_REPORT_NO_FRESH_PENDING_FRAME") == "1"
                        and self._has_open_events()):
                    self.last_status = "pending_shot_no_fresh_camera_frame"
                else:
                    self.last_status = (f"no_camera_frame emit={emitted_now}"
                                        if emitted_now else "no_camera_frame")
                return
            frame_ts = camera_manager.get_latest_timestamp() or time.time()
            is_new_frame = self._last_frame_ts is None or abs(frame_ts - self._last_frame_ts) > 1e-6
            if is_new_frame:
                self._last_frame_ts = frame_ts
                gray = _detector_gray(frame_bgr)
                self.frame_history.append(ScanportFrame(timestamp=frame_ts, gray=gray))
                self.debug_frames["camera_gray"] = gray
            else:
                gray = self.frame_history[-1].gray if self.frame_history else _detector_gray(frame_bgr)

        now = time.time()

        if self.state == self.STATE_ARMING:
            if now >= self.arm_until_ts:
                self.state = self.STATE_ACTIVE
                self.last_status = "active"
                if self.scene_reference_gray is None:
                    self.request_scene_reference()
            else:
                self.last_status = "arming"
                return

        if is_new_frame:
            self._maybe_capture_reference(gray)
            if self._has_open_events():
                candidates = self._detect_frame_candidates(gray=gray, frame_ts=frame_ts)
                self._update_tracks(candidates, frame_ts)
            else:
                self._age_tracks_without_candidates(frame_ts)
                self.last_candidates = []

        emitted_now = self._resolve_audio_events(now)
        self._prune_finished_events(now)
        self._prune_old_holes(now)
        self._refresh_debug_views()

        self.last_status = (
            f"active peaks={self.audio_event_count} events={len(self.audio_events)} "
            f"tracks={len(self._active_tracks)} holes={len(self.known_holes)} emit={emitted_now}"
        )
        # Diagnostic-only opt-in: an active loop can otherwise look healthy
        # while a pending shot has received no new camera observation this
        # cycle. Do not change timeout or hit/miss semantics here.
        if (os.environ.get("SKJUTBANA_REPORT_NO_FRESH_PENDING_FRAME") == "1"
                and not is_new_frame and self._has_open_events()):
            self.last_status = "pending_shot_no_fresh_camera_frame"

    # ------------------------------------------------------------------
    # Debug/status
    # ------------------------------------------------------------------

    def get_debug_snapshot(self) -> dict:
        return {
            "enabled": self.enabled,
            "state": self.state,
            "diff_mode": self.diff_mode,
            "last_status": self.last_status,
            "audio_event_count": self.audio_event_count,
            "pending_trigger_windows": len(self.audio_events),
            "known_holes_count": len(self.known_holes),
            "candidates_count": len(self.last_candidates),
            "stable_tracks_count": len(self.last_stable_tracks),
            "debug_frames": dict(self.debug_frames),
            "candidates": [dict(c) for c in self.last_candidates],
            "stable_tracks": [
                {
                    "track_id": t.track_id,
                    "camera_x": t.camera_x,
                    "camera_y": t.camera_y,
                    "hits": t.hits,
                    "score": t.best_score,
                    "emitted": t.emitted,
                    "state": t.state,
                }
                for t in self.last_stable_tracks
            ],
            "known_holes": list(self.known_holes),
            "threshold_value": self.last_threshold_value,
            "change_threshold_value": self.last_change_threshold_value,
            "vote_threshold_value": self.last_vote_threshold_value,
            "window_debug": dict(self.last_window_debug),
            "best_candidate": None if self.last_best_candidate is None else dict(self.last_best_candidate),
            "last_event_debug": dict(self.last_event_debug),
        }

    def get_status_lines(self) -> list[str]:
        ref_state = "scene" if self.scene_reference_gray is not None else "none"
        if self.surface_reference_gray is not None:
            ref_state += "+surface"
        return [
            f"HitScanner state: {self.state}",
            f"Audio peaks heard: {self.audio_event_count}",
            f"Pending events: {len(self.audio_events)}",
            f"Tracks: {len(self._active_tracks)} | Known holes: {len(self.known_holes)}",
            f"Reference: {ref_state}",
            f"Thr combined: {self.last_threshold_value:.1f}",
            f"Thr change: {self.last_change_threshold_value:.1f}",
            f"Thr vote: {self.last_vote_threshold_value:.1f}",
            f"Status: {self.last_status}",
        ]

    # ------------------------------------------------------------------
    # Event handling
    # ------------------------------------------------------------------

    def _on_audio_peak(self, ev: AudioPeakEvent) -> None:
        self.last_audio_event_ts = max(self.last_audio_event_ts, ev.timestamp)
        self.audio_event_count += 1
        if not self.enabled or self.state != self.STATE_ACTIVE:
            return

        # CRITICAL: Capture pre-shot frame RIGHT NOW, before hit_scanner.update()
        # adds new frames to frame_history. At this point, frame_history only
        # contains frames from PREVIOUS update cycles — guaranteed before the hole.
        callback_started = time.monotonic()
        if isinstance(getattr(ev, "acquisition", None), dict):
            ev.acquisition["shot_id_assigned_monotonic"] = callback_started
        from src.engine import detection_needs
        if detection_needs.enabled("legacy"):
            self._capture_pre_shot_snapshot(ev.timestamp)
        else:                                       # legacy PRE snapshot (4K grey) is only used by the legacy path
            self.pre_shot_snapshot = None
            self.pre_shot_snapshot_ts = 0.0
            self._pre_shot_snapshot_source = "LEGACY_NOT_NEEDED"
            self._pre_shot_snapshot_timestamp_semantics = "UNAVAILABLE"
        pre_selected = time.monotonic()

        self._diag_shot_id += 1
        self._diag_frame_count = 0
        if self.shot_diag_enabled:
            print(f"\n[SHOT-DIAG #{self._diag_shot_id}] === Audio peak detected === "
                  f"peak={ev.peak:.3f} ts={ev.timestamp:.3f} "
                  f"known_holes={len(self.known_holes)} tracks={len(self._active_tracks)}")
        wall_now = time.time()
        mono_now = time.monotonic()
        remaining_s = max(0.0, self.event_timeout_s - max(0.0, wall_now - float(ev.timestamp)))
        created_event = AudioShotEvent(
                shot_id=self._next_shot_id,
                peak_ts=ev.timestamp,
                created_at=wall_now,
                created_monotonic=mono_now,
                decision_deadline_monotonic=mono_now + remaining_s,
                audio_trigger={"timestamp": float(ev.timestamp), "peak": float(ev.peak), "rms": float(ev.rms),
                               "diagnostics": dict(getattr(ev, "diagnostics", {})),
                               "pre_source": self._pre_shot_snapshot_source,
                               "pre_timestamp": (self.pre_shot_snapshot_ts
                                   if self._pre_shot_snapshot_source == "camera_ring" else None),
                               "pre_timestamp_semantics": self._pre_shot_snapshot_timestamp_semantics},
            )
        if isinstance(getattr(ev, "acquisition", None), dict):
            ev.acquisition["pre_source_selected_monotonic"] = pre_selected
            ev.acquisition["shot_created_monotonic"] = mono_now
            ev.acquisition["deadline_monotonic"] = created_event.decision_deadline_monotonic
        self.audio_events.append(created_event)
        self._next_shot_id += 1

    def _capture_pre_shot_snapshot(self, peak_ts: float) -> None:
        """Get a pre-shot frame (before the bullet hole).

        For static backgrounds: use scene_reference (captured at startup,
        guaranteed clean). This is reliable regardless of camera latency.

        For animated backgrounds: try ring buffer with 500ms offset.
        If that fails, fall back to scene_reference.
        """
        # Primary: scene_reference is always clean (no holes)
        if self.scene_reference_gray is not None:
            self.pre_shot_snapshot = self.scene_reference_gray.copy()
            self.pre_shot_snapshot_ts = peak_ts - 1.0
            self._pre_shot_snapshot_source = "scene_reference"
            self._pre_shot_snapshot_timestamp_semantics = "SYNTHETIC_RELATIVE_VALUE_NOT_FRAME_TIME"
            print("[PRE-SHOT] Using scene_reference (reliable)")
            return

        # Fallback: ring buffer 500ms back (for when no scene_reference exists)
        ring = camera_manager.get_ring_snapshot()
        if not ring:
            self.pre_shot_snapshot = None
            self.pre_shot_snapshot_ts = 0.0
            self._pre_shot_snapshot_source = "UNAVAILABLE"
            self._pre_shot_snapshot_timestamp_semantics = "UNAVAILABLE"
            return

        target_ts = peak_ts - 0.50
        best = None
        best_delta = float("inf")
        for cf in ring:
            delta = abs(cf.timestamp - target_ts)
            if delta < best_delta:
                best_delta = delta
                best = cf

        if best is None:
            best = ring[0]

        self.pre_shot_snapshot = _detector_gray(best.frame_bgr)
        self.pre_shot_snapshot_ts = best.timestamp
        self._pre_shot_snapshot_source = "camera_ring"
        self._pre_shot_snapshot_timestamp_semantics = "APPLICATION_RECEIVE_TIME_NOT_EXPOSURE"
        print(f"[PRE-SHOT] ring fallback, age={(time.time() - best.timestamp) * 1000:.0f}ms")

    def _bookkeeping_only_update(self) -> None:
        """The game declared no legacy detector (detection_needs): keep shot ids and audio events (the object path
        takes its shot ids and frozen regions from them) but run no frame conversion, detection, tracks, CV jobs or
        references. Events are handed over at once, so nothing waits on a legacy decision."""
        now = time.time()
        if not getattr(self, "_bookkeeping_only", False):
            # entering: drop legacy history/tracks so nothing stale is used if the legacy path is needed again
            self._bookkeeping_only = True
            self.frame_history.clear()
            self._active_tracks.clear()
            self.pre_shot_snapshot = None
            self.scene_reference_gray = None              # the legacy PRE source must be re-captured if needed
            self.surface_reference_gray = None
        if self.state == self.STATE_ARMING and now >= self.arm_until_ts:
            self.state = self.STATE_ACTIVE
        for ev in self.audio_events:
            if ev.state == "pending":
                # its own terminal state: a hand-over to the object path, never a legacy miss (logs/nightly)
                ev.state = "delegated"
                ev.lifecycle_state = "DELEGATED"
                ev.note = "legacy_detector_not_needed"
        camera_manager.get_new_frames_since_last_pickup()     # drop the pickup backlog (never converted)
        self._prune_finished_events(now)
        self._prune_old_holes(now)
        self.last_candidates = []
        self.last_stable_tracks = []
        self.last_status = "legacy_not_needed"

    def _has_open_events(self) -> bool:
        return any(ev.state == "pending" for ev in self.audio_events)

    def _resolve_audio_events(self, now_ts: float) -> int:
        emitted_now = 0
        for event in list(self.audio_events):
            if event.state != "pending":
                continue

            if "SKJUTBANA_BEST_READY_TOPK" in os.environ:
                self._wsf_resolve_now_ts = float(now_ts)   # H8b readiness clock
            track = self._best_track_for_event(event)
            if track is not None:
                event.matched_track_id = track.track_id
                event.confidence = max(event.confidence, float(track.best_score))
                self.last_event_debug = {
                    "shot_id": float(event.shot_id),
                    "track_id": float(track.track_id),
                    "score": float(track.best_score),
                    "peak_ts": float(event.peak_ts),
                }

                if self._track_is_ready(track, now_ts, event):
                    # Always log emit (compact, one line)
                    print(f"[SHOT #{self._diag_shot_id}] HIT: ({track.camera_x:.0f},{track.camera_y:.0f}) "
                          f"score={track.best_score:.2f} hits={track.hits} "
                          f"candidates={len(self.last_candidates)}")
                    if self._emit_track_result(track, event):
                        emitted_now += 1
                    continue

            if now_ts - event.peak_ts >= self.event_timeout_s:
                event.state = "missed"
                event.lifecycle_state = "EXPIRED"
                event.note = "timeout"
                # Always log miss (compact)
                n_tracks = len(self._active_tracks)
                best_info = ""
                if n_tracks > 0:
                    best_t = max(self._active_tracks.values(), key=lambda t: t.best_score)
                    best_info = f" best=({best_t.camera_x:.0f},{best_t.camera_y:.0f}) score={best_t.best_score:.2f} hits={best_t.hits}"
                print(f"[SHOT #{self._diag_shot_id}] MISS: candidates={len(self.last_candidates)} "
                      f"tracks={n_tracks}{best_info}")

        return emitted_now

    def _prune_finished_events(self, now_ts: float) -> None:
        keep: list[AudioShotEvent] = []
        for ev in self.audio_events:
            age = now_ts - ev.peak_ts
            if ev.state in ("pending", "dense_pending") or age <= max(1.5, self.event_timeout_s + 0.5):
                keep.append(ev)
        self.audio_events = deque(keep, maxlen=self.audio_events.maxlen)

    def _best_track_for_event(self, event: AudioShotEvent) -> HoleTrack | None:
        from src.engine import winner_selection_flags as wsf
        if wsf.active_flags():
            return self._best_track_for_event_flagged(event)
        best: HoleTrack | None = None
        best_metric: tuple[float, float] | None = None
        for track in self._active_tracks.values():
            producer_sid = (getattr(track, "last_candidate", {}) or {}).get("v2224_producer_shot_id")
            if producer_sid is not None and int(producer_sid) != int(event.shot_id):
                continue
            onset_dt = track.first_seen_ts - event.peak_ts
            if onset_dt < -self.association_lead_s or onset_dt > self.association_lag_s:
                continue
            if track.emitted and event.matched_track_id != track.track_id:
                continue
            metric = (abs(onset_dt), -track.best_score)
            if best is None or metric < best_metric:
                best = track
                best_metric = metric
        from src.engine.track_audit import record_selection
        record_selection(self, event, best)
        return best

    def _best_track_for_event_flagged(self, event: AudioShotEvent) -> HoleTrack | None:
        """Opt-in H6/H7a/H7b/H8a/H8b selector (src/engine/winner_selection_flags.py).

        Eligibility (producer shot, association window, emitted) is identical
        to the default selector and is applied before any ranking.
        """
        from src.engine import winner_selection_flags as wsf
        eligible: list[tuple[HoleTrack, float]] = []
        for track in self._active_tracks.values():
            producer_sid = (getattr(track, "last_candidate", {}) or {}).get("v2224_producer_shot_id")
            if producer_sid is not None and int(producer_sid) != int(event.shot_id):
                continue
            onset_dt = track.first_seen_ts - event.peak_ts
            if onset_dt < -self.association_lead_s or onset_dt > self.association_lag_s:
                continue
            if track.emitted and event.matched_track_id != track.track_id:
                continue
            eligible.append((track, float(onset_dt)))

        # min() keeps the first of equal keys, matching the default loop.
        def default_key(item):
            return (abs(item[1]), -item[0].best_score)

        evidence = wsf.evidence_over_timing()

        def key(item):
            track, onset = item
            rank = wsf.track_rank_value(track)
            if evidence:   # H8a
                return (-rank, -int(track.hits), float(track.first_seen_ts), int(track.track_id))
            return (abs(onset), -rank)   # H6/H7a/H7b: rank as the tie-break part

        baseline = min(eligible, key=default_key)[0] if eligible else None
        ranked_pool = eligible
        slack = wsf.h11_onset_slack_s()
        if slack is not None and eligible:
            # H11: hole-likeness decides among tracks of the EARLIEST onset (same proposal
            # frame +- slack); later-appearing tracks keep the default timing order.
            earliest = min(abs(onset) for _t, onset in eligible)
            ranked_pool = [item for item in eligible if abs(item[1]) <= earliest + slack]
        h11_unmeasured = slack is not None and any(
            getattr(t, "rank_value", None) is None for t, _o in ranked_pool)
        if slack is not None:
            # H11: measured tracks first (by hole-likeness), then UNMEASURED ones (sources
            # without the measurement: v24 tile probe / legacy) in the default timing order.
            # SKJUTBANA_H11_DIAG_RANK_BY_SCORE=1 (diagnostic arm): same split, measured ranked
            # by best_score instead -> isolates the matched filter from the source split.
            by_score = os.environ.get("SKJUTBANA_H11_DIAG_RANK_BY_SCORE") == "1"
            measured = [it for it in ranked_pool if getattr(it[0], "rank_value", None) is not None]
            unmeasured = [it for it in ranked_pool if getattr(it[0], "rank_value", None) is None]
            mkey = default_key if by_score else key
            ordered = sorted(measured, key=mkey) + sorted(unmeasured, key=default_key)
        else:
            ordered = sorted(ranked_pool, key=key)   # stable: equal keys keep loop order
        best = ordered[0][0] if ordered else None
        ranked_winner = best
        k = wsf.best_ready_topk()
        now_ts = getattr(self, "_wsf_resolve_now_ts", None)
        if k and best is not None and now_ts is not None:   # H8b
            for track, _onset in ordered[:k]:
                if self._track_is_ready(track, float(now_ts), event):
                    best = track
                    break
        changed_by = []
        if ranked_winner is not baseline:
            changed_by.append("H8a" if evidence else "rank")
        if best is not ranked_winner:
            changed_by.append("H8b")
        diag = {
            "flags": wsf.active_flags(),
            "baseline_track_id": None if baseline is None else int(baseline.track_id),
            "ranked_track_id": None if ranked_winner is None else int(ranked_winner.track_id),
            "selected_track_id": None if best is None else int(best.track_id),
            "changed_by": changed_by,
            "h11_unmeasured_fallback": bool(h11_unmeasured),
        }
        try:
            event.audio_trigger["winner_selection_flags"] = diag
        except Exception:
            pass
        from src.engine.track_audit import record_selection
        record_selection(self, event, best)
        snapshot = (getattr(self, "_audit_selections", None) or {}).get(event.shot_id)
        if isinstance(snapshot, dict):
            snapshot["winner_selection_flags"] = diag
        return best

    def _track_is_ready(self, track: HoleTrack, now_ts: float, event: AudioShotEvent) -> bool:
        age = track.last_seen_ts - track.first_seen_ts
        if track.hits >= self.track_confirm_frames and age >= self.track_confirm_span_s:
            return True
        if now_ts - event.peak_ts >= 0.30 and track.hits >= max(2, self.track_confirm_frames - 1):
            return True
        return False

    def _emit_track_result(self, track: HoleTrack, event: AudioShotEvent) -> bool:
        timing = event.audio_trigger.setdefault("timing", {})
        timing["physical_decision_monotonic"] = time.monotonic()

        def emit_camera_hit(x: float, y: float) -> None:
            timing["hit_input_call_start_monotonic"] = time.monotonic()
            if getattr(self, "physical_decision_trace_v1_enabled", False):
                # Capture the event-owned arguments at the exact authority
                # boundary. last_best_candidate is only a mutable debug view.
                timing["physical_decision_trace_push_camera_xy"] = [float(x), float(y)]
            try:
                hit_input.push_camera_hit(x, y)
            except Exception as exc:
                if getattr(self, "physical_decision_trace_v1_enabled", False):
                    timing["physical_decision_trace_push_call_state"] = "RAISED"
                    timing["physical_decision_trace_push_exception_type"] = type(exc).__name__
                raise
            else:
                if getattr(self, "physical_decision_trace_v1_enabled", False):
                    timing["physical_decision_trace_push_call_state"] = "RETURNED"
            finally:
                timing["hit_input_call_return_monotonic"] = time.monotonic()

        near = self._is_near_known_hole(track.camera_x, track.camera_y)
        if near is not None:
            from src.engine.winner_selection_flags import suppress_old_hole_snap
            if suppress_old_hole_snap(track, near[1]):   # H9a (opt-in)
                timing["winner_selection_no_old_hole_snap"] = {
                    "hole_id": int(near[0].get("hole_id", 0)), "dist_px": float(near[1])}
                near = None
        if near is not None:
            hole, dist = near
            required = float(hole.get("score", 0.0)) + self.rehit_gain_required
            if dist <= self.rehit_radius_px or track.best_score < required:
                hole["hit_count"] = float(hole.get("hit_count", 1.0) + 1.0)
                hole["timestamp"] = time.time()
                hole["last_score"] = float(track.best_score)
                if getattr(self, "physical_decision_trace_v1_enabled", False):
                    # Copy scalar provenance before mutable hole state can change.
                    timing["physical_decision_trace_matched_hole"] = {
                        "hole_id": int(hole.get("hole_id", 0)),
                        "camera_xy": [float(hole["camera_x"]), float(hole["camera_y"])],
                    }
                emit_camera_hit(hole["camera_x"], hole["camera_y"])
                event.state = "rehit"
                event.lifecycle_state = "COMPLETED"
                event.emitted = True
                event.matched_hole_id = int(hole.get("hole_id", 0))
                track.emitted = True
                track.state = "rehit"
                self.last_emit_ts = time.time()
                self.last_best_candidate = {
                    "camera_x": float(hole["camera_x"]),
                    "camera_y": float(hole["camera_y"]),
                    "score": float(track.best_score),
                    "event": float(event.shot_id),
                }
                return True

        hole = self._remember_known_hole(track)
        emit_camera_hit(track.camera_x, track.camera_y)
        event.state = "matched"
        event.lifecycle_state = "COMPLETED"
        event.emitted = True
        event.matched_hole_id = int(hole.get("hole_id", 0))
        track.emitted = True
        track.state = "confirmed"
        self.last_emit_ts = time.time()
        self.last_best_candidate = {
            "camera_x": float(track.camera_x),
            "camera_y": float(track.camera_y),
            "score": float(track.best_score),
            "event": float(event.shot_id),
        }
        return True

    # ------------------------------------------------------------------
    # Reference capture / background models
    # ------------------------------------------------------------------

    def _maybe_capture_reference(self, gray: np.ndarray) -> None:
        if self.reference_capture_kind is None and self.scene_reference_gray is None and len(self.frame_history) >= 6:
            self.reference_capture_kind = "scene"
            self.reference_capture_buffer.clear()

        if self.reference_capture_kind is None:
            return

        if self._has_open_events():
            return

        self.reference_capture_buffer.append(gray.copy())
        if len(self.reference_capture_buffer) < self.reference_capture_frames_needed:
            return

        ref = np.median(np.stack(self.reference_capture_buffer, axis=0), axis=0).astype(np.uint8)
        if self.reference_capture_kind == "scene":
            self.scene_reference_gray = ref
            self.debug_frames["scene_reference"] = ref
            self._rebuild_artifact_mask()
        elif self.reference_capture_kind == "surface":
            self.surface_reference_gray = ref
            self.debug_frames["surface_reference"] = ref
            self._rebuild_artifact_mask()
        self.reference_capture_buffer.clear()
        self.reference_capture_kind = None

    def _rebuild_artifact_mask(self) -> None:
        """Build artifact suppression mask from scene (white) and surface (black) references.

        Pixels where the projector has little effect (low response between white
        and black projection) are tape/patches/artifacts. These get suppressed
        in the detection pipeline to reduce false candidates.

        Mask: 255 = active projector surface (good), 0 = artifact (suppress).
        """
        if self.scene_reference_gray is None or self.surface_reference_gray is None:
            self.artifact_suppression_mask = None
            return
        if self.scene_reference_gray.shape != self.surface_reference_gray.shape:
            self.artifact_suppression_mask = None
            return

        response = cv2.absdiff(self.scene_reference_gray, self.surface_reference_gray)
        # Pixels with response < 12 are artifacts (tape reflects similarly in both)
        # Dilate slightly to cover edges of tape
        mask = (response > 12).astype(np.uint8) * 255
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        mask = cv2.morphologyEx(mask, cv2.MORPH_ERODE, kernel, iterations=1)
        self.artifact_suppression_mask = mask
        self.debug_frames["artifact_mask"] = mask
        active_pct = 100.0 * np.count_nonzero(mask) / max(1, mask.size)
        print(f"[HIT-SCANNER] Artifact mask built: {active_pct:.0f}% active surface")

        # Safety: if mask suppresses more than 60%, it's probably miscalibrated
        # (e.g. projector too dim, ambient light too bright). Disable it.
        if active_pct < 40.0:
            print(f"[HIT-SCANNER] WARNING: Artifact mask too aggressive ({active_pct:.0f}% active), disabling")
            self.artifact_suppression_mask = None

    def _build_recent_background(self, frame_ts: float) -> np.ndarray | None:
        candidates: list[np.ndarray] = []
        for fr in reversed(self.frame_history):
            age = frame_ts - fr.timestamp
            if age < self.recent_bg_min_age_s:
                continue
            if age > self.recent_bg_max_age_s:
                break
            candidates.append(fr.gray)
            if len(candidates) >= self.max_background_frames:
                break

        if len(candidates) < 3:
            return None
        return np.median(np.stack(candidates, axis=0), axis=0).astype(np.uint8)

    def _build_pre_shot_background(self) -> np.ndarray | None:
        """
        Bygg en bakgrundsbild för detektion.

        NOT the same as pre_shot_snapshot (which is for diagnostics/AI).
        This needs to show the CURRENT background (grid, animation, etc)
        without the new hole. Uses ring buffer timestamp search.

        pre_shot_snapshot may be scene_reference (white) which would cause
        false diffs against non-white backgrounds.
        """
        earliest_peak_ts = None
        for ev in self.audio_events:
            if ev.state == "pending":
                if earliest_peak_ts is None or ev.peak_ts < earliest_peak_ts:
                    earliest_peak_ts = ev.peak_ts

        if earliest_peak_ts is None:
            return None

        # Ring buffer: find frame ~500ms before peak
        ring = camera_manager.get_ring_snapshot()
        if ring and len(ring) >= 5:
            best = select_pre_background_frame_v1(ring, earliest_peak_ts)
            if best is not None:
                return _detector_gray(best.frame_bgr)

        # Fallback: frame_history
        cutoff_latest = earliest_peak_ts - 0.20
        cutoff_earliest = earliest_peak_ts - 0.50

        pre_shot_frames: list[np.ndarray] = []
        for fr in reversed(self.frame_history):
            if fr.timestamp > cutoff_latest:
                continue
            if fr.timestamp < cutoff_earliest:
                break
            pre_shot_frames.append(fr.gray)
            if len(pre_shot_frames) >= 3:
                break

        if len(pre_shot_frames) >= 1:
            return pre_shot_frames[0] if len(pre_shot_frames) == 1 else np.median(np.stack(pre_shot_frames, axis=0), axis=0).astype(np.uint8)

        # Last resort
        return self.scene_reference_gray

    def _compute_diff(self, ref: np.ndarray, current: np.ndarray) -> np.ndarray:
        """Compute frame difference using configured diff_mode."""
        if self.diff_mode == "absdiff":
            return cv2.absdiff(ref, current)
        # Default: subtract (ref - current, clipped at 0).
        # Detects where the image got DARKER (holes in projected image).
        return cv2.subtract(ref, current)

    # ------------------------------------------------------------------
    # Detection / tracking
    # ------------------------------------------------------------------

    def _detect_frame_candidates(self, gray: np.ndarray, frame_ts: float) -> list[dict[str, float]]:
        roi_mask = self._frame_roi_mask(gray.shape)
        roi_pixels = int(np.count_nonzero(roi_mask))
        self.last_window_debug = {
            "roi_pixels": float(roi_pixels),
            "frame_ts": float(frame_ts),
            "pending_events": float(sum(1 for ev in self.audio_events if ev.state == "pending")),
        }
        if roi_pixels <= 0:
            self.last_threshold_value = 0.0
            self.last_change_threshold_value = 0.0
            self.last_vote_threshold_value = 0.0
            return []

        gray_blur = cv2.GaussianBlur(gray, (5, 5), 0)
        pre_shot_bg = self._build_pre_shot_background()

        # ---- Pre-shot diff (primär signal) ----
        pre_shot_delta: np.ndarray | None = None
        if pre_shot_bg is not None and pre_shot_bg.shape == gray.shape:
            pre_shot_blur = cv2.GaussianBlur(pre_shot_bg, (5, 5), 0)
            pre_shot_delta = self._compute_diff(pre_shot_blur, gray_blur)
            self.debug_frames["pre_shot_delta"] = pre_shot_delta

            # Kolla om för stor del ändrats (video/animation)
            change_pixels = int(np.count_nonzero((pre_shot_delta > 20) & (roi_mask > 0)))
            change_ratio = float(change_pixels) / max(1, roi_pixels)
            self.last_window_debug["change_ratio"] = change_ratio
            self.last_window_debug["diff_mode"] = 1.0 if self.diff_mode == "absdiff" else 0.0
            if change_ratio > 0.05:
                pre_shot_delta = None
                self.last_window_debug["pre_shot_rejected"] = 1.0

        # ---- Fallback: scene/surface/recent ----
        blackhat_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
        blackhat = cv2.morphologyEx(gray_blur, cv2.MORPH_BLACKHAT, blackhat_kernel)
        # Whitehat detects BRIGHT spots — holes on dark backgrounds where LED
        # backlight shines through appear brighter than surroundings.
        whitehat = cv2.morphologyEx(gray_blur, cv2.MORPH_TOPHAT, blackhat_kernel)

        fallback_delta = np.zeros_like(gray_blur)
        if pre_shot_delta is None:
            delta_maps: list[np.ndarray] = []
            if self.scene_reference_gray is not None and self.scene_reference_gray.shape == gray.shape:
                delta_maps.append(self._compute_diff(
                    cv2.GaussianBlur(self.scene_reference_gray, (5, 5), 0), gray_blur))
            if self.surface_reference_gray is not None and self.surface_reference_gray.shape == gray.shape:
                delta_maps.append(self._compute_diff(
                    cv2.GaussianBlur(self.surface_reference_gray, (5, 5), 0), gray_blur))
            recent_bg = self._build_recent_background(frame_ts)
            if recent_bg is not None:
                delta_maps.append(self._compute_diff(
                    cv2.GaussianBlur(recent_bg, (5, 5), 0), gray_blur))
            if delta_maps:
                fallback_delta = delta_maps[0]
                for dmap in delta_maps[1:]:
                    fallback_delta = np.maximum(fallback_delta, dmap)

        # ---- Bygg combined ----
        # Morphological signals: blackhat (dark spots) + whitehat (bright spots)
        morph_signal = np.maximum(blackhat, whitehat)

        # Also compute absdiff for pre-shot — catches both bright and dark holes
        pre_shot_absdiff: np.ndarray | None = None
        if pre_shot_bg is not None and pre_shot_bg.shape == gray.shape:
            pre_shot_blur_abs = cv2.GaussianBlur(pre_shot_bg, (5, 5), 0)
            pre_shot_absdiff = cv2.absdiff(pre_shot_blur_abs, gray_blur)

        if pre_shot_delta is not None:
            # combined_delta: best available change signal for thresholding.
            # Include absdiff so bright holes also generate contours.
            if pre_shot_absdiff is not None:
                combined_delta = np.maximum(pre_shot_delta, pre_shot_absdiff)
            else:
                combined_delta = pre_shot_delta
            # combined: full signal for patch verification (includes morph)
            combined = np.maximum(combined_delta, morph_signal)
        else:
            combined_delta = fallback_delta
            combined = np.maximum(fallback_delta, morph_signal)

        combined = cv2.bitwise_and(combined, roi_mask)
        combined_delta = cv2.bitwise_and(combined_delta, roi_mask)

        # Suppress known artifacts (tape/patches) using the artifact mask
        if self.artifact_suppression_mask is not None and self.artifact_suppression_mask.shape == combined.shape:
            combined = cv2.bitwise_and(combined, self.artifact_suppression_mask)
            combined_delta = cv2.bitwise_and(combined_delta, self.artifact_suppression_mask)

        roi_values = combined[roi_mask > 0]
        if roi_values.size == 0:
            return []

        adaptive_thr = float(np.percentile(roi_values, 98.8))
        change_thr = float(np.percentile(combined_delta[roi_mask > 0], 98.5))

        self.last_threshold_value = max(self.min_score_threshold, adaptive_thr)
        self.last_change_threshold_value = max(self.min_change_threshold, change_thr)
        self.last_vote_threshold_value = 0.0

        combined_bin = (combined >= self.last_threshold_value).astype(np.uint8) * 255
        change_bin = (combined_delta >= self.last_change_threshold_value).astype(np.uint8) * 255
        merged = cv2.bitwise_or(combined_bin, change_bin)
        merged = cv2.bitwise_and(merged, roi_mask)

        close_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        merged = cv2.morphologyEx(merged, cv2.MORPH_CLOSE, close_kernel, iterations=1)

        self.debug_frames["roi_polygon"] = roi_mask
        self.debug_frames["combined_map"] = combined
        self.debug_frames["change_map"] = combined_delta
        self.debug_frames["blackhat_map"] = blackhat
        self.debug_frames["whitehat_map"] = whitehat
        self.debug_frames["candidate_mask"] = merged

        contours, _ = cv2.findContours(merged, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        # Zone logging: count raw blobs and where they get filtered out
        img_w = gray.shape[1]
        zone_thirds = [img_w / 3.0, img_w * 2.0 / 3.0]
        raw_blobs = {"left": 0, "mid": 0, "right": 0, "total": 0}
        rejected = {"area": 0, "circ": 0, "radius": 0, "border": 0, "patch": 0}

        candidates: list[dict[str, float]] = []
        # Diagnostic: track rejected blobs with reasons for the largest ones
        _diag_rejected_blobs: list[dict[str, float | str]] = []

        for contour in contours:
            area = float(cv2.contourArea(contour))
            (cx, cy), _ = cv2.minEnclosingCircle(contour)
            zone = "left" if cx < zone_thirds[0] else ("right" if cx >= zone_thirds[1] else "mid")
            raw_blobs[zone] += 1
            raw_blobs["total"] += 1

            if area < self.min_area or area > self.max_area:
                rejected["area"] += 1
                if (self.shot_diag_enabled or getattr(self, "physical_trace_capture_enabled", False)) and area >= 1.0:
                    _diag_rejected_blobs.append({"cx": cx, "cy": cy, "area": area, "reason": f"area ({area:.0f} vs {self.min_area}-{self.max_area})"})
                continue

            perimeter = float(cv2.arcLength(contour, True))
            circularity = 0.0
            if perimeter > 1e-6:
                circularity = float((4.0 * np.pi * area) / (perimeter * perimeter))
            if circularity < self.min_circularity:
                rejected["circ"] += 1
                if self.shot_diag_enabled or getattr(self, "physical_trace_capture_enabled", False):
                    _diag_rejected_blobs.append({"cx": cx, "cy": cy, "area": area, "reason": f"circ ({circularity:.3f} < {self.min_circularity})"})
                continue

            (cx, cy), radius = cv2.minEnclosingCircle(contour)
            radius = float(radius)
            if radius < self.min_radius or radius > self.max_radius:
                rejected["radius"] += 1
                if self.shot_diag_enabled or getattr(self, "physical_trace_capture_enabled", False):
                    _diag_rejected_blobs.append({"cx": cx, "cy": cy, "area": area, "radius": radius, "reason": f"radius ({radius:.1f} vs {self.min_radius}-{self.max_radius})"})
                continue

            if (
                cx < self.border_margin
                or cy < self.border_margin
                or cx >= gray.shape[1] - self.border_margin
                or cy >= gray.shape[0] - self.border_margin
            ):
                rejected["border"] += 1
                if self.shot_diag_enabled or getattr(self, "physical_trace_capture_enabled", False):
                    _diag_rejected_blobs.append({"cx": cx, "cy": cy, "area": area, "reason": "border"})
                continue

            patch = self._verify_patch(
                gray=gray_blur,
                combined=combined,
                combined_delta=combined_delta,
                blackhat=blackhat,
                pre_shot_delta=pre_shot_delta,
                camera_x=cx,
                camera_y=cy,
                radius=radius,
            )
            if patch is None:
                rejected["patch"] += 1
                if self.shot_diag_enabled or getattr(self, "physical_trace_capture_enabled", False):
                    # Get patch values for diagnostic even though it was rejected
                    _diag_rejected_blobs.append({
                        "cx": cx, "cy": cy, "area": area, "radius": radius,
                        "reason": "patch_verify",
                    })
                continue

            candidate = {
                "camera_x": float(cx),
                "camera_y": float(cy),
                "area": float(area),
                "radius": float(radius),
                "circularity": float(circularity),
                "score": float(patch["score"]),
                "center_darkening": float(patch["center_darkening"]),
                "local_contrast_gain": float(patch["local_contrast_gain"]),
                "blackhat_value": float(patch["blackhat_value"]),
                "change_value": float(patch["change_value"]),
                "pre_shot_change": float(patch.get("pre_shot_change", 0.0)),
                "timestamp": float(frame_ts),
            }
            candidates.append(candidate)

        # --- Shot diagnostic logging ---
        self._diag_frame_count += 1

        # Compact per-shot summary (always, first frame only)
        if self._diag_frame_count == 1 and candidates:
            top = candidates[0]
            print(f"[SHOT #{self._diag_shot_id}] DETECT: raw_blobs={raw_blobs['total']} "
                  f"candidates={len(candidates)} "
                  f"rej=[a:{rejected['area']} c:{rejected['circ']} r:{rejected['radius']} p:{rejected['patch']}] "
                  f"top1: area={top['area']:.0f} r={top['radius']:.1f} "
                  f"score={top['score']:.1f} center={top['center_darkening']:.1f} "
                  f"contrast={top['local_contrast_gain']:.1f}")
        elif self._diag_frame_count == 1 and not candidates:
            print(f"[SHOT #{self._diag_shot_id}] DETECT: raw_blobs={raw_blobs['total']} "
                  f"candidates=0 "
                  f"rej=[a:{rejected['area']} c:{rejected['circ']} r:{rejected['radius']} p:{rejected['patch']}]")

        # Verbose per-frame logging (only when shot_diag_enabled)
        if self.shot_diag_enabled and self._diag_frame_count <= 8:
            has_pre = pre_shot_bg is not None
            has_pre_delta = pre_shot_delta is not None
            has_absdiff = pre_shot_absdiff is not None
            print(f"[SHOT-DIAG #{self._diag_shot_id}] frame {self._diag_frame_count}: "
                  f"contours={len(contours)} raw_blobs={raw_blobs['total']} "
                  f"candidates={len(candidates)} "
                  f"rej=[area:{rejected['area']} circ:{rejected['circ']} "
                  f"rad:{rejected['radius']} border:{rejected['border']} patch:{rejected['patch']}] "
                  f"pre_shot={'yes' if has_pre else 'no'} "
                  f"pre_delta={'yes' if has_pre_delta else 'REJECTED'} "
                  f"absdiff={'yes' if has_absdiff else 'no'} "
                  f"thr_combined={self.last_threshold_value:.1f} thr_change={self.last_change_threshold_value:.1f}")
            # Log top 3 rejected blobs (sorted by area, largest first)
            if _diag_rejected_blobs:
                top_rej = sorted(_diag_rejected_blobs, key=lambda b: b.get("area", 0), reverse=True)[:3]
                for j, rb in enumerate(top_rej):
                    print(f"  rejected[{j}]: ({rb.get('cx', 0):.0f},{rb.get('cy', 0):.0f}) "
                          f"area={rb.get('area', 0):.0f} radius={rb.get('radius', '?')} "
                          f"reason={rb.get('reason', '?')}")
            # Log top 3 accepted candidates
            for j, c in enumerate(candidates[:3]):
                print(f"  candidate[{j}]: ({c['camera_x']:.0f},{c['camera_y']:.0f}) "
                      f"area={c['area']:.0f} r={c['radius']:.1f} "
                      f"score={c['score']:.2f} center={c['center_darkening']:.1f} "
                      f"contrast={c['local_contrast_gain']:.1f} "
                      f"change={c['change_value']:.1f} pre_shot={c['pre_shot_change']:.1f}")

        # Penalize candidates near known holes — new holes should rank higher.
        for candidate in candidates:
            near = self._is_near_known_hole(candidate["camera_x"], candidate["camera_y"])
            if near is not None:
                _hole, dist = near
                # Hard penalty: candidates within duplicate_radius get score halved.
                # Candidates just outside get a softer penalty.
                # 0.15 very close (almost certainly old), 0.4 near, 0.7 somewhat
                # near; H9b (SKJUTBANA_SOFT_KNOWN_HOLE_PENALTY, opt-in) softens.
                from src.engine.winner_selection_flags import known_hole_factor
                factor = known_hole_factor(float(dist), float(self.duplicate_radius_px))
                if factor != 1.0:
                    candidate["score"] *= factor
                candidate["near_known_hole_dist"] = float(dist)

        candidates.sort(key=lambda c: c.get("score", 0.0), reverse=True)
        self.last_candidates = candidates[:self.candidate_limit]

        if getattr(self, "physical_trace_capture_enabled", False):
            self.last_trace_pipeline = {
                "raw_blobs": raw_blobs,
                "rejected_counts": rejected,
                "rejected_blobs": list(_diag_rejected_blobs),
                "pre_limit_candidates": [dict(c) for c in candidates],
                "retained_candidates": [dict(c) for c in self.last_candidates],
                "candidate_limit": int(self.candidate_limit),
                "quota_limited": len(candidates) > len(self.last_candidates),
            }

        # Zone stats for kept candidates
        kept_zones = {"left": 0, "mid": 0, "right": 0}
        for c in candidates:
            cz = "left" if c["camera_x"] < zone_thirds[0] else ("right" if c["camera_x"] >= zone_thirds[1] else "mid")
            kept_zones[cz] += 1

        # Log candidate stats for debugging
        self.last_window_debug["candidates_generated"] = float(len(candidates))
        self.last_window_debug["candidates_kept"] = float(len(self.last_candidates))
        self.last_window_debug["raw_blobs_total"] = float(raw_blobs["total"])
        self.last_window_debug["raw_blobs_L"] = float(raw_blobs["left"])
        self.last_window_debug["raw_blobs_M"] = float(raw_blobs["mid"])
        self.last_window_debug["raw_blobs_R"] = float(raw_blobs["right"])
        self.last_window_debug["kept_L"] = float(kept_zones["left"])
        self.last_window_debug["kept_M"] = float(kept_zones["mid"])
        self.last_window_debug["kept_R"] = float(kept_zones["right"])
        self.last_window_debug["rej_area"] = float(rejected["area"])
        self.last_window_debug["rej_circ"] = float(rejected["circ"])
        self.last_window_debug["rej_radius"] = float(rejected["radius"])
        self.last_window_debug["rej_border"] = float(rejected["border"])
        self.last_window_debug["rej_patch"] = float(rejected["patch"])
        for i, c in enumerate(self.last_candidates[:5]):
            self.last_window_debug[f"top{i+1}_score"] = float(c.get("score", 0.0))
            self.last_window_debug[f"top{i+1}_psc"] = float(c.get("pre_shot_change", 0.0))
            self.last_window_debug[f"top{i+1}_cd"] = float(c.get("center_darkening", 0.0))

        return self.last_candidates

    def _verify_patch(
        self,
        *,
        gray: np.ndarray,
        combined: np.ndarray,
        combined_delta: np.ndarray,
        blackhat: np.ndarray,
        pre_shot_delta: np.ndarray | None,
        camera_x: float,
        camera_y: float,
        radius: float,
    ) -> dict[str, float] | None:
        x = int(round(camera_x))
        y = int(round(camera_y))
        r = max(self.patch_radius, int(np.ceil(radius * 3.0)))
        x0 = max(0, x - r)
        y0 = max(0, y - r)
        x1 = min(gray.shape[1], x + r + 1)
        y1 = min(gray.shape[0], y + r + 1)
        if x1 <= x0 or y1 <= y0:
            return None

        patch_combined = combined[y0:y1, x0:x1]

        yy, xx = np.ogrid[y0:y1, x0:x1]
        dist_sq = (xx - camera_x) ** 2 + (yy - camera_y) ** 2

        # Adaptive center/ring radii based on contour size.
        # For small holes (radius ~2px), use fixed inner=2, outer=7.
        # For large holes (radius ~20px), scale up so ring is outside the hole.
        adaptive_inner = max(float(self.inner_radius), radius * 0.4)
        adaptive_outer = max(float(self.outer_radius), radius * 1.5)
        adaptive_outer_end = adaptive_outer + max(3.0, radius * 0.5)

        center_mask = dist_sq <= (adaptive_inner * adaptive_inner)
        ring_mask = (dist_sq >= (adaptive_outer * adaptive_outer)) & (
            dist_sq <= (adaptive_outer_end * adaptive_outer_end)
        )

        if not np.any(center_mask) or not np.any(ring_mask):
            return None

        # center_change: from combined signal (includes subtract + absdiff + morph).
        # This catches both dark and bright holes.
        center_change = float(np.mean(patch_combined[center_mask]))
        ring_value = float(np.mean(patch_combined[ring_mask]))

        # change_value: from combined signal too (not just subtract-delta).
        # This ensures bright holes get full credit in scoring.
        change_value = center_change  # Same as center for combined signal

        # local_contrast: absolut skillnad mellan centrum och ring.
        local_contrast = abs(center_change - ring_value)

        # Pre-shot change: from subtract-delta specifically (directional change).
        # This is a bonus signal when pre-shot is available and reliable.
        pre_shot_change = 0.0
        if pre_shot_delta is not None:
            patch_pre = pre_shot_delta[y0:y1, x0:x1]
            pre_shot_change = float(np.mean(patch_pre[center_mask]))

        # Threshold checks: pass if EITHER combined signal OR subtract signal is strong
        if center_change < self.min_center_darkening:
            if self.shot_diag_enabled and self._diag_frame_count <= 3 and radius >= 3.0:
                print(f"  patch_reject: ({camera_x:.0f},{camera_y:.0f}) r={radius:.1f} "
                      f"REASON=center_too_low (center={center_change:.1f} < {self.min_center_darkening}) "
                      f"contrast={local_contrast:.1f} change={change_value:.1f} ring={ring_value:.1f}")
            return None
        if local_contrast < self.min_local_contrast_gain:
            if self.shot_diag_enabled and self._diag_frame_count <= 3 and radius >= 3.0:
                print(f"  patch_reject: ({camera_x:.0f},{camera_y:.0f}) r={radius:.1f} "
                      f"REASON=contrast_too_low ({local_contrast:.1f} < {self.min_local_contrast_gain}) "
                      f"center={center_change:.1f} change={change_value:.1f} ring={ring_value:.1f}")
            return None

        # Score: blackhat och center_change bär huvudsignalen.
        # Pre-shot-change är en bonus om tillgänglig, inte dominant.
        if pre_shot_change > 0.5:
            score = (
                0.45 * center_change
                + 0.30 * change_value
                + 0.15 * local_contrast
                + 0.25 * pre_shot_change
            )
        else:
            score = (
                0.45 * center_change
                + 0.35 * change_value
                + 0.35 * local_contrast
            )
        if score < self.min_score_threshold:
            if self.shot_diag_enabled and self._diag_frame_count <= 3 and radius >= 3.0:
                print(f"  patch_reject: ({camera_x:.0f},{camera_y:.0f}) r={radius:.1f} "
                      f"REASON=score_too_low ({score:.2f} < {self.min_score_threshold}) "
                      f"center={center_change:.1f} contrast={local_contrast:.1f} "
                      f"change={change_value:.1f} pre_shot={pre_shot_change:.1f}")
            return None

        return {
            "score": float(score),
            "center_darkening": float(center_change),
            "change_value": float(change_value),
            "blackhat_value": 0.0,
            "local_contrast_gain": float(local_contrast),
            "pre_shot_change": float(pre_shot_change),
        }

    def _update_tracks(self, candidates: list[dict[str, float]], frame_ts: float) -> None:
        for track in self._active_tracks.values():
            track.missed_frames += 1

        for candidate in candidates:
            best_track: HoleTrack | None = None
            best_dist = float("inf")
            for track in self._active_tracks.values():
                dist = float(np.hypot(track.camera_x - candidate["camera_x"], track.camera_y - candidate["camera_y"]))
                if dist <= self.track_merge_radius_px and dist < best_dist:
                    best_track = track
                    best_dist = dist

            if best_track is None:
                track = HoleTrack(
                    track_id=self._next_track_id,
                    camera_x=float(candidate["camera_x"]),
                    camera_y=float(candidate["camera_y"]),
                    created_at=float(frame_ts),
                    first_seen_ts=float(frame_ts),
                    last_seen_ts=float(frame_ts),
                    hits=1,
                    best_score=float(candidate.get("score", 0.0)),
                    emitted=False,
                    missed_frames=0,
                    state="tentative",
                    last_candidate=dict(candidate),
                )
                self._active_tracks[track.track_id] = track
                self._next_track_id += 1
                continue

            alpha = 0.35
            best_track.camera_x = float((1.0 - alpha) * best_track.camera_x + alpha * candidate["camera_x"])
            best_track.camera_y = float((1.0 - alpha) * best_track.camera_y + alpha * candidate["camera_y"])
            best_track.last_seen_ts = float(frame_ts)
            best_track.hits += 1
            best_track.best_score = float(max(best_track.best_score, candidate.get("score", 0.0)))
            best_track.last_candidate = dict(candidate)
            best_track.missed_frames = 0
            if best_track.hits >= self.track_confirm_frames:
                best_track.state = "stable"

        self._drop_dead_tracks(frame_ts)

    def _age_tracks_without_candidates(self, frame_ts: float) -> None:
        for track in self._active_tracks.values():
            track.missed_frames += 1
        self._drop_dead_tracks(frame_ts)

    def _drop_dead_tracks(self, frame_ts: float) -> None:
        to_delete: list[int] = []
        for track_id, track in self._active_tracks.items():
            if track.missed_frames > self.track_drop_after_missed_frames:
                if track.hits < 2 and (frame_ts - track.first_seen_ts) < 0.12:
                    to_delete.append(track_id)
                elif track.emitted:
                    to_delete.append(track_id)
                elif (frame_ts - track.last_seen_ts) > 0.60:
                    to_delete.append(track_id)
        for track_id in to_delete:
            self._active_tracks.pop(track_id, None)

    def _refresh_debug_views(self) -> None:
        stable = list(self._active_tracks.values())
        stable.sort(key=lambda t: t.best_score, reverse=True)
        self.last_stable_tracks = stable[:8]

    # ------------------------------------------------------------------
    # ROI / hole map
    # ------------------------------------------------------------------

    def _frame_roi_mask(self, shape: tuple[int, int]) -> np.ndarray:
        """
        Build the search mask in full camera-frame coordinates.

        Important:
        content_rect is viewport-local in this project, not absolute screen coords.
        So for homography/inverse_homography we must first convert content_rect
        to absolute screen coords by offsetting with viewport_rect.x/y.
        """
        h, w = shape
        mask = np.zeros((h, w), dtype=np.uint8)

        calibration = load_camera_calibration() or {}
        raw_inv = calibration.get("inverse_homography")
        content = load_content_rect()
        viewport = load_viewport_rect()

        if raw_inv and content is not None and viewport is not None:
            try:
                H_inv = np.array(raw_inv, dtype=np.float32)
                if H_inv.shape == (3, 3):
                    screen_pts = np.array(
                        [
                            [viewport.x + content.x, viewport.y + content.y],
                            [viewport.x + content.x + content.w, viewport.y + content.y],
                            [viewport.x + content.x + content.w, viewport.y + content.y + content.h],
                            [viewport.x + content.x, viewport.y + content.y + content.h],
                        ],
                        dtype=np.float32,
                    ).reshape(-1, 1, 2)
                    cam_pts = cv2.perspectiveTransform(screen_pts, H_inv).reshape(-1, 2)
                    cam_pts[:, 0] = np.clip(cam_pts[:, 0], 0, w - 1)
                    cam_pts[:, 1] = np.clip(cam_pts[:, 1], 0, h - 1)
                    polygon = np.round(cam_pts).astype(np.int32)
                    if cv2.contourArea(polygon) >= 10.0:
                        cv2.fillConvexPoly(mask, polygon, 255)
                        roi_debug = np.zeros((h, w), dtype=np.uint8)
                        cv2.polylines(roi_debug, [polygon], True, 255, 2)
                        self.debug_frames["roi_polygon"] = roi_debug
                        return mask
            except Exception:
                pass

        # Fallback: older ratio-based content mapping inside scanport.
        scanport = load_scanport_rect()
        if scanport is None:
            mask[:, :] = 255
            self.debug_frames["roi_polygon"] = np.zeros((h, w), dtype=np.uint8)
            return mask

        x0 = int(max(0, min(w, round(scanport.x))))
        y0 = int(max(0, min(h, round(scanport.y))))
        x1 = int(max(0, min(w, round(scanport.x + scanport.w))))
        y1 = int(max(0, min(h, round(scanport.y + scanport.h))))
        if x1 <= x0 or y1 <= y0:
            mask[:, :] = 255
            self.debug_frames["roi_polygon"] = np.zeros((h, w), dtype=np.uint8)
            return mask

        mask[y0:y1, x0:x1] = 255
        roi_debug = np.zeros((h, w), dtype=np.uint8)
        cv2.rectangle(roi_debug, (x0, y0), (x1 - 1, y1 - 1), 255, 2)
        self.debug_frames["roi_polygon"] = roi_debug
        return mask

    def _is_near_known_hole(self, camera_x: float, camera_y: float) -> tuple[dict[str, float], float] | None:
        best: tuple[dict[str, float], float] | None = None
        for hole in self.known_holes:
            dist = float(np.hypot(float(hole["camera_x"]) - camera_x, float(hole["camera_y"]) - camera_y))
            if dist > self.duplicate_radius_px:
                continue
            if best is None or dist < best[1]:
                best = (hole, dist)
        return best

    def _remember_known_hole(self, track: HoleTrack) -> dict[str, float]:
        hole = {
            "hole_id": float(self._next_hole_id),
            "camera_x": float(track.camera_x),
            "camera_y": float(track.camera_y),
            "score": float(track.best_score),
            "timestamp": time.time(),
            "hit_count": 1.0,
        }
        self._next_hole_id += 1
        self.known_holes.append(hole)
        if len(self.known_holes) > self.max_known_holes:
            self.known_holes = self.known_holes[-self.max_known_holes :]
        return hole

    def _prune_old_holes(self, now_ts: float) -> None:
        del now_ts
        if len(self.known_holes) > self.max_known_holes:
            self.known_holes = self.known_holes[-self.max_known_holes :]


hit_scanner = HitScanner()
