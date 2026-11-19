# Decisions: fujix, export, climate and glaciers (2026-10-26 to 2026-11-17)

## 2026-10-26 — Fujix layout (collage of real GLO-30 regions)

- The 64 km map's 32 m surface is a collage of pieces cut from accepted `context-v5`
  regions, not a painted or primitive-spec layout. Pieces are blended per region and across
  regions with a Laplacian pyramid; class borders are dithered with blue noise.
- Fujix skips the L1 and L2 models: the collage itself is L2 (and its `l1`).
- Only regions in `context-v5/release.json`. The owner rejected Timanfaya, Lofoten and
  Algodones; never use them.
- Judgment constants: piece scale 1/1.5 to 1.5; coast at least 4 km inside the map edge,
  seabed about -200 m at the edge; pass dips Gaussian, sigma 1 km, at most 300 m deep.
- Flight bands replace Fujion's tiers: clearance 200 m, band tops 1,500 / 2,500 / 3,700 /
  4,500 m (low, middle, high, top). Passes are checked as the lowest band that reaches them
  from the sea. Fujion's `[tiers]` layouts must keep working.
- Volcano: rim about 5,000 m and the highest point by at least 400 m; caldera about 2.5 km
  (target later recorded as 2 km diameter, floor 4,220 m, breach azimuth 325°).
- Pieces placed on their real landforms (Kibo's caldera at the centre, Grand Canyon running
  east-west with both rims inside, Milford's mouth facing the sea, Na Pali cliffs on the NW
  coast, Ha Long towers in the southern bay). Every coastal piece's own sea faces the map's sea.
- A world description (`description.json`/`.md`, schema world-description-v1) measures the
  layout's targets on any surface; the owner reviews pictures plus that description, Yes/No.
- Each tuning build gets a new numbered directory; old builds are deleted only on the owner's
  word. `fujix-collage-55` is the accepted layout.

## 2026-10-27 — Fujix chain from the collage

- L3 always runs in bands (8,192 m, 1,024 m halo, cross-faded as in L4): whole-map L3 needs
  about 25 GB RAM, over the 15 GB host.
- Windows whose ground is all below -50 m (`DEEP_SEA_M`) are not diffused; they keep the
  refined coarse ground. Exact at L3 (which already blends to coarse below -5 m), and saves
  little time but is free.
- Classifier-free guidance only in windows touching the chosen classes; guidance on class 19
  (Grand Canyon) adopted after a clean comparison. The Grand Canyon class experts are weak at
  L3.
- An L4 crop-edge river failure (river 574) was judged a crop artefact, not a model fault.
- Per-band 1 m classes stored as uint8 (about 0.8 GB less at 64 km).

## 2026-10-28 — Export manifest v2 (rulings)

- Procedural 2 m game layers (densities, snow, dithered biome and land cover) are computed in
  Python at generation time (`game_layers.py`), not in the Rust exporter. Reason: the cover
  sampler, warps and blue noise are numpy code; porting would duplicate or change them. The
  exporter only converts, and re-export needs no recompute.
- Every level comes from a global pyramid, nothing decimated: area mean (`[¼,½,¼]²` on a
  nested sample lattice) for heights and continuous layers, weighted mode for classes (ties
  keep the centre class, else the lowest id). This overrode the export guide's "nested
  decimation" default; the guide was updated.
- `water-body` is sampled, never averaged: the centre's body if wet, else the footprint's most
  common wet body; coverage > 0 always has a body.
- Body ids are renumbered to dense 16-bit export ids (sea 1, then world-id order); world ids
  overflow 16 bits at 64 km. `description.json` keeps `world_id`. Over 65,535 bodies fails.
- Lakes and sea take their level at every level; rivers the same-body footprint mean.
- Water surface beyond the 4-texel shore extension is code 0 (no surface), not the ground
  height. It cut the 64 km estimate from 8.5 to about 5.6 GB (spec 4-6 GB).
- "Surface at or above bed where wet" is a hard check at the finest level only; coarser
  levels report `coarse_wet_below_ground` (mixed shore texels).
- Land cover: hard rules became ramps picked by blue noise per texel. Land-cover water uses a
  hard rule at wet share 0.25: dithered water broke narrow rivers into dots, and 0.5 broke
  1 m rivers into dashes (1,305 vs 433 pieces). Snow is suppressed on that water too.
- Biome comes from the layout classes as the cover sampler reads them, not the model's
  `classes.u8` (Fujion's is in 128 m squares).
- Binary `water`, `snow-ice`, `vegetation` masks dropped from the export. Not exported:
  shoreline distance, type fractions, velocity, `hollow`, `treeline-margin`, `needleleaf`.
- Missing water file means no water in that tile; aprons beyond the world edge clamp.
- A failed export check fails the export and nothing is published.
- Order ruling: Rust tasks first, Python edits only after the L4 run had loaded its modules,
  since L4 imports cover code at launch.

## 2026-10-28 to 2026-10-31 — First full fujix L4 run (band hydrology v2)

- Hydrology ran inline per 1 km L4 band. Each failing band got a reproduction
  (since deleted) and a targeted fix; fixes had to keep earlier repros
  byte-identical.
- A hydrology failure no longer stops diffusion; it raises at the end. A stage watchdog was
  first added in Rust, then replaced by a Python subprocess timeout (review I4), because the
  Rust exit killed library callers too.
- About 76 stray sink streams in band 15 accepted as cosmetic; a rerun would cascade.
- Review of the 20 fix commits: unbounded repairs (I1-I3) made visible as report figures, not
  limited, because the delivered world had to stay byte-identical. Limits deferred.
- Owner review of `fujix-55-l4` found seam cuts near water: hydrology trenches ran along band
  seam rows, up to 205 m deep. `elevation-raw.f32` had been deleted at L4 end, so a fix needed
  the 60 h diffusion again. Decision: L4 keeps its raw surface from then on, and hydrology can
  rerun alone (`--hydrology-only`). This is the origin of "keep expensive intermediates".
- Owner stopped the relaunched 60 h run after three bands: prove the fixes first. GPU E2E
  windows over the bad seams and the Grand Canyon became a precondition for relaunch.

## 2026-11-01 to 2026-11-05 — L4 v2 rerun and seam rulings

- The 60 h diffusion launched with a pinned hydrology binary; hydrology fixes continued in
  parallel and ran afterwards with `--hydrology-only`, since raw was kept. A stopped rerun
  resumes with its pin; switching needs `TOPOGRAPHY_BIN` or `--restart`.
- `--hydrology-only` keeps going past failed bands and lists them all, so one survey pass
  finds every failure.
- Seam rule compares what hydrology changed against the raw surface, not slopes: 5 m plus
  tan 35° per row over 4 rows.
- Lake and sea depth is not a seam step; carve to level beside a taken lake or sea.
- Rivers keep banks at water in the last core rows so the next band gets consistent banks; the
  carved side keeps a 35° slope there.
- A river may stand up to 1.0 m below taken water it joins when a taken bank holds it (named
  tolerance, reported).
- Raises beside a taken river are capped by the step rule; the cascade side caps instead of
  exempting.
- Coarse paths are not cut below the 30 m carve floor. A backwater lake on the floor was tried
  and rejected (it floated lakes 57-212 m above ground). Final rule: a coarse river whose 1 m
  ground climbs more than 30 m ends in the hollow before the climb as a normal sink or lake.
  Reason: a 75-320 m burned trench is worse than an early river end.
- Chain-only passes accepted for bands whose north neighbour failed.
- `check.sh` made offline-safe after a GLIMS outage hung it, then run in a loopback-only
  network namespace.
- Outcome: all 64 bands passed, seam audit 0 columns, `fujix-55-l4v2` exported. A straight,
  stair-stepped coarse-path river at E49249 was noted as an artificial look.
- This band-wise hydrology was later replaced by hydrology v3 (whole-world tiles).

## 2026-11-07 — Stair-stepped scarps from the fine river corridor

- Cause: 4 m paths stuck on the edge of a one-coarse-cell corridor, burned down to the 32 m
  cap, then widened to 35° walls.
- Fix: widen a river's corridor (up to 3 rings) where its path is stuck on the edge with lower
  free ground outside. Expert: approve with changes.
- Rejected: limiting burn depth or letting the cap follow the 4 m valley (breaks the coarse
  water contract, leaves a shallower stair); dropping the corridor (rank order and
  confluences need it).
- Parked: the 32 m hydrology cuts one-cell trenches up to 24 m below l2_raw; fixing it belongs
  to the 32 m stage and changes every river.

## 2026-11-11 to 2026-11-13 — 1 m climate, snow and frozen lakes

- Owner ruling (option A): runoff from the moisture field with evapotranspiration loss
  (`runoff_threshold` 0.35), stronger lake evaporation in dry regions (`evap_dry` 8 at
  moisture ≤ 0.10, 1× from 0.25). Climate applies only at the 1 m level.
- A lake more than half glacier is ice.
- Snow and glacier cells give meltwater only (energy-limited, 0.05 of mean runoff); cold zones
  of snowy 128 m blocks cover rock ribs inside snowfields.
- Review found side effects: frozen lakes vanished as dry pits, lakes dried down, rivers below
  the snow lost their water. Owner choice "full flow, no snow streams": cold ground keeps its
  full flow but carries no river label; frozen lakes stay at their level as flat ice sheets
  (kind `ice` in the export, snow/ice in game layers, not water in `water.u8`).
- River labels are hidden only on snow/glacier cells or a box share ≥ 0.5 (the cheap fix),
  not a second warm-only discharge; rivers are linked across snow gaps.
- Short river trees (< 300 m, `snow_stub_m`) that flow back under snow are dropped; their
  pools stay lakes. Some warm-ground stubs go too; accepted as the rule working.
- Ground is never changed by these rules (water edits only by process).

## 2026-11-16 — Export v10 owner decisions

- Glacier fill only for ice bodies at or above the local snowline; others stay flat lake ice.
- Rills: keep all, tag each body with drainage, gradient and a steep/falls flag; no dropping.
- Class layers: top-2 ids plus weight replace the dithered biome and land-cover layers.
- `water-surface`: snapped height encoding (0 m is a code) plus its own wrapped 2 cm encoding.
- Description ids must come from the world's own 1 m hydrology (the 4 m fallback had wrong
  ids for every lake and river).
- Normals apron 2 by default, roughness opt-in. Partial export reuses unchanged layers.
- Talus as a source/sink slope band; riparian band only in dry biomes (land-cover class 21);
  temperature from per-region sea-level `temperature_c` with a 6.5 °C/km lapse.
- Deferred to the next world: river-mouth notches (fix in cascade before the next raw run),
  steep final reaches (stronger trunk incision at 32 m/4 m), slope-aware rill pruning,
  4-connected channels.

## 2026-11-16 to 2026-11-17 — Glacier fill in water finish (v1 to v6)

- Glaciers grow per lake from its own spill with a plastic (Nye) surface and flatten toward a
  per-lake ceiling (`level + clamp(0.04·√area, 4, 30) m`), so the edge is a contour and makes
  no moat.
- v2 (one valley glacier per lake chain) rejected by the owner: it spilled over cols, grew 5 km²
  from small lakes, read as a smooth dome. Rule since: no ice over a divide
  (`glacier_captured` must be 0); chains do not merge.
- Lakes with a divide within 3 m of their level stay lake ice; a glacier leaving over 5 % of
  its lakes bare is skipped.
- Owner decision: roughness after routing. Water routes over a smooth (blurred plastic)
  surface; crevasses, hummocks and seracs exist only on the published rough elevation and hold
  no water. `flow.u8` and `discharge.f32` follow the smooth surface by design.
- v5 (implementation review): later glaciers must not overwrite earlier ones' relief (new check
  `glacier_flat_relief`); marginal crevasses oblique; glacier cache key includes the code.
- v6 (world failures on 187, 195): closed lakes spill at the col of their whole depression; pits
  join a bowl only if they spill under its ceiling; a glacier whose fill would bury another lake
  is skipped; the builder runs per-glacier checks and reverts failing glaciers instead of
  failing the world.
- Finish keeps both the carved ground's m3 and the glacier m3; the driver refuses to delete a
  work directory over 10 GB without `--wipe-work`.
- Without `--layout` the finish is byte-identical to before.
- Outcome: finish run 2 passed (35 glaciers, 4.33 km², 577 reverted); export fujix-55-l4v10.

## 2026-11-19 — Smooth mountains: slope-aware form channels

- Owner: SW fjords and alpine arm of l4v10 smoother than expected, ridgelines too few and
  too round. Measured cause: the roughness form channel at generation was one class median,
  while training took it from the truth and real roughness grows with slope. Steep windows
  got about half their real detail; gentle ones got too much. Erosion (final vs raw
  0.00-0.03 m RMS), source age and sampling steps were ruled out
  ([report](../reports/mountain-smoothness-2026-11-19.md)).
- Fix without retraining: per-class lines of roughness and flat share against log2 coarse
  slope (`forms --fit`), used by the chain, L4 and the gates by default; `--forms table`
  reproduces older worlds. The class gates now report the own-class amplitude ratio,
  reported but not gated: rank alone passed models that halved rough classes.
- Not done: a per-area detail map (log2 roughness offset from the layout) as the owner's
  intensity control; an amplitude gate; the world rerun.
