"""Ten reusable field props; run in the existing Blender authoring scene."""
import ast
import bpy
import json
import math
import numpy as np
from pathlib import Path
from mathutils import Vector, Euler

ROOT=Path(__file__).resolve().parents[2]/'assets/props/trench_field'
scene=bpy.context.scene
KINDS=('washing_machine','sandbag_jute','sandbag_olive','sandbag_pair',
       'ammo_crate_wood','ammo_box_steel','ammo_tin_small','fuel_jerrycan',
       'field_radio','enamel_bucket')
scene.frame_set(1)
for o in list(scene.objects):
    if o.get('prop_kind') in KINDS:bpy.data.objects.remove(o,do_unlink=True)
definitions={k:v for k,v in json.loads(scene['prop_definitions']).items() if k not in KINDS}
groups={};all_parts={}
for kind,d in definitions.items():
    root=bpy.data.objects[kind];groups[kind]=(root,root.users_collection[0]);all_parts[kind]={p:[] for p in d['parts']}
    for o in scene.objects:
        if o.type=='MESH' and o.get('prop_kind')==kind:all_parts[kind][o['prop_part']].append(o)
tree=ast.parse(Path(__file__).with_name('build_trench_props.py').read_text())
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef)],type_ignores=[]),'shared_prop_modeling','exec'),globals())

def textured(name,color,metallic=0.,weave=False):
    m=mat(name,color,.84 if weave else .66,metallic)
    rng=np.random.default_rng(213);y,x=np.mgrid[:256,:256]
    if weave:
        v=.77+.14*np.sin(x*math.pi/3)*np.sin(y*math.pi/3)+rng.normal(0,.035,x.shape)
    else:v=.85+rng.normal(0,.07,x.shape)+.08*np.sin(y*.13+np.sin(x*.04))
    pixels=np.ones((256,256,4),dtype='f4');pixels[:,:,:3]=np.clip(v[:,:,None]*color,0,1)
    if not weave:
        chips=rng.random(x.shape)<.025;pixels[chips,:3]=(.21,.12,.055)
    im=bpy.data.images.new(name+' packed surface',width=256,height=256,alpha=True)
    im.pixels.foreach_set(pixels.ravel());im.pack()
    node=m.node_tree.nodes.new('ShaderNodeTexImage');node.image=im
    bs=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    m.node_tree.links.new(node.outputs['Color'],bs.inputs['Base Color'])
    return m

olive=textured('Field chipped olive steel',(.22,.26,.12),.55)
dark=mat('Field rubber and blackened steel',(.025,.032,.027),.7,.25)
steel=mat('Field exposed steel',(.32,.35,.32),.43,.75)
white=textured('Field dirty ivory enamel',(.69,.68,.57),.3)
blue=textured('Field worn blue enamel',(.08,.18,.25),.4)
wood=textured('Field weathered ammunition pine',(.30,.22,.12))
ink=mat('Field faded stencil paint',(.60,.56,.36),.95)
jute=textured('Field coarse jute weave',(.47,.36,.20),weave=True)
cloth=textured('Field olive sack weave',(.25,.29,.14),weave=True)
sand=mat('Field damp sand',(.28,.22,.12),1.)
glass=mat('Field grey blue glass',(.11,.22,.24),.22,.3)

def part(material='metal',integrity=1,**kw):
    return dict(material=material,integrity=integrity,detach=[],effect={'metal':'metal_dent','wood':'wood_split','fabric':'fabric_sag','glass':'glass_shatter'}[material],**kw)

def sphere(k,p,pos,scale,m):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=20,location=pos)
    o=bpy.context.object;o.scale=scale
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    for face in o.data.polygons:face.use_smooth=True
    return add(o,k,p,m)

def label(k,p,text,pos,size=.035):
    bpy.ops.object.text_add(location=pos,rotation=(math.pi/2,0,0))
    o=bpy.context.object;o.data.body=text;o.data.size=size;o.data.extrude=.0002
    bpy.ops.object.convert(target='MESH');return add(bpy.context.object,k,p,ink)

def bolts(k,p,w,d,z):
    for x in (-w/2+.018,w/2-.018):
        cylinder(k,p,(x,-d/2-.002,z),(x,-d/2-.006,z),.005,steel,8)

def lid_box(k,label_text,w,d,h,small=False):
    prop(k,label_text,{'body':part(integrity=4,fixed=True,terminal_state='dented'),
        'lid':part(integrity=2,terminal_state='dented'),'latch':part()},max(w,d,h)*1.8,h+.025)
    box(k,'body',(0,0,h/2),(w,d,h),olive,.012)
    box(k,'lid',(0,0,h+.009),(w+.016,d+.016,.024),olive,.007)
    for x in (-w*.34,w*.34):
        box(k,'body',(x,-d/2-.004,h*.46),(.012,.008,h*.76),steel,.002)
    box(k,'latch',(0,-d/2-.012,h*.83),(.045,.018,.065),steel,.003)
    ring(k,'lid',(0,0,h+.033),w*.14,.007,steel,(math.pi/2,0,0))
    label(k,'body','7.62 x 39' if small else 'AMMUNITION',(-w*.38,-d/2-.006,h*.45),w*.07)
    bolts(k,'body',w,d,h*.18)

k='washing_machine'
prop(k,'Sliten tvättmaskin',{'case':part(integrity=6,fixed=True,terminal_state='dented'),
    'door_frame':part(integrity=3,terminal_state='dented'),
    'door_glass':part('glass'),'drawer':part()},1.6,.87)
# Separate walls leave a real drum recess behind the front-loading door.
for x in (-.29,.29):box(k,'case',(x,0,.43),(.025,.58,.82),white,.008)
for z in (.06,.81):box(k,'case',(0,0,z),(.58,.58,.08),white,.008)
box(k,'case',(0,.28,.43),(.58,.025,.76),white,.006)
box(k,'case',(0,-.283,.72),(.56,.026,.12),white,.005)
box(k,'case',(0,-.283,.15),(.56,.026,.13),white,.005)
for x in (-.245,.245):box(k,'case',(x,-.283,.43),(.09,.026,.45),white,.005)
cylinder(k,'case',(0,-.18,.43),(0,.16,.43),.207,dark,48)
ring(k,'door_frame',(0,-.32,.43),.204,.028,white,(math.pi/2,0,0))
ring(k,'door_frame',(0,-.345,.43),.174,.011,dark,(math.pi/2,0,0))
box(k,'door_frame',(.19,-.35,.43),(.037,.032,.09),steel,.008)
for i in range(12):
    a=i*math.tau/12;b=(i+1)*math.tau/12
    patch(k,'door_glass',[(0,-.343,.43),(.166*math.cos(a),-.343,.43+.166*math.sin(a)),(.166*math.cos(b),-.343,.43+.166*math.sin(b))],glass)
box(k,'drawer',(-.16,-.306,.73),(.20,.034,.073),white,.004)
cylinder(k,'case',(.12,-.31,.73),(.12,-.33,.73),.035,steel,32)
label(k,'case','FIELD / 06',(-.09,-.313,.765),.017)
for x in (-.24,.24):
    for y in (-.23,.23):cylinder(k,'case',(x,y,0),(x,y,.045),.024,dark)

for k,label_text,m,count in [('sandbag_jute','Sandsäck — jute',jute,1),('sandbag_olive','Sandsäck — olivgrön',cloth,1),('sandbag_pair','Två lösa sandsäckar',jute,2)]:
    names=['bag'] if count==1 else ['left_bag','right_bag']
    prop(k,label_text,{p:part('fabric',terminal_state='punctured',settle_on_damage=True,mass_kg=18.) for p in names},1.5 if count==2 else .95,.23)
    for n,p in enumerate(names):
        x=(n-.5)*.54 if count==2 else 0
        o=sphere(k,p,(x,0,.105),(.28,.17,.105),m)
        # Pinched corners and irregular filling, rather than a rigid cuboid.
        for v in o.data.vertices:
            v.co.z*=.95+.06*math.cos(v.co.x*29);v.co.y*=1-.12*(abs(v.co.x)/.28)**4
        cylinder(k,p,(x-.25,-.03,.10),(x-.30,-.03,.10),.025,m,12)
        ring(k,p,(x-.27,-.03,.10),.024,.004,dark,(0,math.pi/2,0))
        for yy in (-.155,.155):
            cylinder(k,p,(x-.19,yy,.11),(x+.19,yy,.11),.0025,ink,10)

k='ammo_crate_wood'
prop(k,'Ammolåda — trä',{'frame':part('wood',integrity=6,fixed=True),
    'lid':part('wood',integrity=2),'front_board':part('wood')},1.2,.33)
for y in (-.17,.17):
    for x in (-.29,.29):box(k,'frame',(x,y,.16),(.045,.045,.32),wood)
for x in (-.30,.30):box(k,'frame',(x,0,.16),(.025,.34,.29),wood)
box(k,'frame',(0,.17,.16),(.59,.025,.29),wood)
box(k,'frame',(0,0,.025),(.59,.34,.035),wood)
for z in (.07,.25):box(k,'frame',(0,-.17,z),(.55,.025,.075),wood)
for x in (-.19,0,.19):box(k,'front_board',(x,-.17,.16),(.183,.025,.085),wood)
box(k,'lid',(0,0,.32),(.64,.39,.026),wood)
for x in (-.21,.21):box(k,'lid',(x,0,.34),(.04,.37,.016),olive)
label(k,'front_board','5.45 x 39',(-.19,-.185,.15),.033)
lid_box('ammo_box_steel','Ammolåda — stål',.46,.26,.31)
lid_box('ammo_tin_small','Patronlåda — liten',.28,.16,.18,True)

k='fuel_jerrycan'
prop(k,'Bränsledunk — stål',{'body':part(integrity=2,terminal_state='dented'),'cap':part()},.95,.49)
box(k,'body',(0,0,.225),(.34,.16,.42),olive,.035)
for x in (-.075,0,.075):box(k,'body',(x,0,.46),(.024,.13,.055),olive,.01)
for sign in (-1,1):
    a=box(k,'body',(0,-.086,.23),(.28,.012,.018),olive,.005);a.rotation_euler.y=sign*.82
cylinder(k,'cap',(.115,0,.43),(.115,0,.465),.032,steel)
label(k,'body','20 L',(-.055,-.09,.12),.035)

k='field_radio'
prop(k,'Fältradio',{'case':part(integrity=4,fixed=True,terminal_state='dented'),
    'screen':part('glass'),'antenna':part(),'handset':part()},1.05,.62)
box(k,'case',(0,0,.16),(.38,.20,.30),olive,.018)
box(k,'case',(-.08,-.109,.20),(.14,.016,.075),dark,.004)
for i in range(4):
    for j in range(6):cylinder(k,'case',(-.145+j*.022,-.109,.065+i*.015),(-.145+j*.022,-.114,.065+i*.015),.004,dark,8)
for x in (.055,.125):cylinder(k,'case',(x,-.105,.20),(x,-.13,.20),.024,dark)
patch(k,'screen',[(-.14,-.12,.17),(-.02,-.12,.17),(-.02,-.12,.23),(-.14,-.12,.23)],glass)
cylinder(k,'antenna',(-.15,.04,.30),(-.13,.04,.62),.004,steel,12)
box(k,'handset',(.24,0,.18),(.055,.065,.23),dark,.018)
for z in (.08,.28):box(k,'handset',(.24,-.01,z),(.08,.08,.045),dark,.012)
label(k,'case','R-168',(-.09,-.113,.275),.022)

k='enamel_bucket'
prop(k,'Emaljhink',{'body':part(terminal_state='dented'),'handle':part()},.8,.42)
for i in range(32):
    a=i*math.tau/32;b=(i+1)*math.tau/32
    patch(k,'body',[(.105*math.cos(a),.105*math.sin(a),.015),(.105*math.cos(b),.105*math.sin(b),.015),(.145*math.cos(b),.145*math.sin(b),.28),(.145*math.cos(a),.145*math.sin(a),.28)],white)
cylinder(k,'body',(0,0,.006),(0,0,.016),.105,white,32)
ring(k,'body',(0,0,.28),.145,.006,blue)
ring(k,'body',(0,0,.025),.107,.004,blue)
# Half-circle bail, with no filled disk across the open bucket.
for i in range(16):
    a=i*math.pi/16;b=(i+1)*math.pi/16
    cylinder(k,'handle',(.147*math.cos(a),0,.27+.147*math.sin(a)),(.147*math.cos(b),0,.27+.147*math.sin(b)),.0035,steel,10)

# Join each rigid part; terminal metal/fabric variants remain one coherent item.
for index,k in enumerate(KINDS):
    for p,pieces in all_parts[k].items():
        if definitions[k]['parts'][p]['material']=='glass':continue
        bpy.ops.object.select_all(action='DESELECT')
        for o in pieces:o.hide_set(False);o.select_set(True)
        bpy.context.view_layer.objects.active=pieces[0];bpy.ops.object.join();o=pieces[0]
        all_parts[k][p]=[o]
        if definitions[k]['parts'][p].get('terminal_state'):
            d=o.copy();d.data=o.data.copy();groups[k][1].objects.link(d)
            d.name=k+'.'+p+'.damaged';d['damage_variant']=True
            # Coordinates are part-local; sag and dent preserve the actual mesh.
            for v in d.data.vertices:
                if definitions[k]['parts'][p]['material']=='fabric':
                    v.co.z*=.67;v.co.x*=1.06
                else:
                    v.co.y+=.023*math.exp(-(v.co.x/.14)**2-(v.co.z/.20)**2)
            if definitions[k]['parts'][p]['material']=='fabric':
                import bmesh
                bm=bmesh.new();bm.from_mesh(d.data)
                candidates=[f for f in bm.faces if f.normal.y<-.25]
                candidates.sort(key=lambda f:(f.calc_center_median().x-.05)**2+(f.calc_center_median().z-.02)**2)
                bmesh.ops.delete(bm,geom=candidates[:4],context='FACES');bm.to_mesh(d.data);bm.free()
            d.hide_render=True;d.hide_set(True)
    groups[k][0].location=((index%5-2)*1.1,1.5+(index//5)*1.2,0)
scene['prop_definitions']=json.dumps(definitions)
for k in ('enamel_bucket','fuel_jerrycan'):
    definitions[k]['fall_together']=True;definitions[k]['parts']['body']['whole_on_break']=True
scene['prop_definitions']=json.dumps(definitions)
scene.frame_set(1)
print('EXPANSION',len(KINDS),'new props;',len(definitions),'total')
