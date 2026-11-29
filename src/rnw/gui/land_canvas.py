"""The land editor's canvas in the classic window: the area's backdrop, the drawing over it and the
pointer that draws, painted on the processor so that it also runs where the Tauri window cannot.

It owns what is shown (the camera, the layers shown under the drawing, the tool in use) and
nothing of what the generator says: the dialog gives it the drawing (``rnw.gui.land_layers``) and
the colours of the area and listens to what the drawing becomes.
"""

# Qt windows are built in helper methods; every widget exists once the constructor returns.
# pyright: reportUninitializedInstanceVariable=false
# NumPy stubs type array arithmetic and indexing as Any.
# pyright: reportAny=false

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, override

import numpy as np
from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QWidget

from rnw.gui.land_layers import EMPTY, GRIPS, Doc, Rect, drag_rect, frame_of
from rnw.gui.land_sheet import (
    DEFAULT_RULE,
    LAND,
    SHOWN,
    Rule,
)
from rnw.gui.text import text

if TYPE_CHECKING:
    from numpy.typing import NDArray
    from PySide6.QtGui import QMouseEvent, QPaintEvent, QResizeEvent, QWheelEvent

MIN_ZOOM: Final[float] = 0.1
MAX_ZOOM: Final[float] = 24.0
FIT_MARGIN: Final[int] = 24
# What the sheet is drawn on (the Tauri editor's colours): outside, the area's sea, the Americas,
# the island groups and the hatching of the coast margin where land is dropped.
OUTSIDE: Final[tuple[int, int, int]] = (20, 22, 27)
AREA: Final[tuple[int, int, int]] = (34, 62, 100)
AMERICAS: Final[tuple[int, int, int]] = (58, 100, 146)
ISLANDS: Final[tuple[int, int, int]] = (44, 96, 104)
HATCH: Final[tuple[int, int, int]] = (226, 96, 90)
VIEW_BACKGROUND: Final[tuple[int, int, int]] = (14, 15, 19)
TOOLS: Final[tuple[str, ...]] = (
    "brush",
    "eraser",
    "fill",
    "line",
    "rectangle",
    "ellipse",
    "move",
    "pan",
)
SHAPES: Final[frozenset[str]] = frozenset({"line", "rectangle", "ellipse"})
HOVER_RING: Final[frozenset[str]] = frozenset({"brush", "eraser", "line"})
# How far from a handle of the layer's frame (in screen pixels) the pointer takes hold of it, and
# how large the handles are drawn; the handles, the frame and what the pointer shows over them.
GRIP_REACH: Final[float] = 8.0
GRIP_SIZE: Final[float] = 9.0
FRAME: Final[tuple[int, int, int]] = (84, 160, 255)
GRIP_SHAPES: Final[dict[str, Qt.CursorShape]] = {
    "move": Qt.CursorShape.SizeAllCursor,
    "n": Qt.CursorShape.SizeVerCursor,
    "s": Qt.CursorShape.SizeVerCursor,
    "e": Qt.CursorShape.SizeHorCursor,
    "w": Qt.CursorShape.SizeHorCursor,
    "nw": Qt.CursorShape.SizeFDiagCursor,
    "se": Qt.CursorShape.SizeFDiagCursor,
    "ne": Qt.CursorShape.SizeBDiagCursor,
    "sw": Qt.CursorShape.SizeBDiagCursor,
}


@dataclass(frozen=True, slots=True)
class Classes:
    """The greys the generator's picture of the area says its classes with."""

    outside: int
    area: int
    islands: int
    americas: int


@dataclass(frozen=True, slots=True)
class Layers:
    """What of the area is shown under the drawing."""

    americas: bool = True
    islands: bool = True
    margin: bool = True


def clamp_zoom(scale: float) -> float:
    return max(MIN_ZOOM, min(MAX_ZOOM, scale))


def backdrop_rgba(
    greys: NDArray[np.uint8],
    margin: NDArray[np.uint8],
    classes: Classes,
    layers: Layers,
) -> NDArray[np.uint8]:
    """What the sheet is drawn on, from the greys of the generator's picture of the area."""
    rgba = np.empty((*greys.shape, 4), dtype=np.uint8)
    rgba[...] = (*OUTSIDE, 255)
    rgba[greys == classes.area, :3] = AREA
    rgba[greys == classes.americas, :3] = AMERICAS if layers.americas else AREA
    rgba[greys == classes.islands, :3] = ISLANDS if layers.islands else AREA
    if layers.margin:
        rows, columns = np.indices(greys.shape)
        hatched = (margin == 255) & (((rows + columns) % 6) < 2)  # noqa: PLR2004 - the hatch
        shown = rgba[hatched, :3].astype(np.float64) * 0.45 + np.array(HATCH) * 0.55
        rgba[hatched, :3] = np.round(shown).astype(np.uint8)
    return rgba


def _image(rgba: NDArray[np.uint8]) -> QImage:
    """A QImage over the array's own memory: the array must outlive it."""
    rows, columns = rgba.shape[:2]
    return QImage(rgba.data, columns, rows, columns * 4, QImage.Format.Format_RGBA8888)


class LandCanvas(QWidget):
    """The sheet on its area, zoomed and panned, drawn on with the tool chosen."""

    # A stroke or a placement ended and changed the drawing, the pointer moved over a pixel
    # (-1, -1 when it left), the right button took a kind, and the zoom changed. The layers were
    # touched (another was chosen, or one is being moved: its place is new), and the layer drawn on
    # is hidden, so nothing can be drawn.
    committed: Signal = Signal()
    hovered: Signal = Signal(int, int)
    picked: Signal = Signal(int)
    zoomed: Signal = Signal(float)
    layers_touched: Signal = Signal()
    blocked: Signal = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.doc: Doc | None = None
        self.tool: str = "brush"
        self.kind: int = LAND
        self.brush: int = 7
        self.rule: Rule = DEFAULT_RULE
        self.show_drawing: bool = True
        self.space_down: bool = False
        self.marks: list[tuple[int, int]] = []
        self._back: NDArray[np.uint8] | None = None
        self._back_image: QImage | None = None
        self._shown: NDArray[np.uint8] | None = None
        self._shown_image: QImage | None = None
        self.scale: float = 1.0
        self.offset: QPointF = QPointF(0, 0)
        self._hover: tuple[int, int] | None = None
        self._anchor: tuple[int, int] | None = None
        self._last: tuple[int, int] | None = None
        self._pan: tuple[QPointF, QPointF] | None = None
        # A layer held with the move tool: the grip, where it was taken (in sheet pixels) and the
        # frame it had then.
        self._holding: tuple[str, tuple[float, float], Rect] | None = None
        self._grip_over: str | None = None
        self._auto_fit: bool = True
        self.setMouseTracking(True)
        self.setMinimumSize(320, 240)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)

    # -- what is shown -------------------------------------------------------------------------

    def set_doc(self, doc: Doc, back: NDArray[np.uint8]) -> None:
        """Show the drawing ``doc`` over the backdrop ``back`` (RGBA), the whole of it in view."""
        self.doc = doc
        self.set_backdrop(back)
        self._shown = np.ascontiguousarray(SHOWN[doc.kinds])
        self._shown_image = _image(self._shown)
        _ = doc.take_dirty()
        self.marks = []
        self._holding = self._grip_over = None
        self.fit()

    def set_backdrop(self, back: NDArray[np.uint8]) -> None:
        self._back = np.ascontiguousarray(back)
        self._back_image = _image(self._back)
        self.update()

    def clear(self) -> None:
        """Let go of the drawing and its pictures."""
        self.doc = None
        self._holding = self._grip_over = None
        self._back = self._back_image = self._shown = self._shown_image = None
        self.marks = []
        self.update()

    def refresh(self) -> None:
        """Bring the drawing's picture up to what the drawing has become, and paint."""
        doc = self.doc
        if doc is None or self._shown is None:
            return
        box = doc.take_dirty()
        if box is not None:
            part = doc.kinds[box.y0 : box.y1 + 1, box.x0 : box.x1 + 1]
            self._shown[box.y0 : box.y1 + 1, box.x0 : box.x1 + 1] = SHOWN[part]
        self.update()

    def repaint_all(self) -> None:
        """The whole sheet changed (the layers were changed, or another drawing was put in)."""
        doc = self.doc
        if doc is None or self._shown is None:
            return
        _ = doc.take_dirty()
        self._shown[...] = SHOWN[doc.kinds]
        self.update()

    # -- the camera ----------------------------------------------------------------------------

    def fit(self) -> None:
        """The sheet at the largest scale that fits the widget with a margin, centred."""
        doc = self.doc
        if doc is None:
            return
        scale = clamp_zoom(
            min(
                (self.width() - FIT_MARGIN * 2) / doc.width,
                (self.height() - FIT_MARGIN * 2) / doc.height,
            )
        )
        self.scale = scale
        self.offset = QPointF(
            (self.width() - doc.width * scale) / 2, (self.height() - doc.height * scale) / 2
        )
        self._auto_fit = True
        self.zoomed.emit(self.scale)
        self.update()

    def zoom(self, factor: float, at: QPointF | None = None) -> None:
        """Zoom by ``factor`` with the point under ``at`` (the middle by default) staying put."""
        point = QPointF(self.width() / 2, self.height() / 2) if at is None else at
        scale = clamp_zoom(self.scale * factor)
        sheet_x = (point.x() - self.offset.x()) / self.scale
        sheet_y = (point.y() - self.offset.y()) / self.scale
        self.scale = scale
        self.offset = QPointF(point.x() - sheet_x * scale, point.y() - sheet_y * scale)
        self._auto_fit = False
        self.zoomed.emit(self.scale)
        self.update()

    def actual_size(self) -> None:
        self.zoom(1 / self.scale)

    def _sheet_point(self, point: QPointF) -> tuple[int, int]:
        return (
            math.floor((point.x() - self.offset.x()) / self.scale),
            math.floor((point.y() - self.offset.y()) / self.scale),
        )

    # -- painting ------------------------------------------------------------------------------

    @override
    def paintEvent(self, event: QPaintEvent) -> None:
        del event
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(*VIEW_BACKGROUND))
        doc = self.doc
        if doc is None or self._back_image is None:
            _ = painter.end()
            return
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, self.scale < 1)
        painter.translate(self.offset)
        painter.scale(self.scale, self.scale)
        painter.drawImage(0, 0, self._back_image)
        if self.show_drawing and self._shown_image is not None:
            painter.drawImage(0, 0, self._shown_image)
        if self.marks:
            pen = QPen(QColor(*HATCH))
            pen.setWidthF(3)
            pen.setCosmetic(False)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            for x, y in self.marks:
                painter.drawEllipse(QPointF(x + 0.5, y + 0.5), 12.0, 12.0)
        if (
            self._hover is not None
            and self._ring()
            and self._pan is None
            and not self.space_down
            and self._holding is None
        ):
            ring = QPen(QColor(255, 255, 255, 200))
            ring.setWidthF(1 / self.scale)
            painter.setPen(ring)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            x, y = self._hover
            half = (self.brush - 1) / 2
            painter.drawEllipse(QRectF(x - half, y - half, self.brush, self.brush))
        painter.resetTransform()
        if self.tool == "move" and self._pan is None:
            self._paint_frame(painter, doc)
        if doc.empty:
            painter.setPen(QColor(200, 205, 215))
            _ = painter.drawText(
                self.rect().adjusted(24, 24, -24, -24),
                int(Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap),
                text("editor.hint"),
            )
        _ = painter.end()

    def _ring(self) -> bool:
        return self.tool in HOVER_RING

    def _frame_box(self, doc: Doc) -> QRectF | None:
        """What is on the layer drawn on, as a rectangle of the widget; None when it holds nothing
        or is hidden."""
        layer = doc.active
        frame = frame_of(layer) if layer.visible else None
        if frame is None:
            return None
        return QRectF(
            self.offset.x() + frame.left * self.scale,
            self.offset.y() + frame.top * self.scale,
            frame.width * self.scale,
            frame.height * self.scale,
        )

    @staticmethod
    def _grip_point(box: QRectF, grip: str) -> QPointF:
        x = box.left() if "w" in grip else box.right() if "e" in grip else box.center().x()
        y = box.top() if "n" in grip else box.bottom() if "s" in grip else box.center().y()
        return QPointF(x, y)

    def _paint_frame(self, painter: QPainter, doc: Doc) -> None:
        """The frame of the layer drawn on, dashed, with a handle at each corner and side."""
        box = self._frame_box(doc)
        if box is None:
            return
        pen = QPen(QColor(*FRAME))
        pen.setStyle(Qt.PenStyle.DashLine)
        pen.setWidthF(1.5)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(box)
        painter.setPen(QPen(QColor(*FRAME), 1.5))
        painter.setBrush(QColor(255, 255, 255))
        half = GRIP_SIZE / 2
        for grip in GRIPS:
            point = self._grip_point(box, grip)
            painter.drawRect(QRectF(point.x() - half, point.y() - half, GRIP_SIZE, GRIP_SIZE))

    def _grip_at(self, doc: Doc, point: QPointF) -> str | None:
        """What of the layer drawn on lies under a point of the widget: one of its handles, the
        layer itself (inside its frame), or nothing."""
        box = self._frame_box(doc)
        if box is None:
            return None
        # The corners first: on a small layer they lie close to the handles of the sides.
        for grip in ("nw", "ne", "se", "sw", "n", "e", "s", "w"):
            at = self._grip_point(box, grip)
            if abs(point.x() - at.x()) <= GRIP_REACH and abs(point.y() - at.y()) <= GRIP_REACH:
                return grip
        return "move" if box.contains(point) else None

    @override
    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        # Until the player has moved the view, it keeps the whole sheet in sight as the widget
        # takes its size.
        if self._auto_fit:
            self.fit()

    # -- the pointer ---------------------------------------------------------------------------

    @property
    def painting(self) -> int:
        """What the pointer paints: the eraser makes the layer's pixels nothing (what is below
        shows), the sea kind covers what is below."""
        return EMPTY if self.tool == "eraser" else self.kind

    def _cursor(self) -> Qt.CursorShape:
        if self.space_down or self.tool == "pan":
            return Qt.CursorShape.ClosedHandCursor if self._pan else Qt.CursorShape.OpenHandCursor
        if self.tool == "move":
            held = self._holding[0] if self._holding else self._grip_over
            return GRIP_SHAPES.get(held or "", Qt.CursorShape.ArrowCursor)
        return Qt.CursorShape.CrossCursor

    def update_cursor(self) -> None:
        self.setCursor(self._cursor())

    @override
    def wheelEvent(self, event: QWheelEvent) -> None:
        if self.doc is None:
            return
        self.zoom(math.exp(event.angleDelta().y() * 0.0018), event.position())
        event.accept()

    def _sheet_position(self, point: QPointF) -> tuple[float, float]:
        """Where a point of the widget lies on the sheet, in sheet pixels (not rounded)."""
        return (
            (point.x() - self.offset.x()) / self.scale,
            (point.y() - self.offset.y()) / self.scale,
        )

    def _hold(self, doc: Doc, event: QMouseEvent) -> None:
        """Take hold of what is on a layer with the move tool: a handle or the inside of the frame
        of the one drawn on, else the layer that shows under the pointer (which then becomes the
        one drawn on)."""
        position = event.position()
        x, y = self._sheet_position(position)
        grip = self._grip_at(doc, position)
        control = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
        if grip is None or (grip == "move" and control):
            hit = doc.layer_at(math.floor(x), math.floor(y))
            if hit is None:
                return
            if hit.id != doc.active_id:
                _ = doc.select(hit.id)
                self.layers_touched.emit()
            grip = "move"
        if not doc.begin_place(doc.active_id):
            return
        held = frame_of(doc.active)
        if held is None:
            doc.cancel_place()
            return
        self._holding = (grip, (x, y), held)
        self.update_cursor()

    def _keep_holding(self, doc: Doc, event: QMouseEvent) -> None:
        if self._holding is None:
            return
        grip, (from_x, from_y), held = self._holding
        x, y = self._sheet_position(event.position())
        free = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        _ = doc.place(drag_rect(held, grip, x - from_x, y - from_y, free=free))
        self.refresh()
        self.layers_touched.emit()

    def _let_go(self, doc: Doc) -> None:
        if self._holding is None:
            return
        self._holding = None
        changed = doc.end_place()
        self.refresh()
        self.update_cursor()
        self.layers_touched.emit()
        if changed:
            self.committed.emit()

    @override
    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: PLR0911 - one outcome per button and tool
        doc = self.doc
        if doc is None:
            return
        button = event.button()
        point = self._sheet_point(event.position())
        if button == Qt.MouseButton.MiddleButton or (
            button == Qt.MouseButton.LeftButton and (self.tool == "pan" or self.space_down)
        ):
            self._pan = (event.position(), QPointF(self.offset))
            self.update_cursor()
            return
        if button == Qt.MouseButton.RightButton:
            # The right button takes the kind under the pointer, as a pipette.
            self.picked.emit(doc.get(*point))
            return
        if button != Qt.MouseButton.LeftButton or doc.placing:
            return
        if self.tool == "move":
            self._hold(doc, event)
            self.update()
            return
        if not doc.begin():
            self.blocked.emit()
            return
        if self.tool in {"brush", "eraser"}:
            doc.stamp(*point, self.brush, self.painting, self.rule)
            self._last = point
        elif self.tool == "fill":
            _ = doc.fill(*point, self.painting, self.rule)
            self._finish()
            return
        else:
            self._anchor = point
            self._shape(point, point)
        self.refresh()

    @override
    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        doc = self.doc
        if doc is None:
            return
        point = self._sheet_point(event.position())
        self._hover = point
        self.hovered.emit(*point)
        if self._pan is not None:
            start, offset = self._pan
            self.offset = QPointF(
                offset.x() + event.position().x() - start.x(),
                offset.y() + event.position().y() - start.y(),
            )
            self._auto_fit = False
            self.update()
            return
        if self._holding is not None:
            self._keep_holding(doc, event)
            return
        if self.tool == "move":
            over = self._grip_at(doc, event.position())
            if over != self._grip_over:
                self._grip_over = over
                self.update_cursor()
            return
        if not doc.drawing:
            if self._ring():
                self.update()
            return
        if self._last is not None and self.tool in {"brush", "eraser"}:
            doc.stroke(*self._last, *point, self.brush, self.painting, self.rule)
            self._last = point
        elif self._anchor is not None:
            doc.restore()
            self._shape(self._anchor, point)
        self.refresh()

    @override
    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        del event
        self._pan = None
        self.update_cursor()
        doc = self.doc
        if doc is None:
            return
        if self._holding is not None:
            self._let_go(doc)
            self.update()
        elif doc.drawing:
            self._finish()

    @override
    def leaveEvent(self, event: QEvent) -> None:
        del event
        self._hover = None
        self.hovered.emit(-1, -1)
        self.update()

    def _shape(self, start: tuple[int, int], end: tuple[int, int]) -> None:
        doc = self.doc
        if doc is None:
            return
        drawn = {"line": doc.stroke, "rectangle": doc.rectangle, "ellipse": doc.ellipse}
        make = drawn.get(self.tool)
        if make is not None:
            make(*start, *end, self.brush, self.painting, self.rule)

    def _finish(self) -> None:
        doc = self.doc
        self._anchor = self._last = None
        if doc is None:
            return
        changed = doc.commit()
        self.refresh()
        if changed:
            self.committed.emit()
