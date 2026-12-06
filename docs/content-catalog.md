# Dynamic content catalogue

What RNW adds to a campaign: **12 story families (44 visible events and 96 choices),
13 families of formable countries, colonial naming traditions and 5 kinds of
exceptional resource places**. This catalogue describes implemented content, with
spoilers. The [complete reference](content-reference.md) lists every event title,
choice, effect, delay, AI weight, modifier and identifier. [V-EXEC C409]

All of this belongs to the generated world's mod. The hub carries the generator;
it adds no campaign content. Names, participants and territories depend on the
world, so there is no universal list of named RNW countries. A family may be absent
when a world has no suitable opportunity. [V-EXEC C193, C218, C409]

These are descriptions of what the generator writes. Offline checks and observed
gameplay are different evidence: the river pilot and formation hooks were seen in
part in EU5 1.4.4, while not every story path or natural start has been observed.
See [known limitations](known-limitations.md), [N3 experiment](../experiments/035-new-world-content-n3/README.md)
and [N4 experiment](../experiments/039-new-world-content-n4/README.md) for the
boundaries. [V-GAME C199–C211; UNKNOWN C214, C217, C220]

## Contents

- [When stories start](#when-stories-start)
- [Stories and their choices](#stories-and-their-choices)
- [Formable countries](#formable-countries)
- [Events of the recorded past](#events-of-the-recorded-past)
- [Colonial names](#colonial-names)
- [Exceptional places and starting societies](#exceptional-places-and-starting-societies)
- [Vanilla content](#vanilla-content)
- [Inspecting one particular world](#inspecting-one-particular-world)
- [Maintaining this catalogue](#maintaining-this-catalogue)

## When stories start

The first six families are assigned to suitable countries and places during
generation. A country receives at most two of these opportunities, with at most
one per family. A place claimed as a story centre is not reused as another claimed
centre; capitals can also serve as unclaimed anchors. The cap is a cap on assigned
opportunities, not a guarantee that both will happen. [V-EXEC C409]

Each opportunity has its own 45-year dynamic historical event window. Its initial
start year is drawn from **1340–1397**, with **2–5% monthly chance**; a conflicting
start year for the same country is moved forward. This separates the windows'
start years, rather than guaranteeing that two stories cannot fire in one year.
The country must still own the centre when the start event fires; the road story
also requires both endpoints. The exact window, country and location are in that
world's hidden start event. [V-EXEC C409]

The declining centre, confederation council and senior partner (1.2.0) are assigned
the same way, from the recorded history; the founding of a nation starts when a
nation of a colonial shore is formed, at its capital. [V-EXEC]

**Contact** and **Colony** instead find participants during play through the yearly
country pulse. Contact has a **4% yearly start chance** and **60-year cooldown**;
Colony has **6%** and **40 years**. Their conditions below must be met. These are
scripted start chances, not measured campaign frequencies. [V-EXEC C218, C409]

Each chain has four visible events: one opening offers three branches, each of
which leads to its own follow-up with two endings. You normally see two events,
not all four. Follow-ups arrive after a branch-specific delay of **24–84 months**.
Each visible event checks ownership of the centre again, and some require a
separate partner owner or ownership of the second location. Interrupted chains
have a hidden state cleanup scheduled **15 years** after starting. This clears
story variables; timed modifiers retain their own durations. [V-EXEC C409]

Gold rewards and costs use the game's scaled gold effect; a scale of `-3` is not
three gold. Paid choices are available only with **more than 100 gold**. Stability,
legitimacy and prestige likewise use vanilla symbolic scales. Modifier payloads
are copied from the installed game's sources at generation time, under RNW's own
names and texts; exact numerical bonuses therefore belong to that world's files
and in-game tooltips. [V-EXEC C193, C409]

## Stories and their choices

Every family below links to its full event and outcome tables. Conditions in the
first six rows select starting opportunities; they do not continuously assign
new ones after conquests. [V-EXEC C409]

| Story | Who can receive it | Opening choices and consequences |
|---|---|---|
| [River centre](content-reference.md#river_centre) — **The River Turns** | A state-owned centre on a river; at most 4 per world | Pay for embankments, then fund granaries or take the surplus; collect tolls and later face a flood, paying to clear it or accepting damage; entrust the banks to guilds, then confirm their charter or reclaim revenues at a political cost. |
| [Sacred centre](content-reference.md#sacred_centre) — **Pilgrims at the Gate** | A holy place whose owner shares its local religion; at most 4 | Endow the shrine, then build a great temple or recover income; tax offerings, then return part or face the priests; seat the high priest among the estates, then welcome or restrict the priesthood. The priesthood branch unlocks an estate privilege. |
| [Harvest and food supply](content-reference.md#harvest) — **A Thin Harvest** | A centre on hills, mountains or plateau, or among the most populous tenth of state-owned places; at most 3 | The opening reduces the centre's province food by the vanilla `-0.2` effect. Buy grain and later charter merchants or fund public granaries; ration village stores, then compensate the villages or refuse; clear new fields, then grant them to families or sell them. |
| [Route and market](content-reference.md#route_market) — **A Road Between Two Cities** | Two centres held by one state, joined by a route of 2–8 location steps over its own land; at most 3 | Fund a road, then maintain it or collect tolls; let merchants build it, then cap or defend their tolls; agree on village market days, then charter fairs or leave them local. Both endpoints must remain yours. |
| [Great alliance](content-reference.md#great_alliance) — **Envoys From the Next Valley** | Bordering states sharing a religion or the main culture of their capitals, neither the other's subject; at most 3 | Meet as equals, then deepen ties or keep the council limited; demand deference, then withdraw with gifts or stand firm; refuse, then reopen talks or maintain the refusal. Effects change opinions and timed country modifiers; the text about treaties does not itself create an alliance or marriage. |
| [Empire and periphery](content-reference.md#empire_periphery) — **The Far Provinces** | A state with subjects, paired with its most distant subject capital; at most 2 | Send governors, then rotate or retain them; grant a local charter, then extend or revoke the precedent; settle heartland families, then include old families or favour settlers. These choices apply modifiers and political effects; they do not move populations or directly annex subjects. |
| [Contact across the ocean](content-reference.md#contact) — **Strangers on the Shore** | During play: capital in America, native American culture, at least one port, a known country with an Old World capital, and not a colonial-nation subject | Welcome envoys and later grant a trading house or restrict inland trade; allow one port, then keep or ease restrictions; raise coastal levies, then demobilize or keep the watch. Port restrictions and trading houses are modifiers, not changes to port count or actual access rights. This is an encounter story, not a unique first-discovery detector. |
| [Colony becomes a country](content-reference.md#colony) — **A Colonial Assembly** | During play: a `colonial_nation` subject with its capital in America | Petition for council seats, then buy or reject them; assert a local identity, then favour colonial or old-country law; demand self-government, then prepare militia or negotiate autonomy. These are opinion, legitimacy, stability and modifier effects: the story does not automatically start a war, grant independence, change culture or form a federation. |
| [Declining centre](content-reference.md#declining_centre) — **The Sunset of X** (adapted from vanilla's Cahokia chain) | The seat of a realm the history divided, held by a state; at most 3 | Rebuild the old courts, then let the city lead again (*The Old Seat Leads Again*, the payload of `chk_new_golden_age`) or be content; or wall in its heart, then accept a ruin with a garrison or invite settlers into the empty quarters. |
| [Confederation council](content-reference.md#confederation_council) — **The Grand Council** (adapted from vanilla's Haudenosaunee chain) | The largest member of a confederation at the start, while it leads one; at most 2 | Let the council decide together, then seat a new delegation or not; or lead the council (the other members think worse of us), then send gifts to the angered chiefs or wait. |
| [Senior partner](content-reference.md#senior_partner) — **The Balance of the Alliance** (adapted from vanilla's Triple Alliance chain) | The strongest member of an alliance of three or more states, with its strongest ally as the junior partner; at most 2 | Take the first place among the allies, then share the tribute or refuse; or remain equals, then answer gifts with richer ones or with thanks. Effects are prestige, gold and mutual opinions. |
| [Founding of a nation](content-reference.md#nation_founding) — **Assembly of the Delegates** (adapted from vanilla's United States chain) | Started by the formation of a nation of a colonial shore, at its capital | Choose a republic or a crown (vanilla's `change_government_type`, unless it already is one); a republic then surveys the frontier with roads (`usa_postal_roads_expansion`) or leaves it to its peoples; a crown rewards the founders or the old families. |

The sacred story's **Great Temple** is a location modifier, not a new buildable
temple. **High Priesthood of the Shrine** is an available clergy privilege,
not an automatic grant: the branch opens its availability. Ending the story
normally retains that unlock; the restrictive ending removes it. The full
[sacred reference](content-reference.md#sacred_centre) identifies the source
payloads and every duration. [V-EXEC C409]

## Formable countries

These are generated political goals with names based on their seat, region or
continent, their own tags, colours and arms. They are offered through EU5's normal
formable-country mechanism. The families below form a ladder: a country can
only form a formable of a higher level than its own rank, so a duchy-level league
can grow into a kingdom-level union, a kingdom into the realm of its region, and an
empire into the empire of the continent. They are not seven fixed historical
countries. [V-EXEC C212, C218, C409; 1.2.0 development, history plan §22]

| Family | Territory chosen during generation | Ownership required | Level / rank | Founding modifier |
|---|---|---|---|---|
| **River-basin union** | 12–60 connected river locations; at least 3 centres and 2 states with capitals inside; up to 2 unions | 60% | 3 / Kingdom | **Markets of One River**, 10 years |
| **Highland confederation** | 10–24 connected hill, mountain or plateau locations; at least 34% mountains/plateau, 3 centres and 2 states with capitals inside; up to 2 | 60% | 2 / Duchy | **Compact of the Valleys**, 20 years |
| **Maritime league** | 8–18 coastal locations; connections may cross between ports sharing a sea zone; at least 3 centres and 2 states with capitals inside; up to 2 | 60%, plus **at least 3 ports** | 2 / Duchy | **Charter of the League**, 20 years |
| **Cultural commonwealth** | 12–60 connected locations of one culture group, using each location's main culture; at least 3 centres and 2 states with capitals inside; up to 2 | 50% | 3 / Kingdom | **One People**, 20 years |
| **Realm of a region** | A whole generated region; one for each region holding the capitals of at least 3 states and 4 centres, and for each region holding the seat of a lower formable | 40%, plus the region's **throne** | 4 / Empire | **Administration of the Realm**, 15 years |
| **Postcolonial federation** | 20–40 connected coastal locations, including sea-zone links; no minimum starting states or centres; up to 2 | 35%, plus **independence** or the lead of a colonial federation | 3 / Kingdom | **A Nation Founded**, 10 years |
| **Empire of the continent** (fantasy) | The whole continent of the realms, once it holds the realms of at least 2 regions; one per world | 50%, plus **hegemony** and **empire rank** | 5 / Empire | **A Crown Over the Continent**, 20 years |
| **Restoration** | The places a realm or union held at its height, when the history divided it and at least 2 of its heirs live on the map, over at least 6 inhabited places; the largest first, without overlap | 50% | 3 / Kingdom | **Heirs of the Old Realm**, 20 years |
| **Empire of the Two Shores** (fantasy) | The whole continent; one per world | 10%, plus land in Europe, Asia or Africa | 5 / Empire | **Voyagers to the Far Shore**, 20 years |
| **Crown of Two Worlds** | The whole continent; one per world | 10%, plus independence and land in Europe | 5 / Empire | **One Crown, Two Worlds**, 30 years |
| **Empire of the Two Oceans** (fantasy) | The whole continent, when its coasts open onto both the Atlantic and the Pacific; one per world | 15%, plus a port on each ocean's coast | 5 / Empire | **Mistress of Two Oceans**, 30 years |
| **Great League** | The land of a confederation of at least 3 states at the start; one per such confederation | 60% | 3 / Kingdom | **Peoples of the Great Law**, 20 years |
| **Realm of Two Peoples** | The whole continent; one per world | 15% | 4 / Empire | **Two Peoples, One Realm**, 30 years |

**Who may form them.** Any country whose capital lies in the territory and who
holds enough of it may form a union, confederation, league or realm: the conqueror
of a river basin can form its union. The game's own `capital_required` and
`potential_requires_own` rules keep the list to holders of the territory. The
cultural commonwealth is offered to its claimants, up to 8 starting states with
capitals inside, and to any country of the people's culture group
(`culture ?= { has_culture_group = culture_group:<basis> }`). The cultural
commonwealth chooses the narrowest available vanilla culture group with enough
main-culture locations; a scattered minority does not establish a territory. The
federation is the nation of a colonial shore. It is offered to settlers or to a
Christian people (`OR = { culture ?= { is_culture_native_american = no }
religion.group = religion_group:christian }`, as vanilla's `MEX_f` admits a
Christian native people), and asks for independence or the lead of a vanilla
`colonial_federation` (the organization colonies found during the colonial
revolution). It does not require completion of the Colony story. The empire is
offered to a country whose capital is on its continent. [V-EXEC]

**A nation's name.** The federation is named after the generated region of its
seat (a second federation in the same region keeps its seat's name). On founding,
a country of Spanish, Portuguese, English, French or Dutch tradition, tested as the
colonial names test an overlord, renames itself with `change_country_name`:
*United Provinces*, *United Captaincies*, *United Colonies*, *Free State* or
*Generality of X*, written in every official language. Like the formables' own keys, the
missions and the second names, these keys are handed out by the world's key space, which
knows every hash the engine and the mod's static texts already take. [V-EXEC; that the engine
accepts a generated key in `change_country_name`, as it accepts vanilla tags, is
[INFERRED] and not yet observed]

**Beyond the ladder.** Five goals stand outside it (1.2.0). The *Empire of the Two
Shores* is offered to a native American country with its capital on the continent
that also holds land in Europe, Asia or Africa; the *Crown of Two Worlds* to a
country of settlers whose court has moved to the continent while it still holds land
in Europe, as Portugal's court moved to Rio in 1808; the *Empire of the Two Oceans*
to a holder of a port on each ocean's coast; the *Great
League* to the leader of a confederation, over its members' land, as vanilla's
`IRO_f` is the Haudenosaunee's; the *Realm of Two Peoples* to a Christian native
country or a country of settlers that accepts a native culture, as vanilla's `MEX_f`
admits both. The two shores and the two oceans are `rule = fantasy`; the others are
plausible. A coast's ocean is the open ocean its waters reach first: the coastal seas of the
Americas belong to the American continent in the game's hierarchy, so the generator
searches over sea contacts from the zones of the open Atlantic and Pacific and writes
each ocean's coastal places as a scripted geography of the formable. They are named by
static texts in every official language; the great
league after its leader's seat. They give no cores and open no reform, and the AI
does not pursue the four that cover the whole continent. [V-EXEC; outcomes in play not
observed]

**Restorations.** A restoration is offered only to the heirs of the fallen realm,
the living countries on the map descended from it, also through later unions, by
any tag they had (`has_or_had_tag`). It takes the predecessor's name as the
chronicle writes it, its seat's (*Restored Tlacoyan*, *Возрождённое Тлакоянское
царство*). The realm's height is replayed from the history's recorded transfers,
which must lead to the holdings of 1337. When one heir restores it, every other heir
receives **The Old Realm Restored** (`rnw_restoration.<n>`): recognize the restored
crown (a small loss of prestige, good relations both ways) or deny it (a small gain
of prestige, a rivalry and a refused claim both ways). A fallen realm with one heir
left, an heir of a kingdom's rank or above, too little inhabited land or land a larger
restoration already holds gets none; the export report lists each with its reason.
[V-EXEC; the event's effects are vanilla effects whose result in play is not yet
observed]

**The AI's goals.** Each formable of level 3 and above that the default game rule
shows (every family but the duchy-level league and confederation and the fantasy
empire) is also a goal of the AI. A country that could form it, its capital in the
territory, five years at peace and not isolationist, considers every neighbour
holding land of the territory as a target, scored as half of vanilla's
`attack_neighbors`, and weighs every holder of that land half again as high
(`ai_scripted_expansion_target` and `ai_scripted_expansion_score`,
`rnw_goal_<formable>`). Unions, commonwealths, federations and restorations are
pursued from the second age (1342), realms from the age of discovery (1437). How
far the AI pursues them over a campaign is not observed. [V-EXEC; UNKNOWN in play]

**Road to X.** Each formable smaller than the continent is also a mission (vanilla's
`common/missions`, modelled on `generic_conquer_province`), visible to a country that
could form it with its capital in the territory: hold the seat (a realm's throne),
then half of the places the formation asks for, then proclaim it. Someone else
proclaiming it aborts the mission. The rewards are a little prestige and stability.
How often the game draws it among its own missions is not observed. [V-EXEC]

**A name for the new state.** When a union, confederation, league, commonwealth,
realm or restoration is founded, its founder chooses once (**A Name for the New
State**, `rnw_naming.<n>`) between its name and the other one the world offers: a
seat-named formable the name of its seat's region, a realm the name of its throne.
The second name is set with `change_country_name` and `change_country_adjective`.
RNW raises ranks at formation, so this is also the choice at a new rank; a rank
reached otherwise keeps the game's own titles. [V-EXEC; that the engine accepts a
generated key there is INFERRED]

**The throne.** A realm's throne is the most populous centre that a state holds
in its region at the start; the founder must own it, as vanilla's `AZT_f` requires
Tenochtitlan. The realm is named after its region's generated name, the empire
after the continent's own text in the game's language ("America"), as vanilla's
`EUR_f` is "Europa". [V-EXEC]

**Reforms.** Founding any family but the empire opens a government reform of its
own (`unlock_government_reform_effect`), the `country_modifier` of a vanilla reform
copied under RNW's name and text: *Charter of the River Markets*
(`son_trans_saharan_trade`), *Council of the Valleys* (`iro_council_of_the_fifty`),
*Council of the Ports* (`signoria_of_venice`), *Law of One People*
(`iro_reforged_law_of_peace`), *Provinces of the Realm* (`subah_organization_reform`),
*Articles of the Nation* (`constitutional_state`) and *Law of the Restored Crown*
(`dan_the_kings_law`). The two Haudenosaunee reforms are otherwise unreachable in a
generated world. The founder still adopts the reform in its government. [V-EXEC;
adoption in play not observed]

**Cores.** Founding any family but the empire gives the founder a core on every
location of its territory that another country holds, under one tooltip line. The
game's own `cb_conquer_province` ("Claims on Province", `casus_belli/conquest.txt`)
is created against a country holding a location that is the attacker's core, so
the rest of the territory becomes a goal of war. The game's concept text says that
cores gained through effects disappear after 100 years
(`SCRIPTED_CORE_DURATION_YEARS`) on land without the right culture. [V-LOCAL EU5
1.4.7 / 26377361; the engine behaviour after a formation is not yet observed]

Every family writes `capital_required = yes`, the territory (`locations`, or
`regions` for a realm and `continents` for the empire), the ownership fraction and
its game rule. The empire is `rule = fantasy`: it appears only when the player
allows fantasy formables in the game rules; the others are `rule = plausible`,
which the game allows by default. The founding effect raises country rank only if
it is below the family's rank. Territory size and starting-state counts above are
generation rules, not additional conquests the player must perform. [V-EXEC]

"Centre" usually means a city/town or a place at or above the 75th population
percentile among state-owned places. The highland and maritime families use the
50th percentile to allow opportunities in less urban terrain. Targets of the
same family do not overlap; different families can overlap. Families need not
reach their maximum counts. See the [reference](content-reference.md#formable-countries)
for keys and founding-modifier sources. [V-EXEC C409]

## Events of the recorded past

The history's memories reach the game as named opinions, which fade within decades.
Each country may also recall its strongest memory once, in a window of its own
(1338–1417, 2–4% a month, vanilla's `dynamic_historical_event`), and each heir of a
restoration recalls the realm its people shared. Each event names its cause, a
recorded history event, in the export report's `text_stats.stories.memories`.
[V-EXEC; history plan §22, N9]

| Event | Memory | Condition when it fires | Choices |
|---|---|---|---|
| **The Loss of X** | A grievance with a place, from a conflict or a breakaway | The other country exists and still holds the place | A core on the place, so the game's *Claims on Province* opens; or a small gain of stability |
| **The Old Pact** | Trust from a defence pact or a protection agreement | The other country exists | Good relations both ways; or a small gain of prestige |
| **Kin Across the Border** | Trust or affinity from a migration, with its place | The other country exists | Good relations both ways; or a small gain of stability |
| **Pilgrims to X** | Trust or affinity from an agreement of sacred access, at its shrine | The other country exists and still holds the shrine | Good relations both ways; or a core on the shrine with a refused claim both ways |
| **The Memory of the Old Realm** | An heir of a fallen realm with a restoration | The restoration does not exist yet | A small gain of prestige; or a small gain of stability |

The effects are vanilla effects and values (`add_core`, `add_opinion` with
`opinion_good_relations` and `opinion_refused_claim`, `add_prestige`, `add_stability`).
Candidate B's world has 122 such events: 61 lost lands, 25 kin, 18 old pacts, 11 heirs
and 7 shrines. [V-EXEC; outcomes in play not observed]

## Colonial names

RNW writes one naming entry per generated land region and tradition:
**Spanish, Portuguese, English, French and Dutch**. The first four test the
overlord's cultural language; Dutch tests an accepted or primary culture in the
Netherlandish group. The colony's capital must be in the corresponding region.
The name combines the tradition's word for “new” with that region's generated
name, localized for the game's languages. There is no fixed New Spain or New York
slot on random land. [V-EXEC C218, C409]

These are scripted naming rules, not additional starting countries or formables.
Applying a scripted name to a country created by a console effect was not
established in the earlier game test; the written entries alone do not prove that
every way of creating a colonial country uses them. [V-GAME C207, C210; UNKNOWN C220]

## Exceptional places and starting societies

The resource layer can place a **Great Silver Lode**, **Rich Silver Vein**,
**Silver Seam**, **Mercury Lode** and **Rich Fishing Grounds**. Each type appears
at most once, only on the matching resource, with no two sharing a location.
Relief is an ordered preference, not an absolute mountain requirement; the
fishery requires a coast. A world without suitable candidates omits that type.
These are starting location modifiers, not event chains or decisions. Their
locations follow the resources seed, so rerolling peoples does not move them.
[V-EXEC C409; sources in the [reference](content-reference.md#exceptional-places)]

Starting **great empires, sea leagues, highland confederations, fractured realms
and sacred centres** are described in [Native societies](natives.md#more-varied-societies-r7d-societies)
and [Technology and empires](archive/r7-technology-and-empires.md). They are starting
political arrangements, distinct from the similarly named formable and story
families. Their presence does not itself promise a story or a formation goal;
content eligibility is evaluated separately. [V-EXEC C251–C253, C409]

## Vanilla content

Generic vanilla systems remain the source of colonization, diseases, Columbian
exchange, colonial revolution, religion, government and technology. RNW retires
or closes historical American chains whose actors no longer exist, reuses
suitable payloads in its original stories and can rebind selected historical
formables to the generated places where their `potential` culture and religion
conditions hold (from epoch 65, honoring conjunctions of culture and religion,
neutralizing a formable explicitly only below `max(3, min(vanilla_size // 3, 6))`
inhabited places, and scaling area/region location-count thresholds in reused
decisions such as `maghreb_masters_of_the_sahara` to the generated area's
size). This catalogue counts RNW's original
families, not every retained or remapped vanilla event. The authoritative
object-by-object policy and implementation status are in the
[content plan](content-plan.md#one-decision-for-every-vanilla-consumer),
[decision table](../src/rnw/content_decisions.py) and
[audit](research/n0-n4-audit.md). [V-EXEC C222–C223, C409]

## Inspecting one particular world

The catalogue describes families. To find a particular world's actual countries,
targets and starts, use its own generated files. **These files reveal hidden
geography and future opportunities.** Paths below are relative to the world mod
except for the export report. [V-EXEC C409]

| What to find | Where |
|---|---|
| Names, tags, family, target size and eligible tags of the generated formables | Export bundle `report.json` → `text_stats.stories.formations` |
| Family counts, missing-family reasons, pulse families and opportunity-to-start-event mapping | Export bundle `report.json` → `text_stats.stories`: `opportunities`, `absences`, `pulses`, `starts` |
| A start's country, centre, optional partner, year window and monthly chance | `in_game/events/rnw_story.txt`; start IDs are assigned per world, so do not assume `rnw_story.1001` always means the same family |
| Actual target locations, potential and extra formation conditions | `in_game/common/formable_countries/rnw_formations.txt`; territories in `in_game/common/scripted_geography/rnw_formations.txt` |
| The missions on the road to each formable | `in_game/common/missions/rnw_roads.txt` |
| The AI's goals | `in_game/common/ai_scripted_expansion_target/rnw_formations.txt`, `in_game/common/ai_scripted_expansion_score/rnw_formations.txt` |
| The other heirs' answer to a restoration | `in_game/events/rnw_restoration.txt` |
| Events of the recorded past and their causes | `in_game/events/rnw_memory.txt`; export bundle `report.json` → `text_stats.stories.memories` |
| Visible story events, hidden cleanup and pulse starts | `in_game/events/rnw_river.txt`, `rnw_sacred.txt`, `rnw_harvest.txt`, `rnw_route.txt`, `rnw_alliance.txt`, `rnw_empire.txt`, `rnw_contact.txt`, `rnw_colony.txt`; bearer-bound families without opportunities are omitted |
| Numeric story/founding bonuses and clergy privilege | `main_menu/common/static_modifiers/rnw_story_modifiers.txt`; `in_game/common/estate_privileges/rnw_story.txt` when present |
| Colonial naming rules | `in_game/common/scripted_country_names/rnw_colonial_names.txt` |
| Numeric exceptional-resource bonuses | `main_menu/common/static_modifiers/rnw_exceptional_places.txt` |
| Translated event texts and formed-country names | `main_menu/localization/<language>/rnw_story_l_<language>.yml` |

The export report belongs to the generation bundle and need not be copied into
the installed mod. The installed scripts above remain the record of what that
world carries. Updating the generator does not change an existing world's
campaign scripts. [V-EXEC C409]

## Maintaining this catalogue

The readable explanations here are maintained alongside the content definitions.
The complete reference is generated directly from `STORIES`, formation `SPECS`
and `RULES`, and exceptional-place `SPECS`, using only original project content
and vanilla source identifiers. No game installation is needed. [V-EXEC C409]

```sh
uv run python docs/build_content_reference.py
uv run python docs/build_content_reference.py --check
```

`tests/test_content_catalog.py` checks that the committed reference matches the
definitions; adding an unsupported effect also fails until it has a readable
explanation. When changing eligibility, timing or exporter paths, update this
catalogue too. See the [content plan](content-plan.md) for design history and the
[claims ledger](research/claims-ledger.md) for evidence; neither replaces the
current player catalogue.
