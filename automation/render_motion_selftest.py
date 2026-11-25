"""CPU selftest for src/engine/render_motion.py."""
import numpy as np, pygame
from unittest.mock import patch
from src.engine import render_motion as rm


def main():
    pygame.init()
    m = rm.RenderMotion()
    surf = pygame.Surface((200, 100)); surf.fill((120, 120, 120))
    t = [100.0]
    with patch.object(rm.time, "time", lambda: t[0]):
        m.capture(surf); t[0] = 100.2; m.capture(surf)                 # static: one extended entry
        assert len(m.ring) == 1
        assert m.changed_near((50, 50), 100.1, 100.2) is False
        pygame.draw.rect(surf, (10, 10, 10), (40, 40, 20, 20)); t[0] = 100.3; m.capture(surf)   # content moved
        assert m.changed_near((50, 50), 100.1, 100.3) is True
        assert m.changed_near((150, 50), 100.1, 100.3) is False         # far from the change
        assert m.changed_near((50, 50), 99.0, 100.3) is None            # no coverage before the history
    print("render_motion selftest: OK")


if __name__ == "__main__":
    main()
