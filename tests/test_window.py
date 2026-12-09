"""The main window, driven offscreen: widgets follow the controller and the buttons act."""

# Qt stubs type signals and widgets loosely.
# pyright: reportAny=false

from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from html import escape
from typing import TYPE_CHECKING

import numpy as np
import pytest

from rnw import atlas
from rnw.app import library, random_types, service
from rnw.app.candidates import Candidate
from rnw.app.discovery import Environment, GameInstall, Profile
from rnw.app.worldcode import decode, encode, new_code
from rnw.bundle import COVER_COPY
from rnw.eu5_history_plan import project_start
from rnw.eu5_seas import SeaError
from rnw.gui import maps as maps_module
from rnw.gui import mapstyle
from rnw.gui.controller import NEW, Controller, Phase, Task
from rnw.gui.text import LANGUAGE_NAMES, set_language, text
from rnw.history_presenter import Reader
from rnw.record import Verdict
from rnw.settings import ALL_RESOURCE_FIELDS
from tests.fakes import made_by_older_generator, synthetic_atlas
from tests.history_fixtures import divided_valley
from tests.test_history_archive import history_atlas
from tests.test_history_plan import inputs_for
from tests.test_recovery import _mod  # pyright: ignore[reportPrivateUsage]
from tests.test_service import FakeExport

try:  # the window needs PySide6 and the system's graphics libraries
    from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt, QTimer, QUrl
    from PySide6.QtGui import QDragEnterEvent, QDropEvent, QFont, QImage, QMouseEvent, QWheelEvent
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import (
        QApplication,
        QDialog,
        QFileDialog,
        QLabel,
        QMessageBox,
        QPushButton,
        QToolButton,
        QWidget,
    )

    from rnw import __version__
    from rnw.app import preferences
    from rnw.gui.candidates import CandidatesDialog
    from rnw.gui.maps import CompareDialog
    from rnw.gui.preview import PreviewView
    from rnw.gui.text import RELEASE_NOTES_URL, TITLE
    from rnw.gui.window import AboutDialog, MainWindow, SettingsDialog, UpdateDialog
except ImportError:
    pytest.skip("PySide6 is not available", allow_module_level=True)

if TYPE_CHECKING:
    from collections.abc import Callable, Collection
    from pathlib import Path

    from rnw.app.library import World
    from rnw.app.service import Exporter
    from rnw.progress import Progress


@pytest.fixture(scope="module")
def application() -> QApplication:
    """One QApplication for the module (Qt allows a single one per process)."""
    existing = QApplication.instance()
    return existing if isinstance(existing, QApplication) else QApplication([])


def pump(condition: Callable[[], bool], timeout: float = 10.0) -> None:
    """Run the event loop until ``condition`` holds, so queued signals are delivered."""
    deadline = time.monotonic() + timeout
    while not condition():
        QApplication.processEvents()
        if time.monotonic() > deadline:
            message = "the window did not reach the expected state"
            raise AssertionError(message)
        time.sleep(0.005)


def _window(tmp_path: Path, export: Exporter, *, game: bool = True) -> MainWindow:
    def generator(request: service.Request, progress: Progress | None = None) -> service.Result:
        return service.generate(request, progress, export)

    controller = Controller(
        data=tmp_path / "data",
        environment=Environment(system="linux", home=tmp_path / "home", variables={}),
        generator=generator,
    )
    if game:
        (tmp_path / "game" / "game" / "in_game" / "map_data").mkdir(parents=True)
        controller.game = GameInstall(tmp_path / "game", None, "26043558")
    (tmp_path / "profile" / "mod").mkdir(parents=True)
    controller.profile = Profile(tmp_path / "profile", "linux", has_mods=True)
    return MainWindow(controller)


@pytest.mark.usefixtures("application")
def test_an_open_window_adopts_external_mods_without_losing_unsaved_notes(
    tmp_path: Path, fake_export: Exporter
) -> None:
    window = _window(tmp_path, fake_export)
    window._library_timer.setInterval(5)  # pyright: ignore[reportPrivateUsage]
    window.show()
    try:
        _ = _mod(tmp_path / "profile")
        pump(lambda: len(window.controller.worlds) == 1)
        world = window.controller.worlds[0]
        window.controller.select(world.id)
        pump(lambda: window.details["code"].text() == world.code)
        assert window.controller.name(world) == "Vinland"
        window.notes_edit.setPlainText("unsaved campaign notes")
        _ = _mod(tmp_path / "profile", "rnw_exp_second")
        pump(lambda: len(window.controller.worlds) == 2)
        assert window.controller.selection == world.id
        assert window.notes_edit.toPlainText() == "unsaved campaign notes"
        assert not window.controller.strays
    finally:
        _ = window.close()


@pytest.mark.usefixtures("application")
def test_the_queue_buttons_generate_the_snapshots_the_player_added(
    tmp_path: Path,
    fake_export: Exporter,
) -> None:
    window = _window(tmp_path, fake_export)
    window.install_box.setChecked(False)
    _ = window.controller.set_seed("11")
    window.enqueue_button.click()
    _ = window.controller.set_seed("22")
    window.enqueue_button.click()
    window.run_queue_button.click()
    pump(lambda: window.controller.phase is Phase.FINISHED)
    assert {world.seed for world in window.controller.worlds} == {11, 22}
    assert not window.controller.queue
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_a_queue_world_that_failed_is_marked_in_the_queue_box_and_the_next_is_made(
    tmp_path: Path,
    fake_export: Exporter,
) -> None:
    window = _window(tmp_path, fake_export)
    controller = window.controller
    window.install_box.setChecked(False)
    original = controller.generator

    def generate(request: service.Request, progress: Progress | None = None) -> service.Result:
        if request.code.seed == 11:
            message = "the first world failed"
            raise OSError(message)
        return original(request, progress)

    controller.generator = generate
    for seed in ("11", "22"):
        _ = controller.set_seed(seed)
        window.enqueue_button.click()
    window.run_queue_button.click()
    pump(lambda: controller.phase is Phase.FINISHED)
    assert {world.seed for world in controller.worlds} == {22}
    assert [job.code.seed for job in controller.queue] == [11]
    pump(lambda: window.queue_label.text() == window._queue_text())  # pyright: ignore[reportPrivateUsage]
    assert text("queue_failed_count", count=1) in window.queue_label.text()
    assert text("queue_failed_hint") in window.queue_failures.text()
    assert "the first world failed" in window.queue_failures.text()
    assert "the first world failed" in window.queue_label.toolTip()
    # The queue label can already match during the per-world library refresh;
    # let the terminal notification reach the window too.
    pump(window.run_queue_button.isEnabled)
    assert "1 failed" in window.status.text()
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_the_queue_lists_each_world_marks_a_failed_one_and_takes_any_out(
    tmp_path: Path,
    fake_export: Exporter,
) -> None:
    window = _window(tmp_path, fake_export)
    controller = window.controller
    window.install_box.setChecked(False)
    original = controller.generator

    def generate(request: service.Request, progress: Progress | None = None) -> service.Result:
        if request.code.seed == 11:
            message = "the first world failed"
            raise OSError(message)
        return original(request, progress)

    controller.generator = generate
    try:
        for seed in ("11", "22", "33"):
            _ = controller.set_seed(seed)
            window.enqueue_button.click()
        pump(lambda: len(window.queue_list.findChildren(QToolButton)) == 3)
        listing = window.queue_list
        assert not listing.isHidden()
        seeds = [label.text().rsplit("  ·  ", 1)[-1] for label in listing.findChildren(QLabel)]
        assert [seed for seed in seeds if seed.isdigit()] == ["11", "22", "33"]
        # a waiting world leaves the queue by its button
        buttons = listing.findChildren(QToolButton)
        buttons[2].click()
        pump(lambda: [job.code.seed for job in controller.queue] == [11, 22])
        pump(lambda: len(listing.findChildren(QToolButton)) == 2)
        window.run_queue_button.click()
        pump(lambda: controller.phase is Phase.FINISHED)
        pump(window.run_queue_button.isEnabled)
        # the world that failed stays, marked with its error; the one made is gone
        assert [job.code.seed for job in controller.queue] == [11]
        pump(lambda: len(listing.findChildren(QToolButton)) == 1)
        marks = [label for label in listing.findChildren(QLabel) if label.text() == "\u26a0"]
        assert len(marks) == 1
        assert "the first world failed" in marks[0].toolTip()
        listing.findChildren(QToolButton)[0].click()
        pump(lambda: not controller.queue)
        pump(listing.isHidden)
    finally:
        _ = window.close()


@pytest.mark.usefixtures("application")
def test_a_world_just_made_is_titled_and_opened_from_the_progress_box(
    tmp_path: Path,
    fake_export: Exporter,
) -> None:
    window = _window(tmp_path, fake_export)
    controller = window.controller
    window.install_box.setChecked(False)
    try:
        assert window.open_made_button.isHidden()
        _ = controller.set_seed("44")
        window.generate_button.click()
        pump(lambda: controller.phase is Phase.FINISHED)
        pump(lambda: not window.open_made_button.isHidden())
        assert window.making.text() == window.controller.making_text()
        assert controller.result is not None
        made = controller.result.world.id
        _ = controller.set_seed("45")
        controller.select(NEW)
        window.open_made_button.click()
        pump(lambda: controller.selection == made)
    finally:
        _ = window.close()


@pytest.mark.usefixtures("application")
def test_the_next_world_can_be_prepared_and_queued_while_one_is_made(
    tmp_path: Path,
    fake_export: Exporter,
) -> None:
    window = _window(tmp_path, fake_export)
    controller = window.controller
    window.install_box.setChecked(False)
    started, release = threading.Event(), threading.Event()
    original = controller.generator

    def held(request: service.Request, progress: Progress | None = None) -> service.Result:
        if request.code.seed == 11:
            started.set()
            assert release.wait(10)
        return original(request, progress)

    controller.generator = held
    _ = controller.set_seed("11")
    window.generate_button.click()
    assert started.wait(10)
    try:
        # The window has seen the work start (Generate is taken away) and kept the choices free.
        pump(lambda: not window.generate_button.isEnabled())
        assert window.seed_edit.isEnabled()
        assert window.type_choice.isEnabled()
        assert not window.land_tools.sketch_button.isEnabled()
        _ = controller.set_seed("22")
        pump(window.enqueue_button.isEnabled)
        window.enqueue_button.click()
        assert [job.code.seed for job in controller.queue] == [22]
        pump(window.clear_queue_button.isEnabled)
        assert not window.run_queue_button.isEnabled()
    finally:
        release.set()
    controller.wait(10)
    pump(lambda: not controller.busy)
    assert {world.seed for world in controller.worlds} == {11, 22}
    assert not controller.queue
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_sketched_continents_are_taken_to_the_queue_from_the_dialog(
    tmp_path: Path,
    fake_export: Exporter,
) -> None:
    window = _window(tmp_path, fake_export)
    controller = window.controller
    window.install_box.setChecked(False)
    picture = np.zeros((4, 8, 3), dtype=np.uint8)
    controller.candidates = [Candidate(seed, picture, 300) for seed in (31, 32, 33)]
    controller.candidate_code = controller.world_code()
    dialog = CandidatesDialog(window, controller)
    dialog.choices.item(0).setSelected(True)
    dialog.choices.item(2).setSelected(True)
    dialog.queue_button.click()
    assert [job.code.seed for job in controller.queue] == [31, 33]
    assert text("candidates.queued") in dialog.choices.item(0).text()
    assert text("candidates.queued") not in dialog.choices.item(1).text()
    assert dialog.note.text() == text("queue_count", count=2)
    dialog.queue_button.click()
    assert dialog.note.text() == text("queue_duplicate")
    assert [job.code.seed for job in controller.queue] == [31, 33]
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_a_world_file_destination_disables_install_and_saves_without_a_profile(
    tmp_path: Path,
    fake_export: Exporter,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    window = _window(tmp_path, fake_export)
    window.controller.profile = None
    output = tmp_path / "mine.rnworld"

    def choose(
        _parent: MainWindow,
        _title: str,
        _suggested: str,
        _filter: str,
    ) -> tuple[str, str]:
        return str(output), ""

    monkeypatch.setattr(QFileDialog, "getSaveFileName", choose)
    window.destination.setCurrentIndex(2)
    assert not window.install_box.isChecked()
    assert not window.generate_button.isEnabled()
    window.destination_button.click()
    assert window.generate_button.isEnabled()
    window.generate_button.click()
    pump(lambda: window.controller.phase is Phase.FINISHED)
    assert output.is_file()
    assert window.controller.result is not None
    assert window.controller.result.installed is None
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_notes_and_favourite_are_saved_from_the_world_page(
    tmp_path: Path,
    fake_export: Exporter,
) -> None:
    window = _window(tmp_path, fake_export)
    window.generate_button.click()
    pump(lambda: window.controller.selected_world() is not None)
    tabs = window.world_tabs
    tabs.setCurrentIndex(
        next(i for i in range(tabs.count()) if tabs.tabText(i) == text("tab.notes"))
    )
    window.notes_edit.setPlainText("Try this one with friends")
    window.user_tag_edit.setText("multiplayer")
    window.starred_box.setChecked(True)
    window.save_notes_button.click()
    world = window.controller.selected_world()
    assert world is not None
    assert (world.notes, world.user_tag, world.starred) == (
        "Try this one with friends",
        "multiplayer",
        True,
    )
    _ = window.close()


@pytest.mark.usefixtures("application")
@pytest.mark.parametrize(("width", "height"), [(1080, 760), (1440, 900)])
def test_the_library_and_world_page_fit_the_supported_window_size(
    tmp_path: Path,
    fake_export: Exporter,
    width: int,
    height: int,
) -> None:
    window = _window(tmp_path, fake_export)
    window.resize(width, height)
    window.show()
    QApplication.processEvents()
    assert (window.width(), window.height()) == (width, height)
    assert not window.lobby_cover.visibleRegion().isEmpty()
    assert not window.progress_box.isVisible()
    for button in window.new_page.findChildren(QPushButton):
        if button.isVisibleTo(window):
            assert button.height() >= max(32, button.fontMetrics().height() + 14)
            assert button.width() >= button.minimumSizeHint().width()
    window.generate_button.click()
    pump(lambda: window.controller.selected_world() is not None)
    QApplication.processEvents()
    assert (window.width(), window.height()) == (width, height)
    assert not window.world_lobby_cover.visibleRegion().isEmpty()
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_progress_height_and_percent_display_stay_in_sync(
    tmp_path: Path,
    fake_export: Exporter,
) -> None:
    window = _window(tmp_path, fake_export)
    window.resize(1080, 760)
    window.show()
    window.controller.task = Task.GENERATE
    window.controller.phase = Phase.RUNNING
    window.controller.fraction = 0.975
    window.controller.running = ("water textures",)
    window.refresh()
    QApplication.processEvents()
    height = window.height()
    status_height = window.status.height()

    window.controller.running = (
        "water textures",
        "biomes and rivers",
        "identities",
        "script remap",
        "spline network",
    )
    window.refresh()
    QApplication.processEvents()

    assert window.height() == height
    assert window.status.height() == status_height
    assert not window.status.wordWrap()
    assert window.bar.value() == 98
    assert window.bar.text() == "98%"
    assert "98 %" in window.world_list.item(0).text()

    window.controller.phase = Phase.IDLE
    window.controller.task = None
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_generation_failure_wraps_and_retry_uses_a_new_seed(
    tmp_path: Path, fake_export: Exporter, monkeypatch: pytest.MonkeyPatch
) -> None:
    window = _window(tmp_path, fake_export)
    controller = window.controller
    controller.install = False
    _ = controller.set_seed("17")
    old_settings = controller.world_code().settings()

    def broken(request: service.Request, progress: Progress | None = None) -> service.Result:
        del request, progress
        cause = SeaError("Lane rnw_sea_01445 is not deep ocean")
        message = "export failed"
        raise ValueError(message) from cause

    controller.generator = broken
    window.resize(1080, 760)
    window.show()
    window.generate_button.click()
    pump(lambda: controller.phase is Phase.FAILED)
    QApplication.processEvents()
    assert window.failure_details.isVisible()
    assert not window.failure_details.geometry().intersects(window.bar.geometry())
    assert "consistent ocean" in window.failure_details.toPlainText()
    assert "rnw_sea_01445" in window.failure_details.toPlainText()
    assert window.retry_button.isVisible()
    controller.message = "Long detail " * 1000
    window.refresh()
    QApplication.processEvents()
    assert window.failure_details.verticalScrollBar().maximum() > 0
    assert (window.width(), window.height()) == (1080, 760)
    monkeypatch.setattr("rnw.gui.controller.random_seed", lambda: 17)
    window.retry_button.click()
    pump(lambda: controller.phase is Phase.FAILED and controller.runs == 2)
    assert controller.seed == 18
    assert controller.world_code().settings() == old_settings
    assert (window.width(), window.height()) == (1080, 760)
    _ = window.close()


@pytest.mark.usefixtures("application")
@pytest.mark.parametrize("language", sorted(LANGUAGE_NAMES))
def test_every_language_fits_the_smallest_supported_window(
    tmp_path: Path, fake_export: Exporter, language: str
) -> None:
    """Translations run longer than English; none may widen the window or cut a button (L1)."""
    set_language(language)
    try:
        window = _window(tmp_path, fake_export)
        window.resize(1080, 760)
        window.show()
        QApplication.processEvents()
        assert (window.width(), window.height()) == (1080, 760)
        for button in window.new_page.findChildren(QPushButton):
            if button.isVisibleTo(window):
                assert button.width() >= button.minimumSizeHint().width(), button.text()
        window.controller.task = Task.GENERATE
        window.controller.phase = Phase.FAILED
        window.controller.message = "A detail about the failed world"
        window.refresh()
        QApplication.processEvents()
        assert window.retry_button.isVisible()
        assert window.retry_button.width() >= window.retry_button.minimumSizeHint().width()
        assert (window.width(), window.height()) == (1080, 760)
        window.generate_button.click()
        pump(lambda: window.controller.selected_world() is not None)
        QApplication.processEvents()
        assert (window.width(), window.height()) == (1080, 760)
        _ = window.close()
    finally:
        set_language("english")


@pytest.mark.usefixtures("application")
@pytest.mark.parametrize("language", sorted(LANGUAGE_NAMES))
def test_the_iberian_options_fit_the_smallest_supported_window_in_every_language(
    tmp_path: Path, fake_export: Exporter, language: str
) -> None:
    set_language(language)
    try:
        window = _window(tmp_path, fake_export)
        window.controller.set_continent("africa", enabled=True)
        window.resize(1080, 760)
        window.show()
        QApplication.processEvents()
        assert not window.iberia_required.isVisibleTo(window)
        assert window.iberia_connection.isVisibleTo(window)
        assert window.iberia_strait.isVisibleTo(window)
        assert not window.iberia_strait.isChecked()
        window.iberia_strait.setChecked(True)
        QApplication.processEvents()
        assert window.controller.region_settings("africa").iberia_connection == "strait"
        assert not window.iberia_connection.isChecked()
        assert not window.iberia_required.isVisibleTo(window)
        window.iberia_connection.setChecked(True)
        QApplication.processEvents()
        assert window.controller.region_settings("africa").iberia_connection == "allowed"
        assert not window.iberia_strait.isChecked()
        assert window.iberia_required.isVisibleTo(window)
        window.iberia_required.setChecked(True)
        QApplication.processEvents()
        assert window.controller.region_settings("africa").iberia_connection == "required"
        assert (window.width(), window.height()) == (1080, 760)
        for box in (window.iberia_connection, window.iberia_required, window.iberia_strait):
            assert box.width() >= box.minimumSizeHint().width(), box.text()
        window.iberia_connection.setChecked(False)
        QApplication.processEvents()
        assert window.controller.region_settings("africa").iberia_connection == "off"
        assert not window.iberia_required.isVisibleTo(window)
        assert not window.iberia_strait.isChecked()
        _ = window.close()
    finally:
        set_language("english")


@pytest.mark.usefixtures("application")
@pytest.mark.parametrize("language", sorted(LANGUAGE_NAMES))
def test_the_african_realms_are_chosen_in_the_window_and_fit_in_every_language(
    tmp_path: Path, fake_export: Exporter, language: str
) -> None:
    set_language(language)
    try:
        window = _window(tmp_path, fake_export)
        window.resize(1080, 760)
        window.show()
        QApplication.processEvents()
        boxes = window.realm_boxes
        assert list(boxes) == ["MOR", "ETH", "ZAN", "MAL"]
        offered = [box for tag, box in boxes.items() if tag != "MOR"]  # by the 1337 start
        # Africa is off: nothing of the group shows.
        assert not window.realms_title.isVisibleTo(window)
        assert not any(box.isVisibleTo(window) for box in boxes.values())
        window.controller.set_continent("africa", enabled=True)
        QApplication.processEvents()
        assert window.realms_title.isVisibleTo(window)
        assert window.realms_about.isVisibleTo(window)
        assert all(box.isVisibleTo(window) for box in offered)
        assert not boxes["MOR"].isVisibleTo(window)
        assert not any(box.isChecked() for box in boxes.values())  # none by default
        plain = window.controller.code
        boxes["MAL"].setChecked(True)
        boxes["ETH"].setChecked(True)
        QApplication.processEvents()
        assert window.controller.region_settings("africa").keep == ("ETH", "MAL")
        chosen = window.controller.code
        boxes["MAL"].setChecked(False)
        QApplication.processEvents()
        assert window.controller.region_settings("africa").keep == ("ETH",)
        # A pasted code ticks the boxes it names, and one without realms clears them.
        assert window.controller.use_code(chosen) is None
        QApplication.processEvents()
        assert [box.isChecked() for box in boxes.values()] == [False, True, False, True]
        assert window.controller.use_code(plain) is None
        QApplication.processEvents()
        assert not any(box.isChecked() for box in boxes.values())
        assert (window.width(), window.height()) == (1080, 760)
        for box in boxes.values():
            assert box.width() >= box.minimumSizeHint().width(), box.text()
        assert window.realms_about.height() >= window.realms_about.minimumSizeHint().height()
        window.controller.set_continent("africa", enabled=False)
        QApplication.processEvents()
        assert not window.realms_title.isVisibleTo(window)
        _ = window.close()
    finally:
        set_language("english")


@pytest.mark.usefixtures("application")
def test_the_window_offers_morocco_only_in_the_1444_start(
    tmp_path: Path, fake_export: Exporter
) -> None:
    window = _window(tmp_path, fake_export)
    window.show()
    window.controller.set_continent("africa", enabled=True)
    window.controller.set_value("new_world.scenario", 1)
    QApplication.processEvents()
    morocco = window.realm_boxes["MOR"]
    assert morocco.isVisibleTo(window)
    morocco.setChecked(True)
    QApplication.processEvents()
    assert window.controller.region_settings("africa").keep == ("MOR",)
    window.controller.set_value("new_world.scenario", 0)
    QApplication.processEvents()
    assert not morocco.isVisibleTo(window)
    assert not morocco.isChecked()
    assert window.controller.region_settings("africa").keep == ()
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_the_library_panel_leaves_its_width_to_the_splitter(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """A wide font or an error naming a Windows path wraps or clips; it never widens the window."""
    window = _window(tmp_path, fake_export)
    window.setFont(QFont("Sans Serif", 12))
    window.resize(1080, 760)
    window.show()
    path = r"C:\Users\runneradmin\AppData\Local\rnw\worlds\6rf2nzt4dv\mod\map_data\locations.png"
    window.library_status.setText(
        text(
            "batch_delete_failed", name="Small continents", done=2, message=f"Access denied: {path}"
        )
    )
    window.library_status.show()
    QApplication.processEvents()
    panel = window.world_list.parent()
    assert isinstance(panel, QWidget)
    assert panel.minimumSizeHint().width() == window.world_list.minimumWidth()
    assert (window.width(), window.height()) == (1080, 760)
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_the_new_world_page_shows_types_and_needs_a_game(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """Every world type is offered; without a game, Generate is off and says why."""
    window = _window(tmp_path, fake_export, game=False)
    assert window.stack.currentWidget() is window.new_page
    assert window.type_choice.count() == len(random_types.CHOICES)
    window.type_choice.setCurrentIndex(random_types.CHOICES.index("archipelago"))
    assert window.controller.preset == "archipelago"
    assert window.controller.mode is None
    assert not window.generate_button.isEnabled()
    assert window.problem_line.text() == text("game_missing")
    window.type_choice.setCurrentIndex(1)
    assert window.controller.mode == "chaos"
    assert window.type_choice.currentData() == "chaos"
    assert window.type_about.text() == text("type.chaos.about")
    assert not window.randomize_settings_button.isHidden()
    code, seed = window.controller.code, window.controller.seed
    window.randomize_settings_button.click()
    assert window.controller.code != code
    assert window.controller.seed == seed
    assert decode(window.controller.code).origin == "chaos"
    window.type_choice.setCurrentIndex(0)
    assert window.randomize_settings_button.isHidden()
    assert window.controller.mode == "random"
    assert window.type_about.text() == text("type.random.about")
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_a_slider_changes_the_world_and_its_code(tmp_path: Path, fake_export: Exporter) -> None:
    """Moving a control changes the value, marks it, and the code carries it."""
    window = _window(tmp_path, fake_export)
    controller = window.controller
    before = controller.code
    window.customize_button.setChecked(True)
    row = next(r for r in window.rows if r.control.key == "natives.peasant_peak_permille")
    row.slider.setValue(row.control.position(700))
    pump(lambda: "natives.peasant_peak_permille" in controller.changes)
    assert controller.value("natives.peasant_peak_permille") == row.control.value_at(
        row.control.position(700)
    )
    assert controller.code != before
    assert window.code_edit.text() == controller.code
    assert row.reset.isEnabled()
    row.reset.click()
    pump(lambda: not controller.changes)
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_quick_buttons_set_the_controls_and_follow_the_sliders(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """A button sets its answer, the sliders move with it and a moved slider reads as custom."""
    window = _window(tmp_path, fake_export)
    controller = window.controller
    rows = {row.quick.name: row for row in window.quick_rows}
    assert set(rows) == {"land", "peoples", "states", "empires", "turbulence", "wealth"}
    assert rows["empires"].buttons["seldom"].isChecked()
    assert not rows["empires"].custom.isVisibleTo(window)
    rows["empires"].buttons["often"].click()
    pump(lambda: controller.value("natives.empire_permille") == 800)
    assert rows["empires"].buttons["often"].isChecked()
    assert not rows["empires"].buttons["seldom"].isChecked()
    row = next(r for r in window.rows if r.control.key == "natives.empire_permille")
    assert row.number.value() == 80.0
    row.number.setValue(33.0)
    pump(lambda: controller.quick_level("empires") is None)
    assert not any(button.isChecked() for button in rows["empires"].buttons.values())
    assert rows["empires"].custom.isVisibleTo(window)
    rows["empires"].buttons["never"].click()
    pump(lambda: controller.value("natives.empire_permille") == 0)
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_each_continent_has_its_own_quick_buttons(tmp_path: Path, fake_export: Exporter) -> None:
    """Africa and Oceania ask the questions of America: their buttons appear with the continent,
    set that continent's controls and leave America's alone."""
    window = _window(tmp_path, fake_export)
    controller = window.controller
    assert set(window.regional_quick) == {"africa", "oceania"}
    for box, _rows in window.regional_quick.values():
        assert not box.isVisibleTo(window)
    controller.set_continent("africa", enabled=True)
    pump(lambda: window.regional_quick["africa"][0].isVisibleTo(window))
    assert not window.regional_quick["oceania"][0].isVisibleTo(window)
    rows = {row.quick.name: row for row in window.regional_quick["africa"][1]}
    assert set(rows) == {"land", "peoples", "states", "empires", "turbulence", "wealth"}
    assert rows["turbulence"].buttons["varied"].isChecked()
    assert rows["states"].buttons["normal"].isChecked()
    rows["turbulence"].buttons["turbulent"].click()
    pump(lambda: controller.region_quick_level("africa", "turbulence") == "turbulent")
    assert rows["turbulence"].buttons["turbulent"].isChecked()
    assert not rows["turbulence"].buttons["varied"].isChecked()
    assert controller.region_settings("africa").natives.turbulence_permille == 800
    assert controller.quick_level("turbulence") == "varied"
    assert controller.changes == {}
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_chaos_custom_labels_keep_quick_buttons_aligned(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """Custom values leave the same full-width button area as preset values."""
    window = _window(tmp_path, fake_export)
    window.show()
    try:
        window.type_choice.setCurrentIndex(1)
        for row in window.quick_rows:
            row.refresh(None, enabled=True)
        QApplication.processEvents()
        rows = window.quick_rows
        assert all(row.custom.isVisibleTo(window) for row in rows)
        right_edges = [list(row.buttons.values())[-1].geometry().right() for row in rows]
        assert len(set(right_edges)) == 1
        chaos_edges = [
            (next(iter(row.buttons.values())).geometry().left(), edge)
            for row, edge in zip(rows, right_edges, strict=True)
        ]
        window.type_choice.setCurrentIndex(0)
        QApplication.processEvents()
        assert all(not row.custom.isVisibleTo(window) for row in rows)
        assert chaos_edges == [
            (
                next(iter(row.buttons.values())).geometry().left(),
                list(row.buttons.values())[-1].geometry().right(),
            )
            for row in rows
        ]
    finally:
        _ = window.close()


@pytest.mark.usefixtures("application")
def test_a_made_world_opens_hidden_and_shows_when_the_setting_says_so(
    tmp_path: Path, fake_export: Exporter
) -> None:
    window = _window(tmp_path, fake_export)
    controller = window.controller
    window.generate_button.click()
    pump(lambda: controller.phase is Phase.FINISHED and bool(controller.worlds))
    pump(lambda: window.stack.currentWidget() is window.world_page)
    assert window.world_list.count() == 2
    assert window.preview_caption.text().startswith(text("preview_hidden"))
    # The box says "covered": a new world is covered, and clearing the box shows it.
    assert window.world_lobby_cover.isChecked()
    window.world_lobby_cover.setChecked(False)
    pump(lambda: window.preview_caption.text().startswith(text("preview_shown")))
    assert window.remove_button.isVisible() or not window.isVisible()
    window.world_list.setCurrentRow(0)
    pump(lambda: controller.selection == NEW)
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_new_world_visibility_is_a_default_and_leaves_the_existing_world_hidden(
    tmp_path: Path, fake_export: Exporter
) -> None:
    window = _window(tmp_path, fake_export)
    window.generate_button.click()
    pump(lambda: window.controller.phase is Phase.FINISHED)
    [first] = window.controller.worlds
    window.controller.select(NEW)
    pump(lambda: window.stack.currentWidget() is window.new_page)
    # Covering is the default; clearing the box makes new worlds shown.
    assert window.lobby_cover.isChecked()
    assert not window.controller.preferences.show_new_world
    window.lobby_cover.setChecked(False)
    assert window.controller.preferences.show_new_world
    assert not window.controller.shown(first)
    window.controller.randomize()
    window.generate_button.click()
    pump(lambda: window.controller.phase is Phase.FINISHED)
    second = window.controller.selected_world()
    assert second is not None
    assert window.controller.shown(second)
    assert not window.controller.shown(first)
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_a_missing_cover_keeps_the_visibility_checkbox_and_reports_the_problem(
    tmp_path: Path, fake_export: Exporter
) -> None:
    window = _window(tmp_path, fake_export)
    window.generate_button.click()
    pump(lambda: window.controller.phase is Phase.FINISHED)
    # A new world is covered: wait until the box shows it before clicking.
    pump(window.world_lobby_cover.isChecked)
    world = window.controller.selected_world()
    assert world is not None
    cover = library.folder(window.controller.data, world) / COVER_COPY
    for path in cover.rglob("*"):
        if path.is_file():
            path.unlink()
    window.world_lobby_cover.click()
    assert window.world_lobby_cover.isChecked()
    assert "cover" in window.world_notice.text()
    assert "missing" in window.world_notice.text()
    assert window.controller.task is Task.GENERATE
    assert window.controller.phase is Phase.FINISHED
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_delete_asks_first(
    tmp_path: Path, fake_export: Exporter, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Delete does nothing when the player says no and removes the world on yes."""
    window = _window(tmp_path, fake_export)
    controller = window.controller
    _ = controller.start()
    controller.wait(10)
    pump(lambda: bool(controller.worlds))
    answers = [QMessageBox.StandardButton.No, QMessageBox.StandardButton.Yes]

    def answer(*_args: object, **_kwargs: object) -> QMessageBox.StandardButton:
        return answers.pop(0)

    monkeypatch.setattr(QMessageBox, "question", answer)
    window.delete_button.click()
    assert controller.worlds
    window.delete_button.click()
    controller.wait(10)
    pump(lambda: not controller.worlds)
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_multiple_worlds_can_be_selected_and_removed_from_the_library_panel(
    tmp_path: Path, fake_export: Exporter
) -> None:
    window = _window(tmp_path, fake_export)
    controller = window.controller
    for seed in (11, 22, 33):
        _ = controller.set_seed(str(seed))
        assert controller.start() is None
        controller.wait(10)
        assert controller.phase is Phase.FINISHED
    window.resize(1080, 760)
    window.show()
    window.refresh()
    QApplication.processEvents()
    listing = window.world_list
    first = listing.visualItemRect(listing.item(1)).center()
    second = listing.visualItemRect(listing.item(2)).center()
    third = listing.visualItemRect(listing.item(3)).center()
    QTest.mouseClick(listing.viewport(), Qt.MouseButton.LeftButton, pos=first)
    QTest.mouseClick(
        listing.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ControlModifier, second
    )
    selected = set(window.selected_entries())
    assert len(selected) == 2
    window.refresh()
    assert set(window.selected_entries()) == selected
    # Changing a row's label rebuilds the list and must still preserve the selection.
    world = next(world for world in controller.worlds if world.id in selected)
    assert controller.rename(world, "Renamed") is None
    window.refresh()
    assert set(window.selected_entries()) == selected
    QTest.mouseClick(listing.viewport(), Qt.MouseButton.LeftButton, pos=first)
    QTest.mouseClick(
        listing.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier, third
    )
    assert len(window.selected_entries()) == 3
    window.select_all_button.click()
    assert len(listing.selectedItems()) == 3
    assert NEW not in window.selected_entries()
    assert window.library_remove.isEnabled()
    controller.game = None
    window.refresh()
    window.library_remove.click()
    controller.wait(10)
    assert controller.phase is Phase.FINISHED, controller.message
    window.refresh()
    assert len(controller.worlds) == 3
    assert all(
        controller.placement(world) is library.Placement.CODE_ONLY for world in controller.worlds
    )
    assert not window.library_remove.isEnabled()
    assert window.library_delete.isEnabled()
    assert len(window.selected_entries()) == 3
    assert window.library_status.text() == text("batch_removed")
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_bulk_delete_confirms_the_selected_names_once_and_keeps_the_other_world(
    tmp_path: Path, fake_export: Exporter, monkeypatch: pytest.MonkeyPatch
) -> None:
    window = _window(tmp_path, fake_export)
    controller = window.controller
    for seed in (11, 22, 33):
        _ = controller.set_seed(str(seed))
        assert controller.start() is None
        controller.wait(10)
    window.refresh()
    listing = window.world_list
    listing.setCurrentRow(1)
    listing.item(2).setSelected(True)
    selected = set(window.selected_entries())
    assert len(selected) == 2
    kept = next(world for world in controller.worlds if world.id not in selected)
    answers = [QMessageBox.StandardButton.No, QMessageBox.StandardButton.Yes]
    questions: list[str] = []

    def answer(
        _parent: MainWindow, _title: str, question: str, *_args: object
    ) -> QMessageBox.StandardButton:
        questions.append(question)
        return answers.pop(0)

    monkeypatch.setattr(QMessageBox, "question", answer)
    window.library_delete.click()
    assert len(controller.worlds) == 3
    window.library_delete.click()
    controller.wait(10)
    window.refresh()
    assert len(questions) == 2
    assert questions[0] == questions[1]
    assert controller.worlds == [kept]
    assert controller.placement(kept) is library.Placement.IN_GAME
    assert window.library_status.text() == text("batch_deleted")
    assert not window.selected_entries()
    assert not window.library_delete.isEnabled()
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_the_settings_dialog_does_not_compress_path_controls(
    tmp_path: Path, fake_export: Exporter
) -> None:
    window = _window(tmp_path, fake_export)
    controller = window.controller
    controller.games = [GameInstall(tmp_path / ("long game path " * 8), None, "26043558")]
    controller.profiles = [Profile(tmp_path / ("long profile path " * 8), "linux", has_mods=True)]
    dialog = SettingsDialog(window)
    dialog.show()
    QApplication.processEvents()
    for choice in (dialog.game_choice, dialog.profile_choice):
        assert choice.height() >= choice.sizeHint().height()
    assert dialog.width() <= 800
    _ = dialog.close()
    _ = window.close()


def test_gui_self_test_does_not_migrate_the_players_library(tmp_path: Path) -> None:
    data = tmp_path / "players-library"
    world = library.World("legacy", "code", "continents", 42, "0.9.23", "26043558", 0, 0.0)
    library.save(data, world)
    record = library.folder(data, world) / library.RECORD
    before = record.read_bytes()
    result = subprocess.run(
        [sys.executable, "-m", "rnw.gui", "--self-test"],
        env={**os.environ, "RNW_DATA": str(data), "QT_QPA_PLATFORM": "offscreen"},
        check=False,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert record.read_bytes() == before


@pytest.mark.usefixtures("application")
def test_a_world_page_says_whether_it_comes_out_the_same_and_checks_on_request(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """The record's sentence is on the page; Check runs and its answer replaces the sentence."""
    window = _window(tmp_path, fake_export)
    controller = window.controller

    def checker(
        world: World,
        *,
        game: GameInstall,
        data: Path,
        progress: Progress | None = None,
        algorithms: Collection[int] | None = None,
    ) -> service.Check:
        del world, game, data, progress, algorithms
        return service.Check(Verdict.IDENTICAL, True, [], [], 1.0)  # noqa: FBT003

    controller.checker = checker
    window.generate_button.click()
    pump(lambda: controller.phase is Phase.FINISHED and bool(controller.worlds))
    pump(lambda: window.stack.currentWidget() is window.world_page)
    assert "byte for byte" in window.details["reproduce"].text()
    pump(window.check_button.isEnabled)
    window.check_button.click()
    pump(lambda: controller.phase is Phase.FINISHED and controller.task is Task.CHECK)
    pump(lambda: "match byte for byte" in window.details["reproduce"].text())
    controller.game = None
    controller.refresh_library()
    pump(lambda: not window.check_button.isEnabled())
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_the_buttons_make_a_version_of_the_world_and_the_list_shows_it_below(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """New peoples makes a version on the same land; it is listed indented, with a way back."""
    window = _window(tmp_path, fake_export)
    controller = window.controller
    window.generate_button.click()
    pump(lambda: controller.phase is Phase.FINISHED and bool(controller.worlds))
    pump(lambda: window.stack.currentWidget() is window.world_page)
    window.peoples_button.click()
    pump(lambda: controller.phase is Phase.FINISHED and len(controller.worlds) == 2)
    pump(lambda: window.world_list.count() == 3)
    assert window.world_list.item(2).text().startswith("↳ ")
    assert text("part.peoples") in window.world_list.item(2).text()
    pump(lambda: window.parent_button.isVisible() or not window.isVisible())
    window.parent_button.click()
    pump(lambda: not getattr(controller.selected_world(), "parent", "x"))
    window.edit_button.click()
    pump(lambda: controller.selection == NEW)
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_the_version_buttons_of_a_world_of_another_epoch_are_off_and_the_page_says_why(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """W3: new peoples, new resources and *Same land* are off for a world another epoch made, with
    the reason under *Versions* and on each button; *New world with these settings* stays on."""
    window = _window(tmp_path, fake_export)
    controller = window.controller
    window.generate_button.click()
    pump(lambda: controller.phase is Phase.FINISHED and bool(controller.worlds))
    pump(lambda: window.stack.currentWidget() is window.world_page)
    pump(window.peoples_button.isEnabled)
    assert window.versions_note.isHidden()
    assert window.edit_button.toolTip() == text("edit_same_land_tip")
    older = made_by_older_generator(controller.data, controller.worlds[0])
    controller.refresh_library()
    problem = controller.version_problem(older)
    assert problem is not None
    pump(lambda: not window.peoples_button.isEnabled())
    assert not window.resources_button.isEnabled()
    assert not window.edit_button.isEnabled()
    assert window.like_button.isEnabled()
    assert not window.versions_note.isHidden()
    assert window.versions_note.text() == problem
    for button in (window.peoples_button, window.resources_button, window.edit_button):
        assert button.toolTip() == problem
    window._edit()  # pyright: ignore[reportPrivateUsage]
    assert window.world_notice.text() == problem
    assert controller.selection == older.id
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_the_window_names_the_version_it_is_making_and_goes_on_when_it_is_done(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """W2: the line under the world needs words for every kind of work; ``task.reroll`` had none."""
    release, working = threading.Event(), threading.Event()
    window = _window(tmp_path, fake_export)
    controller = window.controller

    def generator(request: service.Request, progress: Progress | None = None) -> service.Result:
        if request.part:
            working.set()
            assert release.wait(30)
        return service.generate(request, progress, fake_export)

    controller.generator = generator
    window.generate_button.click()
    pump(lambda: controller.phase is Phase.FINISHED and bool(controller.worlds))
    pump(lambda: window.stack.currentWidget() is window.world_page)
    window.peoples_button.click()
    pump(working.is_set)
    pump(lambda: text("task.reroll") in window.task_line.text())
    release.set()
    # The version is made for real after the release; a loaded Windows runner needs more than 10 s.
    pump(lambda: controller.phase is Phase.FINISHED and len(controller.worlds) == 2, timeout=90.0)
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_the_maps_tab_is_covered_until_revealed_and_then_draws_layers_and_answers(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """Covered by default; Reveal draws the map; layers, hover, search and saving work."""
    window = _window(tmp_path, fake_export)
    controller = window.controller
    window.generate_button.click()
    pump(lambda: controller.phase is Phase.FINISHED and bool(controller.worlds))
    pump(lambda: window.stack.currentWidget() is window.world_page)
    maps = window.maps
    assert maps.pages.currentIndex() == 0
    assert maps.reveal_button.isVisibleTo(maps)
    assert maps.picture() is None
    maps.reveal_button.click()
    pump(lambda: maps.pages.currentIndex() == 1)
    assert maps.picture() is None, "the maps are drawn only when their tab is chosen"
    window.world_tabs.setCurrentWidget(maps)
    pump(lambda: maps.picture() is not None and maps.idle())
    assert "countries" in maps.summary.text()
    for layer in ("countries", "cultures", "religions", "resources", "development", "land"):
        maps.select_layer(layer)
        pump(maps.idle)
        assert maps.layer == layer
        assert maps.legend_list.count() > 0
    first = maps.picture()
    maps.search.setText("aland")
    pump(lambda: maps.results.count() > 0)
    maps.results.setCurrentRow(0)
    pump(maps.idle)
    marked = maps.picture()
    assert first is not None
    assert marked is not None
    assert not (first == marked).all()
    maps.search.setText("")
    pump(lambda: maps.results.count() == 0)
    maps.show_facts_at(5, 5)
    assert maps.facts.text()
    maps.clear_facts()
    assert maps.facts.text() == text("facts_hint")
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_map_drawing_keeps_only_the_latest_request_and_leaves_the_event_loop_free(
    tmp_path: Path, fake_export: Exporter, monkeypatch: pytest.MonkeyPatch
) -> None:
    window = _window(tmp_path, fake_export)
    controller = window.controller
    window.generate_button.click()
    pump(lambda: controller.phase is Phase.FINISHED and bool(controller.worlds))
    pump(lambda: window.stack.currentWidget() is window.world_page)
    maps = window.maps
    maps.reveal_button.click()
    pump(lambda: maps.pages.currentIndex() == 1)
    started, release = threading.Event(), threading.Event()
    layers: list[str] = []
    original = maps_module.carry_out

    def draw(order: maps_module.Order) -> maps_module.Drawn:
        layers.append(order.layer)
        started.set()
        assert release.wait(10)
        return original(order)

    monkeypatch.setattr(maps_module, "carry_out", draw)
    try:
        window.world_tabs.setCurrentWidget(maps)
        assert started.wait(10)
        maps.select_layer("countries")
        maps.select_layer("cultures")
        maps.select_layer("resources")
        QApplication.processEvents()
        assert not maps.idle()
        assert maps.loading.isVisibleTo(maps)
    finally:
        release.set()
    pump(maps.idle)
    assert layers == ["land", "resources"]
    assert maps.layer == "resources"
    assert maps.picture() is not None
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_the_maps_isolate_pin_show_tribes_and_save_what_is_drawn(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """A legend entry shows alone; Show tribes redraws; a click pins and unpins a card; the
    saved picture is the whole lens as drawn."""
    window = _window(tmp_path, fake_export)
    controller = window.controller
    window.generate_button.click()
    pump(lambda: controller.phase is Phase.FINISHED and bool(controller.worlds))
    pump(lambda: window.stack.currentWidget() is window.world_page)
    maps = window.maps
    maps.reveal_button.click()
    pump(lambda: maps.pages.currentIndex() == 1)
    window.world_tabs.setCurrentWidget(maps)
    maps.select_layer("countries")
    pump(lambda: maps.idle() and maps.legend_list.count() > 0)
    plain = maps.picture()
    entry = next(
        item
        for row in range(maps.legend_list.count())
        if (item := maps.legend_list.item(row)).text().startswith("Aland")
    )
    maps.legend_list.itemClicked.emit(entry)
    pump(maps.idle)
    alone = maps.picture()
    assert plain is not None
    assert alone is not None
    assert not (plain == alone).all()
    assert maps.chip.isVisibleTo(maps)
    maps.tribes_box.setChecked(True)
    pump(maps.idle)
    assert maps.picture() is not None
    found = controller.atlas(controller.worlds[0])
    assert found is not None
    rows, columns = np.nonzero(found.labels == int(found.countries[0].capital) + 1)
    pinned = maps.card.isVisibleTo(maps)
    maps.map_view.clicked.emit(int(rows[0]), int(columns[0]))
    assert maps.card.isVisibleTo(maps) is not pinned
    # The rules line names the base game's region when the world names the region otherwise.
    rule = mapstyle.rules(found, maps._words)[int(found.countries[0].capital)]  # pyright: ignore[reportPrivateUsage]
    tips = {label.toolTip() for label in maps.card.findChildren(QLabel)}
    assert (text("card.rule_tip", region=rule) in tips) is bool(rule)
    maps.map_view.clicked.emit(int(rows[0]), int(columns[0]))
    assert maps.card.isVisibleTo(maps) is pinned
    drawn = maps.drawn_image()
    assert drawn is not None
    assert (drawn.height(), drawn.width()) == found.size
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_the_library_filters_by_words_and_by_view(tmp_path: Path, fake_export: Exporter) -> None:
    """Filter worlds and the In the game / Favourite views hide entries; New world stays."""
    window = _window(tmp_path, fake_export)
    controller = window.controller
    window.generate_button.click()
    pump(lambda: controller.phase is Phase.FINISHED and bool(controller.worlds))
    pump(lambda: window.world_list.count() > 1)
    rows = window.world_list.count()
    window.library_filter.setText("no such world")
    assert all(window.world_list.item(row).isHidden() for row in range(1, rows))
    assert not window.world_list.item(0).isHidden()
    window.library_filter.setText("")
    window.library_view.setCurrentIndex(window.library_view.findData("starred"))
    assert all(window.world_list.item(row).isHidden() for row in range(1, rows))
    window.library_view.setCurrentIndex(window.library_view.findData("all"))
    assert not window.world_list.item(1).isHidden()
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_pictures_are_saved_and_two_worlds_are_compared(
    tmp_path: Path, fake_export: Exporter, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Save picture writes the chosen file; Compare needs two revealed worlds and then opens."""
    window = _window(tmp_path, fake_export)
    controller = window.controller
    window.generate_button.click()
    pump(lambda: controller.phase is Phase.FINISHED and bool(controller.worlds))
    pump(lambda: window.stack.currentWidget() is window.world_page)
    target = tmp_path / "saved.png"

    def chosen(*_arguments: object, **_keywords: object) -> tuple[str, str]:
        return str(target), "PNG (*.png)"

    monkeypatch.setattr(QFileDialog, "getSaveFileName", chosen)
    window.save_button.click()
    assert target.is_file()
    assert "saved.png" in window.world_notice.text()
    window.compare_button.click()
    assert text("compare_need_two") in window.world_notice.text()
    controller.set_show_new_world(True)
    [only] = controller.worlds
    entries = [("one", controller.atlas(only)), ("two", controller.atlas(only))]
    assert all(found is not None for _name, found in entries)
    dialog = CompareDialog(window, [(name, found) for name, found in entries if found], "land")
    dialog.lens_choice.setCurrentIndex(1)
    assert len(dialog.views) == 2
    dialog.choices[1].setCurrentIndex(0)
    _ = dialog.close()
    _ = window.close()


@pytest.mark.usefixtures("application")
@pytest.mark.filterwarnings("ignore::DeprecationWarning")
def test_world_files_are_written_opened_and_dropped_on_the_window(
    tmp_path: Path, fake_export: Exporter, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Save world file writes it; Open takes it into a second library; a drop does the same."""
    first = _window(tmp_path / "one", fake_export)
    first.generate_button.click()
    pump(lambda: first.controller.phase is Phase.FINISHED and bool(first.controller.worlds))
    pump(lambda: first.stack.currentWidget() is first.world_page)
    target = tmp_path / "w.rnworld"
    answer = {"path": str(target)}

    def chosen(*_arguments: object, **_keywords: object) -> tuple[str, str]:
        return answer["path"], ""

    monkeypatch.setattr(QFileDialog, "getSaveFileName", chosen)
    first.export_button.click()
    assert target.is_file()
    assert "w.rnworld" in first.world_notice.text()
    second = _window(tmp_path / "two", fake_export)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", chosen)
    second.open_file_button.click()
    pump(lambda: bool(second.controller.worlds))
    assert second.world_notice.text() == text("imported")
    bad = tmp_path / "bad.rnworld"
    _ = bad.write_bytes(b"x")
    warned: list[str] = []

    def warn(_parent: object, _title: str, message: str) -> QMessageBox.StandardButton:
        warned.append(message)
        return QMessageBox.StandardButton.Ok

    monkeypatch.setattr(QMessageBox, "warning", warn)
    answer["path"] = str(bad)
    second.open_file_button.click()
    assert warned
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(target))])
    third = _window(tmp_path / "three", fake_export)
    event = QDragEnterEvent(
        QPoint(5, 5),
        Qt.DropAction.CopyAction,
        mime,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    third.dragEnterEvent(event)
    assert event.isAccepted()
    drop = QDropEvent(
        QPointF(5, 5),
        Qt.DropAction.CopyAction,
        mime,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    third.dropEvent(drop)
    pump(lambda: bool(third.controller.worlds))
    text_mime = QMimeData()
    text_mime.setText("RNW1-0426C-SYW6B-MW73Y-C004H-0037F-87G")
    code_event = QDragEnterEvent(
        QPoint(5, 5),
        Qt.DropAction.CopyAction,
        text_mime,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    third.dragEnterEvent(code_event)
    assert code_event.isAccepted()
    other_mime = QMimeData()
    other_mime.setText("hello")
    plain = QDragEnterEvent(
        QPoint(5, 5),
        Qt.DropAction.CopyAction,
        other_mime,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    third.dragEnterEvent(plain)
    assert not plain.isAccepted()
    for window in (first, second, third):
        _ = window.close()


@pytest.mark.usefixtures("application")
def test_ocean_option_says_recommended_and_explains_in_a_tooltip(
    tmp_path: Path,
    fake_export: Exporter,
) -> None:
    window = _window(tmp_path, fake_export)
    short = text("control.new_world.expand_oceans.about")
    info = text("control.new_world.expand_oceans.info")
    assert short == "Recommended"
    # The advice points at the control that replaces unticking the option.
    assert text("control.new_world.centre_permille") in info
    assert window.ocean_help.text() == "ⓘ"
    for widget in (window.expand_oceans, window.ocean_help):
        tip = widget.toolTip()
        assert escape(info.split("\n\n")[0]) in tip
        assert escape(info.split("\n\n")[1]) in tip
    # The explanation wraps instead of running as one line.
    assert "<table" in window.ocean_help.toolTip()
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_ocean_checkbox_is_in_the_world_code_and_follows_pasted_codes(
    tmp_path: Path,
    fake_export: Exporter,
) -> None:
    window = _window(tmp_path, fake_export)
    assert window.expand_oceans.isChecked()
    window.expand_oceans.click()
    assert decode(window.controller.code).settings().new_world.expand_oceans == 0
    code = encode(new_code("continents", 123))
    assert window.controller.use_code(code) is None
    assert window.expand_oceans.isChecked()
    assert decode(window.controller.code).settings().new_world.expand_oceans == 1
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_the_reveal_checkbox_is_off_by_default_travels_in_the_code_and_explains_itself(
    tmp_path: Path,
    fake_export: Exporter,
) -> None:
    window = _window(tmp_path, fake_export)
    assert not window.reveal_at_start.isChecked()
    assert text("control.new_world.reveal_at_start.about") == "For multiplayer"
    info = text("control.new_world.reveal_at_start.info")
    for widget in (window.reveal_at_start, window.reveal_help):
        assert escape(info) in widget.toolTip()
    window.reveal_at_start.click()
    assert decode(window.controller.code).settings().new_world.reveal_at_start == 1
    # A pasted code with the setting off, and one with it on, both set the box.
    assert window.controller.use_code(encode(new_code("continents", 123))) is None
    assert not window.reveal_at_start.isChecked()
    on = new_code("continents", 123, {"new_world": {"reveal_at_start": 1}})
    assert window.controller.use_code(encode(on)) is None
    assert window.reveal_at_start.isChecked()
    # It is not an Advanced slider as well.
    assert not any(row.control.field == "reveal_at_start" for row in window.rows)
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_the_real_americas_checkbox_is_offered_by_omerika_and_hides_what_it_makes_void(
    tmp_path: Path,
    fake_export: Exporter,
) -> None:
    window = _window(tmp_path, fake_export)
    window.show()
    window.controller.set_preset("omerika")
    window._refresh_new()  # pyright: ignore[reportPrivateUsage]
    assert window.keep_box.isVisible()
    assert not window.keep_geography.isChecked()
    assert window.expand_oceans.isVisible()
    window.keep_geography.click()
    assert decode(window.controller.code).settings().new_world.keep_geography == 1
    # No ocean to expand, no New World to cover, no land to sketch and none of the land settings.
    assert not window.expand_oceans.isVisible()
    assert not window.visibility_box.isVisible()
    assert not window.land_tools.sketch_button.isEnabled()
    assert not window.land_tools.editor_button.isEnabled()
    assert window.land_tools.rows["america"].isHidden()
    assert window.control_sections["land"].isHidden()
    assert window.control_sections["omerika"].isHidden()
    assert not window.control_sections["peoples"].isHidden()
    hidden = {row.quick.name for row in window.quick_rows if not row.shown}
    assert hidden == {"land", "wealth"}
    # Another world type does not offer it, and the box follows a pasted code.
    assert window.controller.use_code(encode(new_code("continents", 123))) is None
    assert not window.keep_box.isVisible()
    assert window.expand_oceans.isVisible()
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_about_dialog_and_header_button(tmp_path: Path, fake_export: Exporter) -> None:
    window = _window(tmp_path, fake_export)
    assert window.about_button.text() == text("about")
    assert window.about_button.toolTip() == text("about_tip")
    dialog = AboutDialog(window)
    dialog.show()
    QApplication.processEvents()
    assert TITLE in dialog.windowTitle()
    labels = dialog.findChildren(QLabel)
    texts = " ".join(lbl.text() for lbl in labels)
    assert "https://github.com/Sir-Starch/eu5-random-new-world" in texts
    assert "https://github.com/Sir-Starch/eu5-random-new-world/issues" in texts
    assert "CHANGELOG.md" in texts
    assert "docs" in texts
    _ = dialog.close()
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_update_dialog_and_settings_toggle(
    tmp_path: Path, fake_export: Exporter, monkeypatch: pytest.MonkeyPatch
) -> None:
    window = _window(tmp_path, fake_export)
    settings = SettingsDialog(window)
    assert settings.update_notice_box.isChecked() is True
    settings.update_notice_box.setChecked(False)
    assert window.controller.preferences.update_notice is False
    settings.update_notice_box.setChecked(True)
    assert window.controller.preferences.update_notice is True
    _ = settings.close()

    dialog = UpdateDialog(window, window.controller)
    dialog.show()
    QApplication.processEvents()
    assert __version__ in dialog.windowTitle()
    labels = " ".join(lbl.text() for lbl in dialog.findChildren(QLabel))
    assert __version__ in labels
    assert text("update.summary") in labels
    assert any(btn.text() == text("update.patch_notes") for btn in dialog.findChildren(QPushButton))
    assert RELEASE_NOTES_URL.endswith(f"/v{__version__}")
    dialog.update_notice_box.setChecked(False)
    assert window.controller.preferences.update_notice is False
    _ = dialog.close()

    opened: list[str] = []

    def fake_exec(self: UpdateDialog) -> int:
        opened.append(self.windowTitle())
        return 0

    monkeypatch.setattr(UpdateDialog, "exec", fake_exec)
    window.show_startup_notices()
    assert opened == []
    assert preferences.load(window.controller.data).seen_version == __version__
    _ = window.close()

    upgraded_root = tmp_path / "upgraded"
    preferences.save(
        upgraded_root / "data",
        preferences.Preferences(update_notice=True, seen_version="1.3.0"),
    )
    upgraded = _window(upgraded_root, fake_export)
    upgraded.show_startup_notices()
    assert len(opened) == 1
    assert upgraded.controller.update_notice_pending is False
    assert preferences.load(upgraded.controller.data).seen_version == __version__
    _ = upgraded.close()


@pytest.mark.usefixtures("application")
def test_preview_view_zooms_drags_and_fits(application: QApplication) -> None:
    view = PreviewView()
    view.resize(800, 280)
    image = QImage(2048, 1024, QImage.Format.Format_RGB32)
    image.fill(0xFF0000)
    view.show_image(image, "test_preview")
    initial_scale = view.transform().m11()
    assert initial_scale > 0

    # Zoom in via wheel
    wheel = QWheelEvent(
        QPoint(100, 100),
        view.mapToGlobal(QPoint(100, 100)),
        QPoint(0, 0),
        QPoint(0, 120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,  # noqa: FBT003
    )
    view.wheelEvent(wheel)
    zoomed_scale = view.transform().m11()
    assert zoomed_scale > initial_scale

    # Zoom in more to enable scrollbars for dragging
    for _ in range(3):
        view.wheelEvent(wheel)

    hbar = view.horizontalScrollBar()
    vbar = view.verticalScrollBar()
    assert hbar.maximum() > 0
    assert vbar.maximum() > 0
    h_before, v_before = hbar.value(), vbar.value()

    pos1 = QPoint(200, 200)
    pos2 = QPoint(150, 150)
    press = QMouseEvent(
        QMouseEvent.Type.MouseButtonPress,
        pos1,
        view.viewport().mapToGlobal(pos1),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    _ = application.sendEvent(view.viewport(), press)
    move = QMouseEvent(
        QMouseEvent.Type.MouseMove,
        pos2,
        view.viewport().mapToGlobal(pos2),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    _ = application.sendEvent(view.viewport(), move)
    release = QMouseEvent(
        QMouseEvent.Type.MouseButtonRelease,
        pos2,
        view.viewport().mapToGlobal(pos2),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
    )
    _ = application.sendEvent(view.viewport(), release)
    assert (hbar.value(), vbar.value()) != (h_before, v_before)

    # Double click resets fit
    dbl = QMouseEvent(
        QMouseEvent.Type.MouseButtonDblClick,
        pos1,
        view.mapToGlobal(pos1),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    view.mouseDoubleClickEvent(dbl)
    reset_scale = view.transform().m11()
    assert abs(reset_scale - initial_scale) < 1e-4


@pytest.mark.usefixtures("application")
def test_resource_sliders_save_independently_in_the_world_code_and_reset(
    tmp_path: Path, fake_export: Exporter
) -> None:
    """The classic window uses the resource controls, with independent values and reset."""
    window = _window(tmp_path, fake_export)
    window.customize_button.setChecked(True)
    rows = {row.control.field: row for row in window.rows if row.control.section == "resources"}
    assert set(rows) == set(ALL_RESOURCE_FIELDS)
    rows["maize"].slider.setValue(0)
    rows["iron"].number.setValue(3)
    pump(lambda: window.controller.value("resources.iron") == 3000)
    settings = decode(window.controller.code).settings()
    assert (settings.resources.maize, settings.resources.iron, settings.resources.fish) == (
        0,
        3000,
        1000,
    )
    rows["maize"].reset.click()
    pump(lambda: window.controller.value("resources.maize") == 1000)
    assert window.controller.value("resources.iron") == 3000
    window.reset_all.click()
    pump(lambda: not window.controller.changes)
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_wall_shape_controls_appear_when_the_wall_is_selected(
    tmp_path: Path, fake_export: Exporter
) -> None:
    window = _window(tmp_path, fake_export)
    try:
        assert window.control_sections["wall"].isHidden()
        window.controller.set_preset("wall")
        assert not window.control_sections["wall"].isHidden()
        toggle = next(row for row in window.rows if row.control.field == "wall_allow_gaps")
        assert toggle.check is not None
        toggle.check.setChecked(False)
        assert not decode(window.controller.code).settings().new_world.wall_allow_gaps
        row = next(row for row in window.rows if row.control.field == "wall_width_permille")
        row.number.setValue(11.0)
        assert window.controller.value(row.control.key) == 110
        assert decode(window.controller.code).settings().new_world.wall_width_permille == 110
    finally:
        _ = window.close()


@pytest.mark.usefixtures("application")
def test_classic_history_uses_common_facts_and_place_links() -> None:
    built = history_atlas(project_start(inputs_for(divided_valley())))
    reader = Reader(built, "english", atlas.pretty)
    panel = maps_module.MapsPanel()
    panel.show_world(built, revealed=False, history=reader)
    assert panel.pages.currentIndex() == 0
    assert not panel.card.isVisible()
    panel.show_world(built, revealed=True, history=reader)
    panel.map_view.clicked.emit(0, 0)
    button = next(
        button
        for button in panel.card.findChildren(QPushButton)
        if button.text() == text("history.title")
    )
    seen: list[str] = []

    def inspect() -> None:
        dialog = QApplication.activeModalWidget()
        if not isinstance(dialog, QDialog):
            return
        seen.extend(label.text() for label in dialog.findChildren(QLabel))
        links = [
            button
            for button in dialog.findChildren(QPushButton)
            if button.text() == reader.name(built.names[1])
        ]
        if links:
            links[0].click()
        else:
            dialog.reject()

    QTimer.singleShot(0, inspect)
    button.click()
    assert "Society in 1337" in seen
    assert "Chronicle" in seen
    assert "Regional history" in seen
    assert any(line.startswith("Government: ") and "Technology" not in line for line in seen)
    assert not any(
        line.startswith(("Centralization:", "Authority:", "Livelihood:")) for line in seen
    )
    assert any(
        reader.name(built.names[1]) in label.text() for label in panel.card.findChildren(QLabel)
    )
    _ = panel.close()


@pytest.mark.usefixtures("application")
def test_classic_world_resources_switches_and_extra_boxes_follow_epoch(
    tmp_path: Path, fake_export: Exporter
) -> None:
    window = _window(tmp_path, fake_export)
    try:
        window.controller.set_experimental(on=True)
        window.controller.set_continent("oceania", enabled=True)
        assert not window.american_world_resources.isHidden()
        assert window.american_extra_resources is not None
        assert not window.american_extra_resources.isHidden()
        _, oceania_check = window.regional_world_resources["oceania"]
        assert not oceania_check.isHidden()
        assert not window.regional_extra_resources["oceania"].isHidden()

        window.world_resources.setChecked(True)
        oceania_check.setChecked(True)
        assert window.controller.value("new_world.world_resources") == 1
        assert window.controller.region_settings("oceania").new_world.world_resources == 1

        assert window.controller.set_algorithm(64) is None
        assert window.american_world_resources.isHidden()
        assert window.american_extra_resources.isHidden()
        assert window.regional_world_resources["oceania"][0].isHidden()
        assert window.regional_extra_resources["oceania"].isHidden()
    finally:
        _ = window.close()


def _pick_first_land(window: MainWindow, world: library.World) -> None:
    """Search the edit tab for the first ordinary-land location of the world and select it."""
    controller = window.controller
    found = controller.atlas(world)
    assert found is not None
    land = next(
        cell
        for cell in range(found.cells)
        if found.kinds.tolist()[cell] == atlas.KINDS.index("land")
    )
    window.edit_panel.query.setText(controller.words(found).name(found.names[land])[:3])
    assert window.edit_panel.found.count() >= 1
    window.edit_panel.found.setCurrentRow(0)
    window.edit_panel.found.item(0).setSelected(True)


@pytest.mark.usefixtures("application")
def test_the_edit_tab_marks_renames_discards_and_applies(tmp_path: Path) -> None:
    """Find a location by name, mark it with a raw material, rename its places, see them wait in
    the list, take them back, and make a version of the world with them."""
    window = _window(tmp_path, FakeExport())
    controller = window.controller
    window.generate_button.click()
    pump(lambda: controller.phase is Phase.FINISHED and bool(controller.worlds))
    pump(lambda: window.stack.currentWidget() is window.world_page)
    panel = window.edit_panel
    assert window.world_tabs.tabText(2) == text("tab.edit")
    assert panel.problem.isVisibleTo(panel), "a covered world has nothing to edit yet"
    world = controller.selected_world()
    assert world is not None
    folder = library.folder(controller.data, world)
    document, labels = atlas.to_files(synthetic_atlas())
    _ = (folder / atlas.JSON_FILE).write_bytes(document)
    _ = (folder / atlas.LABELS_FILE).write_bytes(labels)
    window.maps.reveal_button.click()
    pump(lambda: not panel.problem.isVisibleTo(panel))
    _pick_first_land(window, world)
    panel.material.setCurrentIndex(panel.material.findData("iron"))
    panel.mark_button.click()
    draft = controller.edit_draft(world)
    assert draft is not None
    assert list(draft.materials.values()) == ["iron"]
    pump(lambda: panel.pending.count() == 1)
    assert "Iron" in panel.pending.item(0).text()
    assert panel.apply_button.isEnabled()
    location = panel.name_edits["location"]
    assert location.isEnabled()
    location.setText("Ferro")
    location.editingFinished.emit()
    assert list(draft.names.values()) == ["Ferro"]
    pump(lambda: panel.pending.count() == 2)
    panel.pending.item(1).setSelected(True)
    panel.back_button.click()
    assert not draft.names
    panel.unmark_button.click()
    assert not draft.materials
    assert not panel.apply_button.isEnabled()
    panel.mark_button.click()
    panel.discard_button.click()
    assert not draft.materials
    panel.mark_button.click()
    panel.apply_button.click()
    pump(lambda: controller.phase is Phase.FINISHED and len(controller.worlds) == 2, timeout=90.0)
    version = controller.selected_world()
    assert version is not None
    assert version.id != world.id
    assert controller.held_customs(version) is not None
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_the_edit_tab_offers_the_world_s_files_first_and_keeps_the_players_choice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    window = _window(tmp_path, FakeExport())
    controller = window.controller
    window.generate_button.click()
    pump(lambda: controller.phase is Phase.FINISHED and bool(controller.worlds))
    pump(lambda: window.stack.currentWidget() is window.world_page)
    panel = window.edit_panel
    world = controller.selected_world()
    assert world is not None
    folder = library.folder(controller.data, world)
    document, labels = atlas.to_files(synthetic_atlas())
    _ = (folder / atlas.JSON_FILE).write_bytes(document)
    _ = (folder / atlas.LABELS_FILE).write_bytes(labels)
    window.maps.reveal_button.click()
    pump(lambda: not panel.problem.isVisibleTo(panel))
    assert not panel.how_box.isVisibleTo(panel), "nothing to apply, nothing to choose"
    _pick_first_land(window, world)
    panel.mark_button.click()
    pump(lambda: panel.pending.count() == 1)
    # A world of another release cannot take the marks into its files: it says why, and the
    # world is made again.
    world = controller.selected_world()
    assert world is not None
    assert panel.how_box.isVisibleTo(panel)
    assert not panel.patch_radio.isEnabled()
    assert panel.patch_reason.text() == text("error.patch.build")
    assert panel.rebuild_radio.isChecked()
    monkeypatch.setattr(controller, "edits_patch_problem", lambda _world: None)  # pyright: ignore[reportUnknownLambdaType, reportUnknownArgumentType]
    panel.refresh(world)
    assert panel.patch_radio.isEnabled()
    assert panel.patch_radio.isChecked()
    assert panel.patch_reason.isHidden()
    asked: list[tuple[bool, bool]] = []

    def apply(*, keep_both: bool = False, rebuild: bool = False) -> None:
        asked.append((keep_both, rebuild))

    monkeypatch.setattr(controller, "apply_edits", apply)
    panel.apply_button.click()
    panel.rebuild_radio.click()
    panel.refresh(world)
    assert panel.rebuild_radio.isChecked(), "a refresh keeps what the player chose"
    panel.apply_button.click()
    assert asked == [(False, False), (False, True)]
    _ = window.close()


@pytest.mark.usefixtures("application")
def test_the_resources_group_names_each_family_and_the_names_group_takes_lists(
    tmp_path: Path, fake_export: Exporter
) -> None:
    window = _window(tmp_path, fake_export)
    controller = window.controller
    labels = [label.text() for label in window.control_sections["resources"].findChildren(QLabel)]
    for family in ("food", "luxury", "mines", "gathered", "precious"):
        assert any(text(f"family.{family}") in label for label in labels), family
    box = window.name_lists_box
    box.edits["locations"].setPlainText("Alta\nBeru")
    box.edits["locations"].left.emit()
    assert controller.name_lists.of("locations") == ("Alta", "Beru")
    box.refresh(busy=False)
    assert "(2)" in box.tabs.tabText(0)
    box.edits["provinces"].setPlainText("Nor[te]")
    box.edits["provinces"].left.emit()
    assert not box.note.isHidden()
    assert controller.name_lists.of("provinces") == ()
    box.edits["provinces"].setPlainText("Norte")
    box.edits["provinces"].left.emit()
    assert box.note.isHidden()
    assert controller.name_lists.of("provinces") == ("Norte",)
    box.clear_button.click()
    assert not controller.name_lists
    assert box.edits["locations"].toPlainText() == ""
    _ = window.close()
