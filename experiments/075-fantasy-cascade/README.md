# 075: The fantasy land cascade, trained once on all the owner's masks

2026-12-02. The working form of the [fantasy land plan](../../docs/fantasy-land-plan.md): new masks
from noise, as 1254 px grey PNGs of the dataset's kind (white land, black sea, the native edge
ramp). The player loads one in the land editor as a picture, as they would load the owner's masks.

## Why now

The owner ruled on 2026-12-02, after night 2 of [experiment 074](../074-fantasy-learning-curve/README.md):
- The 620 masks are enough.
- The masks hold the proportions the owner expects of generation. A pattern rarer in the data
  should be rarer in generation; no pattern is required to occur as often as another.
- Variety is polished mathematically, without new data.
- First a generator that works end to end, then refinement. No more nights of measurement.

The curve's evidence agrees [V-EXEC, 074]:
- **`plus` at 5k steps.** It passes both whole-shape rows and novelty. The classifier is at
  chance (0.504), and copies (1.0 %) are under the genuine level (1.6 %). Only `margin`, the
  land's distance to the frame, is short. The frame is not a requirement.
- **The fragmented share is a calibration, not the data.** The network makes about 0.6 of its
  training share of fragmented masks on the first batch, and 0.6 to 0.8 of it on both batches.
  More masks of a kind raise the target with them.
- **The twins.** Two networks trained on disjoint 200 masks make nearly the same mask from the same
  noise (0.77 against 0.48 to their own training masks). The kind is learned, not the masks.

The harness's open items do not block this: `margin`, the strait-gap band, the native gate, the
400 point and the latent arm.

## The cascade (`cascade.py`)

| Stage | Size | Input | Network | Trained on | Steps |
|---|---|---|---|---|---|
| `base64` | 64 | noise | 074's U-Net with attention, 27.7M | whole masks, batch 64 | 5k |
| `up128` | 128 | noise + the 64 px mask | fully convolutional U-Net, 14.9M | 64 px crops, batch 64 | 10k |
| `up256` | 256 | noise + the 128 px mask | the same | 128 px crops, batch 32 | 10k |
| `up512` | 512 | noise + the 256 px mask | the same | 128 px crops, batch 32 | 10k |
| `native` | 1254 | noise + the 512 px mask | the same | 128 px crops, batch 32 | 10k |

- **The recipe is 074's.** Flow matching, Heun's method with 40 steps, and the averaged weights.
  The level below is enlarged to the stage's size and noised as conditioning augmentation, up to
  0.5 in training and 0.1 when making. `base64` is the judged point unchanged. `up128` is the
  curve's cascade; its checkpoints from 5k to 20k differed in about 1 % of the land pixels.
- **Targets.** Up to 512 px, the land share of each pixel (`levels.reduce`, identical to the
  harness's reduced masks). At the native size, the owner's grey picture itself.
- **Every mask trains every stage**, under the exact eight turns and mirrors only.
- **The native size.** 1254 is not a multiple of 4. A native mask is made at 1256, with the level
  below mirrored at the border, and cut back.
- **Seeds.** A mask's noise comes from the seed and the mask's number alone, so mask *n* of a seed
  is the same in a batch of any size.
- **`make`** writes:
  - the native PNGs;
  - every level below in `levels/<size>/`;
  - a sheet of up to 48;
  - `nearest.json`: each mask's nearest owner's mask at 64 px (land IoU, best of eight turns),
    against how near the owner's masks lie to each other.
  - `levels.json`: how each stage keeps the level it was made from, and the whole chain (native
    against 64 px): the land IoU and the land share after reducing to the coarser size. It also
    counts enclosed seas at every level beside the owner's masks at that level.
    - The upper stages train on 128 px crops and run on whole masks, up to ten times larger for
      `native`. A stage that drifts from its level shows here.
    - `up128` already adds inland seas: 1.7 times the owner's in 074.
    - The owner's native masks hold 0.60 enclosed seas of 500 px a mask, and 12 % hold two or more,
      as in 072.

## Commands

```sh
X="env OMP_NUM_THREADS=2 nice -n 10 local_data/fantasy-env/bin/python experiments/075-fantasy-cascade/cascade.py"
$X prepare                  # local_data/fantasy-cascade/data: every level's targets (CPU, seconds)
$X --device cpu smoke       # the whole chain, two steps a stage, on the CPU
bash experiments/075-fantasy-cascade/night.sh   # train every stage, then make 48 (GPU, one night)
$X make 48 --seed 2         # more masks: local_data/fantasy-cascade/made/seed2/
```

`stagecheck.py` remakes one stage from saved levels and measures a level's enclosed seas and thin
water beside the owner's (its docstring has the commands).

Models, data and made masks stay in `local_data/fantasy-cascade/`.

## Results

`prepare` and the CPU smoke ran on 2026-12-02 [V-EXEC]:
- The 64 px targets equal the harness's reduced masks.
- Every stage trains.
- The chain makes grey masks at 1254 px with their levels, sheet and `nearest.json`.
- The owner's masks lie 0.47 from each other at the median (64 px, best of eight turns), as in
  072.
- On two CPU threads, one native mask takes 97 s for two flow steps. The 40 steps would take about
  half an hour on the CPU, so the runtime is a matter for delivery (distillation, phase 6).

### The night of 2026-12-03 [V-EXEC]

`night.sh` trained every stage in 2 h 13 min (03:20 to 05:07) and made 48 masks of seed 1
(`local_data/fantasy-cascade/made/seed1/`, with `sheet.png`):

| Stage | Training | Last loss | Making, a mask |
|---|---|---|---|
| `base64` | 9 min, 106 ms/step | 0.410 | 0.06 s |
| `up128` | 14 min, 85 ms/step | 0.185 | 0.21 s |
| `up256` | 29 min, 170 ms/step | 0.092 | 0.95 s |
| `up512` | 27 min, 166 ms/step | 0.053 | 3.84 s |
| `native` | 28 min, 166 ms/step | 0.023 | 27.3 s |

**On the GPU a mask takes 32 s at 40 Heun steps, 84 % of it in the native stage.**

**The masks are of the dataset's kind and are new.**
- Nearest owner's mask at 64 px: median 0.475, max 0.553. The owner's masks lie 0.473 and 0.579
  from each other.
- Beside 48 of the owner's masks on one sheet, and in 512 px crops at 1:1, the coasts carry the
  same scalloped edges, curls and swirled bays.

**No stage drifts from its level, although the upper stages trained on 128 px crops.** Each
stage, reduced onto the level it was made from, keeps it:

| Stage on its level | Land IoU, median | Land IoU, min | Land share off, max |
|---|---|---|---|
| 128 on 64 | 0.964 | 0.950 | 0.0043 |
| 256 on 128 | 0.979 | 0.964 | 0.0015 |
| 512 on 256 | 0.983 | 0.969 | 0.0006 |
| 1254 on 512 | 0.985 | 0.974 | 0.0002 |
| 1254 on 64 (the chain) | 0.960 | 0.941 | 0.0048 |

Tiled inference and a larger native crop are not needed.

**Two calibration gaps, both at fine scale.**

1. **Enclosed seas.** The gap grows with every stage.

   | Level | Made | Owner's |
   |---|---|---|
   | 64 | 2.62 a mask | 2.46 |
   | 128 | 1.88 | 1.68 |
   | 256 | 1.46 | 1.10 |
   | 512 | 1.25 | 0.79 |
   | 1254 | 1.15 | 0.60 |

   At the native size that is 1.9 times the owner's. Two or more are in 27 % of the made masks
   against 12 % of the owner's.
2. **Thin water.** Sea narrower than about 5 px is 0.75 of the owner's, and narrower than about
   13 px is 0.83. These are the cracks, channels and fjord trees. Thin land is 0.84 to 0.89 of the
   owner's.

On the sheet the made masks show fewer of the owner's dendritic cracks.

**The grey edge is the owner's.** The mean grey is 34 to 35 one pixel into the sea and 219 one
pixel into the land, in both. The masks are 1254 px greyscale, as the owner's are.

### Where the gaps come from (2026-12-03, about 20 min on the GPU) [V-EXEC]

1. **From 256 px up, not from cut channels or new holes.** There, the enclosed seas that come
   from the level below's open sea or its land are at the owner's rate. The excess is seas the
   level keeps enclosed from the level below (`stagecheck.py split`):

   | Level | Cut off, made (owner's) | Kept | New holes |
   |---|---|---|---|
   | 128 from 64 | 0.19 (0.15) | 1.08 (1.03) | 0.60 (0.50) |
   | 256 from 128 | 0.15 (0.12) | 1.29 (0.97) | 0.02 (0.01) |
   | 512 from 256 | 0.04 (0.06) | 1.21 (0.73) | 0.00 (0.00) |
   | 1254 from 512 | 0.00 (0.00) | 1.15 (0.60) | 0.00 (0.00) |

   `up128` is the exception: of its excess of 0.19, 0.14 is cut-off seas and new holes, as in 074.
   How many enclosed seas a level opens differs between sets of 48 of the owner's masks by as much
   as the gap does (0.21 against 0.33 of all of them at 512 px), so it is no measure at 48.
2. **Not from making.** `up512` was remade from the night's 256 px level:
   - `BELOW_SAMPLE` at 0, 0.1 and 0.3 gives 1.21 to 1.25 enclosed seas and the same thin water.
   - 80 Heun steps give the same as 40.
   - At 0.1 the remake equals the night's level bit for bit.
3. **Each stage loses some thin water on its own.** Given the owner's own 256 px levels of 48
   masks, `up512` makes:
   - the owner's enclosed seas (0.85 against 0.81 on the same masks);
   - 0.88 of their thin water, the same at step 5k as at 10k.

   These 48 masks were among `up512`'s training masks, so the stage loses thin water even on
   masks it learned. More steps of the same training would not close it. `native` was not run on
   the owner's 512 px levels. If every upper stage loses as much, three
   of them leave 0.68 at 512 px (measured 0.70), and a level with fewer channels keeps more of its
   seas enclosed [INFERRED].

The fix belongs to the upper stages' training, not to the data and not to making.
- Its test is `stagecheck.py`: retrain `up512` alone and remake it from the night's 256 px levels
  and from the owner's.
- Thin water at 512 px should rise from 0.70, and from 0.88 on the owner's levels, and enclosed
  seas should fall from 1.25.
- Only if both move are `up256` and `native` retrained.

## Delivery: the generator's own runtime (2026-12-03) [V-EXEC]

The owner asked for the cascade in the generator itself at a normal speed. The land editor's
*Invent a fantasy land* runs it on the processor ([ADR 0014](../../docs/adr/0014-fantasy-lands.md)):
`rnw.fantasy_land`, every float operation in the native module's kernels (bit for bit the same on
every system and processor with fused multiply-adds).

- **`export.py`** writes the model (`src/rnw/models/fantasy-*.npz`, float16, 167 MiB in five parts
  the repository holds) with each stage's steps, and checks the runtime against torch from the
  same noise.
- **`chain.py`** makes masks through the runtime as the editor does and measures the whole chain
  beside the owner's masks and the night's.
- **Steps.** The schedule was chosen stage by stage on the night's levels (scratch sweeps of 24 to
  48 masks, torch on the processor). An upper stage starts from the level below at an earlier
  time and takes few steps:
  - `base64`: 10 Heun steps make what 40 make (nearest owner's mask 0.475 against 0.473 at the
    median).
  - `up128`, `up256`: from 0.7, 3 Heun steps keep 0.97 and 1.00 of the thin water. One Euler step
    from 0.3 keeps 0.80 and 0.92.
  - `up512`: from 0.5, 2 Euler steps keep 0.92 of it, with fewer enclosed seas (1.17 against
    1.25).
  - `native`: one Euler step from 0.5 keeps 0.86 of the thin water and the land (IoU 0.987 with
    the night's). The grey edge is softer (41/214 one pixel into the sea and the land, against
    34/219); late-heavy grids of two and three steps did not restore it (best 40/213). The
    generator reads land by brightness, so no world sees it.
- **Starts from 0.3 leave a grain.** They kept more thin water on each stage (1.00 at `up512`,
  0.94 at `native`), but the first whole chain (`probe/chain/v1`, `up512` and `native` from 0.3)
  had 177 pieces of sea and 574 of land under 30 px a native mask, against the night's 4 and 66:
  speckled coasts. `chain.py measure` now counts these specks. From 0.5 (`probe/chain/v2`, the
  shipped file) they are 17 and 150 (the owner's 11 and 81).
- **The whole chain** (`probe/chain/v2`, 48 masks of seed 1):

  | Level | Enclosed seas (owner's, night's) | Thin sea (owner's, night's) |
  |---|---|---|
  | 128 | 1.71 (1.68, 1.88) | 27.2k (28.7k, 26.3k) |
  | 256 | 1.25 (1.10, 1.46) | 14.6k (14.0k, 11.6k) |
  | 512 | 1.12 (0.79, 1.25) | 6.2k (6.4k, 4.5k) |
  | 1254 | 1.06 (0.60, 1.15) | 4.6k (4.1k, 3.1k) |

  Nearest owner's mask at 64 px: median 0.474, max 0.549. Few steps bring both calibration gaps of
  the night nearer the owner's; enclosed seas are still 1.8 times the owner's at the native size.
- **Equal to torch and fast.** From the same noise the runtime and torch differ in at most 35 grey
  pixels of a native mask. A mask takes 31 s on six cores of twelve threads (32 calls instead of
  395) and peaks at 3.8 GiB (the first runtime, with NumPy's BLAS, 16 pixels, 28 s and 3.9 GiB;
  the measurements of the chain above are of it).
