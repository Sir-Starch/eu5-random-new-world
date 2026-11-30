# 073 — Fantasy-mask harness: how a generated mask is judged

2026-11-30; generator 1.3.0 (epoch 64), EU5 not involved. Offline only. Phase 1 of the
[fantasy land plan](../../docs/fantasy-land-plan.md): the instruments that will judge a generator
of masks like the owner's ([experiment 072](../072-fantasy-landmasks/README.md)), built and
checked against baselines before any generator exists.

## What it judges

A *set* is per fold *k* a folder of grey PNG masks from a generator trained without fold *k*:
`local_data/fantasy-harness/sets/<name>/fold<k>/`. Three verdicts:

- **Register** (`register.py`, `detectors.py`): every row of the plan's pattern register as
  statistics of detectors (per-mask scalars, or the pooled items: every strait, inlet network,
  curl, island). The distance of a set from the training part of its fold is a Wasserstein
  distance over the training part's spread, as a median over 40 subsets of 80 % and then over the
  five folds. The band comes from real, unseen masks (fold *k* against the other four): for each
  of the five places of the median a fold and one of its subsets are drawn, 20,000 times, and a
  statistic passes inside the 97.5th percentile, a row when all its statistics do. A generator
  never makes fold *k*'s own masks, so the band carries the difference between folds of different
  families, not only subset noise: with five folds of about ten families it says roughly "no
  farther from the training part than the farthest of the owner's unseen folds", which is what
  five folds resolve. (A band of one subset per fold put the owner's own unseen masks at 0.85 to
  0.98 of its edge and flipped their verdicts when a fold was left out.) Every verdict is also
  given with each fold left out, band and set, because some patterns live in a few families.
- **Novelty** (`novelty.py`): whole masks by their best overlap at 96 × 96 (best of the eight turns
  and mirrors) with any training mask; 64 px coast windows by their nearest training window (GPU);
  and variety (overlap with the other masks of the same set).
- **Classifiers** (`classify.py`): networks trained to tell the set's masks of fold *k* from the
  owner's unseen fold *k*, on the whole mask at 256 px and at 1254 px, and on coast windows of 64,
  128 and 256 px. The masks are split in halves by family and the halves swapped; the set's *n*-th
  mask goes with the owner's *n*-th, so a set made from the owner's own masks is never scored by a
  network that trained on their sources (without this, such a set scored far below chance). The floor is the `copy` baseline (real
  masks of other prompts): a set passes a test when its accuracy is within that floor's interval.
  The networks see the land (level 128 or more), not the grey picture: the owner's pictures carry
  a few levels of noise from their source inside land and sea (37 % of pixels are not exactly 0 or
  255) and a ringing of 3 to 5 levels within 6 px of the coast, which a network would learn in
  place of the shape. The grey edge is the register's edge row.

The folds (`folds.json`, tracked) are by prompt family: 112, 117, 112, 116 and 117 masks of 9 or 10
families each.

## Detectors added in this experiment

To 072's measurements (land, frame, coast, widths, indentation, gulfs; subcontinents, necks,
straits, rings), `detectors.py` adds:

| Pattern | Detector |
|---|---|
| Straits: bend, tortuosity, width profile | the sea's midline between land pieces of 200 px or more (where the nearest piece changes), up to 64 px wide, thinned and cut into paths: length, length over chord, mean turning per pixel, sweep of direction, width and its variation along the path |
| Branching inlets | sea narrower than 6 px, thinned, spurs under 8 px removed; networks of 40 px with two or more branch points: tips (without the mouth), Strahler order from the mouth, angle between the main axes of the two arms leaving each fork; averaged over the eight turns and mirrors, since thinning is not exactly symmetric |
| Curls, spirals, hooks | the coast traced at sub-pixel level, smoothed at 4 and 16 px and sampled every pixel; stretches turning 270 degrees or more within 30 sigmas, the strongest first and none within 30 sigmas of a stronger one (a closed coast wraps round, so where it starts does not matter); spirals (360 or more), how one-sided they are (not which side: a mirror swaps it) |
| Rings and crescents | gulfs filled by a closing at r = 64 px, per gulf of 3,000 px: the share of its rim that is land (a crescent's bay is nearly all land round) |
| Islands and satellite trails | pieces from 24 px to 2 % of the land: size, distance to the nearest mainland, spacing |
| Inland seas and lakes | sea not reaching the frame, by size |
| Edge ramp | share of grey coast pixels, and the Spearman correlation of a grey pixel with the land share of its eight neighbours |
| Character along one coast | roughness (indentation at r = 8 and 32) per cell of a 4 × 4 grid, and its spread inside one mask |

`checks.py` checks the detectors [V-EXEC 2026-11-30]:

- **Drawn shapes.** A strait winding along a sine through a block of land, 20 px wide, gives one
  path of width 19.8, mean turning 0.0090 per pixel against 0.0090 drawn, and a sweep of direction
  of 94 degrees against 93 (its length over chord 1.27 against 1.23: a thinned line steps from
  pixel to pixel). A comb-shaped crack gives 4 tips, Strahler order 2 and forks of 90, 90 and 90
  degrees, as drawn; a crack that forks twice gives 4 tips, order 3 and forks of 69, 61 and 60
  degrees against 70, 60 and 60.
- **Turns and mirrors.** Three masks in their eight orientations: the largest difference between
  orientations is 0.23 of a statistic's spread over the 574 masks (the box-counting dimension of
  072, whose grid of boxes falls differently on a turned picture), 0.15 for curls and spirals and
  under 0.12 for every other statistic. The first version of the detectors failed this: counting
  curls from where a coast's tracing starts, counting junction pixels for forks and the thinning's
  asymmetry made branching inlets and curls vary by up to 1.5 spreads between orientations, and a
  fork's angle was measured 15 degrees too wide. They were fixed before the results below.

## Results [V-EXEC 2026-11-30]

**The gate of phase 1 is passed.** Every baseline fails what it should fail and passes what it
should pass, and these verdicts hold with any one fold left out.

| Set | Register (13 rows; worst statistic over its band edge) | Novelty | Classifiers (accuracy; 0.5 = chance) |
|---|---|---|---|
| `copy`: training masks, none twice, turned or mirrored | all pass (worst 0.64) | **fails**: whole overlap 0.998; 26 % of coast windows as near a training window as real ones get in 1 % | the floor: 0.52, 0.54 whole (256, 1254 px); 0.50, 0.50, 0.50 windows (64, 128, 256 px) |
| `noise`: fractal noise on a round mass | **all fail** (3.8 to 64 times the band) | fails (generic: overlaps everything, masks alike) | **fail**: 1.00, 1.00; 1.00, 1.00, 1.00 |
| `detail`: unseen masks, detail under 4 px lost | whole land and subcontinents pass (0.79, 0.78); straits, inlets, tendrils, curls, fine gulfs, islands, coast texture **fail** (1.3 to 3; no branching inlet at all); rings and inland seas fail at the edge (1.03, 1.02), verdicts that change with a fold left out | passes | **fail**: 0.88, 0.95; 0.98, 0.99, 1.00 |
| `detail2`: detail under 2 px lost (a probe) | tendrils (1.31) and curls (1.02) fail, the rest passes | passes | 0.51 at 256 px; **fail** 1.00 at 1254 px and 0.96, 0.99, 1.00 on windows |
| `edge`: the owner's unseen masks, only the grey redrawn | every row passes but the edge row (15.7) | passes | the owner's land, so chance by construction |

What this says about the harness:

- **The classifiers are the fine-detail gate.** They catch a loss of detail under 2 px with near
  certainty, at native size and on windows. The register is what names the pattern that is off: it
  sees a loss under 4 px in every row of detail, and a loss under 2 px only in thin land tendrils
  and, at the edge of its band, in curls.
- **The edge row tells the grey apart.** With the land kept exactly, a redrawn edge passes every
  other row and fails the edge row by 16 times its band: the owner's ramp (with its ringing and
  noise) is a distinct, measurable property that the finest level of a generator has to learn.
- **The families set the band's width.** The owner's own unseen masks sit at a median of 0.55 of
  the band's edge. Left out one at a time, folds move 49 of 71 band edges by more than 15 % (inlet
  statistics by up to 93 %: most branching inlets are in a few families). That is the resolution of
  574 masks in 49 families, and it is why the verdicts are also given without each fold.
- **The floor.** `copy` scores 0.54 at 1254 px: its masks come from a few training families in both
  halves of the test, so a network learns their style. A generator trained on those families
  carries the same, so `copy` is its floor.
- Four measures were wrong in the first version and are fixed here. Counting junction pixels as
  forks had found 1,008 branching networks in 195 masks; the real count is below. Curls depended on
  where a coast's tracing started. Copies were drawn with repeats. And a set made from the owner's
  masks was judged by networks trained on their sources: it scored far below chance.

What the detectors found in the owner's 574 masks (medians per mask, 10th to 90th percentile):

- **Straits**: 58 paths per mask (30 to 97), 35,516 in all; width 32 px (19 to 52), sweep of
  direction 47 degrees (10 to 154), length over chord 1.11 (1.06 to 1.67).
- **Branching inlets** (two or more branch points): rare and concentrated in a few families, 117
  networks in all; 52 masks hold one or more, 7 hold five or more. Strahler order 2 for most (105),
  3 for 4; forks open 63 degrees (33 to 152); the longest is 838 px.
- **Curls**: at 16 px, 14 curls (9 to 19) and 4 spirals (2 to 8) per mask; at 4 px, 54 and 15.
  Inside one mask they mostly turn the same way: how one-sided they are has a median of 0.33,
  where random sides would give 0.19. The masks have a swirl.
- **Crescents**: 1,706 bays of 3,000 px whose rim is nine tenths land.
- **Islands**: 135 per mask (86 to 209), 81,415 in all.
- **Edge**: half the coast pixels are grey, and a grey level follows the land share of its eight
  neighbours (Spearman 0.78, 0.76 to 0.81): the ramp holds the shore's position inside the pixel,
  so the finest level of a generator is trained on the grey, not a threshold.

**Motif sheets** (`motifs.py`, `local_data/fantasy-harness/motifs/scale{64,128,256}.png`): 20
groups per window size, 8 windows from different masks each. Groups found without being named
include branching fjords, hairline cracks, trails of islets along a current, and spiral arms. The
owner's verdict on which groups are patterns becomes rows of the register.

## Commands

```sh
uv venv --python 3.12 local_data/fantasy-env      # once: an isolated environment, not the project's
uv pip install --python local_data/fantasy-env/bin/python \
    --index-url https://download.pytorch.org/whl/cu128 "torch==2.8.0+cu128"
uv pip install --python local_data/fantasy-env/bin/python numpy scipy scikit-image pillow scikit-learn

P="env OMP_NUM_THREADS=1 nice -n 10 local_data/fantasy-env/bin/python experiments/073-fantasy-harness"
$P/folds.py                 # folds.json (tracked)
$P/baselines.py             # the copy, noise, detail, detail2 and edge sets
$P/harness.py floor         # the owner's features and the register's band
$P/checks.py                # the detectors on drawn shapes and turned masks
$P/harness.py judge copy noise detail detail2 edge
$P/harness.py report        # local_data/fantasy-harness/report.md and the gate
$P/motifs.py                # local_data/fantasy-harness/motifs/scale{64,128,256}.png
```

Outputs stay in `local_data/fantasy-harness/` (features, sets, reports, sheets). Load: 12 worker
processes of one thread each, the GPU for novelty, classifiers and motifs. Remove: delete
`local_data/fantasy-harness` and `local_data/fantasy-env`.
