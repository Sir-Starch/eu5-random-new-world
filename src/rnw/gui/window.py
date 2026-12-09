"""The main window: draws the controller's state and forwards the buttons to it.

All rules live in ``rnw.gui.controller`` and ``rnw.app``; this module only creates widgets
and keeps them equal to the controller. Work runs on the controller's thread; its changes
reach the window as a signal, so the window itself never waits. A world's picture shows the
New World covered until the player asks to see it.
"""

# Qt windows are built in helper methods; every widget exists once the constructor returns.
# pyright: reportUninitializedInstanceVariable=false

from __future__ import annotations

import math
from datetime import datetime
from html import escape
from pathlib import Path
from typing import TYPE_CHECKING, Final, cast, override

from PySide6.QtCore import QItemSelectionModel, QObject, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (
    QCloseEvent,
    QColor,
    QDesktopServices,
    QFont,
    QIcon,
    QImage,
    QKeySequence,
    QPainter,
    QPainterPath,
    QPixmap,
    QShortcut,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QAbstractSpinBox,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSplitter,
    QStackedWidget,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from rnw import __version__, epoch, parallel, scenarios, worldfile, worldname
from rnw import atlas as atlas_module
from rnw.african_realms import REALMS
from rnw.app import controls, diagnostics, discovery, random_types
from rnw.app import quick as quick_settings
from rnw.app.library import Placement
from rnw.gui.candidates import CandidatesDialog
from rnw.gui.controller import NEW, STRAY, Controller, Phase, Task
from rnw.gui.edit_panel import EditPanel
from rnw.gui.land_editor import LandEditorDialog
from rnw.gui.land_tools import LandTools
from rnw.gui.maps import CompareDialog, MapsPanel
from rnw.gui.name_lists import NameListsBox
from rnw.gui.preview import PreviewView
from rnw.gui.queue_list import QueueList
from rnw.gui.text import LANGUAGE_NAMES, RELEASE_NOTES_URL, TITLE, control_about, grouped, text
from rnw.gui.theme import install as install_theme
from rnw.gui.view import control_name
from rnw.languages import SOURCE
from rnw.settings import AMERICA, REGIONAL_PRESETS, WORLD_TYPES, MamlukPolicy, MoroccoPolicy

if TYPE_CHECKING:
    from collections.abc import Callable

    from PySide6.QtGui import QDragEnterEvent, QDropEvent

    from rnw.app.library import World
    from rnw.settings import RegionalSettings

GIB: Final[float] = float(1 << 30)
PROGRESS_STEPS: Final[int] = 100
MARKS: Final[dict[str, str]] = {"done": "✓", "running": "▶", "partial": "◐", "waiting": "·"}
CLOSE_WAIT: Final[float] = 15.0
RED: Final[str] = "color: #b00020;"
MUTED: Final[str] = ""
ICON_SIZE: Final[tuple[int, int]] = (96, 48)
DATE: Final[str] = "%Y-%m-%d %H:%M"
# Before the name of a version of a continent already listed above it.
VERSION_MARK: Final[str] = "\u21b3 "
# The width, in pixels, that a long explanation in a tooltip wraps at.
TIP_WIDTH: Final[int] = 380


def _by_family(members: list[controls.Control]) -> list[tuple[str | None, list[controls.Control]]]:
    """The sliders of a group by resource family in the order the Resources tab lists them; sliders
    that belong to no family (every group but the resources) stay as one block without a name."""
    order = [*(family for family, _ in controls.RESOURCE_FAMILIES), controls.PRECIOUS_FAMILY]
    blocks: dict[str | None, list[controls.Control]] = {}
    for control in members:
        blocks.setdefault(controls.resource_family(control), []).append(control)
    named = [(family, blocks[family]) for family in order if family in blocks]
    return [*named, *((None, found) for family, found in blocks.items() if family is None)]


def _family_caption(family: str) -> QLabel:
    caption = QLabel(f"<b>{escape(text(f'family.{family}'))}</b>")
    caption.setContentsMargins(0, 6, 0, 0)
    return caption


def _wrapped_tip(message: str) -> str:
    """A tooltip that wraps: Qt wraps only rich text, and a plain one is as wide as its line.
    Paragraphs are separated by a blank line in ``message``."""
    paragraphs = "".join(f"<p>{escape(part)}</p>" for part in message.split("\n\n"))
    return f'<table width="{TIP_WIDTH}"><tr><td>{paragraphs}</td></tr></table>'


def _progress_percent(fraction: float) -> int:
    """The one rounded percentage used by the progress bar and world list."""
    return min(100, max(0, math.floor(fraction * 100 + 0.5)))


def _duration_clock(seconds: float) -> str:
    """A compact, language-neutral countdown for the ETA line."""
    total = max(1, math.ceil(seconds))
    hours, remainder = divmod(total, 3600)
    minutes, seconds_left = divmod(remainder, 60)
    return f"{hours}:{minutes:02d}:{seconds_left:02d}" if hours else f"{minutes}:{seconds_left:02d}"


# The engine's limit of locations the budget meter runs to, and how near the budget turns it amber.
ENGINE_LOCATIONS: Final[int] = 32_000
BUDGET_NEAR: Final[float] = 0.94
# What the library's filter reads of each entry.
FILTER_TEXT: Final[int] = Qt.ItemDataRole.UserRole + 1
FILTER_PLACE: Final[int] = Qt.ItemDataRole.UserRole + 2
FILTER_STARRED: Final[int] = Qt.ItemDataRole.UserRole + 3


class _Bridge(QObject):
    """Carries 'something changed' from the work thread to the window's thread."""

    changed: Signal = Signal()


class _EstimateLabel(QLabel):
    """Shows the location estimate on one line when there is space without widening the window."""

    @override
    def minimumSizeHint(self) -> QSize:
        return QSize(0, super().minimumSizeHint().height())


def _problem_label() -> QLabel:
    label = QLabel()
    label.setStyleSheet(RED)
    label.setWordWrap(True)
    label.setVisible(False)
    return label


def _new_world_icon() -> QIcon:
    """Use the platform folder icon, with a small folder-plus fallback for bare Qt sessions."""
    themed = QIcon.fromTheme("folder-new", QIcon.fromTheme("document-new"))
    if not themed.isNull():
        return themed

    pixmap = QPixmap(48, 48)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    folder = QPainterPath()
    folder.moveTo(9, 15)
    folder.lineTo(9, 11)
    folder.lineTo(20, 11)
    folder.lineTo(24, 15)
    folder.lineTo(39, 15)
    folder.lineTo(39, 37)
    folder.lineTo(9, 37)
    folder.closeSubpath()
    painter.setPen(QColor("#79673a"))
    painter.setBrush(QColor("#d0ae59"))
    painter.drawPath(folder)
    painter.setPen(QColor("#29251b"))
    painter.drawLine(24, 20, 24, 32)
    painter.drawLine(18, 26, 30, 26)
    _ = painter.end()
    return QIcon(pixmap)


class SettingsDialog(QDialog):
    """The game, the profile and the choice of showing the New World in the mod list."""

    def __init__(self, window: MainWindow) -> None:
        super().__init__(window)
        self.window_: MainWindow = window
        controller = window.controller
        self.setWindowTitle(text("settings_title"))
        layout = QVBoxLayout(self)
        grid = QGridLayout()
        self.game_choice: QComboBox = QComboBox()
        for game in controller.games:
            self.game_choice.addItem(str(game.directory), game)
        if controller.game is not None:
            self.game_choice.setCurrentIndex(max(0, self.game_choice.findData(controller.game)))
        self.profile_choice: QComboBox = QComboBox()
        for profile in controller.profiles:
            self.profile_choice.addItem(str(profile.directory), profile)
        if controller.profile is not None:
            self.profile_choice.setCurrentIndex(
                max(0, self.profile_choice.findData(controller.profile))
            )
        game_browse, profile_browse = QPushButton(text("browse")), QPushButton(text("browse"))
        self.problem: QLabel = _problem_label()
        grid.addWidget(QLabel(text("game")), 0, 0)
        grid.addWidget(self.game_choice, 0, 1)
        grid.addWidget(game_browse, 0, 2)
        grid.addWidget(QLabel(text("profile")), 1, 0)
        grid.addWidget(self.profile_choice, 1, 1)
        grid.addWidget(profile_browse, 1, 2)
        grid.addWidget(QLabel(text("language")), 2, 0)
        grid.addWidget(self._language_choice(), 2, 1)
        grid.setColumnStretch(1, 1)
        layout.addLayout(grid)
        layout.addWidget(self.language_note)
        layout.addWidget(self.problem)
        layout.addLayout(self._window_choice())
        layout.addLayout(self._experimental_choice())
        layout.addLayout(self._update_notice_choice())
        for choice in (self.game_choice, self.profile_choice):
            choice.setSizeAdjustPolicy(
                QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
            )
            choice.setMinimumContentsLength(24)
            choice.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            choice.setToolTip(choice.currentText())
            _ = choice.currentTextChanged.connect(choice.setToolTip)
        about = QLabel(text("about_generator"))
        about.setWordWrap(True)
        layout.addWidget(about)
        layout.addLayout(self._footer())
        _ = game_browse.clicked.connect(self._browse_game)
        _ = profile_browse.clicked.connect(self._browse_profile)
        _ = self.game_choice.activated.connect(self._pick_game)
        _ = self.profile_choice.activated.connect(self._pick_profile)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(16)
        self.resize(760, self.sizeHint().height())

    def _footer(self) -> QHBoxLayout:
        buttons = QHBoxLayout()
        buttons.addWidget(self._diagnostics_button())
        about_button = QPushButton(text("about"))
        about_button.setToolTip(text("about_tip"))
        _ = about_button.clicked.connect(self._about)
        buttons.addWidget(about_button)
        buttons.addStretch(1)
        close = QPushButton(text("close"))
        close.setDefault(True)
        _ = close.clicked.connect(self.accept)
        buttons.addWidget(close)
        return buttons

    def _window_choice(self) -> QVBoxLayout:
        """Which window opens at the next start: this classic one, or the Tauri window."""
        controller = self.window_.controller
        self.classic_box: QCheckBox = QCheckBox(text("settings.classic_window"))
        self.classic_box.setChecked(controller.preferences.window == "classic")
        _ = self.classic_box.toggled.connect(controller.set_window)
        hint = QLabel(text("settings.classic_window.about"))
        hint.setWordWrap(True)
        rows = QVBoxLayout()
        rows.setSpacing(2)
        rows.addWidget(self.classic_box)
        rows.addWidget(hint)
        return rows

    def _experimental_choice(self) -> QVBoxLayout:
        """The box that makes the experimental features available (ADR 0013)."""
        controller = self.window_.controller
        self.experimental_box: QCheckBox = QCheckBox(text("settings.experimental"))
        self.experimental_box.setChecked(controller.preferences.experimental)
        _ = self.experimental_box.toggled.connect(controller.set_experimental)
        hint = QLabel(text("settings.experimental.about"))
        hint.setWordWrap(True)
        rows = QVBoxLayout()
        rows.setSpacing(2)
        rows.addWidget(self.experimental_box)
        rows.addWidget(hint)
        return rows

    def _update_notice_choice(self) -> QVBoxLayout:
        """Whether to show a brief summary when launching a new generator version."""
        controller = self.window_.controller
        self.update_notice_box: QCheckBox = QCheckBox(text("settings.update_notice"))
        self.update_notice_box.setChecked(controller.preferences.update_notice)
        _ = self.update_notice_box.toggled.connect(controller.set_update_notice)
        hint = QLabel(text("settings.update_notice.about"))
        hint.setWordWrap(True)
        rows = QVBoxLayout()
        rows.setSpacing(2)
        rows.addWidget(self.update_notice_box)
        rows.addWidget(hint)
        return rows

    def _language_choice(self) -> QComboBox:
        """The window's language: as the game's, or one of the official languages by name."""
        controller = self.window_.controller
        choice = QComboBox()
        game = discovery.game_language(controller.game) if controller.game is not None else None
        automatic = LANGUAGE_NAMES.get(game or "", LANGUAGE_NAMES[SOURCE])
        choice.addItem(text("language.game", language=automatic), "")
        for key, name in LANGUAGE_NAMES.items():
            choice.addItem(name, key)
        choice.setCurrentIndex(max(0, choice.findData(controller.preferences.language)))
        self.language_note: QLabel = QLabel()
        self.language_note.setWordWrap(True)
        self.language_note.setVisible(False)

        def picked(index: int) -> None:
            value = cast("object", choice.itemData(index))
            controller.set_language(value if isinstance(value, str) else "")
            self.language_note.setText(text("language.restart"))
            self.language_note.setVisible(True)

        _ = choice.activated.connect(picked)
        return choice

    def _pick_game(self, index: int) -> None:
        controller = self.window_.controller
        if 0 <= index < len(controller.games):
            controller.game = controller.games[index]
            self.window_.refresh()

    def _pick_profile(self, index: int) -> None:
        controller = self.window_.controller
        if 0 <= index < len(controller.profiles):
            controller.profile = controller.profiles[index]
            controller.refresh_library()

    def _diagnostics_button(self) -> QPushButton:
        button = QPushButton(text("diagnostics"))
        button.setToolTip(text("diagnostics_tip"))
        _ = button.clicked.connect(self._save_diagnostics)
        return button

    def _save_diagnostics(self) -> None:
        stamp = datetime.now().astimezone().strftime("%Y%m%d-%H%M")
        suggested = str(Path.home() / diagnostics.default_name(stamp))
        chosen, _ = QFileDialog.getSaveFileName(
            self, text("diagnostics_title"), suggested, "Zip (*.zip)"
        )
        if not chosen:
            return
        problem = self.window_.controller.save_diagnostics(Path(chosen))
        message = problem or text("diagnostics_saved", path=chosen)
        if problem:
            _ = QMessageBox.warning(self, text("diagnostics_title"), message)
        else:
            _ = QMessageBox.information(self, text("diagnostics_title"), message)

    def _browse_game(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, text("game"))
        if folder:
            problem = self.window_.controller.choose_game(Path(folder))
            self.problem.setText(problem or "")
            self.problem.setVisible(problem is not None)
            if problem is None:
                self.game_choice.insertItem(0, folder)
                self.game_choice.setCurrentIndex(0)

    def _browse_profile(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, text("profile"))
        if folder:
            problem = self.window_.controller.choose_profile(Path(folder))
            self.problem.setText(problem or "")
            self.problem.setVisible(problem is not None)
            if problem is None:
                self.profile_choice.insertItem(0, folder)
                self.profile_choice.setCurrentIndex(0)

    def _about(self) -> None:
        _ = AboutDialog(self.window_).exec()


class AboutDialog(QDialog):
    """Information about the program, author, licence and links."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setWindowTitle(text("about_title"))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        header = QVBoxLayout()
        title = QLabel(f"{TITLE} {__version__}")
        title_font = QFont(title.font())
        title_font.setPointSizeF(title_font.pointSizeF() * 1.3)
        title_font.setBold(True)
        title.setFont(title_font)
        header.addWidget(title)

        subtitle = QLabel(text("about_subtitle"))
        subtitle.setStyleSheet(MUTED)
        header.addWidget(subtitle)
        layout.addLayout(header)

        description = QLabel(text("about_description"))
        description.setWordWrap(True)
        layout.addWidget(description)

        meta_box = QGroupBox()
        meta_layout = QGridLayout(meta_box)
        meta_layout.addWidget(QLabel(f"<b>{text('about_author')}:</b>"), 0, 0)
        meta_layout.addWidget(QLabel("Sir Starch &lt;starch@sirstarch.com&gt;"), 0, 1)
        meta_layout.addWidget(QLabel(f"<b>{text('about_license')}:</b>"), 1, 0)
        meta_layout.addWidget(QLabel("Mozilla Public License 2.0 (MPL-2.0)"), 1, 1)
        meta_layout.setColumnStretch(1, 1)
        layout.addWidget(meta_box)

        links_box = QGroupBox(text("about_links"))
        links_layout = QVBoxLayout(links_box)
        links: tuple[tuple[str, str], ...] = (
            (text("about_homepage"), "https://github.com/Sir-Starch/eu5-random-new-world"),
            (
                text("about_workshop"),
                "https://steamcommunity.com/sharedfiles/filedetails/?id=3829217331",
            ),
            (
                text("about_documentation"),
                "https://github.com/Sir-Starch/eu5-random-new-world/tree/main/docs",
            ),
            (text("about_issues"), "https://github.com/Sir-Starch/eu5-random-new-world/issues"),
            (
                text("about_changelog"),
                "https://github.com/Sir-Starch/eu5-random-new-world/blob/main/CHANGELOG.md",
            ),
        )
        for name, url in links:
            html = "".join(
                (
                    f"• &nbsp; <a href='{url}'>{name}</a>: &nbsp; ",
                    f"<a href='{url}' style='text-decoration: none;'>{url}</a>",
                )
            )
            link_label = QLabel(html)
            link_label.setTextFormat(Qt.TextFormat.RichText)
            link_label.setOpenExternalLinks(True)
            link_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
            links_layout.addWidget(link_label)
        layout.addWidget(links_box)

        disclaimer = QLabel(text("about_disclaimer"))
        disclaimer.setWordWrap(True)
        disclaimer.setStyleSheet(MUTED)
        layout.addWidget(disclaimer)

        close = QPushButton(text("close"))
        close.setDefault(True)
        _ = close.clicked.connect(self.accept)
        layout.addWidget(close, alignment=Qt.AlignmentFlag.AlignRight)

        self.resize(580, self.sizeHint().height())


class UpdateDialog(QDialog):
    """Brief summary shown once when launching an updated generator version."""

    def __init__(self, parent: QWidget, controller: Controller) -> None:
        super().__init__(parent)
        self.setWindowTitle(text("update.title", version=__version__))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        heading = QLabel(text("update.heading", version=__version__))
        heading_font = QFont(heading.font())
        heading_font.setPointSizeF(heading_font.pointSizeF() * 1.15)
        heading_font.setBold(True)
        heading.setFont(heading_font)
        heading.setWordWrap(True)
        layout.addWidget(heading)

        summary = QLabel(text("update.summary"))
        summary.setWordWrap(True)
        layout.addWidget(summary)

        self.update_notice_box: QCheckBox = QCheckBox(text("settings.update_notice"))
        self.update_notice_box.setChecked(controller.preferences.update_notice)
        _ = self.update_notice_box.toggled.connect(controller.set_update_notice)
        layout.addWidget(self.update_notice_box)

        buttons = QHBoxLayout()
        notes = QPushButton(text("update.patch_notes"))
        _ = notes.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(RELEASE_NOTES_URL)))
        buttons.addWidget(notes)
        buttons.addStretch(1)
        close = QPushButton(text("close"))
        close.setDefault(True)
        _ = close.clicked.connect(self.accept)
        buttons.addWidget(close)
        layout.addLayout(buttons)

        self.resize(540, self.sizeHint().height())


class _ControlRow:
    """One setting: its name, a slider, the value in its unit and a reset button."""

    def __init__(self, control: controls.Control, window: MainWindow, *, region: str = "") -> None:
        label = control_name(window.controller, control)
        about = text(f"control.{control.key}.about") if control.key in controls.BY_KEY else ""
        self.check: QCheckBox | None = None
        if control.low == 0 and control.high == 1:
            self.check = QCheckBox()
            self.check.setAccessibleName(label)
            self.check.setToolTip(about)
            _ = self.check.toggled.connect(self._toggled)
        self.control: controls.Control = control
        self.window: MainWindow = window
        self.region: str = region
        self.label: QLabel = QLabel(label)
        self.label.setToolTip(about)
        self.slider: QSlider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, controls.STEPS)
        self.slider.setToolTip(about)
        self.number: QDoubleSpinBox = QDoubleSpinBox()
        self.number.setDecimals(control.decimals)
        self.number.setRange(control.shown(control.low), control.shown(control.high))
        self.number.setSingleStep(math.pow(10, -control.decimals))
        self.number.setSuffix(text(f"unit.{control.unit}"))
        self.number.setKeyboardTracking(False)
        self.number.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.number.setMinimumWidth(90)
        self.reset: QToolButton = QToolButton()
        self.reset.setText(text("reset"))
        _ = self.slider.valueChanged.connect(self._slid)
        _ = self.number.valueChanged.connect(self._typed)
        _ = self.reset.clicked.connect(self._reset)

    def place(self, grid: QGridLayout, row: int) -> None:
        """Put the row's widgets into ``grid``."""
        grid.addWidget(self.label, row, 0)
        if self.check is not None:
            self.slider.hide()
            self.number.hide()
            grid.addWidget(self.check, row, 1, 1, 2)
        else:
            grid.addWidget(self.slider, row, 1)
            grid.addWidget(self.number, row, 2)
        grid.addWidget(self.reset, row, 3)

    def show(self, shown: bool) -> None:  # noqa: FBT001 - one flag, as Qt's setVisible
        """Show or hide the row, whether the world type has a use for its control."""
        widgets: list[QWidget] = [self.label, self.reset]
        widgets.extend([self.check] if self.check is not None else [self.slider, self.number])
        for widget in widgets:
            widget.setVisible(shown)

    def refresh(self, value: int, *, changed: bool, enabled: bool) -> None:
        """Show ``value``; mark a value changed from the world type."""
        _ = self.slider.blockSignals(True)  # noqa: FBT003 - Qt's own call
        _ = self.number.blockSignals(True)  # noqa: FBT003 - Qt's own call
        if self.control.field == "wasteland_permille":
            algorithm = self.window.controller.algorithm
            self.control = controls.BY_KEY[self.control.key].for_algorithm(algorithm)
            self.number.setMaximum(self.control.shown(self.control.high))
            about = control_about(self.control.key, algorithm)
            for widget in (self.label, self.slider, self.number):
                widget.setToolTip(about)
        if self.check is not None:
            _ = self.check.blockSignals(True)  # noqa: FBT003 - Qt synchronization
            self.check.setChecked(bool(value))
            self.check.setEnabled(enabled)
            _ = self.check.blockSignals(False)  # noqa: FBT003 - Qt synchronization
        self.slider.setValue(self.control.position(value))
        self.number.setValue(self.control.shown(value))
        _ = self.slider.blockSignals(False)  # noqa: FBT003 - Qt's own call
        _ = self.number.blockSignals(False)  # noqa: FBT003 - Qt's own call
        font = self.label.font()
        font.setBold(changed)
        self.label.setFont(font)
        self.reset.setEnabled(changed and enabled)
        for widget in (self.slider, self.number):
            widget.setEnabled(enabled)

    def _slid(self, position: int) -> None:
        self._set_value(self.control.value_at(position))

    def _toggled(self, checked: bool) -> None:  # noqa: FBT001 - Qt checkbox signal
        self._typed(float(checked))

    def _typed(self, shown: float) -> None:
        self._set_value(self.control.stored(shown))

    def _set_value(self, value: int) -> None:
        if self.region:
            self.window.controller.set_region_value(self.region, self.control.key, value)
        else:
            self.window.controller.set_value(self.control.key, value)

    def _reset(self) -> None:
        if self.region:
            self.window.controller.set_region_value(self.region, self.control.key, None)
        else:
            self.window.controller.reset_value(self.control.key)


class _QuickRow:
    """One quick setting: its name and a button for each level; none is down when custom."""

    def __init__(
        self, quick: quick_settings.Quick, window: MainWindow, *, region: str = ""
    ) -> None:
        self.quick: quick_settings.Quick = quick
        self.window: MainWindow = window
        # The continent the row answers for; none: America, whose questions are the page's.
        self.region: str = region
        about = text(f"quick.{quick.name}.about")
        self.label: QLabel = QLabel(text(f"quick.{quick.name}"))
        self.label.setToolTip(about)
        self.buttons: dict[str, QPushButton] = {}
        self.shown: bool = True
        self.levels: QHBoxLayout = QHBoxLayout()
        self.custom: QLabel = QLabel(text("quick.custom"))
        self.custom.setStyleSheet(MUTED)
        self.heading: QVBoxLayout = QVBoxLayout()
        self.heading.setContentsMargins(0, 0, 0, 0)
        self.heading.setSpacing(0)
        self.heading.addWidget(self.label)
        self.heading.addWidget(self.custom)
        for level in quick.levels:
            button = QPushButton(text(f"quick.{quick.name}.{level.name}"))
            button.setCheckable(True)
            button.setToolTip(about)
            _ = button.clicked.connect(lambda _checked=False, name=level.name: self._pick(name))
            self.buttons[level.name] = button
            self.levels.addWidget(button)

    def place(self, grid: QGridLayout, row: int) -> None:
        """Put the row's widgets into ``grid``."""
        grid.addLayout(self.heading, row, 0)
        grid.addLayout(self.levels, row, 1)

    def show(self, *, shown: bool) -> None:
        """Show or hide the whole row (a question that does not apply to the world)."""
        self.shown = shown
        self.label.setVisible(shown)
        for button in self.buttons.values():
            button.setVisible(shown)

    def refresh(self, level: str | None, *, enabled: bool) -> None:
        """Press the button of ``level``; none when the controls hold a custom mix."""
        for name, button in self.buttons.items():
            _ = button.blockSignals(True)  # noqa: FBT003 - Qt's own call
            button.setChecked(name == level)
            _ = button.blockSignals(False)  # noqa: FBT003 - Qt's own call
            button.setEnabled(enabled)
        self.custom.setVisible(level is None and self.shown)

    def _pick(self, level: str) -> None:
        if self.region:
            self.window.controller.set_region_quick(self.region, self.quick.name, level)
        else:
            self.window.controller.set_quick(self.quick.name, level)


class MainWindow(QMainWindow):
    """The generator's window: a list of worlds and the page of the one selected."""

    game_line: QLabel
    problem_line: QLabel
    settings_button: QPushButton
    about_button: QPushButton
    world_list: QListWidget
    stack: QStackedWidget
    resources: QLabel
    # the new world
    new_page: QWidget
    type_choice: QComboBox
    type_about: QLabel
    seed_edit: QLineEdit
    random_button: QPushButton
    randomize_settings_button: QPushButton
    code_edit: QLineEdit
    copy_button: QPushButton
    paste_button: QPushButton
    notice: QLabel
    land_tools: LandTools
    customize_button: QToolButton
    customize_box: QWidget
    customized: QLabel
    reset_all: QPushButton
    estimate: QLabel
    estimate_help: QLabel
    install_box: QCheckBox
    generate_button: QPushButton
    cancel_button: QPushButton
    bar: QProgressBar
    status: QLabel
    eta: QLabel
    stage_list: QListWidget
    # a world
    world_page: QWidget
    name_edit: QLineEdit
    preview: PreviewView
    preview_caption: QLabel
    details: dict[str, QLabel]
    copy_code_button: QPushButton
    note: QLabel
    advice: QLabel
    versions_note: QLabel
    add_button: QPushButton
    remove_button: QPushButton
    open_button: QPushButton
    like_button: QPushButton
    world_notice: QLabel
    export_button: QPushButton
    send_button: QPushButton
    copy_mod_button: QPushButton
    open_file_button: QPushButton
    peoples_button: QPushButton
    resources_button: QPushButton
    edit_button: QPushButton
    parent_button: QPushButton
    keep_both: QCheckBox
    check_button: QPushButton
    save_button: QPushButton
    compare_button: QPushButton
    world_tabs: QTabWidget
    edit_panel: EditPanel
    name_lists_box: NameListsBox
    maps: MapsPanel
    delete_button: QPushButton
    task_line: QLabel
    task_bar: QProgressBar
    # a stray
    stray_page: QWidget
    stray_about: QLabel
    stray_remove: QPushButton
    stray_open: QPushButton

    def __init__(self, controller: Controller) -> None:
        application = QApplication.instance()
        if isinstance(application, QApplication):
            install_theme(application)
        super().__init__()
        self.controller: Controller = controller
        self._bridge: _Bridge = _Bridge()
        self._list_key: tuple[str, ...] = ()
        self._shown_world: str = ""
        self._reported: int = 0
        self._sketched: int = 0
        self._editor_continent: str = AMERICA
        self.candidates_dialog: CandidatesDialog | None = None
        self.rows: list[_ControlRow] = []
        self.quick_rows: list[_QuickRow] = []
        # Each other continent's questions: the group, shown while the continent is on, and rows.
        self.regional_quick: dict[str, tuple[QGroupBox, list[_QuickRow]]] = {}
        self.regional_world_resources: dict[str, tuple[QWidget, QCheckBox]] = {}
        self.regional_extra_resources: dict[str, QWidget] = {}
        # Each continent's fantasy shape, hidden while its land is drawn.
        self.regional_fantasy: dict[str, QGroupBox] = {}
        self.american_extra_resources: QWidget | None = None
        self.setWindowTitle(TITLE)
        self.setAcceptDrops(True)
        self._build()
        self._eta_timer: QTimer = QTimer(self)
        self._eta_timer.setInterval(1000)
        _ = self._eta_timer.timeout.connect(self._refresh_eta)
        _ = self._bridge.changed.connect(self.refresh)
        controller.subscribe(self._bridge.changed.emit)
        self._library_timer: QTimer = QTimer(self)
        self._library_timer.setInterval(2000)
        _ = self._library_timer.timeout.connect(self._poll_library)
        self._library_timer.start()
        self.refresh()

    def _poll_library(self) -> None:
        if self.isVisible():
            self.controller.poll_library()

    def show_startup_notices(self) -> None:
        """Show the first-launch update summary if this version has not been seen yet."""
        show = self.controller.update_notice_pending
        self.controller.acknowledge_update()
        if show:
            _ = UpdateDialog(self, self.controller).exec()

    # -- construction ---------------------------------------------------------------------------

    def _build(self) -> None:
        root = QWidget()
        layout = QVBoxLayout(root)
        layout.addLayout(self._header())
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self._library_panel())
        self.stack = QStackedWidget()
        # Scrollable pages must not force the splitter's right-hand pane to its content width.
        self.stack.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        self.new_page = self._new_page()
        self.world_page = self._world_page()
        self.stray_page = self._stray_page()
        for page in (self.new_page, self.world_page, self.stray_page):
            _ = self.stack.addWidget(page)
        splitter.addWidget(self.stack)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([250, 950])
        self.splitter: QSplitter = splitter
        layout.addWidget(splitter, 1)
        self.setCentralWidget(root)
        self._shortcuts()
        self.resources = QLabel()
        status = self.statusBar()
        status.addPermanentWidget(QLabel(f"v{__version__}"))
        status.addWidget(self.resources)

    def _library_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        self.select_all_button: QPushButton = QPushButton(text("select_all_worlds"))
        _ = self.select_all_button.clicked.connect(self._select_all_worlds)
        layout.addWidget(self.select_all_button)
        find = QHBoxLayout()
        self.library_filter: QLineEdit = QLineEdit()
        self.library_filter.setPlaceholderText(text("library.filter"))
        self.library_filter.setClearButtonEnabled(True)
        self.library_view: QComboBox = QComboBox()
        for key, label in (
            ("all", "library.all"),
            ("in_game", "library.in_game"),
            ("starred", "starred"),
        ):
            self.library_view.addItem(text(label), key)
        find.addWidget(self.library_filter, 1)
        find.addWidget(self.library_view)
        layout.addLayout(find)
        _ = self.library_filter.textChanged.connect(self._filter_library)
        _ = self.library_view.currentIndexChanged.connect(self._filter_library)
        self.world_list = QListWidget()
        self.world_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.world_list.setIconSize(QPixmap(*ICON_SIZE).size())
        self.world_list.setMinimumWidth(220)
        self.world_list.setWordWrap(True)
        self.world_list.setToolTip(text("selection_hint"))
        _ = self.world_list.currentItemChanged.connect(self._picked)
        _ = self.world_list.itemSelectionChanged.connect(self._refresh_selection)
        layout.addWidget(self.world_list, 1)
        hint = QLabel(text("selection_hint"))
        hint.setWordWrap(True)
        layout.addWidget(hint)
        # The splitter gives the panel its width: no text in it may set a minimum.
        self.selection_label: QLabel = QLabel()
        self.selection_label.setWordWrap(True)
        layout.addWidget(self.selection_label)
        self.library_remove: QPushButton = QPushButton()
        _ = self.library_remove.clicked.connect(self._remove_entries)
        layout.addWidget(self.library_remove)
        self.library_delete: QPushButton = QPushButton()
        _ = self.library_delete.clicked.connect(self._delete_entries)
        layout.addWidget(self.library_delete)
        self.library_status: QLabel = QLabel()
        self.library_status.setWordWrap(True)
        # An error names a path, one unbreakable word that would widen the whole window.
        self.library_status.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.library_status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.library_status)
        return panel

    def _header(self) -> QHBoxLayout:
        row = QHBoxLayout()
        lines = QVBoxLayout()
        self.game_line = QLabel()
        # The full game and profile paths are in the tooltip; the heading must yield
        # space to the buttons when a platform uses wider fonts.
        self.game_line.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.game_line.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.problem_line = QLabel()
        self.problem_line.setStyleSheet(RED)
        self.problem_line.setWordWrap(True)
        lines.addWidget(self.game_line)
        lines.addWidget(self.problem_line)
        row.addLayout(lines, 1)
        self.open_file_button = QPushButton(text("open_world_file"))
        self.open_file_button.setToolTip(text("open_world_file_tip"))
        _ = self.open_file_button.clicked.connect(self._open_world_file)
        row.addWidget(self.open_file_button, alignment=Qt.AlignmentFlag.AlignTop)
        self.settings_button = QPushButton(text("settings"))
        _ = self.settings_button.clicked.connect(self._settings)
        row.addWidget(self.settings_button, alignment=Qt.AlignmentFlag.AlignTop)
        self.about_button = QPushButton(text("about"))
        self.about_button.setToolTip(text("about_tip"))
        _ = self.about_button.clicked.connect(self._about)
        row.addWidget(self.about_button, alignment=Qt.AlignmentFlag.AlignTop)
        return row

    def _new_page(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        self.new_tabs: QTabWidget = QTabWidget()
        outer.addWidget(self.new_tabs, 1)
        _ = self.new_tabs.addTab(self._new_world_tab(), text("new_tab.world"))
        _ = self.new_tabs.addTab(self._advanced_tab(), text("new_tab.advanced"))
        _ = self.new_tabs.addTab(self._delivery_tab(), text("new_tab.output"))
        self.notice = QLabel()
        self.notice.setWordWrap(True)
        self.notice.setStyleSheet(RED)
        outer.addWidget(self.notice)
        estimates = self._estimates()
        row = QHBoxLayout()
        row.addLayout(estimates, 1)
        self.generate_button = QPushButton(text("generate"))
        self.generate_button.setDefault(True)
        self.generate_button.setMinimumWidth(160)
        self.cancel_button = QPushButton(text("cancel"))
        row.addWidget(self.generate_button)
        row.addWidget(self.cancel_button)
        outer.addLayout(row)
        self.generation_hint: QLabel = QLabel()
        self.generation_hint.setWordWrap(True)
        outer.addWidget(self.generation_hint)
        self.progress_box: QGroupBox = self._progress()
        outer.addWidget(self.progress_box)
        _ = self.seed_edit.editingFinished.connect(self._seed_typed)
        _ = self.code_edit.editingFinished.connect(self._code_typed)
        _ = self.random_button.clicked.connect(self.controller.randomize)
        _ = self.copy_button.clicked.connect(self._copy)
        _ = self.paste_button.clicked.connect(self._paste)
        _ = self.install_box.toggled.connect(self._install_toggled)
        _ = self.lobby_cover.toggled.connect(self._lobby_cover_toggled)
        _ = self.generate_button.clicked.connect(self._generate)
        _ = self.cancel_button.clicked.connect(self.controller.cancel)
        return page

    def _estimates(self) -> QVBoxLayout:
        """The location estimate, its help mark and the budget meter under them."""
        self.estimate = _EstimateLabel()
        self.estimate_help = QLabel("ⓘ")
        self.estimate_help.setCursor(Qt.CursorShape.PointingHandCursor)
        self.estimate_help.setStyleSheet(MUTED)
        self.estimate_help.setVisible(False)
        estimate_box = QHBoxLayout()
        estimate_box.setContentsMargins(0, 0, 0, 0)
        estimate_box.setSpacing(6)
        estimate_box.addWidget(self.estimate)
        estimate_box.addWidget(self.estimate_help, 0, Qt.AlignmentFlag.AlignVCenter)
        estimate_box.addStretch(1)
        # The location budget as a meter, as the Tauri window shows it: green, amber near the
        # limit, red over it.
        self.budget_meter: QProgressBar = QProgressBar()
        self.budget_meter.setRange(0, ENGINE_LOCATIONS)
        self.budget_meter.setTextVisible(False)
        self.budget_meter.setFixedHeight(6)
        self.budget_meter.setToolTip(text("estimate_tip"))
        estimates = QVBoxLayout()
        estimates.setSpacing(3)
        estimates.addLayout(estimate_box)
        estimates.addWidget(self.budget_meter)
        return estimates

    def _new_world_tab(self) -> QScrollArea:
        world, layout = self._scroll_page()
        layout.addWidget(self._continents())
        self.land_tools = LandTools(self.controller, self._open_editor, self._sketch)
        layout.addWidget(self.land_tools)
        self.american_types: QGroupBox = self._types()
        self.american_quick: QGroupBox = self._quick()
        layout.addWidget(self.american_types)
        layout.addWidget(self.american_quick)
        self.keep_box: QWidget = QWidget()
        self.keep_box.setLayout(self._keep_row())
        layout.addWidget(self.keep_box)
        self.expand_oceans: QCheckBox = QCheckBox(text("control.new_world.expand_oceans"))
        self.expand_oceans.setChecked(bool(self.controller.value("new_world.expand_oceans")))
        ocean_tip = _wrapped_tip(text("control.new_world.expand_oceans.info"))
        self.expand_oceans.setToolTip(ocean_tip)
        _ = self.expand_oceans.toggled.connect(self._ocean_toggled)
        layout.addWidget(self.expand_oceans)
        # "Recommended" and an ⓘ mark; the explanation is the tooltip of the mark and the text.
        self.ocean_hint: QLabel = QLabel(text("control.new_world.expand_oceans.about"))
        self.ocean_hint.setStyleSheet(MUTED)
        self.ocean_hint.setToolTip(ocean_tip)
        self.ocean_help: QLabel = QLabel("ⓘ")
        self.ocean_help.setCursor(Qt.CursorShape.PointingHandCursor)
        self.ocean_help.setStyleSheet(MUTED)
        self.ocean_help.setToolTip(ocean_tip)
        ocean_note = QHBoxLayout()
        ocean_note.setContentsMargins(0, 0, 0, 0)
        ocean_note.setSpacing(6)
        ocean_note.addWidget(self.ocean_hint)
        ocean_note.addWidget(self.ocean_help, 0, Qt.AlignmentFlag.AlignVCenter)
        ocean_note.addStretch(1)
        layout.addLayout(ocean_note)
        layout.insertWidget(1, self._visibility_group())
        # Below the group, so that at the smallest window the page's other options stay in view
        # and this one is a scroll away.
        self.american_world_resources: QWidget
        self.world_resources: QCheckBox
        self.american_world_resources, self.world_resources = self._world_checkbox_row(
            "new_world.world_resources", self._world_resources_toggled
        )
        layout.addWidget(self.american_world_resources)
        self.american_reveal: QWidget = QWidget()
        self.american_reveal.setLayout(self._reveal_row())
        layout.addWidget(self.american_reveal)
        self.name_lists_box = NameListsBox(self.controller)
        layout.addWidget(self.name_lists_box)
        for region in REGIONAL_PRESETS:
            box, rows = self._quick_group(
                f"{text(f'continent.{region}')} — {text('quick')}", region
            )
            self.regional_quick[region] = box, rows
            layout.addWidget(box)
        layout.addStretch(1)
        return world

    def _visibility_group(self) -> QGroupBox:
        # The stored preference says "shown"; the box says "covered", so it is inverted.
        self.lobby_cover: QCheckBox = QCheckBox(text("lobby_cover"))
        self.lobby_cover.setChecked(not self.controller.preferences.show_new_world)
        self.visibility_box: QGroupBox = QGroupBox(text("visibility"))
        visibility_layout = QVBoxLayout(self.visibility_box)
        visibility_layout.addWidget(self.lobby_cover)
        hint = QLabel(text("lobby_cover_hint"))
        hint.setWordWrap(True)
        visibility_layout.addWidget(hint)
        return self.visibility_box

    def _add_scenario_controls(self, layout: QFormLayout) -> None:
        self.scenario_label: QLabel = QLabel(text("scenario.title"))
        self.scenario_choice: QComboBox = QComboBox()
        for spec in scenarios.SCENARIOS:
            self.scenario_choice.addItem(text(f"scenario.{spec.key}"), spec.code)
        self.scenario_choice.setToolTip(text("scenario.about"))
        _ = self.scenario_choice.currentIndexChanged.connect(self._scenario_picked)
        layout.addRow(self.scenario_label, self.scenario_choice)
        self.scenario_hint: QLabel = QLabel()
        self.scenario_hint.setWordWrap(True)
        self.scenario_hint.setStyleSheet(MUTED)
        layout.addRow(self.scenario_hint)
        self.scenario_warning: QLabel = QLabel()
        self.scenario_warning.setWordWrap(True)
        self.scenario_warning.setFrameShape(QFrame.Shape.StyledPanel)
        self.scenario_warning.setMargin(8)
        layout.addRow(self.scenario_warning)

    def _continents(self) -> QGroupBox:
        group = QGroupBox(text("continent.title"))
        layout = QFormLayout(group)
        self._add_scenario_controls(layout)
        self.continent_switches: dict[str, QCheckBox] = {}
        self.regional_presets: dict[str, QComboBox] = {}
        for name, enabled in self.controller.continent_selection().items():
            switch = QCheckBox(text(f"continent.{name}"))
            self.continent_switches[name] = switch
            switch.setChecked(enabled)

            def toggled(checked: bool, key: str = name) -> None:  # noqa: FBT001
                self.controller.set_continent(key, enabled=checked)

            _ = switch.toggled.connect(toggled)
            if name == "america":
                layout.addRow(switch)
                continue
            preset = QComboBox()
            for option in controls.offered_types(controls.REGION_TYPES):
                preset.addItem(text(f"type.{option}"), option)

            def picked(index: int, key: str = name, box: QComboBox = preset) -> None:
                if index >= 0:
                    self.controller.set_region_preset(key, cast("str", box.itemData(index)))

            _ = preset.currentIndexChanged.connect(picked)
            layout.addRow(switch, preset)
            self.regional_presets[name] = preset
        self._add_african_policies(layout)
        self._add_african_realms(layout)
        self._add_asian_options(layout)
        self.iberia_connection: QCheckBox = QCheckBox(text("continent.africa.iberia_connection"))
        self.iberia_connection.setToolTip(text("continent.africa.iberia_connection.info"))
        self.iberia_required: QCheckBox = QCheckBox(
            text("continent.africa.iberia_connection.required")
        )
        self.iberia_required.setStyleSheet("margin-left: 18px")

        def iberia_toggled(checked: bool) -> None:  # noqa: FBT001 - Qt emits a positional bool.
            self.controller.set_iberia_connection("allowed" if checked else "off")

        def iberia_required_toggled(checked: bool) -> None:  # noqa: FBT001 - Qt emits a bool.
            self.controller.set_iberia_connection("required" if checked else "allowed")

        _ = self.iberia_connection.toggled.connect(iberia_toggled)
        _ = self.iberia_required.toggled.connect(iberia_required_toggled)
        layout.addRow(self.iberia_connection)
        layout.addRow(self.iberia_required)
        self.iberia_strait: QCheckBox = QCheckBox(text("continent.africa.iberia_connection.strait"))
        self.iberia_strait.setToolTip(text("continent.africa.iberia_connection.strait.info"))

        def iberia_strait_toggled(checked: bool) -> None:  # noqa: FBT001 - Qt emits a bool.
            self.controller.set_iberia_connection("strait" if checked else "off")

        _ = self.iberia_strait.toggled.connect(iberia_strait_toggled)
        layout.addRow(self.iberia_strait)
        self.circumnavigation: QCheckBox = QCheckBox(text("continent.sea_circumnavigation"))

        def circumnavigation_toggled(checked: bool) -> None:  # noqa: FBT001 - Qt emits a bool.
            self.controller.set_sea_circumnavigation(enabled=checked)

        _ = self.circumnavigation.toggled.connect(circumnavigation_toggled)
        layout.addRow(self.circumnavigation)
        return group

    def _add_asian_options(self, layout: QFormLayout) -> None:
        self.asia_connection: QCheckBox = QCheckBox(text("continent.africa.asia_connection"))
        self.asia_connection.setToolTip(text("continent.africa.asia_connection.info"))
        self.vanilla_asia_connection: QCheckBox = QCheckBox(
            text("continent.africa.asia_connection.vanilla")
        )
        self.vanilla_asia_connection.setToolTip(
            text("continent.africa.asia_connection.vanilla.info")
        )
        self.vanilla_asia_connection.setStyleSheet("margin-left: 18px")

        def connection_toggled(checked: bool) -> None:  # noqa: FBT001 - Qt emits a positional bool.
            self.controller.set_asia_connection(required=checked)

        _ = self.asia_connection.toggled.connect(connection_toggled)
        layout.addRow(self.asia_connection)

        def vanilla_connection_toggled(checked: bool) -> None:  # noqa: FBT001 - Qt emits a bool.
            self.controller.set_vanilla_asia_connection(required=checked)

        _ = self.vanilla_asia_connection.toggled.connect(vanilla_connection_toggled)
        layout.addRow(self.vanilla_asia_connection)

    def _add_african_policies(self, layout: QFormLayout) -> None:
        self.african_policies: dict[str, tuple[QLabel, QComboBox]] = {}
        for name, options, apply in (
            ("morocco", tuple(MoroccoPolicy), self.controller.set_morocco),
            ("mamluks", tuple(MamlukPolicy), self.controller.set_mamluks),
        ):
            label = QLabel(text(f"continent.{name}"))
            combo = QComboBox()
            for option in options:
                combo.addItem(text(f"continent.{name}.{option.value}"), option.value)

            def picked(
                index: int,
                values: tuple[str, ...] = options,
                set_policy: Callable[[str], None] = apply,
            ) -> None:
                if index >= 0:
                    set_policy(values[index])

            _ = combo.currentIndexChanged.connect(picked)
            layout.addRow(label, combo)
            self.african_policies[name] = label, combo

    def _add_african_realms(self, layout: QFormLayout) -> None:
        """The African realms the world can keep: a line of explanation and a box for each."""
        self.realms_title: QLabel = QLabel(text("continent.realms"))
        self.realms_about: QLabel = QLabel(text("continent.realms.about"))
        self.realms_about.setWordWrap(True)
        layout.addRow(self.realms_title)
        layout.addRow(self.realms_about)
        self.realm_boxes: dict[str, QCheckBox] = {}
        names = self.controller.african_realm_names()

        def realm_toggled(_checked: bool) -> None:  # noqa: FBT001 - Qt emits a positional bool.
            self.controller.set_african_realms(
                [tag for tag, box in self.realm_boxes.items() if box.isChecked()]
            )

        for row in REALMS:
            box = QCheckBox(names[row.tag])
            box.setStyleSheet("margin-left: 18px")
            _ = box.toggled.connect(realm_toggled)
            layout.addRow(box)
            self.realm_boxes[row.tag] = box

    def _advanced_tab(self) -> QScrollArea:
        advanced, advanced_layout = self._scroll_page()
        identity = QGroupBox(text("world_identity"))
        identity_layout = QVBoxLayout(identity)
        identity_layout.addLayout(self._seed_and_code())
        advanced_layout.addWidget(identity)
        self.american_custom: QWidget = self._customize()
        advanced_layout.addWidget(self.american_custom)
        self.regional_pages: dict[str, QVBoxLayout] = {}
        self.regional_controls: dict[str, tuple[QWidget, list[_ControlRow]]] = {}
        for region in self.regional_presets:
            page = QWidget()
            regional = QVBoxLayout(page)
            regional.setContentsMargins(0, 0, 0, 0)
            self.regional_pages[region] = regional
            page.setVisible(False)
            advanced_layout.addWidget(page)
        advanced_layout.addStretch(1)
        return advanced

    def _regional_advanced(self, region: str) -> tuple[QWidget, list[_ControlRow]]:
        section = QWidget()
        layout = QVBoxLayout(section)
        toggle = QToolButton()
        toggle.setText(text(f"continent.{region}"))
        toggle.setCheckable(True)
        layout.addWidget(toggle, alignment=Qt.AlignmentFlag.AlignLeft)
        details = QWidget()
        details.hide()
        sections = QVBoxLayout(details)
        rows: list[_ControlRow] = []
        for group in controls.GROUPS:
            members = [
                control
                for control in controls.regional_controls(region)
                if control.group == group and control.field != "world_resources"
            ]
            if not members:
                continue
            box = QGroupBox(text(f"group.{group}"))
            if group == "fantasy":
                self.regional_fantasy[region] = box
            group_rows, extra_holder = self._populate_group(box, members, region=region)
            rows.extend(group_rows)
            if extra_holder is not None:
                self.regional_extra_resources[region] = extra_holder
            sections.addWidget(box)
        _ = toggle.toggled.connect(details.setVisible)
        layout.addWidget(details)
        return section, rows

    def _delivery_tab(self) -> QScrollArea:
        delivery, delivery_layout = self._scroll_page()
        output = QGroupBox(text("output"))
        output_layout = QVBoxLayout(output)
        output_layout.addLayout(self._destination_row())
        self.install_box = QCheckBox(text("install"))
        output_layout.addWidget(self.install_box)
        output_hint = QLabel(text("output_hint"))
        output_hint.setWordWrap(True)
        output_layout.addWidget(output_hint)
        delivery_layout.addWidget(output)
        queue = QGroupBox(text("queue_title"))
        queue_layout = QVBoxLayout(queue)
        queue_hint = QLabel(text("queue_hint"))
        queue_hint.setWordWrap(True)
        queue_layout.addWidget(queue_hint)
        queue_layout.addLayout(self._queue_row())
        self.queue_list: QueueList = QueueList(self.controller)
        queue_layout.addWidget(self.queue_list)
        self.queue_follows: QLabel = QLabel(text("queue_follows"))
        self.queue_follows.setWordWrap(True)
        self.queue_follows.setStyleSheet(MUTED)
        queue_layout.addWidget(self.queue_follows)
        self.queue_failures: QLabel = QLabel()
        self.queue_failures.setWordWrap(True)
        self.queue_failures.setStyleSheet(MUTED)
        self.queue_failures.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        queue_layout.addWidget(self.queue_failures)
        delivery_layout.addWidget(queue)
        delivery_layout.addStretch(1)
        return delivery

    @staticmethod
    def _scroll_page() -> tuple[QScrollArea, QVBoxLayout]:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(16)
        scroll.setWidget(body)
        return scroll, layout

    def _destination_row(self) -> QHBoxLayout:
        destination = QHBoxLayout()
        self.destination: QComboBox = QComboBox()
        self.destination.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        for key in ("library", "mod", "world"):
            self.destination.addItem(text(f"destination.{key}"), key)
        self.destination_path: QLineEdit = QLineEdit()
        self.destination_path.setReadOnly(True)
        self.destination_button: QPushButton = QPushButton(text("destination_choose"))
        destination.addWidget(self.destination)
        destination.addWidget(self.destination_path, 1)
        destination.addWidget(self.destination_button)
        _ = self.destination.currentIndexChanged.connect(self._destination_changed)
        _ = self.destination_button.clicked.connect(self._choose_destination)
        return destination

    def _destination_changed(self, _index: int) -> None:
        controller = self.controller
        controller.output_folder, controller.world_file = None, None
        if self.destination.currentData() != "library":
            self.install_box.setChecked(False)
        self.destination_path.clear()
        self.refresh()

    def _choose_destination(self) -> None:
        kind = str(self.destination.currentIndex())
        if kind == "1":
            chosen = QFileDialog.getExistingDirectory(self, text("destination_choose"))
            if chosen:
                self.controller.output_folder = Path(chosen)
        elif kind == "2":
            chosen, _ = QFileDialog.getSaveFileName(
                self, text("export_file"), "world.rnworld", "World (*.rnworld)"
            )
            if chosen:
                self.controller.world_file = Path(chosen)
        self.refresh()

    def _queue_row(self) -> QHBoxLayout:
        row = QHBoxLayout()
        self.enqueue_button: QPushButton = QPushButton(text("enqueue"))
        self.run_queue_button: QPushButton = QPushButton(text("run_queue"))
        self.clear_queue_button: QPushButton = QPushButton(text("clear_queue"))
        self.queue_label: QLabel = QLabel()
        for widget in (
            self.enqueue_button,
            self.run_queue_button,
            self.clear_queue_button,
            self.queue_label,
        ):
            row.addWidget(widget)
        row.addStretch(1)
        _ = self.enqueue_button.clicked.connect(self._enqueue)
        _ = self.run_queue_button.clicked.connect(self._run_queue)
        _ = self.clear_queue_button.clicked.connect(self.controller.clear_queue)
        return row

    def _sketch(self) -> None:
        problem = self.controller.sketch_candidates()
        if problem:
            self.status.setText(problem)

    def _open_editor(self, continent: str | None = None) -> None:
        """Draw the land of a continent of the new world in the land editor, which covers the
        window while it is open; the continent drawn last, or America, when none is asked for."""
        controller = self.controller
        drawable = controller.drawable_continents()
        if not drawable or controller.busy:
            self.status.setText(controller.editor_problem() or text("ready_busy"))
            return
        key = next(
            (one for one in (continent, self._editor_continent, AMERICA) if one in drawable),
            drawable[0],
        )
        dialog = LandEditorDialog(self, controller, key)
        dialog.showMaximized()
        _ = dialog.exec()
        self._editor_continent = dialog.continent

    def _enqueue(self) -> None:
        problem = self.controller.enqueue()
        if problem:
            self.status.setText(problem)

    def _run_queue(self) -> None:
        problem = self.controller.start_queue()
        if problem:
            self.status.setText(problem)

    def _seed_and_code(self) -> QGridLayout:
        world = QGridLayout()
        self.seed_edit = QLineEdit()
        self.random_button = QPushButton(text("random"))
        self.code_edit = QLineEdit()
        self.code_edit.setPlaceholderText(text("code_hint"))
        self.copy_button = QPushButton(text("copy"))
        self.paste_button = QPushButton(text("paste"))
        world.addWidget(QLabel(text("seed")), 0, 0)
        world.addWidget(self.seed_edit, 0, 1)
        world.addWidget(self.random_button, 0, 2)
        world.addWidget(QLabel(text("code")), 1, 0)
        world.addWidget(self.code_edit, 1, 1)
        buttons = QHBoxLayout()
        buttons.addWidget(self.copy_button)
        buttons.addWidget(self.paste_button)
        world.addLayout(buttons, 1, 2)
        # The algorithm epoch (ADR 0013): shown only while the experimental features are on.
        self.epoch_label: QLabel = QLabel(text("epoch.title"))
        self.epoch_choice: QComboBox = QComboBox()
        self.epoch_choice.setToolTip(text("epoch.about"))
        self.epoch_label.setToolTip(text("epoch.about"))
        self.epoch_label.setVisible(False)
        self.epoch_choice.setVisible(False)
        world.addWidget(self.epoch_label, 2, 0)
        world.addWidget(self.epoch_choice, 2, 1)
        _ = self.epoch_choice.activated.connect(self._epoch_picked)
        world.setColumnStretch(1, 1)
        return world

    def _types(self) -> QGroupBox:
        types = QGroupBox(text("type"))
        layout = QVBoxLayout(types)
        self.type_choice = QComboBox()
        for name in (*random_types.MODES, *controls.offered_types(WORLD_TYPES)):
            self.type_choice.addItem(text(f"type.{name}"), name)
        self.type_about = QLabel()
        self.type_about.setWordWrap(True)
        layout.addWidget(self.type_choice)
        self.randomize_settings_button = QPushButton(text("randomize_settings"))
        self.randomize_settings_button.setToolTip(text("randomize_settings.about"))
        _ = self.randomize_settings_button.clicked.connect(self.controller.randomize_settings)
        layout.addWidget(self.randomize_settings_button)
        layout.addWidget(self.type_about)
        _ = self.type_choice.currentIndexChanged.connect(self._pick_type)
        return types

    def _quick(self) -> QGroupBox:
        box, rows = self._quick_group(text("quick"), "")
        self.quick_rows.extend(rows)
        return box

    def _quick_group(self, title: str, region: str) -> tuple[QGroupBox, list[_QuickRow]]:
        box = QGroupBox(title)
        grid = QGridLayout(box)
        hint = QLabel(text("quick_hint"))
        hint.setWordWrap(True)
        hint.setStyleSheet(MUTED)
        grid.addWidget(hint, 0, 0, 1, 2)
        rows: list[_QuickRow] = []
        for row, setting in enumerate(quick_settings.QUICK, start=1):
            line = _QuickRow(setting, self, region=region)
            line.place(grid, row)
            rows.append(line)
        if region:

            def toggled(checked: bool, key: str = region) -> None:  # noqa: FBT001 - Qt signal
                self.controller.set_region_value(key, "new_world.world_resources", int(checked))

            row_widget, check = self._world_checkbox_row("new_world.world_resources", toggled)
            self.regional_world_resources[region] = row_widget, check
            grid.addWidget(row_widget, len(quick_settings.QUICK) + 1, 0, 1, 2)
        grid.setColumnStretch(1, 1)
        return box, rows

    def _progress(self) -> QGroupBox:
        progress = QGroupBox(text("progress"))
        progress_layout = QVBoxLayout(progress)
        self.making: QLabel = QLabel()
        self.making.setStyleSheet("font-weight: 600")
        self.bar = QProgressBar()
        self.bar.setRange(0, PROGRESS_STEPS)
        self.status = QLabel()
        self.status.setWordWrap(False)
        self.status.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.status.setFixedHeight(self.status.fontMetrics().height() + 4)
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.failure_details: QPlainTextEdit = QPlainTextEdit()
        self.failure_details.setReadOnly(True)
        self.failure_details.setMinimumHeight(80)
        self.failure_details.setMaximumHeight(140)
        self.failure_details.setVisible(False)
        self.eta = QLabel()
        self.eta.setWordWrap(False)
        self.eta.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.eta.setFixedHeight(self.eta.fontMetrics().height() + 4)
        self.stage_list = QListWidget()
        self.stage_list.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        self.stage_list.setFixedHeight(140)
        self.progress_details: QToolButton = QToolButton()
        self.progress_details.setText(text("progress_details"))
        self.progress_details.setCheckable(True)
        self.progress_details.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.progress_details.setArrowType(Qt.ArrowType.RightArrow)
        progress_layout.addWidget(self.making)
        progress_layout.addWidget(self.bar)
        progress_layout.addWidget(self.status)
        progress_layout.addWidget(self.failure_details)
        progress_layout.addWidget(self.eta)
        self.retry_button: QPushButton = QPushButton(text("retry_new_seed"))
        _ = self.retry_button.clicked.connect(self._retry_new_seed)
        progress_layout.addWidget(self.retry_button, alignment=Qt.AlignmentFlag.AlignLeft)
        self.open_made_button: QPushButton = QPushButton(text("dock.open_world"))
        _ = self.open_made_button.clicked.connect(self._open_made)
        progress_layout.addWidget(self.open_made_button, alignment=Qt.AlignmentFlag.AlignLeft)
        progress_layout.addWidget(self.progress_details, alignment=Qt.AlignmentFlag.AlignLeft)
        progress_layout.addWidget(self.stage_list)
        self.stage_list.setVisible(False)
        _ = self.progress_details.toggled.connect(self._toggle_progress_details)
        return progress

    def _toggle_progress_details(self, checked: bool) -> None:  # noqa: FBT001 - Qt signal
        self.stage_list.setVisible(checked)
        self.progress_details.setArrowType(
            Qt.ArrowType.DownArrow if checked else Qt.ArrowType.RightArrow
        )

    def _customize(self) -> QWidget:
        holder = QWidget()
        layout = QVBoxLayout(holder)
        layout.setContentsMargins(0, 0, 0, 0)
        head = QHBoxLayout()
        self.customize_button = QToolButton()
        self.customize_button.setText(text("customize"))
        self.customize_button.setCheckable(True)
        self.customize_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.customize_button.setArrowType(Qt.ArrowType.RightArrow)
        self.customized = QLabel()
        self.customized.setStyleSheet(MUTED)
        head.addWidget(self.customize_button)
        head.addWidget(self.customized, 1)
        layout.addLayout(head)
        self.control_sections: dict[str, QGroupBox] = {}
        self.customize_box = QWidget()
        box = QVBoxLayout(self.customize_box)
        hint = QLabel(text("customize_hint"))
        hint.setWordWrap(True)
        hint.setStyleSheet(MUTED)
        box.addWidget(hint)
        for group in controls.GROUPS:
            section = QGroupBox(text(f"group.{group}"))
            self.control_sections[group] = section
            members = [control for control in controls.ADVANCED if control.group == group]
            group_rows, extra_holder = self._populate_group(section, members)
            self.rows.extend(group_rows)
            if extra_holder is not None:
                self.american_extra_resources = extra_holder
            box.addWidget(section)
        self.reset_all = QPushButton(text("reset_all"))
        _ = self.reset_all.clicked.connect(self.controller.reset_values)
        box.addWidget(self.reset_all, alignment=Qt.AlignmentFlag.AlignLeft)
        self.customize_box.setVisible(False)
        layout.addWidget(self.customize_box)
        _ = self.customize_button.toggled.connect(self._toggle_customize)
        return holder

    def _place_by_family(
        self, grid: QGridLayout, members: list[controls.Control], row: int, region: str
    ) -> tuple[list[_ControlRow], int]:
        """Put the sliders of ``members`` into ``grid`` from ``row``, a caption over each family;
        returns them and the first free row."""
        placed: list[_ControlRow] = []
        for family, family_members in _by_family(members):
            if family is not None:
                grid.addWidget(_family_caption(family), row, 0, 1, 4)
                row += 1
            for control in family_members:
                line = _ControlRow(control, self, region=region)
                line.place(grid, row)
                placed.append(line)
                row += 1
        return placed, row

    def _populate_group(
        self, box: QGroupBox, members: list[controls.Control], *, region: str = ""
    ) -> tuple[list[_ControlRow], QWidget | None]:
        grid = QGridLayout(box)
        grid.setColumnStretch(1, 1)
        offset = 0
        if box.title() == text("group.resources"):
            explanation = QLabel(text("group.resources.about"))
            explanation.setWordWrap(True)
            grid.addWidget(explanation, 0, 0, 1, 4)
            offset = 1
        native = [c for c in members if not controls.is_extra_resource(c, region=region)]
        extra = [c for c in members if controls.is_extra_resource(c, region=region)]
        rows, row = self._place_by_family(grid, native, offset, region)
        extra_holder: QWidget | None = None
        if extra:
            extra_holder = QWidget()
            extra_layout = QVBoxLayout(extra_holder)
            extra_layout.setContentsMargins(0, 6, 0, 0)
            toggle = QToolButton()
            toggle.setText(text("resources.missing"))
            toggle.setCheckable(True)
            toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            toggle.setArrowType(Qt.ArrowType.RightArrow)
            extra_layout.addWidget(toggle, alignment=Qt.AlignmentFlag.AlignLeft)
            details = QWidget()
            details.hide()
            details_layout = QVBoxLayout(details)
            details_layout.setContentsMargins(0, 0, 0, 0)
            about = QLabel(text("resources.missing.about"))
            about.setWordWrap(True)
            about.setStyleSheet(MUTED)
            details_layout.addWidget(about)
            extra_grid = QGridLayout()
            extra_grid.setColumnStretch(1, 1)
            extra_rows, _next = self._place_by_family(extra_grid, extra, 0, region)
            rows.extend(extra_rows)
            details_layout.addLayout(extra_grid)

            def toggled(checked: bool) -> None:  # noqa: FBT001 - Qt toggle signal
                details.setVisible(checked)
                toggle.setArrowType(Qt.ArrowType.DownArrow if checked else Qt.ArrowType.RightArrow)

            _ = toggle.toggled.connect(toggled)
            extra_layout.addWidget(details)
            grid.addWidget(extra_holder, row, 0, 1, 4)
        return rows, extra_holder

    def _world_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText(text("name_hint", limit=worldname.MAX_NAME))
        self.name_edit.setMaxLength(worldname.MAX_NAME)
        font = QFont(self.name_edit.font())
        font.setPointSizeF(font.pointSizeF() * 1.4)
        font.setBold(True)
        self.name_edit.setFont(font)
        self.name_edit.setFrame(False)
        layout.addWidget(self.name_edit)
        self.world_tabs = QTabWidget()
        layout.addWidget(self.world_tabs, 1)
        self.world_notice = QLabel()
        self.world_notice.setWordWrap(True)
        self.world_notice.setStyleSheet(RED)
        self.world_notice.setVisible(False)
        layout.addWidget(self.world_notice)
        _ = self.world_tabs.addTab(self._overview_page(), text("tab.world"))
        self.maps = MapsPanel()
        _ = self.world_tabs.addTab(self.maps, text("tab.maps"))
        self.edit_panel = EditPanel(self.controller)
        # In a scroll area, so that its lists do not raise the smallest height of the window.
        edit_scroll = QScrollArea()
        edit_scroll.setWidgetResizable(True)
        edit_scroll.setFrameShape(QFrame.Shape.NoFrame)
        edit_scroll.setWidget(self.edit_panel)
        _ = self.world_tabs.addTab(edit_scroll, text("tab.edit"))
        _ = self.world_tabs.addTab(self._notes_page(), text("tab.notes"))
        _ = self.world_tabs.addTab(self._tools_page(), text("tab.tools"))
        self.task_line = QLabel()
        self.task_line.setWordWrap(True)
        self.task_bar = QProgressBar()
        self.task_bar.setRange(0, PROGRESS_STEPS)
        layout.addWidget(self.task_line)
        layout.addWidget(self.task_bar)
        self._connect_world_page()
        return page

    def _overview_page(self) -> QScrollArea:
        overview = QScrollArea()
        overview.setWidgetResizable(True)
        overview.setFrameShape(QFrame.Shape.NoFrame)
        overview_body = QWidget()
        overview.setWidget(overview_body)
        inner = QVBoxLayout(overview_body)
        self.preview = PreviewView()
        self.preview.setMaximumHeight(280)
        inner.addWidget(self.preview, 3)
        self.preview_caption = QLabel()
        self.preview_caption.setWordWrap(True)
        self.preview_caption.setStyleSheet(MUTED)
        inner.addWidget(self.preview_caption)
        self.world_lobby_cover: QCheckBox = QCheckBox(text("lobby_cover"))
        self.world_lobby_cover.setToolTip(text("world_visibility_hint"))
        _ = self.world_lobby_cover.toggled.connect(self._world_lobby_cover_changed)
        inner.addWidget(self.world_lobby_cover)
        self.visibility_hint: QLabel = QLabel(text("world_visibility_hint"))
        self.visibility_hint.setWordWrap(True)
        inner.addWidget(self.visibility_hint)
        inner.addLayout(self._world_buttons())
        self.note = QLabel()
        self.note.setWordWrap(True)
        inner.addWidget(self.note)
        self.advice = QLabel()
        self.advice.setWordWrap(True)
        self.advice.setFrameShape(QFrame.Shape.StyledPanel)
        self.advice.setMargin(8)
        inner.addWidget(self.advice)
        return overview

    def _lobby_cover_toggled(self, checked: bool) -> None:  # noqa: FBT001 - Qt signal
        self.controller.set_show_new_world(not checked)

    def _world_lobby_cover_changed(self, checked: bool) -> None:  # noqa: FBT001 - Qt signal
        world = self.controller.selected_world()
        if world is not None:
            problem = self.controller.set_world_visibility(world, show=not checked)
            # Refresh first: showing a world that was not shown yet clears the notice.
            self.refresh()
            self._tell(problem or text("visibility_updated"))

    def _tools_page(self) -> QScrollArea:
        page, layout = self._scroll_page()
        versions = QGroupBox(text("world_versions"))
        versions_layout = QVBoxLayout(versions)
        self.versions_note = QLabel()
        self.versions_note.setWordWrap(True)
        self.versions_note.setFrameShape(QFrame.Shape.StyledPanel)
        self.versions_note.setMargin(8)
        self.versions_note.setVisible(False)
        versions_layout.addWidget(self.versions_note)
        versions_layout.addLayout(self._version_buttons())
        layout.addWidget(versions)
        files = QGroupBox(text("world_share"))
        files_layout = QVBoxLayout(files)
        files_layout.addLayout(self._file_buttons())
        layout.addWidget(files)
        details = QGroupBox(text("world_details"))
        details_layout = QVBoxLayout(details)
        details_layout.addLayout(self._details())
        self.check_button = QPushButton(text("check"))
        self.check_button.setToolTip(text("check_tip"))
        details_layout.addWidget(self.check_button, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(details)
        self.delete_button = QPushButton(text("delete"))
        layout.addWidget(self.delete_button, alignment=Qt.AlignmentFlag.AlignRight)
        layout.addStretch(1)
        return page

    def _notes_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.starred_box: QCheckBox = QCheckBox(text("starred"))
        self.user_tag_edit: QLineEdit = QLineEdit()
        self.user_tag_edit.setMaxLength(64)
        self.user_tag_edit.setPlaceholderText(text("user_tag"))
        self.notes_edit: QPlainTextEdit = QPlainTextEdit()
        self.notes_edit.setPlaceholderText(text("notes_hint"))
        self.save_notes_button: QPushButton = QPushButton(text("save_notes"))
        _ = self.save_notes_button.clicked.connect(self._save_notes)
        for widget in (
            self.starred_box,
            self.user_tag_edit,
            self.notes_edit,
            self.save_notes_button,
        ):
            layout.addWidget(widget)
        return page

    def _save_notes(self) -> None:
        world = self.controller.selected_world()
        if world is not None:
            self.controller.annotate(
                world,
                self.notes_edit.toPlainText(),
                self.user_tag_edit.text(),
                starred=self.starred_box.isChecked(),
            )
            self._tell(text("notes_saved"))

    def _connect_world_page(self) -> None:
        _ = self.world_tabs.currentChanged.connect(self.maps.shown_now)
        _ = self.name_edit.editingFinished.connect(self._renamed)
        _ = self.copy_code_button.clicked.connect(self._copy_world_code)
        _ = self.add_button.clicked.connect(self._add)
        _ = self.remove_button.clicked.connect(self._remove)
        _ = self.open_button.clicked.connect(self._open_world)
        _ = self.like_button.clicked.connect(self._like)
        _ = self.check_button.clicked.connect(self._check)
        _ = self.delete_button.clicked.connect(self._delete)
        _ = self.maps.reveal_requested.connect(self._reveal)
        _ = self.save_button.clicked.connect(self._save_picture)
        _ = self.compare_button.clicked.connect(self._compare)

    def _details(self) -> QFormLayout:
        form = QFormLayout()
        self.details = {}
        for key in (
            "code",
            "type",
            "seed",
            "custom",
            "made",
            "build",
            "generator",
            "place",
            "reproduce",
        ):
            label = QLabel()
            label.setWordWrap(True)
            label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self.details[key] = label
            if key == "code":
                row = QHBoxLayout()
                row.addWidget(label, 1)
                self.copy_code_button = QPushButton(text("copy_code"))
                row.addWidget(self.copy_code_button)
                form.addRow(text(f"detail.{key}"), row)
            else:
                form.addRow(text(f"detail.{key}"), label)
        return form

    def _world_buttons(self) -> QGridLayout:
        buttons = QGridLayout()
        self.add_button = QPushButton(text("add"))
        self.remove_button = QPushButton(text("remove"))
        self.open_button = QPushButton(text("open_folder"))
        self.save_button = QPushButton(text("save_picture"))
        self.save_button.setToolTip(text("save_picture_tip"))
        self.compare_button = QPushButton(text("compare"))
        buttons.addWidget(self.add_button, 0, 0)
        buttons.addWidget(self.remove_button, 0, 0)
        buttons.addWidget(self.open_button, 0, 1)
        buttons.addWidget(self.save_button, 1, 0)
        buttons.addWidget(self.compare_button, 1, 1)
        return buttons

    def _version_buttons(self) -> QGridLayout:
        row = QGridLayout()
        self.like_button = QPushButton(text("like_this"))
        self.peoples_button = QPushButton(text("part.peoples.button"))
        self.resources_button = QPushButton(text("part.resources.button"))
        self.edit_button = QPushButton(text("edit_same_land"))
        self.parent_button = QPushButton(text("previous_version"))
        self.undo_button: QPushButton = QPushButton(text("undo_roll"))
        self.keep_both = QCheckBox(text("keep_both"))
        self.peoples_button.setToolTip(text("part.peoples.tip"))
        self.resources_button.setToolTip(text("part.resources.tip"))
        self.edit_button.setToolTip(text("edit_same_land_tip"))
        self.keep_both.setToolTip(text("keep_both_tip"))
        for number, widget in enumerate(
            (
                self.peoples_button,
                self.resources_button,
                self.edit_button,
                self.parent_button,
                self.undo_button,
                self.keep_both,
                self.like_button,
            )
        ):
            line, column = divmod(number, 2)
            row.addWidget(widget, line, column)
        _ = self.peoples_button.clicked.connect(lambda: self._reroll("peoples"))
        _ = self.resources_button.clicked.connect(lambda: self._reroll("resources"))
        _ = self.edit_button.clicked.connect(self._edit)
        _ = self.parent_button.clicked.connect(self._previous_version)
        _ = self.undo_button.clicked.connect(self._undo)
        return row

    def _file_buttons(self) -> QGridLayout:
        row = QGridLayout()
        self.export_button = QPushButton(text("export_file"))
        self.export_button.setToolTip(text("export_file_tip"))
        self.send_button = QPushButton(text("send_built"))
        self.send_button.setToolTip(text("send_built_tip"))
        self.copy_mod_button = QPushButton(text("copy_mod"))
        self.copy_mod_button.setToolTip(text("copy_mod_tip"))
        self.copy_tag_button: QPushButton = QPushButton(text("copy_tag"))
        self.copy_picture_button: QPushButton = QPushButton(text("copy_picture"))
        for number, button in enumerate(
            (
                self.export_button,
                self.send_button,
                self.copy_mod_button,
                self.copy_tag_button,
                self.copy_picture_button,
            )
        ):
            line, column = divmod(number, 2)
            row.addWidget(button, line, column)
        _ = self.export_button.clicked.connect(self._export_file)
        _ = self.send_button.clicked.connect(self._send_built)
        _ = self.copy_mod_button.clicked.connect(self._copy_mod)
        _ = self.copy_tag_button.clicked.connect(self._copy_tag)
        _ = self.copy_picture_button.clicked.connect(self._copy_picture)
        return row

    def _stray_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        title = QLabel(text("stray_name"))
        font = QFont(title.font())
        font.setPointSizeF(font.pointSizeF() * 1.4)
        font.setBold(True)
        title.setFont(font)
        self.stray_about = QLabel()
        self.stray_about.setWordWrap(True)
        row = QHBoxLayout()
        self.stray_remove = QPushButton(text("remove"))
        self.stray_open = QPushButton(text("open_folder"))
        row.addWidget(self.stray_remove)
        row.addWidget(self.stray_open)
        row.addStretch(1)
        layout.addWidget(title)
        layout.addWidget(self.stray_about)
        layout.addLayout(row)
        layout.addStretch(1)
        _ = self.stray_remove.clicked.connect(self._remove)
        _ = self.stray_open.clicked.connect(self._open_stray)
        return page

    # -- the controller's state, drawn ------------------------------------------------------------

    def refresh(self) -> None:
        """Make every widget equal to the controller."""
        self._refresh_header()
        self._refresh_list()
        selection = self.controller.selection
        if self.controller.selected_world() is not None:
            self.stack.setCurrentWidget(self.world_page)
            self._refresh_world()
        elif selection.startswith(STRAY) and self.controller.selected_stray() is not None:
            self.stack.setCurrentWidget(self.stray_page)
            self._refresh_stray()
        else:
            self.stack.setCurrentWidget(self.new_page)
        self._refresh_new()
        self._refresh_selection()
        self._report_transfer_failure()
        controller = self.controller
        if (
            controller.task is Task.CANDIDATES
            and controller.phase in {Phase.FINISHED, Phase.CANCELLED}
            and bool(controller.candidates)
            and self._sketched != controller.runs
        ):
            self._sketched = controller.runs
            self.candidates_dialog = CandidatesDialog(self, controller)
            self.candidates_dialog.show()
        free = parallel.available_memory()
        threads = parallel.thread_count()
        self.resources.setText(
            text("resources_unknown", threads=threads)
            if free is None
            else text("resources", threads=threads, free=f"{free / GIB:.1f}")
        )

    def _refresh_header(self) -> None:
        controller = self.controller
        lines: list[str] = []
        if controller.game is not None:
            game = str(controller.game.directory)
            build = controller.game.build_id
            lines.append(
                text("game_line", build=build, game=game)
                if build
                else text("game_line_unknown", game=game)
            )
        if controller.profile is not None:
            lines.append(text("profile_line", profile=str(controller.profile.directory)))
        self.game_line.setToolTip("\n".join(lines))
        self.game_line.setText(
            text("game_status", build=controller.game.build_id or "?")
            if controller.game is not None
            else TITLE
        )
        self.problem_line.setText(
            text("game_missing")
            if controller.game is None
            else text("profile_missing")
            if controller.profile is None
            else ""
        )
        self.problem_line.setVisible(bool(self.problem_line.text()))

    def _refresh_list(self) -> None:
        controller = self.controller
        selected = tuple(
            cast("object", item.data(Qt.ItemDataRole.UserRole))
            for item in self.world_list.selectedItems()
        )
        current = cast("QListWidgetItem | None", self.world_list.currentItem())
        current_id = (
            cast("object", current.data(Qt.ItemDataRole.UserRole)) if current is not None else None
        )
        preserve = current_id == controller.selection
        _ = self.world_list.blockSignals(True)  # noqa: FBT003 - Qt synchronization
        listed = controller.listed()
        key = (
            str(controller.preferences.show_new_world),
            *(
                "|".join(
                    (
                        w.id,
                        w.name,
                        str(w.starred),
                        w.user_tag,
                        controller.placement(w).value,
                        str(depth),
                        str(controller.shown(w)),
                    )
                )
                for w, depth in listed
            ),
            *(f"{STRAY}{stray.name}" for stray in controller.strays),
        )
        if key != self._list_key:
            self._list_key = key
            _ = self.world_list.blockSignals(True)  # noqa: FBT003 - Qt's own call
            self.world_list.clear()
            first = QListWidgetItem(text("new_world"))
            first.setData(Qt.ItemDataRole.UserRole, NEW)
            first.setIcon(_new_world_icon())
            self.world_list.addItem(first)
            for world, depth in listed:
                self.world_list.addItem(self._world_item(world, depth))
            for stray in controller.strays:
                item = QListWidgetItem(
                    f"{text('stray_name')}\n{text('stray_line', folder=stray.name)}"
                )
                item.setData(Qt.ItemDataRole.UserRole, f"{STRAY}{stray.name}")
                item.setData(FILTER_TEXT, stray.name.casefold())
                item.setData(FILTER_PLACE, Placement.IN_GAME.value)
                item.setData(FILTER_STARRED, False)  # noqa: FBT003 - a stray is no favourite
                self.world_list.addItem(item)
            self._filter_library()
        running = controller.busy and controller.task is Task.GENERATE
        if self.world_list.count():
            self.world_list.item(0).setText(
                text("new_world_running", percent=_progress_percent(controller.fraction))
                if running
                else text("new_world")
            )
        for row in range(self.world_list.count()):
            item = self.world_list.item(row)
            item.setSelected(
                item.data(Qt.ItemDataRole.UserRole) in selected
                if preserve
                else item.data(Qt.ItemDataRole.UserRole) == controller.selection
            )
            if item.data(Qt.ItemDataRole.UserRole) == controller.selection:
                self.world_list.setCurrentItem(item, QItemSelectionModel.SelectionFlag.NoUpdate)
        _ = self.world_list.blockSignals(False)  # noqa: FBT003 - Qt synchronization

    def _filter_library(self) -> None:
        """Hide the worlds that do not hold the filter's words or are not in the chosen view;
        the new world stays first."""
        needle = self.library_filter.text().strip().casefold()
        view = cast("str", self.library_view.currentData())
        for row in range(1, self.world_list.count()):
            item = self.world_list.item(row)
            words = cast("str", item.data(FILTER_TEXT) or "")
            place = cast("object", item.data(FILTER_PLACE))
            starred = cast("object", item.data(FILTER_STARRED))
            hidden = bool(needle) and needle not in words
            if view == "in_game":
                hidden = hidden or place != Placement.IN_GAME.value
            elif view == "starred":
                hidden = hidden or starred is not True
            item.setHidden(hidden)

    def selected_entries(self) -> tuple[str, ...]:
        """The selected world and stray IDs, excluding the new-world action."""
        return tuple(
            key
            for item in self.world_list.selectedItems()
            if isinstance(key := cast("object", item.data(Qt.ItemDataRole.UserRole)), str)
            and key != NEW
        )

    def _refresh_selection(self) -> None:
        controller = self.controller
        selected = self.selected_entries()
        installed = len(controller.removable_entries(selected))
        worlds = sum(world.id in selected for world in controller.worlds)
        self.selection_label.setText(
            text("selection_count", count=len(selected), installed=installed)
        )
        self.select_all_button.setEnabled(bool(controller.worlds or controller.strays))
        problem = controller.removal_problem() or (text("remove_none") if not installed else None)
        self.library_remove.setText(text("library_remove", count=installed))
        self.library_remove.setEnabled(problem is None)
        self.library_remove.setToolTip(problem or text("remove_tip"))
        problem = (
            text("ready_busy") if controller.busy else text("delete_none") if not worlds else None
        )
        self.library_delete.setText(text("library_delete", count=worlds))
        self.library_delete.setEnabled(problem is None)
        self.library_delete.setToolTip(problem or text("delete_tip"))
        multiple = len(selected) > 1
        self.remove_button.setText(
            text("remove_count", count=installed) if multiple else text("remove")
        )
        self.delete_button.setText(
            text("delete_count", count=worlds) if multiple else text("delete")
        )
        message = ""
        if controller.task in {Task.REMOVE, Task.DELETE}:
            if controller.busy:
                message = text(f"task.{controller.task.value}")
            elif controller.phase is Phase.FAILED:
                message = text(
                    "task_failed", message=controller.message, report_hint=text("report_hint")
                )
            elif controller.phase is Phase.FINISHED:
                message = text(
                    "batch_removed" if controller.task is Task.REMOVE else "batch_deleted"
                )
            elif controller.phase is Phase.CANCELLED:
                message = text("batch_cancelled")
        self.library_status.setText(message)
        self.library_status.setVisible(bool(message))

    def _select_all_worlds(self) -> None:
        self.world_list.selectAll()
        if self.world_list.count():
            self.world_list.item(0).setSelected(False)

    def _remove_entries(self) -> None:
        problem = self.controller.remove_entries(self.selected_entries())
        if problem:
            self.library_status.setText(problem)
            self.library_status.show()

    def _delete_entries(self) -> None:
        selected = self.selected_entries()
        worlds = [world for world in self.controller.worlds if world.id in selected]
        if not worlds:
            return
        answer = QMessageBox.question(
            self,
            text("delete_many_title", count=len(worlds)),
            text(
                "delete_many_question",
                count=len(worlds),
                names="\n".join(self.controller.name(world) for world in worlds),
            ),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            problem = self.controller.delete_entries(selected)
            if problem:
                self.library_status.setText(problem)
                self.library_status.show()

    def _world_item(self, world: World, depth: int = 0) -> QListWidgetItem:
        controller = self.controller
        when = datetime.fromtimestamp(world.created).astimezone().strftime(DATE)
        place = text(f"list.{controller.placement(world).value}")
        line = text("world_line", when=when, place=place)
        if world.part:
            line = f"{text(f'part.{world.part}')} · {line}"
        title = f"{VERSION_MARK * depth}{'* ' if world.starred else ''}{controller.name(world)}"
        item = QListWidgetItem(f"{title}\n{VERSION_MARK * depth}{line}")
        item.setToolTip(world.user_tag)
        item.setData(Qt.ItemDataRole.UserRole, world.id)
        words = (controller.name(world), world.user_tag, world.preset, world.id, line)
        item.setData(FILTER_TEXT, " ".join(words).casefold())
        item.setData(FILTER_PLACE, controller.placement(world).value)
        item.setData(FILTER_STARRED, world.starred)
        picture = controller.picture(world)
        if picture is not None:
            item.setIcon(
                QIcon(
                    QPixmap(str(picture)).scaled(
                        *ICON_SIZE,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
            )
        return item

    def _keep_row(self) -> QHBoxLayout:
        """The checkbox that keeps the real Americas (ADR 0012), its hint and an ⓘ mark."""
        self.keep_geography: QCheckBox = QCheckBox(text("control.new_world.keep_geography"))
        self.keep_geography.setChecked(bool(self.controller.value("new_world.keep_geography")))
        keep_tip = _wrapped_tip(text("control.new_world.keep_geography.info"))
        self.keep_geography.setToolTip(keep_tip)
        _ = self.keep_geography.toggled.connect(self._keep_toggled)
        keep_hint = QLabel(text("control.new_world.keep_geography.about"))
        keep_hint.setStyleSheet(MUTED)
        keep_hint.setToolTip(keep_tip)
        self.keep_help: QLabel = QLabel("ⓘ")
        self.keep_help.setCursor(Qt.CursorShape.PointingHandCursor)
        self.keep_help.setStyleSheet(MUTED)
        self.keep_help.setToolTip(keep_tip)
        keep_row = QHBoxLayout()
        keep_row.setContentsMargins(0, 0, 0, 0)
        keep_row.setSpacing(6)
        keep_row.addWidget(self.keep_geography)
        keep_row.addWidget(keep_hint)
        keep_row.addWidget(self.keep_help, 0, Qt.AlignmentFlag.AlignVCenter)
        keep_row.addStretch(1)
        return keep_row

    def _world_checkbox_row(
        self, key: str, slot: Callable[[bool], None]
    ) -> tuple[QWidget, QCheckBox]:
        """A World-tab checkbox with its short hint and an ⓘ tooltip."""
        holder = QWidget()
        check = QCheckBox(text(f"control.{key}"))
        tip = _wrapped_tip(text(f"control.{key}.info"))
        check.setToolTip(tip)
        _ = check.toggled.connect(slot)
        hint = QLabel(text(f"control.{key}.about"))
        hint.setStyleSheet(MUTED)
        hint.setToolTip(tip)
        help_mark = QLabel("ⓘ")
        help_mark.setCursor(Qt.CursorShape.PointingHandCursor)
        help_mark.setStyleSheet(MUTED)
        help_mark.setToolTip(tip)
        row = QHBoxLayout(holder)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        row.addWidget(check)
        row.addWidget(hint)
        row.addWidget(help_mark, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addStretch(1)
        return holder, check

    def _reveal_row(self) -> QHBoxLayout:
        """The checkbox that reveals the New World at the campaign start, its hint and an ⓘ mark."""
        self.reveal_at_start: QCheckBox = QCheckBox(text("control.new_world.reveal_at_start"))
        self.reveal_at_start.setChecked(bool(self.controller.value("new_world.reveal_at_start")))
        reveal_tip = _wrapped_tip(text("control.new_world.reveal_at_start.info"))
        self.reveal_at_start.setToolTip(reveal_tip)
        _ = self.reveal_at_start.toggled.connect(self._reveal_toggled)
        reveal_hint = QLabel(text("control.new_world.reveal_at_start.about"))
        reveal_hint.setStyleSheet(MUTED)
        reveal_hint.setToolTip(reveal_tip)
        self.reveal_help: QLabel = QLabel("ⓘ")
        self.reveal_help.setCursor(Qt.CursorShape.PointingHandCursor)
        self.reveal_help.setStyleSheet(MUTED)
        self.reveal_help.setToolTip(reveal_tip)
        reveal_row = QHBoxLayout()
        reveal_row.setContentsMargins(0, 0, 0, 0)
        reveal_row.setSpacing(6)
        reveal_row.addWidget(self.reveal_at_start)
        reveal_row.addWidget(reveal_hint)
        reveal_row.addWidget(self.reveal_help, 0, Qt.AlignmentFlag.AlignVCenter)
        reveal_row.addStretch(1)
        return reveal_row

    def _ocean_toggled(self, checked: bool) -> None:  # noqa: FBT001 - Qt checkbox
        self.controller.set_value("new_world.expand_oceans", int(checked))

    def _keep_toggled(self, checked: bool) -> None:  # noqa: FBT001 - Qt checkbox
        self.controller.set_value("new_world.keep_geography", int(checked))

    def _reveal_toggled(self, checked: bool) -> None:  # noqa: FBT001 - Qt checkbox
        self.controller.set_value("new_world.reveal_at_start", int(checked))

    def _world_resources_toggled(self, checked: bool) -> None:  # noqa: FBT001 - Qt checkbox
        self.controller.set_value("new_world.world_resources", int(checked))

    def _scenario_picked(self, index: int) -> None:
        code = cast("object", self.scenario_choice.itemData(index))
        if isinstance(code, int):
            self.controller.set_value("new_world.scenario", code)

    def _refresh_estimate(self, controller: Controller) -> None:
        try:
            estimate = controller.estimated_locations()
            tip = text("estimate_tip")
            self.estimate.setText(text("estimate", count=grouped(estimate)))
            style = RED if estimate > controls.LOCATION_BUDGET else MUTED
            near = estimate > controls.LOCATION_BUDGET * BUDGET_NEAR
            colour = (
                "#d2453c"
                if estimate > controls.LOCATION_BUDGET
                else "#d9a23e"
                if near
                else "#52b071"
            )
            self.budget_meter.setValue(min(estimate, ENGINE_LOCATIONS))
            self.budget_meter.setStyleSheet(f"QProgressBar::chunk {{ background: {colour}; }}")
            self.budget_meter.setVisible(True)
            self.estimate.setStyleSheet(style)
            self.estimate.setToolTip(tip)
            self.estimate_help.setStyleSheet(style)
            self.estimate_help.setToolTip(tip)
            self.estimate_help.setVisible(True)
        except ValueError:
            self.budget_meter.setVisible(False)
            self.estimate.setText("")
            self.estimate.setToolTip("")
            self.estimate_help.setToolTip("")
            self.estimate_help.setVisible(False)

    def _refresh_ocean_option(self, busy: bool) -> None:  # noqa: FBT001 - UI state
        america = self.controller.continent_selection()["america"]
        keeps = america and bool(self.controller.value("new_world.keep_geography"))
        _ = self.keep_geography.blockSignals(True)  # noqa: FBT003 - Qt synchronization
        self.keep_geography.setChecked(keeps)
        _ = self.keep_geography.blockSignals(False)  # noqa: FBT003 - Qt synchronization
        self.keep_geography.setEnabled(not busy)
        self.keep_box.setVisible(america and (self.controller.preset == "omerika" or keeps))
        # A world that keeps the real Americas has no ocean to expand and no New World to cover.
        for widget in (self.expand_oceans, self.ocean_hint, self.ocean_help):
            widget.setVisible(america and not keeps)
        self.visibility_box.setVisible(
            not keeps
            or any(
                enabled
                for name, enabled in self.controller.continent_selection().items()
                if name != "america"
            )
        )
        _ = self.expand_oceans.blockSignals(True)  # noqa: FBT003 - Qt synchronization
        self.expand_oceans.setChecked(bool(self.controller.value("new_world.expand_oceans")))
        _ = self.expand_oceans.blockSignals(False)  # noqa: FBT003 - Qt synchronization
        self.expand_oceans.setEnabled(not busy)
        _ = self.reveal_at_start.blockSignals(True)  # noqa: FBT003 - Qt synchronization
        self.reveal_at_start.setChecked(bool(self.controller.value("new_world.reveal_at_start")))
        _ = self.reveal_at_start.blockSignals(False)  # noqa: FBT003 - Qt synchronization
        self.reveal_at_start.setEnabled(not busy)
        self.american_reveal.setVisible(america)
        _ = self.world_resources.blockSignals(True)  # noqa: FBT003 - Qt synchronization
        self.world_resources.setChecked(bool(self.controller.value("new_world.world_resources")))
        _ = self.world_resources.blockSignals(False)  # noqa: FBT003 - Qt synchronization
        self.world_resources.setEnabled(not busy)
        self.american_world_resources.setVisible(
            america and not keeps and self.controller.algorithm >= epoch.EXTRA_RESOURCES
        )

    def _refresh_african_options(
        self, settings: RegionalSettings, *, enabled: bool, busy: bool
    ) -> None:
        vanilla_scenario = self.controller.scenario() == scenarios.VANILLA_CODE
        for name, policy in (("morocco", settings.morocco), ("mamluks", settings.mamluks)):
            if policy is None:
                continue
            label, combo = self.african_policies[name]
            _ = combo.blockSignals(True)  # noqa: FBT003 - Qt synchronization
            combo.setCurrentIndex(combo.findData(policy.value))
            _ = combo.blockSignals(False)  # noqa: FBT003 - Qt synchronization
            shown = enabled and (name != "morocco" or vanilla_scenario)
            combo.setVisible(shown)
            label.setVisible(shown)
            combo.setEnabled(not busy)
        has_strait = self.controller.algorithm >= epoch.NATURAL_LINKS
        land_bridge = settings.iberia_connection in {"allowed", "required"}
        for box, checked in (
            (self.asia_connection, settings.require_asia_connection),
            (self.vanilla_asia_connection, settings.require_vanilla_asia_connection),
            (self.iberia_connection, land_bridge),
            (self.iberia_required, settings.iberia_connection == "required"),
            (self.iberia_strait, settings.iberia_connection == "strait"),
        ):
            _ = box.blockSignals(True)  # noqa: FBT003 - Qt synchronization
            box.setChecked(checked)
            _ = box.blockSignals(False)  # noqa: FBT003 - Qt synchronization
            box.setVisible(enabled)
            box.setEnabled(not busy)
        self.vanilla_asia_connection.setVisible(enabled and settings.require_asia_connection)
        self.iberia_required.setVisible(enabled and land_bridge)
        self.iberia_strait.setVisible(enabled and has_strait)
        self._refresh_african_realms(settings, enabled=enabled, busy=busy)

    def _refresh_african_realms(
        self, settings: RegionalSettings, *, enabled: bool, busy: bool
    ) -> None:
        options = self.controller.african_realm_options()
        names = self.controller.african_realm_names()
        shown = enabled and bool(options)
        self.realms_title.setVisible(shown)
        self.realms_about.setVisible(shown)
        for tag, box in self.realm_boxes.items():
            _ = box.blockSignals(True)  # noqa: FBT003 - Qt synchronization
            box.setText(names[tag])
            box.setChecked(tag in settings.keep)
            _ = box.blockSignals(False)  # noqa: FBT003 - Qt synchronization
            box.setVisible(shown and tag in options)
            box.setEnabled(not busy)

    def _refresh_scenario(self, *, busy: bool) -> int:
        scenario_visible = self.controller.algorithm >= epoch.DAWN_OF_DISCOVERY
        scenario = self.controller.scenario()
        scenario_spec = scenarios.spec_of(scenario)
        for widget in (self.scenario_label, self.scenario_choice, self.scenario_hint):
            widget.setVisible(scenario_visible)
        _ = self.scenario_choice.blockSignals(True)  # noqa: FBT003 - Qt synchronization
        idx = self.scenario_choice.findData(scenario)
        if idx >= 0:
            self.scenario_choice.setCurrentIndex(idx)
        _ = self.scenario_choice.blockSignals(False)  # noqa: FBT003 - Qt synchronization
        self.scenario_choice.setEnabled(not busy)
        self.scenario_hint.setText(text(f"scenario.{scenario_spec.key}.about"))
        has_warning = scenario_visible and scenario_spec.workshop_id is not None
        self.scenario_warning.setVisible(has_warning)
        if has_warning:
            self.scenario_warning.setText(
                text("scenario.mod_warning", mod=text(f"scenario.{scenario_spec.key}"))
            )
        return scenario

    def _refresh_regional_section(self, name: str, *, enabled: bool, busy: bool) -> None:
        preset = self.regional_presets[name]
        settings = self.controller.region_settings(name)
        _ = preset.blockSignals(True)  # noqa: FBT003 - Qt synchronization
        preset.setCurrentIndex(preset.findData(settings.preset))
        _ = preset.blockSignals(False)  # noqa: FBT003 - Qt synchronization
        preset.setEnabled(enabled and not busy)
        box, quick_rows = self.regional_quick[name]
        box.setVisible(enabled)
        for quick_row in quick_rows:
            quick_row.show(shown=controls.quick_shown(quick_row.quick.name, settings.preset))
            quick_row.refresh(
                self.controller.region_quick_level(name, quick_row.quick.name),
                enabled=not busy,
            )
        if name in self.regional_world_resources:
            pool_row, pool_check = self.regional_world_resources[name]
            _ = pool_check.blockSignals(True)  # noqa: FBT003 - Qt synchronization
            pool_check.setChecked(bool(settings.new_world.world_resources))
            _ = pool_check.blockSignals(False)  # noqa: FBT003 - Qt synchronization
            pool_check.setEnabled(not busy)
            pool_row.setVisible(self.controller.algorithm >= epoch.EXTRA_RESOURCES)
        page = self.regional_pages[name]
        if enabled and name not in self.regional_controls:
            section, rows = self._regional_advanced(name)
            page.addWidget(section)
            self.regional_controls[name] = section, rows
        if name in self.regional_extra_resources:
            self.regional_extra_resources[name].setVisible(
                self.controller.algorithm >= epoch.EXTRA_RESOURCES
            )
        if name in self.regional_fantasy:
            self.regional_fantasy[name].setVisible(
                self.controller.fantasy_offered(name) and settings.preset != controls.FANTASY_TYPE
            )
        parent = page.parentWidget()
        if parent is not None:
            parent.setVisible(enabled)
        if name == "africa":
            self._refresh_african_options(settings, enabled=enabled, busy=busy)
        if enabled:
            defaults = self.controller.region_settings(name, defaults=True)
            _, rows = self.regional_controls[name]
            for row in rows:
                value = controls.region_value(row.control, settings)
                default = controls.region_value(row.control, defaults)
                row.refresh(value, changed=value != default, enabled=not busy)
                row.show(controls.type_shows(row.control, settings.preset))

    def _refresh_regions(self, *, busy: bool) -> None:
        _ = self._refresh_scenario(busy=busy)
        selection = self.controller.continent_selection()
        america = selection["america"]
        circumnavigation = self.controller.sea_circumnavigation()
        _ = self.circumnavigation.blockSignals(True)  # noqa: FBT003 - Qt synchronization
        self.circumnavigation.setChecked(circumnavigation is True)
        _ = self.circumnavigation.blockSignals(False)  # noqa: FBT003 - Qt synchronization
        self.circumnavigation.setVisible(circumnavigation is not None)
        self.circumnavigation.setEnabled(not busy)
        for widget in (
            self.american_types,
            self.american_quick,
            self.american_custom,
        ):
            widget.setVisible(america)
        for name, switch in self.continent_switches.items():
            enabled = selection[name]
            _ = switch.blockSignals(True)  # noqa: FBT003 - Qt synchronization
            switch.setChecked(enabled)
            _ = switch.blockSignals(False)  # noqa: FBT003 - Qt synchronization
            switch.setEnabled(not busy)
            if name != "america":
                self._refresh_regional_section(name, enabled=enabled, busy=busy)

    def _refresh_new(self) -> None:
        controller = self.controller
        # While a world is made the next one can be prepared, so only other work locks the choices.
        busy = controller.busy and not controller.can_prepare
        self._refresh_regions(busy=busy)
        self.land_tools.refresh(busy=busy)
        self.name_lists_box.refresh(busy=busy)
        _ = self.type_choice.blockSignals(True)  # noqa: FBT003 - Qt synchronization
        shown = controller.mode or controller.preset
        self.type_choice.setCurrentIndex(self.type_choice.findData(shown))
        _ = self.type_choice.blockSignals(False)  # noqa: FBT003 - Qt synchronization
        self.type_about.setText(text(f"type.{shown}.about"))
        self.randomize_settings_button.setVisible(controller.mode == random_types.CHAOS)
        self.randomize_settings_button.setEnabled(not busy)
        if not self.seed_edit.hasFocus():
            self.seed_edit.setText(str(controller.seed))
        if not self.code_edit.hasFocus():
            self.code_edit.setText(controller.code)
        self._refresh_epoch(busy)
        self.notice.setText(controller.notice)
        self.notice.setVisible(bool(controller.notice))
        keeps = bool(controller.value("new_world.keep_geography"))
        for group, section in self.control_sections.items():
            section.setVisible(
                any(
                    controls.visible(
                        control, controller.preset, keeps=keeps, algorithm=controller.algorithm
                    )
                    for control in controls.ADVANCED
                    if control.group == group
                )
                and (group != "fantasy" or controller.fantasy_offered())
            )
        if self.american_extra_resources is not None:
            self.american_extra_resources.setVisible(controller.algorithm >= epoch.EXTRA_RESOURCES)
        for row in self.rows:
            key = row.control.key
            row.refresh(controller.value(key), changed=key in controller.changes, enabled=not busy)
            row.show(controls.type_shows(row.control, controller.preset))
        for quick_row in self.quick_rows:
            quick_row.show(
                shown=controls.quick_shown(quick_row.quick.name, controller.preset, keeps=keeps)
            )
            quick_row.refresh(controller.quick_level(quick_row.quick.name), enabled=not busy)
        count = sum(controller.changed_values().values())
        self.customized.setText(text("customized", count=count) if count else "")
        self.reset_all.setEnabled(bool(count) and not busy)
        problem = controller.problem()
        self._refresh_estimate(controller)
        self._refresh_destination(problem)
        _ = self.lobby_cover.blockSignals(True)  # noqa: FBT003 - Qt synchronization
        self.lobby_cover.setChecked(not controller.preferences.show_new_world)
        _ = self.lobby_cover.blockSignals(False)  # noqa: FBT003 - Qt synchronization
        self.lobby_cover.setEnabled(not busy)
        self._refresh_ocean_option(busy)
        generating = controller.task in {Task.GENERATE, Task.QUEUE, Task.CANDIDATES}
        self.cancel_button.setEnabled(controller.phase is Phase.RUNNING and generating)
        self.cancel_button.setVisible(controller.busy and generating)
        self.progress_box.setVisible(generating and controller.phase is not Phase.IDLE)
        for widget in (
            self.seed_edit,
            self.random_button,
            self.code_edit,
            self.paste_button,
            self.type_choice,
        ):
            widget.setEnabled(not busy)
        self.bar.setValue(_progress_percent(controller.fraction) if generating else 0)
        self._refresh_progress_message(generating)
        self._refresh_eta_state()
        self._refresh_phases(generating)

    def _refresh_phases(self, generating: bool) -> None:  # noqa: FBT001 - view state
        """The phases of the world being made, each with what of it runs now."""
        self.stage_list.clear()
        for row in self.controller.phase_rows():
            mark = MARKS[row.state] if generating else MARKS["waiting"]
            line = f"{mark}  {row.label}  {row.done}/{row.total}"
            if row.steps and generating:
                line = f"{line}\n      {' · '.join(row.steps)}"
            self.stage_list.addItem(QListWidgetItem(line))

    def _refresh_progress_message(self, generating: bool) -> None:  # noqa: FBT001 - view state
        controller = self.controller
        status = self._status_line() if generating else text("idle")
        failed = controller.phase is Phase.FAILED
        self.status.setText(status)
        self.status.setToolTip(status)
        self.status.setVisible(not failed)
        self.failure_details.setVisible(failed)
        if failed and self.failure_details.toPlainText() != status:
            self.failure_details.setPlainText(status)
        self.retry_button.setVisible(failed and controller.task is Task.GENERATE)
        self.retry_button.setEnabled(controller.problem() is None)
        made = (
            controller.phase is Phase.FINISHED
            and controller.task in {Task.GENERATE, Task.QUEUE}
            and controller.result is not None
        )
        self.open_made_button.setVisible(made)
        self.making.setText(controller.making_text() if generating else "")
        self.making.setVisible(generating and bool(self.making.text()))

    def _refresh_eta_state(self) -> None:
        """Show and start the ETA timer only for one live world generation."""
        active = (
            self.controller.task in {Task.GENERATE, Task.QUEUE}
            and self.controller.phase is Phase.RUNNING
        )
        self.eta.setVisible(active)
        if active:
            self._refresh_eta()
            if not self._eta_timer.isActive():
                self._eta_timer.start()
        else:
            self._eta_timer.stop()

    def _refresh_eta(self) -> None:
        """Refresh the countdown without rebuilding the rest of the window."""
        remaining = self.controller.estimated_remaining()
        if remaining is None:
            self.eta.clear()
            return
        self.eta.setText(text("eta", time=_duration_clock(remaining)))

    def _refresh_destination(self, problem: str | None) -> None:
        controller = self.controller
        busy = controller.busy and not controller.can_prepare
        self.install_box.setChecked(controller.install)
        self.new_tabs.setTabText(
            2,
            text("new_tab.queued", count=len(controller.queue))
            if controller.queue
            else text("new_tab.output"),
        )
        is_library = self.destination.currentIndex() == 0
        target = controller.output_folder or controller.world_file
        self.destination_path.setText(str(target) if target is not None else "")
        self.destination_path.setToolTip(self.destination_path.text())
        self.destination_path.setVisible(not is_library)
        self.destination_button.setVisible(not is_library)
        self.destination_button.setEnabled(not busy and not is_library)
        self.destination.setEnabled(not busy)
        self.install_box.setEnabled(not busy and is_library)
        self.install_box.setVisible(is_library)
        needs_destination = not is_library and target is None
        if needs_destination:
            problem = text("destination_missing")
        self.generate_button.setEnabled(problem is None)
        self.generate_button.setToolTip(problem or "")
        self.generation_hint.setText(
            problem
            or text(
                "generation_install"
                if controller.install
                else "generation_copy"
                if controller.output_folder is not None
                else "generation_file"
                if controller.world_file is not None
                else "generation_keep"
            )
        )
        self.generation_hint.setVisible(not controller.busy)
        queue_problem = (
            text("destination_missing")
            if needs_destination
            else (text("ready_busy") if busy else controller.setup_problem())
        )
        self.enqueue_button.setEnabled(queue_problem is None)
        self.enqueue_button.setToolTip(queue_problem or text("queue_hint"))
        self.run_queue_button.setEnabled(not controller.busy and bool(controller.queue))
        self.clear_queue_button.setEnabled(bool(controller.queue))
        self.queue_label.setText(self._queue_text())
        self.queue_failures.setText(self._queue_failures_text())
        self.queue_failures.setVisible(bool(controller.queue_failed))
        self.queue_list.refresh()
        self.queue_follows.setVisible(controller.busy and controller.queue_follows)
        self.queue_label.setToolTip(
            "\n".join(
                f"{job.code.seed}: {error}" if error else str(job.code.seed)
                for job, _running, error in controller.queue_entries()
            )
        )

    def _queue_text(self) -> str:
        """How many worlds wait in the queue and how many of them could not be made."""
        failed = self.controller.queue_failed
        waiting = len(self.controller.queue) - failed
        line = text("queue_count", count=waiting)
        return f"{line} · {text('queue_failed_count', count=failed)}" if failed else line

    def _queue_failures_text(self) -> str:
        """The worlds that stay in the queue because they could not be made, each with its error."""
        failed = [
            f"{job.code.seed}: {error}"
            for job, _running, error in self.controller.queue_entries()
            if error
        ]
        return "\n".join([text("queue_failed_hint"), *failed]) if failed else ""

    def _status_line(self) -> str:
        controller = self.controller
        match controller.phase:
            case Phase.IDLE:
                return text("idle")
            case Phase.RUNNING:
                return text("running", stages=controller.running_text() or "…")
            case Phase.CANCELLING:
                return text("cancelling")
            case Phase.FINISHED:
                return controller.finished_line()
            case Phase.FAILED:
                return text("failed", message=controller.message, report_hint=text("report_hint"))
            case Phase.CANCELLED:
                return text("cancelled")

    def _show_maps(self, world: World) -> None:
        controller = self.controller
        found = controller.atlas(world) if controller.revealed(world) else None
        self.maps.show_world(
            found,
            revealed=controller.revealed(world),
            history=controller.history_reader(world),
            around=None if found is None else lambda: controller.surroundings(world, found),
            identity=sum(world.id.encode()),
            words=controller.words(found) if found is not None else atlas_module.ENGLISH,
        )

    def _refresh_world(self) -> None:  # noqa: PLR0915 - one pass over the selected world's page
        controller = self.controller
        world = controller.selected_world()
        if world is None:
            return
        if world.id != self._shown_world:
            self._shown_world = world.id
            self.notes_edit.setPlainText(world.notes)
            self.user_tag_edit.setText(world.user_tag)
            self.starred_box.setChecked(world.starred)
            self._tell(None)
        if not self.name_edit.hasFocus():
            self.name_edit.setText(controller.name(world))
        shown = self.preview.show_picture(controller.picture(world))
        state = text("preview_shown" if controller.shown(world) else "preview_hidden")
        self._refresh_visibility(world)
        self.preview_caption.setText(
            f"{state} {text('zoom_hint')}" if shown else text("preview_missing")
        )
        placement = controller.placement(world)
        self._show_maps(world)
        self.edit_panel.refresh(world)
        self.maps.set_summary(controller.summary(world))
        changed = controller.changed_count(world)
        mod = None
        if controller.profile is not None:
            mod = controller.profile.directory / "mod" / world.folder
        scenario = controller.world_scenario(world)
        spec = scenarios.spec_of(scenario)
        type_text = text(f"type.{world.preset}")
        if spec.code != scenarios.VANILLA_CODE:
            type_text = f"{type_text} · {text(f'scenario.{spec.key}')}"
        values = {
            "code": world.code,
            "type": type_text,
            "seed": str(world.seed),
            "custom": text("custom_some", count=changed) if changed else text("custom_none"),
            "made": datetime.fromtimestamp(world.created).astimezone().strftime(DATE),
            "build": world.game_build or "?",
            "generator": world.generator,
            "reproduce": controller.reproduction(world),
            "place": text("place.in_game", path=mod)
            if placement is Placement.IN_GAME
            else text("place.kept")
            if placement is Placement.KEPT
            else text("place.code_only", seconds=round(world.seconds or 120)),
        }
        for key, value in values.items():
            self.details[key].setText(value)
        in_game = placement is Placement.IN_GAME
        notes = [
            note
            for note in (
                controller.build_note(world),
                *(controller.playset_warnings(world) if in_game else ()),
            )
            if note
        ]
        self.note.setText("\n\n".join(notes))
        self.note.setVisible(bool(notes))
        advice = controller.next_step(world) if in_game else ""
        self.advice.setText(advice)
        self.advice.setVisible(bool(advice))
        problem = controller.world_problem()
        self.add_button.setVisible(placement is not Placement.IN_GAME)
        self.remove_button.setVisible(placement is Placement.IN_GAME)
        for button, reason in (
            (self.add_button, problem),
            (self.remove_button, controller.removal_problem()),
            (self.delete_button, text("ready_busy") if controller.busy else None),
        ):
            button.setEnabled(reason is None)
            button.setToolTip(reason or "")
        self.like_button.setEnabled(not controller.busy)
        self.check_button.setEnabled(not controller.busy and controller.game is not None)
        can_change = not controller.busy and controller.game is not None
        refused = controller.version_problem(world)
        no_resources = controller.resources_problem(world)
        for button, tip, ready, reason in (
            (self.peoples_button, "part.peoples.tip", can_change, None),
            (self.resources_button, "part.resources.tip", can_change, no_resources),
            (self.edit_button, "edit_same_land_tip", not controller.busy, None),
        ):
            button.setEnabled(ready and refused is None and reason is None)
            button.setToolTip(refused or reason or text(tip))
        self.versions_note.setText(refused or "")
        self.versions_note.setVisible(refused is not None)
        self.keep_both.setVisible(placement is Placement.IN_GAME)
        self.parent_button.setVisible(controller.parent_of(world) is not None)
        self.undo_button.setVisible(controller.parent_of(world) is not None)
        self.undo_button.setEnabled(not controller.busy)
        mine = controller.task_target == world.id and controller.task in {
            Task.ADD,
            Task.REMOVE,
            Task.DELETE,
            Task.CHECK,
            Task.REROLL,
            Task.SEND,
            Task.COPY,
            Task.UNDO,
        }
        self._refresh_task(mine=mine)

    def _refresh_visibility(self, world: World) -> None:
        _ = self.world_lobby_cover.blockSignals(True)  # noqa: FBT003 - Qt synchronization
        self.world_lobby_cover.setChecked(not self.controller.shown(world))
        _ = self.world_lobby_cover.blockSignals(False)  # noqa: FBT003 - Qt synchronization
        self.world_lobby_cover.setEnabled(not self.controller.busy)

    def _refresh_task(self, *, mine: bool) -> None:
        controller = self.controller
        if not mine or controller.phase is Phase.IDLE:
            self.task_line.setText("")
            self.task_bar.setVisible(False)
            return
        if controller.busy:
            label = text(f"task.{controller.task.value}") if controller.task else ""
            running = controller.running_text()
            self.task_line.setText(f"{label} {running}".strip())
            self.task_bar.setVisible(controller.task in {Task.ADD, Task.CHECK, Task.REROLL})
            self.task_bar.setValue(_progress_percent(controller.fraction))
            return
        self.task_bar.setVisible(False)
        self.task_line.setText(
            text("task_failed", message=controller.message, report_hint=text("report_hint"))
            if controller.phase is Phase.FAILED
            else ""
        )

    def _refresh_stray(self) -> None:
        stray = self.controller.selected_stray()
        if stray is None:
            return
        self.stray_about.setText(text("stray_about", folder=stray.name))
        problem = self.controller.removal_problem()
        self.stray_remove.setEnabled(problem is None)
        self.stray_remove.setToolTip(problem or "")

    # -- what the buttons do ---------------------------------------------------------------------

    def _picked(self, current: QListWidgetItem | None, _previous: QListWidgetItem | None) -> None:
        if current is None:
            return
        selection = cast("object", current.data(Qt.ItemDataRole.UserRole))
        if isinstance(selection, str):
            self.controller.select(selection)

    def _shortcuts(self) -> None:
        """The Tauri window's keys: new world, open a world file, generate, settings, the
        library shown or hidden, and a world code pasted anywhere."""
        for keys, action in (
            ("Ctrl+N", self._new_world),
            ("Ctrl+O", self._open_world_file),
            ("Ctrl+Return", self._generate_from_keys),
            ("Ctrl+Enter", self._generate_from_keys),
            ("Ctrl+,", self._settings),
            ("Ctrl+B", self._toggle_library),
            ("Ctrl+V", self._paste_code),
        ):
            shortcut = QShortcut(QKeySequence(keys), self)
            _ = shortcut.activated.connect(action)

    def _new_world(self) -> None:
        self.controller.select(NEW)

    def _generate_from_keys(self) -> None:
        if self.stack.currentWidget() is self.new_page and self.generate_button.isEnabled():
            self._generate()

    def _toggle_library(self) -> None:
        library = self.splitter.widget(0)
        if library is not None:
            library.setVisible(not library.isVisible())

    def _paste_code(self) -> None:
        """A world code pasted outside a text field opens the new world with it."""
        pasted = QApplication.clipboard().text().strip()
        if pasted.upper().startswith("RNW"):
            self.controller.select(NEW)
            self._paste()

    def _settings(self) -> None:
        _ = SettingsDialog(self).exec()
        self.refresh()

    def _about(self) -> None:
        _ = AboutDialog(self).exec()

    def _pick_type(self, index: int) -> None:
        if index >= 0:
            choice = cast("str", self.type_choice.itemData(index))
            if choice in random_types.MODES:
                self.controller.set_mode(choice)
            else:
                self.controller.set_preset(choice)

    def _toggle_customize(self, shown: bool) -> None:  # noqa: FBT001 - Qt's signal argument
        self.customize_box.setVisible(shown)
        self.customize_button.setArrowType(
            Qt.ArrowType.DownArrow if shown else Qt.ArrowType.RightArrow
        )

    def _generate(self) -> None:
        problem = self.controller.start()
        if problem:
            self.status.setText(problem)

    def _open_made(self) -> None:
        """Go to the world that was just made."""
        result = self.controller.result
        if result is not None:
            self.controller.select(result.world.id)

    def _retry_new_seed(self) -> None:
        problem = self.controller.retry_new_seed()
        if problem:
            self.status.setText(problem)

    def _seed_typed(self) -> None:
        problem = self.controller.set_seed(self.seed_edit.text())
        if problem:
            self.notice.setText(problem)
            self.notice.setVisible(True)
            self.seed_edit.setText(str(self.controller.seed))

    def _refresh_epoch(self, busy: bool) -> None:  # noqa: FBT001 - one flag of the refresh
        """The epoch choice: listed while the experimental features are on."""
        choices = self.controller.epoch_choices()
        self.epoch_label.setVisible(bool(choices))
        self.epoch_choice.setVisible(bool(choices))
        listed = [
            cast("int", self.epoch_choice.itemData(i)) for i in range(self.epoch_choice.count())
        ]
        _ = self.epoch_choice.blockSignals(True)  # noqa: FBT003 - Qt synchronization
        if listed != [number for number, _label in choices]:
            self.epoch_choice.clear()
            for number, label in choices:
                self.epoch_choice.addItem(label, number)
        self.epoch_choice.setCurrentIndex(
            max(0, self.epoch_choice.findData(self.controller.algorithm))
        )
        _ = self.epoch_choice.blockSignals(False)  # noqa: FBT003 - Qt synchronization
        self.epoch_choice.setEnabled(not busy)

    def _epoch_picked(self, index: int) -> None:
        number = cast("object", self.epoch_choice.itemData(index))
        if not isinstance(number, int):
            return
        problem = self.controller.set_algorithm(number)
        if problem:
            self.notice.setText(problem)
            self.notice.setVisible(True)

    def _code_typed(self) -> None:
        if not self.code_edit.text().strip() or self.code_edit.text() == self.controller.code:
            return
        problem = self.controller.use_code(self.code_edit.text())
        if problem:
            self.notice.setText(problem)
            self.notice.setVisible(True)
            self.code_edit.setText(self.controller.code)

    def _install_toggled(self, checked: bool) -> None:  # noqa: FBT001 - Qt's signal argument
        if checked != self.controller.install:
            self.controller.install = checked
            self.refresh()

    def _copy(self) -> None:
        QApplication.clipboard().setText(self.controller.code)

    def _paste(self) -> None:
        pasted = QApplication.clipboard().text()
        if pasted.strip():
            problem = self.controller.set_seed(pasted)
            if problem:
                self.notice.setText(problem)
                self.notice.setVisible(True)

    def _renamed(self) -> None:
        world = self.controller.selected_world()
        if world is not None and self.name_edit.text() != self.controller.name(world):
            self._tell(self.controller.rename(world, self.name_edit.text()))

    def _report_transfer_failure(self) -> None:
        """A built world that could not be taken in or written is said once, in a box."""
        controller = self.controller
        failed = controller.phase is Phase.FAILED
        if (
            failed
            and controller.task
            in {Task.RECEIVE, Task.SEND, Task.COPY, Task.TEMPLATE, Task.CANDIDATES}
            and self._reported != controller.runs
        ):
            self._reported = controller.runs
            _ = QMessageBox.warning(self, text("open_world_file"), controller.message)

    def _open_world_file(self) -> None:
        chosen, _ = QFileDialog.getOpenFileName(
            self, text("open_world_file"), str(Path.home()), text("world_files")
        )
        if chosen:
            self._take_in(Path(chosen))

    def _take_in(self, path: Path) -> None:
        """Take a world file into the library and say what came of it."""
        problem = self.controller.import_file(path)
        if problem:
            _ = QMessageBox.warning(self, text("open_world_file"), problem)
            return
        taken = self.controller.last_import
        if taken is not None and not path.name.lower().endswith(".rnworld-mod"):
            self._tell(text("imported" if taken.created else "imported_again"))

    def _export_file(self) -> None:
        world = self.controller.selected_world()
        if world is None:
            return
        suggested = str(Path.home() / f"{self.controller.name(world)}.rnworld".replace(" ", "-"))
        title = text("export_file")
        chosen, _ = QFileDialog.getSaveFileName(self, title, suggested, "World file (*.rnworld)")
        if chosen:
            output = Path(chosen)
            self._tell(
                self.controller.export_file(world, output) or text("file_saved", path=chosen)
            )

    def _send_built(self) -> None:
        world = self.controller.selected_world()
        if world is None:
            return
        title = text("send_built")
        answer = QMessageBox.question(self, title, text("send_built_warning"))
        if answer != QMessageBox.StandardButton.Yes:
            return
        suggested = str(
            Path.home() / f"{self.controller.name(world)}.rnworld-mod".replace(" ", "-")
        )
        chosen, _ = QFileDialog.getSaveFileName(
            self, title, suggested, "Built world (*.rnworld-mod)"
        )
        if chosen:
            self._tell(self.controller.send_built(world, Path(chosen)))

    def _copy_mod(self) -> None:
        world = self.controller.selected_world()
        if world is None:
            return
        folder = QFileDialog.getExistingDirectory(self, text("copy_mod"))
        if folder:
            self._tell(self.controller.copy_mod_to(world, Path(folder)))

    @override
    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        mime = event.mimeData()
        files = [Path(url.toLocalFile()) for url in mime.urls() if url.isLocalFile()]
        if any(worldfile.is_world_file(item) for item in files) or (
            mime.hasText() and mime.text().strip().upper().startswith("RNW")
        ):
            event.acceptProposedAction()

    @override
    def dropEvent(self, event: QDropEvent) -> None:
        mime = event.mimeData()
        for url in mime.urls():
            if url.isLocalFile() and worldfile.is_world_file(Path(url.toLocalFile())):
                self._take_in(Path(url.toLocalFile()))
                event.acceptProposedAction()
                return
        if mime.hasText() and mime.text().strip().upper().startswith("RNW"):
            self.controller.select(NEW)
            problem = self.controller.set_seed(mime.text())
            if problem:
                self.notice.setText(problem)
                self.notice.setVisible(True)
            event.acceptProposedAction()

    def _reveal(self) -> None:
        world = self.controller.selected_world()
        if world is not None:
            self.controller.reveal_world(world)

    def _save_picture(self) -> None:
        world = self.controller.selected_world()
        if world is None:
            return
        on_maps = self.world_tabs.currentWidget() is self.maps and self.controller.revealed(world)
        suggested = str(Path.home() / f"{self.controller.name(world)}.png".replace(" ", "-"))
        chosen, _ = QFileDialog.getSaveFileName(
            self, text("save_picture"), suggested, "PNG (*.png)"
        )
        if not chosen:
            return
        output = Path(chosen)
        if on_maps:
            drawn = self.maps.drawn_image()
            saved = drawn is not None and drawn.save(str(output), b"PNG")
            problem = None if saved else text("covered_maps")
        else:
            problem = self.controller.save_preview(world, output)
        self._tell(problem or text("picture_saved", path=chosen))

    def _compare(self) -> None:
        entries = [
            (self.controller.name(world), found)
            for world, found in self.controller.maps_to_compare()
        ]
        if len(entries) < 2:  # noqa: PLR2004 - two worlds are compared
            self._tell(text("compare_need_two"))
            return
        _ = CompareDialog(self, entries, self.maps.layer, self.controller.words).exec()

    def _reroll(self, part: str) -> None:
        self._tell(self.controller.reroll_selected(part, keep_both=self.keep_both.isChecked()))

    def _edit(self) -> None:
        self._tell(self.controller.edit_selected())

    def _previous_version(self) -> None:
        world = self.controller.selected_world()
        parent = self.controller.parent_of(world) if world is not None else None
        if parent is not None:
            self.controller.select(parent.id)

    def _check(self) -> None:
        self._tell(self.controller.check_selected())

    def _tell(self, message: str | None) -> None:
        """Say something about the selected world, under its tabs, until another world is shown."""
        self.world_notice.setText(message or "")
        self.world_notice.setVisible(bool(message))

    def _copy_world_code(self) -> None:
        world = self.controller.selected_world()
        if world is not None:
            QApplication.clipboard().setText(world.code)

    def _copy_tag(self) -> None:
        world = self.controller.selected_world()
        if world is not None:
            QApplication.clipboard().setText(worldname.tag_of(world.id))

    def _copy_picture(self) -> None:
        world = self.controller.selected_world()
        picture = self.controller.picture(world) if world is not None else None
        if picture is not None:
            QApplication.clipboard().setImage(QImage(str(picture)))

    def _undo(self) -> None:
        self._tell(self.controller.undo_selected())

    def _add(self) -> None:
        problem = self.controller.add_selected()
        if problem:
            self.task_line.setText(problem)

    def _remove(self) -> None:
        if len(self.selected_entries()) > 1:
            self._remove_entries()
            return
        problem = self.controller.remove_selected()
        if problem:
            self.task_line.setText(problem)

    def _like(self) -> None:
        world = self.controller.selected_world()
        if world is not None:
            self.controller.like(world)

    def _delete(self) -> None:
        if len(self.selected_entries()) > 1:
            self._delete_entries()
            return
        world = self.controller.selected_world()
        if world is None:
            return
        answer = QMessageBox.question(
            self,
            text("delete_title"),
            text("delete_question", name=self.controller.name(world)),
        )
        if answer == QMessageBox.StandardButton.Yes:
            problem = self.controller.delete_selected()
            if problem:
                self.task_line.setText(problem)

    def _open_world(self) -> None:
        controller = self.controller
        world = controller.selected_world()
        if world is None:
            return
        if controller.placement(world) is Placement.IN_GAME and controller.profile is not None:
            target = controller.profile.directory / "mod" / world.folder
        else:
            target = controller.data / "generated" / world.folder
        _ = QDesktopServices.openUrl(QUrl.fromLocalFile(str(target)))

    def _open_stray(self) -> None:
        stray = self.controller.selected_stray()
        if stray is not None:
            _ = QDesktopServices.openUrl(QUrl.fromLocalFile(str(stray)))

    @override
    def closeEvent(self, event: QCloseEvent) -> None:
        """Stop a running generation before the window goes, so nothing is left half written."""
        self.controller.cancel()
        self.controller.wait(CLOSE_WAIT)
        super().closeEvent(event)
