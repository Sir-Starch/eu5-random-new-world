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
| Sea channels: fjord trees, winding cracks, sea fingers | the sea's medial axis (frame padded with sea, specks filled), without the spurs that bumps of a wall grow (a branch stays when it reaches 8 px beyond the wall it leaves), only where both banks are one land piece (not island passages or straits); its networks narrower than 6, 16 and 40 px (`sea_r3`, `sea_r8`, `sea_r20`), of 40 px or more, the mouth where a network meets wider sea. Per network its stem (longest path from the mouth): length, length over chord, bend, width, width variation, net turning; with two or more branch points its tree: tips (without the mouth), Strahler order, the angle between the main axes of the two arms leaving each fork, read beyond the channel's wall. Averaged over the eight turns and mirrors, since thinning is not exactly symmetric |
| Land arms: peninsulas, swept arms, hooks | the same networks of the land's medial axis narrower than 64 px (`land_r32`), and how one-sided the bending of a mask's arms is |
| Island arcs and trails | islands joined to neighbours across gaps up to 32 px by a minimum spanning tree; chains of 4 or more: islands, straightness of the course through their centres, net turning, share of the turning that goes one way, alignment of elongated islands with the course |
| The owner's picked motifs | `occupancy.py`: 600 coast windows per mask and window size, given by the motif model to its nearest group; the share in each picked group (`motif_<size>_<row>`) |
| Curls, spirals, hooks | the coast traced at sub-pixel level, smoothed at 4 and 16 px and sampled every pixel; stretches turning 270 degrees or more within 30 sigmas, the strongest first and none within 30 sigmas of a stronger one (a closed coast wraps round, so where it starts does not matter); spirals (360 or more), how one-sided they are (not which side: a mirror swaps it) |
| Rings and crescents | gulfs filled by a closing at r = 64 px, per gulf of 3,000 px: the share of its rim that is land (a crescent's bay is nearly all land round) |
| Islands and satellite trails | pieces from 24 px to 2 % of the land: size, distance to the nearest mainland, spacing |
| Inland seas and lakes | sea not reaching the frame, by size |
| Edge ramp | share of grey coast pixels, and the Spearman correlation of a grey pixel with the land share of its eight neighbours |
| Character along one coast | roughness (indentation at r = 8 and 32) per cell of a 4 × 4 grid, and its spread inside one mask |

## The owner's picks (2026-11-30)

On the motif sheets the owner said everything matters, many groups are alike, and picked 16 rarer
groups to keep, marking 256/20 and 128/20 (most), 256/19 and 64/17. They are four rows of the
register. A row carries a hand detector's geometry where its response separates the group's
windows from all others (column AUC: the detector's amount inside each of the 17,220 windows of
that size, the group's windows against the rest), and every row carries the share of a mask's
windows in each of its groups (`occupancy.py`), which is what covers the groups no hand detector
separates. The groups are the owner's as seen: the sheets' grey model, run again, put 7 or 8 of
the 8 windows each picked row shows into one group (`motifs.py picks`), and these groups are
measured by an encoder trained on the land only (`motifs.py model`), which finds them with the
recall and precision of the last column.

| Pick | What the windows show | Row | Detector AUC | Land model recall, precision |
|---|---|---|---|---|
| **256/20**, **128/20** | trees of sea channels branching into the land, trunks to about 35 px, twigs of 3 to 5 | Fjord trees | sea channels < 16 px: 0.92, 0.84 | 0.90, 0.89; 0.89, 0.90 |
| **64/17** | the twigs of those trees | Fjord trees | 0.86 | 0.88, 0.94 |
| **256/19** | long winding cracks 4 to 10 px wide, lobed walls | Winding sea cracks and fingers | 0.89 | 0.90, 0.89 |
| 256/18, 128/18 | winding inlets, some forking at their heads | Winding sea cracks and fingers | 0.74, 0.90 | 0.85, 0.81; 0.93, 0.94 |
| 128/10, 64/5 | sea fingers 8 to 20 px wide, lobed | Winding sea cracks and fingers | sea channels < 40 px: 0.80, 0.81 | 0.90, 0.84; 0.89, 0.87 |
| 256/7, 256/17, 128/15, 64/18 | arcs and trails of islets along the swirl, hooked crescents | Island arcs and trails | islands in chains: 0.81, 0.70, 0.78, 0.75 | 0.88, 0.84; 0.87, 0.89; 0.83, 0.88; 0.79, 0.79 |
| 256/4 | a coast breaking up into islets | Island arcs and trails | 0.76 | 0.84, 0.80 |
| 256/8, 256/14, 256/15 | curling bays, interlocking and swept arms | Swept arms and curling bays | land arms < 64 px: 0.43, 0.77, 0.67 (curls at 4 to 32 px: 0.50 to 0.68) | 0.82, 0.81; 0.80, 0.84; 0.76, 0.81 |

Branching of channels tells fjord trees from cracks only partly (forks per length, 256/20 against
256/19: AUC 0.75): both are the same channels, more or less branched, and both rows hold them.

**Rare patterns are also judged pooled.** The first version of these rows judged every count and
share only per fold, and that let a set lose most of its fjord trees: with the trees taken out of
75 % of the masks and the channels' length kept, the fjord row still passed (it failed at 90 %). The
motif model saw the loss (the fjord shares fell 4 to 26 times when the fjords or only their twigs
were filled); the band could not show it. Fjord trees live in some families and not in others, so a
held-out fold without them is as far from the training part as a set with none at all: for the
three fjord motifs, 256/19 and the trees under 6 and 16 px, even total absence was inside the band
(mean over spread 0.18 to 0.72 against band edges of 0.57 to 1.36). Each picked row now also
compares, pooled over all of a set's folds, the mean per mask of its counts and shares (`.mean`)
and the share of masks holding them (`.held`: a count of 1 or a motif share of 5 %) with the
owner's, as `|log ratio|`, against the 97.5th percentile of the same between two independent
resamples of the owner's 49 families (`register.py`). Not pooled: trees under 6 px (4 % of the
masks, 10 families, so their band is wider than any loss; the twigs are judged by the order and
forks under 16 px) and whether a mask holds networks of channels or arms, trees under 40 px or
island chains (nearly every mask does).

Three probes check the fjord row, judged by the register only (`harness.py probe`): the owner's
unseen masks with their sea narrower than 16 px filled (`defjord`), narrower than 6 px (`detwig`:
the twigs of 64/17 gone), and a mix of the owner's features in which half of each fold's masks lose
their fjord trees (trees, their tips, order, forks and the fjord motifs' shares as `defjord` leaves
them) while every mask keeps its channels' length and its networks under 40 px (`debranched`). The
gate requires all three to fail the fjord row, with any fold left out too.

**Open: the motif model has seen every mask.** Its encoders, groups and transfer were fitted on all
574 masks, held-out folds included, so the bands of the motif shares are measured on masks the
model knows, while a generator's masks are new to it. That can shift the shares of any unseen mask,
and a correct generator could fail them for it. The baselines below are made from the owner's masks
the model has seen, or (noise) fail by far, so their verdicts stand. Before a generator is judged on
these rows: train the land encoder without one fold, transfer the groups, and see whether that
fold's shares move past the band's edge; if they do, the motif model is fitted per fold like the
classifiers. The pooled bands below make this the first step: most shares of cracks, island arcs
and arms are held to 1.14 to 1.4 times the owner's, so a drop of 15 to 20 % on masks the model has
not seen would fail a correct generator.

`checks.py` checks the detectors [V-EXEC 2026-11-30]:

- **Drawn shapes.** A strait winding along a sine through a block of land, 20 px wide, gives one
  path of width 19.8, mean turning 0.0090 per pixel against 0.0090 drawn, and a sweep of direction
  of 94 degrees against 93 (its length over chord 1.27 against 1.23: a thinned line steps from
  pixel to pixel). A comb-shaped crack 3 px wide gives 4 tips, Strahler order 2 and forks of 90,
  90 and 90 degrees, as drawn; a crack that forks twice gives 4 tips, order 3 and forks of 70, 60
  and 58 degrees against 70, 60 and 60. The same tree as a fjord narrowing from 24 px at its mouth
  to 12 px branches and 5 px twigs gives 4 tips, order 3 and forks of 69, 63 and 61 degrees (read
  inside the channel's width, the first fork measured 83). Twelve elongated islands along 120
  degrees of a circle give one chain of 12, turning 108.9 degrees against 109.1, straightness
  0.828 against 0.828, all its turning one way and every island along the course (alignment 1.00).
  A hooked peninsula 30 px wide gives one arm 30.8 px wide turning 172 degrees against 180 (the
  smoothing rounds its ends), 372 px long against 331 drawn (its axis starts inside the mainland,
  where the land by the arm's root is still narrower than 64 px).
- **Turns and mirrors.** Three masks in their eight orientations: the largest difference between
  orientations is 0.23 of a statistic's spread over the 574 masks (the box-counting dimension of
  072, whose grid of boxes falls differently on a turned picture), 0.15 for curls and spirals, 0.13
  for the island chains and under 0.12 for every other statistic; the sea channels and land arms
  are averaged over the eight turns and the motif shares are drawn from all eight, so these do not
  depend on the orientation at all. The first version of the detectors failed this: counting curls
  from where a coast's tracing starts, counting junction pixels for forks and the thinning's
  asymmetry made branching inlets and curls vary by up to 1.5 spreads between orientations, and a
  fork's angle was measured 15 degrees too wide; motif shares drawn from one orientation varied by
  up to one spread. All were fixed before the results below.

## Results [V-EXEC 2026-11-30]

**The gate of phase 1 is passed** with the 16 rows: every baseline fails what it should fail and
passes what it should pass, and these verdicts hold with any one fold left out.

| Set | Register (16 rows; worst statistic over its band edge) | Novelty | Classifiers (accuracy; 0.5 = chance) |
|---|---|---|---|
| `copy`: training masks, none twice, turned or mirrored | all pass (worst 0.67) | **fails**: whole overlap 0.998; 26 % of coast windows as near a training window as real ones get in 1 % | the floor: 0.52, 0.54 whole (256, 1254 px); 0.50, 0.50, 0.50 windows (64, 128, 256 px) |
| `noise`: fractal noise on a round mass | **all fail** (3.8 to 65 times the band; island arcs 36, by the number of chains) | fails (generic: overlaps everything, masks alike) | **fail**: 1.00, 1.00; 1.00, 1.00, 1.00 |
| `detail`: unseen masks, detail under 4 px lost | whole land and subcontinents pass (0.79, 0.78); island arcs (13), winding cracks (5.9), swept arms (4.6), fjord trees (4.3: 0.7 trees per mask against 2.3), tendrils, curls, straits, fine gulfs, islands, coast texture **fail** (1.3 to 3); rings and inland seas fail at the edge (1.03, 1.02), verdicts that change with a fold left out | passes | **fail**: 0.88, 0.95; 0.98, 0.99, 1.00 |
| `detail2`: detail under 2 px lost (a probe) | winding cracks (1.49), swept arms (1.37), fjord trees (1.35), tendrils (1.31), island arcs (1.11) and curls (1.02) fail, the rest passes | passes | 0.51 at 256 px; **fail** 1.00 at 1254 px and 0.96, 0.99, 1.00 on windows |
| `edge`: the owner's unseen masks, only the grey redrawn | every row passes but the edge row (15.7) | passes | the owner's land, so chance by construction |

| Probe of the fjord row | Fjord row | With one fold left out |
|---|---|---|
| `defjord`: sea narrower than 16 px filled | **fails** (no tree under 16 px left) | fails |
| `detwig`: sea narrower than 6 px filled | **fails** 9.2 (masks holding 64/17's twigs) | fails |
| `debranched`: fjord trees lost in half the masks, channels kept | **fails** 2.8 (masks holding trees) | fails |

How much of the fjord trees a set can lose (`debranched` at other shares, three draws of the masks
each): 20 % passes (0.80 to 0.92), 30 % fails (1.33 to 1.46), 40 % 1.9 to 2.2, 75 % 5.1 to 5.8, all
with any fold left out too. The shares of the fjord motifs alone fail between a loss of half and
three quarters (at half, one of the three draws; at three quarters, all): they live in 22 to 26 of
the 49 families, so another draw of families could hold half as many or twice as many. The number
of masks holding trees narrower than 16 px (`sea_r8_trees.held`: 54 % of the owner's, in 46
families) is what catches the loss at 30 %.

What this says about the harness:

- **The classifiers are the fine-detail gate.** They catch a loss of detail under 2 px with near
  certainty, at native size and on windows. The register is what names the pattern that is off: it
  sees a loss under 4 px in every row of detail, and a loss under 2 px in the winding cracks (the
  lobed walls of sea channels), swept arms, island arcs, thin land tendrils and curls.
- **Fjord trees have their own gate.** Losing the detail under 4 px takes the twigs, and with them
  most trees under 16 px (0.7 per mask against 2.3), so `detail` fails the fjord row (4.3) and
  even `detail2` does (1.35); the trees that remain keep their form (tips 0.40, order 0.79, fork
  angles 0.85 of the band edge). The gate's list of detail rows holds the winding cracks (the
  lobed walls of sea channels) in place of the first version's 6 px inlets, and the fjord row is
  checked by its three probes.
- **The edge row tells the grey apart.** With the land kept exactly, a redrawn edge passes every
  other row and fails the edge row by 16 times its band: the owner's ramp (with its ringing and
  noise) is a distinct, measurable property that the finest level of a generator has to learn.
- **The families set the band's width.** The owner's own unseen masks sit at a median of 0.54 of
  the band's edge. Left out one at a time, folds move 114 of 155 band edges by more than 15 %
  (fjord statistics by up to 88 %: fjord trees are common in some families and absent in others;
  and every pooled edge, drawn from four fifths of the families). That is the resolution of 574
  masks in 49 families, and it is why the verdicts are also given without each fold.
- **The floor.** `copy` scores 0.54 at 1254 px: its masks come from a few training families in both
  halves of the test, so a network learns their style. A generator trained on those families
  carries the same, so `copy` is its floor.
- Measures that were wrong in the first version and are fixed here: forks counted as junction
  pixels (1,008 branching networks in 195 masks), then only sea narrower than 6 px taken for
  channels (117 networks in 52 masks: the twigs of the fjords, not the fjords); curls depending on
  where a coast's tracing started; copies drawn with repeats; a set made from the owner's masks
  judged by networks trained on their sources (it scored far below chance); and motif groups
  measured by the grey network, which is sensitive to the grey (given land windows it kept only 20
  to 44 % of them in their groups); and the picked rows judged only per fold, which let a set lose
  most of its fjord trees.
- **Open, not a hold:** two older statistics cannot show total absence through their band either:
  rings per mask (`sc_cycles`, 148 rings in 79 masks; mean over spread 0.30 against 0.33) and the
  share of inland water (0.29 against 0.34). Their rows have other statistics; if a generator's
  rings or lakes go missing unnoticed, they are pooled like the picked rows.

## The harness at a coarse level (phase 2)

`levels.py` judges a level of a generator at its own size, 64 or 128 px, against the owner's masks
reduced the same way: the land (level 128 or more) averaged over each level pixel's box. The box
averages the land, not the grey picture, so the source's noise does not enter the target. Only what
the level can hold is judged:
- **The two whole-shape rows.** A level's mask is enlarged back to 1254 px (bicubic, clamped to 8
  bits) and 072's `analyze` and `structure` run on it. The owner's reduced masks pass the same
  pipeline, and the band is theirs (`register/band-<size>.json`).
- **Whole-mask novelty** at the level's size.
- **The whole-mask classifier** at the level's size, both sides thresholded at the land level.
- **The regimes:** the shares of fragmented masks, scattered masks and masks with two or more
  inland seas, against the owner's reduced masks, and how near those masks lie to a training mask.

No statistic of the two rows collapses at the coarse sizes: their spread over the owner's reduced
masks is 0.6 to 1.2 times the native one, except the pieces of 24 px or more (0.17 at 64 px, 0.42
at 128). Reduction merges small pieces, so this statistic counts what the level holds, and the band
is drawn from the same reduced masks.

The baselines are reduced into `levels/<size>/sets/`:
- `copy` and `noise` are phase 1's sets;
- `coarse` is the owner's unseen masks reduced to half the level and enlarged back, so necks and
  straits under about two level pixels are lost.

**The gate of both levels is passed [V-EXEC 2026-11-30]**, with every verdict the same with any
fold left out:

| Set | 64 px: land and frame / subcontinents | novelty | classifier | 128 px: land and frame / subcontinents | novelty | classifier |
|---|---|---|---|---|---|---|
| `copy` | pass 0.33 / pass 0.68 | **fails** (overlap 0.999 against 0.468) | 0.51, the floor | pass 0.27 / pass 0.47 | **fails** (0.999 against 0.461) | 0.52, the floor |
| `noise` | **fail** 14.5 / 10.0 | fails | **fails** 1.00 | **fail** 14.7 / 7.4 | fails | **fails** 1.00 |
| `coarse` | fail 4.5 / **fail** 3.0 | fails (variety 0.49 against 0.46) | fails 1.00 | fail 4.3 / **fail** 1.3 (straits) | passes | fails 1.00 |

What the detectors found in the owner's 574 masks (medians per mask, 10th to 90th percentile):

- **Straits**: 58 paths per mask (30 to 97), 35,516 in all; width 32 px (19 to 52), sweep of
  direction 47 degrees (10 to 154), length over chord 1.11 (1.06 to 1.67).
- **Fjord trees** (sea channels inside one land piece with two or more branch points): narrower
  than 16 px, 1,349 trees in 310 masks, 61 masks with five or more, up to 29 tips; Strahler order 2
  for most and 3 for 1,295 of 10,790 counted over the eight turns; forks open 68 degrees (27 to
  152). Narrower than 40 px, 3,692 trees in 542 masks. Narrower than 6 px only twigs: 85 trees in
  21 masks. The owner's fjord motifs (256/20, 128/20, 64/17) fill 5 % or more of the windows in 84
  to 97 masks.
- **Winding channels**: 9 sea channels narrower than 16 px per mask (2 to 21), 58 px long at the
  median and up to 527, length over chord 1.23 (1.14 to 1.61).
- **Curls**: at 16 px, 14 curls (9 to 19) and 4 spirals (2 to 8) per mask; at 4 px, 54 and 15.
  Inside one mask they mostly turn the same way: how one-sided they are has a median of 0.33,
  where random sides would give 0.19. The masks have a swirl.
- **Crescents**: 1,706 bays of 3,000 px whose rim is nine tenths land.
- **Islands**: 135 per mask (86 to 209), 81,415 in all. 12 chains of four or more per mask (7 to
  18) hold 71 % of them; a chain has 6 islands (4 to 15), turns 71 degrees and its elongated
  islands lie along it (alignment 0.96).
- **Edge**: half the coast pixels are grey, and a grey level follows the land share of its eight
  neighbours (Spearman 0.78, 0.76 to 0.81): the ramp holds the shore's position inside the pixel,
  so the finest level of a generator is trained on the grey, not a threshold.

**Motif sheets** (`motifs.py`, `local_data/fantasy-harness/motifs/scale{64,128,256}.png`): 20
groups per window size, 8 windows from different masks each; the owner's picks are above.

## Commands

```sh
uv venv --python 3.12 local_data/fantasy-env      # once: an isolated environment, not the project's
uv pip install --python local_data/fantasy-env/bin/python \
    --index-url https://download.pytorch.org/whl/cu128 "torch==2.8.0+cu128"
uv pip install --python local_data/fantasy-env/bin/python numpy scipy scikit-image pillow scikit-learn

P="env OMP_NUM_THREADS=1 nice -n 10 local_data/fantasy-env/bin/python experiments/073-fantasy-harness"
$P/folds.py                 # folds.json (tracked)
$P/baselines.py             # the copy, noise, detail, detail2 and edge sets; defjord, detwig
$P/motifs.py sheets         # motifs/scale{64,128,256}.png for the owner, and their grey model
$P/motifs.py picks          # the owner's picked rows (motifs.PICKS) in the grey model
$P/motifs.py model          # the land model that measures the picked groups (occupancy.py)
$P/harness.py floor         # the owner's features and the register's band
$P/checks.py                # the detectors on drawn shapes and turned masks
$P/harness.py judge copy noise detail detail2 edge
$P/harness.py probe         # the fjord row's probes (register only)
$P/harness.py report        # local_data/fantasy-harness/report.md and the gate
$P/harness.py judge --register copy noise detail detail2 edge   # after a change of the register
$P/levels.py reduce 64      # the owner's masks, copy, noise and coarse at 64 px (also 128)
$P/levels.py floor 64       # the band of the whole-shape rows at 64 px
$P/levels.py judge 64 copy noise coarse
$P/levels.py report         # local_data/fantasy-harness/levels.md and each level's gate
```

The sheets of 2026-11-30 were drawn before the grey model was kept; it was trained again by the
same procedure into `motifs/model-grey/`, and `picks` found the owner's rows in it (7 or 8 of 8
shown windows each). Do not run `sheets` or `grey-model` again: either replaces that model and
renumbers its groups (and `sheets` draws new sheets the owner has not judged).

Outputs stay in `local_data/fantasy-harness/` (features, sets, reports, sheets). Load: 12 worker
processes of one thread each, the GPU for novelty, classifiers and motifs. Remove: delete
`local_data/fantasy-harness` and `local_data/fantasy-env`.
