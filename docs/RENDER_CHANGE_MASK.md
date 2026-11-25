# Presented content and dense OBJECT nuisance mask (Task B)

Both facilities default off. No camera/projector process was started for this
implementation. This is CPU presentation provenance, not certified photon or
camera-exposure timing, and no physical accuracy improvement is established.

Existing image logging remains `automation.physical_render_history`, enabled by
`SKJUTBANA_RENDER_HISTORY_ROOT` pointing to a fresh prepared capture (use the
existing physical collection `--render-history` workflow). It records immutable
BGR images, hashes, CPU flip call/return, wall timestamp and shot-bound metadata
through the bounded background trace writer. It works without the live mask.

The mask uses the same engine flip hook, pixel copy and renderer-owner checks.
Enable `SKJUTBANA_OBJECT_RENDER_MASK=1` and set
`SKJUTBANA_RENDER_MASK_CONFIG=/absolute/path/config.json`. It applies only to the
dense OBJECT decision; ordinary queries and the peak model's SHADOW analysis
retain their existing behavior. Full image logging can be enabled separately.
The mask's bounded in-memory dirty-pixel history incurs a full render copy and
comparison per presentation; it is not free. There is no disk I/O in this hook.

Live calibration mapping (Task G): keep `SKJUTBANA_OBJECT_RENDER_MASK=1` and set
`SKJUTBANA_RENDER_MASK_CONFIG=live`. Alternatively point it at JSON containing
`{"mapping": "live_calibration", "timing_guard_s": 0.15}` (guard defaults to 0.15).
This uses current HitInput calibration data: `lens_model.map_camera_points` with
the parsed lens and optional screen residual polynomial, or plain homography
when the lens model is absent. Integer camera coordinates denote pixel centres.
The destination is already Pygame client pixels; no lab polynomial or projector
origin is required. Missing calibration/setup fails closed.

The saved `setup_at_calibration.window` must contain `client_surface_size`,
`sdl_window_size`, `sdl_desktop_position` and `display_index`; all must match live
SDL geometry at presentation. Camera dimensions must match `camera_frame_size`.
The complete calibration is deep-copied and SHA-256 hashed; each query binds that
hash at construction. A changed calibration invalidates in-flight queries and
clears mapping samples and presentation history, requiring fresh full coverage.
Samples are cached per crop/geometry until calibration changes or bounded cache
eviction (four entries, at most 16 MiB each); cold builds occur in the query path.
No full-camera sample map is allocated. Existing renderer-owner checks still apply.

Polynomial configuration fields (all required, existing mode unchanged):

```json
{
  "polynomial_path": "/data/skjutbana/evaluation_runs/hole_lab_20261122/cam_to_proj_poly3.npy",
  "polynomial_sha256": "REPLACE_WITH_FILE_SHA256",
  "placement_verified": true,
  "projector_client_origin": [0, 0],
  "sdl_window": {
    "size": [800, 600],
    "position": [0, 0],
    "window_size": [800, 600],
    "display_index": 0
  },
  "camera_shape": [2160, 3840],
  "timing_guard_s": 0.15
}
```

These values are illustrative, **not a usable calibration**. Verify physical
projector pixel coordinates of the Pygame client origin and current SDL geometry
before enabling. The lab's approximately (232,112) is the **game viewport** origin,
not automatically the client origin, SDL desktop origin, or viewport_rect (20,10).
Subtract the measured viewport location within client pixels to obtain client
origin in projector pixels; account for projector desktop offset and scaling.
The supplied cubic uses camera x=(x-2200)/700, y=(y-1350)/400 and terms
`[x**i*y**j for i in range(4) for j in range(4-i)]`. Camera orientation/dimensions
must match that calibration. No current placement is inferred from the lab file.
The runtime checks SDL position, client/window size and display index every flip;
changing placement or using an external/SHOT_ONLY owner invalidates this history.

The mask unions every transition from the earliest retained PRE minus the
configured timing guard through POST, including transient changes that revert.
The first unknown transition, incomplete coverage, ring eviction, camera geometry
mismatch or capture failure yields final `UNCERTAIN/render_mask_unavailable`.
History is bounded by 120 frames and 64 MiB including the previous render.
Sampling the polynomial maps camera pixel centers into client content. Pixels
outside the client are unavailable. A conservative 40 camera-pixel dilation
covers the dense filter neighbourhood before suppression and top-K selection.
Masked physical holes are intentionally unavailable; no claim of preserved
physical recall is made. The timing guard does not certify exposure overlap.
Diagnostics include coverage count, excluded pixels, mapping hash and CPU timing
qualification. Games still own rules; physical XY remains unchanged.

Reproduce software checks:

```bash
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy python3 -m automation.render_change_mask_selftest
python3 -m automation.render_change_mask_eval --out /data/skjutbana/evaluation_runs/NEW_UNIQUE_DIRECTORY
```

Frozen synthetic evaluation:
`/data/skjutbana/evaluation_runs/render_mask_task_b_20261125_02/report.json`.
Three projected-change centers present in raw top-6 become zero; the camera-only
stable change survives (1/1) and becomes top-1. Total top-6 remains six (weak filter
sidelobes remain). Excluded area 20,825/86,400 = 24.1%; one cold mask call 35.1 ms.
Saved synthetic inputs/config/source hashes make this reproducible. `_01` is
preserved as an implementation-development run with insufficient filter-support
dilation. Neither run is live-path-equivalent replay or physical validation.
The earlier lab's 759->198 false-blob result is historical, not reproduced here.
Live placement verification, exposure alignment, runtime overhead and physical
recall on animated games remain to be measured when hardware use is authorized.

Task G offline software checks (2026-11-25): render mask 16/16 tests, physical
render history 27/27, OBJECT query 43/43 and all 10 lens-model checks pass.
Synthetic lens + cubic samples differ from direct `lens_model` output by at most
0.00003052 client px after float32 conversion. A 560x400 map uses 1,792,000 bytes;
one cold build measured 99.4 ms and cached lookups averaged 0.0012 ms. Complete
480x320-output mask calls measured 71.6 ms cold and 1.20 ms median warm (five warm
calls). The selftest prints these timings; its deliberately loose 2-second cold
and 10-ms cached-lookup bounds catch gross regressions, not live latency promises.
Tests cover config forms, plain homography, placement mismatches, hash changes,
query abstention and cache bounds. These are synthetic offline checks, neither
live-path-equivalent replay nor physical validation; no accuracy claim is made.
