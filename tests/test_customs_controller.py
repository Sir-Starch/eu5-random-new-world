"""The window's controller and the player's own names and marks (``rnw.customs``)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from rnw import customs, epoch
from rnw.app import library, service
from rnw.app.worldcode import decode
from rnw.customs import Customs
from rnw.gui.controller import NEW, Controller
from rnw.gui.text import text
from tests.test_controller import _controller, _finish  # pyright: ignore[reportPrivateUsage]
from tests.test_service import FakeExport

if TYPE_CHECKING:
    from pathlib import Path


def _world(tmp_path: Path, export: FakeExport | None = None) -> tuple[Controller, FakeExport]:
    export = export or FakeExport()
    controller = _controller(tmp_path, export)
    assert controller.start() is None
    _finish(controller)
    return controller, export


def test_a_name_list_goes_into_the_code_and_the_request_and_the_worlds_folder(
    tmp_path: Path,
) -> None:
    export = FakeExport()
    controller = _controller(tmp_path, export)
    assert controller.set_name_list("locations", "Alta\nBeru\n\nAlta") is None
    assert controller.name_lists.of("locations") == ("Alta", "Beru")
    held = controller.world_code().settings().custom
    assert held.names == controller.name_lists.id != 0
    assert held.edits == 0
    assert controller.start() is None
    _finish(controller)
    [own] = export.customs
    assert own is not None
    assert own.names.of("locations") == ("Alta", "Beru")
    [world] = controller.worlds
    assert library.custom_names(controller.data, world) == controller.name_lists


def test_a_name_that_cannot_be_written_is_explained_and_changes_nothing(tmp_path: Path) -> None:
    controller = _controller(tmp_path, FakeExport())
    assert controller.set_name_list("areas", "Beru") is None
    before = controller.name_lists
    problem = controller.set_name_list("areas", "Beru\nBad$name")
    assert problem is not None
    assert "$" in problem
    assert controller.name_lists == before
    assert controller.set_name_list("seas", "Mare") is None
    assert controller.name_lists == before


def test_clearing_the_lists_takes_the_ids_out_of_the_code(tmp_path: Path) -> None:
    controller = _controller(tmp_path, FakeExport())
    _ = controller.set_name_list("regions", "Norte")
    assert controller.world_code().settings().custom.names
    controller.clear_name_lists()
    assert not controller.name_lists
    assert controller.world_code().settings().custom.names == 0


def test_a_world_is_edited_by_a_version_that_keeps_land_rolls_and_name_lists(
    tmp_path: Path,
) -> None:
    export = FakeExport()
    controller = _controller(tmp_path, export)
    _ = controller.set_name_list("locations", "Alta")
    assert controller.start() is None
    _finish(controller)
    [first] = controller.worlds
    assert controller.mark_locations(["rnw_loc_00001", "rnw_loc_00002"], "iron") is None
    assert controller.rename_place("rnw_loc_00001", "  Ferro   Alto ") is None
    assert controller.apply_edits() is None
    _finish(controller)
    version = next(world for world in controller.worlds if world.id != first.id)
    assert (version.parent, version.part, version.seed) == (first.id, "edits", first.seed)
    held = decode(version.code).settings()
    assert held.rolls == decode(first.code).settings().rolls
    assert held.custom.names == controller.name_lists.id
    found = service.required_customs(controller.data, version)
    assert found.edits.materials == (("rnw_loc_00001", "iron"), ("rnw_loc_00002", "iron"))
    assert found.edits.names == (("rnw_loc_00001", "Ferro Alto"),)
    assert found.names == controller.name_lists
    assert export.customs[-1] == found
    assert controller.selection == version.id


def test_the_draft_starts_as_the_worlds_edits_and_each_change_can_be_taken_back(
    tmp_path: Path,
) -> None:
    controller, _export = _world(tmp_path)
    [world] = controller.worlds
    draft = controller.edit_draft(world)
    assert draft is not None
    assert not draft.changed
    _ = controller.mark_locations(["rnw_loc_00003"], "tin")
    _ = controller.rename_place("rnw_loc_00003", "Estano")
    assert draft.changed
    assert draft.counts()["marks_changed"] == 1
    _ = controller.mark_locations(["rnw_loc_00003"], None)
    _ = controller.rename_place("rnw_loc_00003", "")
    assert not draft.changed
    _ = controller.mark_locations(["rnw_loc_00004"], "coal")
    controller.discard_edits()
    assert not draft.changed


def test_a_version_of_a_version_starts_from_its_edits_and_adds_to_them(tmp_path: Path) -> None:
    controller, _export = _world(tmp_path)
    _ = controller.mark_locations(["rnw_loc_00001"], "iron")
    assert controller.apply_edits() is None
    _finish(controller)
    second = controller.selected_world()
    assert second is not None
    draft = controller.edit_draft(second)
    assert draft is not None
    assert draft.materials == {"rnw_loc_00001": "iron"}
    _ = controller.mark_locations(["rnw_loc_00001"], "copper")
    assert controller.apply_edits(keep_both=True) is None
    _finish(controller)
    latest = controller.selected_world()
    assert latest is not None
    assert service.required_customs(controller.data, latest).edits.material_of("rnw_loc_00001") == (
        "copper"
    )


def test_an_edit_that_changes_nothing_or_names_no_material_is_refused_in_words(
    tmp_path: Path,
) -> None:
    controller, _export = _world(tmp_path)
    assert controller.apply_edits() == text("custom.nothing")
    problem = controller.mark_locations(["rnw_loc_00001"], "unobtainium")
    assert problem is not None
    assert "unobtainium" in problem
    problem = controller.rename_place("rnw_loc_00001", "a[b]")
    assert problem is not None
    controller.game = None
    _ = controller.mark_locations(["rnw_loc_00001"], "iron")
    assert controller.apply_edits() == text("ready_no_game")


def test_a_world_of_an_older_epoch_cannot_be_edited(tmp_path: Path) -> None:
    controller, _export = _world(tmp_path)
    [world] = controller.worlds
    assert world.record is not None
    older = epoch.CUSTOM_WORDS - 1
    from dataclasses import replace  # noqa: PLC0415

    held = replace(world, record=replace(world.record, algorithm=older))
    problem = controller.edits_problem(held)
    assert problem is not None or controller.version_problem(held) is not None


def test_a_new_seed_keeps_the_name_lists_and_drops_the_edits(tmp_path: Path) -> None:
    controller, _export = _world(tmp_path)
    _ = controller.set_name_list("provinces", "Norte")
    _ = controller.mark_locations(["rnw_loc_00001"], "iron")
    assert controller.apply_edits() is None
    _finish(controller)
    edited = controller.selected_world()
    assert edited is not None
    assert controller.edit_selected() is None
    assert controller.selection == NEW
    assert controller.edits.materials == (("rnw_loc_00001", "iron"),)
    assert controller.world_code().settings().custom.edits == controller.edits.id
    controller.randomize()
    assert not controller.edits
    assert controller.world_code().settings().custom.edits == 0
    assert controller.name_lists == service.required_customs(controller.data, edited).names
    controller.like(edited)
    assert not controller.edits


def test_a_code_with_documents_the_library_holds_brings_them_back(tmp_path: Path) -> None:
    controller, _export = _world(tmp_path)
    _ = controller.set_name_list("areas", "Beru")
    _ = controller.mark_locations(["rnw_loc_00001"], "iron")
    assert controller.apply_edits() is None
    _finish(controller)
    edited = controller.selected_world()
    assert edited is not None
    controller.name_lists = customs.NameLists()
    assert controller.use_code(edited.code) is None
    assert controller.edits.materials == (("rnw_loc_00001", "iron"),)
    assert controller.notice == ""
    controller.worlds = []
    assert controller.use_code(edited.code) is None
    assert not controller.edits
    assert text("custom.missing") in controller.notice
    assert controller.world_code().settings().custom.edits == 0


def test_the_real_americas_take_neither_names_nor_marks(tmp_path: Path) -> None:
    controller = _controller(tmp_path, FakeExport())
    assert controller.customs_problem() is None
    controller.set_value("new_world.keep_geography", 1)
    _ = controller.set_name_list("locations", "Alta")
    assert controller.customs_problem() == text("custom.real_americas")
    assert controller.problem() is not None
    assert Customs(controller.name_lists, controller.edits)
