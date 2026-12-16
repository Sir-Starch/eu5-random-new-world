# Optional continent generation

Player-facing scope was finalized on 2026-11-18 with a four-minute target for the
combined configuration on reference development hardware following the prototype timing
on 2026-11-19. The
[geography prototype](../experiments/071-continent-geography/README.md)
records the initial timing cases, coastal calibration, the shared biome and
regional resource trial, and the installed 1337 data audit.

## What the player chooses

- America, Africa and Oceania each have a switch. Only America is enabled by
  default. Any nonempty combination makes one world and installs as one mod.
  The window disables generation when every switch is off.
- An enabled continent uses its own default preset immediately. The
  starting defaults are Continents for America, Supercontinent for Africa and
  Archipelago for Oceania. Each continent has its own preset and applicable
  land, society and resource controls, and the same six quick questions that America's
  block asks (land, peoples, states, extraordinary peoples, turbulence, gold and silver),
  answered from the continent's own type. The Wall is exclusive to America.
  Omerika, the land editor and the option to keep the real Americas retain
  their American scope. With the latter option, American geography is fixed
  and its societies are generated alongside any other selected continent.
- The Tauri and classic windows display the same settings through the common
  controller. A continent's land, society and resource settings are resolved
  against its own preset. A world code and a portable world file carry the
  enabled continents and their settings. Old codes and epochs remain readable.
- An America-only request uses the current generation behavior, including
  possible relocation of some vanilla Pacific islands. With all three
  enabled, outlying islets of regenerated continents belong to their
  surrounding canvas. The replacement geography covers their old sites.
  The open-Atlantic islands follow the rule below. Other retained open-ocean
  islands use the existing placement rules. Coastlines can change in a shared border area when
  the continents selected for generation change.

## Geography and the starting map

Africa covers the game's `africa` continent, including Egypt, Sinai and the
Atlantic islands it assigns to Africa. Its canvas also owns the Red Sea and
the Gulf of Aden waters in `red_sea_area` and `arabian_area`, so the generated coast
can reach the retained mainland along Arabia. Named closed waters, toll endpoints
and required naval anchors remain outside the claim.

**Require a land connection to Asia** guarantees a passable approach. The seed
can choose the original land interface or a landing along the Arabian coast.
With the requirement off, the seed may leave the continents separated by water.
**Require a connection at the original land border** guarantees a passable
connection at that interface and lets the seed attempt a second landing farther
along the Arabian shore. In settings these are `require_asia_connection` and
`require_vanilla_asia_connection`. Both default to on with **Keep Mamluks**. The
Sultanate of Damascus defaults to the optional mode.

**The land forms against the shore it must join** (epoch 65, `NATURAL_LINKS`). A required link
(the original border, Iberia, or the Arabian shore when it is required without the original
border) is no longer made by a bridge across the sea from land that lies wherever the noise put it:
that was a worm of up to 57 locations, or a straight ridge, in every world type measured (noise
presets and the Fantasy continent, seeds 1000, 1007, 1014, 1021). Instead the
shore *pulls* the land at construction. For a noise continent with only an Asian connection,
`newworld._Pull` lifts density over `SITE_REACH_FEATURES` land scales and relaxes the coast
ramp near the required land border. Iberian approaches and worlds with a Fantasy shape use the
coast construction described below. The Fantasy continent's mask
(`fantasy_shape.fit` with `sites`) cannot be pulled, so it is moved: its largest part's pixels
are tried at up to `TOUCH_POINTS` places of the first shore (the centres are those that stand a
pixel of the land, `ANCHOR_DEPTH` inside its coast, on the shore), the land may reach the retained
coast within `CONTACT_LOCATIONS` locations of a shore (a block there need not keep its coast margin),
and the largest size at which some such place fits is taken, the one nearest the other required
shores then the middle of the open canvas. A mask that cannot meet its shore at any size is laid
where it fits and a bridge reaches the shore as before. The price is size: a mask pressed to a
corner of the canvas is about two thirds to the whole of the size it has in the middle (six seeds), and a land the
shore's coast is concave to (Sinai) loses the most. The land bridge stays as the guarantee, and in
the worlds measured (seeds 1000, 1007, 1014, 1021; the four noise presets and the Fantasy
continent, each joining Asia, Iberia or both; every bridge counted, of a required link or a
landing the seed made) 83 of 88 in the noise presets are no length at all (the others 0.4, 0.6 and
1.2 three times), and 10 of 19 in the Fantasy continent (the others 0.7, 1.0, 2.0 twice, 2.3, 2.4,
6.2, 8.5 and 11.9: the longest are the mask that fits nowhere against its shore). The links the seed may make or not (the Arabian landing beside the original
border, a strait's landing) are made only where the continent lies within `OPTIONAL_LINK_LOCATIONS`
locations of the shore, in every Africa of epoch 65 (so a world that must join neither changes too,
its far landings dropped, 1376 px and more in the worlds measured): farther, they were the longest
worms, and the continent stays separated by sea, as the option "Require a land connection to
Asia" being off allows.

**No slits of sea between the land and the shore it joins** (epoch 65). A generated coast is
ragged and the retained shore is straight, so pressing one against the other left slits and
pockets of sea a few pixels wide, no sea and no way to a location. `newworld._weld` makes land of
the water within `2 * WELD_REACH_PX` pixels of both the land and the retained land that no disc of
`WELD_REACH_PX` (6) pixels fits in: the closing of the land and the retained land together, kept
off the coast margin as the land is. A gulf, a strait or a lake is wider and stays (the sweep on
Fantasy seed 1007: 97 px added at 4 pixels, 217 at 6, 2 477 at 16 and bays of over 2 000 px at
28, which is why the reach is not half a location). It is applied after the first coasts and
after each strait of a noise land (`_natural_land`), to a drawn mask (`_land_from_mask`), and after
the bridges and landings (`finished_land`). The zone the shore pulls the land from ends where the
coast ramp has risen to its strength, not at the margin's edge (`_coasts`): the hard edge made
one-pixel seas that a strait could not remove, so the strait was cut again, up to `MAX_STRAITS`
times (Africa's noise land took 31 s instead of 8 s). On the finished Fantasy world of seed 1007
(Africa, America and Oceania) the weld differs from the code before it by 565 px of 4.1 million of
sea, in 29 places along the Arabian shore, the largest 346 px (finished `locations.png` of both
worlds). The strips of sea a map view showed at that border were not in the world: the viewer drew
kept land at the picture's eighth of the map (`app.surroundings.kept_land`).

A bridge starts at a seeded site and reaches the main generated land by routing
over a noisy landscape (`land_bridge.py`). Waypoints bend its axis, and its
width and irregular edges vary with the seed. A candidate must connect both
shores and retain navigable access for sea pockets around retained terrain.
An enclosed basin can have a retained land shore, as when bridges close off
part of the Red Sea. Its inland classification uses the actual contacts with
retained water.
The final adjacency checks require a direct border between passable locations
and check the original interface separately when it is required.
Nearby European shores can admit a separate approach with a short navigable
strait, built the same way at a smaller scale. Only a crossing validated
against the pixels on both shores and the
single sea zone between them enters the game map. Local river routing treats
retained terrain as a closed boundary. The generated land approaches the
installed relief before drainage and the painted detail fades to the same
heights at the junction. The retained height is carried in as averages of the
retained ground over wider reaches the farther the pixel lies from the seam,
not as the nearest shore pixel's height (which left streaks and straight steps
where two such pixels' reaches met), and the conditioning gives way to the
generated coast away from the seam. Retained ground that the generated sea has
cut through high land (water whose installed height is above the coast's, never
an installed coast or sea) rises over the new shoreline only as steeply as the
steep installed coasts do (the cap follows the installed coasts' 90th percentile,
`RIM_BASE` at the first pixel and `RIM_SLOPE` for each after it; what is above it
saturates to at most `RIM_MARGIN` over it), so the cut is no wall. The cap is
applied to the retained heights before they are carried into the generated side,
so both sides of the seam agree, and the target, its weight and the cap reach
the decals by interpolation (two samples a location pixel), not as repeated
whole pixels, so no pixel grid shows where the height slopes.
Retained climate and vegetation supply a joint vote that weakens inland (from
epoch 65, `HABITABLE_AFRICAN_HOLDINGS`, Africa's Iberian-strait and
Sinai–Delta contact shores anchor their inland vote on Mediterranean grassland
donors before regional smoothing so restored starts do not land solely on
desert). Both sides of a dry junction blend into the same smooth height surface at decal
resolution and fade back into their terrain within 64 location pixels. Close
to the junction, ordinary ground variations replace the former beach and the
line of biome-border materials. The location raster and retained location
definitions keep their existing values.

**Allow a land connection to Iberia (no strait)** lets Africa join the Iberian mainland. In
epoch 64 the bridge lands at the Strait of Gibraltar. In epoch 65 the seed selects a stretch of
mainland coast within reach of the African canvas. The planner claims a local stretch of
navigable water if the canvas stops short of the chosen shore. A claim must keep water
contacts between sea zones that both remain on the map. The bridge can land on the Atlantic
or Mediterranean side, with a retained water margin around other coasts and offshore islands.
The Mediterranean can lose its outlet when the geography closes it. Sea routing still protects
its retained ports, and the world can open a sea lane elsewhere if the player requires a route
around the world. The mode is `off`, `allowed` (35% of seeds), or `required`.
The export checks for a passable land contact with Iberia (`africa_iberia_land_contacts`).

**Require strait crossing to Iberia** (`iberia_connection = "strait"`) uses the same candidate
coast and keeps a strip of water between the two landings. The exporter writes an army
crossing to a passable Iberian location and verifies navigation between the Mediterranean
and the Atlantic.

**Coast construction at required contacts.** An Iberian approach raises a local, rounded
density field near the selected landing. The original Asian border uses the same local
lift when it is required in the same world. The seeded coast ramp stays active around them.
Approaches widen toward the mainland and use the coast margin farther from the landing.
The roughened ridge keeps its width near the centre, with one continuous coast profile along
the entire approach.
Pending epoch 67 fades in a minimum coast penalty in narrow parts of the generation area.
The previous hard switch could lower the penalty outside the opening and let the raised land
beside a required connection trace the opening's straight edge. [V-EXEC] On EU5 1.4.10
(Steam build 27086590), the reported seed 10497468550358817786 (Continents Africa with a
required Iberian strait, alongside generated America and Oceania) produced a 247-pixel
straight shore south of Sardinia in 1.4.1. In the exported epoch-67 location raster that
stretch is water. The crossing at Marbella keeps both endpoint coordinates.

For a continent with required approaches and **Fantasy shape**, use a model mask with room
inside its own frame and fit it inside the domain's coast margin, with space to meet the
required shores. A free fit can hold a larger outline when docking at the shore would
shrink it substantially. If the nominal land share is too large for the fitted outline,
strong Fantasy shape lowers the budget toward the area that supports the outline. Extra
land grows along the shape's coast over a broader density gradient. Sea padding keeps that
gradient continuous across the original frame of the mask. The first and last stages of
generation use the same geography and landing plan, with the sketch using the model draft.
Fitting a strong shape can reduce the land budget as well as redistribute it. The reduction
is at most half the nominal budget, weighted by the square of the shape strength.

[V-EXEC] On EU5 1.4.10 (27086590), the six reported combined-world sketches with 91.6% Fantasy
shape and both dry links landed at different locations on the Atlantic and Mediterranean sides,
including Cádiz, Alicante and Cartagena. The fitted land outlines yielded about 36–41% dry
land in the African canvases at a nominal setting of 60%. Across the generated African
shorelines, the longest unbroken horizontal or vertical shore in each sketch fell from
246–261 to 49–99 map pixels. In a separate pair of sketches with 80.1% Fantasy shape and a
required strait, the crossings reached the coast near Adra and the coast near Lagos.

With all three continents enabled, Eurasia and Greenland form a fourth
canvas with their installed coastal and inland seas. It also keeps the open
water that its shores enclose: a block of sea belongs to it when Eurasian
land lies on both sides along some line within about 1,100 pixels, no
generated continent's land is in the way, and Eurasian land is nearer than any
generated continent's. Whole installed locations that are mostly enclosed and
that join the retained map keep their water, so the Bay of Bengal, the South
China Sea and the passage between Greenland and Britain stay vanilla. The
open Indian and Atlantic oceans remain available to the three generated
canvases. Africa retains its share of the Mediterranean and may approach
Iberia and western Asia. The
African mainland's northern latitude sets a limit for both its generated
land and its claim on open water, so no African canvas lies beside northern
Europe. Water that Africa would have claimed beyond that limit stays
retained, whole locations at a time, so the Celtic Sea and the Bay of Biscay
remain European. With fewer continents, the same two rules apply to the
African and Oceanian claims: water that retained shores enclose and water
beyond Africa's limit stays vanilla.
The three generated regions share borders across the Pacific, Atlantic and
Indian oceans. Their coasts and intervening deep water form during generation.
When both America and Africa are generated, the map planner releases the small
island sites that the game files under the open Atlantic. The surrounding
canvas can generate across them, including in the land editor. A site beyond
the canvases joins the sea location around it, with underwater terrain and
river background. The Atlantic islands filed under a continent belong to
that continent's ordinary footprint. References to retired island keys use the
nearest generated location with the same access role, measured from the old
site. The content decisions still apply to historical events tied to specific
places.
The sea plan checks the common borders for deep water and keeps small residual
pieces with adjacent navigable water. **Keep a sea route around the world**
(default on for regional worlds, omitted for The Wall) is a step of the
generation (`rnw.circuit`, `eu5_nw_export._open_sea_route`): once the continents
are composed it looks for a route of passable water that winds round the map's
wrap, with the locations that straddle the wrap counted as two pieces. If there
is one nothing changes. If not, the cheapest generated location that closes a
route is turned into sea (a wasteland costs its pixels, land four times as
much; the land link to Asia and the Wall's barrier stay) and the drainage plan
of its continent lets the rivers that ran into it end there. After the sea
zones are planned the route is checked again on the finished water and the
export fails without one. An earlier version reserved a southern strip of the
map for it (1.3.0 development, 2026-11-20); that workaround was rejected on
2026-11-23.

Oceania covers the game's `oceania` continent, including Australia, New Zealand,
New Guinea and Hawaii. Indonesia stays vanilla. Preserve the distinction between
a continent's land footprint and the waters filed under its hierarchy by the
game. The common ocean planner assigns the latter according to the final coasts
and connections. Pacific location identities remain continuous across the wrap.
From epoch 64, a retained Oceanian group displaced by an expanded American
canvas moves as a unit to the closest eligible open water west of its old
position or on the same meridian. The placement still weights latitude and
checks the full group and its margins. When only America and Oceania are
generated, new outlying groups use unoccupied water within Oceania's own claim
and must still be attached to its shelf after protection of retained waters.

**The Mediterranean.** With a generated Africa, the sea hierarchy first extends the
Mediterranean areas listed in the installed game's scripted geography. Overlap with
the original waters distinguishes the Mediterranean from its neighbours at their
mouths. Where former land is underwater, the shortest path through the finished sea
decides which shore's water reaches it. Each extension connects to retained water
of its own area. A pocket whose only outlets reach new cells of the basin joins
the area's water with which it shares the most borders, even where it overlaps
another sea on the old map. Its new cells and provinces use the game's localized name for the
Mediterranean, and the existing areas and locations keep their local names.

**Coasts the game files under another continent (2026-11-22, report on `qpktias5fw`, 1.3.0 /
epoch 64).** The game files the Red Sea, the Gulf of Aden, the delta mouths and Morocco's Atlantic coast
under `asia` or `europe`, and the Mediterranean bays of the African shore under `africa` although
the enclosed-water rule leaves them out of Africa's claim. Such a zone washes only land that is replaced,
yet the plan kept it whole, so its border with the generated water was the replaced coast itself
(3,963 px of it with all three continents), and the islets of the replaced land inside it stood as
generated sea locations of 1 to 151 px with no neighbour (11 of them, all in the Red Sea; the two
screenshots of the report). Three construction rules, no repair:

- `continent_domains._released_coasts` gives a coastal zone that touches replaced land and no retained
  land (and is no Sound toll or naval anchor) whole to the canvas of the continent whose land it touches
  most, so its border with the zones that stay is a border of vanilla zones. All three continents do it
  in `_shared_water`; a selection of fewer continents does it in `_claim` (`_coastal_zones` are the zones
  filed under a continent, not an ocean; America's legacy canvas, `_claim_america`, takes no released
  zone, as in an America-only world).
- A small piece of replaced land that no canvas water joins up stays out of every canvas.
  `_rejoin_fragments` (all three continents) leaves out a fragment of a location that has a body in the
  canvas; `_without_islets` (fewer) leaves out every piece of the union of the canvases below
  `ocean_speck_limit` that holds replaced land and no island site: American pockets of America with
  Africa or Oceania among them, and a small island lying wholly among retained waters (the retained
  shores keep a guard of open water, so such an island has no shelf: Raja Ampat's Maden in an
  Oceania-only world).
- `continent_world.absorb_land_fragments`, now run for every composed world, gives the pixels of those
  pieces the colour of the retained location round them (recorded among the ocean identities' patches, the
  only changes allowed outside the canvas), the inverse of `absorb_ocean_specks`. A location with no
  pixel left is `Canvas.drowned`, and `relocated_canvas` counts it as removed.

The export fails (`enclosed_small_sea_locations`) on a generated sea location under the least size with
no generated neighbour, in every composed world. Measured on the plans: with all three continents,
retained zones touching replaced land 34 → 7, border 3,963 → 641 px (the zones that also touch a retained
shore stay and still show the old coast along part of their edge), small generated sea locations 11 → 0.
With fewer continents, zones that touch replaced land and no retained land 50 → 0 (Africa alone), 70 → 0
(Africa with Oceania) and 54 → 2 (America with Africa; the two are Alaskan bays filed under the Pacific,
which America's legacy canvas leaves out as it does in an America-only world), and canvas pieces below
the limit 16 → 0, 29 → 0 and 20 → 0 (Oceania alone had two); the exports of Africa, Oceania, Africa with Oceania, America with
Africa and America with Oceania at seeds 101 and 202 pass every validator. The all-continents world
installed on 2026-11-22 and the America-only epoch-64 reference come out byte for byte. [V-EXEC]

The game still has distinct `america`, `africa` and `oceania` hierarchies. Reuse
regional and area keys where their script meaning can be matched to the new
geography. Ports, straits, sea lanes, currents, trade paths and the rivers at the
wrap derive from the composed world. Apply the American overseas and Treaty of
Tordesillas rules to America, with a distinct contact policy for Africa's natural
boundary. Derive initial discovery from each region's role in 1337 and its actual
contacts, retaining the American discovery behavior for America-only worlds.

[V-EXEC] In the RNW 1.3.0 (epoch 64) Africa-only Supercontinent export at seed
101 on EU5 1.4.9 / build 26655995, the Mamluks' starting discovery lists cover
14 of their 68 African holdings and all 75 Asian holdings. Morocco's cover 32
of its 86 African holdings and all four Iberian holdings. The equivalent vanilla
lists cover every holding of both countries. The exporter grants the generated
holdings separately from discovery and keeps the region entries in the vanilla
templates, so holdings that move outside the known regions, areas and provinces
can be omitted from starting discovery. This file comparison leaves the reported
in-game visibility of all Africa unverified. [Workshop report](https://steamcommunity.com/sharedfiles/filedetails/?id=3829217331#comments)

From epoch 65, the exporter adds the province of each restored African holding
to its owner's `discovered_provinces` list and checks the resulting 1337 records.
This applies to the Mamluks, Morocco and the optional retained realms. The
existing discovery templates still supply wider regional knowledge. Applying
the new writer to the seed 101 setup in memory covers all 68 Mamluk holdings
and all 86 Moroccan holdings in Africa, with added knowledge confined to the
provinces containing those holdings. A full epoch-65 export of the same seed
and settings on 1.4.9 lists the Mamluks' 13 and Morocco's 25 home provinces
explicitly. All of their retained holdings abroad are still covered by the
effective discovery lists. These lists leave 2,230 African locations unknown to
the Mamluks and 2,523 unknown to Morocco at the start. [V-EXEC]

Vanilla setup outside an enabled footprint remains in place. The 1337 setup of
EU5 1.4.9 build 26655995 has 1,566 countries with land. Only Morocco and the
Mamluks own locations both in Africa and abroad. This counts all starting
ownership entries, including conquered land. [V-LOCAL]
The regional setup pass binds character birthplaces and dynasty homes to
present locations, then trims optional kinship links when a character is
retired. Only named identities can propagate a retirement to other files.

### Morocco's Iberian holdings

When Africa is generated, the 1337 start offers four choices for Ronda,
Algeciras, Gibraltar and Marbella.

1. **Keep Morocco (default).** Morocco retains its Iberian holdings, its
   tag and its start government. It grows a connected territory of 86 passable
   generated African locations near those holdings. The holding nearest
   vanilla Fez becomes the African capital. Reserve the locations before
   building the other African polities.
2. **Independent Algeciras.** The four locations form a Sunni Andalusi
   emirate centred on Algeciras. The normal tag allocator assigns it a
   fresh tag. Morocco retires from this start.
3. **Join Castile.** Castile integrates the four locations and keeps its
   own capital. Morocco retires from this start.
4. **Join Granada.** The existing Emirate of Granada integrates the four
   locations under its existing ruler. Morocco retires from this start.

All four options use the existing population cohorts in Iberia. The choice
belongs to Africa's settings and is available in both windows and the CLI.
Under **Keep Morocco** each of the 86 new African holdings takes over one of the
86 locations Morocco owned in Africa, and carries what that location had in the
1337 start: its pops, its town, its institutions and the buildings Morocco owned
there (see [what a restored country brings](#what-a-restored-country-brings)).
The offline setup trial exercised all four choices on the same map.

### The Mamluks' Asian holdings

**Keep Mamluks** is the default when Africa is generated. The Mamluks keep
their tag, government and all 75 Asian holdings, including conquered Iskenderun.
Their 68 original African holdings are replaced by a connected territory of
68 passable generated locations. For both countries the reservation prefers a
direct border with retained holdings, then a validated strait. In epochs 61–64 it
grows along land borders and uses short navigable water routes only when the
component needs them to reach its full size; wrapped distance ranks the eligible
locations. From epoch 65 (`HABITABLE_AFRICAN_HOLDINGS`), anchor choice and
frontier expansion combine distance with terrain-derived population capacity
(`eu5_held_society.capacity_report`), farming `potential` and neighbour cohesion,
and a sea crossing is a cost, not a last resort: each wet cell between the holding
and a location (at most `SEA_REACH` = 2, more only if the anchor's land needs it)
adds the cost of a middling stretch of ground, and an island of fewer than three
locations pays that again for each location it lacks. A habitable island or far
shore near the holding or Iberia therefore beats distant or poor land (on the
reported seed-1007 world Morocco's mean habitability penalty fell from 518 to 92 and the
corridor into the interior disappeared), while every location stays within that
reach of one already taken.
Morocco's reservation takes priority if both claims reach the same location.
The 54 holdings nearest the original Cairo become cores, including the new
capital, and the other 14 start integrated. Both reservations are made before
African societies claim land. The 1337 setup binds references to Cairo to the
new capital where a location replacement is called for.

**Independent Sultanate of Damascus** gives those 75 Asian locations to a
new Sunni Levantine monarchy with a fresh tag and capital in Damascus. The
Asian populations remain in place. The Mamluks retire from the start and
African societies can settle the land that would have been reserved for them.

[V-EXEC] Both options exported on the same geography with EU5 1.4.9 build
26655995. The location and river rasters and location hierarchy match between
the two worlds. The exported 1337 setup gives the chosen country every Asian
holding under a single owner and preserves the Asian population records.
The restoration gives the Mamluks 68 populated passable African locations
outside Morocco's reservation. The independent sultanate has a fresh tag and
its name and adjective in all 11 official languages.

### What a restored country brings

Reserving land is not enough. The generated holdings reserved for Morocco and the
Mamluks lie outside the regional history and received the bootstrap's pops, which
are tribesmen on land without a hearth: the reported installed world
had no peasants, slaves, burghers, towns, markets or institutions in Morocco's 86
holdings (2,927 tribesmen) or the Mamluks' 68 (634 tribesmen against about 4,800
pops in vanilla's Egypt). Both countries started with a tiny, nearly equal income
and a few dozen levies, and fell at once. [V-LOCAL]

Each reserved holding therefore takes over one **donor**, a location its country
owned in Africa in the installed 1337 start (`rnw.eu5_held_society`). The donor's
pops (types, sizes, cultures, religions), its rank and town setup, its market, its
institutions and the buildings the country itself owned there (the Mamluk
barracks, the royal court; unique monuments stay with their places, and other
countries' trade offices are theirs) are written under the holding's own key. The
capital takes the capital's (Cairo or Fez, placed on habitable ground meeting
the country's target capacity when available), a donor whose town is coastal goes
to a holding with a sea if one is left, and the others pair by size to the best
ground of the generated land (terrain-derived population capacity ahead of
`societies` potential from epoch 65; `potential` alone in epochs 61–64).
Complexity, and so the development term, follows the donor's settled share. Town
setups that copy another (`cairo_city`, `fez_city`) are resolved with their base,
and a megalopolis develops with the cities. The other cells of the region keep
the generated history.

**Fields (epoch 65).** The climate vote gives generated land no farmland, because it
starts empty ([open climate](terrain-biomes.md)). A kept country's holdings are not
empty: a holding whose donor is farmland becomes farmland (`eu5_held_society.cultivated`)
unless it is desert or the game farms no location of its climate and topography.
Farmland gives a quarter more food and twice the room of grassland, and 37 of the 68
African locations of vanilla's Mamluks have it. The reservation and the pairs are
therefore made before anything reads the biomes (`eu5_nw_export.lay_kept_countries`),
so the terrain draws the same fields that the location templates, the development and
the atlas name. Epoch 64 and earlier add no farmland.
The history reads the same ground, so the generated peoples around the holdings differ too.
[V-EXEC] One seed with three African realms kept, before and after: the kept countries'
holdings and pops are the same, culture and pops elsewhere on generated land differ, and no
pops or country territory on the game's own locations changed (2026-12-08).

The generator's atlas (the preview map, hover panel, search, legend and country counts of both
windows) shows both countries: the export reads them from the `10_countries.txt` it has written
(every country that owns generated locations and is not a generated one), takes the colour,
culture and religion from the game's definition of the tag and names them as the game's map does,
by the game's own name rules (`rnw.eu5_country_names`; the Mamluks are *Mamlūk Sultanate* and
Morocco *Morocco*, in each language). The history does not cover them: they are atlas countries
with no dossier, and their locations count as unowned to the history (`atlas.history_links`).

[V-EXEC] `atlas.json` is outside the mod and the output digest (`record.output_entries` counts only
the mod's files), so this needs no epoch: the reported world code exported before and after
the change gives the same 1,465 mod files and output digest, and only `atlas.json` differs (Morocco
86 locations, the Mamluks 68, both named in all 11 languages). An atlas without them still opens.

[V-EXEC] The combined test world exported again has, for Morocco, 86 holdings
with 1,812.2 thousand pops, 9 towns, one market and 5 buildings, and for the
Mamluks 68 holdings with 4,807.1 thousand pops, 6 towns (Cairo a megalopolis), one
market and 7 buildings: the donors' totals exactly, where it had 2,927 and 634
thousand pops of tribesmen only. The land, the other countries and America-only
worlds are unchanged; the 884-file epoch-64 reference reproduces byte for byte.
Across six exported epoch-65 seeds (Africa-only and combined worlds with EU5
1.4.9 build 26655995 data), `HABITABLE_AFRICAN_HOLDINGS` reduced Morocco's
terrain-over-capacity holdings from 6–40/86 (28.6k–264.5k excess pops) to 0/86
(0.0k excess, matching vanilla's 0/86), and the Mamluks from 33–47/68
(1,333.9k–2,249.2k excess) to 9/68 (202.1k static-capacity floor without
farmland, below vanilla's 22/68 and 689.4k excess).

[V-EXEC] Room alone did not feed Egypt. A food proxy by province (supply over need:
subsistence at 0.8 of the peasants and slaves, three or eight RGO levels on a food
material, the terrain's and a river's food modifiers, consumption by pop type; not the
engine's formula) was compared on six seeds before the fields travelled (2026-12-08,
EU5 1.4.9 build 26655995 data). Vanilla's Mamluks have 1.13 over the realm and 1.10 in
the capital's province at three levels, with 7 % of their people in provinces short of
food. Epoch 64 gave 0.85–0.91 over the realm on the two seeds measured by province.
Epoch 65 without fields gave 1.00–1.03, 0.86–0.95 in the capital's province and 48–74 %
of the people in short provinces; choosing holdings by food material, or pairing the
donors by food, barely moved this. With fields the realm has 1.13–1.17, the capital's province
1.00–1.09 and 0–18 % short, one holding of 68 over its static capacity, and all 37
farmland donors farmed. The Mamluks' static capacity rises to 2.1–2.6 times
vanilla's, because the generated shore is Mediterranean where vanilla's Egypt is arid.
Morocco (7 farmland donors) moves little: no province figure got worse. Engine
behaviour, food and growth in play are [UNKNOWN].

### African realms (optional)

A generated Africa can also keep **Ethiopia**, **Kilwa** (`ZAN`) or **Mali** (`MAL`). The choice is
the `keep` list of Africa's settings (`continents.africa.keep`), empty by default, written to a
settings document and a world code only when it is used, so every existing code, document and
default world is unchanged. It needs algorithm epoch 65 or later and adds no switch of its own: an
older epoch with a realm chosen is refused. The design is the D1 route of the
[study](research/africa-preserved-tags-design.md): the Morocco and Mamluk route, driven by one table
row per realm (`rnw.african_realms`: tag, the holdings and capital it owns in the installed 1337
start, the population its seat should be able to carry, and a **site profile**).

- **Site.** After Morocco and the Mamluks, in the order Ethiopia, Kilwa, Mali, each realm takes a
  connected territory of as many generated African locations as it owned (45, 21 and 21), against
  what the earlier ones took. `reserve_realm` tries every free location that stands on the realm's
  ground as the seed of a territory, grows it as Morocco's is (terrain capacity, farming potential,
  cohesion) with a further cost for each location off the profile, and keeps the territory that
  meets the profile at the lowest cost, then nearest to where the realm lay. A seed on land that
  has room for the realm without a sea crossing wins over one that needs a crossing, and the holding
  grown from it takes islands within reach by the same sea cost as Morocco's. The profile is the ground the realm stood on:
  Ethiopia 70 % hills, plateau or mountains and away from the sea (a preference), Kilwa 60 % tropical
  and half of its holdings on a sea shore, Mali 60 % flat tropical land and away from the sea
  (a preference). A world with no such site stops with an `AfricanStartError` that names the realm
  and the constraint it could not meet, never with a smaller or poorer realm.
- **Society.** The realm's own 1337 land is the donor: each new holding takes one donor's pops,
  rank and town setup (including a rural settlement that has one, as Kilwa's merchant villages),
  market, institutions and the buildings the realm itself owned, paired exactly as Morocco's
  (`eu5_held_society`), the capital to the capital, a donor whose town is coastal to a shore
  holding. The cells stay outside the simulated history and their pops, towns and markets are
  written as the donors had them.
- **Record.** The realm's 1337 record stays in `10_countries.txt` (tag, government, ruler,
  dynasty, characters, diplomacy), with its ownership fields listing the new holdings in the order
  of the donor fields and the capital re-pointed to the new capital. Its subjects are dropped: their
  records vanish with their land, as Morocco's `TFL`. The seat of an organization of a kept realm
  that names a replaced place (the Ethiopian patriarchate, seated in Alexandria) follows the same
  location replacement as every other replaced place.
- **Events.** A kept tag is no longer removed, so its dynamic historical events and the chain
  events that only they fire stay; only the events of the dropped subjects (Ifat for Ethiopia)
  go. The scripts of the three realms that name a replaced place or a removed country have their
  own decision rows (`content_decisions.realm_table`, 34 events, all kept), merged only when a realm
  is kept, so the table of a world without realms is the one it always was. Places follow the
  position rule of the plan; events that need a vassal by tag wait for the country.
- **Not part of it.** Realms that are not chosen keep nothing, and the events of a Mali or
  Ethiopia that another country forms in play are not carried (the D2 option of the study; see
  [known limitations](known-limitations.md)). The Mali cluster (Ghana, Songhai, the Bambara) is not
  carried; a further realm needs one row of the table and decision rows for its events.

**[V-EXEC] Installed-game exports** (EU5 1.4.9, build 26655995, epoch 65, `rnw newworld`, written
files audited; no game was run, so engine behaviour is [UNKNOWN]):

| World (seed) | Kept | Result |
| --- | --- | --- |
| America and Africa, all defaults (2) | none | Files identical to the same export of the unchanged tree: 1,362 files, same digest; only `.metadata` differs |
| America and Africa (1) | ETH MAL ZAN | Realms on 45, 21 and 21 holdings; ground 1000, 904 and 1000 permille on the profile |
| Real Americas, generated Africa (4) | ETH MAL ZAN | 45, 21 and 21 holdings; ground 955, 761 and 1000 permille; ETH inland, ZAN 523 permille on the shore |
| Africa only, Morocco Castile, Mamluks Damascus (3) | ETH ZAN | 45 and 21 holdings; the Mamluks retired, so five Ethiopian events that name them wait for the country |
| Small continents Africa, with Oceania (5) | MAL | 21 holdings, ground 666 permille (14 on flat tropical land, 7 on tropical wetlands) |

Checked in every kept-realm world: the donors' pops, towns, markets, institutions and buildings
equal what was written (ETH 666,725 pops, 2 towns, 90 institutions, 13 buildings; MAL 376,176, 3,
42, 1; ZAN 223,030, 8, 42, 0), the culture and religion pairs are the same, no holding exceeds the
capacity of its terrain (the Mamluks' 9 to 12 over-capacity holdings are the static-capacity floor
stated above, not the realms'), every tag the realm records name is defined, and the content check
decided every script object (undecided 0; 1,175 to 1,617 consumers per world). With all three
realms the realm reservation is 87 locations, the number of the study; with Morocco and the Mamluks
(154 in the study) that is its 241. The thresholds (site profiles, target capacities) were met on
these five seeds and not searched further.

## One generation pipeline

1. **Plan the domains together.** Read and calibrate the installation once.
   Use a registry of continent definitions that supplies the vanilla footprint,
   coast and contact policy, supported presets and societal calibration. Resolve
   ocean claims by wrapped distance from substantial land, with a seed-based
   displacement of the ocean fronts. Assign the entire open ocean when all
   three continents are enabled. Keep the original geography of the
   fourth canvas, including named tolls and the Eurasian shore. Build
   compact, wrap-aware windows or row bands with a halo where a kernel
   needs surrounding geography.
2. **Build geography with shared algorithms.** Use the existing coast, relief,
   drainage and cell builders with each continent's settings and deterministic
   random streams. Calibrate preset scale and land budgets against each region's
   footprint and vanilla location density. This work scales with the active
   windows. Compose the surface before world-scale weather, ocean and connection
   planning. Run each world-scale stage once at its dependency boundary, including
   any distinct climate passes the geography and final biome stages need. Assign
   shared waters once and use one location, color and country-tag allocator.
   Budget stage and kernel workers together. Release regional scratch buffers as
   stages finish.
3. **Build the 1337 start.** Read the game's 1337 society data once and calibrate
   each continent from its own peoples, religions, naming patterns, population,
   technology and institutions. Use the shared society and history rules with
   regional controls and budgets. Create new settlement patterns, states and
   histories from the generated geography. Allow contacts, migration and exchange
   along actual routes, including historical influences from preserved neighbors
   where the available routes and identities support them. Use regional indexes
   and the existing bounded route search to keep unrelated actors out of each
   other's candidate sets. Use the common chronology for interactions between
   generated societies and retain the vanilla start outside the selected regions.
4. **Write and verify one world.** Generate the rasters, textures, vegetation,
   splines, atlas, campaign scripts and localization from the common plan. Audit
   the affected vanilla scripts and DLC content for both added continents,
   including decisions for removed tags and cross-border countries. Scope
   regional formations, discoveries and colonial content to the right continent.
   Validate the combined map and setup before staging the single output bundle.
   Check the existing global location cap against the final unique IDs.

## Prototype and performance measurement

Wire the shared map planner to the existing builders and writers. An early
geography measurement can identify hotspots. The end-to-end comparison requires
the production path through verified export, with normal map resolution, cell
density, history rounds and validators for the three-continent case.

Use one same-build America-only control and the following comparable runs with
the same seed, thread and stage budgets. Run the Africa and Oceania additions
individually before the combined case so that the cost of either is visible.

| Selection | Presets | Purpose |
|---|---|---|
| America | Continents | Control on the same machine and build |
| America and Africa | Continents and Supercontinent | Added African work and Atlantic/Red Sea interfaces |
| America and Oceania | Continents and Archipelago | Added Oceanian work and Pacific wrap |
| America, Africa and Oceania | Continents, Supercontinent and Archipelago | Combined elapsed time and peak memory |

Measure elapsed time from generation start to verified output, per-stage elapsed
time and call counts, peak RSS, generated pixels and land/sea cell counts. Report
empty application cache and reusable-input-cache runs on new geography separately.
Keep the filesystem-cache conditions consistent where possible and record their
limits. Repeat the control and combined case to distinguish added work from run
variance. Compare the common stage counts to verify that shared work really runs
once. The confirmed target applies to the combined export at the reference
presets and worker budget.

[V-LOCAL] The installed hierarchy and `default.map` give America 4,434 vanilla land
locations, Africa 2,433 and Oceania 790, classifying lakes, sea zones, non-ownable
locations and impassable mountains separately. This shows the relative starting
scale of the regions. Generated counts will depend on preset, land share and
terrain. See [previous timings](performance-plan.md) for the current baseline.

### Normal land and location size

The Normal land choice uses the preset's land share and its default location
spacing. On EU5 1.4.9 (build 26655995), the America-only Continents preset uses
66 px. It uses 51 px when sharing the map with another generated continent.
The regional defaults are 66 px for Africa (Supercontinent) and 72 px for Oceania
(Archipelago). Other world types adjust those spacings for their usual amount of
land. The Location size control takes the player's value directly, from 40 to
90 px. The world-wide location budget still applies. The budget estimate uses
the smaller American land area on the shared canvas, except for The Wall.

[V-LOCAL] [V-EXEC] Read back the passable land locations from the installed
game and the seed 17 exports (C564). America alone has 4,582, compared with
4,434 in vanilla (+3.3%). A prior seed 17 export with the old 53 px
default had 6,999. The separate America-only Supercontinent reference has
4,594 passable locations.

| Continent | Vanilla | All three generated at Normal | Difference |
|---|---:|---:|---:|
| America | 4,434 | 4,266 | −3.8% |
| Africa | 2,433 | 2,494 | +2.5% |
| Oceania | 790 | 857 | +8.5% |

The seed 17 exports have zero split generated cells, unreachable sea zones or
lost Old World contacts. The shared map has 26,702 locations of all classes.
These are measurements for the named seeds and chosen presets.

## Implementation and acceptance order

1. Extract the world-level orchestration and regional inputs, keeping the
   America-only reference byte-identical. Verify the combined domain planner,
   dry and wet Africa–Asia boundaries, and the Pacific wrap. Measure geography
   and world-scale stage counts as soon as those stages are connected.
2. Wire regional setup, audit affected script references and cross-border
   ownership, and bring the prototype through verified export. Check regional
   scope for countries, cultures, religions, trade and stories. Check ownership
   and population on retained land. Measure the control and combined runs and
   use those results to agree on the time budget before performance tuning.
3. Verify all seven nonempty selections. Connect both windows, the CLI, world
   codes, files, previews and layers to the same settings. Check repeatability
   across thread budgets, reopening and rerolls, old-code reproduction, and the
   case with the real Americas option. Run the
   [installed-game reference and package checks](testing.md) once the common
   path and user controls are complete.
