Russian infantry visual — Blender 5.3

russian_infantry.blend is the editable source of the current tactical/soldier.glb.
Original body/texture attribution is in ../assets/characters/tactical/ATTRIBUTION.md.

Preview at 24 fps (named timeline markers):
1–48 idle, 49–96 walk, 97–144 run, 145–216 raise weapon and aim,
217–288 fire/recoil, 289–336 get down, 337–408 prone aim,
409–456 get up, 457–528 fall, 529–576 settled corpse/released rifle.
Get-down/get-up transitions are Blender demonstrations; they do not add AI
state transitions to gameplay. Fall/release samples use collect_instances.
The preview is baked from TacticalEnemyRenderer.living_palette, using anatomical
bone rest matrices. The game still supplies 16 deformation matrices directly;
its GLB bones intentionally have identity rest/inverse-bind matrices.

Rebuild the action preview:
python3 assets/games/infinite_trench/3d/authoring/sample_actions.py
Then run preview_actions.py with runpy.run_path inside Blender. The native
BLEND contains all baked keys and needs no scripts just to play them.

The authoring sequence used on the original imported body was:
redesign_soldier.py -> refine_soldier.py -> export_soldier.py -> pack_soldier.py.
The first two modify the mesh and are not idempotent. Do not rerun them on the
finished BLEND. Intermediate work is in /tmp/trench_soldier_redesign; the native
BLEND packs the final textures and rig and does not need those intermediates.

For a new game export from the finished native BLEND, run only the rest snapshot
section of export_soldier.py in Blender (before '# Authoring rig:'). Its name
mapping supports the native anatomical bone names. It writes skin.npz,
materials.json and base-colour images under /tmp/trench_soldier_redesign.
Then run:
python3 assets/games/infinite_trench/3d/authoring/pack_soldier.py \
  /tmp/trench_soldier_redesign /tmp/russian_infantry.glb

Validate with GLBCharacter and automation.trench_rig_selftest before replacing
the game asset. The last material primitive must be the complete weapon, for
the existing dropped-rifle/contact sampler. pack_soldier.py preserves this.

Runtime cost: 83,156 exported vertices, 144,024 triangles, 13 material batches;
7,050,272 resident vertex/index bytes. Shader/load smoke check used software
EGL (llvmpipe), not a live FPS acceptance run.
