from __future__ import annotations

import pygame

from src.engine.input.hit_input import hit_input
from src.engine.scene import Scene, SceneSwitch
from src.engine.visual.hit_visualizer import hit_visualizer
from src.engine.visual.scanner_debug_overlay import scanner_debug_overlay
from src.engine.visual.scanner_status_overlay import scanner_status_overlay


class OverlayScene(Scene):
    def __init__(self, inner: Scene):
        self.inner = inner

    @property
    def wants_hit_scanning(self) -> bool:
        return bool(getattr(self.inner, "wants_hit_scanning", False))

    @property
    def wants_camera_preview(self) -> bool:
        return bool(getattr(self.inner, "wants_camera_preview", False))

    @property
    def hit_precision(self):
        return getattr(self.inner, "hit_precision", None)

    @property
    def hit_aggregation(self):
        return getattr(self.inner, "hit_aggregation", "per_burst")

    def on_precision_series(self, result):
        callback = getattr(self.inner, "on_precision_series", None)
        if callable(callback):
            callback(result)

    @property
    def object_highlight(self):
        return getattr(self.inner, "object_highlight", False) is True

    @property
    def precision_glow(self):
        return getattr(self.inner, 'precision_glow', None)

    def get_precision_glow_context(self):
        callback=getattr(self.inner, 'get_precision_glow_context', None)
        return callback() if callable(callback) else None

    def on_precision_glow_state(self, state):
        callback=getattr(self.inner, 'on_precision_glow_state', None)
        if callable(callback):callback(state)

    @property
    def precision_flash(self):
        return getattr(self.inner, "precision_flash", "auto")

    @property
    def colorsafe(self):
        return getattr(self.inner, "colorsafe", "off")

    def render_after_precision_flash(self, screen):
        callback = getattr(self.inner, "render_after_precision_flash", None)
        if callable(callback):
            callback(screen)

    @property
    def shot_input_mode(self):
        return getattr(self.inner, "shot_input_mode", None)

    @property
    def shot_critical_updates_required(self):
        return bool(getattr(self.inner, 'shot_critical_updates_required', False))

    def on_object_shot_frozen(self, snapshot):
        callback = getattr(self.inner, 'on_object_shot_frozen', None)
        if callable(callback): callback(snapshot)

    def on_frame_presented(self, timestamp):
        callback = getattr(self.inner, 'on_frame_presented', None)
        if callable(callback): callback(timestamp)

    def get_hit_regions(self):
        """Proxy optional game hit-context through the normal scene wrapper.

        V2.22.3 snapshots the *active* scene before scene update.  Games are
        normally wrapped in OverlayScene, so without this proxy the underlying
        GameScene/game provider is invisible to the shot-critical path.
        """
        provider = getattr(self.inner, "get_hit_regions", None)
        if not callable(provider):
            return ()
        values = provider()
        return () if values is None else values

    def on_enter(self):
        if hasattr(self.inner, "on_enter"):
            self.inner.on_enter()

    def on_exit(self):
        hit_visualizer.clear()
        if hasattr(self.inner, "on_exit"):
            self.inner.on_exit()

    def _return_to_previous_menu(self):
        menu_state = getattr(self, "return_menu_state", None)
        if menu_state is None:
            menu_state = getattr(self.inner, "return_menu_state", None)
        if menu_state is None:
            return None
        from src.engine.scenes.menu import MenuScene
        return SceneSwitch(MenuScene(menu_state=menu_state))

    def _accepts_mouse_simulated_hits(self) -> bool:
        explicit = getattr(self.inner, "wants_mouse_simulated_hits", None)
        if explicit is not None:
            return bool(explicit)
        return bool(getattr(self.inner, "wants_hit_scanning", False))

    def handle_event(self, event: pygame.event.Event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            result = self._return_to_previous_menu()
            if result is not None:
                return result

        if (
            event.type == pygame.MOUSEBUTTONDOWN
            and event.button == 1
            and self._accepts_mouse_simulated_hits()
        ):
            hit_input.push_mouse_hit(event.pos[0], event.pos[1])

        return self.inner.handle_event(event)

    def update(self, dt):
        result = self.inner.update(dt)
        hit_visualizer.update(dt)
        return result

    def render(self, screen):
        self.inner.render(screen)
        if bool(getattr(self.inner, 'owns_hit_presentation', False)):
            # OBJECT games freeze their own image. Global marker/debug overlays
            # would bypass that freeze and become projected camera evidence.
            return
        hit_visualizer.render(screen)
        scanner_debug_overlay.render(screen)
        scanner_status_overlay.render(screen)
