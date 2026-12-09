"""Every string the window shows, in English, and the language the window speaks.

The English is here; the other official languages are the ``window`` catalogs
(``rnw.translations``). The window starts in the language the player chose in its settings, else
the language Steam runs the game in (``discovery.game_language``), else the system's, else
English (``docs/localization.md`` §2.2). ``set_language`` is called once before the window is
built; a change takes effect when the generator starts again.
"""

from __future__ import annotations

import locale
from functools import cache
from typing import Final

from rnw import __version__, epoch, history_presenter, translations
from rnw.gui.phases import PHASES
from rnw.languages import SOURCE
from rnw.messages import MESSAGES, Said
from rnw.progress import STAGES
from rnw.settings import SettingsError
from rnw.worldfile import WorldFileError

TITLE: Final[str] = "Random New World"
GAME: Final[str] = "Europa Universalis V"
RELEASE_NOTES_URL: Final[str] = (
    f"https://github.com/Sir-Starch/eu5-random-new-world/releases/tag/v{__version__}"
)
STRINGS: Final[dict[str, str]] = {
    "continent.title": "Continents",
    "whole_world": "The whole world",
    "continent.america": "America",
    "continent.america_real": "America as in the game",
    "continent.africa": "Africa",
    "continent.oceania": "Oceania",
    "continent.choose": "Select at least one continent.",
    "continent.morocco": "Morocco's Iberian holdings",
    "continent.morocco.restore": "Keep Morocco",
    "continent.morocco.emirate": "Independent Algeciras",
    "continent.morocco.castile": "Join Castile",
    "continent.morocco.granada": "Join Granada",
    "continent.mamluks": "Mamluk holdings in Asia",
    "continent.mamluks.restore": "Keep Mamluks",
    "continent.mamluks.damascus": "Independent Sultanate of Damascus",
    "continent.realms": "African realms",
    "continent.realms.about": (
        "Preserves the vanilla name, ruler, people, and events on generated land."
    ),
    "continent.africa.asia_connection": "Require land connection to Asia",
    "continent.africa.asia_connection.info": (
        "Africa can connect to Asia along the Arabian coast or at the original border. "
        "When off, Africa may be separated by sea."
    ),
    "continent.africa.asia_connection.vanilla": "Require original Africa–Asia border",
    "continent.africa.asia_connection.vanilla.info": (
        "Requires a land bridge at the original Sinai border (extra Arabian connections may "
        "still appear). Recommended when keeping the Mamluks."
    ),
    "continent.africa.iberia_connection": "Allow land bridge to Iberia (no strait)",
    "continent.africa.iberia_connection.about": "Can close the Strait of Gibraltar",
    "continent.africa.iberia_connection.info": (
        "Allows Africa to connect to Iberia by land at Gibraltar, enclosing the Mediterranean "
        "so its ports cannot reach the ocean. When off, the strait stays open. If "
        "\u201cKeep a sea route around the world\u201d is on and no other route exists, "
        "a narrow channel is cut elsewhere."
    ),
    "continent.africa.iberia_connection.required": "Require land bridge to Iberia",
    "continent.africa.iberia_connection.strait": "Require strait crossing to Iberia",
    "continent.africa.iberia_connection.strait.about": "Armies can cross between Iberia and Africa",
    "continent.africa.iberia_connection.strait.info": (
        "Guarantees a narrow strait between southern Iberia and Africa with an army crossing, "
        "keeping the sea open between the Mediterranean and the Atlantic."
    ),
    "continent.sea_circumnavigation": "Keep a sea route around the world",
    "control.natives.turbulence_permille": "Historical turbulence",
    "control.natives.turbulence_permille.about": (
        "Frequency of conflicts and political shifts during the three centuries before 1337."
    ),
    "quick.turbulence": "Historical turbulence",
    "quick.turbulence.about": "Conflicts and political shifts before 1337.",
    "quick.turbulence.calm": "Calm",
    "quick.turbulence.varied": "Varied",
    "quick.turbulence.turbulent": "Turbulent",
    "undo_roll": "Undo roll",
    "task.undo": "Restoring previous version…",
    "task.reroll": "Creating new version…",
    "copy_tag": "Copy tag",
    "copy_picture": "Copy image",
    "destination.library": "Save to library",
    "destination.mod": "Export mod to folder",
    "destination.world": "World file only",
    "destination_choose": "Choose destination…",
    "destination_missing": "Choose where to save this world first.",
    "tab.notes": "Notes",
    "starred": "Favourite",
    "user_tag": "Your tag (up to 64 characters)",
    "notes_hint": "Notes about this world (up to 16,384 characters)",
    "save_notes": "Save notes",
    "notes_saved": "Notes saved.",
    "candidates": "Choose a continent…",
    "candidates_hint": (
        "Preview six continent sketches before generating. This reveals their terrain. "
        "Select one to use its seed and settings, or add favorites to the queue. "
        "Final coastlines may shift slightly when locations are generated."
    ),
    "candidate_item": "{number} · {land:g}% land\nSeed {seed}",
    "enqueue": "Add to queue",
    "run_queue": "Run queue",
    "clear_queue": "Clear queue",
    "queue_empty": "Add a world to the queue first.",
    "queue_count": "{count} queued",
    "queue_added": "Added to queue: seed {seed}.",
    "queue_duplicate": "This world is already queued or generating.",
    "queue_follows": "The queue starts automatically when the current generation finishes.",
    "queue_remove": "Remove from queue",
    "queue_making": "Generating",
    "queue_failed_count": "{count} failed",
    "queue_failed_hint": (
        "Failed worlds stay in the queue with their errors while the next one starts. "
        "Run the queue to retry, or remove them."
    ),
    "queue_all_failed": "All {count} worlds failed. Last error: {message}",
    "finished_queue_failed": ("Done in {seconds} s. {count} failed (kept in queue with errors)."),
    # -- the game, the profile and the settings dialog --
    "game": "Game",
    "profile": "Profile",
    "language": "Language",
    "language.game": "Match game ({language})",
    "language.restart": "Takes effect on next launch.",
    "browse": "Browse…",
    "settings": "Settings…",
    "settings_title": "Settings",
    "game_status": "Europa Universalis V · build {build}",
    "new_tab.world": "World",
    "new_tab.advanced": "Advanced",
    "new_tab.output": "Save and play",
    "new_tab.queued": "Save and play · {count} queued",
    "world_identity": "Seed and world code",
    "land_tools": "Land sources and previews",
    "output": "Output",
    "output_hint": (
        "Every world is saved in your library. You can add its mod to EU5 now, keep it for "
        "later, or export a copy. World files store the recipe and preview maps."
    ),
    "queue_title": "Batch generation",
    "queue_hint": (
        "Add the current settings to the queue, then change the seed or options for the next "
        "world. You can keep adding worlds during generation; the queue runs them in order."
    ),
    "progress_details": "Show stage details",
    "retry_new_seed": "Retry with new seed",
    "generation_unsupported_build": (
        "This version of Random New World does not support the installed EU5 map files. "
        "Update the generator or switch to a supported EU5 version."
    ),
    "generation_sea_error": ("Could not build a consistent ocean layout. Details: {detail}"),
    "generation_file_error": (
        "Could not read or write a file. Check path, permissions, and disk space. Details: {detail}"
    ),
    "generation_location_limit": (
        "This world has {count} locations, exceeding the safety limit of {limit}. "
        "Increase land or sea location size in Advanced, or try another seed."
    ),
    "generation_river_error": ("Could not build a valid river network. Details: {detail}"),
    "generation_unexpected_error": ("Unexpected error during generation. Details: {detail}"),
    "generation_install": "The finished mod will be added to your EU5 profile.",
    "generation_keep": "The finished world will be saved in your library.",
    "generation_copy": "The finished mod will be copied to the selected folder.",
    "generation_file": "The world file will be saved to the selected destination.",
    "visibility": "Before you play",
    "world_visibility_hint": (
        "Applies to this world only. Updates its mod thumbnail and country-selection map "
        "without regenerating. Reopen the Mods manager from EU5's main menu to reload."
    ),
    "visibility_updated": (
        "Visibility updated. Reopen the Mods manager from EU5's main menu to reload."
    ),
    "tab.tools": "Versions and files",
    "world_versions": "Create version",
    "world_share": "Share and export",
    "world_details": "Details and verification",
    "close": "Close",
    "game_line": "EU5 build {build} · {game}",
    "game_line_unknown": "EU5 · {game}",
    "profile_line": "Profile · {profile}",
    "game_missing": (
        "EU5 not found. You can still open world files and view maps, but generating worlds "
        "requires the game files. Set the EU5 folder in Settings."
    ),
    "profile_missing": (
        "EU5 profile not found. Launch the game once to create it, or set the profile folder "
        "in Settings."
    ),
    "not_a_game": "Not a valid EU5 folder (missing game/in_game/map_data).",
    "not_a_profile": "Folder does not exist.",
    # The box is "covered" where the stored preference (`show_new_world`) says "shown": checked
    # means the New World is hidden, which is the default.
    "lobby_cover": "Terra Incognita in the lobby",
    "lobby_cover_about": "Hides generated lands before you play",
    "lobby_cover_hint": (
        "Hides generated continents under terra incognita on the country-selection map and "
        "preview images until you play. You can change this later without regenerating."
    ),
    "about_generator": (
        "Generates new continents for EU5: America, Africa, and Oceania, separately or together. "
        "Each generated world is a standalone mod—enable it in your playset to play, or share its "
        "code or world file. This generator does not need to be enabled."
    ),
    "about": "About…",
    "about_title": "About Random New World",
    "about_tip": "About this application",
    "about_subtitle": "Procedural continent generator for Europa Universalis V",
    "about_description": (
        "Generates new geography, climates, rivers, and societies for your chosen continents "
        "(America, Africa, or Oceania), keeping the rest of the EU5 world intact.\n\n"
        "Each world is a standalone mod: enable it in your playset to play, or share its world "
        "code or export file."
    ),
    "about_author": "Author",
    "about_license": "Licence",
    "about_links": "Links",
    "about_homepage": "GitHub Repository",
    "about_workshop": "Steam Workshop",
    "about_documentation": "Documentation",
    "about_issues": "Report an Issue",
    "about_changelog": "Changelog",
    "about_disclaimer": (
        "Europa Universalis V is a registered trademark of Paradox Interactive AB. "
        "This project is unofficial and not affiliated with Paradox Interactive."
    ),
    # -- the list of worlds --
    "worlds": "Worlds",
    "new_world": "New world",
    "new_world_running": "New world · {percent} %",
    "world_line": "{when} · {place}",
    "list.in_game": "in game",
    "list.kept": "in library",
    "list.code_only": "code only",
    "stray_name": "Unregistered world",
    "stray_line": "{folder} · in game",
    # -- a new world --
    "type": "World type",
    "type.supercontinent": "Supercontinent",
    "type.supercontinent.about": "One large landmass with a few islands.",
    "type.continents": "Continents",
    "type.continents.about": (
        "Large continents, often joined by isthmuses, plus surrounding islands."
    ),
    "type.small_continents": "Small continents",
    "type.small_continents.about": "Three or four separate continents of similar size.",
    "type.archipelago": "Archipelago",
    "type.archipelago.about": "Five to eleven large islands and many smaller ones.",
    "control.new_world.wall_allow_gaps": ("Allow gaps in the wall"),
    "control.new_world.wall_allow_gaps.about": (
        "Allows sea passages and islands to split the wall. Turn off for a continuous landmass."
    ),
    "type.wall": "The Wall",
    "type.wall.about": (
        "A north-south continent with a central mountain range. May break into islands and "
        "straits when gaps are allowed."
    ),
    "group.wall": "The Wall",
    "control.new_world.wall_width_permille": "Wall width",
    "control.new_world.wall_width_permille.about": (
        "Maximum width as a share of the generation area. Uses the Land budget first, leaving "
        "less room for side continents."
    ),
    "control.new_world.wall_position_permille": "Wall position",
    "control.new_world.wall_position_permille.about": (
        "West-to-east position. Curves around protected islands in its path."
    ),
    "control.new_world.wall_coast_permille": "Coastal irregularity",
    "control.new_world.wall_coast_permille.about": (
        "Strength of bays, peninsulas, and coastal islands along the wall."
    ),
    "control.new_world.wall_ridge_permille": "Mountain spine",
    "control.new_world.wall_ridge_permille.about": "Height of the longitudinal mountain range.",
    "type.omerika": "Omerika",
    "type.omerika.about": (
        "Follows the general outline of the real Americas, with new coastlines, terrain, "
        "rivers, and societies."
    ),
    "type.fantasy": "Fantasy continent",
    "type.fantasy.about": (
        "Generates a hand-drawn style landmass with jagged coasts and inland seas sized to "
        "the continent's area. Takes about 30 seconds."
    ),
    "group.omerika": "Omerika",
    "control.new_world.template_permille": "Likeness to the Americas",
    "control.new_world.template_permille.about": (
        "How closely the landmass matches North and South America. Low values keep only a rough "
        "outline; high values preserve continent positions and sizes. Coastlines, terrain, and "
        "rivers are always generated."
    ),
    "group.fantasy": "Fantasy land",
    "control.new_world.fantasy_permille": "Fantasy shape",
    "control.new_world.fantasy_permille.about": (
        "Blends the coastline toward a generated fantasy landmass shape. Low values only hint "
        "at it; 100% follows it closely while keeping the world type's land amount. Takes about "
        "30 seconds."
    ),
    "type.islands": "Scattered islands",
    "type.islands.about": "Scattered small islands with no major continents.",
    "type.random": "Random",
    "type.random.about": (
        "Picks a world type at random when selected or when Random is clicked, using that "
        "type's Advanced settings."
    ),
    "type.chaos": "Total Chaos",
    "randomize_settings": "Randomize settings again",
    "randomize_settings.about": (
        "Randomize world type and Advanced settings while keeping the seed."
    ),
    "type.chaos.about": (
        "Picks a random world type and randomizes every Advanced setting within its playable range."
    ),
    "quick": "World basics",
    "quick_hint": "Set the overall balance here, or fine-tune values in Advanced.",
    "quick.custom": "custom",
    "quick.land": "Land",
    "quick.land.about": (
        "Share of the continent's area covered by land. More land slightly increases location "
        "sizes to stay within EU5's 32,000-location limit."
    ),
    "quick.land.little": "Little",
    "quick.land.normal": "Normal",
    "quick.land.much": "Much",
    "quick.peoples": "Native peoples",
    "quick.peoples.about": ("Number of native peoples and cultural hearths."),
    "quick.peoples.few": "Few",
    "quick.peoples.normal": "Normal",
    "quick.peoples.many": "Many",
    "quick.states": "Native states",
    "quick.states.about": ("Share of inhabited land held by settled states rather than tribes."),
    "quick.states.few": "Few",
    "quick.states.normal": "Normal",
    "quick.states.many": "Many",
    "quick.empires": "Extraordinary peoples",
    "quick.empires.about": (
        "Chance for a major realm (great empire, sea league, highland confederation, divided "
        "realm, or sacred centre) to form around a cultural hearth and survive to 1337."
    ),
    "quick.empires.never": "Never",
    "quick.empires.seldom": "Seldom",
    "quick.empires.sometimes": "Sometimes",
    "quick.empires.often": "Often",
    "quick.wealth": "Gold and silver",
    "quick.wealth.about": "Frequency of gold, silver, gems, and pearls.",
    "quick.wealth.scarce": "Scarce",
    "quick.wealth.normal": "Normal",
    "quick.wealth.rich": "Rich",
    "seed": "Seed",
    "random": "Random",
    "code": "World code",
    "copy": "Copy",
    "paste": "Paste",
    "code_hint": "Paste a world code to recreate the same world with a matching generator version.",
    "other_version": (
        "Created with generator {made} (running {current}). Recreating the exact original "
        "requires {made}."
    ),
    "other_changes": "This code includes hidden settings; they are preserved.",
    "needs_land_image": ("This world uses a custom land image. Select it via Land from an image."),
    "land_image": "Land from an image…",
    "land_image_tip": (
        "Generate a world from your own image: white for land, black for sea, matching the New "
        "World's aspect ratio. Optional colors: brown = mountains, gold = highlands, light green = "
        "lowlands, blue = lakes."
    ),
    "land_template": "Save template…",
    "land_template_tip": (
        "Export a template image of the playable area to draw in an external editor. Paint land "
        "white (or use the terrain colors from Land from an image). Light grey marks the vanilla "
        "Americas; dark grey marks Old World islands."
    ),
    "task.template": "Generating template…",
    "task.fantasy": "Generating fantasy landmass…",
    "land_image_chosen": "Using custom land image ({id}).",
    "land_image_of": "Using custom land image for {continent} ({id}).",
    "land_image_clear": "Use procedural land",
    "land_image_title": "Choose land image",
    "land_image_files": "Images (*.png *.jpg *.jpeg *.bmp *.tif *.tiff)",
    "map.kept": "Vanilla lands",
    "map.kept_tip": (
        "Unchanged vanilla regions shown for geographic reference. No generated details are "
        "recorded for these lands."
    ),
    "sketch.open": "Sketch continents…",
    "sketch.open_tip": (
        "Generate six quick continent previews with different seeds and pick your favorite. "
        "Takes a few seconds."
    ),
    "editor.real_americas": "America uses vanilla geography and cannot be edited.",
    "editor.not_drawn": "{continent} is not set to generate in this world.",
    "editor.continent": "Continent",
    "editor.continent_tip": "Draw landmass for {continent}",
    "editor.sketch_composed": (
        "When multiple continents are enabled, sketches show the full world. Pick one via "
        "Sketch continents to use its landmass as a starting layer here."
    ),
    "editor.composed_start": "Selected sketch",
    "editor.world": "World position",
    "editor.world_tip": (
        "Shows where the {continent} canvas sits on the world map. Grey marks the playable area."
    ),
    "editor.world_tip_others": (
        "Shows where the {continent} canvas sits on the world map. Light grey is its playable "
        "area; dark grey marks other generated continents. Sketch continents to preview them."
    ),
    "editor.world_sketch": (
        "Shows the {continent} canvas over your selected sketch. Other continents stay as "
        "sketched while your drawing replaces {continent}."
    ),
    "editor.open": "Land editor…",
    "editor.open_tip": (
        "Draw or import custom coastlines and terrain for a continent, starting from presets, "
        "sketches, or an image."
    ),
    "editor.edit": "Open in Land editor",
    "editor.title": "Land editor",
    "editor.preparing": "Preparing map area…",
    "editor.preparing_hint": ("First-time setup takes a few seconds and is cached afterwards."),
    "editor.loading": "Loading canvas…",
    "editor.failed": "Could not prepare map area.",
    "editor.close": "Close",
    "editor.cancel": "Cancel",
    "editor.use": "Use this land",
    "editor.use_tip": "Use this landmass for the new world.",
    "editor.use_blocked": (
        "This landmass cannot be used yet; check the validation notes on the right."
    ),
    "editor.used": "Custom landmass applied.",
    "editor.undo": "Undo",
    "editor.redo": "Redo",
    "editor.zoom_in": "Zoom in",
    "editor.zoom_out": "Zoom out",
    "editor.zoom_fit": "Fit canvas",
    "editor.zoom_100": "Actual size",
    "editor.layer.drawing": "Show drawing",
    "editor.layer.americas": "Show vanilla land",
    "editor.layer.islands": "Show Old World islands",
    "editor.layer.margin": "Show coast margin (land in the hatched band is trimmed)",
    "editor.tools": "Tools",
    "editor.tool.brush": "Brush",
    "editor.tool.eraser": "Eraser (clears layer)",
    "editor.tool.fill": "Fill",
    "editor.tool.line": "Line",
    "editor.tool.rectangle": "Rectangle",
    "editor.tool.ellipse": "Ellipse",
    "editor.tool.move": ("Move and resize layers (hold Shift to unlock aspect ratio)"),
    "editor.tool.pan": "Pan view (or hold Space)",
    "editor.kinds": "Terrain type",
    "editor.kind.sea": "Sea",
    "editor.kind.land": "Land",
    "editor.kind.mountains": "Mountains",
    "editor.kind.highlands": "Highlands",
    "editor.kind.lowlands": "Lowlands",
    "editor.kind.lake": "Lake",
    "editor.kind.wasteland": "Wasteland",
    "editor.kind.sea.tip": ("Open water: covers lower layers to carve bays and straits"),
    "editor.kind.land.tip": "Plain land: generator picks elevation",
    "editor.kind.mountains.tip": "Mountains: mountain ranges and peaks",
    "editor.kind.highlands.tip": "Highlands: hills and plateaus",
    "editor.kind.lowlands.tip": "Lowlands: flat plains and valleys",
    "editor.kind.lake.tip": "Lake: inland water enclosed by land",
    "editor.kind.wasteland.tip": (
        "Wasteland: impassable land that takes the natural biome of its place (desert, tundra, "
        "jungle, mountains…). Each area you paint becomes one huge location where its climate "
        "allows. Counts towards the Wasteland share"
    ),
    "editor.layers": "Layers",
    "editor.layers.name": "Layer {number}",
    "editor.layers.add": "New layer (Ctrl+Shift+N)",
    "editor.layers.duplicate": "Duplicate layer (Ctrl+J)",
    "editor.layers.merge": "Merge down (Ctrl+E)",
    "editor.layers.up": "Move layer up",
    "editor.layers.down": "Move layer down",
    "editor.layers.delete": "Delete layer",
    "editor.layers.drag": "Drag to reorder",
    "editor.layers.hide": "Hide layer",
    "editor.layers.show": "Show layer",
    "editor.layers.rename": "Double-click to rename",
    "editor.layers.tip": (
        "Arrange landmasses, mountain ranges, or lakes on separate layers and position them with "
        "the Move tool. Visible layers are merged for generation."
    ),
    "editor.layers.hidden": "Active layer is hidden; unhide it to draw.",
    "editor.layers.full": "Maximum {count} layers allowed.",
    "editor.layers.cannot_merge": ("Can only merge into a visible layer directly below."),
    "editor.layers.copy": "{name} copy",
    "editor.layers.place": "Position and size",
    "editor.layers.left": "Left",
    "editor.layers.top": "Top",
    "editor.layers.width": "Width",
    "editor.layers.height": "Height",
    "editor.layers.lock": "Lock aspect ratio",
    "editor.layers.original": "Original size",
    "editor.layers.fit": "Fit to area",
    "editor.size": "Size",
    "editor.on_ground": "Terrain on land only",
    "editor.on_ground_tip": ("Paint mountains, highlands, and lowlands only over existing land."),
    "editor.filled": "Filled shapes",
    "editor.hint": "Paint land with the brush, or pick a preset on the right.",
    "editor.start": "Add landmass layer",
    "editor.sketch_run": "Sketch continents",
    "editor.sketch_tip": ("Generate six quick continent sketches using the current settings."),
    "editor.as_is": "Use raw image…",
    "editor.as_is_tip": (
        "Use an external image directly at its full resolution without editing here."
    ),
    "editor.drop": "Drop an image to add as a layer",
    "editor.reroll": "Roll again",
    "editor.reroll_tip": "Generate new shapes for presets",
    "editor.preset.supercontinent": "Supercontinent",
    "editor.preset.two_continents": "Two continents",
    "editor.preset.three_continents": "Three continents",
    "editor.preset.archipelago": "Archipelago",
    "editor.preset.island_chain": "Island chain",
    "editor.preset.ring": "Ring",
    "editor.preset.crescent": "Crescent",
    "editor.preset.scattered": "Scattered islands",
    "editor.americas": "Vanilla Americas",
    "editor.own.africa": "Vanilla Africa",
    "editor.own.oceania": "Vanilla Oceania",
    "editor.group_ready": "Presets",
    "editor.group_known": "Known lands",
    "editor.group_sketches": "Sketched continents",
    "editor.land.westeros": "Westeros",
    "editor.land.tamriel": "Tamriel",
    "editor.land.kalimdor": "Kalimdor",
    "editor.land.ansalon": "Ansalon",
    "editor.sketch": "Sketch {number}",
    "editor.decorate": "Add terrain",
    "editor.decorate_tip": (
        "Generates mountains, highlands, lowlands, and lakes on plain land as a separate layer."
    ),
    "editor.add.mountains": "Mountain chains",
    "editor.add.highlands": "Highlands",
    "editor.add.lowlands": "Lowlands",
    "editor.add.lakes": "Lakes",
    "editor.decorate_run": "Generate terrain",
    "editor.nothing_added": "No plain land available to add terrain to.",
    "editor.check": "Validation",
    "editor.checking": "Checking…",
    "editor.check.land": "Land covers {share}% of the canvas.",
    "editor.check.share": (
        "Land covers {share}% of the canvas (must be between {low}% and {high}%)."
    ),
    "editor.check.outside_all": (
        "Most land lies outside the playable area or inside the coast margin ({kept}% kept). "
        "Draw inside the lighter region away from the hatched edge."
    ),
    "editor.check.lake_open": (
        "{count} lake(s) touch the open sea (circled). "
        "Enclose lakes with land or paint them as sea."
    ),
    "editor.check.dropped": (
        "{dropped}% of land lies outside the playable area or on the coast margin "
        "and will be trimmed."
    ),
    "editor.check.specks": ("{count} tiny island(s) below the minimum size will be removed."),
    "editor.check.islands": (
        "{count} Old World island group(s) overlap your land and will shift to nearby open sea."
    ),
    "editor.check.wastelands": (
        "Wastelands cover {share}% of the land (at most {high}%). Paint some of them as land."
    ),
    "editor.check.walled": (
        "{share}% of the land is cut off from the sea by wastelands and will become part of them."
    ),
    "editor.check.wasteland_share": (
        "Wastelands cover {share}% of the land; each painted area becomes one location where its "
        "climate allows."
    ),
    "editor.picture": "Image",
    "editor.fantasy_head": "Fantasy landmass",
    "editor.fantasy_about": (
        "Generates a unique landmass shape with jagged coasts and inland seas, added as a "
        "playable-area layer."
    ),
    "editor.fantasy": "Generate fantasy landmass",
    "editor.fantasy_tip": "Takes about 30 seconds; each click generates a new shape.",
    "editor.fantasy_stop": "Stop ({percent}%)",
    "editor.fantasy_layer": "Fantasy landmass {seed}",
    "editor.fantasy_missing": "Fantasy landmass generation is unavailable in this build.",
    "editor.import": "Import image as layer…",
    "editor.export": "Export drawing…",
    "editor.clear": "Clear canvas",
    "editor.fit.stretched": "Image stretched to fit canvas.",
    "editor.fit.centered": ("Image centered on canvas (different aspect ratio)."),
    "editor.keys": (
        "B brush · E eraser · G fill · V move layers · 1–7 terrain · [ ] size · "
        "right-click eyedropper · Space pan"
    ),
    "rolled_code": "Version of this continent: regenerated {parts}.",
    "bad_seed": "Seed must be a whole number from 0 to 18446744073709551615.",
    "customize": "Customize",
    "customize_hint": (
        "All values within these limits produce playable worlds. Ranges are capped where "
        "generation or the game would break."
    ),
    "customized": "modified: {count}",
    "untested": "untested",
    "untested_notice": "Some values are outside the tested range.",
    "reset": "Reset",
    "reset_all": "Reset all to world type",
    "group.land": "Land and sea",
    "group.map": "Map",
    "group.peoples": "Peoples",
    "group.resources": "Resources",
    "group.resources.about": (
        "Relative placement weights: 1× uses vanilla frequencies; 0 removes a resource. "
        "Climate and terrain still guide placement. More of one resource leaves fewer "
        "locations for others; production per location is unchanged. Generation stops if "
        "no enabled resource suits a location."
    ),
    "resources.missing": "Non-native resources",
    "resources.missing.about": (
        "Resources absent from this continent in the base game. Placed using worldwide "
        "climates and terrain when set above 0×."
    ),
    "control.new_world.world_resources": "All world resources",
    "control.new_world.world_resources.about": "Individual resources in Advanced",
    "control.new_world.world_resources.info": (
        "Allows resources from anywhere in the base game to appear on this continent in their "
        "matching climates and terrain, rather than only its native goods."
        "\n\n"
        "Individual resources, including those absent from this continent, can also be added or "
        "tuned on the Advanced tab under Resources."
    ),
    "control.new_world.scenario": "Scenario",
    "control.new_world.scenario.about": "Base start date or total conversion mod.",
    "scenario.title": "Scenario",
    "scenario.about": "Choose which start date or overhaul mod this world targets.",
    "scenario.vanilla": "Vanilla (1337)",
    "scenario.vanilla.about": (
        "Standard EU5 1337 start with optional Africa and Oceania generation."
    ),
    "scenario.1444": "1444 — The Dawn of Discovery",
    "scenario.1444.about": (
        "Compatibility mode for the 1444 — The Dawn of Discovery mod across any "
        "combination of America, Africa, and Oceania."
    ),
    "scenario.mod_warning": (
        "{mod} must already be downloaded from Steam Workshop before generating, and then "
        "enabled above this world in your playset."
    ),
    "control.new_world.land_permille": "Land",
    "control.new_world.expand_oceans": "Expand generation into the oceans",
    "control.new_world.expand_oceans.about": "Recommended",
    "control.new_world.expand_oceans.info": (
        "Gives the New World more room so continents are not limited to the vanilla Americas "
        "band. Old World islands in the way stay or move to open water."
        "\n\n"
        "If land crowds Old World shores, keep this enabled and raise \u201cDistance from "
        "kept shores\u201d in Advanced (Land and sea). That pushes continents toward mid-ocean "
        "without reducing land area. Unchecking confines the New World to the original "
        "Americas band."
    ),
    "part.resources.real": ("Cannot regenerate resources when keeping the real Americas."),
    "control.new_world.keep_geography": "Keep the real Americas",
    "control.new_world.keep_geography.about": "Peoples only",
    "control.new_world.keep_geography.info": (
        "Keeps vanilla Americas geography unchanged—only native states, cultures, religions, "
        "history, and laws are generated. Land, ocean, map, and resource settings do not apply, "
        "and the Americas are not covered in the lobby."
    ),
    "control.new_world.reveal_at_start": "Reveal at the start",
    "control.new_world.reveal_at_start.about": "For multiplayer",
    "control.new_world.reveal_at_start.info": (
        "Reveals this continent (land and sea) to all human players at campaign start. "
        "AI countries still explore normally. Off by default. For America, the vanilla "
        "discovery event does not fire."
    ),
    "control.new_world.land_permille.about": "Share of the continent's area covered by land.",
    "control.new_world.centre_permille": "Distance from kept shores",
    "control.new_world.centre_permille.about": (
        "Pushes land toward the center of its area, away from kept shores, without changing "
        "land amount. Ignored by The Wall."
    ),
    "control.new_world.feature_px": "Size of landmasses",
    "control.new_world.feature_px.about": (
        "Larger: fewer, bigger landmasses. Smaller: more islands."
    ),
    "control.new_world.min_island_px": "Smallest island",
    "control.new_world.min_island_px.about": "Islands smaller than this are removed.",
    "control.new_world.persistence_permille": "Rough coasts",
    "control.new_world.persistence_permille.about": ("Higher: more jagged coastlines and islets."),
    "control.new_world.octaves": "Coast detail",
    "control.new_world.octaves.about": "Noise layers in coastline detail.",
    "control.new_world.max_lake_px": "Largest lake",
    "control.new_world.max_lake_px.about": (
        "Maximum lake size. Large enclosed basins can form inland seas."
    ),
    "control.new_world.wasteland_permille": "Wasteland",
    "control.new_world.wasteland_permille.about": (
        "Amount of natural wasteland (100% is the baseline for this terrain and climate)."
    ),
    "control.new_world.wasteland_permille.legacy_about": "Share of impassable wasteland.",
    "control.new_world.precious_permille": "Gold, silver and gems",
    "control.new_world.precious_permille.about": (
        "Frequency of gold, silver, gems, and pearls (100% matches vanilla)."
    ),
    "control.new_world.location_px": "Location size",
    "control.new_world.location_px.about": (
        "Smaller values create more locations. EU5 supports up to ~32,000 total locations; "
        "generation stops if exceeded."
    ),
    "control.new_world.sea_zone_px": "Sea zone size",
    "control.new_world.sea_zone_px.about": "Smaller values create more sea zones.",
    "control.new_world.province_size": "Locations per province",
    "control.new_world.province_size.about": "Target number of locations per province.",
    "control.natives.population_permille": "Population",
    "control.natives.population_permille.about": (
        "Population density on generated land (100% matches vanilla)."
    ),
    "control.natives.peasant_peak_permille": "Peasant share",
    "control.natives.peasant_peak_permille.about": (
        "Maximum peasant share in inhabited locations at peak social complexity. Less developed "
        "or poor-farming areas stay more tribal. Total population and the state farming "
        "threshold are unchanged."
    ),
    "control.natives.state_share_permille": "Land in states",
    "control.natives.state_share_permille.about": (
        "Target share of inhabited land held by native states (vanilla: 11%). "
        "Actual share may be lower where farming or population cannot sustain states."
    ),
    "control.natives.state_spread_permille": "Lone states",
    "control.natives.state_spread_permille.about": (
        "Share of state land in isolated states away from major centers (vanilla 1337: ~15%)."
    ),
    "control.natives.organized_permille": "Organized peoples",
    "control.natives.organized_permille.about": "Share of cultures organized into tribes.",
    "control.natives.hearths_per_10k": "Cultural hearths",
    "control.natives.hearths_per_10k.about": (
        "Cultural hearths per 10,000 locations; states tend to form around them."
    ),
    "control.natives.culture_locations": "Culture size",
    "control.natives.culture_locations.about": "Average locations per culture.",
    "control.natives.religion_locations": "Religion size",
    "control.natives.religion_locations.about": "Average locations per religion.",
    "control.natives.tribe_locations": "Tribe size",
    "control.natives.tribe_locations.about": "Average locations per tribe.",
    "control.natives.empire_permille": "Extraordinary peoples",
    "control.natives.empire_permille.about": (
        "Chance for a major realm (great empire, sea league, highland confederation, divided "
        "realm, or sacred centre) to form around a cultural hearth and survive to 1337."
    ),
    "control.natives.state_locations": "State size",
    "control.natives.state_locations.about": "Average locations per native state.",
    "unit.percent": " %",
    "unit.times": " ×",
    "unit.px": " px",
    "unit.": "",
    "install": "Add to EU5 when finished",
    "generate": "Generate",
    "cancel": "Cancel",
    "cancelling": "Cancelling…",
    "progress": "Progress",
    "idle": "Ready.",
    "running": "Running: {stages}",
    "eta": "~{time} left",
    "finished": "Done in {seconds} s.",
    "failed": "Failed: {message}\n\n{report_hint}",
    "report_hint": "To report a bug, open Settings and click Save diagnostics.",
    "error_world_file": "Invalid or damaged world file ({detail}).",
    "error_settings": "Invalid settings ({detail}).",
    "cancelled": "Cancelled. No game files were changed.",
    "ready_no_game": "Set the EU5 folder in Settings first.",
    "ready_no_profile": "Set an EU5 profile in Settings, or turn off Add to EU5.",
    "ready_busy": "Generator is busy.",
    "too_many_locations": (
        "Estimated {count} locations exceeds the safe limit of {budget} (EU5 max ~32,000). "
        "Increase location or sea zone size, or reduce land."
    ),
    "outside_range": "Values out of allowed range: {names}.",
    "estimate": "World total: ~{count} locations (EU5 limit: ~32,000).",
    "estimate_tip": (
        "EU5 counts land locations, sea zones, and lakes together across the whole map "
        "(most belong to the Old World). The engine uses a 16-bit index (~32,767 max), so "
        "the generator keeps worlds below 31,200 locations.\n\n"
        "More land leaves less ocean for sea zones and automatically enlarges land locations "
        "to stay within the limit, so total location count may drop."
    ),
    # -- a world --
    "name_hint": "World name (up to {limit} characters)",
    "retitle_later": (
        "Name saved. EU5 is using this mod's files, so the new name will appear after reinstalling."
    ),
    "preview_hidden": "Generated lands are covered by terra incognita.",
    "preview_shown": "Generated lands are visible.",
    "preview_missing": "No preview image.",
    "zoom_hint": "Scroll to zoom, drag to pan, double-click to fit.",
    "detail.code": "World code",
    "detail.type": "World type",
    "detail.seed": "Seed",
    "detail.custom": "Custom settings",
    "detail.made": "Made",
    "detail.build": "Game build",
    "detail.generator": "Generator",
    "detail.place": "Location",
    "detail.reproduce": "Reproducibility",
    "repro.none": ("No reproducibility record. Original game build and output cannot be verified."),
    "repro.same_algorithm": (
        "Built with the same algorithm ({release}): produces identical files byte for byte "
        "if game files match."
    ),
    "repro.identical": "Verified: all {count} files match byte for byte.",
    "repro.differs": ("Mismatch: {count} files differ (first: {first})."),
    "repro.other_algorithm": (
        "Built with a different algorithm ({release}); regenerating here will produce a different "
        "world. Use {release} for the original."
    ),
    "repro.other_inputs": (
        "Game files changed since creation ({count} differ); regenerating will produce a "
        "different world. Keep this mod to preserve it."
    ),
    "repro.newer_format": (
        "Created by a newer generator ({release}); record format is unsupported."
    ),
    "part.peoples": "new peoples",
    "part.resources": "new resources",
    "part.edits": "custom marks and names",
    "material.goods_gold": "Gold",
    "material.silver": "Silver",
    "material.gems": "Gems",
    "material.pearls": "Pearls",
    "custom.missing": (
        "Referenced name lists or edits are missing from your library and were skipped."
    ),
    "custom.real_americas": (
        "Cannot apply custom names or resources when keeping the real Americas."
    ),
    "custom.old_epoch": (
        "Marks and renames require epoch {needed} or newer (this world uses epoch {epoch})."
    ),
    "custom.nothing": "No changes yet: mark a location or rename a place first.",
    # the resources, by family
    "family.food": "Food and animals",
    "family.luxury": "Cash crops and luxuries",
    "family.mines": "Metals, stone and fuel",
    "family.gathered": "Forest and gathered goods",
    "family.precious": "Precious goods",
    "resources.find": "Find resource",
    "resources.find_none": "No resources match \u201c{query}\u201d.",
    "resources.reset_family": "Reset group to world type",
    # the player's own names, before the world is made
    "customs.title": "Custom names and marks",
    "names.intro": ("Custom names used before procedural names are generated, one per line."),
    "names.kind.locations": "Locations",
    "names.kind.provinces": "Provinces",
    "names.kind.areas": "Areas",
    "names.kind.regions": "Regions",
    "names.placeholder": "One name per line",
    "names.count": "{count} names",
    "names.rules": (
        "Up to {limit} characters: letters, digits, spaces, hyphens, apostrophes, and dots. "
        "Latin names are transliterated per language; other scripts are kept as typed."
    ),
    "names.import": "Import text file\u2026",
    "names.import_tip": "Load names from a text file, one per line.",
    "names.clear": "Clear all lists",
    "customs.carried": (
        "Carrying {marks} marks and {renames} renames from the opened world "
        "(valid for that land only)."
    ),
    "customs.left_out": (
        "Land settings changed, so the carried marks and renames do not apply. "
        "Restore the original land settings to use them."
    ),
    "customs.drop": "Discard carried edits",
    # editing a finished world
    "tab.edit": "Edit",
    "edit.intro": (
        "Change raw materials or rename places. Nothing changes until you apply; "
        "applying creates a new version on the same land."
    ),
    "edit.find": "Find location by name",
    "edit.material": "Raw material",
    "edit.mark_selected": "Mark selected locations",
    "edit.brush": "Resource brush",
    "edit.brush_none": "Select a resource",
    "edit.paint_hint": (
        "Click or drag to assign the selected resource; click a marked location to clear it. "
        "Right-drag to pan."
    ),
    "edit.names_hint": (
        "Select a location on the map to rename it and its province, area, and region."
    ),
    "edit.names": "Place names",
    "edit.pending": "Pending changes",
    "edit.pending_none": "No pending changes.",
    "edit.summary": "{marks} marked \u00b7 {renames} renamed",
    "edit.apply": "Apply as new version",
    "edit.apply_tip": (
        "Save your marks and renames as a new version of this world on the same land."
    ),
    "edit.how": "Apply method",
    "edit.mode_patch": "Patch finished world",
    "edit.mode_patch_tip": (
        "Updates resource files directly in a few seconds with identical output. Population, "
        "societies, and history depend on climate and terrain, so they stay unchanged. Renames "
        "or older builds require a full rebuild."
    ),
    "edit.mode_rebuild": "Rebuild world",
    "edit.mode_rebuild_tip": (
        "Regenerates the world from scratch on the same land with your resources and names. "
        "Takes several minutes."
    ),
    "edit.how_note": (
        "Editing mod files manually leaves map data, reports, and checksums out of sync."
    ),
    "edit.discard": "Discard changes",
    "edit.take_back": "Remove",
    "edit.locate": "Show on map",
    "edit.pins": "Solid pins: applied · Ringed pins: pending",
    "edit.rename_field": "New name for {place}",
    "edit.rename_back": "Revert rename",
    "edit.renamed": "Renamed",
    "edit.stop_paint": "Stop painting",
    "edit.place.location": "Location",
    "edit.place.province": "Province",
    "edit.place.area": "Area",
    "edit.place.region": "Region",
    "part.peoples.button": "New peoples",
    "part.resources.button": "New resources",
    "part.peoples.tip": ("Regenerate countries, cultures, religions, and names on the same land."),
    "part.resources.tip": (
        "Regenerate resources, gold, and silver without changing land or peoples."
    ),
    "edit_same_land": "Reuse land with new settings",
    "edit_same_land_tip": (
        "Open New World with this world's seed and land settings so you can adjust peoples "
        "or resources."
    ),
    "previous_version": "Previous version",
    "keep_both": "Keep previous version in EU5",
    "keep_both_tip": (
        "By default, the new version replaces this one in EU5. Each installed mod takes over 1 GB."
    ),
    "not_world_file": "Not a valid world file (.rnworld or .rnworld-mod).",
    "imported": "World imported (covered). Reveal it to view maps.",
    "imported_again": "This world is already in your library.",
    "no_mod_to_send": "No built mod found for this world. Add it to EU5 or generate it first.",
    "open_world_file": "Open world file…",
    "open_world_file_tip": "Import a .rnworld recipe or a built .rnworld-mod archive.",
    "world_files": "World files (*.rnworld *.rnworld-mod)",
    "export_file": "Save world file…",
    "export_file_tip": (
        "Save code, record, and preview maps to a small .rnworld file for sharing "
        "(contains no game files)."
    ),
    "send_built": "Export built world…",
    "send_built_tip": "Package the entire mod into a .rnworld-mod file to move to another PC.",
    "send_built_warning": (
        "This packages the full ~1 GB mod, including files derived from EU5. Use it only to "
        "move worlds between your own PCs with matching game files, not for sharing. Continue?"
    ),
    "copy_mod": "Copy mod to folder…",
    "copy_mod_tip": "Copy this world's mod files to a custom folder.",
    "task.copy": "Copying mod…",
    "task.receive": "Importing built world…",
    "task.send": "Exporting built world…",
    "file_saved": "Saved: {path}",
    "tab.world": "World",
    "compare": "Compare…",
    "compare_title": "Compare worlds",
    "compare_need_two": "Need at least two worlds with revealed maps to compare.",
    "save_picture": "Save image…",
    "save_picture_tip": ("Save the current preview as PNG (stays covered until revealed)."),
    "picture_saved": "Saved: {path}",
    "tab.maps": "Maps",
    "layer.land": "Land",
    "layer.countries": "Countries",
    "layer.cultures": "Cultures",
    "layer.religions": "Religions",
    "layer.resources": "Resources",
    "layer.development": "Development",
    "layer.land.tip": "Climate and vegetation with shaded relief.",
    "layer.countries.tip": "Country borders and territories; capitals shown as white dots.",
    "layer.cultures.tip": "Cultures by location.",
    "layer.religions.tip": "Religions by location.",
    "layer.resources.tip": "Raw materials by location; precious goods highlighted.",
    "layer.development.tip": "Starting development: darker is lower, brighter is higher.",
    "reveal_world": "Reveal world",
    "reveal_world_tip": (
        "Show this world's maps in the generator. It stays covered in EU5 unless changed in "
        "Settings or Before you play."
    ),
    "covered_maps": (
        "Maps are hidden under terra incognita so you can discover them in-game. Reveal them "
        "to inspect countries, cultures, religions, and resources now."
    ),
    "no_atlas": "Atlas data is missing. Import a .rnworld file with maps to restore it.",
    "facts_hint": "Hover over the map to inspect a location.",
    "search_hint": "Search country, culture, religion, resource, or place",
    "legend": "Legend",
    "legend.sea": "Sea",
    "legend.lake": "Lake",
    "legend.wasteland": "Wasteland",
    "legend.no_country": "No country",
    "legend.none": "None",
    "legend.uninhabited": "Uninhabited",
    "legend.not_recorded": "Not recorded",
    "legend.lowest": "Lowest",
    "legend.middle": "Middle",
    "legend.highest": "Highest",
    "found.country": "Country",
    "found.culture": "Culture",
    "found.religion": "Religion",
    "found.material": "Resource",
    "found.place": "Place",
    "kind.land": "land",
    "kind.sea": "sea",
    "kind.lake": "lake",
    "kind.wasteland": "wasteland",
    "no_country": "none",
    "card.rule": "Vanilla rules region: {region}",
    "card.rule_tip": (
        "Uses base-game events, advances, and AI goals for {region} under a generated name."
    ),
    "fact.country": "Country",
    "fact.culture": "Culture",
    "fact.religion": "Religion",
    "fact.material": "Resource",
    "fact.population": "Population",
    "fact.development": "Development",
    "summary": (
        "{countries} countries ({states} states, {tribes} tribes) · {cultures} cultures · "
        "{religions} religions · {locations} locations ({land} land)"
    ),
    "check": "Verify",
    "check_tip": (
        "Regenerate this world and verify every file against the original. Takes as long as "
        "generation."
    ),
    "custom_none": "none",
    "custom_some": "{count} modified",
    "place.in_game": "Installed: {path}",
    "place.kept": "In library only (not in EU5)",
    "place.code_only": ("Code only (not installed; rebuilding takes ~{seconds} s)"),
    "other_build": (
        "Built for EU5 {made} (installed: {current}). Rebuilding will create a different world "
        "on this build."
    ),
    "other_build_checking": (
        "Built for EU5 {made} (installed: {current}). Checking changed game files…"
    ),
    "other_build_same": (
        "Built for EU5 {made} (installed: {current}). Relevant game files match, so it works as-is."
    ),
    "standalone": (
        "Standalone mod: enable it in your playset to play. Use Save world file to share."
    ),
    "add": "Add to game",
    "remove": "Remove from game",
    "select_all_worlds": "Select all",
    "selection_hint": "Ctrl-click to select multiple; Shift-click for a range.",
    "selection_count": "{count} selected · {installed} in game",
    "remove_count": "Remove from game ({count})",
    "library_remove": "Remove ({count})",
    "remove_tip": "Remove selected mods from EU5 while keeping their codes and previews.",
    "remove_none": "Select an installed world first.",
    "remove_no_profile": "Set the EU5 profile in Settings first.",
    "delete_count": "Delete from library ({count})…",
    "library_delete": "Delete ({count})…",
    "delete_tip": ("Permanently delete selected worlds, their previews, notes, and EU5 mods."),
    "delete_none": "Select a world in the library first.",
    "delete_many_title": "Delete {count} worlds?",
    "delete_many_question": (
        "Permanently delete {count} worlds from the library and remove their EU5 mods? "
        "Notes, maps, and mod files will be lost.\n\n{names}"
    ),
    "batch_delete_failed": "Failed to delete \u201c{name}\u201d after {done} worlds: {message}",
    "batch_removed": "Removed selected mods from EU5 (codes and previews kept).",
    "batch_deleted": "Deleted selected worlds.",
    "batch_cancelled": "Stopped. Already completed changes are shown.",
    "open_folder": "Open folder",
    "copy_code": "Copy code",
    "like_this": "New world from settings",
    "delete": "Delete world",
    "delete_title": "Delete this world?",
    "delete_question": (
        "Remove \u201c{name}\u201d from EU5 and delete it from the library? You can recreate "
        "it later from its world code."
    ),
    "task.add": "Adding to game…",
    "task.remove": "Removing from game…",
    "task.delete": "Deleting…",
    "task.check": "Checking…",
    "task_failed": "Failed: {message}\n\n{report_hint}",
    "diagnostics": "Save diagnostics…",
    "diagnostics_tip": (
        "Save logs and system/world diagnostics to a single file for bug reports. Personal "
        "names and paths are redacted; nothing is uploaded automatically."
    ),
    "diagnostics_title": "Save diagnostics",
    "diagnostics_saved": ("Saved diagnostics to:\n{path}"),
    "diagnostics_failed": "Could not save diagnostics: {problem}",
    "stray_about": ("Unregistered EU5 mod found in {folder}. Its files have not been modified."),
    # -- what to do in EU5 next --
    "tick_unknown": (
        "Make sure only \u201c{name}\u201d is enabled among RNW worlds in your playset."
    ),
    "tick_self_untick": "Enable \u201c{name}\u201d and disable other RNW worlds in your playset.",
    "tick_self": "Enable \u201c{name}\u201d in your playset.",
    "untick_others": "Disable other RNW worlds in your playset.",
    "playset_replaced": (
        "\u201c{mod}\u201d loads after this world and overrides shared files (e.g. {files}), "
        "which can cause Clay everywhere and blank map modes. Move \u201c{mod}\u201d above this "
        "world or disable it."
    ),
    "playset_worlds": (
        "Multiple RNW worlds are enabled in your playset (including {names}). Their files "
        "conflict and can break map modes or leave Clay everywhere."
    ),
    "playset_missing_scenario": (
        "Requires {mods}, which is not enabled in your active playset. Enable {mods} "
        "before this world in the load order."
    ),
    "playset_scenario_order": (
        "{mods} loads after this world and overwrites its setup and scripts. Move {mods} above "
        "this world in the load order."
    ),
    "playset_scenario_conflict": (
        "{mods} is enabled in your active playset, but this world targets vanilla 1337. "
        "Disable {mods} or generate a compatible world."
    ),
    "next_fresh": "In EU5: {tick} Then start a new 1337 game.",
    "next_fresh.year": "In EU5: {tick} Then start a new {year} game.",
    "next_fresh_switch": (
        "In EU5, switch to another playset and back to reload mods, then start a new 1337 game."
    ),
    "next_fresh_switch.year": (
        "In EU5, switch to another playset and back to reload mods, then start a new {year} game."
    ),
    "next_played": (
        "You already started a game in this EU5 session; starting a different world now will "
        "crash EU5. Restart EU5. {tick} Then start a new 1337 game."
    ),
    "next_played.year": (
        "You already started a game in this EU5 session; starting a different world now will "
        "crash EU5. Restart EU5. {tick} Then start a new {year} game."
    ),
    "next_start": "Start EU5. {tick} Then start a new 1337 game.",
    "next_start.year": "Start EU5. {tick} Then start a new {year} game.",
    "next_unknown": (
        "{tick} Switch playsets to reload mods if you haven't started a game yet; otherwise "
        "restart EU5 first, then start a new 1337 game."
    ),
    "next_unknown.year": (
        "{tick} Switch playsets to reload mods if you haven't started a game yet; otherwise "
        "restart EU5 first, then start a new {year} game."
    ),
    # -- the status bar --
    "resources": "{threads} threads, {free} GiB free RAM",
    "resources_unknown": "{threads} threads",
    # -- the new lenses of the maps --
    "layer.population": "Population",
    "layer.population.tip": "Population density by location: darker is lower, brighter is higher.",
    "layer.climate": "Climate",
    "layer.climate.tip": "Climate by location, from arctic to tropical.",
    "layer.terrain": "Terrain",
    "layer.terrain.tip": "Flatland, hills, plateaus, mountains, and wetlands.",
    "layer.areas": "Areas",
    "layer.areas.tip": "Geographic areas grouping locations.",
    "found.area": "Area",
    "fact.area": "Area",
    "fact.terrain": "Land",
    # -- the Tauri window: its library --
    "library.filter": "Filter worlds",
    "library.all": "All",
    "library.in_game": "In game",
    "library.empty": "No worlds yet. Generate one or open a world file.",
    "library.no_match": "No matching worlds.",
    "library.clear": "Clear",
    "library.no_game": "EU5 not found",
    "library.no_profile": "No EU5 profile",
    "copied": "Copied.",
    "shortcuts": "Keyboard shortcuts",
    "shortcut.new": "New world",
    "shortcut.open": "Open world file",
    "shortcut.generate": "Generate",
    "shortcut.settings": "Settings",
    "shortcut.paste": "Paste world code",
    "shortcut.library": "Navigate library",
    "shortcut.lenses": "Map lenses",
    "shortcut.zoom": "Zoom / fit map",
    "shortcut.overlays": "Toggle labels and borders",
    "shortcut.clear": "Clear selection",
    "settings.theme": "Appearance",
    "settings.theme.system": "System",
    "settings.theme.dark": "Dark",
    "settings.theme.light": "Light",
    "settings.theme.incognita": "Terra Incognita",
    "settings.experimental": "Experimental features",
    "settings.experimental.about": (
        "Unfinished features that may change or be removed in future releases."
    ),
    "epoch.title": "Algorithm epoch",
    "epoch.about": (
        "Generates worlds using an older algorithm so legacy codes produce the same geography."
    ),
    "epoch.choice": "Epoch {epoch}: release {release}",
    "epoch.choice.current": "Epoch {epoch}: release {release} (current)",
    "epoch.followed": ("Code from release {release}: using epoch {epoch} to match the original."),
    "epoch.unavailable": ("Epoch {epoch} is unavailable (supported: {first}–{last})."),
    "settings.classic_window": "Use classic window",
    "settings.classic_window.about": (
        "Takes effect on next launch. Also used automatically if the modern window fails to open."
    ),
    "settings.update_notice": "Show update summary on launch",
    "settings.update_notice.about": (
        "Displays a brief summary when launching a new generator version for the first time."
    ),
    "update.title": "What’s new in {version}",
    "update.heading": "Random New World has been updated to {version}.",
    "update.patch_notes": "Detailed patch notes",
    "update.summary": (
        "• Fantasy continent & fantasy shape: new Fantasy continent world type, Fantasy shape "
        "slider, and an in-editor tool to invent custom continents.\n"
        "• Layered land editor & painted wastelands: move, resize, reorder, and merge layers, "
        "and paint custom impassable wastelands.\n"
        "• Custom names & resources: supply your own place name lists, paint raw materials or "
        "rename places on finished worlds, group resources by family, and toggle all world "
        "resources.\n"
        "• Africa, seas & Linux: optional preserved African realms (Ethiopia, Kilwa, Mali), "
        "tighter shore links to Asia and Iberia, smoother sea cells, progressive sketches, "
        "native Linux AppImage/AUR support, and lower peak memory.\n"
        "• New starts and geography: generate for the 1444 scenario, require an army crossing "
        "of the Iberian strait, and explore longer impassable ridges. Verified on EU5 1.4.10."
    ),
    "panes.library": "Toggle library panel",
    "panes.inspector": "Toggle inspector panel",
    # -- the Tauri window: a new world --
    "forge.drawn": "Drawn type: {type}. A new seed draws again.",
    "dock.budget": "Locations",
    "dock.forging": "Generating world…",
    "progress.phase_of": "Phase {number} of {count}",
    "progress.steps_tip": "Completed stages in this phase",
    "progress.state.done": "done",
    "progress.state.running": "running",
    "progress.state.partial": "partially done, waiting",
    "progress.state.waiting": "waiting",
    "dock.open_world": "Open world",
    "candidates.use": "Use continent",
    "candidates.chosen": "Selected",
    "candidates.queued": "Queued",
    # -- the Tauri window: a world --
    "stat.countries": "countries",
    "stat.split": "{states} states · {tribes} tribes",
    "stat.cultures": "cultures",
    "stat.religions": "religions",
    "stat.land": "land locations",
    "stat.locations": "{count} including seas and lakes",
    "world.terra_incognita": "Terra incognita",
    "world.versions_intro": (
        "Creates a new version keeping this continent while regenerating one part. "
        "Versions appear nested under the parent world."
    ),
    "world.like_tip": "Copy this world's type and settings with a fresh seed.",
    "world.undo_tip": "Restore the parent version this world was derived from.",
    "compare.linked": "Sync cameras",
    # -- the Tauri window: the maps --
    "map.loading": "Loading map…",
    "map.political": "Country borders",
    "map.labels": "Labels",
    "map.locations": "Location borders (zoomed in)",
    "map.copy_view": "Copy view as image",
    "map.copied": "View copied to clipboard.",
    "map.focus": "Map only",
    "map.fit": "Fit map",
    "map.zoom_in": "Zoom in",
    "map.zoom_out": "Zoom out",
    "map.minimap": "Minimap: click to jump",
    "map.clear": "Clear",
    "map.no_results": "No results.",
    "map.showing": "Showing {name}",
    "map.legend_hint": (
        "Click to isolate, double-click to focus. Click a location to pin its card."
    ),
    "map.tribes": "Tribes",
    "map.show_tribes": "Show tribes",
    "map.show_tribes_tip": (
        "Include tribes on the political map (hidden by default, matching EU5)."
    ),
}
RESOURCE_NAMES: Final[dict[str, str]] = {
    "alum": "Alum",
    "amber": "Amber",
    "beeswax": "Beeswax",
    "camels": "Camels",
    "chili": "Chili",
    "clay": "Clay",
    "cloves": "Cloves",
    "coal": "Coal",
    "cocoa": "Cocoa",
    "coffee": "Coffee",
    "copper": "Copper",
    "cotton": "Cotton",
    "dyes": "Dyes",
    "elephants": "Elephants",
    "fiber_crops": "Fiber crops",
    "fish": "Fish",
    "fruit": "Fruit",
    "fur": "Fur",
    "horses": "Horses",
    "incense": "Incense",
    "iron": "Iron",
    "ivory": "Ivory",
    "lead": "Lead",
    "legumes": "Legumes",
    "livestock": "Livestock",
    "lumber": "Lumber",
    "maize": "Maize",
    "marble": "Marble",
    "medicaments": "Medicaments",
    "mercury": "Mercury",
    "millet": "Sturdy grains",
    "olives": "Olives",
    "pepper": "Pepper",
    "potato": "Potatoes",
    "rice": "Rice",
    "saffron": "Saffron",
    "salt": "Salt",
    "saltpeter": "Saltpeter",
    "sand": "Sand",
    "silk": "Silk",
    "stone": "Stone",
    "sugar": "Sugar",
    "tea": "Tea",
    "tin": "Tin",
    "tobacco": "Tobacco",
    "wheat": "Wheat",
    "wild_game": "Wild game",
    "wine": "Wine",
    "wool": "Wool",
}
for _resource, _label in RESOURCE_NAMES.items():
    STRINGS[f"control.resources.{_resource}"] = _label
    STRINGS[f"control.resources.{_resource}.about"] = (
        "Relative placement weight against vanilla. 0 removes this resource."
    )


# Each official language by its own name, in the game's order of folders.
LANGUAGE_NAMES: Final[dict[str, str]] = {
    "braz_por": "Português (Brasil)",
    "english": "English",
    "french": "Français",
    "german": "Deutsch",
    "japanese": "日本語",
    "korean": "한국어",
    "polish": "Polski",
    "russian": "Русский",
    "simp_chinese": "简体中文",
    "spanish": "Español",
    "turkish": "Türkçe",
}
# The system's locales by their language code, for a window without a game to ask.
LOCALES: Final[dict[str, str]] = {
    "pt": "braz_por",
    "en": "english",
    "fr": "french",
    "de": "german",
    "ja": "japanese",
    "ko": "korean",
    "pl": "polish",
    "ru": "russian",
    "zh": "simp_chinese",
    "es": "spanish",
    "tr": "turkish",
}
# How each language groups the digits of a large number (30 871, 30.871, 30,871).
GROUPING: Final[dict[str, str]] = {
    "russian": "\u00a0",
    "french": "\u00a0",
    "polish": "\u00a0",
    "german": ".",
    "spanish": ".",
    "braz_por": ".",
    "turkish": ".",
}
STAGE: Final[str] = "stage."
PHASE: Final[str] = "phase."
# The stage that chooses the canvas joins the continents of a world of several into one map.
JOINING: Final[str] = "stage_joining"
ERROR: Final[str] = "error."
_language: list[str] = [SOURCE]


def sources() -> dict[str, str]:
    """Every English string of the window, by key: the sources of the ``window`` catalogs."""
    return {
        **STRINGS,
        **history_presenter.SOURCES,
        **{STAGE + name: info.label for name, info in STAGES.items()},
        **{PHASE + name: info.label for name, info in PHASES.items()},
        JOINING: "Combining continents into world map",
        **{ERROR + key: english for key, english in MESSAGES.items()},
    }


def system_language() -> str | None:
    """The official language of the system's locale, or None."""
    code = (locale.getlocale()[0] or "").replace("-", "_").split("_")[0].lower()
    return LOCALES.get(code)


def choose_language(chosen: str, game: str | None, system: str | None) -> str:
    """The player's choice, else the game's, else the system's, else English; one with a
    catalog only (the window cannot speak a language it has no table for)."""
    for language in (chosen, game, system):
        if language and translations.has_catalog(translations.WINDOW, language):
            return language
    return SOURCE


def set_language(language: str) -> None:
    """Speak ``language`` from now on (before the window is built)."""
    _language[0] = language if translations.has_catalog(translations.WINDOW, language) else SOURCE


def language() -> str:
    """The language the window speaks."""
    return _language[0]


@cache
def _table(language: str) -> dict[str, str]:
    return translations.translate(translations.WINDOW, language, sources())


def table() -> dict[str, str]:
    """Every string of the window in its language, by key (for a window drawn elsewhere)."""
    return dict(_table(_language[0]))


def control_about(key: str, algorithm: int) -> str:
    if key == "new_world.wasteland_permille" and algorithm < epoch.ADAPTIVE_WASTELANDS:
        return text(f"control.{key}.legacy_about")
    return text(f"control.{key}.about")


def text(key: str, **values: object) -> str:
    """The string for ``key`` in the window's language, with ``{name}`` fields filled in."""
    return _table(_language[0])[key].format(**values)


def explain(error: BaseException) -> str:
    """What went wrong, for the player: a message of the generator in the window's language; a
    damaged world file or settings with a translated lead and the English detail; anything else as
    it reads (it goes to a bug report)."""
    said = error.args[0] if error.args else None
    if isinstance(said, Said):
        return text(ERROR + said.key, **said.values)
    if isinstance(error, WorldFileError):
        return text("error_world_file", detail=str(error))
    if isinstance(error, SettingsError):
        return text("error_settings", detail=str(error))
    return str(error) or type(error).__name__


def grouped(value: int) -> str:
    """A whole number with its digits grouped as the window's language groups them."""
    return f"{value:,}".replace(",", GROUPING.get(_language[0], ","))


def stage_text(name: str) -> str:
    """What the window calls a stage of the export."""
    return _table(_language[0]).get(STAGE + name, name)
