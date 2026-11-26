"""Shared dense measurement parity, including the actual live SHADOW adapter.

Optional recorded fixture: DENSE_FEATURE_SESSION and DENSE_FEATURE_LOG.
No camera, app, model installation or physical validation.
"""
import os
import math
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
from automation.can_peak_dataset import shot_rows
from src.engine.camera.dense_peak_model import (feature_frame_indices, feature_crop,
    feature_tiles, tile_bounds, FEATURES_V2)
from src.engine.camera.object_physical_query import ObjectPhysicalQuery


def assert_live_parity(case, shot, frames, bgr, next_peak=math.inf):
    pre, post = feature_frame_indices(frames.ts, shot['peak_ts'], shot['pre_frame_ts'], next_peak=next_peak)
    case.assertTrue(pre and post)
    regions = [SimpleNamespace(x=r['camera_aabb'][0], y=r['camera_aabb'][1],
        width=r['camera_aabb'][2], height=r['camera_aabb'][3]) for r in shot['frozen_regions']]
    observed = []
    model = SimpleNamespace(uses_bright=True, tau=1., ambig_p=.85,
        p=lambda feats: observed.extend(feats) or np.zeros(len(feats)))
    query = SimpleNamespace(shot_id=1, final=False, dense_enabled=True, object_hit_requested=True,
        regions=regions, game_regions=[], _dense_game=lambda x,y:(x,y))
    with patch('src.engine.camera.dense_peak_model.live_model', return_value=model):
        ObjectPhysicalQuery._model_prepare(query, [SimpleNamespace(frame_bgr=bgr(i)) for i in pre])
        for i in post:
            ObjectPhysicalQuery._model_observe(query, SimpleNamespace(frame_bgr=bgr(i)), 3)
        expected = shot_rows(shot, frames, lambda x,y:(x,y), next_peak, bright_candidates=True)
        with patch('src.engine.camera.object_physical_query.time.sleep'):
            ObjectPhysicalQuery._model_shadow(query, query.model_tiles)
    case.assertEqual(query.dense_model['state'], 'scored')
    # Offline API sorts dark/bright together for rule consumers; compare by feature rows.
    key = lambda f: tuple(f)
    case.assertEqual(sorted(observed, key=key), sorted([r['f'] for r in expected], key=key))
    case.assertEqual(len(observed[0]), len(FEATURES_V2))
    return len(observed)


class FeatureTests(unittest.TestCase):
    def test_live_offline_pixels_features(self):
        import cv2
        from src.engine.camera.detector_luma import detector_gray
        rng = np.random.default_rng(14)
        pixels = rng.integers(100,180,(6,120,160,3),dtype=np.uint8)
        for p in pixels[3:]: cv2.circle(p,(75,65),3,(30,30,30),-1)
        frames = SimpleNamespace(ts=np.array([9.8,9.85,9.9,10.36,10.40,10.44]),
            gray=lambda i:detector_gray(pixels[i]).astype(np.float32))
        shot = dict(peak_ts=10., pre_frame_ts=[9.8,9.85,9.9],
            frozen_regions=[dict(camera_aabb=[35,30,80,60]),dict(camera_aabb=[60,45,65,60])])
        assert_live_parity(self, shot, frames, lambda i:pixels[i])

    def test_exact_causal_frame_contract(self):
        ts=np.array([9.7,9.8,9.9,10.35,10.35,10.4,10.45,10.5])
        self.assertEqual(feature_frame_indices(ts,10,[9.7,9.8,9.9]),([0,1,2],[5,6,7]))
        # 10.35 - 10 is just below .35 in binary, matching the live subtraction.
        for pre in ([9.6], [9.9,9.8], [10.], [9.7,9.7]):
            self.assertEqual(feature_frame_indices(ts,10,pre),([],[]))
        self.assertEqual(feature_frame_indices(ts,10,[9.9],next_peak=10.5),([],[]))
        self.assertEqual(feature_frame_indices(np.array([10.,10.4,10.5,10.6]),10,[9.999]),([],[]))
        # Inclusive deadline, strict next event boundary, duplicate POST skipped.
        boundary=np.array([9.9,10.4,10.4,10.5,10.75])
        self.assertEqual(feature_frame_indices(boundary,10,[9.9],deadline=.75),([0],[1,3,4]))
        self.assertEqual(feature_frame_indices(boundary,10,[9.9],next_peak=10.75),([],[]))

    def test_gray_and_bgr_crop_agree(self):
        from src.engine.camera.detector_luma import detector_gray
        a=np.random.default_rng(1).integers(0,256,(60,80,3),dtype=np.uint8)
        bounds=tile_bounds([5,5,40,30])
        np.testing.assert_array_equal(feature_crop(a,bounds),feature_crop(detector_gray(a),bounds,already_gray=True))

    @unittest.skipUnless(os.environ.get('DENSE_FEATURE_SESSION'), 'optional recorded fixture')
    def test_recorded_live_adapter(self):
        import cv2
        from automation.can_dense_offline import Frames, load_shots
        from src.engine.camera.camera_manager import apply_frame_transform
        frames=Frames(os.environ['DENSE_FEATURE_SESSION'])
        shots=load_shots(os.environ['DENSE_FEATURE_LOG'])
        def bgr(i):
            row=frames.rows[i]; frames.fh.seek(row['offset'])
            p=cv2.imdecode(np.frombuffer(frames.fh.read(row['length']),np.uint8),cv2.IMREAD_COLOR)
            a=row['acquisition']
            return apply_frame_transform(p,int(a.get('rotation',0) or 0),bool(a.get('mirror_horizontal')),bool(a.get('mirror_vertical')))
        try:
            checked=0
            ordered=sorted(shots.values(),key=lambda s:s['peak_ts'])
            for i,s in enumerate(ordered):
                nxt=ordered[i+1]['peak_ts'] if i+1<len(ordered) else math.inf
                pre,post=feature_frame_indices(frames.ts,s['peak_ts'],s.get('pre_frame_ts',[]),next_peak=nxt)
                if pre and post:
                    assert_live_parity(self,s,frames,bgr,nxt); checked+=1
            self.assertGreater(checked,0)
            print('Recorded live SHADOW/offline parity:',checked,'shots, exact float feature equality')
        finally: frames.fh.close()


if __name__=='__main__': unittest.main()
