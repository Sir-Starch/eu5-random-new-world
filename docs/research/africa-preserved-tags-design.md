# Preserving African tags when Africa is generated (issue 17)

Study date 2026-11-28, installed EU5 1.4.9 (Steam build 26655995), RNW 1.3.0 plus the 1.3.1 cycle source
(epoch 64 released, epoch 65 pending). A Workshop player asked for an option "to keep Mali, Kilwa,
Ethiopia too", because these countries "come with a lot of content". That list served as an example
starting point for scoping whether such options are worth doing, whether those three are the right
ones and whether the list should be longer or shorter. This report evaluates those questions (and
subsequently led to the implemented optional `africa.keep` support under epoch 65). No generator
code, test, golden, changelog or version was changed during this initial design study, no game was
launched and nothing was installed.

**Result.** The player's three are the right first three: after the two countries the generator already
keeps (Morocco and the Mamluks) they are the largest African tags by tag-specific script, 118.9 KB of the
256.4 KB that the other 230 tags carry together (46 %). Mali and Ethiopia are not "event packs" though.
Most of their content is tag-only (advances, privileges, decisions, and two thirds of Mali's and almost half
of Ethiopia's events name no place) and survives wherever the tag lives; what the generator destroys today is
the 1337 realm (record, people, characters) and every event. A formed `MAL` or `ETH` already keeps its
advances and privileges but not one event, and `ZAN` (Kilwa) cannot exist at all. The faithful way to keep a realm is the Morocco and Mamluk route: reserve
connected generated holdings before the societies are built, carry the realm's real society onto them and
leave its record alone. It is feasible for the three, about 10 to 14 working days, and a new optional
Africa setting that leaves every existing code byte-identical (MINOR). It is a scenario choice, not
continuity: unlike Morocco and the Mamluks, nothing in the Old World forces these realms to survive. A
general "pick any of 230 tags" mechanism is not worth building, because 190 of the 232 tags carry no
tag-specific script at all. Section G gives the recommendation, phases and design choices.

## Method

Everything below was computed from the installed files and from exported worlds already on disk, read
only. The scripts are kept in the untracked `local_data/africa-tags/` of the working tree and are not part
of the repository; each number states its source. No export was run, so the lock for heavy jobs was not
needed. Evidence tags follow AGENTS.md; nothing here is [V-GAME], because no game was run.

- **Tag universe.** The 1337 setup (`main_menu/setup/1337/10_countries.txt`) has 2,351 country records. A
  record's locations are read with the generator's own `owned_locations` and given a continent from
  `in_game/map_data/definitions.txt`. 131 tags own at least one African location; 129 of them own only
  African land, Morocco (`MOR`: 86 African, 4 Iberian) and the Mamluks (`MAM`: 68 African, 75 Asian) the
  rest. The set that Africa generation removes comes from an Africa-only seed-17 world exported on
  2026-11-19 (diff of `in_game/setup/countries` and of the 1337 setup against the installation): 230 tags,
  the 129 African owners plus 101 defined tags that start landless (Algiers, Dahomey, Imerina, Adal, the
  Almohads and others). Morocco and the Mamluks are in neither list because both default policies are
  "restore". The census therefore covers 232 tags. [V-LOCAL] [V-EXEC]
- **Events.** Every `.txt` under `in_game/events` of the 2,657 script files the generator reads (406 event
  files, 8,867 events, 3,271 dynamic historical events, 205 distinct tags) was parsed with the generator's
  own `_dynamic_tags`, which is the rule `retire_events` uses. Counts are events whose
  `dynamic_historical_event` block names the tag; chain events (follow-ups that only those events fire)
  are counted separately because `retire_events` drops them too. The retirement was replayed on the
  installed files and compared with the exported world. [V-LOCAL] [V-EXEC]
- **Exclusive objects.** A top-level script object (outside `customizable_localization`) is exclusive to a
  tag when its comment-stripped body contains exactly one two-to-four character upper-case word that is one
  of the 2,351 setup tags (regex `(?<![A-Za-z0-9_:.])([A-Z][A-Z0-9]{1,3})(?![A-Za-z0-9_])`). Bytes are the
  UTF-8 size of that body. Formable-only tags are not setup tags, so they were checked separately with a
  `grep` for `tag = X`, `has_or_had_tag = X` and `country:X`. The count is approximate at the margin
  (an object naming two African tags is "shared" and counted for neither) but it is the same for every
  tag. [V-LOCAL]
- **Place binding.** An object or event is place-bound when it names a map key: `location:`, `province:`,
  `area:`, `region:`, `sub_continent:` or `continent:` followed by a key of the installed definitions, or a
  bare location, area or region key after `capital`, `location`, `owns`, `areas`, `regions` and similar
  words. The owner of each named place is read from the 1337 setup. [V-LOCAL]
- **Setup weight.** Population, characters (records of `05_characters.txt` with the tag), buildings the tag
  owns, towns, institution locations, markets and subjects come from `03_markets`, `05_characters`,
  `06_pops`, `07_cities_and_buildings`, `08_institutions` and the country record. [V-LOCAL]
- **Localisation weight.** English lines whose key starts with the object's id (events, advances). [V-LOCAL]
- **Formables in generated worlds.** `text_stats.content.formables` and `formables_too_thin` of the 51
  distinct world ids with an Africa setting among the reports exported after 2026-11-18. They span several
  commits of the cycle and therefore are an indication, not a sample of one epoch. [V-EXEC]

## The issue's premises, checked

| Claim | Verdict | Evidence |
|---|---|---|
| Kilwa (`ZAN`) has no formable | Confirmed | The 163 entries of `00_formable_countries.txt` include 19 that touch Africa; none targets `ZAN` and none mentions it. [V-LOCAL] |
| `MAL`, `ETH` and `ZAN` are in `removed_tags` | Right in effect, imprecise in form | `removed_tags` is not a list. It is the vanilla defined tags minus the tags of the written country files (`_defined_tags` difference in `eu5_nw_export`), 230 tags in an Africa-only export. A tag drops out when pruning removes its whole 1337 record. |
| The event counts and byte sizes | Confirmed to the byte | The replay of `retire_events` on the installed files gives `flavor_MAL` 32 events, `decline_of_mali` 11, `flavor_ETH` 42, `flavor_ZAN` 11. The exported world has the issue's new sizes (2,185, 17,688, 598 bytes). The issue's old sizes (41,858, 70,968, 19,127) are the decoded sizes (41,855, 70,965, 19,124) plus the 3-byte BOM. A replay of the retirement alone reproduces every file of the world to the byte after the BOM, except `flavor_ETH` (228 bytes more in the world) and `flavor_tle` (6 more), which also receive the location remap in the events that stay. The 32 are 26 dynamic events plus 6 chain events; the 42 are 28 plus 14; the 11 of `ZAN` are 9 plus 2; `decline_of_mali` is 8 plus 3. [V-EXEC] |
| "Most" vanilla events are gone even when `MAL_f` or `ETH_f` is formed | Imprecise: all are gone | The retirement depends only on the tag being removed, not on a formable. All 34 dynamic events of `MAL` and all 28 of `ETH` are retired, with their chains (43 and 42 events). `MAL_f` and `ETH_f` are formable keys; they form `MAL` and `ETH`, the same tags as the 1337 start. |
| These tags lie wholly inside Africa | Confirmed | 129 of 129 other African owners; only `MOR` and `MAM` own land elsewhere (also C551). |
| So they need a placement rule instead of an Old World border | Partly | The Old World anchor is only a tie-breaker: `AfricanLand.holdings` ranks passable locations by wrapped squared distance to origin points and starts at a border anchor "where one exists". With no anchors the same function works from the realm's own vanilla positions. What is genuinely missing is a rule about the ground (the #16 habitability idea), not about borders. [V-LOCAL by reading, not run] |
| Related work: #15, #16, #18 | Not verifiable here | No branch, worktree or commit for them exists in the repository, so they are taken as described. |

## A. Census of tag-specific content

**How much there is.** Of the 232 tags, 42 have any tag-exclusive script object, 17 have a dynamic
historical event and 190 have nothing: 22 of the 42 carry only six generic advance stubs of about 1.4 KB
each (Maghreb tribes and oases). The exclusive script of all 232 tags is 429.9 KB; Morocco and the Mamluks
are 173.5 KB of it and are already kept. The remaining 40 tags carry 256.4 KB. There are no tag-specific
mission trees (`common/missions` holds eleven generic packs and the info file), no tag-specific
institutions, situations or agenda objects. [V-LOCAL]

| # | Tag | 1337 locations | Pop (k) | Dynamic events (starting by 1500) | Advances | Other objects | Exclusive script (KB) | English lines (KB) | Names a place |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `MOR` Morocco, kept | 86 (+4) | 1,855 | 36 (26) | 15 | 33 | 102.6 | 331 (58.2) | 33 % |
| 2 | `MAM` Mamluks, kept | 68 (+75) | 6,524 | 48 (45) | 13 | 3 | 70.9 | 326 (49.1) | 55 % |
| 3 | `MAL` Mali | 21 | 376 | 34 (34) | 12 | 4 | 56.9 | 337 (45.0) | 27 % |
| 4 | `ETH` Ethiopia | 45 | 667 | 28 (27) | 18 | 0 | 41.7 | 196 (24.1) | 33 % |
| 5 | `ZAN` Kilwa | 21 | 223 | 9 (9) | 11 | 4 | 20.3 | 82 (13.2) | 13 % |
| 6 | `KBO` Kanem | 32 | 503 | 9 (8) | 5 | 12 | 19.6 | 116 (17.4) | 23 % |
| 7 | `SON` Songhai (Mali's vassal) | 12 | 138 | 10 (7) | 10 | 2 | 18.2 | 103 (13.3) | 23 % |
| 8 | `TUN` Tunis | 37 | 767 | 5 (5) | 13 | 7 | 15.4 | 77 (17.3) | 8 % |
| 9 | `ZMW` Zimbabwe | 22 | 273 | 7 (3) | 2 | 5 | 15.2 | 60 (7.1) | 57 % |
| 10 | `TLE` Tlemcen | 46 | 1,045 | 4 (4) | 7 | 3 | 7.6 | 34 (7.6) | 8 % |

"Other objects" are decisions, estate privileges, government reforms, disasters, historical scores, unit
types, scripted effects and unique buildings. The column "Names a place" is the share of
exclusive objects that name any map key; its complement is the tag-only share. Next come Salé
(5.9 KB) and Tétouan (5.2 KB), Moroccan splinter tags, Benin (5.4 KB, 5 events and nothing else),
and Algiers (4.3 KB; landless, 13 advances, a formable), then 28 tags of 1.9 KB or less. The 1.4.9 English name of `MAM` is
"Egypt". Songhai's own tag `SON` is not the formable `SOI_f` (that is the Somali region). Adal, Ajuran, Makuria, Alodia, Mogadishu and Ghana carry
no tag-specific script at all; Kongo has six advances (1.5 KB) behind `KON_f`; Hausa, Nubia, Beja and
Somali have no content beyond their formables. There are no Old World tags with African holdings in 1337
(Portugal, Castile and the Ottomans own none), so the only Old World tags this concerns are `MOR` and `MAM`.
[V-LOCAL]

**What each of the three has.** Content that a tag brings, by kind:

| | `MAL` | `ETH` | `ZAN` |
|---|---|---|---|
| Dynamic events (all `fire_only_once`) | 34: 26 in `flavor_MAL`, 8 in `decline_of_mali`; 9 chain events more | 28; 14 chain events more | 9; 2 chain events more |
| Of the events: no place at all | 22 | 13 | 6 |
| Of the events: only own land | 1 | 8 | 1 |
| Of the events: land of its vassals | 10 (Timbuktu and Taghaza of Ghana, Gao of Songhai, Djenne of Bambara, Diawara of Bambuk) | 0 | 0 |
| Of the events: other tags' land | 0, and 1 on an unowned place | 7 (Egypt 4, Portugal 2, Dobe'a 1) | 1 (Sofala and Zimbabwe), 1 unowned |
| Events naming a character of the 1337 start | 5 | 3 | 2 |
| Events with a window still open after 1450 | 22 | 26 | 5 |
| Advances (`has_or_had_tag`) | 12 | 18 | 11 |
| Other exclusive objects | 2 estate privileges, the disaster `decline_of_mali`, `hs_mansa_musa` | none besides `ETH_f` | 1 decision (`zan_husuni_kubwa_decision`), 1 privilege, 2 reforms, 1 achievement |
| Formable | `MAL_f`: level 2, `culture.language = mande_language`, `owns niani`, 71 places | `ETH_f`: level 3, four Ethiopian cultures and `miaphysite`, `owns` Axum, Lalibela or Gonder, 104 places | none |
| 1337 start | 21 locations, 3 towns, 1 market, 16 characters, 376 k pops (57 % settled), 13 subjects with 147 locations | 45 locations, 2 towns, 1 market, 13 buildings (5 monasteries), 15 characters, 667 k pops (97 % settled), 5 subjects with 51 locations | 21 locations, 8 towns (one set up as coastal), 1 market, 6 characters, 223 k pops, 12 tributary towns |
| Cultures and religions of the pops | Mandinka 281 k, Kissi, Kpelle; animist 221 k, Sunni 123 k | Amhara 256 k, Agaw, Gurage; Miaphysite 478 k, Sunni 153 k | Swahili 106 k, Makhuwa, Matuumbi; Sunni 144 k, Bantu religion 79 k |
| Place-bound modifiers | `mali_gold_mines_base` on 3 locations | none | none |

[V-LOCAL] The first event of `MAL`, `flavor_mal.1`, fires in the first month of 1337 (`monthly_chance = 100`
from 1337.1.1), which makes Mali the one realm whose dynamic events are testable in a one-month start.

**Tag-only versus place-bound.** Tag-only content (an advance, a privilege, a reform, a decision with no
location in it, an event without a place) survives wherever the tag lives. The share of exclusive objects that
name no map key is 73 % for `MAL`, 67 % for `ETH`, 87 % for `ZAN`, 77 % for `KBO` and `SON`, 92 % for `TUN`,
and 43 % for `ZMW` (its three unique buildings are the Great Enclosure, Hill and Valley complexes). All
African holy sites and unique monuments belong to `MOR`, `MAM`, `TLE`, `ZMW`, `TUN`, `BEN` and `TFL`, none
to Mali, Ethiopia or Kilwa. The place-bound slice of the three is small, but it is not always the realm's
own land. Mali's famous cities are not Mali's: in 1337 Timbuktu belongs to Ghana (`GHA`), Gao to Songhai, Djenne
to the Bambara (`BMR`), and Mali's own 21 holdings are the tropical Mande heartland around Niani. Ten of
its 34 events need those vassals' land. Ethiopia is the most self-contained of the three (events name its own
Lalibela, Debre Berhan, Axum, Gonder; the foreign places are Alexandria, Cairo, Jerusalem and two Portuguese
towns: Jerusalem and the Portuguese towns are Old World and stay, Cairo is re-pointed to the Mamluks'
new capital by Keep Mamluks, and Alexandria is remapped like any replaced place). Kilwa's one dependent event names
Sofala and Matendere (Zimbabwe's). [V-LOCAL]

**What breaks when the tag moves.** The scripts name vanilla places by key. When Africa is generated the
exporter remaps them by the position rule of the content plan, and the content-decision table gives every
consumer of a replaced place a verdict (`content_decisions`, about 1,200 lines). An event that tests
`owns = location:timbuktu` therefore cannot fire for a realm that does not own what that key now points to.
Event texts are largely safe: 3 of 191 English lines of `flavor_mal` hard-code "Timbuktu"; the rest use
`ShowLocationNameWithNoTooltip` and the country's own name scope. Location-template modifiers do not
travel: the three Bure gold-mine locations of Mali carry `mali_gold_mines_base`, and today the base modifier
is retired with them, as are the seven Nile-delta modifiers of the Mamluks' delta locations (17 locations).
The held-society transplant carries pops, ranks, markets, institutions and the buildings the tag owns, not
the modifier of a location template. [V-LOCAL] [V-EXEC]

**Tags dragged along.**

| Realm | Subjects in 1337 | Content among them | What a kept realm needs of them |
|---|---|---|---|
| `MAL` | 13 vassals, 147 locations: `BMR` 29, `JOL` 22, `GHA` 16, `KAB` 16, `TKR` 16, `DFN` 15, `SON` 12, `BBK` 11, `TFK` 5, `SGH` 2, three of 1 | `SON` 18.2 KB (10 events, 10 advances, 2 decisions), `JOL` 1.8 KB, others 0 | Ghana, Songhai, Bambara and Bambuk land for 10 events (89 locations with Mali); Songhai's own 10 events name Ghana and Bambara land in 4 cases |
| `ETH` | 5 (`IFA` 37 locations, `ENN` 6, `HDY` 3, `BLE` 3, `DAW` 2) | `IFA` 1.1 KB | nothing |
| `ZAN` | 12 tributary single-town tags (Mombasa, Malindi, Gedi, Pemba, Zanzibar and others) | none | nothing; one event names Sofala and Zimbabwe |

Formable relations add nothing: `MAL_f` and `ETH_f` form the tags they belong to, no other formable names
the three, and `EGY_f` names only `MAM`. [V-LOCAL]

**What the generator does with the three today.** In an Africa-only world 14 files lose 151 events and fall from
262,359 to 60,201 bytes; 18 modifiers go with them (9 event modifiers such as `mal_power_to_the_council`,
9 location base modifiers). `MAL`, `ETH` and `ZAN` keep their advances, privileges, reforms, decisions and
disaster definitions in the files, inert unless a country holds the tag. In the 51 worlds with an Africa
setting `MAL_f` is bound to generated places in 44 (at its full vanilla size in 31) and neutralised as "too
thin" in 7; `ETH_f` is neutralised in 42 and bound in 9 (full size in 1), because its `potential` demands one
of four Ethiopian cultures and the Miaphysite religion, which is what #18 is meant to address. `KON_f` is
bound in 48, `HAU_f` in 38, `ALG_f` in 41. In the one Africa-only world that was read in full, `MAL_f` took 61
of 71 places and `ETH_f` was thin. So today Ethiopia's content is lost completely, Mali's survives as
advances for a player who forms it, and Kilwa cannot be reached at all. [V-EXEC]

## B. Is the list right?

By volume the player's three are ranks 3, 4 and 5 of the census, and the ranks 6 to 9 are not far behind.
By how much of it actually fires, the table adds a second view: every dynamic event is `fire_only_once`, so a
realm's yield in one campaign is bounded by its event count (34, 28, 9) and by the windows: 27 of Mali's 34
events are still open in 1400 and 22 in 1450, Ethiopia's 26 of 28 are open in 1450, Kilwa's 5 of 9. How
often a realm is played or met is [UNKNOWN] offline; no popularity data exists, and one comment is the only
request. By feasibility the order differs: Ethiopia is self-contained and big, Kilwa self-contained and
small, Mali needs its vassals' cities for a third of its events. The assessment:

| Tag | Volume | Fires | Feasibility | Place in the list |
|---|---|---|---|---|
| `ETH` | 41.7 KB, 28 events | 26 of 28 open after 1450 | High: own land, highland site, nothing else needed | Core |
| `ZAN` | 20.3 KB, 9 events | 5 of 9 open after 1450 | High: 21 tropical shore holdings, one dependent event; needs a shore | Core |
| `MAL` | 56.9 KB, 34 events | 22 of 34 open after 1450 | Medium: 10 events need vassal cities; 3 gold-mine modifiers do not travel | Core, with the limit stated |
| `KBO` Kanem | 19.6 KB, 9 events, 3 decisions, a disaster, 6 privileges | 4 of 9 open after 1450 | High: all place-bound events name its own land; 32 locations of arid flatland | Optional, first addition |
| `SON` Songhai | 18.2 KB, 10 events | 10 of 10 open after 1450 | Low alone: 4 events need Ghana and Bambara land, and its story is "independence from Mali" | Only as part of a Mali cluster |
| `TUN` Tunis | 15.4 KB, 5 events, 13 advances, 3 holy sites, formable | 0 of 5 (all close by 1450) | Medium: Mediterranean coast, holy sites and monuments are place-bound | Optional |
| `ZMW` Zimbabwe | 15.2 KB, 7 events, 3 unique buildings | 6 of 7 after 1450 | Low: 57 % of its content names places; the Great Enclosure family is place-bound | Not worth it |
| `TLE`, `BEN`, `ALG`, the rest | 7.6 KB and below | | | Not worth it |

Morocco and the Mamluks are the precedent and the benchmark; both are in the generator already. The tags the
brief asked about have the following to offer. Kongo: six advances behind a formable the generator already
binds in 48 of 51 worlds. Hausa states: formable only (no 1337 start script), bound in 38. Adal, Ajuran,
Makuria, Alodia, Mogadishu: nothing but a tag, a flag and a name. Zimbabwe/Mutapa: there is no Mutapa tag in
1.4.9; `ZMW` is a small, place-bound realm. Tlemcen and Tunis: Maghreb coast realms with real but small
content. [V-LOCAL] [V-EXEC]

**Curated list or general mechanism.** The census argues for a curated, table-driven list. Only 42 tags have any
tag-specific script, and 22 of those are stubs; a "keep any 1337 African tag" picker would offer 230 rows of
which 190 add nothing the player can feel, while every row costs a site profile, donor pairing, content
decisions and a place in the reservation order. The right shape is general in the code and curated in the
data: one table of realms (tag, capital, holdings from the 1337 start, site profile, what to do with the
subjects), shipped with three rows, to which a row can be added without new machinery. Songhai, Kanem and
Tunis are rows that could follow. I would not offer Songhai without Mali (its content depends on Mali's
vassal cities) and would not build Zimbabwe, Tlemcen, Benin, Algiers or any stub tag.

## C. Fit with the product

AGENTS.md promises genuine generated geography and societies while the Old World is preserved, and replaces
Africa only when the player switches it on. A real realm on generated land is an exception to that,
preceded twice by Morocco and Mamluks. Keep Morocco (default) and Keep Mamluks (default) put 86 and 68
connected generated holdings under the real tags with the real government, and the donor transplant (C554)
makes them the real societies instead of tribesmen: 1,812 k pops, 9 towns and a market for Morocco, 4,807 k
pops and a megalopolis Cairo for the Mamluks. What is the same: the land is generated, the realm's tag,
characters, pops, institutions and events are real, and everything around it is generated.

What differs is the reason. Morocco and the Mamluks are the only countries that own land in Africa and
outside it (C551), so they have to be kept or retired as a whole, and the Old World parts (four Iberian
holdings, 75 Asian ones) pin them to the map. Mali, Ethiopia and Kilwa have nothing outside Africa; nothing
in the Old World depends on them. Keeping them is a scenario decision about content, not continuity. A
player who wants the real realms already has the exact option, not generating Africa, which keeps the original
map and every society; the new option serves the player who wants a generated continent and these realms
in it. ADR 0012 is the opposite combination (vanilla map, generated societies) and shows that the generator
already mixes vanilla and generated provenance at continent scale when the player chooses it.

A faithful implementation stays vanilla-first. The realm is reserved at construction, before the African
societies claim land; its record is retained, not rebuilt; the tag stays defined with its 1337 entry, which
`verify_country_tags` checks; the content-decision table decides every consumer; failures are explicit
(`AfricanStartError` today when there are not N connected locations); there is no fallback to a smaller
realm and no repair after generation.

**Is the result coherent?** Roughly as coherent as Morocco is today, with realm-specific gaps:

- Ethiopia is the best case. Its 45 holdings are 100 % hills, plateau and mountains in vanilla (24, 14, 7),
  Miaphysite 72 % of its population, landlocked; the seed-17 generated Africa has 980 highland locations
  (56 % of its land) and 194 mountain ones. It would be a Christian highland enclave among generated
  neighbours, with its 13 buildings (five monasteries, itinerant court) and its real characters. It loses the
  Red Sea, the Nile and its Nubian and Egyptian neighbours; the events that name Cairo and Alexandria
  still point at the Mamluks' generated holdings.
- Kilwa needs a shore: all 21 holdings are tropical jungle and carry a harbour value in their vanilla
  location template (a proxy for a coast, since lake shores carry it too), and 8 of them are towns, one of
  which is set up as coastal. Seed 17 has 293 harbour-flagged land locations out of 1,760. Its monsoon partners (India, Arabia) exist as the Old World
  and the sea is regenerated; Sofala and Zimbabwe, which its trade events name, do not.
- Mali is the weakest of the three. Mali is a modest Mande heartland (21 tropical flat locations, 376 k
  pops) whose fame lies in vassal cities and gold. Without the cluster one third of its events cannot
  fire and the Bure gold fields are not carried. It would still bring 22 events that name no place, 12
  advances, two privileges, the Mansa Musa historical score and a disaster.
- Mixed provenance in the neighbourhood: generated peoples already take vanilla culture identities (the seed-17
  world gives `mandinka` to 39 pop entries and `songhai` to 35, and does not use `amhara`, `swahili_culture`
  or `kanembu_culture`), so a Mali transplant meets generated Mandinka and an Ethiopia transplant introduces a
  culture the world did not have. The Morocco and Mamluk transplants already write the vanilla culture
  ids of their donors (`moroccan`, `sanhaja`, `masmuda`, `lower_egyptian_culture`) into generated holdings;
  this is a coherence cost, not a data error. [V-EXEC]
- Dilution: seed 17's generated Africa has 1,760 land locations against 2,549 in vanilla. The reserved land of
  Morocco and the Mamluks (154) is 8.8 % of it; adding Mali, Ethiopia and Kilwa (87) makes 241, 13.7 %, of
  ground that is real-society rather than simulated. Realms keep their vanilla size, so they are larger in
  relation to a smaller continent. The largest ordinary generated state in that world is 44 locations;
  Ethiopia at 45 would be the largest. [V-EXEC] [V-LOCAL]

## D. Mechanisms

Existing machinery the options reuse, all read in the repository: `reserve_african_countries` and
`AfricanLand.holdings` (`eu5_africa_start`, `eu5_nw_export`), `_grant` of ownership before pruning,
`GeographicRemap.with_locations` for the capital, `_historical_region` which keeps reserved cells out of the
simulated history, `read_donors`, `pair_holdings` and `carry_society` (`eu5_held_society`; its caller `_held_society` already loops over a list of "sides", not over two countries), `retire_events` and `retire_modifiers`
(`eu5_events`, driven by `removed_tags`), `rebind_formables` (`eu5_content`) and the decision table
(`content_decisions`, checked by `content_check`). The reservation functions `reserve_morocco` and
`reserve_mamluks` are tag-specific; everything after them is not.

**D1. Reserved-territory transplant (Morocco-style), table-driven.**
*What it carries.* The realm's 1337 record stays, so its tag, government, ruler terms, dynasty, characters,
diplomacy and discovery template stay too (the setup pass binds birthplaces and homes to present locations and
trims optional kinship). N connected generated holdings are reserved before the societies; each takes a
donor of the realm's own 1337 land (pops by type, size, culture and religion; rank and town setup; market;
institutions; buildings the tag owns, except `monument_*`), capital to capital, coastal donors to shore
holdings, the rest by size to `potential`. The capital location is re-pointed with `with_locations`
(`niani`, `ankober`, `kilwa_kisiwani`). The cells stay outside the simulated history. Because the record is
written, the tag is defined, absent from `removed_tags`, and its dynamic events are not retired by the
existing rule. Subjects are dropped as Morocco's `TFL` is: their records vanish with their land.
*Placement.* Reuse `AfricanLand.holdings(origins, count, reserved)` with the realm's own vanilla holding
positions as origins and no border anchors; that already finds the connected component of at least `count`
passable locations nearest to where the realm lay, and fails explicitly otherwise. Add a site profile to
the table, measured on the realm's own vanilla ground and checked before accepting a component, plus the
`potential` weighting that #16 introduces for Morocco, so that Ethiopia is not put on flat savanna or Kilwa
inland. Vanilla profiles: Mali tropical, 17 of 21 flat, none coastal; Ethiopia 45 of 45 highland, climates
continental 16, hot semi-arid 13, tropical 8, oceanic 6; Kilwa tropical, jungle, 21 of 21 with a harbour value. Reservation
order Morocco, Mamluks, then realms, each excluding what is taken (`reserved=`), which is how Morocco already
has priority over the Mamluks. Because reservation must precede societies and `potential` is computed by the
societies' bootstrap, #16 is a prerequisite for a ground-aware rule. [V-LOCAL by reading]
*Subject policy.* Alone (no vassals) in the first release. The Mali cluster (Ghana, Songhai, Bambara,
Bambuk) is 89 locations in all and could be a later table row.
*Size.* About 10 to 14 working days for the three realms including the window; each further realm 1.5 to 3.
Files: `eu5_africa_start` (a `RealmStart` and `reserve_realm`), `eu5_nw_export` (the call, `held` and `sides`),
`eu5_held_society` (unchanged), `content_decisions` and `content_check` (verdicts for consumers of the three
realms' places), `eu5_content` (the formable of a kept realm stays rebound), `settings`, `app/worldcode`,
`gui/text`, `gui/controller`, `gui/view`, `desktop/src/components/NewWorldPanel.svelte`, ten
`locale/*/window.toml`, the CLI documents, `docs/generator-guide.md`, the player's guide and the continent plan.
Optional and small: carry the donor location's `modifier` to the paired generated location template
(Mali's gold, and the Mamluks' Nile-delta modifiers, which are lost today). [INFERRED]
*Settings, code, epoch.* A new key `africa.keep`, a sorted list of tags, omitted when empty. `RegionalSettings.document`
writes it only when non-empty and `_regional_settings` allows it, so every existing code and its bytes stay
(the allowed-key list is the only place an older generator would refuse it, with "Unknown africa settings").
The `continents` section already forces world-code format 1 (zlib JSON), so no `CHANGE_FIELDS` entry is
needed. No epoch change for default-off worlds; the option-on path gets its own golden seeds. ADR 0003: an
optional setting is MINOR.
*Tests.* Synthetic-land reservation and pairing tests in the style of `test_morocco` and `test_held_society`;
settings and world-code round-trips (`test_regional_settings`); decision-table and outcome checks on the
installed game (`test_content_inventory`, `test_eu5_content`); a default-off byte-equality test against the
existing golden. Real exports on the installed game, a handful of seeds.
*Determinism and speed.* A pure function of seed, settings and game files; ties broken by key as `holdings`
does; one parse of three setup files and a graph search over about 1,800 locations per realm, which is
negligible next to the export. [INFERRED from the Morocco and Mamluk code]
*Failure modes.* A continent too small or fragmented: explicit `AfricanStartError` as today (the window can
use its estimate to grey the box). Africa switched off: the box is hidden and the CLI rejects the key. Only
part of Africa generated: reservation is only against generated African land, so a smaller preset fails
explicitly rather than shrinking the realm. Keep Morocco and Keep Mamluks on: 87 further locations, disjoint
by `reserved=`; with `Independent Algeciras`, `Join Castile`, `Join Granada` or `Independent Damascus` their
land is simply free, so there is no coupling. Land bridges and the Iberia link are geometry and happen before.
A site profile that no component satisfies is a failure, not a downgrade.

**D2. Tag-only content without a realm.**
*What it is.* Stop retiring the dynamic events of a tag that can still exist: a tag that has a formable
(`MAL` and `ETH` are the ones with a body of events; `TUN` has 5, `ALG` 1, `MIR` and `DAH` none). The tag is formed in play and brings its
events whose windows are still open, 22 of 34 for Mali formed in 1450. Kilwa has no formable and so nothing
to attach to; a formable could not be invented without writing a new vanilla-shaped object, and "adopt a
generated state under the tag" is rejected below.
*Problems that make it larger than it looks.* (1) Order: `remap_scripts` retires events before
`carry_out` decides whether a formable is rebound or too thin, and the retirement set is also read by
`check_decisions`; the exemption needs the formable decision first. (2) Engine behaviour is [UNKNOWN] but bounded. A dynamic event of a removed, defined tag logs "unknown country"
(C94, C95: the Aztec events carry the removed Tenochtitlan tag, and seven Iroquois events carry only removed nation tags). A tag with no
country definition that is a formable target is vanilla practice with events: 18 such tags carry dynamic
events (`RUS` 69, `IRA` 50, `NED` 33 and others), and the American exporter already writes the 22 events
tagged with the undefined `IRO` into every world, because only defined tags are removed; later game sessions
show none of the C95 categories (C100). In the written files a removed `MAL` is the same kind of tag: no country
definition, a formable target, its flag, name and coat of arms untouched [INFERRED: the exporter retires only
events, modifiers and place pictures]. C175 left the tag that a mod defines first open; this is a different
case, and it is untested. A landless retained entry, as 303 vanilla tags have (C89, 1.4.2) and `ALG` has with
one dynamic event, would remove the doubt at the price of a record per tag.
(3) 5 of Mali's 34 events and 3 of
Ethiopia's 28 name characters of the 1337 start, which a retired record no longer has; they would need a
per-event rule ("a dynamic event survives when every character and place it names exists"), which is a wider
change than a tag test. (4) The place-bound events (12 of Mali's 34, 15 of Ethiopia's 28) still need
consumer verdicts. (5) For `ETH` it matters only after #18, since `ETH_f` is thin in 42 of 51 worlds.
*Size.* 3 to 4 days, no new setting, files `eu5_remap`, `eu5_nw_export` (`_campaign_scripts`),
`eu5_content`, `content_decisions`, tests, one report field. Output changes in every Africa world: a new
epoch 65 reference and a switch for the old behaviour (ADR 0013), PATCH-eligible because it adds no player
capability. No window text.
*Failure modes.* Formable neutralised: events for a tag nobody can hold. A log read is the check (below).

**D3. Hybrid.** D1 for the realms the player ticks, plus D2 as a separate small step for the tags that
keep a formable (so a Mali that was not ticked still has events if formed). They share the table and the
decisions but not the code path, so they can ship in either order. D1 delivers the request; D2 is a
supplement that matters mostly to `MAL` and, after #18, `ETH`.
*Variant rejected: adoption.* Give the freed tag to the best-fitting generated state (the identity matcher
already matches generated peoples to vanilla identities by a homeland vector and could rank candidates).
It needs no donors and no site rule, but it makes the tag's content false: the events name
`character:mal_musa_keita`, "the Mali Empire" and Mansa Musa's reign for a country with generated culture,
ruler and dynasty. It is also not what the player asked for ("keep"), and it would be the one place where
the generator hands a real identity to a generated one.

**D4. Do nothing and document.** Cost nil. The limit is already true and is not documented: the generated
Africa does not keep Mali, Ethiopia or Kilwa; keep the original Africa to play them. Known-limitations would
say so, and name the formed-`MAL` events loss. The risk is only the unmet request.

| | D1 transplant | D2 tag-only events | D3 hybrid | D4 nothing |
|---|---|---|---|---|
| Delivers Mali, Ethiopia, Kilwa at the start | Yes | No | Yes | No |
| Delivers events when the tag is formed | Yes, as the tag exists | Mali, Ethiopia | Yes | No |
| Effort | 10 to 14 days | 3 to 4 days | 14 to 18 days | 0.5 day |
| New setting and world code | `africa.keep`, MINOR | none | `africa.keep`, MINOR | none |
| Epoch | none for default-off codes | new (65), PATCH | as D1 plus new | none |
| Window and ten catalogues | one group, 2 strings in 11 languages | none | as D1 | none |
| Main risk | site quality, dilution, maintenance | engine tolerance [UNKNOWN] | both | the unmet request |

## E. Options for the player

**Smallest sensible version.** A group in the Africa block, below the Morocco and Mamluk choices and above
the land bridges: the label "African realms" with a hint line, and three check boxes named by the game's own
country names ("Mali", "Ethiopia", "Kilwa", read from the installation's localisation by the same route
as the names of cultures and religions in `app/gamenames.py`, so each language shows the game's word). The hint, one sentence:
"A kept realm keeps its real name, ruler, people and events on generated land." All three off by default.
Under it a single warning line appears when the preset is too small. Two new strings (label and hint) in
English plus the ten other languages; the realm names need no translation.

**Full version.** The same group becomes a list generated from the realm table (name, locations, one-line
site note such as "highlands" or "coast"), with the table's rows for Kanem, Songhai (shown only with Mali)
and Tunis if added later, and a "Reset" to none. Still a plain list of check boxes; no per-tag controls beyond
on or off. A realm's subjects are not offered separately.

**Interactions.** Independent of the four Morocco choices and the two Mamluk ones, except for land: with Keep
Morocco and Keep Mamluks the three realms reserve land after them, and the window's feasibility line counts
all of them. With Join Castile, Join Granada, Independent Algeciras or Independent Damascus their land is
free for generated societies. The land bridges (Asia, vanilla Asia, Iberia) and the sea route are geometry
and come first. Oceania and "Keep the real Americas" do not interact: the option lives under `continents.africa`
and is hidden when Africa is off.

**World code and release.** `continents.africa.keep = ["ETH","MAL","ZAN"]` (upper-case tags, sorted, omitted
when empty); no change to `CHANGE_FIELDS`, because any code with an Africa section is format 1 already.
An old generator that meets the key refuses the code with its unknown-setting message, and the header's
generator version says which release it came from. By ADR 0003 an optional setting is MINOR (1.4.0), which does
not fit the open 1.3.1 PATCH cycle; D2 alone would. The CLI JSON documents and the settings reference gain the key.

## F. Verification plan

**Offline, without the game.**

1. Synthetic fixtures: reservation on a synthetic `AfricanLand` (connectivity, `reserved=`, the profile
   failing explicitly), donor pairing for three realms against a synthetic 1337 text, capital remap,
   settings and world-code round trips, default-off byte equality with the existing synthetic golden.
2. Installed-game contract checks that need no export: the realm table against the 1337 setup (holdings
   count, donors present, capital in the holdings), `check_decisions` for every consumer of a kept realm's
   places, `verify_country_tags` for the retained records, a new validator that holdings are owned by
   the tag, connected, disjoint from other reservations and outside the regional history cells.
3. Real exports with the heavy lock, one at a time: each realm alone, all three, with Morocco and Mamluks on, with
   Oceania, with the real Americas, three seeds. Read from `report.json`: holdings, pops per holding against the
   donors' totals (the held-society check), towns, markets, buildings, events retired and kept, formables bound
   or thin, site-profile scores. The option-off world must reproduce the epoch reference.
4. D2 only: the retire set, the decision verdicts and that every kept dynamic event names only existing
   characters and places.
5. `docs/build_content_reference.py --check` and the localisation fingerprints for the new strings.

**Only the game can tell.** (a) Whether the engine logs "unknown country" or orphan-event errors for kept dynamic
events (D2) or for a retained landless tag; (b) whether the three realms appear with the right ruler,
characters and flags, and the start has no observer-mode stall; (c) that dynamic events fire: Mali's
`flavor_mal.1` is due in the first month, so starting as Mali and unpausing one month tests the path; Ethiopia and
Kilwa need the console to trigger an event [UNKNOWN: the syntax]; (d) whether a realm plays: income, levies
and the market of its transplant (as C554 found for tribesmen-only holdings). One test session of about fifteen
minutes after the three realms are installed in one world, with the logs inspected afterwards, establishes these. None of it is needed
before the code is written.

## G. Recommendation, phases and decisions

**Recommendation.** Build D1 for Ethiopia, Kilwa and Mali as one optional, default-off "African realms" setting,
table-driven so that more rows can follow, and do it after #16 (habitability at reservation time), which is
the real prerequisite, and preferably after #15 (dispersed Africa states) and #18 (`rebind_formable` and the
formable threshold), which touch the same export stage and formable binding, so that nothing is built twice. Do not build a general picker over the 1337 tags, do not give a freed tag to a
generated state, do not carry vassals in the first release, and do not build Zimbabwe, Tlemcen, Benin or any stub.
Keep D2 as a separate small PATCH-eligible follow-up for formed Mali and Ethiopia, to be decided after one
log check. If maintaining an extra tag option proves unjustified, D4 (document the limit and point to the original
Africa) is a sound alternative, and it costs half a day.

**Phases.**

| Phase | Work | Rough effort |
|---|---|---|
| 0 | Scope decisions below; #15, #16, #18 merged; read the realm table's donors | 0.5 day |
| 1 | `RealmStart`, `reserve_realm`, the table with three rows and profiles, site-profile validator, synthetic tests | 3 days |
| 2 | Generalise `_held_society` sides, grant, capital remap, history exclusion, subjects dropped, byte-equality of the default | 2 days |
| 3 | Decision rows and outcome checks for the consumers of the three realms; formable behaviour; optional modifier carrying; report fields | 2 to 3 days |
| 4 | Settings, world code, CLI, both windows, ten catalogues, guides and the continent plan | 2 days |
| 5 | Installed-game exports (seed matrix), reading reports, install candidate world, one short game test | 1 to 2 days |
| 6 (optional) | D2: retire exemption plus landless retained tags, epoch 65 gate | 3 to 4 days |

**Open design choices at study time (subsequently implemented for #1–6 under epoch 65):**

1. Build it at all, or document the limit (D4)? Recommended: build D1 for three realms, default off.
2. Which realms in the first release? Recommended: Ethiopia, Kilwa and Mali; Kanem as the first later row;
   Songhai only with Mali; nothing else.
3. Mali's vassals: alone (about 10 of 34 events inert) or the 89-location cluster? Recommended: alone.
4. Release and timing: MINOR 1.4.0 after #15, #16 and #18, not inside the 1.3.1 PATCH cycle. Recommended: yes.
5. Window: three fixed check boxes under "African realms", default off? Recommended: yes; a list only when a fourth row exists.
6. Accept the dilution (241 of about 1,760 locations real-realm ground with all five countries kept) and
   that realms keep their vanilla size on a smaller continent? Recommended: yes, stated in the guide.
7. D2: keep the events of formed `MAL` and `ETH` for worlds where the realm is not ticked? Recommended: yes,
   after a log check, in a PATCH, with the landless-tag variant.
8. One fifteen-minute verification session (start as Mali for one month, then Ethiopia and Kilwa) after the first installed
   candidate? Recommended: yes, batched with the next test session.

## What this study did not establish

- Engine behaviour of anything it proposes is [UNKNOWN]: dynamic events for a tag whose definition was
  removed but whose formable stays; a landless retained tag; a realm on generated land. No game was run.
- Whether the realm sites exist as connected components in a given world is only indicated: the seed-17
  generated land has 980 highland, 607 tropical and 293 harbour-flagged locations, which is necessary
  supply, not connectivity. `AfricanLand.holdings` answers that per world and fails explicitly.
- How often realms are played or met, and how many players want them: [UNKNOWN]; one comment exists.
- #15, #16 and #18 were not seen; formable counts above predate #18 and describe the last ten days of code.
- The generated-culture, dilution and neighbourhood remarks rest on one Africa-only world exported before the
  held-society transplant (2026-11-23); a Morocco and Mamluk world after it was read only for culture ids.
- The place and character counts use a regex census; the margin (objects naming two tags, scripted names built
  at run time) is not measured. The ranks do not depend on it: the gaps between ranks 3 to 5 and the rest are
  larger than the objects at the margin.

## Status of the build (2026-11-28)

Recommendation 1 and the engine side of recommendations 2, 3 and 6 are built: D1 for Ethiopia, Kilwa and
Mali, default off, as the `continents.africa.keep` setting (CLI, settings document and world code; epoch 65 or
later), Mali alone without its cluster. The mechanism and the exports that checked it are in the
[continent plan](../continent-generation-plan.md#african-realms-optional) ([V-EXEC], installed 1.4.9 data,
five worlds). The window side (decision 5) is built too: an African realms group in the Tauri and the
classic window, a check box for each realm under the game's own country name, and the group's two texts
in the ten catalogues. Not built: D2 (the events of a formed `MAL` or `ETH` where the realm is not
chosen, decision 7). Engine behaviour of a kept
realm on generated land stays [UNKNOWN]; no game was run. Two findings of the build: the setup pruning
read a seat written as `location:KEY` in the international organizations as no reference, so the
Ethiopian patriarchate's seat is now rebound with every other replaced place; and a kept realm's rural
settlements (Kilwa's merchant villages) needed the development, town and atlas stages to accept that rank.
The realm's place-bound events follow the position rule of the plan: a named place becomes the generated
location at its position, which is not one of the holdings the realm carries. Remapping a realm's own named
places onto its carried holdings is the open follow-up.
