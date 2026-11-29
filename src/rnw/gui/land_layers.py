"""The land editor's document in the classic window: layers of kinds on a sheet.

This is the twin of ``desktop/src/lib/layers.ts`` and does the same things the same way. A layer
is its own picture (kinds, or ``EMPTY`` where it shows what lies below) with a rectangle on the
sheet. Moving a layer changes the rectangle only, and so does resizing it (the picture is read
nearest-pixel at the rectangle's size), so nothing is lost by either: what a layer holds outside
the sheet comes back when it is dragged back. What the generator gets is the flattened sheet, the
visible layers from the lowest up with the sea beneath them all. Nothing here touches Qt, so the
layers and their tools are tested without a window.
"""

# NumPy stubs type array arithmetic, indexing and boolean masks as Any.
# pyright: reportAny=false

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final

import numpy as np

from rnw.gui.land_sheet import DEFAULT_RULE, GROUND, TERRAIN, Box, Rule, disc
from rnw.landmask import KINDS, SEA
from rnw.topology import label_components

if TYPE_CHECKING:
    from collections.abc import Callable

    from numpy.typing import NDArray

__all__ = [
    "EMPTY",
    "MAX_LAYERS",
    "MAX_LAYER_PIXELS",
    "MAX_OFFSET",
    "MAX_UNDO",
    "MAX_UNDO_PIXELS",
    "Doc",
    "Layer",
    "LayerInit",
    "Rect",
    "clamp_rect",
    "content_box",
    "drag_rect",
    "fit_rect",
    "frame_of",
    "original_frame",
    "read_at",
    "sample",
    "without_sea",
]

# A pixel of a layer that is nothing: what is below it shows. (The sea is a kind, and covers.)
EMPTY: Final[int] = 255
# How many changes can be undone, and how many changed pixels the undo keeps in all.
MAX_UNDO: Final[int] = 80
MAX_UNDO_PIXELS: Final[int] = 24_000_000
# The most layers a drawing holds, the most pixels a layer may take on the sheet (a resize stops
# there) and how far from the sheet a layer may be dragged.
MAX_LAYERS: Final[int] = 64
MAX_LAYER_PIXELS: Final[int] = 16_000_000
MAX_OFFSET: Final[int] = 60_000
# A box with no pixel in it: nothing to flatten again.
NOTHING: Final[Box] = Box(0, 0, -1, -1)


def _round(value: float) -> int:
    """Round half up, as the Tauri editor's ``Math.round`` does (Python's ``round`` goes to even
    and would put a layer a pixel elsewhere in the two windows)."""
    return math.floor(value + 0.5)


@dataclass(frozen=True, slots=True)
class Rect:
    """A rectangle of the sheet: where a layer lies, or the frame of what is on it."""

    left: int
    top: int
    width: int
    height: int

    @property
    def box(self) -> Box:
        return Box(self.left, self.top, self.left + self.width - 1, self.top + self.height - 1)


@dataclass(slots=True)
class Layer:
    """One layer: its picture (``pixels``, rows by columns), its place and size on the sheet and
    whether it is seen. ``rev`` changes with every change of its look."""

    id: int
    name: str
    visible: bool
    pixels: NDArray[np.uint8]
    left: int
    top: int
    width: int
    height: int
    rev: int
    content: tuple[int, Box | None] | None = None

    @property
    def bw(self) -> int:
        return int(self.pixels.shape[1])

    @property
    def bh(self) -> int:
        return int(self.pixels.shape[0])

    @property
    def stretched(self) -> bool:
        return self.width != self.bw or self.height != self.bh

    @property
    def rect(self) -> Rect:
        return Rect(self.left, self.top, self.width, self.height)


@dataclass(frozen=True, slots=True)
class LayerInit:
    """What a layer is made of when it is put in a drawing."""

    pixels: NDArray[np.uint8]
    left: int
    top: int
    width: int
    height: int
    name: str = ""
    visible: bool = True


@dataclass(slots=True)
class _Entry:
    undo: Callable[[], None]
    redo: Callable[[], None]
    # What it keeps, in pixels, for the undo's limit.
    cost: int


@dataclass(slots=True)
class _Snapshot:
    layers: list[Layer]
    active_id: int


@dataclass(slots=True)
class _Moving:
    id: int
    before: _Snapshot
    rect: Rect
    frame: Rect


def read_at(layer: Layer, x: int, y: int) -> int:
    """The pixel of the layer's picture that the sheet pixel (x, y) shows: nearest, as the
    generator lays a picture of another size on the sheet (``rnw.landeditor.to_editor``)."""
    dx, dy = x - layer.left, y - layer.top
    if dx < 0 or dy < 0 or dx >= layer.width or dy >= layer.height:
        return EMPTY
    bx = dx if layer.width == layer.bw else dx * layer.bw // layer.width
    by = dy if layer.height == layer.bh else dy * layer.bh // layer.height
    return int(layer.pixels[by, bx])


def clamp_rect(left: float, top: float, width: float, height: float) -> Rect:
    """A rectangle that keeps the layer's picture at least a pixel and the layer on the sheet's
    side of the world."""
    wide = max(1, _round(width))
    high = max(1, _round(height))
    if wide * high > MAX_LAYER_PIXELS:
        shrink = math.sqrt(MAX_LAYER_PIXELS / (wide * high))
        wide = max(1, math.floor(wide * shrink))
        high = max(1, math.floor(high * shrink))
    return Rect(
        max(-MAX_OFFSET, min(MAX_OFFSET, _round(left))),
        max(-MAX_OFFSET, min(MAX_OFFSET, _round(top))),
        wide,
        high,
    )


def _indices(start: int, stop: int, first: int, size: int, picture: int) -> NDArray[np.intp]:
    """The pixels of a layer's picture that sheet pixels ``start`` to ``stop`` (inclusive) show."""
    at = np.arange(start, stop + 1, dtype=np.int64) - first
    return at if size == picture else at * picture // size


def _read(layer: Layer, x0: int, x1: int, y0: int, y1: int) -> NDArray[np.uint8]:
    """What the layer shows over the sheet pixels of the box (which it must cover)."""
    if not layer.stretched:
        return layer.pixels[
            y0 - layer.top : y1 - layer.top + 1, x0 - layer.left : x1 - layer.left + 1
        ]
    rows = _indices(y0, y1, layer.top, layer.height, layer.bh)
    columns = _indices(x0, x1, layer.left, layer.width, layer.bw)
    return layer.pixels[np.ix_(rows, columns)]


def sample(layer: Layer, xs: NDArray[np.intp], ys: NDArray[np.intp]) -> NDArray[np.uint8]:
    """What the layer shows at the sheet pixels ``xs`` across and ``ys`` down (EMPTY outside it)."""
    across, down = xs - layer.left, ys - layer.top
    inside_x = (across >= 0) & (across < layer.width)
    inside_y = (down >= 0) & (down < layer.height)
    shown = np.full((ys.size, xs.size), EMPTY, dtype=np.uint8)
    if inside_x.any() and inside_y.any():
        columns = across[inside_x] * layer.bw // layer.width
        rows = down[inside_y] * layer.bh // layer.height
        shown[np.ix_(inside_y, inside_x)] = layer.pixels[np.ix_(rows, columns)]
    return shown


def without_sea(kinds: NDArray[np.uint8]) -> NDArray[np.uint8]:
    """A picture of kinds as the pixels of a layer: its sea is nothing, so what is below shows."""
    return np.where(kinds == SEA, EMPTY, kinds).astype(np.uint8)


def resampled(layer: Layer) -> NDArray[np.uint8]:
    """The picture at the size the layer is shown, read nearest-pixel (the layer is not changed)."""
    if not layer.stretched:
        return layer.pixels
    rows = _indices(0, layer.height - 1, 0, layer.height, layer.bh)
    columns = _indices(0, layer.width - 1, 0, layer.width, layer.bw)
    return layer.pixels[np.ix_(rows, columns)]


def _bake(layer: Layer) -> None:
    """The layer's picture made the size it is shown: one pixel of it is one of the sheet."""
    if layer.stretched:
        layer.pixels = np.ascontiguousarray(resampled(layer))


def _cover(layer: Layer, box: Box) -> None:
    """The layer's picture grown, with empty pixels, until it covers the box."""
    right, bottom = layer.left + layer.width - 1, layer.top + layer.height - 1
    if box.x0 >= layer.left and box.y0 >= layer.top and box.x1 <= right and box.y1 <= bottom:
        return
    left, top = min(layer.left, box.x0), min(layer.top, box.y0)
    width, height = max(right, box.x1) - left + 1, max(bottom, box.y1) - top + 1
    pixels = np.full((height, width), EMPTY, dtype=np.uint8)
    y, x = layer.top - top, layer.left - left
    pixels[y : y + layer.bh, x : x + layer.bw] = layer.pixels
    layer.pixels = pixels
    layer.left, layer.top, layer.width, layer.height = left, top, width, height


def content_box(layer: Layer) -> Box | None:
    """The box of the layer's picture (in its own pixels) that holds everything on it, or None
    when it holds nothing."""
    if layer.content is not None and layer.content[0] == layer.rev:
        return layer.content[1]
    shown = layer.pixels != EMPTY
    rows = np.flatnonzero(shown.any(axis=1))
    box: Box | None = None
    if rows.size:
        columns = np.flatnonzero(shown.any(axis=0))
        box = Box(int(columns[0]), int(rows[0]), int(columns[-1]), int(rows[-1]))
    layer.content = (layer.rev, box)
    return box


def _ceil_div(number: int, by: int) -> int:
    return -(-number // by)


def frame_of(layer: Layer) -> Rect | None:
    """The rectangle of the sheet that what is on the layer takes (the layer's frame), or None when
    it holds nothing. It is what the move tool shows and holds: a layer drawn with a few strokes
    is as large as they are, not as large as its picture."""
    box = content_box(layer)
    if box is None:
        return None
    left = layer.left + _ceil_div(box.x0 * layer.width, layer.bw)
    top = layer.top + _ceil_div(box.y0 * layer.height, layer.bh)
    right = layer.left + _ceil_div((box.x1 + 1) * layer.width, layer.bw)
    bottom = layer.top + _ceil_div((box.y1 + 1) * layer.height, layer.bh)
    return Rect(left, top, max(1, right - left), max(1, bottom - top))


def original_frame(layer: Layer) -> Rect | None:
    """The frame the layer would have shown at its picture's own size (one pixel of it to a pixel
    of the sheet)."""
    frame, box = frame_of(layer), content_box(layer)
    if frame is None or box is None:
        return None
    return Rect(frame.left, frame.top, box.x1 - box.x0 + 1, box.y1 - box.y0 + 1)


def _crop(layer: Layer, box: Box) -> None:
    """The layer's picture cut down to the box (an unstretched layer: it looks the same)."""
    layer.pixels = layer.pixels[box.y0 : box.y1 + 1, box.x0 : box.x1 + 1].copy()
    layer.left += box.x0
    layer.top += box.y0
    layer.width, layer.height = layer.bw, layer.bh


GRIPS: Final[tuple[str, ...]] = ("nw", "n", "ne", "e", "se", "s", "sw", "w")


def drag_rect(start: Rect, grip: str, dx: float, dy: float, *, free: bool = False) -> Rect:
    """The rectangle a layer takes when a grip of it ("move" or one of ``GRIPS``) that began at
    ``start`` is dragged by (dx, dy) sheet pixels. A corner keeps the proportions unless ``free``;
    the edge opposite the grip stays where it is, and the layer is never turned inside out."""
    if grip == "move":
        return Rect(start.left + _round(dx), start.top + _round(dy), start.width, start.height)
    west, east, north, south = "w" in grip, "e" in grip, "n" in grip, "s" in grip
    right, bottom = start.left + start.width, start.top + start.height
    width = start.width + (dx if east else -dx if west else 0)
    height = start.height + (dy if south else -dy if north else 0)
    if not free and len(grip) == 2:  # noqa: PLR2004 - a corner
        wide, tall = width / start.width, height / start.height
        factor = wide if abs(wide - 1) > abs(tall - 1) else tall
        width, height = start.width * factor, start.height * factor
    wide_px, tall_px = max(1, _round(width)), max(1, _round(height))
    return Rect(
        right - wide_px if west else start.left,
        bottom - tall_px if north else start.top,
        wide_px,
        tall_px,
    )


def fit_rect(rect: Rect, box: Box) -> Rect:
    """The rectangle of the same proportions as ``rect`` that is the largest to fit in the box,
    centred in it."""
    width, height = box.x1 - box.x0 + 1, box.y1 - box.y0 + 1
    scale = min(width / rect.width, height / rect.height)
    wide, tall = max(1, math.floor(rect.width * scale)), max(1, math.floor(rect.height * scale))
    return Rect(box.x0 + (width - wide) // 2, box.y0 + (height - tall) // 2, wide, tall)


class Doc:
    """The drawing on the editor's sheet: layers, the tools that draw on the one chosen, the move
    and resize of a layer, and the undo of every change."""

    def __init__(self, width: int, height: int, name: str = "Layer 1") -> None:
        self.width: int = width
        self.height: int = height
        # The flattened sheet: what the generator gets (never EMPTY).
        self.kinds: NDArray[np.uint8] = np.zeros((height, width), dtype=np.uint8)
        self.layers: list[Layer] = []
        self.active_id: int = 0
        self._next_id: int = 1
        self._revision: int = 0
        self._undone: list[_Entry] = []
        self._redone: list[_Entry] = []
        self._pixels: int = 0
        self._box: Box | None = None
        self._base: NDArray[np.uint8] | None = None
        self._target: Layer | None = None
        # The layers as they were before a stroke made the drawn-on layer fit to be drawn on.
        self._pre: _Snapshot | None = None
        self._moving: _Moving | None = None
        self._discs: dict[int, NDArray[np.bool_]] = {}
        first = self._blank(name)
        self.layers.append(first)
        self.active_id = first.id

    @staticmethod
    def of(width: int, height: int, inits: list[LayerInit], active: int | None = None) -> Doc:
        """A drawing of these layers, lowest first."""
        doc = Doc(width, height)
        doc.layers = [doc._make(init) for init in inits]
        if not doc.layers:
            doc.layers.append(doc._blank("Layer 1"))
        chosen = len(doc.layers) - 1 if active is None else max(0, min(active, len(doc.layers) - 1))
        doc.active_id = doc.layers[chosen].id
        doc._recomposite(doc._sheet_box())
        _ = doc.take_dirty()
        return doc

    # -- the layers --------------------------------------------------------------------------

    def _sheet_box(self) -> Box:
        return Box(0, 0, self.width - 1, self.height - 1)

    def _bump(self) -> int:
        self._revision += 1
        return self._revision

    def _make(self, init: LayerInit, name: str | None = None) -> Layer:
        if init.pixels.ndim != 2:  # noqa: PLR2004 - rows by columns
            message = "The layer's picture is not a picture"
            raise ValueError(message)
        rect = clamp_rect(init.left, init.top, init.width, init.height)
        layer = Layer(
            self._next_id,
            init.name if name is None else name,
            init.visible,
            init.pixels,
            rect.left,
            rect.top,
            rect.width,
            rect.height,
            self._bump(),
        )
        self._next_id += 1
        return layer

    def _blank(self, name: str) -> Layer:
        """A layer with nothing on it, as large as the sheet."""
        pixels = np.full((self.height, self.width), EMPTY, dtype=np.uint8)
        return self._make(LayerInit(pixels, 0, 0, self.width, self.height, name))

    @property
    def active(self) -> Layer:
        return self.layer(self.active_id) or self.layers[-1]

    def layer(self, layer_id: int) -> Layer | None:
        return next((one for one in self.layers if one.id == layer_id), None)

    def index_of(self, layer_id: int) -> int:
        return next((at for at, one in enumerate(self.layers) if one.id == layer_id), -1)

    def select(self, layer_id: int) -> bool:
        """Choose the layer drawn on (not a change of the drawing: the undo does not go back)."""
        if self.layer(layer_id) is None:
            return False
        self.active_id = layer_id
        return True

    def layer_at(self, x: int, y: int) -> Layer | None:
        """The topmost visible layer with a pixel at (x, y), or None."""
        for one in reversed(self.layers):
            if one.visible and read_at(one, x, y) != EMPTY:
                return one
        return None

    # -- what is seen ------------------------------------------------------------------------

    def get(self, x: int, y: int) -> int:
        """The kind seen at a pixel; the sea outside the sheet."""
        if x < 0 or y < 0 or x >= self.width or y >= self.height:
            return SEA
        return int(self.kinds[y, x])

    def flatten(self) -> NDArray[np.uint8]:
        """The flattened picture: a copy of the kinds of the sheet."""
        return self.kinds.copy()

    def counts(self) -> list[int]:
        """How many pixels there are of each kind in the flattened sheet."""
        return np.bincount(self.kinds.reshape(-1), minlength=KINDS).tolist()

    @property
    def empty(self) -> bool:
        """Whether nothing but sea shows."""
        return not self.kinds.any()

    def _recomposite(self, box: Box) -> None:
        """Flatten the layers again inside the box (of the sheet) and mark it for drawing."""
        x0, y0 = max(0, box.x0), max(0, box.y0)
        x1, y1 = min(self.width - 1, box.x1), min(self.height - 1, box.y1)
        if x0 > x1 or y0 > y1:
            return
        seen = self.kinds[y0 : y1 + 1, x0 : x1 + 1]
        seen[...] = SEA
        for one in self.layers:
            if not one.visible:
                continue
            lx0, lx1 = max(x0, one.left), min(x1, one.left + one.width - 1)
            ly0, ly1 = max(y0, one.top), min(y1, one.top + one.height - 1)
            if lx0 > lx1 or ly0 > ly1:
                continue
            part = _read(one, lx0, lx1, ly0, ly1)
            np.copyto(
                seen[ly0 - y0 : ly1 - y0 + 1, lx0 - x0 : lx1 - x0 + 1], part, where=part != EMPTY
            )
        self._touch(Box(x0, y0, x1, y1))

    def take_dirty(self) -> Box | None:
        """The box of pixels changed since the last call, or None."""
        box, self._box = self._box, None
        return box

    def _touch(self, box: Box) -> None:
        self._box = box if self._box is None else self._box.union(box)

    # -- the undo ----------------------------------------------------------------------------

    def _push(self, entry: _Entry) -> None:
        self._undone.append(entry)
        self._pixels += entry.cost
        self._redone = []
        while len(self._undone) > MAX_UNDO or (
            self._pixels > MAX_UNDO_PIXELS and len(self._undone) > 1
        ):
            self._pixels -= self._undone.pop(0).cost

    @property
    def can_undo(self) -> bool:
        return bool(self._undone)

    @property
    def can_redo(self) -> bool:
        return bool(self._redone)

    def undo(self) -> bool:
        if not self._undone:
            return False
        entry = self._undone.pop()
        entry.undo()
        self._pixels -= entry.cost
        self._redone.append(entry)
        return True

    def redo(self) -> bool:
        if not self._redone:
            return False
        entry = self._redone.pop()
        entry.redo()
        self._pixels += entry.cost
        self._undone.append(entry)
        return True

    def _snapshot(self) -> _Snapshot:
        # The pictures are shared, not copied: undo and redo go back through the changes in
        # reverse, so a picture is always as it was when the snapshot was taken.
        return _Snapshot([replace(one) for one in self.layers], self.active_id)

    def _restore_snapshot(self, snapshot: _Snapshot) -> None:
        self.layers = [replace(one, rev=self._bump()) for one in snapshot.layers]
        self.active_id = snapshot.active_id
        self._recomposite(self._sheet_box())

    def _change(self, mutate: Callable[[], None], box: Box | None = None, cost: int = 1) -> None:
        """A change of the layers as one step of the undo; ``cost`` is the pixels it made new."""
        before = self._snapshot()
        mutate()
        after = self._snapshot()
        self._recomposite(self._sheet_box() if box is None else box)
        self._push(
            _Entry(
                lambda: self._restore_snapshot(before),
                lambda: self._restore_snapshot(after),
                cost,
            )
        )

    # -- layers: add, remove, order, look ----------------------------------------------------------

    def add_layer(
        self, name: str, init: LayerInit | None = None, *, on_top: bool = False
    ) -> Layer | None:
        """A new layer above the one drawn on (or above them all), which it becomes; None when
        the drawing holds as many as it may."""
        if len(self.layers) >= MAX_LAYERS:
            return None
        made = self._blank(name) if init is None else self._make(init, name)

        def mutate() -> None:
            self.layers.insert(
                len(self.layers) if on_top else self.index_of(self.active_id) + 1, made
            )
            self.active_id = made.id

        self._change(mutate, made.rect.box if made.visible else NOTHING, made.pixels.size)
        return made

    def add_kinds(self, name: str, kinds: NDArray[np.uint8]) -> Layer | None:
        """A new layer of a flat picture of the sheet's size, whose sea shows what is below."""
        if kinds.shape != self.kinds.shape:
            message = "The picture is not the sheet's size"
            raise ValueError(message)
        return self.add_layer(name, LayerInit(without_sea(kinds), 0, 0, self.width, self.height))

    def add_difference(self, name: str, kinds: NDArray[np.uint8]) -> Layer | None:
        """A new layer, above them all, of the pixels that differ between the flattened sheet and a
        picture of it; None when there is no difference."""
        if kinds.shape != self.kinds.shape:
            message = "The picture is not the sheet's size"
            raise ValueError(message)
        differs = kinds != self.kinds
        if not differs.any():
            return None
        pixels = np.where(differs, kinds, EMPTY).astype(np.uint8)
        return self.add_layer(name, LayerInit(pixels, 0, 0, self.width, self.height), on_top=True)

    def remove_layer(self, layer_id: int) -> bool:
        """Take a layer out; the last one is emptied instead (a drawing always has a layer to
        draw on)."""
        index = self.index_of(layer_id)
        if index < 0:
            return False
        name = self.layers[index].name
        only = len(self.layers) == 1

        def mutate() -> None:
            del self.layers[index]
            if not self.layers:
                self.layers.append(self._blank(name))
            self.active_id = self.layers[min(index, len(self.layers) - 1)].id

        self._change(mutate, None, self.width * self.height if only else 1)
        return True

    def duplicate_layer(self, layer_id: int, name: str) -> Layer | None:
        index = self.index_of(layer_id)
        if index < 0 or len(self.layers) >= MAX_LAYERS:
            return None
        source = self.layers[index]
        copy = self._make(
            LayerInit(
                source.pixels.copy(),
                source.left,
                source.top,
                source.width,
                source.height,
                visible=source.visible,
            ),
            name,
        )

        def mutate() -> None:
            self.layers.insert(index + 1, copy)
            self.active_id = copy.id

        self._change(mutate, copy.rect.box if source.visible else NOTHING, copy.pixels.size)
        return copy

    def move_layer(self, layer_id: int, to: int) -> bool:
        """Put the layer in the lowest-first position ``to`` of the list."""
        source = self.index_of(layer_id)
        target = max(0, min(len(self.layers) - 1, to))
        if source < 0 or source == target:
            return False

        def mutate() -> None:
            self.layers.insert(target, self.layers.pop(source))

        self._change(mutate)
        return True

    def rename_layer(self, layer_id: int, name: str) -> bool:
        found = self.layer(layer_id)
        if found is None or found.name == name:
            return False

        def mutate() -> None:
            renamed = self.layer(layer_id)
            if renamed is not None:
                renamed.name = name

        self._change(mutate, NOTHING)
        return True

    def set_visible(self, layer_id: int, visible: bool) -> bool:  # noqa: FBT001 - a flag of one layer
        found = self.layer(layer_id)
        if found is None or found.visible == visible:
            return False
        box = found.rect.box

        def mutate() -> None:
            changed = self.layer(layer_id)
            if changed is not None:
                changed.visible = visible

        self._change(mutate, box)
        return True

    def merge_down(self, layer_id: int) -> bool:
        """The layer joined to the one below it (both made as they are shown); False when it is the
        lowest or one of them is hidden."""
        index = self.index_of(layer_id)
        if index < 1:
            return False
        upper, lower = self.layers[index], self.layers[index - 1]
        if not upper.visible or not lower.visible:
            return False
        box = upper.rect.box.union(lower.rect.box)
        width, height = box.x1 - box.x0 + 1, box.y1 - box.y0 + 1
        if width * height > MAX_LAYER_PIXELS:
            return False
        pixels = np.full((height, width), EMPTY, dtype=np.uint8)
        for part in (lower, upper):
            own = resampled(part)
            top, left = part.top - box.y0, part.left - box.x0
            window = pixels[top : top + part.height, left : left + part.width]
            np.copyto(window, own, where=own != EMPTY)
        merged = replace(
            lower,
            pixels=pixels,
            left=box.x0,
            top=box.y0,
            width=width,
            height=height,
            rev=self._bump(),
            content=None,
        )

        def mutate() -> None:
            self.layers[index - 1 : index + 1] = [merged]
            self.active_id = merged.id

        self._change(mutate, None, pixels.size)
        return True

    def clear(self, name: str) -> bool:
        """Every layer taken away: one empty layer is left."""
        nothing = all(not (one.pixels != EMPTY).any() for one in self.layers)
        if nothing and len(self.layers) == 1:
            return False

        def mutate() -> None:
            self.layers = [self._blank(name)]
            self.active_id = self.layers[0].id

        self._change(mutate, None, self.width * self.height)
        return True

    # -- moving and resizing -----------------------------------------------------------------

    def begin_place(self, layer_id: int) -> bool:
        """Start moving or resizing what is on a layer (its frame): ``place`` follows the pointer
        and ``end_place`` makes it one step of the undo. A layer that is not stretched is first cut
        down to what is on it, so that its picture is as large as its frame. False when it holds
        nothing."""
        layer = self.layer(layer_id)
        if layer is None or self._moving is not None or self._base is not None:
            return False
        box = content_box(layer)
        if box is None:
            return False
        before = self._snapshot()
        if not layer.stretched and (
            box.x1 - box.x0 + 1 < layer.bw or box.y1 - box.y0 + 1 < layer.bh
        ):
            _crop(layer, box)
            layer.rev = self._bump()
        frame = frame_of(layer)
        assert frame is not None  # noqa: S101 - the layer holds something
        self._moving = _Moving(layer_id, before, layer.rect, frame)
        return True

    @property
    def placing(self) -> bool:
        return self._moving is not None

    def place(self, frame: Rect) -> Rect:
        """Put the frame of the layer being placed here (the layer's rectangle follows, and what is
        seen at once); the frame as it is now."""
        moving = self._moving
        layer = self.layer(moving.id) if moving is not None else None
        if moving is None or layer is None:
            return frame
        was = moving.frame
        width, height = max(1, _round(frame.width)), max(1, _round(frame.height))
        scale_x, scale_y = width / was.width, height / was.height
        wanted = clamp_rect(
            _round(frame.left) + (moving.rect.left - was.left) * scale_x,
            _round(frame.top) + (moving.rect.top - was.top) * scale_y,
            moving.rect.width * scale_x,
            moving.rect.height * scale_y,
        )
        old = layer.rect.box
        layer.left, layer.top, layer.width, layer.height = (
            wanted.left,
            wanted.top,
            wanted.width,
            wanted.height,
        )
        if layer.visible:
            self._recomposite(old.union(layer.rect.box))
        return frame_of(layer) or frame

    def end_place(self) -> bool:
        """End the placement; whether the layer lies elsewhere now."""
        moving, self._moving = self._moving, None
        layer = self.layer(moving.id) if moving is not None else None
        if moving is None or layer is None:
            return False
        if layer.rect == moving.rect:
            # Nothing moved: the layer is put back as it was (also if it was cut to its content).
            self._restore_snapshot(moving.before)
            return False
        before, after = moving.before, self._snapshot()
        self._push(
            _Entry(
                lambda: self._restore_snapshot(before),
                lambda: self._restore_snapshot(after),
                layer.pixels.size,
            )
        )
        return True

    def cancel_place(self) -> None:
        """Put the layer back where it was when the placement began."""
        moving, self._moving = self._moving, None
        if moving is not None:
            self._restore_snapshot(moving.before)

    def set_rect(self, layer_id: int, frame: Rect) -> bool:
        """What is on the layer in this frame, as one step of the undo."""
        if not self.begin_place(layer_id):
            return False
        _ = self.place(frame)
        return self.end_place()

    # -- one stroke: begin, draw, then commit (or cancel) --------------------------------------

    def _ready(self, layer: Layer) -> bool:
        """Whether the layer is one that can be drawn on as it is: its picture is as large as it
        shows and covers the sheet."""
        return (
            not layer.stretched
            and layer.left <= 0
            and layer.top <= 0
            and layer.left + layer.width >= self.width
            and layer.top + layer.height >= self.height
        )

    def begin(self) -> bool:
        """Start a change of the drawn-on layer; what is drawn until ``commit`` is one step of the
        undo. False when there is nothing to draw on (the layer is hidden)."""
        layer = self.active
        if not layer.visible or self._moving is not None:
            return False
        # A layer is made fit to be drawn on (its picture is made as large as it shows and grown
        # over the sheet) with the stroke: the two are one step of the undo, and nothing is left of
        # it if the stroke changes nothing. What is seen is the same before and after.
        self._pre = None if self._ready(layer) else self._snapshot()
        _bake(layer)
        _cover(layer, self._sheet_box())
        self._target = layer
        self._base = layer.pixels.copy()
        return True

    @property
    def drawing(self) -> bool:
        return self._base is not None

    def restore(self) -> None:
        """Throw away what was drawn since ``begin`` and draw again from the start (a preview)."""
        base, layer = self._base, self._target
        if base is None or layer is None:
            return
        differs = layer.pixels != base
        if not differs.any():
            return
        rows, columns = np.nonzero(differs)
        layer.pixels[differs] = base[differs]
        self._recomposite(
            Box(
                layer.left + int(columns.min()),
                layer.top + int(rows.min()),
                layer.left + int(columns.max()),
                layer.top + int(rows.max()),
            )
        )

    def commit(self) -> bool:
        """End the change; whether the drawn-on layer is different now."""
        base, layer, pre = self._base, self._target, self._pre
        self._base = self._target = self._pre = None
        if base is None or layer is None:
            return False
        differs = layer.pixels != base
        if not differs.any():
            if pre is not None:
                self._restore_snapshot(pre)
            return False
        if pre is not None:
            post = self._snapshot()
            layer.rev = self._bump()
            self._push(
                _Entry(
                    lambda: self._restore_snapshot(pre),
                    lambda: self._restore_snapshot(post),
                    layer.pixels.size,
                )
            )
            return True
        rows, columns = np.nonzero(differs)
        at = (layer.top + rows) * self.width + layer.left + columns
        before, after = base[differs], layer.pixels[differs]
        layer.rev = self._bump()
        layer_id = layer.id
        self._push(
            _Entry(
                lambda: self._apply(layer_id, at, before),
                lambda: self._apply(layer_id, at, after),
                int(at.size),
            )
        )
        return True

    def cancel(self) -> None:
        """End the change and put the layer back as it was at ``begin``."""
        self.restore()
        pre = self._pre
        self._base = self._target = self._pre = None
        if pre is not None:
            self._restore_snapshot(pre)

    def _apply(self, layer_id: int, at: NDArray[np.intp], values: NDArray[np.uint8]) -> None:
        """Put values at the pixels (sheet indices) of a layer: what an undo or a redo of a stroke
        does. The layer is as it was when the stroke was drawn, since everything after has been
        undone."""
        layer = self.layer(layer_id)
        if layer is None:
            return
        rows, columns = np.divmod(at, self.width)
        layer.pixels[rows - layer.top, columns - layer.left] = values
        layer.rev = self._bump()
        self._recomposite(
            Box(int(columns.min()), int(rows.min()), int(columns.max()), int(rows.max()))
        )

    # -- the tools: they draw on the drawn-on layer, and read what is seen ------------------------

    def _paint(self, x0: int, y0: int, mask: NDArray[np.bool_], kind: int, rule: Rule) -> None:
        """Paint ``kind`` where ``mask`` holds, its top left corner at (x0, y0), on the drawn-on
        layer; the part outside the sheet is dropped, and terrain keeps off what is not ground
        (as it is seen) when the rule asks."""
        layer = self._target
        if layer is None:
            return
        rows, columns = mask.shape
        top, left = max(0, -y0), max(0, -x0)
        bottom, right = min(rows, self.height - y0), min(columns, self.width - x0)
        if bottom <= top or right <= left:
            return
        mask = mask[top:bottom, left:right]
        x, y = x0 + left, y0 + top
        high, wide = mask.shape
        window = layer.pixels[
            y - layer.top : y - layer.top + high, x - layer.left : x - layer.left + wide
        ]
        chosen = mask & (window != kind)
        if kind in TERRAIN and rule.terrain_on_ground:
            chosen &= GROUND[self.kinds[y : y + high, x : x + wide]]
        if not chosen.any():
            return
        window[chosen] = kind
        found_rows, found_columns = np.nonzero(chosen)
        self._recomposite(
            Box(
                x + int(found_columns.min()),
                y + int(found_rows.min()),
                x + int(found_columns.max()),
                y + int(found_rows.max()),
            )
        )

    def stamp(self, x: int, y: int, size: int, kind: int, rule: Rule = DEFAULT_RULE) -> None:
        """A round dab of ``size`` pixels across, centred on a pixel."""
        dab = self._discs.get(size)
        if dab is None:
            dab = self._discs[size] = disc(size)
        reach = dab.shape[0] // 2
        self._paint(x - reach, y - reach, dab, kind, rule)

    def stroke(  # noqa: PLR0913, PLR0917 - two points, a size, a kind and a rule
        self,
        x0: int,
        y0: int,
        x1: int,
        y1: int,
        size: int,
        kind: int,
        rule: Rule = DEFAULT_RULE,
    ) -> None:
        """Dabs along the line from one pixel to another, close enough to leave no gaps."""
        steps = max(abs(x1 - x0), abs(y1 - y0))
        if not steps:
            self.stamp(x0, y0, size, kind, rule)
            return
        spacing = max(1, size // 4)
        for step in range(0, steps + 1, spacing):
            self.stamp(
                _round(x0 + (x1 - x0) * step / steps),
                _round(y0 + (y1 - y0) * step / steps),
                size,
                kind,
                rule,
            )
        self.stamp(x1, y1, size, kind, rule)

    def rectangle(  # noqa: PLR0913, PLR0917 - two corners, a size, a kind and a rule
        self,
        x0: int,
        y0: int,
        x1: int,
        y1: int,
        size: int,
        kind: int,
        rule: Rule = DEFAULT_RULE,
    ) -> None:
        """The rectangle with these two corners, filled or as an outline ``size`` thick."""
        left, right = min(x0, x1), max(x0, x1)
        top, bottom = min(y0, y1), max(y0, y1)
        if rule.filled:
            whole = np.ones((bottom - top + 1, right - left + 1), dtype=np.bool_)
            self._paint(left, top, whole, kind, rule)
            return
        self.stroke(left, top, right, top, size, kind, rule)
        self.stroke(right, top, right, bottom, size, kind, rule)
        self.stroke(right, bottom, left, bottom, size, kind, rule)
        self.stroke(left, bottom, left, top, size, kind, rule)

    def ellipse(  # noqa: PLR0913, PLR0917 - two corners, a size, a kind and a rule
        self,
        x0: int,
        y0: int,
        x1: int,
        y1: int,
        size: int,
        kind: int,
        rule: Rule = DEFAULT_RULE,
    ) -> None:
        """The ellipse inside the rectangle with these two corners, filled or as an outline."""
        left, right = min(x0, x1), max(x0, x1)
        top, bottom = min(y0, y1), max(y0, y1)
        centre_x, centre_y = (left + right) / 2, (top + bottom) / 2
        radius_x, radius_y = (right - left) / 2 + 0.5, (bottom - top) / 2 + 0.5
        across = (np.arange(left, right + 1) - centre_x)[np.newaxis, :]
        down = (np.arange(top, bottom + 1) - centre_y)[:, np.newaxis]

        def inside(shrink: float) -> NDArray[np.bool_]:
            a, b = radius_x - shrink, radius_y - shrink
            if a <= 0 or b <= 0:
                return np.zeros((down.size, across.size), dtype=np.bool_)
            return (across / a) ** 2 + (down / b) ** 2 <= 1

        mask = inside(0.0)
        if not rule.filled:
            mask &= ~inside(float(max(1, size)))
        self._paint(left, top, mask, kind, rule)

    def fill(self, x: int, y: int, kind: int, rule: Rule = DEFAULT_RULE) -> int:
        """Paint the whole stretch of equal pixels of the sheet (as it is seen) that the pixel
        belongs to, on the drawn-on layer (its four neighbours join it); how many pixels."""
        layer = self._target
        if layer is None or x < 0 or y < 0 or x >= self.width or y >= self.height:
            return 0
        target = int(self.kinds[y, x])
        if target == kind or (kind in TERRAIN and rule.terrain_on_ground and not GROUND[target]):
            return 0
        labels = label_components(self.kinds.astype(np.int32))
        stretch = labels == labels[y, x]
        rows, columns = np.nonzero(stretch)
        # The region is known before a pixel of it changes: the layers above may cover it.
        layer.pixels[rows - layer.top, columns - layer.left] = kind
        self._recomposite(
            Box(int(columns.min()), int(rows.min()), int(columns.max()), int(rows.max()))
        )
        return int(rows.size)
