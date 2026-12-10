"""Fantasy shapes: a continent's land in the shape of an invented fantasy land (ADR 0014).

The generator's land is the top share of a density field (``rnw.newworld``). With
``new_world.fantasy_permille`` that field also holds the shape of a fantasy land, as Omerika's holds
the Americas' (``rnw.omerika``): the networks of ``rnw.fantasy_land`` make a mask from the
continent's seed, and its signed distance from the coast is added to the field. Everything else is
the world type's: the land share, the noise of its land scale, octaves and persistence that draws
the coast's detail, the centre, the coast margin, the smallest island and lake, and every stage
after the land.

The mask is centred on the continent's domain and as large as the square that fits it, larger only
when the world has more land than the mask covers (``place``). The field rises from the sea's floor
to the land's plateau over ``SLOPE_PX`` on either side of the fantasy coast; the strength weighs it
by its square. The threshold still takes the world's land share, so with less land than the shape
the noise cuts the land inside it.

A world whose own land makes no great landmass (islands, an archipelago) keeps that: gathered
inside the fantasy coast its islands can join up. The plateau is limited by measuring the
largest piece in the blended relief at the requested land share (``_plateau``). Bays and
channels in the shape can keep the islands apart even when they gather more densely inside it.
A world whose own land already joins up uses the full plateau.

The mask is the same bit for bit on every machine (``rnw.fantasy_land``); from it everything here is
integer arithmetic, so equal inputs give equal land everywhere.
"""

# NumPy stubs type array comparisons, shapes and tolist() as Any.
# pyright: reportAny=false

from __future__ import annotations

import dataclasses
import math
import threading
from collections import OrderedDict
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from functools import cache
from typing import TYPE_CHECKING, Final

import numpy as np

from rnw import _native, fantasy_land, omerika
from rnw.messages import say
from rnw.noise import NOISE_SCALE
from rnw.progress import checkpoint
from rnw.rng import derive_seed
from rnw.topology import distance_from, euclidean_distance, label_components

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Sequence

    from numpy.typing import NDArray

    from rnw.settings import NewWorldSettings

PERMILLE: Final[int] = 1000
# The field's grid (pixels a cell), as Omerika's, read back by bilinear interpolation.
STEP: Final[int] = omerika.STEP
# The profile across the fantasy coast: GAIN below the sea's floor to GAIN above the land's
# plateau at full strength, over SLOPE_PX of the canvas on either side of the coast. The world's
# relief noise mostly stays within 0.4 of NOISE_SCALE, so at full strength it moves the coast by a
# few pixels and cannot cross the plateaus; and the plateau with the noise stays below the ramp
# that keeps land off the canvas's edge (``newworld._coasts``, 3 NOISE_SCALE at the edge), so the
# coast there is the generator's own and no land is cut by the margin.
SLOPE_PX: Final[int] = 32
GAIN: Final[int] = 3 * NOISE_SCALE // 2
# Fixed-point fractions of a pixel for the bilinear reading of the mask's distance.
FRACTION_BITS: Final[int] = 8
# The size of the mask on the canvas: first the side of the square that fits the domain's bounds,
# then larger by GROWTH_PERCENT a step while its land covers less of the domain than the world's
# land share, up to MAX_GROWTH times the first side. Coverage is sampled each SEARCH_STEP pixels.
GROWTH_PERCENT: Final[int] = 3
MAX_GROWTH: Final[int] = 3
SEARCH_STEP: Final[int] = 32
# Treat relief with no piece holding GREAT_PERMILLE of the land as scattered. Its size cap after
# blending rises from GREAT_PERMILLE for tiny islands to ARCHIPELAGO_PERMILLE for larger islands,
# the upper end of the measured archipelago preset (C116).
GREAT_PERMILLE: Final[int] = 150
ARCHIPELAGO_PERMILLE: Final[int] = 420
COARSE_SAMPLES: Final[int] = 512
PLATEAU_TOLERANCE: Final[int] = NOISE_SCALE // 1024
# The Fantasy world type's fit (``fit``): blocks of FIT_BLOCK mask pixels stand for its land, and
# FIT_POSITIONS by FIT_POSITIONS centres are tried, FIT_CHUNK of them at a time.
FIT_BLOCK: Final[int] = 8
FIT_POSITIONS: Final[int] = 24
FIT_CHUNK: Final[int] = 32
# A continent that must meet retained land (Asia at Sinai, Iberia) is laid with its own coast
# against it, not far off and joined by a long bridge (``fit`` with ``sites``): the mask's land
# blocks stand at up to TOUCH_POINTS places of the site, and within CONTACT_LOCATIONS locations
# (and the coast margin) of it the land may reach the retained shore.
TOUCH_POINTS: Final[int] = 8
# The land that stands at the site is a piece of the continent, not a spit or an islet: its
# anchors are the pixels of its largest part, ANCHOR_DEPTH mask pixels inside the coast, at most
# ANCHOR_PIXELS of them (evenly along the land).
ANCHOR_DEPTH: Final[int] = 1
ANCHOR_PIXELS: Final[int] = 400
# The distance a site's nearness is measured to: farther than any canvas is wide.
_FAR: Final[int] = 1 << 14
CONTACT_LOCATIONS: Final[int] = 18
# The masks kept made in this process (a sketch's land, then its world's, ask for the same one).
KEPT_MASKS: Final[int] = 8
# A land sketch, drawn at an eighth of the map, lays the cascade's first stages only (256 px, a
# third of the time); the upper stages refine that land's coast and keep its shape (ADR 0014).
DRAFT_STAGES: Final[int] = 3
# A whole fantasy continent (the Fantasy world type, the editor's) must stand clear of its
# picture's frame: land that reaches it runs off the network's canvas and ends in a straight cut.
# About one draft in six does (49 seeds, 2026-12-04); such a draw is passed over for the next
# (``whole_draw``), judged on the draft at FRAME_CLEAR of its pixels (about 10 at the full size), so
# a land sketch and its world take the same draw.
FRAME_CLEAR: Final[int] = 2
WHOLE_DRAWS: Final[int] = 16


@dataclass(frozen=True, slots=True)
class Placement:
    """Where the mask lies on the canvas: the pixel of its centre and its side, in pixels."""

    row: int
    column: int
    side: int


class FantasyShapeError(ValueError):
    """The fantasy land cannot be made here (no model in this build, or no fused multiply-adds)."""


def _model(*, draft: bool = False) -> fantasy_land.Model:
    """The model, or its draft's first stages. It is read for each mask (0.2 s) and let go after,
    so its 167 MiB of weights are not held through the rest of a world's export."""
    model = fantasy_land.read()
    if not draft:
        return model
    stages = model.stages[:DRAFT_STAGES]
    return dataclasses.replace(model, side=stages[-1].size, stages=stages)


_drafting: ContextVar[bool] = ContextVar("fantasy_drafting", default=False)
# Where this thread's masks tell how far they are (a land sketch's progress): the share of the
# current mask done, 0 to 1. It starts again with each mask.
progress: ContextVar[Callable[[float], None] | None] = ContextVar("fantasy_progress", default=None)


@contextmanager
def drafting() -> Generator[None]:
    """Within it, this thread's fantasy shapes are drafts (``DRAFT_STAGES``): for land sketches,
    whose land is never kept for a world."""
    token = _drafting.set(True)
    try:
        yield
    finally:
        _drafting.reset(token)


@cache
def offered() -> bool:
    """Whether this build and processor make fantasy lands: the model is packaged and the
    processor has fused multiply-adds (``fantasy_land``)."""
    return fantasy_land.available() and _native.fantasy_fused()


_kept: OrderedDict[tuple[int, int, bool], NDArray[np.bool_]] = OrderedDict()
_kept_lock = threading.Lock()


def model_seed(seed: int, draw: int = 0) -> int:
    """The network's seed for the ``draw``-th fantasy land of a continent's ``seed``."""
    if not draw:
        return derive_seed(seed, "fantasy-land")
    return derive_seed(seed, "fantasy-land", f"draw-{draw}")


def clear_of_frame(land: NDArray[np.bool_], clear: int) -> bool:
    """Whether no land of a picture lies within ``clear`` pixels of its frame."""
    return not (
        land[:clear].any() or land[-clear:].any() or land[:, :clear].any() or land[:, -clear:].any()
    )


def whole_draw(seed: int) -> int:
    """The first of a continent's fantasy lands (``model_seed``) whose draft stands
    ``FRAME_CLEAR`` pixels clear of its frame: a whole continent, not one the network's canvas
    cuts. One that fits none of ``WHOLE_DRAWS`` draws is refused."""
    for draw in range(WHOLE_DRAWS):
        if clear_of_frame(mask_land(seed, draft=True, draw=draw), FRAME_CLEAR):
            return draw
    raise FantasyShapeError(say("fantasy.cut"))


def _tick(share: float) -> None:
    """A mask's share done: stop if the job was cancelled, tell whoever watches this thread."""
    checkpoint()
    watcher = progress.get()
    if watcher is not None:
        watcher(share)


def mask_land(seed: int, *, draft: bool = False, draw: int = 0) -> NDArray[np.bool_]:
    """The land of the ``draw``-th fantasy mask of a continent's ``seed`` (``fantasy_land.make``
    of ``model_seed``), or its draft, read-only; the last few are kept."""
    key = (seed, draw, draft)
    with _kept_lock:
        if key in _kept:
            _kept.move_to_end(key)
            return _kept[key]
    try:
        grey = fantasy_land.make(
            _model(draft=draft),
            model_seed(seed, draw),
            tick=_tick,
        )
    except fantasy_land.FantasyError as error:
        raise FantasyShapeError(str(error)) from error
    land = grey >= fantasy_land.LAND_GREY
    land.setflags(write=False)
    with _kept_lock:
        _kept[key] = land
        while len(_kept) > KEPT_MASKS:
            _ = _kept.popitem(last=False)
    return land


def _bounds(domain: NDArray[np.bool_]) -> tuple[int, int, int, int]:
    """The first and last-but-one rows and columns of the domain (top, bottom, left, right)."""
    rows = np.flatnonzero(domain.any(axis=1))
    columns = np.flatnonzero(domain.any(axis=0))
    if not len(rows):
        message = "A fantasy land needs a canvas with room for land"
        raise FantasyShapeError(message)
    return int(rows[0]), int(rows[-1]) + 1, int(columns[0]), int(columns[-1]) + 1


def _signed_distance(land: NDArray[np.bool_], limit: int) -> NDArray[np.int64]:
    """The signed distance from the mask's coast, in eighths of a pixel of the mask (land
    positive), capped at ``limit`` pixels of the mask."""
    inside = euclidean_distance(~land, limit)
    return inside - euclidean_distance(land, limit)


def _strips(
    signed: NDArray[np.int64], shape: tuple[int, int], place: Placement, step: int
) -> Generator[tuple[int, NDArray[np.int64], NDArray[np.bool_]]]:
    """The mask's signed distance at every ``step`` pixels of a canvas of ``shape`` (and two
    samples beyond), read bilinearly from the mask laid at ``place``, a strip of rows at a time:
    the strip's first row, its values (eighths of a mask pixel) and where it lies on the mask."""
    height, width = shape
    size = int(signed.shape[0])
    side = place.side
    top, left = place.row - side // 2, place.column - side // 2
    rows, columns = -(-height // step) + 2, -(-width // step) + 2
    one = 1 << FRACTION_BITS

    def axis(
        count: int, first: int
    ) -> tuple[NDArray[np.int64], NDArray[np.int64], NDArray[np.bool_]]:
        # the sample's place in pixels of the mask, from the first pixel's centre
        canvas = np.arange(count, dtype=np.int64) * step - first
        place = ((2 * canvas + 1) * size * one) // (2 * side) - one // 2
        inside = (place >= 0) & (place < (size - 1) * one)
        place = np.clip(place, 0, (size - 1) * one - 1)
        return place >> FRACTION_BITS, place & (one - 1), inside

    row, row_part, row_in = axis(rows, top)
    column, column_part, column_in = axis(columns, left)
    strip = 256
    for first in range(0, rows, strip):
        checkpoint()
        r, rp = row[first : first + strip, None], row_part[first : first + strip, None]
        c, cp = column[None, :], column_part[None, :]
        upper = signed[r, c] * (one - cp) + signed[r, c + 1] * cp
        lower = signed[r + 1, c] * (one - cp) + signed[r + 1, c + 1] * cp
        value = (upper * (one - rp) + lower * rp) >> (2 * FRACTION_BITS)
        yield first, value, row_in[first : first + strip, None] & column_in[None, :]


def _laid(
    signed: NDArray[np.int64], shape: tuple[int, int], place: Placement, step: int
) -> NDArray[np.int64]:
    """The mask's signed distance at every ``step`` pixels of a canvas of ``shape`` (and two
    samples beyond, for ``fields.upsample``), in pixels of the canvas: the mask laid at
    ``place``, read bilinearly, and the deepest sea of the mask beyond it. A sample ``(i, j)`` is
    the canvas's pixel ``(i * step, j * step)``."""
    height, width = shape
    out = np.empty((-(-height // step) + 2, -(-width // step) + 2), dtype=np.int64)
    deepest = int(signed.min())
    for first, value, inside in _strips(signed, shape, place, step):
        out[first : first + len(value)] = np.where(inside, value, deepest)
    # eighths of a mask pixel to pixels of the canvas
    return out * place.side // (8 * int(signed.shape[0]))


def _laid_land(
    signed: NDArray[np.int64], shape: tuple[int, int], place: Placement
) -> NDArray[np.bool_]:
    """The mask's land laid at ``place`` on a canvas of ``shape``, pixel by pixel: where its
    signed distance, read bilinearly, is land's. Its coast is the mask's, smooth at the canvas's
    scale."""
    height, width = shape
    land = np.zeros((height, width), dtype=np.bool_)
    for first, value, inside in _strips(signed, shape, place, 1):
        if first >= height:
            break
        rows = min(len(value), height - first)
        land[first : first + rows] = (inside & (value >= 0))[:rows, :width]
    return land


def _land_blocks(land: NDArray[np.bool_]) -> tuple[NDArray[np.int64], NDArray[np.int64]]:
    """The centres of the mask's blocks of ``FIT_BLOCK`` pixels that hold land, or touch it
    within a pixel, in halves of a mask pixel from its corner (rows, columns)."""
    size = int(land.shape[0])
    grown = land.copy()
    grown[1:] |= land[:-1]
    grown[:-1] |= land[1:]
    grown[:, 1:] |= grown[:, :-1].copy()
    grown[:, :-1] |= grown[:, 1:].copy()
    cells = -(-size // FIT_BLOCK)
    padded = np.zeros((cells * FIT_BLOCK, cells * FIT_BLOCK), dtype=np.bool_)
    padded[:size, :size] = grown
    blocks = padded.reshape(cells, FIT_BLOCK, cells, FIT_BLOCK).any(axis=(1, 3))
    block_rows, block_columns = (index.astype(np.int64) for index in np.nonzero(blocks))
    return 2 * block_rows * FIT_BLOCK + FIT_BLOCK, 2 * block_columns * FIT_BLOCK + FIT_BLOCK


def _centres(top: int, bottom: int, left: int, right: int) -> NDArray[np.int64]:
    """``FIT_POSITIONS`` by ``FIT_POSITIONS`` centres across the bounds, nearest their middle
    first."""
    middle_row, middle_column = (top + bottom) // 2, (left + right) // 2
    places = [
        (
            top + index * (bottom - top) // (FIT_POSITIONS - 1),
            left + other * (right - left) // (FIT_POSITIONS - 1),
        )
        for index in range(FIT_POSITIONS)
        for other in range(FIT_POSITIONS)
    ]
    places.sort(key=lambda at: ((at[0] - middle_row) ** 2 + (at[1] - middle_column) ** 2, at))
    return np.array(places, dtype=np.int64)


def contact_px(margin: int, location_px: int) -> int:
    """How far from a site that must be met (``fit``'s ``sites``) the land may reach the retained
    shore: the coast margin and ``CONTACT_LOCATIONS`` locations."""
    return margin + CONTACT_LOCATIONS * location_px


def contact_zone(sites: Sequence[NDArray[np.bool_]], reach: int) -> NDArray[np.bool_]:
    """The pixels within ``reach`` of any of ``sites``, where land may come up to the shore."""
    wanted = sites[0].copy()
    for site in sites[1:]:
        wanted |= site
    return distance_from(wanted, reach, octagonal=True) < reach


def _anchors(site: NDArray[np.bool_]) -> NDArray[np.int64]:
    """Up to ``TOUCH_POINTS`` pixels of ``site``, evenly along it in reading order."""
    points = np.argwhere(site).astype(np.int64)
    if not len(points):
        message = "A site the fantasy land must meet has no pixel"
        raise FantasyShapeError(message)
    chosen = np.unique(np.linspace(0, len(points) - 1, TOUCH_POINTS).astype(np.int64))
    return points[chosen]


def _land_anchors(land: NDArray[np.bool_]) -> NDArray[np.int64]:
    """The pixels of the mask's land that stand at a site, in halves of a mask pixel from its
    corner (rows, columns): those of its largest part, ``ANCHOR_DEPTH`` inside the coast, or its
    own pixels if none lies so deep; ``ANCHOR_PIXELS`` of them at most, evenly."""
    parts = label_components(land.astype(np.int32))
    sizes = np.bincount(parts[land], minlength=int(parts.max()) + 1)
    large = land & (parts == int(np.argmax(sizes)))
    inside = large & (distance_from(~land, ANCHOR_DEPTH + 1) > ANCHOR_DEPTH)
    points = np.argwhere(inside if inside.any() else large).astype(np.int64)
    chosen = np.unique(np.linspace(0, len(points) - 1, ANCHOR_PIXELS).astype(np.int64))
    return 2 * points[chosen] + 1


@dataclass(frozen=True, slots=True, eq=False)
class _Search:
    """What a fit looks at: how far every pixel is from the blocked ones, the zone of the sites
    (where a block meets the retained shore and keeps nothing off) and the canvas's size."""

    room: NDArray[np.int32]
    zone: NDArray[np.bool_] | None
    height: int
    width: int

    def clear(
        self,
        centres: NDArray[np.int64],
        offsets: tuple[NDArray[np.int64], NDArray[np.int64]],
        need: int,
    ) -> tuple[NDArray[np.bool_], NDArray[np.int64], NDArray[np.int64]]:
        """Which of ``centres`` have every block clear (``need`` from the blocked pixels and the
        frame, or within the zone), and the places of the blocks."""
        rows = centres[:, :1] + offsets[0][None, :]
        columns = centres[:, 1:] + offsets[1][None, :]
        # clear of the frame as of a blocked pixel: the frame's distance is a straight line's
        on = (
            (rows > need)
            & (rows < self.height - 1 - need)
            & (columns > need)
            & (columns < self.width - 1 - need)
        )
        clear = np.zeros(rows.shape, dtype=np.bool_)
        clear[on] = self.room[rows[on], columns[on]] > need
        if self.zone is not None:
            # a block within reach of a site meets the retained shore, which keeps nothing off
            clear[on] |= self.zone[rows[on], columns[on]]
        return clear.all(axis=1), rows, columns


@dataclass(frozen=True, slots=True, eq=False)
class _Touch:
    """How a land is laid against the shores it must meet: the places of the first shore, the
    pixels of the mask's land that stand there, how near every pixel is to each shore and the
    middle of the open canvas."""

    places: NDArray[np.int64]
    pixels: NDArray[np.int64]
    nearness: tuple[NDArray[np.int32], ...]
    middle: NDArray[np.int64]


def _touching(  # noqa: PLR0913, PLR0917 - the search, the shores, the blocks, the clearance and the sizes.
    search: _Search,
    touch: _Touch,
    offsets: tuple[NDArray[np.int64], NDArray[np.int64]],
    need: int,
    side: int,
    size: int,
) -> Placement | None:
    """The centre at which a pixel of the mask's land (``size`` pixels wide, laid ``side`` wide)
    stands on a place of the first shore and every block is clear, that of them nearest all the
    shores, then the middle; None if no such centre is clear."""
    pixel_offsets = np.stack(
        [
            touch.pixels[:, 0] * side // (2 * size) - side // 2,
            touch.pixels[:, 1] * side // (2 * size) - side // 2,
        ],
        axis=1,
    )
    stood = touch.places[:, None, :] - pixel_offsets[None, :, :]
    centres = np.unique(stood.reshape(-1, 2), axis=0)
    away = ((centres - touch.middle[None, :]) ** 2).sum(axis=1)
    centres = centres[np.lexsort((centres[:, 1], centres[:, 0], away))]
    best: tuple[int, int, int, int] | None = None
    for first in range(0, len(centres), FIT_CHUNK):
        chunk = centres[first : first + FIT_CHUNK]
        fits, rows, columns = search.clear(chunk, offsets, need)
        for index in np.flatnonzero(fits):
            on = (rows[index] >= 0) & (rows[index] < search.height) & (columns[index] >= 0)
            on &= columns[index] < search.width
            gap = sum(
                int(near[rows[index][on], columns[index][on]].min()) for near in touch.nearness
            )
            if best is None or (gap, first + int(index)) < best[:2]:
                best = (gap, first + int(index), int(chunk[index][0]), int(chunk[index][1]))
    return None if best is None else Placement(best[2], best[3], side)


def fit(  # noqa: PLR0913 - one search: the bounds, the sizes, the places, the sites.
    blocked: NDArray[np.bool_],
    land: NDArray[np.bool_],
    *,
    margin: int = 0,
    most_px: int = 0,
    sites: Sequence[NDArray[np.bool_]] = (),
    open_px: int = 0,
) -> Placement:
    """The largest placement of the mask ``land`` on the canvas of ``blocked`` at which none of its
    land lies on or within ``margin`` pixels of a ``blocked`` pixel or of the canvas's frame, and it
    holds at most ``most_px`` pixels of land (0: no limit); of those, the one centred nearest the
    middle of the open canvas's bounds.

    The mask's land is read in blocks of ``FIT_BLOCK`` pixels (each one grown by a pixel, for the
    bilinear coast): a block's centre must be clear of every blocked pixel by the block's
    half-diagonal on the canvas. The side is found by halving between an eighth of the open
    bounds and the largest the bounds and ``most_px`` allow, the centre among ``FIT_POSITIONS``
    by ``FIT_POSITIONS`` places across the bounds. A land that fits nowhere is refused.

    With ``sites`` (the shores of retained land that the continent must meet) the land is laid
    against them. A block within ``open_px`` of a site need not keep clear of the blocked pixels;
    the centres tried are those that stand a pixel of the land's largest part (``ANCHOR_DEPTH``
    inside its coast) on a place of the first site; of those that fit, the one nearest all the
    sites, then the one nearest the middle, is taken. A land that cannot meet the first site at
    any size is placed as without sites.
    """
    height, width = (int(size) for size in blocked.shape)
    top, bottom, left, right = _bounds(~blocked)
    size = int(land.shape[0])
    total = int(np.count_nonzero(land))
    if not total:
        message = "The fantasy land has no land"
        raise FantasyShapeError(message)
    centre_rows, centre_columns = _land_blocks(land)
    rows_of_land, columns_of_land = np.nonzero(land)
    extent = max(
        int(rows_of_land.max()) - int(rows_of_land.min()) + 1,
        int(columns_of_land.max()) - int(columns_of_land.min()) + 1,
    )
    largest = max(bottom - top, right - left) * size // extent
    if most_px:
        largest = min(largest, math.isqrt(most_px * size * size // total))
    smallest = max(FIT_BLOCK, min(bottom - top, right - left) // 8)

    def clearance(side: int) -> int:
        # the block's half-diagonal on the canvas, with a tenth for the octagonal distance
        return (FIT_BLOCK + 2) * side * 781 // (size * 1000) + 2

    reach = margin + clearance(max(largest, smallest)) + 1
    centres = _centres(top, bottom, left, right)
    search = _Search(
        distance_from(blocked, reach, octagonal=True),
        contact_zone(sites, open_px) if sites else None,
        height,
        width,
    )
    touch = (
        _Touch(
            _anchors(sites[0]),
            _land_anchors(land),
            tuple(distance_from(site, _FAR, octagonal=True) for site in sites),
            np.array([(top + bottom) // 2, (left + right) // 2], dtype=np.int64),
        )
        if sites
        else None
    )

    def found(side: int) -> Placement | None:
        checkpoint()
        need = margin + clearance(side)
        offsets = (
            centre_rows * side // (2 * size) - side // 2,
            centre_columns * side // (2 * size) - side // 2,
        )
        if touch is not None:
            return _touching(search, touch, offsets, need, side, size)
        for first in range(0, len(centres), FIT_CHUNK):
            chunk = centres[first : first + FIT_CHUNK]
            fits = np.flatnonzero(search.clear(chunk, offsets, need)[0])
            if len(fits):
                row, column = chunk[int(fits[0])]
                return Placement(int(row), int(column), side)
        return None

    best = found(smallest)
    if best is None and sites:
        # no site can be met: the land lies where it fits, and a bridge reaches the site
        return fit(blocked, land, margin=margin, most_px=most_px)
    if best is None or smallest > largest:
        raise FantasyShapeError(say("fantasy.no_room"))
    low, high = smallest, largest
    while high - low > max(1, low // 200):
        middle = (low + high + 1) // 2
        placed = found(middle)
        if placed is None:
            high = middle - 1
        else:
            low, best = middle, placed
    return best


def whole_land(
    domain: NDArray[np.bool_],
    seed: int,
    settings: NewWorldSettings,
    sites: Sequence[NDArray[np.bool_]] = (),
) -> NDArray[np.bool_]:
    """The land of the Fantasy world type: the fantasy land of the continent's ``seed`` itself, as
    large as fits the ``domain`` a coast margin from its edge (``fit``), holding at most the
    world's land share (``land_permille``, the location budget's bound), and nothing of it cut:
    the first of its fantasy lands that stands clear of its own picture's frame (``whole_draw``).

    ``sites`` are the shores of retained land the continent must meet (Asia at Sinai, Iberia):
    the land is laid against the first of them, and where it lies within ``contact_px`` of one
    it reaches the retained shore, so that a short bridge, if any, joins the rest."""
    land = mask_land(seed, draft=_drafting.get(), draw=whole_draw(seed))
    if not clear_of_frame(land, 1):
        raise FantasyShapeError(say("fantasy.cut"))
    guard = ~domain
    guard[:, [0, -1]] = True
    most = int(np.count_nonzero(domain)) * settings.land_permille // PERMILLE
    placement = fit(
        guard,
        land,
        margin=settings.coast_margin_px,
        most_px=most,
        sites=[site & domain for site in sites],
        open_px=contact_px(settings.coast_margin_px, settings.location_px),
    )
    del guard
    return _laid_land(
        _signed_distance(land, 2), (int(domain.shape[0]), int(domain.shape[1])), placement
    )


def place(signed: NDArray[np.int64], domain: NDArray[np.bool_], land_permille: int) -> Placement:
    """Where the mask lies on ``domain``'s canvas: centred on the domain's bounds, the square that
    fits them, made larger until the mask's land covers ``land_permille`` of the domain.

    A world with less land than that keeps the mask's whole coast and its relief noise cuts the
    land inside it to the share, into islands where the world type has islands; a world with more
    land is given a larger mask rather than land grown from the mask's coast outwards.
    """
    top, bottom, left, right = _bounds(domain)
    first = min(bottom - top, right - left)
    shape = (int(domain.shape[0]), int(domain.shape[1]))
    sampled = domain[::SEARCH_STEP, ::SEARCH_STEP]
    cells = int(np.count_nonzero(sampled))
    found = Placement((top + bottom) // 2, (left + right) // 2, first)
    while found.side < MAX_GROWTH * first:
        checkpoint()
        laid = _laid(signed, shape, found, SEARCH_STEP)[: sampled.shape[0], : sampled.shape[1]]
        if int(np.count_nonzero((laid >= 0) & sampled)) * PERMILLE >= land_permille * cells:
            break
        found = Placement(found.row, found.column, found.side * (100 + GROWTH_PERCENT) // 100)
    return found


def _unit(laid: NDArray[np.int64], slope: int = SLOPE_PX) -> NDArray[np.int64]:
    """The profile across the fantasy coast in permille: -1000 at the sea's floor, 1000 on the
    plateau."""
    return np.clip(laid, -slope, slope) * PERMILLE // slope


def _top(values: NDArray[np.int64], permille: int) -> int:
    """The value that ``permille`` of ``values`` reach or pass (at least one of them)."""
    count = len(values)
    index = count - max(1, count * permille // PERMILLE)
    return int(np.partition(values, index)[index])


def _largest(land: NDArray[np.bool_]) -> int:
    """The pixels of the largest 4-connected piece of ``land``."""
    if not land.any():
        return 0
    return int(np.bincount(label_components(land.astype(np.int32))[land]).max())


def _plateau(  # noqa: PLR0913 - the relief and a placed outline's density profile.
    relief: NDArray[np.int32],
    domain: NDArray[np.bool_],
    signed: NDArray[np.int64],
    placement: Placement,
    share: int,
    *,
    slope: int = SLOPE_PX,
) -> int:
    """Reduce the plateau only when the blend would join scattered land into a large mass."""
    top, bottom, left, right = _bounds(domain)
    step = max(1, min(bottom - top, right - left) // COARSE_SAMPLES)
    sampled = domain[::step, ::step]
    values = relief[::step, ::step][sampled].astype(np.int64)
    land = np.zeros_like(sampled)

    def largest_share(density: NDArray[np.int64]) -> int:
        land[sampled] = density >= _top(density, share)
        return _largest(land) * PERMILLE // int(np.count_nonzero(land))

    largest = largest_share(values)
    if largest >= GREAT_PERMILLE:
        return GAIN
    cap = GREAT_PERMILLE + (ARCHIPELAGO_PERMILLE - GREAT_PERMILLE) * largest // GREAT_PERMILLE

    rows, columns = sampled.shape
    unit = _unit(
        _laid(signed, (int(domain.shape[0]), int(domain.shape[1])), placement, step), slope
    )
    unit = unit[:rows, :columns][sampled]
    if largest_share(values + unit * GAIN // PERMILLE) <= cap:
        return GAIN
    low, high = 0, GAIN
    while high - low > PLATEAU_TOLERANCE:
        checkpoint()
        middle = (low + high) // 2
        if largest_share(values + unit * middle // PERMILLE) > cap:
            high = middle
        else:
            low = middle
    return low


def prepare_coast(
    domain: NDArray[np.bool_],
    seed: int,
    settings: NewWorldSettings,
    relief: NDArray[np.int32],
    sites: Sequence[NDArray[np.bool_]],
) -> tuple[omerika.Template, int]:
    """Fit the fantasy outline near its required approaches and return its field and land budget.

    At high strength, when the full land budget cannot fit inside the outline, let the outline
    determine how much land the canvas can hold. The normal land budget fades in at lower
    strengths, with the same weight as the outline's contribution to the density.
    """
    land = mask_land(seed, draft=_drafting.get(), draw=whole_draw(seed))
    if not clear_of_frame(land, 1):
        raise FantasyShapeError(say("fantasy.cut"))
    nominal = int(np.count_nonzero(domain)) * settings.land_permille // PERMILLE
    margin = 4 * settings.coast_margin_px + domain.shape[1] * 30 // PERMILLE
    placement = fit(
        ~domain,
        land,
        margin=margin,
        most_px=nominal,
        sites=[site & domain for site in sites if np.any(site & domain)],
        open_px=contact_px(settings.coast_margin_px, settings.location_px),
    )
    land_pixels = int(np.count_nonzero(land))
    outline_area = land_pixels * placement.side**2 // land.shape[0] ** 2
    if 2 * outline_area < nominal:
        # Docking the mask at a narrow corner can leave most of the nominal land outside
        # the model outline. Compare a free fit before accepting that much shrinkage.
        free = fit(~domain, land, margin=margin, most_px=nominal)
        if free.side * 4 > placement.side * 5:
            placement = free
            outline_area = land_pixels * placement.side**2 // land.shape[0] ** 2
    influence = settings.fantasy_permille**2 // PERMILLE
    budget = nominal - min(nominal // 2, max(0, nominal - outline_area)) * influence // PERMILLE
    # The halo gives any extra land the shape of the fitted contour, instead of filling
    # disconnected pieces near the canvas edge after the field has reached its plateau.
    slope = max(SLOPE_PX, 8 * settings.location_px)
    return _outline_field(domain, settings, relief, land, placement, slope=slope), budget


def prepare(
    domain: NDArray[np.bool_],
    seed: int,
    settings: NewWorldSettings,
    relief: NDArray[np.int32],
) -> omerika.Template:
    """The fantasy land of the continent's ``seed`` as a field on the grid of ``STEP`` pixels of
    the ``domain``'s canvas, for ``omerika.add_to`` to the world's own ``relief``. Its plateau is
    the one the world's land allows (``_plateau``), and the strength (``fantasy_permille``) weighs
    it by its square, as Omerika's likeness: the noise loses its say quickly."""
    return _outline_field(domain, settings, relief, mask_land(seed, draft=_drafting.get()))


def _outline_field(  # noqa: PLR0913 - outline placement and its slope on the relief field.
    domain: NDArray[np.bool_],
    settings: NewWorldSettings,
    relief: NDArray[np.int32],
    land: NDArray[np.bool_],
    placement: Placement | None = None,
    *,
    slope: int = SLOPE_PX,
) -> omerika.Template:
    height, width = (int(size) for size in domain.shape)
    top, bottom, left, right = _bounds(domain)
    # Deep enough that the profile's sea floor lies within the mask at its smallest.
    side = min(bottom - top, right - left) if placement is None else placement.side
    size = int(land.shape[0])
    limit = slope * size // side + 2
    if placement is not None:
        # Keep the entire density slope inside the sampled image. A mask can be clear
        # of its frame while its slope still reaches it. Ending that slope at the edge
        # of the image would draw a perfectly straight coast at the edge of the square.
        land = np.pad(land, limit)
        placement = Placement(
            placement.row, placement.column, side + (2 * limit * side + size - 1) // size
        )
    signed = _signed_distance(land, limit)
    if placement is None:
        placement = place(signed, domain, settings.land_permille)
    plateau = _plateau(relief, domain, signed, placement, settings.land_permille, slope=slope)
    unit = _unit(_laid(signed, (height, width), placement, STEP), slope)
    strength = settings.fantasy_permille
    field = unit * (plateau * strength * strength // PERMILLE // PERMILLE) // PERMILLE
    empty = np.zeros(0, dtype=np.int64)
    return omerika.Template(
        field.astype(np.int32), (), (empty, empty), (height, width), promised=False
    )
