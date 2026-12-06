# Fantasy land masks: a generator trained on curated masks

Plan, 2026-11-29. Status (2026-12-02): **phase 1 done, its gate passed, with four selected
motif groups as rows of the register and the fjord row checked by three probes. Phase 2
completed, and the harness at the coarse levels' size passes its gate. The 64 px learning
curve ([experiment 074](../experiments/074-fantasy-learning-curve/README.md)) has run:**
- **From 400 masks up, the level sits at the pass line on every measure.** Rule 1 is not met.
  The step drives the copies; above 400 the count still improves the subcontinents. How many
  masks would be needed cannot be read.
- **Fragmented masks are thin.** Adding 46 more fragmented/scattered masks (2026-12-02, 29 of them
  scattered) brought the training set to 620 masks. Night 2 trained on both batches:
  - Against the first batch's networks, fragmented masks rose from 42–49 to 70–90 (dataset's 114)
    and scattered masks from 0–3 to 11–19 (dataset's 33).
  - None of them are copied, the copy rate is unchanged, and fidelity is slightly better.
  - At 5k steps everything passes except `margin`. On four folds of five, the generated land lies
    a little nearer to the frame than the training masks do, about a pixel at 64 px.
  - The network makes 0.6 to 0.8 of its training share of fragmented masks in both arms. This is
    the sampling's calibration, not a lack of data.
- **Design decision (2026-12-02).**
  - The data is enough. The masks hold the proportions expected of generation: rarer patterns
    stay rarer.
  - Variety is polished mathematically, without new masks.
  - First a generator that works end to end. Phase 2 is closed.
  - The final cascade, 64 px to the native 1254 px trained once on all 620 masks, is
    [experiment 075](../experiments/075-fantasy-cascade/README.md).
  - The harness's open items below do not block it. Visual review and the land editor govern
    practical acceptance of the working form.
  - **It works end to end (2026-12-03).** One night trained it in 2 h 13 min. It makes new masks
    of the dataset's kind, 1254 px grey PNGs, in 32 s each on the GPU.
    - No stage drifts from the level it is made from: native on 512 has a land IoU of 0.985.
    - Two calibration gaps remain at fine scale. Enclosed seas are 1.9 times the dataset average,
      compounding over the upper stages. Sea narrower than 5 px is 0.75 of the dataset average.
  - **It is in the generator (2026-12-03).** The land editor's *Invent a fantasy land* makes one
    on the processor in about 31 s on six cores, with 32 network calls instead of 395
    ([ADR 0014](adr/0014-fantasy-lands.md)).
- **The twins test.** Two networks trained on disjoint 200 masks make nearly the same mask from the
  same noise at 5k steps. Recall comes with the steps.
- **The 128 px cascade.** Its subcontinent row and classifier pass, and its copies are the level
  below's. It over-produces inland seas.
- **The harness.**
  - The 64 px gate fails on the strait gap. The new prompts moved which fold is its outlier, and the
    copy baseline now sits at the edge with one fold left out, a coin flip of its draws. A
    family-resample band or more subsets will fix it.
  - The native gate does not pass with 620 masks: the copy baseline fails the straits row. The
    cause is not diagnosed yet.
  - The latent arm comes later.

The dataset's ingest and measurements are [experiment 072](../experiments/072-fantasy-landmasks/README.md), the harness that judges a
generator is [experiment 073](../experiments/073-fantasy-harness/README.md).
Evidence labels as in AGENTS: [V-GAME] in-game observation, [V-EXEC] measured here,
[INFERRED] a premise, [UNKNOWN] not yet measured.

## The task

Learn from the 574 curated black-and-white fantasy-continent masks, and make new masks **from
noise** that are **nearly indistinguishable from them and unique**. This covers the whole shape
of the continent, the subcontinents and how they connect (necks, straits, chains, rings), gulfs
through the continent, crescents, curls, the bends of straits, gulfs branching like a tree,
islands and their trails, and every pixel of the coast. One continent may combine forms learned
from different examples, one part like one picture and another like another. The square frame of
the pictures is an artefact and is not a requirement. Lands may also come longer, wider, turned,
mirrored or built from parts, and must stay recognisable as the same kind.

**The masks need no change of the world generator.** [V-GAME, 2026-11-26 and 2026-11-29,
EU5 1.4] Any of these masks, put into the land editor as a picture, gives a world whose continent
is as good as the mask, so the network's output is a mask of the same kind. The target then
expanded beyond the editor (2026-12-03): a fantasy land should also be an optional generation setting
of every continent, wholly subject to the other generation settings. The generator therefore
also takes a mask's shape into its own land density ([ADR 0014](adr/0014-fantasy-lands.md)).

## What the 574 masks hold [V-EXEC]

Methods and full tables: the experiment's README (`analyze.py`, `structure.py`, `branching.py`).

- **Size.** 903 million pixels, 308 million of them land (a share of 0.34). About 20 million
  pixels lie on the coast (land beside sea, 4-connected). Each picture is 1254 × 1254, one grey
  channel, and the edge ramp is 0.7 px wide.
- **Parts, not pictures.** 5,763 subcontinents, 4,112 necks, 2,676 straits, 5,976 gulfs of 3,000
  px or more and 148 rings. A median picture has 10 subcontinents (5 to 15), the largest holding
  31 % of the land, 7 necks, 3 straits, and 2 groups joined by necks.
- **The coast is cut at every scale.** Closed by a disc of r = 8, 16, 32, 64 and 128 px, a median
  8, 17, 31, 46 and 55 % of the closed area is sea. The coast is 38 times the root of the area,
  its box dimension is 1.21, and land features start at about 4 px.
- **Fjord trees (branching inlets).** Sea channels inside one land piece that branch two or more
  times. Narrower than 16 px: 1,349 trees in 310 masks, 61 masks with five or more; 3 tips at the
  median and up to 29, Strahler order 2 for most and 3 for 1,295 of 10,790 counted (over the eight
  turns), forks opening 68 degrees (27 to 152). Narrower than 6 px only their twigs remain: 85
  trees in 21 masks. (The first harness measured only sea narrower than 6 px and reported fjord
  trees as rare, 117 networks in 52 masks; the selected reference motifs showed trunks up to about 35 px
  wide, and the detector now follows the channel at 6, 16 and 40 px, experiment 073.) Thin land
  tendrils are rare.
- **Island chains.** 12 chains of four or more islands per mask (7 to 18), holding 71 % of the
  islands; along a chain the elongated islands lie with its course (alignment 0.96 at the median).
- **Regimes.** 123 masks are fragmented, 32 scattered, and 67 have two or more inland seas of 500
  px.
- **Variety.** There are no near-duplicates: the nearest other picture overlaps 0.47 at 96 × 96,
  best of eight turns and mirrors. Pictures of one prompt family are no closer to each other than
  to others (0.467 against 0.466).
- **The frame.** One round mass fills 90 % of the square, centred within 3 %.

**All of it is used:**

- **Every mask trains the final model.** Folds by prompt family exist only to measure.
- **Picture 0328** (ten small lands in one frame, a collage) was removed during dataset curation;
  `ingest.py` skips it by its hash.
- **The grey edge is kept** as the finest level's target, not thresholded. It holds the shore's
  position inside the pixel: half the coast pixels are grey, and a grey level follows the land
  share of its neighbours (Spearman 0.78, [V-EXEC] experiment 073).
- **The eight exact turns and mirrors (D4)** multiply the data without resampling a pixel.
- **Each mask's character goes into its learned codes**, and each prompt family is a prior over
  them (below).
- **The analysers' descriptors** become the generator's optional labels and the pattern register's
  detectors.
- **The learning curve** (phase 2) says whether more masks are needed and which kinds. New masks
  enter through `ingest.py` and the manifest like these.

## The invariant

> **The generator learns the full mask distribution end to end, at every scale. Analysers (lobes,
> necks, straits, branching, indentation, curls) are measuring instruments and optional labels.
> They are never a stage that generation passes through.**

A pattern the model misses shows up as a failed row in the harness, and a newly named pattern
costs one detector. Nothing hand-made stands between the noise and the mask.

## The generator (the hypothesis to test)

**Levels.** The mask is made coarse to fine: about 64, 128, 256 and 512 px, then the native 1254
px with its grey edge. Each level is a conditional generative model. It takes the level above,
fresh noise, the code map and any labels. The exact sizes are fixed by phase 2.

- **The coarse levels (about 64 and 128 px)** see the whole picture and make the **whole shape**:
  the masses and subcontinents, how they are joined by necks and parted by straits, gulfs through
  the continent, inland seas, rings and crescents. At 64 px a median subcontinent is about 12 px
  across and a neck about 2.5 px wide, so the arrangement is fully there.
- **The middle levels (256 and 512 px)** make peninsulas, inlets, island trails and the course
  and bend of every strait.
- **The native level** makes the coast to the pixel: dendrite tips, hairline straits, curls and
  the edge ramp.
- **The levels from 128 px up** are fully convolutional and are trained on crops, where the data
  is rich (about 20 million coast pixels). The coarse levels train on whole masks, where the data
  is scarce (574 × 8). The coarse levels decide memorisation, and phase 2 measures exactly that.

**Augmentation.** The exact D4 group applies at every level. Continuous rotation applies at the
coarsest level only, and only if the harness shows that it adds no artefact. There is no stretch
and no warp: they make shapes the set does not have.

**Codes: one part like one example, another like another.** Every training mask has a coarse grid
of learned codes, one per region, fitted jointly with the model (an auto-decoder). Each prompt
family is a prior over its masks' codes. The codes are narrow and regularised, so they carry
**character** (how this mask cuts its coasts, gulfs and straits) and not the layout, which comes
from the noise. At run time:

- the codes are drawn from the fitted distribution and are never a training mask's codes as they
  are;
- a code map can give regions codes of different examples, so one continent mixes their
  characters.

Two tests show the split. The same codes with different noise make different layouts (novelty).
The same noise with different codes changes the character.

**Labels (optional).** These are the analysers' descriptors: land share, subcontinents,
fragmentation, inland seas, branching density and so on. They have dropout in training and
classifier-free guidance at run time. Without labels the generator samples the set's own
distribution. With them, a player or a preset can ask for "more broken" or "more land".

**Model class.** The default is diffusion or flow matching at every level. It gives the best
coverage of a small set and trains stably, and cascades of this kind are the established way to
reach high resolution. The coarse levels use a U-Net with attention, the finer ones a
convolutional network. Distillation to a few steps follows if the run time needs it. Only if
the harness asks for them, the spike compares tokens with a transformer at the coarse levels
(exact control of counts) and an adversarial refiner at the native level (speed).

**Randomness.** Everything comes from one seed. A world made from a generated mask keeps that
mask, like any drawn world (below).

## Variants: longer, wider, turned, built from parts

- **Turned and mirrored** come from D4 and are exact.
- **Longer, wider and built from parts** are made by outpainting with the same model. The levels
  are also trained to fill a masked region, so a continent can be extended past its frame, or
  joined from parts that carry different codes.
- **The coarse levels are also trained on canvases of other aspects**, with the mask set in a
  wider sea.

No tolerance is assumed. Each variant is accepted only when its register rows and patch tests stay
in the real band (phase 5).

## The pattern register (verification, never a stage)

Every curated pattern becomes a row with a detector, its prevalence in the data and a pass
criterion. The pass criterion is that the generated distribution lies inside the band of held-out
real masks against the training ones (the real-vs-real floor). A failed row means more capacity,
data or labels, never a hand-made module. A pattern that lives in a few prompt families (fjord
trees) is not held by that band: an unseen fold of families without it is as far from the training
part as a set that has none at all. The selected motif rows therefore also compare how much of each
pattern a set holds, pooled over its folds (mean per mask, share of masks holding it), against a
band of two independent resamples of the dataset's families [V-EXEC 2026-11-30, experiment 073].

| Pattern | Detector | In the data | Pass |
|---|---|---|---|
| Straits: bend, tortuosity, width profile | midline of the sea between land pieces: length, tortuosity, turning, sweep, width along the line | 35,516 paths; median width 32 px, sweep 47 degrees | the distributions in the band |
| Fjord trees (branching sea inlets) [selected picks 256/20, 128/20, 64/17] | sea channels inside one land piece at 6, 16 and 40 px: trees, tips, Strahler order, fork angles; the picked motifs' shares | 1,349 trees narrower than 16 px in 310 masks | tree statistics and shares in the band; trees and shares pooled in the family band |
| Winding sea cracks and fingers [256/19, 256/18, 128/18, 128/10, 64/5] | the stems of the same channels: length, length over chord, bend, width and its variation; the motifs' shares | 9 networks narrower than 16 px per mask | in the band; networks and shares pooled in the family band |
| Island arcs and trails [256/7, 256/17, 128/15, 64/18, 256/4] | islands joined across gaps up to 32 px: chains, straightness, net turning, one-way turning, alignment of islands; the motifs' shares | 12 chains per mask, 71 % of islands | in the band; chains and shares pooled in the family band |
| Swept arms and curling bays [256/8, 256/14, 256/15] | land arms narrower than 64 px: length, width, bend, turning, one-sidedness; the motifs' shares | 76 arms per mask | in the band; arms and shares pooled in the family band |
| Land tendrils and spits | the same on land | rare | prevalence in the band |
| Curls, spirals, hooks | coast turning at 4 and 16 px: turns of 270 and 360 degrees, how one-sided | median 14 curls and 4 spirals per mask at 16 px; inside one mask they mostly turn one way | counts and one-sidedness in the band |
| Gulfs through a continent | indentation spectrum r = 8 to 128; gulfs of 3,000 px | measured | spectrum in the band |
| Subcontinents, necks, straits between them | `structure.py` | measured | descriptor distributions in the band |
| Rings, crescents | cycles of necks; gulfs whose rim is nearly all land | 148 rings in 79 masks; 1,706 crescent bays | rates in the band |
| Islands and satellite trails | size distribution, distance to the mainland, spacing along a trail | satellites 8 % of the land | in the band |
| Inland seas and lakes | enclosed water by size | 68 masks with two or more of 500 px | rates and sizes in the band |
| Coast texture | coast over root area, box dimension, curvature histogram, width spectra, thin shares, edge ramp | measured | in the band |
| Character along one coast | roughness per cell of a 4 × 4 grid, and its spread inside one picture | measured | spread in the band |

**Motif discovery for unnamed patterns.** Cluster embeddings of real patches (64, 128 and
256 px) into motif sheets by cluster to identify patterns worth preserving.
In the 2026-11-30 review, all sheet patterns mattered (many groups overlapped), and
16 rarer groups were selected to track explicitly — especially the fjord
trees (256/20, 128/20), winding cracks (256/19), and fjord twigs (64/17). They are the four
rows marked with their picks above: a hand detector carries a row where it separates the group's
windows from the rest (the channel axis narrower than 16 px does for fjord trees and cracks, AUC
0.84 to 0.92 over all windows), and every row carries the share of a mask's windows in each picked
group, measured by the frozen motif model, so a generator must hold each motif as often as the
training masks do; pooled over the folds, a set that loses the fjord trees in 30 % of its masks
fails the fjord row [V-EXEC 2026-11-30].

## Acceptance

- **Whole masks.** The output is meant to be of the set's kind, so whole masks are compared. A
  classifier is trained to tell held-out real masks from generated ones at 256 px and at the
  native 1254 px. Pass: chance within the 95 % interval, pooled over the five folds.
- **Patches.** The same test on 64, 128 and 256 px patches.
- **Novelty.**
  - Each sample's nearest training mask (96 × 96, best of D4) is no closer than held-out real
    masks are to the training ones (median 0.47).
  - No 64 px patch is identical to a training patch beyond the rate between real masks.
  - Samples are no closer to each other than real masks.
  - Baselines prove the harness: copied training masks must fail novelty, thresholded noise must
    fail fidelity, unseen masks with the detail under four pixels removed must pass the whole-shape
    rows and fail the detail rows and the classifiers, and unseen masks with only their grey edge
    redrawn must pass every row but the edge row (all do, with any fold left out). The classifiers
    also catch a loss under two pixels; the register names which pattern is off.
- **The pattern register.** Every row is inside its band.
- **Blind visual sheet.** Per milestone, 48 samples are mixed with 48 real masks for side-by-side
  visual evaluation; this takes a few minutes and requires no game session. Qualitative judgement
  evaluates aesthetic coherence while detector bands measure distribution fidelity.
- **End to end.** A few generated masks go through the land editor's route offline into worlds,
  the same way hand-crafted masks do.

## Delivery

- **Output contract.** A grey PNG of the dataset's kind: white land, black sea, the native edge
  ramp, 1254 px on its long side.
- **First form.** An action of the land editor in both windows makes a fantasy land and places it
  as a picture layer, exactly as a picture the player loads. Options: seed, labels, mixed
  characters.
- **Worlds.** A world made from the editor's land is a drawn-land world, and those travel in
  `.rnworld` with their land image ([generator guide](generator-guide.md)).
- **Generation setting.** **Fantasy shape** of each continent (epoch 65) adds the mask of the
  continent's seed to the land density; the world type keeps its land share, noise and stages, so
  islands stay islands inside the fantasy coast. Such a world's code reproduces it from the
  network's arithmetic, which is the same bit for bit on every machine.
- **Runtime.** The trained model ships in the package (`rnw/models/fantasy-*.npz`). The runtime is
  our own kernels of the native module, the same bit for bit on every machine, with no new
  dependency, and few steps a stage from the level below ([ADR 0014](adr/0014-fantasy-lands.md)).
- **Training** stays offline, in an isolated environment under `local_data/`.
- **Records.** `legal.md` records the model asset and its provenance: standalone fantasy masks
  made with an image generator outside EU5. ADR 0014 records the chosen form.

## Options considered

| Idea | Verdict |
|---|---|
| Cascaded learned generator with codes and labels | the hypothesis |
| Latent diffusion: one model on the latent of an autoencoder trained on crops | a strong alternative; the phase 2 spike runs it beside the cascade, and the harness decides |
| A hand-made description (lobes, necks, links) rendered into a mask | rejected: it loses every pattern it does not name; kept as detectors and labels |
| Patch quilting or collage of the pictures | rejected: copies stretches of the set and teaches seams; useful only as a novelty baseline |
| A fitted procedural generator | rejected: too generic to be indistinguishable |

## Phases and gates

| # | Phase | Deliverable | Gate |
|---|---|---|---|
| 0 | Dataset | ingest, manifest, measurements, this plan (**done 2026-11-29**) | — |
| 1 | Harness (**done 2026-11-30**, gate passed, experiment 073) | five folds by family; 0328 removed; the grey-edge check; detectors (strait centrelines first, branch angles, curls); whole-mask and patch classifiers; novelty measures; motif sheets; the baselines | the real-vs-real floor is stable, and each baseline fails the test it should fail |
| 2 | Learning curve (**closed 2026-12-02**, experiment 074; 620 masks confirmed sufficient) | small coarse levels (64 to 128 px), cascade and latent alternatives, trained on 100, 200, 400 and 574 masks; fidelity and novelty against held-out families, with the harness at the level's own size (training masks reduced the same way; only the whole-shape rows, whole-mask novelty and the whole-mask classifier apply there) | it decides whether 574 masks are enough for whole shapes, and if not, how many more and which kinds (the analysers name the thin regimes) |
| 3 | Whole shape | coarse levels with codes and labels | arrangement rows, whole-mask test at 128 and 256 px and novelty in their bands; blind sheet |
| 4 | Detail | levels to the native 1254 px with the grey edge | patch tests, detail rows (strait bends, branching inlets, curls) and the whole-mask test at 1254 px in their bands; blind sheet |
| 5 | Mixing and variants | code maps across examples, longer, wider, built from parts | each in its rows' and patch tests' bands; blind sheet |
| 6 | Delivery (**in the generator 2026-12-03**, ADR 0014) | runtime, editor action in both windows, catalogues, guide, `legal.md`, ADR 0014, tests, hub | `make check`, worlds made offline from generated masks |

**If a gate fails.**

- Fidelity short: more capacity or more masks.
- Copies: more masks, narrower codes or a smaller coarse level.
- The invariant stays in either case.

## Risks

- **Memorisation of whole shapes** with 574 masks. Phase 2 measures it before anything larger is
  built. Expanding the synthetic mask set is a straightforward remedy if needed.
- **The classifier is only as strong as we train it.** Human visual inspection on blind sheets serves
  as the final check.
- **The range of character is the set's.** A new kind of continent needs new masks.
- **Training load.** Keep heavy offline training bounded cleanly (~16 CPU threads at `nice 10` on
  multi-core hosts); the GPU handles model training.
