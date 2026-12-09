"""The experimental features in the controller: the box, the epoch chosen, and what it makes."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, cast

from rnw import __version__, epoch, fantasy_shape
from rnw.app import library, preferences
from rnw.app.worldcode import decode, encode, new_code
from rnw.gui.bridge import Bridge
from rnw.gui.controller import Controller, Phase
from rnw.gui.text import text
from tests.test_controller import (
    _controller,  # pyright: ignore[reportPrivateUsage]
    _finish,  # pyright: ignore[reportPrivateUsage]
)

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

    from rnw.app.service import Exporter
    from rnw.customs import Customs
    from rnw.landmask import LandMask
    from rnw.progress import Progress
    from rnw.settings import Settings
    from rnw.worldname import Label

OLDER = epoch.CURRENT - 1


def _noting(fake_export: Exporter, asked: list[int]) -> Exporter:
    """The fake export, noting the epoch it is asked for and recording it as the real one does."""

    def export(  # noqa: PLR0913 - the export's own signature
        game_dir: Path,
        output: Path,
        *,
        seed: int,
        settings: object,
        accept_build: str | None = None,
        settings_file: str | None = None,
        replace: bool = False,
        check_memory: bool = True,
        progress: Progress | None = None,
        world_code: str | None = None,
        world_label: Label | None = None,
        land_mask: LandMask | None = None,
        regional_masks: Mapping[str, LandMask] | None = None,
        cache_dir: Path | None = None,
        customs: Customs | None = None,
    ) -> dict[str, object]:
        resolved = cast("Settings", settings)
        algorithm = resolved.algorithm
        asked.append(algorithm)
        report = fake_export(
            game_dir,
            output,
            seed=seed,
            settings=settings,
            accept_build=accept_build,
            settings_file=settings_file,
            replace=replace,
            check_memory=check_memory,
            progress=progress,
            world_code=world_code,
            world_label=world_label,
            land_mask=land_mask,
            regional_masks=regional_masks,
            cache_dir=cache_dir,
            customs=customs,
        )
        record = dict(cast("dict[str, object]", report["record"]))
        record["algorithm"] = algorithm
        record["settings"] = resolved.to_json_data()
        return {**report, "record": record}

    return export


def _older_world(tmp_path: Path, fake_export: Exporter) -> tuple[Controller, list[int]]:
    """A controller with experimental features on, holding one world made by the older epoch."""
    asked: list[int] = []
    controller = _controller(tmp_path, _noting(fake_export, asked))
    controller.set_experimental(True)
    assert controller.set_algorithm(OLDER) is None
    assert controller.start() is None
    _finish(controller)
    return controller, asked


def test_the_features_are_off_until_ticked_and_the_choice_is_remembered(
    tmp_path: Path, fake_export: Exporter
) -> None:
    controller = _controller(tmp_path, fake_export)
    assert not controller.preferences.experimental
    assert controller.algorithms() == (epoch.CURRENT,)
    assert controller.epoch_choices() == []
    refusal = controller.set_algorithm(OLDER)
    assert refusal is not None
    assert str(OLDER) in refusal
    assert controller.algorithm == epoch.CURRENT
    controller.set_experimental(True)
    assert preferences.load(controller.data).experimental
    assert controller.algorithms() == epoch.selectable()
    controller.set_experimental(False)
    assert not preferences.load(controller.data).experimental


def test_wasteland_slider_changes_units_for_america_and_regions(
    tmp_path: Path, fake_export: Exporter
) -> None:
    controller = _controller(tmp_path, fake_export)
    bridge = Bridge(controller)
    key = "new_world.wasteland_permille"
    controller.set_continent("africa", enabled=True)
    bridge.set_position({"key": key, "position": 1000})
    bridge.set_region_position({"region": "africa", "key": key, "position": 1000})
    assert controller.value(key) == 2000
    assert controller.region_settings("africa").new_world.wasteland_permille == 2000

    controller.set_experimental(True)
    assert controller.set_algorithm(epoch.ADAPTIVE_WASTELANDS - 1) is None
    assert controller.value(key) == 90
    assert controller.region_settings("africa").new_world.wasteland_permille == 90
    bridge.set_position({"key": key, "position": 1000})
    bridge.set_region_position({"region": "africa", "key": key, "position": 1000})
    assert controller.value(key) == 200
    assert controller.region_settings("africa").new_world.wasteland_permille == 200

    controller.set_experimental(False)
    assert controller.value(key) == 1000
    assert controller.region_settings("africa").new_world.wasteland_permille == 1000


def test_the_choices_list_every_selectable_epoch_newest_first_with_its_release(
    tmp_path: Path, fake_export: Exporter
) -> None:
    controller = _controller(tmp_path, fake_export)
    controller.set_experimental(True)
    choices = controller.epoch_choices()
    assert [number for number, _label in choices] == list(reversed(epoch.selectable()))
    labels = dict(choices)
    assert labels[epoch.CURRENT] == text(
        "epoch.choice.current", epoch=epoch.CURRENT, release=__version__
    )
    assert "release 1.2.1" in labels[62]
    assert "release 1.2.0" in labels[61]
    assert controller.set_algorithm(epoch.OLDEST_SELECTABLE - 1) is not None
    assert controller.set_algorithm(epoch.CURRENT + 1) is not None


def test_the_code_of_the_new_world_is_stamped_with_the_release_of_its_epoch(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """A code names the release that made its world, so a 1.2.1 generator makes the same one."""
    controller = _controller(tmp_path, fake_export)
    assert decode(controller.code).generator == __version__
    controller.set_experimental(True)
    assert controller.set_algorithm(62) is None
    assert decode(controller.code).generator == "1.2.1"
    assert epoch.epoch_of(decode(controller.code).generator) == 62
    assert controller.set_algorithm(epoch.CURRENT) is None
    assert decode(controller.code).generator == __version__


def test_unticking_the_features_makes_new_worlds_of_the_current_epoch_again(
    tmp_path: Path, fake_export: Exporter
) -> None:
    controller = _controller(tmp_path, fake_export)
    controller.set_experimental(True)
    assert controller.set_algorithm(OLDER) is None
    controller.set_experimental(False)
    assert controller.algorithm == epoch.CURRENT
    assert decode(controller.code).generator == __version__
    assert controller.epoch_choices() == []


def test_pasted_older_codes_use_that_epochs_location_defaults(tmp_path: Path) -> None:
    controller = Controller(data=tmp_path)
    key = "new_world.location_px"
    current = controller.default_value(key)
    controller.set_experimental(True)
    # The last epoch before the regional location defaults, whatever the current one is.
    before_regional = epoch.REGIONAL_LOCATION_DEFAULTS - 1
    old_code = replace(new_code("continents", 17), generator=epoch.stamp_of(before_regional))
    assert controller.use_code(encode(old_code)) is None
    assert controller.value(key) == old_code.settings().new_world.location_px == 53
    assert controller.quick_level("land") == "normal"

    override = replace(old_code, changes={"new_world": {"location_px": current}})
    assert controller.use_code(encode(override)) is None
    assert controller.value(key) == current
    assert controller.world_code().settings() == override.settings()
    controller.set_quick("land", "normal")
    assert controller.value(key) == 53
    assert controller.world_code().changes is None


def test_a_world_is_made_by_the_epoch_chosen_and_its_record_says_so(
    tmp_path: Path, fake_export: Exporter
) -> None:
    controller, asked = _older_world(tmp_path, fake_export)
    assert asked == [OLDER]
    [world] = controller.worlds
    assert world.record is not None
    assert world.record.algorithm == OLDER
    assert decode(world.code).generator == epoch.stamp_of(OLDER)
    assert controller.world_epoch(world) == OLDER


def test_a_world_of_an_older_epoch_has_its_versions_made_by_that_epoch(
    tmp_path: Path, fake_export: Exporter
) -> None:
    controller, asked = _older_world(tmp_path, fake_export)
    [world] = controller.worlds
    assert controller.version_problem(world) is None
    assert controller.reroll_selected("peoples") is None
    _finish(controller)
    assert asked == [OLDER, OLDER]
    version = next(item for item in controller.worlds if item.id != world.id)
    assert (version.parent, version.part) == (world.id, "peoples")
    assert decode(version.code).settings().rolls.peoples == 1
    assert decode(version.code).generator == epoch.stamp_of(OLDER)
    assert version.record is not None
    assert version.record.algorithm == OLDER


def test_editing_a_world_of_an_older_epoch_keeps_its_epoch_on_the_page(
    tmp_path: Path, fake_export: Exporter
) -> None:
    controller, _asked = _older_world(tmp_path, fake_export)
    controller.set_experimental(False)
    assert controller.edit_selected() is not None
    controller.set_experimental(True)
    assert controller.edit_selected() is None
    assert controller.algorithm == OLDER


def test_without_the_features_a_world_of_an_older_epoch_has_no_versions(
    tmp_path: Path, fake_export: Exporter
) -> None:
    controller, asked = _older_world(tmp_path, fake_export)
    [world] = controller.worlds
    controller.set_experimental(False)
    problem = controller.version_problem(world)
    assert problem is not None
    assert "not match the same land" in problem
    assert controller.reroll_selected("peoples") == problem
    assert asked == [OLDER]
    assert controller.phase is Phase.FINISHED


def test_a_code_of_an_older_epoch_is_followed_only_with_the_features(
    tmp_path: Path, fake_export: Exporter
) -> None:
    code = encode(replace(new_code("continents", 5), generator=epoch.stamp_of(OLDER)))
    controller = _controller(tmp_path, fake_export)
    assert controller.use_code(code) is None
    assert controller.algorithm == epoch.CURRENT
    assert epoch.stamp_of(OLDER) in controller.notice
    assert controller.notice != text("epoch.followed", release=epoch.stamp_of(OLDER), epoch=OLDER)
    controller.set_experimental(True)
    assert controller.use_code(code) is None
    assert controller.algorithm == OLDER
    assert controller.notice == text("epoch.followed", release=epoch.stamp_of(OLDER), epoch=OLDER)
    assert controller.code == code
    current = encode(new_code("continents", 6))
    assert controller.use_code(current) is None
    assert controller.algorithm == epoch.CURRENT


def test_a_world_waiting_in_the_queue_keeps_the_epoch_it_was_chosen_with(
    tmp_path: Path, fake_export: Exporter
) -> None:
    asked: list[int] = []
    controller = _controller(tmp_path, _noting(fake_export, asked))
    controller.install = False
    controller.set_experimental(True)
    _ = controller.set_seed("10")
    assert controller.set_algorithm(OLDER) is None
    assert controller.enqueue() is None
    _ = controller.set_seed("20")
    assert controller.set_algorithm(epoch.CURRENT) is None
    assert controller.enqueue() is None
    assert [job.algorithm for job in controller.queue] == [OLDER, epoch.CURRENT]
    assert controller.start_queue() is None
    _finish(controller)
    assert asked == [OLDER, epoch.CURRENT]
    by_seed = {world.seed: world for world in controller.worlds}
    assert by_seed[10].record is not None
    assert by_seed[10].record.algorithm == OLDER
    assert decode(by_seed[10].code).generator == epoch.stamp_of(OLDER)
    assert decode(by_seed[20].code).generator == __version__


def test_the_library_keeps_the_stamp_the_world_was_made_under(
    tmp_path: Path, fake_export: Exporter
) -> None:
    controller, _asked = _older_world(tmp_path, fake_export)
    [world] = controller.worlds
    stored = library.load(controller.data)
    assert [item.code for item in stored] == [world.code]
    assert epoch.epoch_of(decode(stored[0].code).generator) == OLDER


def test_an_epoch_before_the_fantasy_lands_takes_the_fantasy_world_type_and_shapes_away(
    tmp_path: Path, fake_export: Exporter
) -> None:
    if not fantasy_shape.offered():
        return
    controller = _controller(tmp_path, fake_export)
    controller.set_experimental(True)
    controller.set_preset("fantasy")
    controller.set_continent("africa", enabled=True)
    controller.set_region_preset("africa", "fantasy")
    assert (controller.preset, controller.region_settings("africa").preset) == ("fantasy",) * 2
    assert controller.set_algorithm(epoch.FANTASY_LANDS - 1) is None
    assert controller.preset == "continents"
    assert controller.region_settings("africa").preset == "continents"
    # Nor can it be chosen again in that epoch.
    controller.set_preset("fantasy")
    controller.set_region_preset("africa", "fantasy")
    assert controller.preset == "continents"
    assert controller.region_settings("africa").preset == "continents"
    assert decode(controller.code).settings().algorithm == epoch.FANTASY_LANDS - 1
