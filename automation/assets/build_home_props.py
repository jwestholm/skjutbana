"""Fifty distinct household props with shared engine parts, authored in Blender."""
import ast
import bpy
import json
import math
import numpy as np
from pathlib import Path
from mathutils import Vector,Euler

ROOT=Path(__file__).resolve().parents[2]/'assets/props/home_rooms';ROOT.mkdir(parents=True,exist_ok=True)
old=bpy.context.scene
if bpy.context.screen.is_animation_playing:bpy.ops.screen.animation_cancel(restore_frame=False)
for previous in bpy.data.scenes:
    if previous.get('asset_root')==str(ROOT):
        previous.name='Previous home props'
        for o in previous.objects:
            if o.get('prop_kind'):o.name='Previous_'+o.name
scene=bpy.data.scenes.new('Home props — fifty objects');bpy.context.window.scene=scene
scene['asset_root']=str(ROOT);scene.render.engine=old.render.engine
scene.render.resolution_x=320;scene.render.resolution_y=320;scene.render.resolution_percentage=100
scene.render.film_transparent=True;scene.render.fps=30;scene.frame_start=1;scene.frame_end=240
scene.world=bpy.data.worlds.new('Home studio');scene.world.use_nodes=True
bg=next(n for n in scene.world.node_tree.nodes if n.type=='BACKGROUND');bg.inputs[0].default_value=(.38,.42,.46,1);bg.inputs[1].default_value=.6
definitions={};groups={};all_parts={}
for filename,names in [('build_trench_props.py',None),('build_trench_expansion.py',{'textured','sphere'}),('build_trench_daily_props.py',{'profile'})]:
    tree=ast.parse(Path(__file__).with_name(filename).read_text())
    exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and (names is None or n.name in names)],type_ignores=[]),filename,'exec'),globals())
white=mat('Home satin ivory',(.78,.77,.70),.38,.05)
wood=textured('Home warm oak',(.43,.26,.12))
dark=mat('Home graphite',(.035,.045,.052),.48,.25)
steel=mat('Home brushed steel',(.48,.52,.54),.35,.8)
blue=mat('Home blue glaze',(.08,.29,.40),.28)
green=mat('Home sage glaze',(.26,.40,.28),.4)
pink=mat('Home terracotta',(.48,.21,.14),.85)
cloth=textured('Home linen weave',(.65,.55,.39),weave=True)
paper=mat('Home cream paper',(.80,.75,.61),.95)
glass=mat('Home cool glass',(.25,.46,.53),.18,.1)
next(n for n in glass.node_tree.nodes if n.type=='BSDF_PRINCIPLED').inputs['Alpha'].default_value=.72
glass_dark=mat('Home broken dark glass',(.07,.13,.15),.3,.15)
mirror=mat('Home silver mirror',(.72,.77,.80),.06,.98)
screen=mat('Home blue screen',(.12,.32,.46),.25,emission=1.2)
warm=mat('Home warm bulb',(.98,.70,.30),.25,emission=3.)
water=mat('Home aquarium water',(.10,.36,.43),.28)
next(n for n in water.node_tree.nodes if n.type=='BSDF_PRINCIPLED').inputs['Alpha'].default_value=.06
water_spill=mat('Home aquarium spill',(.10,.36,.43),.18)
next(n for n in water_spill.node_tree.nodes if n.type=='BSDF_PRINCIPLED').inputs['Alpha'].default_value=.58
clear_glass=mat('Home clear pane',(.45,.66,.72),.10)
next(n for n in clear_glass.node_tree.nodes if n.type=='BSDF_PRINCIPLED').inputs['Alpha'].default_value=.17
gold=mat('Home gold fish',(.83,.46,.08),.4)
fish_gold=mat('Home orange fish',(.65,.17,.01),.45)
leaf=mat('Home leaves',(.15,.32,.10),.8)
scene['home_materials']=json.dumps({name:material.name for name,material in [
    ('Home satin ivory',white),('Home warm oak',wood),('Home graphite',dark),('Home brushed steel',steel),
    ('Home blue glaze',blue),('Home sage glaze',green),('Home terracotta',pink),('Home linen weave',cloth),
    ('Home cream paper',paper),('Home cool glass',glass),('Home broken dark glass',glass_dark),
    ('Home silver mirror',mirror),('Home blue screen',screen),('Home warm bulb',warm),
    ('Home aquarium water',water),('Home aquarium spill',water_spill),('Home clear pane',clear_glass),
    ('Home gold fish',gold),('Home orange fish',fish_gold),('Home leaves',leaf)]})

def P(material='plastic',integrity=1,**kw):
    return dict(material=material,integrity=integrity,detach=[],effect={
        'plastic':'plastic_crack','metal':'metal_dent','wood':'wood_split','glass':'glass_shatter',
        'ceramic':'ceramic_shatter','paper':'paper_tear','fabric':'fabric_detach'}[material],**kw)

def start(k,title,room,height,width,depth,parts,supports=('table','shelf','bench','sill')):
    prop(k,title,parts,max(height,width,depth)*1.9,height)
    definitions[k].update(authoring='home_props.blend',room=room,supports=list(supports),footprint_m=[width,depth])

def text(k,p,value,position,size=.025,material=paper):
    bpy.ops.object.text_add(location=position,rotation=(math.pi/2,0,0));o=bpy.context.object
    o.data.body=value;o.data.size=size;o.data.extrude=.0002;bpy.ops.object.convert(target='MESH')
    return add(bpy.context.object,k,p,material)

def pane(k,p,width,height,y,z,material=glass,nx=3,nz=2):
    for j in range(nz):
        for i in range(nx):
            x0=-width/2+width*i/nx;x1=x0+width/nx;z0=z-height/2+height*j/nz;z1=z0+height/nz
            patch(k,p,[(x0,y,z0),(x1,y,z0),(x1,y,z1),(x0,y,z1)],material)

def ceramic(k,p,rings,material=blue):profile(k,p,rings,material,32)

def frame(k,p,w,h,y,z,material=wood):
    for x in (-w/2,w/2):box(k,p,(x,y,z),(.025,.04,h+.035),material,.003)
    for zz in (z-h/2,z+h/2):box(k,p,(0,y,zz),(w,.04,.025),material,.003)

def handle(k,p,x,z,r=.04,material=dark):ring(k,p,(x,0,z),r,.006,material,(math.pi/2,0,0))

def aquarium_fish(k,position):
    old=list(all_parts[k]['fish']);x,y,z=position
    sphere(k,'fish',position,(.035,.009,.016),fish_gold)
    patch(k,'fish',[(x-.027,y,z),(x-.051,y,z-.018),(x-.051,y,z+.018)],fish_gold)
    sphere(k,'fish',(x+.020,y-.008,z+.005),(.003,.002,.003),dark)
    pieces=all_parts[k]['fish'][len(old):]
    bpy.ops.object.select_all(action='DESELECT')
    for o in pieces:o.select_set(True)
    bpy.context.view_layer.objects.active=pieces[0];bpy.ops.object.join()
    all_parts[k]['fish']=old+[pieces[0]]

def window(k='home_window'):
    # Two real panes, each tiled into six irregular local fracture regions.
    # A projectile removes only its struck region, never all window glass.
    parts={'frame':P('wood',3,fixed=True,terminal_state='split'),'latch':P('metal')}
    names=['glass']+[f'glass_region_{i:02d}' for i in range(1,12)]
    parts.update({name:P('glass',mass_kg=.018) for name in names})
    start(k,'Fönster','hall',.95,.76,.09,parts,('window',))
    frame(k,'frame',.73,.90,0,.475,white);box(k,'frame',(0,0,.475),(.025,.07,.89),white,.003)
    box(k,'latch',(.045,-.063,.47),(.055,.025,.018),steel,.003)
    rng=np.random.default_rng(128)
    for side,(left,right) in enumerate(((-.345,-.015),(.015,.345))):
        seeds=[np.array((left+(col+.5)*(right-left)/2+rng.uniform(-.020,.020),.045+(row+.5)*.86/3+rng.uniform(-.035,.035))) for row in range(3) for col in range(2)]
        for index,seed in enumerate(seeds):
            polygon=[np.array((left,.045)),np.array((right,.045)),np.array((right,.905)),np.array((left,.905))]
            for other in seeds:
                normal=other-seed
                if np.linalg.norm(normal)<1e-8:continue
                middle=(other+seed)/2;clipped=[]
                for a,b in zip(polygon,polygon[1:]+polygon[:1]):
                    da=float((a-middle)@normal);db=float((b-middle)@normal)
                    if da<=1e-9:clipped.append(a)
                    if (da<=0)!=(db<=0):clipped.append(a+(b-a)*da/(da-db))
                polygon=clipped
            center=np.mean(polygon,axis=0);part=names[side*6+index]
            for a,b in zip(polygon,polygon[1:]+polygon[:1]):
                patch(k,part,[(center[0],-.04,center[1]),(a[0],-.04,a[1]),(b[0],-.04,b[1])],clear_glass,thickness=0)

def lamp(k,title,room,tall=False,desk=False):
    h=.65 if tall else .48 if desk else .40
    start(k,title,room,h,.26,.24,{'base':P('metal',2,fixed=True,terminal_state='dented'),
        'shade':P('fabric',terminal_state='torn'),'bulb':P('glass')})
    cylinder(k,'base',(0,0,.005),(0,0,.025),.11,steel)
    top=h-.13
    cylinder(k,'base',(0,0,.025),(.04 if desk else 0,0,top),.012,steel)
    ceramic(k,'shade',[(top-.04,.13),(top+.10,.075)],cloth)
    sphere(k,'bulb',(0,0,top+.025),(.028,.028,.045),warm)
    definitions[k]['parts']['base']['detach']=['shade','bulb']
    for p,layer in [('bulb',0),('base',1),('shade',2)]:definitions[k]['parts'][p]['layer']=layer
    definitions[k]['light']=dict(part='bulb',requires=['base','bulb'],offset_m=[0,top+.025,0],color=[1.,.7,.3],power=12.,radius_m=2.)
    bpy.ops.object.light_add(type='POINT',location=(0,0,top+.025));o=bpy.context.object;o.parent=groups[k][0]
    o['prop_kind']=k;o['prop_part']='bulb';o['emitter']=True;o.data.energy=12.;o.data.color=(1.,.7,.3)

def vessel(k,title,room,shape='vase',material=blue,glass_type=False):
    h={'vase':.38,'pot':.29,'bowl':.16,'glass':.18,'bottle':.34,'cup':.12,'candle':.14}[shape]
    r=.12 if shape in ('bowl','pot') else .075 if shape=='vase' else .045
    parts={'body':P('glass' if glass_type else 'ceramic')}
    if shape=='pot':parts['leaves']=P('fabric');parts['body']['detach']=['leaves']
    start(k,title,room,h,r*2.4,r*2.1,parts)
    if shape=='bottle':rings=[(.003,0),(.004,r),(.22,r),(.27,r*.45),(.33,r*.4),(.34,r*.43)]
    elif shape=='vase':rings=[(.003,0),(.005,r*.6),(.10,r),(.22,r*.8),(.32,r*.4),(.38,r*.5),(.38,r*.42),(.33,r*.32)]
    else:rings=[(.003,0),(.004,r*.72),(h*.9,r),(h,r),(h,r*.92),(.012,r*.65),(.012,0)]
    ceramic(k,'body',rings,glass if glass_type else material)
    if shape=='pot':
        cylinder(k,'leaves',(0,0,h*.5),(0,0,h+.16),.008,leaf)
        for side in (-1,1):
            for z in (h-.04,h+.04,h+.11):
                o=sphere(k,'leaves',(side*.055,0,z),(.07,.025,.015),leaf);o.rotation_euler.y=side*.4
        definitions[k]['height_m']=h+.18;definitions[k]['span_m']=.9
    if shape=='candle':cylinder(k,'body',(0,0,h*.3),(0,0,h*.75),r*.72,paper)

# Vardagsrum: ten individually different objects.
k='home_tv';start(k,'TV','living',.72,1.0,.20,{'case':P('plastic',3,fixed=True,terminal_state='cracked'),'screen':P('glass'),'stand':P('metal')},('tv_bench','bench'))
box(k,'case',(0,0,.43),(1.,.07,.56),dark,.014);pane(k,'screen',.94,.49,-.041,.43,screen,4,3)
for x in (-.30,.30):
    cylinder(k,'stand',(x,0,.16),(x,-.06,.025),.013,steel)
    box(k,'stand',(x,-.07,.015),(.13,.16,.018),dark)
definitions[k]['parts']['case']['detach']=['screen','stand']
definitions[k]['light']=dict(part='screen',requires=['case','screen'],offset_m=[0,.43,.05],color=[.25,.55,1.],power=3.,radius_m=1.)
k='home_aquarium';start(k,'Akvarium','living',.43,.65,.30,{'base':P('plastic',3,fixed=True,terminal_state='cracked'),'glass':P('glass',shard_cluster_size=1),'fish':P('plastic',selectable=False,animation='swim',debris_motion='fish_flop'),'water':P('plastic',selectable=False,debris_motion='water_drop')},('table','bench','tv_bench'))
box(k,'base',(0,0,.025),(.65,.30,.05),dark)
for row in range(2):
    z0=.065+row*.17;z1=z0+.17
    for col in range(4):
        x0=-.305+col*.1525;x1=x0+.1525
        patch(k,'glass',[(x0,-.145,z0),(x1,-.145,z0),(x1,-.145,z1)],clear_glass,thickness=0)
        patch(k,'glass',[(x0,-.145,z0),(x1,-.145,z1),(x0,-.145,z1)],clear_glass,thickness=0)
    for x in (-.305,.305):
        patch(k,'glass',[(x,-.14,z0),(x,.14,z0),(x,.14,z1)],clear_glass,thickness=0)
        patch(k,'glass',[(x,-.14,z0),(x,.14,z1),(x,-.14,z1)],clear_glass,thickness=0)
for i in range(3):
    aquarium_fish(k,(-.18+i*.18,-.07,.13+i*.055))
box(k,'water',(0,.0,.20),(.60,.27,.29),water,.002)
for i in range(12):
    drop=sphere(k,'water',(-.22+(i%4)*.145,-.07,.10+(i//4)*.10),(.020,.015,.025),water_spill)
    drop['damage_variant']=True;drop.hide_render=True;drop.hide_set(True)
    all_parts[k]['water'].remove(drop)
definitions[k]['parts']['glass']['detach']=['fish','water']
for k,title in [('home_painting','Inramad tavla'),('home_picture_frame','Fotografiram')]:
    w,h=(.62,.46) if k=='home_painting' else (.24,.29)
    start(k,title,'living',h,w,.06,{'frame':P('wood',2,fixed=k=='home_painting',terminal_state='split'),'art':P('paper',terminal_state='torn'),'glass':P('glass')},('wall',) if k=='home_painting' else ('shelf','table','bench'))
    frame(k,'frame',w,h-.04,0,h/2)
    box(k,'art',(0,.005,h/2),(w-.02,.008,h-.05),blue,.001)
    for i in range(3):sphere(k,'art',((i-1)*w*.2,-.005,h*.45),(.07,.004,.04),green if i%2 else pink)
    pane(k,'glass',w-.03,h-.065,-.026,h/2,clear_glass)
    definitions[k]['parts']['frame']['detach']=['art','glass']
vessel('home_vase','Keramikvas','living')
vessel('home_flower_pot','Blomkruka','living','pot',pink)
lamp('home_table_lamp','Bordslampa','living',True)
k='home_wall_clock';start(k,'Väggklocka','living',.38,.38,.06,{'frame':P('wood',2,fixed=True,terminal_state='split'),'face':P('glass')},('wall',))
cylinder(k,'frame',(0,.025,.19),(0,-.025,.19),.19,wood,40)
cylinder(k,'frame',(0,-.027,.19),(0,-.03,.19),.165,paper,40)
for i in range(12):
    a=i*math.tau/12;box(k,'frame',(.14*math.sin(a),-.034,.19+.14*math.cos(a)),(.008,.006,.015),dark,.001)
box(k,'frame',(.025,-.04,.22),(.012,.005,.10),dark,.001)
box(k,'frame',(.04,-.04,.19),(.095,.005,.009),dark,.001)
for i in range(12):
    a=i*math.tau/12;b=(i+1)*math.tau/12
    patch(k,'face',[(0,-.043,.19),(.16*math.cos(a),-.043,.19+.16*math.sin(a)),(.16*math.cos(b),-.043,.19+.16*math.sin(b))],clear_glass)
k='home_floor_speaker';start(k,'Golvhögtalare','living',.85,.25,.28,{'case':P('wood',2,fixed=True,terminal_state='split'),'cones':P('paper',terminal_state='torn')},('floor',))
box(k,'case',(0,0,.425),(.25,.28,.85),wood,.008)
box(k,'cones',(0,-.146,.425),(.22,.009,.78),dark,.003)
for z,r in ((.20,.085),(.48,.085),(.72,.045)):cylinder(k,'cones',(0,-.145,z),(0,-.16,z),r,dark,32)
vessel('home_glass_bowl','Glasskål','living','bowl',glass,True)

# Kök: ten appliances and smaller tableware.
k='home_fridge';start(k,'Kylskåp','kitchen',1.82,.64,.62,{'case':P('metal',5,fixed=True,terminal_state='dented'),'upper_door':P('metal',2,terminal_state='dented'),'lower_door':P('metal',2,terminal_state='dented')},('floor',))
for x in (-.31,.31):box(k,'case',(x,0,.91),(.025,.60,1.78),white,.009)
box(k,'case',(0,.29,.91),(.62,.025,1.78),white)
for z in (.04,.72,1.77):box(k,'case',(0,0,z),(.61,.59,.035),white)
for z in (.35,.95,1.3):box(k,'case',(0,.015,z),(.59,.51,.012),steel,.002)
for p,z,h in [('upper_door',1.26,1.03),('lower_door',.375,.67)]:
    box(k,p,(0,-.315,z),(.62,.055,h),white,.012)
    box(k,p,(-.245,-.36,z+.15),(.025,.035,.24),steel,.006)
for k,title,w,h in [('home_microwave','Mikrovågsugn',.50,.31),('home_printer','Skrivare',.45,.29)]:
    room='kitchen' if 'micro' in k else 'study'
    start(k,title,room,h,w,.34,{'case':P('plastic',3,fixed=True,terminal_state='cracked'),'door':P('plastic',terminal_state='cracked'),'panel':P('glass')})
    box(k,'case',(0,0,h/2),(w,.34,h),white,.015)
    box(k,'door',(-w*.10,-.183,h*.5),(w*.66,.018,h*.74),dark,.008)
    pane(k,'panel',w*.52,h*.50,-.196,h*.50,glass)
    for z in (.08,.15,.22):cylinder(k,'case',(w*.37,-.18,z),(w*.37,-.19,z),.012,dark)
    if 'printer' in k:box(k,'door',(0,-.24,.045),(.32,.20,.012),white);box(k,'case',(0,.10,.30),(.30,.15,.008),paper,.001)
    definitions[k]['parts']['door']['detach']=['panel']
k='home_toaster';start(k,'Brödrost','kitchen',.23,.28,.17,{'body':P('metal',terminal_state='dented',whole_on_break=True),'toast':P('paper',terminal_state='torn')})
box(k,'body',(0,0,.10),(.28,.17,.20),steel,.027)
for y in (-.043,.043):box(k,'body',(0,y,.202),(.20,.022,.006),dark,.003)
box(k,'toast',(0,-.04,.21),(.16,.017,.06),wood,.015);definitions[k]['fall_together']=True
k='home_kettle';start(k,'Vattenkokare','kitchen',.29,.26,.20,{'body':P('metal',terminal_state='dented',whole_on_break=True),'lid':P('plastic')})
ceramic(k,'body',[(.005,0),(.01,.09),(.20,.10),(.25,.06)],steel)
handle(k,'body',.13,.16,.075);cylinder(k,'body',(-.07,0,.17),(-.145,0,.23),.025,steel)
cylinder(k,'lid',(0,0,.25),(0,0,.275),.063,dark);definitions[k]['fall_together']=True
k='home_coffee_maker';start(k,'Kaffebryggare','kitchen',.39,.27,.22,{'body':P('plastic',2,fixed=True,terminal_state='cracked'),'jug':P('glass')})
box(k,'body',(.085,.055,.20),(.075,.16,.36),dark,.01)
box(k,'body',(0,0,.035),(.25,.22,.05),dark,.008);box(k,'body',(0,0,.34),(.25,.22,.09),dark,.01)
ceramic(k,'jug',[(.07,0),(.07,.085),(.22,.09),(.26,.06),(.27,.05)],glass);handle(k,'jug',-.12,.18,.04)
k='home_blender';start(k,'Köksmixer','kitchen',.43,.19,.19,{'base':P('plastic',2,fixed=True,terminal_state='cracked'),'jug':P('glass'),'lid':P('plastic')})
box(k,'base',(0,0,.07),(.19,.19,.14),white,.025)
ceramic(k,'jug',[(.14,.045),(.36,.08),(.39,.08),(.39,.07),(.16,.035)],glass)
cylinder(k,'lid',(0,0,.39),(0,0,.415),.084,dark);definitions[k]['parts']['jug']['detach']=['lid']
vessel('home_plate','Keramiktallrik','kitchen','bowl',white);definitions['home_plate']['height_m']=.06
for o in all_parts['home_plate']['body']:
    o.scale.z=.35;bpy.context.view_layer.objects.active=o;o.select_set(True)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.select_set(False)
vessel('home_drinking_glass','Dricksglas','kitchen','glass',glass,True)
vessel('home_wine_bottle','Vinflaska','kitchen','bottle',glass,True)
vessel('home_fruit_bowl','Fruktskål','kitchen','bowl',pink)
for i in range(3):sphere('home_fruit_bowl','body',((i-1)*.055,0,.15),(.045,.04,.04),gold if i%2 else green)
definitions['home_fruit_bowl']['height_m']=.20

# Badrum: eight different items.
for k,title,w,h in [('home_mirror','Badrumsspegel',.48,.65),('home_medicine_cabinet','Badrumsskåp',.46,.56)]:
    start(k,title,'bathroom',h,w,.16,{'frame':P('wood',3,fixed=True,terminal_state='split'),'mirror':P('glass')},('wall',))
    box(k,'frame',(0,.04,h/2),(w,.12,h),white,.008)
    frame(k,'frame',w-.03,h-.04,-.04,h/2,white);pane(k,'mirror',w-.06,h-.07,-.069,h/2,mirror,3,3)
k='home_soap_dispenser';start(k,'Tvålpump','bathroom',.23,.09,.09,{'body':P('ceramic'),'pump':P('plastic')})
ceramic(k,'body',[(.005,0),(.005,.043),(.14,.045),(.17,.022)],white)
cylinder(k,'pump',(0,0,.17),(0,0,.21),.012,dark);box(k,'pump',(.025,0,.213),(.07,.022,.015),steel,.004)
definitions[k]['parts']['body']['detach']=['pump']
vessel('home_toothbrush_cup','Tandborstmugg','bathroom','cup',blue)
for x in (-.018,.018):cylinder('home_toothbrush_cup','body',(x,0,.08),(x,0,.22),.004,white)
definitions['home_toothbrush_cup']['height_m']=.23
k='home_perfume_bottle';start(k,'Parfymflaska','bathroom',.14,.07,.045,{'body':P('glass'),'cap':P('plastic')})
box(k,'body',(0,0,.055),(.07,.045,.10),glass,.008)
cylinder(k,'cap',(0,0,.105),(0,0,.135),.018,steel)
definitions[k]['parts']['body']['detach']=['cap']
k='home_bathroom_scale';start(k,'Badrumsvåg','bathroom',.045,.30,.30,{'body':P('plastic',terminal_state='cracked'),'glass':P('glass')},('floor',))
box(k,'body',(0,0,.018),(.30,.30,.03),dark,.01);box(k,'glass',(0,0,.037),(.29,.29,.006),glass,.003)
k='home_hair_dryer';start(k,'Hårfön','bathroom',.27,.23,.10,{'body':P('plastic',terminal_state='cracked')})
cylinder(k,'body',(-.12,0,.20),(.10,0,.20),.052,blue)
box(k,'body',(.03,0,.10),(.055,.055,.17),blue,.012)
k='home_tissue_box';start(k,'Näsduksask','bathroom',.15,.23,.13,{'box':P('paper',terminal_state='torn'),'tissue':P('paper',terminal_state='torn')})
box(k,'box',(0,0,.05),(.23,.13,.10),cloth,.008)
patch(k,'tissue',[(-.045,0,.10),(-.028,.015,.17),(.035,.02,.165),(.05,0,.10)],paper)
definitions[k]['parts']['box']['detach']=['tissue']

# Sovrum: seven objects.
lamp('home_bedside_lamp','Sänglampa','bedroom')
k='home_alarm_clock';start(k,'Väckarklocka','bedroom',.13,.20,.07,{'body':P('plastic',2,fixed=True,terminal_state='cracked'),'screen':P('glass')})
box(k,'body',(0,0,.065),(.20,.07,.13),dark,.012);pane(k,'screen',.17,.08,-.041,.07,screen)
definitions[k]['light']=dict(part='screen',requires=['body','screen'],offset_m=[0,.07,.05],color=[.3,.8,.7],power=2.,radius_m=.5)
for k,title,room,w,h,d in [('home_wardrobe','Garderob','bedroom',.95,1.85,.55),('home_bedside_drawer','Nattduksbord','bedroom',.43,.52,.38),('home_shoe_rack','Skoskåp','hall',.75,.65,.30)]:
    start(k,title,room,h,w,d,{'case':P('wood',4,fixed=True,terminal_state='split'),'door_left':P('wood',2),'door_right':P('wood',2)},('floor',))
    for x in (-w/2,w/2):box(k,'case',(x,0,h/2),(.02,d,h),wood,.006)
    box(k,'case',(0,d/2,h/2),(w,.02,h),wood,.004)
    for z in (.015,h-.015):box(k,'case',(0,0,z),(w,d,.03),wood,.004)
    box(k,'case',(0,0,h*.45),(w,d*.94,.015),wood,.003)
    for p,x in [('door_left',-w*.25),('door_right',w*.25)]:
        box(k,p,(x,-d/2-.012,h*.51),(w*.48,.028,h*.92),white,.006)
        box(k,p,(x*.25,-d/2-.035,h*.54),(.018,.02,h*.13),steel,.004)
k='home_jewelry_box';start(k,'Smyckeskrin','bedroom',.14,.25,.17,{'body':P('wood',2,fixed=True,terminal_state='split'),'lid':P('wood')})
box(k,'body',(0,0,.06),(.25,.17,.12),wood,.006);box(k,'lid',(0,0,.13),(.26,.18,.018),wood,.005)
for k,title,room,material in [('home_clothes_basket','Klädkorg','bedroom',cloth),('home_laundry_basket','Tvättkorg','utility',white)]:
    start(k,title,room,.47,.36,.31,{'body':P('plastic',terminal_state='cracked')},('floor',))
    ceramic(k,'body',[(.005,0),(.005,.13),(.44,.18),(.46,.18),(.46,.168),(.02,.12),(.02,0)],material)
    for z in np.linspace(.05,.42,8):ring(k,'body',(0,0,float(z)),.13+.05*float(z)/.44,.004,dark)
vessel('home_candle','Ljushållare','bedroom','candle',white)

# Arbetsrum: printer is authored above, seven more makes eight.
k='home_monitor';start(k,'Datorskärm','study',.48,.54,.19,{'case':P('plastic',2,fixed=True,terminal_state='cracked'),'screen':P('glass'),'stand':P('metal')},('table','bench'))
box(k,'case',(0,0,.31),(.54,.045,.33),dark,.01);pane(k,'screen',.50,.29,-.029,.31,screen,4,2)
cylinder(k,'stand',(0,0,.02),(0,0,.17),.025,steel);box(k,'stand',(0,0,.013),(.25,.19,.015),dark)
definitions[k]['parts']['case']['detach']=['screen','stand'];definitions[k]['light']=dict(part='screen',requires=['case','screen'],offset_m=[0,.31,.04],color=[.25,.5,1.],power=3.,radius_m=.8)
k='home_laptop';start(k,'Bärbar dator','study',.25,.35,.25,{'base':P('metal',2,fixed=True,terminal_state='dented'),'screen':P('glass'),'lid':P('plastic')})
box(k,'base',(0,0,.015),(.35,.25,.025),steel,.007);box(k,'base',(0,.015,.03),(.30,.13,.004),dark,.002)
box(k,'lid',(0,.105,.14),(.35,.015,.23),dark,.006);pane(k,'screen',.32,.20,.095,.14,screen)
definitions[k]['parts']['base']['detach']=['lid','screen'];definitions[k]['light']=dict(part='screen',requires=['base','screen'],offset_m=[0,.14,-.10],color=[.3,.5,.8],power=2.,radius_m=.6)
k='home_desk_speaker';start(k,'Skrivbordshögtalare','study',.23,.12,.12,{'case':P('plastic',terminal_state='cracked'),'cone':P('paper',terminal_state='torn')})
box(k,'case',(0,0,.115),(.12,.12,.23),dark,.008)
box(k,'cone',(0,-.063,.115),(.105,.008,.21),dark,.002)
for z in (.075,.17):cylinder(k,'cone',(0,-.062,z),(0,-.07,z),.043,steel)
definitions[k]['parts']['case']['detach']=['cone']
lamp('home_desk_lamp','Skrivbordslampa','study',desk=True)
k='home_book_stack';start(k,'Boktrave','study',.21,.27,.19,{p:P('paper',terminal_state='torn') for p in ('bottom','middle','top')})
for i,p in enumerate(('bottom','middle','top')):
    box(k,p,(0,0,.025+i*.065),(.26-i*.015,.18,.05),paper,.002)
    for z in (.001+i*.065,.05+i*.065):box(k,p,(0,0,z),(.27-i*.015,.19,.004),(blue,green,pink)[i],.001)
definitions[k]['parts']['bottom']['detach']=['middle','top'];definitions[k]['parts']['middle']['detach']=['top']
k='home_desk_organizer';start(k,'Pennställ','study',.18,.19,.12,{'cup':P('plastic',terminal_state='cracked'),'pencils':P('wood')})
box(k,'cup',(0,0,.055),(.19,.12,.11),blue,.008)
for i in range(5):cylinder(k,'pencils',(-.06+i*.03,0,.04),(-.06+i*.03,.01,.18),.004,(wood,pink,green)[i%3])
definitions[k]['parts']['cup']['detach']=['pencils']
k='home_globe';start(k,'Jordglob','study',.37,.28,.22,{'stand':P('metal',2,fixed=True,terminal_state='dented'),'globe':P('plastic',terminal_state='cracked')})
cylinder(k,'stand',(0,0,.005),(0,0,.025),.10,steel);cylinder(k,'stand',(0,0,.02),(0,0,.20),.012,steel)
sphere(k,'globe',(0,0,.235),(.13,.13,.13),blue)
for j in range(5):sphere(k,'globe',(.10*math.cos(j*1.3),-.07,.23+.075*math.sin(j)),(.045,.03,.035),green)

# Hall/tvätt: shoe rack and laundry basket above, five more makes seven.
window()
k='home_radiator';start(k,'Element','hall',.62,.75,.12,{'body':P('metal',4,fixed=True,terminal_state='dented'),'valve':P('plastic')},('floor','wall'))
for x in np.linspace(-.35,.35,12):box(k,'body',(float(x),0,.31),(.045,.12,.58),white,.012)
for z in (.08,.54):cylinder(k,'body',(-.37,0,z),(.37,0,z),.022,steel)
cylinder(k,'valve',(.37,0,.54),(.43,0,.54),.027,white)
k='home_vacuum';start(k,'Dammsugare','utility',.55,.44,.30,{'body':P('plastic',2,terminal_state='cracked',whole_on_break=True),'nozzle':P('plastic')},('floor',))
box(k,'body',(0,0,.16),(.39,.28,.24),blue,.055)
for x in (-.19,.19):cylinder(k,'body',(x-.018,0,.10),(x+.018,0,.10),.09,dark)
cylinder(k,'body',(0,-.10,.21),(0,-.12,.48),.024,dark);cylinder(k,'nozzle',(0,-.12,.48),(.22,-.12,.04),.015,steel)
box(k,'nozzle',(.22,-.12,.025),(.18,.10,.035),dark);definitions[k]['fall_together']=True
k='home_umbrella_stand';start(k,'Paraplyställ','hall',.70,.26,.26,{'pot':P('ceramic'),'umbrellas':P('fabric',terminal_state='torn')},('floor',))
ceramic(k,'pot',[(.005,0),(.005,.10),(.35,.12),(.37,.12),(.37,.11),(.02,.09),(.02,0)],pink)
for x in (-.055,.045):
    cylinder(k,'umbrellas',(x,0,.10),(x,0,.65),.008,steel)
    cylinder(k,'umbrellas',(x,0,.36),(x,0,.57),.027,dark)
    ring(k,'umbrellas',(x+.02,0,.66),.023,.005,dark,(math.pi/2,0,0))
definitions[k]['parts']['pot']['detach']=['umbrellas']
k='home_storage_tote';start(k,'Förvaringslåda','utility',.35,.51,.35,{'body':P('plastic',terminal_state='cracked',whole_on_break=True),'lid':P('plastic')},('floor','shelf'))
box(k,'body',(0,0,.16),(.50,.34,.31),blue,.025);box(k,'lid',(0,0,.33),(.52,.36,.025),white,.008);definitions[k]['fall_together']=True

assert len(definitions)==50,(len(definitions),list(definitions))
for k in ('home_tv','home_monitor'):
    definitions[k]['fall_together']=True
    definitions[k]['parts']['case'].pop('fixed',None)
    definitions[k]['parts']['case']['whole_on_break']=True

def fracture(o,k,p):
    """Separate actual surface sectors, retaining UV/material layers."""
    import bmesh
    me=o.data;points=np.array([v.co[:] for v in me.vertices]);lo=points[:,2].min();height=max(.001,float(np.ptp(points[:,2])))
    groups_faces={}
    for f in me.polygons:
        center=sum((me.vertices[i].co for i in f.vertices),Vector())/len(f.vertices)
        sector=int((math.atan2(center.y,center.x)+math.pi)/math.tau*6)%6
        band=min(1,int((center.z-lo)/height*2));groups_faces.setdefault((sector,band),[]).append(f.index)
    result=[]
    for key,indices in groups_faces.items():
        bm=bmesh.new();bm.from_mesh(me);bm.faces.ensure_lookup_table();keep=set(indices)
        bmesh.ops.delete(bm,geom=[f for f in bm.faces if f.index not in keep],context='FACES')
        new=me.copy();bm.to_mesh(new);bm.free();piece=o.copy();piece.data=new;groups[k][1].objects.link(piece)
        piece.name=f'{k}.{p}.shard_{len(result):02d}';result.append(piece)
    bpy.data.objects.remove(o,do_unlink=True);return result

for i,(k,spec) in enumerate(definitions.items()):
    for p,pieces in all_parts[k].items():
        material=spec['parts'][p]['material']
        if p in ('fish','water','umbrellas','pencils'):continue
        if material in ('glass','ceramic'):
            split=[]
            for o in list(pieces):
                if len(o.data.polygons)>24:split.extend(fracture(o,k,p))
                else:split.append(o)
            all_parts[k][p]=split
            # Broken emissive screens/bulbs are dark physical shards.
            if any(any(n.type=='BSDF_PRINCIPLED' and n.inputs['Emission Strength'].default_value>0 for n in m.node_tree.nodes) for o in split for m in o.data.materials):
                for o in split:
                    d=o.copy();d.data=o.data.copy();groups[k][1].objects.link(d);d.name=o.name+'.damaged'
                    d['damage_variant']=True;d.data.materials.clear();d.data.materials.append(glass_dark);d.hide_render=True;d.hide_set(True)
            continue
        bpy.ops.object.select_all(action='DESELECT')
        for o in pieces:o.select_set(True)
        bpy.context.view_layer.objects.active=pieces[0]
        if len(pieces)>1:bpy.ops.object.join()
        o=pieces[0];all_parts[k][p]=[o]
        if spec['parts'][p].get('terminal_state'):
            d=o.copy();d.data=o.data.copy();groups[k][1].objects.link(d);d.name=k+'.'+p+'.damaged';d['damage_variant']=True
            for v in d.data.vertices:
                if material in ('paper','fabric'):v.co.z*=.78
                else:v.co.y+=.025*math.exp(-(v.co.x/.18)**2-(v.co.z/.22)**2)
            d.hide_render=True;d.hide_set(True)
    groups[k][0].location=((i%10-4.5)*1.4,(i//10)*2.0,0.)
scene['prop_definitions']=json.dumps(definitions)
(ROOT/'authoring_layout.json').write_text(json.dumps({k:[float(v[0].location.x),0.,-float(v[0].location.y)] for k,v in groups.items()},indent=2))
bpy.ops.object.camera_add(location=(1.3,-2,1.15));scene.camera=bpy.context.object;scene.camera.data.type='ORTHO';scene.camera.data.ortho_scale=2.
for pos,power,size in [((1,-3,5),900,5),((-4,-1,3),650,4),((0,5,5),800,5)]:
    bpy.ops.object.light_add(type='AREA',location=pos);o=bpy.context.object;o.data.energy=power;o.data.shape='DISK';o.data.size=size
    o.rotation_euler=(Vector((0,0,.5))-o.location).to_track_quat('-Z','Y').to_euler()
print('HOME PROPS',len(definitions),'distinct objects;',sum(len(v['parts']) for v in definitions.values()),'parts')
