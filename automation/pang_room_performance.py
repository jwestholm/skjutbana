"""Reproducible local PANG reaction benchmark, with optional Git baseline.

Uses simulated mouse hits and a fixed animation clock. Measures software game
render/presentation cost, never detector accuracy. Outputs go to a new directory.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace as S
from unittest.mock import patch


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True)
    p.add_argument('--frames',type=int,default=60);p.add_argument('--baseline-ref')
    p.add_argument('--window',action='store_true');args=p.parse_args()
    if args.frames<6:p.error('at least six reaction frames required')
    out=Path(args.output);out.mkdir(parents=True,exist_ok=False)
    os.environ['SDL_FRAMEBUFFER_ACCELERATION']='0';os.environ['SDL_AUDIODRIVER']='dummy'
    os.environ['SKJUTBANA_PANG_ROOM_HISTORY']=str(out/'history.json')
    if not args.window:os.environ['SDL_VIDEODRIVER']='dummy'
    elif os.environ.get('DISPLAY'):os.environ['SDL_VIDEODRIVER']='x11'
    if args.baseline_ref:
        for name in ('home_room_meshes','home_room_art'):
            path='content/games/'+name+'.py';qualified='content.games.'+name
            source=subprocess.check_output(['git','show',args.baseline_ref+':'+path],text=True)
            module=importlib.util.module_from_spec(importlib.util.spec_from_loader(qualified,loader=None))
            module.__file__=str(Path(path).resolve());sys.modules[qualified]=module
            exec(compile(source,path,'exec'),module.__dict__)
    import cv2
    import numpy as np
    import pygame
    from content.games.light_targets_game import LightTargetsGame
    pygame.init();screen=pygame.display.set_mode((800,600));reports=[]
    driver=pygame.display.get_driver()
    if args.window:assert driver not in ('dummy','offscreen'),'real desktop video driver required'
    pygame.display.set_caption('PANG reaction performance')
    try:
        for index,(template,kind,part) in enumerate((('kitchen','home_window','glass'),('living','home_aquarium','glass'),('study','home_ceiling_linear','shade'))):
            game=LightTargetsGame(None,screen.get_rect());game.on_enter();game.sound_enabled=False
            try:
                game.rng.seed(700+index)
                room=json.loads(json.dumps(next(r for r in game.art.rooms if r['template']==template)))
                if kind=='home_aquarium':
                    for entry in room['items']:
                        if 'home_aquarium' in entry.get('alternatives',[]):entry['alternatives']=[kind]
                game.art.select_room(room);game._choose_room_layout=lambda:game._choose_layout()
                game._next_target();game.phase='live';game.render(screen);pygame.display.flip()
                obj=next(o for o in game.manager.objects if o.metadata.get('prop_kind')==kind and o.part_id==part and o.hit_shape is not None)
                code=game.art._meshes.object_codes[obj.object_id]
                distance=cv2.distanceTransform((game.art._meshes.id_buffer==code).astype('uint8'),cv2.DIST_L2,5)
                y,x=np.unravel_index(distance.argmax(),distance.shape)
                assert distance[y,x]>0
                clock=[1000.]
                with patch('time.monotonic',side_effect=lambda:clock[0]):
                    game._on_hit(S(game_x=x+.5,game_y=y+.5,is_simulated=True,shot_id=200+index))
                    assert game.last_outcome=='HIT'
                    game.reaction_at=clock[0];game._reaction_start_mono=clock[0]
                    durations=[]
                    for frame in range(args.frames):
                        pygame.event.pump();clock[0]+=1/30
                        start=time.perf_counter();game.render(screen);pygame.display.flip()
                        durations.append((time.perf_counter()-start)*1000)
                physics=game.art.effects.physics
                report=dict(room=template,kind=kind,frames=args.frames,frame_ms=durations,
                            mean_ms=float(np.mean(durations)),p50_ms=float(np.median(durations)),p95_ms=float(np.percentile(durations,95)),
                            bodies=len(physics.bodies),driver=driver,renderer=game.art._meshes.ctx.info.get('GL_RENDERER'))
                reports.append(report);pygame.image.save(screen,out/(template+'_reaction.png'))
                print(json.dumps({k:v for k,v in report.items() if k!='frame_ms'}),flush=True)
            finally:game.on_exit()
        (out/'report.json').write_text(json.dumps(dict(baseline=args.baseline_ref,window=args.window,cases=reports),indent=2))
    finally:pygame.quit()


if __name__=='__main__':main()
