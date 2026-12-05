"""The window's controller and the player's own names and marks (``rnw.customs``)."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from rnw import customs, epoch
from rnw.app import library, service
from rnw.app.worldcode import decode
from rnw.customs import Customs
from rnw.gui.controller import NEW, Controller
from rnw.gui.text import text
from tests.test_controller import _controller, _finish  # pyright: ignore[reportPrivateUsage]
from tests.test_patching import PatchableExport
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
    assert controller.apply_edits(rebuild=True) is None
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
    assert controller.apply_edits(rebuild=True) is None
    _finish(controller)
    second = controller.selected_world()
    assert second is not None
    draft = controller.edit_draft(second)
    assert draft is not None
    assert draft.materials == {"rnw_loc_00001": "iron"}
    _ = controller.mark_locations(["rnw_loc_00001"], "copper")
    assert controller.apply_edits(keep_both=True, rebuild=True) is None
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
    assert controller.apply_edits(rebuild=True) == text("custom.nothing")
    problem = controller.mark_locations(["rnw_loc_00001"], "unobtainium")
    assert problem is not None
    assert "unobtainium" in problem
    problem = controller.rename_place("rnw_loc_00001", "a[b]")
    assert problem is not None
    controller.game = None
    _ = controller.mark_locations(["rnw_loc_00001"], "iron")
    assert controller.apply_edits(rebuild=True) == text("ready_no_game")


def test_a_world_of_an_older_epoch_cannot_be_edited_and_the_refusal_says_why(
    tmp_path: Path,
) -> None:
    controller, _export = _world(tmp_path)
    controller.set_experimental(True)
    [world] = controller.worlds
    assert world.record is not None
    older = epoch.CUSTOM_WORDS - 1
    held = replace(world, record=replace(world.record, algorithm=older))
    assert controller.version_problem(held) is None
    assert controller.edits_problem(held) == text("custom.old_epoch", epoch=older, needed=65)


def test_a_new_seed_keeps_the_name_lists_and_drops_the_edits(tmp_path: Path) -> None:
    controller, _export = _world(tmp_path)
    _ = controller.set_name_list("provinces", "Norte")
    _ = controller.mark_locations(["rnw_loc_00001"], "iron")
    assert controller.apply_edits(rebuild=True) is None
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


def test_the_page_lets_go_of_the_edits_it_carries(tmp_path: Path) -> None:
    controller, _export = _world(tmp_path)
    _ = controller.mark_locations(["rnw_loc_00001"], "iron")
    assert controller.apply_edits(rebuild=True) is None
    _finish(controller)
    assert controller.edit_selected() is None
    assert controller.edits
    controller.clear_edits()
    assert not controller.edits
    assert controller.world_code().settings().custom.edits == 0
    controller.clear_edits()
    assert not controller.edits


def test_a_code_with_documents_the_library_holds_brings_them_back(tmp_path: Path) -> None:
    controller, _export = _world(tmp_path)
    _ = controller.set_name_list("areas", "Beru")
    _ = controller.mark_locations(["rnw_loc_00001"], "iron")
    assert controller.apply_edits(rebuild=True) is None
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


def test_the_export_refuses_edits_made_on_another_land() -> None:
    from rnw.eu5_nw_export import NewWorldExportError, require_customs  # noqa: PLC0415
    from rnw.layers import land_key  # noqa: PLC0415
    from rnw.settings import build_settings  # noqa: PLC0415

    plain = build_settings("continents")
    here = land_key(plain, 5)
    own = customs.edits({"rnw_loc_00001": "iron"}, {}, here)
    settings = build_settings("continents", {"custom": {"edits": own.id}})
    require_customs(settings, Customs(edits=own), 5)
    with pytest.raises(NewWorldExportError, match="different landmass"):
        require_customs(settings, Customs(edits=own), 6)
    moved = build_settings(
        "continents", {"custom": {"edits": own.id}, "new_world": {"land_permille": 300}}
    )
    with pytest.raises(NewWorldExportError, match="different landmass"):
        require_customs(moved, Customs(edits=own), 5)


def test_edits_are_left_out_of_the_code_when_the_land_settings_change_on_the_same_seed(
    tmp_path: Path,
) -> None:
    controller, _export = _world(tmp_path)
    _ = controller.mark_locations(["rnw_loc_00001"], "iron")
    assert controller.apply_edits(rebuild=True) is None
    _finish(controller)
    assert controller.edit_selected() is None
    assert controller.world_code().settings().custom.edits == controller.edits.id
    assert not controller.edits_left_out()
    # peoples and resources are not the land: the edits stay in the code
    controller.set_value("natives.population_permille", 2000)
    controller.set_value("resources.iron", 2000)
    assert controller.world_code().settings().custom.edits == controller.edits.id
    controller.set_value("new_world.land_permille", 300)
    assert controller.world_code().settings().custom.edits == 0
    assert controller.edits_left_out()
    assert controller.edits  # kept, so that putting the setting back brings them back
    controller.reset_value("new_world.land_permille")
    assert controller.world_code().settings().custom.edits == controller.edits.id
    assert not controller.edits_left_out()


def test_a_queued_code_without_the_ids_gets_no_documents(tmp_path: Path) -> None:
    export = FakeExport()
    controller = _controller(tmp_path, export)
    controller.install = False
    assert controller.enqueue() is None
    _ = controller.set_name_list("locations", "Alta")
    assert controller.enqueue() is None
    assert controller.start_queue() is None
    _finish(controller)
    first, second = export.customs
    assert first is not None
    assert second is not None
    assert not first
    assert second.names.of("locations") == ("Alta",)


def test_the_documents_of_a_world_are_read_once_while_nothing_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    controller, _export = _world(tmp_path)
    _ = controller.mark_locations(["rnw_loc_00001"], "iron")
    assert controller.apply_edits(rebuild=True) is None
    _finish(controller)
    world = controller.selected_world()
    assert world is not None
    reads: list[str] = []
    real = service.required_customs

    def counting(data: Path, found: library.World) -> Customs:
        reads.append(found.id)
        return real(data, found)

    monkeypatch.setattr(service, "required_customs", counting)
    for _ in range(5):
        assert controller.edits_problem(world) is None
        assert controller.edit_draft(world) is not None
    assert len(reads) <= 1
    folder = library.folder(controller.data, world)
    (folder / customs.EDITS_FILE).unlink()
    assert controller.edits_problem(world) == text("error.customs.gone")
    assert controller.edit_draft(world) is not None  # the draft the player is making stays


def test_each_world_keeps_its_own_unapplied_marks(tmp_path: Path) -> None:
    controller, _export = _world(tmp_path)
    [first] = controller.worlds
    _ = controller.mark_locations(["rnw_loc_00001"], "iron")
    assert controller.reroll_selected("peoples") is None
    _finish(controller)
    second = controller.selected_world()
    assert second is not None
    assert second.id != first.id
    assert controller.mark_locations(["rnw_loc_00002"], "tin") is None
    controller.select(first.id)
    draft = controller.edit_draft(first)
    assert draft is not None
    assert draft.materials == {"rnw_loc_00001": "iron"}
    controller.select(second.id)
    again = controller.edit_draft(second)
    assert again is not None
    assert again.materials == {"rnw_loc_00002": "tin"}


def _patchable(tmp_path: Path, *, place: str | None = None) -> tuple[Controller, library.World]:
    controller = _controller(tmp_path, PatchableExport(place))
    assert controller.start() is None
    _finish(controller)
    [world] = controller.worlds
    return controller, world


def test_marks_are_written_into_the_world_in_the_game_and_replace_it_there(tmp_path: Path) -> None:
    controller, parent = _patchable(tmp_path)
    profile = controller.profile
    assert profile is not None
    assert controller.mark_locations(["rnw_loc_1"], "iron") is None
    assert controller.edits_patch_problem(parent) is None
    assert controller.apply_edits() is None
    _finish(controller)
    version = controller.selected_world()
    assert version is not None
    assert version.id != parent.id
    assert (version.parent, version.part) == (parent.id, "edits")
    assert library.installed(profile.directory, version) is not None
    assert library.installed(profile.directory, parent) is None
    assert service.required_customs(controller.data, version).edits.materials == (
        ("rnw_loc_1", "iron"),
    )


def test_a_world_that_cannot_take_its_marks_by_patch_says_why_and_is_made_again_on_request(
    tmp_path: Path,
) -> None:
    export = FakeExport()
    controller, _export = _world(tmp_path, export)
    [world] = controller.worlds
    assert controller.mark_locations(["rnw_loc_00001"], "iron") is None
    reason = controller.edits_patch_problem(world)
    assert reason == text("error.patch.build")
    assert controller.apply_edits() == reason
    assert controller.apply_edits(rebuild=True) is None
    _finish(controller)
    assert len(export.customs) == 2


def test_a_rename_is_made_again_not_written_into_the_files(tmp_path: Path) -> None:
    controller, parent = _patchable(tmp_path)
    assert controller.rename_place("rnw_loc_1", "Alto") is None
    assert controller.edits_patch_problem(parent) == text("error.patch.names")
    assert controller.apply_edits() == text("error.patch.names")


def test_a_location_with_an_exceptional_place_cannot_be_marked(tmp_path: Path) -> None:
    controller, parent = _patchable(tmp_path, place="rnw_loc_2")
    assert controller.held_places(parent) == {"rnw_loc_2"}
    problem = controller.mark_locations(["rnw_loc_1", "rnw_loc_2"], "iron")
    assert problem is not None
    assert "rnw_loc_2" in problem
    draft = controller.edit_draft(parent)
    assert draft is not None
    assert not draft.changed
    assert controller.mark_locations(["rnw_loc_2"], None) is None
    assert controller.mark_locations(["rnw_loc_1"], "iron") is None
