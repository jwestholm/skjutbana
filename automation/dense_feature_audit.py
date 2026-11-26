"""Pin raw recording hashes and prove final/extracted frame-selection equivalence.

python3 -m automation.dense_feature_audit NEW_EXTRACTION_DIR
Reads source recordings, writes only new audit files in the evaluation run.
"""
from pathlib import Path
import json,importlib.util,hashlib
from concurrent.futures import ThreadPoolExecutor
from automation.can_dense_offline import load_shots
from automation.bench.dense_real import cooldown_shots
from src.engine.camera.dense_peak_model import feature_frame_indices
from automation.bench.candidate_cache import file_hash
import numpy as np
import argparse
p=argparse.ArgumentParser();p.add_argument('dataset',type=Path);root=p.parse_args().dataset
for name in ('selected_frames.jsonl','frame_selection_equivalence.json','camera_hashes.json'):
 if (root/name).exists():raise FileExistsError(root/name)
spec=importlib.util.spec_from_file_location('extracted_features',root/'dense_peak_model_at_extraction.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
entries=json.loads((root/'registration.json').read_text());camera=set();audit=[]
for e in entries:
 d=Path(e['session'])
 camera.update([d/'camera.bin'] if (d/'camera.bin').exists() else [d/'camera.bin.zc',d/'camera_chunks.json'])
 ts=np.array([json.loads(l)['acquisition']['receive_wall_ts'] for l in (d/'camera_index.jsonl').open()])
 shots=cooldown_shots(load_shots(e['log']));ordered=sorted(shots,key=lambda sid:shots[sid]['peak_ts'])
 for k,sid in enumerate(ordered):
  s=shots[sid];nxt=shots[ordered[k+1]]['peak_ts'] if k+1<len(ordered) else float('inf')
  args=(ts,s['peak_ts'],s.get('pre_frame_ts',[]));a=module.feature_frame_indices(*args,next_peak=nxt);b=feature_frame_indices(*args,next_peak=nxt)
  if a!=b:raise AssertionError((d,sid,a,b))
  audit.append(dict(split=e['split'],session=d.name,sid=sid,pre_indices=a[0],post_indices=a[1],
   pre_ts=ts[a[0]].tolist(),post_ts=ts[a[1]].tolist()))
(root/'selected_frames.jsonl').write_text(''.join(json.dumps(a)+'\n' for a in audit))
(root/'frame_selection_equivalence.json').write_text(json.dumps(dict(checked=len(audit),identical=True,
 extraction_source_sha256=file_hash(root/'dense_peak_model_at_extraction.py'),final_source_sha256=file_hash(Path('src/engine/camera/dense_peak_model.py')),
 note='Frozen extraction helper and final shared helper select identical actual recorded indices for every logged opportunity.'),indent=2))
def hashed(p):
 print('hash',p,flush=True);return dict(path=str(p),bytes=p.stat().st_size,sha256=file_hash(p))
with ThreadPoolExecutor(max_workers=2) as pool:rows=list(pool.map(hashed,sorted(camera)))
(root/'camera_hashes.json').write_text(json.dumps(rows,indent=2))
print('hashing complete',len(rows),flush=True)
