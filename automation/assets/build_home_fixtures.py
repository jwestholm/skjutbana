"""Append seven destructible room fixtures to the shared metre-scale library."""
import bpy
from pathlib import Path
base=Path(__file__).resolve().parent
scene=next(s for s in bpy.data.scenes if str(s.get('asset_root','')).endswith('/props/home_rooms'))
bpy.context.window.scene=scene
source=(base/'build_home_props_extra.py').read_text()
exec(compile(source[:source.index('before=set(definitions)')],str(base/'build_home_props_extra.py'),'exec'),globals())
before=set(definitions)
fixture_kinds=['home_ceiling_linen','home_ceiling_metal','home_ceiling_opal','home_ceiling_linear','home_extractor_hood','home_basin_tap','home_toilet']
assert not (set(fixture_kinds)&before),'Fixtures already exist; do not overwrite native work.'

for style in ('linen','metal','opal','linear'):
    k='home_ceiling_'+style
    parts={'mount':P('metal',2,fixed=True,terminal_state='dented'),
           'shade':P('glass' if style in ('opal','linear') else 'fabric' if style=='linen' else 'metal',terminal_state='torn' if style=='linen' else None),
           'bulb':P('glass')}
    start(k,{'linen':'Takpendel i linne','metal':'Emaljerad kökspendel','opal':'Opalglasplafond','linear':'Takarmatur med lysrör'}[style],
          {'linen':'living','metal':'kitchen','opal':'bathroom','linear':'utility'}[style],.8 if style in ('linen','metal') else .24,1.15 if style=='linear' else .58,.58,parts,('ceiling',))
    if style in ('linen','metal'):
        cylinder(k,'mount',(0,0,.79),(0,0,.82),.085,dark,32)
        cylinder(k,'mount',(0,0,.27),(0,0,.79),.007,dark)
        ceramic(k,'shade',[(.025,.29),(.30,.29)] if style=='linen' else [(.03,.27),(.25,.07)],cloth if style=='linen' else green)
        sphere(k,'bulb',(0,0,.075),(.045,.045,.065),warm)
        bulb_z=.075
    elif style=='opal':
        cylinder(k,'mount',(0,0,.19),(0,0,.23),.14,steel,32)
        sphere(k,'shade',(0,0,.10),(.19,.19,.10),white)
        sphere(k,'bulb',(0,-.17,.08),(.045,.025,.05),warm)
        bulb_z=.08
    else:
        box(k,'mount',(0,0,.14),(1.15,.16,.07),dark,.008)
        pane(k,'shade',1.10,.045,-.087,.08,white,8,1)
        box(k,'bulb',(0,-.092,.047),(1.08,.012,.022),warm,.003)
        bulb_z=.047
    definitions[k]['parts']['mount']['detach']=['shade','bulb']
    definitions[k]['parts']['shade']['detach']=['bulb']
    definitions[k]['light']=dict(part='bulb',requires=['mount','shade','bulb'],offset_m=[0,bulb_z,0],color=[1.,.75,.45],power=25.,radius_m=2.5)

k='home_extractor_hood'
start(k,'Köksfläkt med belysning','kitchen',.82,.78,.45,
      {'case':P('metal',3,fixed=True,terminal_state='dented'),'filter':P('metal',terminal_state='dented'),'bulb':P('glass')},('hood',))
box(k,'case',(0,0,.06),(.78,.45,.12),dark,.012)
box(k,'case',(0,.14,.45),(.30,.22,.74),steel,.008)
for i in range(8):box(k,'filter',((i-3.5)*.07,-.231,.055),(.045,.012,.075),steel,.002)
box(k,'bulb',(0,-.242,.015),(.22,.012,.018),warm,.003)
definitions[k]['parts']['case']['detach']=['filter','bulb']
definitions[k]['light']=dict(part='bulb',requires=['case','bulb'],offset_m=[0,.015,.24],color=[1.,.85,.65],power=8.,radius_m=1.)

k='home_basin_tap'
start(k,'Handfat med blandare','bathroom',.29,.62,.49,
      {'basin':P('ceramic',mass_kg=.3),'tap':P('metal',2,terminal_state='bent',whole_on_break=True)},('basin',))
ceramic(k,'basin',[(.005,0),(.01,.20),(.11,.31),(.14,.31),(.14,.265),(.055,.20),(.045,.015)],white)
for o in all_parts[k]['basin']:o.scale.y=.79
cylinder(k,'tap',(0,.22,.005),(0,.22,.23),.022,steel,24)
cylinder(k,'tap',(0,.22,.23),(0,.05,.23),.016,steel,24)
box(k,'tap',(.045,.22,.265),(.09,.025,.025),steel,.007)

k='home_toilet'
start(k,'Toalett i porslin','bathroom',.9,.45,.86,
      {'bowl':P('ceramic',mass_kg=.4),'cistern':P('ceramic',mass_kg=.4),'seat':P('plastic',whole_on_break=True)},('fixture_floor',))
sphere(k,'bowl',(0,0,.23),(.18,.22,.23),white)
sphere(k,'bowl',(0,-.07,.43),(.23,.32,.07),white)
sphere(k,'bowl',(0,-.09,.49),(.15,.23,.015),dark)
box(k,'cistern',(0,.45,.64),(.42,.20,.46),white,.035)
box(k,'cistern',(0,.45,.89),(.45,.23,.035),white,.012)
o=ring(k,'seat',(0,-.07,.50),.20,.023,white);o.scale.y=1.30
definitions[k]['parts']['bowl']['detach']=['seat','cistern']

new=[k for k in definitions if k not in before];assert new==fixture_kinds
all_defs=definitions;definitions={k:all_defs[k] for k in new}
tree=ast.parse((base/'build_home_props.py').read_text())
loop=next(n for n in tree.body if isinstance(n,ast.For) and isinstance(n.iter,ast.Call) and ast.unparse(n.iter)=='enumerate(definitions.items())')
exec(compile(ast.Module(body=[loop],type_ignores=[]),'fixture_fracture','exec'),globals())
definitions=all_defs
for i,k in enumerate(new):groups[k][0].location=((i-3)*1.4,20.,0.)
bpy.context.view_layer.update()
for k in new:
    root=groups[k][0];points=[]
    for o in scene.objects:
        if o.type=='MESH' and o.get('prop_kind')==k and not o.get('damage_variant'):
            points.extend(root.matrix_world.inverted()@o.matrix_world@v.co for v in o.data.vertices)
    coords=np.array(points);spec=definitions[k]
    spec.update(height_m=round(float(np.ptp(coords[:,2])),6),footprint_m=np.ptp(coords[:,:2],axis=0).round(6).tolist(),bounds_m=[coords.min(0).round(6).tolist(),coords.max(0).round(6).tolist()])
scene['prop_definitions']=json.dumps(definitions);scene.name='Home props — '+str(len(definitions))+' objects'
(ROOT/'authoring_specs.json').write_text(json.dumps(definitions,indent=2))
(ROOT/'authoring_layout.json').write_text(json.dumps({k:[float(v[0].location.x),0.,-float(v[0].location.y)] for k,v in groups.items()},indent=2))
bpy.data.libraries.write(str(ROOT/'home_props.blend'),{scene},fake_user=True,compress=True)
print('Added destructible room fixtures:',new)
