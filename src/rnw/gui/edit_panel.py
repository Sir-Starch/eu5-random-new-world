"""The classic window's edit tab: mark locations with a raw material and rename places of a
finished world, then make a version of it on the same land (the Tauri window paints on the map; this
window finds a location by name, which is the same work done with a list).

The panel reads the controller's draft for the selected world and changes it through the
controller, as the Tauri window does through the bridge; nothing is written until *Apply*.
"""

# Qt stubs type signals and widgets loosely.
# pyright: reportAny=false, reportUninitializedInstanceVariable=false

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from rnw.app import custom_places
from rnw.app.library import Placement
from rnw.gui.text import text
from rnw.gui.view import materials

if TYPE_CHECKING:
    from rnw.app.library import World
    from rnw.atlas import Atlas
    from rnw.gui.controller import Controller

RED: Final[str] = "color: #b00020;"
RESULT_LIMIT: Final[int] = 100
ARROW: Final[str] = " → "


class EditPanel(QWidget):
    """The edit tab of the selected world."""

    query: QLineEdit
    found: QListWidget
    material: QComboBox
    mark_button: QPushButton
    unmark_button: QPushButton
    names_hint: QLabel
    name_edits: dict[str, QLineEdit]
    names_note: QLabel
    pending: QListWidget
    pending_none: QLabel
    back_button: QPushButton
    how_box: QGroupBox
    patch_radio: QRadioButton
    patch_reason: QLabel
    rebuild_radio: QRadioButton
    summary: QLabel
    keep_both: QCheckBox
    discard_button: QPushButton
    apply_button: QPushButton

    def __init__(self, controller: Controller) -> None:
        super().__init__()
        self.controller: Controller = controller
        self._world: str = ""
        self._atlas: Atlas | None = None
        self._cells: list[int] = []
        self._rows: list[custom_places.Row] = []
        self._pinned: int = -1
        self._place_keys: list[str] = []
        # The player asked for the world to be made again, whatever the files could take.
        self._rebuild_chosen: bool = False
        layout = QVBoxLayout(self)
        self.intro: QLabel = QLabel(text("edit.intro"))
        self.intro.setWordWrap(True)
        layout.addWidget(self.intro)
        self.problem: QLabel = QLabel()
        self.problem.setWordWrap(True)
        self.problem.setStyleSheet(RED)
        layout.addWidget(self.problem)
        self.body: QWidget = QWidget()
        body = QVBoxLayout(self.body)
        body.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.body, 1)
        body.addWidget(self._find_box())
        body.addWidget(self._names_box())
        body.addWidget(self._pending_box(), 1)
        body.addWidget(self._how_box())
        body.addLayout(self._footer())

    # -- construction --------------------------------------------------------------------------

    def _find_box(self) -> QGroupBox:
        box = QGroupBox(text("edit.brush"))
        grid = QVBoxLayout(box)
        self.query = QLineEdit()
        self.query.setPlaceholderText(text("edit.find"))
        self.query.setClearButtonEnabled(True)
        grid.addWidget(self.query)
        self.found = QListWidget()
        self.found.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self.found.setMaximumHeight(130)
        grid.addWidget(self.found)
        row = QHBoxLayout()
        row.addWidget(QLabel(text("edit.material")))
        self.material = QComboBox()
        for entry in materials():
            self.material.addItem(entry["label"], entry["key"])
        row.addWidget(self.material, 1)
        grid.addLayout(row)
        buttons = QHBoxLayout()
        self.mark_button = QPushButton(text("edit.mark_selected"))
        self.unmark_button = QPushButton(text("edit.take_back"))
        buttons.addWidget(self.mark_button)
        buttons.addWidget(self.unmark_button)
        buttons.addStretch(1)
        grid.addLayout(buttons)
        _ = self.query.textChanged.connect(self._search)
        _ = self.found.itemSelectionChanged.connect(self._picked)
        _ = self.mark_button.clicked.connect(self._mark)
        _ = self.unmark_button.clicked.connect(self._unmark)
        return box

    def _names_box(self) -> QGroupBox:
        box = QGroupBox(text("edit.names"))
        layout = QVBoxLayout(box)
        self.names_hint = QLabel(text("edit.names_hint"))
        self.names_hint.setWordWrap(True)
        layout.addWidget(self.names_hint)
        form = QFormLayout()
        self.name_edits = {}
        for kind in (
            custom_places.LOCATION,
            custom_places.PROVINCE,
            custom_places.AREA,
            custom_places.REGION,
        ):
            edit = QLineEdit()
            edit.setMaxLength(32)
            edit.setEnabled(False)
            self.name_edits[kind] = edit
            form.addRow(text(f"edit.place.{kind}"), edit)
            _ = edit.editingFinished.connect(lambda kind=kind: self._renamed(kind))
        layout.addLayout(form)
        self.names_note = QLabel()
        self.names_note.setWordWrap(True)
        self.names_note.setStyleSheet(RED)
        layout.addWidget(self.names_note)
        return box

    def _pending_box(self) -> QGroupBox:
        box = QGroupBox(text("edit.pending"))
        layout = QVBoxLayout(box)
        self.pending = QListWidget()
        layout.addWidget(self.pending, 1)
        self.pending_none = QLabel(text("edit.pending_none"))
        self.pending_none.setWordWrap(True)
        layout.addWidget(self.pending_none)
        row = QHBoxLayout()
        self.back_button = QPushButton(text("edit.take_back"))
        row.addWidget(self.back_button)
        row.addStretch(1)
        layout.addLayout(row)
        _ = self.back_button.clicked.connect(self._back)
        return box

    def _how_box(self) -> QGroupBox:
        """How the changes are applied: written into the world's own files, or the world made
        again; each with what it does, and why the first is not offered when it is not."""
        self.how_box = QGroupBox(text("edit.how"))
        layout = QVBoxLayout(self.how_box)
        self.patch_radio = QRadioButton(text("edit.mode_patch"))
        self.rebuild_radio = QRadioButton(text("edit.mode_rebuild"))
        self.patch_reason = _note(style=RED)
        for radio, tip in (
            (self.patch_radio, "edit.mode_patch_tip"),
            (self.rebuild_radio, "edit.mode_rebuild_tip"),
        ):
            layout.addWidget(radio)
            layout.addWidget(_note(text(tip)))
            if radio is self.patch_radio:
                layout.addWidget(self.patch_reason)
        layout.addWidget(_note(text("edit.how_note")))
        self.patch_radio.setChecked(True)
        _ = self.patch_radio.clicked.connect(lambda: self._chose(rebuild=False))
        _ = self.rebuild_radio.clicked.connect(lambda: self._chose(rebuild=True))
        return self.how_box

    def _chose(self, *, rebuild: bool) -> None:
        self._rebuild_chosen = rebuild

    def _footer(self) -> QVBoxLayout:
        layout = QVBoxLayout()
        self.summary = QLabel()
        layout.addWidget(self.summary)
        self.keep_both = QCheckBox(text("keep_both"))
        self.keep_both.setToolTip(text("keep_both_tip"))
        layout.addWidget(self.keep_both)
        row = QHBoxLayout()
        row.addStretch(1)
        self.discard_button = QPushButton(text("edit.discard"))
        self.apply_button = QPushButton(text("edit.apply"))
        self.apply_button.setToolTip(text("edit.apply_tip"))
        row.addWidget(self.discard_button)
        row.addWidget(self.apply_button)
        layout.addLayout(row)
        _ = self.discard_button.clicked.connect(self._discard)
        _ = self.apply_button.clicked.connect(self._apply)
        return layout

    # -- showing the selected world ------------------------------------------------------------

    def refresh(self, world: World) -> None:
        """Show what can be edited on ``world`` and what the draft holds now."""
        controller = self.controller
        if world.id != self._world:
            self._world = world.id
            self._atlas = None
            self.query.clear()
            self.found.clear()
            self._cells = []
            self._pinned = -1
            self._rebuild_chosen = False
        problem = controller.edits_problem(world)
        draft = controller.edit_draft(world) if problem is None else None
        revealed = controller.revealed(world)
        found = controller.atlas(world) if revealed and draft is not None else None
        if draft is None:
            problem = problem or text("error.customs.gone")
        elif not revealed:
            problem = text("covered_maps")
        elif found is None:
            problem = text("no_atlas")
        self.problem.setText(problem or "")
        self.problem.setVisible(bool(problem))
        self.body.setVisible(not problem and draft is not None and found is not None)
        if problem or draft is None or found is None:
            return
        self._atlas = found
        busy = controller.busy
        words = controller.words(found)
        labels = {entry["key"]: entry["label"] for entry in materials()}
        self._rows = custom_places.pending_rows(found, draft, words.name, labels)
        selection = {row.key for row in self._selected_rows()}
        self.pending.clear()
        for row in self._rows:
            was = row.was if row.kind == "mark" else text(f"edit.place.{row.place}")
            becomes = text("edit.take_back") if row.becomes is None else row.becomes
            detail = f"{was}{ARROW}{becomes}"
            item = QListWidgetItem(f"{row.name}: {detail}")
            item.setData(Qt.ItemDataRole.UserRole, row.key)
            self.pending.addItem(item)
            item.setSelected(row.key in selection)
        self.pending_none.setVisible(not self._rows)
        self.pending.setVisible(bool(self._rows))
        counts = draft.counts()
        self.summary.setText(text("edit.summary", marks=counts["marks"], renames=counts["renames"]))
        in_game = controller.placement(world) is Placement.IN_GAME
        self.keep_both.setVisible(in_game)
        for widget in (self.mark_button, self.unmark_button, self.query, self.material):
            widget.setEnabled(not busy)
        self.discard_button.setEnabled(draft.changed and not busy)
        self.apply_button.setEnabled(draft.changed and not busy)
        self.back_button.setEnabled(bool(self._rows) and not busy)
        self._show_how(world, changed=draft.changed, busy=busy)
        self._show_places(draft.names)

    def _show_how(self, world: World, *, changed: bool, busy: bool) -> None:
        """Offer the two ways to apply once there is something to apply; the files' way only when
        they can take it, with the reason when they cannot."""
        reason = self.controller.edits_patch_problem(world) if changed else None
        self.how_box.setVisible(changed)
        self.patch_radio.setEnabled(reason is None and not busy)
        self.rebuild_radio.setEnabled(not busy)
        self.patch_reason.setText(reason or "")
        self.patch_reason.setVisible(reason is not None)
        remade = reason is not None or self._rebuild_chosen
        (self.rebuild_radio if remade else self.patch_radio).setChecked(True)

    def _selected_rows(self) -> list[custom_places.Row]:
        keys = {str(item.data(Qt.ItemDataRole.UserRole)) for item in self.pending.selectedItems()}
        return [row for row in self._rows if row.key in keys]

    def _show_places(self, renamed: dict[str, str]) -> None:
        """The names of the places of the location picked in the list, ready to be changed."""
        found = self._atlas
        places = (
            []
            if found is None or self._pinned < 0
            else custom_places.places_of(found, self._pinned, self.controller.words(found).name)
        )
        by_kind = {place.kind: place for place in places}
        self._place_keys = [place.key for place in places]
        self.names_hint.setVisible(not places)
        for kind, edit in self.name_edits.items():
            place = by_kind.get(kind)
            edit.setEnabled(place is not None and not self.controller.busy)
            if place is None:
                edit.setText("")
                edit.setPlaceholderText("")
            elif not edit.hasFocus():
                edit.setText(renamed.get(place.key, place.name))

    # -- the player's actions ------------------------------------------------------------------

    def _search(self, query: str) -> None:
        self.found.clear()
        self._cells = []
        found = self._atlas
        if found is None:
            return
        for cell, written in custom_places.find_locations(
            found, query, self.controller.words(found).name, limit=RESULT_LIMIT
        ):
            self._cells.append(cell)
            self.found.addItem(written)

    def _picked_keys(self) -> list[str]:
        found = self._atlas
        if found is None:
            return []
        return [
            found.keys[self._cells[self.found.row(item)]] for item in self.found.selectedItems()
        ]

    def _picked(self) -> None:
        """The first picked location is the one whose places can be renamed."""
        rows = [self.found.row(item) for item in self.found.selectedItems()]
        self._pinned = self._cells[min(rows)] if rows else -1
        world = self.controller.selected_world()
        draft = None if world is None else self.controller.edit_draft(world)
        self._show_places({} if draft is None else draft.names)

    def _mark(self) -> None:
        keys = self._picked_keys()
        if keys:
            self._tell(self.controller.mark_locations(keys, str(self.material.currentData())))

    def _unmark(self) -> None:
        keys = self._picked_keys()
        if keys:
            self._tell(self.controller.mark_locations(keys, None))

    def _renamed(self, kind: str) -> None:
        found = self._atlas
        if found is None or self._pinned < 0:
            return
        places = {
            place.kind: place
            for place in custom_places.places_of(
                found, self._pinned, self.controller.words(found).name
            )
        }
        place = places.get(kind)
        edit = self.name_edits[kind]
        if place is None or edit.text().strip() == place.name:
            return
        self._tell(self.controller.rename_place(place.key, edit.text().strip() or None))

    def _back(self) -> None:
        for row in self._selected_rows() or self._rows[:1]:
            if row.kind == "mark":
                self._tell(self.controller.mark_locations([row.key], None))
            else:
                self._tell(self.controller.rename_place(row.key, None))

    def _discard(self) -> None:
        self.controller.discard_edits()
        self._tell(None)

    def _apply(self) -> None:
        self._tell(
            self.controller.apply_edits(
                keep_both=self.keep_both.isChecked(), rebuild=self.rebuild_radio.isChecked()
            )
        )

    def _tell(self, message: str | None) -> None:
        self.names_note.setText(message or "")
        self.names_note.setVisible(bool(message))


def _note(content: str = "", *, style: str = "") -> QLabel:
    """A line of explanation under a choice: wrapped, and indented to stand under its label."""
    label = QLabel(content)
    label.setWordWrap(True)
    label.setContentsMargins(22, 0, 0, 4)
    if style:
        label.setStyleSheet(style)
    return label
