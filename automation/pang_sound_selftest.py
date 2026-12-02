"""PANG crash sounds and the speaker holdoff (own sounds must never become shots). No hardware."""
import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy');os.environ.setdefault('SDL_AUDIODRIVER','dummy')
import time
import unittest
from types import SimpleNamespace as S
import pygame


class HoldoffTests(unittest.TestCase):
    def test_own_sound_inside_holdoff_is_not_dispatched(self):
        from src.engine.audio.audio_peak_detector import AudioPeakDetector,AudioPeakEvent
        det=AudioPeakDetector();got=[];det.subscribe(got.append)
        sound=S(get_length=lambda:.5,play=lambda:object())
        record=det.play_feedback(sound,owner='t',shot_id=1,cue='glass',holdoff_s=.35)
        self.assertAlmostEqual(record['input_holdoff_until'],record['start_ts']+.85,delta=.01)
        now=time.time()
        loud=AudioPeakEvent(timestamp=now+.2,peak=.9,rms=.1);loud.acquisition=None;loud.diagnostics={}
        synthetic=AudioPeakEvent(timestamp=now+.3,peak=.9,rms=0.);synthetic.acquisition=None;synthetic.diagnostics={'synthetic':True}
        later=AudioPeakEvent(timestamp=record['input_holdoff_until']+.05,peak=.9,rms=.1);later.acquisition=None;later.diagnostics={}
        det._pending_dispatch.extend([loud,synthetic,later]);det.update()
        self.assertEqual(got,[synthetic,later])

    def test_without_opt_in_nothing_is_gated(self):
        from src.engine.audio.audio_peak_detector import AudioPeakDetector,AudioPeakEvent
        det=AudioPeakDetector();got=[];det.subscribe(got.append)
        det.play_feedback(S(get_length=lambda:.5,play=lambda:object()),owner='t',shot_id=1,cue='x')
        ev=AudioPeakEvent(timestamp=time.time(),peak=.9,rms=.1);ev.acquisition=None;ev.diagnostics={}
        det._pending_dispatch.append(ev);det.update();self.assertEqual(got,[ev])


class SoundTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.mixer.init(44100,-16,2)
        from content.games.pang_sounds import PangSounds
        cls.sounds=PangSounds()

    @classmethod
    def tearDownClass(cls):pygame.mixer.quit()

    def test_every_material_has_variants_of_sane_length(self):
        from content.games.pang_sounds import RECIPES
        for key in RECIPES:
            variants=self.sounds.sounds.get(key);self.assertTrue(variants,key)
            for s in variants:self.assertTrue(.1<s.get_length()<2.5,(key,s.get_length()))

    def test_material_mapping(self):
        from content.games.pang_sounds import material_key as k
        self.assertEqual(k('home_tv','screen','glass',True),'screen')
        self.assertEqual(k('home_aquarium','glass','glass',True),'aquarium')
        self.assertEqual(k('home_vase','body','ceramic',True),'ceramic')
        self.assertEqual(k('home_fridge','case','metal',False),'metal_dent')
        self.assertEqual(k('furn_living_sofa','frame','wood',False),'thud')
        self.assertEqual(k(None,None,None,True,surface='wall',template='living'),'wall')
        self.assertEqual(k(None,None,None,True,surface='floor',template='kitchen'),'tile')
        self.assertEqual(k(None,None,None,True,surface='floor',template='living'),'floor_wood')


if __name__=='__main__':unittest.main()
