"""Reusable trench daily-life kit, authored in the existing live Blender scene."""
import ast
import bpy
import json
import math
import numpy as np
from pathlib import Path
from mathutils import Vector, Euler

ROOT=Path(__file__).resolve().parents[2]/'assets/props/trench_field'
scene=bpy.context.scene;scene.frame_set(1)
KINDS=('water_bottle','water_jerrycan','thermos','metal_mug','cook_pot',
       'ration_pouch','toolbox','firstaid_bag','backpack','bedroll','helmet',
       'battery_box','work_lamp','wood_bucket','plastic_basin','cardboard_box','wire_spool')
for o in list(scene.objects):
    if o.get('prop_kind') in KINDS:bpy.data.objects.remove(o,do_unlink=True)
definitions={k:v for k,v in json.loads(scene['prop_definitions']).items() if k not in KINDS}
groups={};all_parts={}
for k,d in definitions.items():
    root=bpy.data.objects[k];groups[k]=(root,root.users_collection[0]);all_parts[k]={p:[] for p in d['parts']}
    for o in scene.objects:
        if o.type=='MESH' and o.get('prop_kind')==k:all_parts[k][o['prop_part']].append(o)
for filename,names in [('build_trench_props.py',None),('build_trench_expansion.py',{'textured','sphere','label'})]:
    tree=ast.parse(Path(__file__).with_name(filename).read_text())
    exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and (names is None or n.name in names)],type_ignores=[]),filename,'exec'),globals())
olive=textured('Daily worn olive paint',(.22,.26,.14),.4)
steel=textured('Daily scratched aluminium',(.48,.51,.48),.7)
dark=mat('Daily black rubber',(.025,.032,.028),.8)
blue=textured('Daily faded water plastic',(.11,.27,.34))
white=textured('Daily dirty cream plastic',(.62,.64,.50))
wood=textured('Daily old wood grain',(.32,.22,.11))
fabric=textured('Daily coarse olive canvas',(.25,.28,.13),weave=True)
khaki=textured('Daily brown pack canvas',(.34,.27,.14),weave=True)
paper=textured('Daily damp kraft cardboard',(.43,.32,.17))
ink=mat('Daily faded label',(.70,.66,.48),.95)
water=mat('Daily blue water droplets',(.12,.38,.48),.15,.1)
glass=mat('Daily pale lamp glass',(.58,.62,.43),.25)
flame=mat('Daily work lamp emission',(1.,.69,.27),.3,emission=2.5)

def part(material='metal',integrity=1,**kw):
    return dict(material=material,integrity=integrity,detach=[],effect={
        'metal':'metal_dent','wood':'wood_split','fabric':'fabric_sag',
        'glass':'glass_shatter','plastic':'plastic_crack','paper':'paper_tear'}[material],**kw)

def profile(k,p,rings,m,segments=40):
    """Open lathed surface: explicit inner rings keep cups/buckets hollow."""
    verts=[(r*math.cos(i*math.tau/segments),r*math.sin(i*math.tau/segments),z) for z,r in rings for i in range(segments)]
    faces=[(j*segments+i,j*segments+(i+1)%segments,(j+1)*segments+(i+1)%segments,(j+1)*segments+i)
           for j in range(len(rings)-1) for i in range(segments)]
    me=bpy.data.meshes.new(k+' revolved shell');me.from_pydata(verts,[],faces);me.update()
    uv=me.uv_layers.new(name='Surface UV')
    for poly in me.polygons:
        poly.use_smooth=True
        for li in poly.loop_indices:
            vi=me.loops[li].vertex_index;uv.data[li].uv=((vi%segments)/segments,(vi//segments)/max(1,len(rings)-1))
    o=bpy.data.objects.new(k+' shell',me);scene.collection.objects.link(o);return add(o,k,p,m)

def handle(k,p,x,z,r,m):
    # Open loop in the front plane, rather than a filled circle.
    return ring(k,p,(x,0,z),r,.006,m,(math.pi/2,0,0))

def bag(k,title,w,d,h,m,strap=True):
    parts={'body':part('fabric',terminal_state='punctured',settle_on_damage=True,mass_kg=2.)}
    if strap:parts['strap']=part('fabric');parts['body']['detach']=['strap']
    prop(k,title,parts,max(w,h)*1.9,h+.05)
    box(k,'body',(0,0,h/2),(w,d,h),m,min(w,d)*.22)
    box(k,'body',(0,-d*.52,h*.40),(w*.75,.035,h*.43),m,.018)
    for x in (-w*.32,w*.32):
        box(k,'body',(x,-d*.55,h*.56),(.018,.009,h*.54),khaki,.003)
        box(k,'body',(x,-d*.57,h*.53),(.027,.008,.027),dark,.003)
    if strap:
        for x in (-w*.35,w*.35):box(k,'strap',(x,d*.55,h*.53),(.035,.025,h*.85),khaki,.01)
        cylinder(k,'strap',(-w*.22,0,h+.01),(w*.22,0,h+.01),.014,khaki)

k='water_bottle'
prop(k,'Vattenflaska — PET',{'body':part('plastic',terminal_state='punctured'),'cap':part('plastic')},.60,.31)
profile(k,'body',[(.005,0),(.008,.047),(.03,.052),(.20,.052),(.25,.035),(.273,.018),(.29,.018)],blue)
for z in (.055,.075,.095,.16,.18):ring(k,'body',(0,0,z),.052,.002,blue)
cylinder(k,'cap',(0,0,.285),(0,0,.31),.021,white)
label(k,'body','WATER',(-.032,-.053,.12),.016)

k='water_jerrycan'
prop(k,'Vattendunk — plast',{'body':part('plastic',integrity=2,terminal_state='punctured'),'cap':part('plastic')},.95,.44)
box(k,'body',(0,0,.19),(.30,.19,.37),white,.035)
for x in (-.10,.10):box(k,'body',(x,0,.385),(.025,.065,.07),white,.009)
box(k,'body',(0,0,.423),(.22,.065,.024),white,.009)
cylinder(k,'cap',(.09,-.045,.365),(.09,-.045,.405),.033,blue)
label(k,'body','WATER / 10 L',(-.12,-.100,.20),.024)

k='thermos'
prop(k,'Sliten termos',{'body':part(terminal_state='dented'),'lid':part()},.70,.34)
profile(k,'body',[(.005,0),(.008,.048),(.025,.052),(.27,.052),(.285,.045),(.29,.029)],olive)
for z in (.025,.265):ring(k,'body',(0,0,z),.051,.004,steel)
cylinder(k,'lid',(0,0,.285),(0,0,.338),.046,steel)
box(k,'body',(.060,0,.17),(.023,.035,.16),dark,.01)

k='metal_mug'
prop(k,'Plåtmugg',{'body':part(terminal_state='dented'),'handle':part()},.43,.12)
profile(k,'body',[(.004,0),(.004,.05),(.11,.058),(.115,.058),(.115,.054),(.009,.047),(.009,0)],steel)
handle(k,'handle',.077,.064,.037,steel)

k='cook_pot'
prop(k,'Fältkastrull med lock',{'body':part(terminal_state='dented'),'lid':part(),'handle':part()},.85,.24)
profile(k,'body',[(.008,0),(.008,.13),(.18,.15),(.19,.15),(.19,.143),(.018,.123),(.018,0)],steel)
cylinder(k,'lid',(0,0,.19),(0,0,.201),.15,steel)
box(k,'lid',(0,0,.218),(.07,.025,.025),dark,.006)
for x in (-.16,.16):handle(k,'handle',x,.14,.04,dark)

bag('ration_pouch','Matranson — foliepåse',.15,.035,.22,paper,False)
definitions['ration_pouch']['parts']['body'].update(material='paper',effect='paper_tear',terminal_state='torn',mass_kg=.25)
label('ration_pouch','body','RATION',(-.055,-.023,.15),.018)
bag('firstaid_bag','Förbandsväska',.30,.12,.22,fabric)
box('firstaid_bag','body',(0,-.081,.105),(.075,.006,.022),ink,.001)
box('firstaid_bag','body',(0,-.081,.105),(.022,.006,.075),ink,.001)
bag('backpack','Fältryggsäck',.34,.19,.48,fabric)
box('backpack','body',(0,-.10,.44),(.35,.07,.11),khaki,.025)
bag('bedroll','Hopspänd packrulle',.56,.20,.20,khaki,False)
for x in (-.17,.17):
    ring('bedroll','body',(x,0,.10),.108,.012,dark,(0,math.pi/2,0))

k='helmet'
prop(k,'Lös stålhjälm',{'shell':part(terminal_state='dented'),'strap':part('fabric')},.65,.20)
profile(k,'shell',[(.015,.145),(.045,.15),(.10,.13),(.16,.09),(.19,.03),(.194,0)],olive)
ring(k,'shell',(0,0,.02),.145,.006,dark)
cylinder(k,'strap',(-.11,0,.018),(0,-.12,.005),.008,khaki)
cylinder(k,'strap',(0,-.12,.005),(.11,0,.018),.008,khaki)
definitions[k]['parts']['shell']['detach']=['strap']

k='toolbox'
prop(k,'Verktygslåda',{'body':part(integrity=3,fixed=True,terminal_state='dented'),
    'lid':part(),'hammer':part(),'screwdriver':part()},.95,.27)
for x in (-.21,.21):box(k,'body',(x,0,.115),(.016,.22,.20),olive)
for y in (-.105,.105):box(k,'body',(0,y,.115),(.42,.016,.20),olive)
box(k,'body',(0,0,.02),(.42,.22,.022),olive)
box(k,'lid',(0,0,.225),(.46,.25,.032),olive,.007)
handle(k,'lid',0,.265,.045,dark)
cylinder(k,'hammer',(-.14,-.04,.15),(.11,-.04,.15),.012,wood)
box(k,'hammer',(.13,-.04,.15),(.05,.075,.04),steel,.004)
cylinder(k,'screwdriver',(-.13,.04,.12),(.06,.04,.12),.005,steel)
cylinder(k,'screwdriver',(.06,.04,.12),(.15,.04,.12),.012,blue)
definitions[k]['parts']['lid']['detach']=['hammer','screwdriver']

k='battery_box'
prop(k,'Batteri- och laddlåda',{'case':part('plastic',integrity=2,terminal_state='cracked'),
    'lid':part('plastic'),'cable':part()},.80,.25)
box(k,'case',(0,0,.11),(.30,.19,.21),dark,.013)
box(k,'lid',(0,0,.225),(.32,.21,.025),olive,.008)
for x in (-.11,.11):cylinder(k,'lid',(x,0,.238),(x,0,.256),.014,steel)
for i in range(18):
    a=i*math.tau/18;b=(i+1)*math.tau/18
    cylinder(k,'cable',(.11*math.cos(a),.11*math.sin(a),.265),(.11*math.cos(b),.11*math.sin(b),.265),.004,dark,10)
label(k,'case','12 V',(-.05,-.10,.11),.03)

k='work_lamp'
prop(k,'Portabel arbetslampa',{'frame':part(integrity=2,terminal_state='dented'),'lens':part('glass')},.85,.36)
box(k,'frame',(0,0,.21),(.24,.085,.18),olive,.014)
for x in (-.14,.14):cylinder(k,'frame',(x,0,.03),(x,0,.28),.009,steel)
box(k,'frame',(0,0,.02),(.32,.20,.025),dark,.007)
handle(k,'frame',0,.31,.055,dark)
for j in range(2):
    for i in range(4):
        x=-.10+i*.05;z=.14+j*.07
        patch(k,'lens',[(x,-.05,z),(x+.05,-.05,z),(x+.05,-.05,z+.07),(x,-.05,z+.07)],glass)
o=box(k,'lens',(0,-.052,.21),(.17,.004,.10),flame,.001);o['emitter']=True
bpy.ops.object.light_add(type='POINT',location=(0,-.1,.21));o=bpy.context.object;o.parent=groups[k][0]
o['prop_kind']=k;o['prop_part']='lens';o['emitter']=True;o.data.energy=12.;o.data.color=(1.,.69,.27)
definitions[k]['parts']['frame']['detach']=['lens']
definitions[k]['light']=dict(part='lens',requires=['frame','lens'],offset_m=[0,.21,.1],color=[1.,.69,.27],power=12.,radius_m=3.)

k='wood_bucket'
prop(k,'Trähink',{'staves':part('wood'),'handle':part()},.75,.38)
for i in range(12):
    a=i*math.tau/12;b=(i+.93)*math.tau/12
    patch(k,'staves',[(.10*math.cos(a),.10*math.sin(a),.01),(.10*math.cos(b),.10*math.sin(b),.01),(.135*math.cos(b),.135*math.sin(b),.25),(.135*math.cos(a),.135*math.sin(a),.25)],wood)
cylinder(k,'staves',(0,0,.005),(0,0,.012),.10,wood)
for z,r in ((.04,.106),(.21,.129)):ring(k,'handle',(0,0,z),r,.005,steel)
handle(k,'handle',0,.25,.13,steel)

k='plastic_basin'
prop(k,'Sliten plastbalja',{'body':part('plastic',terminal_state='cracked')},.95,.17)
profile(k,'body',[(.008,0),(.008,.17),(.15,.22),(.16,.22),(.16,.21),(.018,.16),(.018,0)],blue)
ring(k,'body',(0,0,.155),.22,.006,white)

k='cardboard_box'
prop(k,'Fuktskadad kartong',{'base':part('paper',fixed=True,terminal_state='collapsed'),
    'front':part('paper',terminal_state='torn'),'flaps':part('paper',terminal_state='torn')},.95,.33)
box(k,'base',(0,0,.01),(.40,.29,.015),paper,.002)
for x in (-.20,.20):box(k,'base',(x,0,.16),(.008,.29,.30),paper,.002)
box(k,'base',(0,.145,.16),(.40,.008,.30),paper,.002)
box(k,'front',(0,-.145,.16),(.40,.008,.30),paper,.002)
for x in (-.10,.10):
    o=box(k,'flaps',(x,0,.315),(.20,.29,.007),paper,.001);o.rotation_euler.y=(-.3 if x<0 else .3)
label(k,'front','SUPPLIES',(-.15,-.151,.18),.028)
definitions[k]['parts']['front']['detach']=['flaps']

k='wire_spool'
prop(k,'Fältkabelrulle',{'drum':part('wood',terminal_state='split'),'wire':part()},.75,.28)
for x in (-.11,.11):cylinder(k,'drum',(x,0,.14),(x+.015,0,.14),.14,wood,32)
cylinder(k,'wire',(-.105,0,.14),(.11,0,.14),.095,dark,40)
for x in np.linspace(-.10,.10,12):ring(k,'wire',(float(x),0,.14),.097,.004,dark,(0,math.pi/2,0))
definitions[k]['parts']['drum']['detach']=['wire']
for k in ('thermos','metal_mug','cook_pot'):
    definitions[k]['fall_together']=True;definitions[k]['parts']['body']['whole_on_break']=True
for k in ('water_bottle','water_jerrycan'):
    definitions[k]['parts']['body']['detach']=['cap']
definitions['wood_bucket']['parts']['staves']['detach']=['handle']
definitions['battery_box']['fall_together']=True
definitions['battery_box']['parts']['case']['whole_on_break']=True

for k in ('firstaid_bag','backpack','helmet'):
    for p,d in definitions[k]['parts'].items():d['layer']=0 if p=='strap' else 2
definitions['toolbox']['parts']['body']['layer']=5
definitions['toolbox']['parts']['lid']['layer']=10
for p in ('hammer','screwdriver'):definitions['toolbox']['parts'][p]['layer']=0

# Consolidate coherent parts, except deliberately separate glass shards/staves.
for index,k in enumerate(KINDS):
    for p,pieces in all_parts[k].items():
        material=definitions[k]['parts'][p]['material']
        if material=='glass' or (k=='wood_bucket' and p=='staves'):continue
        bpy.ops.object.select_all(action='DESELECT')
        for o in pieces:o.hide_set(False);o.select_set(True)
        bpy.context.view_layer.objects.active=pieces[0]
        if len(pieces)>1:bpy.ops.object.join()
        o=pieces[0];all_parts[k][p]=[o]
        if definitions[k]['parts'][p].get('terminal_state'):
            d=o.copy();d.data=o.data.copy();groups[k][1].objects.link(d)
            d.name=k+'.'+p+'.damaged';d['damage_variant']=True
            for v in d.data.vertices:
                if material in ('fabric','paper'):v.co.z*=.73;v.co.x*=1.04
                else:v.co.y+=.018*math.exp(-(v.co.x/.11)**2-(v.co.z/.14)**2)
            if material in ('fabric','paper','plastic'):
                import bmesh
                bm=bmesh.new();bm.from_mesh(d.data)
                bmesh.ops.triangulate(bm,faces=list(bm.faces))
                bmesh.ops.subdivide_edges(bm,edges=list(bm.edges),cuts=2,use_grid_fill=True)
                candidates=[f for f in bm.faces if f.normal.y<-.3]
                candidates.sort(key=lambda f:(f.calc_center_median().x-.035)**2+(f.calc_center_median().z-.025)**2)
                bmesh.ops.delete(bm,geom=candidates[:2],context='FACES');bm.to_mesh(d.data);bm.free()
            d.hide_render=True;d.hide_set(True)
            if k in ('water_bottle','water_jerrycan') and p=='body':
                # Finite water droplets share ordinary gravity; no fluid solver.
                for j in range(6):
                    drop=sphere(k,p,(.045+j*.012,-.07-j*.008,.11-j*.012),(.006,.006,.012),water)
                    drop['damage_variant']=True;drop.hide_render=True;drop.hide_set(True)
    groups[k][0].location=((index%6-2.5)*.85,4.0+(index//6)*.9,0)
scene['prop_definitions']=json.dumps(definitions)
scene.frame_set(1)
(ROOT/'authoring_layout.json').write_text(json.dumps({k:[float(groups[k][0].location.x),float(groups[k][0].location.z),-float(groups[k][0].location.y)] for k in definitions},indent=2))
print('DAILY KIT',len(KINDS),'new;',len(definitions),'total prop types')
