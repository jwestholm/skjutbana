# Snögubbar burst candidates against the final F9 audit — 2026-12-04

Read-only comparison of the live log and final board audit from one Snögubbar
round. Detector settings and live decisions were not changed.

## Result

Five completed A35B burst records emitted 11 candidates. All 11 were annotated
`motion=true` by the existing render-motion lookup. Three candidates repeated
within 8 camera pixels across different burst records. The candidate at
`(2076, 1239)` was repeated in bursts 1, 2 and 4.

The final F9 comparison reports one new mark inside a target, at camera XY
`(1749.3, 1354.0)`, and one new mark outside the targets, at `(1735.2, 1333.1)`.
The nearest burst candidate to the target mark is 346.3 camera pixels away.
None of the 11 candidates matches the target mark. The candidate annotations
therefore reveal a strong motion-correlated false-candidate pattern in this
round, while the detected set also missed the F9-confirmed target-area mark.
Motion veto by itself would reject every candidate and would not recover that
missed mark.

The six game-owned shot IDs in the board audit all ended `UNKNOWN` with
`dense_no_accepted_dot`. The wider engine event log has 47 audio shot IDs, so
audio IDs cannot be equated to fired projectiles. F9 identifies only one
possible missed physical hit, which is not enough to claim a burst recall rate.

## Reproduction

Source session: `/data/skjutbana/source_sessions/20261204T211721Z_72275b80/`.
Application log: `/data/skjutbana/real_session_logs/20261204T221720.log`.
Final audit: `/data/skjutbana/board_audits/20261204/222208_manual/audit.json`.

SHA-256:

- Application log: `61e1f1101ceecfac416c0177e17a4d2bc3ffbb3596e83fb03c5a21a89cf36e1e`
- Audit JSON: `02f33415eb0f58f824b38eedc85c75dde05e11ef2727dbe249fd09c312d8daf7`
- Camera index: `f62b4c46f0668a832dcb32c8427d57daa3a1d7770ec5821bef9f00ad659fcd43`
- Audio index: `993be1f074dcd7dce06b86d03628c5c14b7b33ff6f35a13270b2982534a091ec`

This is a single live round in an animated object game, not a CO₂ firearm
validation. It supports a focused follow-up on motion-correlated burst
candidates and confirms that a blanket motion veto cannot be promoted. It does
not establish what fraction of the candidate pattern came from projected
animation versus other image changes.
