"""Run in the connected Blender after importing tactical/soldier.glb.

Artist pass on the existing CC BY mesh. Keeps the game's 16 palette slots.
Native edit rig and previews are exported separately from gameplay skin data.
"""
import bpy
import bmesh
import math
import numpy as np
from mathutils import Vector, Quaternion

WORK = '/tmp/trench_soldier_redesign'
body = bpy.data.objects.get('Mesh_0.001') or bpy.data.objects['Russian_infantry']
body.name = 'Russian_infantry'
rig = body.parent
rig.name = 'Soldier_deformation_rig'

# Remove the cap and old simplified weapon; retain the authored fabric body.
bm = bmesh.new(); bm.from_mesh(body.data)
bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in (5, 6)], context='FACES')
bm.to_mesh(body.data); bm.free()
# glTF duplicates vertices at UV/normal seams. Weld these before subdivision,
# otherwise Catmull-Clark shrinks each triangle island and opens the knees.
bm=bmesh.new();bm.from_mesh(body.data)
bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00002)
bm.to_mesh(body.data);bm.free()

def material(name, rgb, metal=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    p.inputs['Base Color'].default_value = (*rgb, 1)
    p.inputs['Roughness'].default_value = .82
    p.inputs['Metallic'].default_value = metal
    m.diffuse_color = (*rgb, 1)
    return m

olive = material('Olive woven equipment', (.105,.135,.057))
rubber = material('Rubber and dark webbing', (.025,.032,.021))
steel = material('Rifle phosphate steel', (.035,.042,.038), .55)
polymer = material('Rifle dark polymer', (.043,.050,.036))
white = material('Flag white', (.72,.73,.69))
blue = material('Flag blue', (.035,.09,.30))
red = material('Flag red', (.38,.035,.025))

camo = bpy.data.images.load(WORK + '/emr.png', check_existing=True)
ca = np.array(camo.pixels[:], dtype=np.float32).reshape((1024,1024,4))
# Retain fabric seams, folds, occlusion and authored roughness underneath EMR.
for index in (2,3,4):
    m = body.material_slots[index].material
    p = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    node = p.inputs['Base Color'].links[0].from_node
    src = node.image
    rgba = np.array(src.pixels[:], dtype=np.float32).reshape((1024,1024,4))
    lum = rgba[:,:,:3].mean(axis=2)
    shade = np.clip(lum / max(float(np.percentile(lum, 70)), .01), .22, 1.35)
    mix = .88 if index == 4 else .55
    # Blender pixel arrays are scene linear; use the image's decoded values.
    tone = ca[:,:,:3] * shade[:,:,None]
    rgba[:,:,:3] = tone*mix + rgba[:,:,:3]*np.array([.48,.65,.32])*(1-mix)
    im = bpy.data.images.new('EMR_' + m.name, width=1024, height=1024, alpha=True)
    im.pixels.foreach_set(rgba.ravel()); im.update(); im.pack()
    node.image = im

added=[]
def attach(o, name, mat, bone):
    o.name=name; o.data.materials.clear(); o.data.materials.append(mat)
    vg=o.vertex_groups.new(name=str(bone)); vg.add(list(range(len(o.data.vertices))),1.,'REPLACE')
    added.append(o)
    return o

def box(name, pos, size, mat, bone, bevel=.006):
    bpy.ops.mesh.primitive_cube_add(size=1, location=pos)
    o=bpy.context.object; o.scale=size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        md=o.modifiers.new('Rounded manufactured edges','BEVEL'); md.width=bevel; md.segments=3
        bpy.ops.object.modifier_apply(modifier=md.name)
    return attach(o,name,mat,bone)

def tube(name, a, b, radius, mat, bone):
    a,b=Vector(a),Vector(b); d=b-a
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=radius, depth=d.length, location=(a+b)/2)
    o=bpy.context.object; o.rotation_euler=d.to_track_quat('Z','Y').to_euler()
    for p in o.data.polygons:p.use_smooth=True
    return attach(o,name,mat,bone)

# Covered ballistic helmet: variable lower edge leaves eyes/face unobstructed.
verts=[];faces=[];rings=13;steps=48
for j in range(rings):
    for i in range(steps):
        phi=2*math.pi*i/steps
        theta=(.025+(1.47+.24*math.sin(phi))*(j/(rings-1)))
        verts.append((.004+.132*math.sin(theta)*math.cos(phi),
                      -.025+.145*math.sin(theta)*math.sin(phi),
                      1.692+.145*math.cos(theta)))
for j in range(rings-1):
    for i in range(steps):
        a=j*steps+i;b=j*steps+(i+1)%steps
        faces.append((a,b,b+steps,a+steps))
faces.append(tuple(reversed(range(steps))))
mesh=bpy.data.meshes.new('Helmet curved shell');mesh.from_pydata(verts,[],faces);mesh.update()
o=bpy.data.objects.new('Covered ballistic helmet',mesh);bpy.context.collection.objects.link(o)
for p in mesh.polygons:p.use_smooth=True
attach(o,o.name,olive,2)
# UVs let the helmet cover use the same fine, non-directional fabric pattern.
uv=mesh.uv_layers.new(name='UVMap')
for p in mesh.polygons:
    for li in p.loop_indices:
        v=mesh.vertices[mesh.loops[li].vertex_index].co
        uv.data[li].uv=(v.x*2.5+.5,v.y*2.5+.5)
helmet=olive.copy();helmet.name='EMR helmet cover'
pn=next(n for n in helmet.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
tx=helmet.node_tree.nodes.new('ShaderNodeTexImage');tx.image=camo
helmet.node_tree.links.new(tx.outputs['Color'],pn.inputs['Base Color'])
o.data.materials[0]=helmet
for side in (-1,1):
    tube('Helmet lower binding', (side*.122,-.055,1.704),(side*.113,.065,1.665),.009,rubber,2)
    tube('Chin webbing', (side*.105,-.055,1.69),(side*.077,-.137,1.56),.006,olive,2)
    box('Helmet side attachment',(side*.128,-.005,1.727),(.018,.09,.025),rubber,2,.004)
box('Helmet front mount',(.004,-.153,1.766),(.048,.014,.036),rubber,2,.004)

# Subdued flag patches on sleeves; no tactical or political slogans.
for side,bone in ((-1,3),(1,6)):
    x=side*.302;z=1.396;y=-.142
    box('Sleeve patch backing',(x,y,z),(.063,.008,.041),rubber,bone,.003)
    for k,mat in enumerate((white,blue,red)):
        box('Russian flag stripe',(x,y-.005,z+.011-k*.011),(.052,.003,.010),mat,bone,.0007)

# Reuse the same grip datum as TacticalEnemyRenderer; all pieces use bone 15.
box('AK receiver',(.020,-.335,1.047),(.052,.205,.066),steel,15,.007)
box('AK top cover',(.020,-.335,1.086),(.046,.19,.017),steel,15,.006)
box('AK handguard',(.020,-.497,1.047),(.050,.135,.049),polymer,15,.006)
tube('AK barrel',(.020,-.553,1.054),(.020,-.815,1.054),.011,steel,15)
tube('AK gas tube',(.020,-.543,1.079),(.020,-.695,1.079),.008,steel,15)
box('AK front sight',(.020,-.739,1.083),(.018,.018,.054),steel,15,.002)
box('AK muzzle device',(.020,-.810,1.054),(.028,.047,.027),steel,15,.003)
box('AK rear stock',(.020,-.145,1.045),(.039,.185,.048),polymer,15,.007)
box('AK shoulder pad',(.020,-.053,1.025),(.049,.022,.088),rubber,15,.005)
grip=box('AK pistol grip',(.020,-.269,.987),(.035,.042,.094),polymer,15,.005)
grip.rotation_euler.x=-.22
# Continuous curved magazine, rather than a stack of visible box segments.
vv=[];ff=[]
for j in range(9):
    t=j/8;y=-.394-.060*t*t;z=1.018-.174*t
    for x,dy in ((-.021,-.027),(.021,-.027),(.021,.027),(-.021,.027)):
        vv.append((.020+x,y+dy,z))
for j in range(8):
    for i in range(4):ff.append((j*4+i,j*4+(i+1)%4,(j+1)*4+(i+1)%4,(j+1)*4+i))
ff.extend([(3,2,1,0),(32,33,34,35)])
me=bpy.data.meshes.new('Curved magazine');me.from_pydata(vv,[],ff);me.update()
ob=bpy.data.objects.new('AK curved magazine',me);bpy.context.collection.objects.link(ob);attach(ob,ob.name,polymer,15)

# Improve fabric interpolation and silhouette without rounding rigid armour.
bpy.ops.object.select_all(action='DESELECT');body.select_set(True);bpy.context.view_layer.objects.active=body
sub=body.modifiers.new('Fabric silhouette refinement','SUBSURF');sub.levels=1
bpy.ops.object.modifier_move_up(modifier=sub.name)
bpy.ops.object.modifier_apply(modifier=sub.name)
for p in body.data.polygons:p.use_smooth=True
bpy.ops.object.mode_set(mode='WEIGHT_PAINT')
bpy.ops.object.vertex_group_smooth(group_select_mode='ALL',factor=.65,repeat=5)
bpy.ops.object.vertex_group_limit_total(limit=4)
bpy.ops.object.vertex_group_normalize_all(lock_active=False)
bpy.ops.object.mode_set(mode='OBJECT')

# Join equipment for the game's one-skinned-mesh contract.
for o in added:o.select_set(True)
bpy.context.view_layer.objects.active=body
bpy.ops.object.join()
print('Redesigned mesh:',len(body.data.vertices),'vertices;',len(body.data.polygons),'faces')
for a in bpy.context.screen.areas:
    if a.type=='VIEW_3D':
        s=a.spaces.active;s.shading.type='MATERIAL'
        s.region_3d.view_location=Vector((0,-.03,.97));s.region_3d.view_distance=2.65
        s.region_3d.view_rotation=Quaternion((1,0,0),math.pi/2)
