# Smooth mountains in fujix-55-l4v10, 2026-11-19

The owner found hills and mountains smoother than expected in game, most of all in the
south-west fjords and alpine arm, where frequent sharp ridgelines were expected. This report
gives the cause, the fix, and what is left.

## Answer

The cause is the form channels the L3 (4 m) and L4 (1 m) models get at generation, not the
source data, erosion or too little training.

Both models were trained with a roughness channel taken from each window's true terrain.
At generation the chain filled that channel with one median per class. Real roughness grows
with slope, so the median told steep walls and crests to be as rough as the gentle ground of
their class. The models followed it: on steep real windows they made about half the real
detail. Gentle ground got the opposite error and came out up to twice as rough as real.

## Measurements

Hillshade-scale metrics on the 4 m grid, taken from the highest-relief 2 km windows of each
region (`l4fin4` is the final 1 m ground averaged to 4 m). *Crest curvature* is the 99th
percentile of convex curvature (1/m), which measures how sharp ridgelines are.

| Window | Slope p50 | Crest curvature |
| --- | --- | --- |
| World w-fjords (two windows) | 40-55° | 0.23-0.25 |
| World sw-arm (two windows) | 43-48° | 0.30-0.50 |
| Real fjords, lidar (glacier-np, kings-canyon, milford-sound, yosemite) | 29-37° | 0.48-0.69 |
| Real alpine, lidar (palisades, remarkables, sawtooth, tetons) | 35-43° | 0.60-1.08 |

The world is as steep as real terrain or steeper, but its crests are 2-3 times rounder.

### Ruled out

- **Erosion and hydrology.** Final and pre-hydrology 1 m ground differ by 0.00-0.03 m RMS in
  every mountain window measured, the canyon included. Band energy from 1 to 64 m is
  unchanged. The canyon looks old because its source does, not because of erosion.
- **Old mountains in the source data.** The training regions for fjord (3) and alpine (6)
  include young, sharp, glacially carved ranges (Tetons, Palisades, Sawtooth, Remarkables,
  North Cascades). Their crests are sharper than the world's.
- **Too few sampling steps.** 32 steps gave the same amplitude as 12 and slightly rounder
  crests.

### Cause

Real steep lidar windows were generated with the run's own models three ways: forms from
the truth (as in training), forms from the class table (as the chain did), and forms from
the new slope fit. Values are generated/real; 1.0 is right.

| Level, class | Truth forms: amplitude / crests | Class table | Slope fit |
| --- | --- | --- | --- |
| L3, 3 fjord | 0.66 / 0.90 | 0.35 / 0.46 | 0.53 / 0.71 |
| L3, 6 alpine | 0.73 / 0.73 | 0.47 / 0.40 | 0.62 / 0.56 |
| L3, 10 glacier | 0.80 / 0.91 | 0.59 / 0.62 | 0.76 / 0.84 |
| L4, 3 fjord | 0.84 / 1.09 | 0.62 / 0.77 | 0.82 / 1.11 |
| L4, 6 alpine | 0.73 / 0.81 | 0.45 / 0.44 | 0.65 / 0.69 |
| L4, 10 glacier | 0.83 / 1.11 | 0.58 / 0.68 | 0.79 / 1.03 |

On the gentlest windows of the same classes the table over-roughened (amplitude 1.1-2.4)
and the fit came within 0.9-1.2 of real, close to truth forms. Logs are in
`scratch/smoothness/`.

The same L3 run, sampled with the chain's own functions on the stored fujix inputs (32 m
surface, water, cover and classes of `fujix-55-chain-v4`), gives this crest curvature on the
world windows. In table mode it matches the delivered world, which confirms the test setup:

| Window | Delivered L3 | Table | Slope fit |
| --- | --- | --- | --- |
| w-fjords E18752 S38944 | 0.247 | 0.264 | 0.431 |
| w-fjords E11360 S33152 | 0.288 | 0.301 | 0.509 |
| sw-arm E16224 S51456 | 0.303 | 0.289 | 0.477 |
| sw-arm E18336 S42880 | 0.584 | 0.598 | 0.690 |

With the fit, the SW crests reach the real fjord range and the lower end of the real
alpine range. Slope distributions are unchanged, because the 32 m surface sets them.

The losses compound. L3 sets the 4 m crests at about half their real sharpness, and L4,
whose base is L3 upsampled and smoothed by 2 m, rebuilt only part of them (world crest
curvature drops 10-30% from L3 to L4).

The class gates did not catch this. The roughness gate checks only the rank order of
classes, and every class got a middle value: rough classes too smooth, smooth classes too
rough. The L4 gate itself recorded generated/real roughness of 0.68 for fjord, 0.73 for
alpine and 0.42 for glacier, but no gate compared amplitudes.

## Fix (implemented, generation only)

- `forms --run-dir <run> --fit` fits each class's roughness and flat-share channels as a
  line in log2 of the coarse surface's RMS slope (over the form smoothing), on land cells of
  training windows. It stores the fit in the run config beside the table. Over the class's
  training slope range (1st-99th percentile) the fit explains most of the roughness
  variance: R² 0.78 fjord, 0.80 alpine, 0.86 glacier at L3; 0.66, 0.74 and 0.34 at L4.
  Peak and hollow share do not follow slope and stay from the table.
- The chain (L1-L3), L4 and the class gates use the fit by default when a run has one, and
  record it (`l3_forms`, L4 `params.forms`). `--forms table` reproduces older worlds.
- The class gates now report the own-class amplitude ratio (generated/real on the same
  window), reported but not gated.
- `cascade-l3-run-5` and `cascade-l4-run-8` have fits. No weights changed and no retraining
  is needed: the models were trained on true forms, which the fit approximates.

## What remains

- **Slight under-production by the models.** Even with true forms, rough classes get about
  0.65-0.85 of real amplitude. This is the "more training" share, and it is smaller than the
  forms error. Options, in order of cost:
  1. A per-area detail map: a log2 offset on the roughness channel from the layout (for
     example +0.5 in the SW alpine arm). Truth forms there reach +0.55 against a fit of
     about -0.2, so the offset stays within the range the model trained on. This is also
     the natural home for the owner's per-area intensity idea, since erosion is not the
     lever.
  2. Gating on the amplitude ratio for the next training runs.
  3. Longer training or a larger model. The current runs stopped near 7k optimizer steps.
- **The world needs a rerun to show the fix.** It changes all L3 and L4 detail, so it means a
  new L3 chain (about 5 h), L4 (about 60 h), hydrology and export. None of that has been
  started.
- **The 32 m water of `fujix-collage-55` fails under the current water code**
  (`lake_exit_surface`, `lake_off_sill`). A chain run from the collage, even a 4 km crop,
  stops before L3. This is unrelated to the forms change and blocks the rerun, so it must
  be fixed first.
