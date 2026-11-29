"""A generated sea cell that touches only retained coast, taken off it.

A vanilla land location has one port, and it stays with the sea zone the game gave it. A generated
sea cell that touches such a location and no land of its own cannot be given a port, and
``rnw.ports.settle_seas`` could only fold it along the water into the nearest cell that has one:
beside a coast of small islets in generated water that made a snake of a dozen cells (fourteen
and seven cells on the first two composed worlds measured). The pixels of the cell along that
coast go instead to the retained water that already lies beside it: the zone grows by a band along
the shore, as the game's own zones ring their islets, and the cell no longer touches the land.

Game-independent: the arrays are a window of the generated labels (``-1`` where the game's map
stays), the game's labels under it, and two flags per game label.
"""

# NumPy stubs type array comparisons, shapes and tolist() as Any.
# pyright: reportAny=false

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

import numpy as np

from rnw.topology import label_components

if TYPE_CHECKING:
    from numpy.typing import NDArray

# How wide a band of the cell along the land may be taken, in pixels, tried in this order: the
# first width that reaches every pixel that touches the land.
WIDTHS: Final[tuple[int, ...]] = (8, 16, 32, 64)
# A cell that would lose more than this share of its pixels (permille) is left as it is.
MAX_SHARE_PERMILLE: Final[int] = 300
PERMILLE: Final[int] = 1000


@dataclass(frozen=True, slots=True, eq=False)
class Trim:
    """Pixels of a window that go to a label of the game's map: rows, columns and labels."""

    rows: NDArray[np.int64]
    columns: NDArray[np.int64]
    labels: NDArray[np.int32]


def _neighbours(array: NDArray[np.int32], fill: int) -> list[NDArray[np.int32]]:
    """The four neighbours of every pixel (up, down, left, right), ``fill`` beyond the edge."""
    padded = np.pad(array, 1, constant_values=fill)
    return [padded[:-2, 1:-1], padded[2:, 1:-1], padded[1:-1, :-2], padded[1:-1, 2:]]


def _lowest_neighbour(given: NDArray[np.int32]) -> NDArray[np.int32]:
    """The lowest label among the four neighbours that have one (``-1`` where none has)."""
    best = np.full(given.shape, -1, dtype=np.int32)
    for near in _neighbours(given, -1):
        better = (near >= 0) & ((best < 0) | (near < best))
        best = np.where(better, near, best)
    return best


def _grown(seed: NDArray[np.bool_], inside: NDArray[np.bool_], steps: int) -> NDArray[np.bool_]:
    """``seed`` grown by ``steps`` four-neighbour steps through ``inside``."""
    grown = seed.copy()
    for _ in range(steps):
        reach = np.zeros_like(grown)
        for near in _neighbours(grown.astype(np.int32), 0):
            reach |= near > 0
        grown |= reach & inside
    return grown


def trim_cell(
    generated: NDArray[np.int32],
    vanilla: NDArray[np.int32],
    cell: int,
    held: NDArray[np.bool_],
    water: NDArray[np.bool_],
) -> Trim | None:
    """The band of ``cell`` along the land of ``held`` labels, with the retained water it goes to.

    ``generated`` is the window of generated labels (``-1`` where the game's map stays) and
    ``vanilla`` the game's labels under it; ``held`` and ``water`` flag the game labels of the
    land the cell may not touch and of the retained water that may take its pixels. Every pixel
    of the cell that touches the land goes, with the pixels of the same band up to a width, to the
    lowest-numbered water that reaches it through the band, so the water stays one piece. None
    when no width reaches every pixel that touches the land, or the cell would lose more than
    ``MAX_SHARE_PERMILLE`` of its pixels or fall apart.
    """
    mine = generated == cell
    contact = np.zeros(mine.shape, dtype=np.bool_)
    receiver = np.full(mine.shape, -1, dtype=np.int32)
    for near_cell, near_label in zip(
        _neighbours(generated, 0), _neighbours(vanilla, 0), strict=True
    ):
        kept = mine & (near_cell < 0)
        contact |= kept & held[near_label]
        found = kept & water[near_label]
        receiver = np.where(
            found & ((receiver < 0) | (near_label < receiver)), near_label, receiver
        )
    if not contact.any():
        return None
    total = int(mine.sum())
    for width in WIDTHS:
        band = _grown(contact, mine, width - 1)
        given = np.where(band & (receiver >= 0), receiver, -1).astype(np.int32)
        while True:
            reach = band & (given < 0) & (_lowest_neighbour(given) >= 0)
            if not reach.any():
                break
            given = np.where(reach, _lowest_neighbour(given), given)
        if (contact & (given < 0)).any():
            continue
        taken = given >= 0
        rest = mine & ~taken
        if not rest.any() or int(taken.sum()) * PERMILLE > total * MAX_SHARE_PERMILLE:
            continue
        parts = label_components(np.where(rest, 0, -1).astype(np.int32))
        if np.unique(parts[rest]).size != 1:
            continue
        rows, columns = np.nonzero(taken)
        return Trim(rows.astype(np.int64), columns.astype(np.int64), given[rows, columns])
    return None
