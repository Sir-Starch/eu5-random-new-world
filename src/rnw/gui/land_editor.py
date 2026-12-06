"""The land editor in the classic window: draw the land of a continent of a new world on the area
the generator can fill, from a ready land or from nothing, with ground kinds (mountains, highlands,
lowlands, lakes), and see what the generator will make of it before it begins.

It is the Qt twin of ``desktop/src/components/LandEditor.svelte`` and asks the generator for the
same things through ``rnw.gui.studio``; the drawing itself, in layers, is ``rnw.gui.land_layers``
on the canvas of ``rnw.gui.land_canvas``. Everything slow (a ready land, a check, added terrain, a
picture from a file) runs on a worker so that the window stays awake.
"""

# Qt windows are built in helper methods; every widget exists once the constructor returns.
# pyright: reportUninitializedInstanceVariable=false
# NumPy stubs type array arithmetic and indexing as Any.
# pyright: reportAny=false

from __future__ import annotations

import math
import secrets
import threading
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from html import escape
from pathlib import Path
from typing import TYPE_CHECKING, Final, cast, override

import numpy as np
from PySide6.QtCore import QObject, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QIcon,
    QImage,
    QKeyEvent,
    QPainter,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QCheckBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from rnw import fantasy_land
from rnw.gui import studio
from rnw.gui.controller import Phase, Task
from rnw.gui.land_canvas import (
    AMERICAS,
    AREA,
    HATCH,
    ISLANDS,
    TOOLS,
    Classes,
    LandCanvas,
    Layers,
    backdrop_rgba,
)
from rnw.gui.land_layers import (
    MAX_LAYERS,
    MAX_OFFSET,
    Doc,
    Layer,
    LayerInit,
    Rect,
    fit_rect,
    frame_of,
    original_frame,
    without_sea,
)
from rnw.gui.land_pictures import (
    Drafts,
    Line,
    grey,
    layer_icon,
    layer_thumbnail,
    say_report,
    stack_icon,
    swatch,
    thumbnail,
    tool_icon,
)
from rnw.gui.land_sheet import LAND, MAX_SIZE, MIN_SIZE, Box, Rule
from rnw.gui.text import explain, text
from rnw.settings import AMERICA

if TYPE_CHECKING:
    from collections.abc import Callable

    from numpy.typing import NDArray
    from PySide6.QtGui import QDragEnterEvent, QDropEvent, QResizeEvent

    from rnw.gui.controller import Controller
    from rnw.landarea import LandArea
    from rnw.settings import NewWorldSettings

KIND_NAMES: Final[tuple[str, ...]] = (
    "sea",
    "land",
    "mountains",
    "highlands",
    "lowlands",
    "lake",
    "wasteland",
)
TOOL_KEYS: Final[dict[str, str]] = {
    "b": "brush",
    "e": "eraser",
    "g": "fill",
    "l": "line",
    "r": "rectangle",
    "o": "ellipse",
    "v": "move",
    "h": "pan",
}
ARROWS: Final[dict[int, tuple[int, int]]] = {
    Qt.Key.Key_Left.value: (-1, 0),
    Qt.Key.Key_Right.value: (1, 0),
    Qt.Key.Key_Up.value: (0, -1),
    Qt.Key.Key_Down.value: (0, 1),
}
# Control and a letter that is a layer's key (with Shift for the new layer).
LAYER_KEYS: Final[dict[int, str]] = {
    Qt.Key.Key_J.value: "duplicate",
    Qt.Key.Key_E.value: "merge",
    Qt.Key.Key_N.value: "add",
}
STACK_BUTTONS: Final[tuple[tuple[str, str], ...]] = (
    ("add", "editor.layers.add"),
    ("duplicate", "editor.layers.duplicate"),
    ("merge", "editor.layers.merge"),
    ("up", "editor.layers.up"),
    ("down", "editor.layers.down"),
    ("delete", "editor.layers.delete"),
)
PLACE_FIELDS: Final[tuple[tuple[str, str], ...]] = (
    ("left", "editor.layers.left"),
    ("top", "editor.layers.top"),
    ("width", "editor.layers.width"),
    ("height", "editor.layers.height"),
)
THUMB_ICON: Final[QSize] = QSize(104, 68)
LAYER_ICON_WIDTH: Final[int] = 44
LAYER_ICON_HEIGHT: Final[int] = 32
CHECK_DELAY_MS: Final[int] = 350
DRAFT_DELAY_MS: Final[int] = 1200
POLL_MS: Final[int] = 120
MESSAGE_SECONDS: Final[int] = 8
GLOBE_WIDTH: Final[int] = 270
ZOOMS: Final[dict[str, float]] = {"+": 1.25, "=": 1.25, "-": 0.8}
# Below this size the brush changes by a pixel, above it by a quarter.
FINE_SIZE: Final[int] = 8


def resized(size: int, *, larger: bool) -> int:
    """The brush size after ``[`` or ``]``."""
    if larger:
        return min(MAX_SIZE, round(size * 1.25) if size >= FINE_SIZE else size + 1)
    return max(MIN_SIZE, round(size * 0.8) if size > FINE_SIZE else size - 1)


SIZE_AT_START: Final[int] = 7


# -- work off the window's thread ---------------------------------------------------------------


class _Async(QObject):
    """Run work on threads and hand each result back on the window's thread, dropping the results
    of runs that a newer run of the same name has replaced."""

    done: Signal = Signal(str, int, object, object)

    def __init__(self) -> None:
        super().__init__()
        self._pools: dict[str, ThreadPoolExecutor] = {
            "work": ThreadPoolExecutor(max_workers=2, thread_name_prefix="land-editor"),
            "gallery": ThreadPoolExecutor(max_workers=1, thread_name_prefix="land-gallery"),
        }
        self._runs: dict[str, int] = {}
        self._lock: threading.Lock = threading.Lock()
        self._closed: bool = False

    def submit(
        self,
        name: str,
        work: Callable[[], object],
        tag: object = None,
        *,
        pool: str = "work",
        replace: bool = True,
    ) -> int:
        """Start ``work``; ``replace`` makes it the current run of ``name``."""
        with self._lock:
            run = self._runs.get(name, 0) + (1 if replace else 0)
            self._runs[name] = run

        def job() -> None:
            try:
                payload: object = work()
            except Exception as error:  # noqa: BLE001 - the window tells the player what failed
                payload = error
            if self._closed:
                return
            try:
                self.done.emit(name, run, tag, payload)
            except RuntimeError:  # the window is gone
                return

        _ = self._pools[pool].submit(job)
        return run

    def current(self, name: str, run: int) -> bool:
        return self._runs.get(name, 0) == run

    def cancel(self, name: str) -> None:
        """Drop the results of what runs under ``name`` now."""
        with self._lock:
            self._runs[name] = self._runs.get(name, 0) + 1

    def close(self) -> None:
        self._closed = True
        for pool in self._pools.values():
            pool.shutdown(wait=False, cancel_futures=True)


# -- the editor -------------------------------------------------------------------------------


class _Gallery(QListWidget):
    """Ready lands to start from, as small pictures to click."""

    def __init__(self) -> None:
        super().__init__()
        self.setViewMode(QListWidget.ViewMode.IconMode)
        self.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.setMovement(QListWidget.Movement.Static)
        self.setIconSize(THUMB_ICON)
        self.setWordWrap(True)
        self.setSpacing(4)
        self.setUniformItemSizes(True)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setSelectionMode(QListWidget.SelectionMode.NoSelection)

    def fit_height(self) -> None:
        """Tall enough for every row of its items, since the panel scrolls, not the gallery."""
        count = self.count()
        if not count:
            self.setFixedHeight(0)
            return
        width = max(self.viewport().width(), THUMB_ICON.width() + 12)
        cell = self.sizeHintForRow(0)
        cell_width = THUMB_ICON.width() + 14
        per_row = max(1, width // cell_width)
        rows = math.ceil(count / per_row)
        self.setFixedHeight(rows * (cell + self.spacing()) + 12)

    @override
    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.fit_height()


class LandEditorDialog(QDialog):
    """Draw the land of one continent of the new world, and use it for the world."""

    def __init__(
        self, parent: QWidget | None, controller: Controller, continent: str = AMERICA
    ) -> None:
        super().__init__(parent)
        self.controller: Controller = controller
        self.continent: str = continent
        self.drafts: Drafts = Drafts(controller.data)
        self.setWindowTitle(text("editor.title"))
        self.resize(1180, 760)
        self.setAcceptDrops(True)
        self._work: _Async = _Async()
        _ = self._work.done.connect(self._arrived)
        self.stage: str = "preparing"
        self.doc: Doc | None = None
        self.area: LandArea | None = None
        self.settings: NewWorldSettings | None = None
        self.info: dict[str, object] = {}
        self.inside: NDArray[np.bool_] | None = None
        self.greys: NDArray[np.uint8] | None = None
        self.margin: NDArray[np.uint8] | None = None
        self.classes: Classes | None = None
        self.report: dict[str, object] | None = None
        self.lines: list[Line] = []
        self.checking: bool = False
        self.working: bool = False
        # The run of the controller that invents a fantasy land, and its seed, until it is laid.
        self._awaited: tuple[int, int] | None = None
        self.version: int = 0
        self.seed: int = int.from_bytes(np.random.default_rng().bytes(4), "little") & 0x7FFFFFFF
        self._decorations: int = 0
        self._sketched: str = ""
        self._started: int = 0
        self.used: bool = False
        # What the layers' list holds (the ids, top first) and the small pictures made for it.
        self._stack_ids: list[int] = []
        self._thumbs: dict[int, tuple[tuple[int, int, int, int, int], QPixmap]] = {}
        self._syncing: bool = False
        self._build()
        self._stack_timer: QTimer = QTimer(self)
        self._stack_timer.setSingleShot(True)
        self._stack_timer.setInterval(0)
        _ = self._stack_timer.timeout.connect(self._show_stack)
        self._check_timer: QTimer = QTimer(self)
        self._check_timer.setSingleShot(True)
        self._check_timer.setInterval(CHECK_DELAY_MS)
        _ = self._check_timer.timeout.connect(self._run_check)
        self._draft_timer: QTimer = QTimer(self)
        self._draft_timer.setSingleShot(True)
        self._draft_timer.setInterval(DRAFT_DELAY_MS)
        _ = self._draft_timer.timeout.connect(self._save_draft)
        self._poll_timer: QTimer = QTimer(self)
        self._poll_timer.setInterval(POLL_MS)
        _ = self._poll_timer.timeout.connect(self._poll)
        self._begin()

    # -- construction ------------------------------------------------------------------------

    def _build(self) -> None:
        self.canvas: LandCanvas = LandCanvas()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._top())
        self.pages: QStackedWidget = QStackedWidget()
        layout.addWidget(self.pages, 1)
        _ = self.pages.addWidget(self._wait_page())
        _ = self.pages.addWidget(self._failed_page())
        _ = self.pages.addWidget(self._ready_page())
        layout.addWidget(self._footer())
        self._show_stage("preparing")

    def _top(self) -> QWidget:  # noqa: PLR0915 - one bar of buttons, built in order
        bar = QFrame()
        bar.setFrameShape(QFrame.Shape.StyledPanel)
        row = QHBoxLayout(bar)
        row.setContentsMargins(8, 4, 8, 4)
        row.addWidget(QLabel(f"<b>{text('editor.title')}</b>"))
        self.continent_group: QButtonGroup = QButtonGroup(self)
        self.continent_buttons: dict[str, QPushButton] = {}
        self.continent_box: QWidget = QWidget()
        switch = QHBoxLayout(self.continent_box)
        switch.setContentsMargins(0, 0, 0, 0)
        for key in self.controller.drawable_continents():
            button = QPushButton(text(f"continent.{key}"))
            button.setCheckable(True)
            button.setChecked(key == self.continent)
            button.setToolTip(text("editor.continent_tip", continent=text(f"continent.{key}")))
            self.continent_group.addButton(button)
            self.continent_buttons[key] = button
            switch.addWidget(button)
            _ = button.clicked.connect(lambda _checked=False, key=key: self._choose(key))
        row.addWidget(self.continent_box)
        self.continent_box.setVisible(len(self.continent_buttons) > 1)
        self.continent_name: QLabel = QLabel(text(f"continent.{self.continent}"))
        self.continent_name.setVisible(len(self.continent_buttons) <= 1)
        row.addWidget(self.continent_name)
        self.size_label: QLabel = QLabel()
        row.addWidget(self.size_label)
        row.addSpacing(8)
        self.undo_button: QToolButton = self._tool_button("↶", f"{text('editor.undo')} (Ctrl+Z)")
        self.redo_button: QToolButton = self._tool_button(
            "↷", f"{text('editor.redo')} (Ctrl+Shift+Z)"
        )
        row.addWidget(self.undo_button)
        row.addWidget(self.redo_button)
        row.addSpacing(8)
        zoom_out = self._tool_button("\u2212", f"{text('editor.zoom_out')} (-)")
        self.zoom_button: QToolButton = self._tool_button("100 %", text("editor.zoom_100"))
        self.zoom_button.setMinimumWidth(56)
        zoom_in = self._tool_button("+", f"{text('editor.zoom_in')} (+)")
        zoom_fit = self._tool_button("⤢", f"{text('editor.zoom_fit')} (0)")
        for button in (zoom_out, self.zoom_button, zoom_in, zoom_fit):
            row.addWidget(button)
        row.addSpacing(8)
        self.layer_drawing: QToolButton = self._layer_button(
            layer_icon((118, 166, 92)), "editor.layer.drawing"
        )
        self.layer_americas: QToolButton = self._layer_button(
            layer_icon(AMERICAS), "editor.layer.americas"
        )
        self.layer_islands: QToolButton = self._layer_button(
            layer_icon(ISLANDS), "editor.layer.islands"
        )
        self.layer_margin: QToolButton = self._layer_button(
            layer_icon(AREA, hatched=True), "editor.layer.margin"
        )
        for button in (
            self.layer_drawing,
            self.layer_americas,
            self.layer_islands,
            self.layer_margin,
        ):
            row.addWidget(button)
            _ = button.toggled.connect(self._layers_changed)
        row.addStretch(1)
        cancel = QPushButton(text("editor.cancel"))
        self.use_button: QPushButton = QPushButton(text("editor.use"))
        self.use_button.setDefault(False)
        self.use_button.setToolTip(text("editor.use_tip"))
        row.addWidget(cancel)
        row.addWidget(self.use_button)
        _ = cancel.clicked.connect(self.reject)
        _ = self.use_button.clicked.connect(self._use)
        _ = self.undo_button.clicked.connect(self._undo)
        _ = self.redo_button.clicked.connect(self._redo)
        _ = zoom_out.clicked.connect(lambda: self.canvas.zoom(0.8))
        _ = zoom_in.clicked.connect(lambda: self.canvas.zoom(1.25))
        _ = zoom_fit.clicked.connect(self.canvas.fit)
        _ = self.zoom_button.clicked.connect(self.canvas.actual_size)
        return bar

    @staticmethod
    def _tool_button(label: str, tip: str) -> QToolButton:
        button = QToolButton()
        button.setText(label)
        button.setToolTip(tip)
        button.setAccessibleName(tip)
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        return button

    def _layer_button(self, icon: QIcon, key: str) -> QToolButton:
        button = QToolButton()
        button.setIcon(icon)
        button.setCheckable(True)
        button.setChecked(True)
        button.setToolTip(text(key))
        button.setAccessibleName(text(key))
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        return button

    def _wait_page(self) -> QWidget:
        page = QWidget()
        column = QVBoxLayout(page)
        column.addStretch(1)
        self.wait_title: QLabel = QLabel(text("editor.preparing"))
        self.wait_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint = QLabel(text("editor.preparing_hint"))
        hint.setWordWrap(True)
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        bar = QProgressBar()
        bar.setRange(0, 0)
        bar.setMaximumWidth(360)
        cancel = QPushButton(text("editor.cancel"))
        for widget in (self.wait_title, hint):
            column.addWidget(widget)
        column.addWidget(bar, 0, Qt.AlignmentFlag.AlignHCenter)
        column.addWidget(cancel, 0, Qt.AlignmentFlag.AlignHCenter)
        column.addStretch(1)
        _ = cancel.clicked.connect(self.reject)
        return page

    def _failed_page(self) -> QWidget:
        page = QWidget()
        column = QVBoxLayout(page)
        column.addStretch(1)
        self.failure: QLabel = QLabel()
        self.failure.setWordWrap(True)
        self.failure.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.failure.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        close = QPushButton(text("editor.close"))
        column.addWidget(self.failure)
        column.addWidget(close, 0, Qt.AlignmentFlag.AlignHCenter)
        column.addStretch(1)
        _ = close.clicked.connect(self.reject)
        return page

    def _ready_page(self) -> QWidget:
        page = QWidget()
        column = QVBoxLayout(page)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addWidget(self._options())
        body = QHBoxLayout()
        body.setSpacing(0)
        body.addWidget(self._tools())
        body.addWidget(self.canvas, 1)
        body.addWidget(self._side())
        column.addLayout(body, 1)
        _ = self.canvas.committed.connect(self._changed)
        _ = self.canvas.hovered.connect(self._hovered)
        _ = self.canvas.picked.connect(self._pick_kind)
        _ = self.canvas.zoomed.connect(self._zoomed)
        _ = self.canvas.layers_touched.connect(self._touched)
        _ = self.canvas.blocked.connect(lambda: self._tell(text("editor.layers.hidden")))
        return page

    def _options(self) -> QWidget:
        bar = QFrame()
        row = QHBoxLayout(bar)
        row.setContentsMargins(8, 4, 8, 4)
        self.kind_group: QButtonGroup = QButtonGroup(self)
        self.kind_buttons: list[QPushButton] = []
        for number, name in enumerate(KIND_NAMES):
            button = QPushButton(f"{text(f'editor.kind.{name}')}  {number + 1}")
            button.setIcon(swatch(number))
            button.setCheckable(True)
            button.setToolTip(f"{text(f'editor.kind.{name}.tip')} ({number + 1})")
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            self.kind_group.addButton(button, number)
            self.kind_buttons.append(button)
            row.addWidget(button)
        self.kind_buttons[LAND].setChecked(True)
        _ = self.kind_group.idClicked.connect(self._kind_chosen)
        row.addSpacing(12)
        row.addWidget(QLabel(text("editor.size")))
        self.size_slider: QSlider = QSlider(Qt.Orientation.Horizontal)
        self.size_slider.setRange(MIN_SIZE, MAX_SIZE)
        self.size_slider.setValue(SIZE_AT_START)
        self.size_slider.setMinimumWidth(120)
        self.size_slider.setAccessibleName(text("editor.size"))
        self.size_slider.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.size_value: QLabel = QLabel(str(self.size_slider.value()))
        self.size_value.setMinimumWidth(24)
        row.addWidget(self.size_slider)
        row.addWidget(self.size_value)
        row.addSpacing(12)
        self.on_ground: QCheckBox = QCheckBox(text("editor.on_ground"))
        self.on_ground.setToolTip(text("editor.on_ground_tip"))
        self.on_ground.setChecked(True)
        self.on_ground.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.filled: QCheckBox = QCheckBox(text("editor.filled"))
        self.filled.setChecked(True)
        self.filled.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        row.addWidget(self.on_ground)
        row.addWidget(self.filled)
        row.addStretch(1)
        _ = self.size_slider.valueChanged.connect(self._size_changed)
        _ = self.on_ground.toggled.connect(self._rule_changed)
        _ = self.filled.toggled.connect(self._rule_changed)
        return bar

    def _tools(self) -> QWidget:
        bar = QFrame()
        column = QVBoxLayout(bar)
        column.setContentsMargins(6, 6, 6, 6)
        column.setSpacing(4)
        self.tool_group: QButtonGroup = QButtonGroup(self)
        self.tool_buttons: dict[str, QToolButton] = {}
        colour = self.palette().buttonText().color()
        hotkeys = {name: key.upper() for key, name in TOOL_KEYS.items()}
        for name in TOOLS:
            button = QToolButton()
            button.setIcon(tool_icon(name, colour))
            button.setIconSize(QSize(22, 22))
            button.setCheckable(True)
            tip = f"{text(f'editor.tool.{name}')} ({hotkeys[name]})"
            button.setToolTip(tip)
            button.setAccessibleName(tip)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            self.tool_group.addButton(button)
            self.tool_buttons[name] = button
            column.addWidget(button)
            _ = button.clicked.connect(lambda _checked=False, name=name: self._tool_chosen(name))
        self.tool_buttons["brush"].setChecked(True)
        column.addStretch(1)
        return bar

    def _side(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFixedWidth(GLOBE_WIDTH + 70)
        inner = QWidget()
        column = QVBoxLayout(inner)
        column.addWidget(self._stack_box())
        column.addWidget(self._place_box())
        column.addWidget(self._world_box())
        column.addWidget(self._fantasy_box())
        column.addWidget(self._start_box())
        column.addWidget(self._decorate_box())
        column.addWidget(self._check_box())
        column.addWidget(self._picture_box())
        column.addStretch(1)
        scroll.setWidget(inner)
        return scroll

    def _note(self, words: str = "") -> QLabel:
        label = QLabel(words)
        label.setWordWrap(True)
        label.setStyleSheet("color: palette(placeholder-text)")
        return label

    def _stack_box(self) -> QGroupBox:
        """The layers, the top one first: each shows its picture, can be hidden, renamed (a double
        click) and dragged to another place of the list."""
        box = QGroupBox(text("editor.layers"))
        column = QVBoxLayout(box)
        bar = QHBoxLayout()
        bar.setSpacing(2)
        colour = self.palette().buttonText().color()
        self.stack_buttons: dict[str, QToolButton] = {}
        for name, key in STACK_BUTTONS:
            button = self._tool_button("", text(key))
            button.setIcon(stack_icon(name, colour))
            self.stack_buttons[name] = button
            bar.addWidget(button)
            _ = button.clicked.connect(lambda _checked=False, name=name: self._stack_action(name))
        bar.addStretch(1)
        column.addLayout(bar)
        self.stack: QListWidget = QListWidget()
        self.stack.setIconSize(QSize(LAYER_ICON_WIDTH, LAYER_ICON_HEIGHT))
        self.stack.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.stack.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.stack.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.stack.setMinimumHeight(150)
        self.stack.setMaximumHeight(250)
        self.stack.setToolTip(f"{text('editor.layers.drag')}\n{text('editor.layers.rename')}")
        column.addWidget(self.stack)
        column.addWidget(self._note(text("editor.layers.tip")))
        _ = self.stack.currentRowChanged.connect(self._stack_chosen)
        _ = self.stack.itemChanged.connect(self._stack_edited)
        _ = self.stack.model().rowsMoved.connect(self._stack_moved)
        return box

    def _place_box(self) -> QGroupBox:
        """Where what is on the layer drawn on lies, and its size, in the sheet's pixels."""
        box = QGroupBox(text("editor.layers.place"))
        grid = QGridLayout(box)
        self.place_fields: dict[str, QSpinBox] = {}
        for number, (field, key) in enumerate(PLACE_FIELDS):
            spin = QSpinBox()
            spin.setRange(-MAX_OFFSET if number < 2 else 1, MAX_OFFSET)  # noqa: PLR2004 - left, top
            spin.setKeyboardTracking(False)
            spin.setAccessibleName(text(key))
            self.place_fields[field] = spin
            grid.addWidget(QLabel(text(key)), number // 2 * 2, number % 2)
            grid.addWidget(spin, number // 2 * 2 + 1, number % 2)
            _ = spin.valueChanged.connect(partial(self._typed, field))
        self.keep_ratio: QCheckBox = QCheckBox(text("editor.layers.lock"))
        self.keep_ratio.setChecked(True)
        self.keep_ratio.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        grid.addWidget(self.keep_ratio, 4, 0, 1, 2)
        self.original_button: QPushButton = QPushButton(text("editor.layers.original"))
        self.fit_button: QPushButton = QPushButton(text("editor.layers.fit"))
        grid.addWidget(self.original_button, 5, 0)
        grid.addWidget(self.fit_button, 5, 1)
        _ = self.original_button.clicked.connect(self._original_size)
        _ = self.fit_button.clicked.connect(self._fit_layer)
        return box

    def _world_box(self) -> QGroupBox:
        self.world_box: QGroupBox = QGroupBox(text("editor.world"))
        column = QVBoxLayout(self.world_box)
        self.globe: QLabel = QLabel()
        self.globe.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.globe_note: QLabel = self._note()
        column.addWidget(self.globe)
        column.addWidget(self.globe_note)
        self.world_box.setVisible(False)
        return self.world_box

    def _fantasy_box(self) -> QGroupBox:
        """Inventing a fantasy continent: what it does, and the button that starts or stops it."""
        box = QGroupBox(text("editor.fantasy_head"))
        box.setVisible(fantasy_land.available())
        column = QVBoxLayout(box)
        about = self._note(text("editor.fantasy_about"))
        column.addWidget(about)
        self.fantasy_button: QPushButton = QPushButton(text("editor.fantasy"))
        self.fantasy_button.setToolTip(text("editor.fantasy_tip"))
        self.fantasy_button.setMinimumHeight(self.fantasy_button.sizeHint().height() * 3 // 2)
        font = self.fantasy_button.font()
        font.setBold(True)
        self.fantasy_button.setFont(font)
        column.addWidget(self.fantasy_button)
        self.fantasy_progress: QProgressBar = QProgressBar()
        self.fantasy_progress.setRange(0, 100)
        self.fantasy_progress.setTextVisible(False)
        self.fantasy_progress.setMaximumHeight(6)
        self.fantasy_progress.setVisible(False)
        column.addWidget(self.fantasy_progress)
        _ = self.fantasy_button.clicked.connect(self._invent)
        return box

    def _start_box(self) -> QGroupBox:
        box = QGroupBox(text("editor.start"))
        column = QVBoxLayout(box)
        again = QPushButton(text("editor.reroll"))
        again.setToolTip(text("editor.reroll_tip"))
        column.addWidget(again, 0, Qt.AlignmentFlag.AlignLeft)
        _ = again.clicked.connect(self._again)
        self.galleries: dict[str, _Gallery] = {}
        self.gallery_titles: dict[str, QLabel] = {}
        for name, title in (
            ("ready", "editor.group_ready"),
            ("known", "editor.group_known"),
            ("sketches", "editor.group_sketches"),
        ):
            label = QLabel(f"<b>{text(title)}</b>")
            gallery = _Gallery()
            self.gallery_titles[name] = label
            self.galleries[name] = gallery
            column.addWidget(label)
            column.addWidget(gallery)
            _ = gallery.itemClicked.connect(self._start_clicked)
        self.sketch_note: QLabel = self._note(text("editor.sketch_composed"))
        column.addWidget(self.sketch_note)
        self.sketch_button: QPushButton = QPushButton(text("editor.sketch_run"))
        self.sketch_button.setToolTip(text("editor.sketch_tip"))
        column.addWidget(self.sketch_button, 0, Qt.AlignmentFlag.AlignLeft)
        _ = self.sketch_button.clicked.connect(self._sketch)
        return box

    def _decorate_box(self) -> QGroupBox:
        box = QGroupBox(text("editor.decorate"))
        column = QVBoxLayout(box)
        column.addWidget(self._note(text("editor.decorate_tip")))
        self.adds: dict[str, QCheckBox] = {}
        for name, on in (
            ("mountains", True),
            ("highlands", True),
            ("lowlands", False),
            ("lakes", True),
        ):
            check = QCheckBox(text(f"editor.add.{name}"))
            check.setChecked(on)
            check.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            self.adds[name] = check
            column.addWidget(check)
        self.decorate_button: QPushButton = QPushButton(text("editor.decorate_run"))
        column.addWidget(self.decorate_button, 0, Qt.AlignmentFlag.AlignLeft)
        _ = self.decorate_button.clicked.connect(self._decorate)
        return box

    def _check_box(self) -> QGroupBox:
        box = QGroupBox(text("editor.check"))
        column = QVBoxLayout(box)
        self.report_label: QLabel = QLabel(text("editor.checking"))
        self.report_label.setWordWrap(True)
        self.report_label.setTextFormat(Qt.TextFormat.RichText)
        column.addWidget(self.report_label)
        return box

    def _picture_box(self) -> QGroupBox:
        box = QGroupBox(text("editor.picture"))
        grid = QGridLayout(box)
        self.import_button: QPushButton = QPushButton(text("editor.import"))
        self.as_is_button: QPushButton = QPushButton(text("editor.as_is"))
        self.as_is_button.setToolTip(text("editor.as_is_tip"))
        self.export_button: QPushButton = QPushButton(text("editor.export"))
        self.template_button: QPushButton = QPushButton(text("land_template"))
        self.template_button.setToolTip(text("land_template_tip"))
        self.clear_button: QPushButton = QPushButton(text("editor.clear"))
        for number, button in enumerate(
            (
                self.import_button,
                self.as_is_button,
                self.export_button,
                self.template_button,
                self.clear_button,
            )
        ):
            grid.addWidget(button, number, 0)
        _ = self.import_button.clicked.connect(self._import_picture)
        _ = self.as_is_button.clicked.connect(self._use_as_is)
        _ = self.export_button.clicked.connect(self._export_picture)
        _ = self.template_button.clicked.connect(self._save_template)
        _ = self.clear_button.clicked.connect(self._clear_sheet)
        return box

    def _footer(self) -> QWidget:
        bar = QFrame()
        row = QHBoxLayout(bar)
        row.setContentsMargins(8, 2, 8, 2)
        self.coordinates: QLabel = QLabel()
        self.coordinates.setMinimumWidth(80)
        self.under: QLabel = QLabel()
        self.under.setMinimumWidth(80)
        self.verdict: QLabel = QLabel()
        self.message: QLabel = QLabel()
        keys = QLabel(text("editor.keys"))
        keys.setStyleSheet("color: palette(placeholder-text)")
        for widget in (self.coordinates, self.under, self.verdict, self.message):
            row.addWidget(widget)
        row.addStretch(1)
        row.addWidget(keys)
        return bar

    # -- stages ------------------------------------------------------------------------------

    def _show_stage(self, stage: str) -> None:
        self.stage = stage
        self.pages.setCurrentIndex({"preparing": 0, "loading": 0, "failed": 1, "ready": 2}[stage])
        self.wait_title.setText(
            text("editor.loading" if stage == "loading" else "editor.preparing")
        )
        ready = stage == "ready"
        self.use_button.setEnabled(False)
        self.continent_box.setEnabled(ready or stage == "failed")
        if not ready:
            self.size_label.setText("")

    def _begin(self) -> None:
        """Cut the area of the continent drawn now (a second from the land cache, else several)."""
        controller = self.controller
        self._started = controller.runs
        problem = controller.prepare_land_area(self.continent)
        if problem:
            self._fail(problem)
            return
        self._show_stage("preparing")
        self._poll_timer.start()

    def _fail(self, message: str) -> None:
        self._poll_timer.stop()
        self.failure.setText(message or text("editor.failed"))
        self._show_stage("failed")

    def _poll(self) -> None:
        """Watch the controller: the area cut, the sketches new, the work done."""
        controller = self.controller
        if self.stage == "preparing":
            if controller.land_sheet(self.continent) is not None and not controller.busy:
                self._open()
            elif (
                not controller.busy
                and controller.phase is Phase.FAILED
                and controller.task is Task.TEMPLATE
                and controller.runs > self._started
            ):
                self._fail(controller.message)
            return
        if self.stage != "ready":
            return
        self._lay_fantasy()
        key = ",".join(str(found.seed) for found in controller.candidates)
        if key != self._sketched:
            self._sketched = key
            self._load_sketches()
        self._refresh_buttons()

    def _open(self) -> None:
        """The area is cut: open the sheet on it."""
        controller = self.controller
        area = controller.land_sheet(self.continent)
        if area is None:
            return
        self._show_stage("loading")
        self.area = area
        self.settings = controller.land_settings(self.continent)
        seed = controller.world_code().seed
        chosen = next(
            (one for one in controller.candidates if one.composed and one.seed == seed), None
        )
        try:
            found = studio.opening(
                area,
                controller.drawings().get(self.continent),
                controller.candidates,
                self.settings,
                chosen,
                self.continent,
            )
            self.greys = grey(cast("str", found["backdrop"]))
            self.margin = grey(cast("str", found["margin"]))
            classes = cast("dict[str, int]", found["classes"])
            self.classes = Classes(
                classes["outside"], classes["area"], classes["islands"], classes["americas"]
            )
            self.inside = self.greys != self.classes.outside
            self.doc = self._start_drawing(found, area)
        except (studio.StudioError, OSError, ValueError) as error:
            self._fail(str(error))
            return
        self.info = found
        self._poll_timer.start()
        self.size_label.setText(f"{self.doc.width} \u00d7 {self.doc.height}")
        self.canvas.set_doc(self.doc, self._back())
        self._show_stack()
        self._show_stage("ready")
        self.canvas.fit()
        self.canvas.setFocus()
        self._show_world(cast("dict[str, object] | None", found.get("world")))
        self._sketched = ",".join(str(one.seed) for one in controller.candidates)
        self._schedule_check()
        self._load_starts()
        self._load_known()
        self._load_sketches()
        self._refresh_buttons()

    def _layer_name(self, number: int) -> str:
        return text("editor.layers.name", number=number)

    def _start_drawing(self, found: dict[str, object], area: LandArea) -> Doc:
        """The drawing to start from: the layers kept from the last sitting when they show the
        picture the world has (or the world has none), else that picture as a layer, else
        nothing."""
        width, height = cast("int", found["width"]), cast("int", found["height"])
        image = cast("str", found["image"])
        flat = studio.kinds_of(image, area) if image else None
        draft = self.drafts.load(self.continent, area.picture_shape, self._layer_name(1))
        if draft is not None and (flat is None or np.array_equal(draft.kinds, flat)):
            return draft
        if flat is None:
            return Doc(width, height, self._layer_name(1))
        return Doc.of(
            width, height, [LayerInit(without_sea(flat), 0, 0, width, height, self._layer_name(1))]
        )

    def _back(self) -> NDArray[np.uint8]:
        assert self.greys is not None  # noqa: S101 - the sheet is open
        assert self.margin is not None  # noqa: S101 - the sheet is open
        assert self.classes is not None  # noqa: S101 - the sheet is open
        return backdrop_rgba(
            self.greys,
            self.margin,
            self.classes,
            Layers(
                self.layer_americas.isChecked(),
                self.layer_islands.isChecked(),
                self.layer_margin.isChecked(),
            ),
        )

    def _show_world(self, world: dict[str, object] | None) -> None:
        """The whole map with the sheet's frame on it."""
        self.world_box.setVisible(world is not None)
        if world is None:
            return
        picture = QImage.fromData(studio.png_of(cast("str", world["picture"])))
        scaled = picture.scaledToWidth(GLOBE_WIDTH, Qt.TransformationMode.SmoothTransformation)
        pixmap = QPixmap.fromImage(scaled)
        painter = QPainter(pixmap)
        pen = QPen(QColor(*HATCH), 2)
        painter.setPen(pen)
        left, top, width, height = cast("list[float]", world["frame"])
        parts = (
            [(left, top, width, height)]
            if left + width <= 1
            else [(left, top, 1 - left, height), (0.0, top, left + width - 1, height)]
        )
        for x, y, w, h in parts:
            painter.drawRect(
                QRectF(
                    x * pixmap.width(), y * pixmap.height(), w * pixmap.width(), h * pixmap.height()
                )
            )
        _ = painter.end()
        self.globe.setPixmap(pixmap)
        key = (
            "editor.world_sketch"
            if world["sketch"]
            else "editor.world_tip_others"
            if world["others"]
            else "editor.world_tip"
        )
        words = text(key, continent=text(f"continent.{self.continent}"))
        self.globe.setToolTip(words)
        self.globe_note.setText(words)

    # -- drawing choices -----------------------------------------------------------------------

    def _tool_chosen(self, name: str) -> None:
        self.canvas.tool = name
        self.tool_buttons[name].setChecked(True)
        self.canvas.update_cursor()
        self.canvas.update()

    def _kind_chosen(self, kind: int) -> None:
        self.canvas.kind = kind
        if self.canvas.tool in {"eraser", "pan", "move"}:
            self._tool_chosen("brush")

    def _pick_kind(self, kind: int) -> None:
        self.kind_buttons[kind].setChecked(True)
        self._kind_chosen(kind)

    def _size_changed(self, value: int) -> None:
        self.canvas.brush = value
        self.size_value.setText(str(value))
        self.canvas.update()

    def _rule_changed(self) -> None:
        self.canvas.rule = Rule(self.on_ground.isChecked(), self.filled.isChecked())

    def _layers_changed(self) -> None:
        self.canvas.show_drawing = self.layer_drawing.isChecked()
        if self.stage == "ready" and self.greys is not None:
            self.canvas.set_backdrop(self._back())
        self.canvas.update()

    def _zoomed(self, scale: float) -> None:
        self.zoom_button.setText(f"{round(scale * 100)} %")

    def _hovered(self, x: int, y: int) -> None:
        doc = self.doc
        if doc is None or x < 0 or y < 0:
            self.coordinates.setText("")
            self.under.setText("")
            return
        self.coordinates.setText(f"{x}, {y}")
        self.under.setText(text(f"editor.kind.{KIND_NAMES[doc.get(x, y)]}"))

    # -- the drawing changed -----------------------------------------------------------------

    def _changed(self, *, later: bool = False) -> None:
        """The drawing is another: check it again, keep a draft, and show the layers as they are
        (now, or once the event that changed them is over)."""
        self.version += 1
        self._schedule_check()
        self._draft_timer.start()
        if later:
            self._stack_timer.start()
        else:
            self._show_stack()
        self._refresh_buttons()

    def _undo(self) -> None:
        doc = self.doc
        if doc is not None and not doc.drawing and not doc.placing and doc.undo():
            self.canvas.refresh()
            self._changed()

    def _redo(self) -> None:
        doc = self.doc
        if doc is not None and not doc.drawing and not doc.placing and doc.redo():
            self.canvas.refresh()
            self._changed()

    def _layered(self, made: Layer | None) -> bool:
        """The drawing took a new layer (or could not): the layers are shown again."""
        if made is None:
            self._tell(text("editor.layers.full", count=MAX_LAYERS))
            return False
        self.canvas.refresh()
        self._changed()
        return True

    def _free(self) -> Doc | None:
        """The drawing, when nothing is drawn or moved in it (so that its layers may change)."""
        doc = self.doc
        return doc if doc is not None and not doc.drawing and not doc.placing else None

    def add_kinds(self, name: str, kinds: NDArray[np.uint8]) -> bool:
        """A ready land, a sketch or the game's own land goes onto a layer of its own."""
        doc = self._free()
        return doc is not None and self._layered(doc.add_kinds(name, kinds))

    def _clear_sheet(self) -> None:
        doc = self._free()
        if doc is not None and doc.clear(self._layer_name(1)):
            self.canvas.repaint_all()
            self._changed()

    # -- the layers ----------------------------------------------------------------------------

    def _thumb(self, doc: Doc, layer: Layer) -> QPixmap:
        key = (layer.rev, layer.left, layer.top, layer.width, layer.height)
        kept = self._thumbs.get(layer.id)
        if kept is None or kept[0] != key:
            kept = (key, layer_thumbnail(layer, doc.width, doc.height))
            self._thumbs[layer.id] = kept
        return kept[1]

    def _show_stack(self) -> None:
        """The layers' list as the drawing has them, the top one first."""
        doc = self.doc
        if doc is None:
            return
        self._syncing = True
        _ = self.stack.blockSignals(True)  # noqa: FBT003 - Qt's call
        self.stack.clear()
        for layer in reversed(doc.layers):
            item = QListWidgetItem(layer.name)
            item.setData(Qt.ItemDataRole.UserRole, layer.id)
            item.setFlags(
                Qt.ItemFlag.ItemIsEnabled
                | Qt.ItemFlag.ItemIsSelectable
                | Qt.ItemFlag.ItemIsUserCheckable
                | Qt.ItemFlag.ItemIsEditable
                | Qt.ItemFlag.ItemIsDragEnabled
            )
            item.setCheckState(Qt.CheckState.Checked if layer.visible else Qt.CheckState.Unchecked)
            item.setIcon(QIcon(self._thumb(doc, layer)))
            item.setToolTip(text("editor.layers.hide" if layer.visible else "editor.layers.show"))
            self.stack.addItem(item)
            if layer.id == doc.active_id:
                self.stack.setCurrentItem(item)
        _ = self.stack.blockSignals(False)  # noqa: FBT003 - Qt's call
        self._syncing = False
        self._stack_ids = [layer.id for layer in reversed(doc.layers)]
        alive = {layer.id for layer in doc.layers}
        self._thumbs = {found: kept for found, kept in self._thumbs.items() if found in alive}
        self._sync_place()
        self._refresh_stack_buttons()

    def _refresh_stack_buttons(self) -> None:
        doc = self.doc
        ready = self.stage == "ready" and doc is not None and not self.working
        free = ready and doc is not None and not doc.drawing and not doc.placing
        index = doc.index_of(doc.active_id) if doc is not None else -1
        count = len(doc.layers) if doc is not None else 0
        buttons = self.stack_buttons
        buttons["add"].setEnabled(free and count < MAX_LAYERS)
        buttons["duplicate"].setEnabled(free and count < MAX_LAYERS)
        buttons["merge"].setEnabled(free and index > 0)
        buttons["up"].setEnabled(free and 0 <= index < count - 1)
        buttons["down"].setEnabled(free and index > 0)
        buttons["delete"].setEnabled(free)

    def _stack_action(self, name: str) -> None:
        doc = self._free()
        if doc is None:
            return
        active = doc.active
        if name == "add":
            _ = self._layered(doc.add_layer(self._layer_name(len(doc.layers) + 1)))
        elif name == "duplicate":
            copy = text("editor.layers.copy", name=active.name)
            _ = self._layered(doc.duplicate_layer(active.id, copy))
        elif name == "merge":
            if doc.merge_down(active.id):
                self.canvas.refresh()
                self._changed()
            else:
                self._tell(text("editor.layers.cannot_merge"))
        elif name == "delete":
            if doc.remove_layer(active.id):
                self.canvas.refresh()
                self._changed()
        elif doc.move_layer(active.id, doc.index_of(active.id) + (1 if name == "up" else -1)):
            self.canvas.refresh()
            self._changed()
        self.canvas.setFocus()

    def _stack_chosen(self, row: int) -> None:
        """A row of the list was chosen: that layer is the one drawn on."""
        doc = self.doc
        if self._syncing or doc is None or row < 0 or row >= len(self._stack_ids):
            return
        if doc.drawing or doc.placing:
            return
        if doc.select(self._stack_ids[row]):
            self.canvas.update()
            self._sync_place()
            self._refresh_stack_buttons()
            self.canvas.setFocus()

    def _stack_edited(self, item: QListWidgetItem) -> None:
        """A row was shown or hidden (its check) or renamed (its text)."""
        doc = self._free()
        if self._syncing or doc is None:
            return
        layer = doc.layer(cast("int", item.data(Qt.ItemDataRole.UserRole)))
        if layer is None:
            return
        done = doc.set_visible(layer.id, item.checkState() == Qt.CheckState.Checked)
        name = item.text().strip()
        if name and name != layer.name:
            done = doc.rename_layer(layer.id, name) or done
        self.canvas.refresh()
        self._changed(later=True)
        if not done:
            self._stack_timer.start()  # an empty name is put back
        self.canvas.setFocus()

    def _stack_moved(self) -> None:
        """A row was dragged to another place: the layer goes there."""
        doc = self._free()
        if self._syncing or doc is None:
            return
        now = [
            cast("int", self.stack.item(row).data(Qt.ItemDataRole.UserRole))
            for row in range(self.stack.count())
        ]
        before = self._stack_ids
        moved = next(
            (
                one
                for one in now
                if [other for other in now if other != one]
                == [other for other in before if other != one]
            ),
            None,
        )
        if moved is not None and now != before:
            _ = doc.move_layer(moved, len(now) - 1 - now.index(moved))
            self.canvas.refresh()
        self._changed(later=True)

    def _touched(self) -> None:
        """The canvas chose another layer or moved one: the numbers (and the row) follow."""
        doc = self.doc
        if doc is None:
            return
        if self._stack_ids and doc.active_id in self._stack_ids:
            row = self._stack_ids.index(doc.active_id)
            if self.stack.currentRow() != row:
                _ = self.stack.blockSignals(True)  # noqa: FBT003 - Qt's call
                self.stack.setCurrentRow(row)
                _ = self.stack.blockSignals(False)  # noqa: FBT003 - Qt's call
        self._sync_place()
        self._refresh_stack_buttons()

    def _sync_place(self) -> None:
        """What the numbers of position and size say: the frame of the layer drawn on."""
        doc = self.doc
        frame = frame_of(doc.active) if doc is not None else None
        self._syncing = True
        for field, spin in self.place_fields.items():
            spin.setEnabled(frame is not None)
            if frame is not None:
                spin.setValue(cast("int", getattr(frame, field)))
        self._syncing = False
        original = original_frame(doc.active) if doc is not None else None
        free = doc is not None and not doc.drawing and not doc.placing
        self.original_button.setEnabled(
            free and frame is not None and original is not None and original != frame
        )
        self.fit_button.setEnabled(free and frame is not None and self.inside is not None)

    def _set_place(self, frame: Rect) -> None:
        doc = self._free()
        if doc is None:
            return
        if doc.set_rect(doc.active_id, frame):
            self.canvas.refresh()
            self._changed()
        else:
            self._sync_place()

    def _typed(self, field: str, value: int) -> None:
        """A number of position or size was typed."""
        doc = self.doc
        if self._syncing or doc is None:
            return
        frame = frame_of(doc.active)
        if frame is None:
            return
        found = {"left": frame.left, "top": frame.top, "width": frame.width, "height": frame.height}
        found[field] = value
        if self.keep_ratio.isChecked():
            ratio = frame.width / frame.height
            if field == "width":
                found["height"] = max(1, int(value / ratio + 0.5))
            elif field == "height":
                found["width"] = max(1, int(value * ratio + 0.5))
        self._set_place(Rect(found["left"], found["top"], found["width"], found["height"]))

    def _original_size(self) -> None:
        doc = self.doc
        original = original_frame(doc.active) if doc is not None else None
        if original is not None:
            self._set_place(original)

    def _fit_layer(self) -> None:
        doc, inside = self.doc, self.inside
        frame = frame_of(doc.active) if doc is not None else None
        if frame is None or inside is None:
            return
        rows, columns = np.nonzero(inside)
        area = (
            Box(int(columns.min()), int(rows.min()), int(columns.max()), int(rows.max()))
            if rows.size
            else Box(0, 0, inside.shape[1] - 1, inside.shape[0] - 1)
        )
        self._set_place(fit_rect(frame, area))

    def _nudge(self, dx: int, dy: int) -> None:
        """Move what is on the layer drawn on by a few pixels (the arrow keys of the move tool)."""
        doc = self._free()
        frame = frame_of(doc.active) if doc is not None else None
        if doc is not None and frame is not None:
            self._set_place(Rect(frame.left + dx, frame.top + dy, frame.width, frame.height))

    def _refresh_buttons(self) -> None:
        doc = self.doc
        ready = self.stage == "ready" and doc is not None
        controller = self.controller
        self.undo_button.setEnabled(ready and doc is not None and doc.can_undo)
        self.redo_button.setEnabled(ready and doc is not None and doc.can_redo)
        empty = doc is None or doc.empty
        refused = self.report is None or cast("str", self.report["refusal"]) != ""
        usable = ready and not self.working and not self.checking and not refused
        self.use_button.setEnabled(usable)
        self.use_button.setToolTip(
            text("editor.use_blocked") if refused else text("editor.use_tip")
        )
        self.decorate_button.setEnabled(
            ready
            and not self.working
            and not empty
            and any(c.isChecked() for c in self.adds.values())
        )
        for button in (self.import_button, self.as_is_button):
            button.setEnabled(ready and not self.working)
        inventing = controller.busy and controller.task is Task.FANTASY
        self.fantasy_button.setText(
            text("editor.fantasy_stop", percent=round(100 * controller.fraction))
            if inventing
            else text("editor.fantasy")
        )
        self.fantasy_button.setEnabled(
            inventing or (ready and not self.working and not controller.busy)
        )
        self.fantasy_progress.setVisible(inventing)
        self.fantasy_progress.setValue(round(100 * controller.fraction) if inventing else 0)
        self.export_button.setEnabled(ready and not empty)
        self.clear_button.setEnabled(ready and not empty)
        self.template_button.setEnabled(
            ready and not controller.busy and controller.game is not None
        )
        sketching = controller.busy and controller.task is Task.CANDIDATES
        # With other continents switched on a sketch shows the whole world: it is chosen on the new
        # world's page, and the editor then offers its land of the continent drawn here.
        composed = any(on for key, on in controller.continent_selection().items() if key != AMERICA)
        self.sketch_note.setVisible(composed)
        self.sketch_button.setEnabled(
            ready
            and not sketching
            and not composed
            and controller.sketch_problem() is None
            and not controller.busy
        )
        self.sketch_button.setText(
            controller.running_text() or text("stage.candidates")
            if sketching
            else text("editor.sketch_run")
        )
        self._refresh_stack_buttons()
        self._show_verdict()

    def _show_verdict(self) -> None:
        if self.stage != "ready" or not self.lines or self.checking:
            self.verdict.setText("")
            return
        first = self.lines[0]
        mark = {"ok": "✓", "warn": "⚠", "error": "✕"}[first.level]
        self.verdict.setText(f"{mark} {first.says()}")
        self.verdict.setToolTip(first.says())

    # -- what the generator says --------------------------------------------------------------

    def _schedule_check(self) -> None:
        self.checking = True
        self._check_timer.start()
        self._refresh_buttons()

    def _run_check(self) -> None:
        doc, area, settings = self.doc, self.area, self.settings
        if doc is None or area is None or settings is None:
            return
        kinds = doc.kinds.copy()
        _ = self._work.submit("check", lambda: studio.report_of(kinds, area, settings))

    def _show_report(self, report: dict[str, object]) -> None:
        self.report = report
        self.lines = say_report(report)
        self.checking = False
        marks = {"ok": "✓", "warn": "⚠", "error": "✕"}
        self.report_label.setText(
            "<br>".join(f"{marks[line.level]} {escape(line.says())}" for line in self.lines)
        )
        self.canvas.marks = [
            (int(place[0]), int(place[1]))
            for place in cast("list[list[int]]", report["open_lakes"])
        ]
        self.canvas.update()
        self._refresh_buttons()

    def _tell(self, words: str) -> None:
        self.message.setText(words)
        QTimer.singleShot(
            MESSAGE_SECONDS * 1000,
            lambda: self.message.setText("") if self.message.text() == words else None,
        )

    # -- the ready lands -----------------------------------------------------------------------

    def _add_tile(self, group: str, label: str, tag: str) -> int:
        gallery = self.galleries[group]
        item = QListWidgetItem(label)
        item.setToolTip(label)
        item.setData(Qt.ItemDataRole.UserRole, tag)
        item.setFlags(Qt.ItemFlag.NoItemFlags)
        item.setSizeHint(QSize(THUMB_ICON.width() + 12, THUMB_ICON.height() + 38))
        gallery.addItem(item)
        gallery.fit_height()
        return gallery.count() - 1

    def _fill_tile(self, group: str, index: int, kinds: NDArray[np.uint8]) -> None:
        gallery = self.galleries[group]
        if index >= gallery.count() or self.inside is None:
            return
        item = gallery.item(index)
        item.setIcon(QIcon(thumbnail(kinds, self.inside)))
        item.setData(Qt.ItemDataRole.UserRole + 1, kinds)
        item.setFlags(Qt.ItemFlag.ItemIsEnabled)

    def _start_clicked(self, item: QListWidgetItem) -> None:
        kinds = item.data(Qt.ItemDataRole.UserRole + 1)
        if isinstance(kinds, np.ndarray):
            _ = self.add_kinds(item.text(), cast("NDArray[np.uint8]", kinds))

    def _own_land(self) -> str:
        return (
            text("editor.americas")
            if self.continent == AMERICA
            else text(f"editor.own.{self.continent}")
        )

    def _load_starts(self) -> None:
        area, settings = self.area, self.settings
        if area is None or settings is None:
            return
        gallery = self.galleries["ready"]
        gallery.clear()
        self._work.cancel("ready")
        seed = self.seed
        sheet_area: LandArea = area
        land_settings: NewWorldSettings = settings
        entries: list[tuple[str, Callable[[], str]]] = [
            (
                text(f"editor.preset.{preset}"),
                lambda preset=preset: studio.preset(sheet_area, preset, seed, land_settings),
            )
            for preset in cast("list[str]", self.info["presets"])
        ]
        entries.append((self._own_land(), lambda: studio.real_americas(area)))
        for label, make in entries:
            index = self._add_tile("ready", label, label)
            _ = self._work.submit(
                "ready",
                lambda make=make: studio.kinds_of(make(), area),
                ("ready", index),
                pool="gallery",
                replace=False,
            )

    def _load_known(self) -> None:
        area, settings = self.area, self.settings
        if area is None or settings is None:
            return
        self.galleries["known"].clear()
        self._work.cancel("known")
        lands = cast("list[str]", self.info["lands"])
        self.gallery_titles["known"].setVisible(bool(lands))
        self.galleries["known"].setVisible(bool(lands))
        for land in lands:
            index = self._add_tile("known", text(f"editor.land.{land}"), land)
            _ = self._work.submit(
                "known",
                lambda land=land: studio.kinds_of(studio.known(area, land, settings), area),
                ("known", index),
                pool="gallery",
                replace=False,
            )

    def _load_sketches(self) -> None:
        """The continents sketched in the window (one task, six pictures) join the ready lands."""
        area = self.area
        controller = self.controller
        if area is None:
            return
        self.galleries["sketches"].clear()
        self._work.cancel("sketches")
        sheet_area: LandArea = area
        found = list(controller.candidates)
        composed = bool(self.info.get("composed"))
        starts: list[tuple[str, Callable[[], str]]] = []
        if composed:
            starts.append(
                (
                    text("editor.composed_start"),
                    lambda: studio.composed_start(area, found, controller.world_code().seed),
                )
            )
        elif not (found and found[0].composed):
            starts.extend(
                (
                    text("editor.sketch", number=number + 1),
                    lambda number=number: studio.sketch(sheet_area, found, number),
                )
                for number, one in enumerate(found)
                if one.picture.shape[:2] == area.picture_shape
            )
        self.gallery_titles["sketches"].setVisible(bool(starts))
        self.galleries["sketches"].setVisible(bool(starts))
        for label, make in starts:
            index = self._add_tile("sketches", label, label)
            _ = self._work.submit(
                "sketches",
                lambda make=make: studio.kinds_of(make(), area),
                ("sketches", index),
                pool="gallery",
                replace=False,
            )

    def _again(self) -> None:
        self.seed = int.from_bytes(np.random.default_rng().bytes(4), "little") & 0x7FFFFFFF
        self._load_starts()

    def _sketch(self) -> None:
        problem = self.controller.sketch_candidates()
        if problem:
            self._tell(problem)

    # -- added terrain ---------------------------------------------------------------------------

    def _decorate(self) -> None:
        doc = self._free()
        if doc is None or self.working:
            return
        parts = [name for name, check in self.adds.items() if check.isChecked()]
        if not parts:
            return
        self.working = True
        self._decorations += 1
        kinds, seed = doc.kinds.copy(), self.seed + self._decorations
        _ = self._work.submit("decorate", lambda: studio.decorated(kinds, seed, parts))
        self._refresh_buttons()

    # -- pictures --------------------------------------------------------------------------------

    def _invent(self) -> None:
        """Invent a fantasy land (``rnw.fantasy_land``) as a task of the generator, or stop the
        one being invented; a finished one comes onto the sheet as a layer (``_lay_fantasy``)."""
        controller = self.controller
        if controller.busy and controller.task is Task.FANTASY:
            controller.cancel()
            return
        seed = secrets.randbelow(1 << 31)
        problem = controller.make_fantasy_land(seed)
        if problem:
            self._tell(problem)
            return
        self._awaited = controller.runs, seed
        self._refresh_buttons()

    def _lay_fantasy(self) -> None:
        awaited = self._awaited
        controller = self.controller
        if awaited is None or controller.busy or controller.runs != awaited[0]:
            return
        self._awaited = None
        if controller.task is Task.FANTASY and controller.phase is Phase.FINISHED:
            self.bring(
                Path(controller.task_target),
                text("editor.fantasy_layer", seed=awaited[1]),
                fitted=True,
            )
        elif controller.phase is Phase.FAILED:
            self._tell(controller.message)

    def _import_picture(self) -> None:
        chosen, _ = QFileDialog.getOpenFileName(
            self, text("land_image_title"), str(Path.home()), text("land_image_files")
        )
        if chosen:
            self.bring(Path(chosen))

    def bring(self, path: Path, name: str = "", *, fitted: bool = False) -> None:
        """A picture dropped on the editor, or chosen, goes onto the sheet as a layer of its own,
        named ``name`` or after its file; an invented fantasy land (``fitted``) is laid inside
        the area, nothing of it cut."""
        area = self.area
        if area is None or self.working or self.stage != "ready":
            return
        self.working = True
        settings = self.controller.land_settings(self.continent) if fitted else None
        _ = self._work.submit(
            "import", lambda: studio.layer_of(area, path, settings), name or path.stem
        )
        self._refresh_buttons()

    def _use_as_is(self) -> None:
        """The picture as it is, at its own size and without the editor (finer than the sheet)."""
        chosen, _ = QFileDialog.getOpenFileName(
            self, text("land_image_title"), str(Path.home()), text("land_image_files")
        )
        if not chosen:
            return
        problem = self.controller.choose_land_image(Path(chosen), self.continent)
        if problem:
            _ = QMessageBox.warning(self, text("land_image"), problem)
            return
        self.used = True
        self.accept()

    def _export_picture(self) -> None:
        doc = self.doc
        if doc is None:
            return
        chosen, _ = QFileDialog.getSaveFileName(
            self, text("editor.export"), str(Path.home() / "new-world-land.png"), "PNG (*.png)"
        )
        if not chosen:
            return
        try:
            _ = Path(chosen).write_bytes(studio.kinds_png(doc.kinds))
        except OSError as error:
            _ = QMessageBox.warning(self, text("editor.export"), explain(error))
            return
        self._tell(text("picture_saved", path=chosen))

    def _save_template(self) -> None:
        """The grey picture of the area to paint on elsewhere, saved where the player says."""
        title = text("land_template")
        chosen, _ = QFileDialog.getSaveFileName(
            self, title, str(Path.home() / "new-world-template.png"), "PNG (*.png)"
        )
        if not chosen:
            return
        problem = self.controller.save_land_template(Path(chosen), self.continent)
        if problem:
            _ = QMessageBox.warning(self, title, problem)
            return
        self._tell(text("picture_saved", path=chosen))

    def _use(self) -> None:
        doc = self.doc
        if doc is None or not self.use_button.isEnabled():
            return
        problem = self.controller.use_land_picture(studio.kinds_png(doc.kinds), self.continent)
        if problem:
            _ = QMessageBox.warning(self, text("editor.title"), problem)
            return
        self.used = True
        self.accept()

    # -- results from the workers -------------------------------------------------------------

    def _arrived(self, name: str, run: int, tag: object, payload: object) -> None:
        if name == "check":
            if self._work.current(name, run) and isinstance(payload, dict):
                self._show_report(cast("dict[str, object]", payload))
        elif name == "decorate":
            self._decorated(payload)
        elif name == "import":
            self._imported(payload, tag)
        elif (
            isinstance(tag, tuple)
            and isinstance(payload, np.ndarray)
            and self._work.current(name, run)
        ):
            # a tile of a gallery: ``tag`` is (group, index)
            group, index = cast("tuple[str, int]", tag)
            self._fill_tile(group, index, cast("NDArray[np.uint8]", payload))

    def _decorated(self, payload: object) -> None:
        """The terrain the generator made comes onto a layer of its own, above the others."""
        self.working = False
        doc = self.doc
        if isinstance(payload, np.ndarray) and doc is not None:
            if doc.drawing or doc.placing:
                self._tell(text("editor.nothing_added"))
            else:
                made = doc.add_difference(
                    text("editor.decorate"), cast("NDArray[np.uint8]", payload)
                )
                if made is None:
                    self._tell(text("editor.nothing_added"))
                else:
                    _ = self._layered(made)
        elif isinstance(payload, Exception):
            self._tell(explain(payload))
        self._refresh_buttons()

    def _imported(self, payload: object, name: object) -> None:
        """A picture from a file comes onto a layer of its own, at its own size, where the
        generator would lay it on the sheet; it can be moved and resized from there."""
        self.working = False
        doc = self._free()
        if isinstance(payload, Exception):
            _ = QMessageBox.warning(self, text("editor.import"), explain(payload))
        elif isinstance(payload, tuple) and doc is not None:
            kinds, how, rect = cast(
                "tuple[NDArray[np.uint8], str, tuple[int, int, int, int]]", payload
            )
            title = str(name) or self._layer_name(len(doc.layers) + 1)
            made = doc.add_layer(title, LayerInit(without_sea(kinds), *rect))
            if self._layered(made) and how in {"stretched", "centered"}:
                self._tell(text(f"editor.fit.{how}"))
        self._refresh_buttons()

    # -- drafts and closing --------------------------------------------------------------------

    def _save_draft(self) -> None:
        if self.doc is not None and self.version > 0:
            self.drafts.save(self.continent, self.doc)

    def _choose(self, key: str) -> None:
        """Go to another continent's sheet: this one's draft is kept, its pictures are let go."""
        if key == self.continent or self.stage in {"preparing", "loading"}:
            self.continent_buttons[self.continent].setChecked(True)
            return
        self._save_draft()
        self._draft_timer.stop()
        self._check_timer.stop()
        for name in ("check", "ready", "known", "sketches", "decorate", "import"):
            self._work.cancel(name)
        self.working = False
        self.checking = False
        self.doc = None
        self._stack_ids = []
        self.stack.clear()
        self.report = None
        self.lines = []
        self.version = 0
        self.canvas.clear()
        for gallery in self.galleries.values():
            gallery.clear()
        self.continent = key
        self.continent_name.setText(text(f"continent.{key}"))
        self.report_label.setText(text("editor.checking"))
        self._begin()

    def _finish(self) -> None:
        self._poll_timer.stop()
        self._check_timer.stop()
        self._draft_timer.stop()
        self._save_draft()
        self._work.close()

    @override
    def done(self, result: int) -> None:
        self._finish()
        super().done(result)

    @override
    def keyPressEvent(self, event: QKeyEvent) -> None:
        if self.stage == "ready" and self._key(event):
            event.accept()
        else:
            super().keyPressEvent(event)

    def _key(self, event: QKeyEvent) -> bool:  # noqa: PLR0912 - one key, one action
        """Carry out a key of the editor; whether it was one."""
        control = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
        shift = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        key = event.key()
        if control and key in {Qt.Key.Key_Z, Qt.Key.Key_Y}:
            if key == Qt.Key.Key_Y or shift:
                self._redo()
            else:
                self._undo()
            return True
        if control and key in LAYER_KEYS and (shift or key != Qt.Key.Key_N.value):
            self._stack_action(LAYER_KEYS[key])
            return True
        if control or event.modifiers() & Qt.KeyboardModifier.AltModifier:
            return False
        if self.canvas.tool == "move" and key in ARROWS:
            step_x, step_y = ARROWS[key]
            self._nudge(step_x * (10 if shift else 1), step_y * (10 if shift else 1))
            return True
        letter = event.text().lower()
        if letter in TOOL_KEYS:
            self._tool_chosen(TOOL_KEYS[letter])
        elif len(letter) == 1 and letter in "1234567":
            self._pick_kind(int(letter) - 1)
        elif letter in ZOOMS:
            self.canvas.zoom(ZOOMS[letter])
        elif letter in {"[", "]"}:
            self.size_slider.setValue(resized(self.size_slider.value(), larger=letter == "]"))
        elif letter == "0":
            self.canvas.fit()
        elif key == Qt.Key.Key_Space and not event.isAutoRepeat():
            self.canvas.space_down = True
            self.canvas.update_cursor()
        else:
            return False
        return True

    @override
    def keyReleaseEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Space and not event.isAutoRepeat():
            self.canvas.space_down = False
            self.canvas.update_cursor()
        super().keyReleaseEvent(event)

    @override
    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    @override
    def dropEvent(self, event: QDropEvent) -> None:
        urls = event.mimeData().urls()
        if urls and urls[0].isLocalFile():
            self.bring(Path(urls[0].toLocalFile()))
            event.acceptProposedAction()


__all__ = ["Drafts", "LandEditorDialog", "Line", "say_report", "thumbnail"]
