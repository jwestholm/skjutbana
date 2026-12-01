"""CPU selftest for src/engine/display_guard.py (no display needed: pygame/settings are patched)."""
from __future__ import annotations

from unittest.mock import patch

from src.engine import display_guard as dg


class _Win:
    position = (0, 0)


def run():
    win = _Win()
    sizes = [[(1920, 1080), (1024, 768)]]
    cal = {"setup_at_calibration": {"window": {"sdl_desktop_position": [2135, 95],
                                               "desktop_sizes": [[1920, 1080], [1024, 768]]}}}
    requests = []
    primary = []
    g = dg.DisplayGuard()
    clock = [100.0]
    with patch("pygame.display.get_desktop_sizes", lambda: sizes[0]), \
            patch("src.engine.settings.load_camera_calibration", lambda: cal), \
            patch("src.engine.display_window.display_window", lambda: win), \
            patch.object(dg,'center_on_primary',lambda:primary.append(True)), \
            patch('pygame.mouse.set_visible',lambda visible:None), \
            patch("src.engine.startup_calibration.auto_calibration.request", lambda r, delay_s=0: requests.append(r)), \
            patch.object(dg.time, "monotonic", lambda: clock[0]):
        assert g.step() is None                      # first observation only records the count
        win.position = (300, 200)                    # deliberate move with unchanged displays: never fought
        clock[0] += 3; assert g.step() is None and win.position == (300, 200)
        sizes[0] = [(1920, 1080)]                    # projector input switched away
        clock[0] += 3; assert g.step() is not None and primary == [True]
        clock[0] += 1; assert g.step() is None       # rate limited
        sizes[0] = [(1920, 1080), (1024, 768)]       # projector back
        clock[0] += 3; assert g.step() is not None
        assert win.position == (2135, 95) and requests == ["display_returned"]
        clock[0] += 3; assert g.step() is None       # only on the transition
    print("display_guard selftest: OK")


if __name__ == "__main__":
    run()
