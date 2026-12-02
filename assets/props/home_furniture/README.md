# Home furniture props

51 reusable furniture kinds extracted from the seven native photographic room scenes.
Each has a GLB, named damage parts, three 2D views and per-part depth maps.
`home_furniture.blend` contains the separate assets; `placements.json` records room instances.
Furniture identity and durability are per instance, shared definitions are immutable.

Build in live Blender with `automation/assets/build_room_furniture.py` (timers;
optional `ROOM_KINDS` list for a partial rebuild), then run from the repository:

```sh
python3 -m automation.assets.finalize_room_furniture
python3 -m automation.assets.publish_home_props assets/props/home_rooms
```

The extraction rebuilds clean room plates without fixed furnishing meshes and
preserves authored loose-item alternatives. The finalizer renders three views,
GLB-node fragments and actual convex top support planes. Runtime ID masks use
visible GLB surfaces, never furniture bounding rectangles as hit evidence.

Support cascades are opt-in shared engine mechanics. This is not a general
body/body or wall collision solver. See `CLAUDE_HANDOFF_2026-12-02.md` for current
validation and remaining rendering/performance work.
