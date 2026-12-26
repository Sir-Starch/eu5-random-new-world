# Changelog

## 1.4.2 — 2026-12-26

- Smooth African coasts near required connections so a narrow part of the generation area
  cannot produce a straight-edged peninsula, as in the reported “Drywall Knife” south of Sardinia.

## 1.4.1 — 2026-12-15

- **Sea areas stay where their water is (epoch 66).** Exploration in EU5 targets a sea area and
  starts from the port nearest to it. With Africa replaced, a generated region could take a
  vanilla region key from far away, along with that region's coastal sea areas. Those areas
  still held their own vanilla water elsewhere. For example, the Azores' and Madeira's areas
  covered part of the Red Sea, so Yemen's explorers were sent to sail from Iberia. A vanilla
  sea area that keeps water of its own now names only generated water next to that water. Any
  other piece becomes a new area with the same parents. Ocean areas that cross the map's seam
  (the Pacific's) are now centred in the Pacific instead of the middle of the map. Remainders of closed ocean keep the area the hierarchy gave them, and the export rejects
  any written sea area whose generated water lies apart from its own.
- **Countries keep knowing the seas they knew (epoch 66).** When a whole sea was replaced, its
  start knowledge used to go to one generated area, or vanish if the country already knew that
  area. Yemen lost the Red Sea and the Arabian Sea this way. Every generated sea area that now
  lies on the old sea's water is known instead, so Yemen knows the water off Aden again.

## 1.4.0 — 2026-12-10

- **African coasts and required connections (epoch 65).** Dry bridges and strait crossings
  can reach different shores of the Iberian mainland. Local approaches preserve the seeded
  northern coast and the sea room around retained islands. A strong Fantasy shape fits
  around required links to Iberia and Asia before land is formed, with room for its bays
  and headlands instead of straight cuts along the canvas.

- **Terrain-driven wastelands and longer impassable ridges (epoch 65).** Each generated
  continent gets its own natural wasteland budget from its relief, climate and vegetation.
  Mountain wastelands cover more high ground and can grow into one impassable location across
  climate and vegetation boundaries. **Wasteland** scales the continent's natural budget from
  0 to 200%, with 100% as the default. Painted wastelands are applied separately.

- **Forced Iberian strait crossing for Africa (epoch 65).** Added a new mutually exclusive
  option for Africa (`"iberia_connection": "strait"`, **Require strait crossing to Iberia**),
  alternative to the land bridge to Iberia: keeps the Strait of Gibraltar open to ships between the
  Mediterranean and the Atlantic while guaranteeing a narrow strait and army crossing in
  `adjacencies.csv` between southern Iberia (`andalusia_area` / `granada_area`) and generated
  Africa. The coast forms closer to the crossing while keeping its seeded outline. Where the
  shoreline is farther away, the approach widens into a peninsula.

- **Support EU5 1.4.10 (Steam build 27086590).** Recognize the updated map-contract fingerprint
  after the `location_templates.txt` update, keep the new `trans_saharan_trade_geography`
  scripted geography (`Across the Pillars`) in generated African worlds via the positional region
  remap, and refresh the pending epoch-65 reference world digest.

- **Fantasy shape in Africa and Oceania (epoch 65).** A strong Fantasy shape now guides the
  outline farther from Africa's required shore connections and more clearly groups Oceania's
  archipelagos along the fantasy outline while keeping distinct islands.

- **Earlier epochs with America and another continent.** Generating America alongside Africa or
  Oceania at epoch 64 or earlier no longer fails with `Unknown ordinary resources in america` after
  the non-native resource pool additions: the epoch-65 non-native resource fields are omitted from
  America's regional weight map when running an older epoch.

- **Habitable Maghreb coast for sparse or peninsular shores (epoch 65).** When Africa's generated
  shore across from Iberia lies inside the desert belt with sparser or peninsular locations (such
  as seed 1), the Mediterranean shore vote now extends its reach to cover about 140 pre-wasteland
  African cells near the crossing (capped at 1040 px) instead of stopping at a fixed 440 px, so
  Morocco's 86 holdings are not forced into desert.

- **1444 — The Dawn of Discovery scenario (epoch 65).** Generate America, Africa and Oceania
  for the 1444 start, with simulated prehistory from 1144 to 1444. Select the scenario on the
  World tab or pass the installed scenario with `--mod-dir`. Load the scenario mod above the
  generated RNW world in your playset.

- **Keep Morocco in the 1444 start (epoch 65).** Morocco holds nothing in Iberia in **1444 — The
  Dawn of Discovery**, so a generated Africa removed it with no way to say otherwise. **African
  realms** now offers Morocco in that start, off by default like Ethiopia, Kilwa and Mali: its
  record, people, towns and markets move onto 47 generated locations across the water from
  Iberia, and Castile knows its new capital. In a settings file and a world code it is `MOR` in
  Africa's `keep` list.

- **1444 worlds with a taken country tag.** A world of the 1444 start could stop with
  "Extraordinary societies: The organizations repeat or lack a planned confederation" when a
  generated country drew a tag that the mod only mentions in its setup (`COH`, listed in the Holy
  Roman Empire). Such tags are no longer given out; 1444 worlds may therefore name their
  generated countries with other tags than before. 1337 worlds are unchanged.

- **First-launch update summary and versionless Workshop title.** Launching an updated generator
  version for the first time now opens a brief “What’s new” dialog in both the Tauri and classic Qt
  windows with a short summary of the release, a link to the detailed GitHub patch notes, and a
  toggle (also available in Settings) to disable future update popups. Starting with the next
  release, the Steam Workshop title drops the generator version number (`[RNW] …`) so it is never
  mistaken for a supported EU5 version.

- **Africa protects retained islands, non-joinable coasts and Mediterranean sea links (epoch 65).**
  Retained European and Asian islands (such as Malta, Pantelleria, Sicily, the Balearics, Cyprus,
  Socotra and Farasan) and non-link mainland shores (such as Valencia, Murcia, Portugal and the Gulf
  of Aqaba) now keep their coastal water buffer unconditionally in both noise and Fantasy Africa
  generation, and at most receive a thin pedestrian strait crossing when strait links are active.
  Closed-basin strait routing and export validation verify that every retained Mediterranean island
  and coastal holding keeps navigable sea connectivity to the Mediterranean sea network.
  The guard does not stand in the way of the shores Africa joins: an impassable inland wasteland of
  Asia's mainland is no protected shore, a Fantasy Africa is still laid against its border, a land
  bridge starts only where land may lie, and water too small for a lake does not veto a bridge.
  Without this, sketches and generation could stop with no approach to Iberia or Asia.

- **The reason of a failed sketch run stays on the new-world page**, instead of only in a passing
  message, and the log records the sketched seeds and their world code.

- **Native Linux distribution.** The x86-64 AppImage and the Arch User Repository package
  `eu5-random-new-world-bin` carry the generator, its Tauri window with WebKitGTK, and the
  classic Qt window. The AppImage can launch on systems without FUSE.

- **A lower memory peak.** The least memory a world needs (one thread) falls from 7.7 to 6.6 GiB:
  three steps of the construction, the bending of the cell borders, the check of the river raster
  and the carving of the river valleys, no longer hold whole-map 64-bit arrays. The worlds do not
  change by a byte, and the generator still asks for 8 GB of free RAM.

- **Established state laws, privileges, reforms and starting holdings (epoch 65).** Starting
  generated states now use strict engine-gated laws (`marriage_law`, `heir_religion_law`,
  religion-specific laws such as `sharia_law`, and no template policy names left alongside
  replacements), initial estate privileges, precedent-selected reforms, fortified capital seats
  (`stockade`), and rural resource villages (`forest_village`, `farming_village`,
  `fishing_village`, `market_village`). Worlds of epoch 64 and earlier are byte for byte unchanged.

- **Drawn America in shared worlds (epoch 65).** A coastline served entirely by a protected
  ocean passage now uses that ocean's sea areas. This fixes generation failures when a drawn
  America shares the map with another generated continent.

- **Paint wastelands in the land editor (epoch 65).** A new ground kind, **Wasteland** (key 7,
  violet in a picture painted elsewhere), marks impassable land, and the generator gives it the
  biome of its place: dunes or rocky plateaus in the dry belts, tundra and taiga wilds in the cold,
  jungle hearts in the wet tropics, mountain wastes on high broken ground, from the climate,
  vegetation and ground it makes there. Each painted area is **one location**, however large: its
  cells take the climate, vegetation and terrain most of the area has, so a great desert costs one
  location instead of dozens. It splits only where it spans climates the game draws differently and
  each part is as large as the game's own largest wasteland. A stroke thinner than a location is
  still one wasteland, two areas painted apart stay apart, land the wasteland walls off from every
  coast becomes part of it (the editor's check says how much). At most half of a drawing's land
  may be painted as wasteland. Both windows have the brush. The feature requires epoch 65.
- **A continent that must join Asia or Iberia lies against it (epoch 65).** With **Require a
  land connection to Asia**, **Require a connection at the original land border** or **Require
  the land connection to Iberia**, the land used to lie wherever the noise put it and a bridge
  crossed the sea from there: a worm of up to 57 locations, or a straight ridge. Now the shore
  draws the land to itself when it is made: a noise land is lifted towards the shore and no coast
  margin holds it off the shore, so the continent's mass forms beside Asia or Iberia, and the
  Fantasy continent is laid with its coast against the shore and may reach it. A bridge is left
  only for the last locations: of 107 bridges measured (the four noise presets and the Fantasy
  continent, four seeds each, joining Asia, Iberia or both) 93 are no length at all; none in the
  noise worlds is longer than 1.2 locations, and three of the Fantasy continent's are longer than
  3 (6.2, 8.5 and 11.9: its mask fits nowhere against that shore at any size, and the bridge
  reaches the rest of the way). The price is size for the Fantasy continent: about two thirds to the whole of its
  usual side when it is pressed against the shore. A landing
  the seed may add (the Arabian one beside the original border, a strait's) is made only where the
  continent is within 3 locations of the shore, in every Africa of epoch 65, whatever it must join:
  a seed whose continent lies farther leaves it separated by sea, as the option allows, instead of
  a worm. Worlds of epoch 64 and earlier, and worlds without Africa, are byte for byte unchanged.

  The land also no longer leaves slits of sea along the shore it joins. A generated coast is
  ragged and the retained shore is straight, so pressing one against the other left pockets and
  channels a few pixels wide: no sea, and no way to a location. Water that no disc of 6 pixels
  fits in, within 12 pixels of both the land and the retained land, is now land (the closing of
  the two together), after the coasts, after each strait and after the bridges; a gulf, a strait or
  a lake between them is wider and stays. The edge of the zone the shore pulls the land from is no
  longer cut along the coast margin's hard edge: that cut made one-pixel seas that a strait could
  not remove, so the strait was cut again and again (Africa's land took 31 s instead of 8). On
  the Fantasy world of seed 1007 it closes 565 pixels in 29 places along the Arabian shore (the
  largest 346 pixels), out of 4.1 million pixels of sea.

  The map in the window no longer shows strips of sea between the generated land and the land kept
  from the game. The window paints the kept land from the world's picture, a pixel to every eighth
  of the map, and the generated locations a cell to every fourth: a cell of the kept side could look
  at a pixel of the generated land and was painted as sea, a cell wide, where the finished world has
  no water (at Sinai in that world, 63 cells in 30 strips). A cell of none of the world's locations
  between a cell of one and a kept cell is now kept land: next to the generated land the whole
  box of that world has 129 kept cells painted as sea, 15 after (and 14 cells of water painted as
  kept land in 12 557, which the picture's eighth of the map gives anyway). The world's files do not
  change.

- **Continent sketches are larger and show their progress.** The sketches fill the window's middle
  in as many columns as make them largest. Each shows its share while it is made, and for several
  continents the map as far as it is done; a sketch that is finished can be chosen or queued while
  the others are still made, and **Cancel** keeps the finished ones. The six Fantasy masks are made
  in the order of the sketches' numbers, so the first is ready long before the last. The classic
  window's sketch dialog is larger. The bar of a sketch of several continents is no longer a
  step for each continent (0 %, 33 %, 100 %, in the first of which most of the time passed): the
  plan of the map and each continent's stages (the relief, the coasts, the straits, the shaping,
  the bridges and the fantasy mask) tell how far they are, and each part is as long on the bar as
  it takes (the plan about nine seconds, a continent from five to sixteen), so the bar moves
  steadily and its share says how much of the time is left. No world byte changes.

- **Your own names and raw materials (epoch 65).** The **World** tab has a **Your names and
  marks** section: a list of names for each of locations, provinces, areas and regions, one name on
  each line (or imported from a text file), which the peoples draw first before the generator
  invents any. The lists belong to the settings: a new seed, the queue and *New world with these
  settings* keep them. A finished world has an **Edit** tab: in the Tauri window pick a raw
  material and paint locations on the map (a stroke that starts on a marked location takes the marks
  back), and rename the location, province, area and region around a pinned location; the classic
  window finds locations by name. Nothing changes until **Apply as a new version**, which makes a
  version of the world on the same land. By default marks are written into the finished world's
  own files in a couple of seconds, giving the very files a rebuild would write (the population,
  peoples, countries and history do not read the resource); **How to apply** offers making the
  world again instead, which renames, worlds of another release and changed files need, and says why when the
  first is off. A location that holds one of the exceptional resource places (a rich lode or
  fishery) keeps its resource and cannot be marked. Marks and renames belong to one land: a version keeps
  them, a new seed or other land settings drop them, and a page opened from an edited world says it
  carries them. A name is written as typed in every language (letters of other scripts stay
  as they are; Latin letters are written in each language's script as generated names are; its
  words are joined as each language joins words) and
  cannot contain characters the game reads as markup. The documents are kept in the world's
  folder, its world file and a transfer; the world code carries only their ids, and the command
  line takes them with `--names` and `--edits`. Not with the real Americas. Worlds made without
  either are byte for byte unchanged.

- **Resources by family.** **Advanced → Resources** groups the sliders into food and animals,
  cash crops and luxuries, metals, stone and fuel, forest and gathered goods, and precious goods;
  each group folds, counts the sliders that differ from the world type and puts them back in one
  click, a filter finds a resource by name, and a continent's non-native resources fold inside
  their family. The classic window shows the same families.

- **Fantasy continent world type (epoch 65).** A continent invented for the world, with the ragged
  coasts, inland seas and island chains of a hand-drawn fantasy map, becomes the land itself,
  every bay and island of it: no land share, noise or centre reshapes it. It is laid whole inside
  the continent's area, as large as fits a coast margin from the area's edge and the map's frame,
  so nothing of it is cut off, and it holds at most 46 % of the area for the location budget. An
  invented continent whose land would run into the edge of its own picture is passed over for
  the next one, here and in the land editor.
  America, Africa and Oceania may each be one. **Advanced** hides the settings that do not shape
  it and the World tab its quick **Land** choice; Random and Total Chaos never draw it. Inventing
  it takes about half a minute a continent.

- **Fantasy shape for every continent (epoch 65).** **Advanced** has a **Fantasy land** group for
  America, Africa and Oceania alike: its **Fantasy shape** gives the continent the shape of a
  fantasy land invented from the world's seed, from a hint at low values to the shape itself at
  100 %. The world type and the other land settings still apply: the amount of land is the world
  type's, its noise roughens the coasts and fills the shape, so islands and archipelagos gather
  inside the fantasy coast without joining into a great landmass and a supercontinent becomes a
  larger fantasy land; lakes, margins and everything after the land are made as always. It is
  off by default, and a world code carries it. It adds about half a minute a continent. Not with
  The Wall, Omerika, the real Americas, the Fantasy continent world type or a drawn land.

- **Invent a fantasy continent** in the land editor (both windows), a block of its own at the
  top of the side panel. The generator invents a continent no map has: whole continents,
  archipelagos and broken coasts with fjords, inland seas and curling bays, a new one each time.
  It comes onto the sheet as a layer laid whole inside the area, as large as fits, to move,
  resize and paint on. It takes about half a minute on a six-core processor, with no graphics
  card, and shows a bar and **Cancel**; the last twenty stay as pictures in the generator's data
  folder (`fantasy-lands`). A world made from one is an ordinary drawn-land world and keeps its
  picture, so no world and no epoch changes. The model comes with the generator, which makes the
  Workshop item about 337 MiB.

- **World resource pool and non-native resources (epoch 65):** each generated continent
  (America, Africa, Oceania) now has an **All world resources** switch on the World tab and a
  collapsible **Non-native resources** section in **Advanced → Resources**. Leaving it off
  keeps the continent's native base-game pool (0× for missing goods), turning it on enables all
  49 ordinary base-game raw materials at 1× (which Total Chaos respects when drawing America's
  settings), and individual missing resources (such as Alum on Oceania or Horses/Wheat in
  America) can be added or tuned independently using worldwide matching climates and terrain.
  Earlier epochs keep the continent-only pool unchanged.

- **Starting discovery in generated Africa (epoch 65).** The Mamluks, Morocco and any
  other restored African realms start with their own new provinces explored.

- **Layers in the land editor.** A picture used to be stretched or centred into the sheet when it
  was imported, so a mask that did not fit could be neither moved nor made smaller. The editor now
  keeps layers, in both windows. A picture from a file, a ready, famous or sketched land and the
  terrain **Add terrain** makes each come in as a layer of their own, and you can add layers and
  draw each land, range or lake on one. The **Move** tool (V) drags a layer and resizes it by its
  handles (Shift frees the proportions), the **Position and size** numbers do the same exactly, and
  *Original size* and *Fit to the area* put it back or fit it; a layer can be hidden, renamed,
  duplicated, merged into the one below, reordered by dragging and deleted, each with an undo. A
  layer keeps all of its picture while it lies partly off the sheet, so nothing is cut by moving it
  and nothing is lost by shrinking it. The Sea kind covers what lies below it (bays and straits);
  the eraser clears the layer. The generator still gets one picture, the visible layers together,
  and drafts keep every layer of every continent. The classic window has the same layers.

- **Famous lands whose map is cut run to the edge of the canvas.** Westeros (cut at its north) and
  Ansalon (cut at its south) are meant to run on to the edge of the picture, but the editor kept a
  coast margin off the top and the bottom of the canvas as well, so a strip of sea six sheet pixels
  deep was left between the land and the edge. The generator keeps drawn land off the side edges
  and the border of the area only (the editor's own check says the same), so those two lands now
  lie against the top or the bottom edge; with the Americas' canvas, Westeros starts on row 0 and
  Ansalon ends on row 1023 of 1024, and the generator's drawn-land stage keeps every pixel of
  both. Tamriel, Kalimdor, the presets and any other land are laid exactly as before.

- **Cleaner sea cells (epoch 65):** generated sea cells are no longer cut as right-angled tiles.
  The game draws a border between locations as a smoothed curve, so a tile with square corners,
  stairs or a row of tiles along a coast was drawn as another shape than the locations lens
  shows, and the lines left gaps where they met. Open water is now divided into relaxed cells
  with obtuse corners, and the edge of a generated ocean is no longer treated as a shore, which
  removes the columns of square cells and the short stubs of cells that ran into closed ocean.
  Thin arms of closed ocean a few pixels wide that were left between generated cells (a strip of
  impassable water where the cells should simply be neighbours, usually round islands) are now
  given to the generated water. Worlds that bring Africa or Oceania no longer get one winding
  sea cell along the polar edge or a cell stretched across the Pacific beside islets that the
  game keeps: coasts of land without a port need no port from a cell, and a shore that no
  generated land can serve goes back to the retained water beside it (largest cell 4.6 times the
  median instead of 30). Earlier epochs make the same worlds as before.

- **Historical formables and regional decisions (epoch 65):** respect required religions alongside cultural gates when rebinding formables (explicitly disabling tags whose culture-and-religion combination does not appear), stop disabling large-territory formables on generated continents when their people hold at least a six-location zone core, and scale area location-count thresholds in reused decisions such as `maghreb_masters_of_the_sahara` to the generated area's size.

- **A kept country brings its fields (epoch 65).** The Mamluks, Morocco and the African realms now
  get farmland where their 1337 holdings had it, wherever the generated ground can be farmed (no
  desert, and a climate and terrain the game itself farms). Generated land otherwise starts without
  farmland, which left Egypt's population short of food on grassland.

- **Morocco and Mamluk habitability (epoch 65):** anchor Africa's Iberian-strait and Sinai–Delta shores toward habitable Mediterranean grassland and select, pair and place capital holdings for Morocco and the Mamluks by terrain population capacity and farming potential, keeping starting populations within local capacity instead of stranding them on desert. A kept country's holdings are no longer forced to be one stretch of land: a habitable island or far shore within two wet cells of the holding now competes with far or poor land (each wet cell costs as much as a middling stretch of ground, and an island of fewer than three locations pays more), so Morocco no longer winds a thin corridor into the interior past good islands that lie nearer Iberia.

- **The preview map now shows Morocco and the Mamluks** when they keep their holdings in a generated Africa: their land is coloured by country on the Countries layer, and they appear in the hover panel, the legend, the search and the country counts of both windows, under the names the game gives them in each language.

- **Africa's states are better spread** (algorithm epoch 65). A continent's hearths now follow its planned state share and each hearth's domain carries its own part of the state land, so Africa's states no longer cluster around one or two hearths: the largest cluster of landed locations falls from about a half to a third and the largest overlord bloc is about a fifth smaller on average. Africa's default **Land in states** is 250 ‰ (443 before) and the slider keeps working above it. Epoch 64 and earlier codes still make the same worlds.

- Make location sizes change gradually where generated Africa meets the Old World. A generated
  desert location no longer lies beside a Levantine or Arabian one many times smaller: the
  locations along the border start from the size of the retained ones they touch and grow toward
  the planned size over a few hundred pixels, while the land beyond keeps its locations. This is
  part of algorithm epoch **65**; earlier epochs make the same worlds as before.

- **Optional African realms (`africa.keep`, off by default):** a generated Africa can keep Ethiopia, Kilwa (`ZAN`) or Mali (`MAL`) beside Morocco and the Mamluks. A kept realm keeps its real record (tag, ruler, dynasty, characters) and its dynamic events, and its 1337 society (pops, towns, markets, institutions and buildings) moves onto connected generated holdings reserved before the peoples are built, on ground that suits it (Ethiopia on highland away from the sea, Kilwa on a tropical shore, Mali on tropical land). Its vassals are dropped. Generation stops with a message naming the realm when the land has no such site. Both windows offer them as an **African realms** group under Africa's Morocco and Mamluk choices, with a check box for each realm named as the game names it in your language. The setting is part of a world code only when it is used, so every existing code, settings document and world is unchanged; it needs algorithm epoch 65 or later and adds no epoch.

## 1.3.0 — 2026-11-26

- **Generate Africa and Oceania alongside or instead of America**, in one world and one mod. Each continent has its own world type, quick questions, Advanced settings, whole-map sketches and drawable sheet in the land editor; **Keep the real Americas** can run alongside generated Africa and Oceania.
- **African boundaries and starts:** four choices for Morocco's Iberian holdings (**Keep Morocco** by default, restoring 86 African holdings with their 1337 pops, towns, markets, institutions and buildings), **Keep Mamluks** (68 restored African holdings) or **Independent Sultanate of Damascus**, optional or required land bridges to Asia along the Arabian shore or the original frontier, an optional **Allow a land connection to Iberia (no strait)** that closes the Mediterranean, continuous Mediterranean sea areas, and released open-Atlantic island sites.
- **Natural wastelands and river-first geography:** impassable wastelands are planned across dunes, plateaus, hills, flat wilds and mountains by climate and ground; active coasts raise cordilleras, seasonal rainfall drives drainage before cell partitioning, locations are sized by climate and ground (with regional **Normal** spacing for America, Africa and Oceania), raw materials pool over broader vanilla classes, and **Keep a sea route around the world** opens a channel through generated land when needed rather than reserving a southern map band.
- **Compact sea cells, playable cities and plan-based populations:** open water uses a regular grid with local shore and strait partitions; passable land locations stay below the engine's city-grid limit (15,000–20,000 px); populations follow each cell's planned area rather than its grown pixels; marriage and heir religion laws and Australian reforms match vanilla conditions; and retained rivers cut from their sources end cleanly at the replaced continent's edge.
- **Window rework, Terra Incognita appearance and Proton Experimental:** nine-phase progress tracking, lit-sheet physical maps, the aged-chart **Terra Incognita** appearance in the Tauri window, full feature parity in the classic Qt window, an `icuuc.dll` forwarder so the classic window opens under Valve's Proton Experimental, and disabled numpy huge-page requests to stop machine-wide export stalls.
- **Targets EU5 1.4.\*** (latest verified: **1.4.9 / Steam build 26655995**); most patches within the 1.4 branch work without needing a generator update. Algorithm epoch **64**: a 1.2.2 code can make another world at epoch 64; turn on **Experimental features** in Settings to choose epoch **63** (1.2.2), **62** (1.2.1) or **61** (1.2.0). Existing worlds and saves are not rewritten or migrated.

The entries below describe each change in detail.

- Tune **Normal** land for America, Africa and Oceania to bring the number of
  playable locations closer to vanilla. Each continent has its own default
  spacing. The **Location size** slider still lets you make finer or coarser maps.

- Smooth relief and material transitions on both sides of generated African land
  connections to Asia and Iberia. Grow restored Morocco and the Mamluks as
  connected territories around their retained holdings.

- Extend Africa's canvas to the Arabian shore. Land connections to Asia can vary
  in location and shape, or be absent when optional. A new sub-option guarantees a
  connection at the original land border and allows a second one elsewhere.
  **Keep Mamluks** enables both requirements by default.

- Release the small open-Atlantic island sites when generating both America and Africa.
  New shores and sea cells can cover their old positions. Sites between the generated
  regions become part of the surrounding sea.

- Keep the Mediterranean together when generating Africa. Its new sea cells join the retained
  Mediterranean areas along the new coast and share the game's name for the sea. The existing
  names of its bays and sub-seas stay with the waters they describe.
  Water that connects only to these new Mediterranean cells joins their basin too.

- Align retained land in the map viewer to the full width of the world, including across the
  Pacific wrap. The viewer also reads existing worlds whose atlases recorded the crop width.

- Keep reserved Oceanian archipelagos together on the Pacific side when generating America.
  Groups that must move keep their shape and can shift west or along their meridian. When both
  continents are generated, new outlying island groups use water connected to Oceania's shelf.

- Divide **the sea into compact, even cells**. Generated sea cells were cut like land cells:
  crooked outlines, tails, some cells touching a dozen neighbours and huge cells that reached
  across a strait, so that a ship could be on both sides of it. The sea now uses a regular grid
  in open water, with a local partition along shores and through narrow straits.
  Small islands and their groups sit inside the ordinary grid. One cell can contain several
  islands or touch part of a larger island. Where two sea cells compete for a port, the generator
  can shift their shared straight border before it needs to fold or divide a cell. This also
  applies after small pieces have been attached at regional joins. The new division applies
  to epoch 64.

- Add the option **Allow a land connection to Iberia (no strait)** to Africa's block, with a
  sub-option **Require the land connection to Iberia** that makes it certain, as the Asian link
  is. Iberia always kept the Strait of Gibraltar; now a world can join Africa to Iberia by land
  where the strait is, and the Mediterranean then has no way out to the Atlantic (an inland sea).
  Allowed, a world draws the link with a chance of 35 in 100 and then has no strait; required,
  every world has it. The bridge is built like the Asian one, a winding body of land, but it ends
  only on the coast of the strait (Andalusia and Granada: Gibraltar, Algeciras, Tarifa, Marbella,
  Málaga, Almería) and keeps away from Portugal, the Levante and the Balearic Islands; the export
  stops if it does not join that land. With the Asian link as well, the Mediterranean is shut at
  both ends, and the export now accepts water that no open ocean reaches. Where the world keeps a
  sea route round it and has no other, a narrow channel is cut elsewhere through the generated
  land. Off (the default) changes no world: a fixed seed writes the same files as before.

- Fix **the sea route round the world cutting a location of land into sea** stopping the export
  with "The generated land cells do not come before its water cells". A location turned into sea
  kept its number among the land, which the plans of the wastelands and of the peoples read the
  world by; the world is now numbered again, land first, as the generator numbers it. The step
  turns locations into sea when a world leaves no route round it, which happens where the route
  ran through the Mediterranean and the land connection to Iberia closes it.

- Keep **every passable location small enough for the game to draw a city on**. Opening the
  details of a generated city of 28,154 pixels ("City of Sara") crashed EU5 on the spot, twice:
  the game lays a town or a city out on a grid whose scratch space lives on a worker thread's
  4 MiB stack, and this one needed 4.4 MB. A location becomes a city by its people alone, so the
  size of every land location has to stay under the limit, not only of those that start with a
  rank. Worlds had 50 to 92 locations above 15,000 pixels (up to 56,000; vanilla has 20 in 21,000,
  with nobody living in them). The cells now grow as before, and a cell that grows above 15,000
  pixels is given a second seed and the cells are grown again, so none is cut across; the cells at
  a polar edge, which are wastelands, stay as large as they grew. Of seven worlds measured the
  largest location is 13,285 to 16,246 pixels (up to 56,000 before), with 1 to 2 % more locations,
  the median size and the contrast between neighbours as before. The export now stops if a passable
  location is above 20,000 pixels.

- Make **a location's people follow the plan, not the pixels**. A generated location held people
  at least in proportion to its area (within its climate and topography, population grew as the
  area to the power of 0.7 to 1.2 in six worlds), so the cities and towns lay among
  the largest locations of the world (the 0.67 to 0.92 percentile by area, vanilla America's
  0.15) and up to a fifth of all people stood in cells above 10,000 pixels. Vanilla's larger
  locations hold alike or fewer people (America −0.39, Africa +0.18, Oceania −0.05). The planner
  now records the area it asked of every cell, and the people are counted on that area, relative
  to the median of the cell's class, to a power taken from the continent it stands for, instead of
  on the pixels the cell grew to. In six exported worlds the slope is −0.43 to −0.23 in the
  Americas, −0.27 to +0.16 in Africa and −0.24 to −0.01 in Oceania; the cities and towns lie at
  the 0.28 to 0.62 percentile, and the share of people in cells above 10,000 pixels fell from up
  to 21 % to up to 8.5 %. The population as a whole, the number of cities and the uninhabited
  share are as before; the spread of the people within a class is a little narrower (standard
  deviation of log2 population 0.9 to 1.2 against 1.1 to 1.5). Existing worlds are not changed,
  including the generated cities that are very large.

- Give **Morocco and the Mamluks the society they had in Africa** when they keep their tags in
  a generated Africa. Their new African holdings were tribal ground, with no peasants, slaves,
  burghers, towns, market or institutions, so both countries began with a tiny, nearly equal
  income and a handful of levies, and collapsed (in vanilla they are among the strongest). Each
  holding now takes over one location the country owned there in the 1337 start: its pops, its
  town and its market, its institutions and the buildings the country owned in it travel
  together, the capital takes Cairo's or Fez's, and the rest pair by size to the best ground. A
  town setup that copies another (Cairo's, Fez's) is read with its base. Worlds without a
  restored country are byte for byte as before.

- Make **the sea route round the world** a part of the generation instead of a band of water along
  the southern edge. *Keep a sea route around the world* used to hand the last rows of the map to
  ordinary ocean locations, a solid strip of open sea behind the closed southern ocean, whatever
  the continents looked like. Now the generator looks at the finished continents: when the passable
  water holds a route that winds round the map (the map's wrap included) nothing is added; when it
  does not, for example because a tail of land reaches the polar edge, the cheapest generated
  location that completes one is turned into sea, a wasteland before land and the smallest first,
  and the rivers that ran into it end there as at a mouth. The choice depends on the shapes alone,
  and the finished water is checked again for the route.

- Stop leaving **a river without a source** at the edge of a replaced continent. Where a vanilla
  river's headwaters lay on land that a generated continent replaces, its remainder stayed with
  no source and the game logged "River source not found" at the start (10 pixels in the east of
  the Old World's far north). Such a remainder now
  ends where the replaced land begins. Worlds whose replaced land cuts no river are byte for
  byte as before.

- Give **every generated country its marriage and heir religion laws**, and keep the Aboriginal
  peoples of Oceania off the Polynesian monarchy. The game logged "has no marriage_law" and "has
  no heir_religion_law" for each state written without a template (17 in a world of three
  continents), because the law reader ignored `!=` in vanilla's marriage law and could not read
  its heir religion law's succession and `or`/`not` conditions; it reads them now. A state of an
  Australian culture took the first template of its level, `polynesian_monarchy`, whose
  `wayfinders_reform` needs a Micronesian or Polynesian culture, and the game removed it at the
  start ("Removing invalid reform", 15 states). A template with a reform now goes only to the
  cultures vanilla gave it to. Worlds of America alone are byte for byte as before.

- Ask the **quick questions of every generated continent**, not of America alone. Land, Native
  peoples, Native states, Extraordinary peoples, Historical turbulence and Gold and silver now
  stand in the block of Africa and of Oceania as in America's, in both windows, and each answer
  is counted from that continent's own type (Africa and Oceania start with their own share of
  land under states, so "Normal" is theirs). They set the same controls that Advanced already
  held for each continent, so settings, world codes and worlds are unchanged. The help texts of
  Land and Native peoples say "the continent" instead of "America" in every language.

- Add a **Terra Incognita** appearance to the new (Tauri) window (Settings, Appearance): an aged
  chart under lamplight, with paper grain and foxing over leather-dark panels, double gilt frames
  with engraved corners, brass-plate buttons, a gilded primary action and serif small-cap
  headings. An empty view becomes a graduated chart with rhumb lines and compass roses. All
  pictures are our own drawings, and its drop-down lists are drawn by the window instead of the
  system's white list; it is kept per machine like the dark and light ones. The classic window
  keeps following the system's colours. Its name is the game's own word for the concept in every
  language.

- Stop **generation errors in worlds with Africa**. A land bridge from Africa to the European
  coast could shut a bay of water off round a retained islet, or leave a pocket of the Levant's
  coast with no sea of its own to lead out of it, and the export ended with "Sea cutout at cell
  N has no coast or retained sea", "sea cells cannot be reached by sea" or "Old World sea
  boundary cannot reach an open ocean area". Such a bridge is now refused and another site is
  tried. Two checks no longer fail a sound world either: a native people of the culture Pende
  or Teke (the check for removed locations read the culture as the location of that name) and
  a land location that reaches a port only through the retained land beside it. Of seven seeds
  of the all-continents selection five stopped before and all seven generate now; the output
  of a world changes only where a bridge is refused.

- Stop the export from stalling the whole machine. numpy asked the kernel for huge pages on every
  large array, and with the usual kernel setting the allocating thread then reclaimed and
  compacted memory itself: a full export stalled every task for 1.2 s in bursts. The request is
  switched off; the same export stalls for 2 ms and takes as long. No world changes.

- Redraw the **physical map** of the window (Tauri and classic) and stop it floating in an endless
  sea. The map is now a sheet on the window's own ground, with a faint graticule that moves with
  it, a soft shadow and a hairline along its edge, in the colours of the chosen appearance, so land
  cut by the picture's edge is no longer an island in open water. The relief is lit from four
  sides with a bounded grade that keeps the hue of the biome, and the height is smoothed over the
  land alone, so coasts are neither almost black nor burned out; rock and snow follow height and
  each climate's snow line (a hot range is no longer white); the water darkens from the shore in
  an even fall with exact, not blocky, distances. All the numbers of the light are in the shared
  style file, read by both windows. No world changes.

- Generate Africa and Oceania independently or alongside America in a single
  world. Both added continents have their own presets, detailed settings and
  local cultures, faiths and societies. Africa offers four outcomes for
  Morocco's holdings in Iberia, with keeping Morocco as the default.
  The Mamluks keep their Asian holdings and receive 68 new African locations
  by default. Their Asian holdings can instead form an independent Sultanate
  of Damascus.
  Selected continents share open oceans, including the southern waters.
  New coastal shallows follow the generated shore. Africa can form a
  seed-dependent land connection to Asia or a navigable strait crossing to
  Europe. A checkbox makes the Asian connection required.
  Land contacts continue the retained relief and biome. Expanded American
  coasts and Pacific island groups use the shared ocean. Regional worlds
  keep a sea route round the world by default, with an option to disable it (below).
  Eurasia and Greenland keep a canvas of their own with the bays and passages
  their shores enclose, and the water Africa would have claimed north of its own
  generation limit stays Eurasian, so a generated continent cannot enter them or
  lie beside northern Europe. Worlds with fewer continents follow the same rules.
  Every selection of Africa and Oceania, alone or with America, generates again: an Oceanian island group is never placed beside impassable retained
  water, where its sea would be cut off, and a leftover piece of an old ocean stays
  open ocean instead of joining a neighbouring continent.

- Stop the generated Africa from leaving its old coast behind in Asia's seas. The game files the
  Red Sea, the Gulf of Aden, the Nile's mouths and Morocco's Atlantic coast under Asia or Europe,
  so they used to stay whole although only African shores lay beside them: the border of
  those sea locations followed the vanished African coast, and the islets of that coast stood as
  sea locations of a few pixels in the retained water (the three small circles at Sinai's tip, one
  at Bab-el-Mandeb). In every world with Africa or Oceania, a coastal sea that washes only replaced
  land now belongs to the generated continent, and a stray piece of a replaced islet or a small
  island among retained waters takes the colour of the sea round it. The export fails if a
  generated sea location below the least size has no generated neighbour.

- Make Africa's **land connection to Asia** a natural land bridge. It used to be a right-angled
  path with a thin straight apron, which left walls with straight edges on the generated coast.
  The connection is now a body of land along a winding, smoothed route (a long route is routed
  again through waypoints to either side of it, so it has no long straight stretch) that keeps
  clear of the domain's coast margin; it swells and narrows, flares where it meets the continent
  and the retained shore, has the irregular edge of every other coast and keeps a spine one
  location wide. The strait landing in Europe is built the same way. Where the generated land
  meets the retained ground, its height is now carried in as smooth averages of the retained
  heights instead of copies of the nearest shore pixel (which drew parallel streaks and
  rectangular steps), and retained ground that the generated sea has cut through high land (only
  that, never an installed coast) rises over the new shore only as steeply as the game's steep
  coasts, so it is no wall with a comb edge. The height and its weight reach the painted detail by
  interpolation, so no grid of two-pixel blocks shows beside the seam.

- Show where each continent lies. A world's map shows the lands it keeps from the game in grey
  around what it generated, so a world of several continents no longer looks like islands adrift;
  seen whole, it names America, Africa and Oceania, and the legend explains the grey. Worlds made
  before this are placed by their own picture. The library, the world's header and its details
  name a world of several continents by its continents and their types.

- Sketch Africa and Oceania. *Sketch continents…* is back in the new world's header, beside the
  land editor. With Africa or Oceania switched on, each of the six sketches shows the whole map:
  every generated continent planned and coasted by the same code as the world of that seed, over
  the lands kept from the game, so the world made from a sketch has the land it showed. A drawn
  America is laid on its area in the sketches. A disabled sketch or editor button says why. The
  land editor shows where its sheet lies in the world, on the chosen sketch or the game's map.

- Draw the land of Africa and Oceania as America's always could be drawn. The land editor has a
  switch in its header for the continents the world generates; each keeps its own drawing and its
  own draft, and a world made on drawn land of several continents is made from every one of them.
  The sheet of a continent in a world of several is the area its generation will really fill, cut
  from the world's own seed, so what is drawn fits what is made; the view of the world marks the
  areas of the other continents, and the sketch chosen for the world offers its land of the
  continent drawn as one more place to start from. A world code, the library, the sketches and a
  world file (`land_mask_africa.png`, `land_mask_oceania.png` beside America's `land_mask.png`)
  carry the images; worlds without drawn Africa or Oceania come out byte for byte as before.

- Speak of continents, not of the New World, in the settings that every continent has. *Distance
  from the Old World* is now *Distance from kept shores*: Africa and Oceania have it too.

- Rework the new world's inspector for several continents. The World tab lists America, Africa
  and Oceania, each with its switch and, while on, its type and its own choices in one place
  (America's basics and oceans; Africa's Morocco, Mamluks and connection to Asia) and its own
  *Reveal at the start*; the sea route and the lobby cover are shown once, under *The whole
  world*. The Advanced tab switches between the continents that are on and counts the changed
  values of each; *Reset all* now reaches every continent and keeps the World tab's choices.
  Texts that said *New World* for every generated land now speak of the generated lands.

- Show a world's progress as up to nine phases in the order they run (reading the game's map,
  generating land and seas, learning from the game's own lands, climate, naming, terrain,
  peoples, writing the mod, installing), each with how many of its steps are done and the
  steps that run now. Only the steps the world actually runs are counted: a world that keeps
  the real Americas no longer shows steps waiting forever, a world of several continents
  shows that it joins them into one map after generating them, and installing into the
  profile is listed. Steps say what they do; the selection-screen step now reads
  *Hiding the new lands on the country selection screen*.

- Support EU5 1.4.9 (Steam build 26655995), including Across the Pillars. When the game has
  unsupported map files, both windows show a compatibility message and keep the fingerprint
  in the diagnostics.

- Calibrate climate and vegetation from evenly spaced readings of vanilla land. The
  interiors of large desert locations now contribute in proportion to their map area,
  so suitable subtropical terrain develops broader dry belts.

- Speed up cell construction, terrain statistics and water painting with exact native kernels,
  omit discarded coastal statistics, and reuse the installed map's content-validated size
  calibration across new worlds. The same seed and inputs produce the same world files.
  Prepare the moved map as soon as island positions are fixed, and release the original
  rasters before the remaining geography work. Both windows show completed geography
  subpasses and estimate time from the measured dependency graph.
  Read script inputs natively with the same grammar, character spans and strict errors.
  Read wrapped raster windows directly in memory order, without rolling and transposing
  whole strips before the native kernels. Read road-network lists natively with identical
  records and errors, and start identity planning when biomes are ready while rivers finish.
  Run climatic wind transport in bounded native strips, retaining both seasons, every wrap
  pass and exact integer rounding.

- Make the **wastelands of a New World more than mountains**. Up to 1.2.2 the highest cells of the
  relief were the impassable locations, so every wasteland was a mountain, while the game's own map
  has impassable tundra and taiga, jungle, dunes, plateaus and hills as well (by area less than a
  quarter of the vanilla wastelands are mountains). The generator now plans them once the climate
  and vegetation of every location are drawn: it reads from your installation how much of each
  climate and vegetation the game's wastelands cover and how big they are, divides **Wasteland
  share** between flat wilds (tundra, taiga, jungle), dunes, plateaus, hills and mountains by that
  proportion, puts each where its ground and climate suit it (dry ground for dunes, wet lowland
  for jungle, the roughest highest ground for mountains; the ground is the one the game's
  locations most like it would have, as for the passable land) and grows it as units of the sizes the
  game's wastelands have: mostly small, a few huge. A wasteland can stand at the sea, as a fifth of
  the game's do, and each kind keeps the game's tendency to (flat wilds more often, hills less) as
  far as the generated ground allows. The
  Wall's own barrier stays impassable and the land beside it is planned like any other land. Every
  passable location still reaches a coast, and no wasteland is drawn by the game's fallback biome.
  Wastelands are named for their terrain in every language (a *Highlands*, a *Wilds* or a *Desert*)
  and both windows draw each with its own relief and colour. The wastelands are now decided before
  the coasts are given their ports and straits, which are made for the land left passable. At the
  highest **Wasteland** the world can hold a few per cent fewer wastelands than asked, because every
  passable location must still reach a coast. Epoch 63 and older make the same worlds as before.
- Make the **land of a New World follow its rivers and its climate**. Up to 1.2.2 the locations were
  cut from an even scatter of points before any river or climate existed, so a desert, a taiga and a
  river valley had locations of the same size and the rivers ran across them at random; mountain
  ranges ran anywhere but along a coast, so continents drained in short rivers to the nearest sea;
  and the climate was smoothed so much that the semi-arid and cold dry lands between the wet and the
  desert nearly vanished. Now each landmass has active coasts, which raise a cordillera a little
  inland of them, and the land falls away from them across a broad plain, so great rivers cross
  the continent. The rivers are drawn before the locations, and the larger rivers are their
  borders. Each location is as large as the game's own locations of the climate, vegetation and
  ground it will have, where the game's land is like it: large in deserts, dry steppes, the cold,
  on plateaus and far inland, small on wet coasts and in the mountains. Neighbouring locations
  grow or shrink gradually, as the game's do, so a tiny location no longer sits among large ones
  or nearly enclosed by one of them, and the land widens toward the large locations near the
  poles. A wetland, hill or mountain location is about as large as the plain beside it, at the sea
  as inland, as the game's are, and a coastal location is no longer larger than the inland one
  behind it. The climate learns from the game's Americas as well as the Old World, no longer
  counts farmland as natural grassland, and gives each climate as much land as the game's own
  locations would have, so the semi-arid and cold dry lands come back, in broad zones rather than
  scattered single locations. The rain now has seasons: the rain belts follow the sun, monsoons
  blow in from the warm seas, and cold currents dry the subtropical west coasts, so deserts lie where the
  air arrives dry (behind ranges, on high plateaus, on the west of the subtropics) instead of being
  scattered by latitude, and the wettest land is tropical forest. The ground is chosen by the game's own land most like it in height,
  ruggedness, roughness and distance to the sea, a small square at a time, and each location takes
  the ground of the land it covers, so hills are rough ground, not
  the slope up from every coast, mountains and plateaus are not chosen by how large their location
  is, and wetlands lie in the low land inland as well as at the sea. The rivers then wear the land
  down as on Earth: the great rivers spread broad low plains far inland, the plains nearest the
  sea and the deltas lie at its level, the hill country between the rivers is dissected, and the
  plateaus are broad tablelands, so the interior stays high between the basins. The ground is read
  on the height the game's own relief will show, and the wastelands are chosen by how rough their
  ground is, not by how large their location is. Each world has as much of every climate and ground
  as land like its own has in the game, so the rarer ones (wetlands, hills, dry steppes) are not
  crowded out by the common ones. Epoch 63 and older make the same worlds as before.
- Draw the **resources of a New World from broader groups of the game's locations** when the
  game has few locations like a generated one. Up to 1.2.2 a location took its resource only from
  the game's American locations with exactly its climate, vegetation, terrain and coast, so two
  of them could decide every location like it: subtropical jungle had no food at all (only cocoa,
  chili, dyes and lumber), dry desert flatland inland had only maize and cotton, and dry woods at
  the coast had pearls in a third of their locations. Now a small group of the game's locations
  is mixed with the broader groups around it (the same climate and vegetation, then the
  vegetation alone) by how many locations stand behind it, while a large group keeps its own mix,
  and on the game's own Americas the totals of every resource stay the game's. Epoch 63 and
  older make the same worlds as before.
- Open the classic window under **Valve's Proton Experimental**, the Steam Deck's choice.
  Valve's Proton builds ship `icu.dll` but not the `icuuc.dll` that Qt needs, so the Workshop
  generator, which falls back to the classic window when the system has no WebView2, stopped
  with "DLL load failed while importing QtWidgets". The hub now carries a small forwarder to
  `icu.dll` (`generator/compat/icuuc.dll`, built from `packaging/icuuc`) and puts it on the
  search path only when the system has no `icuuc.dll` of its own; Windows and the community
  Proton builds (GE-Proton, CachyOS) keep theirs. The hub build fails if a newer Qt imports
  more than the forwarder forwards. Valve's Proton 10.0 still cannot run the generator: its
  Wine lacks the `crealf` function NumPy calls, so `import numpy` stops. Use Proton
  Experimental or GE-Proton; with 1.2.2 and earlier, use GE-Proton.
- Give the classic window everything the new window does. Its World tab has a land group with
  *Sketch continents…*, *Land editor…* and a row for each continent that can be drawn (edit,
  land from an image, save template, back to generated land). The land editor is the same tool,
  drawn by the processor so that it opens under Proton too: pencil, eraser, line, rectangle,
  ellipse, fill and pipette, terrain on ground, undo, the generator's check, Add terrain, ready,
  famous and sketched lands to start from, a draft kept for each continent, drag and drop of an
  image. The queue lists its worlds one by one (the world being made, a failed one with its
  error, a button to take any out), a world being made is titled by its continents, a world just
  made opens from the progress box, and the map shows the lands kept from the game in grey and,
  for a world of several continents, the continents' names seen whole.

## 1.2.2 — 2026-11-11

- Targets EU5 1.4.7 / Steam build 26377361 and uses algorithm epoch 63. A 1.2.1 code can make another world at that epoch; existing worlds and saves are not rewritten or migrated.

- Ask for **about 8 GB of free RAM** instead of 9. The last step of generation re-read the map it had written and checked it in whole-map copies of two to three gigabytes at once; it now works in strips, the generator hands back the memory it no longer uses when a stage ends, and arrays nothing reads any more are dropped. The smallest run peaks at 6.8 GiB instead of 8.1 GiB and the default at 8.9 instead of 9.1 GiB, in the same time, and a world made again from the same code is byte for byte the same.
- Take **Terra Incognita in the lobby** out of the window's Settings. It repeated the box of the same name
  on the **World** tab, where the choice is made before a world is generated and changed afterwards,
  and the two controlled the same preference. Nothing the generator writes changes.
- Stretch a land drawn in an image onto the map smoothly. Up to 1.2.1 a picture was enlarged by whole
  pixels with only a faint blur, so the coasts of a world made from an image (a template painted over
  in the editor, a famous land, a picture of your own) climbed in steps of four to eight map pixels,
  which showed close up as a staircase against the curves of a generated coast. The drawing is now
  blurred by a pixel and a half and read through a cubic spline, so that the coast is a smooth curve
  where it was drawn: it stays where the picture puts it, and the land keeps its share to a few
  hundredths of a percent. A stroke one or two picture pixels wide (a hair-thin strait or island) is
  smoothed away; draw those three pixels across. A world made again from the same picture and code
  has the new coasts, like any other change of the generator in this release.
- Choose the land of a new world in one **Land editor…** button, which replaces the window's
  buttons for sketching continents, loading a land image and saving the template (the classic window
  keeps them). The editor opens over the window on the area the New World can fill, with a brush,
  eraser, fill, line, rectangle and ellipse, undo, zoom and pan, eight ready lands (supercontinent,
  two and three continents, archipelago, island chain, ring, crescent, scattered islands) with their
  own pictures, the game's Americas and sketched continents (**Sketch continents**) as starting
  points, and **Add terrain**, which draws mountain chains, highlands, lowlands and lakes onto plain
  land. A picture dropped on the window is laid on the sheet; **Use a picture as it is…** keeps its
  own resolution and **Save template…** is in the editor. The generator checks the drawing as it is
  painted and says what it will drop (land outside the area or in the coast margin), remove (pieces
  smaller than the smallest island), move (the Old World's island groups under the land) or refuse
  (too little or too much land, a lake open to the sea). The picture can be imported and saved, and
  the last drawing is kept for next time.
- Start the land editor from four famous lands: Westeros, Tamriel, Kalimdor and Ansalon. Each is
  the outline of the coast from a map, with its lakes where the map has them; the editor scales it
  to the area, puts it where it fits best (off the Old World's island groups where it can) and the
  generator's check accepts it as it is. Where a map is cut and its continent runs on (the north of
  Westeros, the south of Ansalon), the land runs to the edge of the area there instead of ending in
  a coast. The gallery is in three groups: ready lands, famous lands and sketched continents.
- Mark the ground in a land image with colours: brown for **mountains**, gold for **highlands**, light
  green for **lowlands** and blue for **lakes**. White and black still mean land and sea, and a
  grey or white-and-black picture makes the same world and has the same id as before. Painted ground
  is a hint to the relief, applied strip by strip like the rest of it: a mountain colour raises a
  range with its foothills, highlands raise hills and plateaus, lowlands keep the ground flat. A
  painted lake is kept as a lake of any size where enclosed water lies in it, and a lake that opens to
  the sea is refused with its place named, in every language of the window.
- **Save template…** no longer reads the whole map every time: the area is kept in the land cache (a
  few hundredths of a second after the first time, against twelve seconds), the picture shows the
  game's Americas as a lighter grey and the Old World's island groups as a darker one, and it
  is still an ordinary grey picture to paint on.
- Cut the New World's subcontinents where the land is narrow, not along a row, and let South America
  keep its share. 1.2.1 and earlier ranked the land by latitude and cut it with a ruler: a straight
  horizontal edge ran through islands and continents and a strip of an island could become part of
  South America; and because a subcontinent had to be one piece on each landmass, a world whose land
  hangs in two peninsulas gave one of them away (South America 13 % of the land in two worlds drawn
  from an image, against 31.5 % in the Americas). A subcontinent's boundary is now the shortest cut
  near its share of the land (a minimum cut), chosen among several latitudes for the size nearest
  that share, so it runs through a waist or a bay and a small landmass belongs to one subcontinent
  whole. A subcontinent may hold two pieces of one landmass when each can hold a region; regions,
  areas and provinces still keep one. Algorithm epoch 63: the world bytes changed, so a world code
  made by 1.2.1 (epoch 62) can give another world. Worlds already built are not rewritten.
- Add **Experimental features** to Settings, in the Tauri and the classic window. The box reveals
  options that are not meant for every player; unticking it returns them to their defaults. The
  first is the **Algorithm epoch** on the new-world page: with the box ticked the generator makes a
  world by epoch 63 (this one), 62 (1.2.1) or 61 (1.2.0), the same bytes as that release made
  from the same code and game files. The code of such a world carries its release, a pasted code of
  a listed older epoch selects it, and the versions, queued copies and candidates of a world keep
  its epoch. Without the box nothing changes: an older world still has no versions and the window
  names the other release. The epoch is not remembered between sessions, a world code and a
  settings file keep their format, and the command line makes the current epoch. A new epoch now
  keeps the algorithm it replaces behind a switch, with its frozen reference world checked, or
  drops the oldest selectable epochs ([ADR 0013](docs/adr/0013-experimental-features-and-epoch-choice.md)).

## 1.2.1 — 2026-11-10

- A hotfix for 1.2.0: the countries of a generated New World no longer each trade in a market of
  their own. Targets EU5 1.4.7 / Steam build 26377361. Algorithm epoch 62; the application
  refuses new peoples or resources on a world of an earlier epoch, as it did for 1.1.0 worlds in
  1.2.0. Worlds already built and their saves are not rewritten or migrated.

The entries below describe each change in detail.

- Give each country of the New World no market of its own. 1.2.0 made every country that had
  recorded an exchange agreement a market centre and a town, so 70-87 % of the capitals of a
  generated world traded alone (115 markets and 113 towns for 127 countries in one world; the
  vanilla Americas have 12 market centres for 223 landed countries). An exchange now leaves an
  opinion and land roads only, and the market centres and towns are the calibrated ones of the
  settlement plan again (18 markets in that world). Worlds already built are not rewritten: make
  the world again with 1.2.1 to get its markets. Algorithm epoch 62: the world bytes changed, so
  a world code made by 1.2.0 (epoch 61) can give another world.

- Say what generation really needs: **about 9 GB of free RAM**, not 7.5. A 1.2.0 world's
  smallest run (one thread) peaks at 8.1 GiB, so the check before generation now asks for 9 GiB
  and stops early, saying how much is free, instead of letting a machine with 8 GiB start. The
  guides, the Workshop descriptions and the website carry the new figure. Worlds are unchanged.

## 1.2.0 — 2026-11-09

- A shared past for the New World: 300 years of simulated history (1037–1337) lead to the
  campaign start. Read each country's story, chronicle, relationships and societal values in the
  generator, and see their consequences in the game: governments, laws the game accepts,
  treaties within diplomatic capacity, historical opinions, and formable countries with real goals.
  Choose **Calm**, **Varied** or **Turbulent** history.
- Formable nations and missions (*Road to X*) from confederations to a realm of each region and a
  fantasy empire of the New World, restorations of divided realms, AI goals toward them, and events
  of the recorded past. *Our History* tells each country's past as a story.
- Two new ways to start from the Americas: **Omerika**, a familiar New World reimagined (the
  Americas' general shape, new geography), and **Keep the real Americas**, which leaves the game's
  map as it is and generates only the societies, in under a minute.
- Better geography and a steadier workbench: inland seas and lakes, regions laid out and named as
  the Americas lie, faster continents, responsive world switching, a steady time left, a queue that
  keeps going, warnings about conflicting mods, and an optional reveal of the New World at the start
  for multiplayer.
- Targets EU5 1.4.7 / Steam build 26377361. Algorithm epoch 61: the world bytes changed, so a world
  code made by 1.1.0 (epoch 60) can give another world, and the application refuses new peoples or
  resources on a world of an earlier epoch. Worlds already built and their saves are not rewritten
  or migrated.
- All four Workshop categories: **Map**, **Gameplay**, **Utilities** and **Alternative History**.

The entries below describe each change in detail.

- Add the **Omerika** world type: *a familiar New World, reimagined*. The land keeps the general
  shape of the Americas, North and South America joined by Central America, and everything else is
  generated: coasts, bays, peninsulas, straits and inland seas, then relief, climate, rivers,
  resources and peoples by the usual layers. The Americas are read from the installed game when
  the world is made and used only as a low-frequency template; nothing of them is shipped. A
  seed bends the template differently each time, and *Likeness to the Americas* (Advanced) says
  how closely the land follows it (50% by default; at 100% the Americas are plainly recognisable,
  coasts and seas still new). Narrow parts of the Americas (Central America, Yucatan, Baja, Florida,
  Chile) are held against the noise, and from 30% a natural isthmus keeps the two great landmasses
  joined by construction, and generation fails with a message instead of making land
  that falls apart. World codes, the sketches of *Choose a continent* and rerolls carry it; codes
  of other world types are unchanged.

- Add **Keep the real Americas** to Omerika (*Peoples only*): the Americas stay exactly as the
  game draws them and only their societies are generated, by the same stages as every world:
  peoples, states, cultures, religions, the history of 1037-1337, laws, development, the AI,
  stories and formable countries. The mod holds no map file and no copy of one of the game's;
  places keep the game's names and the world is made in under a minute. Land, ocean, map and
  resource settings, sketches and land templates do not apply, and the resources cannot be made
  again; peoples can. The time left and the bar know the stages such a world never runs.
  See [ADR 0012](docs/adr/0012-vanilla-geography.md).

- Keep **Total Chaos** in the automatic name of an untouched random draw; manual changes
  name it **Custom world**. The code keeps that origin when shared or reopened. Add
  **Randomize settings again** to Total Chaos in both windows, keeping the seed.

- Keep world switching responsive: prepare maps on a cancellable background worker, discard
  obsolete requests and reuse the four most recently viewed maps. Updating the window no
  longer reloads every revealed atlas just to decide whether comparison is available.

- Allow substantial enclosed inland seas, with their own coastal areas and no ocean currents.
  Small enclosed waters become lakes before ports and terrain are built, including pockets
  cut off when straits are narrowed. Such a pocket previously stopped world generation with
  "generated sea zones cannot reach the Old World seas". Ocean routes still have to connect.

- Keep the time left steady while a world is generated. It counted down from 3:10 to 3:00
  and jumped back to 3:10 again and again: the estimate expected the game's data to be read
  beside the generation of the land, which cannot start before the land exists, and every
  correction raised it a few seconds at a time. Now a stage that runs late holds the time still,
  a small correction changes only the pace of the countdown and only a large one moves it at
  once. Timings learned by earlier versions are discarded once, as they counted the land's
  time twice; a cached canvas no longer teaches that a new one is free.

- Keep the open country/place card, map position and highlight while background generation
  updates its progress; reload the map only when its world or language changes.

- Show each completed world in the library as soon as it is ready, while the remaining
  queued worlds continue generating.

- Start every country of the New World with its laws in place. A generated state took a template
  made for a lower level of technology, so royal court customs, feudal law and cultural
  traditions, and nearly every law of a sacred centre's theocracy, opened with *No Policy
  enacted* and cost political power and months to fix. Each law a state sees at the start now
  holds a policy that the base game's countries of the same government hold, the one that leans
  the way the country's own societal values already lean. A law the game would not grant at the
  start is left out: feudal law and the republican foundation wait for the institution of
  legalism, and royal court customs for the third level of technology, as in the base game.

- Keep each country's alliances and guarantees within what it can carry. Leagues of the New
  World gave small countries up to five alliances and four guarantees; the game charges each
  treaty diplomatic capacity by the partner's size, so nine countries started over a limit even a
  ruler of the highest diplomacy could not lift, with lower prestige, subject loyalty and cabinet
  efficiency. A country now starts with the treaties it trusts most, as many as two alliances
  between equals cost; the others stay part of its history.

- Tell each country's past as a story. *Our History* read like a list of dated records
  ("1192: Society Unichita could no longer hold society Kiosaghe, which broke away. Recorded
  place: Oletan."). It now tells how the country began, what befell it (lands that broke away
  one after another make one sentence, so do the wars of two neighbours) and where it stands
  today: its overlord, vassals, allies, protectors and rivals. The generator's window tells the
  same story above the chronicle's events, in every language.

- Show names instead of keys in the game. The *Our History* decision, the events of the
  recorded past in a country's list of events, the names of the four fantasy formables and the
  lands of the formables in their tooltips showed their localization keys. The export now
  refuses a world that asks the game for a text it does not write.

- Show societal values as the game does. The generator's window lists all eleven values the
  game shows at the start, in the game's order and with the values a country inherits from its
  template, each with its two poles, the one it leans to lit and how far it leans.

- Move the choice to show the New World before you play to the **World** tab, beside the
  other options of the world, and name it for what it does: **Terra Incognita in the lobby**.
  The box is on by default (the New World is covered on the country-selection map and in the
  world's pictures); clearing it shows them. It had read the other way round, as *Show the
  New World before you play it* on **Save and play**, with the same default (covered). The
  choice itself is unchanged: it is a preference of the generator, each world keeps its own
  setting, and a finished world's page changes it without generating again.

- Let regional powers use their administrative capacity and expand coherently in the new
  region layout. Regional ambitions now check that their centre has room to grow; a realm's
  coordination follows the share of its capacity in use, and overload adds division pressure.
  Independence needs a new defeat before old fear can make the country submit again.

- Make continents faster. *Choose a continent* draws its six sketches side by side instead of
  one after another, and keeps them: the world made from a chosen sketch starts from its land
  instead of drawing it again. The area of the game's map that a New World replaces is chosen
  once per game version and kept. On the reference machine six sketches took 36 seconds, or
  22 once the area is kept, where they took three and a half minutes; a world takes under four
  minutes where it took five, and less when it is made from a sketch. Terrain, mountains and
  vegetation no longer wait for the rest of the generator, and the game's scripts are read once
  for all the checks. Every world is the same, byte for byte. The cache of made land no longer
  grows without bound: it keeps the last four continents and the last sketches (it had reached
  13 GB). The history of the New World's peoples is made in 22 seconds instead of 36, with the
  same result: on the reference machine a world now takes about three and a half minutes.

- Name the New World's regions after their peoples, and show the game's names in the
  generator. A region takes its name in the language most of its land speaks, as areas and
  provinces already did, and the colonies and realms named after it follow. The generator's
  map labelled regions and empty areas by the base game's names (Alaska, Canada), which the
  game never showed. It now writes what the game writes, and a place's card adds which base
  game region's events, advances and AI goals apply there (*Counts as Alaska in the game's
  rules*).

- Lay out the New World's regions as the Americas lie. North and South America are now
  bands from north to south, so an archipelago no longer puts the Andes and Colombia north of
  Canada. Each region takes the place its namesake has in its continent: Alaska in the
  north-west, the West Coast in the west, Central America in the south. Where the land
  allows, the land decides between neighbouring places. A region used to go wherever its
  land was most alike, even across the continent: Central America beside Alaska, the West
  Coast on the east shore, Colombia on an island in the east. The regions' land also matches
  better: Central America's climate on the reference world was almost entirely unlike
  vanilla's and is now close to it.

- Let every land country of the New World settle the frontier. The game grants the *Settle
  the Frontier* action only to countries whose original capital lies in some American
  regions, and a generated world kept that list, so about half of its countries could not
  expand into the empty land beside them. The world now grants it across the whole New World;
  the Old World and Oceania keep the game's own rule.

- Put historical opinions on the game's scale. Each remembered cause now takes the value and
  yearly decay of the game's own opinion of its kind (*Good relations* +50, *Recent Conflict
  Lost* −40, *Border Aggression* −25 and others) in proportion to how much of the memory
  survives to 1337. They were a few points before, and faded within a few years.

- Show on the generator's Relations tab what the game shows: each country's opinion of others on
  the first day, line by line under the game's names, the opinions of its alliances, rivalries,
  subjects and guarantees included, with each line's value, its yearly fade and their sum. The
  historical opinions are now called *Goodwill* and *Contention* where they were *Trust* and
  *Rivalry*, which the game uses for its own trust and rivals.

- Show each location's start development as the game computes it, on the Development lens and
  the location's card, instead of the generator's own society complexity. Rivers now count into
  development by the game's river sizes (checked against a saved game), which raises the start
  development of river land by 0.5 to 1. A world made before this says its development is not
  recorded.

- Keep the generator's own scales out of the country card. The Society tab shows the government
  and country rank under the game's names and the societal values, without the technology level
  and the model's eight trait meters, which the game does not show. The Place tab shows whether
  the *Extraordinary peoples* set for the world took shape, not the generator's ordinary
  regional aims.

- Name places in the window as the game does in the chosen language: a generated location's or
  area's name is transliterated as the world's own texts write it (*Куштакечери*, not
  *Cuxtaquecheri*), and a country without a written rank shows the game's *County*.

- Give the formable countries real goals. Any country that holds enough of a territory, its
  capital inside, may form a union, confederation, league or realm, not only the states of
  1337; a commonwealth also opens to its people's culture group. The realm becomes the realm
  of a whole generated region: 40% of it and its greatest city, one for every region with
  several states and for every region holding a lower formable's seat. Unions and
  commonwealths grow to 60 places. A fantasy empire of the continent (level 5, shown when the
  game rules allow fantasy formables) asks for half of it, hegemony and the empire rank. A
  formation gives cores on the rest of its territory, so the game's own *Claims on Province*
  opens against every holder, and opens a government reform of its family (*Council of the
  Valleys*, *Law of One People*, *Provinces of the Realm* and others). The colonial federation becomes a nation of independent
  settlers or of the leader of a colonial federation, named after its region and renamed on
  founding in its founders' tradition (*United Provinces*, *United Captaincies*, *United
  Colonies*, *Free State* or *Generality of X*).

- Offer each formable as a mission, *Road to X*: hold its seat, gather half the land it asks
  for, then proclaim it.

- Add goals beyond the ladder: an Empire of the Two Shores for a native power that reaches
  the Old World, a Crown of Two Worlds for a European court that moves to the New World, an
  Empire of the Two Oceans for a holder of ports on both oceans (the two shores and two oceans
  shown with fantasy formables), a Great League for the leader of a confederation and a
  Realm of Two Peoples for a state of settlers and natives together.

- Let the founder of a formable choose its name: the one it was proclaimed under, or the
  name of the land it rules (its seat's region, or a realm's greatest city).

- Restore the realms the history divided. A realm or union that broke apart before 1337 and
  has two living heirs becomes a formable restoration of its old land, named as the
  chronicle names it (*Restored X*), offered to its heirs only; when one restores it, each
  other heir must recognize the restored crown or deny it and become its rival.

- Let the AI pursue the formables. A country that could form a union, commonwealth,
  realm, nation or restoration weighs wars on the holders of its territory higher (from the
  second age; realms from the age of discovery).

- Adapt four of the game's American chains to generated worlds: the decline of a fallen
  realm's old seat (from Cahokia), the Grand Council of a confederation (from the
  Haudenosaunee), the balance of an alliance of three (from the Triple Alliance) and the
  assembly that decides how a new nation is governed (from the United States), with the
  original chains' modifiers copied under the new stories' names.

- Bring the recorded past back as events: a country may remember the land it lost, an old
  pact, kin who settled across the border, a shrine it visits under another's peace, or, as
  an heir, the realm its people once shared, and choose what to do about it (a core on the
  lost land or the shrine, renewed friendship, or letting it rest). Each event names its cause
  in the history.

- Add the world setting **Reveal the New World at the start**, for multiplayer, off by
  default and saved in world codes. Switched on, the world writes one on_action file that
  has the country of every human player discover every area of the generated New World,
  land and sea, through the game's own `discover_area` effect when the campaign starts,
  once the players have chosen their countries (`on_game_started_after_lobby`); the
  computer's countries discover the New World by exploring, as in the game. No country
  record of the game changes. The world also sets the flag of the game's "New World
  discovered" event, so that this event does not reward the first Old World explorer and
  notify every player on the first exploration. A world made with the setting off is
  unchanged (the reference export reproduces). It is on the World page of both windows; the
  classic window holds it a scroll below *Before you play*.

- Keep the queue going when a world cannot be made. In both windows the failed world stays
  in the queue, marked with its error, and the next world starts. When the run ends, the
  status line counts the worlds that stay; *Run queue* tries them again, and removing a
  world or *Clear queue* forgets them. A run in which every world fails ends with the last
  error. *Cancel* still stops the queue. `rnw generate-queue` keeps stopping on the first
  failure.

- Check the colonial-nation condition on the map as it is written. Besides the map the
  generator holds, the export now reads the written `locations.png`, `definitions.txt` and
  `default.map` and refuses a world in which a passable American location touches a passable
  Old World one. The closed-ocean remainders that are recoloured only in the file were the
  one input the first check could not see; no world's files change. A Workshop report of
  Castile unable to form a colonial nation came from a world made by 1.0.0.

- Reserve space for every original area's key while constructing regions. This
  fixes an island seed whose region shrank below its required child count.

- Generate the 1337 native start from 300 years of causal prehistory: political
  transitions, eight society dimensions, reforms, relationships and migration
  that conserves population and identities. Governments, starting diplomacy,
  settlements, roads and existing stories follow the surviving historical facts.
  Read profiles, relationships, chronicles and regional history in either window
  after revealing a world, with links to places and portable import/recovery. In the
  new window a location's card has Place, Society, Chronicle and Relations tabs: traits
  as the societal values the game shows for the country with the event that shaped each,
  a timeline, and a country's overlord, subjects and agreements next to the reasons it
  remembers. A chronicle names a society that is a country by its map name, in the game
  and in the window.
  Choose historical turbulence; extraordinary peoples now seeds an ambition
  that can succeed or fail. New client obligations require real administrative
  capacity. Our History and historical opinion names are localized in all eleven
  languages. Older atlases remain readable without invented history, and the Old
  World is preserved. Algorithm epoch 61; frozen epoch 60 is retained. The statistical
  calibration checks are reported as diagnostics, not as release gates.

- Fix *Create a version* (new peoples or new resources) stopping with "The generator
  stopped" in the new window (also in 1.1.0). The line under the world had no words for a
  version being made; drawing it raised an error that ended the generator, and the version
  with it. The classic window raised the same error. A failure of the window's state is now
  recorded in the log and the last-error file and tried again instead of ending the generator,
  and a version that fails says so in the generator's words, as a new world does.

- Refuse a version of a world that an earlier algorithm made, with the reason, in both
  windows and in `rnw reroll`. A version keeps the world's land, but the generator wrote it
  with the running algorithm, so for a 1.1.0 world the new peoples, new resources and
  *Same land, change settings* could silently get other land. Their buttons are now off for
  such a world, with the reason under *Versions*, and the same words come back if an action
  is asked anyway. What made a world is read from its record, not from the release stamped
  in its code, so a world this generator made from an older code keeps its versions.
  *New world with these settings* and `rnw reroll --part land` still make a new land.
  The reason is in every official language.

- Warn on a world's page, in both windows and in the diagnostics file, when a mod after
  the world in the playset has files at the same paths as the world's, or when another RNW
  world is ticked. Either can leave the New World all Clay with empty map modes. The check
  only reads the playset and the mod folders.

- Add **Alternative History** to the hub metadata and publish all four Workshop
  categories: **Map**, **Gameplay**, **Utilities** and **Alternative History**.

- **Native Linux window startup.** A packaged Tauri window now gets the system library search path,
  not PyInstaller's bundled library directory. This lets current system WebKitGTK/ICU load its
  matching `libstdc++` on Arch and other rolling distributions.

## 1.1.0 — 2026-11-01

- **Hide the island groups at country selection.** The cover drawn over the New World in the game
  took only the generated locations and the ocean wastelands beside them, so the vanilla island
  groups that stay or move inside the canvas (the Polynesian strip) stood open in the covered
  ocean: the islands and the water between them showed. The covered preview already hid them. The
  cover now takes every pixel of the canvas before its groups were placed, as the preview does;
  on a test world 42 open patches (662 cells of 32 px) inside the covered ocean are gone and two
  of five cells remain, both Old World coast at the northern edge. A change of a mod file, so
  the epoch-60 reference digest is refreshed.

- **Add to queue works.** While a world is being made the next one can be prepared and queued: the
  type, seed, options and destination stay editable, *Add to queue* stays available, and a world
  added during a run is made by itself when the one before it is done (a failure or a cancellation
  stops the queue and leaves the rest waiting). The queue is listed in the middle of the Tauri
  window, under the progress while a world is made, with a button to take each world out; every
  addition says so, and the same world is not queued twice. Each continent sketched by *Choose a
  continent...* has its own *Add to queue* button (and the classic window's dialog takes several
  selected sketches to the queue), and the sketches stay on the page while worlds are made. A
  finished world no longer pulls the window away from a next world being prepared. Sketching
  continents still waits for the running world. Only the windows change: no file of a world's mod,
  so no new epoch. The queue text is in all eleven languages.
- *Expand generation into the oceans* shows only "Recommended" and an ⓘ mark in both windows;
  hovering the mark or the checkbox explains the option, and why raising *Distance from the Old
  World* is better than unchecking it when the land crowds the Old World's shores. The text is in
  all eleven languages. Only the window changes: no file of a world's mod, so no new epoch.
- In the Tauri window's world pane, the *Remove from the game* / *Add* button and the folder button
  drop to their own line when the pane is too narrow, instead of running under the scrollbar.

- A country of the New World can be chosen in the country list while the New World is covered as
  terra incognita (owner's request). Its card is no longer dimmed or unclickable, its panel is
  shown, the start and join buttons work, the context menu offers *Select* and the random
  choice is back: the cover now changes the map alone (terrain, water, borders, names and
  markers) and the mod no longer overrides the game's `multiplayer_lobby.gui` or
  `context_menu.gui`. World files change (two fewer, 868 for the reference world), so the epoch-60
  reference is refreshed; runtime behaviour at selection is not observed in the game.
- The picture of a world with its New World covered as terra incognita (the window's preview and
  the mod list's thumbnail) hides the whole canvas. It had left small uncovered discs of sea and
  island, one for each vanilla island group that stays or moves inside the canvas (Bermuda, the
  Polynesian strip and the like), which also showed where the groups went. Only pictures change:
  no file of the world's mod, so no new epoch.

- A new generator window (Tauri, with the classic Qt window kept as the fallback), a rebuilt map
  viewer with population, climate, terrain and area lenses, and a window that stays responsive
  while the game inputs are compared.
- A sixth landmass archetype, **The Wall**: a straight north-south continent or island chain with a
  mountain spine, 4% to 44% of the canvas wide.
- New settings: resource frequency sliders, the upper peasant share, a target of up to 60% of
  inhabited land in native states, and a control that keeps the New World's land away from the Old
  World's shores.
- Reworked geography: coasts, water bodies and drainage, mountains and hills, vegetation by
  climate, sea locations and their crossings, ocean currents, polar edges, and the water round new
  islands. Native states gain stronger identity cores and more varied outlines.
- Targets EU5 1.4.6 / Steam build 26300913. Algorithm epoch 60: the world bytes changed, so a world
  code made by 1.0.0 (epoch 59) can give another world. Worlds already built and their saves are
  not rewritten or migrated.
- The hub metadata adds the Gameplay and Utilities categories beside Map;
  Workshop publication tags require a separate update.

The entries below describe each change in detail.

- Cut the sea locations of a crossing like every other sea location, take the bolts of cut
  zones into the canvas and keep the land back from the canvas's boundary (owner's report on world
  `aszzsukifw`). A crossing of open water was a straight band one sea-cell wide,
  cut out of the water and divided on its own, so its cells had ruled edges and thin needles stood
  along it. A crossing is now a chain of ordinary Voronoi cells: one partition of all the water, the
  ordinary sites keep clear of the crossing's centre line, and the crossing's own sites lie along it,
  so the course is as straight as before and its cells are as irregular as any other. A remainder of
  a zone of the game that the canvas cut along its length and that is thinner than 30 pixels (it was
  20) now goes to the canvas too; twelve zones of the installed map, 0.1 % of the canvas, among them
  the bent `atlantic_north_equatorial_current10`. No land lies within 3 % of the canvas's width of
  its boundary with the game's own map (the Old World and the waters kept whole): about two and a
  half sea cells of open water for ordinary cells and a lane at the join. The land share is kept; the
  land moves inland (minimum distance from the boundary in a sample world 150 → 476 pixels). In a
  sample world cells longer than three times their width fall from 34 to 15 and the thin remainders of
  zones of the game from 12 to none. Existing worlds remain untouched.

- Let The Wall be far wider, at the expense of the continents beside it (owner report: the widest
  Wall, 14%, still had huge continents next to it). The Wall's
  width now runs from 4% to 44% of the canvas and is 14% by default. The land amount is one budget:
  the Wall takes its land first and the continents beside it get what is left (never less than 1%
  of the water beside them), so the widest Walls take nearly all the land and leave a few islands.
  A Wall wider than the amount allows keeps its land. The window's estimate of locations counts the
  Wall inside the land amount, and the width hint explains it in every language. A full export at
  the widest setting passes every sea invariant. Existing worlds remain untouched.

- Remove the dark and light discs round small islands (owner's screenshots).
  The water colour of new coasts was the mean of all vanilla coasts at a latitude, so every island
  sat in a disc of that average whose edge showed wherever the local sea was lighter or darker, and
  its halo was about twice as strong and noticeably wider than the game's. A new coast is now the
  colour of the open water around it plus the shelf the game paints at that distance, so the disc
  edge is gone (on the owner's world the difference between the new water and the original sea at
  the edge of the old disc fell from 27 to 8 luminance units, R+G+B). Foam is built the same way.
  Existing worlds remain untouched.

- Vary native polity outlines through farming corridors, similar-terrain belts and coastal
  growth alongside generalist expansion (issue #8). Small tribal groups use
  gentler preferences. Connected territories, capital membership and farming requirements
  remain enforced; population, culture and religion zones keep their existing generation.

- Give native states stronger primary-culture and faith cores through identity-aware capital
  selection and territorial growth (issue #7). Borders can retain minorities;
  great empires use milder growth preferences to preserve diversity. Population and identity
  maps, farming requirements and the population budget are unchanged.

- Let players adjust the upper peasant share from 30% to 80% at full social complexity
  (default 60%). It applies to all inhabited land: less complex and less farmable places
  remain more tribal. The total population budget and the vanilla farming threshold for
  landed states stay the same. Available in both windows and world codes.

- Let players target up to 60% of inhabited land in native states in both windows. The States
  quick choice's Many setting now targets 44% on the default presets. Explain that the planner
  can undershoot where farming and population cannot support more states; eligibility and the
  population budget are unchanged.

- Make ocean currents clear courses, or none (owner's QU3N and J4VJ reports). Where the
  generated canvas met the Old World the currents could be unreadable: three-location stubs, arrows
  pointing across their own lane, clusters pointing different ways, neighbours driven head-on, a straight
  prepared line with no current beside a cluster of arrows. A navigable deep cell now carries a current
  only when the cells form a directed path: either a continuation of a current of the game (arrows follow
  the path round bends, water that enters a cell leaves it, a well supported current is never split by a
  lone contrary zone, short branches and pieces are dropped, a short piece is kept only if it joins two
  currents of the game), or a straight crossing of open water through the generated oceans, which takes
  the direction of the game's gyres at its latitude and place wherever they are clear (and has no
  current where they are not) and runs through its shallow strips; a wide cluster of deep cells, a sea
  and not a lane, carries no arrows. The other lane cells stay navigable deep ocean without an arrow, so
  routes, ports and names do not change. In world QU3N 182 of 248 lane cells carry a current; no two
  neighbours point at each other (14 pairs did) and no arrow points against a zone of the game that
  touches it. Existing worlds remain untouched.

- Merge sliver sea locations into their neighbours. Some generated sea locations were
  long needles or crescents (one 212 × 20 pixels) because a coast, a crossing or
  an island group's footprint cut a cell into pieces that were merged only by area. A sea cell thinner than
  a fifth of the cell spacing, bordered mostly by other sea cells, now joins the neighbour it shares most
  with; straits, bordered by land, stay. A sample world drops from 1,547 to 1,494 sea cells and has no thin
  cell left between others. Existing worlds remain untouched.

- Take thin remainders of trimmed sea zones into the canvas. A location of the game that
  the canvas cut along its length stayed as a needle among the generated waters (in a sample world
  `pacific_south_current2`: 29 % of the zone left, 12.6 pixels thick, touching six neighbours). A remainder
  thinner than 20 pixels now goes to the canvas, as one under 3,000 pixels already did; two zones of the game
  are replaced in every world. Existing worlds remain untouched.

- Keep generated American coastal sea areas from bordering passable Old World seas
  (issue #9). Ocean areas now form a connected boundary at
  those contacts, preserving routes while colonial overseas eligibility remains
  available for North and South America. Final-map validation rejects any
  remaining passable American/Old World contact.

- Narrow the places where ordinary continents meet the north and south map edges. Land locations near the poles grow larger, and all locations
  touching a polar edge are impassable. The Wall retains its continuous endpoints;
  existing generated worlds are unaffected.

- Add a control that keeps the New World's land away from the Old World's shores.
  Advanced → Land → Distance from the Old World lifts the land density in the middle of the canvas, so
  continents move toward the middle of the ocean while the amount of land does not change; on the
  installed canvas the land's mean distance from the canvas edge goes from about 1,540–1,920 pixels to
  about 2,340–2,390 across the range. It is 0 by default, which leaves every world as it was; The Wall and
  land drawn from an image ignore it. It is in both windows, in all eleven languages and in world codes.

- Widen the expanded ocean across the Pacific and move the islands that continents would cover. The expanded canvas now reaches the whole Pacific side of the New World: the
  Polynesian islands before the map's seam, the open ocean to both polar edges and the water east of New
  Zealand, bounded by round contours well clear of the Old World (nothing is generated between New
  Zealand and Australia). The Atlantic side is unchanged. The Polynesian islands, and the few isolated
  ones the new shape encloses (the northwestern Hawaiian atolls, Pitcairn, Rapa Nui, Bermuda, St Helena,
  Ascension, Tristan da Cunha and Gough), are no longer holes that land must go round: the land is
  generated first, then a group of islands with room around it stays where it is, and one the land would
  cover moves, whole and with its coast zones, to the nearest free ocean, keeping its latitude where it
  can, together with its heights, ground materials, mountains, vegetation, water colour and foam,
  locators and ports. Because the canvas is 17 % larger, the
  presets' land shares are 15 % lower, so a world keeps its land and about its locations (continents now
  340 ‰, supercontinent 460 ‰, small continents 255 ‰); the location estimate is refitted on seven
  full exports. Existing worlds remain untouched.

- Keep a location's vegetation consistent with its climate (issue #4). The
  biome classifier smoothed vegetation votes across neighbours of other climates, so a cell could
  get a climate/vegetation pair that no Old World location has (for example desert in a
  subtropical climate, or forest in an arid one). The votes are now smoothed as (climate,
  vegetation) pairs and a cell's vegetation is chosen among the pairs of its own climate, with a
  wider neighbourhood where the climate has no vote nearby. In four exports of the installed game,
  3 to 14 cells per world carried such a pair and now none does; about 3 to 4 % of cells change
  vegetation, almost all on climate borders, and no climate changes. Existing worlds remain
  untouched.

- Rework mountains and hills. Ranges are now continuous chains of one
  realistic width that fork and arc, with massifs of different heights, passes between them and
  lower secondary ranges, instead of broad one-height blobs cut into segments. Crests carry
  erosion-like ridges that grow on high ground and leave valleys smooth. Vanilla's mountains owe
  most of their relief to 3,706 mountain stamps that the game adds to its heightmaps; the generator
  now places the same stamps at vanilla's density, sizes and strength (a quarter more), turns them along
  each range's axis and adds them as the game does, so mountains have vanilla's local relief and slope
  by height class instead of about two fifths of them (the first rebuild compared with the heightmaps
  without the stamps and was too gentle: in game, mountains looked like hills). The stamps' material
  layers are laid over the mountains, giving the eroded pattern of crests and valleys that vanilla's
  mountains have. The ground has the fine grain of vanilla's: the terrain's detail noise follows the
  installed heightmaps' roughness from 64 down to 4 pixels. Lakes no longer stand in cones of rising
  ground that lowered the interior wherever lakes overlapped, and hills rise from a lake's shore instead
  of out of a flat bowl. Rivers, cell topography and biomes follow the new relief. Existing worlds remain
  untouched.

- Rework coasts, water bodies and drainage together. Coasts are drawn from a
  bent density field, so continents have capes, hooked peninsulas and gulfs with narrow mouths
  instead of rounded blobs. Lakes now follow the installed game's own: about 11 per million
  land pixels, from small ponds to lakes of 17,000 pixels or more (the 1.0.0 generator made
  one tenth as many, none above 4,000), with the lobes, bays, arms and islands of real lakes
  rather than ovals. The physical map in both windows draws a lake as a level surface in the
  land instead of a pit with walls, so lakes no longer read as craters. Inland seas, lagoons behind spits and gulfs with one narrow
  strait appear on most continents, and some seeds join landmasses by isthmuses. Rivers now
  flow into lakes and out of them: each lake gives one outflow river from its lowest rim.
  Largest lake defaults to 25,000 pixels (range up to 60,000) and its help text, which said
  larger enclosed water stays sea, is corrected in every language. A strait that runs through
  the map's display seam is no longer written as a crossing (the game has no such row);
  it stopped one island world from exporting. Existing worlds remain untouched.

- Fix The Wall's thin, ruler-straight stretches. With
  "Allow gaps" off, a straight strip of land, a quarter of the envelope wide, was forced down the middle, and wherever the
  coast field (little land, high irregularity) left the wall's own land empty, that bare strip was
  all that remained, with straight vertical cuts where coasts reached the edge of the wall's envelope.
  The forced core is now a broad ridge that drifts and swells along its length (never narrower than
  0.6 of the envelope's half-width), its edge is ragged like any coast, coastal noise fades toward the
  envelope's edge instead of being cut off there, and the mountain spine follows the core. The land
  share control now thins the side land only: it never takes land from the wall, which keeps the share
  it is sized for. Existing worlds remain untouched.

- Let The Wall go around protected islands instead of needing a full-height corridor free of them. The wall had to sit in a column band with no protected pixel
  from the north edge to the south edge, which on the installed expanded canvas is 17.6% of its
  width, and the width and position controls shared what was left after the envelope's half-width
  (2.6% of the canvas at the largest width, so the position control barely moved the wall). The
  position control now spans the whole mostly open band of the canvas (3,500 pixels of 10,075 there). The
  wall is a straight line at the chosen position wherever its envelope fits, and a smooth detour,
  never steeper than one pixel a row, around the island or the whole group of islands in its way,
  returning to its position beyond them. No route from edge to edge is still rejected. Existing worlds
  remain untouched.

- Give The Wall's secondary continents a broader procedural placement field, so
  seeds can leave whole side regions as ocean instead of repeatedly scattering
  land through the same canvas pockets. Existing worlds remain untouched.

- Simplify generation progress: show the current stages once in the main stage list,
  keeping the time estimate below the progress bar and a general generation status in the
  inspector. Rework ETA around the remaining parallel stage dependencies and current reference
  timings, with a stable completion deadline and bounded corrections for overdue work. Learn
  stage costs from recent successful local runs of the same preset/build and execution limits;
  exclude cached geography and waits for the game. Both windows show the estimate for the
  current world in a queue too. World output is unchanged.

- Add The Wall: a procedural straight north-south continent or island chain with a mountain spine,
  impassable polar end locations, procedural coasts and extra continents/islands on
  either side. Natural straits emerge from the density field, seed and geography
  settings; a checkbox can require continuous land. Both windows offer width, position,
  coastal irregularity and ridge height controls; world codes preserve them. Remove mandatory polar ocean margins
  from ordinary and image-based generation so land can naturally reach the map edges.

- Keep the window responsive while choosing worlds: compare game inputs in the background,
  reuse file hashes and game names, calculate the Tauri map's relief and region names in a
  worker, and draw classic-window maps on demand with only the latest request queued.

- Target 1.1.0, with algorithm epoch 60. Add separate 0–3× frequency sliders
  for all 34 ordinary New World resources in both generator windows and all official
  languages. Keep the precious-resource control, vanilla default weights and habitat
  matching. World codes preserve each weight. Explain relative placement probabilities
  and unchanged production per location; fail explicitly when no enabled resource fits.

- Add the Gameplay and Utilities categories alongside Map to the hub metadata.
- The generator's window is now a Tauri window (ADR 0011), in the Workshop hub and
  the Linux package; the Qt window stays as the classic window. The classic window
  opens by itself where there is no web view (no WebView2, as in Proton; no
  WebKitGTK), and on request: Use the classic window in Settings, `--classic` or
  `RNW_WINDOW=classic`. Self-tests check both windows; the packages carry the
  window's licence notices, including Microsoft's WebView2 loader. The window looks
  the same on every system: a workbench sized to sit beside the game (default 1160×740, minimum
  860×560). A searchable library with multi-select, a view in the middle and an
  inspector; both side panes resize and hide (Ctrl+B, Ctrl+I). A world opens on its
  map, with its details, versions, files, lenses, legend, search and notes in the
  inspector. The new world is set in the inspector, exact values as bars to drag,
  above the location budget and Generate; the middle shows the continent sketches
  to pick from, the land image, progress with its stages, and the outcome. Language
  and appearance change without a restart.
- The classic Qt window, the fallback where the new window cannot open (as in
  Proton), draws the maps as the new window does: the physical map under every
  lens, states with tribes as an option, the same palettes (one file for both
  windows), names, cities, capitals and riches at every zoom, a legend that
  lights, isolates and zooms, one search with areas, a pinned location card with
  links, lens keys 1–0, copying the view and saving the lens as drawn. Its library
  gains the filter and views, its new world a budget meter, and it answers the new
  window's shortcuts. Sea and area names use the game's names in both windows.
- Rebuild the map viewer: WebGL lenses with sharp borders at any zoom, place
  names, minimap, hover and pinned location cards, legend isolation and search
  that zoom to their match, area search, linked comparison and copying the view.
  The physical map opens first and lies under every lens: shaded relief,
  softened vegetation and climate, sea depth, region and sea names, cities.
  Countries shows states as the game does, with tribes as an option; resources
  are coloured by family, mark riches and name each location up close; cultures,
  religions and areas keep neighbours apart and are named where they are
  broadest. A saved map picture is the lens as drawn.
- Add population, climate, terrain and areas lenses to the atlas, the Qt maps,
  PNG export and the CLI; the existing lenses draw the same bytes.
- Keep a chosen game folder's discovered build instead of showing it as unknown.
- Keep the New world library action visible when the platform has no matching icon theme.
- Replace the hub avatar with the owner's in-game map and generator screenshot design.

- **No pale disc round islands in the water texture.** The first rebuild of a new coast's water
  (see the entry below) left the excess brightness that vanilla seas have 40 to 64 pixels from land
  (coasts with such neighbours lie on shallow seas) round every island and let it blend back into the
  original sea: a pale disc with an edge in the game. A shelf now ends in the far sea at three quarters
  of its reach; the background of the open sea no longer takes in the darker filled cells beside it,
  and every division rounds to the nearest instead of taking half a unit off each channel at each
  step. Where the old map was open sea the pixel is now the original with the new coast's halo
  added, which ends smoothly about 40 pixels out: nothing else of the original sea changes (it kept
  its own fine detail, which the synthetic sea lacked). On the owner's masks the mean difference from
  the original sea 32 to 64 pixels from a new island is +6.8 / +1.4 / 0 / 0 luminance units (was
  +14 / +9 / +4 / 0). A change of the water textures, so the epoch-60 reference digest is
  refreshed.

- Army strait crossings use the shortest water-only section of opposing physical shores,
  including diagonal directions. Wider or same-continent links require a real throat opening
  into wider water on both sides; short coastal land walks and parallel duplicates are excluded.
  This replaces the rejected broad 36-pixel rule that produced misplaced crossings.

## 1.0.0 — 2026-10-29

- First stable release: locally generated continents, terrain, climate,
  rivers, seas and native societies, with the vanilla Old World preserved.
- Includes five landmass archetypes, optional ocean expansion and extraordinary
  societies, regional stories, formable countries and colonial names.
- Ships the generator, atlas, world library, World Codes and all eleven official
  EU5 languages. Worlds remain local; release packages contain no game assets.
- Targets EU5 1.4.5 / Steam build 26211608, with Across the Pillars geography
  adaptation. The DLC remains optional. Algorithm epoch stays 59; pre-1.0 worlds
  and saves are preserved rather than migrated.
- Keep the Total Chaos controls aligned and explain visibility refresh through
  EU5’s main-menu Mods manager in every official language.
- Adopt release-based versioning, pin candidate builds to exact commits, and
  include SHA-256 manifests with source and platform archives.
- Publish the hub as Random New World (RNW), with permanent mod ID
  `sirstarch.randomnewworld`; retain the local `rnw_exp_hub` folder and safely
  update hubs carrying the earlier internal ID.
- State unsigned-Windows and campaign compatibility limits in the player guides.
  Remove build-machine installation receipts and absolute bytecode filenames
  from the Windows runtime package; include reports for the two project binaries.

## 0.13.23 — 2026-10-28

- Keep the world basics buttons aligned when Total Chaos produces custom values.
- Visibility changes now tell players to close and reopen the Mods manager from
  EU5's main menu so the game reloads the updated world mod, without restarting
  EU5. The updated instructions are included in all ten translated catalogs.

## 0.13.22 — 2026-10-28

- Adapt Across the Pillars to generated worlds on EU5 1.4.5: retain its eight
  legendary-city expeditions, two treasure fleets and their location-bound
  callbacks through the geographic remap, preserving the DLC requirements.
- Gate the historical Brazilian-to-New-Amsterdam diaspora event, consistent with
  other literal American historical incidents. Dynamic colonial situation content
  retains vanilla behavior. Epoch 59; existing worlds and saves are preserved.

## 0.13.21 — 2026-10-28

- Sacred-centre theocracies now start with compatible marriage and heir-religion
  laws and a native assembly, read from the installed game's precedents.
  Generation rejects incomplete or incompatible government institutions before
  installing a world. Existing worlds and saves are preserved.

## 0.13.20 — 2026-10-28

- Restore the previous periodic primary terrain-source extension at the owner’s
  request after the unpadded version exposed a more prominent map seam. Epoch 57.
- Retain independent river watersheds, genuine-outlet validation and all mechanical
  wrap corrections. Rendering of this combination remains unverified in game.

## 0.13.19 — 2026-10-28

- Generate independent river catchments on either side of the display seam, with
  closed boundaries and genuine sea/lake outlets. Preserve the expanded canvas
  and mainland crossings. Epoch 56.
- Follow every main river to actual water and reject inland endings. Encode the
  planned network without cutting pixels or inventing sources at the seam.

## 0.13.18 — 2026-10-28

- Remove the extended terrain sources and shifted primary placements used to conceal
  the world-edge crack, now reproduced by the owner in vanilla. Retain continuous
  geography, location identities and all route/hang corrections. Epoch 55.
- Separate the terrain crack, river discontinuity and locator diagnostics in a
  dedicated evidence dossier, including an owner-run historical comparison plan.

## 0.13.17 — 2026-10-28

- Build remote states around local farming centres before allocating population. Landed
  countries must meet the installed vanilla Americas’ minimum peasant population and share;
  insufficient settlements remain tribal, including would-be confederation members.
- Give disconnected groups of landed countries a trading town and local market, reusing
  existing centres within a group. Preserve the population budget and vanilla expansion rules.
  Epoch 54; actual income and subsequent AI development remain unverified in game.

## 0.13.16 — 2026-10-27

- Build ocean routes from the generated shores and live current entries. Interior remnants
  of the old world's current footprints no longer impose curved fragments on the new map.
- Require an opening of useful width where a deep route meets other water; a few touching
  pixels no longer count as a completed ocean route. Natural shallow channels keep their
  contacts. Isolated one-location gaps remain navigable ordinary sea without current arrows.
- Align unambiguous current passages with their actual exits, including ordinary water at
  their ends. Preserve the generated land and relief. Epoch 53.

## 0.13.15 — 2026-10-27

- Keep sea classifications consistent with planned ocean lanes when closed water is folded,
  complete any route ends introduced by later crossings and check navigation before the
  expensive export stages. Epoch 52.
- Keep location, province and area replacements separate when vanilla reuses a name. Choose a
  drawable river-fragment start when the first one leaves no room for a confluence marker,
  without changing the physical river or discarding its drawing pixels.
- Check the location limit against final identities, avoiding a premature refusal when generated
  sea cells share a retained ocean identity.
- Show generation errors in a selectable, scrollable panel with explanations for ocean,
  river, location-limit, file and unexpected errors. Offer an immediate retry with a different
  seed and the same settings.

## 0.13.14 — 2026-10-27

- Align currents on straight designed crossings to the band's geometry. The direction is
  chosen consistently along each band from its continued source currents; ambiguous broad
  junctions retain their interpolated flow. Epoch 51; game rendering remains unverified.

## 0.13.13 — 2026-10-27

- Plan useful crossings over the generated water before partitioning sea locations. Their
  centre lines are simplified through unobstructed water and their bands become connected
  sea-cell geometry, while actual currents still require a reachable existing source.
- Join small, disconnected retained-ocean remainders to an adjacent navigable sea when they
  share an edge; preserve principal vanilla identities and landlocked remnants. Epoch 50;
  in-game rendering and navigation remain unverified.

## 0.13.12 — 2026-10-27

- Plan crossings between distant shore stretches and retained water from the generated geography,
  remove isolated closed-water slivers before zoning, and name impassable water for its area.
- Partition generated sea cells by Euclidean distance so their shared borders do not develop the
  large Manhattan-distance elbows seen in the owner's hover screenshot. Epoch 49; game rendering
  and navigation remain unverified.

## 0.13.11 — 2026-10-27

- Build sea locations against the installed game's current bands, rather than approximating their
  shape with unrelated sea-cell borders. Complete cyclic open-ocean ends, align unambiguous narrow
  currents with their routes, and reject currents without a reachable, unambiguous source. Epoch 48;
  offline candidate, with no new EU5 launch.

## 0.13.10 — 2026-10-27

- Set up sacred centres as theocracies without inheriting monarchy laws and
  privileges, following the vanilla Tibetan setup. Epoch 47; offline candidate.

## 0.13.9 — 2026-10-27

- Keep vanilla's `ai_balanced` as the normal baseline. Countries receive a more
  distinctive personality only for explicit threats, rivalries, diplomatic ties,
  a great empire's designated prey, or a defining society archetype; a coastline,
  population advantage or ordinary border alone no longer forces a personality.
  The report includes every selection signal, including confederation membership.
  Epoch 46; offline candidate, with no EU5 launch.

## 0.13.8 — 2026-10-26

- Choose generated countries' vanilla AI personalities from their generated context: comparative
  population and technology, borders, markets and coasts, empires' prey and threats, rivalries,
  alliances, subjects and extraordinary-society archetypes. Selection is deterministic and each
  country's profile has an auditable reason in `report.json`; Balanced remains for ordinary border
  states without a defining strategic signal. Epoch 45; offline candidate, with no EU5 launch.

## 0.13.7 — 2026-10-26

- Generated landed New World countries receive a reproducible AI personality assignment, sampled
  by the frequencies of explicit country assignments in the installed game's 1337 setup. Pop-only
  tribal groups remain unassigned; vanilla personality definitions and the setup file are read
  locally and validated. Epoch 44;
  game behavior not yet rechecked.

## 0.13.6 — 2026-10-26

- Correct the mod defects identified in the owner's completed EVXP campaign.
  Treaty comparisons use native scoped numeric values; generated treaty files
  carry UTF-8 BOMs and geography labels in all eleven official languages.
- River drawing fragments stop before the final raster column: EU5 discovers
  components with bounded coordinates but its line walker can normalize that
  column's next neighbour to column zero, joining unrelated drawing fragments.
  Physical drainage, carved valleys and continuous location identities stay intact.
- Write exactly one VFX locator per final location, including retained oceans;
  reject duplicate identifiers and incomplete whole-world VFX coverage.
- Derive starting town templates from the installed guild-capacity rules and
  generated development/population. Initial guild levels fit even at the lowest
  market access; vanilla building rules and generated population are preserved.
  Epoch 43; offline candidate, with no new EU5 launch or save migration.

## 0.13.5 — 2026-10-26

- Generated locations keep one identity across the map's raster edge, as vanilla does.
  Removed the legacy seam split for land, sea, lakes and wastelands, including from the
  land cache. This removes the artificial straight border and the extra adjacency in
  the owner's immediately reproducible Towa troop-raising case. Mainland, relief and
  rivers are preserved; no engine patch or replacement geography. Epoch 42. Written
  output and reproducibility checked offline; the owner's
  [22F4 test](experiments/068-continuous-location-identities/README.md#owner-crossing-test-22f4-2026-10-26)
  verifies post-fix troop movement across the seam without a hang (C380).
- When a generated region has no counterpart for a former sea area, setup discoveries
  and script references use the same geographic replacement binding. A vanished
  discovery area no longer retires an otherwise retained country. Existing validators
  still reject unresolved references and incompatible destinations.

All notable changes to Random New World. The project has one product version ([ADR 0003](docs/adr/0003-versioning.md)): `0.MINOR.PATCH` is development, MINOR rises when the owner accepts a roadmap phase in game, and the first Steam Workshop publication will be 1.0.0. Any change to generated output raises at least PATCH. A change to any file of a world's mod other than `.metadata` also starts a new **algorithm epoch** with a new reference world.

`C###` numbers refer to the [claims ledger](docs/research/claims-ledger.md). Evidence labels (`[V-GAME]`, `[V-EXEC]`, …) are explained in [CONTRIBUTING](CONTRIBUTING.md#evidence-labels). Entries without an in-game result have been checked offline only.

## [Unreleased]

- Generator interface improvements:
  - Fixed preview zoom and drag on the "World" tab. The scale constraint now considers both width and height rather than width alone, enabling smooth wheel zoom, scroll drag, and double-click fit on height-constrained preview views.
  - Added an "About…" dialog with application details, version, author, licence, legal disclaimer, and links to the GitHub repository, documentation, issues tracker, and changelog. Accessible from the main window header and the Settings dialog, translated into all eleven official languages.
- Two draws in the window's world type list. **Random** draws one of the five world types, and **Total Chaos** draws a type and every Advanced value within its playable range. Random draws its world type again at each press of the random button; Total Chaos is drawn only when chosen, and its button press only gives a new seed. Both draws stay inside the location budget. The world made is an ordinary world of the type drawn: its values travel in its world code, as any other choice does. No generated output changes. Checked offline: three Total Chaos worlds were made on build 26142040 and finished without error.
- Generator progress keeps its stage description on one fixed-height line, shows a live ETA that adapts to the weighted stage pace measured in the current run, and uses the same rounded percentage in the world list and progress bar.
- The Workshop description is rewritten for players, as EU5 mod pages are: what a world holds, a quick start, the window's choices, why there is a program, the limits, a FAQ and links, with an emoji for each section. It is kept in Steam's markup, ready to paste, in all eleven official languages, and each text is checked against Steam's limit of 8,000 bytes (C277).
- Generator library: select several worlds with Ctrl/Shift or Select all, then remove their mods from EU5 directly below the list. Codes and pictures stay in the library. A separate bulk deletion asks once before deleting library records and kept files. Selection survives list updates; removal no longer needs the game installation, and deletion errors stop the batch visibly (C266). The library panel takes its width from the splitter alone: its texts wrap or clip instead of setting a minimum, so a wide font or an error that names a long Windows path no longer widens the window past 1080 pixels.
- Repository prepared for publication: new README, changelog, contribution, security and conduct documents, issue and pull-request templates, documentation index. Completed agent hand-off notes were retired, and the history was cleaned of local machine details.
- Windows fixes found by the first CI run on Windows. The window's self-test closes its log before removing its temporary folder. The atlas cache also compares file sizes, so a file rewritten within one clock tick is not served stale. Tests now write fixtures with LF line endings, escape Windows paths in Steam's VDF, use short test ids, and wait for the window to enable a control before clicking it. A notice about a world's visibility is no longer wiped by the refresh that the change triggers.

## 0.13.4 — 2026-10-26

- Every generated map mod now has a short description introducing Random New World Generator, giving its world code, and pointing players to the Steam Workshop to create their own worlds. Metadata-only change; algorithm epoch 41 is unchanged.

## 0.13.3 — 2026-10-26

- Installed RNW worlds are recognized automatically from their world code or saved recovery data (C354–C356). Their existing mod folders and playsets stay intact. New application-generated worlds carry a library recovery bundle in `.metadata`, including their atlas, pictures, original record and input manifest; private notes, favourites and user tags stay in the library. Recovery checks the record and asset hashes before committing a full entry, handles metadata-first copies, and preserves existing names and notes. The open window notices new mods and library entries without resetting selection or unsaved notes. Legacy worlds with only a code remain usable, with their missing build/record shown honestly. All new wording is translated into every official language. The Maps panel yields its width to the splitter so wide translations and large desktop fonts cannot expand the window past its minimum supported size. This changes application behaviour and metadata only: algorithm epoch 41 and its reference world remain unchanged.

## 0.13.2 — 2026-10-26

- Ocean routes continue to another lane, coastal water or retained navigable water instead of ending inside impassable ocean (C349–C352). The 657Q report reproduced four open-ocean ends; the gap beside Ruaziasleir Coast is one closed internal cell. The planner opens it and completes the other two ends, adding eleven lane cells in total. Continuations prefer the incoming course's outward direction and cannot loop straight back into their own stem. An independent export check rejects reachable lanes with an open-ocean dead end. Version 0.13.2, algorithm epoch 41; checked offline, with no EU5 launch.

## 0.13.1 — 2026-10-26

- Map object VFX locator generation completed for all expanded ocean locations (C348). When `expand_oceans` adds new `rnw_ocean_*` wasteland locations to `definitions.txt`, their positions are now explicitly exported into `generated_locators_vfx.txt`. In vanilla EU5, all 28,573 locations require a VFX locator; with ocean expansion, all 30,565 locations now have full 1:1 locator coverage, eliminating the engine's `map object locator "vfx" is incomplete!` startup error. Validated offline with an explicit test in `verify_locators`. Algorithm epoch 40 with updated reference world digest.
- Diagnostic audit of corrupted country-name formatting in TR46 observer logs (`error.log:1210–1269`, C347). Traced via binary analysis of `countryname.cpp:1135` and `pdx_text_formatter.cpp:807` to vanilla Jomini country acronym formatting on an Old World Moroccan civil war (`game.log:7389`), producing control-byte-polluted initials `\x15.\x15.W.R.`. Attributed to vanilla engine; no generator defect.

## 0.13.0 — 2026-10-25

- In-game acceptance of the cylindrical wrap, impassable mountain relief and TR46 candidate fixes by the owner (C345-C346). ADR 0003: MINOR rises when a roadmap/campaign phase is accepted in game. The visual seam at the horizontal map wrap is confirmed absent in game (TR46-06a CLOSED [V-GAME]). Impassable mountains are visibly improved and accepted for release (TR46-01 / TR46-02 ACCEPTED [V-GAME], further aesthetic ridge improvements postponed to post-release). No file of a world changes; epoch stays 39 and the reference world is the one of 0.12.9.

## 0.12.9 — 2026-10-25

- Tordesillas follows the continuous New World longitude axis across the raster seam. Its side selection, line moves, side-swap estimates, map shading and final province claims use the same generated coordinates; the western continuation of a mainland is no longer treated as east merely because it is drawn at raster right. Vanilla religion, ownership, existing-claim and province-granularity rules are preserved. Coordinates are immutable native geography/value data, with no campaign startup repair or engine modification. Offline candidate; engine behavior remains unobserved.

## 0.12.8 — 2026-10-25

- Compatible connected impassable land becomes one location before provinces and areas are built, retaining distinct biome boundaries. Generated highlands gain fine eroded height detail sampled from the installed vanilla mountain sources, with continuous wrap support and preserved river lines. Epoch 38; checked offline, final game appearance remains unobserved. Administrative regrouping can rebind native cultures/religions and their dependent start data.

## 0.12.7 — 2026-10-25

- Nearby coasts now receive short local shipping connections as well as global access to the Old World; retained navigable boundary contacts continue into open water. Connected closed water is no longer divided into arbitrary 48-cell oceans with unrelated names. Script replacements preserve ports and passable water, fixing the inland landfalls found in TR46's western voyage. Epoch 37; checked offline, engine navigation and expedition outcomes remain unobserved.

## 0.12.6 — 2026-10-25

- Primary edge heightmaps now contain periodic source pixels beyond the world boundary, with matching source dimensions, cached geometry and original instances. Interior height/material samples keep their alignment and values. This replaces outside-only duplicate placements and provides primary source coverage for boundary vertices and tested page halos while preserving full mainland wrap. A stale layer size now fails before writing. Epoch 36; checked offline, the reported terrain crack remains open pending engine appearance.

## 0.12.5 — 2026-10-25

- Rivers crossing the map seam now receive the starts and tributary markers required by each planar raster fragment. The continuous drainage, channel widths and carved valleys are retained; networks away from the seam keep their exact raster codes. This addresses TR46’s missing river-source errors without changing the continent shape or restoring a seam strait. Epoch 35; checked offline, engine rendering remains unobserved.

## 0.12.4 — 2026-10-25

- Replaced coastlines now include their offshore visual footprint. Height and material synthesis covers the old shelf beside removed islands, including across decal and map boundaries, while retaining Old World land. Water colour and foam are rebuilt where the changed coast affects their distance field and blur, even outside the replaced location colours. This addresses the remaining original-Alaska shelf rims near Chukotka reported in TR46. Location identities and land generation are unchanged. Epoch 34; checked offline, rendered result not yet observed in game.

## 0.12.3 — 2026-10-25

- Continent-scale noise now interpolates with 16-bit fractions. The former 8-bit fractions held the large-scale field flat for about 14 pixels, then jumped, producing long straight teeth on thresholded coasts. This fixes the field itself, including climate and relief that use the shared kernel; no post-generation coast smoothing. Epoch 33.
- Heightmap placements now continue periodically outside both horizontal map edges, in the terrain cache and instance files. The vanilla decal contract excludes a placement's upper endpoint, which left the world-edge sample and outside page halos without their opposite-side terrain. Original textures and interior placements are retained; no shader/engine change. Offline tests cover boundary/halo samples and unchanged interior coverage. The owner's 0.12.2 screenshot confirms a physical crack; the new placement's engine result is still unverified (C293–C295).

## 0.12.2 — 2026-10-25

- The New World can continue across the map edges as one continent. Removed the mandatory seam strait that had isolated the former-Alaska part near Japan, including its coast ramp and exclusion of drawn land. Terrain sampling and fine detail now continue across the wrap; water distance, foam blur and detail use horizontal wrapping, and roads cover contacts across the seam by the short route. Existing worlds retain their geography; newly generated worlds use epoch 32. Checked offline; the new seam terrain and road rendering have not been observed in game (C289–C290).

## 0.12.1 — 2026-10-25

- Seeded placement of the land-noise lattice removes fixed high-variance positions that favoured recurring island outlines in the narrow former-Alaska part of the canvas near Japan. One origin applies to the whole New World across the map wrap; there is no regional land quota or island deletion rule. A lobe may stay ocean or contain islands according to the seed. Existing worlds keep their maps; newly generated worlds use epoch 31 (C286–C287, checked offline).

## 0.12.0 — 2026-10-24

- **Optional ocean expansion (S2).** *Expand generation into the oceans* is enabled by default and recommended. It adds a fixed ocean sector around the Americas, preserving the Old World and protected islands; unchecking it uses the original coast-following canvas. The choice travels in the world code, sketches, land templates and rerolls. Codes made before 0.12.0 select the original canvas. The canvas grows from 37,978,627 to 53,240,944 pixels on the current map contract.
- Surviving closed oceans keep their vanilla names in every official language. Connected retained and generated water shares one location; land or lanes separating it produce separate connected locations with the same name. Disconnected ocean remnants no longer exclude an entire closed ocean from generation. Passable water, currents and ports remain separate.
- Location density and the window's budget estimate account for the larger domain. Discovery uses the actual generated coastal areas, including new ones and omitting regions that have become landlocked. A short gap crossing two sea zones no longer produces an invalid army crossing. Epoch 30; expanded-map engine results remain unverified.
- Verification uses the project's Python 3.12 environment explicitly, resolving the previously recorded type-checker discovery failure.

## 0.11.6 — 2026-10-24

- **L1: the generator's window in every official language.** The window starts in the language Steam runs the game in, or in the one chosen in Settings (the change applies at the next start). All its texts are translated into the ten other official languages: export stages, messages and errors included. Numbers are grouped the local way. Maps show place names in the window's language, and, when the game is installed, the game's own names for cultures, religions, resources and terrain. Every language is tested to fit the smallest supported window size. The atlas beside a world's mod is now format 2, which stores names as phrases; format 1 is still read. The mod's files are unchanged, so this stays in epoch 29.
- The Workshop description is written in every official language (`docs/workshop/`), each checked against its English source. A mod's metadata holds one language only, so the mod list's titles stay English (C276).

## 0.11.5 — 2026-10-24

- **L1: the world's mod in every official language** ([localization](docs/localization.md), C268–C274). The stories, formable countries and exceptional places are translated into Brazilian Portuguese, French, German, Japanese, Korean, Polish, Russian, Simplified Chinese, Spanish and Turkish. Their English was rewritten first: fewer repeated devices, more of the country's own voice, as the game's events have it. Generated names follow each language's geography: *Море Кайра*, *Kaira-Meer*, *Mer de Kaira*, *カイラ海*; parts of a sea are *Западная часть моря Кайра* or *Golfe d'Akaira du Nord*; formables are *Кайрский союз*, *Kairanische Union*, *Unia Kairańska*; colonies are *Новая Кайра* or *ヌエバ・カイラ*. Russian, Japanese, Korean and Chinese write every generated name in their own script, as the game does with its American names. Country adjectives take the form the game's texts complete in Russian, Polish and German. A release check fails on a missing or outdated translation. Epoch 29, reference world of 814 files.

## 0.11.4 — 2026-10-24

- **N5: region and area keys by physical content** ([design and audit](docs/research/n5-region-keys.md), C262–C265). The 14 American land regions and 135 land areas keep their vanilla parents, and each key goes to the generated part whose climate, relief, coast and relative size are closest to the vanilla template, chosen by one global integer assignment (position only breaks ties). On three worlds the total template difference falls by 18.91 to 22.26 per cent, and the Old World is unchanged. Region parts are built before names are assigned, with room for every original area. Epoch 28, reference world of 814 files.

## 0.11.3 — 2026-10-24

- Fixes from the 0.11.2 sitting and the seed-210 regression ([046](experiments/046-sitting-fixes/README.md), C257–C261):
  - The sea planner no longer emits an empty area when an ocean area survives entirely in vanilla water.
  - The lobby handles an absent selected country through an optional saved scope.
  - Map-name replacements occupy their installed localisation paths and no longer define the same keys in an extra file.
  - The window reports completion only after its library holds the finished world.
- Epoch 27.

## 0.11.2 — 2026-10-24

- **R7d: more varied societies** ([natives](docs/natives.md), C251–C253). Besides the great empire, a world can now hold:
  - a sea league: 3 to 5 republics on one sea, allied in a ring, with a city and a market at the hub's port;
  - a highland confederation: 3 to 6 tribes of one faith in one `tribal_confederation`;
  - a fractured realm: 3 or 4 rival centres;
  - a sacred centre: a theocracy among rivals of its faith.

  Each uses records the vanilla 1337 setup already uses, with a cost beside every gain. With the chance set to 0 the world is byte for byte as 0.11.1 made it. The window calls the control *Extraordinary peoples*. Epoch 26, reference world of 792 files.

## 0.11.0 – 0.11.1 — 2026-10-24

- **0.11.0:** `[V-GAME]` the sea phase (S1) is accepted in game. The owner observed the 0.10.14 world for four months of game time, and the logs show no port, lane, topography, current or crossing error (C248).
- **0.11.1:** the game's closed ocean zones have no unit or combat locators, and generated closed zones no longer have them either. The lobby's scripted GUI checks `country_exists` before asking about the selected country, which removes 263 script errors a session (C249–C250). Epoch 25.

## 0.10.12 – 0.10.14 — 2026-10-24: sea geography

- **0.10.12:** ports are assigned so that every coastal sea zone has one wherever the land allows. Water is named by its shape (seas, gulfs, bays, straits, coasts, capes, island waters), and the game's ocean areas keep their names in every language. The game's own kinds of water are used: deep ocean, inland sea, narrows. Generated deep water continues the game's currents (C232–C240). Epoch 22.
- **0.10.13:** `[V-GAME]` the open ocean is closed to ships, as in the game: lanes one or two cells wide follow the currents, and the remaining deep water is impassable `ocean_wasteland` (C241–C244). Epoch 23.
- **0.10.14:** strait crossings. Landmasses that come within 36 pixels are brought together to a narrow channel, and every pair of lands across a run of at most 9 pixels of one sea zone gets an `adjacencies.csv` row (C245–C247). Epoch 24.

## 0.10.0 – 0.10.11 — 2026-10-23: New World content

- **0.10.11:** offline audit of N0 to N4 ([audit](docs/research/n0-n4-audit.md)). Three faults are repaired: `province_definition:` references are remapped, hidden story events have titles, and the DLC pyramid models of Teotihuacan and Cholula are no longer moved to random places. The export now refuses a world in which a vanilla script object vanished without a decision (C222–C231). Epoch 21.
- **0.10.10:** *Contact across the ocean* and *Colony becomes a country* stories, a *Postcolonial federation* formable and 70 colonial names (*New X*, built from each region's generated name) (C218–C220).
- **0.10.9:** four stories: *Harvest and food supply*, *Route and market*, *Great alliance*, *Empire and periphery* (C215–C217).
- **0.10.8:** four formable families: *Highland confederation*, *Maritime league*, *Cultural commonwealth*, *Regional realm* (C212–C214).
- **0.10.7:** `[V-GAME]` the New World's countries are dimmed in the lobby list instead of hidden, which ends the list's flicker (C205–C211).
- **0.10.6:** `[V-GAME]` fixes from the first console sitting on EU5 1.4.4 (C198–C204).
- **0.10.5:** content model and first stories: *River centre*, *Sacred centre* and the *River-basin union* formable (C193–C196).
- **0.10.4:** five rare resource places replace the vanished historical bonuses: silver, a mercury lode, rich fisheries (C189–C190).
- **0.10.3:** N0 decisions carried out. American historical events, colonial names, colonial formables and the Panama canal are gated off on generated land, and historical formables take the places of their culture (C187–C188).
- **0.10.2:** the mod's languages are taken from the installation; all eleven official languages are written, including Turkish (C178, C186).
- **0.10.0 – 0.10.1:** the country-selection cover uses vanilla terra incognita drawings (C172–C174).

## 0.9.24 – 0.9.33 — 2026-10-22 to 2026-10-23

- **0.9.33:** holders of the great empires' opinions discover their partners' capitals (C170–C171).
- **0.9.32:** the country-selection cover stays on the map and off the frame (C169).
- **0.9.30 – 0.9.31:** the spline network: road strips for generated locations, in vanilla's order. `[V-GAME]` no strip errors, and roads are drawn (C161–C168; [interoperability register](docs/research/interoperability.md) R-001).
- **0.9.29:** great empires with vanilla ranks, royal roads, feared neighbours and resentful vassals (R7c, C160).
- **0.9.28:** technology levels and regional families from each society (R7b, C159).
- **0.9.26 – 0.9.27:** extended New World cover and lobby guards. The cover is isolated in a private map-mesh include so loading screens and character scenes keep vanilla shaders (C150–C154).
- **0.9.25:** verified against EU5 1.4.3 (Steam build 26105915) (C148–C149).
- **0.9.24:** reproducible layered worlds and the independent generator application: world codes, library, rerolls, world files, queue, atlas ([ADR 0010](docs/adr/0010-layered-worlds-and-a-generator-of-its-own.md), C141–C147).

## 0.9.1 – 0.9.14 — 2026-10-19 to 2026-10-21

- **0.9.14:** every world is a mod of its own. Adds world types, playable settings ranges and spoiler-free pictures (C116–C120).
- Delivery decided: one Workshop item carries the generator, and worlds are built locally ([ADR 0009](docs/adr/0009-hub-mod-with-generator.md)). The project is licensed under MPL-2.0.
- Rust core for the hot kernels ([ADR 0005](docs/adr/0005-native-core.md)), machine-aware threads and memory ([ADR 0006](docs/adr/0006-machine-resources.md)), and the Qt application window ([ADR 0007](docs/adr/0007-application-window-and-packaging.md)).
- **0.9.6 – 0.9.13:** EU5 1.4.2 support, collision-free localisation keys, government templates, and fixes found against the vanilla 1.4.2 baseline log.
- **0.9.4 – 0.9.5:** compact, connected areas and regions; coastal water belongs to the region of its shore.
- **0.9.2 – 0.9.3:** start development, harbours and market villages from the societies (R7a, C73–C76).
- **0.9.1:** one product version for the mod and its output (ADR 0003).

## Earlier development — 2026-10-13 to 2026-10-19

- **R6 (generator 0.8.0 – 0.9.0):** native societies (hearths, cultures, religions, states, tribes, towns, markets, holy sites), place names in local languages, and vassals. `[V-GAME]` loads with visible states (C67–C72).
- **V1 (generator 0.4.0 – 0.7.0):** terrain from one relief, climate and biome model, rivers from drainage, and coastlines that follow the seed. `[V-GAME]` accepted by the owner (C47–C66).
- **T3 (2026-10-14 – 15):** a New World with new location IDs replaces the 1337 Americas, and its terrain decals, water, foam and lake meshes are rebuilt. `[V-GAME]` the first playable start (C42–C46).
- **D0 (2026-10-14):** the first deterministic geography generator: moved land–sea boundaries between existing American location IDs, byte-reproducible. `[V-GAME]` location outlines follow the mod's raster (C28–C34).
- **Research (2026-10-13):** inventory of EU5 1.4.1, the map contract and its fingerprint, the feasibility ladder, and a metadata-only test mod (C01–C27).
