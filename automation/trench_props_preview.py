"""Actual trench runtime render smoke; no camera/audio or physical shots."""
import argparse
from pathlib import Path
import sys
import os
import time
import json

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--frames',type=int,default=6)
    args=p.parse_args();out=Path(args.output);out.mkdir(parents=True,exist_ok=False)
    os.environ.setdefault('SDL_AUDIODRIVER','dummy')
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'assets/games/infinite_trench/3d'))
    import trench_3d_test as t
    from enemy_system import ray_from_screen
    import numpy as np
    import pygame
    from PIL import Image
    game=t.Trench()
    try:
        timings=[];hits=[]
        for route in (10.,29.,34.,48.):
            game.distance=route;game.paused=True;game.auto=False;game.view_heading=None
            for _ in range(args.frames):
                pygame.event.pump();begin=time.perf_counter();game.update(1/60);game.draw();pygame.display.flip()
                timings.append((time.perf_counter()-begin)*1000)
            w,h=pygame.display.get_window_size()
            Image.frombytes('RGB',(w,h),game.ctx.screen.read(components=3)).transpose(Image.FLIP_TOP_BOTTOM).save(out/f'route_{route:03.0f}.png')
            wanted={10.:('field_lantern','globe'),34.:('washing_machine','door_glass')}.get(route)
            if wanted:
                frame=game.last_enemy_frame;point=None
                for part in frame.prop_parts:
                    if not part.snapshot:continue
                    if (part.snapshot['metadata']['prop_kind'],part.snapshot['part_id'])!=wanted:continue
                    for a,b,c in zip(part.mesh.p0,part.mesh.edge1,part.mesh.edge2):
                        center=a+(b+c)/3;clip=np.asarray(frame.view_projection)@np.r_[center,1.]
                        if clip[3]<=0:continue
                        nx,ny=clip[:2]/clip[3]
                        if abs(nx)>=1 or abs(ny)>=1:continue
                        x,y=(nx+1)*w/2-.5,(1-ny)*h/2-.5
                        origin,direction=ray_from_screen(x,y,w,h,frame.view_projection)
                        h0=part.mesh.first_hit(origin,direction,90.)
                        if h0 is None:continue
                        if any(mesh.first_hit(origin,direction,h0.distance-.0005,target_epsilon=.0001) for mesh in frame.world_shot_meshes):continue
                        point=(x,y,part.object_id);break
                    if point:break
                assert point is not None,('no visible prop triangle',wanted)
                obj=game.field_props.manager.get(point[2]);before_lights=len(game.field_props.lights(0,100))
                game.submit_game_hit(*point[:2],source='mouse_simulated',frame=frame)
                assert not obj.hittable,('mesh hit failed',wanted,point,
                    game.field_props.manager.last_resolution,
                    [(p.object_id,h.distance,h.triangle_index) for p in frame.prop_parts
                     if (h:=p.mesh.first_hit(origin,direction,90.)) is not None])
                if wanted[0]=='field_lantern':assert len(game.field_props.lights(0,100))==before_lights-1
                for _ in range(75):game.field_props.update(1/60)
                game.draw();pygame.display.flip()
                Image.frombytes('RGB',(w,h),game.ctx.screen.read(components=3)).transpose(Image.FLIP_TOP_BOTTOM).save(out/f'broken_{wanted[0]}.png')
                hits.append(dict(kind=wanted[0],part=wanted[1],state=obj.state,instance=obj.entity_id))
        rooms=[]
        for index in (0,4,7,9):
            marker=t.junction_marker(index);side=t.junction_sides(index)[0]
            chunk=int(marker//t.CHUNK_LEN)
            if chunk not in game.chunks:game.chunks[chunk]=game.chunk(chunk,t.make_chunk(chunk*t.CHUNK_LEN))
            game.distance=marker;floor=t.floor_y(marker,0.)
            eye=t.branch_point(index,side,2.65,0.,floor+1.3)
            aim=t.branch_point(index,side,7.4,0.,floor+.35)
            game.camera=lambda eye=eye,aim=aim:(eye,aim)
            for _ in range(args.frames):
                pygame.event.pump();begin=time.perf_counter();game.draw();pygame.display.flip()
                timings.append((time.perf_counter()-begin)*1000)
            style=t.dugout_style(index)
            Image.frombytes('RGB',(w,h),game.ctx.screen.read(components=3)).transpose(Image.FLIP_TOP_BOTTOM).save(out/f'dugout_{style}_{index:03d}.png')
            room=[(identity,data[0]) for identity,data in game.field_props.instances.items() if identity.startswith(f'room:{index}:')]
            assert room,('room kit missing',index)
            rooms.append(dict(index=index,style=style,props=room))
        report=dict(mode='actual GPU runtime draw, simulated camera pose; NOT physical shot validation',
                    frames=len(timings),draw_ms=timings,props=len(game.field_props.instances),
                    parts=len(game.last_enemy_frame.prop_parts),lights=len(game.field_props.lights(0,100)),
                    renderer=game.ctx.info.get('GL_RENDERER'),simulated_mesh_hits=hits,rooms=rooms)
        (out/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))
    finally:
        game.worker_stop.set();game.worker.join(timeout=1.)
        game.field_props.release();pygame.quit()

if __name__=='__main__':main()
