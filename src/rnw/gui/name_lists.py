"""The classic window's names group: the player's own names for the places of a new world, one list
for each kind (``rnw.customs``), and the marks and renames the page carries from a world opened for
a new one. The Tauri window shows the same in its World tab (``NamesSection.svelte``).

A list is taken when its box loses focus, so the text is never rewritten while it is typed; a list
with a name the generator cannot write is not taken and the reason stands under it.
"""

# Qt stubs type signals and widgets loosely.
# pyright: reportAny=false, reportUninitializedInstanceVariable=false

from __future__ import annotations

from typing import TYPE_CHECKING, Final, override

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
)

from rnw import customs
from rnw.gui.text import text

if TYPE_CHECKING:
    from PySide6.QtGui import QFocusEvent
    from PySide6.QtWidgets import QWidget

    from rnw.gui.controller import Controller

RED: Final[str] = "color: #b00020;"


class _ListEdit(QPlainTextEdit):
    """A box for one list that says when the player has left it."""

    left: Signal = Signal()

    @override
    def focusOutEvent(self, event: QFocusEvent) -> None:
        super().focusOutEvent(event)
        self.left.emit()


class NameListsBox(QGroupBox):
    """Four boxes of names, the names' rules, and what the page carries from an opened world."""

    def __init__(self, controller: Controller, parent: QWidget | None = None) -> None:
        super().__init__(text("customs.title"), parent)
        self.controller: Controller = controller
        layout = QVBoxLayout(self)
        self.intro: QLabel = QLabel(text("names.intro"))
        self.intro.setWordWrap(True)
        layout.addWidget(self.intro)
        self.tabs: QTabWidget = QTabWidget()
        self.edits: dict[str, _ListEdit] = {}
        for kind in customs.NAME_KINDS:
            edit = _ListEdit()
            edit.setPlaceholderText(text("names.placeholder"))
            edit.setToolTip(text("names.rules", limit=customs.MAX_NAME_LENGTH))
            edit.setMinimumHeight(90)
            self.edits[kind] = edit
            _ = self.tabs.addTab(edit, text(f"names.kind.{kind}"))
            _ = edit.left.connect(lambda kind=kind: self._take(kind))
        layout.addWidget(self.tabs)
        self.note: QLabel = QLabel()
        self.note.setWordWrap(True)
        self.note.setStyleSheet(RED)
        self.note.setVisible(False)
        layout.addWidget(self.note)
        row = QHBoxLayout()
        self.import_button: QPushButton = QPushButton(text("names.import"))
        self.import_button.setToolTip(text("names.import_tip"))
        self.clear_button: QPushButton = QPushButton(text("names.clear"))
        row.addWidget(self.import_button)
        row.addWidget(self.clear_button)
        row.addStretch(1)
        layout.addLayout(row)
        self.rules: QLabel = QLabel(text("names.rules", limit=customs.MAX_NAME_LENGTH))
        self.rules.setWordWrap(True)
        layout.addWidget(self.rules)
        self.carried: QLabel = QLabel()
        self.carried.setWordWrap(True)
        layout.addWidget(self.carried)
        self.drop_button: QPushButton = QPushButton(text("customs.drop"))
        layout.addWidget(self.drop_button)
        self.problem: QLabel = QLabel()
        self.problem.setWordWrap(True)
        layout.addWidget(self.problem)
        _ = self.import_button.clicked.connect(self._import)
        _ = self.clear_button.clicked.connect(self._clear)
        _ = self.drop_button.clicked.connect(self._drop)

    # -- what the player does ------------------------------------------------------------------

    def _kind(self) -> str:
        return customs.NAME_KINDS[self.tabs.currentIndex()]

    def _take(self, kind: str) -> None:
        problem = self.controller.set_name_list(kind, self.edits[kind].toPlainText())
        self.note.setText(problem or "")
        self.note.setVisible(bool(problem))

    def _import(self) -> None:
        chosen, _ = QFileDialog.getOpenFileName(self, text("names.import"), "", "Text (*.txt)")
        if not chosen:
            return
        try:
            with open(chosen, encoding="utf-8-sig") as handle:  # noqa: PTH123 - a path from a dialog
                added = handle.read()
        except (OSError, UnicodeDecodeError) as error:
            self.note.setText(str(error))
            self.note.setVisible(True)
            return
        kind = self._kind()
        held = self.edits[kind].toPlainText()
        self.edits[kind].setPlainText(f"{held}\n{added}" if held.strip() else added)
        self._take(kind)

    def _clear(self) -> None:
        for edit in self.edits.values():
            edit.clear()
        self.note.setVisible(False)
        self.controller.clear_name_lists()

    def _drop(self) -> None:
        self.controller.clear_edits()

    # -- following the controller --------------------------------------------------------------

    def refresh(self, *, busy: bool) -> None:
        """Show the held lists (a box being typed in keeps its text), what the page carries and why
        the names cannot be used, if they cannot."""
        controller = self.controller
        problem = controller.customs_problem()
        self.problem.setText(problem or "")
        self.problem.setVisible(problem is not None)
        usable = problem is None
        for widget in (self.intro, self.tabs, self.rules, self.import_button, self.clear_button):
            widget.setVisible(usable)
        for index, kind in enumerate(customs.NAME_KINDS):
            held = controller.name_lists.of(kind)
            edit = self.edits[kind]
            if not edit.hasFocus() and edit.toPlainText().split() != "\n".join(held).split():
                edit.setPlainText("\n".join(held))
            edit.setEnabled(not busy)
            label = text(f"names.kind.{kind}")
            self.tabs.setTabText(index, f"{label} ({len(held)})" if held else label)
        self.clear_button.setEnabled(bool(controller.name_lists) and not busy)
        marks, renames = len(controller.edits.materials), len(controller.edits.names)
        carrying = marks + renames > 0
        self.carried.setVisible(carrying)
        self.drop_button.setVisible(carrying)
        self.drop_button.setEnabled(not busy)
        if carrying:
            self.carried.setText(
                text("customs.left_out")
                if controller.edits_left_out()
                else text("customs.carried", marks=marks, renames=renames)
            )
