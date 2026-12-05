"""The player's names and marks laid on a planned world (synthetic fixtures)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from rnw import custom_plan, customs
from rnw.customs import CustomError, Customs
from rnw.eu5_natives import (
    Culture,
    PlaceNamer,
    VanillaNatives,
    _Cells,  # pyright: ignore[reportPrivateUsage]
    _place_names,  # pyright: ignore[reportPrivateUsage]
)
from rnw.model import CellClass
from rnw.wording import Name, Phrase
from tests.fakes import synthetic_world

if TYPE_CHECKING:
    from rnw.eu5_newworld import Plan
    from rnw.newworld import NewWorld

LAND = (CellClass.LAND, CellClass.WASTELAND)


def _vanilla() -> VanillaNatives:
    faith = Culture("faith", (), 1, "", "", "", "")
    return VanillaNatives(
        density={},
        population_per_location=0,
        cultures={"a_culture": faith},
        religions={},
        templates=frozenset(),
        reserved_tags=frozenset(),
        holy_sites=(),
        places=tuple((f"Ka{i:02d}lan", "a_culture") for i in range(60)),
        languages={"a_culture": ("a_language", "")},
        reserved_names=frozenset(),
    )


def _setup(given: Customs | None = None) -> tuple[NewWorld, Plan, _Cells, list[str]]:
    world, plan, _biomes, _natives, _mask = synthetic_world()
    plan.province_names.update({cell.province: f"P{cell.key}" for cell in plan.cells})
    plan.display_overrides.update({cell.area: f"A{cell.key}" for cell in plan.cells})
    plan.display_overrides["region"] = "Rr"
    land = [i for i, kind in enumerate(world.classes) if kind in LAND]
    cells = _Cells(
        land, [""] * len(land), [""] * len(land), [""] * len(land), [0] * len(land),
        [False] * len(land), [[] for _ in land],
    )  # fmt: skip
    plan.customs = given or Customs()
    plan.custom_seed = 11
    return world, plan, cells, ["a_culture"] * len(land)


def _names(given: Customs | None = None) -> tuple[dict[str, Name], Plan]:
    world, plan, cells, culture = _setup(given)
    return _place_names(world, plan, cells, culture, PlaceNamer(_vanilla(), seed=3)), plan


def _word(name: Name) -> str:
    return name.word if isinstance(name, Phrase) else name


def test_without_the_players_words_the_names_are_what_they_were() -> None:
    plain, _ = _names()
    empty, _ = _names(Customs(customs.NameLists(), customs.Edits()))
    assert plain == empty


def test_a_list_is_dealt_once_and_the_generator_names_the_rest() -> None:
    lists = customs.name_lists({"locations": ["Alta", "Beru"]})
    found, plan = _names(Customs(names=lists))
    words = [_word(found[cell.key]) for cell in plan.cells if cell.kind in LAND]
    assert sorted(word for word in words if word in {"Alta", "Beru"}) == ["Alta", "Beru"]
    assert len(set(words)) == len(words)


def test_the_list_is_dealt_afresh_by_the_peoples_seed_and_not_by_call_order() -> None:
    lists = customs.name_lists({"locations": ["Alta", "Beru", "Cinu", "Dola", "Elu", "Fori"]})
    _world, plan, _cells, _culture = _setup(Customs(names=lists))
    first = custom_plan.pooled_names(plan)
    assert first == custom_plan.pooled_names(plan)
    plan.custom_seed = 12
    assert custom_plan.pooled_names(plan) != first


def test_provinces_areas_and_regions_have_lists_of_their_own() -> None:
    lists = customs.name_lists(
        {"provinces": ["Provo"], "areas": ["Areo"], "regions": ["Regio"], "locations": ["Loko"]}
    )
    found, _plan = _names(Customs(names=lists))
    assert found["region"] == "Regio"
    assert "Provo" in found.values()
    assert "Areo" in found.values()
    assert "Loko" in found.values()


def test_a_rename_is_the_last_word_and_a_wasteland_keeps_its_term() -> None:
    world, plan, cells, culture = _setup()
    waste = next(
        cell
        for cell, kind in zip(plan.cells, world.classes, strict=True)
        if kind is CellClass.WASTELAND
    )
    before = _place_names(world, plan, cells, culture, PlaceNamer(_vanilla(), seed=3))
    plan.customs = Customs(
        edits=customs.edits(
            {}, {"rnw_loc_1": "Mine", waste.key: "Wilds End", "region": "Tera"}, "landkey"
        )
    )
    found = _place_names(world, plan, cells, culture, PlaceNamer(_vanilla(), seed=3))
    assert found["rnw_loc_1"] == "Mine"
    assert found["region"] == "Tera"
    old, new = before[waste.key], found[waste.key]
    assert _word(new) == "Wilds End"
    assert isinstance(old, Phrase) == isinstance(new, Phrase)
    if isinstance(old, Phrase) and isinstance(new, Phrase):
        assert new.term == old.term


def test_a_mark_changes_only_the_marked_location() -> None:
    _world, plan, biomes, _natives, _mask = synthetic_world()
    plan.customs = Customs(edits=customs.edits({"rnw_loc_2": "iron"}, {}, "landkey"))
    marked = custom_plan.marked_materials(plan, biomes)
    assert marked.raw_material[2] == "iron"
    assert [m for i, m in enumerate(marked.raw_material) if i != 2] == [
        m for i, m in enumerate(biomes.raw_material) if i != 2
    ]
    assert marked.climate == biomes.climate


def test_the_materials_as_drawn_are_kept_and_the_marked_locations_are_listed_with_them() -> None:
    _world, plan, biomes, _natives, _mask = synthetic_world()
    plan.customs = Customs(edits=customs.edits({"rnw_loc_2": "iron"}, {}, "landkey"))
    assert plan.drawn_materials == ()
    _ = custom_plan.marked_materials(plan, biomes)
    assert plan.drawn_materials == biomes.raw_material
    assert custom_plan.drawn(plan) == {"rnw_loc_2": biomes.raw_material[2]}


def test_nothing_marked_keeps_no_drawn_materials() -> None:
    _world, plan, biomes, _natives, _mask = synthetic_world()
    assert custom_plan.marked_materials(plan, biomes) is biomes
    assert plan.drawn_materials == ()
    assert custom_plan.drawn(plan) == {}


def test_a_mark_on_the_location_of_an_exceptional_place_is_refused_with_its_key() -> None:
    _world, plan, _biomes, _natives, _mask = synthetic_world()
    plan.customs = Customs(edits=customs.edits({"rnw_loc_2": "fish", "rnw_loc_3": "iron"}, {}, "k"))
    custom_plan.refuse_marked_places(plan, ["rnw_loc_5"])
    with pytest.raises(CustomError, match="rnw_loc_3"):
        custom_plan.refuse_marked_places(plan, ["rnw_loc_3", "rnw_loc_5"])


def test_edits_of_another_land_are_refused_with_a_key() -> None:
    _world, plan, _biomes, _natives, _mask = synthetic_world()
    with pytest.raises(CustomError, match="rnw_loc_77"):
        custom_plan.check(plan, Customs(edits=customs.edits({"rnw_loc_77": "iron"}, {}, "landkey")))
    with pytest.raises(CustomError, match="elsewhere"):
        custom_plan.check(plan, Customs(edits=customs.edits({}, {"elsewhere": "Name"}, "landkey")))
    sea = next(cell for cell in plan.cells if cell.kind is CellClass.SEA)
    with pytest.raises(CustomError, match="non-land or missing"):
        custom_plan.check(plan, Customs(edits=customs.edits({sea.key: "iron"}, {}, "landkey")))
