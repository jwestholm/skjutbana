"""Authoring preview sampled from actual engine damage + physics services."""
from pathlib import Path
from types import SimpleNamespace as S
import json
import numpy as np
from src.engine.game_objects import ObjectManager,ObjectGeometry,WorldPlacement,shape_contains
from src.engine.game_objects.props import spawn_prop,PropEffects,fragment_transforms,active_prop_lights,prop_definition,ASSET_ROOT

def sample(output):
    out=Path(output);out.mkdir(parents=True,exist_ok=False)
    m=ObjectManager();effects=PropEffects(m);objects={};targets={}
    layout=[('field_lantern',(-.95,1.3,0.),'globe'),('green_bottle',(0.,0.,0.),'body'),
            ('supply_crate',(.95,0.,0.),'plank_1'),('drink_can',(-.57,0.,.85),'body'),
            ('food_tin',(-.19,0.,.85),'body'),('fish_tin',(.19,0.,.85),'body'),
            ('teddy_bear',(.57,0.,.85),'left_arm')]
    expansion=[('washing_machine','door_glass'),('sandbag_jute','bag'),('sandbag_olive','bag'),
               ('sandbag_pair','left_bag'),('ammo_crate_wood','front_board'),('ammo_box_steel','lid'),
               ('ammo_tin_small','lid'),('fuel_jerrycan','body'),('field_radio','handset'),('enamel_bucket','body')]
    for i,(kind,part) in enumerate(expansion):
        layout.append((kind,((i%5-2)*1.1,0.,-1.5-(i//5)*1.2),part))
    saved=ASSET_ROOT/'authoring_layout.json'
    if saved.is_file():
        overrides=dict(field_lantern='globe',green_bottle='body',supply_crate='plank_1',teddy_bear='left_arm',
            washing_machine='door_glass',sandbag_pair='left_bag',ammo_crate_wood='front_board',
            ammo_box_steel='lid',ammo_tin_small='lid',field_radio='screen',work_lamp='lens',
            toolbox='lid',cardboard_box='front',wood_bucket='staves',wire_spool='drum')
        layout=[]
        for kind,origin in json.loads(saved.read_text()).items():
            parts=prop_definition(kind)['parts'];part=overrides.get(kind,'body' if 'body' in parts else next(iter(parts)))
            layout.append((kind,origin,part))
    for kind,(x,y,z),part in layout:
        parts=spawn_prop(m,kind,kind,ObjectGeometry(0,0,200,300),world=WorldPlacement(world_x_m=x,world_y_m=y,world_z_m=z))
        objects[kind]=parts;targets[kind]=next(o for o in parts if o.part_id==part)
    for index,obj in enumerate(targets.values()):
        shape=obj.shape_snapshot();point=None
        for y in range(300):
            for x in range(200):
                if shape_contains(shape,x+.5,y+.5):point=(x+.5,y+.5);break
            if point:break
        snap=S(game_regions=(obj.get_hit_region(),));m._snapshot_provider=lambda sid,snap=snap:snap
        for _ in range(int(prop_definition(obj.metadata['prop_kind'])['parts'][obj.part_id]['integrity'])):
            m.resolve_hit(S(shot_id=index+1,game_x=point[0],game_y=point[1]))
    effects.flush();frames=[]
    for frame in range(210):
        effects.physics.update(1/30)
        frames.append({node:matrix.tolist() for b in effects.physics.bodies.values() for node,matrix in fragment_transforms(b)})
    assert all(not obj.hittable for obj in targets.values()),'missing terminal preview target'
    assert all(b.corners()[:,1].min()>=-1e-5 for b in effects.physics.bodies.values()),'piece penetrated floor'
    (out/'preview.json').write_text(json.dumps(dict(frames=frames,light_off_at=31,
        lights_on_after=[l['instance_id'] for l in active_prop_lights(m.objects)],
        released=[o.object_id for o in m.objects if o.metadata.get('prop_released')],
        targets=list(targets),bodies=len(effects.physics.bodies)),separators=(',',':')))
    print('Engine preview:',len(effects.physics.bodies),'bodies;',len(frames),'frames; active lights',len(active_prop_lights(m.objects)))

if __name__=='__main__':
    import sys
    sample(sys.argv[1])
