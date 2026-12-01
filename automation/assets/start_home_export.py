"""Export one prop per Blender timer tick, keeping the live UI responsive.

Run inside Blender with optional KINDS. Progress is a local /tmp artifact;
failures stop the job explicitly instead of retrying a destructive operation.
"""
import bpy
import json
import runpy
import traceback
from pathlib import Path

scene=bpy.context.scene
specs=json.loads(scene['prop_definitions']);all_kinds=list(specs)
queue=list(globals().get('KINDS',all_kinds[50:]))
progress=Path('/tmp/home_props_export_progress.json')
state=dict(status='scheduled',completed=[],remaining=queue.copy())
progress.write_text(json.dumps(state))
exporter=str(Path(__file__).with_name('export_home_props.py'))

def tick():
    if bpy.context.scene!=scene:
        state.update(status='failed',error='Active scene changed during household export')
        progress.write_text(json.dumps(state));return None
    kind=state['remaining'][0];state.update(status='rendering',current=kind)
    progress.write_text(json.dumps(state))
    try:
        index=all_kinds.index(kind)
        runpy.run_path(exporter,init_globals=dict(START=index,STOP=index+1))
    except Exception:
        state.update(status='failed',error=traceback.format_exc())
        progress.write_text(json.dumps(state));return None
    state['completed'].append(kind);state['remaining'].pop(0)
    state['status']='complete' if not state['remaining'] else 'scheduled'
    progress.write_text(json.dumps(state))
    return .5 if state['remaining'] else None

bpy.app.timers.register(tick,first_interval=1.)
print('Scheduled household export:',len(queue),'models; progress',progress)
