"""Reproducible synthetic mask regression; NOT physical-shot validation.

python3 -m automation.render_change_mask_eval --out NEW_DIRECTORY
"""
import argparse
import hashlib
import json
from pathlib import Path
import time
import numpy as np
from automation.physical_render_history import RenderChangeHistory
from src.engine.shot_dense_h15 import dense_top


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args(); args.out.mkdir(parents=True,exist_ok=False)
    poly=np.zeros((10,2)); poly[0]=[2200,1350]; poly[4,0]=700; poly[1,1]=400
    path=args.out/'synthetic_identity_poly.npy'; np.save(path,poly)
    cfg=dict(polynomial_path=str(path.resolve()),polynomial_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        placement_verified=True,sdl_window={},projector_client_origin=[0,0],camera_shape=[240,360],timing_guard_s=.1)
    (args.out/'config.json').write_text(json.dumps(cfg,indent=2)+'\n')
    render=np.full((240,360,3),140,np.uint8)
    changed=render.copy()
    for x,y in [(70,70),(150,70),(230,70)]: changed[y-2:y+3,x-2:x+3]=20
    pre=render[:,:,0].astype(np.float32); post=changed[:,:,0].astype(np.float32).copy()
    post[168:173,278:283]=60  # Camera-only stable physical-change fixture.
    h=RenderChangeHistory(cfg)
    h.append(render,1,.8,.81);h.append(render,1,.9,.91)
    h.append(changed,1,1.05,1.06);h.append(changed,1,1.19,1.21)
    started=time.perf_counter();valid,diagnostics=h.mask(1.,1.2,(0,0,360,240),(240,360))
    mask_ms=(time.perf_counter()-started)*1000
    raw=dense_top(pre,post,top_n=6);masked=dense_top(pre,post,top_n=6,valid_mask=valid)
    def counts(peaks):
        return dict(total=len(peaks),near_stable_change=sum((x-280)**2+(y-170)**2<=4 for x,y,s in peaks),
                    near_projected_change=sum(any((x-a)**2+(y-b)**2<=4 for a,b in [(70,70),(150,70),(230,70)]) for x,y,s in peaks))
    np.savez_compressed(args.out/'inputs.npz',render_pre=render,render_post=changed,camera_pre=pre,camera_post=post,valid=valid)
    result=dict(kind='SYNTHETIC_CPU_FIXTURE_NOT_PHYSICAL_OR_LIVE_REPLAY',raw=counts(raw),masked=counts(masked),
        raw_peaks=raw,masked_peaks=masked,mask_ms=mask_ms,diagnostics=diagnostics,
        source_sha256={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),Path('automation/physical_render_history.py'),Path('src/engine/shot_dense_h15.py')]})
    (args.out/'report.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
