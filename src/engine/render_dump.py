"""Opt-in research recorder: presented game frames around audio peaks (SKJUTBANA_RENDER_DUMP_DIR=/path).

For the "predicted camera image" study (Jimmy 2026-11-25): with the live calibration (camera px -> client px) and a
projector->camera colour model, the camera image expected WITHOUT a shot can be predicted from what was projected;
the residual is physical change (holes).  This keeps a 0.8 s RAM ring of rendered frames (copied in display_floor
BEFORE automation test holes are drawn, so test holes behave like physical holes) and writes PNGs from 0.8 s before
to 1.5 s after each new audio peak in a background thread.  Off unless the env var is set.
"""
from __future__ import annotations

import os
import queue
import threading
import time
from collections import deque
from pathlib import Path

PRE_S, POST_S = 0.8, 1.5


class RenderDump:
    def __init__(self, root: str) -> None:
        self.root = Path(root) / time.strftime("%Y%m%dT%H%M%S")
        self.root.mkdir(parents=True, exist_ok=True)
        self.ring: deque = deque()
        self.until = 0.0
        self.last_peak = 0.0
        self.q: queue.Queue = queue.Queue(maxsize=400)
        self.dropped = 0
        threading.Thread(target=self._writer, daemon=True, name="render-dump").start()
        print(f"[RENDER-DUMP] recording presented frames around peaks to {self.root}", flush=True)

    def capture(self, surface) -> None:
        import pygame
        now = time.time()
        try:
            from src.engine.audio.audio_peak_detector import audio_peak_detector
            peak = float(getattr(audio_peak_detector, "last_peak_ts", 0.0) or 0.0)
        except Exception:
            peak = 0.0
        frame = (now, pygame.image.tostring(surface, "RGB"), surface.get_size())
        if peak > self.last_peak:
            self.last_peak = peak
            self.until = peak + POST_S
            for item in self.ring:                    # flush the PRE part of this window
                if item[0] >= peak - PRE_S:
                    self._put(item)
            self.ring.clear()
        if now <= self.until:
            self._put(frame)
        else:
            self.ring.append(frame)
            while self.ring and self.ring[0][0] < now - PRE_S:
                self.ring.popleft()

    def _put(self, item) -> None:
        try:
            self.q.put_nowait(item)
        except queue.Full:
            self.dropped += 1

    def _writer(self) -> None:
        import cv2
        import numpy as np
        while True:
            ts, raw, size = self.q.get()
            try:
                img = np.frombuffer(raw, np.uint8).reshape(size[1], size[0], 3)[:, :, ::-1]
                cv2.imwrite(str(self.root / f"{ts:.4f}.png"), img, [cv2.IMWRITE_PNG_COMPRESSION, 1])
            except Exception as exc:
                print(f"[RENDER-DUMP] write failed: {exc}", flush=True)


_DUMP = None


def capture(surface) -> None:
    global _DUMP
    root = os.environ.get("SKJUTBANA_RENDER_DUMP_DIR")
    if not root or surface is None:
        return
    if _DUMP is None:
        _DUMP = RenderDump(root)
    _DUMP.capture(surface)
