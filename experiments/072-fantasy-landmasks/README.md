# 072 — Fantasy land masks: the owner's training set

2026-11-29; generator **1.3.0 (epoch 64)**, EU5 not involved. Offline only.

## What it is

620 black-and-white pictures of fantasy continents (white land, black sea), 1254 × 1254, made by
the owner with an image generator, about ten per prompt, in two batches: 574 from 49 prompt
wordings on 2026-11-29 and 46 mostly fragmented ones from 5 on 2026-12-02 (`batches` and
`families` in `manifest.json`; the file names carry the first 80 characters of each prompt). They
are the training and evaluation data for a generator that learns to make masks of their kind
([plan](../../docs/fantasy-land-plan.md)).

## Where it lives and why it is not in git

- The pictures are in `local_data/fantasy-masks/masks/NNNN.png` (205 MB, one grey channel), not
  tracked. Tracked here: `ingest.py`, `analyze.py`, `structure.py`, `branching.py`, `manifest.json` (id, original name, prompt
  family, hash of the original file and of the grey pixels, land share) and this file.
- Why: 636 MB would quadruple the public repository's pack and published history is permanent;
  the pictures come from an image generator and the repository's rule is that generated and
  game-derived rasters stay local ([legal](../../docs/legal.md), AGENTS); a tracked dataset would
  be a new public asset. What ships later is the small trained model, not the pictures.
- The copy is reproducible from the manifest: `ingest.py ingest --source DIR` rebuilds it from the
  original files (their hashes are in the manifest) and `ingest.py verify` checks a copy's pixels.
  `local_data/` is not backed up by git: keep the original folder too.
- The three colour channels of the source differ by 0.3 levels on average (up to 36 at a pixel):
  colour noise of the source, no shape. The copy keeps the **luminance** as one grey channel.
  Nothing is thresholded: the grey ramp at a coast (0.7 px wide between levels 64 and 192) is
  kept. It holds the shore's position inside the pixel (experiment 073: a grey level follows the
  land share of its neighbours, Spearman 0.78).

## What the pictures are [V-EXEC 2026-11-29, `analyze.py`]

Land is level ≥ 128. Percentiles over the 574 pictures (10th / median / 90th):

| Measure | 10th | median | 90th | Note |
|---|---|---|---|---|
| land share | 0.27 | 0.34 | 0.41 | range 0.15 to 0.50 |
| pixels in all | | | | 903 million; land 308 million; coast (land beside sea, 4-connected) about 20 million |
| pieces of land (4-connected) | 116 | 206 | 337 | 137 of them reach 24 px (the editor's `SPECK`) |
| pieces of 500 px or more | 10 | 18 | 31 | |
| largest piece's share of the land | 0.34 | 0.86 | 0.95 | |
| enclosed seas | 1 | 8 | 28 | 500 px or more: median 0, 90th percentile 2 |
| box of the land / frame | 0.84 | 0.90 | 0.94 | margin to the frame: median 24 px |
| centre of the land | 0.45 / 0.44 | 0.49 / 0.49 | 0.51 / 0.51 | down / across; the frame's middle is 0.5 |
| coast length / root of the area | 27.8 | 38.6 | 49.5 | a disc is 3.5 |
| coast box-counting dimension | 1.17 | 1.21 | 1.26 | scales 2 to 64 px |
| land width (twice the distance to the sea) | 4.5 | 32 | 104 | over the land's pixels: their 10th, 50th, 90th |
| sea width, likewise | 7.2 | 51 | 218 | |
| land / sea removed by a 3 × 3 opening / closing | 0.4 / 0.1 % | 0.9 / 0.2 % | 1.4 / 0.4 % | features of two pixels or less |
| indentation at r = 8 / 16 / 32 / 64 / 128 px | 0.05 / 0.13 / 0.24 / 0.38 / 0.48 | 0.08 / 0.17 / 0.31 / 0.46 / 0.55 | 0.11 / 0.22 / 0.37 / 0.53 / 0.63 | share of the land closed by a disc of r that is sea: bays and gulfs narrower than 2r |
| gulfs of 3,000 px or more at r = 64 | 5 | 10 | 16 | 5,976 in all |
| nearest other picture, overlap at 96 × 96 | 0.41 | 0.47 | 0.51 | best of eight turns and mirrors; any picture 0.467, of another family 0.466 |

**Structure** [V-EXEC 2026-11-29, `structure.py`]: each picture split into *subcontinents* (lobes of
land by the maxima of the distance to the sea, joined unless a neck narrower than 0.72 of the smaller
lobe's radius lies between them; a prototype, thresholds not tuned) and the links between them.

| Per picture | 10th | median | 90th | In all |
|---|---|---|---|---|
| subcontinents (at least 1.2 % of the land) | 5 | 10 | 15 | 5,763 |
| necks between them | 3 | 7 | 12 | 4,112 |
| groups of subcontinents joined by necks | 1 | 2 | 6 | 1,799 |
| straits (no neck, a gap of 64 px or less) | 0 | 3 | 10 | 2,676 |
| rings (cycles of necks) | 0 | 0 | 1 | 148; 79 pictures have one |
| largest subcontinent's share of the land | 0.17 | 0.31 | 0.69 | under 0.5 in 429 pictures |
| satellites' share of the land | 0.05 | 0.08 | 0.14 | |
| neck width (median of the picture), px | 33 | 48 | 67 | strait gap, median of the picture: 29 |

**Branching inlets** [V-EXEC 2026-11-30, `branching.py` on every fourth picture; the full set by
experiment 073's detector]: sea networks narrower than 6 px whose skeleton is 40 px or longer and
that have two or more branch points (a dendritic fjord is a tree). Of all 574 pictures, 52 hold one
or more and 7 hold five or more, 117 networks in all; the longest skeleton is 838 px. (`branching.py`
counts branch-point pixels, so one fork can count twice: its figures are higher.) The same on land
(tendrils, spits): 12 of 144 sampled pictures, none over 55 px.

Tails: 123 pictures are fragmented (the largest piece under half the land), 32 scattered (under a
quarter), 67 have two or more enclosed seas of 500 px, 15 fill less than three quarters of the
frame, 7 touch it, 15 are under 20 % land and 10 over 45 %. Picture **0328**, a collage of ten
small lands in one frame (not one continent), is removed on the owner's word (2026-11-30):
`ingest.py` skips it by its hash and lists it under `excluded` in the manifest; 574 pictures remain.

## The second batch (2026-12-02)

The 64 px learning curve found fragmented masks thin in what a generator makes
([074](../074-fantasy-learning-curve/README.md)), and the owner made 46 more of them. They are
pictures 0001–0047 of that day's folder (there is no 0041), ids **1001–1047** in the set, from 5
prompts with 10, 10, 10, 10 and 6 pictures [V-EXEC 2026-12-02]:

- Two of the prompts start with the same 80 characters as families 3 and 29 of the first batch.
  Their masks are no nearer to those families than to the others: 10th and 19th nearest of 49 by
  the mean overlap at 64 px. They are new families (49–53), as every prompt of a new batch is.
- The largest piece holds under half the land in all 46. Measured as the harness measures at
  64 px, 45 are fragmented and **29 scattered** (the largest piece under a quarter of the land).
  The first batch has 69 and 4 of 574 at that size, so this is also the first real number of
  scattered masks.
- Land 0.22–0.46 (median 0.36), none touches the frame, median margin 22 px.
- Kinds: rings of land round an inner sea (0001–0008, 0017, 0046), archipelagos that fill the frame
  (0009–0012, 0031–0036), massifs split by cracks (0013–0016, 0040–0047), chains and arcs (0018–0030,
  0037–0039).
- No picture copies the first batch: its best overlap with a first-batch mask at 64 px is 0.56 at
  most, where the first batch's own nearest pairs reach 0.66. Within a prompt the pictures look
  alike (nearest of the batch up to 0.58, against a median 0.48 in the first batch). For the folds
  they count as 5 families, not 46 independent shapes.

The tables above describe the first batch; the harness measures both.

Reading: a picture is a **cluster of lobes** (ten, none dominant) joined by necks and straits, so the
data for the large forms is thousands of parts, not 574 pictures. The **coast is real, native detail** (crisp edge, features from about 4 px, 1.2
dimension, 38 × the root of the area) cut at every scale, from capes to gulfs through a whole
continent (the indentation rows): that is what the set teaches. The **frame is an artefact** of
the pictures being square (one round mass filling 90 % of it, centred) and is described here, not a
target of the plan. Pictures of one prompt are no closer to each other than to those of another
(0.467 against 0.466), so the families are not separable by silhouette and there are no
near-duplicates at 96 × 96.

## Commands

```sh
uv run python experiments/072-fantasy-landmasks/ingest.py ingest --source DIR1 --source DIR2   # copy + manifest, batches in order
uv run python experiments/072-fantasy-landmasks/ingest.py verify                # copy against manifest
uv run --with scipy python experiments/072-fantasy-landmasks/analyze.py         # table above, stats.json
uv run --with scipy --with scikit-image python experiments/072-fantasy-landmasks/structure.py  # structure.json
uv run --with scipy --with scikit-image python experiments/072-fantasy-landmasks/branching.py  # branching inlets
```

Remove: delete `local_data/fantasy-masks`. Nothing is installed anywhere.
