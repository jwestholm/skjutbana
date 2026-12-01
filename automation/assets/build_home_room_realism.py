"""Photo-reference living room study, in metres; keep existing game assets intact."""
import bpy,math,json,sys
import numpy as np
from pathlib import Path
from mathutils import Vector,Matrix
sys.path.insert(0,str(Path(__file__).resolve().parent))
source=next(s for s in bpy.data.scenes if str(s.get('asset_root','')).endswith('/props/home_rooms'))
specs=json.loads(source['prop_definitions'])
scene=bpy.data.scenes.new('Living room — photographic reference');bpy.context.window.scene=scene
try:scene.render.engine='CYCLES'
except TypeError:scene.render.engine=source.render.engine
if hasattr(scene,'cycles'):
    scene.cycles.samples=64;scene.cycles.use_denoising=True
scene.render.resolution_x=1200;scene.render.resolution_y=900;scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG';scene.view_settings.exposure=0
scene.world=bpy.data.worlds.new('Soft daylight');scene.world.use_nodes=True
bg=next(n for n in scene.world.node_tree.nodes if n.type=='BACKGROUND');bg.inputs[0].default_value=(.72,.80,1.,1);bg.inputs[1].default_value=.28

def mat(name,col,rough=.6,metal=0):
 m=bpy.data.materials.new(name);m.use_nodes=True;b=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
 b.inputs['Base Color'].default_value=(*col,1);b.inputs['Roughness'].default_value=rough;b.inputs['Metallic'].default_value=metal
 return m
paint=mat('Warm white paint',(.78,.76,.70),.62);dark=mat('Charcoal enamel',(.018,.021,.023),.32,.5)
wood=mat('Natural oak',(.37,.22,.11),.38)
fabric=mat('Woven charcoal sofa',(.045,.050,.055),.92);linen=mat('Oatmeal linen',(.60,.54,.43),.92)
rugmat=mat('Wool rug',(.46,.43,.37),.96)
for m,grain in ((fabric,420.),(linen,340.),(rugmat,160.)):
 n=m.node_tree.nodes;l=m.node_tree.links;tex=n.new('ShaderNodeTexNoise');tex.inputs['Scale'].default_value=grain
 bump=n.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.25;bump.inputs['Distance'].default_value=.0015
 l.new(tex.outputs['Fac'],bump.inputs['Height']);l.new(bump.outputs[0],next(n for n in n if n.type=='BSDF_PRINCIPLED').inputs['Normal'])
 b=next(n for n in n if n.type=='BSDF_PRINCIPLED');b.inputs['Sheen Weight'].default_value=.30
n=wood.node_tree.nodes;l=wood.node_tree.links;coord=n.new('ShaderNodeTexCoord');stretch=n.new('ShaderNodeVectorMath');stretch.operation='MULTIPLY';stretch.inputs[1].default_value=(3,65,4)
l.new(coord.outputs['Generated'],stretch.inputs[0]);noise=n.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=3.;noise.inputs['Detail'].default_value=3
l.new(stretch.outputs[0],noise.inputs['Vector']);ramp=n.new('ShaderNodeValToRGB');ramp.color_ramp.elements[0].color=(.19,.095,.037,1);ramp.color_ramp.elements[1].color=(.52,.34,.16,1)
l.new(noise.outputs['Fac'],ramp.inputs[0]);l.new(ramp.outputs[0],next(n for n in n if n.type=='BSDF_PRINCIPLED').inputs['Base Color'])

def box(name,pos,size,m,bevel=.012):
 bpy.ops.mesh.primitive_cube_add(size=1,location=pos);o=bpy.context.object;o.name=name;o.scale=size;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(m)
 if bevel:
  mod=o.modifiers.new('Soft manufactured edge','BEVEL');mod.width=bevel;mod.segments=5
  bpy.ops.object.modifier_apply(modifier=mod.name)
  for p in o.data.polygons:p.use_smooth=True
  mod=o.modifiers.new('Weighted normals','WEIGHTED_NORMAL');bpy.ops.object.modifier_apply(modifier=mod.name)
 return o

def cyl(name,pos,r,h,m):
 bpy.ops.mesh.primitive_cylinder_add(vertices=96,radius=r,depth=h,location=pos);o=bpy.context.object;o.name=name;o.data.materials.append(m)
 mod=o.modifiers.new('Rounded rim','BEVEL');mod.width=.008;mod.segments=3;bpy.ops.object.modifier_apply(modifier=mod.name)
 for p in o.data.polygons:p.use_smooth=True
 return o

# Original small botanical repeat, inspired by the supplied estate photo.
paper=mat('Ivory botanical wallpaper',(.8,.77,.7),.9)
N=768;yy,xx=np.mgrid[:N,:N]/N;rgb=np.ones((N,N,4),dtype='f4');rng=np.random.default_rng(72)
rgb[:,:,:3]=np.array((.91,.90,.85))+rng.normal(0,.003,(N,N,1))
def petal(cx,cy,rx,ry,t,col):
 dx=xx-cx;dy=yy-cy;c=math.cos(t);s=math.sin(t)
 mask=((dx*c+dy*s)/rx)**2+((-dx*s+dy*c)/ry)**2<1;rgb[mask,:3]=col
for cx,cy in ((.18,.19),(.69,.31),(.36,.72),(.85,.82)):
 for j in range(13):
  t=j*2.4;r=.037*(1-j/16)
  petal(cx+r*math.cos(t),cy+r*math.sin(t),.030-j*.0012,.012,t,(.48+j*.016,.24+j*.018,.21+j*.016))
 curve=cx+.027*np.sin((yy-cy)*15)
 mask=(abs(xx-curve)<.0025)&(yy>cy)&(yy<cy+.14);rgb[mask,:3]=(.32,.33,.23)
 for dx,dy,t in ((-.025,.08,-.8),(.037,.12,.7)):
  petal(cx+dx,cy+dy,.013,.036,t,(.30,.36,.25))
im=bpy.data.images.new('Original fine rose wallpaper',width=N,height=N,alpha=True);im.pixels.foreach_set(rgb.ravel());im.pack()
n=paper.node_tree.nodes;l=paper.node_tree.links;geo=n.new('ShaderNodeNewGeometry');sep=n.new('ShaderNodeSeparateXYZ');l.new(geo.outputs['Position'],sep.inputs[0]);comb=n.new('ShaderNodeCombineXYZ')
for axis,src in (('X','X'),('Y','Z')):
 mul=n.new('ShaderNodeMath');mul.operation='MULTIPLY';mul.inputs[1].default_value=2.5;l.new(sep.outputs[src],mul.inputs[0]);l.new(mul.outputs[0],comb.inputs[axis])
tex=n.new('ShaderNodeTexImage');tex.image=im;l.new(comb.outputs[0],tex.inputs['Vector']);l.new(tex.outputs['Color'],next(n for n in n if n.type=='BSDF_PRINCIPLED').inputs['Base Color'])

# Individually jointed boards, window opening, skirting and ceiling.
box('Floor substrate',(0,0,-.045),(5.6,4.8,.035),wood,.001)
for row in range(31):
 x=-2.7+row*.18
 for j in range(4):
  y=-2.4+j*1.25+(row%2)*.40;length=min(y+.622,2.4)-max(y-.622,-2.4)
  if length>0:box('Oak floor board',(x,(min(y+.622,2.4)+max(y-.622,-2.4))/2,-.025),(.178,length,.05),wood,.001)
box('Feature wallpaper wall',(0,2.43,1.36),(5.6,.06,2.72),paper,.001)
box('Right wall',(2.83,0,1.36),(.06,4.8,2.72),paint,.001)
for y,depth in ((-1.47,1.86),(1.62,1.56)):box('Window wall side',(-2.83,y,1.36),(.06,depth,2.72),paint,.001)
box('Below window',(-2.83,.15,.3875),(.06,1.38,.775),paint,.001)
box('Above window',(-2.83,.15,2.6075),(.06,1.38,.225),paint,.001)
box('Window sill',(-2.68,.15,.68),(.30,1.65,.04),paint,.007)
box('Ceiling',(0,0,2.76),(5.6,4.8,.08),paint,.001)
box('Rear skirting',(0,2.37,.065),(5.6,.035,.13),paint,.005)
for x in (-2.77,2.77):box('Side skirting',(x,0,.065),(.035,4.8,.13),paint,.005)
# Pleated translucent curtains let daylight through, like the reference.
sheer=mat('Sheer white curtain',(.8,.79,.74),.9)
b=next(n for n in sheer.node_tree.nodes if n.type=='BSDF_PRINCIPLED');b.inputs['Transmission Weight'].default_value=.3
for edge in (-.68,.98):
 for i in range(12):
  y=edge+(i-5.5)*.021;box('Soft curtain pleat',(-2.61+.022*math.sin(i*1.8),y,1.60),(.045,.033,2.10),sheer,.015)
sky=mat('Daylight beyond window',(.80,.88,1.),.9)
b=next(n for n in sky.node_tree.nodes if n.type=='BSDF_PRINCIPLED');b.inputs['Emission Color'].default_value=(.85,.92,1.,1);b.inputs['Emission Strength'].default_value=2.
box('Bright exterior',(-4.5,0,2.),(.02,14.,8.),sky,.001)
# Sofa with separate cushioned seats and angled backs; no block silhouette.
box('Sofa frame',(-1.06,1.10,.25),(3.10,1.03,.34),fabric,.10)
for x in (-2.57,.45):box('Upholstered arm',(x,1.07,.51),(.19,1.06,.53),fabric,.085)
for x in (-2.05,-1.06):
 box('Seat cushion',(x,1.01,.47),(.94,.83,.18),fabric,.075)
for x in (-2.05,-1.06,-.07):
 o=box('Back cushion',(x,1.47,.79),(.95,.22,.60),fabric,.085);o.rotation_euler.x=-.14
box('Chaise base',(.02,.40,.25),(.98,1.90,.34),fabric,.08)
box('Chaise cushion',(.02,.40,.47),(.94,1.90,.18),fabric,.07)
for x,y,t in ((-2.20,1.24,-.20),(-.42,1.23,.20)):
 o=box('Linen throw pillow',(x,y,.77),(.48,.16,.48),linen,.075);o.rotation_euler.y=t;o.rotation_euler.x=-.18
for x in (-2.4,.35):
 for y in (.70,1.5):cyl('Sofa foot',(x,y,.075),.035,.13,dark)
box('Wool area rug',(-.5,-.35,.007),(2.65,2.08,.014),rugmat,.012)
# Round oak coffee table, open lower shelf and solid support legs.
for z,r,h in ((.45,.57,.045),(.18,.50,.025)):cyl('Round oak table',(-1.25,-.40,z),r,h,wood)
for t in (.25,2.35,4.45):
 x=-1.25+.40*math.cos(t);y=-.40+.40*math.sin(t);box('Table leg',(x,y,.23),(.045,.045,.44),wood,.008)
# Large fixed display cabinet. Loose contents are native shared prop copies.
box('Cabinet back',(1.83,2.08,.99),(1.30,.045,1.94),paint,.006)
for x in (1.17,2.49):box('Cabinet side',(x,1.89,.99),(.05,.46,1.98),wood,.007)
for z in (.10,.49,.92,1.35,1.92):box('Cabinet shelf',(1.83,1.89,z),(1.30,.46,.035),wood,.005)
box('Cabinet bottom doors',(1.83,1.64,.28),(1.28,.035,.37),paint,.008)

placed=[]
def prop(kind,location,heading=0,top=False,black=False,scale=1.,support='shelf'):
 root=bpy.data.objects[kind];lo,hi=np.array(specs[kind]['bounds_m']);location=Vector(location);location.z-=float(hi[2] if top else lo[2])*scale
 placed.append(dict(kind=kind,anchor=dict(id='photo_'+str(len(placed)),support=support,world=list(location),scale=scale,heading=heading,part_tints={'shade':[.018,.021,.023,1.]} if black else {})))
 tr=Matrix.Translation(location)@Matrix.Rotation(heading,4,'Z')@Matrix.Diagonal((scale,scale,scale,1.))@root.matrix_world.inverted()
 for o in source.objects:
  if o.type!='MESH' or o.get('prop_kind')!=kind or o.get('damage_variant'):continue
  q=o.copy();q.data=o.data.copy();q.animation_data_clear();scene.collection.objects.link(q);q.parent=None;q.matrix_world=tr@o.matrix_world;q.hide_render=False;q.hide_viewport=False;q.hide_set(False)
  if black and o.get('prop_part')=='shade':q.data.materials.clear();q.data.materials.append(dark)
 return location
prop('home_ceiling_linen',(-.7,-.45,2.72),top=True,black=True,support='ceiling')
prop('home_window',(-2.76,.15,.70),heading=math.pi/2,scale=2.,support='window')
prop('home_flower_pot',(-1.30,-.40,.473),support='table');prop('home_book_stack',(-.94,-.36,.473),heading=.25,support='table')
for z in (.51,.94,1.37):
 for x in (1.30,1.56,1.80):prop('home_drinking_glass' if x==1.56 else 'home_plate',(x,1.88,z))
prop('home_vase',(-2.57,.36,.94))
prop('home_candle',(-1.58,-.38,.473),support='table')
prop('home_remote',(-1.18,-.78,.473),support='table')
prop('home_drinking_glass',(-1.30,-.70,.473),support='table')
# Daylight is directional through the real opening; bounce comes from Cycles.
for name,pos,target,power,size in [('Window daylight',(-3.3,.10,2.1),(-.6,.4,.7),500.,2.2),('Camera fill',(2.0,-3.5,2.3),(-.8,1.2,1.0),60.,3.0)]:
 bpy.ops.object.light_add(type='AREA',location=pos);o=bpy.context.object;o.name=name;o.data.energy=power;o.data.shape='DISK';o.data.size=size;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.light_add(type='SUN',location=(-5,-2,7));o=bpy.context.object;o.data.energy=1.3;o.data.angle=.14;o.rotation_euler=(Vector((.4,1,0))-o.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.camera_add(location=(2.45,-2.15,1.55));camera=bpy.context.object;scene.camera=camera;camera.data.lens=24.;camera.data.clip_start=.05
camera.rotation_euler=(Vector((-.65,.85,1.18))-camera.location).to_track_quat('-Z','Y').to_euler()
out=Path('/tmp/pang_room_photographic_reference');out.mkdir(exist_ok=True)
scene.render.filepath=str(out/'living.png')
bpy.data.libraries.write(str(out/'living.blend'),{scene},fake_user=True,compress=True)
for entry in placed:
 if entry['kind']=='home_flower_pot':entry['alternatives']=['home_flower_pot','home_vase','home_aquarium'];entry['anchor']['surface_z']=.473
scene['photo_items']=json.dumps(placed)
scene['photo_surfaces']=json.dumps([dict(id='coffee',bounds=[-1.82,-.68,-.97,.17],height=.4725,shape='circle',center=[-1.25,-.40],radius=.57)]+[dict(id='cabinet',bounds=[1.17,2.49,1.66,2.12],height=z+.0175) for z in (.10,.49,.92,1.35,1.92)]+[dict(id='sill',bounds=[-2.83,-2.53,-.675,.975],height=.70)])
if globals().get('EXPORT_PHOTO'):
 import runpy
 runpy.run_path(str(Path(__file__).with_name('export_photo_room.py')),init_globals={'ROOM_KIND':'living'})
else:bpy.ops.render.render(write_still=True)
print('Photographic room study:',scene.render.filepath)
