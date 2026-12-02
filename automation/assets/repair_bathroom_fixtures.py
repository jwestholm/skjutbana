"""Rebuild only toilet/opal fixtures in the existing native prop library."""
import ast,json,runpy
from pathlib import Path
import bpy,numpy as np
base=Path(__file__).parent
scene=next(s for s in bpy.data.scenes if str(s.get('asset_root','')).endswith('/props/home_rooms'))
bpy.context.window.scene=scene
source=(base/'build_home_props_extra.py').read_text()
exec(compile(source[:source.index('before=set(definitions)')],'home_helpers','exec'),globals())
shapes=runpy.run_path(str(base/'home_bathroom_shapes.py'))
kinds=('home_toilet','home_ceiling_opal');positions={k:groups[k][0].location.copy() for k in kinds}
for k in kinds:
    for obj in list(scene.objects):
        if obj.type=='MESH' and obj.get('prop_kind')==k:bpy.data.objects.remove(obj,do_unlink=True)
    all_parts[k]={p:[] for p in definitions[k]['parts']};groups[k][0].location=(0,0,0)
shapes['toilet'](globals());shapes['opal_ceiling'](globals())
saved=definitions;definitions={k:saved[k] for k in kinds}
tree=ast.parse((base/'build_home_props.py').read_text())
loop=next(n for n in tree.body if isinstance(n,ast.For) and isinstance(n.iter,ast.Call) and ast.unparse(n.iter)=='enumerate(definitions.items())')
exec(compile(ast.Module(body=[loop],type_ignores=[]),'bathroom_fracture','exec'),globals())
definitions=saved;shapes['unlit_opal_variants'](scene)
for k in kinds:
    root=groups[k][0];root.location=(0,0,0);bpy.context.view_layer.update()
    xyz=np.array([root.matrix_world.inverted()@o.matrix_world@v.co for o in scene.objects
        if o.type=='MESH' and o.get('prop_kind')==k and not o.get('damage_variant') for v in o.data.vertices])
    lo=xyz.min(0);hi=xyz.max(0);spec=definitions[k]
    spec.update(bounds_m=[lo.round(6).tolist(),hi.round(6).tolist()],height_m=round(float(hi[2]-lo[2]),6),
                footprint_m=(hi-lo)[:2].round(6).tolist(),span_m=round(float(np.max(hi-lo))*1.7,6))
    root.location=positions[k]
canonical=json.loads((ROOT/'authoring_specs.json').read_text())
canonical.update({k:definitions[k] for k in kinds});definitions=canonical
scene['prop_definitions']=json.dumps(definitions)
(ROOT/'authoring_specs.json').write_text(json.dumps(definitions,indent=2))
bpy.data.libraries.write(str(ROOT/'home_props.blend'),{scene},fake_user=True,compress=True)
print('Rebuilt native bathroom fixtures',[(k,definitions[k]['bounds_m']) for k in kinds])
