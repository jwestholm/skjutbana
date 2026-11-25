"""REAL OBJECT measurement contracts; no camera/projector."""
import unittest
import json
import tempfile
import sys
from pathlib import Path
from unittest.mock import patch
import numpy as np
from automation.bench.dense_real import classify, cooldown_shots, frozen_mapper, validate
from automation.can_peak_model import labels
from automation.can_peak_dataset import shot_rows


class DenseRealTests(unittest.TestCase):
    def test_real_candidates_reach_every_fit_but_not_holdout(self):
        from automation import can_peak_model as model
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); extra = root/'extra'; extra.mkdir()
            def write(directory, name, sessions):
                meta = [dict(session=session, sid=1, dist=distance, truth='a', inside=['a'])
                        for session in sessions for distance in (1.,10.)]
                np.savez(directory/f'{name}.npz', X=np.array([[1.],[0.]]*len(sessions)), features=np.array(['s']))
                (directory/f'{name}_meta.jsonl').write_text(''.join(json.dumps(m)+'\n' for m in meta))
                (directory/f'{name}_shots.jsonl').write_text(''.join(json.dumps(dict(session=s,sid=1,truth='a'))+'\n' for s in sessions))
            for split in ('dev','val','real','test'):
                write(root, split, [split+'1',split+'2'])
            write(extra, 'real_train', ['new-real'])
            fits = []
            original = model.train
            def record(X, meta):
                fits.append({m['session'] for m in meta})
                return original(X, meta)
            with patch.object(model, 'train', side_effect=record):
                model.main([str(root), '--real-train', str(extra)])
            self.assertEqual(len(fits), 3)
            self.assertTrue(all('new-real' in fit for fit in fits))
            self.assertTrue(all(not any(s.startswith(('val','test','real')) for s in fit) for fit in fits))
            result = json.loads((root/'model.json').read_text())
            self.assertEqual(result['status'], 'SHADOW_ONLY')
            self.assertIsNotNone(result['real_train_sha256'])
            self.assertEqual(result['test']['on'], 2)

    def test_training_rejects_test_session_even_without_candidates(self):
        from automation import can_peak_model
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); extra = root/'extra'; extra.mkdir()
            for name in ('dev','val','real','test'):
                np.savez(root/f'{name}.npz', X=np.zeros((0,1)), features=np.array(['s']))
                (root/f'{name}_meta.jsonl').write_text('')
                (root/f'{name}_shots.jsonl').write_text(json.dumps(dict(session='held',sid=1,truth='a'))+'\n')
            np.savez(extra/'real_train.npz', X=np.zeros((0,1)), features=np.array(['s']))
            (extra/'real_train_meta.jsonl').write_text('')
            (extra/'real_train_shots.jsonl').write_text(json.dumps(dict(session='held',sid=2))+'\n')
            with patch.object(sys, 'argv', ['can_peak_model', str(root), '--real-train', str(extra)]):
                with self.assertRaisesRegex(ValueError, 'overlaps'):
                    can_peak_model.main()
            self.assertFalse((root/'model.json').exists())

    def test_exact_and_object_are_both_required(self):
        self.assertEqual(classify('a', ['a'], 1.9), 'correct')
        self.assertEqual(classify('a', ['a'], 2.1), 'wrong')
        self.assertEqual(classify('b', ['a'], 0), 'wrong')
        self.assertEqual(classify('a', [], 0), 'false')
        self.assertEqual(classify(None, ['a'], None), 'uncertain')
        self.assertEqual(classify('a', None, None), 'unlabelled')

    def test_followers_do_not_truncate_shot(self):
        shots = {1:dict(peak_ts=10), 2:dict(peak_ts=10.08), 3:dict(peak_ts=11)}
        self.assertEqual(list(cooldown_shots(shots)), [1, 3])

    def test_frozen_homography_direction(self):
        f = frozen_mapper(dict(viewport=[20,10,760,580],camera_calibration=dict(homography=[[2,0,0],[0,3,0],[0,0,1]])))
        self.assertEqual(f(15,10), (10,20))

    def test_unlabelled_not_negative(self):
        self.assertEqual(labels([dict(label_valid=False), dict(dist=1),dict(dist=10)]).tolist(), [-1,1,0])

    def test_cooldown_is_mandatory(self):
        with self.assertRaises(ValueError): validate(dict(audio_cooldown_s=.01))

    def test_no_nearest_pre_fallback_or_future_post(self):
        class Frames:
            ts = np.array([1., 1.4, 1.5, 1.6])
            def gray(self, i): raise AssertionError('must abstain before reading pixels')
        self.assertEqual(shot_rows(dict(peak_ts=1.,pre_frame_ts=[.9]), Frames(), lambda x,y:(x,y)), [])
        self.assertEqual(shot_rows(dict(peak_ts=1.,pre_frame_ts=[1.]), Frames(), lambda x,y:(x,y),1.5), [])

if __name__ == '__main__': unittest.main()
