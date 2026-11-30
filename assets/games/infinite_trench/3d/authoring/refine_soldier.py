"""Blender final fitting pass, after redesign_soldier.py, before export."""
import bpy
import math
import numpy as np
from mathutils import Matrix, Vector
m=bpy.data.objects['Russian_infantry'];r=m.parent
for b in r.pose.bones:b.matrix_basis=Matrix.Identity(4)
for v in m.data.vertices:
    leg=sum(g.weight for g in v.groups if m.vertex_groups[g.group].name in ('9','10','11','12','13','14'))
    if leg>.05:
        z=v.co.z;side=1 if v.co.x>=0 else -1
        shift=.025+.025*math.exp(-((z-.48)/.22)**2)
        v.co.x-=side*shift*leg*min(1.,max(0.,(.94-z)/.14))
flagids={i for i,s in enumerate(m.material_slots) if s.material.name.startswith('Flag ')}
patchids=flagids|{8}
indices={v for p in m.data.polygons if p.material_index in patchids for v in p.vertices}
for ix in indices:
    v=m.data.vertices[ix]
    if abs(abs(v.co.x)-.302)<.036 and 1.37<v.co.z<1.42 and -.16<v.co.y<-.13:
        side=1 if v.co.x>0 else -1;x=v.co.x-side*.302;z=v.co.z-1.396
        v.co=(side*(.364+(v.co.y+.147)),-.039+x,1.345+z)
mat=bpy.data.materials.new('Dark leather boots');mat.use_nodes=True
p=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
# The original uniform image also includes the boot UV islands.
src=bpy.data.images['Image_11'];a=np.array(src.pixels[:],dtype='f4').reshape((1024,1024,4))
a[:,:,:3]*=np.array([.21,.23,.20])
im=bpy.data.images.new('Boot leather albedo',width=1024,height=1024,alpha=True)
im.pixels.foreach_set(a.ravel());im.pack()
t=mat.node_tree.nodes.new('ShaderNodeTexImage');t.image=im
mat.node_tree.links.new(t.outputs['Color'],p.inputs['Base Color']);p.inputs['Roughness'].default_value=.87
m.data.materials.append(mat);mi=len(m.data.materials)-1
for poly in m.data.polygons:
    if poly.material_index==4 and sum(m.data.vertices[ix].co.z for ix in poly.vertices)/len(poly.vertices)<.205:
        poly.material_index=mi
added=[]
for side in (-1,1):
    a=Vector((side*.077,-.137,1.56));b=Vector((0.,-.17,1.535));d=b-a
    bpy.ops.mesh.primitive_cylinder_add(vertices=12,radius=.005,depth=d.length,location=(a+b)/2)
    o=bpy.context.object;o.name='Under chin webbing';o.rotation_euler=d.to_track_quat('Z','Y').to_euler()
    o.data.materials.append(m.material_slots[9].material)
    g=o.vertex_groups.new(name='2');g.add(list(range(len(o.data.vertices))),1.,'REPLACE');added.append(o)
bpy.ops.object.select_all(action='DESELECT');m.select_set(True)
for o in added:o.select_set(True)
bpy.context.view_layer.objects.active=m;bpy.ops.object.join();m.data.update()
# Continuous anatomical weights prevent disconnected source ownership at knees.
def smooth(x):
    x=max(0.,min(1.,x));return x*x*(3-2*x)
for v in m.data.vertices:
    weights={m.vertex_groups[g.group].name:g.weight for g in v.groups}
    if sum(weights.get(str(n),0.) for n in range(9,15))<.65:continue
    side=0 if sum(weights.get(str(n),0.) for n in range(9,12))>sum(weights.get(str(n),0.) for n in range(12,15)) else 1
    z=v.co.z;shin=smooth((.595-z)/.19);foot=smooth((.245-z)/.13);hip=smooth((z-.79)/.19)
    n=9+3*side
    values={0:hip,n:(1-hip)*(1-shin),n+1:(1-hip)*shin*(1-foot),n+2:(1-hip)*shin*foot}
    for g in list(v.groups):m.vertex_groups[g.group].remove([v.index])
    for bone,w in values.items():
        if w>.00001:m.vertex_groups[str(bone)].add([v.index],w,'REPLACE')
print('Stance, sleeve patches and leather fitted')
