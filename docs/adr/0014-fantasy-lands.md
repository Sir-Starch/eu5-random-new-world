# ADR 0014: Fantasy lands in the land editor

**Status:** Accepted 2026-12-03 (owner's request: "a ready mechanism in the generator itself, at a
normal speed").

## Context

The [fantasy land plan](../fantasy-land-plan.md) learns the owner's fantasy-continent masks and
makes new ones of their kind. Experiment 075 trained its cascade once on all 620 masks: five
flow-matching networks make a mask at 64 px from noise, then 128, 256 and 512 px and the native
1254 px grey picture, each from noise and the level below. It works end to end, and its masks are
new (075, the night of 2026-12-03). As trained it ran in torch, 40 steps of Heun's method a stage
(79 network calls): 32 s a mask on the GPU and about half an hour on a processor. The generator
ships no machine-learning runtime, and players have no GPU to count on.

## Decision

- **The action.** *Invent a fantasy land* in the land editor of both windows, under *Picture*,
  as the plan's first form of delivery. It runs as a task of the controller (`Task.FANTASY`) with
  a bar and **Stop**, writes the mask to the data folder (`fantasy-lands/<seed>.png`, the last 20
  kept), and the editor lays it on the sheet through the route of an imported picture. A world
  made from it is a drawn-land world and carries its picture, so nothing of a world depends on the
  network's arithmetic and no epoch changes.
- **The runtime** (`rnw.fantasy_land`) runs experiment 074's U-Net channels last, one mask at a
  time, and adds no dependency. Every float operation of a network is the native module's
  (`native/src/fantasy.rs`), on every thread; NumPy only moves pictures and adds or multiplies
  them value by value:
  - the matrix products of every convolution, linear layer and attention: a tile of 6 rows by 16
    columns of AVX2 fused multiply-adds over the depth, the right factor packed once;
  - the 3 x 3 neighbourhoods of a strip of output rows, gathered side by side with the zero
    border, the stride of 2 and the doubling of an upsampling layer read in place;
  - group normalisation's statistics over the whole picture, and its scaling with a block's
    modulation and SiLU in one pass; softmax; the time features; the noise;
  - the residual and the skip convolution are added to each strip while it is in the cache; the
    picture kept on the way down is never joined to the one on the way up.
- **Float kernels with an exact contract.** A world can take its land's shape from a mask
  (`new_world.fantasy_permille`), so a mask must be the same bit for bit wherever its code is
  made. Each value is a fixed sequence of IEEE operations: a product's sum runs over its depth in
  order, one fused multiply-add a term (exactly rounded, the same in a vector lane as alone),
  whatever the blocking and the threads; normalisation sums are taken over chunks of a fixed size,
  added in order; `exp`, `ln`, `sin` and `cos` are the module's own, of additions,
  multiplications and bit operations, never a system library's. A processor without fused
  multiply-adds (none sold in the last decade) is refused (`FantasyError`), not served by other
  arithmetic. They equal their NumPy reference (`tests/reference/fantasy.py`) to float rounding.
- **The model is part of the source** (`rnw/models/fantasy-0.npz` to `fantasy-4.npz`, 167 MiB):
  each stage's shape and steps, and the float16 weights of its network, checked against that
  shape when read. The repository holds it in parts of at most 40 MiB of weights, since GitHub
  refuses a file over 100 MB and warns over 50 (`fantasy_land.pack`); the first part holds the
  settings and the number of parts, and a missing or extra part is refused. It is built from the
  trained networks by `experiments/075-fantasy-cascade/export.py`. Every package carries it: the
  application and hub builds fail when their model files are not the repository's.
- **Fewer steps, from the level below.** An upper stage starts its flow at an earlier time from
  the level below, enlarged and mixed with noise as the flow's own path mixes a mask with it,
  instead of from noise at time 1:

  | Stage | Steps | Calls | Beside 40 Heun steps from the same noise and the night's level below [V-EXEC] |
  |---|---|---|---|
  | `base64` | 10 Heun from noise | 19 | nearest owner's mask 0.475 at the median (0.473); enclosed seas 2.60 (2.92; the owner's 2.46) |
  | `up128` | 3 Heun from 0.7 | 5 | thin water 0.97 of the night's |
  | `up256` | 3 Heun from 0.7 | 5 | thin water 1.00; enclosed seas 1.62 (1.46) |
  | `up512` | 2 Euler from 0.5 | 2 | thin water 0.92; enclosed seas 1.17 (1.25) |
  | `native` | 1 Euler from 0.5 | 1 | thin water 0.86; enclosed seas 1.08 (1.17); land IoU with the night's 0.987 |

  32 calls instead of 395. A start from 0.3 kept more thin water on each stage but left a grain of
  specks along the coasts; through the whole chain the masks held 177 pieces of sea and 574 of
  land under 30 px (the night's 4 and 66), and the starts from 0.5 remove it. One step at the
  native size softens the grey edge (41 one pixel into the sea and 214 into the land, against 34
  and 219); two or three steps on any grid gave 38 to 45 and 208 to 216. The generator reads a
  land picture as land or sea by each pixel's brightness (`landmask.decode_kinds`), so the edge
  reaches no world; it is the look of the saved picture.
- **Noise** is the module's own: standard normal pairs by Box and Muller from the SplitMix64 hash
  of a key and a counter, the key derived from the seed, the stage and the use
  (`rnw.rng.derive_seed`). The night's masks came from torch's generator and are not made again.

## Consequences

- **The same everywhere.** Seed 5 makes the same five levels, bit for bit, on 1 thread and on 12,
  and from the Linux build and the Windows hub under Wine [V-EXEC, 2026-12-03]; the kernels' tests
  hold every product equal to the sum taken term by term in order, and the noise and the
  normalisation equal on one thread and many; `test_the_packaged_model_makes_the_same_masks_everywhere`
  holds the real model's first two levels to their digests on Linux and Windows CI.
- **Equal to torch.** From the same noise and the file's steps, the runtime and torch differ in
  0, 0, 0, 4 and 35 grey pixels of the five stages (the last of 1,572,516); float16 weights change
  2,003 of 262,144 grey pixels of `up512`, each by 1 [V-EXEC, `export.py check` and `fp16`, seed 1].
- **Speed.** **A whole mask takes 31 s on six cores of twelve threads**, the minimum
  specification's class (Ryzen 5 3600, i7-8700K), emulated by the process's affinity on a larger
  processor with the generator's own thread counts; 36 s on six cores without their second
  threads; 26 s on 12 threads, as long from the Windows hub under Wine, and 128 s on one
  [V-EXEC, 2026-12-03]. The emulation keeps the larger processor's cache and memory bandwidth
  [INFERRED: a little slower there]. The native stage is about two thirds of it. The first runtime,
  with NumPy's BLAS for the products, took 28 s and 31 s and differed between systems. The bar
  moves by each call's pixels and the window hears about 80 updates (at most one each half per
  cent).
- **Quality.** 48 masks of seed 1 through the first runtime (NumPy's products and noise), beside
  the owner's 620 and the night's 48 [V-EXEC, `chain.py`]; the kernels change only rounding and
  the noise is another draw of the same distribution [INFERRED: the same statistics]:

  | Level | Enclosed seas (owner's, night's) | Thin sea (owner's, night's) | Specks of sea/land under 30 px (owner's, night's) |
  |---|---|---|---|
  | 128 | 1.71 (1.68, 1.88) | 27.2k (28.7k, 26.3k) | 13/81 (16/91, 14/87) |
  | 256 | 1.25 (1.10, 1.46) | 14.6k (14.0k, 11.6k) | 29/175 (26/171, 17/158) |
  | 512 | 1.12 (0.79, 1.25) | 6.2k (6.4k, 4.5k) | 32/251 (33/183, 13/180) |
  | 1254 | 1.06 (0.60, 1.15) | 4.6k (4.1k, 3.1k) | 17/150 (11/81, 4/66) |

  The nearest owner's mask lies 0.474 away at the median and 0.549 at most (the owner's masks to
  each other 0.473 and 0.579). Against the night's 40 steps, the few steps bring enclosed seas and
  thin water nearer the owner's, and leave about twice the owner's islets under 30 px. Brought
  onto America's sheet as a layer (centred), the editor's report counts the land pieces the
  generator drops as smaller than the smallest island: 81, 149 and 117 in the lands of seeds 7, 11
  and 13, and 110, 113, 109 and 64 in the owner's masks 1, 100, 200 and 300; 1 to 3 per cent of
  the land falls outside the area (the owner's 2 to 6) and none is refused [V-EXEC, the real
  bridge, 2026-12-03].
- **Memory.** The process peaks at 3.8 GiB while it makes a mask and holds 0.3 GiB after.
- **Threads.** The kernels use the generator's pool (`parallel.configure`, ADR 0006) and nothing
  else.
- **Distribution.** The model is in the Workshop hub itself, so a player downloads one item of
  337 MiB and nothing from elsewhere (owner, 2026-12-03). The release workflow builds from the
  repository and carries it like any file of the package. Each new export adds about 155 MB to
  the repository's history for good, so the model is written again only when its weights or its
  steps change.
- A cheaper native network (trained at night) would shorten the native stage, which is most of the
  time; the same file format carries it.
