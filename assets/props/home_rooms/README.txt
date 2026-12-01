Household props for PANG and other games
======================================

107 individually authored household object types (100 loose items + 7 fixtures). Color/view variants are not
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
small items are never inflated to appliance size. Camera-profile rooms use a 50 m apparent-scale reference plane; their
wide-angle architectural camera is inside the room. RGB and axial depth plates
share that calibration with perspective GLB props and fragments.
The introductory -/+ keys select 40..100 m. Room decorations stay separate from
fixed walls, floors and furniture. Physics does not alter physical shot XY.

Rebuild in live Blender (preserve other project scenes):
  runpy.run_path('automation/assets/build_home_props.py')
  runpy.run_path('automation/assets/build_home_props_extra.py')
  runpy.run_path('automation/assets/build_home_fixtures.py')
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

Distinct room architecture (2026-12-01)
-------------------------------------
home_rooms.blend contains seven native room scenes, separate from the prop
library. Living/bedroom use original botanical wallpaper; study pinstripes and
hall patterned paper/panelling. Kitchen/bathroom/utility have washable finishes.
Furniture, rugs, curtains and ceiling fixtures vary with the room. Ceiling
lamps, extractor, basin/tap and toilet are shared destructible props; they are
not baked into the fixed room image. Lamp damage switches off only its own
emitter. Large furniture, walls, floors and architectural trim remain fixed.
Original patterns/geometry are authored here, not copied from reference photos.

Support anchors match metre-scale tops: 1.50 x 0.70 m coffee table (0.42 m high),
1.80 x 0.90 m dining table and 1.70 x 0.70 m desk (both 0.74 m high). Floor
footprints exclude furniture, appliances and large bedroom/living furniture
use dedicated bays, and
spawn placement rejects substantial occlusion by the fixed scene depth map.
Optional kinds are resampled when no legal bay fits the current distance;
backtracking places kinds with the fewest actual candidates first.
The shared engine height callback supplies finite table/shelf/bed/sofa contacts
for debris; it remains a heightfield, not body/body or wall collision physics.

Reference photographs, consulted for layout and material relationships only:
- Swedish living room, floral wallpaper, sofa/table/pendant:
  https://www.hemnet.se/bostad/villa-5rum-sodra-vi-vimmerby-kommun-syrenvagen-10-21293230
- Prairie dining room, timber table, patterned walls and pendant:
  https://www.vestige-home.com/portfolio/prairie-in-goshen
- Bathroom vanity, tiles and ceiling lighting:
  https://tiles.co.nz/tile-blog/tile-tales-behind-the-design-of-precision-homes-showhome-in-pukekohe-with-designer-alisha/

Photographic camera rebuild (2026-12-01)
--------------------------------------
Canonical front-view authoring layouts are retained in layouts.json.
Generate six-room placements in normal Python:
  python3 -m automation.assets.prepare_photo_placements
In Blender, rebuild living with build_home_room_realism.py and EXPORT_PHOTO=True;
convert_home_photo_rooms.py exports the other six rooms through a yielding timer.
Do not start a second conversion while /tmp/photo_room_conversion.json is running.
photo_KIND.blend preserves each native scene. photo_KIND.png and its depth NPZ
contain fixed architecture only; destructible objects are real runtime GLBs.
Then run the software checks above and republish ready.json.
The camera renderer requires moderngl with EGL support. Legacy sprite views are
still shared with other games; the camera path renders real fragment transforms.
