# Start economy (phase R7)

**Current scope:** start development, harbours, market villages and the later
agrarian/market refinements are part of released 1.0.0. The owner accepted the
tested product (C437). The calculations below preserve their original calibration
builds and implementation measurements; an early experiment's pending status is
not a current acceptance request. The original [R7a design](archive/r7a-development.md)
is archived; current society/technology mechanisms are in [natives](natives.md).

## Goal

Product rule: strength comes from population, land and organisation, not flat modifiers ([product spec](product-spec.md)). The vanilla 1337 Americas get their start economy from the development rules of `14_development.txt` plus pops, ranks, markets and a few buildings [V-LOCAL C73]. R7a keeps those rules and changes only their inputs, so the generated world uses the same model for the map, the societies and the economy.

## How vanilla sets it up

- Development of a location is the sum of `base`, `coastal` × harbour suitability, `river` × river size, `city`/`town`, vegetation, climate and topography values, and entries keyed by region, area, province or location (C73), clamped at zero. The `road` rule adds nothing at the start (C500).
- The Americas take their civilisation level from the keyed entries (Mesoamerica 12, Andes 10, Central America 9, Aridoamerica and Colombia 7, Great Plains 5, Cahokia +7 and so on). The maximum keyed sum of any American land location is 12.
- The 1337 Americas have no institutions and no roads. Their 88 buildings include 79 `market_village` in 79 of 223 state capitals (35.4%); 22 of those capitals are cities or towns, which cannot hold one (C95), so the vanilla share is 79 of 201 (39.3%).
- Harbour suitability has 1,092 values in the Americas: 758‰ are 0.00, 13 are −0.10 and the mean is 0.101.

## What was wrong before 0.9.2

The generator kept the 14 American region entries, and generated regions reuse vanilla keys by position. The bonus therefore followed the old positions, not the generated societies; cities got none, and 55% of the keyed development landed on unorganised land. Every generated port got harbour 0.50 (C74). A negative harbour value in a donor template also stayed beside the new one, because the regular expression that removed it did not match a minus sign.

## Algorithm (implemented in `eu5_development.py`)

| Stage | Method |
|---|---|
| Calibration | `calibrate` parses the vanilla setup texts and templates: the rules, the maximum keyed sum `B` (12), the sorted American harbour values, the share of American state capitals that are neither cities nor towns with a market village (393‰) and the estimated mean development per class. |
| Positional entries | `eu5_rewrite.drop_block_entries` removes every entry keyed by a region, area, province or location of the vanilla New World from the `development` block. `vanilla_new_world_keys` fails the export if a kept vanilla location lies under one of them. |
| Society term | `society_term`: `(B × level + 500) // 1000` per generated land location, with level = `min(1000, complexity × 1000 // full)` and complexity the permille level of the society model. `fit_fulls` picks `full` per world and settlement class among 250…3000 (step 5): for cities, for towns and for the other state land (capitals and members together), the smallest candidate whose estimated mean development comes closest to the vanilla mean of the same class. Tribes and unorganised land use the state-land `full`. Only terms of 1 or more become `<key> = <n>` lines; the three `full` values are reported as `society_full_permille`. |
| Harbours | `shelter` casts 48 integer-direction rays of 64 px from each port's dock on the final world raster (columns wrap, lakes count as water) and counts those that meet land. `harbour_values` sorts the ports by (score, key) and takes the vanilla value at index `(2i + 1) × m // (2n)`. Shelter predicts vanilla values only weakly (Spearman 0.10–0.19, C74), so the distribution is what is reproduced. |
| Market villages | `market_villages` gives the vanilla share of generated state capitals one level-1 `market_village`, most complex first, ties by population then key. Capitals that are cities or towns are left out of both the share and the placement: the engine refuses the building there (16 of them were logged, C95). |
| Output | `14_development.txt` gets the dropped entries and the term lines; `07_cities_and_buildings.txt` gets the village lines in `building_manager`; location templates carry the harbour values of ports only. |

Choices marked [INFERRED design]: a term that follows complexity and saturates at a level fitted per world and settlement class, the use of shelter to order harbours, and the choice of village capitals by complexity. The fit exists because vanilla's keyed entries lift each settlement class to its level on any terrain (Mesoamerica +12 on jungle, Great Plains +5), whereas the physical rules give generated land of each class different development per world. Copying vanilla's per-class bonus would have given states 8.7–10.6 against 4.1 (C74); a purely linear term left continents states at 0.63–0.73 of the vanilla mean; a fixed saturation of 800 permille left archipelago 5 states at 1.55 (C75). A single state-land curve then left cities at 7.8–9.7 and towns at 3.1–6.6 against vanilla 12.2 and 6.1, because generated urban centres stand on poorer land than the rest of generated state land, while vanilla cities stand on better land than vanilla state land (C76).

## Estimate and the river term

The estimate (`site_value`) sums every rule of `14_development.txt` but `road` and clamps at zero, the same function for vanilla and generated land. River size is the size of the widest width code among the location's pixels in `rivers.png`: 2 for codes 4 and 5, 4 for 11, 6 for 15, and 0 for a location with only source, join or split pixels (`RIVER_SIZES`). [V-LOCAL C500] An owner's plain-text autosave of 1.4.4 at 1338.7.2 (fifteen months after the start) holds the development the game computed: this sum matches it within 0.25 for 12,760 of 13,085 Old World land locations (97.5%, median difference 0.001); the other 325 are higher by exactly 1 or 2 for a reason not found [UNKNOWN]. The rank mapping used before (1–4, markers 1) left 26% of the locations 0.5 to 1 short. The window shows this sum as the start development of each location (plan D31). The term matters because rivers are not spread alike: generated cities have a river in 857–1000‰ of cases against 111‰ in vanilla, state capitals 702–795‰ against 463‰, because hearths and population follow river farming (C76). Leaving the term out understated generated urban development relative to vanilla.

## Results (C76)

Estimated mean development (vanilla Americas: city 12.28, town 6.38, state capital 4.96, state member 4.41, tribe 1.26, unorganised 0.78):

| World | City | Town | Capital | Member | Tribe | Unorganised | `full` city / town / state land |
|---|---|---|---|---|---|---|---|
| continents 3706823338 | 12.07 | 6.40 | 4.38 | 4.72 | 0.12 | 0.13 | 250 / 880 / 785 |
| archipelago 5 | 12.20 | 6.37 | 4.81 | 4.61 | 0.36 | 0.38 | 725 / 890 / 1175 |
| continents 3717486232 | 12.29 | 6.29 | 4.60 | 4.66 | 0.18 | 0.20 | 745 / 1100 / 1320 |

The rank correlation of term and population is 657, 628 and 573‰ (vanilla 507‰). Of the land a hearth reaches, 912–933‰ gets a term (`coverage_permille`); that land is 229–295‰ of all land (`civilised_permille`), depending on whether a world has 3 or 4 hearths. Two builds of seed 3717486232 are byte-identical (715 files). Harbour values and market villages reproduce the vanilla distribution and share.

## Agrarian support and regional markets (0.13.17)

[V-LOCAL / V-EXEC / INFERRED C410] Country placement now requires the installed vanilla
Americas’ minimum peasant population and share and plans trading towns for disconnected
landed groups. Remote state sites establish local farming complexity before the global
population allocation, so they no longer inherit zero peasants merely for being outside
a principal hearth. See [native state generation](natives.md#algorithm-implemented) for
the mechanism and its limits. These are demographic and settlement checks, not an engine
income calculation or a promise of later AI development [UNKNOWN].

## Measured differences that are not fitted

Tribes and unorganised land stay below vanilla (0.1–0.4 against 1.26 and 0.78, C76). The physical part over all generated land equals vanilla's (−4.0 to −4.5 against −4.26), but the generator puts civilisations on the best land (state capitals −1.3 to −2.0 against −6.2 for vanilla capitals in jungles and highlands), so generated tribal land is poorer than vanilla's (−4.3 to −4.6 against −3.25). Vanilla also gives land outside states authored regional bonuses (Great Plains +5, tribes inside Mesoamerica +12). A fit for tribes would need the full civilisation term on all tribal land with complexity above 0.25 and still stays below vanilla (0.6–1.1), so it is not made: tribal land earns development only from hearth complexity and its own land.

## Settings

Use the current `settings.py` and `app/controls.py` for exposed controls and ranges; historical calibration values on this page are not a second settings schema.

## Checks

- Synthetic tests (`tests/test_development.py`): decimals and signs; templates with nested blocks; calibration on a small setup; terms, harbour quantiles, shelter geometry (including the map wrap), village choice, rank correlation; line insertion; `drop_block_entries`; `verify_development` accepts the plan and rejects a kept New World entry, a repeated key, a sea key, a value above `B`, a harbour on a location without a port and a village outside its capital.
- Export invariants (`verify_development`): the checks above on the final texts, plus every Old World development entry identical to vanilla.
- `tests/test_local_install.py` reads the vanilla calibration (`B = 12`, 1,092 harbour values, 393‰).
- `report.json` section `development` holds `B`, the fitted `full` per class, the entry count, the share of land with a positive term, the share reached by a hearth and its coverage, the rank correlation of term and population, harbour histograms, village counts and the estimated mean development per class for the generated world and for vanilla. The estimate is the clamp-at-zero sum of `site_value`, the start development the game computes (C500).

## Raw materials (0.9.14, C119)

Each generated land location draws its raw material from the vanilla frequencies of similar locations: the same climate, vegetation, topography and coast, falling back to fewer of them. Up to 0.9.13 those frequencies were the Old World's, so a generated America had elephants (55 locations of one world), horses (87), wheat (261), rice (225), millet (215), silk (36), tea (25) and camels (17) and none of maize, potatoes, cocoa, tobacco or chili, which in vanilla only America has. They are now the vanilla New World's: in the continents world of seed 42 no Old-World-only material is left and maize holds 380 locations, chili 86, cocoa 73, potatoes 44, tobacco 15. `new_world.precious_permille` weighs gold, silver, gems and pearls against the rest (1000: their vanilla share; the window offers 0 to 3 times); a class whose only materials it removes falls back to a coarser class.

**Pooled classes (1.3.0, epoch 64, `POOLED_RESOURCES`, C535).** Up to epoch 63 a location takes the first of its four classes that vanilla has, whatever its size. 137 of the vanilla New World's 282 classes have five locations or fewer, so a class of two decided every location like it. Subtropical jungle flatland got only cocoa and chili, and arid desert flatland inland only cotton and maize. Arid woods flatland at the coast got pearls in a third of its locations. Locations whose class offered no food covered 45 vanilla locations and 340 of `p5fvdg5wpa`'s 6,790. Now each class is blended with the next broader one as if that one stood behind it with 32 locations (`RESOURCE_PRIOR`), from the coast flag up to the finest class: a class of hundreds keeps its own mix, a class of two mostly takes the broader one. Each material's weight is then calibrated over ten rounds so that vanilla's own classes expect vanilla's own counts, which keeps the precious slider's 1× at vanilla's share on vanilla's own map (pooling alone gave it 166 precious locations for 179); a generated world's own mix of classes can still move its share. No material reaches the coast or inland where the vanilla New World has none there. [V-EXEC 2026-11-15] Leaving each vanilla New World location out in turn, the old rule gave 816 of 4,434 no chance of their own material, the pooled rule 2. The Brier score fell from 0.857 to 0.818 and the log-likelihood rose from −3.21 to −2.44. A prior of 32 scores best by Brier and 64 by likelihood, and other chains of classes score the same within 0.01. `p5fvdg5wpa` (old rule) and `4aomqqsg6b` (pooled rule) share their land, 6,790 locations with 1,100 at the coast, and their seed, and differ only in raw materials. Every location's material lies in its class's pool in both worlds. No location's class lacks food any more (was 340). The 25 subtropical jungle locations hold 7 food goods (were 0: cocoa 13, chili 7, dyes 4, lumber 1), and the 74 arid desert flatland locations inland hold wild game 23, sand 18, maize 5, cotton 4, potato 4 and others instead of cotton 38 and maize 36. Food goes from 3,599 to 3,638 locations. Precious goods go from 277 to 299, expected over the draw 289 to 323, against 274 at vanilla's share of the land: a small class such as arid desert now borrows the mines of its broader class. Pearls at the coast and inland go from 0 and 3 to 3 and 0, where the draw expects 4.3 and 2.6 under the old rule and 6.2 and 3.6 under the pooled one, so a single world's few pearls split mostly by chance. Inland pearls keep vanilla's own rate: 2 of its 3,339 inland locations, Cofitachequi in the Carolinas and Coste in Tennessee.

## Resource frequency controls (1.1.0)

Advanced → Resources offers 34 ordinary New World raw materials individually,
alongside the existing gold/silver/gems/pearls control, in the Tauri and classic
windows. Each slider ranges from 0 to 3×: 1× preserves vanilla frequencies and 0
excludes the resource. These multiply the vanilla New World's sampled placement
weights in the existing climate/vegetation/topography/coast pools. They change
relative probabilities, not exact location counts or production per location;
increasing one resource leaves fewer locations for others.

The settings document stores ordinary weights under `resources`, keyed by RGO
identifier, as integer permille (for example `{"resources":{"maize":3000,"coal":0}}`).
The validated document range is 0–5000, as for the existing precious-resource setting;
the window's range is 0–3000. All-default ordinary weights are omitted from canonical
settings, preserving older documents. World codes use new append-only field numbers;
old codes remain readable. Resource changes retain the continent identity and land cache.

An emptied habitat pool uses the existing progressively coarser matching classes,
retaining the coast/inland distinction (from epoch 64 every pool already holds its broader
classes' materials, so a zero weight only takes that material out). If none contains an enabled resource, generation
fails explicitly; it never restores a disabled material or silently inserts stone.
Synthetic tests cover scaling, zero weights, deterministic draws, habitat restrictions,
code round trips and both windows. The installed-game check compares the control list
with the actual New World RGOs, so a future game addition requires a deliberate update.

[V-LOCAL / V-EXEC, 2026-10-30] On EU5 1.4.6 / Steam build 26300913,
two complete 867-file exports of the same reference continent differ only in
`in_game/map_data/location_templates.txt`. Setting maize/iron to 3×, fish to 0.5×
and coal to 0 changes their location counts **501→983**, **76→140**, **350→236**
and **13→0**, respectively. All other template attributes, geography files and
Old World resource assignments remain equal. The default-weight reference retains
epoch 59's output digest `23c04377…bd9c85`; the frozen reference is preserved and
the 1.1.0 cycle has epoch 60. The weighted candidate and generator hub are
installed as recorded in [INSTALLED](../experiments/INSTALLED.md). These are offline
construction/output checks, with no EU5 launch or gameplay observation.

## Marks on single locations (1.4.0, epoch 65)

A player can give a location another raw material after the world is made
([guide](generator-guide.md#mark-resources-and-rename-places-on-a-finished-world)). The mark is
kept with the land it was made on (`Edits.land`, `layers.land_key`) and applied once, in
`lay_customs`, where the biomes are still a plan of cells, so every reader after it (the location
templates, the places, the peoples, the atlas) sees the marked material and no repair layer follows.
A mark overrides the draw for that location only: the material is accepted on any ordinary land
location, with no check of its coast; the weights of the Resources sliders still
shape every other location, and marks are not counted when a pool is calibrated. A key the world does
not have, or edits of another land, stop the export with the key or `custom.other_land`. Without
marks the output is unchanged.

[V-EXEC, 2026-12-04] On EU5 1.4.9 / Steam build 26655995, continents seed 424242 was exported
three times: without edits (909 files), and twice with name lists of 90 names, eight marks (fish,
pearls, gold, silver, gems, camels, lumber, saltpeter on locations that drew other materials) and
six renames (two locations, two provinces, an area and a region in Cyrillic and Japanese
scripts), 911 files each. The two edited exports are equal in every file but `.metadata`, which names the
folder; every mark reads in `location_templates.txt`; a renamed location reads in the
localization of every language (words joined as each language joins them); and the atlas, read
from the stored file, names the renamed locations, provinces, area and region. With no edits the pending epoch-65 reference world
and the frozen epoch-64 reference are byte for byte unchanged. Offline construction and output
checks, with no EU5 launch.

### Writing marks into a finished world (patch)

The window's default way to apply marks is to write them into the finished world's files
(`app/patching.py`) rather than to make it again. What reads the raw material was counted from the
code and checked by differences between exports: the location's line in
`location_templates.txt`, the atlas's resource column and vocabulary (and the report and checksums
that describe the files), and `eu5_places.choose`, which picks the world's five exceptional
resource places. The population, peoples, countries and history read climate,
vegetation and topography, not the resource. A mark therefore never moves or creates an
exceptional place: the places are chosen over the resources the generator drew
(`Plan.drawn_materials`, kept in the report's `custom.drawn` so a mark can be taken back), and a
mark on a location that holds one is refused by the export, the patch and the window. Renames
touch the area, region, `rnw_new_world` and story texts of every language, so a draft with
renames is made again, as is a world of another release or with changed files.

[V-EXEC, 2026-12-04] On EU5 1.4.9 / Steam build 26655995, continents seed 424242 (941 files) was
made, then made again with eight marks (fish, pearls, gold, silver, gems, camels, lumber,
saltpeter): the regeneration took 1 min 52 s. The finished base world, patched with the same eight
marks, took 1.9 s and has the same 941 files: every file is byte for byte the regeneration's but
`world.json` and the library receipt (a timestamp). Taking all eight marks back by patch (1.7 s)
gives the base world's 939 files again, identical but for the same timestamp, under the base
world's id. Offline construction and output checks, with no EU5 launch.

## Research limits and possible refinements

- Additional authored buildings and more detailed economy behavior are possible future scope. Existing technology, empires and royal roads are implemented; vanilla institutions spread through the normal game mechanisms.
- **Institutions in the New World (Workshop feedback, 2026-11-05).** A player reported that Feudalism and Legalism never appear in a generated New World whatever the extraordinary-peoples setting. [V-LOCAL, build 26377361] `common/institution/age_1_traditions_institutions.txt` lets both spawn only where `continent = continent:europe`; they reach the New World only by spreading (coast borders, trade imports and exports, market membership, an owner embracing them). The generator writes no institution state and the extraordinary-peoples control sets a society's `starting_technology_level` and government, not institutions. Whether a world mod can seed an institution at the start is [UNKNOWN]: the installed `in_game/setup` files hold no institution entries. This is outside the 1.2.0 history work and would need its own research.
- The effect of `development` on pops after the start, and the cause of the 2.5% of Old World locations whose saved development exceeds the rule sum by 1 or 2 (C500).
- Technology and empire implementation evidence is in [natives](natives.md),
  C159–C160 and [experiment 028](../experiments/028-technology-and-empires/README.md).
  R7d later added starting alliances/rivalries for its societies. The original
  [R7b/R7c design](archive/r7-technology-and-empires.md) retains the vanilla survey
  and its date; it does not require those features to be implemented again.
- Experiment 012 records the original development-entry question and its observed scope. It is historical evidence, not a new prerequisite for the accepted release.
