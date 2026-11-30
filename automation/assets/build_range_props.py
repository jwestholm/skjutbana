"""Additional can-game assets in the same shared Blender prop scene.

Reuses the first recipe's modeling functions, without replaying its scene setup
or physics bake. All gameplay behavior is in the common engine prop definitions.
"""
import ast
import bpy
import json
import math
import numpy as np
from pathlib import Path
from mathutils import Vector,Euler

ROOT=Path(__file__).resolve().parents[2]/'assets/props/trench_field'
scene=bpy.context.scene
for o in list(scene.objects):
    if o.get('prop_kind') in ('drink_can','food_tin','fish_tin','teddy_bear'):bpy.data.objects.remove(o,do_unlink=True)
definitions={k:v for k,v in json.loads(scene['prop_definitions']).items()
             if k not in ('drink_can','food_tin','fish_tin','teddy_bear')};groups={};all_parts={}
for kind,d in definitions.items():
    root=bpy.data.objects[kind];groups[kind]=(root,root.users_collection[0]);all_parts[kind]={p:[] for p in d['parts']}
    for o in scene.objects:
        if o.type=='MESH' and o.get('prop_kind')==kind:all_parts[kind][o['prop_part']].append(o)
# Model helpers are pure definitions in the shared authoring recipe.
tree=ast.parse((Path(__file__).with_name('build_trench_props.py')).read_text())
helpers=ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef)],type_ignores=[])
exec(compile(helpers,'shared_prop_modeling','exec'),globals())
silver=mat('Range brushed aluminium',(.48,.53,.52),.32,.7)
red=mat('Range faded red enamel',(.52,.15,.10),.5,.25)
green=mat('Range food label',(.26,.40,.13),.7)
black=mat('Range dark metal',(.022,.025,.022),.54,.4)
cream=mat('Range cream paper',(.68,.61,.44),.9)
fur=mat('Range worn teddy fabric',(.29,.17,.075),.98)
paw=mat('Range teddy paw fabric',(.43,.29,.16),.98)
eye=mat('Range teddy button eyes',(.017,.012,.009),.3)

def sphere(kind,part,pos,scale,material):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=16,location=pos)
    o=bpy.context.object;o.scale=scale
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    for p in o.data.polygons:p.use_smooth=True
    return add(o,kind,part,material)

for kind,height,radius,material in [('drink_can',.115,.033,red),('food_tin',.15,.05,green)]:
    prop(kind,'Läskburk' if kind=='drink_can' else 'Konservburk',{
        'body':dict(material='metal',integrity=1,detach=[],effect='metal_dent',terminal_state='dented')},height*2.2,height)
    rings=[]
    for j in range(17):
        z=.004+(height-.008)*j/16
        r=radius*(.90 if j in (0,16) else .97 if j in (1,15) else 1.)
        rings.append((z,r))
    verts=[];faces=[];damaged=[]
    for z,r in rings:
        for i in range(48):
            a=i*math.tau/48;x,y=r*math.cos(a),r*math.sin(a)
            verts.append((x,y,z))
            front=math.exp(-((a-math.pi*1.5)/.45)**2)*math.exp(-((z-height*.52)/(height*.24))**2)
            dent=radius*.34*front
            damaged.append((x*(1-.10*front),y+dent,z+height*.035*front*math.sin(z/height*25)))
    for j in range(16):
        for i in range(48):faces.append((j*48+i,j*48+(i+1)%48,(j+1)*48+(i+1)%48,(j+1)*48+i))
    me=bpy.data.meshes.new('Thin can shell');me.from_pydata(verts,[],faces);me.update()
    o=bpy.data.objects.new(kind+' shell',me);scene.collection.objects.link(o);add(o,kind,'body',material)
    for p in me.polygons:p.use_smooth=True
    # A separate terminal mesh, not a physics scaling trick.
    damaged_me=me.copy();damaged_me.name=kind+' dented and perforated'
    for v,co in zip(damaged_me.vertices,damaged):v.co=co
    import bmesh
    bm=bmesh.new();bm.from_mesh(damaged_me)
    hole=[f for f in bm.faces if f.calc_center_median().y<-radius*.6 and
          (f.calc_center_median().x/(radius*.19))**2+((f.calc_center_median().z-height*.54)/(height*.065))**2<1]
    bmesh.ops.delete(bm,geom=hole,context='FACES');bm.to_mesh(damaged_me);bm.free()
    broken=bpy.data.objects.new(kind+'.body.damaged',damaged_me);scene.collection.objects.link(broken)
    add(broken,kind,'body',material);broken['damage_variant']=True;broken.hide_render=True;broken.hide_set(True)
    # Rims, cap and pull tab stay attached to the dented can.
    for z in (.004,height-.003):ring(kind,'body',(0,0,z),radius*.95,.0018,silver)
    cylinder(kind,'body',(0,0,height-.004),(0,0,height-.002),radius*.90,silver)
    ring(kind,'body',(0,-radius*.18,height+.001),radius*.18,.0011,black)
    for z in (height*.23,height*.77):ring(kind,'body',(0,0,z),radius*1.005,.0008,cream)

prop('fish_tin','Sardinburk',{'body':dict(material='metal',integrity=1,detach=[],effect='metal_dent',terminal_state='dented')},.28,.035)
box('fish_tin','body',(0,0,.018),(.125,.074,.034),silver,.012)
box('fish_tin','body',(0,0,.036),(.116,.064,.002),green,.010)
ring('fish_tin','body',(.036,0,.039),.009,.0015,black)

parts={p:dict(material='fabric',integrity=1,detach=[],effect='fabric_detach') for p in ('body','head','left_arm','right_arm','left_leg','right_leg')}
parts['body']['whole_on_break']=True
prop('teddy_bear','Nallebjörn',parts,.65,.34);definitions['teddy_bear']['fall_together']=True
k='teddy_bear'
sphere(k,'body',(0,0,.153),(.072,.048,.096),fur)
sphere(k,'body',(0,-.034,.155),(.051,.022,.060),paw)
sphere(k,'head',(0,-.004,.273),(.065,.054,.060),fur)
for side in (-1,1):
    sphere(k,'head',(side*.048,0,.319),(.024,.016,.025),fur)
    sphere(k,'head',(side*.048,-.012,.319),(.014,.006,.015),paw)
    sphere(k,'head',(side*.024,-.050,.282),(.006,.004,.007),eye)
sphere(k,'head',(0,-.054,.256),(.032,.022,.023),paw)
sphere(k,'head',(0,-.075,.265),(.010,.006,.007),eye)
for side,name in ((-1,'left'),(1,'right')):
    a=sphere(k,name+'_arm',(side*.089,0,.177),(.032,.033,.064),fur)
    a.rotation_euler.y=side*.33
    sphere(k,name+'_arm',(side*.102,-.022,.132),(.024,.019,.023),paw)
    sphere(k,name+'_leg',(side*.041,-.008,.060),(.035,.045,.061),fur)
    sphere(k,name+'_leg',(side*.041,-.042,.032),(.029,.020,.026),paw)

# Whole cans and individual teddy limbs are rigid compound pieces, not unrelated
# rings/eyes/fabric patches that all detach on a hit.
for kind in ('drink_can','food_tin','fish_tin','teddy_bear'):
    for part,pieces in all_parts[kind].items():
        regular=[o for o in pieces if not o.get('damage_variant')]
        variants=[o for o in pieces if o.get('damage_variant')]
        bpy.ops.object.select_all(action='DESELECT')
        for o in regular:o.hide_set(False);o.select_set(True)
        bpy.context.view_layer.objects.active=regular[0];bpy.ops.object.join()
        kept=[regular[0]]+variants
        all_parts[kind][part]=kept
        regular[0]['prop_part']=part
        if variants:
            damaged=regular[0].data.copy();variants[0].data=damaged
            h=definitions[kind]['height_m'];radius=.033 if kind=='drink_can' else .05
            for v in damaged.vertices:
                x,y,z=v.co
                front=math.exp(-(x/(radius*.7))**2)*math.exp(-((z-h*.52)/(h*.24))**2) if y<0 else 0.
                v.co.y+=radius*.34*front;v.co.x*=1-.10*front
                v.co.z+=h*.035*front*math.sin(z/h*25)
            bm=bmesh.new();bm.from_mesh(damaged)
            cut=[f for f in bm.faces if f.calc_center_median().y<-radius*.6 and
                (f.calc_center_median().x/(radius*.19))**2+((f.calc_center_median().z-h*.54)/(h*.065))**2<1]
            bmesh.ops.delete(bm,geom=cut,context='FACES');bm.to_mesh(damaged);bm.free()
scene['prop_definitions']=json.dumps(definitions)
def damaged_fish_tin():
    import bpy
    from mathutils import Vector
    root=bpy.data.objects['fish_tin']
    regular=next(o for o in bpy.context.scene.objects if o.type=='MESH' and o.get('prop_kind')=='fish_tin' and not o.get('damage_variant'))
    o=regular.copy();o.data=regular.data.copy();root.users_collection[0].objects.link(o)
    o.name='fish_tin.body.damaged';o['damage_variant']=True
    # A Boolean over overlapping shell/lid components can erase the entire tin.
    # Subdivide the intact surface and remove a local patch through lid/label.
    import bmesh
    bm=bmesh.new();bm.from_mesh(o.data)
    bmesh.ops.triangulate(bm,faces=list(bm.faces))
    bmesh.ops.subdivide_edges(bm,edges=list(bm.edges),cuts=7,use_grid_fill=True)
    cut=[f for f in bm.faces if (f.calc_center_median().x+.018)**2+
         (f.calc_center_median().y+.012)**2<.006**2 and f.calc_center_median().z>.012]
    bmesh.ops.delete(bm,geom=cut,context='FACES');bm.to_mesh(o.data);bm.free()
    o.hide_set(True);o.hide_render=True
damaged_fish_tin()
for i,kind in enumerate(('drink_can','food_tin','fish_tin','teddy_bear')):groups[kind][0].location=((i-1.5)*.38,-.85,0.)
scene.frame_set(1)
print('RANGE_PROPS',[(k,len(all_parts[k])) for k in ('drink_can','food_tin','fish_tin','teddy_bear')])
