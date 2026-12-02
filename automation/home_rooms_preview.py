"""Render real PANG room layouts and simulated mouse hits; no hardware input."""
import argparse
import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
import json
import time
from pathlib import Path
from types import SimpleNamespace as S
import pygame

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True)
    args=parser.parse_args();out=Path(args.output);out.mkdir(parents=True,exist_ok=False)
    os.environ['SKJUTBANA_PANG_ROOM_HISTORY']=str(out/'history.json')
    pygame.init();screen=pygame.display.set_mode((1000,750))
    from content.games.light_targets_game import LightTargetsGame
    from content.games.home_room_art import HomeRoomArt
    from src.engine.game_objects import shape_contains
    from src.engine.game_objects.props import active_prop_lights
    game=LightTargetsGame(None,screen.get_rect());game.art=HomeRoomArt(screen.get_size())
    game.font=pygame.font.Font(None,23);game.big=pygame.font.Font(None,38)
    game.sound_enabled=False;reports=[]
    try:
        for index,room in enumerate(game.art.rooms):
            game.used[game.player]=0;game.scores[game.player]=0
            game.rng.seed(700+index);game.art.select_room(room)
            game._choose_room_layout=lambda:game._choose_layout()
            game._next_target();assert len(game.items)>=10+len(room.get('furniture',[])),room['id']
            game.phase='live';game.render(screen);pygame.image.save(screen,out/(room['template']+'.png'))
            def unique_point(obj):
                if room.get('camera'):
                    import cv2,numpy as np
                    code=game.art._meshes.object_codes.get(obj.object_id)
                    if code is None:return None
                    mask=(game.art._meshes.id_buffer==code).astype('uint8')
                    distance=cv2.distanceTransform(mask,cv2.DIST_L2,5)
                    y,x=np.unravel_index(distance.argmax(),distance.shape)
                    if distance[y,x]>0 and len(game.manager._current_hits(x+.5,y+.5))==1:return (x+.5,y+.5)
                g=obj.geometry;shape=obj.shape_snapshot()
                return next(((x+.5,y+.5) for y in range(int(g.y),int(g.bottom)) for x in range(int(g.x),int(g.right)) if shape_contains(shape,x+.5,y+.5) and len(game.manager._current_hits(x+.5,y+.5))==1),None)
            glass=None;point=None
            for obj in game.manager.objects:
                if obj.metadata.get('prop_kind')!='home_window' or not obj.part_id.startswith('glass') or not obj.hittable:continue
                point=unique_point(obj)
                if point is not None:glass=obj;break
            assert glass is not None,(room['id'],'no displayed window surface')
            game._on_hit(S(game_x=point[0],game_y=point[1],is_simulated=True,shot_id=100+index))
            assert game.last_outcome=='HIT',(room['id'],game.last_outcome)
            assert not glass.active
            # Use explicit solver time rather than waiting on a wall clock.
            game.art.effects.flush()
            for frame in range(120):game.art.effects.physics.update(1/60)
            game.render(screen);pygame.image.save(screen,out/(room['template']+'_broken.png'))
            assert all(b.corners()[:,1].min()>=-1e-5 for b in game.art.effects.physics.bodies.values())
            ceiling=next(i for i in game.items if i['anchor']['support']=='ceiling')
            emitter=ceiling['entity_id'];before_lights={light['instance_id'] for light in active_prop_lights(game.manager.objects)}
            assert emitter in before_lights
            lamp_shots=0
            while emitter in {light['instance_id'] for light in active_prop_lights(game.manager.objects)}:
                point=None
                for name in ('shade','mount'):
                    obj=game.manager.get(ceiling['parts'][name])
                    if not obj.active:continue
                    point=unique_point(obj)
                    if point is not None:break
                assert point is not None,(room['id'],'ceiling has no unique simulated hit point')
                game.phase='live';game._on_hit(S(game_x=point[0],game_y=point[1],is_simulated=True,shot_id=200+index*10+lamp_shots))
                assert game.last_outcome=='HIT';lamp_shots+=1;assert lamp_shots<=3
            assert {light['instance_id'] for light in active_prop_lights(game.manager.objects)}==before_lights-{emitter}
            game.art.effects.flush()
            for _ in range(120):game.art.effects.physics.update(1/60)
            # Render the final adapter state without wall-clock reaction delays.
            game.art.render(screen,game.items);pygame.image.save(screen,out/(room['template']+'_lamp_broken.png'))
            reports.append(dict(room=room['id'],view=room['view_id'],distance_m=room['distance_m'],
                items=[dict(kind=i['kind'],distance_m=i['anchor']['distance_m'],geometry=list(i['geometry'].aabb)) for i in game.items],
                simulated_result=game.last_outcome,ceiling_lamp_shots=lamp_shots,other_lights_preserved=True,score=game.scores[game.player],bodies=len(game.art.effects.physics.bodies)))
        (out/'report.json').write_text(json.dumps(dict(validation='software runtime and simulated mouse hits, NOT physical camera accuracy',rooms=reports),indent=2))
        print('PANG preview:',len(reports),'rooms; simulated window/ceiling hits and per-instance lights passed')
    finally:game.on_exit();pygame.quit()

if __name__=='__main__':main()
