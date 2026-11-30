"""Blender applies engine-sampled matrices; it never runs a second physics model."""
from pathlib import Path
import bpy
import json
import numpy as np
from mathutils import Matrix,Vector,Euler,Quaternion

data=json.loads(Path(globals()['PREVIEW_DATA']).read_text());s=bpy.context.scene
if bpy.context.screen.is_animation_playing:bpy.ops.screen.animation_cancel(restore_frame=False)
s.frame_set(1)
C=np.array(((1,0,0,0),(0,0,1,0),(0,-1,0,0),(0,0,0,1)),float)
release=set(data['released']);nodes=set().union(*(set(f) for f in data['frames']))
# Rebuild the canonical rest transforms from export metadata. Reapplying a demo
# must not gradually bake its first moving frame back into the source rest pose.
rest={}
for p in Path(s['asset_root']).glob('*/*_fragments.json'):
    for fragment in json.loads(p.read_text()):
        r=np.array(Quaternion(fragment['orientation']).to_matrix())
        m=np.eye(4);m[:3,:3]=r
        m[:3,3]=np.array(fragment['position'])-r@np.array(fragment['center_local'])
        rest[fragment['node']]=Matrix(C.T@m@C)
for o in s.objects:
    kind=o.get('prop_kind')
    if not kind:continue
    part=o.get('prop_part');o.hide_set(False)
    if o.type=='MESH':
        o.animation_data_clear();variant=bool(o.get('damage_variant'))
        initial=rest.get(o.name,o.matrix_basis.copy())
        o.rotation_mode='QUATERNION';o.matrix_basis=initial
        for frame in (1,30):
            o.matrix_basis=initial
            for path in ('location','rotation_quaternion','scale'):o.keyframe_insert(data_path=path,frame=frame)
        for frame in (1,30,31,240):
            broken=frame>=31
            # A damaged can substitutes its mesh; shattered parts disappear
            # only when they have no corresponding released fragment node.
            released=kind in release or kind+':'+str(part) in release
            hide=(not broken or o.name not in nodes) if variant else (broken and o.name not in nodes and released)
            o.hide_viewport=hide;o.hide_render=hide
            o.keyframe_insert(data_path='hide_viewport',frame=frame);o.keyframe_insert(data_path='hide_render',frame=frame)
        if o.get('emitter'):
            after=1. if kind in data.get('lights_on_after',[]) else 0.
            for frame,scale in ((1,1.),(30,1.),(31,after),(240,after)):
                o.scale=(scale,)*3;o.keyframe_insert(data_path='scale',frame=frame)
    elif o.type=='LIGHT':
        after=12. if kind in data.get('lights_on_after',[]) else 0.
        for frame,power in ((1,12.),(30,12.),(31,after),(240,after)):
            o.data.energy=power;o.data.keyframe_insert(data_path='energy',frame=frame)
for frame,matrices in enumerate(data['frames'],31):
    for name,matrix in matrices.items():
        o=bpy.data.objects.get(name)
        if o is None:raise ValueError('missing mesh node '+name)
        desired=Matrix(C.T@np.array(matrix)@C)
        o.rotation_mode='QUATERNION'
        o.matrix_basis=o.parent.matrix_world.inverted()@desired if o.parent else desired
        for path in ('location','rotation_quaternion','scale'):o.keyframe_insert(data_path=path,frame=frame)
s.frame_start=1;s.frame_end=240;s.render.fps=30;s.use_preview_range=False;s.frame_set(1)
for a in bpy.context.screen.areas:
    if a.type=='VIEW_3D':
        v=a.spaces.active;v.shading.type='MATERIAL';v.shading.use_scene_lights=True;v.shading.use_scene_world=True
        v.region_3d.view_location=Vector((0,-.2,.65));v.region_3d.view_distance=4.1
        v.region_3d.view_rotation=Euler((1.3,0,.25)).to_quaternion()
print('Applied actual engine preview:',data['bodies'],'rigid bodies;',len(data['targets']),'prop types')
