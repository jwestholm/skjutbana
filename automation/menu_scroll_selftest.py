"""Offline menu navigation/rendering regression tests; never starts App."""
import os
import unittest
from unittest.mock import Mock, patch

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['SDL_AUDIODRIVER'] = 'dummy'

import pygame
from config import SCREEN_HEIGHT, SCREEN_WIDTH
from src.engine.content_loader import MenuData, MenuFolder
from src.engine.scenes.menu import MenuScene


class RecordingSurface(pygame.Surface):
    def blit(self, source, dest, *args, **kwargs):
        rect = super().blit(source, dest, *args, **kwargs)
        self.draws.append((source, rect))
        return rect


class MenuScrollTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.display.init()
        pygame.font.init()
        pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def setUp(self):
        children = [MenuFolder(str(i), f'Rad {i:02}', '', '', []) for i in range(30)]
        self.data = MenuData('Test', MenuFolder('root', 'Root', '', '', children))
        self.scene = MenuScene()
        with patch('src.engine.scenes.menu.load_menu', return_value=self.data):
            self.scene.on_enter()
        self.screen = RecordingSurface((SCREEN_WIDTH, SCREEN_HEIGHT))
        self.screen.draws = []

    def key(self, key):
        self.scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=key, automation=True))
        self.scene.render(self.screen)

    def assert_selected_drawn(self):
        # Inspect the actual selected text blit, not just the calculated window.
        real_font = self.scene.font
        rendered = []
        class FontSpy:
            get_height = real_font.get_height
            def render(self, text, *args):
                surface = real_font.render(text, *args)
                if text.startswith('> '):
                    rendered.append(surface)
                return surface
        self.screen.draws.clear()
        with patch.object(self.scene, 'font', FontSpy()):
            self.scene.render(self.screen)
        self.assertEqual(len(rendered), 1)
        rects = [rect for surf, rect in self.screen.draws if surf is rendered[0]]
        self.assertEqual(len(rects), 1)
        self.assertTrue(self.scene._list_layout()[0].contains(rects[0]))

    def test_thirty_rows_scroll_to_end_and_wrap(self):
        for _ in range(29):
            self.key(pygame.K_DOWN)
            self.assert_selected_drawn()
        self.assertEqual(self.scene._current_index(), 29)
        self.assertGreater(self.scene._visible_range()[0], 0)
        self.key(pygame.K_DOWN)
        self.assertEqual(self.scene._current_index(), 0)
        self.assert_selected_drawn()
        self.key(pygame.K_UP)
        self.assertEqual(self.scene._current_index(), 29)
        self.assert_selected_drawn()

    def test_page_keys_and_free_arrows(self):
        rows = self.scene._list_layout()[1]
        for key, delta in ((pygame.K_PAGEDOWN, rows), (pygame.K_RIGHT, rows),
                           (pygame.K_PAGEUP, -rows), (pygame.K_LEFT, -rows)):
            before = self.scene._current_index()
            self.key(key)
            self.assertEqual(self.scene._current_index(), (before + delta) % 30)
            self.assert_selected_drawn()

    def test_hidden_row_indicators(self):
        for index, expected in ((0, 1), (15, 2), (29, 1)):
            self.scene._set_current_index(index)
            with patch.object(self.scene, 'small', Mock(wraps=self.scene.small)) as font:
                self.scene.render(self.screen)
                labels = [call.args[0] for call in font.render.call_args_list]
                self.assertEqual(labels.count('fler'), expected)

    def test_preview_stays_small_enough_for_description(self):
        preview = self.scene._load_preview("")
        self.assertLessEqual(preview.get_height(), int(SCREEN_HEIGHT * 0.27))
        self.assertLessEqual(preview.get_width(), int(SCREEN_WIDTH * 0.38))

    def test_api_keypress_events(self):
        from src.engine.app import App
        app = App.__new__(App)  # No application initialization or hardware owners.
        for name in ('DOWN', 'PAGE_DOWN', 'RIGHT', 'PAGE_UP', 'LEFT', 'UP'):
            pygame.event.clear()
            command = Mock(args={'key': name})
            app._handle_key_press(command)
            command.reply_success.assert_called_once()
            for event in pygame.event.get():
                self.scene.handle_event(event)
            self.assert_selected_drawn()
        self.assertEqual(self.scene._current_index(), 0)

    def test_restore_and_folder_back(self):
        self.scene._set_current_index(29)
        self.scene._initial_menu_state = self.scene.export_menu_state()
        self.scene._restore_menu_state()
        self.assert_selected_drawn()
        self.key(pygame.K_RETURN)
        self.assertEqual(len(self.scene._current_entries()), 1)
        self.assert_selected_drawn()
        self.key(pygame.K_RETURN)
        self.assertEqual(self.scene._current_index(), 29)
        self.assert_selected_drawn()

    def test_empty_list_and_mouse_unchanged(self):
        before = self.scene.export_menu_state()
        self.scene.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(50, 150)))
        self.assertEqual(self.scene.export_menu_state(), before)
        self.scene.menu_data = MenuData('Empty', MenuFolder('empty', 'Empty', '', '', []))
        self.scene._initial_menu_state = {}
        self.scene._restore_menu_state()
        self.key(pygame.K_PAGEDOWN)
        self.assertEqual(self.scene._visible_range(), (0, 0))


if __name__ == '__main__':
    unittest.main()
