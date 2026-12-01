"""Fifty additional household objects; append to the first fifty in Blender."""
import ast
import bpy
import json
import math
import numpy as np
from pathlib import Path
from mathutils import Vector,Euler

scene=bpy.context.scene;ROOT=Path(scene['asset_root']);definitions=json.loads(scene['prop_definitions'])
groups={};all_parts={}
for k,spec in definitions.items():
    root=bpy.data.objects[k];groups[k]=(root,root.users_collection[0]);all_parts[k]={p:[] for p in spec['parts']}
    for o in scene.objects:
        if o.type=='MESH' and o.get('prop_kind')==k:all_parts[k][o['prop_part']].append(o)
material_names=json.loads(scene.get('home_materials','{}'))
def home_mat(name):return bpy.data.materials[material_names.get(name,name)]
white=home_mat('Home satin ivory');wood=home_mat('Home warm oak');dark=home_mat('Home graphite')
steel=home_mat('Home brushed steel');blue=home_mat('Home blue glaze');green=home_mat('Home sage glaze')
pink=home_mat('Home terracotta');cloth=home_mat('Home linen weave');paper=home_mat('Home cream paper')
glass=home_mat('Home cool glass');glass_dark=home_mat('Home broken dark glass');screen=home_mat('Home blue screen')
warm=home_mat('Home warm bulb');gold=home_mat('Home gold fish');leaf=home_mat('Home leaves')
for filename,names in [('build_trench_props.py',None),('build_trench_expansion.py',{'textured','sphere'}),('build_trench_daily_props.py',{'profile'}),('build_home_props.py',None)]:
    tree=ast.parse(Path(__file__).with_name(filename).read_text())
    exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and (names is None or n.name in names)],type_ignores=[]),filename,'exec'),globals())
before=set(definitions)

# Ten living-room objects, distinct from the first pack.
k='home_vintage_radio';start(k,'Bordsradio','living',.24,.37,.16,{'body':P('wood',2,fixed=True,terminal_state='split'),'grille':P('fabric',terminal_state='torn'),'tuner':P('glass')})
box(k,'body',(0,0,.12),(.37,.16,.24),wood,.022)
box(k,'grille',(-.05,-.086,.12),(.23,.012,.17),cloth,.012)
pane(k,'tuner',.06,.10,-.089,.16,warm,1,2)
for z in (.055,.10):cylinder(k,'body',(.13,-.09,z),(.13,-.11,z),.018,steel)
definitions[k]['light']=dict(part='tuner',requires=['body','tuner'],offset_m=[.13,.16,.10],color=[1.,.7,.3],power=2.,radius_m=.5)
k='home_game_console';start(k,'Spelkonsol','living',.07,.31,.24,{'body':P('plastic',terminal_state='cracked')},('tv_bench','shelf','bench','table'))
box(k,'body',(0,0,.035),(.31,.24,.07),white,.014)
for x in np.linspace(-.11,.11,10):box(k,'body',(float(x),-.03,.072),(.008,.13,.003),dark,.001)
box(k,'body',(.10,-.125,.04),(.025,.004,.008),green,.001)
k='home_remote';start(k,'Fjärrkontroll','living',.025,.055,.19,{'body':P('plastic',terminal_state='cracked')})
box(k,'body',(0,0,.0125),(.055,.19,.025),dark,.012)
for j in range(5):
    for i in range(3):box(k,'body',((i-1)*.015,(j-2)*.029,.027),(.010,.018,.004),white if j else pink,.002)
k='home_small_bookshelf';start(k,'Liten bokhylla','living',1.10,.78,.27,{'frame':P('wood',3,fixed=True,terminal_state='split'),**{f'book{i}':P('paper',terminal_state='torn') for i in range(3)}},('floor',))
for x in (-.38,.38):box(k,'frame',(x,0,.55),(.025,.27,1.1),wood,.004)
for z in (.02,.38,.74,1.08):box(k,'frame',(0,0,z),(.78,.27,.025),wood,.004)
for i in range(3):
    box(k,'book'+str(i),((i-1)*.20,0,.53),(.14,.20,.27),paper,.003)
    box(k,'book'+str(i),((i-1)*.20,-.11,.53),(.14,.015,.28),(blue,green,pink)[i],.002)
definitions[k]['parts']['frame']['detach']=[f'book{i}' for i in range(3)]
k='home_glass_carafe';start(k,'Glaskaraff','living',.30,.16,.14,{'body':P('glass')})
ceramic(k,'body',[(.005,0),(.005,.07),(.13,.075),(.22,.035),(.29,.045),(.30,.055),(.30,.048),(.25,.028)],glass)
k='home_ceramic_pitcher';start(k,'Keramikkanna','living',.28,.24,.17,{'body':P('ceramic')})
ceramic(k,'body',[(.004,0),(.005,.065),(.16,.085),(.26,.07),(.28,.075),(.28,.066),(.02,.055)],white)
handle(k,'body',.115,.17,.07,white)
k='home_decor_lantern';start(k,'Dekorationslykta','living',.34,.20,.19,{'frame':P('metal',2,fixed=True,terminal_state='dented'),'glass':P('glass'),'candle':P('glass')})
for z in (.02,.27):box(k,'frame',(0,0,z),(.20,.19,.025),steel,.005)
for x in (-.09,.09):
    for y in (-.085,.085):cylinder(k,'frame',(x,y,.02),(x,y,.27),.005,steel)
pane(k,'glass',.17,.22,-.085,.145,glass,2,2)
cylinder(k,'candle',(0,0,.03),(0,0,.15),.035,warm)
handle(k,'frame',0,.30,.035,steel)
definitions[k]['parts']['frame']['detach']=['glass','candle'];definitions[k]['light']=dict(part='candle',requires=['frame','candle'],offset_m=[0,.15,0],color=[1.,.7,.3],power=6.,radius_m=1.)
k='home_record_player';start(k,'Skivspelare','living',.17,.40,.32,{'body':P('wood',2,fixed=True,terminal_state='split'),'lid':P('glass'),'record':P('plastic'),'arm':P('metal')},('table','bench','tv_bench'))
box(k,'body',(0,0,.045),(.40,.32,.09),wood,.009)
cylinder(k,'record',(-.035,0,.093),(-.035,0,.101),.125,dark,48)
for r in (.04,.07,.10,.12):ring(k,'record',(-.035,0,.102),r,.0008,steel)
cylinder(k,'arm',(.15,.08,.11),(.09,-.09,.11),.005,steel)
box(k,'arm',(.09,-.10,.11),(.025,.045,.016),dark,.002)
o=box(k,'lid',(0,.15-.155*math.cos(1.1),.10+.155*math.sin(1.1)),(.39,.31,.005),glass,.002)
o.rotation_euler.x=-1.1
k='home_cd_rack';start(k,'CD-ställ','living',.36,.19,.13,{'frame':P('metal',2,fixed=True,terminal_state='dented'),**{f'disc{i}':P('plastic',terminal_state='cracked') for i in range(5)}})
for x in (-.085,.085):box(k,'frame',(x,0,.18),(.012,.13,.36),steel,.003)
for i in range(5):
    z=.045+i*.06;box(k,'frame',(0,0,z),(.18,.13,.006),steel,.001)
    box(k,'disc'+str(i),(0,-.01,z+.012),(.15,.12,.012),(blue,green,white,pink,paper)[i],.002)
definitions[k]['parts']['frame']['detach']=[f'disc{i}' for i in range(5)]
k='home_ceramic_figurine';start(k,'Porslinsfigur — katt','living',.23,.14,.12,{'body':P('ceramic')})
sphere(k,'body',(0,0,.10),(.055,.045,.09),white);sphere(k,'body',(0,0,.19),(.047,.041,.04),white)
for x in (-.028,.028):
    bpy.ops.mesh.primitive_cone_add(vertices=16,radius1=.019,radius2=0,depth=.04,location=(x,0,.224));add(bpy.context.object,k,'body',white)
    sphere(k,'body',(x,-.039,.195),(.006,.004,.008),dark)
ring(k,'body',(.045,.005,.05),.035,.012,white,(math.pi/2,0,0))

# Ten more kitchen objects.
k='home_stand_mixer';start(k,'Köksassistent','kitchen',.37,.35,.24,{'body':P('plastic',3,fixed=True,terminal_state='cracked'),'bowl':P('metal',terminal_state='dented'),'beater':P('metal')})
box(k,'body',(0,0,.025),(.35,.24,.05),white,.015)
box(k,'body',(.125,0,.20),(.08,.18,.34),white,.018)
box(k,'body',(0,0,.33),(.34,.16,.08),white,.025)
ceramic(k,'bowl',[(.055,0),(.06,.08),(.20,.11),(.21,.11),(.21,.102),(.07,.07)],steel)
cylinder(k,'beater',(-.06,0,.17),(-.06,0,.30),.005,steel)
ring(k,'beater',(-.06,0,.19),.035,.003,steel,(math.pi/2,0,0))
definitions[k]['parts']['body']['detach']=['bowl','beater']
k='home_rice_cooker';start(k,'Riskokare','kitchen',.28,.30,.27,{'body':P('metal',terminal_state='dented',whole_on_break=True),'lid':P('plastic')})
ceramic(k,'body',[(.005,0),(.01,.12),(.20,.14),(.23,.13)],white)
cylinder(k,'lid',(0,0,.23),(0,0,.25),.135,steel);handle(k,'lid',0,.275,.035,dark);definitions[k]['fall_together']=True
k='home_kitchen_scale';start(k,'Köksvåg','kitchen',.055,.22,.20,{'body':P('plastic',terminal_state='cracked'),'plate':P('glass')})
box(k,'body',(0,0,.02),(.22,.20,.04),white,.009);box(k,'plate',(0,.025,.047),(.21,.14,.006),glass,.004)
box(k,'body',(0,-.065,.042),(.07,.027,.003),dark,.002)
k='home_chopping_board';start(k,'Skärbräda','kitchen',.024,.38,.24,{'body':P('wood',terminal_state='split')})
box(k,'body',(0,0,.012),(.38,.24,.024),wood,.012)
ring(k,'body',(.15,0,.026),.018,.002,steel)
k='home_knife_block';start(k,'Knivblock','kitchen',.34,.16,.12,{'block':P('wood',2,terminal_state='split'),**{f'knife{i}':P('metal') for i in range(3)}})
box(k,'block',(0,0,.10),(.16,.12,.20),wood,.008)
for i in range(3):
    x=(i-1)*.045;p='knife'+str(i)
    patch(k,p,[(x-.012,0,.12),(x+.012,0,.12),(x+.01,0,.25),(x-.01,0,.26)],steel)
    box(k,p,(x,0,.29),(.022,.023,.085),dark,.004)
definitions[k]['parts']['block']['detach']=[f'knife{i}' for i in range(3)]
k='home_frying_pan';start(k,'Stekpanna','kitchen',.055,.62,.28,{'body':P('metal',terminal_state='dented')})
ceramic(k,'body',[(.003,0),(.004,.11),(.045,.14),(.05,.14),(.05,.133),(.012,.105)],dark)
box(k,'body',(.28,0,.035),(.30,.037,.024),dark,.012)
k='home_saucepan';start(k,'Kastrull','kitchen',.19,.38,.21,{'body':P('metal',terminal_state='dented',whole_on_break=True),'lid':P('metal')})
ceramic(k,'body',[(.005,0),(.005,.09),(.15,.105),(.16,.105),(.16,.099),(.015,.08)],steel)
box(k,'body',(.20,0,.13),(.20,.03,.025),dark,.009)
cylinder(k,'lid',(0,0,.16),(0,0,.17),.108,steel);sphere(k,'lid',(0,0,.185),(.022,.022,.015),dark);definitions[k]['fall_together']=True
k='home_pasta_jar';start(k,'Pastaburk','kitchen',.28,.16,.16,{'body':P('glass'),'lid':P('plastic')})
ceramic(k,'body',[(.004,0),(.005,.075),(.25,.075),(.26,.07),(.26,.064),(.015,.064)],glass)
cylinder(k,'lid',(0,0,.26),(0,0,.28),.077,wood)
text(k,'body','PASTA',(-.052,-.078,.14),.025);definitions[k]['parts']['body']['detach']=['lid']
k='home_spice_rack';start(k,'Kryddställ','kitchen',.24,.34,.12,{'frame':P('wood',2,fixed=True,terminal_state='split'),**{f'jar{i}':P('glass') for i in range(3)}})
for x in (-.165,.165):box(k,'frame',(x,0,.12),(.02,.12,.24),wood,.003)
for z in (.015,.22):box(k,'frame',(0,0,z),(.34,.12,.02),wood,.003)
for i in range(3):
    p='jar'+str(i);o=profile(k,p,[(.025,0),(.025,.04),(.17,.04),(.18,.035),(.18,.03),(.035,.03)],(glass,green,pink)[i],24)
    o.location.x=(i-1)*.10
definitions[k]['parts']['frame']['detach']=[f'jar{i}' for i in range(3)]
k='home_egg_carton';start(k,'Äggkartong','kitchen',.085,.29,.12,{'carton':P('paper',terminal_state='torn'),**{f'egg{i}':P('ceramic') for i in range(6)}})
box(k,'carton',(0,0,.018),(.29,.12,.035),cloth,.009)
for i in range(6):sphere(k,'egg'+str(i),((i%3-1)*.085,(i//3-.5)*.055,.05),(.027,.024,.036),white)
definitions[k]['parts']['carton']['detach']=[f'egg{i}' for i in range(6)]

# Eight bathroom objects.
k='home_electric_toothbrush';start(k,'Eltandborste','bathroom',.23,.035,.035,{'body':P('plastic',terminal_state='cracked')})
cylinder(k,'body',(0,0,.005),(0,0,.16),.016,white);cylinder(k,'body',(0,0,.16),(0,0,.21),.006,steel)
box(k,'body',(0,0,.22),(.014,.02,.024),blue,.004)
k='home_electric_razor';start(k,'Rakapparat','bathroom',.17,.06,.04,{'body':P('plastic',terminal_state='cracked',whole_on_break=True),'head':P('metal')})
box(k,'body',(0,0,.075),(.055,.035,.15),dark,.014)
for x in (-.016,.016):cylinder(k,'head',(x,-.008,.155),(x,.012,.155),.022,steel)
definitions[k]['fall_together']=True
k='home_shampoo_bottle';start(k,'Schampoflaska','bathroom',.24,.075,.045,{'body':P('plastic',terminal_state='punctured',whole_on_break=True),'cap':P('plastic')})
box(k,'body',(0,0,.11),(.075,.045,.22),blue,.018);box(k,'cap',(0,0,.23),(.065,.042,.025),white,.008)
text(k,'body','SHAMPOO',(-.028,-.024,.12),.009);definitions[k]['fall_together']=True
k='home_bathroom_bin';start(k,'Pedalhink','bathroom',.33,.25,.24,{'body':P('plastic',terminal_state='cracked',whole_on_break=True),'lid':P('metal')},('floor',))
ceramic(k,'body',[(.005,0),(.005,.10),(.28,.12),(.30,.12),(.30,.112),(.02,.09)],white)
cylinder(k,'lid',(0,0,.30),(0,0,.32),.125,steel);box(k,'body',(0,-.13,.02),(.075,.05,.015),dark,.004);definitions[k]['fall_together']=True
k='home_toilet_brush';start(k,'Toalettborste med hållare','bathroom',.42,.14,.14,{'holder':P('ceramic'),'brush':P('plastic')},('floor',))
ceramic(k,'holder',[(.005,0),(.005,.055),(.20,.07),(.22,.07),(.22,.062),(.015,.045)],white)
cylinder(k,'brush',(0,0,.07),(0,0,.40),.008,steel);sphere(k,'brush',(0,0,.08),(.04,.04,.055),dark)
sphere(k,'brush',(0,0,.40),(.015,.015,.025),white);definitions[k]['parts']['holder']['detach']=['brush']
k='home_toilet_roll_holder';start(k,'Toalettpappershållare','bathroom',.18,.19,.12,{'bracket':P('metal',2,fixed=True,terminal_state='dented'),'roll':P('paper',terminal_state='torn')},('wall',))
box(k,'bracket',(0,.05,.09),(.18,.015,.14),steel,.005)
cylinder(k,'bracket',(-.08,.04,.10),(-.08,-.04,.10),.008,steel)
cylinder(k,'roll',(-.07,-.02,.10),(.07,-.02,.10),.062,paper,32)
definitions[k]['parts']['bracket']['detach']=['roll']
k='home_towel_rack';start(k,'Handdukshängare','bathroom',.42,.38,.10,{'rail':P('metal',2,fixed=True,terminal_state='dented'),'towel_left':P('fabric',terminal_state='torn'),'towel_right':P('fabric',terminal_state='torn')},('wall',))
cylinder(k,'rail',(-.18,0,.38),(.18,0,.38),.008,steel)
for p,x,m in [('towel_left',-.09,cloth),('towel_right',.09,blue)]:
    patch(k,p,[(x-.065,-.01,.10),(x+.065,-.01,.11),(x+.065,0,.38),(x-.065,0,.38)],m)
definitions[k]['parts']['rail']['detach']=['towel_left','towel_right']
k='home_glass_storage_jar';start(k,'Glasburk med lock','bathroom',.17,.16,.16,{'body':P('glass'),'lid':P('plastic')})
ceramic(k,'body',[(.005,0),(.005,.075),(.14,.075),(.15,.07),(.15,.064),(.015,.064)],glass)
cylinder(k,'lid',(0,0,.15),(0,0,.17),.078,white);definitions[k]['parts']['body']['detach']=['lid']

# Seven bedroom objects.
k='home_bedside_tray';start(k,'Sängbricka','bedroom',.04,.34,.23,{'body':P('wood',terminal_state='split')})
box(k,'body',(0,0,.008),(.34,.23,.015),wood,.006)
for x in (-.165,.165):box(k,'body',(x,0,.025),(.012,.23,.035),wood,.004)
for y in (-.11,.11):box(k,'body',(0,y,.025),(.34,.012,.035),wood,.004)
k='home_dresser';start(k,'Byrå','bedroom',.82,1.0,.43,{'case':P('wood',4,fixed=True,terminal_state='split'),**{f'drawer{i}':P('wood',2) for i in range(3)}},('floor',))
for x in (-.49,.49):box(k,'case',(x,0,.41),(.025,.43,.82),wood,.006)
for z in (.025,.80):box(k,'case',(0,0,z),(1.,.43,.035),wood,.006)
box(k,'case',(0,.21,.41),(1.,.02,.82),wood,.004)
for i in range(3):
    p='drawer'+str(i);z=.145+i*.255
    box(k,p,(0,-.225,z),(.95,.035,.23),white,.006);box(k,p,(0,0,z-.10),(.94,.40,.012),wood,.002)
    for x in (-.23,.23):box(k,p,(x,-.25,z),(.09,.02,.015),steel,.004)
k='home_analog_clock';start(k,'Analog väckarklocka','bedroom',.21,.16,.08,{'body':P('metal',terminal_state='dented',whole_on_break=True),'glass':P('glass')})
cylinder(k,'body',(0,.03,.10),(0,-.03,.10),.075,steel,40)
cylinder(k,'body',(0,-.032,.10),(0,-.034,.10),.065,paper,40)
for x in (-.055,.055):sphere(k,'body',(x,0,.178),(.037,.03,.025),steel)
for x in (-.045,.045):cylinder(k,'body',(x,0,.04),(x,-.02,.005),.008,steel)
pane(k,'glass',.105,.105,-.038,.10,glass)
box(k,'body',(.015,-.036,.11),(.008,.002,.055),dark,.001);definitions[k]['fall_together']=True
k='home_bedside_carafe';start(k,'Nattkaraff med glas','bedroom',.25,.12,.12,{'body':P('glass'),'cup':P('glass')})
ceramic(k,'body',[(.004,0),(.005,.055),(.14,.06),(.20,.032),(.21,.032)],glass)
ceramic(k,'cup',[(.21,.045),(.25,.045),(.25,0)],glass);definitions[k]['parts']['body']['detach']=['cup']
k='home_standing_mirror';start(k,'Stående spegel','bedroom',1.6,.50,.35,{'frame':P('wood',3,fixed=True,terminal_state='split'),'mirror':P('glass')},('floor',))
frame(k,'frame',.47,1.35,0,.88,wood)
for x in (-.24,.24):cylinder(k,'frame',(x,0,.30),(x,.22,.01),.015,wood)
pane(k,'mirror',.43,1.30,-.028,.88,home_mat('Home silver mirror'),3,4)
k='home_coat_stand';start(k,'Klädställ','bedroom',1.6,.46,.42,{'body':P('metal',terminal_state='dented',whole_on_break=True),'coat':P('fabric',terminal_state='torn')},('floor',))
cylinder(k,'body',(0,0,.015),(0,0,1.55),.02,steel)
for a in (0,math.tau/3,2*math.tau/3):
    cylinder(k,'body',(0,0,.03),(.22*math.cos(a),.22*math.sin(a),.01),.015,steel)
    cylinder(k,'body',(0,0,1.4),(.16*math.cos(a),.16*math.sin(a),1.52),.012,steel)
box(k,'coat',(.12,0,1.1),(.19,.07,.58),cloth,.03);definitions[k]['fall_together']=True
k='home_suitcase';start(k,'Resväska','bedroom',.70,.38,.23,{'body':P('plastic',2,terminal_state='cracked',whole_on_break=True),'lid':P('plastic')},('floor',))
box(k,'body',(0,0,.27),(.38,.21,.49),blue,.045);box(k,'lid',(0,-.12,.27),(.35,.045,.45),blue,.035)
for x in (-.12,.12):
    cylinder(k,'body',(x,0,.45),(x,0,.68),.008,steel)
    sphere(k,'body',(x,0,.035),(.032,.026,.032),dark)
box(k,'body',(0,0,.68),(.25,.025,.025),dark,.008);definitions[k]['fall_together']=True

# Eight more office objects.
k='home_keyboard';start(k,'Tangentbord','study',.035,.43,.15,{'body':P('plastic',terminal_state='cracked')})
box(k,'body',(0,0,.012),(.43,.15,.025),dark,.008)
for j in range(5):
    for i in range(14):box(k,'body',((i-6.5)*.028,(j-2)*.026,.03),(.023,.020,.01),white if i%5 else blue,.002)
k='home_computer_mouse';start(k,'Datormus','study',.045,.064,.11,{'body':P('plastic',terminal_state='cracked')})
sphere(k,'body',(0,0,.023),(.032,.055,.023),dark)
box(k,'body',(0,-.023,.045),(.006,.02,.003),steel,.002)
k='home_desktop_pc';start(k,'Stationär dator','study',.45,.22,.42,{'case':P('metal',3,fixed=True,terminal_state='dented'),'side_glass':P('glass'),'fans':P('plastic')},('floor','table'))
for x in (-.105,.105):box(k,'case',(x,.01,.225),(.012,.39,.45),dark,.006)
for z in (.01,.44):box(k,'case',(0,0,z),(.22,.42,.02),dark,.004)
box(k,'case',(0,.20,.225),(.22,.02,.45),dark,.004)
pane(k,'side_glass',.19,.40,-.205,.225,glass,2,4)
for z in (.11,.23,.35):ring(k,'fans',(0,-.21,z),.07,.012,blue,(math.pi/2,0,0))
definitions[k]['parts']['case']['detach']=['side_glass','fans']
k='home_router';start(k,'Wifi-router','study',.25,.24,.16,{'body':P('plastic',terminal_state='cracked',whole_on_break=True),'antennas':P('plastic')})
box(k,'body',(0,0,.035),(.24,.16,.07),white,.01)
for x in (-.10,.10):cylinder(k,'antennas',(x,.065,.04),(x,.065,.25),.006,dark)
definitions[k]['fall_together']=True
k='home_headphones';start(k,'Hörlurar','study',.22,.19,.09,{'band':P('plastic',terminal_state='cracked'),'cups':P('plastic')})
ring(k,'band',(0,0,.12),.09,.009,dark,(math.pi/2,0,0))
for x in (-.085,.085):sphere(k,'cups',(x,0,.06),(.025,.04,.05),dark)
definitions[k]['parts']['band']['detach']=['cups']
k='home_microphone';start(k,'Bordsmikrofon','study',.31,.15,.15,{'stand':P('metal',fixed=True,terminal_state='dented'),'mic':P('metal',terminal_state='dented')})
cylinder(k,'stand',(0,0,.005),(0,0,.02),.075,steel);cylinder(k,'stand',(0,0,.02),(0,0,.17),.008,steel)
sphere(k,'mic',(0,0,.235),(.034,.034,.075),dark)
k='home_tablet';start(k,'Surfplatta','study',.018,.26,.18,{'case':P('metal',fixed=True,terminal_state='dented'),'screen':P('glass')})
box(k,'case',(0,0,.009),(.26,.18,.018),steel,.009);box(k,'screen',(0,0,.019),(.24,.16,.003),screen,.003)
definitions[k]['light']=dict(part='screen',requires=['case','screen'],offset_m=[0,.02,0],color=[.3,.55,1.],power=2.,radius_m=.5)
k='home_desk_fan';start(k,'Bordsfläkt','study',.39,.28,.20,{'stand':P('plastic',2,fixed=True,terminal_state='cracked'),'guard':P('metal'),'blades':P('plastic')})
box(k,'stand',(0,0,.016),(.22,.18,.03),white,.008);cylinder(k,'stand',(0,0,.025),(0,0,.25),.018,white)
ring(k,'guard',(0,0,.25),.13,.005,steel,(math.pi/2,0,0))
for a in np.linspace(0,math.pi,8):cylinder(k,'guard',(.13*math.cos(a),-.01,.25+.13*math.sin(a)),(-.13*math.cos(a),-.01,.25-.13*math.sin(a)),.002,steel)
for a in (0,math.tau/3,2*math.tau/3):
    o=sphere(k,'blades',(.06*math.cos(a),0,.25+.06*math.sin(a)),(.07,.008,.025),blue);o.rotation_euler.y=-a
definitions[k]['parts']['stand']['detach']=['guard','blades']

# Seven hallway / utility props.
k='home_key_cabinet';start(k,'Nyckelskåp','hall',.30,.24,.08,{'case':P('wood',3,fixed=True,terminal_state='split'),'door':P('wood'),'keys':P('metal')},('wall',))
box(k,'case',(0,.015,.15),(.24,.055,.30),wood,.006);box(k,'door',(0,-.028,.15),(.22,.025,.28),white,.005)
for x in (-.065,0,.065):ring(k,'keys',(x,-.045,.17),.012,.002,steel,(math.pi/2,0,0))
definitions[k]['parts']['door']['detach']=['keys']
k='home_mail_holder';start(k,'Brevställ','hall',.25,.27,.09,{'rack':P('wood',2,fixed=True,terminal_state='split'),'letters':P('paper',terminal_state='torn')},('wall','shelf','table'))
box(k,'rack',(0,.025,.125),(.27,.025,.25),wood,.004);box(k,'rack',(0,-.02,.06),(.27,.07,.12),wood,.004)
for x in (-.075,.025):box(k,'letters',(x,-.022,.14),(.12,.006,.17),paper,.001)
definitions[k]['parts']['rack']['detach']=['letters']
k='home_watering_can';start(k,'Vattenkanna','utility',.32,.46,.21,{'body':P('metal',terminal_state='dented')},('floor','bench'))
ceramic(k,'body',[(.005,0),(.005,.09),(.22,.105),(.23,.10)],green)
cylinder(k,'body',(-.07,0,.06),(-.29,0,.25),.017,green);handle(k,'body',.13,.19,.085,green)
ring(k,'body',(-.29,0,.25),.028,.004,steel,(0,math.pi/3,0))
k='home_washing_machine';start(k,'Tvättmaskin','utility',.86,.60,.60,{'case':P('metal',5,fixed=True,terminal_state='dented'),'door':P('glass'),'drawer':P('plastic')},('floor',))
for x in (-.29,.29):box(k,'case',(x,0,.43),(.025,.60,.84),white,.008)
for z in (.045,.81):box(k,'case',(0,0,z),(.58,.60,.08),white,.008)
for x in (-.245,.245):box(k,'case',(x,-.287,.43),(.09,.025,.46),white,.004)
for z in (.15,.73):box(k,'case',(0,-.287,z),(.56,.025,.14),white,.004)
cylinder(k,'case',(0,-.12,.43),(0,.13,.43),.19,dark,40)
ring(k,'case',(0,-.314,.43),.20,.027,steel,(math.pi/2,0,0))
for i in range(12):
    a=i*math.tau/12;b=(i+1)*math.tau/12
    patch(k,'door',[(0,-.326,.43),(.175*math.cos(a),-.326,.43+.175*math.sin(a)),(.175*math.cos(b),-.326,.43+.175*math.sin(b))],glass)
box(k,'drawer',(-.16,-.313,.74),(.20,.028,.075),white,.004)
cylinder(k,'case',(.13,-.31,.74),(.13,-.34,.74),.033,steel)
k='home_detergent_bottle';start(k,'Tvättmedelsflaska','utility',.29,.14,.085,{'body':P('plastic',terminal_state='punctured',whole_on_break=True),'cap':P('plastic')},('bench','shelf','floor'))
box(k,'body',(0,0,.13),(.14,.085,.25),blue,.025);cylinder(k,'cap',(.04,0,.25),(.04,0,.29),.026,white)
text(k,'body','WASH',(-.045,-.045,.14),.025);definitions[k]['fall_together']=True
k='home_spray_bottle';start(k,'Sprayflaska','utility',.27,.09,.06,{'body':P('plastic',terminal_state='punctured',whole_on_break=True),'trigger':P('plastic')})
box(k,'body',(0,0,.10),(.09,.06,.19),green,.018)
box(k,'trigger',(.015,0,.23),(.095,.035,.035),white,.006);cylinder(k,'trigger',(0,0,.18),(0,0,.23),.012,white)
box(k,'trigger',(.02,-.025,.205),(.012,.025,.04),blue,.004);definitions[k]['fall_together']=True
k='home_tool_caddy';start(k,'Städkorg','utility',.25,.32,.21,{'basket':P('plastic',terminal_state='cracked'),'bottles':P('plastic',terminal_state='cracked')},('floor','bench'))
box(k,'basket',(0,0,.06),(.32,.21,.12),white,.014)
for x in (-.13,.13):cylinder(k,'basket',(x,0,.11),(x,0,.23),.008,white)
cylinder(k,'basket',(-.13,0,.23),(.13,0,.23),.01,white)
for x,m in [(-.075,blue),(.07,green)]:cylinder(k,'bottles',(x,0,.08),(x,0,.21),.035,m)
definitions[k]['parts']['basket']['detach']=['bottles']

new=[k for k in definitions if k not in before]
assert len(new)==50,(len(new),new)
# Reuse the first pack's part consolidation/fracture loop, on NEW models only.
all_defs=definitions;definitions={k:all_defs[k] for k in new}
tree=ast.parse(Path(__file__).with_name('build_home_props.py').read_text())
loop=next(n for n in tree.body if isinstance(n,ast.For) and isinstance(n.iter,ast.Call) and ast.unparse(n.iter)=='enumerate(definitions.items())')
exec(compile(ast.Module(body=[loop],type_ignores=[]),'home_shared_fracture','exec'),globals())
definitions=all_defs
for i,k in enumerate(new):groups[k][0].location=((i%10-4.5)*1.4,10.+(i//10)*2.,0.)
# Separate disconnected loose contents into physical pieces after consolidation.
for k,p in [('home_headphones','cups'),('home_mail_holder','letters'),('home_router','antennas'),('home_tool_caddy','bottles'),('home_desktop_pc','fans')]:
    for o in list(scene.objects):
        if o.type=='MESH' and o.get('prop_kind')==k and o.get('prop_part')==p:
            bpy.ops.object.select_all(action='DESELECT');o.hide_set(False);o.select_set(True);bpy.context.view_layer.objects.active=o
            bpy.ops.mesh.separate(type='LOOSE')
# Sizes are measured from authored geometry, not guessed from sprite heights.
bpy.context.view_layer.update()
for k,spec in definitions.items():
    root=groups[k][0];points=[]
    for o in scene.objects:
        if o.type=='MESH' and o.get('prop_kind')==k and not o.get('damage_variant'):
            points.extend([root.matrix_world.inverted()@o.matrix_world@v.co for v in o.data.vertices])
    coords=np.array(points);spec['height_m']=round(float(np.ptp(coords[:,2])),6)
    spec['footprint_m']=[round(float(np.ptp(coords[:,0])),6),round(float(np.ptp(coords[:,1])),6)]
    spec['bounds_m']=[coords.min(0).round(6).tolist(),coords.max(0).round(6).tolist()]
scene['prop_definitions']=json.dumps(definitions)
(ROOT/'authoring_specs.json').write_text(json.dumps(definitions,indent=2))
(ROOT/'authoring_layout.json').write_text(json.dumps({k:[float(v[0].location.x),0.,-float(v[0].location.y)] for k,v in groups.items()},indent=2))
print('SECOND HOME PACK',len(new),'new; TOTAL',len(definitions))
