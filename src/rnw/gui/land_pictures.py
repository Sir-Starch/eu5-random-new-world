"""What the classic window's land editor draws with besides the canvas: the generator's report
told in sentences, the small pictures of the tools, the layers and the ready lands, and the draft
of each continent kept in the data folder."""

# NumPy stubs type array arithmetic and indexing as Any.
# pyright: reportAny=false

from __future__ import annotations

import io
import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, cast

import numpy as np
from PIL import Image
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPen, QPixmap, QPolygonF

from rnw import landmask
from rnw.gui import studio
from rnw.gui.land_canvas import AREA, HATCH, OUTSIDE
from rnw.gui.land_layers import EMPTY, Doc, Layer, LayerInit, sample, without_sea
from rnw.gui.land_sheet import SEA, SHOWN
from rnw.gui.text import text
from rnw.landmask import LandMaskError

if TYPE_CHECKING:
    from pathlib import Path

    from numpy.typing import NDArray

THUMB_EVERY: Final[int] = 4

# -- what the generator says about a picture ------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Line:
    """One sentence of the generator's report: how bad it is, its string and its values."""

    level: str  # "ok", "warn" or "error"
    key: str
    values: dict[str, str]

    def says(self) -> str:
        return text(self.key, **self.values)


def _shown(number: float) -> str:
    return f"{number:g}"


def say_report(report: dict[str, object]) -> list[Line]:
    """The sentences a report is told in, the worst first; the picture can be made into a world
    when none of them is an error (the Tauri editor's ``sayReport``)."""
    land = cast("int", report["land"])
    kept = cast("int", report["kept"])
    refusal = cast("str", report["refusal"])
    share = f"{land / 10:.1f}"
    lines: list[Line] = []
    if refusal == "share":
        low, high = cast("int", report["low"]) / 10, cast("int", report["high"]) / 10
        lines.append(
            Line(
                "error",
                "editor.check.share",
                {"share": share, "low": _shown(low), "high": _shown(high)},
            )
        )
    if refusal == "outside":
        lines.append(Line("error", "editor.check.outside_all", {"kept": str(kept)}))
    if refusal == "lake_open":
        count = len(cast("list[object]", report["open_lakes"]))
        lines.append(Line("error", "editor.check.lake_open", {"count": str(count)}))
    waste = cast("int", report.get("waste_share", 0))
    if refusal == "wastelands":
        high = cast("int", report["waste_high"]) / 10
        lines.append(
            Line(
                "error",
                "editor.check.wastelands",
                {"share": f"{waste / 10:.1f}", "high": _shown(high)},
            )
        )
    if not refusal and kept < 100:  # noqa: PLR2004 - a percentage
        lines.append(Line("warn", "editor.check.dropped", {"dropped": str(100 - kept)}))
    specks = cast("int", report["specks"])
    if specks:
        lines.append(Line("warn", "editor.check.specks", {"count": str(specks)}))
    islands = cast("int", report["islands"])
    if islands:
        lines.append(Line("warn", "editor.check.islands", {"count": str(islands)}))
    walled = cast("int", report.get("walled", 0))
    if walled:
        lines.append(Line("warn", "editor.check.walled", {"share": _shown(walled / 10)}))
    if not refusal:
        lines.append(Line("ok", "editor.check.land", {"share": share}))
    if not refusal and cast("int", report.get("wastelands", 0)):
        lines.append(Line("ok", "editor.check.wasteland_share", {"share": f"{waste / 10:.1f}"}))
    return lines


# -- pictures ---------------------------------------------------------------------------------


def grey(url: str) -> NDArray[np.uint8]:
    """The greys of a picture the generator sent (the area's classes, or its coast margin)."""
    return np.asarray(Image.open(io.BytesIO(studio.png_of(url))).convert("L"), dtype=np.uint8)


def thumbnail(kinds: NDArray[np.uint8], inside: NDArray[np.bool_]) -> QPixmap:
    """A small picture of a drawing on the area's sea, every ``THUMB_EVERY``th pixel."""
    part = np.ascontiguousarray(kinds[::THUMB_EVERY, ::THUMB_EVERY])
    outside = ~inside[::THUMB_EVERY, ::THUMB_EVERY]
    base = np.where(outside[..., np.newaxis], np.array(OUTSIDE), np.array(AREA))
    shown = SHOWN[part].astype(np.float64)
    alpha = shown[..., 3:4] / 255
    rgb = np.ascontiguousarray(
        np.round(base * (1 - alpha) + shown[..., :3] * alpha).astype(np.uint8)
    )
    rows, columns = rgb.shape[:2]
    image = QImage(rgb.data, columns, rows, columns * 3, QImage.Format.Format_RGB888)
    return QPixmap.fromImage(image.copy())


LAYER_THUMB_WIDTH: Final[int] = 44
# The two greys of the checkerboard that shows where a layer is nothing.
CHECKER: Final[tuple[int, int]] = (44, 54)


def layer_thumbnail(layer: Layer, sheet_width: int, sheet_height: int) -> QPixmap:
    """A small picture of where a layer lies on the sheet and what is on it (its sea shows as the
    area's sea, what is nothing as a checkerboard)."""
    width = LAYER_THUMB_WIDTH
    height = max(1, round(width * sheet_height / sheet_width))
    xs = ((np.arange(width) + 0.5) * sheet_width / width).astype(np.intp)
    ys = ((np.arange(height) + 0.5) * sheet_height / height).astype(np.intp)
    kinds = sample(layer, xs, ys)
    rows, columns = np.indices((height, width))
    grey = np.where(((columns // 2 + rows // 2) & 1) == 1, CHECKER[1], CHECKER[0]).astype(np.uint8)
    rgb = np.stack([grey, grey, grey + 2], axis=-1)
    drawn = kinds != EMPTY
    rgb[drawn] = SHOWN[kinds[drawn], :3]
    rgb[kinds == SEA] = AREA
    rgb = np.ascontiguousarray(rgb)
    image = QImage(rgb.data, width, height, width * 3, QImage.Format.Format_RGB888)
    return QPixmap.fromImage(image.copy())


def swatch(kind: int, size: int = 14) -> QIcon:
    pixmap = QPixmap(size, size)
    if kind == SEA:
        pixmap.fill(QColor(*AREA))
    else:
        red, green, blue, _alpha = (int(value) for value in SHOWN[kind])
        pixmap.fill(QColor(red, green, blue))
    return QIcon(pixmap)


def layer_icon(colour: tuple[int, int, int], *, hatched: bool = False) -> QIcon:
    pixmap = QPixmap(16, 16)
    pixmap.fill(QColor(*colour))
    if hatched:
        painter = QPainter(pixmap)
        painter.setPen(QPen(QColor(*HATCH), 2))
        for offset in range(-16, 16, 6):
            painter.drawLine(offset, 16, offset + 16, 0)
        _ = painter.end()
    return QIcon(pixmap)


def tool_icon(name: str, colour: QColor) -> QIcon:
    """A small drawing of a tool, in the colour of the window's text."""
    pixmap = QPixmap(22, 22)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(colour, 2)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    match name:
        case "brush":
            wide = QPen(colour, 5)
            wide.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(wide)
            painter.drawLine(QPointF(6, 16), QPointF(16, 6))
        case "eraser":
            painter.translate(11, 11)
            painter.rotate(-40)
            painter.drawRect(QRectF(-8, -4, 16, 8))
            painter.drawLine(QPointF(-2, -4), QPointF(-2, 4))
        case "fill":
            painter.drawPolygon(
                QPolygonF([QPointF(4, 11), QPointF(11, 4), QPointF(17, 10), QPointF(10, 17)])
            )
            painter.drawLine(QPointF(17, 14), QPointF(17, 17))
            painter.setBrush(colour)
            painter.drawEllipse(QPointF(17, 18), 1.5, 1.5)
        case "line":
            painter.drawLine(QPointF(4, 18), QPointF(18, 4))
            painter.setBrush(colour)
            painter.drawEllipse(QPointF(4, 18), 1.6, 1.6)
            painter.drawEllipse(QPointF(18, 4), 1.6, 1.6)
        case "rectangle":
            painter.drawRect(QRectF(4, 5, 14, 12))
        case "ellipse":
            painter.drawEllipse(QRectF(3, 5, 16, 12))
        case "move":  # a layer's frame with its handles
            painter.drawRect(QRectF(5, 5, 12, 12))
            painter.setBrush(colour)
            for x, y in ((5, 5), (17, 5), (5, 17), (17, 17), (11, 5), (11, 17), (5, 11), (17, 11)):
                painter.drawRect(QRectF(x - 1.5, y - 1.5, 3, 3))
        case _:  # the hand: a cross of four arrows
            painter.drawLine(QPointF(11, 3), QPointF(11, 19))
            painter.drawLine(QPointF(3, 11), QPointF(19, 11))
            for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
                tip = QPointF(11 + dx * 8, 11 + dy * 8)
                painter.drawLine(tip, QPointF(tip.x() - dx * 3 - dy * 3, tip.y() - dy * 3 - dx * 3))
                painter.drawLine(tip, QPointF(tip.x() - dx * 3 + dy * 3, tip.y() - dy * 3 + dx * 3))
    _ = painter.end()
    return QIcon(pixmap)


def stack_icon(name: str, colour: QColor) -> QIcon:
    """A small drawing of a button of the layers' list, in the colour of the window's text."""
    pixmap = QPixmap(22, 22)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(colour, 2)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    match name:
        case "add":
            painter.drawLine(QPointF(11, 5), QPointF(11, 17))
            painter.drawLine(QPointF(5, 11), QPointF(17, 11))
        case "duplicate":
            painter.drawRect(QRectF(4, 7, 10, 10))
            painter.drawRect(QRectF(8, 4, 10, 10))
        case "merge":
            painter.drawRect(QRectF(5, 4, 12, 5))
            painter.drawRect(QRectF(5, 13, 12, 5))
            painter.drawLine(QPointF(11, 9.5), QPointF(11, 12.5))
        case "up":
            painter.drawPolyline(QPolygonF([QPointF(5, 14), QPointF(11, 8), QPointF(17, 14)]))
        case "down":
            painter.drawPolyline(QPolygonF([QPointF(5, 8), QPointF(11, 14), QPointF(17, 8)]))
        case _:  # delete
            painter.drawLine(QPointF(6, 6), QPointF(16, 16))
            painter.drawLine(QPointF(16, 6), QPointF(6, 16))
    _ = painter.end()
    return QIcon(pixmap)


# -- drafts -----------------------------------------------------------------------------------


class Drafts:
    """What was drawn and not used, the layers of each continent, kept in the data folder so that
    closing the editor (or the generator) loses nothing. A draft is a compressed archive of the
    layers' pictures and a line of JSON that says where each lies; the flat PNG that older
    versions kept is still read."""

    def __init__(self, folder: Path) -> None:
        self.folder: Path = folder

    def _path(self, continent: str) -> Path:
        return self.folder / f"land-draft-{continent}.npz"

    def _flat(self, continent: str) -> Path:
        return self.folder / f"land-draft-{continent}.png"

    def load(self, continent: str, shape: tuple[int, int], name: str = "") -> Doc | None:
        """The draft of ``continent`` as a drawing, when it is for a sheet of this shape (rows,
        columns); else None. ``name`` is what the layer of an older, flat draft is called."""
        height, width = shape
        try:
            return self._load_layers(continent, width, height)
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError):
            pass
        try:
            kinds = landmask.decode_kinds(self._flat(continent).read_bytes())
        except (OSError, LandMaskError):
            return None
        if kinds.shape != shape:
            return None
        return Doc.of(width, height, [LayerInit(without_sea(kinds), 0, 0, width, height, name)])

    def _load_layers(self, continent: str, width: int, height: int) -> Doc | None:
        with np.load(self._path(continent), allow_pickle=False) as kept:
            meta = cast("dict[str, object]", json.loads(str(kept["meta"])))
            if meta["width"] != width or meta["height"] != height:
                return None
            inits: list[LayerInit] = []
            for number, one in enumerate(cast("list[dict[str, object]]", meta["layers"])):
                pixels = np.asarray(kept[f"layer{number}"], dtype=np.uint8)
                if pixels.ndim != 2:  # noqa: PLR2004 - rows by columns
                    return None
                inits.append(
                    LayerInit(
                        pixels,
                        cast("int", one["left"]),
                        cast("int", one["top"]),
                        cast("int", one["width"]),
                        cast("int", one["height"]),
                        cast("str", one["name"]),
                        visible=bool(one["visible"]),
                    )
                )
            if not inits:
                return None
            return Doc.of(width, height, inits, cast("int", meta["active"]))

    def save(self, continent: str, doc: Doc) -> None:
        meta = {
            "v": 2,
            "width": doc.width,
            "height": doc.height,
            "active": doc.index_of(doc.active_id),
            "layers": [
                {
                    "name": layer.name,
                    "visible": layer.visible,
                    "left": layer.left,
                    "top": layer.top,
                    "width": layer.width,
                    "height": layer.height,
                }
                for layer in doc.layers
            ],
        }
        pictures = {f"layer{number}": layer.pixels for number, layer in enumerate(doc.layers)}
        kept = self._path(continent)
        scratch = kept.with_suffix(".tmp")
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            with scratch.open("wb") as handle:
                np.savez_compressed(
                    handle,
                    meta=np.array(json.dumps(meta)),
                    **pictures,  # pyright: ignore[reportArgumentType] - numpy's stub reads these as flags
                )
            _ = scratch.replace(kept)
        except OSError:
            pass  # A draft is a convenience.
