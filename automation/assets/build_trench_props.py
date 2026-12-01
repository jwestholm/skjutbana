"""Blender authoring recipe for shared, multipart field props.

Run with runpy.run_path in Blender. Preserves existing scenes. No hardware,
detector, game settings or downloaded assets. Rendering is a separate step.
"""
from pathlib import Path
import bpy
import math
import random
import json
import sys
import numpy as np
from mathutils import Vector, Euler, Matrix

ROOT=Path(__file__).resolve().parents[2]/'assets/props/trench_field'
ROOT.mkdir(parents=True,exist_ok=True)
old_scene=bpy.context.scene
if bpy.context.screen.is_animation_playing:bpy.ops.screen.animation_cancel(restore_frame=False)
for previous in bpy.data.scenes:
    if previous.get('asset_root')==str(ROOT):
        previous.name='Previous field props'
        for o in previous.objects:
            if o.get('prop_kind'):o.name='Previous_'+o.name
scene=bpy.data.scenes.new('Trench field props');bpy.context.window.scene=scene
scene.render.engine=old_scene.render.engine
scene.render.resolution_x=384;scene.render.resolution_y=384;scene.render.resolution_percentage=100
scene.render.fps=30;scene.frame_start=1;scene.frame_end=240
scene.render.film_transparent=True
scene.world=bpy.data.worlds.new('Field props studio');scene.world.use_nodes=True
bg=next(n for n in scene.world.node_tree.nodes if n.type=='BACKGROUND')
bg.inputs[0].default_value=(.24,.29,.34,1);bg.inputs[1].default_value=.45

def mat(name,color,rough=.6,metal=0.,emission=0.):
    m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*color,1)
    b=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value=(*color,1);b.inputs['Roughness'].default_value=rough
    b.inputs['Metallic'].default_value=metal
    if emission:
        b.inputs['Emission Color'].default_value=(*color,1);b.inputs['Emission Strength'].default_value=emission
    return m
wood=mat('Aged pine',(.27,.155,.066),.86)
darkwood=mat('Pine end grain',(.16,.09,.037),.9)
metal=mat('Worn olive enamel',(.105,.135,.066),.54,.45)
iron=mat('Blackened steel',(.035,.043,.038),.43,.7)
brass=mat('Weathered brass',(.21,.14,.045),.46,.65)
glass=mat('Thick green bottle glass',(.035,.125,.063),.2,.15)
amber=mat('Lantern amber globe',(.24,.13,.036),.23,.1)
flame=mat('Warm mantle',(.95,.38,.065),.4,0.,3.)
paper=mat('Weathered label',(.51,.44,.29),.92)
ink=mat('Faded stencil',(.055,.06,.037),.95)

# Packed image texture survives GLB export, unlike a procedural-only shader.
rng=np.random.default_rng(1904);yy,xx=np.mgrid[:256,:256]
grain=.78+.12*np.sin(yy*.19+np.sin(xx*.025)*1.6)+.055*rng.normal(size=(256,256))
rgba=np.ones((256,256,4),dtype='f4');rgba[:,:,:3]=np.clip(grain[:,:,None]*np.array([.32,.19,.082]),0,1)
im=bpy.data.images.new('Field pine grain',width=256,height=256,alpha=True);im.pixels.foreach_set(rgba.ravel());im.pack()
node=wood.node_tree.nodes.new('ShaderNodeTexImage');node.image=im
b=next(n for n in wood.node_tree.nodes if n.type=='BSDF_PRINCIPLED');wood.node_tree.links.new(node.outputs['Color'],b.inputs['Base Color'])

definitions={};groups={};all_parts={}
def prop(kind,label,parts,span,height):
    col=bpy.data.collections.new(kind);scene.collection.children.link(col)
    root=bpy.data.objects.new(kind,None);col.objects.link(root)
    root['prop_kind']=kind;root['unit']='metre';root['break_frames']=240
    groups[kind]=(root,col);all_parts[kind]={p:[] for p in parts}
    definitions[kind]=dict(label=label,span_m=span,height_m=height,fps=10,parts=parts,
                           model_3d=f'{kind}/{kind}.glb',animation_3d='break',
                           authoring='trench_field_props.blend')
    return root

def add(o,kind,part,material):
    root,col=groups[kind]
    for c in list(o.users_collection):c.objects.unlink(o)
    col.objects.link(o);o.parent=root;o.name=f'{kind}.{part}.{len(all_parts[kind][part]):02d}'
    o['prop_kind']=kind;o['prop_part']=part
    o.data.materials.clear();o.data.materials.append(material)
    all_parts[kind][part].append(o)
    return o

def box(kind,part,pos,size,material,bevel=.004):
    bpy.ops.mesh.primitive_cube_add(size=1,location=pos);o=bpy.context.object;o.scale=size
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    if bevel:
        md=o.modifiers.new('Worn edges','BEVEL');md.width=bevel;md.segments=2
        bpy.ops.object.modifier_apply(modifier=md.name)
        md=o.modifiers.new('Weighted corner normals','WEIGHTED_NORMAL')
        bpy.ops.object.modifier_apply(modifier=md.name)
    return add(o,kind,part,material)

def cylinder(kind,part,a,b,r,material,vertices=20):
    a,b=Vector(a),Vector(b);d=b-a
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices,radius=r,depth=d.length,location=(a+b)/2)
    o=bpy.context.object;o.rotation_euler=d.to_track_quat('Z','Y').to_euler()
    for p in o.data.polygons:p.use_smooth=True
    return add(o,kind,part,material)

def ring(kind,part,pos,major,minor,material,rotation=(0,0,0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=major,minor_radius=minor,
        major_segments=32,minor_segments=8,location=pos,rotation=rotation)
    o=bpy.context.object
    for p in o.data.polygons:p.use_smooth=True
    return add(o,kind,part,material)

def patch(kind,part,points,material,thickness=.002):
    center=sum((Vector(p) for p in points),Vector())/len(points)
    me=bpy.data.meshes.new('Fracture shard');me.from_pydata([Vector(p)-center for p in points],[],[tuple(range(len(points)))]);me.update()
    o=bpy.data.objects.new('Shard',me);scene.collection.objects.link(o);o.location=center
    if thickness:
        so=o.modifiers.new('Real shard thickness','SOLIDIFY');so.thickness=thickness
        bpy.context.view_layer.objects.active=o;o.select_set(True);bpy.ops.object.modifier_apply(modifier=so.name);o.select_set(False)
    return add(o,kind,part,material)

prop('field_lantern','Fältlykta',{
    'frame':dict(material='metal',integrity=2,detach=['globe'],effect='metal_fall'),
    'globe':dict(material='glass',integrity=1,detach=[],effect='glass_shatter',emitter=True)},.8,.43)
k='field_lantern'
cylinder(k,'frame',(0,0,.025),(0,0,.085),.085,metal)
ring(k,'frame',(0,0,.075),.079,.009,iron)
cylinder(k,'frame',(0,0,.085),(0,0,.11),.038,brass)
cylinder(k,'frame',(0,0,.285),(0,0,.317),.067,metal)
cylinder(k,'frame',(0,0,.315),(0,0,.338),.035,iron)
for a in np.linspace(0,math.tau,5)[:-1]:
    x,y=.073*math.cos(a),.073*math.sin(a)
    cylinder(k,'frame',(x,y,.075),(x*.8,y*.8,.30),.006,iron,12)
ring(k,'frame',(0,0,.37),.065,.004,iron,(math.pi/2,0,0))
cylinder(k,'frame',(.065,0,.34),(.065,0,.37),.004,iron,10)
cylinder(k,'frame',(-.065,0,.34),(-.065,0,.37),.004,iron,10)
for j in range(3):
    z0=.11+j*.058;z1=z0+.058
    r0=.055 if j<2 else .049;r1=.055 if j==0 else .049 if j==1 else .04
    for i in range(12):
        a=i*math.tau/12;b=(i+1)*math.tau/12
        patch(k,'globe',[(r0*math.cos(a),r0*math.sin(a),z0),(r0*math.cos(b),r0*math.sin(b),z0),
                         (r1*math.cos(b),r1*math.sin(b),z1),(r1*math.cos(a),r1*math.sin(a),z1)],amber)
o=cylinder(k,'globe',(0,0,.12),(0,0,.21),.019,flame);o['emitter']=True
bpy.ops.object.light_add(type='POINT',location=(0,0,.19));light=bpy.context.object
light.name='field_lantern.globe.light';light.parent=groups[k][0];light.data.energy=12.;light.data.color=(1.,.52,.18);light.data.shadow_soft_size=.08
light['prop_kind']=k;light['prop_part']='globe';light['emitter']=True
definitions[k]['light']=dict(part='globe',requires=['frame','globe'],offset_m=[0,.19,0],color=[1.,.52,.18],power=12.,radius_m=3.)

prop('green_bottle','Grön glasflaska',{
    'body':dict(material='glass',integrity=1,detach=['neck'],effect='glass_shatter'),
    'neck':dict(material='glass',integrity=1,detach=[],effect='glass_shatter')},.65,.39)
k='green_bottle'
rings=[(0.,.047),(.018,.055),(.10,.055),(.20,.055),(.26,.05),(.30,.024),(.365,.022),(.38,.025)]
for j,((z0,r0),(z1,r1)) in enumerate(zip(rings,rings[1:])):
    for i in range(12):
        a=i*math.tau/12;b=(i+1)*math.tau/12
        patch(k,'body' if j<5 else 'neck',[(r0*math.cos(a),r0*math.sin(a),z0),(r0*math.cos(b),r0*math.sin(b),z0),
                  (r1*math.cos(b),r1*math.sin(b),z1),(r1*math.cos(a),r1*math.sin(a),z1)],glass)
cylinder(k,'body',(0,0,.002),(0,0,.006),.046,glass)
cylinder(k,'neck',(0,0,.377),(0,0,.389),.026,iron)
# Paper follows the cylindrical glass, rather than floating as a flat box.
labels=[]
def label_strip(z0,z1,radius,material):
    points=[];faces=[]
    for i in range(17):
        a=-math.pi/2-.72+1.44*i/16
        points.extend([(radius*math.cos(a),radius*math.sin(a),z0),(radius*math.cos(a),radius*math.sin(a),z1)])
        if i:faces.append((2*i-2,2*i,2*i+1,2*i-1))
    me=bpy.data.meshes.new('Wrapped label');me.from_pydata(points,[],faces);me.update()
    o=bpy.data.objects.new('Label',me);scene.collection.objects.link(o);add(o,k,'body',material);labels.append(o)
label_strip(.11,.196,.056,paper)
for z in (.125,.177):label_strip(z,z+.003,.0563,ink)
# Keep the paper with one glass shard after breakage.
carrier=min((o for o in all_parts[k]['body'] if o not in labels),key=lambda o:(o.location-Vector((0,-.055,.15))).length)
bpy.ops.object.select_all(action='DESELECT')
for o in [carrier]+labels:o.select_set(True)
bpy.context.view_layer.objects.active=carrier;bpy.ops.object.join()
all_parts[k]['body']=[o for o in all_parts[k]['body'] if o not in labels]

crate_parts={'frame':dict(material='wood',integrity=6,detach=[],effect='wood_splinters',fixed=True),
             'lid':dict(material='wood',integrity=2,detach=[],effect='wood_fall')}
crate_parts.update({f'plank_{i}':dict(material='wood',integrity=1,detach=[],effect='wood_splinters') for i in range(4)})
prop('supply_crate','Fältlåda i trä',crate_parts,1.3,.48)
k='supply_crate'
for side in (-1,1):
    for j in range(4):
        z=.07+j*.105
        if side<0:
            for piece in range(3):box(k,f'plank_{j}',(-.21+piece*.21,side*.224,z),(.209,.033,.099),wood,.001)
        else:box(k,'frame',(0,side*.224,z),(.63,.033,.099),wood)
        box(k,'frame',(side*.298,0,z),(.034,.42,.099),wood)
    for x in (-.23,.23):
        box(k,'frame',(x,side*.25,.235),(.046,.025,.43),darkwood,.003)
        for z in (.06,.40):cylinder(k,'frame',(x,side*.263,z),(x,side*.268,z),.006,iron,10)
for j in range(4):box(k,'frame',(-.225+j*.15,0,.025),(.144,.42,.028),wood)
for j in range(5):box(k,'lid',(-.25+j*.125,0,.459),(.119,.48,.03),wood)
for y in (-.16,.16):box(k,'lid',(0,y,.478),(.64,.035,.026),darkwood)
for x in (-.25,.25):
    for y in (-.16,.16):cylinder(k,'lid',(x,y,.49),(x,y,.497),.0055,iron,10)
box(k,'frame',(.298,-.005,.23),(.018,.13,.054),iron,.003)
box(k,'frame',(-.317,-.005,.23),(.018,.13,.054),iron,.003)

# Keep metal frame and crate lid rigid; glass shards and cut boards are separate.
for kind,part in (('field_lantern','frame'),('supply_crate','lid')):
    pieces=all_parts[kind][part]
    bpy.ops.object.select_all(action='DESELECT')
    for o in pieces:o.select_set(True)
    bpy.context.view_layer.objects.active=pieces[0];bpy.ops.object.join()
    all_parts[kind][part]=[pieces[0]]

# Bake the ENGINE solver for inspection only. Runtime consumers use these same
# fragment specs at their own world height, not this fixed-height review clip.
sys.path.insert(0,str(ROOT.parents[2]))
from src.engine.game_objects.physics import DebrisPhysics,DebrisBody
C=np.array(((1,0,0),(0,0,1),(0,-1,0)),float)  # Blender Z-up -> engine Y-up
for kind,parts in all_parts.items():
    world=DebrisPhysics();randomizer=random.Random(kind);bodies={}
    height=1.3 if kind=='field_lantern' else 0.
    for part,objects in parts.items():
        for i,o in enumerate(objects):
            if o.get('emitter'):
                for f,scale in ((1,1.),(30,1.),(31,0.),(240,0.)):
                    o.scale=(scale,)*3;o.keyframe_insert(data_path='scale',frame=f)
                continue
            if definitions[kind]['parts'][part].get('fixed'):continue
            coords=np.array([v.co[:] for v in o.data.vertices])*np.array(o.scale)
            center=(coords.min(0)+coords.max(0))*.5;half=np.maximum((coords.max(0)-coords.min(0))*.5,.001)
            rot=np.array(o.rotation_euler.to_matrix());position=C@(np.array(o.location)+rot@center)+np.array((0,height,0))
            q=Matrix(C@rot@C.T).to_quaternion();orientation=np.array((q.w,q.x,q.y,q.z))
            velocity=np.array((randomizer.uniform(-.22,.22),randomizer.uniform(.03,.12),randomizer.uniform(-.22,.22)))
            if kind=='supply_crate':velocity*=.35
            angular=np.array([randomizer.uniform(-1.2,1.2) for _ in range(3)])
            body=DebrisBody(o.name,position,C.__abs__()@half,velocity,angular,orientation,
                           mass=.25 if part in ('frame','lid') else .02)
            world.add(body);bodies[o.name]=(body,o,center)
            o.rotation_mode='QUATERNION'
            for f in (1,30):
                o.keyframe_insert(data_path='location',frame=f);o.keyframe_insert(data_path='rotation_quaternion',frame=f)
    for frame in range(31,241):
        world.update(1/30)
        for body,o,center in bodies.values():
            from src.engine.game_objects.physics import rotation_matrix
            rot=C.T@rotation_matrix(body.orientation)@C
            pos=C.T@(body.position-np.array((0,height,0)))-rot@center
            o.location=pos;o.rotation_quaternion=Matrix(rot).to_quaternion()
            o.keyframe_insert(data_path='location',frame=frame);o.keyframe_insert(data_path='rotation_quaternion',frame=frame)
    for o in scene.objects:
        if o.type=='LIGHT' and o.get('prop_kind')==kind:
            for f,power in ((1,12.),(30,12.),(31,0.),(240,0.)):
                o.data.energy=power;o.data.keyframe_insert(data_path='energy',frame=f)
    print('ENGINE_PHYSICS_PREVIEW',kind,'bodies',len(bodies),'sleeping',sum(b.sleeping for b,_,_ in bodies.values()),flush=True)
scene.frame_set(1)

for pos,power,size in [((1,-2,3),300,2),((-2,-1,1.5),180,1.5),((0,2,2.5),350,1.5)]:
    bpy.ops.object.light_add(type='AREA',location=pos);o=bpy.context.object;o.data.energy=power;o.data.size=size
    o.rotation_euler=(-o.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.camera_add(location=(1.3,-2,1.2));camera=bpy.context.object;scene.camera=camera
camera.data.type='ORTHO';camera.data.ortho_scale=1.3
camera.rotation_euler=(Vector((0,0,.2))-camera.location).to_track_quat('-Z','Y').to_euler()
scene['prop_definitions']=json.dumps(definitions)
scene['asset_root']=str(ROOT)
for i,(kind,(root,col)) in enumerate(groups.items()):root.location=( (i-1)*.95,0,1.3 if kind=='field_lantern' else 0.)
# Stage is for inspection only and never enters model exports or hit masks.
bpy.ops.mesh.primitive_plane_add(size=5,location=(0,0,-.006));stage=bpy.context.object;stage.name='Prop display ground'
stage.data.materials.append(mat('Display ground',(.045,.058,.04),.92))
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        v=area.spaces.active;v.shading.type='MATERIAL';v.overlay.show_overlays=False
        v.region_3d.view_location=Vector((0,0,.7));v.region_3d.view_distance=4.1
        v.region_3d.view_rotation=Euler((math.radians(73),0,math.radians(20))).to_quaternion()
print('MODELED',[(k,{p:len(v) for p,v in parts.items()}) for k,parts in all_parts.items()])
