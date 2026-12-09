# ADR 0014: Fantasy lands in the land editor and in generation

**Status:** Accepted 2026-12-03 ("a ready mechanism in the generator itself, at a
normal speed"). Amended the same day: a fantasy land is also an optional generation setting of
every continent that obeys the other generation settings ("natively for each
continent, optional, and wholly subject to the generation parameters").

## Context

The [fantasy land plan](../fantasy-land-plan.md) trains on curated fantasy-continent masks and
makes new ones of their kind. Experiment 075 trained its cascade once on all 620 masks: five
flow-matching networks make a mask at 64 px from noise, then 128, 256 and 512 px and the native
1254 px grey picture, each from noise and the level below. It works end to end, and its masks are
new (075, the night of 2026-12-03). As trained it ran in torch, 40 steps of Heun's method a stage
(79 network calls): 32 s a mask on the GPU and about half an hour on a processor. The generator
ships no machine-learning runtime, and players have no GPU to count on.

## Decision

- **The action.** *Invent a fantasy continent* in the land editor of both windows, in a block of
  its own at the top of the side panel (*Fantasy continent*: what it does, the button, a bar and
  **Cancel** in place), as the plan's first form of delivery; it began among the *Picture*
  commands, where review showed it read as a utility rather than a feature (2026-12-04). It runs as a
  task of the controller (`Task.FANTASY`), writes the mask to the data folder
  (`fantasy-lands/<seed>.png`, the last 20 kept), and the editor lays it on the sheet as a layer
  fitted inside the area a coast margin from its edge (`studio.layer_of` with the continent's
  settings, `fantasy_shape.fit`, the placement *fitted*), not over the whole sheet as an imported
  picture is, which pushed land past the area for the player to shrink. A world made from it is
  a drawn-land world and carries its picture. The texts say what the player gets, not what the
  network learned from.
- **The setting** (epoch 65). `new_world.fantasy_permille` of each continent (America, Africa,
  Oceania; 0 by default, off) gives its land the shape of a mask made from the continent's seed
  (`rnw.fantasy_shape`), as Omerika's template gives the Americas' (`rnw.omerika`): the mask's
  signed distance from its coast, laid on the continent's canvas, is added to the land density
  before the land is chosen, and every stage after it is the world's own. The window shows it as
  **Fantasy shape** in a group of its own under **Advanced**, for every continent; not with The
  Wall, Omerika, the real Americas or a drawn land (a drawing is the land itself; drawing one
  clears the setting), and not when the build or the processor cannot make masks. Total Chaos
  never draws it. A code carries it (`CHANGE_FIELDS`); its land stage is cached with the model, as
  the model's files count as code (`landcache.code_identity`).
  - **Placement.** The mask is centred on the bounds of the continent's area, as large as the
    square that fits them. A world with more land than the mask covers there gets a larger mask
    (3 % a step, up to three times) rather than land grown out of its coast, which drew scalloped
    rings of circles; a world with less land keeps the whole mask and its own noise cuts the land
    inside it to its share.
  - **Profile.** From -GAIN in the sea to +GAIN on the land over 32 px on either side of the
    coast, GAIN = 1.5 NOISE_SCALE at full strength and the strength's square of it below (as
    Omerika's likeness). The relief noise mostly stays within 0.4 NOISE_SCALE, so at full
    strength it moves the coast by a few pixels; the plateau and the noise stay below the ramp
    that keeps land off the area's edge (3 NOISE_SCALE there), so the coast along the edge is the
    generator's own. A plateau of 4 NOISE_SCALE defeated that ramp and the margin cut the land
    in straight lines; moving the coast to the land share before the noise eroded every bay and
    made a world of islands one continent.
  - **Sketches.** A land sketch lays a draft: the cascade's first three stages (256 px), a third of
    the time (8.6 s against 25.7 s on 16 threads); the upper stages refine that land's coast and
    keep its shape, so the sketch is the world's land but for its finest coast. The draft's land
    is never kept for a world (`fantasy_shape.drafting`, the stage cache skips it). Six sketches
    of America took 80 s instead of 61, of America and Africa 207 s instead of 144, at no higher
    peak [V-EXEC]. Masks are made one at a time (each takes every core) and the last eight are
    kept in the process.
  - **What the world type keeps.** The land share, exactly as without the shape (the share
    decides the threshold of the density); the noise of the land scale, octaves and persistence
    inside the shape, the centre, the coast margin, the smallest island, lakes, inland seas and
    every later stage. Where the world asks for less land than the mask, the shape bounds where
    land lies and the world type decides what fills it.
  - **A scattered world stays scattered.** The fantasy outline guides where islands gather.
    If the world's own relief has no piece holding 15 % of its land at the requested share,
    `fantasy_shape._plateau` measures the largest piece after blending the fantasy shape into
    the relief. The size cap runs from 15 % for tiny islands to 42 % for larger ones, the upper
    end of the measured archipelago preset (C116). The algorithm samples about 512 points across
    the area and reduces the plateau if the blend creates a larger mass. A world whose own
    relief already joins up uses the full plateau. The earlier guard capped the density inside
    the mask using unblended relief. It could suppress the bias even where the mask's own
    channels kept the islands apart, particularly on Oceania's default Archipelago.
  - **Required shore connections.** A stronger Fantasy shape shortens the reach of the pull
    towards a required shore. The full lift still applies at the contact, and the
    [regional approach](../continent-generation-plan.md#geography-and-the-starting-map) connects
    the shore. In Africa the unscaled pull could reach across most of the canvas and obscure
    the fantasy outline, even with the setting near full strength.
- **The Fantasy continent world type** (`fantasy`, epoch 65, code id 8): the land is the mask
  itself, with no world type's noise or share in its way (2026-12-04 design choice: the model's continent
  at "100 %", and in a generated world nothing of it may be cut). `new_world.fantasy_whole`
  (`fantasy_shape.whole_land`) lays the mask whole through `fit`: the largest square at which
  every 8 px block of the mask's land (grown by a pixel for the bilinear coast) lies the coast
  margin plus the block's half-diagonal from the area's outside, the canvas's side columns and its
  frame, found by halving the side between an eighth of the open bounds and the largest the
  bounds allow, the centre the first of 24 by 24 places across them, nearest the middle first. It
  holds at most `land_permille` (460) of the area, as the location budget does for a
  supercontinent. A mask that fits nowhere is refused (`FantasyShapeError`, a translated message),
  never cropped. A whole continent must also stand clear of its own picture's frame: over 49 seeds
  about one draft in six ran its land into the network's canvas edge, a straight cut (one
  Oceania's 34 px of land lay on the picture's last row). `fantasy_shape.whole_draw` passes over
  such a draw for the next (`model_seed(seed, draw)`, at most 16), judged on the draft at 2 of
  its 256 px (about 10 at the full size), so a land sketch and its world take the same draw; the
  full mask is checked again and refused if it still reaches the frame, and the editor's
  *Invent* takes the same draw. Masks that fill their square to 13 px or more of the frame (the
  fragmented style of the data) are kept: they are not cut, and such a continent has a squarish
  outline. The Fantasy shape setting keeps each seed's first draw. The
  land then takes the drawn-land path (`newworld._land_from_mask`: specks under the smallest
  island go, straits narrower than a location are cut, the Old World's island groups it reaches
  move), and every later stage is the world's own. On America's canvas of EU5 1.4.9 [V-EXEC,
  `local_data/fantasy-shape/whole.py`] seeds 7, 11 and 13 (13 on its second draw) were laid at
  sides 6691, 6480 and 6753 px (fit under a second), held 0.225, 0.200 and 0.274 of the area, had
  no laid pixel in the margin or outside the area, and lost 0.08 to 0.19 % of the laid land to
  specks and straits; the side is bound by the Old World's coasts. A world of America, Africa and
  Oceania all of the type (seed 11, `local_data/fantasy-type/logged_world.py`) was made in 400 s
  with their land at 0.182, 0.221 and 0.161 of each area and no laid pixel in a margin or outside
  an area; the window's estimate for it is 28,973 locations against the budget of 31,200, and
  three land sketches of the type took 53 s. The window hides the controls that do not shape that
  land (land share, centre, feature size, persistence, octaves, the Fantasy shape) and the quick
  **Land** choice (`controls.type_shows`, `quick_shown`); Random and Total Chaos never draw it
  (half a minute a world, and a draw keeps its old odds); a code carries it; an epoch before 65
  turns it into Continents and drops the Fantasy shapes in the window (`Controller._drop_fantasy`).
  Pinned presets cover the types of each epoch (`settings.presets_of`), so adding it changed no
  released epoch's pin.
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
  | `base64` | 10 Heun from noise | 19 | nearest training mask 0.475 at the median (0.473); enclosed seas 2.60 (2.92; dataset 2.46) |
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

- **Regional blends at 98 %** [V-EXEC, seed 1203, EU5 1.4.9 build 26655995, all three regions,
  default regional presets, full masks]. With the revised blend, Oceania's finished land
  inside the fantasy contour grew from about 58 % to 74 % of its land, with 15.9–16.0 % of the
  canvas dry. In Africa, overlap with the fantasy mask (intersection over union) rose from
  0.474 to 0.489, with 43.4–43.5 % of the canvas dry. In the draft of seed 11, the mask's
  waterways cut the share of Africa's largest mass from 95 % to 53 % while preserving the
  required approach through the original Asian border.
- **Original calibration on America's canvas** [V-EXEC, seed 7 on EU5 1.4.9, strength 1000
  against 0, `local_data/fantasy-shape/smoke.py`]:

  | World type | Land asked | Land, off / on | Pieces, off / on | Land in masses of 3 % or more, off / on | Overlap with the mask |
  |---|---|---|---|---|---|
  | Supercontinent | 0.460 | 0.435 / 0.436 | 41 / 53 | 0.98 / 0.96 | 0.66 (mask 1.27 times the area's height) |
  | Continents | 0.340 | 0.317 / 0.323 | 45 / 105 | 0.97 / 0.92 | 0.77 |
  | Small continents | 0.255 | 0.240 / 0.244 | 68 / 55 | 0.95 / 0.92 | 0.73 |
  | Archipelago | 0.170 | 0.164 / 0.164 | 364 / 319 | 0.61 / 0.68 | 0.30 (0.16 off) |
  | Islands | 0.153 | 0.149 / 0.148 | 683 / 588 | 0.35 / 0.59 | 0.34 (0.15 off) |

  The land share is the world type's within one per cent. The overlap of the raw density's land
  with the mask is 0.96 to 0.98 where the shares agree; the coast margin against the Old World,
  lakes and the smallest island take the rest. The largest island of the world of islands holds
  0.11 of its land (0.06 off) and of the archipelago 0.14 (0.11); at seed 11, 0.14 (0.07) and
  0.17 (0.08), with 483 and 290 pieces. Both stay within their types' own range (C116: islands'
  largest mass 13 to 25 %, the archipelago's 21 to 42 %); with the full plateau they had made
  0.46 and 0.51 of the shape land and 268 and 157 pieces. The strength moves the
  continents' overlap with the mask from 0.28 (off) through 0.32, 0.39, 0.51, 0.67 and 0.75 at
  125, 250, 375, 500 and 750 to 0.77 at 1000: the noise has most of the say below a third, the
  shape most of it above two thirds.
- **A world of America and Africa, both at full strength** (`continents`, seed 1203), took 267 s
  and peaked at 10.8 GiB, as a world of two continents does without the shape [V-EXEC]. Six
  sketches with a fantasy Oceania took 216 s and peaked at 14.7 GiB; a world of three continents
  without the shape was not sketched beside it.
- **Memory floor.** With one thread and 1,500 MiB of working memory (`RNW_THREADS=1
  RNW_MEMORY=1500`), the same America peaks at 7.70 GiB with the shape and 7.73 GiB without it:
  the mask's own peak (5.6 GiB, from 1.8 GiB before it) stays under the export's later one, and
  the model is read for each mask (0.2 s) and let go, not held through the export (holding it
  had cost 0.15 GiB) [V-EXEC, VmHWM, 2026-12-04]. Both are above the 7.3 GiB that the 8 GB figure
  allows; the shape does not raise it (the floor's rise is ADR 0006's amendment of 2026-12-04).
- **Reproduced.** America at full strength (`continents`, seed 1204) made on 16 threads and on one
  (`RNW_THREADS=1`) gives the same 912 files byte for byte; only the record's time differs
  [V-EXEC].
- **The model is part of the epoch.** A world with the setting depends on the network's
  arithmetic and on its weights. When epoch 65 is frozen, a new export of the model changes those
  worlds: it needs a new epoch, and the parts that epoch 65 read stay in the package.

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
  the 620 training masks and the night's 48 [V-EXEC, `chain.py`]; the kernels change only rounding and
  the noise is another draw of the same distribution [INFERRED: the same statistics]:

  | Level | Enclosed seas (dataset, night's) | Thin sea (dataset, night's) | Specks of sea/land under 30 px (dataset, night's) |
  |---|---|---|---|
  | 128 | 1.71 (1.68, 1.88) | 27.2k (28.7k, 26.3k) | 13/81 (16/91, 14/87) |
  | 256 | 1.25 (1.10, 1.46) | 14.6k (14.0k, 11.6k) | 29/175 (26/171, 17/158) |
  | 512 | 1.12 (0.79, 1.25) | 6.2k (6.4k, 4.5k) | 32/251 (33/183, 13/180) |
  | 1254 | 1.06 (0.60, 1.15) | 4.6k (4.1k, 3.1k) | 17/150 (11/81, 4/66) |

  The nearest training mask lies 0.474 away at the median and 0.549 at most (training masks to
  each other 0.473 and 0.579). Against the night's 40 steps, the few steps bring enclosed seas and
  thin water nearer the dataset, and leave about twice the dataset's islets under 30 px. Brought
  onto America's sheet as a layer (centred), the editor's report counts the land pieces the
  generator drops as smaller than the smallest island: 81, 149 and 117 in the lands of seeds 7, 11
  and 13, and 110, 113, 109 and 64 in reference masks 1, 100, 200 and 300; 1 to 3 per cent of
  the land falls outside the area (reference masks 2 to 6) and none is refused [V-EXEC, the real
  bridge, 2026-12-03].
- **Memory.** The process peaks at 3.8 GiB while it makes a mask and holds 0.3 GiB after.
- **Threads.** The kernels use the generator's pool (`parallel.configure`, ADR 0006) and nothing
  else.
- **Distribution.** The model ships in the Workshop hub itself, so a player downloads one item of
  337 MiB with no separate runtime download (2026-12-03). The release workflow builds from the
  repository and carries it like any file of the package. Each new export adds about 155 MB to
  the repository's history for good, so the model is written again only when its weights or its
  steps change.
- A cheaper native network (trained at night) would shorten the native stage, which is most of the
  time; the same file format carries it.
