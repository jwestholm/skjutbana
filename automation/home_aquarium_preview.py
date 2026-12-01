"""Aquarium software reaction check: swimming, one spill, floor and freeze."""
import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy');os.environ.setdefault('SDL_AUDIODRIVER','dummy')
import argparse
import json
from pathlib import Path
from types import SimpleNamespace as S
import numpy as np
import pygame
from src.engine.game_objects import ObjectManager,ObjectGeometry,WorldPlacement,shape_contains
from src.engine.game_objects.props import (prop_definition,spawn_prop,PropEffects,
    refresh_prop_visible_shapes,draw_prop_parts,draw_prop_debris)

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True)
    args=parser.parse_args();out=Path(args.output);out.mkdir(parents=True,exist_ok=False)
    pygame.init();surface=pygame.display.set_mode((800,600));view='iso_left'
    spec=prop_definition('home_aquarium',view);p=spec['projection'];crop=spec['crop'];size=spec['render_size']
    source_ppm=size[0]/p['span_m'];ppm=420.
    delta=-np.array(p['center']);px=size[0]/2+delta@p['right']*source_ppm;py=size[1]/2-delta@p['up']*source_ppm
    g=ObjectGeometry(400-(px-crop[0])/source_ppm*ppm,290-(py-crop[1])/source_ppm*ppm,crop[2]/source_ppm*ppm,crop[3]/source_ppm*ppm)
    manager=ObjectManager();effects=PropEffects(manager)
    parts=spawn_prop(manager,'home_aquarium','aquarium',g,world=WorldPlacement(world_y_m=.65),view=view)
    def projected(point):
        delta=np.asarray(point)-np.array((0.,.65,0.))-np.asarray(p['center'])
        pixel=np.array((size[0]/2+delta@p['right']*source_ppm,size[1]/2-delta@p['up']*source_ppm))
        return (round(g.x+(pixel[0]-crop[0])/crop[2]*g.width),round(g.y+(pixel[1]-crop[1])/crop[3]*g.height))
    def render(name):
        surface.fill((226,231,225))
        pygame.draw.polygon(surface,(184,163,130),[projected(q) for q in [(-1.3,0,-1.3),(1.3,0,-1.3),(1.3,0,1.3),(-1.3,0,1.3)]])
        for value in np.arange(-1.2,1.21,.2):
            pygame.draw.line(surface,(173,153,122),projected((value,0,-1.3)),projected((value,0,1.3)),1)
            pygame.draw.line(surface,(173,153,122),projected((-1.3,0,value)),projected((1.3,0,value)),1)
        for x in (-.40,.40):
            for z in (-.22,.22):pygame.draw.line(surface,(117,91,64),projected((x,0,z)),projected((x,.65,z)),10)
        pygame.draw.polygon(surface,(117,91,64),[projected(q) for q in [(-.45,.65,-.27),(.45,.65,-.27),(.45,.65,.27),(-.45,.65,.27)]])
        draw_prop_parts(surface,parts);draw_prop_debris(surface,effects.physics)
        pygame.image.save(surface,out/(name+'.png'));return pygame.image.tostring(surface,'RGB')
    try:
        for obj in parts:obj.metadata['prop_animation_frame']=0
        refresh_prop_visible_shapes(parts);glass=next(o for o in parts if o.part_id=='glass');before=glass.shape_snapshot()
        first=render('swim_00')
        for obj in parts:obj.metadata['prop_animation_frame']=45
        refresh_prop_visible_shapes(parts);second=render('swim_45')
        assert first!=second,'fish did not swim'
        assert before==glass.shape_snapshot(),'swimming changed the pane target'
        point=next((x+.5,y+.5) for y in range(int(g.y),int(g.bottom)) for x in range(int(g.x),int(g.right)) if shape_contains(glass.shape_snapshot(),x+.5,y+.5))
        manager._snapshot_provider=lambda sid:S(shot_id=sid,game_regions=(glass.get_hit_region(),))
        manager.resolve_hit(S(game_x=point[0],game_y=point[1],shot_id=91));effects.flush()
        count=len(effects.physics.bodies);effects.flush();assert len(effects.physics.bodies)==count,'duplicate spill'
        fish=[b for b in effects.physics.bodies.values() if b.metadata.get('motion')=='fish_flop']
        water=[b for b in effects.physics.bodies.values() if b.metadata.get('motion')=='water_drop']
        assert len(fish)==3 and len(water)==12,(len(fish),len(water))
        refresh_prop_visible_shapes(parts);poses=[]
        for frame in range(600):
            effects.physics.update(1/60)
            if frame in (0,20,60,180,599):
                render('broken_'+str(frame).zfill(3));poses.append([b.matrix().tolist() for b in fish])
        assert poses[2]!=poses[3],'floor fish were static'
        assert all(b.corners()[:,1].min()>=-1e-5 for b in effects.physics.bodies.values())
        assert all(b.metadata.get('deformation_scale') for b in water),'water did not flatten on floor'
        assert all(b.sleeping for b in effects.physics.bodies.values()),('reaction did not settle',[(b.body_id,b.metadata.get('motion'),b.velocity.tolist(),b.angular_velocity.tolist()) for b in effects.physics.bodies.values() if not b.sleeping])
        frozen={key:b.matrix().copy() for key,b in effects.physics.bodies.items()}
        render('frozen');render('frozen_again')
        assert all(np.array_equal(b.matrix(),frozen[key]) for key,b in effects.physics.bodies.items())
        report=dict(validation='software asset/physics presentation only, NOT physical accuracy',bodies=count,fish=len(fish),water=len(water),all_settled=True,duplicate_spill=False,frozen_render_preserved=True)
        (out/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))
    finally:effects.close();pygame.quit()

if __name__=='__main__':main()
