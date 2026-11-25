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
        # presentations closer than BUCKET_S coalesce; the bucket count stays bounded
        for i in range(150): self.h.append(self.a.copy(),1,2+i*.06,2.001+i*.06)
        self.assertEqual(len(self.h.ring),r.MAX_FRAMES)
        self.assertIsNone(self.mask()[0])

    def test_fast_presentations_coalesce_and_keep_changes(self):
        for i in range(300):                      # 300 frames at 5 ms (uncapped loop) = 1.5 s
            a=self.a.copy(); a[0,i%10]=i%255; self.h.append(a,1,2+i*.005,2.001+i*.005)
        self.assertLessEqual(len(self.h.ring),31)
        self.assertTrue(any(d[0,:10].any() for _,_,d in self.h.ring))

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


class LiveCalibrationTests(unittest.TestCase):
    def setUp(self):
        from types import SimpleNamespace as S
        from src.engine.input.hit_input import hit_input
        self.cal = dict(homography=np.eye(3).tolist(), camera_frame_size=[640,480],
            setup_at_calibration=dict(window=dict(client_surface_size=[640,480],
                sdl_window_size=[640,480], sdl_desktop_position=[20,30], display_index=1)),
            camera_distortion=dict(model='radial2_v1', center_px=[320,240], normalization_px=640,
                k1=.02,k2=-.003,homography_undistorted=np.eye(3).tolist(),
                screen_residual_poly=dict(degree=3,center=[320,240],scale=[320,240],
                    coef_x=[.2,.1,0,0,.03,0,0,0,0,0],coef_y=[-.1,.05,0,0,0,0,0,0,0,0])))
        self.patch = patch.object(hit_input,'calibration_data',self.cal)
        self.patch.start(); self.addCleanup(self.patch.stop)
        self.h = r.RenderChangeHistory(dict(mapping='live_calibration',timing_guard_s=.1))
        self.a = np.full((480,640,3),128,np.uint8)

    def test_transient_placement_failure_recovers_when_window_arrives(self):
        # Startup: frames before the calibration moves the window fail; once placement matches, history restarts.
        from types import SimpleNamespace as S
        fake_win = S(position=[0, 0], size=[640, 480], display_index=1)
        screen = S(get_size=lambda: (640, 480))
        with patch('src.engine.display_window.display_window', lambda: fake_win), \
             patch.object(r, 'renderer_status', lambda scene: dict(status='AVAILABLE', instances=())), \
             patch.object(r, 'copy_render_pixels', lambda s: np.full((480, 640, 3), 128, np.uint8)):
            self.h.call('presented', screen, S(), 1., 1.01, 100.)
            self.assertIn('placement', self.h.failed)
            fake_win.position = [20, 30]                      # the calibrated placement
            self.h.call('presented', screen, S(), 1.02, 1.03, 100.05)
            self.assertIsNone(self.h.failed)
            self.assertEqual(len(self.h.ring), 1)              # restarted history, not the failed one

    def test_lens_poly_parity_cache_and_change(self):
        from src.engine import lens_model
        import time
        bounds=(80,80,560,400)
        start=time.perf_counter(); mx,my=self.h._live_maps(bounds,(480,640))
        cold=(time.perf_counter()-start)*1000
        yy,xx=np.mgrid[40:440,40:600]
        expected=lens_model.map_camera_points(lens_model.parse(self.cal),np.c_[xx.ravel(),yy.ravel()])
        error=float(np.max(np.abs(np.c_[mx.ravel(),my.ravel()]-expected)))
        self.assertLess(error,4e-5)
        start=time.perf_counter()
        for _ in range(100):
            self.assertIs(self.h._live_maps(bounds,(480,640))[0],mx)
        warm=(time.perf_counter()-start)*10
        self.assertLess(cold,2000); self.assertLess(warm,10)
        self.assertLessEqual(sum(m.nbytes for pair in self.h.maps.values() for m in pair),64*1024*1024)
        print(f'LIVE_MAP cost: cold={cold:.3f} ms warm={warm:.4f} ms max_float32_error={error:.8f} px bytes={mx.nbytes+my.nbytes}')
        digest=self.h.mapping_hash
        self.cal['camera_distortion']['screen_residual_poly']['coef_x'][0]+=.1
        valid,d=self.h.mask(1,2,bounds,(480,640),digest)
        self.assertIsNone(valid);self.assertEqual(d['reason'],'query_mapping_changed')
        self.assertNotEqual(digest,self.h.mapping_hash);self.assertEqual(self.h.maps,{})

    def test_plain_and_static_mask(self):
        del self.cal['camera_distortion'];self.h._refresh_calibration()
        mx,my=self.h._live_maps((80,80,120,120),(480,640))
        self.assertEqual(mx[0,0],40);self.assertEqual(my[0,0],40)
        for start,end in ((.7,.8),(.9,.91),(1.19,1.21)):
            self.h.append(self.a.copy(),1,start,end)
        valid,d=self.h.mask(1,1.2,(80,80,120,120),(480,640),self.h.mapping_hash)
        self.assertTrue(valid.all());self.assertEqual(d['status'],'AVAILABLE')

    def test_placement_fails_closed(self):
        from types import SimpleNamespace as S
        screen=S(get_size=lambda:(640,480))
        for window in (S(size=(640,480),position=(21,30),display_index=1),
                       S(size=(641,480),position=(20,30),display_index=1),
                       S(size=(640,480),position=(20,30),display_index=0)):
            with patch('src.engine.display_window.display_window',return_value=window):
                self.h.call('presented',screen,S(),1,1.01,100)
            self.assertIn('placement',self.h.failed)
            self.assertIsNone(self.h.mask(1,2,(80,80,120,120),(480,640))[0])
        del self.cal['setup_at_calibration']['window']['client_surface_size']
        self.assertIsNone(self.h.mask(1,2,(80,80,120,120),(480,640))[0])

    def test_matching_placement_and_mask_cost(self):
        import time
        from types import SimpleNamespace as S
        screen=S(get_size=lambda:(640,480))
        window=S(size=(640,480),position=(20,30),display_index=1)
        with patch('src.engine.display_window.display_window',return_value=window), patch.object(r,'renderer_status',return_value=dict(status='AVAILABLE',instances=[])), patch.object(r,'copy_render_pixels',return_value=self.a):
            for start,end in ((.7,.8),(.9,.91),(1.19,1.21)):
                self.h.presented(screen,S(),start,end,end)
        # Keep one stable renderer owner for the covered synthetic interval.
        self.h.ring.clear();self.h.previous=None
        for start,end in ((.7,.8),(.9,.91),(1.19,1.21)):
            self.h.append(self.a,1,start,end)
        times=[]
        for _ in range(6):
            start=time.perf_counter()
            valid,d=self.h.mask(1,1.2,(80,80,560,400),(480,640),self.h.mapping_hash)
            times.append((time.perf_counter()-start)*1000)
            self.assertTrue(valid.all())
        self.assertLess(max(times),2000)
        print(f'LIVE_MASK cost: cold={times[0]:.3f} ms warm_median={np.median(times[1:]):.3f} ms (480x320 output)')

    def test_query_freezes_mapping(self):
        from automation.object_physical_query_selftest import snapshot,frame
        from dataclasses import replace
        from types import SimpleNamespace as S
        from src.engine.camera.object_physical_query import ObjectPhysicalQuery
        game=S(metadata={'physical_query':{'result_semantics':'OBJECT_HIT','evidence_method':'dense'}})
        snap=replace(snapshot(),game_regions=(game,))
        pre=np.full((240,360),140,np.uint8)
        self.cal['camera_frame_size']=[360,240]
        with patch.dict('os.environ',{'SKJUTBANA_OBJECT_RENDER_MASK':'1','SKJUTBANA_OBJECT_DENSE_POST_FRAMES':'1'}), patch.object(r,'_MASK_HISTORY',self.h):
            q=ObjectPhysicalQuery(snap,[frame(pre,1.94)],camera_to_game=lambda x,y:(x,y))
            frozen=q.render_mask_mapping_hash
            self.cal['homography'][0][2]=1
            result=q.observe(frame(pre,2.4),delivered_ts=2.41)
        self.assertEqual(result['reason'],'render_mask_unavailable')
        self.assertEqual(q.render_mask_diagnostics['reason'],'query_mapping_changed')
        self.assertNotEqual(frozen,self.h.mapping_hash)

    def test_cache_bound_and_oversize(self):
        for x in range(6):
            self.h._live_maps((80+x,80,120+x,120),(480,640))
        self.assertEqual(len(self.h.maps),4)
        with self.assertRaisesRegex(ValueError,'size bound'):
            self.h._live_maps((0,0,3840,2160),(2160,3840))

    def test_live_environment_and_json(self):
        import json
        with patch.dict('os.environ',{'SKJUTBANA_RENDER_MASK_CONFIG':'live'}):
            h=r.start_mask_history();self.addCleanup(h.close)
            self.assertTrue(h.live)
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'live.json';p.write_text(json.dumps(dict(mapping='live_calibration')))
            with patch.dict('os.environ',{'SKJUTBANA_RENDER_MASK_CONFIG':str(p)}):
                h=r.start_mask_history();self.addCleanup(h.close)
                self.assertTrue(h.live)

if __name__=='__main__': unittest.main()
