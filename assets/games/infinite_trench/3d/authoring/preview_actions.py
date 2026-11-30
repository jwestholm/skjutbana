"""Run in Blender to bake sample_actions.py output on the anatomical rig."""
import bpy
import json
import math
import numpy as np
from pathlib import Path
from mathutils import Matrix, Vector, Quaternion

work=Path(globals().get('ACTION_WORK','/tmp/trench_soldier_redesign'))
r=bpy.data.objects['Soldier_deformation_rig'];s=bpy.context.scene
if bpy.context.screen.is_animation_playing:bpy.ops.screen.animation_cancel(restore_frame=False)
names=['pelvis','spine','head','left_upper_arm','left_forearm','left_hand',
       'right_upper_arm','right_forearm','right_hand','left_thigh','left_shin',
       'left_foot','right_thigh','right_shin','right_foot','weapon']
parents=[None,0,1,1,3,4,1,6,7,0,9,10,0,12,13,1]
rest=[r.data.bones[n].matrix_local.copy() for n in names]
C=np.array([[1,0,0,0],[0,0,-1,0],[0,1,0,0],[0,0,0,1]],float)
r.animation_data_clear()
samples=np.load(work/'actions.npz')['palettes']
for f,palette in enumerate(samples,1):
    s.frame_set(f);desired=[Matrix(C@palette[i]@C.T)@rest[i] for i in range(16)]
    for i,n in enumerate(names):
        b=r.pose.bones[n];b.rotation_mode='QUATERNION';parent=parents[i]
        b.matrix_basis=(rest[i].inverted()@rest[parent]@desired[parent].inverted()@desired[i]
                        if parent is not None else rest[i].inverted()@desired[i])
        for path in ('location','rotation_quaternion','scale'):b.keyframe_insert(data_path=path,frame=f,group=n)
for marker in list(s.timeline_markers):s.timeline_markers.remove(marker)
meta=json.loads((work/'actions.json').read_text())
for f,label in meta['markers']:s.timeline_markers.new(label,frame=f)
s.frame_start=1;s.frame_end=len(samples);s.render.fps=meta['fps'];s.use_preview_range=False
r['preview']='Standing, walking, running, raise/aim, recoil, prone, get up, actual runtime death and released rifle. See timeline markers.'
s.frame_set(145)
for a in bpy.context.screen.areas:
    if a.type=='VIEW_3D':
        v=a.spaces.active;v.shading.type='MATERIAL';v.overlay.show_overlays=False
        v.region_3d.view_location=Vector((0,-.15,.85));v.region_3d.view_distance=3.35
        v.region_3d.view_rotation=Quaternion((1,0,0),math.pi/2)
print('Baked',len(samples),'frames. Markers:',meta['markers'])
