# Decisions: owner rulings from the task ledger

Owner rulings and direction changes recorded in TASKS.md and its 2026-11-14 archive.
Plan contents (master plan, cascade, class conditioning, fujix, hydrology, export) are
summarised elsewhere.

## 2026-09-21 — Sources: public downloads only
- No emails, no email drafts, no asking the owner to contact anyone. Only publicly
  downloadable data. This replaced a proposed contact request to a data supplier.
- The owner saw no water in east-ridges, so that tile was recorded as all land.

## 2026-09-21 — Whole-tile Yes/No review
- The owner rejected a granular proposal for marking ridges and hollows: review is a Yes/No
  per whole tile. Feature annotations became optional (native_quality_v2).
- Split of roles: the human picks tiles, the implementer handles the technical evidence.
  A Yes is recorded with its captured response. No technical passes or approvals are
  invented, and an unchanged tile is never asked about again.

## 2026-09-21 — Supplier QA is enough evidence
- Owner: "I do not care about confidence of terrain interpolated beneath forest cover. Do
  whatever you judge appropriate. Try to keep it simple."
- Adopted supplier_qa_pilot_v1: supplier QA reports are the source evidence, and
  interpolation uncertainty is accepted without claiming fine-feature accuracy. This
  delegation stays in force for later batches.
- Agents may interpret river masks from public imagery and hydrography. The owner does
  not author masks.

## 2026-09-21 — Toolchain
- Use the installed Rust toolchain (1.98) rather than installing the 1.85 minimum.

## 2026-09-21 — First coarse world layout rejected
- The owner rejected the v2 pilot layout. The twelve-patch library (six sources repeated
  121 times) is fine for technical checks but not for world quality.
- Direction: expand public sources with larger connected landscapes and several
  independent areas per family before reviewing world quality again.

## 2026-09-21/22 — Delegation and agents
- After approving a design, the owner does not want to re-approve implementation details.
  Routine interface choices are delegated.
- Owner asked for Sol (gpt-5.6-sol) subagents for suitable independent tasks, with
  separate file ownership, the same checkout and no worktrees. Claude subagents filled in
  while Sol quota was exhausted.

## 2026-09-22 — No vehicle or gameplay acceptance planning
- Vehicle dimensions, clearance needs and formal gameplay terrain-acceptance criteria were
  removed from the master plan. Yes/No review and technical checks stay separate.

## 2026-09-22 — Snow/ice and vegetation masks
- The owner asked for independent snow/ice and vegetation masks. Ground eligibility
  excludes known snow/ice and keeps vegetation.
- The owner stopped work before family expansion (point 5) so it could be scheduled
  separately.

## 2026-09-25 — Game-grade cover
- St Helens tiles were blocked on unknown snow/ice under the strict rule. Direction changed
  to game-grade cover (game_cover_v1+) from coarse public land cover, upgraded
  automatically by the gallery worker, instead of evidence hunting per tile.

## 2026-10-02 — Closing old review requests
- The owner closed several pending reviews with no further review: St Helens crater
  successor, twin-free run 4, the pilot world, and the L1 compare page. Do not reopen them.
- Terrain continues under water (owner direction). Masking the sea out of L1 made coasts
  too steep (a flat first ring, then 28–31° against 16–18° real). Sea is now ground below
  0 m connected to the edge, with a GEBCO seabed added at release time.

## 2026-09-29 to 2026-10-02 — Diffusion pilot findings
- Owner blind reviews passed runs 2 and 4 at 32/32 (run 3: 30/32, the two No votes only for
  square water fragments).
- Guidance at g=2–3 is not a general fix: it helps flats but worsens relief. Ice guidance
  ×2 does match real ice roughness.
- Run 4 outputs from different windows correlated 0.99 at the same seed: the model ignored
  its local coarse input. This led to the conditioning work.
- Run 5 (unit-scale coarse input, slope channels, dropout) was paused, and the 1 m level
  moved into the cascade instead.

## 2026-10-02 — Caldera island sketch rejected
- The owner accepted the coarse sketch layout as good enough, then rejected the 2 m
  island: its large landforms looked hand-drawn, and the canyon country and karst came
  out flat.
- Direction: large landforms come from real DEMs and the coarse model. A sketch sets the
  layout only, and detail is added level by level (terrain cascade).

## 2026-10-02 — Cascade chain review
- Owner on chain 2 (Howe Sound): a realism gap against real terrain, a pixelated coast, a
  gentle strip between mountains and water, and missing lakes and streams. This drove the
  hydrology, tarn and coast work in the chain.

## 2026-10-03 — Housekeeping norms
- Obsolete runs, releases, worlds, exports and intermediate EMA snapshots were deleted
  (146 → 80 → 103 GB). Only the current run per level is kept. The rejected 2 m island
  export was kept for comparison at the time.

## 2026-10-03 — Biomes looked alike
- A class-swap test showed that every level ignored the terrain class. The owner made the
  swap test mandatory at every checkpoint, and review uses invented and painted inputs.
- Owner on Fujion chain 6: better, but biomes still too similar. Accepted to continue.
- A painted volcano became a perfect radial cone, so real Fuji relief was transplanted in
  its place. Painting primitives was abandoned in favour of real-DEM collages (Fujix),
  laid out by the agent.

## 2026-10-26/27 — Fujix
- Owner Yes on the fujix-collage-54 layout (breached caldera, Grand Canyon running NE to
  the sea). Builds 1–53 were deleted.
- Grand Canyon became its own subclass. The base L3/L4 runs failed "Grand Canyon vs class
  13", so class-19 expert models (ClassMixture) were adopted at L3 and L4.

## 2026-11-06/07 — Hydrology v3 gates
- Owner ruling: straight and parallel rivers caused by pre-hydrology terrain are reported
  as figures, not failures (straight_share fails at some windows were the owner's call).
- Dams and coarse-guide mismatches were parked for Plan B. Lakes below sea level are
  judged by the ruling that they are allowed only far inland in hot, dry areas.
- Owner Yes on the 11 gate-2 crops (2026-11-07).

## 2026-11-13/14 — Jagged stream banks
- The owner reported comb-like jagged banks and suggested smoothed vector water
  boundaries later. Diagnosis: vectors alone would not remove 3–6 m teeth, so the fix
  belongs at the source in the channel sections.
- The first fix (stem-mean river level) failed on the real world (v8). The owner stopped v8
  at the game layers.
- The second fix (a smoothed centreline) reduced the tooth rate from 0.235 to 0.184. Owner:
  "good enough for now." Merged. Narrower rivers on steep slopes stay an optional owner
  decision.
- Retention rule applied: after an accepted rerun, keep the latest export and its world,
  and delete older worlds, exports and probe outputs.

## 2026-11-16/17 — Export v10
- Owner decisions on the l4v9 flaws: see [fujix and export](fujix-and-export.md).
- Glacier finish: glaciers that fail the per-glacier checks are reverted by the builder
  rather than failing the run (run 2: 35 glaciers built, 577 reverted).
- The l4v10 export passed and was merged. The l4v9 export was deleted. The owner's in-game
  review is pending.
