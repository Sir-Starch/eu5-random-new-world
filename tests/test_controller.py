"""The window's controller: choices, the library and the work, without a display."""

from __future__ import annotations

import json
import shutil
import threading
from dataclasses import replace
from typing import TYPE_CHECKING, final

import numpy as np

from rnw import __version__, epoch, fantasy_shape, worldname
from rnw.app import controls, install, library, preferences, service
from rnw.app.candidates import Candidate
from rnw.app.discovery import Environment, GameInstall, Profile
from rnw.app.library import Placement
from rnw.app.worldcode import WorldCode, decode, encode, new_code
from rnw.contract import CONTRACT_FILES
from rnw.eu5_lobby import SCRIPTED_GUI_FILE
from rnw.eu5_nw_export import LocationLimitError
from rnw.gui.controller import NEW, SEED_MAX, STRAY, Controller, Phase, Task
from rnw.gui.text import text
from rnw.record import Verdict
from rnw.settings import WORLD_TYPES, drawn_ids
from tests.fakes import made_by_older_generator

if TYPE_CHECKING:
    from collections.abc import Collection
    from pathlib import Path

    import pytest

    from rnw.app.service import Exporter
    from rnw.progress import Progress


def _controller(tmp_path: Path, export: Exporter) -> Controller:
    def generator(request: service.Request, progress: Progress | None = None) -> service.Result:
        return service.generate(request, progress, export)

    environment = Environment(system="linux", home=tmp_path / "home", variables={})
    controller = Controller(data=tmp_path / "data", environment=environment, generator=generator)
    (tmp_path / "game" / "game" / "in_game" / "map_data").mkdir(parents=True)
    controller.game = GameInstall(tmp_path / "game", None, "26043558")
    (tmp_path / "profile" / "mod").mkdir(parents=True)
    controller.profile = Profile(tmp_path / "profile", "linux", has_mods=True)
    return controller


def _finish(controller: Controller) -> None:
    controller.wait(10)
    assert controller.phase is Phase.FINISHED, controller.message


def test_build_notes_do_not_wait_for_or_repeat_a_background_comparison(
    tmp_path: Path, fake_export: Exporter, monkeypatch: pytest.MonkeyPatch
) -> None:
    controller = _controller(tmp_path, fake_export)
    controller.install = False
    assert controller.start() is None
    _finish(controller)
    [world] = controller.worlds
    assert controller.game is not None
    controller.game = replace(controller.game, build_id="new-build")
    started, release, changed = threading.Event(), threading.Event(), threading.Event()
    calls: list[int | None] = []

    def compare(
        _world: library.World, *, game: GameInstall, data: Path, workers: int | None = None
    ) -> bool:
        assert game is controller.game
        assert data == controller.data
        calls.append(workers)
        started.set()
        assert release.wait(10)
        return True

    monkeypatch.setattr(service, "compatible", compare)
    controller.subscribe(changed.set)
    try:
        assert "Checking changed game files" in controller.build_note(world)
        assert started.wait(10)
        assert "Checking changed game files" in controller.build_note(
            replace(world, id="another-world")
        )
        assert "Checking changed game files" in controller.build_note(world)
        assert calls == [1]
    finally:
        release.set()
    assert changed.wait(10)
    assert "works as-is" in controller.build_note(world)
    assert calls == [1]


def test_queued_worlds_keep_their_own_settings_and_run_in_order(
    tmp_path: Path,
    fake_export: Exporter,
) -> None:
    controller = _controller(tmp_path, fake_export)
    controller.install = False
    _ = controller.set_seed("10")
    assert controller.enqueue() is None
    _ = controller.set_seed("20")
    controller.set_value("natives.empire_permille", 800)
    assert controller.enqueue() is None
    assert controller.start_queue() is None
    _finish(controller)
    assert controller.queue_done == 2
    assert controller.queue == []
    assert {world.seed for world in controller.worlds} == {10, 20}
    second = next(world for world in controller.worlds if world.seed == 20)
    assert decode(second.code).settings().natives.empire_permille == 800


def test_completed_world_is_published_while_the_next_queued_world_is_running(
    tmp_path: Path, fake_export: Exporter
) -> None:
    controller = _controller(tmp_path, fake_export)
    gate = _Gate(controller, 20)
    published = threading.Event()

    def observe() -> None:
        if controller.busy and any(world.seed == 10 for world in controller.worlds):
            published.set()

    controller.subscribe(observe)
    for seed in (10, 20):
        _ = controller.set_seed(str(seed))
        assert controller.enqueue() is None
    assert controller.start_queue() is None
    try:
        assert gate.started.wait(10)
        assert controller.phase is Phase.RUNNING
        assert published.is_set()
        [world] = controller.worlds
        assert world.seed == 10
        assert (tmp_path / "profile" / "mod" / world.folder).is_dir()
        assert controller.selection == NEW
        assert controller.queue_done == 1
        assert [(job.code.seed, running) for job, running, _ in controller.queue_entries()] == [
            (20, True)
        ]
    finally:
        gate.release.set()
        controller.wait(10)
    assert controller.phase is Phase.FINISHED
    assert {world.seed for world in controller.worlds} == {10, 20}


def _failing(controller: Controller, *seeds: int) -> None:
    """Make the generator fail for the worlds of these seeds."""
    original = controller.generator

    def generate(request: service.Request, progress: Progress | None = None) -> service.Result:
        if request.code.seed in seeds:
            message = f"world {request.code.seed} failed"
            raise OSError(message)
        return original(request, progress)

    controller.generator = generate


def test_a_failed_world_stays_in_the_queue_with_its_error_and_the_next_one_starts(
    tmp_path: Path,
    fake_export: Exporter,
) -> None:
    controller = _controller(tmp_path, fake_export)
    original = controller.generator
    _failing(controller, 20)
    controller.install = False
    for seed in (10, 20, 30):
        _ = controller.set_seed(str(seed))
        assert controller.enqueue() is None
    assert controller.start_queue() is None
    _finish(controller)
    # The world after the failure was made; the failed one is the only one left, with its error.
    assert controller.queue_done == 2
    assert {world.seed for world in controller.worlds} == {10, 30}
    [(job, running, error)] = controller.queue_entries()
    assert (job.code.seed, running) == (20, False)
    assert "world 20 failed" in error
    assert controller.queue_failed == 1
    assert "1 failed" in controller.finished_line()
    # Run queue tries the failed world again, and the error goes when it is made.
    controller.generator = original
    assert controller.start_queue() is None
    _finish(controller)
    assert {world.seed for world in controller.worlds} == {10, 20, 30}
    assert controller.queue == []
    assert controller.queue_errors == {}
    assert controller.result is not None
    assert controller.finished_line() == text("finished", seconds=round(controller.result.seconds))


def test_a_queue_in_which_no_world_could_be_made_fails_with_the_last_error(
    tmp_path: Path,
    fake_export: Exporter,
) -> None:
    controller = _controller(tmp_path, fake_export)
    _failing(controller, 10, 20)
    controller.install = False
    for seed in (10, 20):
        _ = controller.set_seed(str(seed))
        assert controller.enqueue() is None
    assert controller.start_queue() is None
    controller.wait(10)
    assert controller.phase is Phase.FAILED
    assert controller.message.startswith(text("queue_all_failed", count=2, message="").strip())
    assert "world 20 failed" in controller.message
    assert controller.worlds == []
    assert [job.code.seed for job in controller.queue] == [10, 20]
    assert controller.queue_failed == 2
    # A single failed world says its own words, not a count.
    controller.dequeue(encode(new_code(controller.preset, 10)))
    assert controller.start_queue() is None
    controller.wait(10)
    assert controller.phase is Phase.FAILED
    assert "world 20 failed" in controller.message
    assert "None of" not in controller.message


def test_cancelling_after_a_failed_world_still_stops_the_queue(
    tmp_path: Path,
    fake_export: Exporter,
) -> None:
    controller = _controller(tmp_path, fake_export)
    controller.install = False
    _failing(controller, 10)
    gate = _Gate(controller, 20)
    for seed in (10, 20, 30):
        _ = controller.set_seed(str(seed))
        assert controller.enqueue() is None
    assert controller.start_queue() is None
    assert gate.started.wait(10)
    try:
        controller.cancel()
    finally:
        gate.release.set()
    controller.wait(10)
    assert controller.phase is Phase.CANCELLED
    # The failed world keeps its error; the cancelled one and the one after it simply wait.
    assert [job.code.seed for job in controller.queue] == [10, 20, 30]
    assert controller.queue_failed == 1
    assert list(controller.queue_errors) == [encode(new_code(controller.preset, 10))]
    assert 30 not in {world.seed for world in controller.worlds}


def test_a_failed_world_can_be_removed_and_clearing_the_queue_forgets_the_failures(
    tmp_path: Path,
    fake_export: Exporter,
) -> None:
    controller = _controller(tmp_path, fake_export)
    controller.install = False
    _failing(controller, 10, 20)
    for seed in (10, 20, 30):
        _ = controller.set_seed(str(seed))
        assert controller.enqueue() is None
    assert controller.start_queue() is None
    _finish(controller)
    assert [job.code.seed for job in controller.queue] == [10, 20]
    assert controller.queue_failed == 2
    # The failed world is in the queue still, so it is not queued twice.
    _ = controller.set_seed("10")
    assert controller.enqueue() == text("queue_duplicate")
    controller.dequeue(encode(new_code(controller.preset, 10)))
    assert [job.code.seed for job in controller.queue] == [20]
    assert controller.queue_failed == 1
    controller.clear_queue()
    assert controller.queue == []
    assert controller.queue_errors == {}


@final
class _Gate:
    """A generator that holds the world of one seed until the test lets it go."""

    def __init__(self, controller: Controller, seed: int) -> None:
        self.original = controller.generator
        self.seed = seed
        self.started = threading.Event()
        self.release = threading.Event()
        controller.generator = self

    def __call__(
        self, request: service.Request, progress: Progress | None = None
    ) -> service.Result:
        if request.code.seed == self.seed:
            self.started.set()
            assert self.release.wait(10)
        return self.original(request, progress)


def test_the_next_world_can_be_prepared_and_queued_while_one_is_made(
    tmp_path: Path,
    fake_export: Exporter,
) -> None:
    controller = _controller(tmp_path, fake_export)
    controller.install = False
    gate = _Gate(controller, 10)
    _ = controller.set_seed("10")
    assert controller.start() is None
    assert gate.started.wait(10)
    try:
        assert controller.busy
        assert controller.can_prepare
        assert controller.problem() == text("ready_busy")
        _ = controller.set_seed("20")
        controller.set_value("natives.empire_permille", 800)
        assert controller.enqueue() is None
        assert controller.queue_follows
        # The same world twice, and the one being made, are refused rather than made again.
        assert controller.enqueue() == text("queue_duplicate")
        controller.reset_values()
        _ = controller.set_seed("10")
        assert controller.enqueue() == text("queue_duplicate")
        _ = controller.set_seed("30")
        assert controller.enqueue() is None
    finally:
        gate.release.set()
    controller.wait(10)
    assert controller.phase is Phase.FINISHED, controller.message
    assert controller.task is Task.QUEUE
    assert controller.queue == []
    assert {world.seed for world in controller.worlds} == {10, 20, 30}
    second = next(world for world in controller.worlds if world.seed == 20)
    assert decode(second.code).settings().natives.empire_permille == 800
    # The player was preparing another world: the page does not jump to a finished one.
    assert controller.selection == NEW


def test_a_finished_world_opens_when_the_player_did_not_prepare_another(
    tmp_path: Path,
    fake_export: Exporter,
) -> None:
    controller = _controller(tmp_path, fake_export)
    controller.install = False
    assert controller.start() is None
    _finish(controller)
    [world] = controller.worlds
    assert controller.selection == world.id


def test_worlds_added_to_a_running_queue_are_made_in_the_same_run(
    tmp_path: Path,
    fake_export: Exporter,
) -> None:
    controller = _controller(tmp_path, fake_export)
    controller.install = False
    gate = _Gate(controller, 10)
    _ = controller.set_seed("10")
    assert controller.enqueue() is None
    assert controller.start_queue() is None
    assert gate.started.wait(10)
    try:
        _ = controller.set_seed("20")
        assert controller.enqueue() is None
        _ = controller.set_seed("30")
        assert controller.enqueue() is None
        controller.dequeue(encode(new_code(controller.preset, 30)))
        assert [job.code.seed for job in controller.queue] == [10, 20]
    finally:
        gate.release.set()
    _finish(controller)
    assert controller.queue_done == 2
    assert {world.seed for world in controller.worlds} == {10, 20}


def test_clearing_a_running_queue_keeps_the_world_being_made(
    tmp_path: Path,
    fake_export: Exporter,
) -> None:
    controller = _controller(tmp_path, fake_export)
    controller.install = False
    gate = _Gate(controller, 10)
    for seed in (10, 20, 30):
        _ = controller.set_seed(str(seed))
        assert controller.enqueue() is None
    assert controller.start_queue() is None
    assert gate.started.wait(10)
    try:
        controller.clear_queue()
        assert [job.code.seed for job in controller.queue] == [10]
        # The one being made cannot be taken out either.
        controller.dequeue(encode(new_code(controller.preset, 10)))
        assert [job.code.seed for job in controller.queue] == [10]
    finally:
        gate.release.set()
    _finish(controller)
    assert controller.queue == []
    assert {world.seed for world in controller.worlds} == {10}


def test_a_failed_world_does_not_stop_the_queue_that_followed_a_world(
    tmp_path: Path,
    fake_export: Exporter,
) -> None:
    controller = _controller(tmp_path, fake_export)
    controller.install = False
    _failing(controller, 20)
    gate = _Gate(controller, 10)
    _ = controller.set_seed("10")
    assert controller.start() is None
    assert gate.started.wait(10)
    for seed in (20, 30):
        _ = controller.set_seed(str(seed))
        assert controller.enqueue() is None
    gate.release.set()
    controller.wait(10)
    assert controller.phase is Phase.FINISHED, controller.message
    assert controller.task is Task.QUEUE
    assert not controller.queue_follows
    assert {world.seed for world in controller.worlds} == {10, 30}
    assert [job.code.seed for job in controller.queue] == [20]
    assert controller.queue_failed == 1


def test_a_failed_first_world_leaves_the_queue_behind_it_waiting(
    tmp_path: Path,
    fake_export: Exporter,
) -> None:
    controller = _controller(tmp_path, fake_export)
    controller.install = False
    _failing(controller, 10)
    gate = _Gate(controller, 10)
    _ = controller.set_seed("10")
    assert controller.start() is None
    assert gate.started.wait(10)
    _ = controller.set_seed("20")
    assert controller.enqueue() is None
    gate.release.set()
    controller.wait(10)
    # A world made with Generate is not in the queue: it shows its own failure with Retry, and
    # what was queued behind it waits for Run queue.
    assert controller.phase is Phase.FAILED
    assert controller.task is Task.GENERATE
    assert "world 10 failed" in controller.message
    assert not controller.queue_follows
    assert [job.code.seed for job in controller.queue] == [20]
    assert controller.queue_failed == 0
    assert controller.worlds == []


def test_a_world_cannot_be_queued_while_the_thread_does_other_work(
    tmp_path: Path,
    fake_export: Exporter,
) -> None:
    controller = _controller(tmp_path, fake_export)
    controller.phase, controller.task = Phase.RUNNING, Task.REROLL
    assert not controller.can_prepare
    assert controller.enqueue() == text("ready_busy")
    assert controller.queue == []


def test_sketched_continents_are_queued_with_the_settings_they_were_sketched_with(
    tmp_path: Path,
    fake_export: Exporter,
) -> None:
    controller = _controller(tmp_path, fake_export)
    controller.install = False
    controller.set_value("natives.empire_permille", 800)
    picture = np.zeros((2, 2, 3), dtype=np.uint8)
    controller.candidates = [Candidate(seed, picture, 300) for seed in (5, 6, 7)]
    controller.candidate_code = controller.world_code()
    controller.set_value("natives.empire_permille", 100)
    assert controller.enqueue_candidate(0) is None
    assert controller.enqueue_candidate(2) is None
    assert controller.enqueue_candidate(0) == text("queue_duplicate")
    assert controller.enqueue_candidate(9) is None
    assert [job.code.seed for job in controller.queue] == [5, 7]
    assert all(job.code.settings().natives.empire_permille == 800 for job in controller.queue)
    assert controller.start_queue() is None
    _finish(controller)
    assert {world.seed for world in controller.worlds} == {5, 7}


def test_sketches_show_as_they_are_ready_and_a_cancel_keeps_the_ready_ones(
    tmp_path: Path,
    fake_export: Exporter,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from rnw.app import candidates  # noqa: PLC0415 - this test alone
    from rnw.progress import checkpoint  # noqa: PLC0415 - this test alone

    controller = _controller(tmp_path, fake_export)
    controller.install = False
    picture = np.zeros((2, 2, 3), dtype=np.uint8)
    first_ready, release = threading.Event(), threading.Event()

    def sketch(
        _game: Path,
        _settings: object,
        seeds: list[int],
        *,
        ready: candidates.Ready,
        watch: candidates.Watch,
        **_rest: object,
    ) -> list[Candidate]:
        watch(candidates.Moved(0, seeds[0], 0.5))
        ready(Candidate(seeds[0], picture, 300))
        watch(candidates.Moved(1, seeds[1], 0.4, picture))
        first_ready.set()
        assert release.wait(10)
        checkpoint()
        return []

    def roll(count: int) -> list[int]:
        return [5, 6, 7, 8][:count]

    monkeypatch.setattr(candidates, "roll", roll)
    monkeypatch.setattr(candidates, "sketch", sketch)
    assert controller.sketch_candidates(3) is None
    assert first_ready.wait(10)
    sketching = controller.sketching
    assert sketching is not None
    assert sketching.pending() == [6, 7]
    assert [found.seed for found in controller.candidates] == [5]
    # One sketch finished, one at 0.4 and one not begun: the bar is the mean.
    assert controller.fraction == (1 + 0.4 + 0) / 3
    assert sketching.pictures[6][0] == 1
    # A finished sketch can be taken at once, while the others are still being made.
    assert controller.enqueue_candidate(0) is None
    assert [job.code.seed for job in controller.queue] == [5]
    controller.choose_candidate(0)
    assert controller.seed == 5
    controller.cancel()
    release.set()
    controller.wait(10)
    assert controller.phase is Phase.CANCELLED
    assert controller.sketching is None
    assert [found.seed for found in controller.candidates] == [5]


def test_undo_restores_the_previous_roll_in_the_game_without_forgetting_either_world(
    tmp_path: Path,
    fake_export: Exporter,
) -> None:
    controller = _controller(tmp_path, fake_export)
    assert controller.start() is None
    _finish(controller)
    original = controller.selected_world()
    assert original is not None
    assert controller.reroll_selected("peoples") is None
    _finish(controller)
    variant = controller.selected_world()
    assert variant is not None
    assert variant.parent == original.id
    assert controller.undo_selected() is None
    _finish(controller)
    restored = controller.selected_world()
    assert restored is not None
    assert restored.id == original.id
    assert controller.placement(restored) is Placement.IN_GAME
    assert controller.placement(variant) is not Placement.IN_GAME
    assert {item.id for item in controller.worlds} == {original.id, variant.id}


def test_choices_are_validated_and_a_type_resets_its_values(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """Seeds, codes and values are checked; choosing a type gives back its own values."""
    controller = _controller(tmp_path, fake_export)
    assert controller.set_seed("12345") is None
    assert controller.seed == 12345
    for bad in ("-1", "x", str(SEED_MAX + 1)):
        assert controller.set_seed(bad) is not None
    assert controller.seed == 12345
    controller.set_value("new_world.land_permille", 5)
    assert controller.value("new_world.land_permille") == 150
    controller.set_value("natives.state_spread_permille", 300)
    assert set(controller.changes) == {"new_world.land_permille", "natives.state_spread_permille"}
    code = controller.code
    controller.set_preset("islands")
    assert controller.changes == {}
    assert controller.value("new_world.land_permille") == 153
    assert controller.use_code(code) is None
    assert controller.preset == "continents"
    assert controller.value("natives.state_spread_permille") == 300
    other = encode(WorldCode("continents", 5, "0.1.0"))
    assert controller.use_code(other) is None
    assert "0.1.0" in controller.notice
    wild = encode(new_code("continents", 5, {"new_world": {"land_permille": 800}}))
    assert controller.use_code(wild) is not None
    controller.reset_values()
    # Reset all gives back the Advanced tab's values; the World tab's choices stay.
    assert controller.changed_values() == {"america": 0}
    assert controller.changes == {"new_world.expand_oceans": 0}


def test_a_quick_answer_sets_the_controls_and_travels_in_the_code(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """Choosing an answer changes its controls; the world code carries it and brings it back."""
    controller = _controller(tmp_path, fake_export)
    assert controller.quick_level("land") == "normal"
    assert controller.quick_level("empires") == "seldom"
    assert controller.changes == {}
    controller.set_quick("empires", "often")
    controller.set_quick("land", "much")
    controller.set_quick("wealth", "rich")
    assert controller.quick_level("empires") == "often"
    assert controller.value("natives.empire_permille") == 800
    assert controller.value("new_world.land_permille") > 400
    assert controller.value("new_world.location_px") > 46
    code = controller.code
    controller.set_preset("islands")
    assert controller.quick_level("empires") == "seldom"
    assert controller.use_code(code) is None
    assert controller.preset == "continents"
    assert [controller.quick_level(n) for n in ("empires", "land", "wealth")] == [
        "often",
        "much",
        "rich",
    ]
    controller.set_quick("empires", "seldom")
    controller.set_quick("land", "normal")
    controller.set_quick("wealth", "normal")
    assert controller.changes == {}
    controller.set_value("natives.empire_permille", 333)
    assert controller.quick_level("empires") is None


def test_a_continents_quick_answer_sets_its_own_controls_and_travels_in_the_code(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """Africa and Oceania answer the same questions as America, from their own values: the
    answer is read back, leaves America alone, travels in the code and is no change once the
    continent holds its own values again (the code is the plain switch's)."""
    controller = _controller(tmp_path, fake_export)
    controller.set_continent("africa", enabled=True)
    controller.set_continent("oceania", enabled=True)
    plain = controller.code
    # Oceania's own state share (24) is "normal", not America's floor.
    for region in ("africa", "oceania"):
        for name in ("land", "peoples", "states", "wealth"):
            assert controller.region_quick_level(region, name) == "normal", (region, name)
    controller.set_region_quick("africa", "turbulence", "calm")
    controller.set_region_quick("africa", "land", "much")
    controller.set_region_quick("oceania", "states", "many")
    controller.set_region_quick("oceania", "wealth", "rich")
    africa, oceania = controller.region_settings("africa"), controller.region_settings("oceania")
    defaults = controller.region_settings("africa", defaults=True)
    assert africa.natives.turbulence_permille == 200
    assert africa.new_world.land_permille > defaults.new_world.land_permille
    assert africa.new_world.location_px > defaults.new_world.location_px
    assert oceania.natives.state_share_permille == 96
    assert oceania.new_world.precious_permille == 2000
    assert controller.region_quick_level("africa", "turbulence") == "calm"
    assert controller.region_quick_level("oceania", "states") == "many"
    assert controller.region_quick_level("oceania", "turbulence") == "varied"
    # America keeps its own answers.
    assert controller.changes == {}
    assert controller.quick_level("land") == "normal"
    code = controller.code
    controller.set_continent("oceania", enabled=False)
    controller.set_continent("africa", enabled=False)
    assert controller.use_code(code) is None
    assert controller.region_quick_level("africa", "land") == "much"
    assert controller.region_quick_level("oceania", "wealth") == "rich"
    for region, name, level in (
        ("africa", "turbulence", "varied"),
        ("africa", "land", "normal"),
        ("oceania", "states", "normal"),
        ("oceania", "wealth", "normal"),
    ):
        controller.set_region_quick(region, name, level)
    assert controller.code == plain
    controller.set_region_value("africa", "natives.empire_permille", 333)
    assert controller.region_quick_level("africa", "empires") is None
    before = controller.code
    controller.set_region_quick("africa", "nothing", "few")
    controller.set_region_quick("africa", "peoples", "enormous")
    controller.set_region_quick("america", "peoples", "few")
    assert controller.code == before


def test_a_quick_answer_of_a_continent_that_is_off_changes_nothing(
    tmp_path: Path, fake_export: Exporter
) -> None:
    controller = _controller(tmp_path, fake_export)
    before = controller.code
    controller.set_region_quick("africa", "land", "much")
    assert controller.code == before
    assert not controller.continent_selection()["africa"]


def test_generate_is_refused_beyond_the_location_budget(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """Much land in small locations would exceed the engine's limit, so it cannot start."""
    controller = _controller(tmp_path, fake_export)
    assert controller.problem() is None
    controller.set_preset("supercontinent")
    controller.set_value("new_world.land_permille", 600)
    controller.set_value("new_world.location_px", 40)
    assert controller.estimated_locations() > controls.LOCATION_BUDGET
    problem = controller.problem()
    assert problem is not None
    assert "locations" in problem
    assert controller.start() == problem


def test_a_world_is_made_selected_hidden_and_managed(tmp_path: Path, fake_export: Exporter) -> None:
    """The new world is selected with its New World hidden; removing, adding and deleting work."""
    controller = _controller(tmp_path, fake_export)
    changes: list[int] = []
    controller.subscribe(lambda: changes.append(1))
    assert controller.start() is None
    _finish(controller)
    [world] = controller.worlds
    assert controller.selection == world.id
    assert controller.picture(world) == library.picture(controller.data, world, revealed=False)
    assert controller.placement(world) is Placement.IN_GAME
    assert controller.remove_selected() is None
    _finish(controller)
    assert controller.placement(world) is Placement.CODE_ONLY
    assert controller.add_selected() is None
    _finish(controller)
    assert controller.placement(world) is Placement.IN_GAME
    assert controller.rename(world, "Vinland") is None
    assert controller.name(controller.worlds[0]) == "Vinland"
    assert controller.delete_selected() is None
    _finish(controller)
    assert controller.worlds == []
    assert controller.selection == NEW
    assert changes


def test_batch_removal_handles_installed_kept_and_stray_without_the_game(
    tmp_path: Path, fake_export: Exporter
) -> None:
    controller = _controller(tmp_path, fake_export)
    for seed, installed in ((11, True), (22, True), (33, False)):
        controller.install = installed
        _ = controller.set_seed(str(seed))
        assert controller.start() is None
        _finish(controller)
    stray = tmp_path / "profile/mod/rnw_exp_older"
    (stray / ".metadata").mkdir(parents=True)
    _ = (stray / ".metadata/metadata.json").write_text("{}", encoding="utf-8")
    (stray / "in_game/map_data").mkdir(parents=True)
    unrelated = tmp_path / "profile/mod/another_mod/keep.txt"
    unrelated.parent.mkdir()
    _ = unrelated.write_text("untouched", encoding="utf-8")
    controller.refresh_library()
    worlds = tuple(controller.worlds)
    selected = (NEW, *(world.id for world in worlds), f"{STRAY}{stray.name}", worlds[0].id)
    controller.game = None
    assert len(controller.removable_entries(selected)) == 3
    assert controller.remove_entries(selected) is None
    _finish(controller)
    assert len(controller.worlds) == 3
    assert not controller.strays
    assert not stray.exists()
    assert unrelated.read_text(encoding="utf-8") == "untouched"
    for world in worlds:
        assert controller.placement(world) is (
            Placement.KEPT if world.seed == 33 else Placement.CODE_ONLY
        )
        assert library.folder(controller.data, world).is_dir()
    runs = controller.runs
    assert controller.remove_entries(selected) is None
    assert controller.runs == runs


def test_batch_delete_stops_on_error_and_keeps_unprocessed_records(
    tmp_path: Path, fake_export: Exporter, monkeypatch: pytest.MonkeyPatch
) -> None:
    controller = _controller(tmp_path, fake_export)
    for seed in (11, 22, 33):
        _ = controller.set_seed(str(seed))
        assert controller.start() is None
        _finish(controller)
    first, second, third = controller.worlds
    original = shutil.rmtree

    def remove_tree(path: Path, *, ignore_errors: bool = False) -> None:
        if path == library.folder(controller.data, second):
            if ignore_errors:
                return
            message = "permission denied"
            raise PermissionError(message)
        original(path, ignore_errors=ignore_errors)

    monkeypatch.setattr(shutil, "rmtree", remove_tree)
    controller.game = None
    assert controller.delete_entries(tuple(world.id for world in controller.worlds)) is None
    controller.wait(10)
    assert controller.phase is Phase.FAILED
    assert controller.name(second) in controller.message
    assert "after 1 worlds" in controller.message
    assert "permission denied" in controller.message
    assert {world.id for world in controller.worlds} == {second.id, third.id}
    assert controller.placement(third) is Placement.IN_GAME
    assert not library.folder(controller.data, first).exists()


def test_library_deletion_needs_neither_game_nor_profile_and_refuses_busy_work(
    tmp_path: Path, fake_export: Exporter
) -> None:
    controller = _controller(tmp_path, fake_export)
    controller.install = False
    assert controller.start() is None
    _finish(controller)
    [world] = controller.worlds
    controller.game = controller.profile = None
    controller.phase = Phase.RUNNING
    assert controller.delete_entries((world.id,)) is not None
    assert controller.remove_entries((world.id,)) is not None
    controller.phase = Phase.IDLE
    assert controller.remove_entries((world.id,)) is not None
    assert controller.delete_entries((NEW, world.id, world.id, "unknown")) is None
    _finish(controller)
    assert not controller.worlds


def test_finished_is_published_only_after_the_new_world_is_in_the_library(
    tmp_path: Path, fake_export: Exporter, monkeypatch: pytest.MonkeyPatch
) -> None:
    controller = _controller(tmp_path, fake_export)
    refreshing, release = threading.Event(), threading.Event()
    refresh = controller.refresh_library

    def paused_refresh() -> None:
        refreshing.set()
        assert release.wait(10)
        refresh()

    monkeypatch.setattr(controller, "refresh_library", paused_refresh)
    assert controller.start() is None
    try:
        assert refreshing.wait(10)
        assert controller.phase is Phase.RUNNING
        assert controller.selected_world() is None
    finally:
        release.set()
        controller.wait(10)
    assert controller.phase is Phase.FINISHED
    assert controller.selected_world() is not None


def test_like_this_takes_type_and_values_with_a_new_seed(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """'New world with these settings' fills the form from a world and picks a fresh seed."""
    controller = _controller(tmp_path, fake_export)
    controller.set_preset("archipelago")
    controller.set_value("natives.population_permille", 2000)
    _ = controller.start()
    _finish(controller)
    [world] = controller.worlds
    controller.set_preset("continents")
    controller.like(world)
    assert (controller.preset, controller.selection) == ("archipelago", NEW)
    assert controller.value("natives.population_permille") == 2000
    assert controller.seed != world.seed
    assert controller.changed_count(world) == 1


def test_cancel_stops_the_work_and_says_so(tmp_path: Path, fake_export: Exporter) -> None:
    """A cancel while the generator runs ends in CANCELLED, with nothing recorded."""
    started = threading.Event()

    def hang(request: service.Request, progress: Progress | None = None) -> service.Result:
        del request
        assert progress is not None
        started.set()
        while True:
            progress.checkpoint()
            _ = threading.Event().wait(0.005)

    controller = _controller(tmp_path, fake_export)
    controller.generator = hang
    assert controller.start() is None
    assert started.wait(5)
    assert controller.task is Task.GENERATE
    controller.cancel()
    controller.wait(10)
    assert controller.phase is Phase.CANCELLED
    assert controller.worlds == []


def test_a_failure_is_explained_and_logged(tmp_path: Path, fake_export: Exporter) -> None:
    """The message reaches the window and the traceback a file in the data folder."""

    def broken(request: service.Request, progress: Progress | None = None) -> service.Result:
        del request, progress
        message = "the map is gone"
        raise RuntimeError(message)

    controller = _controller(tmp_path, fake_export)
    controller.generator = broken
    _ = controller.start()
    controller.wait(10)
    assert controller.phase is Phase.FAILED
    assert "Unexpected error" in controller.message
    assert "the map is gone" in controller.message
    assert "RuntimeError" in (controller.data / "last-error.log").read_text(encoding="utf-8")


def test_generation_explains_the_location_limit(tmp_path: Path, fake_export: Exporter) -> None:
    def broken(request: service.Request, progress: Progress | None = None) -> service.Result:
        del request, progress
        raise LocationLimitError(32264, 32000)

    controller = _controller(tmp_path, fake_export)
    controller.generator = broken
    _ = controller.start()
    controller.wait(10)
    assert controller.phase is Phase.FAILED
    assert "32,264" in controller.message
    assert "32,000" in controller.message
    assert "Advanced" in controller.message


def test_generation_explains_an_unknown_game_build(tmp_path: Path, fake_export: Exporter) -> None:
    controller = _controller(tmp_path, fake_export)
    assert controller.game is not None
    for relative in CONTRACT_FILES:
        source = controller.game.directory / relative
        source.parent.mkdir(parents=True, exist_ok=True)
        _ = source.write_text(relative, encoding="utf-8")
    controller.generator = service.generate

    assert controller.start() is None
    controller.wait(10)

    assert controller.phase is Phase.FAILED
    assert controller.message == text("generation_unsupported_build")
    trace = (controller.data / "last-error.log").read_text(encoding="utf-8")
    assert "UnsupportedBuildError: Unsupported map-contract fingerprint" in trace
    assert "TypeError" not in trace
    assert not controller.worlds


def test_a_version_that_fails_is_told_in_the_generators_words_and_keeps_its_trace(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """W2: the explanations of a failed world were given to *Generate* alone; a version showed
    the bare message, without the lead, and a file error without its advice."""
    controller = _made(tmp_path, fake_export)

    def unexpected(request: service.Request, progress: Progress | None = None) -> service.Result:
        del request, progress
        message = "the peoples broke"
        raise RuntimeError(message)

    def too_many(request: service.Request, progress: Progress | None = None) -> service.Result:
        del request, progress
        raise LocationLimitError(32264, 32000)

    def unwritable(request: service.Request, progress: Progress | None = None) -> service.Result:
        del request, progress
        message = "No space left on device"
        raise OSError(message)

    for part, broken, expected in (
        ("peoples", unexpected, text("generation_unexpected_error", detail="the peoples broke")),
        ("resources", too_many, text("generation_location_limit", count="32,264", limit="32,000")),
        ("peoples", unwritable, text("generation_file_error", detail="No space left on device")),
    ):
        controller.generator = broken
        assert controller.reroll_selected(part) is None
        controller.wait(10)
        assert controller.task is Task.REROLL
        assert controller.phase is Phase.FAILED
        assert controller.message == expected
        assert "Traceback" in (controller.data / "last-error.log").read_text(encoding="utf-8")
    assert len(controller.worlds) == 1, "a failed version leaves the world as it was"
    assert len(install.installed_mods(tmp_path / "profile")) == 1


def test_a_fault_outside_any_task_is_kept_for_the_report(
    tmp_path: Path, fake_export: Exporter
) -> None:
    controller = _controller(tmp_path, fake_export)
    nothing: dict[str, int] = {}
    try:
        _ = nothing["no way to draw it"]
    except KeyError as error:
        controller.record_fault(error, "the window's state could not be drawn")
    log = (tmp_path / "data" / "generator.log").read_text(encoding="utf-8")
    assert "the window's state could not be drawn: 'no way to draw it'" in log
    assert "Traceback" in log
    assert "KeyError" in (tmp_path / "data" / "last-error.log").read_text(encoding="utf-8")


def test_retry_avoids_both_the_failed_and_the_current_seed(
    tmp_path: Path, fake_export: Exporter, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(request: service.Request, progress: Progress | None = None) -> service.Result:
        del request, progress
        message = "failure"
        raise RuntimeError(message)

    controller = _controller(tmp_path, fake_export)
    controller.generator = broken
    assert controller.set_seed("17") is None
    assert controller.start() is None
    controller.wait(10)
    assert controller.phase is Phase.FAILED
    assert controller.set_seed("18") is None
    monkeypatch.setattr("rnw.gui.controller.random_seed", lambda: 17)
    assert controller.retry_new_seed() is None
    controller.wait(10)
    assert controller.seed == 19


def test_strays_are_listed_and_can_be_removed(tmp_path: Path, fake_export: Exporter) -> None:
    """A world of an earlier version in the game shows as a stray and can be taken out."""
    controller = _controller(tmp_path, fake_export)
    stray = tmp_path / "profile" / "mod" / "rnw_exp_new_world"
    (stray / ".metadata").mkdir(parents=True)
    _ = (stray / ".metadata/metadata.json").write_text("{}", encoding="utf-8")
    (stray / "in_game" / "map_data").mkdir(parents=True)
    controller.refresh_library()
    assert controller.strays == [stray]
    controller.select(f"{STRAY}rnw_exp_new_world")
    assert controller.selected_stray() == stray
    assert controller.remove_selected() is None
    controller.wait(10)
    assert controller.strays == []


def test_world_visibility_changes_only_that_existing_mod_without_generation(
    tmp_path: Path, fake_export: Exporter
) -> None:
    controller = _controller(tmp_path, fake_export)
    _ = controller.start()
    _finish(controller)
    first = controller.selected_world()
    assert first is not None
    _ = controller.set_seed("20")
    _ = controller.start()
    _finish(controller)
    second = controller.selected_world()
    assert second is not None
    first_mod = tmp_path / "profile" / "mod" / first.folder
    second_mod = tmp_path / "profile" / "mod" / second.folder
    first_cover = first_mod / SCRIPTED_GUI_FILE
    second_cover = second_mod / SCRIPTED_GUI_FILE
    original_cover = first_cover.read_bytes()
    runs = controller.runs
    assert not controller.shown(first)
    assert not controller.shown(second)

    assert controller.set_world_visibility(first, show=True) is None

    assert controller.runs == runs
    assert controller.shown(controller.worlds[0]) or controller.shown(controller.worlds[1])
    shown = next(world for world in controller.worlds if world.id == first.id)
    hidden = next(world for world in controller.worlds if world.id == second.id)
    assert controller.shown(shown)
    assert not controller.shown(hidden)
    assert not first_cover.exists()
    assert second_cover.is_file()
    assert controller.picture(shown) == library.picture(controller.data, shown, revealed=True)
    assert controller.set_world_visibility(shown, show=False) is None
    assert first_cover.read_bytes() == original_cover

    controller.set_show_new_world(True)
    assert controller.preferences.show_new_world
    assert not controller.shown(hidden)
    assert second_cover.is_file()


def test_new_world_visibility_default_does_not_override_existing_worlds(
    tmp_path: Path, fake_export: Exporter
) -> None:
    controller = _controller(tmp_path, fake_export)
    _ = controller.start()
    _finish(controller)
    [world] = controller.worlds
    mod = tmp_path / "profile" / "mod" / world.folder
    cover = mod / SCRIPTED_GUI_FILE
    assert cover.is_file()
    controller.set_show_new_world(True)
    assert not controller.shown(world)
    assert cover.is_file()
    again = Controller(data=controller.data)
    assert again.preferences.show_new_world
    assert not again.shown(world)


def test_a_world_can_be_shown_when_its_mod_is_kept_without_regeneration(
    tmp_path: Path, fake_export: Exporter
) -> None:
    controller = _controller(tmp_path, fake_export)
    controller.install = False
    assert controller.start() is None
    _finish(controller)
    [world] = controller.worlds
    mod = library.kept(controller.data, world)
    assert mod is not None
    cover = mod / SCRIPTED_GUI_FILE
    assert cover.is_file()
    runs = controller.runs

    assert controller.set_world_visibility(world, show=True) is None

    assert controller.runs == runs
    assert not cover.exists()
    assert controller.shown(controller.worlds[0])


def test_the_game_lists_the_world_by_the_name_the_window_shows(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """The default is the type and the tag; a rename, in the game or kept, rewrites the title."""
    controller = _controller(tmp_path, fake_export)
    assert controller.start() is None
    _finish(controller)
    [world] = controller.worlds
    tag = worldname.tag_of(world.id)
    assert controller.name(world) == f"Continents {tag}"
    metadata = tmp_path / "profile/mod" / world.folder / ".metadata/metadata.json"
    assert json.loads(metadata.read_text("utf-8"))["name"] == f"RNW: Continents {tag}"
    assert controller.rename(world, "  Vinland   ") is None
    assert json.loads(metadata.read_text("utf-8-sig"))["name"] == "RNW: Vinland"
    assert controller.name(controller.worlds[0]) == "Vinland"
    assert controller.rename(controller.worlds[0], f"Continents {tag}") is None
    assert controller.worlds[0].name == ""
    assert json.loads(metadata.read_text("utf-8-sig"))["name"] == f"RNW: Continents {tag}"
    assert controller.rename(controller.worlds[0], "x" * 60) is None
    assert len(controller.worlds[0].name) == worldname.MAX_NAME


def test_a_name_the_game_does_not_let_us_write_is_saved_and_the_player_is_told(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """When the metadata cannot be replaced the name is kept, and a notice says when it shows."""
    controller = _controller(tmp_path, fake_export)
    assert controller.start() is None
    _finish(controller)
    [world] = controller.worlds
    metadata = tmp_path / "profile/mod" / world.folder / ".metadata/metadata.json"
    _ = metadata.write_text("{", encoding="utf-8")
    problem = controller.rename(world, "Vinland")
    assert problem is not None
    assert "Name saved" in problem
    assert controller.worlds[0].name == "Vinland"


def _checked_controller(
    tmp_path: Path, fake_export: Exporter, found: service.Check | None
) -> tuple[Controller, list[str]]:
    """A controller with one made world whose checker answers ``found`` and notes its calls."""
    calls: list[str] = []

    def checker(
        world: library.World,
        *,
        game: GameInstall,
        data: Path,
        progress: Progress | None = None,
        algorithms: Collection[int] | None = None,
    ) -> service.Check:
        del game, data, progress, algorithms
        calls.append(world.id)
        if found is None:
            message = "no way"
            raise service.CheckError(message)
        return found

    controller = _controller(tmp_path, fake_export)
    controller.checker = checker
    assert controller.start() is None
    _finish(controller)
    return controller, calls


def test_what_is_known_of_a_world_being_made_again_follows_its_record(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """Without a check, the record tells the algorithm; a world with no record says so."""
    controller, _calls = _checked_controller(tmp_path, fake_export, None)
    [world] = controller.worlds
    assert world.record is not None
    assert "byte for byte" in controller.reproduction(world)
    other = replace(world, record=replace(world.record, algorithm=epoch.CURRENT + 1))
    assert "different world" in controller.reproduction(other)
    assert world.record.release in controller.reproduction(other)
    assert "No reproducibility record" in controller.reproduction(replace(world, record=None))


def _answer(
    verdict: Verdict,
    *,
    reproduced: bool | None,
    changed: list[str] | None = None,
    differing: list[str] | None = None,
) -> service.Check:
    return service.Check(verdict, reproduced, changed or [], differing or [], 1.0)


def test_a_check_runs_in_the_background_and_its_answer_is_kept(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """The three answers (reproduced, different, game changed) each have their sentence."""
    answers = (
        (_answer(Verdict.IDENTICAL, reproduced=True), "match byte for byte"),
        (_answer(Verdict.OTHER_INPUTS, reproduced=False, differing=["a.txt", "b.txt"]), "a.txt"),
        (_answer(Verdict.OTHER_INPUTS, reproduced=None, changed=["game/x"]), "Game files changed"),
    )
    for number, (found, sentence) in enumerate(answers):
        controller, calls = _checked_controller(tmp_path / str(number), fake_export, found)
        [world] = controller.worlds
        assert controller.check_selected() is None
        assert controller.task is Task.CHECK
        controller.wait(10)
        assert controller.phase is Phase.FINISHED
        assert calls == [world.id]
        assert sentence in controller.reproduction(controller.worlds[0]), sentence


def test_a_check_is_refused_without_a_game_or_a_record_and_a_failure_is_shown(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """Needs the game, not the profile; a world with no record has nothing to check."""
    controller, calls = _checked_controller(tmp_path, fake_export, None)
    [world] = controller.worlds
    controller.game = None
    assert controller.check_selected() is not None
    controller.game = GameInstall(tmp_path / "game", None, "26043558")
    controller.worlds = [replace(world, record=None)]
    assert "No reproducibility record" in (controller.check_selected() or "")
    assert calls == []
    controller.worlds = [world]
    assert controller.check_selected() is None
    controller.wait(10)
    assert controller.phase is Phase.FAILED
    assert "no way" in controller.message


def test_a_failed_task_is_logged_with_its_traceback_and_a_report_can_be_saved(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """The log file has the failure; the diagnostics file is written beside it, or says why not."""

    def broken(request: service.Request, progress: Progress | None = None) -> service.Result:
        del request, progress
        message = "the generator broke"
        raise RuntimeError(message)

    controller = _controller(tmp_path, fake_export)
    controller.generator = broken
    assert controller.start() is None
    controller.wait(10)
    assert controller.phase is Phase.FAILED
    log = (tmp_path / "data" / "generator.log").read_text(encoding="utf-8")
    assert "task failed: the generator broke" in log
    assert "Traceback" in log
    output = tmp_path / "out" / "report.zip"
    assert controller.save_diagnostics(output) is None
    assert output.is_file()
    assert controller.save_diagnostics(tmp_path) is not None


def _made(tmp_path: Path, fake_export: Exporter) -> Controller:
    controller = _controller(tmp_path, fake_export)
    assert controller.start() is None
    _finish(controller)
    return controller


def test_a_new_peoples_replaces_the_world_in_the_game_and_leaves_the_land_alone(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """The version has the parent's seed and one more roll; it goes in, the parent comes out."""
    controller = _made(tmp_path, fake_export)
    [first] = controller.worlds
    assert controller.placement(first) is Placement.IN_GAME
    assert controller.reroll_selected("peoples") is None
    assert controller.task is Task.REROLL
    _finish(controller)
    version = next(world for world in controller.worlds if world.id != first.id)
    assert (version.parent, version.part, version.seed) == (first.id, "peoples", first.seed)
    assert decode(version.code).settings().rolls.peoples == 1
    assert controller.selection == version.id
    assert controller.placement(version) is Placement.IN_GAME
    assert controller.placement(first) is Placement.CODE_ONLY
    assert controller.parent_of(version) == first
    assert controller.parent_of(first) is None
    assert [depth for _world, depth in controller.listed()] == [0, 1]


def test_both_versions_stay_in_the_game_when_asked_and_a_kept_world_stays_out(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """Keep both leaves the parent in the game; a world that was not in the game is not added."""
    controller = _made(tmp_path, fake_export)
    [first] = controller.worlds
    assert controller.reroll_selected("resources", keep_both=True) is None
    _finish(controller)
    assert controller.placement(first) is Placement.IN_GAME
    assert len(install.installed_mods(tmp_path / "profile")) == 2
    assert controller.remove_selected() is None
    _finish(controller)
    kept_parent = controller.selected_world()
    assert kept_parent is not None
    assert controller.placement(kept_parent) is Placement.CODE_ONLY
    assert controller.reroll_selected("peoples") is None
    _finish(controller)
    newest = controller.selected_world()
    assert newest is not None
    assert controller.placement(newest) is Placement.KEPT
    assert len(install.installed_mods(tmp_path / "profile")) == 1


def test_a_reroll_is_refused_without_a_game_or_while_busy_or_for_a_bad_part(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """The refusals say why, and nothing is started."""
    controller = _made(tmp_path, fake_export)
    assert controller.reroll_selected("weather") is None
    assert controller.phase is Phase.FINISHED
    controller.game = None
    assert controller.reroll_selected("peoples") is not None
    controller.game = GameInstall(tmp_path / "game", None, "26043558")
    controller.selection = NEW
    assert controller.reroll_selected("peoples") is None
    assert controller.task is Task.GENERATE


def test_no_version_is_made_of_a_world_of_another_algorithm_epoch_and_the_refusal_says_why(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """W3: new peoples, new resources and *Same land, change settings* keep the world's land,
    which this generator makes only for its own epoch. Each is refused in words and starts
    nothing; a new world with the same settings stays possible."""
    controller = _made(tmp_path, fake_export)
    [made] = controller.worlds
    assert controller.version_problem(made) is None
    older = made_by_older_generator(controller.data, made)
    controller.refresh_library()
    assert controller.selected_world() == older
    problem = controller.version_problem(older)
    assert problem is not None
    assert "1.1.0" in problem
    assert "not match the same land" in problem
    task = controller.task
    assert controller.reroll_selected("peoples") == problem
    assert controller.reroll_selected("resources", keep_both=True) == problem
    assert controller.edit_selected() == problem
    assert (controller.task, controller.phase, controller.selection) == (
        task,
        Phase.FINISHED,
        older.id,
    )
    assert controller.worlds == [older]
    controller.like(older)
    assert controller.selection == NEW
    assert decode(controller.code).generator == __version__


def test_the_record_and_not_the_stamp_of_the_code_tells_what_made_the_world(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """W3: a world made here from an old code (``rnw world`` with a 1.1.0 code) keeps that stamp
    in its code, yet its record says this generator made it, so it has its versions; a record of
    another epoch refuses whatever the stamp, naming the record's release. Without a record the
    stamp decides."""
    controller = _made(tmp_path, fake_export)
    [world] = controller.worlds
    assert world.record is not None
    old_stamp = replace(world, code=encode(replace(decode(world.code), generator="1.1.0")))
    assert controller.version_problem(old_stamp) is None
    old_record = replace(
        world,
        record=replace(world.record, release="1.1.0", algorithm=epoch.epoch_of("1.1.0")),
    )
    problem = controller.version_problem(old_record)
    assert problem is not None
    assert "Generated with 1.1.0" in problem
    assert controller.version_problem(replace(world, record=None)) is None
    assert controller.version_problem(replace(old_stamp, record=None)) is not None
    library.save(controller.data, old_stamp)
    controller.refresh_library()
    assert controller.reroll_selected("peoples") is None
    _finish(controller)
    version = next(item for item in controller.worlds if item.id != world.id)
    assert (version.parent, version.part, version.seed) == (world.id, "peoples", world.seed)
    assert decode(version.code).generator == __version__


def test_a_world_of_this_epoch_still_gets_its_versions_and_a_code_that_cannot_be_read_is_refused(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """The refusal is only for another epoch; a damaged code is refused with its own message."""
    controller = _made(tmp_path, fake_export)
    [world] = controller.worlds
    assert controller.edit_selected() is None
    assert controller.selection == NEW
    damaged = replace(world, code="RNW1-ABCDE")
    assert controller.version_problem(damaged) == text("error.code.short")


def test_the_settings_of_a_world_open_on_the_new_world_page_with_its_seed_and_rolls(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """Edit keeps the seed and the rolls; a new seed, typed or random, or New world, drops them."""
    controller = _made(tmp_path, fake_export)
    assert controller.reroll_selected("peoples") is None
    _finish(controller)
    version = controller.selected_world()
    assert version is not None
    assert controller.edit_selected() is None
    assert controller.selection == NEW
    assert controller.seed == version.seed
    assert decode(controller.code).settings().rolls.peoples == 1
    assert controller.changed_count(version) == 0
    assert controller.set_seed("12") is None
    assert decode(controller.code).settings().rolls.peoples == 0
    assert controller.use_code(version.code) is None
    assert "Version of this continent" in controller.notice
    assert "peoples 1" in controller.notice
    assert "does not show" not in controller.notice
    controller.randomize()
    assert decode(controller.code).settings().rolls.peoples == 0
    controller.like(version)
    assert decode(controller.code).settings().rolls.peoples == 0
    assert controller.seed != version.seed


def test_a_world_is_covered_until_it_is_revealed_and_its_maps_can_be_saved(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """Covered by default; the setting or a reveal shows it; saving a covered world is refused."""
    controller = _made(tmp_path, fake_export)
    [world] = controller.worlds
    assert controller.atlas(world) is not None
    assert not controller.revealed(world)
    assert controller.maps_to_compare() == []
    assert "hidden under terra incognita" in (
        controller.save_map(world, "land", tmp_path / "x.png") or ""
    )
    assert controller.summary(world) == ""
    assert controller.history_reader(world) is None
    controller.reveal_world(world)
    [shown] = controller.worlds
    assert controller.revealed(shown)
    assert "countries" in controller.summary(shown)
    assert controller.history_reader(shown) is not None
    assert [found.id for found, _atlas in controller.maps_to_compare()] == [shown.id]
    output = tmp_path / "maps" / "land.png"
    output.parent.mkdir()
    assert controller.save_map(shown, "land", output) is None
    assert output.read_bytes().startswith(b"\x89PNG")
    assert controller.save_map(shown, "weather", output) is not None
    preview = tmp_path / "maps" / "preview.png"
    assert controller.save_preview(shown, preview) is None
    shown_picture = controller.picture(shown)
    assert shown_picture is not None
    assert preview.read_bytes() == shown_picture.read_bytes()
    assert controller.save_preview(shown, tmp_path / "missing" / "p.png") is not None


def test_the_new_world_default_does_not_change_visibility_of_saved_worlds(
    tmp_path: Path, fake_export: Exporter
) -> None:
    controller = _made(tmp_path, fake_export)
    [world] = controller.worlds
    controller.set_show_new_world(True)
    assert not controller.shown(world)
    assert not controller.revealed(world)


def test_a_world_file_is_taken_in_and_written_out_by_the_controller(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """Export writes a compact file; import in another library lists the world and selects it."""
    controller = _made(tmp_path, fake_export)
    [world] = controller.worlds
    output = tmp_path / "out" / "w.rnworld"
    assert controller.export_file(world, output) is None
    assert output.is_file()
    assert controller.export_file(world, tmp_path) is not None
    other = _controller(tmp_path / "other", fake_export)
    assert other.import_file(output) is None
    assert other.selection == world.id
    assert other.last_import is not None
    assert other.last_import.created
    assert [item.id for item in other.worlds] == [world.id]
    assert other.import_file(output) is None
    assert other.last_import is not None
    assert not other.last_import.created
    junk = tmp_path / "junk.rnworld"
    _ = junk.write_bytes(b"not a zip")
    assert "not a world file" in (other.import_file(junk) or "")
    assert other.import_file(tmp_path / "notes.txt") is not None
    assert [item.id for item in other.worlds] == [world.id]


def test_a_built_world_is_written_and_taken_in_as_a_task(
    tmp_path: Path, fake_export: Exporter, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Send runs in the background; the other side needs a game, and takes it in as a task too."""

    def fingerprint(_directory: Path) -> tuple[()]:
        return ()

    def digest(_records: tuple[()]) -> str:
        return "f" * 64

    monkeypatch.setattr("rnw.app.transfer.fingerprint", fingerprint)
    monkeypatch.setattr("rnw.app.transfer.aggregate_digest", digest)
    controller = _made(tmp_path, fake_export)
    [world] = controller.worlds
    output = tmp_path / "out" / "w.rnworld-mod"
    assert controller.send_built(world, output) is None
    assert controller.task is Task.SEND
    controller.wait(10)
    assert controller.phase is Phase.FINISHED, controller.message
    assert output.is_file()
    other = _controller(tmp_path / "other", fake_export)
    other.game = None
    assert other.import_file(output) is not None
    other.game = GameInstall(tmp_path / "game", None, "26043558")
    assert other.import_file(output) is None
    assert other.task is Task.RECEIVE
    other.wait(10)
    assert other.phase is Phase.FINISHED, other.message
    assert other.selection == world.id
    assert [item.id for item in other.worlds] == [world.id]
    assert controller.remove_selected() is None
    _finish(controller)
    controller.worlds = [replace(world, id="zzzzzzzzzz")]
    assert controller.send_built(controller.worlds[0], output) is not None


def test_a_folder_chosen_by_hand_is_remembered_and_found_again(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """The game and the profile the player chose are asked for once: the next start uses them."""
    controller = _controller(tmp_path, fake_export)
    other = tmp_path / "other_game"
    (other / "game" / "in_game" / "map_data").mkdir(parents=True)
    profile = tmp_path / "other_profile"
    (profile / "mod").mkdir(parents=True)
    assert controller.choose_game(other) is None
    assert controller.choose_profile(profile) is None
    saved = preferences.load(controller.data)
    assert (saved.game_dir, saved.profile_dir) == (str(other), str(profile))
    again = Controller(
        data=controller.data,
        environment=Environment(system="linux", home=tmp_path / "home2", variables={}),
    )
    again.discover()
    assert again.game is not None
    assert again.game.directory == other
    assert again.profile is not None
    assert again.profile.directory == profile
    assert controller.choose_game(tmp_path / "nothing") is not None
    controller.set_show_new_world(True)
    assert preferences.load(controller.data).game_dir == str(other)


def _land_picture(path: Path) -> Path:
    """A picture of land and sea for the controller to take."""
    import io  # noqa: PLC0415 - only this test draws

    import numpy as np  # noqa: PLC0415
    from PIL import Image  # noqa: PLC0415

    grey = np.zeros((96, 88), dtype=np.uint8)
    grey[24:72, 22:66] = 255
    buffer = io.BytesIO()
    Image.fromarray(grey).save(buffer, format="PNG")
    _ = path.write_bytes(buffer.getvalue())
    return path


def test_the_land_can_be_drawn_in_an_image_and_the_world_is_made_on_it(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """The image's id goes into the code and the image into the request; clearing undoes it."""
    seen: list[service.Request] = []

    def capture(request: service.Request, progress: Progress | None = None) -> service.Result:
        seen.append(request)
        return service.generate(request, progress, fake_export)

    controller = _controller(tmp_path, fake_export)
    controller.generator = capture
    picture = _land_picture(tmp_path / "land.png")
    assert controller.choose_land_image(picture) is None
    assert controller.land_mask is not None
    mask_id = controller.land_mask.id
    assert decode(controller.code).settings().mask.id == mask_id
    assert controller.problem() is None
    assert (
        controller.changed_count(
            library.World(  # a world with this code
                id="abcdefghij",
                code=controller.code,
                preset="continents",
                seed=1,
                generator="x",
                game_build="1",
                created=1,
                seconds=1.0,
            )
        )
        == 0
    )
    assert controller.start() is None
    _finish(controller)
    assert seen[0].land_mask is not None
    assert seen[0].land_mask.id == mask_id
    controller.clear_land_image()
    assert controller.land_mask is None
    assert decode(controller.code).settings().mask.id == 0
    assert controller.choose_land_image(tmp_path / "missing.png") is not None
    junk = tmp_path / "junk.png"
    _ = junk.write_bytes(b"x")
    assert "Could not read image" in (controller.choose_land_image(junk) or "")


def test_the_land_of_africa_can_be_drawn_in_the_editor_and_the_world_is_made_on_it(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """The image's id goes into Africa's settings and the image into the request; it stays with
    the continent's draft, and a change of the world type forgets it."""
    seen: list[service.Request] = []

    def capture(request: service.Request, progress: Progress | None = None) -> service.Result:
        seen.append(request)
        return service.generate(request, progress, fake_export)

    controller = _controller(tmp_path, fake_export)
    controller.generator = capture
    picture = _land_picture(tmp_path / "land.png").read_bytes()
    controller.set_continent("africa", enabled=True)
    assert controller.use_land_picture(picture, "africa") is None
    drawing = controller.regional_masks["africa"]
    assert controller.land_mask is None
    [africa] = decode(controller.code).settings().continents.regions
    assert africa.mask.id == drawing.id
    assert controller.problem() is None
    # Oceania is not made: there is nothing to draw its land on.
    assert controller.use_land_picture(picture, "oceania") is None
    assert "oceania" not in controller.regional_masks
    assert controller.start() is None
    _finish(controller)
    assert seen[0].land_mask is None
    assert {key: mask.id for key, mask in seen[0].regional_masks.items()} == {"africa": drawing.id}
    controller.set_continent("africa", enabled=False)
    controller.set_continent("africa", enabled=True)
    assert decode(controller.code).settings().continents.regions[0].mask.id == drawing.id
    controller.clear_land_image("africa")
    assert controller.regional_masks == {}
    assert decode(controller.code).settings().continents.regions[0].mask.id == 0
    assert controller.use_land_picture(picture, "africa") is None
    controller.set_preset("islands")
    assert controller.regional_masks == {}
    assert drawn_ids(decode(controller.code).settings()) == {}


def test_a_drawn_land_takes_the_place_of_the_continents_fantasy_shape(
    tmp_path: Path, fake_export: Exporter, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Drawing a continent's land clears its fantasy shape, which the window then hides; the other
    continent keeps its own."""
    monkeypatch.setattr(fantasy_shape, "offered", lambda: True)
    controller = _controller(tmp_path, fake_export)
    picture = _land_picture(tmp_path / "land.png").read_bytes()
    controller.set_continent("africa", enabled=True)
    controller.set_value("new_world.fantasy_permille", 600)
    controller.set_region_value("africa", "new_world.fantasy_permille", 700)
    [africa] = decode(controller.code).settings().continents.regions
    assert africa.new_world.fantasy_permille == 700
    assert controller.fantasy_offered("africa")
    assert controller.use_land_picture(picture, "africa") is None
    settings = decode(controller.code).settings()
    assert settings.continents.regions[0].new_world.fantasy_permille == 0
    assert settings.new_world.fantasy_permille == 600
    assert not controller.fantasy_offered("africa")
    assert controller.fantasy_offered()
    assert controller.problem() is None
    assert controller.use_land_picture(picture) is None
    assert decode(controller.code).settings().new_world.fantasy_permille == 0
    assert not controller.fantasy_offered()


def test_a_code_that_names_a_regional_image_cannot_be_made_without_it(
    tmp_path: Path, fake_export: Exporter
) -> None:
    controller = _controller(tmp_path, fake_export)
    picture = _land_picture(tmp_path / "land.png").read_bytes()
    controller.set_continent("africa", enabled=True)
    assert controller.use_land_picture(picture, "africa") is None
    code = controller.code
    controller.clear_land_image("africa")
    assert controller.problem() is None
    assert controller.use_code(code) is None
    assert "land image" in controller.notice
    assert controller.problem() == text("needs_land_image")
    assert controller.sketch_problem() == text("needs_land_image")
    assert controller.use_land_picture(picture, "africa") is None
    assert controller.problem() is None


def test_a_code_that_names_an_image_cannot_be_made_without_it(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """Pasting such a code warns, and Generate says what is missing until the image is chosen."""
    controller = _controller(tmp_path, fake_export)
    picture = _land_picture(tmp_path / "land.png")
    assert controller.choose_land_image(picture) is None
    code = controller.code
    controller.clear_land_image()
    assert controller.use_code(code) is None
    assert "land image" in controller.notice
    assert "land image" in (controller.problem() or "")
    assert controller.choose_land_image(picture) is None
    assert controller.problem() is None


def test_a_random_type_is_drawn_and_its_world_comes_back_from_its_code(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """Total Chaos draws a type and its Advanced values; the code brings the same world back,
    and a world type chosen by hand ends the draw."""
    controller = _controller(tmp_path, fake_export)
    controller.set_mode("chaos")
    assert controller.mode == "chaos"
    assert controller.preset in WORLD_TYPES
    assert controller.changes
    assert controller.estimated_locations() <= controls.LOCATION_BUDGET
    drawn = (controller.preset, dict(controller.changes))
    code = controller.code
    controller.set_preset("continents")
    assert (controller.mode, controller.changes) == (None, {})
    assert controller.use_code(code) is None
    assert controller.mode == "chaos"
    assert (controller.preset, controller.changes) == drawn
    controller.set_mode("chaos")
    controller.set_preset(controller.preset)
    assert (controller.mode, controller.changes) == (None, {})


def test_random_draws_again_with_each_new_seed_and_keeps_its_mode(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """Random gives a world type with its own values; the random button draws it again."""
    controller = _controller(tmp_path, fake_export)
    controller.set_value("natives.population_permille", 2000)
    controller.set_mode("random")
    assert controller.mode == "random"
    assert controller.preset in WORLD_TYPES
    assert controller.changes == {}
    seed = controller.seed
    controller.randomize()
    assert controller.seed != seed
    assert controller.mode == "random"
    assert controller.changes == {}


def test_the_random_button_leaves_total_chaos_alone(tmp_path: Path, fake_export: Exporter) -> None:
    """Total Chaos is not part of Random: its button only gives a new seed, and its type and
    Advanced values stay until another one is chosen."""
    controller = _controller(tmp_path, fake_export)
    controller.set_mode("chaos")
    drawn = (controller.preset, dict(controller.changes))
    seed = controller.seed
    for _ in range(5):
        controller.randomize()
    assert controller.seed != seed
    assert (controller.preset, controller.changes) == drawn
    assert controller.mode == "chaos"
    assert controller.estimated_locations() <= controls.LOCATION_BUDGET


def test_total_chaos_names_survive_codes_edits_and_a_new_draw(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """The button redraws settings, not the seed; manual edits change the automatic title."""
    controller = _controller(tmp_path, fake_export)
    controller.set_mode("chaos")
    seed = controller.seed
    first = controller.code
    settings = controller.world_code().settings()
    assert decode(first).origin == "chaos"
    # A no-op from a widget's refresh must not make the draw custom.
    controller.set_value("new_world.feature_px", settings.new_world.feature_px)
    assert decode(controller.code).origin == "chaos"
    assert controller.start() is None
    _finish(controller)
    world = controller.worlds[0]
    tag = worldname.tag_of(world.id)
    assert controller.name(world) == f"Total Chaos {tag}"
    metadata = tmp_path / "profile/mod" / world.folder / ".metadata/metadata.json"
    assert json.loads(metadata.read_text("utf-8-sig"))["name"] == f"RNW: Total Chaos {tag}"
    assert controller.rename(world, "Vinland") is None
    assert controller.rename(controller.worlds[0], f"Total Chaos {tag}") is None
    assert controller.worlds[0].name == ""
    # A value inside the control's range that differs from the draw's: a clamped edit is a no-op.
    octaves = controls.BY_KEY["new_world.octaves"]
    current = controller.value("new_world.octaves")
    controller.set_value(
        "new_world.octaves", octaves.low if current != octaves.low else octaves.high
    )
    edited = controller.code
    assert decode(edited).origin == "chaos_custom"
    assert controller.use_code(edited) is None
    assert controller.mode == "chaos"
    assert controller.start() is None
    _finish(controller)
    custom = next(w for w in controller.worlds if w.code == edited)
    assert controller.name(custom) == f"Custom world {worldname.tag_of(custom.id)}"
    controller.randomize_settings()
    assert controller.seed == seed
    assert controller.code not in {first, edited}
    assert decode(controller.code).origin == "chaos"
    assert controller.estimated_locations() <= controls.LOCATION_BUDGET


def test_redrawing_chaos_is_inert_in_other_modes(tmp_path: Path, fake_export: Exporter) -> None:
    controller = _controller(tmp_path, fake_export)
    code = controller.code
    controller.randomize_settings()
    assert controller.code == code


def test_geography_activity_is_visible_to_both_windows(
    tmp_path: Path, fake_export: Exporter
) -> None:
    from rnw.gui.text import stage_text  # noqa: PLC0415

    controller = _controller(tmp_path, fake_export)
    controller._making = (decode(controller.code).settings(), False)  # pyright: ignore[reportPrivateUsage]
    controller.running = ("generate world", "land cells")
    controller.finished = frozenset({"load map", "select canvas", "relief", "sea cells"})
    rows = controller.phase_rows()
    assert [row.state for row in rows][:2] == ["done", "running"]
    assert rows[1].steps == (stage_text("land cells"),)
    assert (rows[1].done, rows[1].total) == (0, 1)


def test_a_world_of_several_continents_says_it_joins_them(
    tmp_path: Path, fake_export: Exporter
) -> None:
    controller = _controller(tmp_path, fake_export)
    controller.set_continent("africa", enabled=True)
    controller._making = (decode(controller.code).settings(), True)  # pyright: ignore[reportPrivateUsage]
    controller.task = Task.GENERATE
    controller.running = ("select canvas",)
    assert controller.running_text() == text("stage_joining")
    assert controller.phase_rows()[-1].label == text("phase.install")
    assert controller.making_text() == f"{text('continent.america')}, {text('continent.africa')}"


def test_sketch_and_editor_say_why_they_are_off(tmp_path: Path, fake_export: Exporter) -> None:
    """Sketches reach every continent switched on; the land editor draws any that is generated."""
    controller = _controller(tmp_path, fake_export)
    assert controller.sketch_problem() is None
    assert controller.editor_problem() is None
    assert controller.drawable_continents() == ["america"]
    controller.set_value("new_world.keep_geography", 1)
    assert controller.sketch_problem() == text("error.candidates.real")
    assert controller.editor_problem() == text("editor.real_americas")
    assert controller.drawable_continents() == []
    # Africa beside the real Americas is sketched on the whole map, and drawn.
    controller.set_continent("africa", enabled=True)
    assert controller.sketch_problem() is None
    assert controller.editor_problem() is None
    assert controller.drawable_continents() == ["africa"]
    controller.set_value("new_world.keep_geography", 0)
    controller.set_continent("oceania", enabled=True)
    assert controller.drawable_continents() == ["america", "africa", "oceania"]
    controller.set_continent("america", enabled=False)
    assert controller.sketch_problem() is None
    assert controller.editor_problem() is None
    assert controller.drawable_continents() == ["africa", "oceania"]
    controller.set_continent("oceania", enabled=False)
    controller.set_continent("africa", enabled=False)
    assert controller.sketch_problem() == text("continent.choose")
    controller.game = None
    assert controller.sketch_problem() == text("ready_no_game")


def test_total_chaos_follows_world_resources_checkbox(
    tmp_path: Path, fake_export: Exporter
) -> None:
    from rnw.settings import EXTRA_AMERICAN_RESOURCES  # noqa: PLC0415

    controller = _controller(tmp_path, fake_export)
    # Checkbox off: Total Chaos leaves all 15 non-native resources at 0.
    controller.set_mode("chaos")
    assert controller.value("new_world.world_resources") == 0
    assert all(controller.value(f"resources.{name}") == 0 for name in EXTRA_AMERICAN_RESOURCES)

    # Ticking the checkbox while in Total Chaos keeps chaos origin and randomizes the extra pool.
    controller.set_value("new_world.world_resources", 1)
    assert controller.value("new_world.world_resources") == 1
    assert decode(controller.code).origin == "chaos"
    assert any(controller.value(f"resources.{name}") != 1000 for name in EXTRA_AMERICAN_RESOURCES)

    # Randomizing settings again preserves the checked box and keeps drawing extra resources.
    controller.randomize_settings()
    assert controller.value("new_world.world_resources") == 1
    assert decode(controller.code).origin == "chaos"
    assert any(controller.value(f"resources.{name}") != 1000 for name in EXTRA_AMERICAN_RESOURCES)

    # Unticking clears the extra Chaos draws back to 0.
    controller.set_value("new_world.world_resources", 0)
    assert all(controller.value(f"resources.{name}") == 0 for name in EXTRA_AMERICAN_RESOURCES)
    assert decode(controller.code).origin == "chaos"

    # Ticking before picking Total Chaos preserves the box and scrambles the full pool.
    controller.set_preset("continents")
    controller.set_value("new_world.world_resources", 1)
    controller.set_mode("chaos")
    assert controller.value("new_world.world_resources") == 1
    assert decode(controller.code).origin == "chaos"
    assert any(controller.value(f"resources.{name}") != 1000 for name in EXTRA_AMERICAN_RESOURCES)
