# Design record

Decisions made along the way, with their reasons, rejected alternatives and owner rulings.
The plans they came from were removed on 2026-11-19; current behaviour is documented in
[workflows](../workflows/) and scope in the [master plan](../plans/terrain-design-master-plan.md).

| Record | Covers |
| --- | --- |
| [Sources, models and early worlds](sources-and-models.md) | Acquisition, gallery review, preparation, numeric and codec pilots, terrain diffusion, the four-level cascade, class conditioning, terrain legends, Fujion layouts |
| [Hydrology](hydrology.md) | Hydrology v2 and v3 (spec, plan rulings, gate history), relevel and settle, river banks |
| [Fujix, export, climate and glaciers](fujix-and-export.md) | Fujix collage layout and runs, L4 band hydrology, export v2 and v10, cold climate, glacier fill |
| [Owner rulings](owner-rulings.md) | Direction changes and accepted trade-offs recorded in the task ledger |

## 2026-09-15 — Original request

The owner's request that started the project, verbatim. The master plan refined it; the
ControlNet/LoRA route was later replaced by the terrain cascade (see
[sources and models](sources-and-models.md)).

> I'm making a game about flying a dirigible. I want to create a game map with interesting
> types of geography from the perspective of a player flying vfr. Bonus points if the terrain
> is hard to navigate when flying at low altitude. I want to use real earth elevation
> heightmaps as inspiration.
>
> I want you to create a plan for collecting height data and merging and editing elevation
> data.
>
> The rough process should be as follows:
> * Select notable areas. Some examples are included in `docs/biomes.md` and `docs/locations.md`
> * Write scripts or tools to retrieve data. Some example data sources are in
>   `docs/elevation-data-sources.md`. Prefer high detail maps like 1m resoluton.
> * Find more data sources from national agencies. For example, I tried retrieving an area of
>   Karst topography from a dataset with 30m resolution, but 30m resolution is not detailed
>   enough by far, so we need to
> * Clean and curate the dataset. Discard elevation maps where resolution is low, or has high
>   distortions or other artifacts. Human picks which areas are most interesting.
> * Use a diffusion model to create the elevation map:
>   * Establish Biome Control (ControlNet): To guarantee 9 distinct biomes appear exactly where
>     I want them, use ControlNet. I will draw a low-resolution RGB segmentation map (e.g.,
>     red = jagged mountains, blue = river basin) and feed it into the ControlNet branch. The
>     model will condition the generated terrain features strictly to my layout.
>   * Curate the Dataset: Download real-world 1m resolution LiDAR DEMs that match target
>     biomes. Slice these massive DEMs into 1024x1024 training tiles. Normalize the elevation
>     data to 16-bit grayscale. Create paired color-coded segmentation maps for each tile so
>     the model learns which features belong to which biome color.
>   * Fine-Tune (LoRA):Train a Low-Rank Adaptation (LoRA) on tile dataset. This teaches the
>     base diffusion model to output smooth, continuous 16-bit elevation gradients instead of
>     high-contrast photographic imagery.
>   * Tile Stitching (MultiDiffusion): stitch and blend areas together to form a single
>     32km x 32km elevation map composed of many sections/chunks.
> * Use powers of two for distance or texture size where possible.
> * All areas texture resolutions and area sizes should be configurable.
> * Keep human in the loop wherever possible. I want to be able to do adjustments, partial
>   re-runs, etc.
> * Prefer bash or Rust for writing small custom cli tools.
> * Elevation tiles may be subdivided further later to be rendered using a QuadTree in a Bevy
>   game. (which is outside of the scope of this plan!)

## 2026-09-15 — Repository scaffold

Use a Rust workspace with a CLI crate and a core library. Reserve the planned
pipeline boundaries as documented modules within the core crate; separate
provider crates and model integrations can be introduced when implementation
requires them.

Keep Python training/evaluation in `training/` behind the planned manifest batch
boundary. The scaffold adds no model or geospatial dependencies.

Separate small versioned catalog inputs, configuration, and future schemas from
ignored local artifacts under `data/`. Track placeholders so fresh checkouts
retain the storage layout. Draft world presets reproduce the master plan's
pilot, recommended extent, and exact 32 km alternative; configuration validation
and the remaining physical contracts are still implementation work.

The existing master plan and research notes remain the project references.
