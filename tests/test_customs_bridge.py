"""The Tauri window's bridge and the player's own names and marks."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, cast

from rnw import atlas, customs
from rnw.app import controls, library
from rnw.gui.bridge import Bridge, BridgeError
from tests.fakes import synthetic_atlas
from tests.test_bridge import _bridge, _made  # pyright: ignore[reportPrivateUsage]
from tests.test_service import FakeExport

if TYPE_CHECKING:
    from pathlib import Path

    import pytest

Row = dict[str, object]


def _state(bridge: Bridge) -> Row:
    return cast("Row", bridge.call("state", {}))


def _edits(bridge: Bridge) -> Row:
    """The marks and renames of the selected world, as the window is sent them."""
    return cast("Row", cast("Row", _state(bridge)["world"])["edits"])


def _customs(bridge: Bridge) -> Row:
    return cast("Row", cast("Row", _state(bridge)["new"])["customs"])


def test_the_static_part_lists_every_material_by_family_and_the_name_kinds(
    tmp_path: Path,
) -> None:
    bridge = _bridge(tmp_path, FakeExport())
    hello = cast("dict[str, Row]", bridge.call("hello", {}))
    static = hello["static"]
    materials = cast("list[dict[str, str]]", static["materials"])
    assert [row["key"] for row in materials] == [
        *(name for _family, names in controls.RESOURCE_FAMILIES for name in names),
        *customs.PRECIOUS_MATERIALS,
    ]
    assert {row["family"] for row in materials} == {
        *(family for family, _ in controls.RESOURCE_FAMILIES),
        controls.PRECIOUS_FAMILY,
    }
    assert all(row["label"] for row in materials)
    assert static["name_kinds"] == list(customs.NAME_KINDS)
    assert static["resource_families"] == [
        *(family for family, _ in controls.RESOURCE_FAMILIES),
        controls.PRECIOUS_FAMILY,
    ]
    rows = {row["key"]: row for row in cast("list[Row]", static["controls"])}
    assert rows["resources.iron"]["family"] == "mines"
    assert rows["new_world.precious_permille"]["family"] == "precious"
    assert rows["new_world.land_permille"]["family"] is None


def test_name_lists_are_typed_cleared_and_shown_in_the_new_world_state(tmp_path: Path) -> None:
    bridge = _bridge(tmp_path, FakeExport())
    assert bridge.call("set_name_list", {"kind": "locations", "text": "Alta\nBeru"}) is None
    shown = _customs(bridge)
    assert cast("dict[str, list[str]]", shown["lists"])["locations"] == ["Alta", "Beru"]
    assert shown["problem"] is None
    problem = bridge.call("set_name_list", {"kind": "locations", "text": "Alta\n[x]"})
    assert isinstance(problem, str)
    assert bridge.controller.name_lists.of("locations") == ("Alta", "Beru")
    assert bridge.call("clear_name_lists", {}) is None
    assert not bridge.controller.name_lists


def test_a_world_is_marked_renamed_and_applied_through_the_bridge(tmp_path: Path) -> None:
    bridge = _bridge(tmp_path, FakeExport())
    first = _made(bridge)
    bridge.controller.select(first)
    edits = _edits(bridge)
    assert edits["problem"] is None
    assert edits["marks"] == {}
    assert bridge.call("mark_locations", {"keys": ["rnw_loc_00001"], "material": "iron"}) is None
    assert bridge.call("rename_place", {"key": "rnw_loc_00001", "name": "Ferro"}) is None
    edits = _edits(bridge)
    assert edits["marks"] == {"rnw_loc_00001": "iron"}
    assert edits["names"] == {"rnw_loc_00001": "Ferro"}
    assert edits["pending"] == {"marks": ["rnw_loc_00001"], "names": ["rnw_loc_00001"]}
    assert edits["changed"] is True
    assert bridge.call("apply_edits", {"keep_both": False, "rebuild": True}) is None
    bridge.controller.wait(10)
    version = bridge.controller.selected_world()
    assert version is not None
    assert version.id != first
    assert version.part == "edits"
    assert cast("Row", _state(bridge)["world"])["part"]
    edits = _edits(bridge)
    assert edits["marks"] == {"rnw_loc_00001": "iron"}
    assert edits["changed"] is False


def test_the_marks_can_be_taken_back_and_discarded_through_the_bridge(tmp_path: Path) -> None:
    bridge = _bridge(tmp_path, FakeExport())
    bridge.controller.select(_made(bridge))
    _ = bridge.call("mark_locations", {"keys": ["rnw_loc_00002"], "material": "tin"})
    _ = bridge.call("mark_locations", {"keys": ["rnw_loc_00002"], "material": None})
    _ = bridge.call("rename_place", {"key": "rnw_loc_00002", "name": "Estano"})
    _ = bridge.call("rename_place", {"key": "rnw_loc_00002", "name": None})
    edits = _edits(bridge)
    assert edits["changed"] is False
    _ = bridge.call("mark_locations", {"keys": ["rnw_loc_00003"], "material": "coal"})
    _ = bridge.call("discard_edits", {})
    edits = _edits(bridge)
    assert edits["marks"] == {}


def test_the_edits_a_page_carries_are_shown_and_dropped_through_the_bridge(
    tmp_path: Path,
) -> None:
    bridge = _bridge(tmp_path, FakeExport())
    bridge.controller.select(_made(bridge))
    _ = bridge.call("mark_locations", {"keys": ["rnw_loc_00001"], "material": "iron"})
    _ = bridge.call("rename_place", {"key": "rnw_loc_00001", "name": "Ferro"})
    assert bridge.call("apply_edits", {"keep_both": False, "rebuild": True}) is None
    bridge.controller.wait(10)
    assert bridge.controller.edit_selected() is None
    carried = cast("Row", _customs(bridge)["edits"])
    assert carried == {"marks": 1, "renames": 1}
    assert bridge.call("clear_edits", {}) is None
    assert _customs(bridge)["edits"] == {"marks": 0, "renames": 0}
    assert not bridge.controller.edits


def test_the_atlas_sent_to_the_window_names_the_places_that_can_be_renamed(
    tmp_path: Path,
) -> None:
    bridge = _bridge(tmp_path, FakeExport())
    world_id = _made(bridge)
    base = synthetic_atlas()
    folder = library.folder(bridge.controller.data, bridge.controller.worlds[0])

    def bundle(built: atlas.Atlas) -> dict[str, object]:
        document, labels = atlas.to_files(built)
        _ = (folder / atlas.JSON_FILE).write_bytes(document)
        _ = (folder / atlas.LABELS_FILE).write_bytes(labels)
        return cast("dict[str, object]", bridge.call("atlas", {"id": world_id}))

    cells = len(base.keys)
    named = replace(
        base,
        provinces=("",) * cells,
        province_keys=("",) * cells,
        area_keys=("",) * cells,
        region_edit_keys=("",) * cells,
    )
    rename = cast("dict[str, list[str]]", bundle(named)["rename"])
    assert set(rename) == {"province", "province_key", "area_key", "region_key"}
    assert all(len(column) == cells for column in rename.values())
    # An atlas made before the places were recorded offers no renames.
    assert bundle(replace(base, provinces=None))["rename"] is None


def test_a_request_with_the_wrong_kind_of_parameter_is_refused(tmp_path: Path) -> None:
    bridge = _bridge(tmp_path, FakeExport())
    wrong: list[tuple[str, dict[str, object]]] = [
        ("set_name_list", {"kind": "locations"}),
        ("mark_locations", {"keys": "rnw_loc_00001", "material": "iron"}),
        ("rename_place", {"key": 5}),
    ]
    for method, params in wrong:
        try:
            _ = bridge.call(method, params)
        except BridgeError:
            continue
        message = f"{method} accepted {params}"
        raise AssertionError(message)


def test_the_message_of_a_real_americas_world_reaches_the_state(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    del monkeypatch
    bridge = _bridge(tmp_path, FakeExport())
    _ = bridge.call("set_value", {"key": "new_world.keep_geography", "value": 1})
    assert _customs(bridge)["problem"]
