"""Bounded visual-only projector review using the existing CameraManager owner.

Run only with the main application/camera stopped. No microphone, detector,
calibration save, probe projection or physical-shot recording is started.
"""
import argparse
from collections import deque
from pathlib import Path
import json
import shutil
import subprocess
import time

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--seconds',type=float,default=8.)
    args=p.parse_args();out=Path(args.output);out.mkdir(parents=True,exist_ok=False)
    if shutil.which('fuser'):
        check=subprocess.run(['fuser','/dev/video0'],capture_output=True,text=True)
        if check.returncode==0 and check.stdout.strip():raise RuntimeError('camera already owned: '+check.stdout.strip())
    import cv2
    from src.engine.camera.camera_manager import camera_manager
    camera_manager._ring=deque(maxlen=8)
    if not camera_manager.start():raise RuntimeError(camera_manager.last_error)
    writer=None;timestamps=[]
    try:
        start=time.monotonic();last=None;next_save=start+1.;last_still=-1
        while time.monotonic()-start<args.seconds+1.:
            camera_manager.update();ring=camera_manager.get_ring_snapshot()
            if not ring or ring[-1].timestamp==last:time.sleep(.01);continue
            frame=ring[-1];last=frame.timestamp
            if time.monotonic()<next_save:continue
            next_save+=.1
            image=frame.frame_bgr;scale=min(1.,1280/max(image.shape[:2]))
            small=cv2.resize(image,(round(image.shape[1]*scale),round(image.shape[0]*scale)))
            if writer is None:
                writer=cv2.VideoWriter(str(out/'camera_review.avi'),cv2.VideoWriter_fourcc(*'MJPG'),10.,(small.shape[1],small.shape[0]))
            writer.write(small);elapsed=time.monotonic()-start
            timestamps.append(dict(elapsed_s=elapsed,receive_wall_ts=frame.timestamp))
            if int(elapsed)!=last_still:
                last_still=int(elapsed);cv2.imwrite(str(out/f'camera_{last_still:02d}.jpg'),image)
        (out/'review.json').write_text(json.dumps(dict(kind='visual-only, not shot/exposure/accuracy validation',frames=timestamps),indent=2))
        print('Camera visual review saved:',out,len(timestamps),'frames')
    finally:
        if writer:writer.release()
        camera_manager.stop()

if __name__=='__main__':main()
