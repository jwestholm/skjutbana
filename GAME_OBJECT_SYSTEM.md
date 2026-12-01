# Game Object System — stable developer contract

This file is the long-lived source of truth for game objects from V2.25 onward.
For version-specific rationale and acceptance details, see
`V250_GAME_OBJECT_SYSTEM_PLAN.md`.

## Core rule

**Physical hit detection owns the hit coordinate. Game objects own gameplay
consequences after that coordinate exists.**

A GameObject may narrow V2.24's first physical search through its HitRegion, but
it must never invent, snap or drag a hit.

## Public imports

```python
from src.engine.game_objects import (
    GameObject,
    ObjectManager,
    ObjectGeometry,
    WorldPlacement,
    HitShapeSpec,
    BallisticBody,
    PenetrationMode,
    ProjectileProfile,
    DurabilityLayer,
    DamageModel,
    ReactionRule,
    EffectAction,
    make_static_object,
    make_breakable_object,
    make_living_object,
)
```

Games should prefer this package-level API instead of importing versioned
implementation files.

## Coordinate contract

- `ObjectGeometry`: viewport-local/game-local pixels.
- `HitEvent.game_x/game_y`: same coordinate plane.
- `WorldPlacement`: optional virtual/world semantics only.
- camera/screen/detector working-space transforms remain engine internals.
- `z_index`: render order/default hit depth.
- `hit_depth`: explicit ballistic front/back ordering.

## Object identity

- `object_id` must be unique for one live hit object.
- `generation` protects delayed shots from id reuse.
- `entity_id` groups future multipart entities.
- `part_id` names an optional hit part.
- `object_type`, `role`, `owner`, `tags` describe semantics.

Do not publish several HitRegions with the same `object_id`; use unique part
object IDs and a shared `entity_id` instead.

## Hit geometry

`HitShapeSpec` is exact gameplay collision. The corresponding `HitRegion` is
only its AABB search envelope. The exact shape is frozen inside HitRegion
metadata at PANG and later selected by `HitEvent.shot_id`.

Use polygon points for rotated/irregular collision rather than assuming
`rotation_deg` rotates an AABB.

## Lifecycle and motion

- ACTIVE: update + hit-enabled.
- DISABLED: may remain visible but no longer updates/is hit-enabled.
- REMOVED: removed from manager world.
- STATIC / KINEMATIC are implemented.
- DYNAMIC is reserved for a future physics layer.

### Shared props and debris effects

The opt-in `spawn_prop`, `PropEffects`, `DebrisBody` and `DebrisPhysics` APIs are
available from `src.engine.game_objects`. Definitions under `assets/props/` share
art and damage configuration; every instance has unique object/entity ids and
independent part state. The original target coordinate contract is unchanged.

`PropEffects` queues `object.broken` reactions. Call `flush()` only after the game's
physical query and protected POST interval have closed; call `close()` on scene
exit. The resulting metre/Y-up bodies are effects, not new hit targets. Advance
the scene's `DebrisPhysics` with elapsed seconds. Its initial scope is oriented
box/ground contact, not general rigid-body/body-body/wall collision.

Use `draw_prop_parts` / `draw_prop_debris` for Pygame, or `fragment_transforms` for
3D mesh-node matrices. `active_prop_lights` returns per-instance functional lights.
3D games must pass their own frozen projected HitShapes and resolve their own
fictional mesh depth; the default prop silhouettes are for the supplied 2D view.
`fixed` parts retain their support; `settle_on_damage` releases coherent heavy
bags without a launch impulse. An instance `heading` rotates initial debris and
its node transforms consistently. Per-game gravity/time_scale are presentation
profiles; the engine default remains 9.81 m/s². No damage amount is inferred from
a fictional ammunition label.

Skyttegrav's opt-in adapter retains damage across 80 m chunk streaming. Offscreen
piece poses are dormant; nearby pieces resume the same engine bodies. Immutable
shot meshes outlive cache eviction. `scene_hit` / `last_scene_shot` records a
spatial enemy/prop/background/miss/unresolved outcome plus canonical game XY;
legacy enemy-kill scoring stays separate. Manual binary adjudication cannot
identify a decorative prop without a measured or explicitly simulated XY.

## Projectile semantics

`ProjectileProfile` values are **gameplay tuning values**. `caliber_label` is a
name/config selector; the core does not derive real penetration or damage from
calibre names.

`BallisticBody` defines the object's gameplay material/penetration behaviour:

- `NEVER`: stops the projectile;
- `IF_POWER`: passes when remaining configured penetration power reaches the
  configured resistance;
- `ALWAYS`: always passes, while still consuming configured resistance.

`max_object_hits` bounds how many overlapping objects one game shot can affect.

## Damage

Use `DamageModel` + ordered `DurabilityLayer`s. This supports integrity, health,
armour, shield or future custom layers without adding a new GameObject subclass
for each combination.

## Events / reactions

Use `ReactionRule` for declarative object responses. Common triggers:

```text
shot.hit
damage.applied
durability.depleted
object.broken
object.died
object.destroyed
shot.penetrated
shot.blocked
```

Core actions are state/visibility/active/remove/emit-event. Audio, particles,
animation and other media/physics behaviour are `effect.requested` messages for
separate services.

Rules can filter on object state/tags, event payload and projectile tags.

Example:

```python
ReactionRule.on(
    "object.broken",
    EffectAction.spawn_effect("dust"),
    EffectAction.play_sound("crate_break"),
    EffectAction.set_state("broken"),
    EffectAction.set_active(False),
    once=True,
)
```

## Manager usage

```python
manager = ObjectManager()
manager.add(obj)

def get_hit_regions(self):
    return manager.get_hit_regions()

def update(self, dt):
    manager.update(dt)

def on_hit(hit):
    result = manager.resolve_hit(hit, projectile_profile)
```

When `hit.shot_id` is present, resolution uses the exact frozen PANG snapshot.
When it is `None` (mouse/debug compatibility), current geometry is used.

## Effect service boundary

A future sound/particle/animation system should subscribe to the manager's event
bus or consume `manager.effect_requests`. Do not put mixer, file-loading,
particle or rigid-body code into `GameObject`.

Shared props use `game_objects.props.PropEffects` on this same event bus.
`shot.hit` queues per-instance surface scars at the supplied game XY;
`object.broken` queues a bounded one-time release of authored fragment nodes.
`flush()` is an explicit post-query boundary. Drawing a frozen scene does not
advance physics or repeat the release. Structural sibling failure is still a
reaction scoped to owner/entity; it never creates another physical hit.

Prop packs live under `assets/props/*/catalog.json`. Each kind may supply several
authored views of the same metre-scale GLB. The optional 2D view-depth maps come
from those GLB triangles: visible selectable shapes and transparent composition
use the same local presentation depth. An occluded intact part remains active,
so removal of a foreground pane can reveal it. This is fictional rendering
occlusion, never a camera-coordinate prior or a replacement for measured XY.
Flat HitShape unions now allow at most 64 disconnected components, retaining
holes/gaps around occluding meshes such as a fan guard. Nested unions remain
unsupported; old shapes with eight or fewer parts keep their semantics.

`DebrisPhysics` can use bounded actual mesh support vertices rather than empty
box corners. The inertia approximation remains a box; collisions remain ground
only. Planar 2D fragments follow their mesh-plane rotation and foreshortening;
`fragment_transforms()` exposes the same body pose to a 3D renderer. Optional
fish-flop and flattening-drop reactions have finite lifetimes/contact rules.
They do not register moving debris as damage targets.

## Compatibility

Existing games do not need to migrate immediately. A game that does not use
`ObjectManager` can continue using HitInput exactly as before.

<!-- V2.25.1 OBJECT_REGION_PHYSICAL_PROPOSAL -->
## V2.25.1 physical-search note

GameObject semantics remain unchanged. The detector may balance proposals per frozen HitRegion, but exact collision, z-order, damage and penetration run only after physical HitEvent XY exists. See `V251_OBJECT_REGION_PHYSICAL_PROPOSAL.md`.

<!-- V2.25.2 REGISTERED_FRESHNESS_AUTHORITY -->
## V2.25.2 detector boundary

The object model is unchanged. V2.25.2 only strengthens physical hit authority before ObjectManager collision.

<!-- V2.25.3 CROSS_THREAD_NOVELTY_AUTHORITY -->
## V2.25.3 detector boundary

The composable GameObject schema is unchanged. V2.25.3 is strictly upstream physical
authority plumbing and recurrence handling.
