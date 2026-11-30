Shared field and range props
===========================

34 project-authored prop types. First ten field types:
  washing_machine, sandbag_jute, sandbag_olive, sandbag_pair,
  ammo_crate_wood, ammo_box_steel, ammo_tin_small, fuel_jerrycan,
  field_radio, enamel_bucket.
Earlier seven: field_lantern, green_bottle, supply_crate, drink_can,
food_tin, fish_tin, teddy_bear.
Daily-life kit: water_bottle, water_jerrycan, thermos, metal_mug, cook_pot,
ration_pouch, toolbox (separate hammer/screwdriver), firstaid_bag, backpack,
bedroll, helmet, battery_box, work_lamp, wood_bucket, plastic_basin,
cardboard_box, wire_spool.

catalog_preview.png shows all 34 with names. They are also all visible in the
native Blender scene. The timeline now demonstrates one selected terminal hit
per type, using 116 engine physics bodies. Parts that still have structural
support intentionally remain: a glass hit does not demolish a washing machine.
Bucket/mug/thermos/pot handles and caps follow the supported vessel, and both
lamp emitters switch off according to actual per-instance light state.

trench_field_props.blend is the editable authoring scene. Intact meshes,
terminal damage variants, metre dimensions, packed material textures and part
IDs are shared between GLB exports and rendered 2D part/fragment sprites.
catalog.json is the engine definition, not mutable instance state.

Damage is material-specific: glass breaks into bounded shard clusters; cans
and other metal objects dent; crate boards/lids detach with the frame retained;
sacks puncture/sag and settle as heavy coherent bags. No ammunition detonation
or flammable-liquid explosion is implied by the name of a prop. The washing
machine's heavy case remains while its glass and removable parts can break.
Water damage releases a finite handful of gravity-driven droplet meshes; this
is a visual splash, not a continuous fluid simulation. Paper and plastic have
their own torn/cracked terminal geometry. The toolbox lid releases its tools.

Use src.engine.game_objects.props.spawn_prop with a unique instance ID.
PropEffects queues existing object.broken events; flush only after the game's
protected physical query is closed. DebrisPhysics owns the shared metre/Y-up
fall/rotation/contact state. draw_prop_parts/draw_prop_debris present it in 2D;
fragment_transforms yields mesh-node matrices for 3D. No virtual hole or damage
effect proves a physical hit. Physical XY comes from the measurement system.

The trench adapter field_props.py reads the same GLBs and uses the existing
GLBDocument reader, exact frozen WorldShotMesh triangles and ObjectManager
damage contract. It does not use a 2D sprite silhouette as fictional 3D depth.
Per-instance light state derives from the surviving lamp frame/globe.

Limits: floor/support-surface contact only, no piece/piece or wall collision, no cloth solver;
2D fragments rotate their rendered view rather than synthesizing every viewing
angle. Trench floor items use local support planes; shelf/cot objects use finite
rectangles corresponding to existing visible furniture, with lower floor beyond
their edges. Packed GLB lights/emissive
materials are exported; the trench adapter has simple local illumination and
does not yet submit these prop meshes to the world's shadow-map caster pass.
Large world cover crates and some older decorations are still baked; see
PROP_INVENTORY_2026-11-30.txt. Background cars/buildings/trees/walls/doors are
intentionally outside the conversion scope.

Rebuild in Blender (runpy.run_path, repository automation/assets):
  build_trench_props.py -> build_range_props.py -> build_trench_expansion.py
  -> build_trench_daily_props.py
  export_trench_prop.py with PROP_KIND; additionally RENDER_PART for each part;
  DAMAGED=True for available terminal variants. Export at frame 1.
Then in normal project Python: python3 automation/assets/finalize_trench_props.py
sample_shared_prop_physics.py writes a NEW offline engine preview directory;
apply_shared_prop_physics.py applies it in Blender with PREVIEW_DATA.
The Blender timeline is an engine-sampled presentation demo, not another solver.

Visual references (reference only; no photographs/textures copied into assets):
  Reuters, frontline trench, Donetsk, 28 April 2023:
  https://www.reutersconnect.com/item/ukrainian-service-members-are-seen-in-a-trench-at-a-front-line-in-donetsk-region/dGFnOnJldXRlcnMuY29tLDIwMjM6bmV3c21sX1JDMkhOMEEzMlFZNw
  Existing project trench fieldwork_prop/dugout_furnishings silhouettes and
  material palette also informed the new kit. Washer is explicitly requested
  set dressing; this pack does not claim it is standard trench equipment.
No external asset license is newly assigned by this file.
