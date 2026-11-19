# Decisions: hydrology (v2, v3, river banks)

Durable rules, in force now:

- **Water edits terrain only by process** (owner, 2026-11-08, overrides everything else).
  Erosion lowers ground where water flows and deposition raises it where water pools. The
  only other edits allowed are performance shortcuts needed to finish in acceptable time and
  fixes for band or tile seams. No raise, flatten or cut exists just to make a check pass. A
  check that was only kept green by such an edit becomes a figure.
- **One water model, no hacks** (owner). Water is one field: each cell has a ground height,
  a water surface or none, and a discharge. Lakes and rivers are labels read off that field.
  They are never objects that shape it.
- **Coarse guides, fine decides** (owner, 2026-11-05). A coarser level influences finer ones
  only through the terrain it hands on. Each level's own water model sets courses and levels.
  Coarse-vs-fine comparisons are figures and are never imposed.
- **Straight and parallel rivers made by the pre-hydrology terrain are fine** (owner,
  2026-11-06). `straight_runs`, `straight_share` and `parallel_rivers` are figures.
- **Inland lakes below sea level** are allowed only far from the coast in hot, dry classes
  (owner, 2026-11-06). Elsewhere a basin's level is floored at min(0 m, its spill): the
  coastal water table.
- **Keep raw diffusion outputs** (L3 4 m raw, L4 1 m raw), so hydrology can be redone on the
  CPU without a GPU rerun.
- A hydrology-expert subagent reviews every hydrology spec, plan and implementation, along
  with its real-terrain output.
- Hard checks have thresholds, never exemptions.

## 2026-10-26 — Hydrology v2: object hydrology in Rust (superseded)

- Move water from Python cascade functions into a Rust `world hydrology` at 32 m, 4 m and
  1 m. Water is a surface height, wet where surface > ground, with one level per lake id and
  a surface that never rises downstream.
- Depressions not kept as lakes are breached by a least-cost cut, not filled. Lake budgets
  are per-class shares from a shared TOML. Rivers start at 10 / 0.5 / 0.05 km² at
  32 m / 4 m / 1 m. Width ∝ Q^0.5, depth ∝ Q^0.4.
- Discharge is drainage area weighted by precipitation from a 128 m Smith–Barstad
  orographic model, with wind from the SW for fujix. Downwind moisture depletion and p95
  scaling were added because rain on the volcano alone did not make a wet SW half. Both
  survive in v3's moisture.
- A few implicit stream-power iterations at 32 m. Finer levels hold the coarser network
  fixed and only add tributaries.
- Rulings made during the work: a 30 m breach cap (deeper basins became lakes at spill −
  30 m); glacier-majority basins stay dry ice; lips beside lake exits raised to the level;
  breach trenches widened by a slope limit; steepest-descent D8 after breaching.
- Outcome: fujix-55-l4v2 showed dams at lake exits, doubled rivers in the canyon, straight
  and 45° rivers, faceted planes and over-carving. The 2026-11-05 expert diagnosis traced
  each one to a v2 rule: breach slots cut to spill − 30 m at 32 m, lips raised at 4 m exits,
  4 m paths imposed on 1 m ground, shortest-path routing, 35° trench widening and frozen
  north band seams. The 1 m diffusion copied the 32 m and 4 m defects into the raw surface,
  so fixing 1 m alone could not remove them. The cause was architectural: separate objects
  plus local rules (about 12 k lines with dozens of seam exemptions). v2 was replaced by v3
  and deleted in Plan B.

## 2026-11-05 — Hydrology v3 design: one water field at every level

- Chosen: the expert's option C2, exact global hydrology at each level with local shaping
  only. Rejected: patching v2 (C1) and GPU pipe-model hydraulic erosion as the source of
  truth (too slow to converge on lakes). Shallow-water simulation stays out of scope, except
  maybe as a later cosmetic pass.
- Ground is never raised. Erosion lowers it at 32 m and 4 m, breaching at all levels, and
  channel carving at 1 m. (The 2026-11-08 owner rule later allowed deposition.) The
  priority-flood fill is used only for routing and never becomes ground, because filled
  pits make flats and facets.
- Depressions: a hybrid least-cost breach (Lindsay 2016) when the cut is small against the
  fill and under the level's cap. The breach is a graded gorge, never a slot: at least 20 ×
  depth long and 3 cells wide. Otherwise the depression holds water.
- Lake levels come from a per-class ratio r ≈ P/E with A_lake = r · A_catchment, solved
  with Fill-Spill-Merge (Barnes 2020) over the depression hierarchy. r replaces v2's lake,
  tarn and dry shares. With r = 0 a basin is a dry playa, which makes dune hollows and
  dolines dry.
- Flow: a Horn-gradient fall line with a dithered pick between the two bracketing
  neighbours (steepest-neighbour D8 draws axis and 45° rivers). Lakes and flats are one
  node. Exact tiled passes follow Barnes 2014/2016/2017. No discharge is injected from
  coarser levels.
- Outputs keep v2's file names and formats, so game layers and export stay unchanged.
- Regenerate from 32 m through L3 and L4 (about 35–41 h of GPU). Stage gates: (1) windows
  and tiling exactness, (2) the 1 m world on the old l4v2 raw, (3) 32 m + L3 + 4 m, (4) L4
  test squares, (5) full L4 → 1 m water → export.
- The expert spec review changed the design before planning. Forcing 4 m lake levels on
  1 m makes dams, and 4 m discharge injection double-counts: both were dropped. Without
  uplift there is no steady state, so erosion gets a fixed budget. Real-interior K is low
  because all of fujix is real pieces. Pits are not filled into the ground.

## 2026-11-05 — Plan A rulings (1 m water model)

- New `water-v2.toml` holds only r and settings (v1 was kept for the v2 path). All sums that
  cross tiles are integers, so the tile split cannot change any result.
- Q → m³/s factor 0.56 per km² at mean rain. This is a width setting that makes the largest
  river about 30 m wide; the literal model rain made channels about 2× too wide. Channel
  w = 3·Q^0.5, d = 0.3·Q^0.4, total breach + channel cut capped at 2 m.
- Lake label: ≥ 0.3 m deep and ≥ 2000 m² (raised from 500 to avoid lake speckle at
  dirigible scale). Smaller bodies are ponds: routed, but unlabelled. A small pool on a river
  is labelled as the river.
- r tuned after the first review: karst 0.02, cinder 0.03, canyon classes 0.05 (class 2
  0.1), glacier 1.0, badlands and dunes 0.
- Lake cap at 50,000 bodies (export limit 65,535). A zero-depth depression (a flat with an
  outlet) is never closed.
- A third model run (m3) on the final ground drives the discharge, the flow layer and the
  checks.
- Per-tile exact contraction keeps the global graph in memory. The expert's
  settle-check-reinsert loop was rejected after measuring pit density.
- Tile 2048, 4 threads. Exactness was proven by comparing tile 2048 with tile 8192 on a
  16,384² window; a single tile at 16,384² does not fit in 15 GB.

## 2026-11-06 — Gate 1 and 2 rulings (Plan A shipped)

- **GPU bank relaxation dropped.** Carving alone passed `walls` and `facets` and looked the
  same in hillshade. The code is kept at git `d0c0055`.
- `thalweg_beside` fails only where a second channel carries Q, not merely dry lower ground.
  The cost: a river perched above a dry valley floor passes.
- Settle keeps labelled-lake cells at their label. Labels taken from m3 would be circular;
  the m3 level gap is a figure.
- Flowing water over an uncut bed gets a 5 mm minimum depth, and still water at ground level
  is dry shore. Rejected: drying all depth-0 cells (breaks steep reaches) and letting export
  treat them as dry (hides the gap). The export contract became hard checks in water-finish.
- Breach gorges on steep raw ground stand or fall alone, with no restore port (later removed
  by the owner rule).
- After a code fix, rerun only the stages whose cache tags changed. Stage tags are keyed on
  content, not on the binary.
- Owner: gate-2 crops Yes on 2026-11-07. Parked for Plan B: comb-cut pits, coarse-guide
  mismatches, lakes without an outlet trickle, below-sea crater lakes.

## 2026-11-07 — Plan B rulings (32 m and 4 m, regeneration)

- Erosion uses an implicit CPU Braun–Willett pass (n = 1, m = 0.5), one global
  single-threaded pass per step. The 16,384² 4 m benchmark ran 701 s and peaked at 6.2 GB,
  so the GPU contingency was skipped.
- Budget: 5 routings at 32 m with k_dt 7e-4 (v2's calibration) and 2 routings at 4 m with
  8.75e-5 (the same F for the same A). Lowering caps are 30 m and 10 m on full-K cells and
  3 m on real interiors. The seam-lake target became `seam_excess` ≤ 1.5 (measured 1.10).
  Graded K by seam strength was not needed.
- K by provenance: real interiors (and glaciers) get 0.05 × K and no diffusion; blend,
  painted and fill cells get full K; the sea is never eroded. Provenance is replayed from the
  collage into a sidecar rather than rebuilding the collage.
- Breach caps: 20 m at 32 m and 5 m at 4 m. The coarse taper is at least 2.5 cells, so
  outlets stay several cells wide. L4 copies narrow cuts; that is how v2's slots reached 1 m.
- Every full lake starts a river (the outlet trickle), whatever its discharge.
- Moisture is computed once from the raw 32 m ground before erosion and reused at 4 m and
  1 m.
- `cascade_l4` only diffuses. `water.run world` builds the water world. Band hydrology, the
  seam audit and `--hydrology-only` were removed.
- Water conditioning on the diffusion levels: L3 keeps its clamp to 32 m ground under lakes
  and sea, and L4 its zeroed residual under 4 m lakes and sea, because the models learned
  land only. Rivers are left out of both by default: the A/B tied, and the owner rule
  applies.
- Dams: a knickpoint rule (step > 1.5 m and > 3 × the mean fall around it). A step with no
  counter-slope behind it counts as a natural waterfall. Owner (2026-11-08): the chute at
  E24267 N51221 "looks like waterfall, probably fine".
- Coarse guide: lakes that cannot fill compare their spill rather than their level, and a
  split whose parts keep the same level is not a doubled lake. The guide is a figure.

## 2026-11-08 — Owner: no artificial sill edits; the owner rule

- Gate 3 failed the coarse guide on 5 lakes. The tried fixes were easing L3 exit sills to the
  32 m value, then a smooth bump on the pass. The owner found all the sill-review images ugly
  and said: no artificial raising, lowering or flattening. All sill edits were reverted and
  the kept L3 raw was restored from backup.
- The same day came the **owner rule** (above). An expert audit sorted every terrain edit
  into 9 process, 2 performance, 6 seam and 16 kludge edits; all kludges were removed. These
  were removed: breach refusals for walls and narrowness, the steep-raw no-cut skips, the
  taper bed-grade, wall and narrow rounds, the diffusion trough and wall bounds, channel wall
  halving, the wall undo, bed grade and pit restore. `walls`, `handoff_narrow`,
  `erosion_new_pits`, `carve_pits`, `bed_rises`, `facets`, `change_p99`, `interior_p99`,
  `label_agreement`, `thalweg_beside`, `dam_drops`, `dam_steps` and the coarse guide became
  figures, and `dam_rims` was deleted. This overrode rulings B8, B9, B26, B33, Q2, Q4 and R5.
- Hillslope diffusion became mass-conserving, so concave cells may rise (deposition). It has
  α 0.006 at 32 m. Channel cells take no deposition, because the river carries it off.
- F1: lakes are re-levelled on the carved ground, and the channels' rim floor beside lakes
  was removed. A rise along a lake cell's routing is a figure (`lake_routing_rises`); other
  rises stay hard.
- Plan: one chained big run with gate 4 folded into it, keeping raw at every stage so later
  fixes rerun only the CPU stages. The owner wanted to be done.

## 2026-11-11 — Relevel and settle reach a fixed point (big run v4)

- The 1 m water failed `lake_leaks` 11, `lake_exit_surface` 6 and `lake_off_sill` 2.
  Relevel ran once before settle; settle then wetted cut bank cells and refilled dried
  outlets. Windows did not reproduce this because it needs whole-world discharge.
- Fix: relevel and settle iterate to a fixed point (at most 16 passes). Lowered lakes take
  their stale outflow water down with them (a flood replaces the mouth rule). The outflow
  walk keeps a river from standing above its own lake. Only surfaces and labels change; the
  checks were not weakened.
- Ruling C: a full labelled lake inside a higher m3 basin takes that basin's level. If the
  basin is not full, the lake becomes a closed raised lake. This is a water level, not a
  terrain edit, so the owner rule holds.
- Outcome: rerun 2 passed, with 0 leaks, 0 exit-surface and 0 off-sill failures. Export
  fujix-55-l4v4 passed.

## 2026-11-14 — Smooth river banks (comb teeth)

- Problem: each section cell took the surface of its single nearest thalweg cell. On steep
  reaches the level drops 0.3–0.9 m per cell, so the bank edge jumped several cells between
  rows: a comb in the mask and in the carved ground.
- Round 1 (f3f5917): a stem-mean river level (K = 4 symmetric, ±1 m clamp, ponds exact) and
  a segment sweep. Failed in v8: no change, because 78 % of off-stem cells clamp to a vertex
  of the zigzag D8 stem. The plateaus come from `section` itself, not from settle or
  backwater.
- Round 2 (fed51bb): project the section onto a smoothed centreline (mean position over
  ±K stem cells, SMOOTH_CELLS = 3). Levels stay the stem mean. The chain does not stop at
  ponds; ponds keep their level; the thalweg cut is at least the swept surface − depth. The
  tooth rate fell from 0.235 to 0.184; steep reaches were roughly halved.
- Owner: good enough for now. Narrower rivers on steep slopes are optional later work.
