"""Real-time mouse-only PANG playthrough: animation cadence and landing audit.

Uses the actual game update/render/presentation callbacks. This excludes live
camera/audio workload and does not measure physical detector accuracy.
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


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True)
    p.add_argument('--window',action='store_true');p.add_argument('--baseline-ref')
    args=p.parse_args();out=Path(args.output);out.mkdir(parents=True,exist_ok=False)
    os.environ['SDL_FRAMEBUFFER_ACCELERATION']='0';os.environ['SDL_AUDIODRIVER']='dummy'
    os.environ['SKJUTBANA_PANG_ROOM_HISTORY']=str(out/'history.json')
    if args.window and os.environ.get('DISPLAY'):os.environ['SDL_VIDEODRIVER']='x11'
    elif not args.window:os.environ['SDL_VIDEODRIVER']='dummy'
    if args.baseline_ref:
        for name in ('home_room_meshes','home_room_art','light_targets_game'):
            path='content/games/'+name+'.py';qualified='content.games.'+name
            source=subprocess.check_output(['git','show',args.baseline_ref+':'+path],text=True)
            module=importlib.util.module_from_spec(importlib.util.spec_from_loader(qualified,loader=None))
            module.__file__=str(Path(path).resolve());sys.modules[qualified]=module
            exec(compile(source,path,'exec'),module.__dict__)
    import cv2
    import numpy as np
    import pygame
    from content.games.light_targets_game import LightTargetsGame
    pygame.init();screen=pygame.display.set_mode((800,600));pygame.display.set_caption('PANG play review')
    if args.window:assert pygame.display.get_driver() not in ('dummy','offscreen')
    reports=[]
    try:
        for index,(template,kind,part) in enumerate((('kitchen','home_window','glass'),('living','home_aquarium','glass'),('study','home_ceiling_linear','shade'))):
            game=LightTargetsGame(None,screen.get_rect());game.on_enter();game.sound_enabled=False
            try:
                game.rng.seed(700+index)
                room=json.loads(json.dumps(next(r for r in game.art.rooms if r['template']==template)))
                for entry in room.get('items',[]):
                    if kind=='home_aquarium' and kind in entry.get('alternatives',[]):entry['alternatives']=[kind]
                game.art.select_room(room);game._choose_room_layout=lambda:game._choose_layout()
                game._next_target();game.phase='live';game.render(screen);pygame.display.flip()
                pygame.image.save(screen,out/(template+'_ready.png'))
                obj=next(o for o in game.manager.objects if o.metadata.get('prop_kind')==kind and o.part_id==part and o.hit_shape is not None)
                distance=cv2.distanceTransform((game.art._meshes.id_buffer==game.art._meshes.object_codes[obj.object_id]).astype('uint8'),cv2.DIST_L2,5)
                y,x=np.unravel_index(distance.argmax(),distance.shape);assert distance[y,x]>0
                calls={'rgb_only':0,'full':0};original=game.art._meshes.render
                def render(*a,**kw):
                    calls['full' if kw.get('update_hit_shapes',True) else 'rgb_only']+=1
                    return original(*a,**kw)
                game.art._meshes.render=render
                game._on_hit(S(game_x=x+.5,game_y=y+.5,is_simulated=True,shot_id=100+index))
                assert game.last_outcome=='HIT'
                clock=pygame.time.Clock();start=time.perf_counter();changed=[];costs=[];snapshots=set();last=game.art._mesh_image;rearmed=None;landing=None
                while time.perf_counter()-start<12.:
                    dt=clock.tick(60)/1000.;pygame.event.pump();phase=game.phase
                    t0=time.perf_counter();game.update(dt);game.render(screen);pygame.display.flip();game.on_frame_presented(time.time())
                    elapsed=time.perf_counter()-start
                    if phase=='result':costs.append((time.perf_counter()-t0)*1000)
                    if last is not game.art._mesh_image:
                        changed.append(elapsed);last=game.art._mesh_image
                    for moment in (.25,.7,1.4,2.5):
                        if elapsed>=moment and moment not in snapshots:
                            snapshots.add(moment);pygame.image.save(screen,out/(template+'_'+str(moment)+'.png'))
                    if phase=='result' and game.phase!='result':
                        rearmed=elapsed;physics=game.art.effects.physics;landing=[]
                        for body in physics.bodies.values():
                            points=body.corners();ceiling=float(points[:,1].max())+.004
                            gap=min(float(v[1])-physics._height(body,float(v[0]),float(v[2]),ceiling) for v in points)
                            landing.append(dict(id=body.body_id,gap_m=gap,sleeping=body.sleeping,speed_m_s=float(np.linalg.norm(body.velocity)),motion=body.metadata.get('motion')))
                    if rearmed is not None and game.phase=='live':break
                intervals=np.diff(changed)*1000
                result=dict(room=template,renderer=game.art._meshes.ctx.info.get('GL_RENDERER'),driver=pygame.display.get_driver(),
                            reaction_s=rearmed,final_phase=game.phase,render_p50_ms=float(np.median(costs)),render_p95_ms=float(np.percentile(costs,95)),
                            animation_interval_p50_ms=float(np.median(intervals)) if len(intervals) else None,
                            animation_interval_p95_ms=float(np.percentile(intervals,95)) if len(intervals) else None,
                            mesh_calls=calls,landing=landing,physics_dropped_s=game.art.effects.physics.dropped_time)
                reports.append(result);pygame.image.save(screen,out/(template+'_final.png'))
                (out/'report.json').write_text(json.dumps(dict(baseline=args.baseline_ref,validation='local simulated real-time play; no live camera/audio or physical accuracy certification',cases=reports),indent=2))
                print(json.dumps({k:v for k,v in result.items() if k!='landing'}),flush=True)
                assert rearmed is not None,(template,'reaction did not finish in twelve seconds')
                if not args.baseline_ref:assert all(b['gap_m']<=.012 for b in landing),(template,'airborne debris frozen')
            finally:game.on_exit()
    finally:pygame.quit()


if __name__=='__main__':main()
