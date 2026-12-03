"""Fantasy shapes: a continent's land in the shape of an invented fantasy land (ADR 0014).

The generator's land is the top share of a density field (``rnw.newworld``). With
``new_world.fantasy_permille`` that field also holds the shape of a fantasy land, as Omerika's holds
the Americas' (``rnw.omerika``): the networks of ``rnw.fantasy_land`` make a mask from the
continent's seed, and its signed distance from the coast is added to the field. Everything else is
the world type's: the land share, the noise of its land scale, octaves and persistence that draws
the coast's detail, the centre, the coast margin, the smallest island and lake, and every stage
after the land.

The mask is laid on the continent's canvas as the land editor lays a picture, centred at the
canvas's height. Its coast is moved first to the level that gives the world type's land share, so
that the land grows from the fantasy coast or shrinks to its heart, as the sea would rise or fall
on it, instead of the noise making up the difference far from it. Beside the coast the profile is
linear over ``REACH_PX``: the strength (``fantasy_permille``) is the slope the noise has to
overcome, so at full strength the coast keeps the fantasy land's bays, fjords and capes, and the
noise only roughens it, and less strength gives the noise more of the say.

The mask is the same bit for bit on every machine (``rnw.fantasy_land``); from it everything here is
integer arithmetic, so equal inputs give equal land everywhere.
"""

# NumPy stubs type array comparisons, shapes and tolist() as Any.
# pyright: reportAny=false

from __future__ import annotations

import dataclasses
import threading
from collections import OrderedDict
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from functools import cache
from typing import TYPE_CHECKING, Final

import numpy as np

from rnw import _native, fantasy_land, omerika
from rnw.noise import NOISE_SCALE
from rnw.progress import checkpoint
from rnw.rng import derive_seed
from rnw.topology import euclidean_distance

if TYPE_CHECKING:
    from collections.abc import Generator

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
# The masks kept made in this process (a sketch's land, then its world's, ask for the same one).
KEPT_MASKS: Final[int] = 8
# A land sketch, drawn at an eighth of the map, lays the cascade's first stages only (256 px, a
# third of the time); the upper stages refine that land's coast and keep its shape (ADR 0014).
DRAFT_STAGES: Final[int] = 3


@dataclass(frozen=True, slots=True)
class Placement:
    """Where the mask lies on the canvas: the pixel of its centre and its side, in pixels."""

    row: int
    column: int
    side: int


class FantasyShapeError(ValueError):
    """The fantasy land cannot be made here (no model in this build, or no fused multiply-adds)."""


@cache
def _model() -> fantasy_land.Model:
    return fantasy_land.read()


@cache
def _draft_model() -> fantasy_land.Model:
    model = _model()
    return dataclasses.replace(
        model, side=model.stages[DRAFT_STAGES - 1].size, stages=model.stages[:DRAFT_STAGES]
    )


_drafting: ContextVar[bool] = ContextVar("fantasy_drafting", default=False)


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


_kept: OrderedDict[tuple[int, bool], NDArray[np.bool_]] = OrderedDict()
_kept_lock = threading.Lock()


def mask_land(seed: int, *, draft: bool = False) -> NDArray[np.bool_]:
    """The land of the fantasy mask of a continent's ``seed`` (``fantasy_land.make`` of a seed
    derived from it), or its draft, read-only; the last few are kept."""
    key = (seed, draft)
    with _kept_lock:
        if key in _kept:
            _kept.move_to_end(key)
            return _kept[key]
    try:
        grey = fantasy_land.make(
            _draft_model() if draft else _model(),
            derive_seed(seed, "fantasy-land"),
            tick=lambda _share: checkpoint(),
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


def _laid(
    signed: NDArray[np.int64], shape: tuple[int, int], place: Placement, step: int
) -> NDArray[np.int64]:
    """The mask's signed distance at every ``step`` pixels of a canvas of ``shape`` (and two
    samples beyond, for ``fields.upsample``), in pixels of the canvas: the mask laid at
    ``place``, read bilinearly, and the deepest sea of the mask beyond it. A sample ``(i, j)`` is
    the canvas's pixel ``(i * step, j * step)``."""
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
    out = np.empty((rows, columns), dtype=np.int64)
    deepest = int(signed.min())
    strip = 256
    for first in range(0, rows, strip):
        checkpoint()
        r, rp = row[first : first + strip, None], row_part[first : first + strip, None]
        c, cp = column[None, :], column_part[None, :]
        upper = signed[r, c] * (one - cp) + signed[r, c + 1] * cp
        lower = signed[r + 1, c] * (one - cp) + signed[r + 1, c + 1] * cp
        value = (upper * (one - rp) + lower * rp) >> (2 * FRACTION_BITS)
        inside = row_in[first : first + strip, None] & column_in[None, :]
        out[first : first + strip] = np.where(inside, value, deepest)
    # eighths of a mask pixel to pixels of the canvas
    return out * side // (8 * size)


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


def prepare(domain: NDArray[np.bool_], seed: int, settings: NewWorldSettings) -> omerika.Template:
    """The fantasy land of the continent's ``seed`` as a field on the grid of ``STEP`` pixels of
    the ``domain``'s canvas, for ``omerika.add_to``. The strength (``fantasy_permille``) weighs
    the field by its square, as Omerika's likeness: the noise loses its say quickly."""
    height, width = (int(size) for size in domain.shape)
    land = mask_land(seed, draft=_drafting.get())
    top, bottom, left, right = _bounds(domain)
    # Deep enough that the profile's sea floor lies within the mask at its smallest.
    limit = SLOPE_PX * int(land.shape[0]) // min(bottom - top, right - left) + 2
    signed = _signed_distance(land, limit)
    laid = _laid(signed, (height, width), place(signed, domain, settings.land_permille), STEP)
    unit = np.clip(laid, -SLOPE_PX, SLOPE_PX) * PERMILLE // SLOPE_PX
    del laid
    strength = settings.fantasy_permille
    field = unit * (GAIN * strength * strength // PERMILLE // PERMILLE) // PERMILLE
    empty = np.zeros(0, dtype=np.int64)
    return omerika.Template(
        field.astype(np.int32), (), (empty, empty), (height, width), promised=False
    )
