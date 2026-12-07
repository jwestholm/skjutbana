"""Contrast probe rendering only: no camera, detector tuning, or real-hole truth."""
import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy');os.environ.setdefault('SDL_AUDIODRIVER','dummy')
import unittest
from types import SimpleNamespace as S
from unittest.mock import patch,Mock
import numpy as np
import pygame
from src.engine.test_shots import TestShots,RADIUS

class Tests(unittest.TestCase):
    def surface(self):
        data=np.arange(24*24*3,dtype=np.uint8).reshape(24,24,3)
        return pygame.surfarray.make_surface(data)
    def test_default_marks_remain_pixel_identical(self):
        actual=self.surface();expected=actual.copy();t=TestShots();t.holes=[(10,12),(0,0)]
        for x,y in t.holes:pygame.draw.circle(expected,(8,8,8),(x,y),int(round(RADIUS)))
        t.render(actual);np.testing.assert_array_equal(pygame.surfarray.array3d(actual),pygame.surfarray.array3d(expected))
    def test_zero_opacity_is_exactly_no_change_even_on_texture(self):
        actual=self.surface();before=pygame.surfarray.array3d(actual).copy();t=TestShots();t.holes=[(10,12)];t.hole_darken[0]=0.
        t.render(actual);np.testing.assert_array_equal(before,pygame.surfarray.array3d(actual))
    def test_partial_mark_darkens_without_moving_center_or_touching_outside(self):
        actual=pygame.Surface((24,24));actual.fill((200,160,120));t=TestShots();t.holes=[(10,12)];t.hole_darken[0]=.25
        t.render(actual);pixel=actual.get_at((10,12));self.assertTrue(all(abs(a-b)<=1 for a,b in zip(pixel[:3],(150,120,90))))
        self.assertEqual(actual.get_at((0,0))[:3],(200,160,120));self.assertEqual(t.holes,[(10,12)])
    def test_clear_removes_style_before_index_reuse(self):
        t=TestShots();t.holes=[(10,12)];t.hole_darken[0]=.25;t.clear_holes();t.holes.append((10,12))
        actual=pygame.Surface((24,24));actual.fill('white');t.render(actual);self.assertEqual(actual.get_at((10,12))[:3],(8,8,8))
    def test_request_records_contrast_only_when_requested(self):
        t=TestShots();t._subscribe=Mock();scene=S(game=S(shot_input_mode='OBJECT'))
        with patch('src.engine.test_shots._viewport',return_value=(0,0,24,24)),patch('src.engine.test_shots._inner',return_value=scene):
            spec=t.request(scene,dict(mode='xy',x=10,y=12));self.assertNotIn('darken',spec)
            spec=t.request(scene,dict(mode='xy',x=10,y=12,darken=.25));self.assertEqual(spec['darken'],.25)
            n=t.n
            for value in (-.1,1.1,float('nan'),float('inf'),'bad'):
                with self.assertRaises((ValueError,TypeError)):t.request(scene,dict(mode='xy',x=10,y=12,darken=value))
            self.assertEqual(t.n,n)
            scene.game.shot_input_mode='SHOT_ONLY'
            with self.assertRaises(ValueError):t.request(scene,dict(mode='xy',x=10,y=12,darken=.25))

if __name__=='__main__':unittest.main()
