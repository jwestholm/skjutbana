"""Bounded Blender export batches: three authored views of the same GLBs."""
import bpy
import json
import runpy
import io
import contextlib
from pathlib import Path

specs=json.loads(bpy.context.scene['prop_definitions'])
ready=Path(bpy.context.scene['asset_root'])/'ready.json'
if ready.exists():ready.unlink()
kinds=list(specs)[globals().get('START',0):globals().get('STOP',len(specs))]
views={'iso_left':(1.3,-2.,1.15),'iso_right':(-1.3,-2.,1.15),'front':(0.,-2.4,0.)}
views={k:v for k,v in views.items() if k in globals().get('VIEWS',views)}
exporter=str(Path(__file__).with_name('export_trench_prop.py'))
with contextlib.redirect_stdout(io.StringIO()):
    for kind in kinds:
        parts=list(specs[kind]['parts'])
        if any(p+'_01' in parts for p in parts):raise ValueError('Part names collide with raw frame filenames: '+kind)
        damaged=[p for p in parts if any(o.get('prop_kind')==kind and o.get('prop_part')==p and o.get('damage_variant') for o in bpy.context.scene.objects)]
        dirty=globals().get('DIRTY_MATERIALS')
        if dirty:
            parts=[p for p in parts if any(o.type=='MESH' and o.get('prop_kind')==kind and o.get('prop_part')==p and any(m and m.name in dirty for m in o.data.materials) for o in bpy.context.scene.objects)]
            if not parts:continue
        for view,direction in views.items():
            for part in [None]+parts:
                runpy.run_path(exporter,init_globals=dict(PROP_KIND=kind,VIEW_ID=view,VIEW_DIRECTION=direction,
                    **({'RENDER_PART':part} if part else {})))
            if damaged:
                for part in [None]+[p for p in damaged if p in parts]:
                    runpy.run_path(exporter,init_globals=dict(PROP_KIND=kind,VIEW_ID=view,VIEW_DIRECTION=direction,DAMAGED=True,
                        **({'RENDER_PART':part} if part else {})))
print('Exported home views:',kinds)
