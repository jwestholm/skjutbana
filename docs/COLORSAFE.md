# Colour-safe display and flash shapes (engine features, 2026-11-25)

Two opt-in engine mechanics that make holes visible to the camera without changing game rules.
Games only **declare** what they want; the engine does the work in the last step before every display flip.
Default for every game is unchanged behaviour (`colorsafe = "off"`, flat flash).

Background: the camera sees projected light almost only through green
(camera level ≈ 16R^2.2 + 115G^2.2 + 35B^2.2 + 37). A hole is only visible where light is projected
behind it; dark areas are pure camera noise, and pure red is black to the camera. See docs/COLOR_GUIDE.md.

## 1. Colour-safe display (`src/engine/colorsafe.py`)

"Lighter for the computer, not for the eye". Per-channel lift `floor + (255-floor)*x^gamma`. Low-green colours
(reds, blues, magentas) also get green up to `green_ratio*max(R,B)`, blended by `green_mix`. Bright colours are nearly
unchanged and red still looks red.

| preset | floor | gamma | green_ratio | green_mix | use |
|---|---|---|---|---|---|
| `off` | – | – | – | – | default, original colours |
| `mild` | 32 | 0.80 | 0.40 | 0.50 | almost invisible to the eye |
| `medium` | 48 | 0.65 | 0.50 | 0.60 | good compromise for darker games |
| `strong` | 64 | 0.50 | 0.55 | 0.70 | dark games; ≈ Can Shootout's background gamma |

**How a game opts in.** Set a class or instance attribute on the game:

```python
class MyGame(...):
    colorsafe = "medium"      # off | mild | medium | strong; may be changed at any time (e.g. cut-scene -> "off")
```

`GameScene.colorsafe` and `OverlayScene.colorsafe` forward the game's value. Any scene may define its own value.

**Where it runs.** `display_floor.apply(surface, scene)` is the last step before flip in all three render loops
(`app.py`, `shot_async_v2224`, `shot_critical_v2223`). Images, video and backgrounds are all covered automatically,
because the transform works on the finished frame.

**Exemptions.** These are never transformed: scenes with `display_floor_exempt = True`, and the ArUco auto-calibration
(`_auto_cal_phase`). The precision flash and the object glow are painted before `apply`, so they are transformed as
well. They are already bright and change only slightly.

**Overrides.**
- Env `SKJUTBANA_COLORSAFE=off|mild|medium|strong` overrides every game. Use it for testing or for running all games
  colour-safe.
- The older env floor `SKJUTBANA_DISPLAY_BLACK_FLOOR*` still runs after colour-safe.

**Cost.** About 15–20 ms per 1024×768 frame (numpy LUT). For static backgrounds,
`colorsafe.load_image(path, preset)` converts once at load time instead. In that case keep the scene at `"off"` to avoid
a double transform.

**API.** `apply_array(rgb, preset)`, `apply_surface(surface, preset)` (in place), `load_image(path, preset)`,
`preset_for(scene)`, `camera_level(rgb)`.

### Measurements (reproducible)

**Model** (`automation/game_color_check.py` frames). Share of the game area below camera level 80, off → strong:

| game | off | strong |
|---|---|---|
| kompetensprov | 82 % | 41 % |
| range_target | 77 % | 12 % |
| shootdontshoot | 75 % | 18 % |
| pop_the_balloon | 85 % | 65 % |
| can game | 45 % | 24 % |

On the 125-colour matrix the same share is 47/30/19/10 % for off/mild/medium/strong.

**Projector, static stills** (2026-11-25):
- Each game frame was shown for 3+3 camera frames.
- Measured: false blobs between the two halves, and recall of 60 injected 12 %-deep hole stamps.
- Method: hole-lab `fair_eval`. Frames are in `/data/skjutbana/evaluation_runs/hole_lab_20261122/colorsafe/`.

| game | preset | camera gray | false @0.08 | found @0.08 |
|---|---|---|---|---|
| pop_the_balloon | off | 35 | 3570 | 57/60 |
| pop_the_balloon | mild | 59 | 1420 | 58/60 |
| pop_the_balloon | medium | 82 | 170 | 59/60 |
| pop_the_balloon | strong | 109 | 1 | 59/60 |
| shootdontshoot | off | 73 | 1566 | 58/60 |
| shootdontshoot | mild | 105 | 214 | 59/60 |
| shootdontshoot | medium | 125 | 28 | 58/60 |
| shootdontshoot | strong | 143 | 0 | 59/60 |

Conclusion: **strong** removes the camera noise on dark games, and **medium** is enough on medium-dark games.
This was a static-image test. It is not a live shooting validation.

## 2. Colour-safe as a gentler alternative to the white flash (planned, not built)

A fast game (for example the trench game) could switch to colour-safe only around the shot, instead of flashing.
This needs a reference strategy, because PRE and POST must be lit the same:
- either keep the presented-frame history / render-change mask (docs/RENDER_CHANGE_MASK.md),
- or briefly freeze the colour-safe image before and after.

Until that is built, use either a permanent `colorsafe` preset or the precision flash.

## 3. Precision-flash shapes (`src/engine/precision_flash.py`)

| attribute | values | meaning |
|---|---|---|
| `precision_flash_shape` | `"flat"` (default) / `"muzzle"` | uniform pale-yellow flash, or a radial "muzzle flash" |
| `precision_flash_center` | `(fx, fy)` window fractions, default `(0.5, 0.5)` | where the muzzle flash is brightest (for example towards the enemy/target) |

**Muzzle shape.** Full flash colour at the centre, falling to `muzzle_edge_level` (0.60) of the colour at the farthest
window corner (`(1-edge)*t^1.5` profile).
- The reference flash and the burst flash always use the **same** shape and centre, so the ratio image cancels the
  gradient.
- Changing the shape or the centre retires the reference, and the next shot costs a new reference flash. Keep the
  centre fixed per round or scene; do not move it per shot.
- The evidence floor follows the darker edge (`muzzle_lit_fraction` 0.40 instead of `lit_fraction` 0.6).
- Settings `precision_flash.muzzle_*` in content/settings.json can override this, like the other FlashConfig fields.

**Projector, static stills** (2026-11-25, same `fair_eval` method; frames in `.../hole_lab_20261122/muzzle/`).
Results at threshold 0.08:

| variant | region | camera gray | false | found |
|---|---|---|---|---|
| flat | centre (r<0.5) | 166 | 0 | 59/60 |
| flat | outer (r≥0.75) | 162 | 0 | 59/60 |
| muzzle (edge 0.60) | centre | 159 | 0 | 59/60 |
| muzzle (edge 0.60) | outer | 139 | 0 | 59/60 |
| muzzle (edge 0.45) | centre | 156 | 0 | 59/60 |
| muzzle (edge 0.45) | outer | 129 | 0 | 59/60 |

The muzzle shape detects as well as the flat flash, even out at the edge, and the total light is lower.
These are stills only. No live flash shots have been run with the muzzle shape yet.

## 4. Per-game settings (to be decided game by game with Jimmy)

Nothing is applied yet; every game is still `off`/flat. Suggestions from the measurements:

| game | colorsafe | flash shape | note |
|---|---|---|---|
| pop_the_balloon | strong | – | darkest game (85 % < 80) |
| kompetensprov_ak | medium/strong | muzzle at the target | static, calm |
| range_target | medium | muzzle at the target centre | shots aimed at the centre |
| shootdontshoot | medium | – | |
| can_shootout | off (own bright palette) | – | already reworked 2026-11-22 |
| light_targets (PANG/Ljusjakten) | off | object_glow | own highlight system |
| infinite_trench | (later: colour-safe at the shot, §2) | muzzle towards the enemy | fast game |

Selftest: `PYTHONPATH=. python3 automation/colorsafe_selftest.py` (colour-safe and muzzle shape).
