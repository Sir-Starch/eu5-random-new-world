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
  distance over the training part's spread. Its band is the distance of real, unseen masks
  (subsets of fold *k* against the other four folds). A statistic passes inside the band's 97.5th
  percentile, and a row passes when all its statistics do.
- **Novelty** (`novelty.py`): whole masks by their best overlap at 96 × 96 (best of the eight turns
  and mirrors) with any training mask; 64 px coast windows by their nearest training window (GPU);
  and variety (overlap with the other masks of the same set).
- **Classifiers** (`classify.py`): networks trained to tell the set's masks of fold *k* from the
  owner's unseen fold *k* (split by family, halves swapped), on the whole mask at 256 px and at
  1254 px, and on coast windows of 64, 128 and 256 px. The floor is the `copy` baseline (real
  masks of other prompts): a set passes a test when its accuracy is within that floor's interval.

The folds (`folds.json`, tracked) are by prompt family: 112, 117, 112, 116 and 117 masks of 9 or 10
families each.

## Detectors added in this experiment

To 072's measurements (land, frame, coast, widths, indentation, gulfs; subcontinents, necks,
straits, rings), `detectors.py` adds:

| Pattern | Detector |
|---|---|
| Straits: bend, tortuosity, width profile | the sea's midline between land pieces of 200 px or more (where the nearest piece changes), up to 64 px wide, thinned and cut into paths: length, length over chord, mean turning per pixel, sweep of direction, width and its variation along the path |
| Branching inlets | sea narrower than 6 px, thinned; networks of 40 px with two or more forks: tips, Strahler order from the mouth, angle between the two arms of each fork |
| Curls, spirals, hooks | the coast traced at sub-pixel level, smoothed at 4 and 16 px; stretches turning 270 degrees or more within 30 sigmas, spirals (360 or more), how one-sided they are (not which side: a mirror swaps it) |
| Rings and crescents | gulfs filled by a closing at r = 64 px, per gulf of 3,000 px: the share of its rim that is land (a crescent's bay is nearly all land round) |
| Islands and satellite trails | pieces from 24 px to 2 % of the land: size, distance to the nearest mainland, spacing |
| Inland seas and lakes | sea not reaching the frame, by size |
| Edge ramp | share of grey coast pixels, and the Spearman correlation of a grey pixel with the land share of its eight neighbours |
| Character along one coast | roughness (indentation at r = 8 and 32) per cell of a 4 × 4 grid, and its spread inside one mask |

Every detector is checked to give the same numbers under the eight turns and mirrors, within
sampling (the centre of the land is measured as its distance from the frame's centre). Checked on
synthetic shapes: a sinuous strait 20 px wide gives one path of width 21, a mean turning of 0.008
per pixel against 0.009 computed, and a sweep of 89 degrees against 86. A three-fork crack gives
4 tips and Strahler order 2.

## Results [V-EXEC 2026-11-30]

**The gate of phase 1 is passed**: the real-vs-real floor is stable (the band edges from two halves
of the draws agree within 15 % for every statistic) and every baseline fails what it should fail
and passes what it should pass.

| Baseline | Register (13 rows) | Novelty | Classifiers (accuracy; 0.5 = chance) |
|---|---|---|---|
| `copy`: training masks, turned or mirrored | all pass (worst 0.53 of the band) | **fails**: whole overlap 0.998, 24 % of coast windows nearer than real ones get (real: 1 %) | the floor: 0.48 to 0.52 on all five tests |
| `noise`: fractal noise on a round mass | **all fail** (up to 51 times the band) | fails (generic: overlaps everything, masks alike) | **fail**: 1.00, 0.99 whole; 0.92, 0.75, 0.86 windows 64/128/256 |
| `detail`: unseen masks reduced to a quarter and enlarged | whole land, subcontinents, rings, inland seas and character **pass**; straits, inlets, tendrils, curls, fine gulfs, islands, coast texture **fail** | passes (it is unseen real layout) | **fail**: 1.00, 0.99 whole; 0.89, 0.71, 0.79 windows |

So a generator that copies is caught by novelty, one that is generic by everything, and one that
gets the layout but loses the pixel detail passes the whole-shape rows and fails the detail rows
and the classifiers. The `detail` and `noise` sets get a linear grey edge 1.6 px wide, which matches
the dataset's share of grey coast pixels but not its ramp profile (the edge row still fails them).

What the detectors found in the owner's 574 masks (medians per mask, 10th to 90th percentile):

- **Straits**: 60 paths per mask (31 to 98), 36,243 in all; width 32 px (19 to 52), sweep of
  direction 45 degrees (10 to 149), length over chord 1.11 (1.06 to 1.61).
- **Branching inlets**: in 195 masks, 51 with five or more networks, 13 with fifteen or more;
  1,008 networks, Strahler order 2 (836) or 3 (168); forks open 90 degrees (62 to 146).
- **Curls**: at 16 px, 17 curls (10 to 24) and 7 spirals (3 to 12) per mask. Inside one mask they
  mostly turn the same way: how one-sided they are has a median of 0.43, where random sides would
  give about 0.19. The masks have a swirl.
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
$P/baselines.py             # the copy, noise and detail sets
$P/harness.py floor         # the owner's features and the register's band
$P/harness.py judge copy noise detail
$P/harness.py report        # local_data/fantasy-harness/report.md and the gate
$P/motifs.py                # local_data/fantasy-harness/motifs/scale{64,128,256}.png
```

Outputs stay in `local_data/fantasy-harness/` (features, sets, reports, sheets). Load: 12 worker
processes of one thread each, the GPU for novelty, classifiers and motifs. Remove: delete
`local_data/fantasy-harness` and `local_data/fantasy-env`.
