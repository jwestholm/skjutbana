"""Local mouse-only can-game preview and reproducible software smoke run.

No application, camera, microphone, TCP or physical-shot capture is started.
"""
import argparse
import json
import os
from pathlib import Path
from types import SimpleNamespace
import time

def target_point(game,key):
    import numpy as np
    import pygame
    from src.engine.game_objects import shape_contains
    from src.engine.game_objects.props import ASSET_ROOT
    obj=game.manager.get(key)
    if obj is None or not obj.hittable:return None
    shape=obj.shape_snapshot();g=obj.geometry
    # Bounded sprite-derived candidates. A dense scan of thousands of exact
    # contour tests could block SDL event handling in this debug demo.
    sprite=pygame.image.load(str(ASSET_ROOT/obj.metadata['prop_sprite']))
    alpha=pygame.surfarray.array_alpha(sprite);xx,yy=np.where(alpha>220)
    if not len(xx):return None
    order=np.argsort((xx/sprite.get_width()-.5)**2+(yy/sprite.get_height()-.5)**2)
    candidates=order[np.linspace(0,len(order)-1,min(128,len(order))).astype(int)]
    shapes=[(o,o.shape_snapshot()) for o in game.manager.objects if o.hittable]
    for i in candidates:
        x=g.x+(xx[i]+.5)/sprite.get_width()*g.width;y=g.y+(yy[i]+.5)/sprite.get_height()*g.height
        if not shape_contains(shape,float(x),float(y)):continue
        others=[o for o,s in shapes if shape_contains(s,float(x),float(y))]
        if sorted(others,key=lambda o:o.depth,reverse=True)[0]==obj:return float(x),float(y)

def main():
    p=argparse.ArgumentParser();p.add_argument('--smoke',action='store_true');p.add_argument('--output')
    p.add_argument('--projector',action='store_true');p.add_argument('--demo',action='store_true')
    p.add_argument('--gravity',type=float);p.add_argument('--time-scale',type=float);p.add_argument('--replace-pid',type=int)
    args=p.parse_args()
    os.environ.setdefault('SDL_AUDIODRIVER','dummy')
    os.environ.setdefault('SKJUTBANA_CAN_TABLE_HISTORY','/tmp/shared_props_can_table.json')
    if args.smoke:os.environ['SDL_VIDEODRIVER']='dummy'
    if args.demo:os.environ['SKJUTBANA_CAN_FIXED_TABLE']='1'
    if args.replace_pid:
        import signal
        cmd=Path(f'/proc/{args.replace_pid}/cmdline').read_bytes().split(b'\0')
        if b'automation.props_can_preview' not in cmd:raise ValueError('replace pid must be this preview module')
        os.kill(args.replace_pid,signal.SIGINT)
    if args.projector:
        from automation.bench.calibration_check import _window_position
        x,y=_window_position();os.environ['SDL_VIDEO_WINDOW_POS']=f'{x},{y}'
    import pygame
    import numpy as np
    from content.games import can_shootout_game as can
    if args.gravity is not None:can.CAN_PROP_GRAVITY=args.gravity
    if args.time_scale is not None:can.CAN_PROP_TIME_SCALE=args.time_scale
    ShootStuffGame=can.ShootStuffGame
    from src.engine.game_objects import shape_contains
    pygame.init();screen=pygame.display.set_mode((800,600) if args.projector else (1000,750),pygame.NOFRAME if args.projector else 0)
    pygame.display.set_caption('Skjutprylar — lokalt props- och fysiktest med mus')
    game=ShootStuffGame('',screen.get_rect());game.on_enter()
    try:
        if args.smoke:
            if not args.output:raise ValueError('--smoke requires a NEW --output directory')
            out=Path(args.output);out.mkdir(parents=True,exist_ok=False)
            game.phase='live';game.render(screen);pygame.image.save(screen,str(out/'initial.png'))
            shots=[];timings=[]
            for index,key in enumerate(('soda_can','toilet_roll:body','rubber_duck:left_arm','beans_xxl','sardines')):
                obj=game.manager.get(key);assert obj is not None,key
                shape=obj.shape_snapshot();g=obj.geometry;point=None
                for y in np.linspace(g.y,g.bottom,100):
                    for x in np.linspace(g.x,g.right,80):
                        if not shape_contains(shape,float(x),float(y)):continue
                        candidates=[o for o in game.manager.objects if o.hittable and shape_contains(o.shape_snapshot(),float(x),float(y))]
                        if sorted(candidates,key=lambda o:o.depth,reverse=True)[0]==obj:point=(x,y);break
                    if point:break
                assert point is not None,key
                before={o.object_id:o.active for o in game.manager.objects if o.entity_id!=obj.entity_id}
                game.phase='live';game._on_hit(SimpleNamespace(is_simulated=True,shot_id=None,game_x=point[0],game_y=point[1]))
                assert game.hits[1]==index+1,(key,game.hits)
                assert all(game.manager.get(k).active==v for k,v in before.items()),'another instance changed'
                for frame in range(90):
                    t=time.perf_counter();game._update_animations(1/60,time.monotonic());game.render(screen)
                    timings.append((time.perf_counter()-t)*1000)
                pygame.image.save(screen,str(out/f'after_{index+1}_{key.replace(":","_")}.png'))
                shots.append(dict(target=key,score=game.score[1],debris_bodies=len(game._prop_effects.physics.bodies)))
            report=dict(mode='software mouse/debug gameplay, NOT physical validation',shots=shots,
                physics_render_ms_median=float(np.median(timings)),physics_render_ms_p95=float(np.percentile(timings,95)),
                entities=len({o.entity_id for o in game.manager.objects}),parts=len(game.manager.objects))
            (out/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
        else:
            clock=pygame.time.Clock();running=True;demo_start=time.monotonic();demo_sent=set()
            if args.output:Path(args.output).mkdir(parents=True,exist_ok=False)
            control=Path('/tmp/props_preview_control.json')
            while running:
                dt=clock.tick(60)/1000
                for event in pygame.event.get():
                    if event.type==pygame.QUIT or event.type==pygame.KEYDOWN and event.key==pygame.K_ESCAPE:running=False
                    elif event.type==pygame.MOUSEBUTTONDOWN and event.button==1:
                        game._on_hit(SimpleNamespace(is_simulated=True,shot_id=None,game_x=event.pos[0],game_y=event.pos[1]))
                    else:game.handle_event(event)
                if control.exists():
                    try:
                        command=json.loads(control.read_text());control.unlink()
                        if command.get('action')=='profile':
                            can.CAN_PROP_GRAVITY=float(command['gravity']);can.CAN_PROP_TIME_SCALE=float(command['time_scale'])
                            game._start_match();demo_start=time.monotonic();demo_sent.clear()
                        elif command.get('action')=='restart':game._start_match();demo_start=time.monotonic();demo_sent.clear()
                    except (ValueError,KeyError):pass
                if args.demo:
                    elapsed=time.monotonic()-demo_start
                    for when,key in ((2.,'soda_can'),(5.,'toilet_roll:body'),(8.,'rubber_duck:left_arm')):
                        if elapsed>=when and key not in demo_sent and game.phase=='live':
                            point=target_point(game,key)
                            if point:
                                game._on_hit(SimpleNamespace(is_simulated=True,shot_id=None,game_x=point[0],game_y=point[1]))
                                if args.output:
                                    with (Path(args.output)/'events.jsonl').open('a') as f:f.write(json.dumps(dict(monotonic=time.monotonic(),target=key,gravity=can.CAN_PROP_GRAVITY,time_scale=can.CAN_PROP_TIME_SCALE))+'\n')
                            demo_sent.add(key)
                    if elapsed>13.:game._start_match();demo_start=time.monotonic();demo_sent.clear()
                game.update(dt);game.render(screen);pygame.display.flip()
    finally:game.on_exit();pygame.quit()

if __name__=='__main__':main()
