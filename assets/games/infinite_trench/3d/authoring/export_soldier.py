"""Blender: snapshot rest skin data, build an anatomical editing rig and preview.

Reads game pose samples from /tmp/trench_soldier_redesign/preview.npz.
The game GLB is assembled by pack_soldier.py from the same rest mesh.
"""
import bpy
import json
import math
import numpy as np
from mathutils import Matrix, Vector, Quaternion
from pathlib import Path

work=Path('/tmp/trench_soldier_redesign')
root=Path('/home/jw/skjutbana/skjutbana/assets/games/infinite_trench/3d')
m=bpy.data.objects['Russian_infantry'];rig=m.parent
for b in rig.pose.bones:b.matrix_basis=Matrix.Identity(4)
bpy.context.view_layer.update()
m.data.calc_loop_triangles()
C=np.array([[1,0,0,0],[0,0,-1,0],[0,1,0,0],[0,0,0,1]],float)

# Correct the dangling chin straps with a continuous under-jaw web.
# Geometry is added before invoking this exporter; exporter stays read-only
# with respect to the mesh so repeated saves cannot duplicate equipment.
skin=np.zeros((len(m.data.vertices),8),dtype='f4')
palette_names=['pelvis','spine','head','left_upper_arm','left_forearm','left_hand',
               'right_upper_arm','right_forearm','right_hand','left_thigh','left_shin',
               'left_foot','right_thigh','right_shin','right_foot','weapon']
for v in m.data.vertices:
    groups=sorted(v.groups,key=lambda x:x.weight,reverse=True)[:4]
    for k,g in enumerate(groups):
        name=m.vertex_groups[g.group].name
        skin[v.index,k]=int(name) if name.isdigit() else palette_names.index(name)
        skin[v.index,k+4]=g.weight
    skin[v.index,4:]/=max(float(skin[v.index,4:].sum()),1.e-8)

rows={}
uv=m.data.uv_layers.active
for t in m.data.loop_triangles:
    # Weapon last is an existing death/contact contract in the renderer.
    weapon=all(skin[v,0]==15 and skin[v,4]>.999 for v in t.vertices)
    key=(bool(weapon),13 if weapon else t.material_index)
    bucket=rows.setdefault(key,[])
    for li,vi in zip(t.loops,t.vertices):
        v=m.data.vertices[vi].co;n=m.data.corner_normals[li].vector
        u=uv.data[li].uv if uv else (0.,0.)
        bucket.append((v.x,v.z,-v.y,n.x,n.z,-n.y,u[0],1.-u[1],*skin[vi]))

parts={};meta=[]
for k,(key,values) in enumerate(sorted(rows.items())):
    a=np.asarray(values,dtype='<f4')
    unique,indices=np.unique(a,axis=0,return_inverse=True)
    parts[f'v{k}']=unique;parts[f'i{k}']=indices.astype('<u4')
    mat=m.material_slots[key[1]].material
    p=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    color=list(p.inputs['Base Color'].default_value);image=None
    if p.inputs['Base Color'].is_linked:
        node=p.inputs['Base Color'].links[0].from_node
        if node.type=='TEX_IMAGE':
            image=f'albedo_{k}.png'
            node.image.filepath_raw=str(work/image);node.image.file_format='PNG';node.image.save()
            color=[1.,1.,1.,1.]
    meta.append(dict(name=mat.name,color=color,image=image,weapon=key[0]))
np.savez_compressed(work/'skin.npz',**parts)
(work/'materials.json').write_text(json.dumps(meta))
print('Snapshot',sum(len(v) for k,v in parts.items() if k.startswith('v')),'vertices',len(meta),'batches')

# Authoring rig: bones at anatomical pivots, real hierarchy and readable names.
j=json.loads((work/'joints.json').read_text())
segments=[(j['pelvis'],j['torso']),(j['torso'],j['neck']),
          (j['head'],[j['head'][0],j['head'][1]+.13,j['head'][2]])]
parents=[None,0,1]
names=['pelvis','spine','head']
for i,side in enumerate(('left','right')):
    segments.extend([(j['shoulders'][i],j['elbows'][i]),(j['elbows'][i],j['hands'][i]),
                     (j['hands'][i],[j['hands'][i][0],j['hands'][i][1],j['hands'][i][2]+.07])])
    n=3+3*i;parents.extend([1,n,n+1]);names.extend([side+'_upper_arm',side+'_forearm',side+'_hand'])
for i,side in enumerate(('left','right')):
    segments.extend([(j['hips'][i],j['knees'][i]),(j['knees'][i],j['ankles'][i]),
                     (j['ankles'][i],[j['ankles'][i][0],j['ankles'][i][1]-.03,j['ankles'][i][2]+.16])])
    n=9+3*i;parents.extend([0,n,n+1]);names.extend([side+'_thigh',side+'_shin',side+'_foot'])
segments.append(([.02,1.02,.27],[.02,1.02,.70]));parents.append(1);names.append('weapon')
bpy.ops.object.select_all(action='DESELECT');rig.select_set(True);bpy.context.view_layer.objects.active=rig
bpy.ops.object.mode_set(mode='EDIT')
for i,(head,tail) in enumerate(segments):
    b=rig.data.edit_bones[str(i)]
    b.head=Vector((head[0],-head[2],head[1]));b.tail=Vector((tail[0],-tail[2],tail[1]));b.roll=0.
    b.parent=rig.data.edit_bones[str(parents[i])] if parents[i] is not None else None
    b.use_connect=False
bpy.ops.object.mode_set(mode='OBJECT')
for i,name in enumerate(names):
    rig.data.bones[str(i)].name=name
    if m.vertex_groups.get(str(i)) is not None:m.vertex_groups[str(i)].name=name
rig.show_in_front=True
rig['palette_contract']='16 deformation bones; game pose palette mapped through anatomical rest matrices'
rig['preview']='Frames 1-48 idle, 49-96 walk, 97-144 run, 145-192 aim; 24 fps'

samples=np.load(work/'preview.npz')['palettes']
rest=[rig.data.bones[n].matrix_local.copy() for n in names]
scene=bpy.context.scene;scene.render.fps=24;scene.frame_start=1;scene.frame_end=len(samples)
for f,palette in enumerate(samples,1):
    scene.frame_set(f)
    desired=[Matrix(C@palette[i]@C.T)@rest[i] for i in range(16)]
    for i,name in enumerate(names):
        b=rig.pose.bones[name];b.rotation_mode='QUATERNION'
        parent=parents[i]
        b.matrix_basis=(rest[i].inverted()@rest[parent]@desired[parent].inverted()@desired[i]
                        if parent is not None else rest[i].inverted()@desired[i])
        for path in ('location','rotation_quaternion','scale'):b.keyframe_insert(data_path=path,frame=f,group=name)
for f,label in ((1,'IDLE'),(49,'WALK'),(97,'RUN'),(145,'AIM')):scene.timeline_markers.new(label,frame=f)
scene.frame_set(1)
for a in bpy.context.screen.areas:
    if a.type=='VIEW_3D':
        s=a.spaces.active;s.shading.type='MATERIAL';s.region_3d.view_location=Vector((0,-.04,.96));s.region_3d.view_distance=2.6
        s.region_3d.view_rotation=Quaternion((1,0,0),math.pi/2)
bpy.ops.object.select_all(action='DESELECT');m.select_set(True);bpy.context.view_layer.objects.active=m
bpy.ops.wm.save_as_mainfile(filepath=str(root/'authoring'/'russian_infantry.blend'))
print('Saved native editing rig and 192-frame game-pose preview')
