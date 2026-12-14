# Installation history

These are dated local staging, replacement and removal records from development
sessions, not a declaration that every listed folder still exists. Inspect the filesystem for
current state; an old removal command is not an instruction to delete anything now. External
pull requests and forks should leave this file untouched. Current hub identity is
`sirstarch.randomnewworld` in local folder `rnw_exp_hub` (historically verified against
Workshop download and a separate local library).

2026-12-06, **Established state laws, privileges, reforms and holdings** (pending epoch 65, C552).
[V-EXEC] Installed `rnw_exp_world_dcb4hv6zjv` for EU5 1.4.9 / Steam build 26655995
(`RNW1-081G0-00000-0KAA7-E0420-00860-2AG63-YG1W8-8G3GH-149XR-08TM0-3146N-W`,
`supercontinent`, seed 20261102) into the Proton profile. The installed copy matches all
913 files of the export; manifest SHA-256 is
`288d1070f42b9ded4598366a7a5607eeb1023bb6776acd681335c42b32836d25` and deterministic
`output` SHA-256 is `aeef8a2c8b305a9df3a0f502873fc886f9c0c4ece81189b76a74007ff848f671`
(884 files, matching `tests/golden_world.json`). Generated New World locations write 570
building lines (248 `stockade`, 131 `forest_village`, 87 `market_village`, 61
`farming_village`, 43 `fishing_village`), with 26 additional `privilege` blocks, 14
`reforms` blocks, 24 explicit `marriage_law` lines and 24 explicit `heir_religion_law` lines
across 521 generated native tags. NOT GAME VALIDATED.

[V-EXEC] Built, self-tested (Wine offscreen classic window and Tauri shell/bridge) and
installed `rnw_exp_hub` into the Proton profile. The previous hub is retained in
`.rnw-hub-backups/1.4.0-1796568214065089922`. Windows wheel SHA-256
`6ef3c5c86b5173c89634a668d4cfbd0ac5d627d8d07e48af09282c98a466e21b`. The frozen epoch-64
reference world reproduces unchanged (`older_epochs`) and `test_local_layers_keep_to_themselves`
passes alongside the epoch-65 reference reproduction.

2026-12-06, **Drawn America in shared worlds** (source `3e23334`, pending epoch 65).
[V-EXEC] Installed `rnw_exp_world_kcmt5gsj6q` for EU5 1.4.9 / build 26655995, America and
Africa with seed 20261207. America's editor Supercontinent drawing has no painted wastelands.
Africa has a Supercontinent drawing with painted wastelands. The same inputs had failed with
`IdentityError` on `mesoamerica_region`. The installed copy matches all 1,383 files of the
export, including its recovery receipt. The manifest SHA-256 is
`03d3a5fb66f14e8dda916c58eba059080cfebc15f4a285aa36ddc48760d01055`. The project's export
checks found zero lost Old World contacts, zero cut-off sea cells and zero land cells without
port access. The bundle is in the native and Proton libraries. NOT GAME VALIDATED.

[V-EXEC] Built and updated `rnw_exp_hub` from the same commit. Both offscreen Wine self-tests
and the installed-file check passed. The previous hub is retained in
`.rnw-hub-backups/1.4.0-1796566957153940560`. Windows wheel SHA-256
`70e113dd30098f55619a9106197dac55f310bdd2418b3aa3182c4bf57098632d`.
The locked `make check` passed (4,319 Python tests, 29 skipped and 58 Rust tests).
The pending epoch-65 and frozen epoch-64 reference worlds reproduce byte for byte.

2026-12-06, **1.4.0 development — the window paints no strip of sea where a world's land meets the land it keeps** (49c7ac4).
[V-EXEC] Correction to the entry below. The strips of sea an owner's screenshot showed along Sinai in
`rnw_exp_world_r45u5dbizd` (and in `fwxslh6pwf`) are not in either world: the finished `locations.png` of
both has no water between the generated land and the kept locations (Aqaba, Makna, Haql and others). The
window painted them: kept land is read from `preview.png` at an eighth of the map, the generated
locations are at a fourth (`app.surroundings.kept_land`); at Sinai 63 cells in 30 strips. The weld
(332715b) is real but small: against `fwxslh6pwf` it changes 565 px of 4.1 million of sea in 29 places along
the Arabian shore. Now a cell of none of the world's locations between one of them and a kept cell is kept
land: next to the generated land 129 cells painted as sea in that world's box, 15 after. No world byte
changes, so no world was installed. The hub was built and installed with `update_local_hub.py` (window
shell and bridge self-tests passed; previous hub retained in `.rnw-hub-backups/1.4.0-1796518151814338696`;
Windows wheel SHA-256 `d718d23d59b51f81cc7376b2a5f2549b40feec14626991accce66381340ac5ba`). Format, lint
and strict types are clean and 4,297 Python tests passed (29 skipped); the Rust kernels are unchanged and
were not rerun. The window must be restarted to show it.

2026-12-06, **1.4.0 development / epoch 65 — no slits of sea where the land joins the shore, and a sketch bar that follows the work** (914b47a, 332715b).
[V-EXEC] Installed `rnw_exp_world_r45u5dbizd` (a new folder; the 16 mods already there, the profile's
other files, saves and playsets were not touched; checked by hash) for EU5 1.4.9 / build 26655995: the
land and settings of `rnw_exp_world_fwxslh6pwf` (Fantasy world type, America generated, Africa and
Oceania Fantasy continents, seed 1007) with the peoples drawn again, because that world's id and the id of
its resources reroll are taken. 1 493 files; made by `rnw world CODE --data-dir ...` (no install) and
installed with the staged script, the record copied into the native and Proton libraries and verified with
`library.load_one`. Export invariants: 0 Old World contacts lost, 0 sea cells cut off, 0 land cells
without port access. NOT GAME VALIDATED. The hub was built and installed with `update_local_hub.py` (window
shell and bridge self-tests passed; the previous hub is retained in `.rnw-hub-backups`), so the window shows
the sketch bar by time.

What changed: water that no disc of 6 pixels fits in, within 12 pixels of both the land and the retained
land, is land (`newworld._weld`); gulfs, straits and lakes stay. The pull zone's edge no longer ends at the
coast margin's hard edge (Africa's noise land 8 s again, from 31 s). A sketch's share is by the time its
parts take (the plan about 9 s, a continent 5 to 16 s). Measured on the final code (seeds 1000, 1007, 1014,
1021, Africa alone, joining Asia, Iberia or both): of 107 bridges 93 have no length; the longest of the
noise presets (four) is 1.2 locations, and the Fantasy continent has 10 of 19 without one and three of
6.2, 8.5 and 11.9 (the same worlds on 981704e: 6.2, 8.5 and 11.9; the figure 3.3 there was not
reproducible). Epoch 64 is unchanged: the hashes of the land and bridges of continents and archipelago,
seeds 1000 and 1007, are equal to those of the code before.

2026-12-05, **1.4.0 development / epoch 65 — a continent forms against the shore it must join** (981704e).
[V-EXEC] Installed `rnw_exp_world_fwxslh6pwf` (a new folder; no other world, save, playset or
preference was touched) for EU5 1.4.9 / build 26655995: the Fantasy world type with America generated and
Africa and Oceania as Fantasy continents, seed 1007, Africa required to join Asia at the original border
(the default with the Mamluks kept). In the world's preview its Africa lies against Sinai and the Arabian shore with no bridge
across the sea, and has the shape of the sketch of the same seed. Made by `rnw world CODE
--install` in 324 s; the record was copied into the native and Proton libraries and verified with
`library.load_one` and `recovery._verify_bundle_files`. NOT GAME VALIDATED.

Measured on the final code (seeds 1000, 1007, 1014, 1021, Africa alone, `regional_coasts`): 42 of 44
bridges of the noise presets (continents, archipelago; Asia, Iberia, both required) have no length and
the longest is 0.8 locations; 13 of 19 of the Fantasy continent have none and the longest is 3.3. Epoch 64
is unchanged: the hashes of the land and the bridges of continents and archipelago, seeds 1000 and 1007,
are equal to those of the previous code. At epoch 65 an Africa that must join neither also changes (its
far optional landings are dropped: 1376 px and more in the worlds compared); worlds without Africa
(the pending reference) are unchanged.

The updated `rnw_exp_hub` (also the larger, progress-showing continent sketches of 8d37d08 and 541a4e5) passed
both offscreen Wine self-tests and the installed-file check. Candidate
`local_data/hub-updates/1.4.0-1796503086215693502/rnw_exp_hub` (built from 981704e in the worktree
`sketch-preview`, not merged into `main` yet). Backup `.rnw-hub-backups/1.4.0-1796503164909703894`. Windows
wheel SHA-256 `11e7526a42c41a3af2afdbeb0d701077abf67cfe54e60ed82329986847d7984b`. Checks run, not the
whole `make check`: `ruff format --check` and `ruff check` over the tree, strict `basedpyright` (0 errors),
`pytest` (4,284 passed, 29 skipped), `vitest` (104 passed) and `svelte-check` (0 errors); the Rust
sources (`native/`, `desktop/src-tauri/`) have no change since 3d8e3d1, so `cargo test` was not rerun. The
Linux source window was not rebuilt (it belongs to `main`'s checkout).
No EU5 launch or control by the agent.

2026-12-04, **1.4.0 development / epoch 65 — marks written into a finished world** (C575, 311d476, 342f3a0).
[V-EXEC] Installed `rnw_exp_world_scxqc4jz6y` (a new folder; no other world, save, playset or preference
was touched) for EU5 1.4.9 / build 26655995: continents, America only, seed 424242, a version of the
base world `gft4aq6lbv` with two marked locations (iron). It was made by the window's own path (the
Edit tab in the browser stand, then the bridge, the controller and `service.patch`) in 1.7 s, not by
a regeneration. `rnw verify-world` made it again from its record and found every file identical
(243.6 s); 903 of its game files match the manifest, the rest are library-only. The same marks
patched into the base world (1.9 s) and a world made again from the same code with them (1 min 52 s)
have the same 941 files but a timestamp, and patching eight marks back gives the base world's 939
files again. The window offers *Edit the finished world* by default and *Rebuild the world*; a draft
with a rename greys out the first with its reason. No EU5 launch or control by the agent.
NOT GAME VALIDATED.

The updated `rnw_exp_hub` (the choice on the Edit tab, marks written into the world's files) passed
both offscreen Wine self-tests and the installed-file check. Candidate
`local_data/hub-updates/1.4.0-1796424171340381646/rnw_exp_hub` (built from 2ba4b21). Backup
`.rnw-hub-backups/1.4.0-1796424237162284520`. Windows wheel SHA-256
`a9e8f80a308f895027defe2d3220686a6f1e1d085cb28943c3adb8dbe2b6c0aa`. `uv sync --locked --group dev &&
make check` passed (4,274 Python tests with 29 skipped, 58 Rust tests, format, lint and strict
types), as did 98 window tests and `svelte-check`; the source window was rebuilt with
`npx tauri build --no-bundle --ci`.

2026-12-04, **1.4.0 development / epoch 65 — the player's name lists, marks and renames** (C573, C574, 22814dc).
[V-EXEC] Installed `rnw_exp_world_z3tilnurqf` for EU5 1.4.9 / build 26655995: continents, America only,
seed 424242, code `RNW1-080G0-00000-00CY9-J0420-0082C-28FH0-PKQES-38RD8-XPBED-QNM3N-TGM50`, made in
213 s from `rnw world CODE --names FILE --edits FILE`: 90 listed names, eight marked locations
(fish, pearls, gold, silver, gems, camels, lumber, saltpeter) and six renames in Cyrillic and Japanese
scripts. The installed copy matches its manifest (885 files, 26 library-only). Against the earlier real
export of the same code only four Simplified Chinese localization files differ (a name of another
script keeps a space there, 22814dc). The stored atlas holds the renamed location, provinces, area and
region; `rnw verify-world` rebuilds the world from its record and finds every file identical; the world
file exported from the library imports into a fresh library with both documents, and the mod's recovery
receipt restores the world from a throwaway library with the code's ids. Two earlier installs of the same
id (the first before the receipt carried the documents, the second before the Chinese fix) were replaced by
this one; the world is the agent's own candidate, no other mod, save, playset or preference was touched.
No EU5 launch or control by the agent. NOT GAME VALIDATED.

The updated `rnw_exp_hub` (Edit tab, name lists, resource families, `--names`/`--edits`, the recovery
receipt) passed both offscreen Wine self-tests and the installed-file check. Candidate
`local_data/hub-updates/1.4.0-1796401505982007622/rnw_exp_hub`. Backup
`.rnw-hub-backups/1.4.0-1796401565179897429`. Windows wheel SHA-256
`a5dc44e6d56fa9bf84874e3c0402708f3b2a2138e2b167d5d87c694513ca08ab`.

2026-12-04, **1.4.0 development / epoch 65 — whole fantasy continents** (C572, 3d6bc12).
[V-EXEC] The updated `rnw_exp_hub` (the Fantasy continent world type and the editor's Invent pass
over draws that run into their picture's edge) passed both offscreen Wine self-tests and the
installed-file check. Candidate `local_data/hub-updates/1.4.0-1796348873391912217/rnw_exp_hub`.
Backup `.rnw-hub-backups/1.4.0-1796348925683081079`. Windows wheel SHA-256
`400c4521b002e906e57248b1c835c55ae1f6653560bf257d6aed37698a90c950`. The installed world
`rnw_exp_world_nmbzkqpmkh` (seed 7) keeps its first draw, whose draft stands 5 px clear of its
frame, and is laid at the same place, so it stays the current candidate. No EU5 launch or
control by the agent.

2026-12-04, **1.4.0 development / epoch 65 — the Fantasy continent world type** (C572, 1aaf5f5).
[V-EXEC] Installed `rnw_exp_world_nmbzkqpmkh` for EU5 1.4.9 / build 26655995: Fantasy continent,
America only, seed 7, code `RNW1-04400-00000-00000-70420-0040B-3F0`, made in 233 s; the invented
continent lies whole with sea all round, 3,384 generated locations (26,869 in all). The installed
copy verifies all 911 files; the ten existing mods and the profile's root files are unchanged.
No playset, save or preference edit; no EU5 launch or control by the agent. NOT GAME VALIDATED.

The updated `rnw_exp_hub` (the world type and the editor's Fantasy continent block in both
windows) passed both offscreen Wine self-tests and the installed-file check. Candidate
`local_data/hub-updates/1.4.0-1796346638796034711/rnw_exp_hub`. Backup
`.rnw-hub-backups/1.4.0-1796346692601049122`. Windows wheel SHA-256
`cdf6988ee897670c6d900d041316b5b7acefd8486bc16248e0dd35737e23d743`.

2026-12-04, **1.4.0 development / epoch 65 — scattered worlds stay scattered in a fantasy shape**
(C571, 0b9efd7). [V-EXEC] The updated `rnw_exp_hub` passed both offscreen Wine self-tests and the
installed-file check. Candidate `local_data/hub-updates/1.4.0-1796341524703884451/rnw_exp_hub`.
Backup `.rnw-hub-backups/1.4.0-1796341578323474549`. Windows wheel SHA-256
`bac93e4c479a6613d90295a2cd3c5e96262e0fb681a90bbf266bac967f5706b3`. The installed world
`rnw_exp_world_bpm3icf5i5` (continents) comes out of 0b9efd7 byte for byte but the record's time,
so it stays the current candidate. No EU5 launch or control by the agent.

2026-12-03, **1.4.0 development / epoch 65 — a fantasy shape for every continent** (C571, ADR 0014).
[V-EXEC] Installed `RNW: America & Africa BPM3` in `rnw_exp_world_bpm3icf5i5` for EU5 1.4.9 /
build 26655995: Continents, seed 1203, generated America and Africa both with **Fantasy shape**
100 %, made in 267 s at a 10.8 GiB peak; f1e1308 and its follow-up make it again byte for byte
but the record's time. The installed copy verifies all 1,380 files;
the eight existing mods and the profile's root files are unchanged. Code
`RNW1-040G0-00000-00015-K0420-00808-XWDNA-TP9B7-CYAY9-SH5WT-AS9AT-SAMNJ-A9GNW-MK2E0-JRZ4M-PBWF5-Z72VJ-A909S-D64QJ-9C9RP-AZ21D-98PWS-JE9RN-155D1-G60W3-VBD5M-7F2TG-0G18Q-44MK8-AX4G`.
No playset, save or preference edit; no EU5 launch or control by the agent. NOT GAME VALIDATED.

The updated `rnw_exp_hub` (the per-continent setting in both windows) passed both offscreen Wine
self-tests and the installed-file check. Candidate
`local_data/hub-updates/1.4.0-1796337654033776803/rnw_exp_hub`. Backup
`.rnw-hub-backups/1.4.0-1796337732530202650`. Windows wheel SHA-256
`10ae4734e5e016a0da7719ebd235fbb73b800393396414caf1662391e4d3cf55`.

2026-12-03, **1.4.0 development — fantasy lands in the land editor** (C569, ADR 0014).
[V-EXEC] Updated `rnw_exp_hub` only; no world changes, so no world was installed. The hub carries
the fantasy land model from the repository in five parts (`generator/site/rnw/models/fantasy-*.npz`,
337 MiB in all; the build checks them) and passed both offscreen Wine self-tests and the
installed-file check. Under Wine its Windows build made the fantasy land of seed 5 in 30.7 s on 12
threads, the same mask as from the earlier single model file, with the same mean grey as the Linux
build (98.054). Candidate `local_data/hub-updates/1.4.0-1796330804556010126/rnw_exp_hub`. Backup
`.rnw-hub-backups/1.4.0-1796330858997836898`. Windows wheel SHA-256
`eb99fc249d724586705c0dcde6b55e90fb620b5ccbb88dd6286b783f83f24657`.

2026-11-20, **1.3.0 development / epoch 64 — M55D terrain and navigation** (C548).
[V-EXEC] Installed `RNW: M55D Seamless Coasts` in `rnw_exp_world_d6mcidopta`
for EU5 1.4.9 / build 26655995. The country-selection map is visible. The
installed copy verifies all 1,455 canonical files (`9bd98a61…40da2a`).
The [M55D comparison](071-continent-geography/README.md#m55d-terrain-and-navigation)
records the height, climate, Pacific and navigation checks.

The updated `rnw_exp_hub` passed both offscreen Wine self-tests and the
installed-file check. Candidate `local_data/m55d-seams/hub-final/rnw_exp_hub`.
Backup `.rnw-hub-backups/1.3.0-1795155904725332670`. Windows wheel SHA-256
`81a7aea5f6137e582d688d9e7ff50f971fe829f9bd2ddf8f5ae58347d2ba8ebd`.

2026-11-19, **1.3.0 development / epoch 64 — regional ocean balance and crossings** (C547).
[V-EXEC] Installed `RNW: 6HGZ Regional Coasts` in `rnw_exp_world_lilsm56plj`
for EU5 1.4.9 / build 26655995. The reported 6HGZ seed and regional presets
were rebuilt with the Asian land connection required. All 1,461 canonical
files match the record (`115681c8…6817856`). The country-selection map is
visible. The [continent experiment](071-continent-geography/README.md#ocean-allocation-and-coastal-contacts-on-6hgz)
records the area, crossing and timing checks.

The new `rnw_exp_hub` passed both offscreen Wine generator self-tests and
installed-file verification. Candidate
`local_data/continent-rebalance-20261119/hub-final/rnw_exp_hub`.
Backup `.rnw-hub-backups/1.3.0-1795106663068278411`. Windows wheel SHA-256
`43e252b59f4c6f0cd2900f4f208a3e7f50957f83157b4e176ce1c886593341ff`.

2026-11-19, **1.3.0 development / epoch 64 — 6HGZ startup fix** (C546).
[V-EXEC] Installed `RNW: 6HGZ Load Fix` in `rnw_exp_world_aipmwdfiwn` in the
Steam Proton profile for EU5 1.4.9 / Steam build 26655995. The original 6HGZ
installation and its code are retained. The corrected copy uses the same
seed, settings and visible map at country selection. All 1,450 canonical
file hashes match the record (`a21b6fdd…003e0b5`), including the optional
selection cover kept in the recovery receipt. The 884-file America-only
reference matches its epoch-64 golden. See the
[startup investigation](071-continent-geography/README.md#loading-6hgz-with-across-the-pillars).

The updated `rnw_exp_hub` passed both offscreen Wine self-tests and the
updater's installed-file verification. Candidate
`local_data/continent-crash-20261119/hub-final/rnw_exp_hub`.
Backup `.rnw-hub-backups/1.3.0-1795084841360924816`. The Windows wheel SHA-256
is `0dc248da13d7c08d56fc8023094336f5070d9edc02fc8137aa72ef35e6fbd7a6`.
The locked checks passed with 3,653 Python and 39 Rust tests.

2026-11-19, **1.3.0 development / epoch 64 — optional continent generation**.
[V-EXEC] Installed `rnw_exp_world_al7zl2klp2` into the Steam Proton profile for
EU5 1.4.9, Steam build 26655995. Seed 17 uses Continents for America,
Supercontinent for Africa, Archipelago for Oceania and the default Morocco
policy. All 1,436 recorded mod files match the optimized build
(`0131c8b7…a2320`). Morocco holds four Iberian and 86 African locations.
The [continent generation experiment](071-continent-geography/README.md)
records the timing, all seven continent combinations and the cache reroll.

The local `rnw_exp_hub` passed both Wine offscreen generator self-tests and the
updater's installed-file verification. Candidate
`local_data/continent-export-20261118/hub-release-candidate/rnw_exp_hub`.
Backup `.rnw-hub-backups/1.3.0-1795083328770302118`. Windows wheel SHA-256
`11323be222255531fc18a3d5d33067c5425c8da13ad47f93d7df3273e61fd0e3`.
Tauri window SHA-256
`c7cd405399a00e3faf3896d7d4b744f2b45910712ef20001f19a7143874de9fb`.
Locked checks passed with 3,651 Python and 39 native Rust tests. The desktop
checks passed with 50 Svelte and five shell tests. The installed-game
America-only reference matched its epoch-64 golden.

2026-11-18, **1.2.2 Workshop hotfix / epoch 63 — EU5 1.4.9**.
[V-EXEC] Generated and verified `rnw_exp_world_rggenu3kjs` in the isolated profile at
`local_data/hotfix-122-eu5-149/profile`. The Workshop hub is staged at
`local_data/hotfix-122-eu5-149/rnw_exp_hub` for the owner. The main Steam profile retains its
development hub. The [compatibility check](../docs/research/compatibility-1-4-9.md#workshop-hotfix-for-rnw-122)
records the packaged diff, checksums and self-test scope.

2026-11-18, **1.3.0 development / epoch 64 — EU5 1.4.9 compatibility** (C545).
[V-EXEC] Installed `rnw_exp_world_7bvkojbntq` into the isolated profile at
`local_data/compat-149/profile` using the normal generation service. The separately repeated
reference export matches the pinned hash of all 884 world files. The Windows hub candidate
is staged at `local_data/compat-149/hub-candidate/rnw_exp_hub` with the previous candidate's
verified binaries and the updated Python sources. Wine's server could not bind a socket in
the sandbox, so the updater stopped before installation. The actual Steam profile was mounted
read-only. The native generator passed both offscreen self-tests. See the
[compatibility check](../docs/research/compatibility-1-4-9.md).

2026-11-18, **1.3.0 development / epoch 64 — native wind transport** (C544).
[V-EXEC] Updated the generator-only hub after moving the unchanged seasonal/legacy wind scans
to bounded native strips. Locked checks pass (3,567 Python checks, 22 optional skips,
38 Rust checks); installed-game reference epochs 61–64 retain their goldens (19 checks,
one optional skip). All 884 reported-world files, inputs, atlas and previews remain identical;
existing worlds are reused. Another 327 climate arrays match Linux and packaged Windows.
Both Wine offscreen self-tests and all-file installation verification pass. Candidate:
`local_data/hub-updates/1.3.0-performance-1794987577709412311/rnw_exp_hub`; previous hub:
`.rnw-hub-backups/1.3.0-1794988687706536952`. Windows wheel SHA-256:
`38920c900b331091ad26b51688093f8a8be06387bc292d4399d364ccab4db0a2`; window
`1101f30dfb463c10e5246d214f5b0ea7357c5fec444b9105331827168e44fac0`; launcher unchanged
(`49674400…6932`). No EU5 launch/control or changes to worlds, saves, playsets or preferences.
The owner accepts the approximately 3–4-minute milestone and defers additional optimization;
see the [timing scope and remaining goals](../docs/performance-plan.md#implementation-evidence-and-remaining-work).

2026-11-18, **1.3.0 development / epoch 64 — native spline lists and shared biome readiness** (C543).
[V-EXEC] Updated the generator-only hub after exact native list parsing and allowing identities
to read completed biomes while rivers finish. Locked checks pass (3,543 Python checks,
22 optional skips, 35 Rust checks); installed-game references 61–64 reproduce their goldens
(19 checks, one optional skip). All 884 reported-world files, inputs, atlas and previews remain
identical; existing worlds are reused. The cold 187.7-second result is one run, with the
time targets still open. Another 1,443 synthetic parser cases match Linux and packaged Windows.
Both Wine offscreen self-tests and all-file installation verification pass. Candidate:
`local_data/hub-updates/1.3.0-performance-1794932990738749748/rnw_exp_hub`; previous hub:
`.rnw-hub-backups/1.3.0-1794984959478530098`. Windows wheel SHA-256:
`f531ca4485c95804f171d0884e0788cdbfb97522a379242074e3326300c34316`; window
`9b6648c70db0e2c794a96165f18bcc73ab0b12ce8b6745d83e14b6bd26ba15da`; launcher unchanged
(`49674400…6932`). No EU5 launch/control or changes to worlds, saves, playsets or preferences.

2026-11-17, **1.3.0 development / epoch 64 — direct wrapped raster reads** (C542).
[V-EXEC] Updated the generator-only hub after replacing rolled/column-major strip temporaries
with direct row-major reads. Locked checks pass (3,522 Python checks, 22 optional skips,
33 Rust checks). The reported world retains all 884 hashes, input manifest, atlas and previews;
the current epoch-64 reference reproduces `17b974b3…31a47c` with one thread and minimum bands,
peaking at 6.71 GiB. Existing installed worlds are reused. Both Wine offscreen self-tests and
the updater's all-file verification pass. Candidate:
`local_data/hub-updates/1.3.0-performance-1794927273738889856/rnw_exp_hub`; previous hub:
`.rnw-hub-backups/1.3.0-1794927464181777391`. Windows wheel SHA-256:
`ef2b55e7da58b2e8d9eaa2120ed71489e7eef9c26e245ffda08e347b8254f5ce`; window
`0808ec118489465fd96e67eedef0d3bb517d7486cb587ce6c19b4e58c93b9164`; launcher unchanged
(`49674400…6932`). No EU5 launch/control or changes to worlds, saves, playsets or preferences.

2026-11-17, **1.3.0 development / epoch 64 — native script parsing** (C541).
[V-EXEC] Updated the generator-only hub after the Rust lexer/parser phase. All 3,005 recorded
text inputs retain their parsed records/spans, and 2,311 synthetic cases match Linux and
packaged Windows. Locked checks pass (3,506 Python checks, 22 optional skips, 33 Rust checks);
the read-only installed-game suite again reproduces epochs 61–64 (19 passed, one optional
skip). The reported world retains all 884 original output hashes, atlas and previews, so the
existing installed world below is reused. Full timings under new background game activity
are diagnostic only; the prior controlled median is unchanged as an evidence claim.
The standard Wine self-tests and all-file installation verification pass. Candidate:
`local_data/hub-updates/1.3.0-performance-1794925471641114643/rnw_exp_hub`; previous hub:
`.rnw-hub-backups/1.3.0-1794926411188468640`. Windows wheel SHA-256:
`db5fcdd25ddef32ddbf1799337b6dccda8df0f526c3e19419e8efceb1adec0b0`; window
`c3feb56bb030089ad4c075f407306b252a276177d5fed1f8636689b719fb180c`; launcher unchanged
(`49674400…6932`). No world, save, playset or preference edit; no EU5 launch/control.

2026-11-17, **1.3.0 development / epoch 64 — exact-output performance** (C540).
[V-EXEC] Installed the generator-only hub after the native, calibration, raster and early
moved-map preparation phases. The matched cold service median is 221.0 s versus 335.4 s;
see [performance evidence](../docs/performance-plan.md#implementation-evidence-and-remaining-work)
for cache/resource scope and the still-open time targets. Locked checks pass (3,485 Python
checks, 22 optional skips, 31 Rust checks), the installed-game references reproduce epochs
61–64, and layer rerolls pass. One-thread/minimum-band fresh geography matches the ordinary
run at 6.79 GiB peak. The standard Wine window/native/code and shell/bridge self-tests pass;
the updater verifies every installed hub file and retains
`.rnw-hub-backups/1.3.0-1794915435685504555`. Candidate:
`local_data/hub-updates/1.3.0-performance-1794913879315249581/rnw_exp_hub`; Windows wheel SHA-256:
`6ff7f3d6290d59be5e736539468554c8a506eac8a8106e31741a546e6c6c7544`; window
`db914e388f11ae537301221623f0a4aef14d3346487523adf2a0428cfa809ad3`; launcher unchanged
(`49674400…6932`). Reuse existing world `rnw_exp_world_3xtvum6wfb`: the regenerated original
884-file manifest is identical (`da85e5c9…341de`). Its installed 866 files are unchanged;
the 18 optional cover files are already absent because its saved `show_new_world` is true.
No world, save, playset or preference was replaced, and EU5 was not launched or controlled.

2026-11-10, **1.2.1 hotfix / epoch 62 — market centres only where the plan puts them** (C527).
[V-EXEC] From `6fc23b7`, installed **`mod/rnw_exp_world_xmin7loaib`** ("Custom world XMIN") in the existing
Windows/Proton profile: code `RNW1-082JH-V212F-K325Z-E0410-20R10-2B020-N676J-G`, the code of world 3QFN
(`rnw_exp_world_3qfnncn4ld`, made by 1.2.0) re-encoded by generator 1.2.1, so the same land, peoples and
countries under a new world id. Its 127 generated countries hold 18 market centres and no exchange
partner a market of its own; the 1.2.0 world has 115 markets and 113 towns. The installed 1.2.0 worlds
are untouched (3QFN stays); the new folder carries its own library record. `make check` passes (3,137 Python tests,
19 optional skips, 29 Rust tests) and the installed-game reference check reproduces `f454b5f5` (884
files). The standard updater built and self-tested the hub under Wine (window, native, code, shell and
bridge) and installed it, retaining `.rnw-hub-backups/1.2.0-1794273869956681909`. Candidate:
`local_data/hub-updates/1.2.1-1794273812448306150/rnw_exp_hub`; Windows wheel SHA-256:
`f14b7ec210e23cff1794ee2ba7ce9f2f2a4b4bf3a62eb45df982eb6dbd34862b`; window
`dbe64c4ec81ed8742cbaedcd53c1b5219db98cb54a28e9ce78e1dc3dbaa0e63b` (rebuilt for 1.2.1, so a new hash
to scan at publication); launcher unchanged (`49674400…6932`). No EU5 launch/control, playset, save or
preference edit.

2026-11-08, **1.2.0 development / pending epoch 61 — steady time left during generation**.
[V-EXEC] Installed the generator-only hub from `6792916` in the existing Windows/Proton profile. The
ETA no longer cycles from 3:10 to 3:00 and back while a world is generated (vanilla reads after the
world in the forecast graph, pace-only small corrections, timing schema 2; see
[GUI design](../docs/gui-design.md)). `make check` passes (3,092 Python tests, 17 optional skips, 29
native Rust tests). World bytes are unchanged, so candidate L is reused. The standard updater built
and self-tested the hub under Wine (window, native, code, shell and bridge) and installed it,
retaining `.rnw-hub-backups/1.2.0-1794173130189934084`. Candidate:
`local_data/hub-updates/1.2.0-1794173077277333068/rnw_exp_hub`; Windows wheel SHA-256:
`36fa085d4c527e9586d34f33827a9801f5f09771d2747f65ee446cdbe5a32582`. `desktop/` is unchanged. No EU5
launch/control, playset, save or preference edit.

2026-11-08, **1.2.0 development / pending epoch 61 — candidate L, treaties within the diplomatic capacity** (C523).
[V-EXEC] From `f980833`, installed **`mod/rnw_exp_world_fcyp6eay6y`** ("ATDT candidate L (treaties within
capacity)") in the existing Windows/Proton profile: code `RNW1-08396-6JJMB-3X6KF-X0410-00813-C16WD-58`, candidate
K's code with its resources rolled again, so ATDT's land, peoples and countries under a new world id. Its generated
countries hold 12 alliances and 14 given guarantees (K: 29 and 21); the highest reckoned upkeep is 5.98 (K: 37.8,
nine countries over the game's limit). `make check` passes (3,088 Python tests, 17 optional skips, 29 native Rust
tests) and the installed-game reference check reproduces `a5c167c5`. The staged installer refused any existing
target; all 911 files match the prepared mod, both libraries hold the record, and the 19 other mod folders and 9
profile-root files are unchanged. The standard updater built and self-tested the hub under Wine (window, native,
code, shell and bridge) and installed it, retaining `.rnw-hub-backups/1.2.0-1794171779707176259`. Candidate:
`local_data/hub-updates/1.2.0-1794171728130281579/rnw_exp_hub`; Windows wheel SHA-256:
`490d54c089f0b84da5aff7148c590b28bc5ae7ec0491e18cd632af28a7cb2595`. `desktop/` is unchanged. No EU5
launch/control, playset, save or preference edit.

2026-11-08, **1.2.0 development / pending epoch 61 — candidate K, laws the game accepts** (C520–C522).
[V-EXEC] From `7982a91`, installed **`mod/rnw_exp_world_feajb6bim5`** ("ATDT candidate K (laws the game
accepts)") in the existing Windows/Proton profile: code `RNW1-08396-6JJMB-3X6KF-X0410-00813-C0X2X-P6`, the
owner's world ATDT (`rnw_exp_world_atdtnjyqkq`) with its resources rolled again, so the same land, peoples
and countries under a new world id. Its 51 generated monarchies of level 2 write cultural traditions and
slave conversion and no longer feudal de jure law or royal court customs; its 31 republics no longer write
the republican foundation; theocracies and level-1 monarchies are unchanged (Monahiton, RMP: slave
conversion, civil society). `make check` passes (3,086 Python tests, 17 optional skips, 29 native Rust
tests) and the installed-game reference check reproduces `5ded0387`. The staged installer refused any
existing target; all 911 files match the prepared mod, both libraries hold the record, and the 18 other
mod folders and 9 profile-root files are unchanged. The standard updater built and self-tested the hub
under Wine (window, native, code, shell and bridge) and installed it, retaining
`.rnw-hub-backups/1.2.0-1794167456059719272`. Candidate: `local_data/hub-updates/1.2.0-1794167408173755356/rnw_exp_hub`;
Windows wheel SHA-256: `717e19d635d630cf2bff30d80e59499f708fb117cfccd574645276fee2bd7b23`. `desktop/` is
unchanged, so the source window was not rebuilt. No EU5 launch/control, playset, save or preference edit.

2026-11-08, **1.2.0 development / pending epoch 61 — Total Chaos names and settings redraw**.
[V-EXEC] From `1e2be53`, the automatic name keeps **Total Chaos** for an untouched draw and
becomes **Custom world** after manual settings changes; naming provenance survives codes,
imports and new seeds without entering generation settings. Both windows have **Randomize
settings again**, keeping the seed. `make check` passes (3,083 Python tests, 17 optional skips,
29 native Rust tests); desktop types, 28 interface tests, five shell tests, the Linux window
build and the source/window self-tests pass. The standard updater built, self-tested under
Wine and verified the installed generator-only hub in the existing Windows/Proton profile,
retaining `.rnw-hub-backups/1.2.0-1794125024650911525`. Candidate:
`local_data/hub-updates/1.2.0-1794124971153988827/rnw_exp_hub`; Windows wheel SHA-256:
`b5b111f38a5ab3dedf35a19da75f7b460ad960788e24ee112fc0808a3059f1cd`.

The owner identified existing world **K67E** as an untouched Chaos draw (older codes have no
origin). Its library name, installed metadata and recovery receipt now say **Total Chaos K67E**;
its code is unchanged, and all 863 nonmetadata files are hash-preserved. Previous metadata and
record: ignored `local_data/chaos-naming-20261108/`. World bytes are unchanged, so this candidate
is reused. No EU5 launch/control, save or playset edit.

2026-11-08, **1.2.0 development / pending epoch 61 — responsive world switching**.
[V-EXEC] Installed the generator-only hub from `4a704dc` in the existing Windows/Proton profile.
Atlas preparation runs on a cancellable background worker; state/comparison listing reads file
metadata, and the bridge/viewer retain the four most recently used maps. The bounded replay on
13 copied library worlds and its timing scope are recorded in [the window guide](../docs/gui-design.md#9-the-tauri-window).
`make check` passes (format, lint, strict types, 3,070 Python tests with 17 optional skips, 29 native
Rust tests); the final focused suite passes all 41 bridge/library regressions, including the
additional concurrent game-change regression. Desktop types, 27 interface tests and five shell
tests pass. The source window was rebuilt with `npx tauri build --no-bundle --ci`; source and
Windows/Wine window, native, code, shell and bridge self-tests pass. The standard updater verified
and installed the hub, retaining `.rnw-hub-backups/1.2.0-1794123922216493721`. Candidate:
`local_data/hub-updates/1.2.0-1794123868987720128/rnw_exp_hub`; Windows wheel SHA-256:
`a4c47c278c154bd7e171e661698e7f1944b1a3c8c9e3c177b994ea432d4f2006`.
World bytes are unchanged, so existing candidates are reused. No EU5 launch/control, playset,
save or preference edit. The browser interaction review was unavailable (CUA host unavailable);
the mounted-viewer DOM regression and the real Python protocol replay establish their stated scope.

2026-11-08, **1.2.0 development / pending epoch 61 — substantial inland seas; small basins as lakes**.
[V-EXEC] From `d61b363`, installed **`mod/rnw_exp_world_qne7iu7ztf`** ("Inland water fix") in the
existing Windows/Proton profile, with records in both generator libraries. It is the reported failing
custom continents seed `2941179964665144373`: all 211 pixels of the former orphan are now lakes;
eight substantial closed seas (64,674–472,736 pixels, 85 zones) retain ports and inland-sea topography
without ocean currents. The independent written-map audit and normal export validators pass. All
892 installed files match the prepared candidate (881 nonmetadata files, SHA-256 `6ef512a7ac68eff8c7de63bc2b647c829a57e90f5d2297339fdcdd0e9fca2625`);
15 other mod folders and nine profile-root files are hash-preserved. `make check` passes (3,066 Python
tests, 17 optional skips; 29 Rust tests, format, lint and strict types), as do 15 installed-input tests
(two optional skips) and source window/native/code/shell/bridge self-tests. The reference export keeps
884 files and digest `7acf24cd`. The standard updater installed the generator-only hub after its
Windows/Wine self-tests, retaining `.rnw-hub-backups/1.2.0-1794121221262536123`. Candidate:
`local_data/hub-updates/1.2.0-1794121155450062438/rnw_exp_hub`; Windows wheel SHA-256:
`076c2552fac4c240658f42597222f630155a90c84d2efc784ee08eba8c86fe47`. No EU5 launch/control,
playset, save or preference edit. The [basin policy and reproduction](../docs/sea-geography.md)
distinguish this offline verification from engine loading.

2026-11-08, **1.2.0 development / pending epoch 61 — preserve the map during background progress**.
[V-EXEC] The Tauri atlas-loading effect compares world identity and language before resetting
its session. A Happy DOM regression mounts the actual viewer with a synthetic atlas, opens the
Society tab and keeps the same country card and highlight across fresh progress snapshots;
switching worlds and language still reloads. Desktop types, all 22 interface tests and five shell
tests pass; `make check` passes (3,055 Python tests, 17 optional skips; 29 native tests;
format, lint and strict types). The source window was rebuilt with `npx tauri build --no-bundle --ci`.
Source and Windows/Wine window, native, code, shell and bridge self-tests pass. The standard
updater installed the generator-only hub in the existing Windows/Proton profile and retained
its predecessor at `.rnw-hub-backups/1.2.0-1794119857578106614`. Candidate:
`local_data/hub-updates/1.2.0-1794119782357455231/rnw_exp_hub`; Windows wheel SHA-256:
`0bbae4d5d7d6b72262c08b24b6b1fedd2ef03510bf0a970f068aba15636cf767`.
World bytes are unchanged, so existing candidates are reused. No EU5 launch/control, playset,
save or preference edit.

2026-11-08, **1.2.0 development / pending epoch 61 — publish each completed queued world**.
[V-EXEC] The shared controller refreshes the library after each successful queued world,
before starting the next. A gated synthetic regression verifies publication while the next
world is still running, installation, notification and selection preservation. `make check`
passes (3,055 Python tests, 17 optional skips; 29 Rust tests; format, lint and strict types). Source and
Windows/Wine window, native, code, shell and bridge self-tests pass. The standard updater
installed the generator-only hub in the existing Windows/Proton profile, retaining the former
hub at `.rnw-hub-backups/1.2.0-1794118914264797681`. Candidate:
`local_data/hub-updates/1.2.0-1794118854086507986/rnw_exp_hub`; Windows wheel SHA-256:
`1f3eaa2474a439d92e30a441b57dd931d160bcd3690ccf317e17b8f7b7084118`.
World bytes and `desktop/` are unchanged: existing candidates are reused, with no new world
or source-window rebuild. No EU5 launch/control, playset, save or preference edit.

2026-11-08, **1.2.0 development / pending epoch 61 — candidate J, the owner's RLTM with laws, names and
the story** (C514–C517). [V-EXEC] Installed **`mod/rnw_exp_world_7qoul55qjp`** ("RLTM candidate J (laws,
names, story)") in the existing Windows/Proton profile: code `RNW1-081YN-N7GXQ-AGMC7-Y0410-00833-AG0C6-R196G-0CZX0-3W`,
the owner's world RLTM (`rnw_exp_world_rltmruw7gq`) with its resources rolled again, so the same land,
peoples and countries under a new world id, generated at `12cd63b`. Unichita (BQU) writes feudal de jure
law, royal court customs, slave conversion and cultural traditions; the world writes 128 memory-event
entries and names its formables' territories. RLTM itself, regenerated from its code at `12cd63b` into an
ignored folder, differs from the installed one only in its 22 localization files and `10_countries.txt`.
The staged installer refused any existing target. All 912 files match the prepared mod, both libraries hold
the record, and the 4 other mod folders and 9 profile-root files are unchanged. The standard updater
installed hub 1.2.0 with the generator of `12cd63b` after its Wine window, native, code, shell and bridge
self-tests and kept the former hub at `.rnw-hub-backups/1.2.0-1794115184121315550`. Windows wheel SHA-256:
`01ede982e52265f8ea9413c16835f56f9b4befff2c1a5a030351ba9025d42cf5`. The source-run Tauri window was
rebuilt (`npx tauri build --no-bundle --ci`) for the new Society and Chronicle tabs. No playset, save or
preference was edited; the agent did not launch or control EU5.

2026-11-08, **1.2.0 development / pending epoch 61 — candidate I, the D34 history** (R6 step 5).
[V-EXEC] Installed **`mod/rnw_exp_world_lk3aao5c5f`** ("History 1.2 candidate I (D34 history)") in the
existing Windows/Proton profile: code `RNW1-080J3-M4P7S-R656Y-R0410-00830-3SG46-R48Y1-G5YF8-BM`,
candidate H's code with the resources rolled again (candidate F's land, a new world id), generated at
`ba101a0` (the source of `94bf99b`: D33 classifier order and lord margin 6, unrest slope 350). The
staged installer refused any existing target. All 912 files match the prepared mod, both libraries
hold the record, and the 13 other mod folders and 9 profile-root files are unchanged. The installed-game
reference export reproduces the pending golden (884 files, `79dbf588`). Its `countries` layer: 806
countries on 7,282 land locations, 3,321 of them without an owner (a patchwork of small states with a
few larger realms). The standard updater installed hub 1.2.0 with the same generator after its Wine
window, native, code, shell and bridge self-tests and kept the former hub at
`.rnw-hub-backups/1.2.0-1794099700748274200`. Windows wheel SHA-256:
`def0c839a860b37027ae239c5bcdcf631db033f45cbd6135b8e361a88c02cfb4`. The source-run Tauri window needs
no rebuild (`desktop/` is unchanged since `e46d7a2`). No playset, save or preference was edited; the
agent did not launch or control EU5. The 24 held-out starts keep no world files, so no contact sheet
of them was drawn; the checks Q1–Q2 are diagnostics under D34.

2026-11-07, **1.2.0 development / pending epoch 61 — hub with the faster history engine**
(C506). [V-EXEC] No world was installed: the change writes no other world bytes (the reference
world reproduces `e1e4699e` with 31 threads and with one), so candidates C–H stay as they are.
The standard updater installed hub 1.2.0 with the generator of `823b662`, the source of the
renewed R6 freeze, after its Wine window, native, code, shell and bridge self-tests, and kept
the former hub at `.rnw-hub-backups/1.2.0-1794026228349261286`. Windows wheel SHA-256:
`1b0406b6e2caf04085fa2f12478db27f395191de69c66342b4576ef8730b11ab`. No playset, save or
preference was edited; the agent did not launch or control EU5.

2026-11-07, **1.2.0 development / pending epoch 61 — hub with the faster sketches and world**
(C505). [V-EXEC] No world was installed: the change writes no other world bytes (the reference
world reproduces `e1e4699e`), so candidates C–H stay as they are. The standard updater installed
hub 1.2.0 with the generator of `0545535` after its Wine window, native, code, shell and bridge
self-tests, and kept the former hub at `.rnw-hub-backups/1.2.0-1794015395777423135`. Windows wheel
SHA-256: `559859f25d283bfd92f4580cf1c0aead07c495c8deb80e7d5cdd6dfd07ccf00f`. The source-run Tauri
window needs no rebuild (its interface is unchanged). The generator's land cache now keeps four
continents, 24 sketches and four canvases; the next generation prunes older entries in the data
folder it runs from. No playset, save or preference was edited; the agent did not launch or
control EU5.

2026-11-06, **1.2.0 development / pending epoch 61 — candidate H, regions named by their peoples**
(W8 follow-up, C503). [V-EXEC] Installed **`mod/rnw_exp_world_3bzsntlyjn`** ("History 1.2 candidate H
(regions named by their peoples)") in the existing Windows/Proton profile: code
`RNW1-080J3-M4P7S-R656Y-R0410-00830-3SG46-R38Y1-G5NRC-XR`, candidate G's code with the resources rolled
again (so candidate F's land, with a new world id), generated at `e46d7a2`. Its written Russian
`region_names` calls `alaska_region` *Кехттигене* and `canada_region` *Синкачуа*. The Tauri window
was served by vite on a scratch copy of the candidate's library and driven in Russian in headless
Chromium. It labelled the regions with those names, and its card for location *Паца* reads
*Якконхна · Кехттигене* / *По правилам игры — регион «Аляска»*, as in the written files. The scratch
library was deleted. The staged installer refused any existing target. All 912 files match the
prepared mod, both libraries hold the record, and the 12 other mod folders and 9 profile-root files
are unchanged. The standard updater installed hub 1.2.0 with the generator of `e46d7a2` after its
Wine window, native, code, shell and bridge self-tests, and kept the former hub at
`.rnw-hub-backups/1.2.0-1794000273352878466`. Windows wheel SHA-256:
`bc2799e6310da9056b30d18f55b3c48104f118670c5818e92ad1ea66187e68bb`. The source-run Tauri window
(`desktop/src-tauri/target/release/random-new-world`) was rebuilt with `npx tauri build --no-bundle
--ci`. Candidates C–G stay installed. No playset, save or preference was edited; the agent did not
launch or control EU5. NOT GAME VALIDATED.

2026-11-06, **1.2.0 development / pending epoch 61 — candidate G, regions as the Americas lie**
(W8, C502: north-to-south subcontinent bands, regions by place first). [V-EXEC] Installed
**`mod/rnw_exp_world_lhlehi4i3d`** ("History 1.2 candidate G (regions as the Americas lie)") in the
existing Windows/Proton profile: code `RNW1-080J3-M4P7S-R656Y-R0410-00830-3SG46-R28Y1-G56S2-30`, made
from candidate F's code with the resources rolled again, so it has F's land and a new world id. It was
generated at `74b936b`. Its atlas puts Alaska in the north-west, Canada in the north-east, the West
Coast in the west and the East Coast in the east, with Meso- and Central America at the south of
North America, Colombia at the north of South America, La Plata at its south and Brazil on the
eastern island. In F, Central America lay beside Alaska and Colombia on that island. The staged
installer refused any existing target. All 912 files match the prepared mod, both libraries hold the
record, and the 11 other mod folders and 9 profile-root files are unchanged. The standard updater
installed hub 1.2.0 with the generator of `74b936b` after its Wine window, native, code, shell and
bridge self-tests, and kept the former hub at `.rnw-hub-backups/1.2.0-1793996994885394956`. Windows
wheel SHA-256: `3b5b87000e1bc73a2a611a89a9c3294d79b671f30e43bdd48807ea2b2550b972`. Candidates C–F stay
installed. No playset, save or preference was edited; the agent did not launch or control EU5. NOT
GAME VALIDATED.

2026-11-06, **1.2.0 development / pending epoch 61 — candidate F, frontier everywhere** (W7, C501:
`settle_the_frontier_advance` rebound to the whole New World). [V-EXEC] Installed
**`mod/rnw_exp_world_7frcq3x5oe`** ("History 1.2 candidate F (frontier everywhere)") in the existing
Windows/Proton profile: code `RNW1-080J3-M4P7S-R656Y-R040G-00830-3SG46-R18Y1-G4YZT-ZW`, the settings of
candidate E with a new seed, generated at `b1328b4`. Its written gate names `continent:america`, so all
193 of its American land countries qualify (72 would not under the vanilla regions). Candidate E's own
code regenerated at `b1328b4` (scratch, not installed: same id) differs from the installed E only by
`in_game/common/advances/3_cabinet_actions_unlocks.txt` outside `.metadata`. The staged installer
refused any existing target; 912 files match the prepared mod, both libraries hold the record, and all
10 other mod folders and 9 profile-root files are unchanged. The standard updater installed hub 1.2.0
with the generator of `b1328b4` after its Wine window, native, code, shell and bridge self-tests,
retaining the former hub at `.rnw-hub-backups/1.2.0-1793991294438766010`; Windows wheel SHA-256
`216cc0f7948814bba6c9c6f18449bd3d27aab3bf086a3ce1d968f3bf23e9ec26`. Candidates C, D and E stay
installed. No playset, save or preference edit; no EU5 launch or control by the agent. NOT GAME VALIDATED.

2026-11-06, **1.2.0 development / pending epoch 61 — candidate E, the game's measure** (plan D31:
historical opinions on the scale of their vanilla analogues, the game's river sizes in development, and
a window that shows what the game shows). [V-EXEC] Installed **`mod/rnw_exp_world_isank4awvu`**
("History 1.2 candidate E (the game's measure)") in the existing Windows/Proton profile: code
`RNW1-080KK-CJE30-JD57E-3040G-00830-3SG46-R18Y1-G5KER-2M`, the settings of candidate D with a new seed,
generated at `760c965` (the later commits change no world byte). The staged installer refused any
existing target; 913 files match the prepared mod, both libraries hold the record, and all 9 other mod
folders and 9 profile-root files are unchanged. The standard updater installed hub 1.2.0 with the
generator of `e60b77e` after its Wine window, native, code, shell and bridge self-tests, retaining the
former hub at `.rnw-hub-backups/1.2.0-1793954729662799455`; Windows wheel SHA-256
`03b93af98275afb93c3066356734255e4b053fe9decf73891cb28700f75a7005`. The source-run Tauri window was
rebuilt (`npx tauri build --no-bundle --ci`). Candidates C and D stay installed. No playset, save or
preference edit; no EU5 launch or control by the agent. NOT GAME VALIDATED.

2026-11-06, **1.2.0 development / pending epoch 61 — goals candidate D** (all of D29: N6–N9 and every
item of the plan's §22.4: adapted vanilla chains, naming choices, the fantasy layer, missions; keys
handed out by the key space). [V-EXEC] Installed **`mod/rnw_exp_world_3ccciukst2`** ("History 1.2
candidate D (goals, complete)") in the existing Windows/Proton profile: code
`RNW1-080GY-H0SM8-KPN19-P040G-00830-3SG46-R18Y1-G5YHM-DM`, the settings of candidate B with a new seed,
generated at `332c182`. It is the first candidate in which every content family is present, with no
recorded absence: 10 region realms, 4 restorations, a great league, the empire and all four
continental goals (two oceans among them), every story family including the declining centre, the
confederation council and the senior partner, and 108 memory events. All its RNW event, mission,
formable and geography scripts parse. The staged installer refused any existing target; 911 files
match the prepared mod, both libraries hold the record, and all 8 other mod folders and 9
profile-root files are unchanged. No playset, save or preference edit; no EU5 launch or control by the
agent. The standard updater installed hub 1.2.0 with this generator after its Wine window, native,
code, shell and bridge self-tests, retaining the former hub at
`.rnw-hub-backups/1.2.0-1793946916723989738`; Windows wheel SHA-256
`18080ff7ebdcac4df1fcb3a392c685a7368160c33b9df0adb9d37a779c39515c`. Candidate C (`anrfpxbsw3`) stays
installed. NOT GAME VALIDATED.

2026-11-06, **1.2.0 development / pending epoch 61 — goals candidate C** (D29, N6–N9: formable goals,
restorations, AI goals, events of the recorded past, family reforms). [V-EXEC] Installed
**`mod/rnw_exp_world_anrfpxbsw3`** ("History 1.2 candidate C (goals)") in the existing Windows/Proton
profile: code `RNW1-080QY-J4QP6-8R9H9-1040G-00830-3SG46-R18Y1-G5RZH-JR`, the settings of candidate B
(`27gtz46qpq`) with a new seed, generated at `d598f53`. It writes 9 region realms, the fantasy empire
of the continent, 3 restorations (5 fallen realms passed with their reasons), 2 nations of colonial
shores, unions, leagues, confederations and commonwealths, AI goals for every pursued formable and 110
memory events (61 lost lands, 24 kin, 19 old pacts, 6 heirs). The staged installer refused any existing
target; 907 files match the prepared mod, both libraries hold the record, and all 7 other mod folders and
9 profile-root files are unchanged. No playset, save or preference edit; no EU5 launch or control by the
agent. The standard updater installed hub 1.2.0 with the D29 generator after its Wine window, native,
code, shell and bridge self-tests, retaining the former hub at `.rnw-hub-backups/1.2.0-1793936328845191954`;
Windows wheel SHA-256 `c3bfdf26d330b83003461d97d37df4278a8f8f7b33b8ced09f186139fecba192`. NOT GAME
VALIDATED: the engine loading of the formables, the cores' casus belli, the reforms, the AI entries and
the events is for the R6 sitting.

2026-11-05, **1.2.0 development / pending epoch 61 — history candidate B** (naming and societal values).
[V-EXEC] Installed **`mod/rnw_exp_world_27gtz46qpq`** ("History 1.2 candidate B") in the existing
Windows/Proton profile: code `RNW1-080NJ-Q174Z-YVDXZ-C040G-00830-3SG46-R18Y1-G5YG2-B4`, the settings of
`frnstcvz2w` with a new seed (a world's id is a hash of its code and the build, so the same world
could not take a new folder). It is the first world whose archive keeps each country's societal values and
whose chronicle names a society that is a country by its map name. The staged installer refused any
existing target; 900 files match the prepared mod, both libraries hold the record, and all 6 other mod
folders and 9 profile-root files are unchanged. No playset, save or preference edit; no EU5 launch or
control by the agent. Checked against its written files for all 740 countries: government types,
technology levels, 59 vassal, 19 guarantee, 14 alliance and 24 rival pairs, 1,116 opinions, country
names and the seven written societal values per country all equal the archive. NOT GAME VALIDATED.
The hub (1.2.0, installed above) predates the window and presenter changes of this day.

2026-11-05, **1.2.0 development / pending epoch 61 — the audited history redesign** (R1–R6 step 1,
claim C492). [V-EXEC] Installed **`mod/rnw_exp_world_frnstcvz2w`** in the existing Windows/Proton
profile: code `RNW1-080KN-HKXKK-XB4AA-9040G-00830-3SG46-R18Y1-G5VR1-BG`, the land and peoples of the
latest installed world, now with the 1.2.0 history. The staged installer refused any existing target;
902 files (873 outside `.metadata`) match the prepared mod, both libraries hold the record, and all
5 other mod folders and 9 profile-root files are unchanged. No playset, save or preference edit; no
EU5 launch or control by the agent. Its history (60 rounds, 31,310 events): the great empire seeded
and realized (30 locations), regional powers 7 of 8, paramount 1 of 4, no league, confederation or
sacred centre was seeded. The generator marks it NOT GAME VALIDATED; the engine's load of the 1.2.0
history content has not been observed, and the held-out set (1005–1008) has not been run.

The source/native and Windows/Wine window/native/code and shell/bridge self-tests pass. The standard
updater installed the **3,530-file** generator-only hub 1.2.0, retaining the former hub at
`.rnw-hub-backups/1.1.0-1793910579640108258`. Candidate: ignored
`local_data/hub-updates/1.2.0-1793910528679676286/rnw_exp_hub`; Windows wheel SHA-256
`237ac7049194da4f27c1182131b11f8cc97aed33f274cefe0f4d728087862d46`. Unpublished 1.2.0 / pending
epoch 61.

2026-11-02, **physical strait throats and shortest trajectories on XNKG** (C467). [V-EXEC]
Installed **RNW: XNKG — narrow straits**, `mod/rnw_exp_world_akhvvjfa6f`, code
`RNW1-080KN-HKXKK-XB4AA-9040G-00850-3SG42-1N15W-1P0A7-GC160-FGW`, in the game and both libraries.
All 898 files match the candidate; 17 existing mod folders and nine profile-root files are preserved.
Its resolved settings and rolls equal original XNKG's, with unchanged defaults explicitly encoded
for a separate identity. Comparing all nonmetadata files with original XNKG finds only
`adjacencies.csv` changed. Its 11 sections exactly match an independent reconstruction from the
written location raster; the rejected candidate had 61. The Locsamsol line is a short diagonal,
the Moana/Wahilaki parallel pair and same-shore 8-pixel shortcut are absent. The full export reports
zero split cells, unreachable or cut-off generated seas, unported land and lost Old World contacts.
869 nonmetadata files, digest `4b19f0bc28d86119509153398212544689eade4e46c6896303e0694586138cb9`.

`uv sync --locked --group dev && make check` passes (2,449 Python tests, 15 optional skips;
strict types, format/lint and 23 Rust tests). The pending epoch-60 reference has two crossings,
868 files and digest `7171c89a5b179fac1fd75adae917961cbd85fa9479533031aa9a6b2bb9bf0181`,
predicted from the previous reference's written map and independently reproduced by a full fresh
installed-game export (one pass). The final long-channel duplicate regression leaves both verified
worlds' crossing bytes identical. Frozen epoch 59 is untouched. EU5 1.4.6 / build 26300913;
RNW 1.1.0 development. The final generator wheel is rebuilt with unchanged GUI/runtime binaries,
passes the Windows/Wine window/native/code and shell/bridge self-tests, and is installed by the
standard updater. Backup: `.rnw-hub-backups/1.1.0-1793577386521788430`; candidate
`local_data/strait-crossings-v2/hub-final/rnw_exp_hub`, wheel SHA-256
`438995a5545f0e61d67a2d4ff59b526fbe7e359f30b3e7b9ce74c5fd5960ee3a`.
Evidence: ignored `local_data/strait-crossings-v2/`. No agent EU5 launch/control or new engine
rendering observation; the owner's screenshots establish the preceding candidate's defects.

2026-11-02, **natural strait crossings on XNKG** (C466; placement rejected, superseded by C467).
[V-EXEC] Installed
**RNW: XNKG — strait crossings**, `mod/rnw_exp_world_a56qhjysy5`, code
`RNW1-080KN-HKXKK-XB4AA-9040G-00840-3SG42-1N3C0-MF0R2-DJ5QE`, with records in both the native
and Proton libraries. Its resolved settings, seeds and rolls equal XNKG's; an explicitly encoded
unchanged location spacing gives the candidate a separate identity. All 898 installed files match
the candidate. A comparison of every nonmetadata file with installed XNKG finds only
`in_game/map_data/adjacencies.csv` changed: all five former generated crossings remain, with 61
now written, including all three screenshot throats (17, 1 and 8 sea pixels). The other 15 mod
folders and nine profile-root files are unchanged. Output: 869 nonmetadata files, SHA-256
`faf816295c6c88d1514ab49cd124ec306842637289759f42aa5919db2bf7a979`; no split cells, unreachable
generated seas, cut-off seas, unported land or lost Old World contacts. EU5 1.4.6 / build 26300913;
RNW 1.1.0 development / pending epoch 60. The pending reference is refreshed to 868 files,
17 crossings, digest `7671b6f8…aaa58`, independently reproduced by the opt-in installed-game
reference test (one pass); epoch 59 is untouched.

Project format/lint (excluding other `.claude` checkouts), strict types, 2,437 Python tests
(15 optional skips), 23 Rust tests and the 13 installed-game read-only checks (two opt-in skips)
pass. The updated hub passed its Windows/Wine generator and window-shell self-tests. Its first
installation correctly stopped while EU5 was open; after the owner closed it, the standard updater
installed the prepared hub, retaining the previous copy at
`.rnw-hub-backups/1.1.0-1793574736007089025`. Candidate:
`local_data/hub-updates/1.1.0-1793574546523945747/rnw_exp_hub`; Windows wheel SHA-256
`35e0632260b0059a77a2ea63561e659f264bc414ae985ef78826224c156e91f9`.
Evidence: ignored `local_data/strait-crossings/`. No agent EU5 launch/control or observation of
engine rendering of the new crossings.

2026-11-01, **The Wall's width inside the land share**. [V-EXEC] Installed **RNW: The Wall NOVX** in new
`mod/rnw_exp_world_novxisa5pj`, the owner's J4VJ land (wall, seed 14046991261471717063, land 159‰,
position 100%, irregularity 100%) with the width raised from its 14% to 30%, code
`RNW1-083C5-W7G43-7GKDP-7040G-00840-2FG2G-NC091-YG1T4-X03NC-V6J`. EU5 1.4.6 / build 26300913; 1.1.0
development / pending epoch 60. 877 files in the mod folder, 18 existing world folders left in place.
Of the 894 manifest entries 847 match the installed bytes; the other 47 are what the application's
"show the New World" setting (on) withholds (selection cover, shaders, GUI), library-only files and the
revealed thumbnail. 27,593 locations; no split generated cells, unreachable generated seas, unported
land, cut-off seas or lost Old World contacts. A full export at the widest width, 44% (seed 1000), also
passes every invariant with 29,257 locations. The Wall is counted inside the land share, so a wide one
leaves few continents beside it ([terrain](../docs/terrain-biomes.md#the-wall)). Full Python checks
pass (2,414 tests, 15 optional skips; strict types, lint and formatting of the project's paths);
no native code changed. EU5 was running and was not launched or controlled; the hub was **not**
updated, because its updater stops while the game is open. Evidence: ignored `local_data/wall-width/`.

2026-11-01, **issue #7 native identity cores** (C459). [V-EXEC] Installed
**Native identity cores · 7007** in new `mod/rnw_exp_world_54bascq2vu`, code
`RNW1-081G0-00000-0006T-Z040G-00860-2AG63-YG1W8-8G3GH-149XR-08TX0-3G7VX-9`,
with records in both the native and Proton libraries. EU5 1.4.6 / build 26300913;
1.1.0 development / pending epoch 60. All 879 installed files match the prepared candidate;
868 nonmetadata files have SHA-256
`c6e0482fba56c79c482acaac00e8fe4f8810c868c40bf23fe132c3961eff163e`.
All 312 landed countries meet the existing 122‰/338-milli peasant floors (observed minima
129‰/1,391 milli), including five great empires of 70–88 locations. No split generated cells,
unreachable generated seas, unported land or lost Old World contacts. All 18 existing mod
directories and nine profile-root files were verified unchanged by the world installer.

The 1.1.0 hub passed its packaged Windows/Wine generator and window-shell self-tests and
was installed after the owner closed EU5. The first install attempt correctly stopped while
the game was open. The former hub is retained at
`.rnw-hub-backups/1.1.0-1793546784562452780`; candidate
`local_data/hub-updates/1.1.0-1793546393236476626/rnw_exp_hub`, wheel SHA-256
`6a4d976928736d4400edb2d1ee940788dd45dd67c73d43dc4e34d11a9303f0d8`.
Full checks pass (2,396 Python tests, 15 optional skips; 23 native Rust tests), as does the
read-only installed-game suite (13 tests, two opt-in skips). The refreshed pending epoch-60
reference has 870 files, digest `38aead72…9d02`, independently reproduced by the opt-in
installed-game reference test (one pass). The frozen epoch-59 reference is untouched.
Evidence: ignored `local_data/identity-core/`. No agent launch/control of EU5 or gameplay
validation; existing saves, settings and playsets are preserved.

2026-11-01, **issue #6 peasant population mix**. [V-EXEC] Installed code
`RNW1-080G0-00001-WC7Z4-T040G-00819-2G0D9-2XJC` (continents, seed 2026110106,
peasant peak 80%) in new `mod/rnw_exp_world_tsliolqa56`, with the matching local library
bundle under `~/.local/share/random-new-world/generated/`. The installed EU5 build is
1.4.6 / 26300913; the audited 1.4.5 map inputs remain compatible. Full export produced
867 files, SHA-256 `2c462ee02ad0b7aa1126f6083b72bc5c376107ce928be09f8037de0cab410264`.
The report records 6,609 inhabited locations, 44,878,394 milli-pops, and 10,136,818
milli-peasants. All 204 landed countries have peasants; the lowest serialized country
share is 277‰ (required minimum 122‰), and its least peasant count is 515 milli
(required minimum 338). EU5 was not launched; this is export evidence, not gameplay
validation. The 1.1.0 hub was rebuilt from this checkout, passed its Windows/Wine
generator and window-shell self-tests, and was installed as `mod/rnw_exp_hub` (3,478
files). The updater's EU5 process check passed. Its previous copy is retained at
`.rnw-hub-backups/1.1.0-1793544888926119831`; wheel SHA-256
`de4bb11a98df63cc9434c5cf17404e594e8fc5bee4ab7cec4df05ffe8d5ee657`. Candidate:
`local_data/hub-updates/1.1.0-1793544825184063225/rnw_exp_hub`.

2026-11-01, **issue #5 state-land target UI** (C457). [V-EXEC] Rebuilt the 1.1.0 hub from
this checkout, passed the Windows/Wine generator and window-shell self-tests, and installed
it as `mod/rnw_exp_hub` in the normal Proton profile. The installed hub has 3,478 files;
its previous 3,478-file copy is retained at
`.rnw-hub-backups/1.1.0-1793543572584125661`. Wheel SHA-256
`fc01a21b91ccd931e7a6bf3a969f64354021c96e3521a9abd82bf2a8cea528a6`. No EU5 process was
running and the game was not launched or controlled. No world mod was installed: the society
algorithm is unchanged for a resolved settings document, and the installed build 26300913
differs from the task's 26211608 reference.

2026-11-01, **thin zone remainders, on the land of the owner's The Wall J4VJ** (C456). [V-EXEC] The owner
asked whether the right thing had been fixed, because the screenshots were of J4VJ and the earlier candidates
were of QU3N. The J4VJ files in the profile (`rnw_exp_world_j4vjupn3zo`, left in place) indicate that the narrow
Pacific South location is `pacific_south_current2`, a zone of the game that the canvas trimmed to a needle (an
inference from the owner's description; see [sea geography](../docs/sea-geography.md)); the canvas now takes
such remainders. Installed
**`mod/rnw_exp_world_jslqa5uqtx`**, the land and seas of J4VJ (wall, seed 14046991261471717063) with the peoples
rolled once so that its id differs from the installed J4VJ; code
`RNW1-083C5-W7G43-7GKDP-7040G-00850-2FG27-018A6-02GZ8-0X2EG-1YXV3-T0`. Its 866 nonmetadata files have SHA-256
`06f1512a…1e2a`; 868 of the 894 manifest entries match the installed bytes (26 are selection-cover and
library-only files). 349 deep lanes, 238 with a current; zero split cells, unreachable generated seas, lost Old
World contacts, cut-off seas or land cells without port access. `pacific_south_current2` and
`atlantic_equatorial_countercurrent18` are no longer defined. Records are in the native library and the Proton
`AppData/Local/RandomNewWorld` library. Earlier candidates of the same day, including `7uwam7i5jh`, are
superseded and kept. Existing worlds, saves, settings and playsets were preserved; EU5 was not launched or
controlled.

The 1.1.0 hub was rebuilt, passed its Windows/Wine generator and window-shell self-tests and was installed over
its previous copy, retained at `.rnw-hub-backups/1.1.0-1793541873707636343` (wheel SHA-256
`7ad7465105ce1c62b351e57f36679041f3bc3d7104c3f80f83237041b35cff22`). The pending epoch-60 reference world is now a
new land of the same settings (`RNW1-081G0-00000-0KAA7-E040G-…-34JQ8-1`): the earlier land left its Caribbean
region one coastal sea cell away from the Old World boundary and failed its identity check as soon as the sea
cells changed. On build 26300913 the reference has 870 files and digest `45b91242…ea38`, reproduced by the
installed-game suite (13 passed, 2 opt-in skips) and `RNW_REPRODUCE=1`; continents 1000, archipelago 42, The
Wall 9 and islands 7 export with every sea invariant. Full Python checks pass (2,377 tests, 15 optional skips;
strict types, lint and formatting). Evidence: ignored `local_data/currents-20261101/`.

2026-11-01, **ocean currents as clear courses, and sliver sea locations** (C456). [V-EXEC] Installed three
worlds in the normal Proton profile, each the land of the owner's world QU3N (continents, seed
12037730821817090414) with the peoples rolled so that its id differs from the installed QU3N
(`rnw_exp_world_qu3nhnzsl6`, left in place). **`mod/rnw_exp_world_7uwam7i5jh`** (peoples roll 3, code
`RNW1-080TE-3MWCX-G2VGB-E040G-00813-G1ZGY-PF`) is the current one: 869 nonmetadata files,
SHA-256 `d966ed39…346ad2`; all 871 manifest entries that the reveal setting does not withhold match the
installed bytes (26 are selection-cover and library-only files). It has 248 lanes (deep ocean), 182 of
which carry a current. The earlier two, `rnw_exp_world_7224ct35fl` (roll 1: only continuations of the
game's currents) and `rnw_exp_world_lademjafjb` (roll 2: before the shallow-strip, wide-stretch and sliver
changes), are superseded and kept for comparison. The export reports zero split cells, unreachable generated
seas, lost Old World contacts or land cells without port access. Records are in the native library and the
Proton `AppData/Local/RandomNewWorld` library. Existing worlds, saves, settings and playsets were preserved;
EU5 was not launched or controlled. The owner's land cache (four entries) was cleared because it holds cells.

The verified 1.1.0 hub (3,478 files) was rebuilt with the final code, passed its Windows/Wine generator and
window-shell self-tests and was installed as `mod/rnw_exp_hub`; its previous copy is retained at
`.rnw-hub-backups/1.1.0-1793508902672489194`. Wheel SHA-256
`a069243e53757eb92d019b539b59ea57ef1f6bb1c8cf759287bf069f817de14c`. The pending epoch-60 reference on build
26300913 has 871 files and digest `c1a8abf0…6516f`, reproduced by the installed-game suite (14 passed, 1 opt-in
skip). Full Python checks pass (2,375 tests, 15 optional skips; strict types, lint and formatting). Evidence:
ignored `local_data/currents-20261101/`.

2026-11-01, **issue #9 colonial overseas border correction** (C455). [V-EXEC]
Installed a new continents/1001 world with ocean expansion off, code
`RNW1-080G0-00000-0000Z-9040G-00813-R03EY-AY`, at
`mod/rnw_exp_world_3qinptckwg` in the normal Proton profile. The 866
nonmetadata files have SHA-256 `34bb82e2…ba680d`; all 866 match the export
manifest. The full installed 16384 × 8192 map has eight raw and zero passable
America–Old World contacts. World checks report zero split cells, unreachable
generated seas, lost Old World contacts or land cells without port access.
Existing worlds, saves, settings and playsets were preserved; EU5 was not
launched or controlled. The verified 1.1.0 hub (3,478 files) was rebuilt and
self-tested under Wine, then updated in place; its previous copy is retained at
`.rnw-hub-backups/1.1.0-1793491133243031038`. Wheel SHA-256
`dbec4f0446d9531ee58e82de5272ad017bdba233fba1d3090a8ec2e0ca8890f6`.
The pending epoch-60 reference on build 26300913 has 871 files and digest
`da3ca2c0…26acf3`, with zero passable America–Old World contacts. Local
candidate and reference reports are in `local_data/issue9-candidate/` and
`local_data/issue9-reference/`.

2026-10-31, **1.1.0 development — polar map edges** (C454). [V-EXEC] Installed a new
continents world, seed 20261031, code `RNW1-040G0-00000-0KAA5-7040G-0053W-GG0`, at
`mod/rnw_exp_world_wqouzjuybf` in the normal Proton profile. Its 870 nonmetadata
output files have SHA-256 `6943b6ac…2d420c89`; the exporter reports zero split
generated cells, unreachable generated seas, land cells without port access or
lost Old World contacts. Of 872 manifest entries for the mod, 851 match installed
bytes; the app's reveal setting omits 20 cover-only files and changes the metadata
thumbnail. The installed candidate has one generated polar-edge land location,
an impassable mountain of 60,190 pixels touching 249 edge pixels. Earlier worlds,
playsets and saves were preserved; EU5 was not launched or controlled.

The pending epoch-60 reference on the installed EU5 1.4.6 / build 26300913
has 871 nonmetadata files / `03d0877d…194aa` and the recorded map fingerprint.
The current hub passed its Windows/Wine generator and window-shell self-tests and
was installed as `mod/rnw_exp_hub` (3,478 files); its previous copy is retained at
`.rnw-hub-backups/1.1.0-1793486745699007681`. Wheel SHA-256
`b8921da10101c10d017492839e86af394408dead7b4c966b72d94703d6d94498`.
Full checks passed (2,360 Python tests, 15 optional skips; 23 Rust tests; strict
types, lint and formatting). Local reports are in `local_data/polar-edge-20261031/`.

2026-10-31, **1.1.0 development — generation status and ETA**. [V-EXEC] The inspector now
shows the general generation/cancellation status and percentage; stage names remain in the main
list. ETA uses the remaining parallel dependency path, a stable deadline, current reference
costs and a bounded local history of successful comparable runs. The estimate is shared by both
windows and covers the current world in a queue. Full checks pass (2,315 Python tests, 15 optional
skips; 23 native Rust tests; strict types, lint and formatting), as do `make desktop` (15 frontend
and 5 shell tests) and native/Wine offscreen self-tests. The source window is rebuilt. The recorded
trace replay and its limits are in [window design](../docs/gui-design.md#9-the-tauri-window).

Installed the verified hub from `local_data/eta-ui/rnw_exp_hub` with all **3,472 files** matching;
the previous hub is retained at `.rnw-hub-backups/1.1.0-1793457561302695189` in the same
Windows/Proton profile. Wheel SHA-256 `3303611bf5d5891cb346fc046fdca9f58b016e214a645f2ee0e067981bfa126e`;
window SHA-256 `1bdd5b915b598bd548807f001ba9b5c2fb0864832b3ac33b8e02b00fa9183050`.
No world bytes change: reuse **Climate-consistent · 1001**, `rnw_exp_world_5devvifcrz`.
The updater's EU5 process check passed. No game launch, playset, save or preference edit.
Unpublished 1.1.0 / pending epoch 60 unchanged. Evidence: ignored `local_data/eta-ui/installation.json`
and self-test/build logs; full checks in `local_data/eta-check.log` and
`local_data/eta-desktop-verified.log`.

2026-10-31, **1.1.0 development — vegetation consistent with its climate** (C452, issue #4). [V-EXEC] The
biome classifier now smooths joint (climate, vegetation) votes and picks a cell's vegetation among the pairs
of its own climate, so no cell carries a pair outside the Old World calibration (3-14 per world before; no
climate changes; 3-4 % of cells change vegetation, nearly all on climate borders). Full checks pass (2,302
Python tests, 15 optional skips; 23 Rust tests; strict types, lint and formatting clean). The pending
epoch-60 reference world is refreshed to 866 files / `3ac94a79…b1fb`, reproduced by the installed-game suite
and its layer-reroll check; full exports of six presets (archipelago 42, islands 7, small continents 42,
wall 9, the supercontinent reference and the continents candidate) pass every invariant.

Installed new candidate `rnw_exp_world_5devvifcrz` (**Climate-consistent · 1001**, continents, seed 1001
with precious deposits at 99.6 % only to give it an identity of its own, code
`RNW1-080G0-00000-0000Z-9040G-00811-ZJ0E8-KF3C`; coasts, lakes and relief equal those of **Vanilla relief ·
1001**) in the same Windows/Proton profile, with records in both libraries. All 897 installed files match;
866 nonmetadata files have SHA-256 `29f9d448dfa5e037f43fd7343a2e55dd3f369d12605a7c650228e221ed9712c4`. The
earlier candidates are left in place. All sixteen existing mod directories and nine profile-root files are
preserved. No playset, save or preference edit by the agent, no EU5 launch/control.

The verified, self-tested hub is installed with the former hub retained at
`.rnw-hub-backups/1.1.0-1793455916109750848` (isolated Wine self-test of the window, native kernels, world
codes and window shell; 3468 files in `rnw_exp_hub`). Candidate:
`local_data/hub-updates/1.1.0-1793455853224152320/rnw_exp_hub`; wheel SHA-256
`e3e1f4ba900744f3de3c8ee470f8cdb36478a04b9aa85323150266ab8e8f22bf`. Unpublished 1.1.0 / pending epoch 60;
existing worlds are untouched. Evidence: ignored `local_data/biomes-110/`.

2026-10-31, **1.1.0 development — mountains with vanilla's relief** (C451). [V-GAME + V-EXEC] The owner's
in-game screenshots showed the generated mountains flat beside vanilla's; the loaded world's files
confirmed that their relief was that of vanilla's hills, because the benchmark had left out vanilla's
3,706 additive mountain stamps. The stamps are now placed at vanilla's density and sizes, added as the
game adds them, and the relief is retuned against vanilla with its stamps by height class. Full checks
pass (2,282 Python tests, 15 optional skips; 23 Rust tests; strict types, lint and formatting clean). The
pending epoch-60 reference world is refreshed to 866 files / \`eb1c9a23…89\`, reproduced by the
installed-game suite and its layer-reroll check; full exports of six presets pass every invariant (fresh
land cache).

Installed new candidate \`rnw_exp_world_lfizm3z72e\` (**Vanilla relief · 1001**, continents, seed 1001
with precious deposits at 99.7 % only to give it an identity of its own, code
\`RNW1-080G0-00000-0000Z-9040G-00811-ZJGEB-HP3G\`; coasts and lakes equal those of **Natural lakes · 1001**)
in the same Windows/Proton profile, with records in both libraries. All 897 installed files match; 866
nonmetadata files have SHA-256 \`f561a227cf020c18226b25733c47f8d5227ed5cb3932d7cae5cebf25873e4bec\`. The
earlier candidates are left in place. All fifteen existing mod directories and nine profile-root files are
preserved. The playset "RNW" still enables the earlier world \`rnw_exp_world_oxwlg445jz\`; no playset, save
or preference edit by the agent, no EU5 launch/control.

The verified, self-tested hub is installed with the former hub retained at
\`.rnw-hub-backups/1.1.0-1793405945281628151\` (isolated Wine self-test of the window, native kernels, world
codes and window shell; 3468 files in \`rnw_exp_hub\`). Candidate:
\`local_data/hub-updates/1.1.0-1793405884220793675/rnw_exp_hub\`; wheel SHA-256
\`8ef6938ba1abbac19b3bcaa04d23bdeb8509f35b068f1b51a7d127c823e2c5db\`. Unpublished 1.1.0 / pending epoch 60;
existing worlds are untouched. Evidence: ignored \`local_data/relief-110/\`.

2026-10-30, **1.1.0 development — fine grain and lake cones** (C450). [V-EXEC] The terrain's detail
noise follows the installed heightmaps' roughness from 64 down to 4 decal pixels (native kernel
parameters, equal to its NumPy reference), and the relief counts lakes as land for its distance to the
sea, so lakes no longer stand in cones of ground. Full checks pass (2,282 Python tests, 15 optional
skips; 23 Rust tests; strict types, lint and formatting clean). The pending epoch-60 reference world
is refreshed to 867 files / `0ac9e45b…a8`, reproduced by the installed-game suite and its layer-reroll
check; full exports of six presets pass every invariant (fresh land cache).

Installed new candidate `rnw_exp_world_oxwlg445jz` (**Grain and lakes · 1001**, continents, seed 1001
with precious deposits at 99.8 % only to give it an identity of its own, code
`RNW1-080G0-00000-0000Z-9040G-00811-ZK0FH-9A28`; coasts and lakes equal those of **Natural lakes ·
1001**) in the same Windows/Proton profile, with records in both libraries. All 897 installed files
match; 866 nonmetadata files have SHA-256
`a037ae7ee65b78c046d97f3050f234fc39e14f16c25a23da9a16abfebcc10de9`. The earlier candidates are left in
place. All fourteen existing mod directories and nine profile-root files are preserved. No playset,
save or preference edit; no EU5 launch/control by the agent.

The verified, self-tested hub is installed with the former hub retained at
`.rnw-hub-backups/1.1.0-1793400314955403666` (isolated Wine self-test of the window, native kernels,
world codes and window shell; 3468 files in `rnw_exp_hub`). Candidate:
`local_data/hub-updates/1.1.0-1793400230982266893/rnw_exp_hub`; wheel SHA-256
`3f32f0398809a12f80681ff44cce709466d06b508647d2655608ff086d67eed9`. Unpublished 1.1.0 / pending epoch 60;
existing worlds are untouched. Evidence: ignored `local_data/grain-110/`.

2026-10-30, **1.1.0 development — mountains and hills** (C449). [V-EXEC] Relief chains of one width
with massifs of varied height, ridged crests and hill country; the installed mountain stamps turned
along each range, sized and strengthened by height, with their material layers. Full checks pass
(2,279 Python tests, 15 optional skips; strict types and lint clean; Rust untouched). The pending
epoch-60 reference world is refreshed to 867 files / `4cf2b8bd…2a`, reproduced by the installed-game
suite and its layer-reroll check; full exports of six presets (continents 1001, wall 9, archipelago
42, supercontinent 42, islands 7, small continents 42) pass every invariant.

Installed new candidate `rnw_exp_world_wkjnw4er3y` (**Mountain ranges · 1001**, continents, seed
1001 with precious deposits at 99.9 % only to give it an identity of its own, code
`RNW1-080G0-00000-0000Z-9040G-00811-ZKGFM-NJAG`; coasts, lakes and relief inputs equal those of
**Natural lakes · 1001**) in the same Windows/Proton profile, with records in both libraries. All
896 installed files match; 865 nonmetadata files have SHA-256
`67d305fd59834ea274833919aa6257b84eba2b9d8140dc8f68c3d1591eea2b07`. The earlier candidates are left in place. All
thirteen existing mod directories and nine profile-root files are preserved. No playset, save or
preference edit; no EU5 launch/control by the agent (the installer waited until the owner had closed
the game).

The verified, self-tested hub is installed with the former hub retained at
`.rnw-hub-backups/1.1.0-1793396212639764219` (isolated Wine self-test of the window, native kernels,
world codes and window shell; 3,468 files now in `rnw_exp_hub`). Candidate:
`local_data/hub-updates/1.1.0-1793396134401021804/rnw_exp_hub`; wheel SHA-256
`6945bd693952f2134a384d4a9f26f574e4526a1b9fa20a65c2271857d8510580`. Unpublished 1.1.0 /
pending epoch 60; existing worlds are untouched. Evidence: ignored `local_data/mountains-110/`.

2026-10-30, **generator hub 1.0.0, classic window drawing the new maps**: updated
`mod/rnw_exp_hub` with `update_local_hub` from the working tree in which the classic Qt window
(the Proton fallback) draws the maps as the Tauri window does. The updater verified current
sources (now `.json` too), ran the isolated Wine self-test (both windows) and verified all
**3,460** installed files; its EU5 process check passed at installation, after the game's logs
had last been written. Under Wine, the installed hub's Python drew the classic maps offscreen
from a library copy: about one second per lens. The previous hub is retained at
`.rnw-hub-backups/1.0.0-1793355880481098759`. No EU5 launch, world mod, save, playset or
setting change by the agent. [V-EXEC]

2026-10-30, **generator hub 1.0.0 with the Tauri window**, C444: updated `mod/rnw_exp_hub`
with `update_local_hub` from the working tree that makes the Tauri window the generator's
window (classic Qt window as fallback). The hub now holds `generator/window/random-new-world.exe`
and its WebView2 loader beside the unchanged launcher; the updater verified current sources,
ran the isolated Wine self-test (classic window, native kernels and world codes; window shell
and bridge) and verified all **3,457** installed files. EU5's Proton prefix has no WebView2,
so launching the hub through Proton opens the classic window by itself. The previous hub
(3,272 files) is retained at `.rnw-hub-backups/1.0.0-1793353704689297103` under the same
normal profile. No EU5 launch, world mod, save, playset or setting change. [V-EXEC]

2026-10-28, **RNW 1.0.0 / epoch 59 release candidate**, C431: installed
**RNW: RNW 1.0.0 candidate** in the new `mod/rnw_exp_world_l2ukzb7ihj`, code
`RNW1-081RF-FZCZT-X8CJN-T0400-00860-2AG63-YG1W8-8G3GH-149XR-08TM0-37FSE-J`.
All **878** installed files match the candidate, including its recovery bundle;
both native and Windows libraries contain complete entries. Its **867** canonical
nonmetadata files retain epoch 59’s digest
`23c0437734288ffa913061f627838855c97962185fe939da18b313ccb1bd9c85`.
The independent full reference check passes on EU5 1.4.5 / 26211608 (13 tests,
one opt-in layer check skipped). Installation preserves **6,002** existing-world
file hashes, **3,272** updated-hub hashes and **nine** profile-root hashes.
No game, playset, save or existing world was changed or launched. With EU5
closed, removal is limited to `mod/rnw_exp_world_l2ukzb7ihj` or this candidate’s
Remove action in the generator; library deletion is separate.

Built, self-tested and installed the **1.0.0 generator hub** with build-machine
installer receipts omitted and relative bytecode filenames. The updater verified
all **3,272** installed files and its isolated Wine self-test. The original
0.13.23 hub is retained at `.rnw-hub-backups/0.13.23-1793224526723633799`; an
intermediate 1.0.0 build remains at `.rnw-hub-backups/1.0.0-1793224940439895089`
beneath the same normal profile. Exact local audits: ignored
`local_data/release-1.0.0/`; public packages contain neither these records nor
the installed world. No publication or account action other than the explicitly
requested VirusTotal OAuth/analysis (C432).

2026-10-28, **generator hub 0.13.23 / epoch 59**: updated `mod/rnw_exp_hub`
with the Total Chaos layout fix and the current working-tree sources. The
updater verified the package, its isolated Wine self-test and the installed copy.
The previous 0.13.22 hub remains at
`.rnw-hub-backups/0.13.22-1793223433182403940` under the normal profile.
No game was launched. [V-EXEC]

2026-10-28, **0.13.17 / epoch 54, viable native countries**, C410: installed
**Viable native states** as a separate `mod/rnw_exp_world_quxq5nsxpx`, code
`RNW1-081RF-FZCZT-X8CJN-T006H-20860-2AG63-YG1W8-8G3GH-149XR-08TM0-3F1EA-C`.
Its **862** installed files match the prepared revealed-world candidate, including
its complete recovery bundle. Complete atlas, preview, record and cover entries
are registered in both the native and Windows generator libraries. The canonical
covered export has **851** nonmetadata files, digest
`68212db87594d811dea01a2d120917ee6ad0d5919b492f52c3b41e28e6e58808`,
independently reproduced by a second complete export. The same reference settings
now produce 307 landed states, none without peasants, and five physically isolated
states instead of eleven; its location raster is byte-identical to 0.13.16.
Demographic support and local markets do not establish engine income or later AI
behavior. No game was launched.

Updated `mod/rnw_exp_hub` to **0.13.17**, with current-source, package and installed-copy
verification, a passing isolated Wine self-test, and Linux/installed-Windows society
parity on three seeds. The former 0.13.16 hub remains at
`.rnw-hub-backups/0.13.16-1793148121269931926`; an intermediate 0.13.17 build also remains
at `.rnw-hub-backups/0.13.17-1793148232746096052` under the same normal profile.
The world installation hash-preserved all **862 files in each of the three existing
world mods**, all **3,274** files of the updated hub, and **nine** profile-root files.
No existing world, playset, save, setting or game-installation file was edited.
Exact audit: ignored `local_data/state-viability/installed.json`.
With EU5 closed, removal is limited to `mod/rnw_exp_world_quxq5nsxpx`, or use the
generator to remove **Viable native states**; hub rollback is a separate action.

2026-10-27, **0.13.16 / epoch 53, 4TXC water correction**, C408: installed
**RNW: 4TXC water correction** as a separate `mod/rnw_exp_world_obnxpx65bd`,
code `RNW1-081CV-WXEC2-QHSVZ-G006H-00870-3X022-1K1Z8-0Y448-1R8GR-4YW04-DA01M-GT9HG`.
All **860** installed files match the prepared candidate, including its 29-file
recovery bundle. Complete entries with atlas, previews and cover files are present
in both the native and Windows generator libraries. The covered canonical export
has 849 nonmetadata files, digest
`f154e74785fc3d946b0350579aad61de3f5abc863b8a4ae50fbf8ed87c2da674`;
the installed copy follows the owner's revealed-world setting. All 860 files of
the original `rnw_exp_world_4txcca23uo` were hash-checked and preserved.
No playset, save or game installation was changed, and no game was launched.
With EU5 closed, remove only `mod/rnw_exp_world_obnxpx65bd`, or use the generator
to remove **4TXC water correction**.

Updated `mod/rnw_exp_hub` to **0.13.16**, with current-source checks, installed-file
verification and passing isolated Wine self-test. The previous 0.13.15 hub remains
at `.rnw-hub-backups/0.13.15-1793127129958169746`; the intermediate 0.13.16 copy
before final source formatting remains at
`.rnw-hub-backups/0.13.16-1793138480127917814`, under the same profile.

2026-10-27, **generator hub 0.13.15 / epoch 52**: the normal-profile
`mod/rnw_exp_hub` was updated from 0.13.14 with the local updater. Its isolated
Wine self-test passed and the installed copy matches the candidate. The previous
hub remains at `.rnw-hub-backups/0.13.14-1793124238391900973` in the same profile.

2026-10-27, **0.13.15 / epoch 52 failure-world candidate**: installed the owner's
previously failing seed and settings as a separate `mod/rnw_exp_user_fixed_01315`,
code `RNW1-0824F-DZ40R-9PZFC-2006G-Y0870-3VG42-1M1Z8-0Y448-1R8GJ-4YW04-DA01M-7B59G`.
All 852 original installed files matched the staged candidate; its 850-file canonical digest is
`2af33c948fd58481627f71f82a50344f8d4f380120e7417a3c7e0c9c9bb02c63`. The game
was not launched; in-game behavior remains unobserved. With EU5 closed, remove only
`mod/rnw_exp_user_fixed_01315`.

The initial manual install omitted the application recovery bundle. On the owner's
report, added the 29-file `.metadata/rnw-library` receipt, restored the full native
and Windows library entries (including atlas, both previews, reproducibility record,
input manifest and 20 cover files), and verified the 850 game files still match their
record. The partial native entry was backed up under ignored `local_data/` before the
upgrade; its name, notes and visibility preferences were preserved. A disposable
copy passed both visibility-switch directions. No EU5 launch. [V-EXEC C407]

2026-10-27, **0.13.14 / epoch 51 water candidate**, C405: installed a separate
world generated from KZWN's seed and settings as `mod/rnw_exp_kzwn_hydrology_01314`,
code `RNW1-08247-10EET-R73D8-Y006G-W0851-Z80Y4-481R8-GJ4YW-04DA0-1Q74N-A0`.
All 853 installed files match the staged candidate; its 851-file canonical digest
is `43485292984e47e9b3088afe4262c43359b1e93a313cc90b2ef69f9cf9b1897e`.
Existing worlds were not changed. No game was launched; in-game appearance and
movement remain unobserved. With EU5 closed, remove only
`mod/rnw_exp_kzwn_hydrology_01314`.

2026-10-27, **generator hub 0.13.14 / epoch 51**: updated the normal-profile
`mod/rnw_exp_hub` from 0.13.13 with the local updater; its isolated Wine self-test
passes and the installed copy matches the candidate. The previous hub remains in
`.rnw-hub-backups/0.13.13-1793080736711652959` under the same profile.

2026-10-27, **0.13.13 / epoch 50 water candidate**, C404: installed a separate
world generated from KZWN's seed and settings as `mod/rnw_exp_kzwn_hydrology_01313`,
code `RNW1-08247-10EET-R73D8-Y006G-T0851-Z80Y4-481R8-GJ4YW-04DA0-1MRFX-R0`.
All 853 installed files match the staged candidate; its 851-file canonical digest
is `6ae3c08617ec146ad28f4ad9671a1437f0cd77e3ffd6d2d2f6b8a9ca3caafcc8`.
The existing KZWN worlds were not changed. No game was launched; in-game appearance
and movement remain unobserved. With EU5 closed, remove only
`mod/rnw_exp_kzwn_hydrology_01313`.

2026-10-27, **generator hub 0.13.13 / epoch 50**: updated the normal-profile
`mod/rnw_exp_hub` from 0.13.12 using the local updater; its isolated Wine self-test
passes and the installed copy matches the candidate. The previous hub remains in
`.rnw-hub-backups/0.13.12-1793080188361834887` under the same profile.

2026-10-27, **0.13.12 / epoch 49 water candidate**, C403: installed a separate
world generated from KZWN's seed and settings as `mod/rnw_exp_kzwn_hydrology_01312`,
code `RNW1-08247-10EET-R73D8-Y006G-R0851-Z80Y4-481R8-GJ4YW-04DA0-1G21A-EG`.
All 853 installed files match the staged candidate; its 851-file canonical digest
is `3fb0b43ea2ddd7c34b1d3d997a5b01c5d3765fba7378e99d16362d60354e3e06`.
The original KZWN was not changed. No game was launched; appearance and movement
remain unobserved. With EU5 closed, remove only `mod/rnw_exp_kzwn_hydrology_01312`.

2026-10-27, **generator hub 0.13.12 / epoch 49**: the normal-profile
`mod/rnw_exp_hub` was updated from 0.13.11 by the verified local updater. Its
isolated Wine self-test passes, and the new sea Voronoi kernel agrees byte for
byte with Linux on the synthetic parity fixture. The previous hub remains at
`.rnw-hub-backups/0.13.11-1793079003526968561` under the same profile. EU5
was not launched by the updater; its running-process guard passed at installation.

2026-10-27, **0.13.11 / epoch 48 ocean-current candidate**, C401: installed
**RNW: Continents 7FUA** as `mod/rnw_exp_hydrology_final_01311`. It uses the
land settings and seed of FWL3, with code
`RNW1-080MP-B37XH-BH660-M006G-P0870-3T062-1V1Z8-0Y448-1R8GJ-4YW04-DA01N-BAGYG`.
All 853 installed files match the prepared candidate; the 851-file canonical
digest is `a32d513c592b0530973ee425a98902ac3fd88d93068b7e0a2a1e6baa63a88e6c`.
No existing world or playset was replaced and EU5 was not launched. In-game
appearance and navigation are unobserved.

Exact removal with EU5 closed: `uv run rnw uninstall-mod rnw_exp_hydrology_final_01311 --user-dir '/mnt/games/SteamLibrary/steamapps/compatdata/3450310/pfx/drive_c/users/steamuser/Documents/Paradox Interactive/Europa Universalis V'`.

2026-10-27, **generator hub 0.13.11**, C401: updated `mod/rnw_exp_hub` from
0.13.10 after the candidate/source checks and isolated Wine self-test. The
previous hub is retained in `.rnw-hub-backups/0.13.10-1793069444467045353`
under the same EU5 profile; the updater verified the installed files.

2026-10-27, **generator hub 0.13.10**, C400: updated the existing
`mod/rnw_exp_hub` from 0.13.9 to 0.13.10. All 3,270 installed files match the
built candidate; its isolated Wine self-test reports the window, native kernels
and world codes working. The previous hub is retained in
`.rnw-hub-backups/0.13.9-1793061576765973647` under the same EU5 profile.
No EU5 launch, world mod, save or playset change was performed.

The repeatable updater is `packaging/update_local_hub.py --profile PROFILE`;
it builds and self-tests the current version, checks sources, retains the old
hub and verifies the installed files. The normal-profile removal remains
`uv run rnw uninstall-mod rnw_exp_hub --user-dir USER_DIR` with EU5 closed;
the backup is separate and retained.

2026-10-27, **0.13.10 / epoch 47 sacred-centre correction**, C399: installed
**RNW: Continents DNIW** as `mod/rnw_exp_fwl3_01310` (853 files, all compared
with the generated candidate). It reproduces the settings and seed of FWL3 with
code `RNW1-080MP-B37XH-BH660-M006G-M0870-3T062-1V1Z8-0Y448-1R8GJ-4YW04-DA01Q-PE480`.
JOQ writes theocracy and technology level 2 without the monarchy template.
The canonical digest is `85a25456b48836f110030914f64967df0f5b964ee71a167f354f52c1ee71029e`
(851 files). No game launch was performed; game behavior is unobserved.

Exact removal with EU5 closed: `uv run rnw uninstall-mod rnw_exp_fwl3_01310 --user-dir '/mnt/games/SteamLibrary/steamapps/compatdata/3450310/pfx/drive_c/users/steamuser/Documents/Paradox Interactive/Europa Universalis V'`.

2026-10-27, **0.13.9 / epoch 46 Balanced baseline and contextual AI**, C396–C397:
installed **RNW: Supercontinent LQCS** into new `mod/rnw_exp_world_lqcst6xtaq`
(881 files), code `RNW1-081RF-FZCZT-X8CJN-T006G-J0870-2AG63-YG1W8-8G3GH-149XR-08TM0-31P0F-71BD0`.
All files match the prepared candidate. Its 850-file canonical digest is
`0a2314e9a314f639b3f20ddc16a50f84d719488b71ada7c115dcfcc7e8b292be`. In the
313-country reference, Balanced is the baseline for 222 (71%); the four great
empires are Expansionist, their 49 explicit targets Defensive, 29 subjects Cautious,
six confederates Friendly, and three market-focused sea-league members Opportunistic.
The candidate preserves the same four empires and personality decisions, with only
the resource layer rerolled. Reference digest: 850 files,
`003d59758186470cda2fd2ce531ed154cb5875a405316b92eb36ad121a10b55e`.

Updated only the generator hub `mod/rnw_exp_hub` **0.13.8→0.13.9** (3,270 files,
all hashes match the built candidate). The Windows-layout Wine self-test exits 0:
`Random New World 0.13.9: window, native kernels and world codes work`. The previous
hub is retained byte for byte at ignored
`local_data/ai-balanced-baseline-0.13.9/hub-backup-before-0.13.9/` (3,270 files).
All ten previously installed worlds, all other existing mod files, and
`playsets.json`, `pdx_settings.json`, `continue_game.json` are unchanged. No EU5
launch or playset change; in-game behavior remains unknown. Built wheel SHA-256
`8779d473201af9f88d5ea90634e8b5c9cabdf05f9a91b027a2f0e9451fa2dc95`; launcher
SHA-256 `0ab741888f9ccedf83c91e9f2438d1983ca92fb3611dbe7cf0f25be6796ef8e9`.

Exact removal with EU5 closed: `uv run rnw uninstall-mod rnw_exp_world_lqcst6xtaq --user-dir '/mnt/games/SteamLibrary/steamapps/compatdata/3450310/pfx/drive_c/users/steamuser/Documents/Paradox Interactive/Europa Universalis V'`.
The generator hub is separate; its previous version is retained in the backup above.

2026-10-27 owner-run campaign, **RNW: Continents FWL3**, generator **0.13.9 / epoch 46**:
the active world was `mod/rnw_exp_world_fwl3ibw2cf` (862 files), code
`RNW1-080MP-B37XH-BH660-M006G-J0870-3T062-1V1Z8-0Y448-1R8GJ-4YW04-DA01K-0VEM0`.
After loading this world, the campaign advanced from 1 May 1337 through 1 January
1366 and exited normally. The read-only log audit found an incompatible generated
government/template combination and 16 locator warnings; see C398. The stable
selected logs, installed metadata and generated report are preserved under ignored
`local_data/campaign-1366-20261027/` with SHA-256 manifest. This records the owner's
session; no game launch or profile change was performed by the agent.

Exact removal with EU5 closed: `uv run rnw uninstall-mod rnw_exp_world_fwl3ibw2cf --user-dir '/mnt/games/SteamLibrary/steamapps/compatdata/3450310/pfx/drive_c/users/steamuser/Documents/Paradox Interactive/Europa Universalis V'`.

2026-10-26, **0.13.8 / epoch 45 context-based AI personalities**, C395:
installed **RNW: Supercontinent EK6O** into new `mod/rnw_exp_world_ek6og4sohg`
(881 files), code `RNW1-081JQ-69DVY-H34JE-P006G-G0860-2AG63-YG1W8-8G3GH-149XR-08TM0-350CQ-G`.
All files match the prepared candidate. Its 850-file canonical digest is
`70ba230197166fcc247ba1f34458bd85172a406327f1a18db7736a2e857ac813`. Country
personalities follow each generated country's power proxy, neighbors, diplomacy,
markets/coasts and society archetype; the report records each decision and reason.
The deterministic 313-country reference digest is
`2fb15ba6b2e6109d23cc1c6da9f4452b126ef9e8e95ecdaecbe8b47774d12b4e`.
Updated only the generator hub `mod/rnw_exp_hub` **0.13.7→0.13.8** (3,270 files,
all match the built candidate). Its offline Windows-layout Wine self-test passes.
The previous hub is retained byte for byte at ignored
`local_data/ai-personality-context-0.13.8/hub-backup-before-0.13.8/` (3,270 files).
The existing `rnw_exp_world_nwtsag67v6` world (881 files), every other pre-existing
mod file and `playsets.json`, `pdx_settings.json`, `continue_game.json` are unchanged.
No EU5 launch or playset change; in-game behavior is unknown.

Exact removal with EU5 closed: `uv run rnw uninstall-mod rnw_exp_world_ek6og4sohg --user-dir '/mnt/games/SteamLibrary/steamapps/compatdata/3450310/pfx/drive_c/users/steamuser/Documents/Paradox Interactive/Europa Universalis V'`.
The generator hub is separate; its previous version is retained in the backup above.

2026-10-26, **0.13.7 / epoch 44 generated-country AI personalities**, C393–C394:
installed **RNW: Supercontinent NWTS** into new `mod/rnw_exp_world_nwtsag67v6`
(881 files), code `RNW1-081RF-FZCZT-X8CJN-T006G-E0860-2AG63-YG1W8-8G3GH-149XR-08TM0-3EHEQ-T`.
The 850-file canonical reference has SHA-256
`3451a8ffc3b26633322101a96a445002631265b74c3f69c2b150be88ae6b1f2e`; the installed
world matches its prepared candidate in every file. It assigns 313 generated sovereign
countries across the eight personalities defined by the installed game and omits pop-only
tribes. Updated only generator hub `mod/rnw_exp_hub` **0.13.6→0.13.7** (3,270 files,
all match the built package). Its Windows-layout offscreen self-test passes under isolated
Wine: window, native kernels and world codes work. The previous **3,268-file** hub is
verified byte for byte at ignored `local_data/ai-personalities/hub-backup-before-0.13.7/`
(manifest SHA-256 `b813866c7b1a3db1515dce8991ec8f09fd256fa134f814cf154e64e3a67e4942`).
No EU5 launch, playset or save change, or replacement of an existing world. Engine behavior
of the new assignments remains unobserved.

Exact removal with EU5 closed: `uv run rnw uninstall-mod rnw_exp_world_nwtsag67v6 --user-dir '/mnt/games/SteamLibrary/steamapps/compatdata/3450310/pfx/drive_c/users/steamuser/Documents/Paradox Interactive/Europa Universalis V'`.
The generator hub is separate; its previous version is retained in the backup above.

2026-10-26, **0.13.6 / epoch 43 campaign mod corrections**, [069](069-campaign-mod-fixes/README.md), C390–C392: installed **RNW: Supercontinent EVXP RC** into new `mod/rnw_exp_evxp_release` (860 files checked), library id `hjni42sc2r` in both native and Windows libraries (29 kept files each, full 6,874-location atlas and verified recovery). Treaty scripts/labels, boundary river drawing, duplicate ocean VFX and initial guild capacities corrected; exact location raster and all 24 height files retained. Reference: 849 canonical files, `f544876d…457e7b`. Updated generator-only `mod/rnw_exp_hub` 0.13.5→0.13.6 (3,268 files/source/catalogs checked). Preserved 820 original EVXP hashes, 7,620 other-mod size/time records, nine profile-root hashes, 134 save-file stat records, sixteen prior library records and two preferences. EU5 is closed; no game launch, playset edit or existing-world/save replacement. These corrections apply to newly generated worlds, not the completed campaign.

Exact removal: Remove **Supercontinent EVXP RC** in the generator, or `uv run rnw uninstall-mod rnw_exp_evxp_release --user-dir USER_DIR` with EU5 closed. The hub is separate. Its verified backups remain under ignored `local_data/release-100/hub-backup-before-0136` and the profile's `.rnw-install/retired/rnw_exp_hub_before_release_0136`; no cleanup sweep is performed.

2026-10-26, **0.13.5 / epoch 42 continuous location identities**, [068](068-continuous-location-identities/README.md), C374–C379: installed **RNW: Supercontinent EVXP fixed** in new `mod/rnw_exp_evxp_identities` (848 files verified), same seed/settings as original EVXP with the forced raster-edge split removed. Registered library id `uj3emczw5t` in both native and Windows libraries, with the full 6,874-location atlas, full previews, record and 29-file recovery receipt. Epoch reference: 837 canonical nonmetadata files, `76c17c96…f4d5b0`. Normal revealed-world presentation applied before installation. Updated generator-only `mod/rnw_exp_hub` 0.13.3→0.13.5 (3,266 files/source/catalogs checked), retaining verified external and retired backups without a sweep. Preserved 820 original EVXP hashes, 4,225 other-mod size/time records, nine profile-root hashes, 111 save-file stat records, eleven prior library records and two preference files. Existing worlds, saves and playsets stay intact. Host check finds no EU5 process; stale forced-close log state is `played`. No game launch or post-fix runtime result. The changed identities require a new campaign; no save migration.

Exact removal: use Remove on **Supercontinent EVXP fixed** in the generator, or `uv run rnw uninstall-mod rnw_exp_evxp_identities --user-dir USER_DIR` with the game closed. The original EVXP and generator-only hub are separate. Hub backups are retained in ignored `local_data/seam-identities/hub-backup-before-0135` and the profile's `.rnw-install/retired/rnw_exp_hub_before_seam_0135`; no cleanup is performed.

2026-10-24, **0.12.0 / epoch 30 ocean expansion**, [049](049-ocean-expansion/README.md), C282–C285: installed **RNW: Small continents NDIW** in the new `mod/rnw_exp_ocean_release` folder (818 files, all hashes match the verified reference). Updated `mod/rnw_exp_hub` to 0.12.0 (3,254 files, all hashes match the final package); its twelve runtime versions match the lock, including cached Pillow 13.0.0. This corrects the older C278 entry's assertion about Pillow 12.3.0 matching the lock. The nine profile-root files and 796 existing non-hub mod files are unchanged; worlds and playsets remain. No EU5 launch. Exact removal: `uv run rnw uninstall-mod rnw_exp_ocean_release --user-dir USER_DIR`; the hub is separate and has no game content.

2026-10-24, hub generator update (owner request, C278): replaced `mod/rnw_exp_hub` version 0.9.14 with 0.11.6 in the normal profile while EU5 was closed (installed executable build 26142040). The Windows wheel `eu5_random_new_world-0.11.6-cp312-abi3-win_amd64.whl` was built from this checkout (SHA-256 `7140789efec327078c26642d57aefd7fe38812dcada1d0709c651d008e2c4765`); the twelve runtime package versions reused from the local 0.9.17 hub artifact match the current lock. Hub packaging checks passed. All 3,247 installed files are byte-identical to `build/windows/candidate/rnw_exp_hub`. A separate world folder, `rnw_exp_world_3zpnllmlrz`, is present after the update; the installer replaces only the named mod and its `.rnw-install` work area and does not edit playsets. EU5 was not launched, so this version has not been newly checked through Open in folder. Removal: with EU5 closed, `uv run rnw uninstall-mod rnw_exp_hub --user-dir USER_DIR`.

2026-10-23, 0.10.1 candidate (experiment 032, C173-C174): installed and verified in the new profile folder `mod/rnw_exp_world_6dive2c4l6`, title `RNW: Continents 6DIV`, code `RNW1-080G0-00003-EF38N-A0050-20813-BM0ET-6V5G`. Source bundle: `local_data/lobby-gap-20261023/candidate/generated/rnw_exp_world_6dive2c4l6/`; a byte-identical copy is in `~/.local/share/random-new-world/generated/rnw_exp_world_6dive2c4l6/`. All 754 installed files match the source. Against CYHL (0.10.0), only `in_game/gui/multiplayer_lobby.gui` and `.metadata` change; the ineffective filter and ten text files are removed. All other files, including the accepted TI shaders and every map/start file, are hash-identical. Hub, CYHL and every profile-root file remain byte-identical, including playsets. Enable 6DIV instead of CYHL for the next owner test; no game launch by the agent. Removal, with EU5 closed: `rnw uninstall-mod rnw_exp_world_6dive2c4l6 --user-dir USER_DIR`.

2026-10-23, 0.10.0 candidate (experiment 031, C172): with EU5 closed, `rnw world RNW1-080G0-00003-EF38N-A0050-00813-BM0ED-FRY0 --install` made the new profile folder `mod/rnw_exp_world_cyhlrdiik7`, title `RNW: Continents CYHL`, version 0.10.0 (the world of AMK4, J3ZE and BDWK with the cover's drawings of terra incognita and a filter that leaves the New World out of the lobby's list); 765 files. Against `rnw_exp_world_bdwkgaakvy` only `pdxterrain2.shader`, `pdxwater.shader`, `rnw_new_world_cover.fxh`, `rnw_new_world_drawings.fxh`, `in_game/gui/filters/99_rnw_new_world.txt`, ten `rnw_new_world_cover_l_<language>.yml` and `.metadata` (json, thumbnail) differ or are new. The other mod folders keep their file counts and the profile root files are byte-identical to before; the playset was not changed (tick this world and untick BDWK). Game not launched by the agent. To see in game: experiment 031.
Removal, with EU5 closed: `uv run rnw uninstall-mod rnw_exp_world_cyhlrdiik7 --user-dir USER_DIR`, or delete exactly that folder; drop its playset entry in the launcher afterwards.

2026-10-23, opinions candidate (C170, C171): with EU5 closed, `rnw world RNW1-080G0-00003-EF38N-A004J-20813-BM0ET-REZG --install` made the new profile folder `mod/rnw_exp_world_bdwkgaakvy`, title `RNW: Continents BDWK`, version 0.9.33 (the world of AMK4 and J3ZE; the holders of the empires' opinions now discover their partners' capital areas: 17 areas added to 16 countries); 753 files. Against `rnw_exp_world_j3ze425437` only `main_menu/setup/1337/10_countries.txt` and `.metadata` (json, thumbnail) differ. The other mod folders keep their file counts and the profile root files are byte-identical to before; the playset was not changed (tick this world and untick J3ZE). Game not launched by the agent. To see in game: `error.log` of a new 1337 game has no `have not discovered the capital` line (17 in AMK4 and J3ZE).
Removal, with EU5 closed: `uv run rnw uninstall-mod rnw_exp_world_bdwkgaakvy --user-dir USER_DIR`, or delete exactly that folder; drop its playset entry in the launcher afterwards.

2026-10-23, cover frame candidate (experiment 027 follow-up, C169): with EU5 closed, `rnw world RNW1-080G0-00003-EF38N-A004J-00813-BM0FJ-JT80 --install` made the new profile folder `mod/rnw_exp_world_j3ze425437`, title `RNW: Continents J3ZE`, version 0.9.32 (the world of AMK4 with the cover that no longer reaches beyond the map's north and south edges); 753 files. Against `rnw_exp_world_amk4jfomct` only `main_menu/gfx/FX/rnw_new_world_cover.fxh` and `.metadata` (json, thumbnail) differ. The other mod folders keep their file counts (hub 3,073, probe 753, 6WBN 753, AMK4 753, CANS 752, DSLL 741, HGIH 751, HU2B 732, QDUV 751) and the profile root files are byte-identical to before; the playset was not changed (tick the world and untick AMK4 in the launcher). Game not launched by the agent.
Removal, with EU5 closed: `uv run rnw uninstall-mod rnw_exp_world_j3ze425437 --user-dir USER_DIR`, or delete exactly that folder; drop its playset entry in the launcher afterwards.

2026-10-23, spline network candidate and probe (experiment 030, C164, C165): with EU5 closed, `rnw world RNW1-080G0-00003-EF38N-A004H-Y0813-BM0ET-JH64 --install` made the new profile folder `mod/rnw_exp_world_amk4jfomct`, title `RNW: Continents AMK4`, version 0.9.31 (the map of 6WBN below with the spline network that keeps vanilla's order); all 753 files hash like the manifest. `rnw_exp_probe_splnet_oldworld`, title `RNW: probe: Old World road strips only`, is a copy of it (753 files) whose spline network holds only the vanilla strips of the locations still there, made by a scratch script from the same installed files (`local_data/r7d/`, not committed). The other mod folders keep their file counts (6WBN 753, CANS 752, HGIH 751, HU2B 732, QDUV 751, DSLL 741, hub 3,073) and the profile root is byte-identical to before; the active playset was not changed. The earlier report that the 6WBN world made every road vanish came from the wrong lens (C166), so no defect in it is established; the probe and 6WBN are no longer needed and can be removed.
Removal, with EU5 closed: `uv run rnw uninstall-mod rnw_exp_world_amk4jfomct rnw_exp_probe_splnet_oldworld rnw_exp_world_6wbnuwo42f --user-dir USER_DIR`, or delete exactly those folders; drop their playset entries in the launcher afterwards.

2026-10-22, spline network candidate (experiment 029, C162, C163): installed with `rnw world RNW1-080G0-00003-EF38N-A004H-W0813-BM0EQ-NRTC --install` into the new profile folder `mod/rnw_exp_world_6wbnuwo42f`, title `RNW: Continents 6WBN`, version 0.9.30 (the world of CANS below with the generated spline network). EU5 was closed. All 753 installed files hash like the 753 of the world's manifest; the other `rnw_exp_world_*` folders keep their file counts (CANS 752, HGIH 751, HU2B 732, QDUV 751, DSLL 741, hub 3,073) and `playsets.json`, `pdx_settings.json` and the other files of the profile root are byte-identical to before. The active playset (hub + CANS) was not changed: enable 6WBN instead of CANS to try it. The library entry is in `~/.local/share/random-new-world/generated/rnw_exp_world_6wbnuwo42f/`.
Removal: with EU5 closed, `uv run rnw uninstall-mod rnw_exp_world_6wbnuwo42f --user-dir USER_DIR` (the window's Remove and Delete do the same for the mod and the library entry); drop its playset entry in the launcher afterwards.

2026-10-22, R7b and R7c candidate (experiment 028, C159, C160): installed with `rnw world RNW1-080G0-00003-EF38N-A004H-T0813-BM0F1-FXJ0 --install` into the new profile folder `mod/rnw_exp_world_canszr3phf`, title `RNW: Continents CANS`, version 0.9.29 (continents 3706823338, `empire_permille` 1000; it carries the 0.9.27 cover fix). EU5 was closed. All 752 installed files hash like the 752 of the world's manifest; the other `rnw_exp_world_*` folders keep their file counts (HGIH 751, HU2B 732, QDUV 751, DSLL 741, hub 3,073; QDUV, the 0.9.27 candidate of the next entry, was already in the profile and is not verified by this session), and `playsets.json`, `pdx_settings.json` and the other files of the profile root are byte-identical to before. The active playset was not changed: enable CANS in the game's playset to try it. The library entry (maps, record, report) is in `~/.local/share/random-new-world/generated/rnw_exp_world_canszr3phf/`.
Removal: with EU5 closed, `uv run rnw uninstall-mod rnw_exp_world_canszr3phf --user-dir USER_DIR` (the generator window's Remove and Delete do the same for the mod and the library entry); drop its playset entry in the launcher afterwards.

2026-10-22, scoped shader fix (experiment 027, C154): prepared new installation target
`mod/rnw_exp_world_qduvxguw6u`, title `RNW: Small continents QDUV`, version 0.9.27.
Source: `local_data/cover-scope-20261022/application/generated/rnw_exp_world_qduvxguw6u/rnw_exp_world_qduvxguw6u/`.
Installation and full-file verification are pending. Existing HGIH and other worlds
are preserved; enable QDUV instead of HGIH in the game's playset after installation.
Removal: with EU5 closed, `uv run rnw uninstall-mod rnw_exp_world_qduvxguw6u --user-dir USER_DIR`.
Offline reference-test artifacts stay under `local_data/cover-scope-20261022/reproduction/`.

2026-10-22, owner-requested installation of C151: target new profile folder
`mod/rnw_exp_world_hgihw5wfjp`, title `RNW: Small continents HGIH`, version 0.9.26.
Source: `local_data/close-zoom-cover/application/generated/rnw_exp_world_hgihw5wfjp/rnw_exp_world_hgihw5wfjp/`.
The game was closed and the target did not exist. [V-EXEC] Installed through
`rnw install-mod`; all 751 files, including metadata, independently hash-identical
to the source. Existing worlds and playset entries were outside the installation.
The active playset still enables the older DSLL world; enable HGIH instead in game.
Removal: with EU5 closed, `uv run rnw uninstall-mod rnw_exp_world_hgihw5wfjp --user-dir USER_DIR`.

2026-10-22, close-zoom cover (C150–C151, experiment 026): no mod was installed or
removed and no existing profile/mod/playset was changed. The new offline CLI bundle is
`local_data/close-zoom-cover/application/generated/rnw_exp_world_hgihw5wfjp/`.
The independent reference-test output is under
`local_data/close-zoom-cover/reproduction/`. Both are outside every game profile and
ignored by Git; either exact folder may be removed when its evidence is no longer needed.

Before 2026-10-14 no test mod was installed in the owner's normal EU5 user mod directory. Only new folders starting with `rnw_exp_` may be installed there, and each must be recorded here before use.

2026-10-22 patch 1.4.3 check ([025](025-patch-1-4-3/README.md)): no mod installed or
removed. The new offline bundle is exactly
`local_data/patch-1.4.3/application/generated/rnw_exp_world_yx2z7qw242/`, outside every
game profile; only that folder needs removal if the retained bundle is no longer wanted.

2026-10-22 continuation: no mod was installed or removed. Offline bundles
`generated/rnw_exp_resume_cold`, `generated/rnw_exp_resume_warm`, and package folders
`generated/rnw_exp_resume_hub`, `generated/rnw_exp_resume_hub_final` were created for C144–C145.
They are outside every game profile. The isolated Wine prefix is
`local_data/resume-20261022/wine`; stop only its services with
`WINEPREFIX="$PWD/local_data/resume-20261022/wine" wineserver -k` before removing that exact
prefix if desired. The retained bundles and packages may be removed individually when no
longer needed; no normal-profile removal command applies to them.

| Folder | Location | Purpose | Removal |
|---|---|---|---|
| `rnw_exp_001_metadata` | `/tmp/rnw_eu5_validation/mod/` (isolated temporary profile) | Metadata recognition, EU5 1.4.1 | With the game closed, delete only that exact folder and its temporary profile if desired. It is outside the normal user directory. |
| `rnw_exp_new_world` | Normal profile `mod/` | The single current RNW test mod. Every new build replaces it in place with `uv run rnw install-mod --replace generated/rnw_exp_new_world/rnw_exp_new_world USER_DIR` (installed 2026-10-15 at the owner's explicit request; tree verified byte-identical). Installed content (2026-10-20, installed by the owner with the game closed, verified identical, 728 files): version 0.9.12, continents seed 319218363 built for 1.4.2 (commit 4404ba1; C99, experiment 015), NOT GAME VALIDATED. Earlier contents: 0.9.10 of the same seed (commit 7b5a517; C95–C98, experiment 015: runs on a fresh launch, crashed after a vanilla game); 0.9.8 of the same seed (19:02, installed while RNW was active; commit 947d626; C93); 0.9.7 of seed 3717486232 (experiment 014, installed 18:08); 0.9.6 of seed 3717486232 (experiment 013 clean rerun, world A′, installed 17:30 with another playset active); 0.9.6 seed 34378487 for 1.4.2 (world B′, installed with the game closed); 0.9.5 of the same seed built from 1.4.1 files (commit 901216c; experiment 013); 0.9.4 seed 3717486232 (commit ea19973; experiment 012); builds 0.8.0–0.9.3 for experiments 010–012; a08883a V1b.1 seed-driven coastlines on seed 3706823338 (C65, experiment 009); 783b4b7 V1b rivers seed 3903742112 (C62; rivers accepted in game, C64); 80b0a2d V1a.1 seed 42 (C57; accepted in game, C58); 752ed03 V1a terrain and biomes (C53; loaded in game, C55); 305cb78 coasts, materials, water and lakes (C46); v2 (69de7b6) loaded in game (C45). Baseline logs: `local_data/baseline/2026-10-14-normal-no-rnw/`. Addition for experiment 019, part 3 (2026-10-21, copied by the owner, outside the generated bundle): `generator/probe.exe` (launch probe 1, sha256 `00fa341e…7007560b`, mode 644) and `generator/probe-result.txt`, written by the probe when the owner ran it from the game at 04:54 (C107). | Game closed: disable it in the playset, then `uv run rnw uninstall-mod rnw_exp_new_world --user-dir USER_DIR`. The probe alone: delete `rnw_exp_new_world/generator/`; the next `install-mod --replace` also removes it. |
| `rnw_exp_hub` | Normal profile `mod/` | Experiment 021 (approved by the owner on 2026-10-21 as the one exception to the single-mod policy, because the product itself has two mods, ADR 0009): the development stand-in for the Workshop item, with the launcher and the Windows generator, no game content; built by `uv run python packaging/hub.py --replace` (0.9.13, 147 MiB). The generator it carries replaces `rnw_exp_new_world` when it installs a world. Installed by the owner at 05:41 with the game closed, verified identical (3,064 files). Its generator then installed continents seed 319218363 (`RNW1-040G0-00000-9GDRN-V004G-T036F-9N0`, 0.9.13) into `rnw_exp_new_world` from inside the running game at 06:07 (731 files, equal to the reference) and left 596 files of the previous world in `mod/.rnw_exp_new_world.old`, without metadata, which the game held (C112); the owner deleted that folder at 06:26 with the game closed and installed the rebuilt hub with the fixed installer and affinity reading (commit fe786cd) with `--replace`, verified identical (3,064 files); `mod/` then held only `rnw_exp_hub` and `rnw_exp_new_world`. | Game closed: `uv run rnw uninstall-mod rnw_exp_hub --user-dir USER_DIR`; the generator's own files are in `AppData/Local/RandomNewWorld/` of the game's prefix and can be deleted with it. |
| `rnw_exp_world_*` | Normal profile `mod/` | From 0.9.14 the hub's generator makes one mod per world, named `rnw_exp_world_<id>` (owner's decision 2026-10-21: what to keep is the player's choice); the owner creates them by pressing Generate, and the generator lists, adds, removes and deletes them. The older `rnw_exp_new_world` then shows as a stray (an earlier world without a record). | In the generator: Delete world; or, with the game closed, `uv run rnw uninstall-mod <folder> --user-dir USER_DIR`. |
| `rnw_exp_probe_lobby` | Normal profile `mod/` | Experiment 022 ([record](022-lobby-terra-incognita/README.md)): a rule and two log lines to see what the new-game screen lets a mod do; five files, no map. Installed by the owner on 2026-10-21 (files of 14:28 and 14:48); still enabled in the RNW playset at experiment 024 (`debug.log`, 21:46), where it changes no shader; its rule's on-start line still logs. Its work is done (C129) and its rule, listed on the lobby's Game Rules tab, does nothing: **to be removed** (2026-10-22); its source was deleted from the repository the same day. | Game closed: untick it, then `uv run rnw uninstall-mod rnw_exp_probe_lobby --user-dir USER_DIR`. |
| `rnw_exp_probe_cover` | Normal profile `mod/` | Experiment 024 ([record](024-terrain-cover-probe/README.md)): the game's terrain shader with a tint over the world's cover grid; built locally into `generated/rnw_exp_probe_cover` (derived from the game, never committed); 2 files. Installed by the owner on 2026-10-21 and ticked in the game's playset manager at 21:47:32 (C135). Its work is done. **Removed from the profile by 2026-10-22** (the folder was gone from `mod/`; the RNW playset still named it, which the launcher drops), and `generated/rnw_exp_probe_cover` deleted. | Done; remove its playset entry in the launcher. |
| `rnw_exp_d0_coast_s42`, `rnw_exp_nw_continents_s42` | — | **Removed 2026-10-15** with `rnw uninstall-mod` at the owner's request (D0 coast test; first T3 build that crashed, C43). | Done; their playset entries can be dropped in the launcher. |

Policy (owner, 2026-10-15): keep one installed RNW world mod, `rnw_exp_new_world`, replaced in place by each build (since 2026-10-21 beside the one hub, `rnw_exp_hub`); staged bundles in `generated/` are replaced with `--replace` instead of accumulating.

The normal playset's existing Workshop mods were not intentionally modified. On 2026-10-14 the owner resumed in-game testing for experiment 004; the agent does not launch the game itself.

2026-10-23 cleanup, explicitly requested by the owner after testing 0.10.0: with EU5 closed, `rnw uninstall-mod` removed exactly `rnw_exp_probe_splnet_oldworld`, `rnw_exp_world_6wbnuwo42f`, `rnw_exp_world_amk4jfomct`, `rnw_exp_world_bdwkgaakvy`, `rnw_exp_world_canszr3phf`, `rnw_exp_world_dsllwsx2jw`, `rnw_exp_world_hgihw5wfjp`, `rnw_exp_world_hu2bwekork`, `rnw_exp_world_j3ze425437`, `rnw_exp_world_qduvxguw6u`. The only remaining folders at that point are `rnw_exp_hub` and `rnw_exp_world_cyhlrdiik7`; all their files and every profile-root file (including playsets) are hash-identical to before. Library bundles and saves were preserved. Earlier entries above describe historical installations, not mods still installed.

2026-10-23 N1 candidate ([033](033-new-world-content-n1/README.md)): with EU5 closed, `rnw world RNW1-080G0-00003-EF38N-A0050-80813-BM0FB-H644 --install` added exactly one folder, `mod/rnw_exp_world_fx2elamqlt` (**RNW: Continents FX2E**, 0.10.4, epoch 14, 764 files, every file hash-identical to the export's record). Existing mods, `rnw_exp_hub`, `rnw_exp_world_6dive2c4l6` and `rnw_exp_world_cyhlrdiik7`, and every profile-root file (playsets, settings) were not touched: the only entries of the profile newer than the install are `mod/` and the new folder. Removal: with the game closed, `uv run rnw uninstall-mod rnw_exp_world_fx2elamqlt --user-dir USER_DIR`; the library entry stays as a code.

2026-10-23 N2 probe ([034](034-content-hooks-n2/README.md)): with EU5 closed, `rnw probe-hooks` wrote `generated/rnw_exp_probe_hooks` (21 files) and `rnw install-mod` added exactly one folder, `mod/rnw_exp_probe_hooks` (**RNW probe: content hooks**), hash-identical to the generated tree. Nothing else in the profile changed; no playset was edited (the owner enables the mod). Removal: with the game closed, `uv run rnw uninstall-mod rnw_exp_probe_hooks --user-dir USER_DIR`.

2026-10-23 N3 candidates ([035](035-new-world-content-n3/README.md)): with EU5 closed, `rnw world CODE --install` added exactly two folders, `mod/rnw_exp_world_eil2f6y6cf` (**RNW: Small continents EIL2**, the epoch 15 reference world, 784 files) and `mod/rnw_exp_world_ri4igjvamo` (**RNW: Continents RI4I**, the owner's land, 782 mod files), both 0.10.5; every file hashes to its export's record. Existing mods, `rnw_exp_hub`, `rnw_exp_probe_hooks`, `rnw_exp_world_6dive2c4l6`, `rnw_exp_world_cyhlrdiik7` and `rnw_exp_world_fx2elamqlt`, and every profile-root file were not touched. Removal: with the game closed, `uv run rnw uninstall-mod <folder> --user-dir USER_DIR`; the library entries stay as codes.

2026-10-23 N2 probe, rebuilt ([036](036-console-session/README.md)): with EU5 closed, `rnw probe-hooks` rewrote `generated/rnw_exp_probe_hooks` (21 files, now with the story start in miniature) and `rnw install-mod --replace` replaced exactly the one folder `mod/rnw_exp_probe_hooks`, hash-identical to the generated tree (21 of 21). No other mod, playset or profile-root file was touched. Removal as before: with the game closed, `uv run rnw uninstall-mod rnw_exp_probe_hooks --user-dir USER_DIR`.

2026-10-23 sitting 036 repair ([037](037-console-session-2/README.md)): with EU5 closed (no `eu5.exe` process), `rnw world RNW1-0426C-SYW6B-MW73Y-C0050-C075Q-E4G` made the epoch 16 reference world in the library and `rnw install-mod` added exactly one folder, `mod/rnw_exp_world_prj3zj4whq` (**RNW: Small continents PRJ3**, 0.10.6, 786 files, hash-identical to the library bundle); `rnw probe-hooks` rewrote `generated/rnw_exp_probe_hooks` (21 files, probe 0.2.0) and `rnw install-mod --replace` replaced exactly `mod/rnw_exp_probe_hooks` (21 of 21 identical). No other mod, no playset and no profile-root file was touched (their times are as before). The owner enables PRJ3 in place of EIL2 (`rnw_exp_world_eil2f6y6cf`, which stays installed). Removal: with the game closed, `uv run rnw uninstall-mod rnw_exp_world_prj3zj4whq --user-dir USER_DIR`; the library entry stays as a code.

2026-10-23 sitting 037 repair ([038](038-lobby-list-and-colony/README.md)): with EU5 closed, `rnw world RNW1-0426C-SYW6B-MW73Y-C0050-E01PQ-P70` made the epoch 17 reference world in the library and `rnw install-mod` added exactly one folder, `mod/rnw_exp_world_kpjmspjsw3` (**RNW: Small continents KPJM**, 0.10.7, 786 files, hash-identical to the library bundle); `rnw probe-hooks` rewrote `generated/rnw_exp_probe_hooks` (21 files, probe 0.3.0) and `rnw install-mod --replace` replaced exactly `mod/rnw_exp_probe_hooks` (21 of 21 identical). No other mod, no playset and no profile-root file was touched (their times are as before). The owner enables KPJM in place of PRJ3 (`rnw_exp_world_prj3zj4whq` and EIL2 stay installed; both carry the list that flickers). Removal: with the game closed, `uv run rnw uninstall-mod rnw_exp_world_kpjmspjsw3 --user-dir USER_DIR`; the library entry stays as a code.

2026-10-23 cleanup, requested by the owner after testing 0.10.7 (038): with EU5 closed, `rnw uninstall-mod` removed exactly `rnw_exp_world_6dive2c4l6`, `rnw_exp_world_cyhlrdiik7`, `rnw_exp_world_eil2f6y6cf`, `rnw_exp_world_fx2elamqlt`, `rnw_exp_world_prj3zj4whq` and `rnw_exp_world_ri4igjvamo`, worlds of 0.10.0 to 0.10.6 whose country list hid cards (flicker, C205). Left in `mod/`: `rnw_exp_hub`, `rnw_exp_probe_hooks` (0.3.0) and `rnw_exp_world_kpjmspjsw3` (0.10.7). Every profile-root file (playsets, settings) has the time it had; the library's bundles under `random-new-world/generated/` and the saves were not touched. The RNW playset still names the removed folders, which the launcher drops. Earlier entries above describe historical installations.

2026-10-23 N4 candidate ([039](039-new-world-content-n4/README.md)): with EU5 closed (no `eu5.exe` process), `rnw world RNW1-0426C-SYW6B-MW73Y-C0050-M00ZJ-9C0 --install` added exactly one folder, `mod/rnw_exp_world_r7phac72kg` (**RNW: Small continents R7PH**, 0.10.10, epoch 20, the reference world: 792 mod files and the two `.metadata` files; every mod file hashes to its export record, and the record's digest is the one pinned in `tests/golden_world.json`). It holds everything of 0.10.8 to 0.10.10: the six formable families, the eight story families, the colonial names. Existing mods, `rnw_exp_hub`, `rnw_exp_probe_hooks`, `rnw_exp_world_kpjmspjsw3` and every playset were left as they were; no playset was edited (the owner enables the mod). Removal: with the game closed, `uv run rnw uninstall-mod rnw_exp_world_r7phac72kg` (or delete exactly that folder).

2026-10-23 probe 0.4.0 ([040](040-colonial-path-probe/README.md)): with EU5 closed (no `eu5.exe` process), `rnw probe-hooks` rewrote `generated/rnw_exp_probe_hooks` (21 files; the staged copy of 0.3.0 was removed first) and `rnw install-mod --replace` replaced exactly `mod/rnw_exp_probe_hooks` (21 of 21 identical). The mods in the profile are the same four folders as before, the times of `playsets.json`, `pdx_settings.json`, `continue_game.json` and `rnw_exp_hub` did not change. Removal as before: with the game closed, `uv run rnw uninstall-mod rnw_exp_probe_hooks`.


2026-10-23 audit candidate ([audit of N0 to N4](../docs/research/n0-n4-audit.md)): with EU5 closed (no `eu5.exe` process), `rnw world RNW1-0426C-SYW6B-MW73Y-C0050-P001G-B20 --install` added exactly one folder, `mod/rnw_exp_world_t3htedmcwr` (**RNW: Small continents T3HT**, 0.10.11, epoch 21, the reference world: 793 mod files and the two `.metadata` files; every mod file is byte-identical to the export made in the audit and the world's digest is the one pinned in `tests/golden_world.json`). It repairs what the audit found in the log of sitting 038 (the `province_definition:` scope, the titles of hidden events, the DLC monuments). Existing mods, `rnw_exp_hub`, `rnw_exp_probe_hooks`, `rnw_exp_world_kpjmspjsw3` and `rnw_exp_world_r7phac72kg`, and every profile-root file (`playsets.json`, `pdx_settings.json`, `continue_game.json`) were left as they were (their times did not change); no playset was edited (the owner enables the mod). Removal: with the game closed, `uv run rnw uninstall-mod rnw_exp_world_t3htedmcwr` (or delete exactly that folder).

2026-10-24 sea geography candidate ([041](041-sea-geography/README.md), [design](../docs/sea-geography.md)): with EU5 closed (no `eu5.exe` process), `rnw world RNW1-0426C-SYW6B-MW73Y-C0050-R00KR-D6G --install` added exactly one folder, `mod/rnw_exp_world_mxhxetfs3r` (**RNW: Small continents MXHX**, 0.10.12, epoch 22, the reference world: 793 mod files and the two `.metadata` files; every mod file is byte-identical to the export made for the digest pinned in `tests/golden_world.json`). It gives every coastal sea zone a port (and Bermuda and Saint Helena theirs back), names the water for its shape, gives it the game's topography and continues the game's ocean currents. Existing mods, `rnw_exp_hub`, `rnw_exp_probe_hooks`, `rnw_exp_world_kpjmspjsw3`, `rnw_exp_world_r7phac72kg` and `rnw_exp_world_t3htedmcwr`, and every profile-root file (`pdx_settings.json`, `continue_game.json`) were left as they were (their times did not change); no playset was edited (the owner enables the mod). Removal: with the game closed, `uv run rnw uninstall-mod rnw_exp_world_mxhxetfs3r` (or delete exactly that folder).


2026-10-24 lanes and closed ocean candidate ([042](042-lanes-and-closed-ocean/README.md), [design](../docs/sea-geography.md)): with EU5 closed (no `eu5.exe` process), `rnw world RNW1-0426C-SYW6B-MW73Y-C0050-T00YM-Q00 --install` added exactly one folder, `mod/rnw_exp_world_6rndxwdntf` (**RNW: Small continents**, 0.10.13, epoch 23, the reference world: 793 mod files and the two `.metadata` files; every mod file is byte-identical to the export made for the digest pinned in `tests/golden_world.json`). It closes the open ocean to ships as the game's is (36 zones of `ocean_wasteland`) and leaves 420 lanes of deep ocean with the currents of the game's replaced lanes. Existing mods (`rnw_exp_hub`, `rnw_exp_probe_hooks`, `rnw_exp_world_kpjmspjsw3`, `rnw_exp_world_mxhxetfs3r`, `rnw_exp_world_r7phac72kg`, `rnw_exp_world_t3htedmcwr`), `playsets.json`, `pdx_settings.json` and `continue_game.json` have the times they had. Removal as before: with the game closed, `uv run rnw uninstall-mod rnw_exp_world_6rndxwdntf`.

2026-10-24 strait crossings candidate ([043](043-strait-crossings/README.md), [design](../docs/sea-geography.md)): with EU5 closed (no `eu5.exe` process), `rnw world RNW1-0826C-SYW6B-MW73Y-C0050-W0813-G0TR8-CG --install` added exactly one folder, `mod/rnw_exp_world_5zovefqzyg` (**RNW: Small continents**, 0.10.14, epoch 24, the reference world: 792 mod files and the two `.metadata` files; every mod file is byte-identical to the export made for the digest pinned in `tests/golden_world.json`). It brings near landmasses together to straits and writes 6 crossing rows for generated lands into `adjacencies.csv`; the closed ocean and lanes of 042 are in it. Existing mods (`rnw_exp_hub`, `rnw_exp_probe_hooks`, `rnw_exp_world_kpjmspjsw3`, `rnw_exp_world_mxhxetfs3r`, `rnw_exp_world_r7phac72kg`, `rnw_exp_world_t3htedmcwr`, `rnw_exp_world_6rndxwdntf`), `playsets.json`, `pdx_settings.json` and `continue_game.json` have the times they had. Removal as before: with the game closed, `uv run rnw uninstall-mod rnw_exp_world_5zovefqzyg`.

2026-10-24 candidate 0.11.1 ([044](044-sea-sitting/README.md), C249-C250): with EU5 closed (no `eu5.exe` process), `rnw world RNW1-0826C-SYW6B-MW73Y-C005G-20813-G0HNQ-QV --install` added exactly one folder, `mod/rnw_exp_world_2lor7eti3p` (**RNW: Small continents**, 0.11.1, epoch 25, the reference world: 792 mod files and the two `.metadata` files; every mod file is byte-identical to the export made for the digest pinned in `tests/golden_world.json`). It gives the closed zones of the ocean no `combat` and `unit_stack` locator, as the game's own have none, and guards the lobby's scripted GUI against a country that is none; everything else is the 0.10.14 world's. Existing mods (`rnw_exp_hub`, `rnw_exp_probe_hooks`, `rnw_exp_world_kpjmspjsw3`, `rnw_exp_world_mxhxetfs3r`, `rnw_exp_world_r7phac72kg`, `rnw_exp_world_t3htedmcwr`, `rnw_exp_world_6rndxwdntf`, `rnw_exp_world_5zovefqzyg`), `playsets.json`, `pdx_settings.json` and `continue_game.json` have the times they had. Removal as before: with the game closed, `uv run rnw uninstall-mod rnw_exp_world_2lor7eti3p`.

2026-10-24 candidate 0.11.2 ([045](045-varied-societies/README.md), C251-C253): with EU5 closed (no `eu5.exe` process), `rnw world RNW1-080G0-00000-00006-G005G-40813-BM0FH-9J88 --install` added exactly one folder, `mod/rnw_exp_world_2r7bql6dk3` (**RNW: Continents 2R7B**, 0.11.2, epoch 26, continents seed 208 with every hearth's domain raising an extraordinary society: 792 mod files and the two `.metadata` files, all 794 hash like the manifest of the export). It holds a sea league, a highland confederation, a fractured realm and a sacred centre beside 4 great empires; the reference world of the epoch (`RNW1-0826C-SYW6B-MW73Y-C005G-40813-G0TQW-2Z`) is not installed. Existing mods (`rnw_exp_hub`, `rnw_exp_probe_hooks`, `rnw_exp_world_kpjmspjsw3`, `rnw_exp_world_mxhxetfs3r`, `rnw_exp_world_r7phac72kg`, `rnw_exp_world_t3htedmcwr`, `rnw_exp_world_6rndxwdntf`, `rnw_exp_world_5zovefqzyg`, `rnw_exp_world_2lor7eti3p`), `playsets.json`, `pdx_settings.json` and `continue_game.json` have the times they had (05:07 to 05:13, the owner's sitting). Removal as before: with the game closed, `uv run rnw uninstall-mod rnw_exp_world_2r7bql6dk3`.


2026-10-24 sitting fixes ([046](046-sitting-fixes/README.md), C257-C261): with EU5 closed (the session log records exit), added exactly one new folder, `mod/rnw_exp_world_bdi5rrmfyp` (**RNW: Continents BDI5**, 0.11.3, epoch 27, continents seed 210 with extraordinary chance 1000, code `RNW1-080G0-00000-00006-J005G-60813-BM0FX-JZYR`). All 815 installed files (813 mod files plus two metadata files) hash identically to the verified candidate under `local_data/sitting-fixes/app/generated/rnw_exp_world_bdi5rrmfyp/`; mod digest `650d92e74ea63ec7b08f823e6e05aa1f9f77c0f16dd792f614e0fcc44dcb2945`. Existing 9 profile-root files retain their hashes, and all 9,441 existing mod files retain their sizes and modification times; the old mod folders and playsets were preserved. No game launch. The epoch-27 reference world is recorded in `tests/golden_world.json` and stays local, uninstalled. Removal, with the game closed: `uv run rnw uninstall-mod rnw_exp_world_bdi5rrmfyp --user-dir USER_DIR`; the staged bundle stays under the project's ignored local data.


2026-10-24 N5 candidate ([047](047-region-keys/README.md), C262-C265): with EU5 closed, installed **RNW: Small continents 6RF2**, `mod/rnw_exp_world_6rf2nzt4dv` (0.11.4, epoch 28, reference code `RNW1-0826C-SYW6B-MW73Y-C005G-80813-G0Q8H-SZ`). All 816 files (814 mod files and two metadata files) hash identically to `local_data/n5/app/generated/rnw_exp_world_6rf2nzt4dv/rnw_exp_world_6rf2nzt4dv/`; mod digest `a05a8d4a8fe252f683613fdbc0951e022f18c2c4cefd353ea9ed91ea16ef0b46`. Nine existing profile-root files retain their hashes, and 10,256 existing mod files retain sizes and modification times; existing folders and playsets are preserved. No game launch. Exact removal command is in experiment 047; only `rnw_exp_world_6rf2nzt4dv` is removed, and the staged bundle stays local.

2026-10-24 probe retired (owner: *a third mod is too many; the player enables the map and nothing else*, [log](../docs/research/log.md)): with EU5 closed (no `eu5.exe` process), `rnw uninstall-mod rnw_exp_probe_hooks` removed exactly that one folder (0.4.0, 21 files) from `mod/`; `generated/rnw_exp_probe_hooks` was deleted and the code that wrote it (`eu5_probe.py`, `rnw probe-hooks`, `tests/test_probe.py`) with it. `playsets.json`, `pdx_settings.json` and `continue_game.json` have the hashes they had; the RNW playset still names the folder, which the launcher drops. Left in `mod/`: `rnw_exp_hub` and the eight `rnw_exp_world_*` folders. No probe is built or installed again: see the rule *One mod: the map* in `AGENTS.md`. The earlier entries about the probe describe historical installations.

2026-10-24 L1 candidate ([048](048-localization/README.md), C268-C274): with EU5 closed (no `eu5.exe` process), `rnw world RNW1-0826C-SYW6B-MW73Y-C005G-A0813-G0PJF-6F --install` added exactly one folder, `mod/rnw_exp_world_2o74n3gmdn` (**RNW: Small continents 2O74**, 0.11.5, epoch 29, the reference world). All 814 mod files are byte-identical to the reference export under `local_data/l1/reference/`. The nine profile-root files keep their hashes and none of the 9,420 existing mod files changed size or time; the folders left in `mod/` before were `rnw_exp_hub` and eight `rnw_exp_world_*` (the 0.11.3 and 0.11.4 candidates `bdi5rrmfyp` and `6rf2nzt4dv` were no longer there). No playset was edited (the owner enables the mod). Removal: with the game closed, `uv run rnw uninstall-mod rnw_exp_world_2o74n3gmdn`.


2026-10-25 seeded land origin ([050](050-seeded-land-origin/README.md), C286–C287): with EU5 closed, installed exactly two new folders: `mod/rnw_exp_seeded_land_release` (**RNW: Small continents BSB7**, 0.12.1, epoch 31, 816 files including metadata) and `mod/rnw_exp_generator_0121` (**Random New World: generator 0.12.1 (offline verified)**, 3,254 files). Both are hash-identical to their prepared candidates. The world uses epoch 31 (`RNW1-0826C-SYW6B-MW73Y-C0060-20813-R0JKE-XJ`, 814 non-metadata files, digest `d07aed4acb7690f15d70bed95ba6e1ff30d8f11c29e2be8c169cd9fb9172da15`) and needs no companion mod. The new generator folder holds no game content; launch its `Random New World Generator.exe`, without enabling it in a playset. The existing `rnw_exp_hub` and every existing mod remain: all 8,044 existing mod files keep sizes and modification times; all nine profile-root files keep hashes. No settings, saves, library entries or playsets were changed. The isolated Windows generator self-test passes; no EU5 launch. Remove exactly these candidates with `uv run rnw uninstall-mod rnw_exp_seeded_land_release --user-dir USER_DIR` and `uv run rnw uninstall-mod rnw_exp_generator_0121 --user-dir USER_DIR`, with the game closed. Raw audit and installation evidence stays in ignored `local_data/japan-island/`.


2026-10-25 main generator update (owner: “Собери в игру”, C288): updated the existing `mod/rnw_exp_hub` from 0.12.0 to **0.12.1**, rather than requiring the separate candidate folder. All **3,254** installed files match the prepared canonical hub; its metadata and embedded package version agree. The prior hub is backed up byte for byte outside the profile at ignored `local_data/japan-island/hub-backup-before-main-0.12.1/` (3,254 checked files). All nine profile-root hashes and the 3,254 other-mod file size/time records are preserved; the two existing mod folders stay the same. No world, library record, save, playset or game-installation file was changed. The installed Windows generator's offscreen window/native/world-code self-test passes in the isolated Wine prefix; EU5 was not launched. The separate `rnw_exp_generator_0121` folder was not removed. Exact removal of the main generator, if requested: `uv run rnw uninstall-mod rnw_exp_hub --user-dir USER_DIR`. Installation and self-test reports remain under ignored `local_data/japan-island/main-hub-*`.


2026-10-25 continuous map wrap ([051](051-wrap-continuity/README.md), C289–C291):
updated the existing main `mod/rnw_exp_hub` **0.12.1 → 0.12.2** (3,254 files,
all hash-verified against the canonical package), with a verified 3,254-file
backup at ignored `local_data/wrap-continuity/hub-backup-before-0.12.2/`. Added
only `mod/rnw_exp_wrap_continuity`, **RNW: Small continents SEOH**, epoch 32,
code `RNW1-0826C-SYW6B-MW73Y-C0060-40813-G11P6-36` (815 files including metadata;
813 non-metadata files, digest `1621ae318330529795f46ebd8a43e78e92b8e48c78b58925903edb5203a486cc`).
The world's final raster has a 2,109,356-pixel passable landmass crossing the seam
and 74 wrapped road strips. All nine profile-root hashes, 6,442 other-mod file
size/time records and six previous mod folders are preserved. The installed
Windows generator passes its isolated offscreen self-test; new cylindrical
sample bytes match Linux. No EU5 launch, playset edit, existing-world replacement,
library change or save change. Exact removal with EU5 closed: `uv run rnw
uninstall-mod rnw_exp_wrap_continuity --user-dir USER_DIR`; removing the main
hub, only if requested, is `uv run rnw uninstall-mod rnw_exp_hub --user-dir USER_DIR`.
The separate old generator candidate is preserved. Logs, backup and audit data
remain under ignored `local_data/wrap-continuity/`.


2026-10-25 physical seam / coast candidate ([052](052-physical-seam-and-coasts/README.md),
C293–C296): main `mod/rnw_exp_hub` **0.12.2 → 0.12.3** (all 3,254 files checked),
with a checked 3,254-file backup at ignored
`local_data/physical-seam/hub-backup-before-0.12.3/`. Added only
`mod/rnw_exp_physical_seam`, **RNW: Supercontinent MKEA**, epoch 33,
code `RNW1-081WG-1HAWD-H0XFH-T0060-60840-3C082-243AG-0C700-KHRXR`:
826 checked files including metadata, 824 non-metadata files, digest
`883e1abf7c211cdcefe2e6b822b1d56fcb5c3078ef23f13959094477197a0e7b`.
It retains the observed seed/shape/density/empire parameters, fixes noise precision
and includes eight periodic heightmap placements. Nine profile-root hashes,
4,052 other-mod file size/time records and three old folders are preserved.
The active old world is not patched; the hub carries no game assets. No game
launch, process control, playset/save/library edit or installation-file write.
Installed Windows self-test and precision sample pass; engine appearance remains
unverified. Exact removal with EU5 closed: `uv run rnw uninstall-mod
rnw_exp_physical_seam --user-dir USER_DIR`; main hub removal, only if wanted:
`uv run rnw uninstall-mod rnw_exp_hub --user-dir USER_DIR`. The local backup and
prepared candidate remain outside the profile.


2026-10-25 reinstallation at the owner's explicit request (C297): the profile no
longer contained `mod/rnw_exp_physical_seam`. Reinstalled **RNW: Supercontinent MKEA**,
0.12.3 / epoch 33, from the verified local export through an incoming copy and one
rename. All **826** installed files match the export manifest; non-metadata digest
remains `883e1abf7c211cdcefe2e6b822b1d56fcb5c3078ef23f13959094477197a0e7b`.
Nine profile-root hashes, 6,528 existing mod-file size/time records and three old
mod folders are preserved. A retired old world inside `.rnw-install/retired/`
was deliberately left untouched; no installer sweep was run. No game launch,
process control, playset, save, library or generator update. Exact removal with
EU5 closed remains `uv run rnw uninstall-mod rnw_exp_physical_seam --user-dir USER_DIR`.
Evidence: ignored `local_data/physical-seam/reinstalled.json`.


2026-10-25 TR46 removed-coast correction ([054](054-tr46-coast-footprint/README.md),
C304–C308): with EU5 closed, added exactly one visible world folder,
`mod/rnw_exp_tr46_coast`, **RNW: Continents 56AP**, generator **0.12.4 / epoch 34**,
code `RNW1-040XN-DR20S-1RQ4T-Z0060-801CM-6D0`. All **827** mod files, metadata
included, match the verified export; the 825-file non-metadata digest is
`b8a8417db97aec4e429d034b854f73575c3be296a5e57d5eadc5c175b958a853`.
This retains TR46's exact seed and settings and corrects the old coast's offshore
height/material and water-colour/foam footprint. It does not repair the dateline
crack or river serialization, and its appearance has not been observed in game.

Updated the existing main `mod/rnw_exp_hub` **0.12.3 → 0.12.4**, all **3,254**
files hash-verified against the final Windows package, with package and metadata
versions matching. The old generator's 3,254 files have a checked backup outside
the profile at ignored `local_data/tr46-boundary/hub-backup-before-0.12.4/`.
The swap also retains the old hub at
`mod/.rnw-install/retired/rnw_exp_hub_before_coast_0124/`; existing retired
content was not swept. The generator hub contains no game content.

Nine existing profile-root files retain hashes; 4,061 other-mod files retain
sizes and modification times; all three prior visible mod folders remain.
Original TR46, saves, playsets, settings and library records were preserved.
No game launch, process control or publication. Evidence and exact installed
paths: ignored `local_data/tr46-boundary/installed.json`.
Exact candidate removal, with EU5 closed: remove only the profile folder
`mod/rnw_exp_tr46_coast/`. Do not sweep other retired worlds. The generator can
be restored from the verified external backup if separately requested; no
rollback or removal was performed here.


2026-10-25 wrapped river serialization ([055](055-wrap-river-raster/README.md),
C309–C312): added new `mod/rnw_exp_tr46_rivers`, **RNW: Continents R7SE**,
version **0.12.5 / epoch 35**, code
`RNW1-040XN-DR20S-1RQ4T-Z0060-A01VN-AKG`. All **827** mod files match the
verified export; its 825-file nonmetadata digest is
`b392f2c9a5f29425f6765cdb2b43e84326af89697186a1a0ffdac22da95b972b`.
Only rivers.png differs from the 0.12.4 coast candidate, at 12 drawing markers.
No existing TR46 world or save was rewritten.

Updated main `mod/rnw_exp_hub` **0.12.4 → 0.12.5**, all **3,256** files checked
against the final Windows package. The old 3,254-file hub has a checked external
backup at ignored `local_data/tr46-boundary/hub-backup-before-0.12.5/` and is
retained at `mod/.rnw-install/retired/rnw_exp_hub_before_river_0125/`. No retired
sweep. Nine profile-root hashes, 8,142 other-mod file size/time records and all
five prior mod-directory entries (including the hidden staging directory) are
preserved. Playsets, settings, saves and library records are untouched.

A later owner session left an unterminated debug log: the log-only session helper
reports `played`, but repeated live-process checks find no EU5 or Wine process.
Installation uses that live absence; the stale log is not rewritten. The later
session's logs were copied separately under ignored
`local_data/tr46-boundary/later-session-20261025-1637/`; they are not substituted
for the original TR46 campaign evidence. No game launch or process control.
Exact installation audit: ignored `local_data/tr46-boundary/rivers-installed.json`.
Removal, with EU5 closed: remove only `mod/rnw_exp_tr46_rivers/`. Restoring the
old hub from the checked backup is a separate action; no rollback was performed.


2026-10-25 primary terrain wrap ([056](056-primary-terrain-wrap/README.md),
C313–C316): with EU5 closed (log and live-process checks agree), added new
`mod/rnw_exp_tr46_terrain`, **RNW: Continents KUIG**, generator **0.12.6 / epoch
36**, code `RNW1-040XN-DR20S-1RQ4T-Z0060-C05RD-5A0`. All **835** mod files,
metadata included, match the export; its 833-file nonmetadata digest is
`9b5a912ec9908dba4969164896b3a85844a151eeee53eecd8f8e1934cf15c3d2`.
It keeps the exact TR46 seed/settings and the 0.12.4 coast / 0.12.5 river fixes,
and uses padded primary heightmap sources across the boundary. Its rendered
seam remains unobserved; this is an offline-verified candidate.

Updated the main `mod/rnw_exp_hub` **0.12.5 → 0.12.6**, all **3,256** files
hash-verified against the Windows package, with matching source/dependency/
package/metadata versions. The old hub has a verified 3,256-file external backup
at ignored `local_data/tr46-boundary/hub-backup-before-0.12.6/` and is retained
at `mod/.rnw-install/retired/rnw_exp_hub_before_terrain_0126/`. No retired sweep.
Nine root-file hashes, 12,223 other-mod size/time records and six prior directory
entries remain exact. All prior worlds, saves, playsets, settings and library
records are preserved; no game launch or process control was performed.

Exact local audit: ignored `local_data/tr46-boundary/terrain-installed.json`.
Removal, with EU5 closed: remove only `mod/rnw_exp_tr46_terrain/`. Restoring the
old hub is a separate action; no rollback or removal was performed here.

2026-10-25 maritime geography ([057](057-local-sea-routes/README.md), C317–C320):
with EU5 closed (log and live-process checks agree), added new
`mod/rnw_exp_tr46_maritime`, **RNW: Continents BU2A**, generator **0.12.7 / epoch
37**, code `RNW1-040XN-DR20S-1RQ4T-Z0060-E02AN-B0G`. All **835** mod files
match the export, metadata included. Its 833-file nonmetadata digest is
`9bea353cf4d9b7ee7fee6500c944e45c39cd5e23b57454299fa61edf6d41746e`.
The exact TR46 seed/settings retain full mainland wrap and the coast/river/
terrain corrections, with local sea routes, connected closed-water zoning and
access-preserving script replacements. Engine navigation/voyage appearance
remains unobserved.

Updated main `mod/rnw_exp_hub` **0.12.6 → 0.12.7**, all **3,258** files
hash-verified against the Windows package and its source/dependency/metadata
versions. The previous **3,256** files are checked in the external ignored
`local_data/tr46-maritime/hub-backup-before-0.12.7/` and retained at
`mod/.rnw-install/retired/rnw_exp_hub_before_maritime_0127/`. No retired sweep.
Nine profile-root hashes, 16,314 other-mod file size/time records and seven
prior directory entries remain exact. Existing worlds, saves, playsets, settings
and library records are preserved. No game launch or process control.

Exact local audit: ignored `local_data/tr46-maritime/installed.json`.
Removal, with EU5 closed: remove only `mod/rnw_exp_tr46_maritime/`. Restoring
the old hub is a separate action; no rollback/removal was performed here.


2026-10-25 impassable highlands ([058](058-impassable-highlands/README.md), C321–C324):
with EU5 closed (log/live checks agree), added new `mod/rnw_exp_tr46_highlands`,
**RNW: Continents LSI3**, **0.12.8 / epoch 38**,
`RNW1-040XN-DR20S-1RQ4T-Z0060-G00F6-A2G`. All **835** files hash-verified;
833 nonmetadata files digest
`69cafca4b98adfcfaa8fd0fec8ea352be9ce0a6fb851ab5c9dbfdf77df1b6392`.
It retains exact TR46 seed/settings, the prior maritime/coast/river/wrap fixes,
and adds compatible impassable units and mountain height detail. Administrative
regrouping also rebinds generated native culture/religion and dependent setup;
this is a new start, not a modification of the original observer world/save.
Final game appearance remains unobserved.

Updated main `mod/rnw_exp_hub` **0.12.7 → 0.12.8**, **3,262** files checked
against the Windows package and source/dependency/metadata versions. The old
**3,258** files are externally backed up under ignored
`local_data/tr46-highlands/hub-backup-before-0.12.8/` and retained at
`mod/.rnw-install/retired/rnw_exp_hub_before_highlands_0128/`. No retired sweep.
Nine root-file hashes, 20,405 other-mod size/time records and eight prior folder
entries are preserved. Existing worlds, saves, playsets, settings and library
records remain intact. No game launch, process control or publication.

Exact audit: ignored `local_data/tr46-highlands/installed.json`.
Removal with EU5 closed: remove only `mod/rnw_exp_tr46_highlands/`; hub rollback
is a separate action, not performed. The final full check still has 18 unrelated
Workshop-text failures from `0735263`; all map tests and local reproduction pass
(058 records the precise scope).

2026-10-25 continuous Tordesillas longitude ([062](062-tordesillas/README.md), C341–C344):
with EU5 closed (log and live-process checks agree), added new `mod/rnw_exp_tr46_treaty`,
**RNW: Continents QW6O**, **0.12.9 / epoch 39**,
`RNW1-040XN-DR20S-1RQ4T-Z0060-J01KM-KKG`. All **840** files hash-verified;
836 nonmetadata files digest
`33ef2ed83f6e12cb6d074793bf274dfc492c967ea68bcfdcb3499ce299cf64bd`.
It retains exact TR46 seed/settings, the prior highlands/maritime/coast/river/wrap fixes,
and adds continuous New World longitude coordinates across the raster seam for Tordesillas
side selection, line moves, side-swap estimates, map shading and final province claims.
All 831 other nonmetadata files (geography, terrain, rivers, countries, pops, diplomacy)
are byte-identical to the previous candidate. Final game appearance and treaty events
remain unobserved.

Updated main `mod/rnw_exp_hub` **0.12.8 → 0.12.9**, **3,264** files checked
against the Windows package and source/dependency/metadata versions. The old
**3,262** files are externally backed up under ignored
`local_data/tr46-treaty-fix/hub-backup-before-0.12.9/` and retained at
`mod/.rnw-install/retired/rnw_exp_hub_before_treaty_0129/`. No retired sweep.
Nine root-file hashes, 24,498 other-mod size/time records and nine prior folder
entries are preserved. Existing worlds, saves, playsets, settings and library
records remain intact. No game launch, process control or publication.

Exact audit: ignored `local_data/tr46-treaty-fix/installed.json`.
Removal with EU5 closed: remove only `mod/rnw_exp_tr46_treaty/`; hub rollback
is a separate action, not performed.

2026-10-26 map object VFX locator completion ([tr46-observer-audit](../docs/research/tr46-observer-audit.md), C348):
with EU5 closed (process check confirmed), added new `mod/rnw_exp_tr46_vfx`,
**RNW: Continents 3TTE**, **0.13.1 / epoch 40**,
`RNW1-040XN-DR20S-1RQ4T-Z0060-J01KM-KKG` (same TR46 seed/settings). All **840** files
hash-verified. It retains all previous geography, terrain, relief, river, maritime, and
Tordesillas wrap fixes, and supplies the 21 missing `vfx` locators for `rnw_ocean_*`
locations in `generated_locators_vfx.txt` (30,565 locations total, 100% complete).
Updated main `mod/rnw_exp_hub` **0.12.9 → 0.13.1** via `packaging/hub.py --replace`
and `rnw install-mod --replace`. Existing worlds (`rnw_exp_tr46_treaty` and prior),
playsets, settings, saves and library records are preserved. No game launch or process control.
Removal with EU5 closed: `uv run rnw uninstall-mod rnw_exp_tr46_vfx --user-dir USER_DIR`.

2026-10-26 generator GUI update (owner request: "Обнови установленный генератор в игру"):
updated main `mod/rnw_exp_hub` (version **0.13.1**, **3,264** files) in the normal profile with the latest generator interface improvements from commit 59a052c (preview zoom and drag fix on World tab, About dialog with links and translations across all eleven languages). Built via `packaging/hub.py --replace` and installed via `rnw.app.install.install(..., replace=True)`. All 3,264 installed files match `dist/rnw_exp_hub` (19 files updated, 3,245 identical). The prior hub is backed up byte for byte outside the profile at ignored `local_data/hub-update-20261026/hub-backup-before-gui-update/` (3,264 checked files). All 9 profile-root hashes and 1,639 other-mod file size/time records across the two existing worlds (`rnw_exp_world_657q5j3q3n` and `rnw_exp_world_dsnlfhrxqb`) are preserved; no playset, save, or library record changed. The installed Windows generator passes its offscreen window/native/world-code self-test under isolated Wine (`Random New World 0.13.1: window, native kernels and world codes work`). No game launch or process control.


2026-10-26 completed ocean courses ([064](064-ocean-course-ends/README.md), C349–C352):
with EU5 closed (logs and live check), installed new `mod/rnw_exp_657q_lanes`,
**RNW: Supercontinent EVXP**, **0.13.2 / epoch 41**, same seed/settings as 657Q,
`RNW1-081RF-FZCZT-X8CJN-T006G-40860-2AG63-YG1W8-8G3GH-149XR-08TM0-33AGE-Y`.
All **820** installed files hash-verified. The owner's revealed-world preference
is retained; 818 nonmetadata files have digest
`2b9d21108311b1aa441313e63a7e093a94a32ce36115a7dab767c9c4cb60d196`.
The canonical covered export has 838 nonmetadata files, digest
`cc1ba4e7fe06c9cf11a15c5a6831057eb3e9671fbc71f8e3ee7b8d86fcac24ec`.

Updated only generator hub `mod/rnw_exp_hub` **0.13.1→0.13.2**, all **3,264**
files verified, including source/package/metadata versions. Prior hub is backed
up byte for byte at ignored `local_data/657q-lanes/hub-backup-before-0.13.2/`
and retained at `mod/.rnw-install/retired/rnw_exp_hub_before_lanes_0132/`;
no retired-folder sweep. Windows offscreen self-test and lane parity pass.
Preserved all **1,639** other-mod file size/time records across the original
657Q and DSNL worlds, **nine** profile-root hashes and **seven** library records.
No existing world, save, playset, setting or library entry was changed. No game
launch, process control or publication. Exact audit: ignored
`local_data/657q-lanes/installed.json`.

Removal with EU5 closed: remove only `mod/rnw_exp_657q_lanes/`, or use
`uv run rnw uninstall-mod rnw_exp_657q_lanes --user-dir USER_DIR`.
Hub rollback is a separate action, not performed.

2026-10-26 EVXP library-registration correction (C353): moved only the
unreferenced `mod/rnw_exp_657q_lanes/` to standard library folder
`mod/rnw_exp_world_rbsvu4fogp/` and registered the verified bundle, atlas,
previews, code and record in the active generator library. Display name stays
**Supercontinent EVXP**, version 0.13.2 / epoch 41. All 820 files checked;
only metadata id changed. Original 657Q/DSNL, seven prior library records,
4,903 other-mod size/time records and nine profile-root hashes preserved.
No save/playset/settings/map change or game launch.
Updated removal: `uv run rnw uninstall-mod rnw_exp_world_rbsvu4fogp --user-dir USER_DIR`.
Audit: ignored `local_data/657q-library/registered.json`.

2026-10-26 automatic installed-world recovery ([065](065-installed-world-recovery/README.md), C354–C356):
updated only `mod/rnw_exp_hub` **0.13.2→0.13.3**. All **3,266** installed files
hash-verified against `build/windows/world-recovery-installed/rnw_exp_hub`;
all Python sources, type stubs and translation catalogs match the current source.
The first source guard stopped before profile writes when a concurrently saved
maps-panel change differed; the final package includes that fix and passes its
Windows offscreen self-test and recovery parity.

Prior **3,264-file** hub is backed up byte for byte under ignored
`local_data/world-recovery/hub-backup-before-0.13.3/` and retained at
`mod/.rnw-install/retired/rnw_exp_hub_before_recovery_0133/`; no retired sweep.
The immediate installation baseline had **one library record**, **820 files**
in the existing EVXP mod and **nine profile-root files**; all remain exact.
These counts describe that snapshot. No map mod was created, renamed, removed
or edited by this update. Original EVXP is still `rnw_exp_world_rbsvu4fogp`.
A subsequent read-only check sees an independently generated native 0.13.3 world
with a matching 29-file recovery receipt. No game launch, process control,
playset/settings/save change or publication. Audit: ignored
`local_data/world-recovery/installed.json`.
Hub rollback is a separate action, not performed; EVXP removal stays as above.

2026-10-28, **0.13.18 / epoch 55 — visual wrap workaround removed** (C416;
[dedicated dossier](../docs/research/map-wrap-dossier.md)). Installed new
**RNW: Vanilla terrain placement**, `mod/rnw_exp_world_35yxpmsi2m`, **846 files
verified**, with complete entries in both native and Windows libraries. Canonical
reference: 835 files, SHA-256
`e694e0b479e29280afe1a40d50d3103c49237b932c28eb2306adad6ec44bbbd9`, code
`RNW1-081RF-FZCZT-X8CJN-T006H-40860-2AG63-YG1W8-8G3GH-149XR-08TM0-32CDS-0`.
Only terrain2 changes from the previous reference; river/location/route/setup files
are exact. Existing QUXQ's **862 hashes** and **nine profile-root hashes** remain
unchanged. No save or playset edit; the candidate is a separate world, not a campaign
migration.

Built and self-tested the Windows generator, then installed hub **0.13.18** after
EU5 was closed. Its actual pre-update metadata was **0.13.16**; its **3,274-file**
copy is retained at
`.rnw-hub-backups/0.13.16-1793160623899843015` beneath the profile. Installed hub
files and current Python/catalog sources were verified by `update_local_hub`.
The first installation attempt had correctly stopped while EU5 was running;
no process was launched, closed or controlled to complete delivery. The Windows
offscreen self-test runs the generator only, not EU5.

Audits and full check outputs remain ignored under `local_data/quxq-wrap/audit/`;
new candidate under `local_data/quxq-wrap/release/`. Local game contract tests:
12 pass, 2 optional long checks skip. Game appearance of this rollback is untested.
Exact removal, when requested:
`uv run rnw uninstall-mod rnw_exp_world_35yxpmsi2m --user-dir USER_DIR`.

2026-10-28, **0.13.19 / epoch 56 — independent seam watersheds** (C417;
[separate dossier](../docs/research/map-wrap-dossier.md#approved-watershed-policy-01319--epoch-56-c417)).
Installed new **RNW: Independent seam watersheds**, `mod/rnw_exp_world_nmi2sayogz`,
**846 files verified**, and complete entries in both native and Windows libraries.
Code: `RNW1-081RF-FZCZT-X8CJN-T006H-60860-2AG63-YG1W8-8G3GH-149XR-08TM0-311X4-9`.
Canonical reference: **835 files**, SHA-256
`30f266abefbdae047540bb6ed9329fd00229b403743c6ebe564f2dc6c6ee7586`.
Independent PNG read-back verifies 328 real river outlets and lossless serialization;
11 location/route/locator files match the previous reference.

Generator-only hub updated **0.13.18→0.13.19** by `update_local_hub`, with installed
source/catalog verification and a passing Windows offscreen generator self-test.
Backup beneath the profile:
`.rnw-hub-backups/0.13.18-1793161726304827036`.
Three synthetic river cases agree byte for byte between Linux and the installed
Windows generator. All **862 QUXQ hashes**, **846 previous-candidate hashes** and
**nine profile-root hashes** are preserved; both library copies load correctly.
EU5 was closed; no launch, game input, existing-world replacement, save or playset
change. In-game appearance of the new rivers is unobserved.
Audit: ignored `local_data/seam-watersheds/` (written-audit, full-check, local-check,
platform parity, candidate and installation reports). Exact removal when requested:
`uv run rnw uninstall-mod rnw_exp_world_nmi2sayogz --user-dir USER_DIR`.

2026-10-28, **0.13.20 / epoch 57 — prior visual wrap extension restored** (C418;
[dedicated dossier](../docs/research/map-wrap-dossier.md#visual-source-extension-restored-01320--epoch-57-c418)).
Installed new **RNW: Restored visual wrap**, `mod/rnw_exp_world_7yzo7v4bu5`,
**862 files verified**, and complete entries in both native and Windows libraries.
Code: `RNW1-081RF-FZCZT-X8CJN-T006H-80860-2AG63-YG1W8-8G3GH-149XR-08TM0-37C66-3`.
Canonical reference: **851 files**, SHA-256
`de9fa8ae001c436bf3a5b6fb90ea342787069da4c326cdf84e0c8ec8d98e9995`.
Only terrain2 differs from 0.13.19; river bytes/statistics and all other world
content remain exact. The eight periodic source extensions preserve every
original level-zero sample and reproduce their opposite halos exactly.

Generator-only hub updated **0.13.19→0.13.20** with source/catalog and installed
copy verification; Windows offscreen generator self-test passes. Backup beneath
the profile: `.rnw-hub-backups/0.13.19-1793163552140074180`.
The initial attempt stopped while EU5 was running; final delivery succeeded only
after it was closed, without agent process control. The four existing worlds
(**3,400 files**, including QUXQ and the owner's newer world) and **nine
profile-root hashes** are preserved. Both new library copies load correctly.
No existing-world, save or playset replacement, EU5 launch or game input.
Restored-candidate rendering remains unobserved.

Verification: 2,116 Python tests pass/14 skip, 23 Rust tests pass, clean format,
lint and types. Audit: ignored `local_data/wrap-visual-restored/` (written-audit,
full-check, Windows self-test, candidate, installation and delivery reports).
Exact removal when requested:
`uv run rnw uninstall-mod rnw_exp_world_7yzo7v4bu5 --user-dir USER_DIR`.

2026-10-28, **0.13.21 / epoch 58 — complete sacred-centre governments**
(C424; [correction evidence](../docs/research/observer-01320-audit.md#implemented-correction--01321--epoch-58-c424)).
Installed new **RNW: Complete sacred-centre governments**,
`mod/rnw_exp_world_5fpdl42jbl`, **862 files hash-verified**, with complete
recovery metadata and entries in both native and Windows generator libraries.
Code: `RNW1-081RF-FZCZT-X8CJN-T006H-A0860-2AG63-YG1W8-8G3GH-149XR-08TM0-3BKDH-D`.
The independently reproduced canonical reference has **851 files**, SHA-256
`f85cb19da0d6b78f5d93d8d15dad87d50c3bf5aa7edcf6023725fc31f71f5e25`.
Only UUV's two initial government blocks change; all **850** other canonical
file hashes match 0.13.20. This is a separate world, not a save migration.

Updated the existing generator-only hub **0.13.20→0.13.21** through
`update_local_hub`, with current-source/package/installed-copy verification
and a passing isolated Windows generator self-test. All **3,274** hub files
are verified. The former hub's **3,274 files** remain under the profile at
`.rnw-hub-backups/0.13.20-1793177280743500399`.
The installed Windows and Linux generators agree on actual installed-game
government calibration and the synthetic country writer's bytes.

World installation hash-preserved all **4,262 files** of the five existing
world mods, the updated hub and **nine profile-root files**. Both copied
library entries and the recovery bundle load correctly. EU5 was closed;
no EU5 launch/control, existing-world replacement, save, setting or playset
change. New in-game acceptance remains unobserved.
Audit: ignored `local_data/theocracy-init/` (full/local checks, output comparison,
independent reproduction, Windows parity, world installation and hub reports).
Exact removal when requested, with EU5 closed:
`uv run rnw uninstall-mod rnw_exp_world_5fpdl42jbl --user-dir USER_DIR`.


2026-10-28, **0.13.22 / epoch 59 — EU5 1.4.5 + Across the Pillars**
(C425–C427; [compatibility audit](../docs/research/compatibility-1-4-5.md)).
Installed **RNW: EU5 1.4.5 + DLC**, `mod/rnw_exp_world_jzrscmin4p`,
**878 files hash-verified**, with complete recovery metadata and complete entries
in both native and Windows generator libraries. Code:
`RNW1-081RF-FZCZT-X8CJN-T006H-C0860-2AG63-YG1W8-8G3GH-149XR-08TM0-33VNG-D`.
The independently reproduced covered reference has **867** nonmetadata files,
SHA-256 `23c0437734288ffa913061f627838855c97962185fe939da18b313ccb1bd9c85`.
All **851** former canonical files are exact; only sixteen DLC text overrides
are added. The installed candidate follows the owner's revealed-world setting.

Updated the generator-only hub **0.13.21→0.13.22** using `update_local_hub`,
with source/package/installed-copy verification and passing isolated Windows
generator self-test. Its **3,274 files** are verified. The previous hub remains
at `.rnw-hub-backups/0.13.21-1793214280813313914` beneath the normal profile.
Linux and the installed Windows generator agree on the complete current
655-consumer inventory and the synthetic expedition rewrite.

World installation hash-preserves all **5,124 files of six existing worlds**,
the updated hub and **nine profile-root files**. No game installation, existing
world, playset, save or setting was edited. EU5 was closed; no game launch or
control. Adapted DLC gameplay remains unobserved. This candidate is a separate
world, not a migration for old saves. Audits: ignored `local_data/compat-145/`.
Exact removal when requested, with EU5 closed:
`uv run rnw uninstall-mod rnw_exp_world_jzrscmin4p --user-dir USER_DIR`.

2026-10-29, **1.0.0 release candidate — final CI Windows hub** (C435).
Installed the hub from the [release workflow artifact](https://github.com/Sir-Starch/eu5-random-new-world/actions/runs/40781022865), pinned to candidate `5645d763f81f23acd4f065ab110aab7a7c9165b1`. The downloaded archive checksum and package/source audit passed. `update_local_hub.py --candidate` verified current Python/catalog sources, ran the isolated Windows GUI/native/world-code self-test under Wine, and installed **3,272 files**. The previous same-version local build is preserved beneath the normal profile at `.rnw-hub-backups/1.0.0-1793232100930439192`. This replaced only the generator hub; no EU5 launch/control, world, playset, save or setting change.

The separate **878-file** world candidate `rnw_exp_world_l2ukzb7ihj` and its entries in both generator libraries remain local to the profile. World code: `RNW1-081RF-FZCZT-X8CJN-T0400-00860-2AG63-YG1W8-8G3GH-149XR-08TM0-37FSE-J`. Its epoch-59 reference has 867 nonmetadata files and digest `23c0437734288ffa913061f627838855c97962185fe939da18b313ccb1bd9c85`. Neither this world nor its generated game data is part of a public archive. Audit and receipts remain under ignored `local_data/release-1.0.0/`.

2026-10-29, **1.0.0 public hub identity** (C438).
Updated the existing `mod/rnw_exp_hub` to display **Random New World (RNW)**
with permanent metadata ID **`sirstarch.randomnewworld`**. The folder remains
`rnw_exp_hub`. Reused the audited 0b34dbd CI runtime; only
`.metadata/metadata.json` differs from that candidate. The standard updater
passed its candidate/source audit and isolated Wine GUI/native/world-code
self-test, installed and verified all **3,272 files**, and retained the former
hub at `.rnw-hub-backups/1.0.0-1793234743835704438`. Future updates accept both
the former internal ID and the permanent ID. No EU5 launch/control or world,
playset or save edit.

2026-10-30, **1.1.0 development / pending epoch 60 — resource frequency sliders**.
Installed new **RNW: Resource frequencies**, `mod/rnw_exp_world_5o4wtpm757`,
**898 files hash-verified**, on EU5 1.4.6 / Steam build **26300913**. Its code sets
maize/iron to 3×, fish to 0.5× and coal to 0; all 34 ordinary resources have independent
controls in both windows and all eleven languages. The 867 nonmetadata files have
SHA-256 `18ded1367dc9155b4784773754d348d7f23b05bee2760fe7e9d8205ac52db2fc`.
Native and Windows/Proton libraries both contain complete records and recovery assets.
The candidate keeps the normal covered-world presentation. All eleven pre-existing
mod directories and nine profile-root files are preserved; no playset/save/setting
change, existing-world replacement or EU5 launch/control.

The full-export comparison changes only `location_templates.txt`, preserves all
non-resource template attributes and Old World resource assignments, and measures
maize **501→983**, iron **76→140**, fish **350→236**, coal **13→0**. The default-weight
867-file reference retains `23c04377…bd9c85`. Full checks pass: **2,215 Python tests**
(15 optional skips), **23 Rust tests**, format/lint/types; desktop checks pass **13
Vitest tests**, **5 Rust shell tests**, types and production build. The read-only
installed-game suite passes **13 tests** (two opt-in skips). Both native self-tests
and the Windows hub's offscreen window/native/code and shell/bridge self-tests pass.

The standard updater installed the **1.1.0** generator-only hub into this profile's
`mod/rnw_exp_hub`, after source/catalog/package and installed-copy verification.
Previous hub: `.rnw-hub-backups/1.0.0-1793357953112577661`. The cached local build's
Windows wheel SHA-256 is `70ba3585c83adfeb037e189d0e4d1993d78b588fda0c5b55272bfb1f73598a73`.
This is an unpublished development build, not a 1.1.0 release. Exact source and
working diff, export comparisons, screenshots, build/self-test logs and installation
receipt remain under ignored `local_data/resource-sliders/`; the hub candidate is
under `local_data/hub-updates/1.1.0-1793357868762179148/`.

Independent pending-epoch reference reproduction passes on build 26300913
(`RNW_REPRODUCE=1`, 867 files, `23c04377…bd9c85`). The installed Windows generator
also passes the specific 34-resource settings/code/weight/catalog parity check.


2026-10-30, **1.1.0 development — responsive world selection and refreshed README** (C446).
[V-EXEC] Full checks pass: **2,218 Python tests** (15 optional skips), **23 native Rust
tests**, **14 Vitest tests**, **5 Rust shell tests**, format/lint/types and the production
build. The installed-game read-only suite passes **13 tests** (two opt-in skips) on build
**26300913**. Native and Windows/Wine window/native/code and shell/bridge self-tests pass;
a Windows same-size rewrite with restored mtime also invalidates its file hash. See the
[window guide](../docs/gui-design.md#9-the-tauri-window) for scoped responsiveness measurements.

The current source/catalog/package audit and standard updater verified and installed all
**3,460 files** of the generator-only hub into the same Windows/Proton profile's
`mod/rnw_exp_hub`. The previous hub is retained at
`.rnw-hub-backups/1.1.0-1793359698627626863`. This remains an unpublished development build.
World bytes are unchanged by this interface work: the existing candidate
`rnw_exp_world_5o4wtpm757` is reused. No EU5 launch/control or world/playset/save edit.
Build, self-test, timing, screenshots and installation evidence remain under ignored
`local_data/gui-finish/`.


2026-10-30, **1.1.0 development — The Wall and polar-edge geography** (C447).
[V-EXEC] Installed new world `rnw_exp_world_plqlumps6g` (**RNW: The Wall**, seed 9)
into the existing Windows/Proton profile, recorded above, on EU5 1.4.6 / build
26300913. Its 864 nonmetadata files have SHA-256
`0cd08894e6806d0ba3ad296338924be0a1d888f21c3ec4857b6761fc579e8c7f`;
all 895 installed files match the prepared candidate. Both native and Proton
libraries have complete records/recovery assets. All 12 pre-existing mod directories
and nine profile-root files are preserved.

The preset uses one procedural density field for mainland, islands and natural
straits. Its optional continuity constraint, width, position, coasts and ridge controls
are available in both windows and all eleven official languages. Ordinary geography
and land images also permit polar land. Full offline/package and independent
reference checks are recorded in [terrain](../docs/terrain-biomes.md#the-wall).

The standard updater verified and installed the **3,462-file** generator-only hub
at `mod/rnw_exp_hub`, retaining the former hub at
`.rnw-hub-backups/1.1.0-1793364755135727114`. The current Windows wheel SHA-256 is
`f39bd1bd0a70575f5004da13fc803a13aafc9aef646fdd5adb6b0e727a9817a7`.
Native and Windows/Wine window/native/code and shell/bridge self-tests pass.
The default 867-file pending-epoch reference independently reproduces as
`94fcf2d49ecf9a38685b149d71175f796e22aeb658f955ea4fc0dc5b777a4bcc`.
This remains an unpublished development build. No EU5 launch/control or playset,
save or setting edit. Source snapshot, exports, screenshots, build/check logs and
installation receipt remain under ignored `local_data/the-wall/`; the hub candidate
is `local_data/hub-updates/1.1.0-1793364661080448021/rnw_exp_hub`.


2026-10-30, **1.1.0 development — compact progress and current source window**.
[V-EXEC] Removed the repeated running-stage sentence below the Tauri progress bar;
the ETA and stage table remain. Rebuilt the source checkout window as well as the
native package window: they now match, so source launches show the existing Wall
checkbox rather than the older numeric bar. Browser verification covers toggling
that checkbox and the production progress view with synthetic state. Full checks
pass (2,244 Python tests, 15 optional skips; 23 native Rust tests; 14 interface tests;
five Rust shell tests), as do source/native and Windows/Wine self-tests.

The standard updater verified and installed the current generator-only hub in the
same profile, retaining the former hub at
`.rnw-hub-backups/1.1.0-1793365531868830695`. The Wall candidate
`rnw_exp_world_plqlumps6g` is reused: this is an interface change with no world-byte
or epoch change. Evidence remains under ignored `local_data/wall-checkbox/`;
hub candidate: `local_data/hub-updates/1.1.0-1793365445154648166/rnw_exp_hub`.


2026-10-30, **1.1.0 development — secondary-continent placement beside The Wall** (C447).
[V-EXEC] Added a broad procedural density component for side land, retaining local
coast detail and one land budget. Full checks pass (2,246 Python tests, 15 optional
skips; 23 native Rust tests), as do native/Windows package self-tests and four-seed
Linux/Windows coast/region parity. Six full-resolution seed comparisons and a
regression that fails the former field cover continental composition.
The installed-game suite passes 14 tests (one opt-in skip), including the unchanged
867-file ordinary reference (`94fcf2d4…77a4bcc`).

Installed new candidate `rnw_exp_world_qh2eoqjmqu` (**The Wall · 1000**, seed 1000)
in the same Windows/Proton profile, with records in both libraries. All 896 installed
files match; 865 nonmetadata files have SHA-256
`e0bd506886c33cf3872ca896a12264e23b51b21d77d2c807b1a12fc3f1ca9ec7`.
Export checks report no split cells, unreachable seas, unported land or lost Old
World contacts. All nine existing mod directories and nine profile-root files
are preserved. No playset, save or preference edit; no EU5 launch/control by the agent.

The verified, self-tested hub is installed with the former hub retained at
`.rnw-hub-backups/1.1.0-1793367341020351311`.
Hub candidate: `local_data/hub-updates/1.1.0-1793367165919223097/rnw_exp_hub`;
wheel SHA-256 `8bac372109dbc3e6a4bdd7c4644b89978d086434a2b6216bc555513f3466512a`.
This remains unpublished 1.1.0 / pending epoch 60; existing worlds are untouched.
Evidence: ignored `local_data/wall-variety/`.

2026-10-30, **1.1.0 development — coasts, water bodies and drainage** (C448).
[V-EXEC] Bent coast density, vanilla-calibrated lakes, inland seas and spit-bounded gulfs,
isthmuses, and rivers that enter and leave lakes (see the
[terrain guide](../docs/terrain-biomes.md#coast-shape-water-bodies-and-drainage-110--epoch-60)).
Full checks pass (2,268 Python tests, 15 optional skips; 23 native Rust tests; strict types and
lint clean). The pending epoch-60 reference world is refreshed to 867 files / `a2474322…879c`
(the frozen epoch-59 reference is untouched), reproduced independently by the installed-game
suite (14 tests, one opt-in skip) and the layer-reroll check. Full exports of six presets with a
cleared land cache (continents 1000, wall 9, archipelago 42, islands 7, small continents 42,
supercontinent 42) report no split cells, unreachable sea zones, unported land or river-rule
violations; the land cache is keyed by epoch, not code, so earlier exports that reused it did not
count. An island world exposed a strait through the display seam, which is no longer written as a
crossing.

Installed new candidate `rnw_exp_world_xgmv2hwu7n` (**Lakes and seas · 1000**, continents,
seed 1000, code `RNW1-040G0-00000-0000Z-8040G-0000X-PG0`) in the same Windows/Proton
profile, with records in both libraries. All 898 installed files match; 867 nonmetadata files have
SHA-256 `d23f40c881ac81717e02227ca84b9c9363f2fc610308c978ce893c6c954c52a3`; it has 228 lakes
(28 in the 1.0.0 generator's world of the same code), 492 river mouths (365) and 6,482 land
locations (6,732). All ten existing mod directories and nine profile-root files are preserved.
No playset, save or preference edit; no EU5 launch/control by the agent.

The verified, self-tested hub is installed with the former hub retained at
`.rnw-hub-backups/1.1.0-1793379603295333383`. Hub candidate:
`local_data/hub-updates/1.1.0-1793379528074812039/rnw_exp_hub`; wheel SHA-256
`91987ac5961139a663c9755fcac871489ace3db8080d246897a238ee1c943d97`. This remains unpublished
1.1.0 / pending epoch 60; existing worlds are untouched. Evidence: ignored
`local_data/hydrology-110/`.

2026-10-30, **1.1.0 development — lake shapes and lakes on the physical map** (C448 follow-up).
[V-EXEC] The owner found the first lake build unrealistic: every lake a smooth oval, and on the
generator's physical map each read as a crater. Lakes are now bent bowl-plus-noise fields of exact
area (lobes, bays, arms, satellite ponds, islands; fingers), and both windows draw a lake as a
level surface in the land instead of a pit (same synthetic test in both languages: mean shade
deviation 0.69–0.70 before, about 0.25 after). Lake counts and sizes still match the installed
game (11.5 per million land pixels, quartiles 112/184/436). Full checks pass (2,270 Python
tests, 15 optional skips; 23 native Rust tests; 15 interface tests; strict types and lint clean).
The pending epoch-60 reference world is refreshed again to 867 files / `d748a5c7…5762`
(superseding `a2474322…879c`), reproduced by the installed-game suite (14 tests, one opt-in
skip); the layer-reroll check was not repeated after this change (it passed on the preceding
build). Full exports of six presets with a cleared land cache (continents 1000, wall 9,
archipelago 42, islands 7, small continents 42, supercontinent 42) report no split cells,
unreachable sea zones, unported land or river-rule violations.

Installed new candidate `rnw_exp_world_facvbksoul` (**Natural lakes · 1001**, continents, seed
1001, code `RNW1-040G0-00000-0000Z-9040G-007YM-A5G`) in the same Windows/Proton profile, with
records in both libraries. All 895 installed files match; 864 nonmetadata files have SHA-256
`9bac70f68e4dda41e1c8d056ec2e776fe95b02980e2dd0e0e8794edf644d849a`. The earlier candidate
`rnw_exp_world_xgmv2hwu7n` (oval lakes) is left in place. All twelve existing mod directories and
nine profile-root files are preserved. No playset, save or preference edit; no EU5 launch/control
by the agent.

The verified, self-tested hub is installed with the former hub retained at
`.rnw-hub-backups/1.1.0-1793385173426752451`. Hub candidate:
`local_data/hub-updates/1.1.0-1793385098281812890/rnw_exp_hub`; wheel SHA-256
`0b4e59f79a5ebb92f58d9d8a6eafb40d8749645f3a4283a94f4a0b8dc121c4d3`. Unpublished 1.1.0 /
pending epoch 60; existing worlds are untouched. Evidence: ignored `local_data/hydrology-110/`.

2026-11-01, **1.1.0 development / pending epoch 60 — native territorial variety** (issue #8).
[V-EXEC] Added geography-based polity growth; the controlled six-preset comparison and its
scope are in [native societies](../docs/natives.md#territorial-variety-issue-8-110--epoch-60).
Full checks pass: 2,406 Python tests (15 optional skips), 23 Rust tests, format/lint/strict
Python types. The 13 ordinary read-only installed-game checks and independent reference
reproduction pass on EU5 1.4.6 / build 26300913. The refreshed reference has 870 nonmetadata
files, SHA-256 `2397404c6627798ff5840b2c195aada7bfd07f3bb3397919347f01ee55855dde`.
All 36 game-derived graph cases preserve population/identity fields, state farming support
and connected, disjoint political ownership; Linux and the packaged Windows generator agree exactly.

Installed **Native territorial variety · 8008**, `mod/rnw_exp_world_2owqyzokrv`, in the existing
Windows/Proton profile. Code:
`RNW1-081G0-00000-0007T-8040G-00860-2AG63-YG1W8-8G3GH-149XR-08TX0-3VM27-4`.
All **880 files** match the candidate; its 869 nonmetadata files have SHA-256
`e35d3c80d0a9861d6296b4588a631d45c64c2600e954ce9d383d91a65db62044`.
Both generator libraries contain complete records/recovery assets. Export checks find no
split cells, unreachable seas, unported land, lost Old World contacts or unsupported landed
countries. All 19 prior mod folders and nine profile-root files were hash-preserved by the
world installation; no playset, save or preference edit, and no EU5 launch/control.

The source/native and Windows/Wine window/native/code and shell/bridge self-tests pass.
The standard updater verified and installed the **3,478-file** generator-only hub, retaining
the former hub at `.rnw-hub-backups/1.1.0-1793548847675452430`. Candidate:
`local_data/polity-outlines/rnw_exp_hub`; Windows wheel SHA-256
`c6ee84c55c67a0975cd5b6afa2c3057d4bc376a73f121afa01686910f7f4ab4f`.
This remains unpublished 1.1.0 / pending epoch 60. Evidence and installation receipts remain
under ignored `local_data/polity-outlines/`; game loading/rendering was not observed.

2026-11-01, **1.1.0 development / pending epoch 60 — water round new islands** (owner's screenshots of
discs round small islands; [claim C461](../docs/research/claims-ledger.md)). [V-EXEC] The water colour and
foam rebuild now paint the open water round each pixel plus the game's own shelf instead of the mean
of all coasts; see the [register entry](../docs/research/interoperability.md). Full Python checks pass
(2,409 tests, 15 optional skips; format, lint, strict types; Rust untouched). The installed-game
reference export passes every export invariant on EU5 1.4.6 / build 26300913 and reproduces the
new pending epoch-60 digest `7ad8a385a41d1731baeb5bcd01da598e997446e8a706f3ccd32fc235dedd144d`
(870 nonmetadata files); `tests/golden_world.json` carries it, epoch 59 is untouched.

Installed **Continents PLBW**, `mod/rnw_exp_world_plbwy7zcgo`, in the existing Windows/Proton profile.
Code: `RNW1-080SM-KW9WD-Y6R47-N040G-00823-AG0C7-0165Z-4E`: the owner's installed world
`rnw_exp_world_aszzsukifw` with its peoples rerolled. Its `locations.png` and `rivers.png` are
byte-identical to that world's, so the two differ only in water textures and identities. Of 898
manifest files, 872 are installed and match their hashes and 26 are library-only. Both libraries hold
the record (the native one was written by the running generator; the Proton copy is identical and
passes bundle verification). On this pair of real textures the mean difference from the original sea,
on vanilla open ocean 40–48 / 48–56 pixels from a new island, falls from 33.8 / 22.8 to 10.0 / 7.3
luminance units. No playset, save or preference edit; no EU5 launch/control by the agent.

The source/native and Windows/Wine window/native/code and shell/bridge self-tests pass. The standard
updater installed the **3,478-file** generator-only hub, retaining the former hub at
`.rnw-hub-backups/1.1.0-1793553634103161116`. Candidate: ignored
`local_data/hub-updates/1.1.0-1793553542958151419/rnw_exp_hub` of the `water-island-halo` worktree;
Windows wheel SHA-256 `b0413c8da582ef8bdc0b8839886a5b1c18c63fc686bd0244efb1e5e7c45d6d24`. Unpublished
1.1.0 / pending epoch 60; game loading/rendering was not observed.

2026-11-01, **1.1.0 development / pending epoch 60 — sea cells as chains, bolt remainders, water band**
(owner's screenshots of ruled strips and bent remainders in world `aszzsukifw`; branch
`sea-cell-voronoi`, commit a2c835a, not merged). [V-EXEC] The change and its measurements are in
[sea geography](../docs/sea-geography.md). Full Python checks pass (2,411 tests, 15 optional skips;
format, lint, strict types; Rust untouched). The 13 ordinary installed-game checks pass on EU5 1.4.6 /
build 26300913; the five presets (archipelago 42, islands 7, small continents 42, The Wall 9, the
reference supercontinent) and the owner's code export with every sea invariant, and the refreshed
pending epoch-60 reference digest `192e1f549d90b2063dc8a54eced7bbb3036e1dae306c9ec2aee547155e55570b`
(870 nonmetadata files) is reproduced by `RNW_REPRODUCE=1`; `tests/golden_world.json` carries it.

Installed **Continents (sea cells)**, `mod/rnw_exp_world_ibyicz5wy2`, in the existing Windows/Proton
profile. Code: `RNW1-080SM-KW9WD-Y6R47-N040G-00823-AG0C6-R1XRM-3T`: the land seed and settings of the
owner's `rnw_exp_world_aszzsukifw` with the resources rerolled, on the new generator (the land moves a
little inland from the join, so it is not the same continent outline). All 901 files match the
candidate; every file of the 22 other mod folders and the nine profile-root files were hash-preserved,
and both libraries hold the record. No playset, save or preference edit; no EU5 launch/control by the
agent. The hub was not updated: the code is on an unmerged branch.

Correction to the water-halo record above: a first install of this same land with the peoples
rerolled (`RNW1-080SM-KW9WD-Y6R47-N040G-00823-AG0C7-0165Z-4E`) has the world id of that record's
`rnw_exp_world_plbwy7zcgo` and replaced its folder in the profile for about ten minutes (the id is the
code's, and the install command does not refuse an existing folder). The folder was then rebuilt from
the water-halo commit and checked: its 870 non-metadata files match the record's manifest, its
`.metadata/rnw-library` is the record itself and its `locations.png` is again byte-identical to
`aszzsukifw`'s. The replaced copy is kept in ignored `local_data/sea-cells/profile-backup/`.

After merging `main` (The Wall's land budget) and the water-halo branch into `sea-cell-voronoi`, the
pending epoch-60 reference digest is `c59495b5b0a1fb096d8cb5c99f6233638b5a6a3d8227abf73946a7e1c3a9ddb1`
(870 nonmetadata files; the digest above is the sea-cell change alone, the water-halo one is
`7ad8a385…`); `tests/golden_world.json` carries the merged one.

2026-11-01, **1.1.0 development / pending epoch 60 — island groups under the selection cover**
(owner's in-game screenshot; [claim C464](../docs/research/claims-ledger.md)). [V-EXEC] The cover's
grid now also takes every pixel of the canvas before its island groups were placed
(`cover_grid(..., within)`), so the vanilla Polynesian groups that stay or move inside the canvas
and the water between them are covered at country selection, as the preview already showed. On a
test world the old rule left 42 open patches (662 cells) inside the covered ocean; the new grid has
two of five cells, both Old World coast at the northern edge. Full Python checks pass (2,431 tests,
15 optional skips; format, lint, strict types). With the mask disabled the installed-game reference
export reproduces the former digest `9ca88eb7…`, so the cover alone gives the new pending epoch-60
digest `4d92a80da65eccb764379430c541b8da367338fec10a88a1849d5bf0165206b3` (868 nonmetadata
files), which reproduces; `tests/golden_world.json` carries it.

Installed **`mod/rnw_exp_world_xnkgew4sje`** in the existing Windows/Proton profile. Code:
`RNW1-080KN-HKXKK-XB4AA-9040G-00830-3SG46-R18Y1-G5VR1-BG`: continents, the land of the newest world
of that day (`lwz7sshdjh`) with its resources rerolled, covered at selection. The staged installer
refused any existing target; 898 files match the prepared mod, both libraries hold the record, and
all 11 other mod folders and 9 profile-root files are unchanged. No playset, save or preference
edit (the active playset still names a mod folder, `gieoozmbka`, that was already absent before this
installation); no EU5 launch/control by the agent.

The source/native and Windows/Wine window/native/code and shell/bridge self-tests pass. The standard
updater installed the **3,478-file** generator-only hub, retaining the former hub at
`.rnw-hub-backups/1.1.0-1793569845117687009`. Candidate: ignored
`local_data/hub-updates/1.1.0-1793569763743820520/rnw_exp_hub` of the `water-island-halo` worktree;
Windows wheel SHA-256 `99ef30440a709ad6c07793fc0b573df652c04366a03e10b412c16cdf065028b6`. Unpublished
1.1.0 / pending epoch 60; engine drawing of the cover over the groups was not observed.

2026-11-02, **1.1.0 development / pending epoch 60 — water round islands, second correction**
(owner's in-game screenshot of pale discs round every island in `xnkgew4sje`; claim C465).
[V-EXEC] The first background-relative water rebuild left a shelf tail and small biases that the
game showed as pale discs (on that world's real textures +7 / +2 / -2 / -3 luminance units at
32-40 / 40-48 / 48-56 / 56-64 pixels from a new island). Now a shelf ends in the far sea, cells
with open water keep their mean, divisions round, and where the old map was open sea the pixel is
the original plus the halo, so the original stands from about 48 pixels out with its own detail. On
the real textures of the new candidate the same distances give +2.9 / -1.1 / -0.7 / -0.2. Full
Python checks pass (2,432 tests, 15 optional skips; format, lint, strict types). The installed-game
reference export reproduces the new pending epoch-60 digest
`dbc4dc987a95ad872b31b653570ca70e2f32a0f0fb1b20bb95d5015cfafc1c76` (868 nonmetadata files);
`tests/golden_world.json` carries it.

Installed **`mod/rnw_exp_world_wiuqek6boj`** in the existing Windows/Proton profile. Code:
`RNW1-080KN-HKXKK-XB4AA-9040G-00830-3SG46-R28Y1-G48S2-3W`: the land and seas of `xnkgew4sje` with its
resources rerolled, covered at selection. The staged installer refused any existing target; 898
files match the prepared mod, both libraries hold the record, and all 15 other mod folders (the
played `xnkgew4sje` among them) and 9 profile-root files are unchanged. No playset, save or
preference edit (the active playset still names `xnkgew4sje`); no EU5 launch/control by the agent.

The source/native and Windows/Wine window/native/code and shell/bridge self-tests pass. The standard
updater installed the **3,478-file** generator-only hub, retaining the former hub at
`.rnw-hub-backups/1.1.0-1793576623890075294`. Candidate: ignored
`local_data/hub-updates/1.1.0-1793576556798271660/rnw_exp_hub` of the `water-island-halo` worktree;
Windows wheel SHA-256 `70e08d7bcb99d7efdb8081071ef67c08661585d4fbdc2b0080d3b6c511c4bf0f`. Unpublished
1.1.0 / pending epoch 60; engine drawing of the water was not observed.

2026-11-09, **1.2.0 development / pending epoch 61 — Omerika and Keep the real Americas** (source
`48bc918c520835022a7352de548827700c52c402`; ADR 0012).
[V-EXEC] Installed two worlds in the existing Windows/Proton profile, each into a **new** folder:
**`mod/rnw_exp_world_y25smlinzi`**, Omerika (generated geography on the Americas' template; code
`RNW1-043G0-00000-00001-A0410-0041J-RZG`, seed 42; 910 files), and **`mod/rnw_exp_world_o325km6mz5`**,
Omerika with *Keep the real Americas* (the game's own map, only the societies generated; code
`RNW1-083G0-00000-00000-B0410-00819-G0HKP-KR`, seed 11; 123 files, no map file). The installer verified the
files; both mods carry the recovery data (`.metadata/rnw-library`), so the generator adopts them
on its next start. All 7 other mod folders and the profile's playset, saves and settings are
unchanged; no EU5 launch or control by the agent. The standard updater installed the 1.2.0 hub
(Windows wheel SHA-256 `1b1fc6115e9725193e22f4c7319bf2e08efd468094de608362c87b2a4af2065a`; window,
native kernels, world codes, shell and bridge self-tests pass) and kept the former hub in
`.rnw-hub-backups/1.2.0-1794180236167272394`. Offline checks: 3,134 Python tests, strict types, lint,
desktop tests; the reference world digest of epoch 61 is reproduced. Engine behaviour of both worlds,
and of the real-Americas start on the game's map, is **not observed**.

2026-11-09, **Omerika, natural isthmus and a real likeness** (source `0d8bdbabde1d4ac8374b198d89fd660c15e943fd`; owner's screenshot of
`rnw_exp_world_y25smlinzi`: the isthmus was a ribbon of one location over open sea, and 100% likeness
was not recognisable).
[V-EXEC] Installed **`mod/rnw_exp_world_jtvmtid347`** into a new folder: Omerika, seed 77, the new
default likeness of 50% (code `RNW1-043G0-00000-00002-D0410-00568-GC0`). The earlier
`rnw_exp_world_y25smlinzi` (same code family, seed 42, made by the previous Omerika algorithm of the
same pending epoch) stays as it was; a code of the default settings does not change when the
algorithm of an unreleased epoch does, so `y25smlinzi`'s own code now makes other land. Full exports of
seed 42 at 50% and at 100% pass every validator. The hub update was **not** done: EU5 was running and
the updater refuses then, as it must; the source-run generator already has the change, and the Windows hub
takes it with the next `update_local_hub.py`. Engine behaviour is **not observed**.

2026-11-09, **1.2.0 release hub** (tag `v1.2.0` at `c50ebda76bcd02ca9cc2b169dc209531a10a0369`, tagged workflow run 42551734576).
[V-EXEC] Installed the generator-only hub of the published `RandomNewWorld-1.2.0-Workshop-Windows-Proton.zip`
(SHA-256 `ab7c974f38fa277f0ac1e348929247059080d6fcb259a5cfd15dba5308cf2566`) in the existing Windows/Proton profile with
`update_local_hub.py --candidate`, so the local hub is the package that goes to the Workshop. The window, native kernels,
world codes, shell and bridge self-tests pass under Wine; the installed folder is identical to the posted zip (3,570 files);
its window (`2035b89e…8035`), native module (`89e51e4b…1ecd47`) and launcher (`49674400…6932`) are the files scanned on
VirusTotal. The former hub is retained in `.rnw-hub-backups/1.2.0-1794193456668297154`. All other mod folders (15 worlds
and 2 others), the playset, saves and settings are unchanged; no EU5 launch or control by the agent.

2026-11-10, **Subcontinents at the waist** (source `1e5cbca0521eb96ce6760d95c9e82ed2ce858d16`, C529; owner's two worlds from one drawn
image, `rnw_exp_world_w673erssza` and `rnw_exp_world_xsdvjw25nl`, whose South America took 13 % of the land and had a strip on each of
two island arms).
[V-EXEC] Installed two worlds of the same image and settings, seeds as the owner's, made by 1.2.2 (epoch 63), into **new** folders of
the existing Windows/Proton profile: **`mod/rnw_exp_world_qzupge5atp`** (code `RNW1-081JW-JXF6M-3H9ZK-H0410-40R90-2ZG82-241Z8-0Y448-1R8GJ-4XR0C-DA01G-XRQWY-S2FSY-WSMK8-060BN-FKS0`)
and **`mod/rnw_exp_world_hn3wu6v24j`** (code `RNW1-081ZN-XBHNQ-ZTVZD-N0410-40R90-2ZG82-241Z8-0Y448-1R8GJ-4XR0C-DA01G-XRQWY-S2FSY-WSMK8-0609J-FXZR`).
Each passes every export validator (912 files incl. `.metadata`; the installer verified all files) and is in both libraries (native and
Proton). In the written hierarchy South America is the south-western peninsula in one piece (215 and 216 of 1,788 and 1,776 land
locations, 12.0 % and 12.2 %), both arms are whole in North America and no straight row edge remains; the owner's old worlds had 13.3 % and 13.5 %
with the strips. The local hub was updated with `update_local_hub.py` to the 1.2.2 development build (wheel SHA-256
`357b893a4e80e0aac229c23bd7a7ff15f894a38b7ac2e6ba19c4ac8744919583`, window `30189958…6054`, launcher `49674400…6932`): the window,
native kernels, world codes, shell and bridge self-tests pass under Wine; the former hub is retained in
`.rnw-hub-backups/1.2.1-1794290263148019562`. The 8 other mod folders, the playset, saves and settings are unchanged; no EU5 launch or
control by the agent. The reference world of epoch 63 (884 files, `6536df49`) is reproduced by two exports and by the installed-game
reference check. **Superseded the same day by the entry below:** that first cut still kept one piece per landmass in the subcontinent
level and so held South America to 12 %; the two worlds above show that outdated layout and the hub was replaced.

2026-11-10, **Subcontinents at the waist, second version** (source `6f31911…`, C529; the same two seeds). [V-EXEC] Installed two worlds of the
same image and settings made by the final 1.2.2 (epoch 63, reference world `43dfd7ec…`, 884 files) into **new** folders of the Windows/Proton
profile, each with the peoples reroll of the code (same land, new id): **`mod/rnw_exp_world_vwr7n5wybh`** (code
`RNW1-081JW-JXF6M-3H9ZK-H0410-40RA0-2ZG82-241Z8-0Y448-1R8GJ-4XR0C-DA01G-W04EW-BYFCH-7WZEC-T9M03-045BT-EG`, seed of the owner's
`w673erssza`) and **`mod/rnw_exp_world_v67wczjn5d`** (code
`RNW1-081ZN-XBHNQ-ZTVZD-N0410-40RA0-2ZG82-241Z8-0Y448-1R8GJ-4XR0C-DA01G-W04EW-BYFCH-7WZEC-T9M03-04J80-FR`, seed of `xsdvjw25nl`). Each passes
every export validator (910 and 912 files incl. `.metadata`; the installer verified all files) and is in both libraries. In the written
hierarchy South America is the southern part of the sun: the west, south and east arms with their islands (598 of 1,788 and 527 of 1,776
land locations, 33.4 % and 29.7 %; vanilla 31.5 %), no straight row edge, no sliced arm. The local hub was updated again
(wheel SHA-256 `9e0db0a8d17ecca521c623b47609414a132529dcba7dac83c5f33ccf5d68d766`, launcher `49674400…6932`): the window, native kernels,
world codes, shell and bridge self-tests pass under Wine; the former hub (the first version) is retained in
`.rnw-hub-backups/1.2.2-1794292853821154226`. The 10 other mod folders (including the two worlds of the first version, left in place), the
playset, saves and settings are unchanged; no EU5 launch or control by the agent.

2026-11-10, **Smooth coasts on a drawn land** (source `d04e7f6`, pending epoch 63; the owner's report that the coasts of worlds made from an
image stand in steps up close). [V-EXEC] Installed **`mod/rnw_exp_world_2vyxfck2mt`** into a **new** folder of the Windows/Proton profile
(910 files incl. `.metadata`; the installer verified all files, and both libraries, native and Proton, hold the record): code
`RNW1-081JW-JXF6M-3H9ZK-H0410-40RB0-2ZG82-241Z8-0Y448-1R8GJ-4XR0C-DA01G-V04E0-27E5Z-7P8KY-FQ6D4-T01G2-7EPM0`, the resources reroll of the code of
`rnw_exp_world_vwr7n5wybh` on the same picture (`land_mask.png`, 2,520 x 2,048, id 228421682281669), so the same land under a new world id.
The stretch of the drawing onto the canvas is now a blur of 1.4 picture pixels read through a cubic spline instead of whole-pixel steps
(`rnw.landmask`); the world's land share is 0.109724 of the canvas against 0.109728 of the old stretch, and the water raster of the world
(`rivers.png`) differs from the old world's in 0.03 % of the map, all of it along the coast, where the steps became curves. `make check`'s
Python side passes (3,205 tests, 19 optional skips; format, lint and strict types clean; the Rust crate is unchanged) and the installed-game
reference check reproduces the epoch-63 reference world unchanged (the generated-land path does not use the stretch). The local hub was
updated with `update_local_hub.py` to the 1.2.2 development build (wheel SHA-256
`ea63ac17f9b40f40ae1dd6d57208f3c480c02aa2cabc30eaec3f3e7dc8c30d0a`, launcher `49674400…6932`): the window, native kernels, world codes, shell
and bridge self-tests pass under Wine; the former hub is retained in `.rnw-hub-backups/1.2.2-1794307556219318875`. The 14 existing mod
folders (hashes compared before and after), the playset, saves and settings are unchanged; no EU5 launch or control by the agent.

2026-11-11, **1.2.2 release-candidate hub** (source commit `e129e1eeaa6996aee465c64d92e78dbb5fea95e9`, unpublished; epoch 63). [V-EXEC] The standard updater built and installed `rnw_exp_hub` in the existing Windows/Proton profile. Its Wine self-test reported that the window, native kernels, world codes, shell and bridge work. Wheel SHA-256 `1fb5ec2fdfae3f5c9b4aaeb3b2e14430ced57d59e08981500d37f2262e35e064`; Tauri window `1a4a06da679285ccd857019ebb522c3de309afa857e270b13fecdd7e3c9eb0d7`; launcher `49674400462cacc88be19be07bd7d27e09c35c4a0d8d5cbaa8ab85d540966932` (unchanged). The former hub is retained at `.rnw-hub-backups/1.2.2-1794411154840258015`. No EU5 launch or control by the agent; this did not publish or update the Workshop item.

2026-11-13, **Natural wastelands** (source `13f1eb1`, pending epoch 64 of 1.3.0, C533; the owner's request for wastelands that are more than mountains). [V-EXEC] Installed `rnw_exp_world_puf42t57x7` ("RNW: Continents PUF4", continents, seed 130000, code `RNW1-040G0-00000-003YY-G041G-002VF-NK0`) with `rnw world --install`; the folder was new (13 world folders before, 14 now, the others untouched). Its `default.map` lists 1,658 impassable locations; the 130 written wasteland names are 81 Highlands, 34 Wilds and 15 Desert (flat and dune wastelands are no longer called highlands). The epoch-64 reference world (supercontinent, seed 20261102; 884 files, digest `5b861761ec93a8369b2cbae807859556269fbea2e39cd29338ac66bc6da74381`) reproduces byte for byte in two independent exports on the installed game and epoch 63 still reproduces `43dfd7ec…` after the naming change. `make check` passes (3,291 Python tests, 22 optional skips; Rust unchanged) and `make desktop` passes. No EU5 launch or control by the agent.

2026-11-13, **1.3.0 development hub** (source `13f1eb1`, unpublished; pending epoch 64). [V-EXEC] The standard updater built and installed `rnw_exp_hub` in the existing Windows/Proton profile; its Wine self-test reported that the window, native kernels, world codes, shell and bridge work. The uv upgrade of 2026-11-12 (0.13.8) cannot read the older offline index cache, so this one build ran with `UV_OFFLINE=0` and fetched the hash-pinned Windows wheels of `uv.lock` once (about 105 MB). Wheel SHA-256 `cc4fe97e65177f198ae004bed75691870b4dc7fa0c0d5ef4b98276ed1175fb0e`; Tauri window `dc1db1e74f5f4249b7584cf47844b0ec55470fda246ff3aa9efc4415d43884fe`; launcher `49674400462cacc88be19be07bd7d27e09c35c4a0d8d5cbaa8ab85d540966932` (unchanged). The former hub is retained at `.rnw-hub-backups/1.2.2-1794537837407307992`. The 14 world folders, the playset, saves and settings are unchanged; this did not publish or update the Workshop item.

2026-11-13, **Natural wastelands before the coasts** (source `d0fd508`, pending epoch 64 of 1.3.0, C533; the owner rejected the first version's frozen coast and Wall as shortcuts). [V-EXEC] Installed two worlds with `rnw world --install`, each into a new folder (14 world folders before, 16 now, the others untouched): `rnw_exp_world_vnnvge53ci` ("RNW: The Wall VNNV", Wall, seed 20261114, code `RNW1-04300-00000-0KAA7-T041G-0034Y-CQG`, 1,631 impassable locations) and `rnw_exp_world_gady3byywf` (continents, seed 20261115, code `RNW1-040G0-00000-0KAA7-V041G-0040E-00G`, 1,640). Their codes are new, so neither replaced the PUF4 world of `13f1eb1`, which stays. The plan now runs before the coast stage, so ports, docks and strait crossings are made for the land it leaves passable; the Wall's barrier is fixed and the land beside it is planned. The epoch-64 reference world (884 files, digest `05d4cf52b5ef74baf19cd053f79684e500dec74d7287caeefcb3d79a65f8072e`) was made twice with the same digest on the installed game; epoch 63 reproduced `43dfd7ec…` after the reorder. `make check` passes (3,300 Python tests, 22 optional skips; Rust unchanged). No EU5 launch or control by the agent.

2026-11-13, **1.3.0 development hub** (source `d0fd508`, unpublished; pending epoch 64). [V-EXEC] The standard updater built and installed `rnw_exp_hub` in the existing Windows/Proton profile (EU5 not running); its Wine self-test reported that the window, native kernels, world codes, shell and bridge work. Wheel SHA-256 `9115ed5f725ec8de261f0e15b55a361d5ee21ce89aa76218830638e300d112af`; Tauri window `05cd9d2f7b6506febdee3f0a94680a371ea99332787e6908769c3f81f4e8d030`; launcher `49674400462cacc88be19be07bd7d27e09c35c4a0d8d5cbaa8ab85d540966932` (unchanged). The former hub (`13f1eb1`) is retained at `.rnw-hub-backups/1.3.0-1794542386665478994`. The 16 world folders, the playset, saves and settings are unchanged; this did not publish or update the Workshop item.

2026-11-13, **Rivers before cells, cells sized by the game's own locations** (source `bf1f7d7`, pending epoch 64 of 1.3.0, C534; the owner's request to fix the causes the generation audit found). [V-EXEC] Installed `rnw_exp_world_skhowpvznw` ("RNW: Continents SKHO", continents, seed 20261115, code `RNW1-080G0-00000-0KAA7-V041G-00813-G0X08-D5`, 893 files, 1,650 impassable locations) with `rnw world --install`: GADY's code with its peoples rolled again, so a new world id and the land of the audited export (its `locations.png` equals that export's byte for byte); the folder was new (16 world folders before, 17 now; `rnw_exp_world_gady3byywf` of `d0fd508` stays untouched). Its land has cordilleras along the active coasts, rivers on 306 ‰ of the location borders, desert and arid locations 1.25 and 1.29 of the median and hills 1.06. The epoch-64 reference world (884 files, `6a9fb9bd…ba74`) reproduces with eight threads; epoch 63 reproduces `43dfd7ec…`. `make check` passes (3,313 Python tests, 22 optional skips, 29 Rust tests). No EU5 launch or control by the agent.

2026-11-13, **1.3.0 development hub** (source `bf1f7d7`, unpublished; pending epoch 64). [V-EXEC] The standard updater built and installed `rnw_exp_hub` in the existing Windows/Proton profile (EU5 not running); its Wine self-test reported that the window, native kernels, world codes, shell and bridge work. Wheel SHA-256 `390f4f3be2b0f581c92a9699f8c7690988afa2730d94709adb8cd73a32a69e9f`; Tauri window `476bece7d5313d02a20449f5f68f8c79f5bd5a6fa81417cde27885cc016bb63f`; launcher `49674400462cacc88be19be07bd7d27e09c35c4a0d8d5cbaa8ab85d540966932` (unchanged). The former hub (`d0fd508`) is retained at `.rnw-hub-backups/1.3.0-1794593000354819223`. The 17 world folders, the playset, saves and settings are unchanged; this did not publish or update the Workshop item.

2026-11-13, **Climate vote weighed to read the game's locations as they are** (source `04da3e2`, pending epoch 64 of 1.3.0, C534). [V-EXEC] Installed `rnw_exp_world_zjuf6vj2gd` ("RNW: Continents ZJUF", continents, seed 20261115, code `RNW1-080G0-00000-0KAA7-V041G-00813-G1D5B-X8`, 892 files, 1,630 impassable locations) with `rnw world --install`: SKHO's code with its peoples rolled again, so a new world id and the land of the audited `04da3e2` export of GADY's code (equal `locations.png`); the folder was new (17 world folders before, 18 now; SKHO of `bf1f7d7` and GADY of `d0fd508` stay untouched). Semi-arid and cold arid land 58 ‰ (SKHO's land 42 ‰), desert and arid locations 1.31 and 1.19 of the median. The epoch-64 reference world (884 files, `ac540b3e…7ba4`) was made without the cache and reproduced, also with eight threads; epoch 63 reproduces `43dfd7ec…`; the floor export peaks at 6.67 GiB. `make check`'s Python part passes (3,315 tests, 22 optional skips; Rust unchanged). No EU5 launch or control by the agent.

2026-11-13, **1.3.0 development hub** (source `04da3e2`, unpublished; pending epoch 64). [V-EXEC] The standard updater built and installed `rnw_exp_hub` in the existing Windows/Proton profile (EU5 not running); its Wine self-test reported that the window, native kernels, world codes, shell and bridge work. Wheel SHA-256 `554656c401a7e849d12e75e968640e87d20ba1dab1fef4489df03395f42b0d93`; Tauri window `8daec076e5b51fcf24e5f1d12abcc7803a9b2d153dfe5f38816d94588348e2cc`; launcher `49674400462cacc88be19be07bd7d27e09c35c4a0d8d5cbaa8ab85d540966932` (unchanged). The former hub (`bf1f7d7`) is retained at `.rnw-hub-backups/1.3.0-1794597549397464254`. The 18 world folders, the playset, saves and settings are unchanged; this did not publish or update the Workshop item.

2026-11-13, **The ground sized and ranked as the game does** (source `8a2dbb1`, pending epoch 64 of 1.3.0, C534). [V-EXEC] Installed `rnw_exp_world_fple3tazop` ("RNW: Continents FPLE", continents, seed 20261115, code `RNW1-080G0-00000-0KAA7-V041G-00813-G1RH7-G2`, 892 files, 1,743 locations in its `impassable_mountains`; ZJUF's list holds 1,713) with `rnw world --install`: ZJUF's code with its peoples rolled again, so a new world id and the land of the audited `8a2dbb1` export of GADY's code (equal `locations.png`, which differs from ZJUF's); the folder was new (18 world folders before, 19 now; ZJUF, SKHO and GADY stay untouched). Mountains 0.81 and plateaus 1.56 of the median (ZJUF's land: about 1.0 for both), desert and arid locations 1.31 and 1.28. The epoch-64 reference world (884 files, `0732ee38…d0c9`) was made without the cache and reproduced with eight threads; epoch 63 reproduces `43dfd7ec…`; the floor export peaks at 6.82 GiB. `make check`'s Python part passes (3,318 tests; Rust unchanged). No EU5 launch or control by the agent.

2026-11-13, **1.3.0 development hub** (source `8a2dbb1`, unpublished; pending epoch 64). [V-EXEC] The standard updater built and installed `rnw_exp_hub` in the existing Windows/Proton profile (EU5 not running); its Wine self-test reported that the window, native kernels, world codes, shell and bridge work. Wheel SHA-256 `03beb7f10250eff5d7a1c06dd3bec28b9b2754d3c44f530b6ff1e2cb1894b69e`; Tauri window `6200a65a43813e4e87a4e359af28470eb477ffe4872e1fa4e7ba3fb7d14d0b94`; launcher `49674400462cacc88be19be07bd7d27e09c35c4a0d8d5cbaa8ab85d540966932` (unchanged). The former hub (`04da3e2`) is retained at `.rnw-hub-backups/1.3.0-1794602055628541543`. The 19 world folders, the playset, saves and settings are unchanged; this did not publish or update the Workshop item.

2026-11-14, **The ground voted, and the wastelands planned on it** (source `d0263b8`, pending epoch 64 of 1.3.0, C534; with `8ac508a`, which was not installed alone). [V-EXEC] Installed `rnw_exp_world_7g7ibmp5kh` ("RNW: Continents 7G7I", continents, seed 20261115, code `RNW1-080G0-00000-0KAA7-V041G-00813-G2448-KP`, 910 files, 1,774 locations in its `impassable_mountains`; FPLE's list holds 1,743) with `rnw world --install`: FPLE's code with its peoples rolled again, so a new world id (checked free beforehand) and the land of the audited `d0263b8` export of GADY's code (equal `locations.png`, which differs from FPLE's); the folder was new (19 world folders before, 20 now; FPLE, ZJUF, SKHO and GADY stay untouched). The ground of every location is voted by the game's locations most like it, and the wasteland plan reads that vote: 215 mountain, 294 flat, 61 hills, 16 plateau and 80 dune wastelands, 125 of 666 at the sea; passable desert and arid locations 1.21 and 1.24 of the median, wetlands 193 ‰ of the coastal locations. The epoch-64 reference world (884 files, `e1f66558…8c6d`) was made without the cache and reproduced with eight threads; epoch 63 reproduces `43dfd7ec…`; the floor export peaks at 6.77 GiB. `make check`'s Python part passes (3,318 tests, 22 optional skips; Rust unchanged). No EU5 launch or control by the agent.

2026-11-14, **1.3.0 development hub** (source `d0263b8`, unpublished; pending epoch 64). [V-EXEC] The standard updater built and installed `rnw_exp_hub` in the existing Windows/Proton profile (EU5 not running); its Wine self-test reported that the window, native kernels, world codes, shell and bridge work. Wheel SHA-256 `8b9e456ca83c5f69b66dd5284f31c859f526cfd93ea5f8a1686375e87d2fa3a0`; Tauri window `f46970cfc0cd72440723c27e6b7346a903742bdbac0d64baa74d5e4b86608c48`; launcher `49674400462cacc88be19be07bd7d27e09c35c4a0d8d5cbaa8ab85d540966932` (unchanged). The former hub (`8a2dbb1`) is retained at `.rnw-hub-backups/1.3.0-1794622327555893025`. The 20 world folders, the playset, saves and settings are unchanged; this did not publish or update the Workshop item.

2026-11-14, **The worn relief** (source `9e954fa`, pending epoch 64 of 1.3.0, C534; with `6f62c9b`, `216f538`, `58d3ef3`, `27c43da` and `e3bc177`, which were not installed alone). [V-EXEC] Installed `rnw_exp_world_tyzho6sewq` ("RNW: Continents TYZH", continents, seed 20261115, code `RNW1-080G0-00000-0KAA7-V041G-00813-G2PWR-6E`, 910 files, 1,806 locations in its `impassable_mountains`) with the staged installer: 7G7I's code with its peoples rolled again, so a new world id (checked free in the profile and both libraries beforehand), on GADY's land. The folder was new (20 world folders before, 21 now; the 24 existing mod folders and the profile's root files are unchanged). The rivers wear the land down to graded beds, the hill country is dissected outside the valley floors, plateaus are broad tablelands, the ground is voted on the decal surface and the wastelands are ranked by the ruggedness of their ground: plateaus 1.45 and hills 1.06 of the median, wetlands 112 ‰ of the coastal locations, the largest river network 137 ‰ of the river pixels; 228 mountain, 268 flat, 62 hills, 19 plateau and 94 dune wastelands, 113 of 671 at the sea. The epoch-64 reference world (884 files, `74c23e4e…c37e`) was made without the cache and reproduced with three threads; epoch 63 reproduces; the floor export peaks at 6.82 GiB. `make check` passes (3,342 Python tests, 22 optional skips; Rust tests pass). No EU5 launch or control by the agent.

2026-11-14, **1.3.0 development hub** (source `446f9a9`, unpublished; pending epoch 64). [V-EXEC] The standard updater built and installed `rnw_exp_hub` in the existing Windows/Proton profile (EU5 not running); its Wine self-test reported that the window, native kernels, world codes, shell and bridge work. Wheel SHA-256 `d5c136fede2f923cd59d2c73244c38b92174fcb545871a47094085e6c51d8ba9`; Tauri window `8b4823fca062b6af2775ac9332e80355efb493e59b22a2030c28b5f224e656ba`; launcher `49674400462cacc88be19be07bd7d27e09c35c4a0d8d5cbaa8ab85d540966932` (unchanged). The former hub (`d0263b8`) is retained at `.rnw-hub-backups/1.3.0-1794682483646147357`. The 21 world folders, the playset, saves and settings are unchanged; this did not publish or update the Workshop item.

2026-11-14, **Votes matched to each world** (source `4998f81`, pending epoch 64 of 1.3.0, C534). [V-EXEC] Installed `rnw_exp_world_p5fvdg5wpa` ("RNW: Continents P5FV", continents, seed 20261115, code `RNW1-080G0-00000-0KAA7-V041G-00813-G3FRK-2Q`, 911 files, 1,792 locations in its `impassable_mountains`) with the staged installer: TYZH's code with its peoples rolled again, so a new world id (checked free in the profile and both libraries beforehand), on GADY's land. The folder was new (21 world folders before, 22 now; the 25 existing mod folders, TYZH among them, and the profile's root files are unchanged). The climate and ground votes are matched to the world's own locations: mountains 98 ‰, hills 188 ‰ and wetlands 55 ‰ of its land locations (TYZH: 118, 168, 53), wetlands 115 ‰ of the coastal ones, cold semi-arid and cold arid climates on 80 ‰ of the passable ones (TYZH 72 ‰); 224 mountain, 273 flat, 64 hills, 18 plateau and 92 dune wastelands, 117 of 671 at the sea, no shortfall. The epoch-64 reference world (884 files, `84529334…e658d`) was made without the cache and reproduced with three threads; epoch 63 reproduces. `make check` passes (3,343 Python tests, 22 optional skips; Rust tests pass). No EU5 launch or control by the agent.

2026-11-14, **1.3.0 development hub** (source `b8caafa`, unpublished; pending epoch 64). [V-EXEC] The standard updater built and installed `rnw_exp_hub` in the existing Windows/Proton profile (EU5 not running); its Wine self-test reported that the window, native kernels, world codes, shell and bridge work. Wheel SHA-256 `1f864112d31c8be811884a5da04f3a450d462c11b1196fcff8876f38e58c7600`; Tauri window `dd5df7520715347cf03050d142cdf7a79882b3bbcdb8d046cf53934cc685f928`; launcher `49674400462cacc88be19be07bd7d27e09c35c4a0d8d5cbaa8ab85d540966932` (unchanged). The former hub (`446f9a9`) is retained at `.rnw-hub-backups/1.3.0-1794685507409981520`. The 22 world folders, the playset, saves and settings are unchanged; this did not publish or update the Workshop item.

2026-11-15, **Raw materials pooled over broader classes** (source `1f8dc42`, pending epoch 64 of 1.3.0, C535; player reports of subtropical jungle without food, arid desert flatland with only maize and cotton, and inland pearls). [V-EXEC] Installed `rnw_exp_world_4aomqqsg6b` (continents, seed 20261115, code `RNW1-080G0-00000-0KAA7-V041G-00813-G3R81-5F`, 910 files) with the staged installer: P5FV's code with its peoples rolled again, so a new world id (checked free in the profile and both libraries beforehand) on the same land and resource seed. The folder was new (22 world folders before, 23 now; the 26 existing mod folders and the profile's root files are unchanged). Against P5FV its `location_templates.txt` has the same 29,858 keys and the same climate, vegetation and topography everywhere; only `raw_material` (5,604 locations) and 10 exceptional-place modifiers differ, beside the files of the rolled peoples. Its 25 subtropical jungle locations hold 7 food goods (P5FV 0); its 76 arid desert flatland locations wild game 23, sand 18, maize 5, cotton 4, potato 4 and others (P5FV cotton 39, maize 36, salt 1); food 3,638 of 6,790 land locations (3,599); pearls 3 (3). The epoch-64 reference world (884 files, `6a31f98d…bfeb0`) was made without the cache and reproduced with three threads; epoch 63 reproduces. `make check` passes (3,347 Python tests, 22 optional skips; Rust tests pass). No EU5 launch or control by the agent.

2026-11-15, **1.3.0 development hub** (source `1f8dc42`, unpublished; pending epoch 64). [V-EXEC] The standard updater built and installed `rnw_exp_hub` in the existing Windows/Proton profile (EU5 not running); its Wine self-test reported that the window, native kernels, world codes, shell and bridge work. Wheel SHA-256 `a94332f321b221255d28679e0f29a71f72e70e034ad9ff2d467e63b4083805c2`; Tauri window `0cc8c7888bb369847834ea1727881e1c48558a650c0f9b6507f5c68aad95c614`; launcher `49674400462cacc88be19be07bd7d27e09c35c4a0d8d5cbaa8ab85d540966932` (unchanged). The former hub (`b8caafa`) is retained at `.rnw-hub-backups/1.3.0-1794703868622830948`. The 23 world folders, the playset, saves and settings are unchanged; this did not publish or update the Workshop item.

2026-11-15, **Cells sized by what they become, neighbours graded** (source `386c001`, pending epoch 64 of 1.3.0, C536; the owner's report of near-enclaves and very small locations beside very large ones, and the dev diary's open wetland and hill sizes). [V-EXEC] Installed `rnw_exp_world_qjkrrkxfot` (continents, seed 20261115, code `RNW1-080G0-00000-0KAA7-V041G-00813-G497R-26`, 911 files) with the staged installer; the id was checked free in the profile and both libraries beforehand. The folder was new (23 world folders before, 24 now; the 27 existing mod folders and the 9 profile root files are unchanged). On whole locations its neighbours differ by more than two octaves in 7.0 ‰ of the pairs and by more than three in 0.7 ‰ (`4aomqqsg6b`: 64.5 and 13.7; vanilla 3.9–4.5 and 0.1), 3.0 ‰ of its locations are under a quarter of their neighbours' median (21; vanilla 0.6–1.0); plateaus 1.30 of the median, hills 1.14, wetlands 0.70, mountains 0.75. The epoch-64 reference world (884 files, `aa61f1c4…1143`) was made without the cache; epoch 63 reproduces. `make check` passes (3,350 Python tests, 22 optional skips; Rust tests pass). No EU5 launch or control by the agent.

2026-11-15, **1.3.0 development hub** (source `386c001`, unpublished; pending epoch 64). [V-EXEC] The standard updater built and installed `rnw_exp_hub` in the existing Windows/Proton profile (EU5 not running); its Wine self-test reported that the window, native kernels, world codes, shell and bridge work. Wheel SHA-256 `e4b8504bf7593fe7a38f40265927560f65eba63a21f14bd22db3d9d3a8120d7f`; Tauri window `20a68e4f4435a323fa080814367b302a360b5db850b2e8f05803a3618e478e77`; launcher `49674400462cacc88be19be07bd7d27e09c35c4a0d8d5cbaa8ab85d540966932` (unchanged). The former hub (`1f8dc42`) is retained at `.rnw-hub-backups/1.3.0-1794719217804098646`. The 24 world folders, the playset, saves and settings are unchanged; this did not publish or update the Workshop item.

2026-11-15, **Coastal cells sized like inland ones** (source `d8375a8`, pending epoch 64 of 1.3.0, C537; the dev diary's open wetland and hill sizes). [V-EXEC] Installed `rnw_exp_world_kkgvhey7ry` (continents, seed 20261115, code `RNW1-080G0-00000-0KAA7-V041G-00813-G4MRP-Q0`, 911 files) with the staged installer: `qjkrrkxfot`'s code with its peoples rolled again, so a new world id (checked free in the profile and both libraries beforehand) on the same land. The folder was new (24 world folders before, 25 now; the 28 existing mod folders and the 9 profile root files are unchanged). On whole locations its coastal wetlands are 0.11 of an octave smaller and its coastal hills 0.03 larger than the flatland beside them (`qjkrrkxfot`: 0.32 and 0.36; vanilla −0.03 to +0.10), its neighbours differ by more than an octave in 96 ‰ of the pairs and by more than two in 4.2 ‰ (120 and 7.0; vanilla 99–108 and 4.1–4.4), 0.9 ‰ of its locations are under a quarter of their neighbours' median (3.0; vanilla 0.7–0.9); wetlands 0.99 of the median, hills 1.07. The epoch-64 reference world (884 files, `5a19ad3b…9db8`) was made without the cache and reproduced with three threads; epoch 63 reproduces. `make check` passes (3,356 Python tests, 22 optional skips; 30 Rust tests). No EU5 launch or control by the agent.

2026-11-15, **1.3.0 development hub** (source `d8375a8`, unpublished; pending epoch 64). [V-EXEC] The standard updater built and installed `rnw_exp_hub` in the existing Windows/Proton profile (EU5 not running); its Wine self-test reported that the window, native kernels, world codes, shell and bridge work. Wheel SHA-256 `f8673294be0ad849e77cec2ac12c2d036c25bfedf1e16dfc7dc25359e8bba48f`; Tauri window `067956bb644eb89b29fa43501aa0da5a0427c1a4b2e2512a0c94cbdba1bcdcd1`; launcher `49674400462cacc88be19be07bd7d27e09c35c4a0d8d5cbaa8ab85d540966932` (unchanged). The former hub (`386c001`) is retained at `.rnw-hub-backups/1.3.0-1794728705508387527`. The 25 world folders, the playset, saves and settings are unchanged; this did not publish or update the Workshop item.

2026-11-15, **Grounds sized against their neighbours, the shore corrected, the climate smoothed once** (source `295deea`, pending epoch 64 of 1.3.0, C538; the owner's request to finish the mountains and the climate). [V-EXEC] Installed `rnw_exp_world_uc6q6tihfq` (continents, seed 20261115, code `RNW1-080G0-00000-0KAA7-V041G-00813-G59Q0-KQ`, 909 files) with the staged installer: `kkgvhey7ry`'s code with its peoples rolled again, so a new world id (checked free in the profile and both libraries beforehand) on the same land. The folder was new (25 world folders before, 26 now; the 29 existing mod folders and the 9 profile root files are unchanged). On whole locations its coastal flatland is 0.05 of an octave smaller than the inland flatland beside it (`kkgvhey7ry`: 0.06 larger; vanilla 0.10–0.17 smaller), its inland mountains 0.09 smaller than the flatland beside them (0.29; vanilla 0.02–0.09), 176 ‰ of its neighbours differ in climate (277; vanilla 148–215) and 14 ‰ of its locations share their climate with none of their neighbours (51; vanilla 13–30); neighbours differ by more than an octave in 88 ‰ of the pairs and by more than two in 4.2 ‰ (vanilla 99–108 and 4.1–4.4). The epoch-64 reference world (884 files, `babbfb58…d343`) was made without the cache and reproduced with three threads; epoch 63 reproduces; memory floor 6.88 GiB. `make check` passes (3,358 Python tests, 22 optional skips; 30 Rust tests). No EU5 launch or control by the agent.

2026-11-15, **1.3.0 development hub** (source `295deea`, unpublished; pending epoch 64). [V-EXEC] The standard updater built and installed `rnw_exp_hub` in the existing Windows/Proton profile (EU5 not running); its Wine self-test reported that the window, native kernels, world codes, shell and bridge work. Wheel SHA-256 `761d257ca0a850f2b2639ff307856493eb016c543d3840240fab70d273ef037f`; Tauri window `b64127534123047791845ea046b093a57de8ed6af790b97d6412759373224867`; launcher `49674400462cacc88be19be07bd7d27e09c35c4a0d8d5cbaa8ab85d540966932` (unchanged). The former hub (`d8375a8`) is retained at `.rnw-hub-backups/1.3.0-1794744649928659822`. The 26 world folders, the playset, saves and settings are unchanged; this did not publish or update the Workshop item.

2026-11-16, **Coastal cells sized at the inland density, inland cells banded, two gradations, gentler polar approach** (source `630d426`, pending epoch 64 of 1.3.0, C539; the owner's request to finish the mountains and the climate). [V-EXEC] Installed `rnw_exp_world_d7w4gsxhse` (continents, seed 20261115, code `RNW1-080G0-00000-0KAA7-V041G-00813-G5XMR-50`, 911 files) with the staged installer: `uc6q6tihfq`'s land with its peoples rolled again, so a new world id (checked free in the profile and both libraries beforehand). The folder was new (26 world folders before, 27 now; the 30 existing mod folders and the 9 profile root files are unchanged). On whole locations neighbours differ by more than an octave in 94 ‰ of the pairs, by more than two in 3.9 ‰ and by more than three in 0.1 ‰ (`uc6q6tihfq` 88, 4.2 and 0.3; vanilla 99–107, 3.9–4.4 and 0.1), 0.1 ‰ of the locations are under a quarter of their neighbours' median (0.7; vanilla 0.6–1.0), and 85 ‰ of the pairs over two octaves lie by the polar bands (234–333 before). Coastal hills are 0.09 of an octave larger than the flatland beside them (0.12), the coastal flatland 0.03 smaller than the inland, the climate as in `uc6q6tihfq` (177 ‰ of neighbours differ, 14 ‰ alone). The epoch-64 reference world (884 files, `17b974b3…a47c`) was made without the cache and reproduced with three threads; epoch 63 reproduces; memory floor 6.87 GiB. `make check` passes (3,363 Python tests, 22 optional skips; 30 Rust tests). No EU5 launch or control by the agent.

2026-11-16, **1.3.0 development hub** (source `630d426`, unpublished; pending epoch 64). [V-EXEC] The standard updater built and installed `rnw_exp_hub` in the existing Windows/Proton profile (EU5 not running); its Wine self-test reported that the window, native kernels, world codes, shell and bridge work. Wheel SHA-256 `198a26e2654f2a413b5efad9b5f82adbe61901843da84a03b31aff149bfa6fc3`; Tauri window `e048be36c27e54c991922c5d9a82850e58883130eded4f675f34135253cfc326`; launcher `49674400462cacc88be19be07bd7d27e09c35c4a0d8d5cbaa8ab85d540966932` (unchanged). The former hub (`295deea`) is retained at `.rnw-hub-backups/1.3.0-1794839582403898137`. The 27 world folders, the playset, saves and settings are unchanged; this did not publish or update the Workshop item.

2026-11-20, **M55D with Eurasia's enclosed waters and the northern Atlantic retained** (source after `d3c6f0a`, pending epoch 64 of 1.3.0). [V-EXEC] Installed `rnw_exp_world_y6viwdkqid` (M55D Eurasian Waters) in the existing Windows/Proton profile (EU5 not running; 1,453 files verified). The world code is unchanged, so the id is that of the earlier builds of the same code, which this one replaced; no other world folder changed. The full cold export took 192.6 s at 16 threads. The Bay of Bengal, the Celtic Sea, the Bay of Biscay and the passage between Greenland and Britain stay in the Eurasian canvas, Africa's canvas begins at its generation limit, and the open oceans are generated. The four-canvas plan and the shared borders are in [experiment 071](071-continent-geography/README.md#four-canvases-on-m55d).

2026-11-20, **Asian land bridge and smooth junction relief** (source `eabc7a4`, pending epoch 64 of 1.3.0, C549; the owner's report of straight artificial lines in the required connection to Asia and relief faults at it). [V-EXEC] Installed `rnw_exp_world_kqagfx4u4d` (Asian Land Bridge) in the existing Windows/Proton profile (EU5 not running; 1,454 files verified, manifest digest `a431b875cfd3b8c55198a71a08fe7e6d72b8c051d1ec268431088852986dfe87`). It is the owner's Africa world (`stwuvklr4b`: Africa continents, Oceania archipelago, the connection to Asia required) with its peoples rerolled, so the land and seas are those of the new code and the id is new. The first build of this change, `rnw_exp_world_zdoyiwlco3` (source `5fec2f9`: a straighter bridge and a cut shore that kept a quarter of its excess height), stays installed under the title "Asian Land Bridge (first build, superseded)"; no other world folder changed, and both records are in the native library. The land connection is a winding bridge that swells and narrows, the retained height is carried into the generated land by interpolated averages, and only retained ground cut by generated sea is limited, to the installed coasts' 90th-percentile profile with a saturating margin. The standard updater then built and installed `rnw_exp_hub` in the same profile (the working tree's sources, which also hold the uncommitted EU5 1.4.9 compatibility changes of another task); its Wine self-test reported that the window, native kernels, world codes, shell and bridge work. Wheel SHA-256 `1bfb651e7ddaa205181b68f9bf748b27933cf8e0c78c48bc7961d5275a04f207`; Tauri window `2df0a47b1cc443bef6e4089eb3700169f2f3b1669b66e974876221b551782152`; launcher `49674400462cacc88be19be07bd7d27e09c35c4a0d8d5cbaa8ab85d540966932` (unchanged). The hub that preceded this task is retained at `.rnw-hub-backups/1.3.0-1795181577416493417`, the intermediate one (source `cb4e741`) at `.rnw-hub-backups/1.3.0-1795183070169301411`. This did not publish or update the Workshop item.

2026-11-20, **Subtropical Drylands** (pending epoch 64 of 1.3.0, C550).
[V-EXEC] Installed `rnw_exp_world_x7iyaehrui` in the Steam Proton profile for EU5 1.4.9 /
build 26655995. It uses Asian Land Bridge's seed and geography settings with a new peoples
roll to give it a new library ID. The selection map is visible. All 1,454 canonical files
verify against `1255218644c686e2f477378cea4261ff7f53b1153720b2df60adf844ba372b6b`,
including the 18 selection-cover files in the recovery receipt. The installation adds
one world folder and its library record. The [terrain audit](../docs/terrain-biomes.md#drainage-before-cells-130--epoch-64)
records the desert and dry-climate shares.

The updated local `rnw_exp_hub` passed both offscreen Wine self-tests and installed-file
verification. The previous hub is in `.rnw-hub-backups/1.3.0-1795192048513520416`.
The Windows wheel SHA-256 is `033476bc5b29cfb29b0cf5890fde0c691cec4bf5d565f83ca9110bc04e9f53ee`.
This hub includes the checkout's existing 1.4.9 compatibility work. The locked checks passed
with 3,706 Python and 39 native Rust tests. The 884-file epoch-64 reference reproduces
byte for byte at 12 and 8 threads. The epoch-63 reference reproduces its recorded 1.4.9 output.

2026-11-20, **Mamluk and Damascus starts** (pending epoch 64 of 1.3.0, C551).
[V-EXEC] Installed two worlds in the Steam Proton profile for EU5 1.4.9 / build 26655995.
Both use Subtropical Drylands' geography and one new peoples roll. Each verifies all
1,454 canonical files, including the 18 selection-cover files in the recovery receipt.

| World | Folder | Manifest SHA-256 |
|---|---|---|
| RNW: Mamluk Sultanate | `rnw_exp_world_hr5p3d47ly` | `141e680b84ce6f9a101e83269927aa01dfa1521f50840934a63dcb32ae757531` |
| RNW: Sultanate of Damascus | `rnw_exp_world_oab37zwklf` | `634647751dc1ee5519058ec35c431efb77760638497c3e3e90168b13914a7ae4` |

The [continent plan](../docs/continent-generation-plan.md#the-mamluks-asian-holdings)
records the installed ownership audit. The updated local `rnw_exp_hub` passed both
Wine offscreen self-tests and installed-file verification. Its previous copy is
in `.rnw-hub-backups/1.3.0-1795194361624820175`. The Windows wheel SHA-256 is
`b81230244382f636d910f447ea5ee37d62b7109cd532085540587d60c51ad386`.
The locked checks passed with 3,712 Python tests and 39 native Rust tests.
The Tauri checks passed with 50 tests and a production build. The installed-game
reference check reproduced the 884-file epoch-64 America-only golden.

2026-11-21, **Generator window for several continents** (source `887110d`, pending epoch 64 of
1.3.0; window and atlas metadata only). [V-EXEC] The standard updater built and installed
`rnw_exp_hub` in the existing Windows/Proton profile (EU5 not running). Both Wine offscreen
self-tests passed (window, native kernels, world codes, shell and bridge), and the installed
files verified. The hub that preceded this task is retained at
`.rnw-hub-backups/1.3.0-1795256772264117394`, the intermediate one (source `a5e5de9`) at
`.rnw-hub-backups/1.3.0-1795257402424501618`.
Wheel SHA-256 `5ebb5e0ac0487ac1844e79fd86ad951a79a054981c684a6bd54fbb36304a8bdb`; Tauri window
`9bc651c591939ec74fc68c86019610773b7985aa4e234a2b8e280e9f7f700d39`; launcher
`49674400462cacc88be19be07bd7d27e09c35c4a0d8d5cbaa8ab85d540966932` (unchanged). The change
covers the progress phases, a block for each continent in the new world's settings,
sketches of every continent that is switched on, kept lands and continent names on the map,
and the land editor's view of the whole world. A new world's atlas also records where its
box lies on the map (`origin`, under `.metadata`). The 884-file epoch-64 reference
reproduced byte for byte, so no new world was installed. The locked checks passed with
3,736 Python and 39 native Rust tests; the Tauri checks passed with 50 tests and a
production build. No world folder, save, playset or setting changed. This did not publish
or update the Workshop item.

2026-11-21, **Land editor for every continent** (source `6c8db56`, pending epoch 64 of 1.3.0;
worlds without drawn Africa or Oceania are unchanged). [V-EXEC] The standard updater built and
installed `rnw_exp_hub` in the existing Windows/Proton profile (EU5 not running). Both Wine
offscreen self-tests passed and the installed files verified. The hub that preceded this task
is retained at `.rnw-hub-backups/1.3.0-1795274588556048824` (an intermediate one, built before
the editor's view of the world was reworded, at `.rnw-hub-backups/1.3.0-1795275048719932849`).
Wheel SHA-256 `00b0152d1b22e083a00a323adefbbddcc0d54982ace1b14e662eb866714bd155`; Tauri window
`e58fa35c962896e3a0a81151f4adebc55b79562cacd48ce94d3e7bbc77d6ca32`; launcher
`49674400462cacc88be19be07bd7d27e09c35c4a0d8d5cbaa8ab85d540966932` (unchanged).

[V-EXEC] One world installed as a new folder, made through the window's own controller on
EU5 1.4.9 / build 26655995 (seed 7, 309 s): America generated (Continents), Africa drawn as a
supercontinent on its own sheet (image `5d64eb69b0f0`, connection to Asia required) and Oceania
drawn as an archipelago (image `9fd3381fc1ed`). It passed every export validator and verifies
all 1,467 canonical files; both images are kept beside it in both libraries.

| World | Folder | Manifest SHA-256 |
|---|---|---|
| Drawn Africa and Oceania | `rnw_exp_world_nmqkikbslg` | `76621e7cb261451ef751871ead1e408e07e2d07fd229eb28809cfe7420c15eb4` |

The change lets Africa and Oceania be drawn in the land editor as America's always could be:
`continents.<key>.mask.id` in the code, `land_mask_africa.png` and `land_mask_oceania.png`
in the library and the world file, and a continent's editor sheet cut from the export's own
seeded plan. A drawn Africa alone (122 s) and a drawn Africa with Oceania (205 s) also passed
every validator in scratch exports. The 884-file epoch-64 reference reproduced byte for byte.
The locked checks (`make check`) passed with 3,753 Python tests (22 skipped) and 39 native Rust
tests; the Tauri checks passed (svelte-check, 50 tests, a production build). The installed
world's recovery check of its library files passed in both libraries.
The window was driven in a headless browser on the real game map: the continent switch, each
sheet, a drawn Africa re-opened and the chosen sketch's land offered as a start. No existing
world folder, save, playset or setting changed. This did not publish or update the Workshop item.

2026-11-21, **1.3.0 development hub with the ICU forwarder for Valve's Proton** (source `070d14d`, unpublished; C553, a Steam Deck player's report of the classic window's `DLL load failed while importing QtWidgets`). [V-EXEC] The standard updater installed `rnw_exp_hub` in the existing Windows/Proton profile (EU5 not running; every file verified, the previous hub retained under `.rnw-hub-backups`); its Wine self-test reported that the window, native kernels, world codes, shell and bridge work. The hub is 168 MiB and gains `generator/compat/icuuc.dll`, a 6 KB forwarder to `icu.dll` built from `packaging/icuuc` (SHA-256 `43352a45e46417446c659ba1a680e4dd953014a393105e5e70f74a01ed4ba9a0`, equal in two builds); the wheel is `336d743bdff5275824dc06b055d5028c1ca3d274492a9f382da53bd1a02c93b7`, the Tauri window `13660965304fca1344a9cf47c84610810cf0eba0cd1cecffba6eef6c82e79436` and the launcher `49674400462cacc88be19be07bd7d27e09c35c4a0d8d5cbaa8ab85d540966932` as before. The same candidate's `rnw.gui --self-test` passed in fresh prefixes under Proton Experimental (the log names the forwarder), GE-Proton 11-6 and CachyOS 11.0 (their own `icuuc.dll` is used); under Valve's Proton 10.0 it stops in `import numpy` before Qt. The locked checks passed with 3,762 Python tests (22 skipped) and 39 native Rust tests. No world, save, playset or setting changed; this did not publish or update the Workshop item, and the new binary needs a VirusTotal scan at release.

2026-11-21, **1.3.0 development hub with the classic window level with the Tauri window** (source `12ed128`, unpublished; owner: Qt must not fall behind Tauri). [V-EXEC] The standard updater installed `rnw_exp_hub` in the existing Windows/Proton profile (EU5 not running; every file verified, the previous hub retained under `.rnw-hub-backups`); its Wine self-test reported that the window, native kernels, world codes, shell and bridge work. The wheel is `0c580cb1516f8578e32b6c366f12445f4ccd8530f534f75e1ae3cba73a7aff10`; the Tauri window, the launcher and `icuuc.dll` are unchanged. The classic window gained the land tools and land editor of every continent (painted by the processor), the queue's rows with removal, the made world's title and Open button, and the map's kept lands and continent names. [V-LOCAL] The map was drawn offscreen from a real world of three continents (grey kept lands, America, Africa and Oceania named); the editor was drawn offscreen from a ready land. The locked checks passed with 3,789 Python tests (22 skipped); no Rust changed. No world bytes changed, so no epoch or golden; no world, save, playset or setting changed, and this did not publish or update the Workshop item.

2026-11-22, **Africa's old coast left out of Asia's seas** (source `5919c46`, pending epoch 64 of 1.3.0; worlds of fewer than three continents are unchanged). [V-EXEC] One world installed as a new folder, made by `rnw world` with the rerolled-peoples code of the owner's `qpktias5fw` (the same land and seas; EU5 1.4.9 / build 26655995, 195 s at 16 threads): America, Africa and Oceania as in the owner's three worlds of 2026-11-21. It passed every export validator, including the new one on generated sea locations with no generated neighbour, and the 1,483 files were verified by the standard install step; the 31 existing mods and the 9 profile files were checked equal before and after. The owner's `qpktias5fw`, `3g7cnchztq` and `5qy3igaqzu` are untouched. The fix was exported on those three codes and on seeds 101 and 202 of the sweep: generated sea locations under 1,500 px 11 → 0 in the owner's world (the same 0 in the other four); retained sea zones that touch replaced land and no retained land 27 → 0 (all 34 → 7). The locked checks passed with 3,795 Python tests (22 skipped); no Rust changed. The local hub was not rebuilt: the working tree holds another job's unfinished window theme and its catalogue edits, which a hub build would package; it follows once those are committed. This did not publish or update the Workshop item.

| World | Folder | Manifest SHA-256 |
|---|---|---|
| America, Africa and Oceania, Red Sea without the African coast | `rnw_exp_world_kbrn7frnzq` | `dda1ac9f60a3430d04c99975024ebf328ca79fd85e0f717cf411cf179ec8f8c3` |

2026-11-22, **The coasts of a replaced continent in every selection** (source `550fb74`, pending epoch 64 of 1.3.0; worlds of all three continents and America-only worlds are byte for byte as before). [V-EXEC] Two worlds installed as new folders by `rnw world` (EU5 1.4.9 / build 26655995, 108 s and 145 s at 16 threads), Africa alone and Africa with Oceania, from the seed-101 codes of the continent sweep. Both passed every export validator, including the enclosed-small-sea-location check that now runs for every composed world; the files were verified by the standard install step, and the 32 existing mods and the 9 profile files were checked equal before and after. The owner's installed worlds are untouched. Before the change the Africa-only world had 16 generated sea locations of a few to 151 px among retained water (Gulf of Tunis, Annaba, Jeffara, Cape Muhammad, Safaga, Dahlak, Bab-el-Mandeb) and 50 retained coastal zones that washed only replaced land; now both are 0 (Africa with Oceania 70 → 0 zones, 29 → 0 canvas pieces, and Oceania's Maden islet in Raja Ampat is drowned in the retained strait). Exports of Africa, Oceania, Africa with Oceania, America with Africa and America with Oceania at seeds 101 and 202 and a drawn Africa pass; the all-continents world installed earlier today and the America-only epoch-64 reference come out byte for byte. The locked checks passed with 3,805 Python tests (22 skipped); no Rust changed. The local hub was not rebuilt: the working tree holds another job's unfinished window changes, which a hub build would package. This did not publish or update the Workshop item.

| World | Folder | Manifest SHA-256 |
|---|---|---|
| Africa alone, Red Sea and Mediterranean shore without the old coast | `rnw_exp_world_rx5k2vwo6x` | `6073fce2ea2f0a60ad48606ac8579d939e806146d9d1df5982e49c9abe741b91` |
| Africa with Oceania | `rnw_exp_world_irwmcanret` | `1b630904bbc567433fba6c469d959ed6cf144ea5abf00c876631b7537afebbf0` |

2026-11-22, **Composed worlds past the sea, culture and port checks** (source `c1183a1`, pending epoch 64 of 1.3.0; America-only worlds are byte for byte as before, and a composed world differs only where a bridge to the European coast is refused). [V-EXEC] The world of a screenshot that stopped with "Sea cutout at cell 10054 has no coast or retained sea" (America, Africa and Oceania, seed 15416744192514873304) installed as a new folder by `rnw world` (EU5 1.4.9 / build 26655995, 207 s at 16 threads). The same seed also stops at the pre-fix commit `b7e0bb1` with that message. Of seven seeds of that selection five stopped at `b7e0bb1` (sea cells unreachable, Old World sea boundary, Sea cutout) and all seven generate now; 14 more exports of the selections with Africa and Oceania, with America, and Africa alone generate too.

| World | Folder | Manifest SHA-256 |
|---|---|---|
| America, Africa and Oceania, the Mediterranean bridge without a closed bay | `rnw_exp_world_jyz3oph7te` | `a363296962c709e0012aca4b894baef12f8a54a876cc6978289d978462b84245` |

2026-11-23, **Morocco and the Mamluks keep the society of their African holdings** (source `7a152b1`, pending epoch 64 of 1.3.0, C554; the owner's report of Morocco and the Mamluks starting with a tiny, equal income and almost no levies, and collapsing at once). [V-EXEC] One world installed as a new folder, made by `rnw world` (EU5 1.4.9 / build 26655995, EU5 not running) from the code of the owner's `numhi4jlzg` (America, Africa and Oceania, Morocco and the Mamluks kept) with the resources rerolled, so that world stays as it was. The land, seas and peoples are the same; the written setup differs where the two countries' African holdings lie. Morocco's 86 holdings carry the pops, 9 towns, market and 5 buildings of the 86 locations it owned in vanilla (1,812.2 thousand pops, the donors' totals exactly, where `numhi4jlzg` has 2,927 thousand tribesmen and no town, market or institution); the Mamluks' 68 carry those of Egypt's (4,807.1 thousand pops, 6 towns with Cairo a megalopolis, one market, 7 buildings, where it has 634 thousand tribesmen).

| World | Folder | Manifest SHA-256 |
|---|---|---|
| America, Africa and Oceania, Morocco and the Mamluks with their African society | `rnw_exp_world_2prnfya2fq` | `16955efea5b222f4fa126f676e8d259bc009e7f4efffbafc96a55f71b69a2623` |

The record is in both libraries, native and Proton, and loads and recovers there. The locked
checks passed with 3,837 Python tests (22 skipped); the 884-file epoch-64 America-only
reference reproduced byte for byte. The updated local `rnw_exp_hub` passed both Wine
offscreen self-tests and installed-file verification; its previous copy is in
`.rnw-hub-backups/1.3.0-1795443384467044698`. The Windows wheel SHA-256 is
`13b19ed7db7496d33c30975428e8f874172ca7f35c2914051582a0ea9105d465`.
No existing world folder, save, playset or setting changed. This did not publish or update the Workshop item.

2026-11-23, **Every passable location small enough to draw a city on** (sources `71b979b` and `18184b6`, pending epoch 64 of 1.3.0; C555, R-009; a report that opening "City of Sara" in `RNW: Combined world VH3M` stopped EU5 with a stack overflow, twice). [V-EXEC] One world installed as a new folder: `RNW: Combined world FYTR` in `rnw_exp_world_fytrhjmjxs`, the settings of VH3M (America, Africa as a supercontinent, Oceania as an archipelago) on seed 20261123, made by `rnw world` for EU5 1.4.9 / build 26655995; all 1,483 files were verified by the standard install step, and the 13 existing mods and 10 profile files were checked equal before and after. Its largest passable location is 15,445 pixels (the owner's VH3M had Sara at 28,154 and 50 locations above 15,000); the export validator stops at 20,000. VH3M, X5AP, JYFR, PRNF, a `wall`, an `archipelago` and a `continents` world were exported again: the largest passable location is 13,285 to 16,246 pixels (up to 56,436 before) and the contrast between neighbours is that of the code before (pairs over one and two octaves in per mille: VH3M 104.2/4.3 to 103.1/4.2, X5AP 114.4/5.0 to 108.6/4.6, PRNF 105.6/3.3 to 102.6/3.0). The pending reference digest is `b4917b8f24fa29cea7924567787e9b3dc16d6756a9cbfdff8316317310d8fb1b` (884 files; the code before still made `71b89c0e…ea0a8`). The existing `rnw_exp_world_vh3m2efqeq` and its save still hold Sara at 28,154 pixels and are untouched; only new worlds carry the fix. The locked checks passed with 3,843 Python tests (22 skipped); no Rust changed.

The updated `rnw_exp_hub` passed both offscreen Wine self-tests and installed-file verification; its previous copy is in `.rnw-hub-backups/1.3.0-1795459304050021629`. The Windows wheel SHA-256 is `424725578d1219860375acee75ef7879420d44f7cb7ee32dc952766eccc7a0a0`. No existing world folder, save, playset or setting changed. This did not publish or update the Workshop item.

2026-11-23, **People follow the plan** (sources `bcd2901` and `e350b15`, pending epoch 64 of 1.3.0; C556; the owner's request to rework the population, after the report that the largest generated cities lay among the largest locations). [V-EXEC] One world installed as a new folder: `RNW: Combined world WGT7` in `rnw_exp_world_wgt7r6mwro`, the settings of VH3M (America, Africa as a supercontinent, Oceania as an archipelago) on seed 20261124, made by `rnw world` for EU5 1.4.9 / build 26655995; all 1,483 files were verified by the standard install step, and the 14 existing mods and 10 profile files were checked equal before and after. Within climate and topography the slope of log2 population on log2 area is America −0.45, Africa +0.13 and Oceania −0.07 (vanilla −0.39, +0.18, −0.05); its largest passable location is 15,034 pixels. Six worlds were exported with the code before and the new code (the three composed ones, a `continents`, an `archipelago` and a `wall` world): slopes before +0.72 to +1.24, after −0.43 to +0.16 save one African −0.27; cities and towns at the 0.28 to 0.62 area percentile (0.67 to 0.92 before; vanilla America 0.15); people in cells above 10,000 pixels up to 8.5 % (up to 20.8 %); total population within 1 %, the counts of cities and the uninhabited share unchanged; the spread within a class is narrower (sd of log2 population 0.9 to 1.2 against 1.1 to 1.5). The pending reference digest is `693076f35bf553270cb7e8c169feb63210f84075a3ee34c0d0f39f2f94de264a` (884 files; it was `b4917b8f…fb1b`), reproduced by the installed-game check; epoch 63, made with the code before and with the new code on EU5 1.4.9, gives one digest (`b7d4cfa6…8918`; the frozen 1.4.7 reference does not apply to this game build). The existing `rnw_exp_world_vh3m2efqeq` and its save still hold "City of Sara" at 28,154 pixels and are untouched; only new worlds carry the change. The locked checks passed with 3,851 Python tests (22 skipped) and the Rust tests.

The updated `rnw_exp_hub` passed both offscreen Wine self-tests and installed-file verification; its previous copy is in `.rnw-hub-backups/1.3.0-1795465460922959977`. The Windows wheel SHA-256 is `14d4402ebc49f3fa4db3a9ae39db00ce79a2b3600b0eee9558b425cae77051c6`. No existing world folder, save, playset or setting changed. This did not publish or update the Workshop item.

2026-11-23, **Africa joined to Iberia at the Strait of Gibraltar** (source `6ba9c78`, pending epoch 64 of 1.3.0; C557; the owner's question whether Iberia should always keep the strait). [V-EXEC] One world installed as a new folder by the install step, from the code of America, Africa and Oceania on seed 101 with *Require the land connection to Iberia* (EU5 1.4.9 / build 26655995, EU5 not running): `rnw_exp_world_rftiwnhuff`, 1,481 files verified, the 15 existing mods and 10 profile files checked equal before and after. The generated land touches seven Iberian locations, all on the Andalusian and Granadan coast (Adra to Gibraltar), and the Mediterranean (3.0 million pixels of sea) is a body of water apart from the Atlantic; in the world of Africa with America on seed 202 the link has the same effect (3.0 million pixels apart), and with the link off that world has the Mediterranean and the Atlantic as one body of 5.2 million pixels. Africa alone on seeds 7, 42, 101 (with the Asian link) and 999, and Africa with America or Oceania on seed 202, export too and touch only Gibraltar, Algeciras, Tarifa, Marbella and Málaga. Africa alone on seed 101 with the link off wrote 801 of its 802 files as the commit before the option did; the 802nd is the library record, which differs in its creation time and duration.

| World | Folder | Manifest SHA-256 |
|---|---|---|
| America, Africa and Oceania, Iberia joined at the strait | `rnw_exp_world_rftiwnhuff` | `32a659ea9f9a769d72fb4f808547f50638f7c3f63cf7f54e873eacc77d9da193` |

The record is in both libraries, native and Proton, and loads and recovers there. The locked checks passed with 3,869 Python tests (22 skipped) and the installed-game reference check of the epoch-64 America-only world. The updated local `rnw_exp_hub` passed both offscreen Wine self-tests and installed-file verification; its previous copy is in `.rnw-hub-backups/1.3.0-1795473790062876646`. The Windows wheel SHA-256 is `6c84fe16108429eca46408af9711fd955908f1636e8d4726f06ec8eaf0c565f6`. The source-run window binary was rebuilt with `npx tauri build --no-bundle --ci`. No existing world folder, save, playset or setting changed. This did not publish or update the Workshop item.

2026-11-24, **Even sea cells** (source `05a823c`, pending epoch 64 of 1.3.0; C558; the owner's request for sea cells that are cells, of one size, with straight borders and none that reaches across a strait). [V-EXEC] One world installed as a new folder by the install step, from the code of the continents preset on seed 7 (EU5 1.4.9 / build 26655995, EU5 not running): `rnw_exp_world_jannkgkv7k`, 911 files in the mod folder: 884 of the manifest's 908 entries by SHA-256 (the other 24 are library-only), and 27 files of the library's metadata. Against the same code made with the commit before (compared as cells a ship can use): largest cell 62.5 to 34 thousand pixels, cells above 1.8 times the median 36 to 11, most neighbours of a cell 12 to 8, cells with nine or more neighbours 8 to 0, folds for the port rule 32 to 10. The same change also exported on the archipelago, islands and wall presets and on one world of America, Africa and Oceania together, each passing the export's own checks. No cell of that world holds the water of both sides of a strait narrower than 0.6 of a cell (0 of 4 straits in the continents world; 2 of 26 up to a cell wide, each holding 3 thousand pixels beyond one mouth).

| World | Folder | Manifest SHA-256 |
|---|---|---|
| Continents, seed 7, even sea cells | `rnw_exp_world_jannkgkv7k` | `37ab16abbb6ca4752e05438da09d34251656e8f16c4d562f3571df55ff7fa3d0` |

The record is in both libraries, native and Proton, and loads and recovers there. The pending reference digest is `662acae0caada4bf8935fe1cc79c59693822e0169c5bfb5945790c206215e292` (884 files; it was `693076f3…4264a`), reproduced by the installed-game check in 216 s against 201 s with a peak of 9.8 against 10.4 GiB; epoch 63, made with the code before and with the new code on EU5 1.4.9, gives one digest (`b7d4cfa6…8918`). The locked checks passed with 3,895 Python tests (22 skipped) and 49 Rust tests. The updated local `rnw_exp_hub` passed both offscreen Wine self-tests and installed-file verification; its previous copy is in `.rnw-hub-backups/1.3.0-1795524637863203693`. The Windows wheel SHA-256 is `8a38b8053eeb1eb976bc3a538b9df55138edc01051d9aa67336275ccc067a7aa`. The install step added the one world folder and replaced only `rnw_exp_hub`. This did not publish or update the Workshop item.

2026-11-25, **Small-island sea cells** (`de968fe`, pending epoch 64 of 1.3.0, C558).
[V-EXEC] Exported Islands seed 7 on EU5 1.4.9 / build 26655995. The port and navigation checks
passed. The new folder's 913 files match the prepared mod, all 884 gameplay files match the
export manifest by SHA-256, and recovery from the installed receipt succeeds.

| World | Folder | Manifest SHA-256 |
|---|---|---|
| Islands, seed 7, small-island sea cells | `rnw_exp_world_wawecpqd2e` | `c2c7d931b21fd1a52229003608b79fdc640dc45201225922e9dabb045f4b0b9e` |

`make check` passed with 3,899 Python tests (22 skipped) and 49 Rust tests. The pending epoch 64
reference reproduced as `c9fe0929f131c5dbb66c5a79de14be93dfc6a36df6e5aab4021896afe61d72bf`
(884 files) in 245 seconds. The epoch 63 comparison on this installation still yields
`b7d4cfa6…8918` (884 files). Both Linux window self-tests passed. The updated local
`rnw_exp_hub` passed both offscreen Wine self-tests, the weighted overlap check with its
Windows native module, and installed-file verification. The Windows wheel SHA-256 is
`28a4c5d04ebc76f1e3001d10b07a343ab6ccff0d0d8e8e9fcc030cbec14b108b`. The previous hub is in
`.rnw-hub-backups/1.3.0-1795567667405389118`.

2026-11-25, **Rectangular offshore grid** (`42233f2`, pending epoch 64 of 1.3.0, C558).
[V-EXEC] Islands seed 7 with the peoples roll advanced once so the new export has its own
folder. Parnoban's four land locations occupy the same pixels as in the disk version. They
now meet four natural sea cells, with all four ports. The export verifies 6,801 ports and
reports zero unreachable generated zones. All 884 gameplay files match the installed manifest
by SHA-256. All 913 installed files match the prepared copy and the library receipt recovers.

| World | Folder | Manifest SHA-256 |
|---|---|---|
| RNW: Scattered islands LPWP | `rnw_exp_world_lpwpdbgrlc` | `aa861c72d726b1ec51b07760e68ef1f8129e553f7cd7b8dd70eb64948fba41db` |

`make check` passed with 3,902 Python tests (22 skipped) and 48 Rust tests. The epoch 64 reference
reproduced as `aa25277321d2ef72a576f14fa4a54b722c8a8ff0dbfafdefac79c1b7a0fbabf4` (884 files).
The epoch 63 comparison on EU5 1.4.9 matched `b7d4cfa6…8918` (884 files). The separate
three-continent export (seed 101, Iberian link required) checked 4,363 ports and had no unreachable
generated sea zones. The Linux window self-tests and
both offscreen Wine self-tests passed. In the Windows package a separate raster test placed
two off-centre islets in the same unchanged grid rectangle. The Windows wheel SHA-256 is
`d50f313a379ce42f9dfaf0ec9d934be177679cbf729837d35957d27d9fb7ba46`.
The hub passed installed-file verification and its previous copy is in
`.rnw-hub-backups/1.3.0-1795603178027674986`.

2026-11-25, **Atlas alignment and Oceanian island placement** (`b3ade15`, pending epoch 64 of
1.3.0, C559). [V-EXEC] Islands seed 7, with the peoples roll advanced again from LPWP to give the
candidate its own folder. The installed map keeps the original colours of all 31 translated
groups, 29 of them Oceanian, over 506,046 pixels. None of the 44 Oceanian groups moved east.
The export checks 6,808 ports and finds no unreachable generated sea zones. The installed copy
matches all 913 prepared files by SHA-256, including all 884 gameplay files, and the library
receipt recovers.

| World | Folder | Manifest SHA-256 |
|---|---|---|
| RNW: Scattered islands BKJB | `rnw_exp_world_bkjbp2mk4h` | `81561af949095eaf9c4cc221dd374a79b9d3c0ee7d472e4941bdcfecb6d78367` |

The local America and Oceania export (seed 101, Oceania Archipelago) writes 999 verified gameplay
files, checks 4,319 ports and has no unreachable generated sea zones. Its new island group
falls within the Oceanian shelf and is filed under Oceania in the emitted map. The re-run of the
epoch 64 reference yielded `473336d87fb2483ddf2417c76e8151a1df92f7419bd64b1d2c2446fbc78a435f`
(884 files). Locked sync and `make check` passed with 3,906 Python tests (22 skipped) and 48
Rust tests. Both window self-tests passed on Linux and on the installed Windows hub under
Wine. The Windows generator also recovered the old LPWP atlas at the correct wrap position.
The hub passed installed-file verification. The Windows wheel SHA-256 is
`77679f6d2e1753a4ad43ca37e9b8e7c3b2838a5d5c998081f1bfef4ae6fcc3bf`. The hub present before
the task is in `.rnw-hub-backups/1.3.0-1795606703790366962`.

2026-11-25, **Mediterranean identity with generated Africa** (`c2d8c68`, pending epoch 64
of 1.3.0, C560). [V-EXEC] Installed the three-continent world of seed 101 with open
Gibraltar into the Steam Proton profile for EU5 1.4.9 / build 26655995. All 1,492
installed files match the prepared mod, including the 1,463 recorded gameplay files.
The library receipt recovers and the export checks 4,317 ports with zero unreachable
generated sea zones.

| World | Folder | Manifest SHA-256 |
|---|---|---|
| RNW: Combined world MNQT | `rnw_exp_world_mnqtyqqcur` | `1acdac5670ee44f32f577acf5f25b7266f637a7a748645919018a049eaf17eb9` |

Locked sync and `make check` passed with 3,911 Python tests (22 skipped) and 48 Rust tests.
The America-only reference reproduces the existing epoch 64 digest `473336d8…435f`
(884 files). The updated hub passed both offscreen Wine self-tests and file verification.
The Windows wheel SHA-256 is
`c701af8ac664cb55893ba68b1bf7c58fdc62a6a197db828f01646bd8f12b858c`.
The Windows binaries match the previous hub, which is now in
`.rnw-hub-backups/1.3.0-1795621844191672908`.

2026-11-25, **Open Atlantic island sites** (`b431e27`, pending epoch 64 of 1.3.0, C561).
[V-EXEC] Installed the America and Africa world of seed 101 into the existing Steam Proton profile
for EU5 1.4.9 / build 26655995. Its 1,376 installed files match the prepared mod, including all
1,347 gameplay files in the manifest. The library receipt recovers. Installation verified ten
profile files by hash and the existing 21 mod folders by file size and modification time.

| World | Folder | Manifest SHA-256 |
|---|---|---|
| RNW: America & Africa 3RAG | `rnw_exp_world_3ragquejl7` | `af36f85feeed1bf3699b5dc96b17335f8feaf6ab290a0aa92dd85445552f4cc4` |

The two-continent export checks 3,999 ports. The separate America, Africa and Oceania export
(seed 101, `rnw_exp_world_kmxwyk6hkq`) checks 4,318. Both have zero unreachable generated sea
zones and zero lost retained contacts. A read-back of the six old island sites verified the
location tables, location and river rasters, and primary terrain heights.

Locked sync and `make check` passed with 3,916 Python tests (22 skipped) and 48 Rust tests.
The America-only epoch 64 reference reproduced `473336d8…435f` (884 files). Both Linux window
self-tests and both offscreen Wine self-tests passed. The updated hub passed file verification.
Its Windows wheel SHA-256 is `758130af33f5a29b3ab1ceb63aa8643ec74b5bb756147af8ee614cb6e5b15ef8`.
The native program files match the previous hub, which is in
`.rnw-hub-backups/1.3.0-1795623900966497564`.

2026-11-25, **The reported Terra Incognita preview** (`b431e27`, C561).
[V-LOCAL] The five blue dots in the owner's screenshot match the covered preview of
`rnw_exp_world_3hbqopu6s4` (3HBQ), including Ascension's displaced position. The native
generator process had started at 16:55 local time, before the island fix. Its later
18:08 export still contained the original island identities.

[V-EXEC] An export from a fresh process with the same seed, resolved settings and reroll
counts took 213.4 seconds. The code's naming origin gives this candidate its own folder.
In the written and installed covered previews, all 725 pixels of the five reported
patches are terra incognita. The six retired locations are absent from the map tables
and their old raster positions are underwater. The export checked 4,726 ports and found
zero unreachable generated sea zones, split generated cells or lost retained contacts.
All 1,492 installed files match the prepared copy, including the 1,463 recorded gameplay
files. The recovery receipt passed, and the native library adopted the corrected preview.

| World | Folder | Manifest SHA-256 |
|---|---|---|
| RNW: Combined world 3QLA | `rnw_exp_world_3qlajcechi` | `a3cb7bcb2470d14ed245432dd35be48982d857699c0b67dd84ef22f0884ab673` |

2026-11-25, **African land connections along the Arabian shore** (C562, source `4ec8dbf`, pending epoch 64). [V-EXEC] Installed the all-continent seed 7 candidate **RNW: Combined world IDYB** in `rnw_exp_world_idybtycyvq` in the existing Windows/Proton profile for EU5 1.4.9 / Steam build 26655995. Both Asian requirements are on through the Keep Mamluks defaults. The written map has a passable border near Gaza and Beersheba and a separate landing in Dhofar. All 1,465 canonical installed files match the export record, with digest `9426bbe11f01e4543417345077552c75b299af845568cf1833c27f2590793376`. Existing mod file listings, sizes and modification times and top-level profile files were checked across the copy.

[V-EXEC] Updated `rnw_exp_hub` in the same profile. The offscreen Wine self-tests passed for both windows and the updater verified all installed files. The previous hub is retained in `.rnw-hub-backups/1.3.0-1795643062243574253`. The wheel SHA-256 is `db448d6c0426b769135fa2dfe4bc57df282d96fa69710d691f751a6e8b612926` and the Tauri executable SHA-256 is `9619a7c16ac3164b72c5659d7f12bca28c1b41c280dba0eb8a159c24f6954fb7`.

2026-11-25, **African terrain junctions and connected starting countries** (C563, source `f7b2180`, pending epoch 64). [V-EXEC] Rebuilt the owner's GUGH seed and controls, with a fresh peoples roll for a new ID, for EU5 1.4.9 / Steam build 26655995. Installed **RNW: Combined world AAYT** as `rnw_exp_world_aaytdhrr2j` in the existing Windows/Proton profile. All 1,465 canonical files match digest `116273d0845ce8edce13621f285ec540e210477ead9a07efa694cf23daca80b4`. The installed-file check also compared the other 29 mod folders and 10 top-level profile files across the copy.

[V-EXEC] Updated the local `rnw_exp_hub` in the same profile. Both offscreen Wine window self-tests passed, and the updater verified the installed file set. The preceding hub is retained at `.rnw-hub-backups/1.3.0-1795647368231052668`. Wheel SHA-256 `11c66fd3f7bc569763f41df427edd88e1fdb3b5fdd013adf1188ce760e99f2a9`; Tauri executable SHA-256 `b430c1a46eb018cd312fbb445357763125553a3e1d938c09805970020943fa37`.

2026-11-26, **Normal land and location size** (C564, pending epoch 64, sources
`414c6b5ff5be081f3a480659dab801a4bb79ad84` and
`51345f61587870e0bb13626bfe163e9a423dfbe6`). [V-EXEC] Installed the
seed 17 default all-continent map **RNW: Combined world 6XHN** in
`rnw_exp_world_6xhn6drv3m` for EU5 1.4.9 / Steam build 26655995. All 1,466
canonical files match digest
`6e9d7f6dbfe96b27eaaf221704952728d7f317845106a52919298f140bbd3b4f`.
The copy preserved the other 31 mod directories and 10 top-level profile
files by size and modification time. The installed recovery receipt reads
back the calibrated settings. See the [location counts](../docs/continent-generation-plan.md#normal-land-and-location-size).

[V-EXEC] Updated `rnw_exp_hub`. Both offscreen Wine self-tests and installed
file verification passed. The recovery check also read the existing AAYT and
IDYB receipts. The previous hub is retained in
`.rnw-hub-backups/1.3.0-1795660782998917573`. The Windows wheel
SHA-256 is `48835fc1898a6c8ffc9f06b955d72f21725b8951280b8d54ce39f4e4cb073dd6`.
Candidate `local_data/location-defaults/final-package/rnw_exp_hub`.

Locked checks passed with 3,927 Python and 48 Rust tests. The installed-game
checks passed (16 passed, 4 optional skips), including a repeat of the
America-only reference (`424e5729…cf63`, 884 files).

2026-11-29, **African realms and the window for them** (source `dc1f2b0`, pending epoch 65, 1.4.0
in development). [V-EXEC] Installed the seed 17 all-continent world with Ethiopia, Kilwa and Mali
kept, **RNW: Combined world QNO5**, in `rnw_exp_world_qno5vkthdl` for EU5 1.4.9 / Steam build
26655995 (Keep Morocco and Keep Mamluks as defaults). The settings record `keep` as `ETH`,
`MAL`, `ZAN`, the atlas draws the three realms as countries, all 1,493 manifest files read back
and the recovery receipt passed in both libraries (native and Proton). Generation took about
four minutes. The world is not game-validated.

| World | Folder | Manifest SHA-256 |
|---|---|---|
| RNW: Combined world QNO5 | `rnw_exp_world_qno5vkthdl` | `df14ececc9bbeb5105a08dc099f734cf729a09a61b2bc720e5872e5242db4179` |

[V-EXEC] Updated `rnw_exp_hub` to 1.4.0 in the same profile and rebuilt the Linux Tauri window
binary. Both offscreen Wine self-tests passed and the updater verified the installed files. The
previous hub is retained in `.rnw-hub-backups/1.3.0-1795906504905402546`. The Windows wheel
SHA-256 is `a6552e6f8db9ef66a5634134bd082339394514e51a48156f5790d76db48ba2ca`.

2026-11-29, **Clean sea cells** (source `9aff85f`, pending epoch 65, 1.4.0 in development).
[V-EXEC] Installed a variant of the owner's *The Sundered Coil* (their code with the seed one higher,
on their drawn land mask, so that the world installed as `rnw_exp_world_w7kvzw2orh` stays as it is)
in `rnw_exp_world_zz4btak3r5` for EU5 1.4.9 / Steam build 26655995. Counted on its written files
against the owner's world made by 1.3.0: 0 rectangular sea cells (73), 2 currents pointing into a
wall (9), 7 arms of closed ocean beside two or more generated cells (12), 2 passable cells without
land and with at most two navigable neighbours that touch closed ocean (14 on the owner's code);
cells with at least ten sea neighbours 4 (7). The world is not game-validated. The owner's exact code
made again by the same source gives the same counts as in the
[sea geography](../docs/sea-geography.md) section.

| World | Folder | Manifest SHA-256 |
|---|---|---|
| The Sundered Coil, seed + 1 | `rnw_exp_world_zz4btak3r5` | `8c36ac313f3e2454cfa1d7ca10617bbc5e7b094f2a25b833da00ff893cf07e17` |

[V-EXEC] Updated `rnw_exp_hub` to the same source (the Linux window binary is unchanged). Both
offscreen Wine self-tests passed and the updater verified the installed files. The previous hub is
retained in `.rnw-hub-backups/1.4.0-1795964437914132207`. The Windows wheel SHA-256 is
`5d313db948dc52b05181910720c06e4e3c3cb354f1294e4099752ef73cd58755`. Worlds of the continents
(seeds 7 and 101) and of Africa and Oceania alone (seed 23) were made at epoch 65 into scratch
folders and passed the export's checks; the epoch-64 reference world reproduces byte for byte and the
pending epoch-65 reference digest was refreshed (`95a2265b…4432`, 884 files).

2026-11-29, **Giant sea cells of composed worlds** (source `a53cdfe`, pending epoch 65, 1.4.0 in
development). [V-EXEC] Installed the continents world of seed 7 (America, Africa and Oceania),
**RNW: Combined world HWNA**, in `rnw_exp_world_hwnahzmgvj` for EU5 1.4.9 / Steam build 26655995, a
new folder (1,464 manifest files, `7113b07f…d16b`). Its largest generated sea cell is 4.6 times the
median area with 11 neighbours, where epochs 64 and 65 before this step made a strip of 30 times
along the polar edge (38 neighbours) and a cell of 12 times in the Pacific (33). Seeds 101, 3, 11
(continents) and 23 (Africa and Oceania alone) export at epoch 65 with no validator error and no
cell above 3.4 times; the America-only variant `rnw_exp_world_zz4btak3r5` is made again with the
same manifest SHA-256 as above, so it stays installed as it is. The world is not game-validated.

| World | Folder | Manifest SHA-256 |
|---|---|---|
| RNW: Combined world HWNA, seed 7 | `rnw_exp_world_hwnahzmgvj` | `e2a2be2e87ff715ca6a2bc6e0d2917949b6abe6fb76590b71ac79c53cf7ea2cd` |

[V-EXEC] Updated `rnw_exp_hub` to the same source (the Linux window binary is unchanged). Both
offscreen Wine self-tests passed and the updater verified the installed files. The previous hub is
retained in `.rnw-hub-backups/1.4.0-1795972247840062503`. The Windows wheel SHA-256 is
`c13c6ed364a18074553ca42ffa95ca65b4ff6ccbe41ab2b367c6c801b803dd68`. Locked checks passed with 4,035
Python and 48 Rust tests; the pending reference world and the epoch-64 reference reproduce byte for
byte. A composed export of seed 7 peaks at 11.0 GiB of memory, 66 MiB more than without the step.

2026-11-29, **Layers in the land editor** (source `81b4b22`, 1.4.0 in development; no world bytes
change, so no new world was made). [V-EXEC] Updated `rnw_exp_hub` to the layered land editor of both
windows and rebuilt the Linux Tauri window (`npx tauri build --no-bundle --ci`). Both offscreen Wine
self-tests passed (window, native kernels and world codes; window shell and bridge) and the updater
verified the installed files. The previous hub is retained in
`.rnw-hub-backups/1.4.0-1795977889878370231`. The Windows wheel SHA-256 is
`605e363eee9c24509950a0d35fb284076488343a8f836449c866deeee882d228`. Python tests (4,068) pass and the
layered drawing has 42 Tauri unit tests and 36 for the Qt twin. [V-LOCAL] The Tauri editor was driven in
a headless Chromium on the vite server (import as a layer, move and resize, hide, rename, reorder,
merge, Add terrain as a layer, a draft reopened, dark theme and 1080 × 700), and the Qt dialog was
driven offscreen with the pointer and keys (move, resize by the numbers, hide, rename, drag to
reorder, merge, drafts). Neither window was driven in the game.

**Restored African holdings and starting discovery** (source `dc08869`, pending epoch 65,
1.4.0 in development). [V-EXEC] Installed **Africa Starting Discovery**, Africa-only
Supercontinent seed 101, in the existing Steam Proton profile for EU5 1.4.9 / build
26655995. The exported starting records cover all 68 Mamluk and 86 Moroccan African
holdings and their retained holdings in Asia and Iberia. The country-selection map is
visible and campaign-wide reveal is off. The installed copy matches all 785 files,
including the recovery receipt. The 774-file canonical manifest includes the optional
selection cover saved in the receipt. Engine visibility remains unverified.

| World | Folder | Manifest SHA-256 |
|---|---|---|
| Africa Starting Discovery, seed 101 | `rnw_exp_world_bs6jf4b4ui` | `1df6f79fbe6325077128c1610249c158fcd86a8a88811effc32065de7358b34f` |

[V-EXEC] Updated `rnw_exp_hub` in the same profile. Both offscreen Wine self-tests
passed and the updater verified the installed files. The previous hub is retained in
`.rnw-hub-backups/1.4.0-1796040118586430354`. The Windows wheel SHA-256 is
`b1a651177649086e855e73929dcc69da88607146eb15258b0b20e03419c59e16`. Locked checks
passed with 4,069 Python and 48 Rust tests. All 22 selected installed-game checks
passed, including byte-for-byte reproduction of the 884-file epoch-65 reference.

**1444 scenario: empty America in the lobby** (source change in `eu5_overlay.py`, pending epoch
65). [V-GAME] With 1444 v0.4.0 and world `rnw_exp_world_kirnu5jagr` on EU5 1.4.9, the country-selection
map showed no American country. [V-LOCAL] The mod's `10_countries.txt` holds an entry `TRG` that no
setup file of the game or the mod defines; `game.log` reports `Unknown country 'TRG'`, the engine
reads the block's keys as countries and drops every entry after it: all 210 later 1444 tags and all
473 generated natives logged `invalid government type`, and the 57 native locations with buildings
"not owned by someone". A first attempt (merging TRG's two `government` blocks) removed the
`Malformed token` lines but changed nothing else, because the cut was at the undefined tag. The
overlay now drops the TRG entry and fails if it remains. [V-EXEC] The same world code was
regenerated; only `10_countries.txt` and the library receipts changed, and they were copied into the
installed `kirnu5jagr` folder (same id, same playset). Engine behaviour is not yet observed; the
next launch should log no `Unknown country 'TRG'` and no native with `invalid government type`.

**1444 scenario: heirs' memory events dated before the start** (`eu5_memories.py`, pending epoch 65).
[V-LOCAL] Audit of `rnw_exp_world_kirnu5jagr` against the 1444 mod: the Old World files keep the
mod's lines (no vanilla-only lines remain), the history spans 1144–1444, the Americas hold 57.7k
population units against 56.2k in the mod's own Americas (29.6k in vanilla 1337), development reads
the mod's files, stories start in 1447 or later. One leak remained: the four restoration-heir events
(`rnw_memory.60`–`63`) had windows in 1341–1414 because their window ignored the scenario's first
year; they could never fire. [V-EXEC] They now start after the history ends (the 1337 default is
unchanged); the same world code was regenerated and only `rnw_memory.txt` and the receipts were
copied into the installed `kirnu5jagr`. In the working session the game logged no native with
`invalid government type` and two native `Removing invalid policy` lines (one country).

2026-12-05, **Kept African holdings take good islands across a strait** (source `5fbaefc`, pending
epoch 65, 1.4.0 in development). [V-GAME] owner's report on world `rnw_exp_world_fwxslh6pwf`
(seed 1007, Fantasy; Africa, America and Oceania): Morocco's 86 holdings were one land-joined stretch
that wound a thin corridor into the interior while habitable islands nearer Iberia stayed free.
[V-LOCAL] Read from the world's atlas and from its finished land graph (1,481 African locations,
95 land stretches): the island of 10 locations 265 px from Iberia (mean penalty -98, one wet cell
from Morocco's land) and several smaller ones were free; the old growth ordered every land location
before any crossing, so it never reached them. [V-EXEC] A crossing is now a cost, not a tier (at most
two wet cells, 300 penalty points each, three locations or more per island). On the same graph Morocco's
mean habitability penalty falls from 518 to 92, its mean distance from the Iberian holdings from 860
to 703 px, the corridor and the southern arc are gone, free cells of penalty 0 or less within two wet
cells and nearer Iberia than its farthest holding fall from 8 to 1, and the worst holding's penalty
from 2,949 to 843. The Mamluks (68 locations, one piece) and, with all three kept, Ethiopia, Kilwa
and Mali come out exactly as before. The world is installed as a **resources reroll of the owner's
code** (same land, same Africa; the owner's own world stays as it is), read back from its atlas: the
same shape as the model. The world is not game-validated.

| World | Folder | Manifest SHA-256 |
|---|---|---|
| Owner's seed-1007 world, resources rerolled | `rnw_exp_world_zzkjmoyopu` | `9695aace41000ae6565022c8407f88d6fcc2da46ba25e65e655cf1550347ac87` |

[V-EXEC] Updated `rnw_exp_hub` to the same source (the Linux window binary is unchanged). Both
offscreen Wine self-tests passed and the updater verified the installed files. The previous hub is
retained in `.rnw-hub-backups/1.4.0-1796507854051921813`. The Windows wheel SHA-256 is
`6a6ef40844c9affaafd29197a4174ba7f7525daf593f0823432aba701681c447`. Format, lint and strict types are
clean and 4,288 Python tests passed (29 skipped); the Rust kernels are unchanged and were not rerun.
The pending epoch-65 reference world and the frozen epoch-64 reference both reproduce byte for byte
on EU5 1.4.9 (the reference worlds hold no kept African holdings, so the golden is unchanged).

2026-12-06, **Painted wastelands** (source `50e06c8`, pending epoch 65, 1.4.0 in development).
[V-EXEC] A land-editor drawing on the continents preset (seed 20261206) with a broad western area
from desert to the tropics, a northern patch, a ring and a stroke thinner than a location: 1,144
wasteland cells in 5 locations, each of the biome that agrees with most of its area (C576). The ring's interior
became part of it; the stroke is one location of 16 cells. The world is not game-validated.

| World | Folder | Manifest SHA-256 |
|---|---|---|
| Continents 20261206, painted wastelands | `rnw_exp_world_ornbn6zcww` | `068719f123994a42cd35c4b6392903d5be3197f2ec569ee8a2ce9424b3e68459` |

[V-EXEC] Updated `rnw_exp_hub` to the same source, with the Linux window binary rebuilt. Both
offscreen Wine self-tests passed and the updater verified the installed files. The previous hub is
retained in `.rnw-hub-backups/1.4.0-1796521280745420893`. The Windows wheel SHA-256 is
`8a5cc7595bc0c7490e8068d3ebdb25b9dcc2232f2e9e707b6f470722be2078bf`. Format, lint and strict types are
clean, 4,318 Python tests passed (29 skipped), 105 desktop tests and the Rust tests passed. The
pending epoch-65 reference world and the frozen epoch-64 reference reproduce byte for byte on EU5
1.4.9.

2026-12-14, **Sea areas keep their own water** (source `bf823e7`, pending epoch 66, 1.4.1 in
development, C580). [V-EXEC] The Africa-only world of `local_data/african-start-discovery`
(continents seed 101, Africa supercontinent, Morocco restored) made under epoch 66. The Azores' and
Madeira's sea areas no longer hold Red Sea water. Off Aden, the nearest zones are in
`indian_horn_area` (YEM knows it at start) and a new East African coastal area. The export's
written-map sea-area check passes. The world is not game-validated.

| World | Folder | Manifest SHA-256 |
|---|---|---|
| Africa seed 101, own sea water | `rnw_exp_world_7rgjvoqtkt` | `a3686af31bec4a571c0e3f22b03bfd1dce27ef80391890d2df0976bba8442446` |

[V-EXEC] Updated `rnw_exp_hub` to the same source (1.4.1; the Linux window binary is unchanged).
Both offscreen Wine self-tests passed and the updater verified the installed files. The previous
hub is retained in `.rnw-hub-backups/1.4.0-1797287051238053190`. The Windows wheel SHA-256 is
`4424de50c68d2ab749d82fae79ff20a6e8ba66917ca11a6c38f3587cd0b8110f`. `make check`: 4,424 Python
tests passed (31 skipped) and 58 Rust tests passed. The pending epoch-66 reference world and the
frozen epoch-65 reference reproduce byte for byte on EU5 1.4.10.

2026-12-15, **Seas known as before** (source `7a686ab`, pending epoch 66, 1.4.1 in development,
C580). [V-EXEC] The same Africa-only settings (continents seed 101, Morocco restored) with
resources rerolled once, so the world id is new. YEM's templates know `indian_horn_area` and the
two new areas that lie on the Red Sea's and Arabian Sea's water off Aden (`rnw_sea_area_0001`,
`rnw_sea_area_0002`). The world is not game-validated. `rnw_exp_world_7rgjvoqtkt` stays installed.

| World | Folder | Manifest SHA-256 |
|---|---|---|
| Africa seed 101 (resources 1), known seas | `rnw_exp_world_cfu6d2dkun` | `88315fab590de55156c93cabfdeb25dcff9832a6871cf909a19f729c1a2034a6` |

[V-EXEC] Updated `rnw_exp_hub` to the same source. Both offscreen Wine self-tests passed and the
updater verified the installed files. The previous hub is retained in
`.rnw-hub-backups/1.4.1-1797291860565477482`. The Windows wheel SHA-256 is
`05508201fe891ee9eabdf356b2e57df990e18469000f67732dbc2bfbb432638e`. `make check`: 4,428 Python
tests passed (31 skipped) and 58 Rust tests passed. The pending epoch-66 reference world and the
frozen epoch-65 reference reproduce byte for byte on EU5 1.4.10.
