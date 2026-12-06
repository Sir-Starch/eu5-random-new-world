# Current architecture

RNW is an external Python/Rust generator with a desktop application: a Tauri window (Svelte/TypeScript and a Rust shell) and the classic Qt window as its fallback.
RNW **1.3.0** targets epoch **64** (after 1.2.2 at epoch **63**), while **`1.4.0` development on `main`** targets pending epoch **65**.
It reads the player's EU5 installation and emits one self-contained local world
mod. America, Africa and Oceania can be replaced independently. The rest of the
world uses the installed map and setup, with its connections to the new regions
resolved during export. Free-topology continent generation, native
societies and campaign content are implemented; the early T0–T5 research matrix
is [historical](archive/feasibility-1.4.1.md), not the current capability verdict.
Verified release baselines and archives are indexed in the [claims ledger](research/claims-ledger.md) and [releases](releases/1.3.0.md).

## Pipeline and boundaries

```text
settings + seed/rolls + installed game inputs
  → physical geography and connected location hierarchy
  → resources, ordinary societies and 300-year causal history (1037–1337 vanilla, or 1144–1444 with 1444 — The Dawn of Discovery)
  → final start plan and campaign content
  → validators and EU5 serializers
  → local world mod + reproducibility record + atlas/library metadata
  → optional verified installation into the user's profile
```

The public hub contains the generator only. Its permanent ID is
`sirstarch.randomnewworld`; the maintained local folder is `rnw_exp_hub`.
The player enables one generated `rnw_exp_world_*` mod. Gameplay never depends
on keeping the hub enabled. The generator does not modify the game installation.
[ADR 0009](adr/0009-hub-mod-with-generator.md) defines delivery;
[ADR 0010](adr/0010-layered-worlds-and-a-generator-of-its-own.md) defines layers,
world files and reproducibility.

The application/library/viewer are independent of the game adapters. Viewing a
compact world file does not need EU5. Generating a built world does: map inputs,
calibration, scripts, localization and optional covers are read locally. Derived
worlds are not shipped in the repository, GitHub release or Workshop hub.

An America-only world uses its existing map pipeline, including island placement.
When other continents are selected, `continent_domains.py` allocates their land
and seas before any region is generated. `continent_world.py` joins regional
rasters in wrapped world coordinates. Biomes, water connections, locations,
terrain assets and scripts run on that common map. Each selected continent uses
its own societal calibration over the common route graph. The final histories,
starting setup, stories, atlas and assets are written together. See the
[continent generation plan](continent-generation-plan.md) for the map interfaces,
historical choices and performance acceptance.

## Module map

Paths below are relative to `src/rnw/` unless stated otherwise.

| Responsibility | Modules |
|---|---|
| Installation inspection, scenarios, and compatibility | `geography.py`, `contract.py`, `inputs.py`, `eu5_map.py`, `scenarios.py`, `eu5_overlay.py`; fingerprint and record installed game and optional scenario mod layers (such as *1444 — The Dawn of Discovery*) |
| Settings, deterministic streams and abstract topology | `settings.py`, `rng.py`, `noise.py`, `model.py`, `topology.py`, `synth.py`, `coast.py`, `validate.py` |
| Generated continents and fields | `continent_domains.py`, `continent_world.py`, `newworld.py`, `islands.py`, `wall.py`, `omerika.py` (the Americas' low-frequency template and the corridor that joins them), `fantasy_land.py`, `fantasy_shape.py` (five-stage CPU flow-matching continent generator, ADR 0014), `fields.py`, `relief.py`, `climate.py`, `rivers.py`, `lakes.py`, `gulfs.py`, `isthmuses.py`, `land_bridge.py`, `land_contact.py`, `hierarchy.py`, `wastelands.py`, `landprogress.py`; `watersheds.py` drains the relief before the land cells exist and seeds and grows them up to the larger rivers, spaced by the size of the game's own locations of the class the climate vote will choose and of their ground (`eu5_biomes.size_model`, epoch 64), and from epoch 65 (`CONTACT_SIZES`) grades the cells that touch retained land from the sizes of the retained locations there (`contact_anchors`, `anchored_grid`; `continent_domains.contact_sizes` reads them); `barrens.py` plans which cells are wasteland, and of what kind, once climate and vegetation are known (epoch 64, called from `eu5_biomes.assign_biomes` by the export stage `land character`, which runs *before* `settle_coast` and `shape_water` because the ports, docks and strait crossings are made for the passable land; land cells are numbered first and the coast stages only fold sea cells, so their numbers hold; from epoch 65 the wastelands a drawing marks are fixed first, read off the cells by `landmask.wasteland_cover` and `barrens.drawn_cells`, each zone of one natural biome so that it is one location); `landcache.py` keeps made land in the data folder (finished continents for rerolls, the land of sketched continents for the world made from one, the map's canvas), keyed by every input and the generator's own code, and bounded |
| A drawn land and the land editor | `landmask.py` (a picture of land: its id, the ground classes read from colours including painted wastelands, the smooth stretch of a drawing onto the canvas, the relief hints and marked lakes `fit_drawing` hands to the generator), `landarea.py` (the area a continent can fill as a picture, kept in the land cache so the template and the editor do not read the map again; in a world of several continents the area is cut from the export's own seeded plan, `CompositionInputs.plan`, and the cache key names that plan, so a drawing fits what the export makes; `DRAWN_FILES` and `RegionalSettings.mask` give each of America, Africa and Oceania its own drawing), `landeditor.py` (the editor's ready lands, terrain decoration, layered drawing check and picture import, with no game files), `knownlands.py` + `lands/` (outlines of famous lands, laid on the sheet; made by `experiments/070-known-lands`), `gui/studio.py` (the same as JSON for the window); the Tauri window draws and paints in `desktop/src/components/LandEditor.svelte`, `desktop/src/lib/layers.ts` (the layered drawing) and `desktop/src/lib/landEditor.ts`, the classic window in `gui/land_layers.py` and `gui/land_editor.py` |
| Terrain serialization | `eu5_biomes.py`, `eu5_slots.py`, `eu5_terrain.py`, `eu5_mountains.py`, `eu5_objects.py`, `eu5_water.py`; `terrain_tiles.py`, `lzav.py`, `dds.py`, `png.py` |
| Seas, routes and currents | `ports.py` (with `dissolve`, epoch 64), `coast_trim.py` (a shore no generated land can serve goes back to the retained water, epoch 65), `seacells.py` (the compact division of the sea, epoch 64, with native `seacells.rs`), `eu5_sea_basins.py`, `seas.py`, `seanames.py`, `lanes.py`, `sea_corridors.py`, `sea_policy.py`, `sea_routes.py`, `straits.py`, `crossings.py`, `currents.py`; `eu5_oceans.py`, `eu5_seas.py` |
| Native societies and start state | `societies.py`, `african_realms.py`, `eu5_africa_start.py`, `eu5_held_society.py`, `eu5_natives.py` (construction/writers), `eu5_country_names.py`, `eu5_start.py` (`FinalStartPlan`, countries and typed pop cohorts shared by writers, verifiers, AI, content and atlas), `eu5_laws.py` (laws and policies accepted by the engine), `eu5_establishment.py` (starting privileges, precedent reforms and identity-restricted laws), `eu5_holdings.py` (fortified capital seats and raw-material rural villages), `eu5_ai.py`, `eu5_development.py`, `eu5_technology.py`, `eu5_empires.py`, `eu5_lobby.py`, `eu5_lobby_gui.py`, `archetypes.py`, `eu5_archetypes.py` |
| History and societies (H2–H4, normal generation) | `history_model.py`, `history_checks.py`, `history_context.py`, `history_actions.py`, `history_societies.py`, `history_trajectories.py`, `history_engine.py`; `history_story.py` (procedural story narrative for Our History); `eu5_history_build.py` bridges physical bootstrap (`history_routes.py`, `eu5_history.py`), population (`history_population.py`) and final projection (`eu5_history_plan.py`, `eu5_history_values.py`, `history_diplomacy.py`, `history_plan_checks.py`); `history_text.py`, `eu5_history_text.py`, `history_output_checks.py` supply localized artifacts and parsed checks; [contracts and evidence](history-core.md) |
| Roads and spline network | `splnet.py`, `eu5_splines.py` |
| Vanilla content inventory and disposition | `content_inventory.py`, `content_decisions.py`, `content_check.py`, `content_report.py`, `eu5_content.py`, `eu5_places.py`; `eu5_reveal.py` (the optional start-of-game reveal of the New World, written from the written `definitions.txt`) |
| Stories, formations and colonial names | `history_content.py` (historical final-state eligibility), `content.py`, `storymodel.py`, `stories.py`, `stories_n4.py`, `stories_colonial.py`, `stories_heritage.py`, `formations.py`, `colonial_names.py`, `eu5_story.py`, `eu5_formation.py` |
| Language discovery, translated text and names | `languages.py`, `translations.py`, `game_texts.py`, `wording.py`, `translit.py`, `names.py`, `loc_keys.py`; catalogues in `locale/<language>/<domain>.toml` |
| Export orchestration and script remapping | `eu5_world_export.py` (chooses the export), `eu5_nw_export.py`, `eu5_vanilla_export.py` and `vanilla_world.py` (a world that keeps the game's Americas, ADR 0012), `export_stages.py`, `eu5_canvas.py`, `eu5_pacific.py`, `eu5_islands.py`, `eu5_newworld.py`, `eu5_rewrite.py`, `eu5_remap.py`, `eu5_events.py`, `pdx.py`, `artifacts.py` |
| Discovery, world library and recovery | `app/discovery.py`, `app/paths.py`, `app/library.py`, `app/recovery.py`, `app/worldcode.py`, `app/preferences.py` |
| Generation and installation service | `app/service.py`, `app/controls.py`, `app/install.py`, `progress.py`, `eta.py` (stage dependencies and progress countdown estimation), `app/session.py`, `app/playset.py`; session and playset inspection is read-only |
| Atlas, previews and world naming | `history_archive.py`, `history_archive_checks.py`, `history_presenter.py` (bounded portable history and shared reading); `pictures.py`, `tagfont.py`, `worldname.py`, `atlas.py`; the viewer reads library data, not map-generation inputs |
| Custom name lists, marks and renames | `customs.py` (the two documents, their ids and every name check; reads no game file), `custom_plan.py` (checks the keys against the world's plan and sets the marked raw materials where the biomes are still a plan of cells), `app/custom_draft.py` (the marks and renames being made, before they are applied), `app/custom_places.py` (the places a window finds and renames), `app/patching.py` (writes the marks of a finished world into its own files, `service.patch`), `lay_customs` in `eu5_nw_export.py`; `app/recovery.py`, `app/exchange.py`, `app/transfer.py` and `worldfile.py` carry the documents with a world; the Tauri window: `desktop/src/components/EditPanel.svelte`, `NamesSection.svelte`, `lib/editing.ts`; the classic window: `gui/edit_panel.py`, `gui/name_lists.py` |
| UI and text | `gui/controller.py`, `gui/window.py`, `gui/maps.py`, `gui/text.py`, `messages.py`, `app/gamenames.py`; `gui/start.py` chooses the window; the Tauri window is `gui/bridge.py` + `gui/view.py` (JSON-lines protocol and state) and repository `desktop/` (Svelte interface, Rust shell; its four looks are the tokens of `src/app.css` plus `src/incognita.css`, `src/assets/incognita/` and `src/lib/selectMenu.ts` for Terra Incognita, see [window design](gui-design.md)); the classic window is `gui/classic.py` + `gui/window.py`, drawing the maps through `gui/mapstyle.py` with the look both windows read from `gui/lenses.json` |
| Version and reproducibility | `epoch.py`, `record.py`, `inputs.py`; product version comes from `pyproject.toml` |
| CLI | `cli.py`; run `uv run rnw --help` for current commands |
| Native kernels and bounded resources | repository `native/`, `parallel.py`, `artifacts.Spool`; equality references in `tests/reference/` |
| Packaging | repository `packaging/hub.py`, `release.py`, `update_local_hub.py`, `allowlist.py`, `notices.py`; CI in `.github/workflows/` |

The original `eu5_export.py` and D0 commands remain diagnostic/synthetic tooling.
They do not define the capabilities or output set of `eu5_nw_export.py`.

## Invariants when changing code

- Construct valid output; reject broken topology, unresolved references and
  unknown required content dispositions. Do not repair it with a hidden fallback.
- Preserve Old World data and continuous identities across world wrap. Keep the
  accepted data-only visual extension and independent river watersheds.
- The player's marks and renames are applied once, in `lay_customs`, before any reader of the
  plan; no later layer repairs or overrides them. A world code carries only the ids of the two
  documents (`Settings.custom`); every place that keeps or moves a world's files must carry the
  documents too and check their ids against the code (`recovery.ASSETS`, `exchange.check_customs`).
- `app/patching.py` writes marks into a finished world's files, and only where a regeneration from
  the new code would write the same bytes (`tests/test_patching.py`; the exceptional places are
  chosen over the resources the generator drew, `Plan.drawn_materials`, so a mark neither moves nor
  creates one and a mark on such a location is refused everywhere). It does not repair: a world it
  cannot patch (renames, another release, changed files, no drawn resources in its report) fails
  with a reason and the window offers the rebuild. Anything that adds a reader of the raw material
  (a layer that would read it) must extend the patch or make the world rebuild-only.
- Large-map algorithms use strips/bands or bounded native kernels; verify equal
  output against references. Thread count must not change the world.
- Keep game inputs, abstract world data and public distributable assets separate.
- Check output goldens and the reference world when generated bytes change.
  [ADR 0003](adr/0003-versioning.md) governs the release target and pending epoch.
- A version keeps its world's land, so it is made only when this generator is set to make
  the epoch that made the world: the current one, and with the experimental features every
  epoch from `epoch.OLDEST_SELECTABLE` ([ADR 0013](adr/0013-experimental-features-and-epoch-choice.md)).
  `Controller.version_problem` asks the world's
  record (the epoch that made its files; the release stamped in a code is only what the
  code was copied from) and falls back on the stamp when there is no record;
  `worldcode.require_same_land` asks a bare code, as `rnw reroll` has only that. Both
  windows and the command show the same message instead of writing land from the running
  algorithm. `worldcode.rolled` does not ask: its callers do.
- The epoch a run makes is `Settings.algorithm` (not part of the settings document or its digest);
  a stage reads it through a named switch of `epoch.SWITCHES`, never by a bare number, and the
  older path stays beside the new one, proved by the epoch's frozen golden. A world code of an
  older epoch is stamped with that epoch's first release (`epoch.stamp_of`). Only the windows
  choose an epoch, behind `Preferences.experimental`; the CLI makes the current one.
- Library data is shared by application copies using the same data directory.
  An existing local library in a Workshop install is expected; it is not bundled
  world content. Installed-world recovery may adopt existing local RNW mods.

The Tauri window ([ADR 0011](adr/0011-tauri-window.md)) is the UI: it drives the same
`Controller` through `rnw.gui.bridge`. The classic Qt window opens when chosen or when
the Tauri window cannot open (no WebView2 in a Proton prefix, no WebKitGTK).
The controller's work thread is a daemon, so the bridge's loop is the generator's life:
a failure of polling or of drawing the state is recorded (`Controller.record_fault`) and
retried, never allowed to end the process; every `Task` that can be shown for a world has
a `task.<name>` text (tests guard both).
The original architecture alternatives are preserved in
[the archive](archive/architecture-options.md).
