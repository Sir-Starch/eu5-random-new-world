# Roadmap

## Released baseline

**RNW 1.3.0 / epoch 64** targets **EU5 1.4.\*** (latest verified: **1.4.9 / Steam build 26655995**),
listed in full in the [changelog](../CHANGELOG.md) and
[1.3.0 release notes](releases/1.3.0.md). Its output changes are the New World's natural
wastelands, a land that follows its rivers and climate, graded location sizes, compact sea cells
and pooled resources (epoch 64, [terrain](terrain-biomes.md), [sea geography](sea-geography.md));
its new capabilities are **optional generation of Africa and Oceania** beside or instead of
America, in one world, each with its own presets and drawable land
([plan](continent-generation-plan.md), delivered), Mamluk and Damascus starts, optional Asian
and Iberian land bridges, and a window rework for several continents (phases of progress,
sketches and a land editor for each continent, the classic window level with the new one, the
physical map as a lit sheet, the Terra Incognita appearance); the exact-output speed-ups follow
the [performance plan](performance-plan.md). The hub also opens the classic window under Valve's
Proton Experimental.

Earlier baselines: **RNW 1.2.2 / epoch 63** (GitHub, 2026-11-11, EU5 1.4.7 / Steam build
26377361; [notes](releases/1.2.2.md)), **1.2.1 / epoch 62** ([notes](releases/1.2.1.md),
2026-11-10, a hotfix for markets), **1.2.0 / epoch 61** ([notes](releases/1.2.0.md),
2026-11-09, history and geopolitics), **1.1.0 / epoch 60** (EU5 1.4.6, build 26300913;
[notes](releases/1.1.0.md)) and the 1.0.0 record below, which preserve earlier releases'
acceptance and distribution history. See [known limitations](known-limitations.md).

**RNW 1.0.0 / epoch 59**, released on 2026-10-29, targets **EU5 1.4.5 /
Steam build 26211608**, including optional Across the Pillars adaptation.
[GitHub Release](https://github.com/Sir-Starch/eu5-random-new-world/releases/tag/v1.0.0)
and the [Workshop item](https://steamcommunity.com/sharedfiles/filedetails/?id=3829217331)
were verified and published with checked downloads and hub parity.

## In 1.4.0 development (pending epoch 65)

Work currently on `main` targets the next release under pending output epoch **65**
([ADR 0003](adr/0003-versioning.md); frozen 1.0.0–1.3.0 outputs remain byte-identical):

- **1444 — The Dawn of Discovery scenario compatibility:** optional scenario profile reading the
  installed 1444 overhaul mod read-only (`--mod-dir` / World tab **Scenario** selector), anchoring
  the 300-year prehistory window to `1144–1444` across America, Africa, and Oceania while preserving
  non-generated regions and validating playset order.
- **Fantasy continents and shapes ([ADR 0014](adr/0014-fantasy-lands.md)):** the **Fantasy continent**
  world type, per-continent **Fantasy shape** blend, and **Invent a fantasy continent** in the land
  editor powered by a local five-stage CPU flow-matching cascade (`fantasy_land.py`, `experiments/072`–`075`).
- **Layered Land editor & Paint wastelands:** multi-layer editor with move/scale/merge/reorder,
  **Paint wastelands** (key 7 with climate-natural biomes and region splitting), and
  flush edge alignment for cut-off famous lands (`Westeros`, `Ansalon`).
- **Your names and marks + Edit tab:** custom lists for location/province/area/region names used
  first during generation, plus a post-generation **Edit** tab to paint raw materials (**Patch finished world**
  in seconds or full **Rebuild world**) and rename places (`rnw.customs`, `--names`, `--edits`).
- **Resource families & non-native pools:** grouped collapsible **Advanced → Resources** sliders,
  **All world resources** switch, and **Non-native resources** selection per continent.
- **African realms, habitability & border continuity:** optional `africa.keep` (`ETH` Ethiopia,
  `MAL` Mali, `ZAN` Kilwa), Morocco/Mamluk habitability & preview visibility, starting African
  discovery, spatially spread African hearths (`250 ‰` default state share), graded Africa–Asia
  border location sizes, shore-pulled African bridges, and sea-slit weld.
- **Established starting states (`eu5_establishment.py`, `eu5_holdings.py`):** fortified capitals
  (`stockade`), rural resource villages (`forest_village`, `farming_village`, `fishing_village`,
  `market_village`), strict engine-gated laws (`marriage_law`, `heir_religion_law`, religion laws),
  estate privileges, and precedent reforms.
- **Cleaner sea cells & UI refinements:** relaxed open-water cells with obtuse corners, drawn America
  in shared-ocean worlds, and larger progress-tracked continent sketches.

| Area | Shipping capability | Current reference |
|---|---|---|
| Geography (D0/R1–R5, V1) | Procedural land, relief, climate, biomes, rivers and connected hierarchy with preserved Old World | [Architecture](architecture.md), [terrain](terrain-biomes.md) |
| Seas (S1/S2) | Ports, named waters, lanes, currents, crossings and optional wider ocean canvas | [Sea geography](sea-geography.md) |
| Societies and economy (R6/R7) | Countries and tribes, populations, cultures, religions, markets, technology, empires and varied societies | [Natives](natives.md), [economy](economy.md) |
| Content (N0–N5) | Vanilla content dispositions, adapted geography keys, stories, formations and colonial names | [Content plan](content-plan.md), [catalogue](content-catalog.md) |
| Languages (L1) | Generator and world text in the official languages discovered from the installed game; eleven for this build | [Localization](localization.md) |
| Generator (R8/U1/G0–G4) | Tauri window with the classic Qt window as fallback, world library, atlas, codes/files, layer rerolls, queue, recovery and installation | [Guide](generator-guide.md), [GUI design](gui-design.md) |
| Runtime and delivery (R9/R10/G5/P1) | Rust kernels, bounded memory, Windows/Proton hub, native Linux application, tagged CI and public releases | [ADRs](README.md#decision-records), [release process](release-process.md) |

The phase codes remain useful identifiers in research records; they are not a
list of unfinished prerequisites. Detailed observations keep their original game
build and scope. Known limitations are in [one current page](known-limitations.md).
An unobserved detail alone does not reopen acceptance or require another game session.

## Released in 1.1.0

- **Peasant population mix (issue #6):** Advanced → Peoples controls the upper peasant share
  at full social complexity from 30% to 80%, across all inhabited land. It keeps the existing
  population and state-support rules and works in both windows and world codes. See
  [native societies](natives.md#peasant-and-tribesmen-balance).

- **Resource distribution sliders:** Advanced → Resources offers individual
  0–3× placement weights for all 34 ordinary New World RGOs alongside the existing
  precious-resource control, in both windows and every official language. Defaults
  retain vanilla weights and climate/terrain matching. These are relative placement
  probabilities: increasing one leaves fewer locations for others and does not
  change production per location. See [economy](economy.md#resource-frequency-controls-110).

- **Native polity growth and identity cores (issues #5, #7, #8):**
  - **Corridor affinities (issue #8):** political growth adds seeded preferences for farming
    corridors, similar-habitat belts or coasts alongside generalist expansion. See
    [native societies](natives.md#territorial-variety-issue-8-110--epoch-60).
  - **Identity cores (issue #7):** identity-aware capital scoring and territorial growth give
    native states stronger primary-culture and faith cores while preserving cultural minorities.
    See [native societies](natives.md#primary-identity-cores-issue-7-110--epoch-60).
  - **State land targets (issue #5):** Advanced → Peoples → Land in states targets up to 60%
    of inhabited land; States quick choice's Many setting targets 44%. See
    [native societies](natives.md#higher-state-land-targets-issue-5).

- **Hydrology and continental variety (first pass):** coasts from a bent density field,
  vanilla-calibrated lakes (Pareto tail up to ~22,000 px, `lakes.py`), rivers that cross lakes
  with outflows at their lowest rim (`rivers.py`), local river valley carving (`carve_valleys`),
  inland seas, lagoons behind spits and gulfs behind straits (`gulfs.py`), isthmuses (`isthmuses.py`),
  and army strait crossings (`straits.py`, `crossings`). See
  [terrain](terrain-biomes.md#coast-shape-water-bodies-and-drainage-110--epoch-60).

- **Ocean currents, slivers and sea-zone cleanup:**
  - Clear, directed ocean current courses that continue vanilla currents or follow game gyres
    across open water (`currents.py`).
  - Merging thin sea location slivers (`synth.merge_slivers`) and absorbing needle remainders of
    trimmed sea zones into the canvas. See [sea geography](sea-geography.md).

- **Colonial overseas boundary protection (issue #9):** connected ocean-area boundaries
  separate generated American coastal waters from passable Old World seas, preserving colonial
  nation overseas status for North and South America. Checked by export validation.

- **Pacific canvas expansion and island preservation:**
  - Expanded canvas reaches the Pacific side, opening wide ocean while moving covered island
    groups whole to the nearest free ocean with their vanilla height, material and mountain layers intact.
  - Advanced → Land → Distance from the Old World (`new_world.centre_permille`) moves land toward
    the ocean middle without changing total land area.

- **Mountains and hills rework:** continuous chains with varied-height massifs, ridged crests,
  additive mountain stamps from game sources rotated along range axes with material layers, fine
  ground grain matching vanilla roughness, and removal of lake cones. See
  [terrain](terrain-biomes.md#mountains-and-hills-110--epoch-60).

- **Polar map-edge correction:** ordinary continents are constrained to narrow polar contacts,
  locations grow larger toward the poles, and all edge-touching land locations are impassable.
  See [terrain](terrain-biomes.md).

- **Climate and vegetation consistency (issue #4):** paired (climate, vegetation) smoothing
  prevents incompatible biomes (e.g., desert in subtropical or forest in arid).

- **Omerika preset (1.2.0 development):** land on a low-frequency template of the installed game's
  Americas, bent by the seed, with a corridor that keeps North and South America joined; and
  *Keep the real Americas*, which generates only their societies on the game's own map
  ([ADR 0012](adr/0012-vanilla-geography.md)). See [terrain](terrain-biomes.md#omerika).

- **The Wall preset:** procedural longitudinal continent or island chain with mountain spine,
  island detour routing, width/position/gaps controls, and broader secondary continent placement.
  See [terrain](terrain-biomes.md#the-wall).

- **Generator workbench and performance:**
  - Tauri window as primary 3-pane workbench (ADR 0011), classic Qt window as fallback.
  - Stable generation ETA forecasts based on stage dependencies and local timing history.
  - Responsive background world selection and worker-computed map relief.
  - Workshop Gameplay/Utilities tags and updated descriptions.

## Released in 1.2.0: history and geopolitics

*Released 2026-11-09 as RNW 1.2.0 / epoch 61. The text below preserves the design direction and
decisions from that release cycle.*

**Design direction, 2026-11-02.** The release focused on history and
geopolitics, with three connected goals:

- **Simulated prehistory:** simulate a history before the 1337 campaign start so
  the starting world has a past that explains its political situation. Histories
  should arise from the generated world and shape its start state.
- **Complex starting relationships:** use that prehistory to form a web of
  relationships between countries, rather than choosing each relationship in
  isolation. Existing alliances, rivalries, subjects and extraordinary societies
  provide a starting point; the exact mechanics remain a design decision.
- **Deeper and more diverse societies:** develop societies' distinct identities,
  structures and experiences so their differences matter to their history,
  relationships and play, building on geography, population, economy, culture
  and religion.

**Scope clarification, 2026-11-05.** The goal is a varied, interesting political
map at the campaign start, with generation controls keeping their meaning. A
world may have no large empire at all. History is the backstory of EU5 countries
within the generation parameters, not a world simulation. The plan's
[audit](history-plan.md#21-independent-audit-and-redesign-2026-11-05) applies this.

**Release scope decision, 2026-11-06.** 1.2.0 also gives the history its consequences in
play, rather than leaving them for a later release: formables that set real goals
(rights decided in play, a ladder up to a realm of each region and a fantasy empire of
the New World, cores that open vanilla's conquest casus belli, a national formable for
independent colonies), formables restoring the realms the history records as fallen,
AI goals toward them, and events driven by the recorded past. Phases N6–N9 and their
criteria are in the [plan's §22](history-plan.md#22-goals-and-consequences-in-play-2026-11-06).

**Design decisions and refinements, 2026-11-07 – 2026-11-08.**
- **Statistical checks inform, not gate (D34, 2026-11-07):** Statistical metrics inform
  diagnostics rather than gating delivery; hard invariants and resource limits govern release.
- **Storytelling and valid game start (D35, Candidates K & L, 2026-11-08):** *Our History*
  told as a narrative story (`history_story.py`); laws and policies accepted cleanly by
  the engine at start (`eu5_laws.py`); treaties budgeted within diplomatic capacity (at most two
  alliances between equals, `history_diplomacy.py`); substantial enclosed basins as inland seas;
  and responsive workbench switching and steady ETA forecasting.

This brings generated national histories and broader society/diplomacy work out
of the general future list and into the 1.2.0 focus. The earlier
[community history suggestion](https://www.reddit.com/r/EU5/comments/1xia8uu/comment/19rtkpx9hq1z9/)
remains background. See [native societies](natives.md) for the implemented model
and the [content plan](content-plan.md) for the story/content boundary.

The [1.2.0 plan](history-plan.md) was adopted on 2026-11-02 covering the simulation model,
decisions, EU5 projection with fallbacks, controls, phases H0–H7, cut order, and acceptance
criteria, following [ADR 0003](adr/0003-versioning.md). Preserve the Old World, existing worlds
and saves, both generator windows, and the one-enabled-world-mod rule.

### Workshop feedback in 1.2.0

**Triage decision, 2026-11-05.** The Workshop item's 75 comments and two pinned
discussions were triaged on 2026-11-05. Bugs and generator errors took priority,
followed by requests fitting history and geopolitics. These items shipped in 1.2.0 beside the
[history plan](history-plan.md). They leave its §18 criteria unchanged, except that
the W2 matrix runs in R6 and the R6 candidate enables W6.

| ID | Report | 1.2.0 work | Done when |
|---|---|---|---|
| W1 | The New World is all Clay, and its climate, vegetation, topography and resource map modes are empty (several worlds, also after 1.1.0) | [V-LOCAL] Clay is the first good in the installed `00_raw_materials.txt`. [INFERRED] The game therefore read no template for the generated locations. The world writes those templates and its export parses them, so the likely causes lie outside the generated file. Candidates: a mod after the world replaces `in_game/map_data/location_templates.txt` or another file the world writes; two worlds are enabled; or the installation is incomplete. The generator already reads the active playset for diagnostics. **Implemented 2026-11-06** (`app/playset.py`, [V-EXEC]): the world's page in both windows and the diagnostics report warn when an enabled mod after the world has files at the same paths as the world's (compared by path without case, `.metadata` and root files excluded), and when another RNW world is enabled. A later mod that defines the same keys in a file of another name is not found. Later mods whose folders the generator cannot find (a Workshop item it cannot place) are listed only in the diagnostics report, not in the window. The troubleshooting guide names the symptom | Synthetic playset fixtures for each case (`tests/test_playset.py`); text in every official language (window catalogues). The reported world stays unreproduced until its code and `error.log` arrive |
| W2 | *Create a version* with new peoples or resources stops with "the generator stopped" | Run the version path as a matrix: presets × seeds; new peoples and new resources twice each; a world in the game and one only in the library; *Keep this one in the game too*; a drawn land image; both windows. Fix every failure at its cause. The message and the diagnostics report keep the technical detail. **Cause found and fixed 2026-11-06** (C495, [V-EXEC]): "The generator stopped" is the Rust shell's text when the bridge process ends. The state drawn while a version is made looked up `task.reroll`, a text the window never had; the `KeyError` left the bridge loop, whose work thread is a daemon, so the process and the version ended together. Since the Tauri view of 1.1.0; the classic window raised it in its refresh. The 2026-11-04 `generator.log` shows the same signature. Fixed with the text in every language, a loop that records a failed poll or state (log and `last-error.log`) and tries again, and a failed version told in the generator's own words like a new world. A real bridge run on continents 42 over a temporary profile made a version that replaced its parent, one kept beside it and one from a world only in the library. Tests in `tests/test_bridge.py`, `test_controller.py` and `test_window.py`. The matrix is step 6 of the [R6 runbook](history-core.md#r6-runbook) | Matrix passes in R6; each failure found has a test. **R6 run 2026-11-08** ([V-EXEC], source `94bf99b`): the real bridge made a new world, new peoples and new resources twice each (one with *Keep this one in the game too*), took the world out of the game and made a version from the library, on continents 42 and on a painted land image; both cells pass, no bridge death. The preset × seed sweep was not run: the cause was a missing text, not a preset or a seed. The only failure was the local driver missing a half-second *remove* task; it is fixed in the driver, not the product |
| W3 | Found in triage: a version of a world made by an earlier algorithm epoch can get different land | [V-LOCAL] The version buttons are enabled for every world. `worldcode.rolled` records the running generator, so the land comes from the current algorithm. Epoch 61 would expose every 1.1.0 world. The version path refuses a world of another epoch and says why, in both windows and the CLI. It points to a new world with the same settings. **Implemented 2026-11-06** (C496, [V-EXEC]/[V-LOCAL]): `Controller.version_problem` decides by the world's record (`verdict`: the epoch that made its files), because the release stamped in a code is only what the code was copied from: two `History 1.2 candidate` worlds were made by 1.2.0 (epoch 61) from a code stamped 1.1.0, while `Continents GJAX` and `The Wall CWYS` are 1.1.0 worlds (epoch 60). Without a record the code's stamp decides (`worldcode.require_same_land`, also what `rnw reroll --part peoples` and `--part resources` use: they exit 2 with the reason; `--part land` still makes a new seed). Both windows switch off *New peoples*, *New resources* and *Same land, change settings* and show the reason under *Versions*; `reroll_selected` and `edit_selected` return it if called anyway. *New world with these settings* stays on. Epoch 61 is already current, so every 1.1.0 world (epoch 60) is refused; a version already made from an older world carries the current release and record, and is not detected | Tests in both windows and the CLI (`tests/test_layers.py`, `test_controller.py`, `test_bridge.py`, `test_window.py`); text in every official language |
| W4 | Castile cannot form a colonial nation when the New World lies close to Western Europe (reported 3 Nov, after the issue #9 fix) | Audit the C453 overseas gate at the minimum *Distance from the Old World*, on presets whose land reaches the waters by Western Europe. Check every input of passable neighbours against the export check, including moved island groups and their sea zones. Extend the check if an input is uncovered. Known limitations say that worlds made by 1.0.0 keep the defect. **Done 2026-11-06** (C497, [V-EXEC]/[SOURCE]): the reporter confirmed that the world was made by 1.0 and that a map regenerated from their own land image releases colonial nations. Four installed worlds of 1.1.0 and 1.2.0, with the expanded canvas and 24–34 moved island groups, have no passable America–Old World contact; the moved groups were already covered (the check reads the relocated map). One input was not: the closed-ocean remainders that `OceanPlan.patches` recolours exist only in the written `locations.png`. Export now also reads the written `locations.png`, `definitions.txt` and `default.map` (`eu5_overseas.py`, `tests/test_overseas_contacts.py`); it finds the three pairs of the 1.0.0 control and none in the other worlds. Validation only: the reference digest is unchanged | Audit recorded; any newly found contact is rejected by export validation |
| W5 | The queue stops at the first failed world | A failed world stays in the queue, marked with its error, and the next world starts. *Cancel* still stops the queue. Both windows. **Implemented 2026-11-06** (C498, [V-EXEC]): `Controller.queue_errors` notes why a queued world failed; the run skips noted worlds and `start_queue` clears the notes, so *Run queue* tries them again. A run that made no world ends in `Phase.FAILED` with the last error (the count when several), one that made a world ends `FINISHED` and its status line counts the failed worlds. The Tauri queue list shows the failed rows with their errors; the classic window shows them under its queue buttons. A world started with *Generate* is not in the queue: its failure still shows *Retry* and the queue behind it waits. `rnw generate-queue` is unchanged and stops on the first failure | Tests (`tests/test_controller.py`, `test_bridge.py`, `test_window.py`); text in every official language (window catalogues) |
| W6 | An optional reveal of the whole New World at the campaign start, for multiplayer (promised on the Workshop) | A world setting, off by default and carried in world codes. When the campaign starts, after the lobby, every country that a human plays discovers every area of the generated New World through the vanilla `discover_area` effect (the computer's countries explore as in the game), a start effect that leaves vanilla country records unchanged. Output with the setting off is unchanged. Before shipping, check the vanilla content that reacts to discovering the Americas; for example, `institution_events.txt` reads `discovered_any_in_americas_trigger`. **Implemented 2026-11-06** (C499, [V-EXEC]/[V-LOCAL]): the setting is `new_world.reveal_at_start` (0/1, last field of the compact code, omitted from the settings document while 0); with it on, the export writes `in_game/common/on_action/rnw_reveal.txt` from the written `definitions.txt` (every area under the New World's continent) and checks it against that file; the hook was first `on_game_start`, which runs before the lobby; revised 2026-11-08 (C514) to `on_game_started_after_lobby = { on_actions = { rnw_reveal_new_world } }` with `every_country = { limit = { is_human = yes } … }` (C129, C200, C206). The audit of the vanilla readers found one that fires at once: `exploration_monthly.38` ("Old World discovers New World") would reward the first exploring Old World country and notify every human in range, so the start effect sets the global variable `new_world_discovered` that the event sets itself. The reference export reproduces with the setting off. Not observed in the game at 1.2.0 release | In-game verification confirms the New World is revealed at start |
| W7 | Some countries never get *Settle the Frontier*; without markets nearby they cannot pay a colonial charter's goods either, so they cannot expand (reported 6 Nov) | **Fixed 2026-11-06** (C501, [V-LOCAL]/[V-EXEC]): the game grants the action through `settle_the_frontier_advance`, whose `potential` reads the region of the original capital: South America, `east_coast_region`, `great_plains_region` and `shiewhibak_area` in America. Vanilla has land countries elsewhere in America only in Mesoamerica, Central America and Aridoamerica, where the land beside them is owned; a generated world has them in every region. The content table kept the gate by position, so 37–62 % of the New World's land countries in three installed worlds could not settle (75 of 204, 225 of 517, 249 of 399). The world now rebinds the American part of the gate to `continent = continent:america` and keeps the African, Oceanian and tag conditions; export stops if the installed gate changes shape. The reference world gains exactly this file | Synthetic tests (`tests/test_eu5_content.py`); reference digest updated with the other 883 files unchanged |
| W8 | The window's region names lie absurdly: Central America beside Alaska, the West Coast on the east shore, Colombia on an island in the east (reported 6 Nov, candidate F) | **Fixed 2026-11-06** (C502, [V-EXEC]): N5 let place break physical ties only, so a region key could cross its continent for a better climate share. The subcontinent split followed the two largest islands on archipelagos. Subcontinents are now north-to-south bands in their vanilla order and shares, with one piece per landmass. Regions grow from sources laid out as vanilla's lie and take keys by place first (×8 per σ), with physical similarity second. Areas stay physical-first, with place breaking ties ([N5](research/n5-region-keys.md#place-first-for-regions-2026-11-06-c502)) **Follow-up, same day** (C503, [V-EXEC]): the window labelled the American regions, and areas without people, by the base game's names, while the world's localization gives them the world's own. Both windows now name them as the world writes them, and a place's card names the base game region whose rules apply there. Regions take their names from the culture most of their land speaks, drawn after every other place name | Seven captured worlds of every preset cover all land and pass the piece checks, with every key in its vanilla quarter; a synthetic mirrored-climate regression; the reference digest is reproduced twice; the follow-up's window line, region names and atlas column have tests in both windows, the desktop and the natives model, and the reference is reproduced twice (`e1e4699e`) |

W1–W4, W7 and W8 belong to the irreducible scope of 1.2.0. When time runs short, W6 is cut
first and W5 second, before the history cut order in the plan's
[§17](history-plan.md#17-phases-and-scope-control).

**Not taken into 1.2.0:**

- **Feudalism and Legalism in the New World.** Vanilla spawns them only in Europe;
  they reach the New World by spreading ([economy](economy.md#research-limits-and-possible-refinements)).
  This is not an RNW defect. Known limitations say so. Seeding institutions is future research.
- **Polynesia split across generated land** (C479). This is a retained-region limitation;
  the reporter found that nothing breaks.
- **An archipelago over the engine's limit.** This is the documented invalid-seed case;
  the message already asks for another seed or larger locations.
- **More realistic mountains and hills.** Delivered in 1.1.0.
- **Custom progress tracks and new cultures.** RNW uses vanilla American cultures and their
  advances.

## Community requests and future candidates

These community and Workshop requests are future candidates rather than scheduled commitments.
Each needs concrete scoping when picked up.

- **Colonizers' place names (promised on the Workshop):** a location takes the name of
  its owner's language. Vanilla does this with `<location>.<language>` keys in
  `location_names`; the installed Spanish file names American locations too. Names
  adapted for the main colonizing languages would be generated at construction and
  translated into every official language. This is the first candidate after 1.2.0.
- **Custom placement of resources and your own name lists (done in 1.4.0 development):** a
  finished world's **Edit** tab marks locations with a raw material and renames places, and the
  World tab takes lists of names for locations, provinces, areas and regions
  ([guide](generator-guide.md#your-own-names), [economy](economy.md#marks-on-single-locations-140-epoch-65)).
  Names for countries and for colonizers' languages remain candidates below.
- **An option to put all organized land into settled states:** this revises the fixed
  tenure partition ([history plan §21.4](history-plan.md#214-unchanged-commitments)).
- **Renaming generated countries** in the generator, written at construction.
- **Terrain classes in a drawn land image:** **Paint wastelands** (key 7) and **Invent a fantasy
  continent** landed in `1.4.0` dev (`epoch 65`); explicit mountain-range painting and similar
  terrain hints remain open if expanded further.
- **Institutions at the start:** research whether a world mod can seed them.
- **Curated ready-made worlds:** standalone pre-built worlds on Steam Workshop (such as
  *The Sundered Coil*) are separate Workshop uploads rather than generator code releases.
- **1444 — The Dawn of Discovery (`done in 1.4.0 dev, epoch 65`):** reads the installed
  [Workshop mod](https://steamcommunity.com/sharedfiles/filedetails/?id=3620871699) read-only
  (`--mod-dir` / **Scenario** selector), overlays 1444 countries, pops, markets, and institutions
  outside generated continents across America, Africa, and Oceania, anchors the 300-year prehistory
  window to `1144–1444`, normalizes pinned v0.4.0 syntax slips, and checks playset load order
  (**1444 → generated RNW world mod**). See [scenarios.py](../src/rnw/scenarios.py) and
  [eu5_overlay.py](../src/rnw/eu5_overlay.py).
- **More Locations:** only as an explicitly supported input layer after a payload audit
  ([assessment](research/more-locations-compatibility.md)).
- **Generating the whole world** remains an idea for a separate project after RNW, not
  RNW planning.

## Long-term and experimental directions

- **Optional continent generation:** America, Africa, and Oceania (selected independently and
  combined in one world) shipped in **1.3.0**; see the
  [continent generation plan](continent-generation-plan.md) and the [changelog](../CHANGELOG.md).
  **Eurasia** remains work in progress as a future continent option.

These are open directions rather than active work items or promises for every contributor.
Choose a concrete scope when contributing; use the next release target and
pending epoch according to [ADR 0003](adr/0003-versioning.md).

- **Hydrology (future directions):** deltas and river splits in coastal plains; drainage-driven
  macro-relief and valleys (where mountain ranges and valleys are sculpted by river drainage
  rather than relief generated first); climate-dependent (endorheic) closed basins in arid regions;
  and smoothing high-mountain lake bank slopes.
- **Continental variety (future directions):** sea routes and distinct naming for inland seas,
  gulfs and lagoons treating them as separate named waters; and coastline shapes tied directly
  to regional climate and geology.
- **Ready-made fantasy maps:** add land-shape presets such as a Kerbin-inspired
  map within the New World generation area, using the existing land-mask workflow.
  Verify that workflow alongside the presets
  ([community suggestion](https://www.reddit.com/r/EU5/comments/1xia8uu/comment/19rtj2ndbo2gz/)).
- **Optional Easter egg countries:** add country scenarios inspired by EU4 RNW
  Easter eggs, including Vinland, Secret Denmark and Atlantis
  ([community suggestion](https://www.reddit.com/r/EU5/comments/1xia8uu/comment/19rtdzylmh2mb/)).
- **Optional alternative-history settlements:** add an opt-in setting for
  historically inspired peoples and overseas settlements, including Norse/Vinland
  settlements, integrated into the generated societies
  ([community suggestion](https://www.reddit.com/r/EU5/comments/1xia8uu/comment/19rtcqs3rwjgi/),
  first added 2026-10-29).
- **Generator interface and settings:** running the Tauri window under Proton with a WebView2 runtime,
  and exposing additional generation settings in the interface.
- **World-wrap research:** retain the accepted mechanical fixes and visual source
  extension. Use the [dedicated dossier](research/map-wrap-dossier.md) for new
  evidence relevant to a possible Paradox report. Historical rendering comparison
  remains a research option rather than an active task.

Confirmed regressions take priority when reported. Historical diagnostic warnings
need attribution before becoming RNW bug tasks. Signing and extra platform
coverage are improvements; unsigned Windows delivery is disclosed and accepted.

## History

The [roadmap through 1.0.0](archive/roadmap-through-1.0.md) preserves phase-by-phase
plans, early acceptance checklists, version milestones and campaign follow-ups.
Use the [changelog](../CHANGELOG.md) for releases and the
[claims ledger](research/claims-ledger.md) for scoped evidence. The archive's
old pending states are not the current backlog.
