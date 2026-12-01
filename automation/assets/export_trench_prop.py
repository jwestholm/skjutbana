"""Blender: export one modeled prop, with optional per-part sprite renders.

runpy.run_path(..., init_globals={'PROP_KIND': 'field_lantern'})
Set RENDER_PART to a named part to keep each live tool call bounded.
"""
from pathlib import Path
import bpy
import json
import numpy as np
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

scene=bpy.context.scene;root=Path(scene['asset_root'])
scene.frame_set(1)
# Blender evaluates animated hide_render again inside render(). Temporarily mute
# only visibility channels while making isolated sprites; keep motion exports.
visibility_curves=[]
seen_curves=set()
viewport_flags={ob:ob.hide_viewport for ob in scene.objects}
for ob in scene.objects:
    action=ob.animation_data.action if ob.animation_data else None
    if not action:continue
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for curve in bag.fcurves:
                    if curve.data_path in ('hide_render','hide_viewport') and curve.as_pointer() not in seen_curves:
                        seen_curves.add(curve.as_pointer())
                        visibility_curves.append((curve,curve.mute));curve.mute=True
kind=globals()['PROP_KIND'];part=globals().get('RENDER_PART');damaged=globals().get('DAMAGED',False)
view=globals().get('VIEW_ID');view_direction=globals().get('VIEW_DIRECTION')
spec=json.loads(scene['prop_definitions'])[kind]
variants={o.get('prop_part') for o in scene.objects if o.get('prop_kind')==kind and o.get('damage_variant')}
objects=[o for o in scene.objects if o.get('prop_kind')==kind and o.type=='MESH'
         and bool(o.get('damage_variant'))==bool(damaged and o.get('prop_part') in variants)]
parent=bpy.data.objects[kind];position=parent.location.copy();parent.location=(0,0,0)
for ob in objects:ob.hide_viewport=False;ob.hide_set(False)
model_out=root/kind
out=model_out/('views/'+view) if view else model_out
out.mkdir(parents=True,exist_ok=True);model_out.mkdir(parents=True,exist_ok=True)
for o in scene.objects:
    if o.type=='MESH':o.hide_render=(o not in objects or (part is not None and o.get('prop_part')!=part))
scene.frame_set(1)
if part is None and view in (None,'iso_left'):
    bpy.ops.object.select_all(action='DESELECT');parent.select_set(True)
    for o in objects:o.hide_set(False);o.select_set(True)
    for o in scene.objects:
        if o.type=='LIGHT' and o.get('prop_kind')==kind:o.select_set(True)
    bpy.context.view_layer.objects.active=parent
    props=bpy.ops.export_scene.gltf.get_rna_type().properties
    kwargs=dict(filepath=str(model_out/(kind+('_damaged' if damaged else '')+'.glb')),use_selection=True,use_active_scene=True,export_extras=True,
                export_animations=True,export_animation_mode='SCENE',export_anim_scene_split_object=False,
                export_lights=True,export_frame_range=True)
    # Blender's export_format enum is dynamic; its default is the supported GLB.
    kwargs['export_format']=props['export_format'].default or 'GLB'  # validated 5.3 dynamic enum
    if 'export_animation_name_scene' in props:kwargs['export_animation_name_scene']='break'
    bpy.ops.export_scene.gltf(**kwargs)

camera=scene.camera
camera.location=(1.3,-2,1.15)
if view_direction is not None:camera.location=Vector((0,0,spec['height_m']*.46))+Vector(view_direction)
camera.rotation_euler=(Vector((0,0,spec['height_m']*.46))-camera.location).to_track_quat('-Z','Y').to_euler()
camera.data.ortho_scale=spec['span_m']
# All parts use the same camera/canvas. No geometry or silhouette comes from a
# hand-drawn hitbox, and broken frames can be composited independently.
scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA'
frames=[1]  # runtime debris comes from the engine solver, not a fixed-height strip
for frame in frames:
    scene.frame_set(frame)
    # Existing demo visibility keyframes may be evaluated by frame_set. Isolate
    # again afterwards so neighbouring props never contaminate a sprite/mask.
    for o in scene.objects:
        if o.type=='MESH':o.hide_render=(o not in objects or (part is not None and o.get('prop_part')!=part))
    name=('damaged_preview.png' if damaged else 'preview.png') if part is None else f'{part}'+('_damaged' if damaged else '')+f'_{frame:02d}.png'
    scene.render.filepath=str(out/name)
    bpy.ops.render.render(write_still=True)
if part is not None:
    scene.frame_set(1);bpy.context.view_layer.update();fragments=[]
    C=np.array(((1,0,0),(0,0,1),(0,-1,0)),float)
    for o in objects:
        if o.get('prop_part')!=part or o.get('emitter'):continue
        co=np.array([v.co[:] for v in o.data.vertices])*np.array(o.scale)
        center=(co.min(0)+co.max(0))*.5;half=np.maximum((co.max(0)-co.min(0))*.5,.001)
        rotation=np.array(o.matrix_world.to_3x3());q=(__import__('mathutils').Matrix(C@rotation@C.T)).to_quaternion()
        center_world=o.matrix_world@Vector(center)
        pc=world_to_camera_view(scene,camera,center_world)
        o.data.calc_loop_triangles();triangles=[]
        for t in o.data.loop_triangles:
            points=[world_to_camera_view(scene,camera,o.matrix_world@o.data.vertices[i].co) for i in t.vertices]
            triangles.append([[float(p.x),float(1-p.y)] for p in points])
        fragments.append(dict(node=o.name,part=part,position=(C@np.array(center_world)).tolist(),
            center_local=(C@center).tolist(),half_extents=(abs(C)@half).tolist(),
            orientation=[q.w,q.x,q.y,q.z],pixel_center=[float(pc.x),float(1-pc.y)],triangles=triangles))
    (out/(part+('_damaged' if damaged else '')+'_fragments.json')).write_text(json.dumps(fragments,separators=(',',':')))
else:
    spec['projection']=dict(right=(np.array((camera.matrix_world.col[0].x,camera.matrix_world.col[0].z,-camera.matrix_world.col[0].y))).tolist(),
        up=(np.array((camera.matrix_world.col[1].x,camera.matrix_world.col[1].z,-camera.matrix_world.col[1].y))).tolist(),
        center=[0,spec['height_m']*.46,0],span_m=spec['span_m'])
    if view:spec['view_id']=view
    if not damaged:(out/'definition.json').write_text(json.dumps(spec,indent=2))
parent.location=position
for o in scene.objects:
    if o.type=='MESH':
        o.hide_render=bool(o.get('damage_variant'))
        if o.get('damage_variant'):o.hide_set(True)
scene.frame_set(1)
for curve,muted in visibility_curves:curve.mute=muted
for ob,hidden in viewport_flags.items():ob.hide_viewport=hidden
print('EXPORTED',kind,part or '3D + preview',len(frames),'frames')
