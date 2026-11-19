# Decisions: sources, models and early worlds (2026-09 to 2026-10)

Durable rules that still apply:

- **Coarse elevation and terrain class are the most important inputs at every level.**
  Prove that each conditioning input changes the output with a swap test at every
  checkpoint. An input not shown to matter counts as ignored. A good loss or a blind
  review does not show it, because blind reviews from real coarse inputs let a model
  continue the region's character without reading the class.
- Review generated terrain on invented and painted inputs as well as real held-out ones.
- A failed gate stops a level. A good blind review does not override it.
- Large landforms come from models trained on real terrain at large scales (or real
  patches), never from hand-written primitives. Each finer level adds only what the
  level above cannot hold.
- Curated real patches and blending stay the fallback if diffusion fails.
- Human review is a whole-tile (or whole-region) Yes/No. Processing never creates a vote,
  and a vote never grants technical or training admission.

## 2026-09-15 — Initial request and pilot contracts

- Original request: a 32 km dirigible map built from real DEMs, with ControlNet biome
  control, LoRA fine-tuning and MultiDiffusion stitching. The master plan refined the
  model route. ControlNet/LoRA on a photographic model was later dropped (see 2026-09-25).
- Float32 metres with explicit validity, quality and water masks are authoritative.
  Water surfaces are separate from ground.
- Training, generation windows and export tiles are independent. Export: 16-bit
  heightmaps, 256 intervals, `shared_edge` 257² by default (`power_of_two` 256²).
- Split geographically before overlapping crops. Reduced-fidelity 2 m sources may supervise
  only 4 m and 16 m levels, never 1 m targets.
- Source gates: confirmed training permission, bare-earth DEM, native 0.5–1 m, at least
  99.5% valid terrestrial cells, small repairs only.
- The owner judges suitability without vehicle sizes or gameplay thresholds. Those are
  outside the plan, not open settings.

## 2026-09-21 — Batch acquisition and one gallery

- Owner asked for target lists instead of per-file agent downloads, and one fast gallery
  instead of separate review links.
- Chosen: a versioned JSON queue that resumes verified successes and keeps going past
  independent failures, plus one loopback-only Rust gallery service that saves Yes/No
  straight into the curation journal.
- Rejected: a static gallery with downloaded vote files (needs a manual import step) and
  a hosted app (deployment and accounts).
- Download and crop processing are separate commands, so downloading does not authorize
  large raster jobs. Stale votes fail visibly instead of overwriting newer work.

## 2026-09-21 — Source quality policy `supplier_qa_pilot_v1`

- Owner instruction: use implementer judgment and keep qualification simple.
- Trust the provider's published QA for traceable native bare-earth products. Cells count
  as supported unless a concrete defect is found.
- Supplier interpolation under canopy and sparse LiDAR bins are not defects. No extra
  measurements, point-cloud comparisons or correspondence. Missing supplier QA is a
  recorded limitation, not a task.

## 2026-09-21 — Numeric evaluation pilot

- An evaluation-only release over twelve Río Abajo regions with calibration/validation
  roles. Approval pins exact bytes. It records the owner's (hesitant) assent without
  treating it as technical certification or training permission.
- Rust owns release validation and GDAL decoding. Python owns metrics. No ML dependencies
  at this step.
- Measured Float32 vs Float16 storage of height ÷ 2,048 m. The results describe the
  representation; they are not accepted tolerances.

## 2026-09-21 — Image-codec pilot: rejected

- Tested the public `stabilityai/sd-vae-ft-mse` VAE on CPU, bounded to 30 min and a 6 GiB
  address-space limit.
- Outcome: rejected technically. Do not repeat it or train LoRA on this VAE mapping.
- Later diagnosis (2026-09-25): most of the loss came from absolute ÷ 2,048 m scaling.
  A 20 m relief window used about 1% of the input range.

## 2026-09-21 — Scalar-codec fitting trial: inconclusive

- One small single-channel autoencoder, 200 steps, CPU, in a separate
  `representation_fit_only` release so the evaluation release never became training data.
- Outcome: technical reject (75 s run). The decision was to stop rather than tune further,
  and to move the world pilot to curated patches. Superseded on 2026-09-25: that budget
  could not show whether the approach works.

## 2026-09-22 — Automatic preparation after a Yes

- A saved Yes queues preparation automatically. The gallery reports Ready or a concrete
  technical problem. Accepted tiles need no repeat review.
- 2026-09-26: tiles without a hand-made profile qualify automatically when every asset URL
  matches a provider in `configs/provider-licences-v1.toml` and the metadata carries its
  licence markers. Permission comes from the provider policy. Adding a provider is one
  policy entry.
- Every accepted tile ends on a `game_cover_v7` product. Upgrades add an attributed
  technical successor to the existing human Yes and never clear a failed finding.
- From `game_cover_v5`, snow/ice counts as ground.

## 2026-09-25 — Pixel-space residual diffusion (terrain diffusion pilot)

- Supersedes the "continue without a model" decision. No autoencoder. The model sees
  only heights relative to a coarse surface, at a fixed physical scale.
- EDM loss, a diffusers U-Net with attention only at the coarsest levels, FP32 weights
  with BF16 autocast, FP32 heights. 16-bit conversion happens only at export.
- MultiDiffusion with spatially consistent noise for large areas.
- Split by world coordinates (northing bands with a buffer) because most classes have
  only one or two surveys. Memorization is checked explicitly with nearest-crop distance.
- Source artifacts found by run 1 are handled automatically without rejecting tiles:
  facets are smoothed, stripes are notch-filtered, and seams are left out. Rejecting
  faceted tiles would have halved the fjord data.
- Run 4 (a fourth run beyond the planned three, on the owner's direction, 2026-09-28)
  added cover conditioning, because earlier runs never knew where ice or forest was.
- Human gate: a blind 32-patch batch, passing when at least half the generated patches
  get Yes. Runs 2 and 4 passed 32/32.

## 2026-09-29 — Terrain cascade replaces the single 32× step

- Why: the caldera-island world from a procedural 32 m sketch was rejected (brush-stroke
  landforms, flat canyons and karst). The 1 m residual (about ±8 m) cannot create 100 m+
  towers or canyon walls.
- Levels: L0 authored layout (256 m), L1 128 m and L2 32 m from GLO-30, L3 4 m from lidar
  averaged to 4 m, L4 1 m from the library. Steps of 2–8×. L1 covers the whole world in
  one window.
- Each level gets the level above as unit-range shape plus slope channels, absolute
  height, class, cover and water.
- Reduced lidar regions keep only the 4 m result plus receipts and URLs, not raw files.
  This is a deliberate exception to the raw-storage rule.
- Storage rule: keep the final EMA and the resume checkpoint of the current run per
  level. Delete intermediate EMAs and superseded runs once a run is promoted. Keep the
  current release per level and the accepted world revision with its export.
- L4 at 32 km runs in bands with a halo, writing to memory-mapped output.
- Quick generation (`--scale f`): 12 steps matched 32-step slope statistics. This set the
  time estimates.

## 2026-09-29 — Layout spec before generation

- Why: the caldera-island world went straight from one paragraph to primitives. Most of
  what the owner rejected could have been caught on paper.
- Brief → spec → fit check → reference sheet at world scale → owner document review → L0.
- Scale rules: a region needs about 60 km² or more. A hero feature is scaled down at most
  1.5× from its reference, otherwise pick a smaller real reference. Twelve full regions
  do not fit in 32 km.
- Outcome: the primitive-spec route and owner painting both failed later. Fujix collages
  of real GLO-30 pieces, authored by the agent, replaced them.

## 2026-10-02 — Terrain continues under water

- The sea is ground below 0 m connected to open water, not a mask over a flat 0 m
  surface. That mask caused a gentle coastal strip. Variants with a blurred or sharp
  coast were superseded.
- GEBCO is joined below GLO-30 sea so the land slope continues down. Lakes are not filled
  from GEBCO.
- A drainage pass after L1 is required, because generated L1 had about 10× the closed
  depressions of real terrain.

## 2026-10-03 — L4 run 5 and banded generation

- L4 retrained on the 4 m surface with unit-range shape and slope channels and coarse and
  cover dropout. Same-seed correlation fell from 0.99 to 0.29. Blind review 32/32.
- Runs 1–4 deleted. Their reviews are kept in the diffusion plan.

## 2026-10-03 — All cascade levels ignored the class

- Class-swap correlation was 0.99–1.00 at every level, against 0.33–0.71 for a seed
  change. Every biome got the same crumpled texture. Every blind review had passed.
- Cause: within a region the class is constant and the coarse surface already predicts
  it, so the class channels added nothing to the loss.
- Requirements: class works per cell, the coarse input sets position and large shape,
  and class sets character. Every other input gets the same swap test.
- Gates: class swap, class recognition (at least about 70% of real accuracy), reviews on
  invented inputs with a class grid, and swap tests for the other inputs.

## 2026-10-04 — Class-conditioning pilot and expert review

- Correlation does not see amplitude, so a roughness-rank gate was added (generated
  per-class roughness must follow real, rank at least 0.7).
- After the expert review: roughness and recognition are the gates. Shown-coarse swap
  correlation is reported, not gated. At L1 the swap gate is the wrong test (the class
  shows as amplitude).
- Gates use validation windows only, at least 8 windows × 2 seeds, with bootstrap
  intervals. The training-time rank was too noisy for early stopping.
- The chain always shows the coarse input, so the class must work in that mode. Training
  only the hidden mode was wasted. Split roles: L1 sets class amplitude, and L2–L4 add
  class form.
- Recipe adopted: class embedding with scale-shift (AdaGN), balanced and mixed-class
  windows, 25% coarse dropout, 50% coarse blur.
- Sampling-time guidance alone (`--direction w`) was not enough. Change training, not
  sampling.
- Validation regions within 5 km of each other stay on one side (`context-v4`). Do not
  train L3 on `lidar-v1`/`v2`, which held unreviewed regions. `lidar-v3` holds accepted
  regions only.
- Fallback order: an explicit roughness channel, then SPADE per-cell modulation, then
  per-class adapters. Full per-class models (`ClassMixture`) are a last resort: they
  memorize and are too slow at world scale.
- Water fixes from the review: streams continue to their outlet, flow passes through
  lakes, and per-class dry basins stay closed.

## 2026-10-05 — Data and world size

- `context-v5`: all 127 GLO-30 regions voted. `diffusion-v9`: 160 tiles from gallery v22.
- Fujion chains 5 and 6 refined only the central 16 km. The spec said 32 km. Deliver the
  full layout extent; crops only as labelled tests. The chain refines the whole world by
  default.
- Heavy jobs run in a `MemoryMax` systemd scope after class gates twice brought the
  session down.
- Owner (2026-10-05): L2/L3 better and accepted for now, but biomes still too similar.

## 2026-10-07 — Biome forms: subclasses and per-cell labels

- Owner, after Fujion at 1 m: biomes alike, canyons, dunes, karst, crater and cones
  missing. The expert review found that roughness matched but shape did not, and that
  region-wide labels mixed landforms.
- Owner constraint: no new source regions. Change the labels, not the data.
- Legend v3 adds subclasses 13–18 (layered canyons, cone karst, drowned karst,
  crest-train dunes, cinder cones, plain). Untrained classes map to their first trained
  fallback, recorded in the run config.
- Per-cell labels: ice cells are glacier (10), ice-free ground in glacier regions is
  alpine (6), and low-relief land far from relief is plain (18).
- Exemplar hold: small hero landforms (craters, calderas, cones, drowned towers) come
  from real GLO-30 residuals held at L1.
- Fixes without training: streams reach water, ground descends under streams, and cover
  lines follow aspect, slope and curvature instead of a contour.

## 2026-10-08 — Local L1 windows and form channels (owner's choice)

- Relabelling made classes differ in amplitude but not shape, and flats were missing.
- L1 trains on 128-cell crops so the class embedding is local. Six per-cell form channels
  (roughness, flat share, peaks, hollows, direction) come from truth in training and from
  a per-class table at generation. The gates swap forms together with the class.
- Outcome (2026-10-09): all four levels pass their gates (coarse-shown roughness rank
  L1 0.97, L2 0.82, L3 0.93, L4 0.90). Flats are still under-produced.

## 2026-10-26 — Grand Canyon subclass 19 and dithered borders (fujix)

- Class 19 (parent 13) for the fujix canyon. The single accepted Grand Canyon lidar region
  is split into 2×2 reaches (three train, one validation) without a new vote, because it
  is the same accepted data.
- Training dithers class borders with blue noise (shared with the collage) so painted or
  dithered borders blend without seams.
- Old runs map class 19 to whatever they use for 13.
- New gates: 19 vs 13, 19 vs plain, and dithered vs hard border.
- Outcome: `cascade-l3-run-5` and `cascade-l4-run-8` (plus experts) are the current
  models. L3 passes except Grand Canyon vs plain, which is under its floor.
