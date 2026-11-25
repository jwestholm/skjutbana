"""Deterministic CPU fixtures only; no physical accuracy claims."""
import hashlib
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
import numpy as np
from automation import physical_render_history as r
from src.engine.shot_dense_h15 import dense_top


class MaskTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        p = Path(self.tmp.name)/'poly.npy'
        poly = np.zeros((10,2)); poly[0] = [2200,1350]; poly[4,0] = 700; poly[1,1] = 400
        np.save(p,poly)
        self.config = dict(polynomial_path=str(p), polynomial_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
            placement_verified=True, sdl_window={}, projector_client_origin=[0,0], camera_shape=[120,160], timing_guard_s=.1)
        self.h = r.RenderChangeHistory(self.config)
        self.a = np.full((120,160,3),128,np.uint8)
        self.h.append(self.a.copy(),1,.8,.81)
        self.h.append(self.a.copy(),1,.9,.91)

    def mask(self):
        return self.h.mask(1.,1.2,(0,0,160,120),(120,160))

    def test_static(self):
        self.h.append(self.a.copy(),1,1.19,1.21)
        valid,d = self.mask()
        self.assertTrue(valid.all()); self.assertEqual(d['excluded_pixels'],0)

    def test_transient_and_support(self):
        b = self.a.copy(); b[60,80] = 255
        self.h.append(b,1,1.05,1.06)
        self.h.append(self.a.copy(),1,1.19,1.21)
        valid,d = self.mask()
        self.assertFalse(valid[60,80]); self.assertFalse(valid[20,40]); self.assertTrue(valid[19,39])
        self.assertEqual(d['excluded_pixels'],6561)

    def test_missing_or_changed_owner(self):
        self.assertIsNone(self.mask()[0])
        self.h.append(self.a.copy(),2,1.19,1.21)
        self.assertIsNone(self.mask()[0])

    def test_geometry_and_hash(self):
        self.h.append(self.a.copy(),1,1.19,1.21)
        self.assertIsNone(self.h.mask(1,1.2,(0,0,160,120),(121,160))[0])
        self.config['polynomial_sha256']='bad'
        with self.assertRaises(ValueError): r.RenderChangeHistory(self.config)

    def test_history_bound(self):
        for i in range(150): self.h.append(self.a.copy(),1,2+i*.01,2.001+i*.01)
        self.assertEqual(len(self.h.ring),r.MAX_FRAMES)
        self.assertIsNone(self.mask()[0])

    def test_mask_before_top_k(self):
        pre = np.full((120,160),140,np.float32); post = pre.copy()
        post[58:63,48:53]=20; post[58:63,108:113]=60
        valid = np.ones(pre.shape,bool); valid[:, :80]=False
        self.assertLess(dense_top(pre,post,top_n=1)[0][0],80)
        self.assertGreater(dense_top(pre,post,top_n=1,valid_mask=valid)[0][0],80)
        self.assertEqual(dense_top(pre,post,valid_mask=np.zeros_like(valid)),[])

    def test_unavailable_live_adapter(self):
        with patch.object(r,'_MASK_HISTORY',None):
            self.assertIsNone(r.dense_render_mask(1,2,(0,0,10,10),(120,160))[0])

    def test_live_placement_mismatch_disables(self):
        import pygame
        from types import SimpleNamespace as S
        pygame.display.init()
        self.addCleanup(pygame.display.quit)
        screen=pygame.display.set_mode((160,120))
        self.h.call('presented',screen,S(),1.,1.01,100.)
        self.assertIn('placement',self.h.failed)
        self.assertIsNone(self.mask()[0])

    def test_query_missing_history_abstains(self):
        from automation.object_physical_query_selftest import snapshot,frame
        from dataclasses import replace
        from src.engine.camera.object_physical_query import ObjectPhysicalQuery
        # Use existing frozen region dataclass with an OBJECT request.
        from types import SimpleNamespace as S
        game=S(metadata={'physical_query':{'result_semantics':'OBJECT_HIT','evidence_method':'dense'}})
        snap=replace(snapshot(),game_regions=(game,))
        pre=np.full((240,360),140,np.uint8)
        with patch.dict('os.environ',{'SKJUTBANA_OBJECT_RENDER_MASK':'1','SKJUTBANA_OBJECT_DENSE_POST_FRAMES':'1'}), patch.object(r,'_MASK_HISTORY',None):
            q=ObjectPhysicalQuery(snap,[frame(pre,1.94)],camera_to_game=lambda x,y:(x,y))
            result=q.observe(frame(pre,2.4),delivered_ts=2.41)
        self.assertEqual(result['reason'],'render_mask_unavailable')
        self.assertTrue(result['final']); self.assertEqual(result['status'],'UNCERTAIN')
        # Available all-masked history is a valid nuisance result, not a hit.
        with patch.dict('os.environ',{'SKJUTBANA_OBJECT_RENDER_MASK':'1','SKJUTBANA_OBJECT_DENSE_POST_FRAMES':'1'}), patch.object(r,'dense_render_mask',side_effect=lambda a,b,bounds,shape: (np.zeros((bounds[3]-bounds[1],bounds[2]-bounds[0]),bool), {'status':'AVAILABLE'})):
            q=ObjectPhysicalQuery(snap,[frame(pre,1.94)],camera_to_game=lambda x,y:(x,y))
            result=q.observe(frame(pre,2.4),delivered_ts=2.41)
        self.assertEqual(result['reason'],'dense_no_accepted_dot')


if __name__=='__main__': unittest.main()
