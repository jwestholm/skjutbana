"""Display fallback and desktop input, without camera/audio/window hardware."""
import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy');os.environ.setdefault('SDL_AUDIODRIVER','dummy')
os.environ.setdefault('SKJUTBANA_PANG_LOG',os.path.join(__import__('tempfile').gettempdir(),'skjutbana_selftest_pang.log'))  # never the player's log
import unittest
from unittest.mock import patch
from types import SimpleNamespace as S
from src.engine import display_guard as displays

CAL={'setup_at_calibration':{'window':{'display_index':1,'desktop_sizes':[[1920,1080],[1024,768]],'sdl_desktop_position':[2135,95]}}}

class Tests(unittest.TestCase):
    def test_pang_intro_does_not_forward_clicks_as_shots(self):
        import pygame
        from src.engine.scenes.game import GameScene
        from src.engine.scenes.overlay_scene import OverlayScene
        from content.games.light_targets_game import LightTargetsGame
        game=LightTargetsGame.__new__(LightTargetsGame)
        game.active_shot=None
        from unittest.mock import Mock
        game.start=Mock()
        scene=GameScene('unused','unused');scene.game=game
        overlay=OverlayScene(scene)
        click=pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=1,pos=(100,120))
        with patch('src.engine.scenes.overlay_scene.hit_input.push_mouse_hit') as push:
            for phase in ('intro','finished','unsupported','settling','waiting','result'):
                game.phase=phase;overlay.handle_event(click)
            push.assert_not_called()
            game.phase='live';overlay.handle_event(click)
            push.assert_called_once_with(100,120)
            game.active_shot=123;overlay.handle_event(click)
            push.assert_called_once()

    def test_app_starts_on_first_screen_without_swallowing_keyboard_or_mouse(self):
        import pygame
        from src.engine.app import App
        from src.engine.startup_calibration import AutoCalibration
        with patch.object(displays,'desktop_preview',None),patch('src.engine.settings.load_camera_calibration',return_value=CAL), \
             patch('src.engine.app.CommunicationServer'),patch('src.engine.app.camera_manager.start'), \
             patch('src.engine.app.audio_peak_detector.start'),patch('src.engine.app.LoadingScene'), \
             patch.object(App,'_init_led_runtime'),patch.object(App,'_sync_runtime_services'), \
             patch.object(App,'_apply_scene_led'),patch.object(App,'_update_window_caption'),patch('src.engine.voice_control.VoiceController'):
            app=App()
            self.assertEqual(os.environ.get('SDL_FRAMEBUFFER_ACCELERATION'),'0')
            self.assertTrue(displays.desktop_preview);self.assertEqual(app._automation_window.display_index,0)
            width,height=pygame.display.get_desktop_sizes()[0];x,y=app._automation_window.position
            self.assertTrue(0<=x<width and 0<=y<height)
            pygame.event.clear()
            pygame.event.post(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_RETURN))
            pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=1,pos=(100,120)))
            self.assertEqual(AutoCalibration().run(app,'startup')['skipped'],'no_projector_display')
            events=pygame.event.get();self.assertTrue(any(e.type==pygame.KEYDOWN for e in events));self.assertTrue(any(e.type==pygame.MOUSEBUTTONDOWN for e in events))
            pygame.quit()

    def test_desktop_colours_are_not_lifted_by_projector_gamma(self):
        import pygame
        from src.engine import display_floor
        with patch.dict(os.environ,{'SKJUTBANA_DISPLAY_GAMMA':'0.5'}):
            with patch.object(displays,'desktop_preview',True):
                surface=pygame.Surface((4,4));surface.fill((40,60,90))
                display_floor._apply_brightness(surface)
                self.assertEqual(surface.get_at((0,0))[:3],(40,60,90))
            with patch.object(displays,'desktop_preview',False):
                surface.fill((40,60,90));display_floor._apply_brightness(surface)
                self.assertGreater(surface.get_at((0,0))[0],90)

    def test_absent_projector_does_not_select_saved_offscreen_slot(self):
        with patch('pygame.display.get_desktop_sizes',return_value=[(1920,1080)]),patch('src.engine.settings.load_camera_calibration',return_value=CAL):
            self.assertIsNone(displays.projector_display_index())
            from src.engine.startup_calibration import AutoCalibration
            self.assertEqual(AutoCalibration().run(S(),'startup')['skipped'],'no_projector_display')

    def test_retained_hdmi_falls_back_after_failed_startup_and_stays_visible(self):
        from unittest.mock import Mock
        from src.engine.startup_calibration import AutoCalibration
        app=S(_sync_runtime_services=Mock());cal=AutoCalibration()
        cal.pending_reason='startup'
        with patch.object(displays,'desktop_preview',False),patch.object(displays,'center_on_primary') as center, \
             patch('pygame.mouse.set_visible'),patch.object(cal,'run',return_value=dict(saved=False,error='no marker fit')):
            result=cal.step(app)
            self.assertTrue(result['desktop_fallback']);self.assertTrue(displays.desktop_preview)
            center.assert_called_once();app._sync_runtime_services.assert_called_once_with(force=True)
            with patch('pygame.display.get_desktop_sizes',return_value=[(1920,1080),(1024,768)]),patch('src.engine.settings.load_camera_calibration',return_value=CAL):
                self.assertEqual(AutoCalibration().run(app,'window_moved')['skipped'],'desktop_preview')

    def test_successful_projector_start_does_not_fall_back(self):
        from unittest.mock import Mock
        from src.engine.startup_calibration import AutoCalibration
        cal=AutoCalibration();cal.pending_reason='startup'
        with patch.object(cal,'run',return_value=dict(saved=True)),patch.object(displays,'enter_desktop_preview') as fallback:
            self.assertTrue(cal.step(S())['saved']);fallback.assert_not_called()

    def test_forced_desktop_overrides_retained_hdmi(self):
        with patch.dict(os.environ,{'SKJUTBANA_DESKTOP_PREVIEW':'1'}):
            self.assertIsNone(displays.projector_display_index())

    def test_projector_slot_and_uncalibrated_first_screen(self):
        with patch('pygame.display.get_desktop_sizes',return_value=[(1920,1080),(1024,768)]),patch('src.engine.settings.load_camera_calibration',return_value=CAL):
            self.assertEqual(displays.projector_display_index(),1)
        with patch('pygame.display.get_desktop_sizes',return_value=[(1920,1080)]),patch('src.engine.settings.load_camera_calibration',return_value={}):
            self.assertIsNone(displays.projector_display_index())

    def test_projector_only_calibration_still_supported(self):
        cal={'setup_at_calibration':{'window':{'display_index':0,'desktop_sizes':[[1024,768]]}}}
        with patch('pygame.display.get_desktop_sizes',return_value=[(1024,768)]),patch('src.engine.settings.load_camera_calibration',return_value=cal):
            self.assertEqual(displays.projector_display_index(),0)

    def test_desktop_does_not_wait_for_optical_reference(self):
        from src.engine.precision_flash import resolve_policy
        with patch.object(displays,'desktop_preview',True):
            self.assertFalse(resolve_policy(S(hit_precision='OBJECT',precision_flash='object_glow',object_highlight=True))[0])

    def test_scanner_stays_off_for_desktop_and_resumes_for_projector(self):
        from src.engine.app import App
        from unittest.mock import Mock
        scanner=S(enabled=False,disable=Mock(),enable=Mock())
        with patch('src.engine.app.hit_scanner',scanner):
            with patch.object(displays,'desktop_preview',True):App._sync_runtime_services(S(scene=S(wants_hit_scanning=True)),True)
            scanner.disable.assert_called_once();scanner.enable.assert_not_called()
            with patch.object(displays,'desktop_preview',False):App._sync_runtime_services(S(scene=S(wants_hit_scanning=True)),True)
            scanner.enable.assert_called_once()

    def test_trench_desktop_ignores_microphone_shots(self):
        import pygame
        from content.games.infinite_trench_game import InfiniteTrenchGame
        with patch.object(displays,'desktop_preview',True),patch('content.games.infinite_trench_holes.FlashHoleFinder'):
            game=InfiniteTrenchGame('/tmp',pygame.Rect(0,0,800,600))
            self.assertTrue(game.desktop_preview)
            with patch.object(game,'_send') as send:
                game._on_audio_peak(S(timestamp=1.));send.assert_not_called()

    def test_mouse_xy_ignores_camera_roundtrip_but_real_hit_keeps_it(self):
        from src.engine.input.hit_input import HitInput
        h=HitInput.__new__(HitInput)
        h._canonical_camera_to_screen=lambda x,y:(999.,888.)
        h._camera_to_scanport=lambda x,y:None
        h._camera_to_screen_via_scanport=lambda x,y:None
        h._camera_to_screen_via_homography=lambda x,y:None
        h._screen_to_spaces=lambda x,y:(x-10,y-20,x,y,0.,0.)
        mouse=h._build_event_from_camera(source='mouse',camera_x=1.,camera_y=2.,requested_screen_x=100.,requested_screen_y=120.,is_simulated=True)
        self.assertEqual((mouse.game_x,mouse.game_y),(90.,100.));self.assertTrue(mouse.is_simulated)
        physical=h._build_event_from_camera(source='camera',camera_x=1.,camera_y=2.)
        self.assertEqual((physical.screen_x,physical.screen_y),(999.,888.));self.assertFalse(physical.is_simulated)

if __name__=='__main__':unittest.main()
