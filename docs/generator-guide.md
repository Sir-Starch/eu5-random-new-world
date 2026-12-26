# Using the generator

**Random New World creates a new map for your next Europa Universalis V campaign.**
Built around the New World first, it can replace America, Africa and/or Oceania (with Eurasia
work in progress) with new continents, islands, resources and native societies, while keeping
unselected continents intact. Each world becomes its own mod that you enable in EU5.

If you came here from Steam, start with the steps below. The default settings are enough
for your first world; you can explore the other options whenever you want.

**Current compatibility:** RNW **1.4.2** (epoch 67) targets **EU5 1.4.\*** (latest verified: **1.4.10**, Steam build 27086590). Most patches within the 1.4 branch work without needing a generator update. Continue each generated map's campaign on the exact EU5 version used to create it.
See [known limitations](known-limitations.md) for game updates, saves and mod compatibility.

## Quick start: from Steam to your first campaign

1. **Open the generator.** Subscribe to [Random New World on the Steam Workshop](https://steamcommunity.com/sharedfiles/filedetails/?id=3829217331).
   In EU5's **Mods** menu, find **Random New World**, choose **Open in folder**, and launch
   **Random New World Generator**. On Linux or Steam Deck, the Workshop version runs
   through Proton. You can also download a standalone package from
   [GitHub Releases](https://github.com/Sir-Starch/eu5-random-new-world/releases).
   The packaged generator needs no Python or Rust installation.
2. **Check that EU5 was found.** The generator normally finds your game and profile
   automatically. If it asks for a folder, open **Settings** and choose it there.
   The game folder contains EU5 itself; the profile folder contains your EU5 user data
   and local mods. Your choices are remembered.
3. **Choose a world.** Select **New world**, then choose a **World type** on the **World**
   tab. **Continents** is a straightforward first choice. Keep the other settings as they
   are, or paste a friend's **World code** (under **Advanced** in the classic window).
   Leave **Expand generation into the oceans** checked to give your continents more room.
4. **Generate it.** On **Save and play**, choose **Keep the mod in the library** and tick
   **Add to the game when it is done**. Click **Generate** and wait for it to finish.
   Generation usually takes a few minutes; allow about 8 GB of free RAM.
   Maps stay hidden by default so you can discover the New World during your campaign.
5. **Enable your world in EU5.** In the game's Mods menu, enable the newly created world
   mod, for example **RNW: Small continents 7K3Q**, and start a **new 1337 campaign**.
   Enable **one RNW world at a time**. The Workshop generator item itself stays disabled
   in your playset; your generated world contains everything needed to play.

**Keep the generated mod for that campaign's saves and stay on the exact EU5 version used to generate the map.** A world code is useful for making the world again, but a newer generator or game update can change the result.

**Restart EU5 before switching worlds or replacing a map you have already loaded.**
This includes switching after playing a campaign in the same session. For a visibility
change alone, see [keeping maps hidden](#keep-maps-hidden-or-take-a-look).

## Find your way around

The main window has three parts:

- **Left: your library.** Select a saved world or **New world**. Hide or show this panel
  with **Ctrl+B**.
- **Middle: the map and previews.** This is where continent sketches, maps and generation
  progress appear.
- **Right: settings and world details.** For a new world, **World** holds the main choices,
  **Advanced** holds exact values, and **Save and play** controls saving, installation and
  visibility. **Generate** stays below the tabs. Hide or show this panel with **Ctrl+I**.

After generation, select your world to find its **World**, **Maps** and **Notes** tabs.
The World tab includes adding it to the game, creating versions, sharing and exporting.

**Settings** holds game and application paths, language, appearance and diagnostics. The generator
normally uses the language Steam runs EU5 in. You can choose any official game language
there; restart the generator to apply a language change. Button names in this guide are
the English ones. The new window's **Appearance** follows the system's colours or is set to
Dark, Light or **Terra Incognita** (an aged chart in leather and gold); the choice is kept on
this computer, and the classic window always follows the system.

If your window has a different layout, it may be the **classic window**, which opens
automatically on systems that need it, including the usual Proton setup. Its **Advanced**
tab holds the seed, world code, land previews and **Customize** controls. New-world
visibility is on **World**; saving and installation are on **Save and play**. The same
generation and library features are available. See
[window troubleshooting](#the-window-is-blank-or-does-not-draw-properly) if you need to switch.

## Continent, resources and peoples

### Choose a scenario (1337 or 1444)

At the top of **World** (under **Scenario**, in 1.4.0 / epoch 65), choose the campaign start the world targets:

- **Vanilla (1337)** generates standard EU5 worlds (1037–1337 prehistory) with any combination of America, Africa, and Oceania.
- **1444 — The Dawn of Discovery** generates a compatibility layer (1144–1444 prehistory) designed for the [1444 — The Dawn of Discovery](https://steamcommunity.com/sharedfiles/filedetails/?id=3620871699) total conversion mod across any combination of America, Africa, and Oceania. Subscribe to and download **1444 — The Dawn of Discovery** before generating (or pass `--mod-dir PATH` on the command line), and keep **1444 — The Dawn of Discovery** enabled **above** your generated RNW world mod in your playset. Selecting this scenario requires algorithm epoch **65** or later.

### Choose which continents to generate

On the **World** tab, use **Continents** to select America, Africa, Oceania, or any
combination. America starts enabled. Africa starts with **Supercontinent** and
Oceania starts with **Archipelago** when you enable them. Pick a different preset
for either continent. Each enabled continent's block on the **World** tab has the same
quick choices as America's (land, native peoples, native states, extraordinary peoples,
historical turbulence, gold and silver), counted from that continent's own preset; open its
section in **Advanced** to adjust the land, mapping, societies, resources and start visibility. The Wall and Omerika are
American presets. Omerika's option to keep the real Americas can run alongside
generated Africa and Oceania.

Africa includes the game's Egyptian and Sinai locations and the African Atlantic
islands. The land around the Asian border determines whether a dry crossing exists.
Oceania includes Australia, New Zealand, New Guinea and Hawaii. The islands the
game places in Indonesia remain in Asia. All selected continents join one map and
one start in the chosen scenario. A continent's coast can shift when another continent is enabled.

The continents share open-ocean space, including the waters south of Africa and
Oceania. The presets still control the land share and arrangement of each
continent. Combined worlds paint new shallows from their actual shores and seas.

An African world can reach Asia by land along the Arabian shore or at the original
land border. With **Require a land connection to Asia** on, the seed chooses a
connection every time. With it off, the continents can be separated by sea.
**Require a connection at the original land border** guarantees that crossing
and lets the seed add a second one along the Arabian shore. **Keep Mamluks**
enables both options by default. You can turn either off. African shores can also
approach Europe closely enough for an army crossing over one navigable strait.
Choose **Require strait crossing to Iberia** to guarantee an army crossing while
keeping the strait open to ships.

**Allow land bridge to Iberia (no strait)** (off by default) lets a seed join
Africa to southern Iberia by land where the Strait of Gibraltar is (35 in 100 chance),
or every world with **Require land bridge to Iberia**. When the bridge is built
the strait disappears and the Mediterranean has no sea outlet to the Atlantic; if the
Asian link is also present, it becomes an inland sea. **Keep a sea route around the world**
(under **The whole world**, on by default for regional worlds) checks after the continents
are built that ships can still sail around the globe, opening a narrow channel through
generated land only if needed.

When generating Africa in the 1337 start, **Morocco's Iberian holdings** offers four outcomes
for Ronda, Algeciras, Gibraltar and Marbella. In the 1444 start Morocco holds nothing in Iberia,
so this choice is not shown; keep it under **African realms** instead.

- **Keep Morocco** keeps the Iberian holdings and grows a territory of
  86 passable locations in the new Africa. A border with its Iberian holdings
  guides the choice where one exists. It prefers habitable ground and takes
  islands and far shores within two wet cells of itself when they are better
  ground than the land beyond. Its capital is the holding closest to Fez.
- **Independent Algeciras** gives the four holdings to an Andalusi Sunni emirate.
- **Join Castile** or **Join Granada** gives all four to the chosen country.

**Mamluk holdings in Asia** offers two outcomes.

- **Keep Mamluks** keeps all 75 Asian holdings and grows a territory
  of 68 passable African locations, joining the Asian holdings where possible.
  Its capital is the new holding closest to Cairo.
- **Independent Sultanate of Damascus** gives all 75 Asian holdings to a new
  Sunni Levantine monarchy with Damascus as its capital.

**African realms** (off by default) lets a generated Africa keep Ethiopia, Kilwa or Mali, the
three African countries with the most content of their own after Morocco and the Mamluks. The
group sits under the Morocco and Mamluk choices of Africa, with a check box for each realm under
the name the game gives it in your language; it shows only while Africa is on. In the 1444 start
the group also offers **Morocco**: it takes as many generated locations as it owns there (47),
across the water from Iberia as in 1337, with its capital closest to Fez; its vassals and its
African allies and rivals go with the old Africa, and its rivalry with Castile stays. A kept
realm keeps its real name, ruler, dynasty, characters and events. Its real people, towns, markets
and buildings move onto connected generated holdings (45 for Ethiopia, 21 for Kilwa and 21 for
Mali, the land each owned in 1337), which the generator picks where the ground suits the realm:
Ethiopia on highlands away from the sea, Kilwa on a tropical shore, Mali on tropical land. Its
vassals do not come along, so the few events that need a vassal's city or country wait for it. If
the generated Africa has no such site the generation stops with a message naming the realm. In a
settings file and in a world code this is the `keep` list of Africa's settings.

### Choose a world type

A world type gives you a starting set of settings. Choose the shape you like, then
adjust the broad choices on the World tab or individual values in Advanced.

| World type | What to expect |
|---|---|
| **Supercontinent** | One great landmass with a few islands. |
| **Continents** | Large continents, sometimes joined by narrow land bridges, plus islands. |
| **Small continents** | Three or four separate continents of similar size. |
| **Archipelago** | Several large islands and many smaller ones. |
| **Scattered islands** | A sea of small islands with no great landmass. |
| **Omerika** | A familiar New World, reimagined: the general shape of the Americas, entirely different geography. [More below](#the-omerika-preset). |
| **The Wall** | A long north-south barrier, with optional sea passages. [More below](#the-wall-preset). |
| **Fantasy continent** | A continent invented for this world, with the ragged coasts, inland seas and island chains of a hand-drawn fantasy map, as large as fits its area. More below. |
| **Random** | Picks one of the world types for you (never Fantasy continent). |
| **Total Chaos** | Picks a world type and randomizes its detailed settings within the allowed ranges. |

The quick choices for land, native peoples, native states, extraordinary peoples,
historical turbulence and precious resources adjust the same settings you can change
individually in **Advanced** (**Customize** in the classic window), for each continent
separately. **Normal** land uses each continent's own default location spacing so playable
counts sit close to vanilla (on 1.4.9, 66 px for America alone or 51 px when sharing the
map with another generated continent, 66 px for Africa and 72 px for Oceania); **Location
size** in **Advanced → Land and sea** adjusts it between 40 and 90 px.

**Advanced → Fantasy land** gives a continent the shape of a fantasy land: **Fantasy shape**
weighs, from 0 (off) to 100 %, how closely its land follows a continent invented from the
world's seed, of the kind the land editor's **Invent a fantasy continent** makes. Each continent
has its own, invented from its own seed, so a world may have a fantasy Africa beside a generated
America. The rest of the settings still apply: the amount of land is the world type's, a world
with less land than the fantasy one fills it with its own islands or continents, and one with
more gets a larger fantasy land; the coasts' roughness, lakes and the coast margin are as always.
Below about a third the generator's own land has most of the say; above two thirds the shape
does. Islands and archipelagos stay islands: they gather inside the fantasy coast, thicker there
than outside it, without joining into a great landmass, so the shape is the outline of where they
lie and shows mostly near the top of the slider; where a world's own islands are close to joining
it is only a hint. Inventing the land adds about half a
minute a continent to a world; land sketches draw a rougher draft of it, which adds a few seconds
a sketch. It is not offered with The Wall, Omerika, the real Americas or the Fantasy continent
world type, nor for a continent whose land you drew (drawing one clears it).

The **Fantasy continent** world type goes all the way: the continent's land is the invented
continent itself, every bay, inland sea and island of it, with no other land setting in its way.
It is laid whole inside the continent's area, as large as fits a coast margin from the area's edge
and the map's frame, so nothing of it is cut off; how large that is depends on the room between
the Old World's coasts. An invented continent whose land would run into the edge of its own
picture is never used: the generator invents the next one instead, here and in the land editor. It never takes more than 46 % of the area, which keeps the world inside
the location budget. **Advanced** hides what does not shape it (land share, centre, noise and
the Fantasy shape slider), and the World tab hides the quick **Land** choice; the smallest
island, lakes, wastelands, climate, peoples and everything after the land are as in any world.
Each continent may be one, from its own seed, and inventing it takes about half a minute.

In **Total Chaos**, **Randomize settings again** draws another world type and another set
of Advanced values, keeping the seed. **Random** beside the seed changes only the seed.
An untouched draw is named **Total Chaos <tag>**; changing its settings by hand names it
**Custom world <tag>**. Its code keeps this distinction. A personal name overrides both.
Older codes did not record the random mode: changed geography in such a code is called
**Custom world**, rather than claiming to have the shape of its original preset.

### Seeds and world codes

The **seed** is the number used to make a world. Change it, or press **Random**, to try
another world with your chosen settings.

A **world code** includes the seed and generation settings. Copy it to keep or share a
world's recipe; paste one into **World code** to use it. For the same result, use the
same generator release and game files. If a code comes from a different generation
algorithm, the application warns you that the result may change.
To make a world again by an older algorithm, see
[Experimental features](#experimental-features-an-older-algorithm-epoch).

For a world with custom-drawn land, share a **`.rnworld`** file to include the land image (the
images of every continent drawn in the editor).

### Choose the land: sketches, drawing, your own picture

**Land editor…** is the one button for the land of a new world. It opens the editor over the
window on the area the continent can fill. With Africa or Oceania switched on, a switch in its
header (America, Africa, Oceania) chooses whose land you draw: each continent has its own sheet,
draft and picture, and the world is made on the drawn land of every continent that has one. A
continent's sheet follows the world's seed (the oceans the continents share drift with it), so a
drawing you made on one seed is stretched a little to the sheet of another when you change the
seed afterwards. Start from one of eight ready lands (a supercontinent,
two or three continents, an archipelago, an island chain, a ring, a crescent, scattered islands),
the game's own Americas, one of four famous lands (Westeros, Tamriel, Kalimdor and Ansalon: the
outline of the coast from a map, scaled to the area and put where it fits) or a continent sketched
by **Sketch continents** (six sketches with this world's settings; they reveal the land shape only, and the final coastline can shift slightly
when the game's locations are created; they are drawn side by side, as many at once as your
processor and free memory allow, and the world you make from a sketch starts from its kept land
instead of drawing it again), or paint from nothing with the brush, eraser, fill, line,
rectangle and ellipse. Everything you add comes as a **layer**: a ready, famous or sketched land,
a picture from a file and the terrain **Add terrain** makes each take a layer of their own, and
**+** makes an empty one to paint on (a range of mountains on one layer, an island on another). The
list of layers at the top of the editor shows each layer's picture; tick a layer to show or hide it,
double-click its name to rename it, drag it to change which is on top, and use the buttons (or
Ctrl+J, Ctrl+E, Ctrl+Shift+N) to duplicate it, merge it into the layer below, add or delete one. The
**Move** tool (V) drags the layer you are drawing on and resizes it by its handles (Shift frees the
proportions; Ctrl+click or a click outside its frame picks the layer under the pointer), and
**Position and size** takes exact numbers with *Original size* and *Fit to the area*. Moving and
resizing never cut anything: a layer keeps its whole picture even where it lies off the sheet, and
every change has its undo. The sea you paint covers the layers below it (use it to cut a bay or a
strait); the eraser clears the layer you are on, so what is below shows again. Besides sea and plain land, five kinds of ground can be painted:
**mountains**, **highlands**, **lowlands**, **lakes** and **wastelands**. **Add terrain** draws mountain chains,
highlands, lowlands and lakes onto plain land for you and leaves what you painted alone.

A painted **wasteland** (key 7) is impassable land, and the generator decides what it is from its
place: dunes or a rocky plateau in a dry belt, tundra or taiga wilds in the cold, a jungle heart in
the wet tropics, mountain wastes where the relief it makes there is high and broken. Each area you
paint becomes **one location**, however large, so a great desert costs one location and not dozens:
its cells take the climate, vegetation and terrain that most of the area has. Only where an area
spans climates the game draws differently, each part as large as the game's own largest
wasteland (a tundra the size of a Sahara at the end of a desert), is it two locations, one of each. Land your
wasteland cuts off from every coast becomes part of it (the check says how much), and two areas
painted apart stay apart. A stroke thinner than a location is joined into one along its line. The
generator plans natural wastelands from the climate and terrain of the remaining land. Set
**Wasteland** to 0% to turn off natural wasteland placement or leave it at 100% for that land's
default. At most half of the land in the drawing may be painted as wasteland.

The generator checks the drawing as you paint and says what it will do: land in the hatched
coast margin or outside the area is dropped, pieces smaller than the smallest island are removed,
the Old World's island groups that the land reaches move to the nearest open sea, and a world needs
between 3 % and 90 % of the sheet to be land. A lake that opens to the sea (it must be enclosed by
land) is ringed on the sheet, and the drawing cannot be used until it is closed or painted as sea.
**Use this land** builds the new world on the drawing; the window keeps the last drawing for next
time.

**Fantasy continent**, the block at the top of the side panel, invents a continent no map has:
ragged coasts, inland seas, island chains, fjords and curling bays, a new one at each press of
**Invent a fantasy continent**. It takes about half a minute on a six-core processor (a bar shows
how far it is, and **Cancel** stops it), then comes onto the sheet as a layer named *Fantasy
continent* and a number, laid whole inside the area a coast margin from its edge and as large as
fits, as the Fantasy continent world type lays it: move it, resize it, paint on it or **Add
terrain** to it. The last twenty stay as pictures in the generator's data folder
(`fantasy-lands`). A world made from one is a drawn-land world, so its world file carries the
picture.

Pictures come and go inside the editor too. Drop a picture on the window (on the new world's page
or on the editor) or choose **Import a picture as a layer…** to add it as a layer at its own size
(its sea is nothing, so it lies over what is below) and go on painting;
**Use a picture as it is…** builds the world on a picture at its own size, with no editing and
finer coastlines than the sheet holds; **Save the drawing…** writes the drawing as a picture; and
**Save template…** writes a picture of the area to paint on in any program (a second once the area
is known, instead of the half minute the first look took): dark grey is the area, black is outside
it, the lighter grey is the game's Americas and the darker grey the Old World's island groups.
Paint land white and sea black, or use the ground colours: brown for mountains, gold for highlands,
light green for lowlands, blue for lakes and violet (148, 0, 211) for wastelands (a colour is read when it is clearly that colour;
anything else is land or sea by its brightness). Painted ground is a hint to the relief: a
mountain colour raises a range with its foothills, highlands raise hills and plateaus, lowlands
keep the ground flat. The rest of the world is generated on that outline, which is stretched to the
map smoothly: a coast drawn in pixels becomes a curve, not a staircase, and stays where it was drawn.
A stroke only a pixel or two wide (a hair-thin strait or island) is smoothed away, so draw those
three pixels across. Choosing sketches is not
possible on a drawn land, and the Wall cannot use a land image. The classic window has the same
tools on **World**: the sketches, the **Land editor…** and, for each continent, **Save
template…** and **Land from an image…**.

### Give your continents more room

**Expand generation into the oceans** is on by default and recommended. It gives the
New World a wider area, so continents can grow beyond the original outline of the
Americas. The Old World is preserved; protected islands are kept, with islands in the
way kept in place or moved to free water as needed.

If you want land farther from the Old World's shores, raise **Advanced → Land and sea →
Distance from kept shores**. Higher values move land toward the middle of the ocean
without reducing the amount of land. The Wall ignores this setting. Africa and Oceania have
the same setting in their own blocks.

Turning ocean expansion off confines generation to the original band around the
Americas. Hover over the option's information mark for a reminder of the difference.
The choice is saved in world codes and used by sketches, land templates and later
versions of a world. Codes from before 0.12.0 use the original area; the usual warning
about an older algorithm still applies.

### Reveal the New World at the start (multiplayer)

**Reveal the New World at the start** is off by default. Switched on, the country of every
human player discovers every area of the generated New World, land and sea, when the
campaign begins, so that every player sees it from the first day. The computer's countries
do not get it: they find the New World by exploring, as in the game. It is a world setting
like the oceans option: it is saved in world codes and kept by later versions of the world,
and a world made with it off has none of its files. The world writes one file,
`in_game/common/on_action/rnw_reveal.txt`, which runs the game's own `discover_area` effect
for each area at the `on_game_started_after_lobby` hook, once the players have chosen their
countries (the earlier `on_game_start` hook runs before the lobby, when no country is human
yet); no country record of the game is changed. On the classic window the option is at the
foot of the **World** page, a scroll below *Before you play*.

The game's own announcement that the New World was discovered (an exploration event that
rewards the first Old World country to explore, and tells every human player in range) is not
shown, because the discovery is already made; the world sets the flag that event sets (a
global flag, set for the computer's countries too). The expedition *Western Ocean Voyage* is
not offered to the players' countries, since it needs an undiscovered New World; the
computer's countries keep it, as in the game. Other content that reads the discovery (the
Pacific crossing, the circumnavigation, a few events of Castile and the merchant republics)
follows its own conditions for each country, as it would after a discovery. Only the
countries that a human plays at the start know the New World: a player who joins or changes
country later, and a country created later, do not.

### Adjust native societies

Use **Native states** on the World tab for a broad choice, or **Advanced → Peoples**
for more control:

- **Land in states** sets the target share of inhabited land held by states, from
  **3% to 60%**. The quick choice **Many** requests **44%** on the default presets.
  Actual coverage can be lower where farming and population cannot support states.
  The generator does not add population just to meet the target.
- **Peasant share** sets the upper share of peasants in an inhabited location at full
  social complexity, from **30% to 80%**, with **60%** as the default. It applies across
  inhabited land, including outside states. Areas with poorer farmland or less complex
  societies remain more tribal.

**Historical turbulence** sets the frequency of conflict and political change in the
three centuries before 1337: **Calm**, **Varied** (default) or **Turbulent**. Advanced
allows values from 0 to 1000. History remains active at every value. Extraordinary
peoples seeds possible paths; their survival follows from the simulated history.

### Adjust resources

**Advanced → Resources** has a frequency slider for each ordinary New World resource,
alongside the precious-resource slider. These control how often resources appear:

- **1×** uses the base game's weights.
- **0** excludes that resource.
- Raising one resource's weight leaves fewer locations for others.

Climate and terrain still guide placement. These settings change resource distribution;
production per location stays the same. If none of the enabled resources suits a
location, generation stops and explains the problem.

The sliders stand in families (food and animals, cash crops and luxuries, metals, stone and fuel,
forest and gathered goods, precious goods). Each family folds, shows how many of its sliders differ
from the world type and puts them back with one button; the box above them finds a resource by
name.

**Reset** restores one slider to 1× (or 0× for a non-native resource when **All world resources**
is off). **Reset all to the world type** restores the chosen world type's settings. Resource
settings are included in the world code.

To let resources that the base game lacks on a continent appear (such as Alum in Oceania or
Horses in America), either tick **All world resources** for that continent on the World tab
(sets all non-native materials to 1×, while still letting you adjust individual weights) or open
**Non-native resources** inside **Advanced → Resources** to turn on only specific goods. Added
goods are still placed according to their worldwide vanilla climates, vegetation, topography,
and coastal/inland habitats.

### Your own names

**World → Your names and marks** takes a list of names for each kind of place: locations,
provinces, areas and regions, one name on each line (**Import a text file…** adds the lines of a
file). The peoples draw from your list first, in an order the seed decides, before the generator
invents any; places beyond your list keep generated names. A name has up to 32 characters:
letters, digits, spaces, hyphens, apostrophes and dots. It is written as you type it in every
language: letters of other scripts stay as they are, Latin letters are written in each language's
script as generated names are, and the words of a name are joined as each language joins words (a
middle dot in Japanese, a space in Korean, ideographs run together in Chinese with a space beside
a word of another script). A list with a name the game could misread is not taken, and the
page says which. The lists are part of the settings: a new seed, the queue and **New world with
these settings** keep them, and a world's file and a transfer carry them. They do not work with the
real Americas, and a world made by an older algorithm epoch cannot take them.

### Mark resources and rename places on a finished world

A finished world's **Edit** tab (the classic window's tab of the same name) changes single
places. In the Tauri window choose a raw material under **Resource brush**, then click or drag
over locations of the revealed map to give them that material; a stroke that starts on a location
already marked with it takes the marks back. Marked locations show as pins, filled once applied and
ringed until then. With no brush chosen, pin a location to rename it and the province, area and
region around it. The classic window finds a location by name, marks the chosen ones with a raw
material and renames the places of the first of them. **Pending changes** lists every change with
a button to take it back; nothing is written until **Apply as new version**, which makes a
version of the world on the same land, replacing the installed one unless **Keep this one in the
game too** is ticked. Marks and renames belong to the land they were made on: versions keep them,
a new seed or other land settings drop them, and **New world with these settings** says it carries
them and lets you drop them. A mark takes any raw material on any ordinary land location, except
a location that holds one of the world's exceptional resource places (a rich lode or fishery):
it keeps the resource it was chosen for, and the map's brush passes over it.

**Apply method.** Once something is waiting, the tab offers two ways:

- **Patch finished world** (the default) writes the marks into the world's own files: the
  resource line of each marked location, the map's resource column and list, and the world's
  records (its id, report, checksums). It takes a few seconds and gives the very files a rebuild
  would write. The population, peoples, countries and history are placed by climate, vegetation
  and relief, not by resource, so nothing else depends on a mark.
- **Rebuild world** runs the generator again on the same land and makes every layer anew; it
  takes minutes. Renames need it (a name is written into the texts of every language), and so does
  a world made by another release of the generator, a world whose files were changed, and a
  world made before the generator kept the resources it had drawn when it holds marks.
  When the finished world cannot take the change, the first choice is greyed out with
  the reason and the second is chosen.

Changing a resource by hand in a mod's files is not the same as either: the map data, the report
and the checksums keep describing the old resource, and the world no longer passes `rnw
verify-world`.

### The Omerika preset

**Omerika** is a New World you seem to know: the general shape of the Americas, with North
and South America joined by a Central American isthmus, and everything else new. The coasts, bays,
peninsulas, straits and inland seas are generated, and so are the mountains, plains, climate,
rivers, lakes, resources and peoples, as in every other world type.

The shape comes from the installed game's own map, read when the world is made, and is used only
as a low-frequency guide: where the great landmasses lie, how large they are and that a neck of
land joins them. No coast of the Americas is copied. Each seed bends the guide in its own way, so
the continents shift, swell and lean differently from seed to seed.

In **Advanced → Omerika** you can adjust **Likeness to the Americas**. A low value leaves a loose
echo of the layout; a high one keeps the outline, the isthmus and the capes, and at 100% the Americas are plainly the Americas, with coasts, seas and mountains still new. The default is 50%.
At 0% the guide is switched off and the world is made like any other with these settings. Land
amount, landmass scale and coast detail work as in the other world types; the land amount starts
at the share the Americas hold.

Omerika alone offers **Keep the real Americas** (*Peoples only*), on the World tab. Ticked, the
Americas stay exactly as the game draws them: no land, coast, relief, river, place or resource is
generated or changed, and the generator makes only what lives there: states, cultures, religions,
the history of 1037-1337, laws, development, the AI, stories and formable countries. Land, ocean,
map and resource settings do not apply and are hidden, sketches and land templates are off, and
**New resources** is off for such a world; **New peoples** and the peoples' settings work as usual.
The New World is not covered in the lobby, places keep the game's names, and such a world needs
no generated map files, so it is small and quick (under a minute). See the
[known limitations](known-limitations.md).

From a likeness of 30% the two great landmasses are joined along the guide's neck, which the land
holds above the noise, so North and South America stay one landmass; below it the world is a loose
echo and keeps no such promise. If land ever fell apart anyway, generation stops with a message
rather than producing it. Omerika cannot use a drawn
land image or share a world with The Wall.

### The Wall preset

**The Wall** creates a long, narrow north-south continent or island chain. Depending on
the seed and settings, its coast can include islands and narrow sea passages.

**Allow gaps in the wall** is on by default. Turn it off for a continuous land barrier
that ships cannot cross or sail around. Its polar ends reach the map edges and contain
impassable locations. The continuous land route can bend and change width along the way.
Extra continents and islands can appear on either side.

In **Advanced → The Wall**, you can adjust:

- **Width:** from **4% to 44%** of the generation area's width; **14%** by default.
- **Position:** move the Wall west or east. It bends around protected islands in its way.
- **Coastal irregularity** and **Mountain spine:** change its shoreline and central mountains.
- **Allow gaps in the wall:** choose whether sea passages are permitted.

The Wall and the land beside it share one land budget. A wider Wall uses more of that
budget, leaving smaller continents or just a few islands beside it. If the Wall is wider
than the land budget allows, it keeps its land and the world exceeds the requested land
amount. Raising the land amount also widens the Wall itself. Landmass scale and coast
detail settings affect both the Wall and the extra land.

This preset always uses the expanded ocean area. Other presets and custom land images
can also reach the polar map edges; they have no mandatory ocean strip there.

## Keep maps hidden or take a look

Worlds start covered so you can discover them while playing. There are two separate
ways to reveal a world:

| Option | What it reveals |
|---|---|
| **Reveal this world** | The maps inside the generator. The mod picture and EU5 country-selection map keep their own visibility setting. |
| **Terra Incognita in the lobby** (on by default) | Covers the New World as terra incognita on that world's preview picture, mod thumbnail and EU5 country-selection map; clear the box to show them. Choose it on the **World** tab before you generate, or change it later on the finished world's **World** tab. |

Changing the second option updates the existing mod's picture and selection-map cover
without generating the geography again. From EU5's main menu, close and reopen the
**Mods** manager to refresh the change. This refresh was observed on EU5 1.4.5; changing
the actual world still requires a game restart.

The new-world visibility choice becomes the default for future worlds. Each existing
world keeps its own setting. Older library records inherit the previously saved global
choice once. If files needed to update the cover are missing, the application shows an error.

Once revealed, the atlas offers **ten map views**, including physical geography,
countries, cultures, religions and resources. Hover over locations or use search to
inspect them. **Compare** displays two revealed worlds side by side.

**Save picture** and **Copy picture** respect the world's visibility. Exporting an atlas
map layer requires revealing the atlas first.

## Manage worlds and versions

For worlds made with 1.2.0, click a land location to read its society and history. The
location's card has four tabs. **Place** holds the location's facts, its start development as
the game computes it among them, and the history of its region: whether the extraordinary
peoples set for the world took shape and survived to 1337, the inheritances its societies
share, and the years its land changed historical owner. **Society** shows the country's
government and country rank, its origin and the societal values EU5 shows for it, all as the
game names them, with the event that last shaped each value. A world made before the values
were recorded says so; make a new world to see them. **Chronicle** is a timeline of the country's most
significant recorded events, oldest first. **Relations** shows the country's opinion of
other countries on the first day, line by line as the game lists it: the opinions its
treaties give (*Allied*, *Rival*, *Our Liege*, *Our Vassal* and the guarantees, under the
game's names) and the historical opinions the world writes, under their names in the game,
each with its value, its yearly fade and their sum. The game adds its own opinions for
culture, religion, language, borders and more. The classic window opens the same facts
through **Society and history**.
Place links move the map to the recorded place. History travels in compact
world files and works without the game installed. Earlier worlds show **No recorded
history**; they are not assigned an invented past. Covered worlds keep history hidden.

### Try new peoples or resources on the same land

Select a finished world and open **Create a version** on its **World** tab
(**Versions and files** in the classic window):

- **New peoples** generates new countries, cultures, religions and names on the same land.
- **New resources** changes resources while keeping the land and peoples.

- **Same land, change settings** opens the world's seed and settings on the new-world page.

The previous version stays in your library. A new version normally replaces the installed
one. Tick **Keep this one in the game too** to retain both installed mods, and enable only
one in your EU5 playset. **Previous version** opens the earlier library entry; **Undo roll**
restores it in the game. Keep the version used by an existing campaign's saves.

A world that an earlier generator algorithm made (see [epochs](#reproduction-cache-and-releases)) has these
three buttons off, and the page says why: the same seed would give other land here, so a
version would not be on the same land. Make **New world with these settings** for a new land
with the same settings, or use the generator release that made the world. The page goes by
the world's record, which says what made its files. In the command line, which has only the
code and so only the release stamped in it, `rnw reroll CODE --part peoples` or
`--part resources` stops with the same words; `--part land` makes a code for a new seed.

### Notes and favourites

Use **Notes** for personal notes and a tag. Mark a world as a **Favourite** to find it
again easily. World details, reproduction checks and file actions are on the World tab;
the classic window groups these under **Versions and files**.

### Remove or delete worlds

Select several library entries with **Ctrl-click** or **Shift-click**, or use **Select all**.
The buttons below the library show how many entries they will affect:

- **Remove** removes the selected installed mods while keeping their library
  records, codes and pictures. It can also remove earlier RNW mods that have no library
  record. This needs the EU5 profile folder, but not the game installation.
- **Delete** asks for confirmation, then deletes the selected recorded
  worlds, their notes, kept files and installed mods.

If an error occurs, the batch stops and shows the error below the list. Changes already
made appear in the library, and your selection survives list updates.

## Generate several worlds in a queue

1. Choose the settings, seed and destination for your first world, then click **Add to queue**.
   You can also queue a continent directly from its sketch.
2. Change the seed or settings and add another world. The same world cannot be queued twice.
3. Click **Run queue**. Worlds are generated one at a time.

You can keep adjusting settings and adding worlds while generation runs. New jobs follow
automatically when the current one finishes, without another click on Run queue.

Each job remembers the settings, seed and destination it had when you added it.
You can remove pending jobs individually; the running job stays in the list until it
finishes. A world that cannot be made does not stop the queue: it stays in the list,
marked with its error, and the next world starts. When the run ends, the status line counts
the worlds that stay, and **Run queue** tries them again (the ones that failed too);
remove a failed world from the list, or **Clear queue**, to forget it. If every world of a
run fails, the run ends with the last error. **Cancel** still stops the queue before the next
world, leaving unfinished jobs pending. A world you started with **Generate** is not in the
queue: if it fails, it shows its error with **Retry**, and the worlds queued behind it wait
for **Run queue**.

## Save and share worlds

To share a world, copy its **world code** or use **Save world file** under **Share and
export**. You can open world files by dragging them onto the window or choosing
**Open world file**.

| File | What it contains | When to use it |
|---|---|---|
| **`.rnworld`** | The world code, generation record, atlas, notes and any custom land image. It contains no built mod or game assets. | Share a world, keep its maps, or view it without EU5 installed. Making its playable mod still needs EU5. |
| **`.rnworld-mod`** | The complete built mod. | Move a world between your own machines using **Transfer built world**. It contains game-derived data and is for personal transfer. The receiving machine's game map fingerprint and input manifest must match. |

In **Save and play**, you can keep the built mod in your library, copy it to a chosen
folder, or save only a compact world file. Adding a library mod to the game is a separate
checkbox. You can save to the other destinations without an EU5 profile.

EU5 must be installed to generate worlds, make new peoples or resources, check exact
reproduction, or import a built world. You can open compact `.rnworld` files and view
their maps without the game.

## Library shared by installed copies

Your library lives outside the generator and mod folders. This lets different installed
copies of the generator use the same saved worlds. The default locations are:

- **Windows:** `%LOCALAPPDATA%\RandomNewWorld`.
- **Linux:** `~/.local/share/random-new-world`.
- **Proton:** the Windows location inside EU5's Proton prefix.

Seeing worlds from an earlier local copy after installing the Workshop generator is
normal. Those worlds come from your local library. The generator also detects existing
local RNW world mods and can rebuild their library entries from recovery information
stored in the mods.

**Code only** means the library still has a record, but the generator cannot find a
matching installed mod or a kept built-mod folder. Your code, notes and available
pictures can still be used. **Add to the game** regenerates the mod when needed.
Keep the original mod and game inputs if an exact copy matters for a campaign.

For a portable setup, place a file named **`portable.txt`** beside the packaged launcher.
The generator will keep its data in a **`data/`** folder beside it, for both the window
and command line. You can also choose another data directory with `RNW_DATA` or the
command-line option `--data-dir`.

## Experimental features: an older algorithm epoch

Tick **Experimental features** in **Settings** to show options that are not meant for every
player. Unticking it hides them and returns them to their defaults.

The first one is the **Algorithm epoch** on the new-world page, beside the seed and the world
code. It lists the current epoch (the default: **67** in 1.4.2) and the older ones this generator still makes
(epoch 66 of release 1.4.1, epoch 65 of release 1.4.0, epoch 64 of release 1.3.0, epoch 63 of release 1.2.2, epoch 62 of release 1.2.1 and epoch 61 of release 1.2.0). Choose an older one to make a
world as that release made it, for a campaign that continues an old world or to compare two
algorithms. The world code of such a world names that release, so it also opens in the older
generator; pasting a code of a listed older epoch while the box is ticked selects its epoch on
its own. Versions of the world, its queued copies and its candidates keep the epoch it was made
by. The epoch is not remembered between sessions.

An epoch is the generator's algorithm, not the game's files: an older epoch on a newer game
build makes that epoch's world on the new inputs, as the world's record says. Epochs older than
the list are not offered; the window names the release that made such a world. The command
line always makes the current epoch.

## Troubleshooting

### EU5 or its profile was not found

Open **Settings** and choose the missing folder. If you have never started EU5, launch
it once so it creates a profile, then reopen the generator. A profile is needed to add
mods to the game; the game installation is needed to generate them.

### The window is blank or does not draw properly

Open **Settings**, select **Use the classic window**, and restart the generator.
If you cannot use the window, start the packaged launcher with **`--classic`** instead.
From source, use `uv run rnw gui --classic`. The environment variable
`RNW_WINDOW=classic` also selects it.

The 1.4.0 Linux x86-64 AppImage and the Arch package `eu5-random-new-world-bin` include
**WebKitGTK 4.1**. The Linux tarball uses the system WebKitGTK 4.1. The main window on
Windows uses **WebView2**. WebView2 is
normally available on Windows 11 and current Windows 10 installations. When the required
web view is missing, the generator opens the classic window automatically. This is
expected when running the Workshop version through a Proton prefix without WebView2.

On a Steam Deck, or any Linux system with Valve's own Proton, use **Proton Experimental**
with generator 1.3.0 or newer, or **GE-Proton** with any version. Valve's Proton lacks the
`icuuc.dll` that the classic window's Qt loads, so 1.2.2 and earlier stop with **The classic
window needs PySide6 (DLL load failed while importing QtWidgets …)**; 1.3.0 carries a
replacement for it. Valve's Proton 10.0 cannot run the generator at all, because its Wine
lacks a math function that NumPy calls. Install GE-Proton with ProtonUp-Qt and choose it as
the compatibility tool of the generator's shortcut, or of EU5 when you start the generator
from its Mods menu.

### Generation stopped with an error

Read the message first: it explains whether the problem concerns game files, a destination,
settings or the generated map. Some seed and settings combinations cannot produce a
valid world; use **Generate with a new seed** to try another one. See
[known limitations](known-limitations.md) for compatibility and platform issues, including
unsigned Windows binaries that Smart App Control may block.

To report a failure, include the message's technical detail and the file from
**Settings → Save diagnostics…**.

### "The generator stopped"

The Tauri window shows this when the generator's own process has ended, so no explanation of
a failed world can come with it. In 1.1.0 it happened whenever **New peoples** or **New
resources** began to make a version, because the line under the world had no words for that
work; update to a release that has the fix. If it happens again, the cause is in
`generator.log` and `last-error.log` of the generator's data folder, which
**Settings → Save diagnostics…** puts in its file: send that file with the world code.

### The New World is all Clay or its map modes are empty

If every generated location has Clay and the climate, vegetation and topography map
modes show nothing there, the game has not read the world's location data. Check that:

- only one generated world is enabled in the playset;
- no mod after the world replaces `in_game/map_data/location_templates.txt` or other map
  files, such as a resource or map mod;
- the world's mod folder is complete: remove the world from the game in the library,
  then add it again.

The world's page warns about the first two causes while the world is in the game and ticked:
it names a mod after the world that has files at the same paths as the world's, and any
other ticked RNW world. Put that mod before the world in the load order, or untick it.
The diagnostics file lists the load order and the same check.

Restart EU5 after changing the playset. If the problem remains, report the world code
with EU5's `error.log` and the diagnostics file.

## Files and command line

The remaining sections are for players who want to use commands, run from source or
understand exact reproduction.

### Launch from a package or source

- **Linux package:** launch `./RandomNewWorld`; use `./RandomNewWorld --cli --help`
  for commands.
- **Windows package:** use the included launcher for the window and `rnw.cmd` for commands.
  The Workshop package uses the same Windows runtime and can run through Proton.
- **Source checkout:** run `uv sync --locked --group dev`, then build the window with
  `npx tauri build --no-bundle` inside `desktop/`. Return to the repository root and run
  `uv run rnw gui`. See the [source setup instructions](../README.md#build--run-from-source)
  for requirements.

Standalone packages work without a Workshop installation.

### Command examples

These examples run from a source checkout. With a packaged version, replace
`uv run rnw` with `./RandomNewWorld --cli` on Linux or `rnw.cmd` on Windows.
`CODE` and `WORLD_ID` are placeholders for your world code and library world ID;
replace the example paths with your own.

```sh
uv run rnw world-code --preset small_continents --seed 42
uv run rnw world-code --seed 42 --names name_lists.json --edits edits.json
uv run rnw world CODE --names name_lists.json --edits edits.json
uv run rnw world CODE --mod-dir "/path/to/1444 - The Dawn of Discovery"
uv run rnw world CODE --out /path/to/mods
uv run rnw world CODE --world-file /path/to/world.rnworld
uv run rnw reroll CODE --part peoples
uv run rnw worlds
uv run rnw export-world WORLD_ID /path/to/world.rnworld
uv run rnw import-world /path/to/world.rnworld
uv run rnw draw-map WORLD_ID countries countries.png --reveal
uv run rnw search-atlas WORLD_ID gold --reveal
uv run rnw annotate-world WORLD_ID --notes "Try with friends" --tag coop --starred
uv run rnw undo-roll WORLD_ID
uv run rnw world-visibility WORLD_ID --show-new-world
uv run rnw world-visibility WORLD_ID --hide-new-world
uv run rnw candidates candidates.png --code CODE --count 6
uv run rnw generate-queue codes.txt
uv run rnw verify-world WORLD_ID
```

To choose continents from the command line, put settings such as these in a JSON
file and pass it to `rnw world-code --settings FILE` or `rnw newworld --settings FILE`.

```json
{
  "schema": 1,
  "continents": {
    "america": true,
    "africa": {
      "preset": "supercontinent", "morocco": "restore", "mamluks": "damascus",
      "keep": ["ETH", "ZAN"]
    },
    "oceania": {"preset": "archipelago"}
  }
}
```

Use `true` for a continent's defaults and `false` to keep its original map and
societies. For Africa, the other Morocco values are `emirate`, `castile` and
`granada`. The `mamluks` choice defaults to `restore`. `keep` lists the African realms to
keep on generated land (`ETH` Ethiopia, `MAL` Mali, `ZAN` Kilwa, and `MOR` Morocco in the 1444
start only; empty by default, and needing algorithm epoch 65 or later). Regional `new_world`,
`natives` and `resources` blocks override the continent's preset independently.
A generated world code includes those choices.

For `generate-queue`, put one world code per line in `codes.txt`. The command keeps
the mods in the library and stops on the first failure. Run `uv run rnw --help`
(or your package's equivalent) for generation, world-file, installation and diagnostics
commands. Commands use the normal application data directory unless you set
`--data-dir`, `RNW_DATA` or portable mode as described above.

## Reproduction, cache and releases

**For an ongoing campaign, keep its built world mod.** A code or compact world file
stores the recipe; making exactly the same world again also needs the original
generation algorithm, resolved settings and rolls, and game inputs.

RNW **1.4.2** uses **algorithm epoch 67**, 1.4.1 **epoch 66**, 1.4.0 **epoch 65** and 1.3.0 **epoch 64**. RNW 1.2.2 used **epoch 63**, 1.2.1 **epoch 62**, 1.2.0 **epoch 61**, 1.1.0 **epoch 60** and 1.0.0 **epoch 59**. An epoch identifies a
generation algorithm, so the same code can produce different worlds after an epoch
change. For development builds, a version number alone is not enough to identify the
algorithm. Older output is not silently migrated. The [version policy](adr/0003-versioning.md)
explains the technical rules.

The local cache checks the algorithm, the generator's own code and the relevant game
inputs before reusing work. It lives in `cache/land` of the data folder and keeps the four
most recently used continents (for rerolling resources or peoples), the land of the last
24 sketches and the area of the game's map that a New World replaces; older entries are
removed on their own. Deleting the folder is always safe: the next world makes them again.
Newer input records also track directory listings, so they detect game patches that
add scripts as well as changes to existing files. Older records still open, but records
without directory listings may miss added files; a full reproduction check is stronger.

Get released packages from [GitHub Releases](https://github.com/Sir-Starch/eu5-random-new-world/releases)
or the [Steam Workshop hub](https://steamcommunity.com/sharedfiles/filedetails/?id=3829217331).
For platform and campaign limits, see [known limitations](known-limitations.md).
Implementation details and dated verification evidence are kept in the
[GUI design](gui-design.md) and [claims ledger](research/claims-ledger.md).
