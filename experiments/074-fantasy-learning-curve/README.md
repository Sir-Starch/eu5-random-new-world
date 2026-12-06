# 074 — Fantasy masks: the learning curve of the coarse levels

2026-11-30; generator 1.3.0 (epoch 64), EU5 not involved. Offline only. This is phase 2 of the
[fantasy land plan](../../docs/fantasy-land-plan.md). It asks whether the 574 training masks are
enough to learn whole shapes, and if they are not, how many more are needed and of which kinds.
The judge is [experiment 073](../073-fantasy-harness/README.md)'s harness at the level's own size
(`levels.py`).

## Design (fixed before the first result)

- **Levels.**
  - `base64` makes the whole mask at 64 px from noise. At that size a median subcontinent is
    about 12 px across, so the arrangement is there.
  - `up128` makes 128 px from noise and the 64 px level below it: the cascade. It is fully
    convolutional and trained on 64 px crops, as the plan's upper levels are.
  - A latent model (an autoencoder of the 128 px mask and flow matching on its latent) is the
    plan's alternative and runs last.
- **Model.** Flow matching (straight paths from noise to mask, `x_t = (1 - t) x0 + t e`, the
  network predicting `e - x0`) with a U-Net of the usual diffusion shape (`net.py`): 27.7M
  parameters at 64 px, attention at 16 px and below. Sampling uses Heun's method in 40 steps from
  noise fixed per fold.
- **Targets.** The harness's reduced masks: the land share of each pixel, mapped to -1..1. The
  exact eight turns and mirrors are the only augmentation; there is no rotation, stretch or warp.
- **Folds.** For each of 073's five folds, a network is trained on the other four and judged
  against that fold, as the harness requires.
- **Counts.**
  - 100, 200 and 400 masks, and all of the training part: 457 to 462 masks, not 574, because a
    fold is held out.
  - The subsets are nested (100 inside 200, 200 inside 400) and stratified over the prompt
    families, with a fixed seed (`subsets.json`). Even 100 masks hold 38 or 39 of the 39 or 40
    training families.
  - The final model will train on all 574, so the top point slightly understates it.
- **Budget.**
  - One network and one step budget for every count, so the curve varies the masks and not the
    capacity: batch 64, AdamW at 2e-4 after 1,000 warm-up steps, constant, dropout 0.1, and
    weights averaged with decay 0.9995.
  - The averaged weights are kept at 5k, 10k and 20k steps, because memorisation grows with
    training. 20k steps at batch 64 show each of the about 3,700 distinct pictures of the full part
    (460 masks in eight orientations) about 350 times. The whole state is kept at the end, so the
    top point can be continued if it is still improving at 20k.
  - With a constant learning rate, a checkpoint is the same network as a run stopped there. The
    top point therefore chooses the step at which the curve is judged, and the smaller counts are
    trained to it.
- **Measures**, per set (`curve.py`, through 073's `levels.py`):
  - the two whole-shape rows in their band;
  - whole-mask novelty against all training folds, and variety;
  - the whole-mask classifier against the `copy` floor;
  - the regimes: fragmented, scattered, two inland seas;
  - memorisation proper: each mask's best overlap with the masks its own network trained on,
    against unseen reference masks' overlap with those same masks.

**Decision rule.**

1. **Enough for whole shapes.** At the full training part both rows pass, also with each fold
   left out, the classifier is within the `copy` floor, novelty passes, and no more than 2 % of
   the masks lie nearer to their own training masks than any unseen mask does. In addition, the
   400 point gives the same verdicts. Then 574 masks suffice for the coarse levels.
2. **Copies.** If memorisation or novelty fails at the full part and improves with the count, the
   number of masks needed is read from the trend over the counts (log-linear in the count) where
   it crosses the pass line. Rule 4 says which kinds those masks should be.
3. **Fidelity short.** If the rows or the classifier fail at the full part and improve with the
   count, the same reading applies. If they do not improve with the count, the cause is the model
   (capacity, training), not the data, and more masks would not help.
4. **Which kinds.** A regime is thin when the generated sets hold it clearly less often than the
   dataset masks do, beyond the binomial spread of its count, or when its masks lie nearer to a
   training mask than unseen dataset masks of that regime do. The masks to add are of the
   thin regimes.

## Results: 64 px (2026-12-01)

The whole 64 px curve ran in one night with `queue.sh`: 20 networks and 12 sets [V-EXEC].

How to read the table:
- The row columns are each row's worst ratio to its band edge; 1 or less passes.
- `*` marks a row whose verdict changes when one fold is left out.
- *Copies* is the share of masks that lie nearer to their own network's training masks than any
  unseen reference mask does. The limit is 2 %.
- The classifier passes when it scores at or below the upper end of the `copy` floor, 0.539.
- *Fragmented* is the number of masks whose largest land holds less than half the land. The dataset
  has 69 of 574.

| Count | Step | Land and frame | Subcontinents | Copies | Classifier | Fragmented |
|---|---|---|---|---|---|---|
| 100 | 5k | 1.85 | 4.24 | 27.5 % | 0.875 | 20 |
| 100 | 10k | 2.30 | 4.66 | 64.1 % | 0.803 | 17 |
| 100 | 20k | 1.71 | 2.68 | 83.8 % | 0.652 | 34 |
| 200 | 5k | 0.74 | 1.45 | 3.3 % | 0.551 | 38 |
| 200 | 10k | 1.38 | 3.05 | 17.4 % | 0.835 | 27 |
| 200 | 20k | 2.78 | 4.84 | 38.7 % | 0.841 | 21 |
| 400 | 5k | 0.63* | 0.79* | 1.7 % | 0.532 | 44 |
| 400 | 10k | 0.57 | 1.16 | 4.0 % | 0.522 | 40 |
| 400 | 20k | 0.87* | 2.04 | 11.3 % | 0.693 | 38 |
| all | 5k | 0.70* | 1.05* | 2.3 % | 0.543 | 40 |
| all | 10k | 0.47* | 0.71 | 3.7 % | 0.537 | 45 |
| all | 20k | 0.87* | 1.64 | 9.1 % | 0.613 | 35 |

The full table is in `local_data/fantasy-curve/curve.md`, the reports are in
`local_data/fantasy-harness/levels/64/report/`.

**Genuine masks against the copy line** (`curve.py genuine 64`).
- The folds hold out whole prompt families, so the unseen masks that draw the copy line belong to
  other families.
- Each training mask was taken against the rest of its training part, as a genuine new
  mask of a known family would be.
- These masks lie above the line in 0.6 %, 1.9 %, 2.2 % and 2.1 % of cases at 100, 200, 400 and
  all masks.
- The 2 % limit is therefore what genuine new masks reach, not a level that only copies cross
  [V-EXEC].

**The decision rule, applied as written.** The judged step is 10k, the step at which the top point
passes the most conditions.

1. **Enough for whole shapes: not met.** No step of the full part passes every condition.
   - At 10k, both rows and the classifier pass. But copies are 3.7 %: 21 masks against the 12 that
     genuine masks would give, about 2.6 binomial spreads. The land row also changes with a fold
     left out.
   - At 5k, copies are at the genuine level (2.3 %), but the subcontinent row (1.05) and the
     classifier (0.543) fall just short.
   - At 20k, every measure is worse.
   - The 400 point does not give the same verdicts, which the rule also requires. At 10k its
     subcontinent row fails (1.16) where the full part's passes (0.71). Both verdicts hold with any
     fold left out.
   - Most of the other verdicts lie within noise. 2 % of 574 is 11.5 masks with a spread of about
     3.4, and the classifier's interval is ±0.029. "400 passes at 5k and all does not" is not a
     finding.
2. **Copies.** At 10k they fall from 64 % to 17 % to 4.0 % from 100 to 200 to 400 masks, then to
   3.7 % at the full part. The number of masks needed cannot be read from this trend:
   - 400 to about 460 masks is a fifth of a doubling, and the curve flattens there.
   - A log-linear fit through 200 and 400 would cross 2 % at about 450 masks, which the full point
     contradicts.
   - A fit through 400 and the full part would cross at about 900. But its drop (0.35 points) is
     smaller than the spread of either point (about 0.8).
3. **Fidelity** passes at 10k at the full part: both rows and the classifier. Above 400 masks it
   still improves with the count: the subcontinent row goes from 1.16 to 0.71.
4. **Which kinds.**
   - Fragmented masks are thin: 35–45 at the 400 and full points at every step, against the
     dataset's 69 (a spread of about 8, so 3 spreads short). Their overlap with the nearest training
     mask (median 0.41–0.45) is not higher than dataset masks (0.44): the share is short, the masks
     are not copied.
   - Two inland seas are over-produced: 196–271 against 172. This is a fault of fidelity, not a
     thin regime.
   - Scattered masks are too few to judge: only 4 in the first batch.

**The step matters more than the count.** At every count, copies grow from 5k to 20k steps: 3 to 4
times at the full part. The classifier and the subcontinent row also get worse, not better. The
network distorts the masks as it begins to recall them.

**Reading** [INFERRED].
- From 400 masks up, the 64 px level sits at the pass line on every measure. Between 5k and 10k
  steps, the trade between fidelity and recall crosses that line.
- Both levers move the level:
  - The step drives the copies: 3 to 4 times more from 5k to 20k.
  - Above 400 masks, the count no longer moves the copies or the classifier beyond their noise,
    but it still improves the subcontinent row across the line.
  - This run tested no change of training. So neither a number of new masks nor a training fix is
    established.
- The twins test (200 against the disjoint 200b) tells learning from recall directly and comes
  next, with the 128 px cascade and the latent arm.
- The one finding about the data is the thin fragmented regime. If masks are added, they should be
  fragmented ones, with the largest land under half of all land. How many cannot be read from this
  curve.
- The final model trains on all 574 masks, a quarter more than the top point.

The results above are those of the first batch's 574 masks. Their reports, `curve.md`, sheets and
the harness they were judged by are kept as they were in `local_data/fantasy-harness-574/` and
`local_data/fantasy-curve/574/`.

## The second batch (2026-12-02)

46 more fragmented masks were added (`072`'s second batch: 5 prompts, 45 fragmented
and 29 scattered at 64 px). What changes and what stays:

- **Folds.** Each new prompt is a new family. `folds.py` keeps the old families in their folds and
  gives each new one to the smallest fold, one per fold: 122, 127, 122, 126 and 123 masks. Every
  fold is judged against one new prompt as well, so the regimes' shares of the dataset rise:
  fragmented to about 18 %, scattered to about 5 %.
- **Subsets.** Each fold's order of the first batch stays as it was, and the new training masks
  follow it (`batch_ends`). So 100, 200, 400 and 200b are the same masks as before, and `all`
  stays the first batch's training part, on which night 1's networks trained. `plus` is both
  batches: 36 to 40 new masks a fold, about 495 in all.
- **Harness.** The bands, baselines, gates and the copy line's calibration (`genuine`) are rebuilt
  with both batches. The motif model is not refitted: it measures the new masks as it measures the
  old (073).

**Night 2** (`queue.sh`) asks whether the batch fixes what night 1 found thin:
1. The harness at 64 and 128 px with both batches: bands, gates and the copy line's calibration.
2. `plus` at 64 px, five folds, judged at 5k, 10k and 20k steps.
3. Night 1's `all` networks sampled again at the new fold sizes and judged by the same harness:
   the A/B of the batch. One network trained without the new masks, one with them, both against
   folds that hold one new prompt each.
   - The new masks raise the count too, by a twelfth. Above 400 masks the count did not move the
     fragmented share (35 to 45 at every step), so a change in it is the batch's kind.
4. The twins test (200 against the disjoint 200b, fold 0, at 5k and 10k steps).
5. The 128 px cascade on `plus`, sampled on `base64-nplus-s10k`.
6. The native harness's band, gate and probes with both batches, which tonight's judging does not
   read.

Each stage runs on its own: a failed one is logged and the next runs.

The latent arm follows on a later night: it cannot yet be stopped within minutes.

**The harness with both batches** (step 1, 2026-12-02) [V-EXEC]:
- The 128 px gate passed.
- The 64 px gate failed on one check only, that its verdicts hold with any one fold left out. Without
  fold 3, the copy baseline's `sc_strait_gap_median` is 0.110 against an edge of 0.109, so the
  subcontinent row flips. Every other check passed.
- This is chance, not structure:
  - The edge barely moves with the band's random draws: 0.1076 to 0.1092 over 40 seeds.
  - The copy's own value varies with its subset draws: 0.100 to 0.122 over 20 seeds. That straddles
    the edge.
- The cause is the new prompts. They move which fold is this statistic's outlier:
  - Fold 2's median (unseen dataset masks against the rest) falls from 0.140 to 0.078, with
    family 50.
  - Fold 3's rises from 0.100 to 0.141, with family 51.
  - The first batch alone gives exactly night 1's medians.
  - Leaving the outlier fold out tightens the edge by a fifth.
- The bands stay as they are for night 2, so every set of the night, including both arms of the A/B,
  is judged against the same band.
- Reading rule at 64 px: a verdict of the subcontinent row is *at the line*, not a pass or a fail,
  if either of these holds:
  - its deciding statistic is `sc_strait_gap_median` within a tenth of the edge;
  - the row changes without a fold.
- The other rows, and everything at 128 px, read as they are.
- The fix comes after night 2 and is a version of the harness. It is one of these, and either one
  means judging every set again:
  - a family-resample band for this statistic, like the pooled ones (073's few-families pitfall);
  - more subsets.

## Results: night 2 (2026-12-02)

`queue.sh` ran from 03:06 [V-EXEC]. It trained 11 networks: `plus` at 64 px, 200b and the
cascade on `plus`. Every set was judged by the harness with both batches.

How to read the tables:
- The columns are those of night 1.
- The 620 dataset masks hold 114 fragmented and 33 scattered masks at 64 px, and 132 and 45 at
  128 px.
- The classifier passes at or below 0.525, the upper end of the new `copy` floor at both sizes.
- Genuine masks of known families lie above the copy line in 1.6 % of cases at `plus` and 1.2 %
  at `all` (`genuine-64.json`).

| Count | Step | Land and frame | Subcontinents | Copies | Classifier | Fragmented | Scattered |
|---|---|---|---|---|---|---|---|
| all | 5k | 0.89* | 1.03* | 1.3 % | 0.514 | 42 | 2 |
| all | 10k | 0.81* | 0.70* | 1.9 % | 0.498 | 49 | 3 |
| all | 20k | 1.32 | 1.53 | 7.4 % | 0.604 | 36 | 0 |
| plus | 5k | 0.63* | 0.69 | 1.0 % | 0.504 | 70 | 11 |
| plus | 10k | 0.56* | 0.78* | 2.1 % | 0.502 | 90 | 19 |
| plus | 20k | 0.76* | 1.38 | 6.3 % | 0.578 | 87 | 12 |

**The stars of the land row are a real shortfall in `margin`**, the land's smallest distance to
the frame.
- Each star comes from `margin` with fold 4 left out.
- Fold 4 holds the outlier families for this statistic. Its median distance is 0.44,
  against 0.14 to 0.18 for the other folds (0.48 at 574 masks). Without it, the edge falls from
  0.39 to 0.19.
- On folds 0 to 3, the generated sets lie 0.23 to 0.35 from the reference (`plus` at 5k). That is
  1.7 to 2 times the dataset spread.
- The `copy` baseline lies at 0.13, and its land row holds with every fold left out.
- So the full band passes the sets only because fold 4 widens it. The fold-out check exposes a gap
  that the reference masks themselves do not have.
- What the gap is: the generated land lies a little nearer to the frame, and its distances vary
  less.
  - Upper quartile 34–36 against 35–40 in the dataset, at native size.
  - 90th percentile 40–41 against 42–45.
  - This is about one pixel at 64 px.
  - Both arms show it, so it does not come from the batch.
- Since the frame edge is not a functional requirement, whether this gap matters is a design call;
  the row stays as it is. A family-resample band would hide this gap, so it is not the fix
  here.
- Night 1's stars likely have the same cause; only its band was checked [INFERRED].
- The subcontinent row of `all` at 5k (1.03, `sc_strait_gap_median`) is at the line by the rule
  above.

**The A/B: the batch's kind works.** Both arms are judged by the same band from the same noise.
- **Fragmented masks.** They rise from 42–49 to 70–90 masks, against the dataset's 114. The
  binomial spread is about 10.
- **Scattered masks.** They rise from 0–3 to 11–19, against the dataset's 33.
- **Kind, not count.** On night 1, sixty more masks of the first batch (400 to all) did not move
  the fragmented count. Here 36 to 40 fragmented masks a fold move it by 28 to 51.
- **Not copied.** The new fragmented masks lie no nearer to a training mask than unseen dataset
  ones do. The median overlap is 0.42 to 0.45 against 0.44; for scattered masks it is
  0.37 to 0.42 against 0.43.
- **Fidelity.** It improves a little at 5k: the land row goes from 0.89 to 0.63, the subcontinent
  row from 1.03 to 0.69, and the classifier from 0.514 to 0.504.
- **Copies.** They are the same within noise. Both arms recall at 20k, at 6 to 7 %.
- **Two inland seas.** Both arms over-produce them, 210 to 243 against 179.

**The decision rule at `plus`**, the full part of both batches:
1. **Enough for whole shapes: not met**, for two reasons:
   - `margin` is short on four folds of five, which the land row shows with fold 4 left out.
   - The 400 point has not been judged on the new folds.

   At 5k, every other condition passes: both rows, the classifier at 0.504, novelty, and copies
   at 1.0 %.
2. **Copies.** 1.0 % at 5k. 2.1 % at 10k (13 masks), at the genuine level (1.6 %, 10 masks)
   within one spread.
3. **Fidelity** passes at 5k and 10k.
4. **Which kinds.** Fragmented and scattered masks are still thin:
   - At 10k: 2.5 spreads short for fragmented masks, 2.5 for scattered ones.
   - At 5k: 4.6 and 3.9.
   - The generated share went from about 0.4 of the dataset share to 0.6–0.8 of it.

**The twins** (fold 0, 200 against the disjoint 200b of the first batch, the same noise):

| Step | Same noise | Other noise | Own training masks |
|---|---|---|---|
| 5k | 0.77 | 0.32 | 0.48 |
| 10k | 0.63 | 0.33 | 0.50 |

- At 5k, two networks that share no training mask make nearly the same mask from the same noise:
  - nearer to each other (0.77) than to any of their own training masks (0.48);
  - far nearer than masks from other noise (0.32).
- So even 200 masks teach one map of the kind, not the 200 masks [INFERRED].
- By 10k, the twins drift towards their own sets. This is where night 1's copies at 200 began, 3.3 %
  at 5k and 17.4 % at 10k.
- At 200 masks and 5k steps, recall is low, and it grows with the steps. At 100 masks it is high
  already at 5k (night 1: 27.5 %).

**The 128 px cascade** (`up128` on `plus`, sampled on `base64-nplus-s10k`):

| Step | Land and frame | Subcontinents | Copies | Classifier | Fragmented | Scattered |
|---|---|---|---|---|---|---|
| 5k | 1.06* | 0.61 | 2.6 % | 0.523 | 98 | 21 |
| 10k | 1.05* | 0.61 | 2.6 % | 0.515 | 99 | 22 |
| 20k | 1.12* | 0.68 | 2.6 % | 0.510 | 101 | 22 |

- The subcontinent row and the classifier pass at every step.
- The land row is at the line on `margin` (0.42 against 0.40 at 10k), and has the same fold-4
  star.
- **Copies come from the level below.** The three checkpoints differ in about 1 % of the land
  pixels, at the coasts. Their overlaps with the training masks agree to the fourth decimal.
  - The 2.6 % is therefore the 2.1 % of `base64-nplus-s10k` at 64 px, taken against the line at
    128 px.
  - The cascade on `base64-nplus-s5k` (1.0 %) needs a set name that records its level below. Today
    `train.py` names a set by kind, count and step only.
- **The cascade adds inland seas.** It makes 220 to 244 masks with two, about 1.7 times the dataset's
  136 at 128 px. The set below it holds 1.2 times the dataset at 64 px (215 against 179).

**The native harness with both batches did not pass its gate** (`report.md`, 09:47):
- The `copy` baseline fails the straits row: 1.13 on `strait_tortuosity`. At 574 masks it passed
  at 0.59.
- Its straits and winding-crack rows change with a fold left out. At 574 none did.
- The probes still fail the fjord row with any fold left out.
- The cause is not diagnosed yet. Nothing of night 2 reads this harness, but phase 3 needs it
  passed.

**Reading** [INFERRED]:
- The second batch did what it was made for:
  - more fragmented and scattered masks, of their kind and not copied;
  - copies unchanged, and fidelity slightly better.
- The two regimes are short against the dataset's share, but more masks do not follow from it
  (corrected 2026-12-02).
  - The network makes about 0.6 of its training share of fragmented masks on the first batch
    (42–49 of 620 against 69 of 574), and 0.6 to 0.8 of it on both (70–90 against 114 of 620).
  - More masks of a kind raise the target with them. The shortfall is the network's calibration of
    the rarer regimes, a matter for the sampling, not the data.
  - Closed by design decision on 2026-12-02: the masks hold the proportions expected of generation: rarer
    patterns stay rarer, and none is required as often as another. The data is enough.
  - The curve is closed. The final cascade is
    [experiment 075](../075-fantasy-cascade/README.md).
- The judged step should be the early one. At 5k the twins agree, and `plus` passes everything
  except `margin`, the land's distance to the frame.
- Left open. Per the 2026-12-02 decision, none of these blocks the working generator:
  - `margin`: what the network does with the land's distance to the frame (the frame is not a
    requirement).
  - The strait gap: a family-resample band or more subsets, then judging every set again.
  - The native gate: why `copy` fails the straits row with 620 masks.
  - The 400 point on the new folds.
  - The cascade on the 5k level, and its inland seas.
  - The latent arm.

## Commands

```sh
T="env OMP_NUM_THREADS=2 nice -n 10 local_data/fantasy-env/bin/python experiments/074-fantasy-learning-curve"
C="env OMP_NUM_THREADS=1 nice -n 10 local_data/fantasy-env/bin/python experiments/074-fantasy-learning-curve"
$T/subsets.py                         # subsets.json (tracked)
$T/train.py train base64 FOLD all     # per fold 0..4 and count 100, 200, 400, all, plus
$T/train.py sample base64 all 20000   # the set base64-nall-s20k at 64 px, all folds
$T/train.py train base64 0 200b       # the twins: then sample 200 and 200b with --folds 0
$C/curve.py twins 64 base64-n200-s10k base64-n200b-s10k
$T/train.py train up128 FOLD plus     # the cascade; sample with --below base64-nplus-s10k
$C/curve.py judge 64 base64-nall-s20k
$C/curve.py sheet 64 base64-nall-s20k # a picture of the set beside the dataset masks
$C/curve.py genuine 64                # where genuine masks of known families lie against the line
$C/curve.py report                    # local_data/fantasy-curve/curve.md
bash experiments/074-fantasy-learning-curve/queue.sh   # the open runs in order, resumable
```

Before night 2, without the GPU: `ingest.py` of both batches (072), `folds.py`, `subsets.py`,
073's `baselines.py` and `levels.py reduce 64` and `128`, and the detectors' caches of the dataset
masks and the baselines.

The batch runs sequentially via `queue.sh` overnight so GPU headroom stays available during interactive sessions.
`touch local_data/fantasy-curve/STOP` stops it within about two minutes: a run saves its state at
the next thousand steps. Started again, the queue skips finished folds and continues a stopped
fold from its saved step.

Load: one training process on the GPU, with 2 threads (the compiler's workers included). Two
processes at once were no faster in total: each took 210 ms a step against 95 ms alone. Judging
uses the harness's 12 workers. Everything runs at `nice` 10. Models, logs and sheets are
in `local_data/fantasy-curve/`, sets in `local_data/fantasy-harness/levels/`.
