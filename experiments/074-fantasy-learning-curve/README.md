# 074 — Fantasy masks: the learning curve of the coarse levels

2026-11-30; generator 1.3.0 (epoch 64), EU5 not involved. Offline only. This is phase 2 of the
[fantasy land plan](../../docs/fantasy-land-plan.md). It asks whether the owner's 574 masks are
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
    against the owner's unseen masks' overlap with those same masks.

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
   owner's masks do, beyond the binomial spread of its count, or when its masks lie nearer to a
   training mask than the owner's unseen masks of that regime do. The masks to add are of the
   thin regimes.

## Results

Pending.

## Commands

```sh
T="env OMP_NUM_THREADS=2 nice -n 10 local_data/fantasy-env/bin/python experiments/074-fantasy-learning-curve"
C="env OMP_NUM_THREADS=1 nice -n 10 local_data/fantasy-env/bin/python experiments/074-fantasy-learning-curve"
$T/subsets.py                         # subsets.json (tracked)
$T/train.py train base64 FOLD all     # per fold 0..4 and count 100, 200, 400, all
$T/train.py sample base64 all 20000   # the set base64-nall-s20k at 64 px, all folds
$C/curve.py judge 64 base64-nall-s20k
$C/curve.py sheet 64 base64-nall-s20k # a picture of the set beside the owner's masks
$C/curve.py report                    # local_data/fantasy-curve/curve.md
bash experiments/074-fantasy-learning-curve/queue.sh   # all of the above in order, resumable
```

The whole curve runs in order with `queue.sh`, by night, since the GPU is the owner's by day.
`touch local_data/fantasy-curve/STOP` stops it within about two minutes: a run saves its state at
the next thousand steps. Started again, the queue skips finished folds and continues a stopped
fold from its saved step.

Load: one training process on the GPU, with 2 threads (the compiler's workers included). Two
processes at once were no faster in total: each took 210 ms a step against 95 ms alone. Judging
uses the harness's 12 workers. Everything runs at `nice` 10. Models, logs and sheets are
in `local_data/fantasy-curve/`, sets in `local_data/fantasy-harness/levels/`.
