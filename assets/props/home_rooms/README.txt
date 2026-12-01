Household props for PANG and other games
======================================

100 individually authored household object types. Color/view variants are not
counted as additional types. Original project geometry and material recipes;
no downloaded asset licenses or external asset services are required.

home_props.blend contains the native metre-scale authoring scene. Each object
has a GLB and three orthographic sprite views (iso_left, iso_right, front).
catalog_preview.png and catalog_iso_right.png/catalog_front.png are contact
sheets. Thumbnail sizes are normalized for inspection; printed dimensions and
catalog bounds_m/height_m/footprint_m describe actual mesh measurements.

Runtime state belongs to a unique instance, never the shared asset definition.
Screens and lamps depend on their functional parts. Glass and ceramic release
mesh shards; metal/plastic/wood use their own damage states and supported parts.
The window contains twelve irregular local fracture regions across two panes:
one projectile releases only the struck region. Releases are queued once and
run after the protected shot window. Pieces settle; they are not looped rain.

Aquarium: three authored fish, clear glass, water volume and twelve spill drops.
Fish swim between protected measurement windows. Glass failure releases fish
and water, drops flatten on floor contact and fish flop briefly before settling.
This is a bounded visual reaction, not a fluid-volume simulation.

Seven room plates have real camera depth and world-space support anchors.
The 2D game uses src.engine.range_projection, the configured projector width,
height, wall distance and eye height. Object scale follows its virtual depth;
small items are never inflated to appliance size. The authored reference camera
is 50 m away; the runtime can reproject the room using its static depth map.
The introductory -/+ keys select 40..100 m. Room decorations stay separate from
fixed walls, floors and furniture. Physics does not alter physical shot XY.

Rebuild in live Blender (preserve other project scenes):
  runpy.run_path('automation/assets/build_home_props.py')
  runpy.run_path('automation/assets/build_home_props_extra.py')
  runpy.run_path('automation/assets/start_home_export.py',
                 init_globals={'KINDS': list(json.loads(bpy.context.scene['prop_definitions']))})
  runpy.run_path('automation/assets/finish_home_export.py')

The export timer yields to Blender's UI between objects. Local progress/error
files are /tmp/home_props_export_progress.json and home_rooms_render_progress.json.
Never start a second export queue while one is running. Stop on errors and
inspect state before retrying; authoring mutations are not automatically retried.

After the native queue and room rendering have completed, normal project Python:
  python3 automation/assets/sync_home_prop_metadata.py assets/props/home_rooms
  python3 automation/assets/finalize_trench_props.py --root assets/props/home_rooms
  python3 -m automation.assets.bake_prop_depths assets/props/home_rooms
  python3 -m automation.assets.build_home_gallery assets/props/home_rooms
  python3 -m automation.home_props_selftest
  python3 -m automation.home_rooms_preview --output /tmp/NEW_UNIQUE_RUN
  python3 -m automation.home_aquarium_preview --output /tmp/ANOTHER_NEW_RUN
  python3 -m automation.home_props_gpu_preview --output /tmp/THIRD_NEW_RUN
  python3 -m automation.assets.publish_home_props assets/props/home_rooms

PANG selects this pack only when ready.json matches the complete catalog and
room manifest. Starting another export invalidates that build marker. Rebuild
and recheck before publishing it again; this is an asset-build gate, not a
physical detector accuracy certificate.

These are software asset, gameplay and physics checks. They do not measure
projector/camera physical hit accuracy. The physics solver has no body/body or
wall collisions; 2D solid fragment views remain a presentation approximation.
