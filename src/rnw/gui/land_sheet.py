"""What the land editor draws with: the kinds (sea, land, mountains, highlands, lowlands, lake,
wasteland), how each is shown, the rules of terrain and the shape of a dab.

This is the classic window's twin of ``desktop/src/lib/landEditor.ts``. The drawing itself, in
layers, with the tools that change it and the undo of every change, is ``rnw.gui.land_layers``.
Nothing here touches Qt.
"""

# NumPy stubs type array arithmetic, indexing and boolean masks as Any.
# pyright: reportAny=false

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

import numpy as np

from rnw.landmask import HIGHLANDS, KINDS, LAKE, LAND, LOWLANDS, MOUNTAINS, SEA, WASTELAND

if TYPE_CHECKING:
    from numpy.typing import NDArray

__all__ = [
    "DEFAULT_RULE",
    "GROUND",
    "HIGHLANDS",
    "KINDS",
    "LAKE",
    "LAND",
    "LOWLANDS",
    "MAX_SIZE",
    "MIN_SIZE",
    "MOUNTAINS",
    "SEA",
    "SHOWN",
    "TERRAIN",
    "WASTELAND",
    "Box",
    "Rule",
    "disc",
]

MIN_SIZE: Final[int] = 1
MAX_SIZE: Final[int] = 64
# What the editor shows for each kind (the sea lets the area under it show): red, green, blue,
# alpha. The colours of the Tauri editor.
SHOWN: Final[NDArray[np.uint8]] = np.array(
    [
        (0, 0, 0, 0),
        (118, 166, 92, 240),
        (128, 98, 78, 245),
        (214, 176, 80, 240),
        (176, 218, 150, 235),
        (64, 128, 214, 245),
        (150, 112, 156, 245),
    ],
    dtype=np.uint8,
)
# The kinds that are ground: terrain is painted on these, a lake or the sea over them.
GROUND: Final[NDArray[np.bool_]] = np.array([False, True, True, True, True, False, True])
# The kinds that mark the kind of ground, painted only on ground when asked. A wasteland is
# ground of its own: the generator gives it the biome of its place.
TERRAIN: Final[tuple[int, ...]] = (MOUNTAINS, HIGHLANDS, LOWLANDS, WASTELAND)


@dataclass(frozen=True, slots=True)
class Box:
    """A box of pixels, both corners inside it."""

    x0: int
    y0: int
    x1: int
    y1: int

    def union(self, other: Box) -> Box:
        return Box(
            min(self.x0, other.x0),
            min(self.y0, other.y0),
            max(self.x1, other.x1),
            max(self.y1, other.y1),
        )


@dataclass(frozen=True, slots=True)
class Rule:
    """How a stroke treats what is under it."""

    # Terrain is painted on ground only, never on sea or lakes.
    terrain_on_ground: bool = True
    # Shapes are filled, or only their outline (as thick as the brush).
    filled: bool = True


DEFAULT_RULE: Final[Rule] = Rule()


def disc(size: int) -> NDArray[np.bool_]:
    """A round dab ``size`` pixels across, as a square mask of ``reach * 2 + 1`` pixels."""
    radius = (size - 1) / 2
    reach = math.ceil(radius)
    limit = (radius + 0.5) ** 2
    offsets = np.arange(-reach, reach + 1)
    return (offsets[:, np.newaxis] ** 2 + offsets[np.newaxis, :] ** 2) <= limit
