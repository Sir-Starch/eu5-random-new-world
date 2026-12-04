"""The atlas of a world: built from the export's data, written, read, drawn, asked and searched."""

# NumPy stubs type array arithmetic and indexing as Any.
# pyright: reportAny=false

from __future__ import annotations

import json
from dataclasses import replace
from typing import TYPE_CHECKING, cast

import numpy as np
import pytest

from rnw import atlas
from rnw.atlas import AtlasError
from rnw.eu5_atlas import HeldCountry, build_atlas, grown_mask, held_countries_from_setup
from rnw.newworld import NewWorld
from rnw.wording import Phrase, reference, render
from tests.fakes import synthetic_atlas, synthetic_world

if TYPE_CHECKING:
    from pathlib import Path


def test_the_box_keeps_the_land_and_its_coasts_and_drops_the_far_sea() -> None:
    """Sea farther than the margin from any land is cut, and the box is trimmed to what is left."""
    world, plan, biomes, natives, mask = synthetic_world()
    labels = np.zeros((24, 72), dtype=np.int32)
    labels[:, 30:42] = 1
    lone = replace(world, labels=labels)
    for margin in (3, 10):
        built = build_atlas(
            world=lone, plan=plan, biomes=biomes, natives=natives, mask=mask, step=1, margin=margin
        )
        assert built.size == (24, 12 + 2 * margin)
        present = {int(cell) - 1 for cell in np.unique(built.labels) if cell}
        assert present == {0, 1}
    everything = synthetic_atlas(margin=100)
    assert everything.size == (24, 70)


def test_every_location_has_what_the_export_knew_of_it() -> None:
    """Owner, culture, religion, material, biome, settlement, population and names."""
    built = synthetic_atlas()
    land = built.keys.index("rnw_loc_1")
    facts = atlas.describe(built, land)
    assert facts is not None
    assert (facts.name, facts.kind, facts.area) == ("Alandia", "land", "Great Area")
    assert facts.country is not None
    assert facts.country.tag == "AAA"
    assert (facts.culture, facts.religion, facts.material) == ("a_culture", "a_faith", "goods_gold")
    assert (facts.climate, facts.vegetation, facts.topography) == (
        "tropical",
        "jungle",
        "mountains",
    )
    assert (facts.settlement, facts.population, facts.development) == ("city", 5000, 12500)
    other = atlas.describe(built, built.keys.index("rnw_loc_2"))
    assert other is not None
    assert other.country is None
    assert other.culture == "b_culture"
    sea = atlas.describe(built, 0)
    assert sea is not None
    assert (sea.kind, sea.culture, sea.material) == ("sea", "", "")
    assert atlas.describe(built, -1) is None
    assert atlas.describe(built, 99) is None


def test_the_atlas_survives_its_two_files_and_refuses_damaged_ones() -> None:
    """Written and read back it is the same; a damaged or oversized one raises AtlasError."""
    built = synthetic_atlas()
    document, picture = atlas.to_files(built)
    again = atlas.from_files(document, picture)
    assert np.array_equal(again.labels, built.labels)
    assert again.keys == built.keys
    assert again.countries == built.countries
    assert again.vocabulary == built.vocabulary
    assert np.array_equal(again.population, built.population)
    assert again.development is not None
    assert built.development is not None
    assert np.array_equal(again.development, built.development)
    assert np.array_equal(atlas.render(again, "countries"), atlas.render(built, "countries"))
    assert atlas.to_files(again) == (document, picture)
    with pytest.raises(AtlasError, match="damaged"):
        _ = atlas.from_files(b"{", picture)
    with pytest.raises(AtlasError, match="damaged"):
        _ = atlas.from_files(document, b"not a png")
    wrong = json.loads(document)
    wrong["format"] = 99
    with pytest.raises(AtlasError, match="format"):
        _ = atlas.from_files(json.dumps(wrong).encode(), picture)
    short = json.loads(document)
    short["locations"]["name"] = short["locations"]["name"][:-1]
    with pytest.raises(AtlasError, match="differ in length"):
        _ = atlas.from_files(json.dumps(short).encode(), picture)
    few = json.loads(document)
    for column in few["locations"].values():
        del column[1:]
    with pytest.raises(AtlasError, match="does not have"):
        _ = atlas.from_files(json.dumps(few).encode(), picture)


def test_every_layer_is_a_picture_of_the_box_with_a_legend() -> None:
    """Each layer paints the box deterministically; the legend counts the locations by colour."""
    built = synthetic_atlas()
    for layer in atlas.LAYERS:
        picture = atlas.render(built, layer)
        assert picture.shape == (*built.size, 3)
        assert picture.dtype == np.uint8
        assert np.array_equal(picture, atlas.render(built, layer))
        entries = atlas.legend(built, layer)
        assert entries
        assert all(count >= 0 for _label, _colour, count in entries)
    countries = atlas.render(built, "countries")
    cell = built.keys.index("rnw_loc_1")
    row, column = (int(value) for value in built.centre[cell])
    assert tuple(countries[row, column - 4]) == (200, 30, 30)
    assert any(label == "Aland" for label, _colour, _count in atlas.legend(built, "countries"))
    assert any(label == "Gold" for label, _colour, _count in atlas.legend(built, "resources"))
    with pytest.raises(AtlasError, match="Unknown layer"):
        _ = atlas.render(built, "weather")


def test_development_is_the_games_start_development_or_said_to_be_unrecorded() -> None:
    """The lens ramps the start development, not the generator's complexity; a world made before
    it was recorded says so rather than showing another scale (plan D31)."""
    built = synthetic_atlas()
    labels = [label for label, _colour, _count in atlas.legend(built, "development")]
    assert {"Lowest", "Middle", "Highest"} <= set(labels)
    assert "Uninhabited" not in labels
    older = replace(built, development=None)
    document, picture = atlas.to_files(older)
    assert "development" not in json.loads(document)["locations"]
    again = atlas.from_files(document, picture)
    assert again.development is None
    legend = atlas.legend(again, "development")
    assert any(label == "Not recorded in this world" and count > 0 for label, _c, count in legend)
    facts = atlas.describe(again, again.keys.index("rnw_loc_1"))
    assert facts is not None
    assert facts.development is None
    assert [atlas.development_text(v) for v in (12500, 7250, 3000, 0)] == ["12.5", "7.25", "3", "0"]


def test_a_search_finds_countries_cultures_materials_and_places_and_outlines_them() -> None:
    """A name finds what it covers; the outline paints only those locations' edges."""
    built = synthetic_atlas()
    kinds = {match.kind for match in atlas.find(built, "a")}
    assert {"country", "culture", "religion", "material", "place"} <= kinds
    [country] = [m for m in atlas.find(built, "aland") if m.kind == "country"]
    assert country.cells == (built.keys.index("rnw_loc_1"),)
    assert atlas.find(built, "  ") == []
    assert atlas.find(built, "no such thing") == []
    plain = atlas.render(built, "land")
    marked = atlas.render(built, "land", highlight=country.cells)
    changed = np.any(plain != marked, axis=2)
    assert changed.any()
    assert tuple(marked[changed][0]) == atlas.HIGHLIGHT
    assert changed.sum() < plain.shape[0] * plain.shape[1] // 3


def test_a_pixel_gives_its_location_and_the_outside_gives_none() -> None:
    """Rows and columns map to locations; outside the box or the New World is -1."""
    built = synthetic_atlas()
    assert atlas.cell_at(built, 0, 0) >= -1
    assert atlas.cell_at(built, -1, 0) == -1
    assert atlas.cell_at(built, 0, built.size[1]) == -1
    cell = built.keys.index("rnw_loc_2")
    row, column = (int(value) for value in built.centre[cell])
    assert atlas.cell_at(built, row, column) == cell


def test_the_palettes_are_stable_and_the_ramp_is_a_ramp() -> None:
    """A key always has the same colour; the ramp runs from its first colour to its last."""
    assert atlas.colour_of("maize") == atlas.colour_of("maize")
    assert atlas.colour_of("maize") != atlas.colour_of("potato")
    assert atlas.ramp(0) == atlas.RAMP[0]
    assert atlas.ramp(1000) == atlas.RAMP[-1]
    assert atlas.pretty("goods_gold") == "Gold"
    assert atlas.pretty("wild_game") == "Wild Game"
    assert atlas.pretty("great_plains_region") == "Great Plains"
    assert atlas.pretty("guayana_sea_zones_area") == "Guayana Sea Zones"


def test_the_growth_of_a_mask_reaches_exactly_the_radius() -> None:
    """Doubling steps cover a square of the radius and no more."""
    mask = np.zeros((41, 41), dtype=bool)
    mask[20, 20] = True
    for radius in (1, 2, 5, 9):
        grown = grown_mask(mask, radius)
        assert grown.sum() == (2 * radius + 1) ** 2
        assert grown[20 - radius, 20 - radius]
        assert not grown[20 - radius - 1, 20]


def test_a_builder_given_labels_of_the_wrong_shape_refuses() -> None:
    """The labels and the canvas must share a shape."""
    world, plan, biomes, natives, mask = synthetic_world()
    with pytest.raises(ValueError, match="differ in shape"):
        _ = build_atlas(world=world, plan=plan, biomes=biomes, natives=natives, mask=mask[:, :-1])
    assert isinstance(cast("object", world), NewWorld)


def test_names_are_phrases_that_a_viewer_writes_in_its_own_language() -> None:
    """Format 2 keeps names as phrases; format 1, English text, is still read."""
    built = synthetic_atlas()
    gulf = Phrase("gulf", "Akaira", ("north",))
    named = replace(built, names=(gulf, *built.names[1:]))
    document, picture = atlas.to_files(named)
    again = atlas.from_files(document, picture)
    assert again.names[0] == gulf
    assert again.names[1:] == built.names[1:]
    old = cast("dict[str, object]", json.loads(document))
    old["format"] = 1
    columns = cast("dict[str, list[object]]", old["locations"])
    columns["name"] = ["Northern Gulf of Akaira", *columns["name"][1:]]
    first = atlas.from_files(json.dumps(old).encode(), picture)
    assert first.names[0] == "Northern Gulf of Akaira"
    words = atlas.Words(
        label=lambda key: f"<{key}>",
        key=lambda key: key.upper(),
        name=lambda name: render(name, "russian"),
    )
    labels = [label for label, _, _ in atlas.legend(again, "cultures", words)]
    assert "<sea>" in labels
    assert "A_CULTURE" in labels
    found = atlas.find(again, "Аланд", words=words)
    assert "place" in [match.kind for match in found]


def test_a_lens_names_each_locations_legend_entry_and_keeps_the_legacy_pictures() -> None:
    """Every location's class is its legend entry; ramps leave land unclassed; the classic
    layers draw what ``render`` drew before lenses (their legend is the lens's)."""
    built = synthetic_atlas()
    for layer in atlas.LAYERS:
        lens = atlas.lens(built, layer)
        assert lens.colours.shape == (built.cells, 3)
        assert lens.legend == tuple(atlas.legend(built, layer))
        for cell in range(built.cells):
            entry = int(lens.classes[cell])
            if entry >= 0 and layer != "land":
                assert tuple(int(v) for v in lens.colours[cell]) == lens.legend[entry][1]
        assert bool(lens.ramp) == (layer in atlas.RAMPS)
    land = np.flatnonzero(built.kinds == atlas.KINDS.index("land"))
    population = atlas.lens(built, "population")
    inhabited = [cell for cell in land if built.population[cell] > 0]
    assert all(population.classes[cell] == -1 for cell in inhabited)
    areas = atlas.lens(built, "areas")
    assert len({int(areas.values[cell]) for cell in land}) == len({built.areas[c] for c in land})


def test_regions_and_areas_carry_the_names_the_world_writes_beside_the_game_keys() -> None:
    """The atlas names a region and an area as the world's localization does (its peoples' name,
    else the generator's) and keeps the region's identifier for the game's rules (W8)."""
    world, plan, biomes, natives, mask = synthetic_world()
    plan.display_overrides.update({"region": "Ziageilra", "area1": "Unused", "area2": "Lone"})
    built = build_atlas(world=world, plan=plan, biomes=biomes, natives=natives, mask=mask)
    first = atlas.describe(built, built.keys.index("rnw_loc_1"))
    second = atlas.describe(built, built.keys.index("rnw_loc_2"))
    assert first is not None
    assert second is not None
    assert (first.area, first.region, first.region_key) == ("Great Area", "Ziageilra", "region")
    assert second.area == "Lone"
    document, picture = atlas.to_files(built)
    assert atlas.from_files(document, picture).region_keys == built.region_keys
    older = json.loads(document)
    del older["locations"]["region_key"]
    before = atlas.from_files(json.dumps(older).encode(), picture)
    assert before.region_keys is None
    made = atlas.describe(before, 1)
    assert made is not None
    assert made.region_key == ""


def test_the_atlas_says_which_places_the_player_can_rename() -> None:
    """A location carries the key of its province, area and region only when the peoples named
    them, so the window offers a rename exactly where it reaches (``rnw.customs``)."""
    world, plan, biomes, natives, mask = synthetic_world()
    plan.province_names.update({"p1": "Pone"})
    plan.display_overrides.update({"area1": "Aone", "region": "Rone"})
    built = build_atlas(world=world, plan=plan, biomes=biomes, natives=natives, mask=mask)
    first = atlas.describe(built, built.keys.index("rnw_loc_1"))
    second = atlas.describe(built, built.keys.index("rnw_loc_2"))
    sea = atlas.describe(built, built.keys.index("rnw_loc_0"))
    assert first is not None
    assert second is not None
    assert sea is not None
    assert (first.province_key, first.area_key, first.region_edit_key) == ("p1", "area1", "region")
    assert first.province == "Pone"
    assert (second.province_key, second.area_key) == ("", "")
    assert second.region_edit_key == "region"
    assert (sea.province_key, sea.area_key, sea.region_edit_key) == ("", "", "")
    document, picture = atlas.to_files(built)
    again = atlas.from_files(document, picture)
    assert again.province_keys == built.province_keys
    assert again.area_keys == built.area_keys
    assert again.region_edit_keys == built.region_edit_keys
    assert again.provinces == built.provinces
    older = json.loads(document)
    for column in ("province", "province_key", "area_key", "region_edit_key"):
        del older["locations"][column]
    before = atlas.from_files(json.dumps(older).encode(), picture)
    assert before.province_keys is None
    made = atlas.describe(before, 1)
    assert made is not None
    assert (made.province, made.province_key, made.area_key) == (None, "", "")


def test_held_countries_enter_atlas_with_owner_capital_colour_and_cultures() -> None:
    """Preserved countries passed to ``build_atlas`` own their generated land, keep their
    ``state`` kind, colour, relocated capital and culture/religion vocabularies."""
    world, plan, biomes, natives, mask = synthetic_world()
    mam_pattern = "country_name_construction_prefix_rank_of_name_but_map_is_just_prefix_rank_map"
    morocco = HeldCountry(
        tag="MOR",
        name=reference("MOR"),
        kind="state",
        members=("rnw_loc_2",),
        capital="rnw_loc_2",
        culture="a_culture",
        religion="sunni",
        color=(191, 110, 62),
    )
    mamluks = HeldCountry(
        tag="MAM",
        name=reference(
            mam_pattern,
            "PREFIX=rank_kingdom_muslim_mamluk_prefix",
            "RANK=rank_kingdom_muslim_mamluk",
            "NAME=MAM",
        ),
        kind="state",
        members=(),
        capital="",
        culture="lower_egyptian_culture",
        religion="sunni",
        color=(191, 129, 47),
    )
    built = build_atlas(
        world=world,
        plan=plan,
        biomes=biomes,
        natives=natives,
        mask=mask,
        step=1,
        margin=10,
        held=(morocco, mamluks),
    )
    reloaded = atlas.from_files(*atlas.to_files(built))
    assert atlas.totals(reloaded)["countries"] == 3
    assert atlas.totals(reloaded)["states"] == 3
    # A held country's culture is one a location of the atlas has; one no location has is not
    # added to the vocabulary (it would be a culture to look for that lies nowhere).
    assert reloaded.countries[1].culture == reloaded.vocabulary["culture"].index("a_culture")
    assert reloaded.countries[2].culture == -1
    assert "lower_egyptian_culture" not in reloaded.vocabulary["culture"]

    cell = reloaded.keys.index("rnw_loc_2")
    assert reloaded.owner[cell] == 1
    facts = atlas.describe(reloaded, cell)
    assert facts is not None
    assert facts.country is not None
    assert facts.country.tag == "MOR"
    assert facts.country.capital == cell
    assert facts.country.color == (191, 110, 62)

    names = {
        "MOR": "Morocco",
        "rank_kingdom_muslim_mamluk_prefix": "Mamlūk",
        "rank_kingdom_muslim_mamluk": "Sultanate",
        "MAM": "Egypt",
    }
    patterns = {mam_pattern: "$PREFIX$ $RANK$"}
    words = atlas.Words(key=lambda k: names.get(k) or atlas.pretty(k), pattern=patterns.get)
    country_lens = atlas.lens(reloaded, "countries", words)
    legend = {label: count for label, _, count in country_lens.legend}
    assert legend["Morocco"] == 1
    assert tuple(int(v) for v in country_lens.colours[cell]) == (191, 110, 62)
    rendered = atlas.render(reloaded, "countries", borders=False)
    # The capital dot at ``centre[cell]`` is white; adjacent interior pixel keeps Morocco's colour.
    row, col = int(reloaded.centre[cell, 0]), int(reloaded.centre[cell, 1])
    assert tuple(int(v) for v in rendered[row, col]) == atlas.CAPITAL
    assert tuple(int(v) for v in rendered[row + 2, col + 2]) == (191, 110, 62)
    # Offline fallback shows clean country tags, never raw ``$MOR$`` or ugly title-cased tags.
    assert atlas.written(reloaded.countries[1].name, atlas.ENGLISH, fallback="MOR") == "MOR"
    assert atlas.written(reloaded.countries[2].name, atlas.ENGLISH, fallback="MAM") == "MAM"
    assert [
        m.label for m in atlas.find(reloaded, "Morocco", words=words) if m.kind == "country"
    ] == ["Morocco (MOR)"]
    # ASCII search matches macron-accented Mamlūk Sultanate.
    assert [
        m.label for m in atlas.find(reloaded, "mamluk", words=words) if m.kind == "country"
    ] == ["Mamlūk Sultanate (MAM)"]


MAM_BASE = "country_name_construction_prefix_rank_of_name_but_map_is_just_prefix_rank"


def _game_with_name_rules(
    tmp_path: Path, *, prefix_text: bool = True, rank_text: bool = True
) -> Path:
    """An installation of three vanilla countries and the game's rules for their names: Morocco
    is named as its tag, the Mamluks by a kingdom's ``$PREFIX$ $RANK$``."""
    game = tmp_path / "game_install"
    (game / "game/main_menu/common/named_colors").mkdir(parents=True)
    _ = (game / "game/main_menu/common/named_colors/02_map.txt").write_text(
        "map_morocco = rgb { 191 110 62 }\nmap_mamluks = hsv360 { 34 75 75 }\n",
        encoding="utf-8",
    )
    (game / "game/in_game/setup/countries").mkdir(parents=True)
    _ = (game / "game/in_game/setup/countries/africa.txt").write_text(
        """MOR = { color = map_morocco culture_definition = moroccan religion_definition = sunni }
MAM = {
    color = map_mamluks
    culture_definition = lower_egyptian_culture
    religion_definition = sunni
}
GRA = { color = rgb { 200 180 50 } culture_definition = andalusi religion_definition = sunni }
""",
        encoding="utf-8",
    )
    (game / "game/in_game/common/religions").mkdir(parents=True)
    _ = (game / "game/in_game/common/religions/muslim.txt").write_text(
        "sunni = { group = muslim }\n", encoding="utf-8"
    )
    rules = game / "game/in_game/common/customizable_localization"
    rules.mkdir(parents=True)
    _ = (rules / "country_name_construction.txt").write_text(
        f"""country_name_construction = {{
  text = {{
    localization_key = {MAM_BASE}
    trigger = {{
      tag = MAM
      OR = {{ country_rank = country_rank:rank_empire country_rank = country_rank:rank_kingdom }}
      religion.group = religion_group:muslim
    }}
  }}
  text = {{
    localization_key = country_name_construction_sultanate
    trigger = {{ religion.group = religion_group:muslim }}
  }}
  text = {{ localization_key = country_name_construction_prefix_rank_of_name fallback = yes }}
}}
""",
        encoding="utf-8",
    )
    _ = (rules / "country_ranks.txt").write_text(
        """country_flavor = {
  text = {
    localization_key = rank_kingdom_muslim_mamluk
    trigger = { tag = MAM country_rank_is_kingdom = yes religion.group = religion_group:muslim }
  }
  text = {
    localization_key = rank_kingdom_muslim
    trigger = { country_rank_is_kingdom = yes religion.group = religion_group:muslim }
  }
}
""",
        encoding="utf-8",
    )
    prefix = ' rank_kingdom_muslim_mamluk_prefix: "$mamluk$"\n' if prefix_text else ""
    rank = ' rank_kingdom_muslim_mamluk: "$rank_kingdom_muslim$"\n' if rank_text else ""
    for lang, mor, mamluk, sultanate, pattern in (
        ("english", "Morocco", "Mamlūk", "Sultanate", "$PREFIX$ $RANK$"),
        ("german", "Marokko", "Mamlūk", "Sultanat", "$PREFIX$$RANK$"),
    ):
        folder = game / "game/main_menu/localization" / lang
        folder.mkdir(parents=True)
        _ = (folder / f"countries_l_{lang}.yml").write_text(
            f"""l_{lang}:
 MOR: "{mor}"
 MAM: "Egypt"
 mamluk: "{mamluk}"
 rank_kingdom_muslim: "{sultanate}"
{prefix}{rank} country_name_construction_sultanate_map: "$NAME$"
 {MAM_BASE}_map: "{pattern}"
""",
            encoding="utf-8-sig",
        )
    return game


SETUP = (
    "countries = { countries = {\n"
    "\tMOR = {\n"
    "\t\town_control_core = { ronda gibraltar rnw_loc_1 rnw_loc_2 }\n"
    "\t\tcapital = rnw_loc_1\n"
    "\t\tcountry_rank = rank_kingdom\n"
    "\t\tgovernment = { type = monarchy }\n"
    "\t}\n"
    "\tMAM = {\n"
    "\t\town_control_core = { rnw_loc_3 }\n"
    "\t\town_control_integrated = { damascus rnw_loc_4 }\n"
    "\t\tcapital = rnw_loc_3\n"
    "\t\tcountry_rank = rank_kingdom\n"
    "\t\tgovernment = { type = monarchy }\n"
    "\t}\n"
    "\tGRA = {\n"
    "\t\town_control_core = { granada }\n"
    "\t\tcapital = granada\n"
    "\t}\n"
    "\tGEN = { own_control_core = { rnw_loc_5 } capital = rnw_loc_5 }\n"
    "} }\n"
)
GENERATED_KEYS = {"rnw_loc_1", "rnw_loc_2", "rnw_loc_3", "rnw_loc_4", "rnw_loc_5"}


def test_held_countries_from_setup_reads_mod_countries_and_name_rules(tmp_path: Path) -> None:
    """Held countries are read from the written ``10_countries.txt`` and the game's own data: the
    countries that own generated land, but not the generated ones nor vanilla ones with none."""
    game = _game_with_name_rules(tmp_path)
    held = held_countries_from_setup(game, SETUP, keys=GENERATED_KEYS, exclude={"GEN"})
    assert [c.tag for c in held] == ["MOR", "MAM"]
    mor_entry, mam_entry = held
    assert mor_entry.members == ("rnw_loc_1", "rnw_loc_2")
    assert mor_entry.capital == "rnw_loc_1"
    assert mor_entry.color == (191, 110, 62)
    assert (mor_entry.culture, mor_entry.religion, mor_entry.kind) == ("moroccan", "sunni", "state")
    assert mam_entry.members == ("rnw_loc_3", "rnw_loc_4")
    assert mam_entry.capital == "rnw_loc_3"
    assert mam_entry.color == (191, 129, 47)
    # Morocco's map name is its tag's text; the Mamluks' is the game's pattern and its parts.
    assert mor_entry.name == reference("MOR")
    assert mam_entry.name == reference(
        f"{MAM_BASE}_map",
        "PREFIX=rank_kingdom_muslim_mamluk_prefix",
        "RANK=rank_kingdom_muslim_mamluk",
        "NAME=MAM",
    )

    # No generated holdings, no held country.
    disabled = (
        "countries = { countries = { MOR = { own_control_core = { ronda } } "
        "MAM = { own_control_core = { damascus } } } }\n"
    )
    assert held_countries_from_setup(game, disabled, keys={"rnw_loc_1", "rnw_loc_2"}) == ()


def test_a_rank_prefix_the_game_has_no_text_for_leaves_the_country_its_own_name(
    tmp_path: Path,
) -> None:
    """Mali's rank prefix is defined by no text of the game: the map shows the tag's own name."""
    game = _game_with_name_rules(tmp_path, prefix_text=False)
    found = held_countries_from_setup(game, SETUP, keys=GENERATED_KEYS, exclude={"GEN"})
    assert {country.tag: country.name for country in found}["MAM"] == reference("MAM")


def test_a_held_country_the_game_cannot_name_fails_the_export_explicitly(tmp_path: Path) -> None:
    """A pattern whose rank the game has no plain text for is not guessed at or left unnamed."""
    game = _game_with_name_rules(tmp_path, rank_text=False)
    with pytest.raises(ValueError, match=r"RANK=rank_kingdom_muslim_mamluk"):
        _ = held_countries_from_setup(game, SETUP, keys=GENERATED_KEYS, exclude={"GEN"})
    undefined = "countries = { countries = { ZZZ = { own_control_core = { rnw_loc_1 } } } }\n"
    with pytest.raises(ValueError, match="does not define it"):
        _ = held_countries_from_setup(game, undefined, keys=GENERATED_KEYS)
