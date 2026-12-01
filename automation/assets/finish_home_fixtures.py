"""Wait for the seven-fixture export, then rebuild all fixed room plates."""
import bpy
import json
import runpy
import sys
import traceback
from pathlib import Path
base=Path(__file__).resolve().parent
progress=Path('/tmp/home_fixtures_finish_progress.json')
source_progress=Path('/tmp/home_props_export_progress.json')
scene=bpy.context.scene
progress.write_text(json.dumps(dict(status='waiting_for_export')))
def tick():
    exported=json.loads(source_progress.read_text())
    if exported['status']=='failed':
        progress.write_text(json.dumps(dict(status='failed',error=exported.get('error'))));return None
    if exported['status']!='complete':return 1.
    try:
        bpy.context.window.scene=scene
        root=Path(scene['asset_root']);specs=json.loads(scene['prop_definitions'])
        specs['home_toilet']['parts']['bowl']['detach']=['seat','cistern']
        scene['prop_definitions']=json.dumps(specs)
        (root/'authoring_specs.json').write_text(json.dumps(specs,indent=2))
        bpy.data.libraries.write(str(root/'home_props.blend'),{scene},fake_user=True,compress=True)
        progress.write_text(json.dumps(dict(status='rendering_rooms')))
        sys.modules.pop('home_room_furniture',None)
        runpy.run_path(str(base/'render_home_rooms.py'))
        progress.write_text(json.dumps(dict(status='complete')))
    except Exception:
        progress.write_text(json.dumps(dict(status='failed',error=traceback.format_exc())))
    return None
bpy.app.timers.register(tick,first_interval=1.)
print('Room finish watcher registered:',progress)
