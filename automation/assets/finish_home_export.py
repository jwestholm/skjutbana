"""Finish the native household pack after the bounded export queue completes."""
import bpy
import json
import ast
import runpy
import traceback
import numpy as np
from pathlib import Path
from mathutils import Vector,Euler

base=Path(__file__).parent
progress=Path('/tmp/home_rooms_render_progress.json')
state=dict(status='waiting_for_props',stage=0)
progress.write_text(json.dumps(state))
home=bpy.context.scene

def tick():
    raw=Path('/tmp/home_props_export_progress.json')
    if not raw.exists():return 2.
    export=json.loads(raw.read_text())
    if export['status']=='failed':
        state.update(status='failed',error=export.get('error'));progress.write_text(json.dumps(state));return None
    if export['status']!='complete':return 2.
    try:
        if bpy.context.scene!=home:raise RuntimeError('Household scene changed before finalization')
        stage=state['stage']
        if stage==0:
            state['status']='consolidating_window';progress.write_text(json.dumps(state))
            # Match the reproducible builder's frame consolidation/variant.
            source=(base/'build_home_props_extra.py').read_text()
            exec(compile(source[:source.index('before=set(definitions)')],'home_helpers','exec'),globals())
            saved=definitions;location=groups['home_window'][0].location.copy()
            for obj in list(home.objects):
                if obj.get('prop_kind')=='home_window' and obj.get('damage_variant'):
                    bpy.data.objects.remove(obj,do_unlink=True)
            for part in all_parts['home_window']:
                all_parts['home_window'][part]=[o for o in home.objects if o.type=='MESH' and o.get('prop_kind')=='home_window' and o.get('prop_part')==part and not o.get('damage_variant')]
            globals()['definitions']={'home_window':saved['home_window']}
            tree=ast.parse((base/'build_home_props.py').read_text())
            loop=next(n for n in tree.body if isinstance(n,ast.For) and isinstance(n.iter,ast.Call) and ast.unparse(n.iter)=='enumerate(definitions.items())')
            exec(compile(ast.Module(body=[loop],type_ignores=[]),'window_finish','exec'),globals())
            globals()['definitions']=saved;groups['home_window'][0].location=location
            bpy.context.view_layer.update()
            for kind,spec in saved.items():
                root=groups[kind][0];points=[]
                for obj in home.objects:
                    if obj.type=='MESH' and obj.get('prop_kind')==kind and not obj.get('damage_variant'):
                        points.extend(root.matrix_world.inverted()@obj.matrix_world@v.co for v in obj.data.vertices)
                coords=np.asarray(points)
                spec['height_m']=round(float(np.ptp(coords[:,2])),6)
                spec['footprint_m']=np.ptp(coords[:,:2],axis=0).round(6).tolist()
                spec['bounds_m']=[coords.min(0).round(6).tolist(),coords.max(0).round(6).tolist()]
            home['prop_definitions']=json.dumps(saved)
            (Path(home['asset_root'])/'authoring_specs.json').write_text(json.dumps(saved,indent=2))
        elif stage in (1,2):
            kind=('home_aquarium','home_window')[stage-1]
            state['status']='final_'+kind;progress.write_text(json.dumps(state))
            specs=json.loads(home['prop_definitions']);index=list(specs).index(kind)
            runpy.run_path(str(base/'export_home_props.py'),init_globals=dict(START=index,STOP=index+1))
        elif stage==3:
            state['status']='rendering_rooms';progress.write_text(json.dumps(state))
            runpy.run_path(str(base/'render_home_rooms.py'))
        elif stage==4:
            state['status']='saving_native';progress.write_text(json.dumps(state))
            for area in bpy.context.screen.areas:
                if area.type=='VIEW_3D':
                    view=area.spaces.active;view.shading.type='MATERIAL'
                    view.shading.use_scene_lights=False;view.shading.use_scene_world=False
                    view.region_3d.view_location=Vector((0,9,.6));view.region_3d.view_distance=25.
                    view.region_3d.view_rotation=Euler((1.0,0,0)).to_quaternion()
            bpy.data.libraries.write(str(Path(home['asset_root'])/'home_props.blend'),{home},fake_user=True,compress=True)
            state['status']='complete';progress.write_text(json.dumps(state));return None
        state['stage']+=1;progress.write_text(json.dumps(state));return .5
    except Exception:
        state.update(status='failed',error=traceback.format_exc());progress.write_text(json.dumps(state));return None

bpy.app.timers.register(tick,first_interval=2.)
print('Scheduled final window/aquarium exports, seven room plates and native save')
