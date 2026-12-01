"""Convert the other six native room scenes to architectural camera plates.

One room per timer tick; progress remains separate from source assets.
"""
import bpy,json,runpy,traceback
from pathlib import Path
from mathutils import Vector
base=Path(__file__).resolve().parent
placement=json.loads((base.parents[1]/'assets/props/home_rooms/photo_placements.json').read_text())
queue=list(placement);progress=Path('/tmp/photo_room_conversion.json');state=dict(status='scheduled',remaining=queue,completed=[])
progress.write_text(json.dumps(state))
def tick():
    kind=state['remaining'][0];state.update(status='rendering',current=kind);progress.write_text(json.dumps(state))
    try:
        scene=bpy.data.scenes['Home room '+kind];bpy.context.window.scene=scene
        scene.render.engine='CYCLES';scene.cycles.samples=32;scene.cycles.use_denoising=True
        scene.render.resolution_x=1000;scene.render.resolution_y=750;scene.view_settings.exposure=0
        bg=next(n for n in scene.world.node_tree.nodes if n.type=='BACKGROUND');bg.inputs[0].default_value=(.75,.82,1.,1);bg.inputs[1].default_value=.28
        # Put the camera inside the room rather than outside a cutaway box.
        eye=(-2.50,-1.70,1.55) if kind in ('bedroom','hall') else (2.50,-1.70,1.55)
        target=(.35,.90,1.45) if kind=='bedroom' else (0.,.70,1.45) if kind=='hall' else (.65,.70,1.45)
        scene.camera.location=eye;scene.camera.data.lens=22.;scene.camera.data.sensor_width=36.;scene.camera.data.sensor_fit='HORIZONTAL'
        scene.camera.rotation_euler=(Vector(target)-scene.camera.location).to_track_quat('-Z','Y').to_euler()
        lights=[o for o in scene.objects if o.type=='LIGHT']
        for o in lights:o.data.energy=0
        for o,pos,power,size in zip(lights,[(-1.9,1.78,1.9),eye],[300.,35.],[1.3,3.]):
            o.location=pos;o.data.energy=power;o.data.size=size
            o.rotation_euler=(Vector((0,.1,.7))-o.location).to_track_quat('-Z','Y').to_euler()
        for o in scene.objects:
            if o.type!='MESH':continue
            if abs(o.location.x+1.9)<.02 and abs(o.location.y-2.1)<.02:
                for m in o.data.materials:
                    b=next((n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
                    if b:b.inputs['Base Color'].default_value=(.8,.88,1.,1);b.inputs['Emission Color'].default_value=(.8,.88,1.,1);b.inputs['Emission Strength'].default_value=2.
            if kind=='study' and not scene.get('photo_converted') and .8<o.location.y<1.76 and -1.81<o.location.x<1.81 and max(o.dimensions)<4.0 and o.data.materials and o.data.materials[0].name.startswith(('Room fixed oak','Room fixed ivory')):
                o.location.x=1.8+o.location.x*.45;o.scale.x*=.45
        if kind=='study':
            for surface in placement[kind]['surfaces']:
                if surface['id'] in ('rear','display_shelf'):surface['bounds'][:2]=[1.8+x*.45 for x in surface['bounds'][:2]]
        for entry in placement[kind]['items']:
            if entry['anchor']['support']=='ceiling':entry['anchor']['world'][1]=1.4
        # A leg meets the underside of a top, not its visible upper face.
        for obj in scene.objects:
            if obj.type!='MESH':continue
            dx,dy,dz=obj.dimensions
            if (abs(dx-.065)<.001 or abs(dx-.02925)<.001) and (abs(dy-.065)<.001 or abs(dy-.54)<.001) and .3<dz<1.2:
                top=obj.location.z+dz/2
                if any(abs(top-s['height'])<.003 for s in placement[kind]['surfaces']):
                    obj.scale.z*=(dz-.07)/dz;obj.location.z-=.035
            if kind in ('study','bedroom','hall'):
                if abs(dx-.007)<.0002 and abs(dy-3.7)<.01 and dz<.005:obj.scale.x*=.0012/.007
                elif abs(dy-.006)<.0002 and dz<.005:obj.scale.y*=.001/.006
        if kind=='study' and not scene.get('chair_base_complete'):
            material=next(o.data.materials[0] for o in scene.objects if o.type=='MESH' and o.data.materials and 'dark metal' in o.data.materials[0].name)
            bpy.ops.mesh.primitive_cylinder_add(vertices=32,radius=.025,depth=.40,location=(.25,.02,.23));bpy.context.object.data.materials.append(material)
            import math
            for i in range(5):
                t=i*math.tau/5
                bpy.ops.mesh.primitive_cube_add(size=1,location=(.25+.12*math.cos(t),.02+.12*math.sin(t),.055))
                obj=bpy.context.object;obj.scale=(.26,.035,.035);obj.rotation_euler.z=t;obj.data.materials.append(material)
                bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,location=(.25+.24*math.cos(t),.02+.24*math.sin(t),.035))
                obj=bpy.context.object;obj.scale=(.035,.027,.035);obj.data.materials.append(material)
            scene['chair_base_complete']=True
        scene['photo_converted']=True
        scene['photo_items']=json.dumps(placement[kind]['items']);scene['photo_surfaces']=json.dumps(placement[kind]['surfaces'])
        runpy.run_path(str(base/'export_photo_room.py'),init_globals={'ROOM_KIND':kind})
        state['completed'].append(kind);state['remaining'].pop(0);state['status']='complete' if not state['remaining'] else 'scheduled'
        progress.write_text(json.dumps(state));return 1. if state['remaining'] else None
    except Exception:
        state.update(status='failed',error=traceback.format_exc());progress.write_text(json.dumps(state));return None
bpy.app.timers.register(tick,first_interval=1.)
print('Scheduled photographic room exports:',queue)
