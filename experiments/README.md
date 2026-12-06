# Experiments

This directory is the historical evidence archive. Each numbered experiment records one question about EU5 in the running game or offline: its setup, the game build, the result with evidence labels, and how to remove whatever it installed. Experiments are numbered in the order they were planned. Numbers without a folder (016–018, 020) have no record. Maintainer local test installs are listed in [INSTALLED.md](INSTALLED.md) (contributor PRs should leave `INSTALLED.md` untouched).

An installed world must also have its full application library and recovery receipt, not
just the game mod: use the application's generation/install flow or `recovery.write`, and
verify its atlas, previews, reproducibility record, input manifest and selection-cover copy.

Dated NOT-RUN/PENDING/FAILED labels describe that experiment's original result;
they are not current tasks or release holds. Do not execute the archive as a
checklist. Consult later fixes, [current architecture](../docs/architecture.md)
and [testing](../docs/testing.md) before reusing a protocol.

New interactive game experiments require a manual player session and should be short and batched,
with logs read afterwards. Use a normal generated world, never a standalone probe or companion mod.
Archived probe records explain earlier investigations; they grant no current authorization to create
or install one.

| # | Experiment |
|---|---|
| [001](001-metadata/README.md) | metadata discovery |
| [002](002-start-state/README.md) | one-location start-state change |
| [003](003-cell-class/README.md) | existing-cell geography and class |
| [004](004-boundary/README.md) | move a boundary between two existing cells |
| [005](005-new-id/README.md) | genuinely new location ID |
| [006](006-island/README.md) | playable generated island |
| [007](007-terrain-v1/README.md) | V1a terrain and biomes in game |
| [008](008-rivers-random-seed/README.md) | V1b rivers on a fresh random seed in game |
| [009](009-seed-driven-coasts/README.md) | V1b.1 seed-driven coastlines in game |
| [010](010-natives/README.md) | R6a native societies in game |
| [011](011-names-vassals/README.md) | R6b names, vassals and the terra incognita edge in game |
| [012](012-development/README.md) | R7a development, harbours and market villages in game |
| [013](013-reload-rewritten-mod/README.md) | A rewritten world without closing the game |
| [014](014-tags-localization/README.md) | Removed tags and localization hashes in game |
| [015](015-defect-batch/README.md) | Defect batch of C95 in game |
| [019](019-linux-proton-launch/README.md) | Starting the generator from the game on Linux (Proton) |
| [021](021-hub-generator-in-game/README.md) | The generator of the hub, started from the game (Linux, Proton) |
| [022](022-lobby-terra-incognita/README.md) | What the new-game screen lets a mod do: a rule, a log line and terra incognita |
| [023](023-new-world-cover/README.md) | The New World covered at country selection |
| [024](024-terrain-cover-probe/README.md) | Can the terrain layer tell the selection screen from a campaign? |
| [025](025-patch-1-4-3/README.md) | EU5 1.4.3 patch regression |
| [026](026-close-zoom-cover/README.md) | Close-zoom cover and country selection |
| [027](027-map-shader-scope/README.md) | Keep the map cover out of loading and character scenes |
| [028](028-technology-and-empires/README.md) | R7b and R7c: technology, regional families and great empires in game |
| [029](029-spline-strips/README.md) | Generated spline network: strips for roads between generated locations |
| [030](030-spline-probes/README.md) | Roads reported missing in 0.9.30: the order-preserving spline network and an Old-World-only probe (premise retracted) |
| [031](031-cover-drawings-and-list/README.md) | The cover's drawings of terra incognita, and the lobby's list without a gap |
| [032](032-lobby-list-layout/README.md) | Collapse hidden lobby country rows |
| [033](033-new-world-content-n1/README.md) | New World content, N1: official languages, neutralized identities, exceptional places |
| [034](034-content-hooks-n2/README.md) | Content hooks, N2: a mod-defined tag, scripted names, start variables |
| [035](035-new-world-content-n3/README.md) | New World content, N3: the river and sacred pilots |
| [036](036-console-session/README.md) | One console sitting for N1 to N3 |
| [037](037-console-session-2/README.md) | The second console sitting: what 036 left open |
| [038](038-lobby-list-and-colony/README.md) | The lobby's list without hiding, and the colony's name |
| [039](039-new-world-content-n4/README.md) | New World content, N4: the formable families and the stories |
| [040](040-colonial-path-probe/README.md) | The colonial path: does the scripted name apply to a colony made the game's way? |
| [041](041-sea-geography/README.md) | Sea geography: ports, names, topography and currents of the water |
| [042](042-lanes-and-closed-ocean/README.md) | Lanes and closed ocean |
| [043](043-strait-crossings/README.md) | Strait crossings |
| [044](044-sea-sitting/README.md) | The sea sitting |
| [045](045-varied-societies/README.md) | Varied societies |
| [046](046-sitting-fixes/README.md) | Fixes from sitting 045 and the seed-210 regression |
| [047](047-region-keys/README.md) | Region and area keys chosen by physical content (N5) |
| [048](048-localization/README.md) | The world's mod in every official language (L1) |
| [049](049-ocean-expansion/README.md) | Optional ocean expansion, connected ocean names, both canvas policies and verified offline candidates |
| [050](050-seeded-land-origin/README.md) | Seed-positioned land-noise lattice: recurring former-Alaska islands, spatial bias and verified offline candidates |

- [051 — Continuous map wrap](051-wrap-continuity/README.md): remove the mandatory seam strait, continue terrain/water sampling and roads across the map edges; 0.12.2, epoch 32; offline verification, no game launch.

- [052 — Physical seam and coast teeth](052-physical-seam-and-coasts/README.md): target-world regression, precise noise interpolation and periodic terrain placements; 0.12.3, epoch 33, offline candidate.

- [053 — TR46 long observer campaign](053-tr46-observer/README.md): retrospective documentation only; all seven reported campaign issues, twelve log diagnostic groups and an exhaustive catalog; 0.12.3 / EU5 1.4.4, no new launch or fix.

- [054 — Removed coast footprint](054-tr46-coast-footprint/README.md): vanilla Alaska crosses the raster edges; treaty direction is wrap-aware; 0.12.4 / epoch 34 rebuilds the offshore visual support left beside removed Alaska, with exact TR46 read-back and retained-land checks.

- [055 — Wrapped river raster](055-wrap-river-raster/README.md): keeps full mainland wrap; planar river starts/joins preserve the continuous network and remove the written-data cause of TR46’s missing-source errors; 0.12.5, epoch 35.

- [056 — Primary terrain wrap](056-primary-terrain-wrap/README.md): extend the primary edge sources across the boundary, preserve interior samples, replace outside-only duplicates and retain full mainland wrap; 0.12.6 / epoch 36, rendered seam still unobserved.

- [057 — Local sea routes](057-local-sea-routes/README.md): remove arbitrary closed-ocean size partitions, bound nearby-coast detours and retain ports/passable water in script replacements; exact TR46 BU2A, 0.12.7 / epoch 37, offline verification and installation.

- [058 — Impassable highlands](058-impassable-highlands/README.md): compatible impassable location units and continuous vanilla-derived mountain height detail; exact TR46 LSI3, 0.12.8 / epoch 38, offline read-back and installation.

- [059 — Native expansion](059-native-expansion/README.md): read-only binding of both original TR46 saves, vanilla AI colonization rule, conquest/consolidation and each extraordinary society's land/subjects; no balance or generated-output change.

- [060 — Expedition lifecycle](060-expedition-lifecycle/README.md): correct 177 mining surveys plus one Pacific crossing; inherited no-travel and delayed-return edges, saved active expeditions and unattributed starts/resumes/port assertion; no generated-output change.

- [061 — AI diagnostics](061-ai-diagnostics/README.md): exhaustive anonymous command warnings, inherited unguarded capital-distance division and three Old World building-list clamps; no attributable native AI defect or generated-output change.

- [062 — Tordesillas](062-tordesillas/README.md): continuous New World longitude axis across the raster seam, situation comparison and distribution rewrites, candidate QW6O, 0.12.9 / epoch 39.

- [063 — Visual wrap and relief acceptance](063-visual-wrap-and-relief-acceptance/README.md): in-game visual review confirms seam absence and improved mountain relief; completed work accepted; product version rises to 0.13.0, epoch 39.

- [064 — Ocean course ends](064-ocean-course-ends/README.md): reconstruct 657Q's interrupted Ruaziasleir lane, complete ocean tips before folding closed zones, and independently reject reachable dead ends; 0.13.2 / epoch 41.

- [065 — Installed-world recovery](065-installed-world-recovery/README.md): recognize installed RNW codes in place, restore self-describing worlds after library loss, handle partial copies and update the open window automatically; 0.13.3 / epoch 41.

- [066 — EVXP hangs](066-1341-hang/README.md): preserve the 1341 session and recording, then inspect the live 1346 recurrence; unit-graphics path-refinement work is implicated, with its triggering input unresolved.

- [067 — Towa seam hang](067-towa-seam-hang/README.md): immediate troop-raising repetition and bounded route capture identify an engine horizontal midpoint using map height; five live points reproduced exactly, safe mod-level repair unresolved.

- [068 — Continuous location identities](068-continuous-location-identities/README.md): correct 067's repair premise, follow vanilla's shared identities across the raster edge, remove forced cell splitting and bind vanished sea areas consistently; 0.13.5 / epoch 42, corrected EVXP reference and separate candidate.

- [069 — Campaign mod corrections](069-campaign-mod-fixes/README.md): correct treaty scripts/labels, boundary river drawing, duplicate VFX records and initial guild capacities from the completed EVXP audit; 0.13.6 / epoch 43, reproduced reference and separately installed candidate, unresolved attributions retained.

- [070 — Known lands](070-known-lands/README.md): outlines of four famous fantasy lands cut out of map pictures as starting points for the land editor; 1.2.2 (unreleased).

- [072 — Fantasy land masks](072-fantasy-landmasks/README.md): 575 curated fantasy-continent masks used as local training data (not tracked), manifest, measurements and selection rationale for the [fantasy land plan](../docs/fantasy-land-plan.md).

- [073 — Fantasy-mask harness](073-fantasy-harness/README.md): evaluation harness for generated fantasy masks (register of detectors with real-vs-real bands, novelty, classifier two-sample tests, motif sheets and 16 selected reference motifs across fjord trees, winding cracks, island arcs and swept arms) and the baselines that pass phase 1's gate; offline, GPU.

- [074 — Fantasy learning curve](074-fantasy-learning-curve/README.md): phase 2 of the [fantasy land plan](../docs/fantasy-land-plan.md), testing coarse-level (`base64`, `up128`) learning curves across nested subsets of the mask dataset; offline, GPU.

- [075 — Fantasy cascade](075-fantasy-cascade/README.md): five-stage flow-matching cascade (`base64` through `native` 1254 px) trained on all 620 masks of the dataset for the generator and land editor; offline, GPU.
