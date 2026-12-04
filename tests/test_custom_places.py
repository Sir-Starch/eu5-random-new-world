"""The places of an atlas a player can mark or rename."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, cast

from rnw import atlas, customs
from rnw.app import custom_draft, custom_places
from rnw.app.custom_places import Place
from tests.fakes import synthetic_atlas

if TYPE_CHECKING:
    from rnw.atlas import Atlas


def _name(value: object) -> str:
    return str(value)


def _kinds(found: Atlas, kind: str) -> list[int]:
    """The locations of ``found`` of one kind (``land``, ``sea``...)."""
    wanted = atlas.KINDS.index(kind)
    return [
        cell
        for cell, value in enumerate(cast("list[int]", found.kinds.tolist()))
        if value == wanted
    ]


def _named() -> Atlas:
    """The synthetic atlas with a province, an area and a region named for each land location."""
    base = synthetic_atlas()
    cells = base.cells
    land = _kinds(base, "land")
    provinces = ["" if cell not in land else f"Prov{cell % 2}" for cell in range(cells)]
    keys = ["" if cell not in land else f"prov_{cell % 2}" for cell in range(cells)]
    return replace(
        base,
        provinces=tuple(provinces),
        province_keys=tuple(keys),
        area_keys=tuple("" if not key else "area_x" for key in keys),
        region_edit_keys=tuple("" if not key else "region_x" for key in keys),
    )


def test_a_land_location_lists_itself_and_the_places_the_peoples_named() -> None:
    found = _named()
    cell = next(c for c in range(found.cells) if found.province_keys and found.province_keys[c])
    places = custom_places.places_of(found, cell, _name)
    assert [(place.kind, place.key) for place in places] == [
        ("location", found.keys[cell]),
        ("province", found.province_keys[cell] if found.province_keys else ""),
        ("area", "area_x"),
        ("region", "region_x"),
    ]
    assert places[0] == Place("location", found.keys[cell], str(found.names[cell]))


def test_a_sea_or_a_world_without_the_keys_offers_what_it_can() -> None:
    found = synthetic_atlas()
    sea = _kinds(found, "sea")[0]
    assert custom_places.places_of(found, sea, _name) == []
    assert custom_places.places_of(found, -1, _name) == []
    assert custom_places.places_of(found, found.cells, _name) == []
    land = _kinds(found, "land")[0]
    assert [place.kind for place in custom_places.places_of(found, land, _name)] == ["location"]


def test_the_index_names_each_key_once_at_its_first_location() -> None:
    found = _named()
    index = custom_places.place_index(found)
    first = min(
        c for c in range(found.cells) if found.province_keys and found.province_keys[c] == "prov_0"
    )
    assert index["prov_0"] == ("province", first)
    assert index["area_x"][0] == "area"
    assert index["region_x"][0] == "region"
    assert all(index[found.keys[c]] == ("location", c) for c in range(found.cells) if c == first)
    sea = _kinds(found, "sea")[0]
    assert found.keys[sea] not in index


def test_a_search_finds_land_by_name_ignoring_case_and_accents() -> None:
    found = synthetic_atlas()
    land = _kinds(found, "land")
    names = [str(found.names[c]) for c in land]
    shown = custom_places.find_locations(found, names[0][:3].upper(), _name)
    assert (land[0], names[0]) in shown
    assert {cell for cell, _ in shown} <= set(land)
    assert custom_places.find_locations(found, "   ", _name) == []
    assert len(custom_places.find_locations(found, names[0][:1], _name, limit=1)) <= 1
    names_with = list(found.names)
    names_with[land[-1]] = "Zürich"
    accented = replace(found, names=tuple(names_with))
    assert custom_places.find_locations(accented, "zurich", _name) == [(land[-1], "Zürich")]


def test_the_pending_rows_are_the_marks_and_renames_that_differ_marks_first() -> None:
    found = _named()
    land = _kinds(found, "land")
    key = found.keys[land[0]]
    own = customs.edits({found.keys[land[1]]: "iron"}, {}, "landkey")
    draft = custom_draft.Draft.of("w", own, "landkey")
    _ = draft.mark([key], "tin")
    draft.rename("area_x", "Beru")
    _ = draft.mark([found.keys[land[1]]], None)
    rows = custom_places.pending_rows(found, draft, _name, {"tin": "Tin", "iron": "Iron"})
    assert [(row.kind, row.key, row.becomes) for row in rows] == [
        ("mark", key, "Tin"),
        ("mark", found.keys[land[1]], None),
        ("rename", "area_x", "Beru"),
    ]
    assert rows[2].place == "area"
    material = cast("list[int]", found.material.tolist())[land[0]]
    assert rows[0].was == found.word("material", material)


def test_an_edit_of_a_place_the_atlas_does_not_know_is_left_out() -> None:
    found = synthetic_atlas()
    draft = custom_draft.Draft.of("w", customs.Edits(), "landkey")
    _ = draft.mark(["rnw_loc_99999"], "iron")
    assert custom_places.pending_rows(found, draft, _name, {}) == []
