"""Natural impassable terrain: which locations are wasteland, and of what kind (epoch 64).

Until epoch 63 the wastelands were the highest cells of the relief, so every one was a mountain.
The game's own map has no such rule: of 22,700 land locations 1,800 are impassable, and by
area less than a quarter of them are mountains. The rest is a flat jungle or tundra heart,
a sea of dunes, a plateau of stone, a forested or jungle highland. This module decides which
cells are wasteland once the climate and the vegetation of every cell are known, from three
things the installed game provides (the construction is described in ``docs/terrain-biomes.md``):

* **How much of what, where.** The area that vanilla wastelands of each kind (mountain, hills,
  plateau, flat, dune) cover in each patch of one climate group and one vegetation, as a share
  of that patch's land (``calibrate``). The world's own patches are weighed with those rates and
  the world's wasteland budget is divided between the (climate, vegetation, kind) classes in
  that proportion in epoch 64. From epoch 65 the rates use the area of each ground type and
  their sum over the continent's eligible cells sets its budget.
* **How big a unit is.** Vanilla wastelands are mostly single locations with a heavy tail of
  huge ones. A class draws its units' sizes from the vanilla sizes, in generated cells, and
  grows each unit from a seed. From epoch 65 a mountain unit may grow across climates and
  vegetation and takes one biome for the whole range. Touching cells of one unit carry
  identical attributes and merge into one location (``wastelands``).
* **Where it fits.** A cell can only be a kind that its own ground allows, as the game's
  locations like it vote that ground (``eu5_biomes.vote_grounds``: a mountain wasteland stands
  on mountains, a flat one or dunes on flatland or wetlands), and inside that the seeds and the
  growth prefer what the kind is: dry flat ground for dunes, wet lowland for jungle, cold
  ground for tundra, the highest and roughest ground for mountains. How many of a class's cells
  are at the sea follows the game: its wastelands of a kind touch the sea as often as the land of
  their patches does, times a factor read from the game (``Calibration.shore``).

Nothing is repaired afterwards. A wasteland is only added where every passable cell that
remains still reaches the coast, and a cell whose templates would match no biome of
``biomes.txt`` is no candidate. Coastal cells are planned like any other (a fifth of the game's
wastelands touch the sea, as a fifth of its land does); the strait crossings, which join
passable shores, are planned after this plan, from the cells it left passable. Two kinds of cell
are fixed beforehand: the land that touches a polar edge of the map, which is always impassable,
and the cells the Wall's core runs through (``NewWorld.barrier``), which are its barrier. They
carry the topography their height gives (``legacy_topography``).
"""

# pyright: reportAny=false
from __future__ import annotations

import bisect
import heapq
import itertools
from collections import defaultdict, deque
from dataclasses import dataclass, field
from fractions import Fraction
from typing import TYPE_CHECKING, Final, final

import numpy as np

from rnw.model import CellClass
from rnw.rng import derive_seed, hash_point

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping, Sequence

    from numpy.typing import NDArray

# Mean height (relief units) from which a wasteland is a mountain, and the spread (standard
# deviation of the relief) under which ground is smooth; the epoch 63 rule for the topography
# of a wasteland, kept for the cells the planner does not choose.
MOUNTAIN_FLOOR: Final[int] = 14_000
FLAT_SPREAD: Final[int] = 900
# Most particular kinds first: the dunes take the flattest dry cells before the flat ground does.
KINDS: Final[tuple[str, ...]] = ("dune", "plateau", "flat", "hills", "mountain")
TOPOGRAPHY: Final[dict[str, str]] = {
    "dune": "dune_wasteland",
    "plateau": "plateau_wasteland",
    "flat": "flatland_wasteland",
    "hills": "hills_wasteland",
    "mountain": "mountain_wasteland",
}
# The vanilla topography of a wasteland location, by kind. A mesa is a plateau of rock; the
# marshes, salt pans and atolls are too few for a kind of their own.
VANILLA_KINDS: Final[dict[str, str]] = {
    "dune_wasteland": "dune",
    "plateau_wasteland": "plateau",
    "mesa_wasteland": "plateau",
    "flatland_wasteland": "flat",
    "hills_wasteland": "hills",
    "mountain_wasteland": "mountain",
}
# The kind of wasteland a voted ground allows (the dunes stand on flat ground too).
GROUND_KINDS: Final[dict[str, str]] = {
    "mountains": "mountain",
    "plateau": "plateau",
    "hills": "hills",
    "flatland": "flat",
    "wetlands": "flat",
}
LAND_KINDS: Final[frozenset[CellClass]] = frozenset({CellClass.LAND, CellClass.WASTELAND})
COLD: Final[frozenset[str]] = frozenset({"arctic", "subpolar"})
PPM: Final[int] = 1_000_000
PERMILLE: Final[int] = 1000
# Smaller patches of the game's map give no rate (a few dozen locations: noise, not a share).
MIN_PATCH_PX: Final[int] = 150_000
MIN_GROUND_PX: Final[int] = 20_000
# A class never takes more than this share of the cells that could carry it.
CAPACITY_PERMILLE: Final[int] = 800
ROUNDS: Final[int] = 4
SMOOTHING: Final[int] = 4
NOISE_WEIGHT: Final[int] = 3
MOUNTAIN_NOISE_WEIGHT: Final[int] = 1
# Epoch 65 (``epoch.ADAPTIVE_WASTELANDS``): non-mountain pixel-area rates are scaled to generated
# cell shares; mountain rates are lifted toward continuous impassable ranges.
NON_MOUNTAIN_PERMILLE: Final[int] = 450
MOUNTAIN_RATE_FLOOR: Final[int] = 350_000
MOUNTAIN_RATE_LIFT: Final[int] = 450
MOUNTAIN_RATE_CAP: Final[int] = 950_000
MOUNTAIN_CLASS: Final[Class] = ("", "", "mountain")
NO_FORBIDDEN_BIOMES: Final[frozenset[Triple]] = frozenset()

Patch = tuple[str, str]
Triple = tuple[str, str, str]
Class = tuple[str, str, str]


class WastelandPlanError(ValueError):
    """The wastelands of a plan would break an invariant of the world."""


def legacy_topography(height: int, spread: int) -> str:
    """The topography of a wasteland that the epoch 63 rule gave: by height, then smoothness."""
    if height >= MOUNTAIN_FLOOR:
        return TOPOGRAPHY["mountain"]
    return TOPOGRAPHY["plateau"] if spread < FLAT_SPREAD else TOPOGRAPHY["hills"]


@dataclass(frozen=True, slots=True, eq=False)
class Calibration:
    """What the game's wastelands are like, read from its files.

    ``rates`` is, for a patch (a climate group and a vegetation) and a kind, the part per
    million of the patch's land area that wastelands of the kind cover. ``sizes`` is the sorted
    size in pixels of every vanilla wasteland location of a kind. ``shore`` is how much likelier
    the area of a kind's wastelands is to touch the sea than the land of its own patches is, in
    permille (1000: as likely; see ``calibrate``); a kind with no coast to compare has none.
    ``ground_rates`` uses the area of the corresponding ground type as its denominator.
    ``group_ground_rates`` pools the same ground across vegetation within a climate group.
    """

    rates: Mapping[Class, int]
    sizes: Mapping[str, tuple[int, ...]]
    shore: Mapping[str, int] = field(default_factory=dict[str, int])
    ground_rates: Mapping[Class, int] = field(default_factory=dict[Class, int])
    group_ground_rates: Mapping[tuple[str, str], int] = field(
        default_factory=dict[tuple[str, str], int]
    )


def calibrate(  # noqa: PLR0913 - the calibration reads every attribute of a vanilla location.
    *,
    classes: Sequence[CellClass],
    climate: Sequence[str],
    vegetation: Sequence[str],
    topography: Sequence[str],
    coastal: NDArray[np.bool_],
    pixels: NDArray[np.int64],
    include: NDArray[np.bool_],
    groups: Mapping[str, str],
) -> Calibration:
    """Rates, sizes and coast preferences of the vanilla wastelands among the ``include``
    locations.

    The shore of a kind compares the share of its area that touches the sea (``seen``) with the
    share its own patches' land has (``expected``: each wasteland counts the coastal share of the
    area of its patch), as ``1000 * seen / expected`` in permille.
    """
    area: dict[Patch, int] = defaultdict(int)
    covered: dict[Class, int] = defaultdict(int)
    ground_area: dict[tuple[str, str, str], int] = defaultdict(int)
    group_ground_area: dict[tuple[str, str], int] = defaultdict(int)
    group_covered: dict[tuple[str, str], int] = defaultdict(int)
    sizes: dict[str, list[int]] = defaultdict(list)
    shore: dict[Patch, int] = defaultdict(int)
    wastelands: dict[str, list[tuple[Patch, int]]] = defaultdict(list)
    seen: dict[str, int] = defaultdict(int)
    for index, kind in enumerate(classes):
        size = int(pixels[index])
        if (
            size <= 0
            or not include[index]
            or kind not in LAND_KINDS
            or not climate[index]
            or not vegetation[index]
            or topography[index] == "atoll"
        ):
            continue
        group = groups.get(climate[index], climate[index])
        patch = (group, vegetation[index])
        area[patch] += size
        shore[patch] += size * int(coastal[index])
        name = VANILLA_KINDS.get(topography[index])
        if kind is CellClass.WASTELAND and name is not None:
            ground = "flat" if name == "dune" else name
            ground_area[(*patch, ground)] += size
            group_ground_area[(group, ground)] += size
            covered[(*patch, name)] += size
            group_covered[(group, name)] += size
            sizes[name].append(size)
            wastelands[name].append((patch, size))
            seen[name] += size * int(coastal[index])
        elif kind is CellClass.LAND:
            ground = GROUND_KINDS.get(topography[index], "")
            if ground:
                ground_area[(*patch, ground)] += size
                group_ground_area[(group, ground)] += size
    rates = {
        key: share * PPM // area[(key[0], key[1])]
        for key, share in covered.items()
        if area[(key[0], key[1])] >= MIN_PATCH_PX
    }
    ground_rates = {
        key: share * PPM // ground_area[(key[0], key[1], "flat" if key[2] == "dune" else key[2])]
        for key, share in covered.items()
        if ground_area[(key[0], key[1], "flat" if key[2] == "dune" else key[2])] >= MIN_GROUND_PX
    }
    group_ground_rates = {
        key: share * PPM // group_ground_area[(key[0], "flat" if key[1] == "dune" else key[1])]
        for key, share in group_covered.items()
        if group_ground_area[(key[0], "flat" if key[1] == "dune" else key[1])] >= MIN_GROUND_PX
    }
    lift: dict[str, int] = {}
    for name, found in wastelands.items():
        expected = sum(
            (Fraction(shore[patch] * size, area[patch]) for patch, size in found), Fraction(0)
        )
        if expected:
            lift[name] = int(PERMILLE * Fraction(seen[name]) / expected)
    return Calibration(
        rates,
        {name: tuple(sorted(found)) for name, found in sizes.items()},
        lift,
        ground_rates,
        group_ground_rates,
    )


@dataclass(frozen=True, slots=True, eq=False)
class Terrain:
    """The land cells of a generated world as the planner reads them.

    Arrays and tuples are indexed by cell. ``edges`` joins land cells that touch. ``coastal`` is
    a cell that touches the sea, ``polar`` one that touches a polar edge of the map and
    ``barrier`` one the Wall's core runs through. ``ground`` is the kind of wasteland the voted
    ground of a land cell allows (``GROUND_KINDS``), empty for the other cells. ``rugged`` is how
    broken the ground a cell lies on is, read at one scale whatever the cell's size
    (``eu5_biomes.cell_ruggedness``); the suitability ranks read it. ``spread``, the cell's own
    height spread, grows with the cell (on mountain, hills and plateau ground the larger cells had
    more of it: Spearman 0.18 to 0.34, for ``rugged`` -0.20 to -0.01, on world gady3byywf [V-EXEC
    2026-11-14]), so only the topography of the fixed cells reads it (``legacy_topography``).
    """

    kinds: tuple[CellClass, ...]
    climate: tuple[str, ...]
    vegetation: tuple[str, ...]
    ground: tuple[str, ...]
    height: NDArray[np.int64]
    spread: NDArray[np.int64]
    rugged: NDArray[np.int64]
    pixels: NDArray[np.int64]
    rain: NDArray[np.int64]
    latitude: NDArray[np.int64]
    coastal: NDArray[np.bool_]
    polar: NDArray[np.bool_]
    barrier: NDArray[np.bool_]
    edges: NDArray[np.int64]


@dataclass(frozen=True, slots=True, eq=False)
class WastelandSettings:
    """What the planner is asked: how many cells, and what the game can draw."""

    budget: int
    polar: NDArray[np.bool_]
    barrier: NDArray[np.bool_]
    groups: Mapping[str, str]
    biome_ok: Callable[[str, str, str], bool]
    land_connection: frozenset[int] = frozenset()
    # The land cells a drawing marks as wasteland (epoch 65, ``epoch.DRAWN_WASTELANDS``), by cell;
    # empty when it marks none.
    drawn: NDArray[np.bool_] = field(default_factory=lambda: np.zeros(0, dtype=np.bool_))
    # Adaptive wasteland multiplier in permille (epoch 65, ``epoch.ADAPTIVE_WASTELANDS``;
    # 1000 = natural terrain/climate share); None uses fixed ``budget``.
    scale: int | None = None


@dataclass(frozen=True, slots=True)
class WastelandPlan:
    """The class of every cell after planning, the topography of every wasteland, statistics.

    ``attributes`` is the climate and vegetation of the cells of a drawn wasteland, which take
    those of their whole area so that it is one location (``_Planner._draw``); the other cells
    keep the ones they were voted."""

    kinds: tuple[CellClass, ...]
    topography: dict[int, str]
    stats: dict[str, object]
    attributes: dict[int, tuple[str, str]] = field(default_factory=dict[int, tuple[str, str]])


def great_size(calibration: Calibration) -> int | None:
    """The size, in pixels, of the game's largest wasteland location; None when it has none."""
    return max((size for found in calibration.sizes.values() for size in found), default=None)


def drawn_cells(
    cover: NDArray[np.int64],
    piece: NDArray[np.int64],
    pixels: NDArray[np.int64],
    edges: NDArray[np.int64],
) -> NDArray[np.bool_]:
    """The cells a drawing makes wasteland, from what its wastelands cover of each
    (``landmask.wasteland_cover``: covered pixels, and the drawn piece a cell mostly lies under).

    A drawn piece takes its cells as far as their area makes up the area it covers: by the share
    of each cell it covers, most first, every cell it covers by at least half, and the next ones
    while half of the cell still fits into the area left (at least one cell). A broad area takes
    the cells it covers by half, as it is drawn; a stroke thinner than a cell, which covers few or
    none by half, takes the cells along it that it covers most. Those can lie apart, as several
    wastelands where one was drawn, so the parts are joined, the largest first, along the cells of
    the piece that it covers the most (a cheapest path whose cost is the pixels a cell leaves
    uncovered). Pieces are never joined to each other: two wastelands drawn apart stay apart."""
    count = int(cover.size)
    adjacency: list[list[int]] = [[] for _ in range(count)]
    pairs: list[tuple[int, int]] = edges.tolist()
    for first, second in pairs:
        if first < count and second < count:
            adjacency[first].append(second)
            adjacency[second].append(first)
    chosen = np.zeros(count, dtype=np.bool_)
    members: dict[int, list[int]] = defaultdict(list)
    for cell in np.flatnonzero((piece >= 0) & (cover > 0)).tolist():
        members[int(piece[cell])].append(cell)
    for number in sorted(members):
        cells = members[number]
        inside = set(cells)
        taken = _by_share(cells, cover, pixels)
        _join(taken, inside, adjacency, cover, pixels)
        chosen[sorted(taken)] = True
    return chosen


def _touching(
    cells: Iterable[int], adjacency: list[list[int]], same: Callable[[int, int], bool]
) -> list[list[int]]:
    """``cells`` in pieces whose cells touch and are ``same`` as the piece's first, each piece in
    cell order, the pieces by their first cell."""
    left = set(cells)
    pieces: list[list[int]] = []
    for start in sorted(left):
        if start not in left:
            continue
        left.discard(start)
        piece = [start]
        queue = deque([start])
        while queue:
            for other in adjacency[queue.popleft()]:
                if other in left and same(start, other):
                    left.discard(other)
                    piece.append(other)
                    queue.append(other)
        pieces.append(sorted(piece))
    return pieces


def _cheapest_path(
    main: set[int],
    goals: set[int],
    inside: set[int],
    adjacency: list[list[int]],
    price: Callable[[int], int],
) -> list[int] | None:
    """The cells of the cheapest path from ``main`` to a cell of ``goals`` through ``inside``
    (each cell entered costs ``price``), from the goal back, without the cell of ``main``; None
    when no goal can be reached."""
    cost = dict.fromkeys(main, 0)
    back: dict[int, int] = {}
    heap = [(0, cell) for cell in sorted(main)]
    heapq.heapify(heap)
    while heap:
        spent, cell = heapq.heappop(heap)
        if spent > cost.get(cell, spent):
            continue
        if cell in goals:
            path: list[int] = []
            while cell not in main:
                path.append(cell)
                cell = back[cell]
            return path
        for other in adjacency[cell]:
            step = spent + price(other)
            if other in inside and step < cost.get(other, step + 1):
                cost[other] = step
                back[other] = cell
                heapq.heappush(heap, (step, other))
    return None


def _by_share(cells: list[int], cover: NDArray[np.int64], pixels: NDArray[np.int64]) -> set[int]:
    """The cells of a piece that make up its area, by the share it covers (``drawn_cells``)."""
    area = sum(int(cover[cell]) for cell in cells)
    ranked = sorted(
        cells,
        key=lambda cell: (-Fraction(int(cover[cell]), max(1, int(pixels[cell]))), cell),
    )
    taken: set[int] = set()
    held = 0
    for cell in ranked:
        size = int(pixels[cell])
        if taken and 2 * int(cover[cell]) < size and 2 * held + size > 2 * area:
            break
        taken.add(cell)
        held += size
    return taken


def _join(
    taken: set[int],
    inside: set[int],
    adjacency: list[list[int]],
    cover: NDArray[np.int64],
    pixels: NDArray[np.int64],
) -> None:
    """Join the parts of ``taken`` into one through the cells of ``inside``, in place: from the
    largest part (by pixels; the first cell on a tie) the cheapest path to the nearest other part
    is added, until one part is left or the others cannot be reached inside the piece."""

    def price(cell: int) -> int:
        return max(0, int(pixels[cell]) - int(cover[cell])) + 1

    apart: set[int] = set()
    while True:
        found = [
            set(part)
            for part in _touching(taken, adjacency, lambda _a, _b: True)
            if not apart.intersection(part)
        ]
        if len(found) < 2:  # noqa: PLR2004 - one part is joined.
            return
        main = max(found, key=lambda part: (int(pixels[sorted(part)].sum()), -min(part)))
        path = _cheapest_path(main, taken - main - apart, inside, adjacency, price)
        if path is None:
            # The other parts lie in the piece but apart from this one: each stays as drawn.
            apart |= main
        else:
            taken.update(path)


def _allocate(
    weights: Mapping[Class, int],
    capacity: Mapping[Class, int],
    total: int,
    offset: Fraction,
) -> dict[Class, int]:
    """Divide ``total`` between classes by ``weights``, none above its ``capacity``.

    A class that its capacity bounds keeps the capacity and the rest is divided again between the
    others (exact fractions). The shares are then rounded by systematic sampling from
    ``offset``, so the sum is the total and no share is more than a unit from its fraction.
    """
    share: dict[Class, Fraction] = {}
    active = {key for key, weight in weights.items() if weight > 0 and capacity.get(key, 0) > 0}
    left = Fraction(total)
    while active:
        scale = left / sum(weights[key] for key in active)
        capped = {key for key in active if weights[key] * scale >= capacity[key]}
        if not capped:
            share.update({key: weights[key] * scale for key in active})
            break
        for key in capped:
            share[key] = Fraction(capacity[key])
            left -= capacity[key]
        active -= capped
    out: dict[Class, int] = {}
    cumulative = offset
    for key in sorted(share):
        before = cumulative
        cumulative += share[key]
        out[key] = int(cumulative // 1 - before // 1)
    return out


def _permille_ranks(values: NDArray[np.int64]) -> NDArray[np.int64]:
    """Rank of every value in permille of the count (ties by position)."""
    order = np.argsort(values, kind="stable")
    ranks = np.empty(values.size, dtype=np.int64)
    ranks[order] = np.arange(values.size, dtype=np.int64) * PERMILLE // max(1, values.size)
    return ranks


@final
class _Reach:
    """Which passable cells still reach a coast, asked before a cell becomes impassable."""

    def __init__(self, adjacency: list[list[int]], passable: bytearray, sinks: bytearray) -> None:
        self.adjacency = adjacency
        self.passable = passable
        self.sinks = sinks

    def block(self, cell: int) -> None:
        """Make ``cell`` impassable for good."""
        self.passable[cell] = 0

    def can_block(self, cell: int) -> bool:
        """Whether every passable neighbour of ``cell`` reaches a coast without it."""
        passable = self.passable
        passable[cell] = 0
        try:
            good: set[int] = set()
            return all(
                neighbour in good or self._escapes(neighbour, good)
                for neighbour in self.adjacency[cell]
                if passable[neighbour]
            )
        finally:
            passable[cell] = 1

    def _escapes(self, start: int, good: set[int]) -> bool:
        """Whether a breadth-first walk from ``start`` reaches a coast or a cell known to."""
        seen = {start}
        queue = deque([start])
        while queue:
            cell = queue.popleft()
            if self.sinks[cell] or cell in good:
                good.update(seen)
                return True
            for other in self.adjacency[cell]:
                if self.passable[other] and other not in seen:
                    seen.add(other)
                    queue.append(other)
        return False

    def unreached(self) -> list[int]:
        """The passable cells that reach no coast."""
        seen = bytearray(len(self.passable))
        queue = deque(cell for cell, flag in enumerate(self.sinks) if flag and self.passable[cell])
        for cell in queue:
            seen[cell] = 1
        while queue:
            cell = queue.popleft()
            for other in self.adjacency[cell]:
                if self.passable[other] and not seen[other]:
                    seen[other] = 1
                    queue.append(other)
        return [cell for cell, flag in enumerate(self.passable) if flag and not seen[cell]]


@final
class _Planner:
    """One run of the plan: the state of the cells, the scores and the units grown so far."""

    def __init__(
        self,
        terrain: Terrain,
        calibration: Calibration,
        settings: WastelandSettings,
        seed: int,
    ) -> None:
        self.terrain = terrain
        self.calibration = calibration
        self.settings = settings
        self.key = derive_seed(seed, "natural_wastelands")
        count = len(terrain.kinds)
        self.land = [kind in LAND_KINDS for kind in terrain.kinds]
        adjacency: list[list[int]] = [[] for _ in range(count)]
        pairs: list[tuple[int, int]] = terrain.edges.tolist()
        for first, second in pairs:
            adjacency[first].append(second)
            adjacency[second].append(first)
        self.adjacency = adjacency
        self.wasteland = bytearray(count)
        self.triple: dict[int, Triple] = {}
        self.attributes: dict[int, tuple[str, str]] = {}
        # Drawn cells are impassable from the start; their kind is chosen in ``_draw``. A cell of
        # the overland contact with retained land stays passable, as the plan keeps it.
        drawn = settings.drawn
        self.drawn = bytearray(
            int(
                bool(drawn.size)
                and bool(drawn[cell])
                and self.land[cell]
                and cell not in settings.land_connection
            )
            for cell in range(count)
        )
        for cell in range(count):
            if (
                self.land[cell]
                and not self.drawn[cell]
                and (bool(terrain.polar[cell]) or bool(terrain.barrier[cell]))
            ):
                self._mark(cell, self._legacy(cell))
        passable = bytearray(
            int(self.land[cell] and not self.wasteland[cell] and not self.drawn[cell])
            for cell in range(count)
        )
        sinks = bytearray(
            int(
                bool(passable[cell]) and (terrain.coastal[cell] or cell in settings.land_connection)
            )
            for cell in range(count)
        )
        self.reach = _Reach(self.adjacency, passable, sinks)
        self.free = [
            cell
            for cell in range(count)
            if self.land[cell]
            and not self.wasteland[cell]
            and not self.drawn[cell]
            and cell not in settings.land_connection
        ]
        self.scores: dict[str, NDArray[np.int64]] = {}
        self.pools: dict[Class, list[int]] = {}
        self.members: dict[Class, set[int]] = {}
        # The seeds of a class stand in two strata, the cells at the sea and the others, each best
        # first with a cursor; the share of the class's cells at the sea that the game's
        # wastelands of the kind would have, and how many have been placed so far.
        self.strata: dict[tuple[Class, bool], list[int]] = {}
        self.cursor: dict[tuple[Class, bool], int] = {}
        self.target: dict[Class, Fraction] = {}
        self.placed: dict[Class, int] = defaultdict(int)
        self.at_sea: dict[Class, int] = defaultdict(int)
        self.weights: dict[Class, int] = {}
        self.dead: set[int] = set()
        self.units: list[tuple[str, int]] = []
        self.mean_cell = 1
        self.drawn_stats: dict[str, object] = {}
        self.drawn_budgeted = 0

    def _legacy(self, cell: int) -> Triple:
        terrain = self.terrain
        return (
            terrain.climate[cell],
            terrain.vegetation[cell],
            legacy_topography(int(terrain.height[cell]), int(terrain.spread[cell])),
        )

    def _mark(self, cell: int, triple: Triple) -> None:
        self.wasteland[cell] = 1
        self.triple[cell] = triple

    def run(self, budget: int) -> WastelandPlan:
        """Plan the wastelands for ``budget`` cells beside the Wall's barrier, which counts in it
        (the polar ones come on top). When ``settings.scale`` is set (epoch
        ``ADAPTIVE_WASTELANDS``), the natural budget comes from the world's own terrain and
        climates scaled by ``settings.scale`` permille."""
        terrain = self.terrain
        barrier = sum(1 for cell in self.triple if not terrain.polar[cell])
        free = set(self.free)
        regions = self._regions()
        forced: list[int] = []
        absorbed = 0
        for pocket in self._pockets([cell for cell in self.reach.unreached() if cell in free]):
            joined = self._enclosing(pocket, regions)
            if joined is None:
                forced.extend(pocket)
                continue
            regions[joined].extend(pocket)
            absorbed += len(pocket)
            for cell in pocket:
                self.drawn[cell] = 1
                self.reach.block(cell)
        for cell in forced:
            self._mark(cell, self._legacy(cell))
            self.reach.block(cell)
        drawn = self._draw(regions, absorbed) if regions else 0
        candidates = [cell for cell in self.free if not self.wasteland[cell]]
        scale = self.settings.scale
        fixed = barrier + drawn
        if scale is not None:
            budget = fixed
        placed = 0
        if candidates and (budget > fixed if scale is None else scale > 0):
            self.mean_cell = max(1, int(terrain.pixels[candidates].mean()))
            self._score(candidates)
            self._pool(candidates)
            if scale is None:
                placed = self._divide(budget - fixed)
            else:
                wanted = (sum(self.weights.values()) + PPM // 2) // PPM
                budget = fixed + wanted
                placed = self._place_adaptive(wanted)
        unreached = self.reach.unreached()
        if unreached:
            message = f"The wasteland plan leaves {len(unreached)} cells without a way to a coast"
            raise WastelandPlanError(message)
        return self._result(budget, fixed, len(forced), placed)

    # -- drawn wastelands ----------------------------------------------------------------

    def _regions(self) -> list[list[int]]:
        """The drawn cells in pieces that touch, each in cell order, by its first cell."""
        drawn = [cell for cell, flag in enumerate(self.drawn) if flag]
        return _touching(drawn, self.adjacency, lambda _a, _b: True)

    def _pockets(self, cells: list[int]) -> list[list[int]]:
        """``cells`` (passable cells that reach no coast) in pieces that touch, by first cell."""
        return _touching(cells, self.adjacency, lambda _a, _b: True)

    def _enclosing(self, pocket: list[int], regions: list[list[int]]) -> int | None:
        """The drawn region a pocket shares the most borders with (the first on a tie), or None
        when it touches none: land that a drawing walls off from every coast becomes part of the
        wasteland round it, not a location of its own."""
        owner = {cell: number for number, region in enumerate(regions) for cell in region}
        borders: dict[int, int] = defaultdict(int)
        for cell in pocket:
            for other in self.adjacency[cell]:
                if other in owner:
                    borders[owner[other]] += 1
        if not borders:
            return None
        return min(borders, key=lambda number: (-borders[number], number))

    def _natural_kind(self, cell: int) -> str:
        """The kind of wasteland a cell's own ground and patch give: of the kinds the ground
        allows (dunes on flat ground too), the one the game's wastelands cover most of the patch
        with (the ground's own on a tie)."""
        terrain = self.terrain
        ground = terrain.ground[cell]
        if not ground:
            return VANILLA_KINDS[self._legacy(cell)[2]]
        climate, vegetation = terrain.climate[cell], terrain.vegetation[cell]
        group = self.settings.groups.get(climate, climate)
        allowed = [ground, "dune"] if ground == "flat" else [ground]
        rates = self.calibration.rates
        return max(
            allowed,
            key=lambda kind: (rates.get((group, vegetation, kind), 0), -allowed.index(kind)),
        )

    def _zones(self, region: list[int]) -> list[list[int]]:
        """A drawn region in as few parts as its climates allow.

        The cells of one climate group (``WastelandSettings.groups``: the climates the game draws
        alike) that touch are a zone. A zone smaller than the game's largest wasteland
        (``great_size``) joins the zone it shares the most borders with, smallest first, until
        every zone is that large or one is left: whatever is drawn no larger than the game's
        greatest wasteland is one location, and a larger one keeps apart only a climate that
        alone could be as great (a tundra the size of a Sahara at the end of a desert)."""
        terrain = self.terrain
        groups = self.settings.groups
        label = {cell: groups.get(terrain.climate[cell], terrain.climate[cell]) for cell in region}
        zones = {
            piece[0]: piece
            for piece in _touching(region, self.adjacency, lambda a, b: label[a] == label[b])
        }
        zone_of = {cell: name for name, piece in zones.items() for cell in piece}
        least = great_size(self.calibration)
        pixels = terrain.pixels

        def area(zone: int) -> int:
            return int(pixels[zones[zone]].sum())

        while len(zones) > 1:
            small = [zone for zone in zones if least is None or area(zone) < least]
            if not small:
                break
            zone = min(small, key=lambda name: (area(name), name))
            borders: dict[int, int] = defaultdict(int)
            for cell in zones[zone]:
                for other in self.adjacency[cell]:
                    if other in zone_of and zone_of[other] != zone:
                        borders[zone_of[other]] += 1
            into = min(borders, key=lambda name: (-borders[name], name))
            moved = zones.pop(zone)
            for cell in moved:
                zone_of[cell] = into
            zones[into] = sorted([*zones[into], *moved])
        return [cells for _, cells in sorted(zones.items())]

    def _zone_triple(
        self,
        zone: list[int],
        *,
        kinds: tuple[str, ...] = KINDS,
        forbidden: frozenset[Triple] | set[Triple] = NO_FORBIDDEN_BIOMES,
    ) -> Triple:
        """The one climate, vegetation and topography of a zone, as natural as its cells.

        Each cell has its voted climate and vegetation and the kind its ground gives
        (``_natural_kind``). A candidate is a climate and vegetation that some cell of the zone
        has together, with any kind in ``kinds``; it scores the area that agrees with it in each
        of the three, and the best one outside ``forbidden`` that a biome of ``biomes.txt`` draws
        with materials is chosen (on a tie the one the game has wastelands of in that patch, then
        by name)."""
        terrain = self.terrain
        settings = self.settings
        natural = {cell: self._natural_kind(cell) for cell in zone}
        climates: dict[str, int] = defaultdict(int)
        plants: dict[str, int] = defaultdict(int)
        kind_area: dict[str, int] = defaultdict(int)
        pairs: set[tuple[str, str]] = set()
        for cell in zone:
            size = int(terrain.pixels[cell])
            climates[terrain.climate[cell]] += size
            plants[terrain.vegetation[cell]] += size
            kind_area[natural[cell]] += size
            pairs.add((terrain.climate[cell], terrain.vegetation[cell]))
        ranked = sorted(
            (
                -(climates[climate] + plants[vegetation] + kind_area[kind]),
                -int(
                    self.calibration.rates.get(
                        (settings.groups.get(climate, climate), vegetation, kind), 0
                    )
                    > 0
                ),
                climate,
                vegetation,
                kinds.index(kind),
            )
            for climate, vegetation in pairs
            for kind in kinds
        )
        for _, _, climate, vegetation, index in ranked:
            topography = TOPOGRAPHY[kinds[index]]
            triple = (climate, vegetation, topography)
            if triple not in forbidden and settings.biome_ok(climate, vegetation, topography):
                return triple
        message = (
            f"No biome of the game draws the drawn wasteland at cell {zone[0]} "
            f"({len(zone)} cells; climates {sorted(climates)}, vegetation {sorted(plants)})"
        )
        raise WastelandPlanError(message)

    def _draw(self, regions: list[list[int]], absorbed: int) -> int:
        """Make the drawn regions wastelands, each zone one location; the count of their cells
        that the budget holds (those at a polar edge come on top of it, as before)."""
        terrain = self.terrain
        zones = 0
        sizes: list[int] = []
        for region in regions:
            for zone in self._zones(region):
                triple = self._zone_triple(zone)
                zones += 1
                sizes.append(int(terrain.pixels[zone].sum()))
                for cell in zone:
                    self._mark(cell, triple)
                    self.attributes[cell] = (triple[0], triple[1])
        cells = [cell for region in regions for cell in region]
        self.drawn_stats = {
            "cells": len(cells),
            "regions": len(regions),
            "zones": zones,
            "absorbed": absorbed,
            "largest_px": sorted(sizes, reverse=True)[:8],
            "great_px": great_size(self.calibration) or 0,
        }
        self.drawn_budgeted = sum(1 for cell in cells if not terrain.polar[cell])
        self.drawn_stats["budgeted"] = self.drawn_budgeted
        return self.drawn_budgeted

    # -- scores --------------------------------------------------------------------------

    def _score(self, candidates: list[int]) -> None:
        """How well each cell suits each kind, in permille (0 to 1000), over the candidates."""
        terrain = self.terrain
        cells = np.array(candidates, dtype=np.int64)
        height, rugged = terrain.height[cells], terrain.rugged[cells]
        smooth = PERMILLE - _permille_ranks(rugged)
        dry = PERMILLE - _permille_ranks(terrain.rain[cells])
        wet = _permille_ranks(terrain.rain[cells])
        cold = _permille_ranks(terrain.latitude[cells])
        vegetation = np.array([terrain.vegetation[cell] for cell in candidates])
        freezing = np.array(
            [
                self.settings.groups.get(terrain.climate[c], terrain.climate[c]) in COLD
                for c in candidates
            ]
        )
        prior = np.where(
            vegetation == "desert",
            dry,
            np.where(vegetation == "jungle", wet, np.where(freezing, cold, PERMILLE // 2)),
        )
        physical = {
            "dune": (smooth + dry) // 2,
            "plateau": _permille_ranks(height - 3 * rugged),
            "flat": (2 * smooth + prior) // 3,
            "hills": _permille_ranks(rugged),
            "mountain": _permille_ranks(height + 2 * rugged),
        }
        count = len(terrain.kinds)
        adaptive = self.settings.scale is not None
        for kind, values in physical.items():
            noise = self._regional(kind, cells, count)
            weight = MOUNTAIN_NOISE_WEIGHT if adaptive and kind == "mountain" else NOISE_WEIGHT
            full = np.zeros(count, dtype=np.int64)
            full[cells] = ((PERMILLE - weight * 100) * values + weight * 100 * noise) // PERMILLE
            self.scores[kind] = full

    def _regional(self, kind: str, cells: NDArray[np.int64], count: int) -> NDArray[np.int64]:
        """A smooth noise over the candidates: districts that favour a kind more than others."""
        key = derive_seed(self.key, "region", kind)
        field = np.zeros(count, dtype=np.int64)
        field[cells] = [hash_point(key, int(cell), 0) % PERMILLE for cell in cells.tolist()]
        edges = self.terrain.edges
        inside = np.zeros(count, dtype=bool)
        inside[cells] = True
        edges = edges[inside[edges[:, 0]] & inside[edges[:, 1]]] if edges.size else edges
        degree = np.bincount(edges.ravel(), minlength=count).astype(np.int64)
        for _ in range(SMOOTHING):
            total = field * 2
            np.add.at(total, edges[:, 0], field[edges[:, 1]])
            np.add.at(total, edges[:, 1], field[edges[:, 0]])
            field = total // (2 + degree)
        return _permille_ranks(field[cells])

    # -- classes -------------------------------------------------------------------------

    def _effective_rate(self, climate: str, vegetation: str, kind: str) -> int:
        """Expected wasteland share (in PPM of cells of ``kind``'s ground) for ``(climate,
        vegetation, kind)`` under the active adaptive rules."""
        group = self.settings.groups.get(climate, climate)
        base = self.calibration.ground_rates.get((group, vegetation, kind), 0)
        if kind != "mountain":
            if not base:
                base = self.calibration.rates.get((group, vegetation, kind), 0)
            return base * NON_MOUNTAIN_PERMILLE // PERMILLE
        if not base:
            base = self.calibration.group_ground_rates.get((group, "mountain"), 0)
        if not base:
            base = self.calibration.rates.get((group, vegetation, "mountain"), 0)
        if not base:
            return 0
        floored = max(base, MOUNTAIN_RATE_FLOOR)
        return min(
            MOUNTAIN_RATE_CAP,
            floored + (MOUNTAIN_RATE_CAP - floored) * MOUNTAIN_RATE_LIFT // PERMILLE,
        )

    def _cell_kind_rates(self, cell: int, scale: int) -> list[tuple[str, int]]:
        """Scaled adaptive wasteland shares (in PPM) allowed for ``cell`` by its ground and
        biomes, capped at 100% per cell."""
        terrain = self.terrain
        ground = terrain.ground[cell]
        if not ground:
            return []
        climate, vegetation = terrain.climate[cell], terrain.vegetation[cell]
        allowed = ("flat", "dune") if ground == "flat" else (ground,)
        rates: list[tuple[str, int]] = []
        total = 0
        for kind in allowed:
            if not self.settings.biome_ok(climate, vegetation, TOPOGRAPHY[kind]):
                continue
            rate = self._effective_rate(climate, vegetation, kind) * scale // PERMILLE
            if rate > 0:
                rates.append((kind, rate))
                total += rate
        if total > PPM:
            rates = [(kind, rate * PPM // total) for kind, rate in rates]
        return [(kind, rate) for kind, rate in rates if rate > 0]

    def _pool(self, candidates: list[int]) -> None:
        """The cells that each class may take, best first."""
        terrain = self.terrain
        groups = self.settings.groups
        scale = self.settings.scale
        found: dict[Class, list[int]] = defaultdict(list)
        weights: dict[Class, int] = defaultdict(int)
        if scale is None:
            area: dict[Patch, int] = defaultdict(int)
            for cell in range(len(terrain.kinds)):
                if self.land[cell]:
                    area[(terrain.climate[cell], terrain.vegetation[cell])] += int(
                        terrain.pixels[cell]
                    )
            for cell in candidates:
                climate, vegetation = terrain.climate[cell], terrain.vegetation[cell]
                ground = terrain.ground[cell]
                for kind in KINDS:
                    if kind != ground and not (kind == "dune" and ground == "flat"):
                        continue
                    rate = self.calibration.rates.get(
                        (groups.get(climate, climate), vegetation, kind), 0
                    )
                    if rate > 0 and self.settings.biome_ok(climate, vegetation, TOPOGRAPHY[kind]):
                        klass = (climate, vegetation, kind)
                        found[klass].append(cell)
                        weights[klass] = rate * area[(climate, vegetation)]
        else:
            for cell in candidates:
                climate, vegetation = terrain.climate[cell], terrain.vegetation[cell]
                for kind, rate in self._cell_kind_rates(cell, scale):
                    klass = MOUNTAIN_CLASS if kind == "mountain" else (climate, vegetation, kind)
                    found[klass].append(cell)
                    weights[klass] += rate
        self.weights = weights
        for klass, cells in found.items():
            score = self.scores[klass[2]]
            cells.sort(key=lambda cell, score=score: (-int(score[cell]), cell))
            self.pools[klass] = cells
            self.members[klass] = set(cells)
            near = [cell for cell in cells if terrain.coastal[cell]]
            self.strata[(klass, True)] = near
            self.strata[(klass, False)] = [cell for cell in cells if not terrain.coastal[cell]]
            self.cursor[(klass, True)] = self.cursor[(klass, False)] = 0
            # The cells at the sea are that share of the class's candidates; the game's
            # wastelands of the kind are ``shore`` times as likely to be there as its land is.
            base = Fraction(len(near), len(cells))
            lift = self.calibration.shore.get(klass[2])
            self.target[klass] = base if lift is None else min(Fraction(1), base * lift / PERMILLE)

    def _divide(self, wanted: int) -> int:
        """Place ``wanted`` cells: a first division by the weights, then rounds for the rest."""
        placed = 0
        for number in range(ROUNDS):
            short = wanted - placed
            if short <= 0:
                break
            capacity = {
                klass: self._room(klass) * CAPACITY_PERMILLE // PERMILLE
                if number == 0
                else self._room(klass)
                for klass in self.pools
            }
            offset = Fraction(hash_point(self.key, number, 1) % PPM, PPM)
            quotas = _allocate(self.weights, capacity, short, offset)
            now = sum(self._place(klass, quotas[klass]) for klass in self._order(quotas))
            if not now:
                break
            placed += now
        return placed

    def _place_adaptive(self, wanted: int) -> int:
        """Keep any shortfall local to its terrain instead of spending it in another biome."""
        capacity = {klass: len(cells) for klass, cells in self.pools.items()}
        offset = Fraction(hash_point(self.key, 0, 1) % PPM, PPM)
        quotas = _allocate(self.weights, capacity, wanted, offset)
        return sum(self._place(klass, quotas[klass]) for klass in self._order(quotas))

    def _order(self, quotas: Mapping[Class, int]) -> list[Class]:
        return sorted((klass for klass, quota in quotas.items() if quota > 0), key=_by_kind)

    def _room(self, klass: Class) -> int:
        """How many cells of the class are still free and may be taken."""
        return sum(
            1 for cell in self.pools[klass] if not self.wasteland[cell] and cell not in self.dead
        )

    # -- units ---------------------------------------------------------------------------

    def _draw_size(self, kind: str) -> int:
        """The size, in cells, of a unit of ``kind``.

        A generated cell is several times a vanilla location, so what carries over is where the
        area lies: a vanilla wasteland pixel is drawn at random and the size of its location,
        in cells, is the unit's (small locations hold little of the area and rarely come up).
        """
        sizes = self.calibration.sizes.get(kind, ())
        if not sizes:
            return 1
        total = sum(sizes)
        point = hash_point(self.key, 100 + KINDS.index(kind), len(self.units)) % total
        size = sizes[bisect.bisect_right(list(itertools.accumulate(sizes)), point)]
        return max(1, (size + self.mean_cell // 2) // self.mean_cell)

    def _place(self, klass: Class, quota: int) -> int:
        placed = 0
        while placed < quota:
            seed = self._next_seed(klass)
            if seed is None:
                break
            size = min(quota - placed, self._draw_size(klass[2]))
            unit = (
                self._grow_mountain(seed, size)
                if klass == MOUNTAIN_CLASS
                else self._grow(klass, seed, size)
            )
            self.units.append((klass[2], len(unit)))
            self.placed[klass] += len(unit)
            self.at_sea[klass] += sum(1 for cell in unit if self.terrain.coastal[cell])
            placed += len(unit)
        return placed

    def _next_seed(self, klass: Class) -> int | None:
        """The best cell of the class that can still be wasteland, or None.

        The stratum is the one the class is behind in: a seed at the sea while fewer of the cells
        placed so far lie there than the class's share, else one away from it. This holds the
        share whatever the units grow into, and takes the other stratum when one has no seed left.
        """
        behind = self.at_sea[klass] < self.target[klass] * (self.placed[klass] + 1)
        for coastal in (behind, not behind):
            seed = self._pop(klass, coastal=coastal)
            if seed is not None:
                return seed
        return None

    def _pop(self, klass: Class, *, coastal: bool) -> int | None:
        pool = self.strata[(klass, coastal)]
        topography = TOPOGRAPHY[klass[2]]
        terrain = self.terrain
        while self.cursor[(klass, coastal)] < len(pool):
            cell = pool[self.cursor[(klass, coastal)]]
            self.cursor[(klass, coastal)] += 1
            triple = (
                (terrain.climate[cell], terrain.vegetation[cell], topography)
                if klass == MOUNTAIN_CLASS
                else (klass[0], klass[1], topography)
            )
            if self._admissible(cell, triple, frozenset()):
                return cell
        return None

    def _admissible(self, cell: int, triple: Triple, unit: frozenset[int] | set[int]) -> bool:
        """Whether ``cell`` may join a unit: free, not touching another unit of the same
        attributes (the two would merge into one location of unbounded size), and not the last
        way of any passable cell to a coast."""
        if self.wasteland[cell] or cell in self.dead:
            return False
        for other in self.adjacency[cell]:
            if other not in unit and self.triple.get(other) == triple:
                return False
        if not self.reach.can_block(cell):
            self.dead.add(cell)
            return False
        return True

    def _grow_mountain(self, seed: int, size: int) -> set[int]:
        """A mountain unit from ``seed`` across climate and vegetation borders, up to ``size``
        cells, unified onto one biome triple that touches no wasteland of the same triple."""
        terrain = self.terrain
        topography = TOPOGRAPHY["mountain"]
        score = self.scores["mountain"]
        members = self.members[MOUNTAIN_CLASS]
        unit: set[int] = {seed}
        pairs: set[Patch] = {(terrain.climate[seed], terrain.vegetation[seed])}
        forbidden = {self.triple[other] for other in self.adjacency[seed] if other in self.triple}
        self.wasteland[seed] = 1
        self.reach.block(seed)
        frontier: list[tuple[int, int]] = []

        def push(cell: int) -> None:
            for other in self.adjacency[cell]:
                if other in members and other not in unit:
                    heapq.heappush(frontier, (-int(score[other]), other))

        push(seed)
        while len(unit) < size and frontier:
            _, cell = heapq.heappop(frontier)
            if cell in unit or self.wasteland[cell] or cell in self.dead:
                continue
            cand_pairs = pairs | {(terrain.climate[cell], terrain.vegetation[cell])}
            cand_forbidden = forbidden | {
                self.triple[other]
                for other in self.adjacency[cell]
                if other not in unit and other in self.triple
            }
            if not any((cl, vg, topography) not in cand_forbidden for cl, vg in cand_pairs):
                continue
            if not self.reach.can_block(cell):
                self.dead.add(cell)
                continue
            self.wasteland[cell] = 1
            self.reach.block(cell)
            unit.add(cell)
            pairs = cand_pairs
            forbidden = cand_forbidden
            push(cell)
        triple = self._zone_triple(sorted(unit), kinds=("mountain",), forbidden=forbidden)
        for cell in unit:
            self._mark(cell, triple)
            self.attributes[cell] = (triple[0], triple[1])
        return unit

    def _grow(self, klass: Class, seed: int, size: int) -> set[int]:
        """A unit from ``seed``: the best neighbours of its cells, up to ``size`` cells."""
        triple = (klass[0], klass[1], TOPOGRAPHY[klass[2]])
        score = self.scores[klass[2]]
        members = self.members[klass]
        unit: set[int] = {seed}
        self._take(seed, triple)
        frontier: list[tuple[int, int]] = []

        def push(cell: int) -> None:
            for other in self.adjacency[cell]:
                if other in members and other not in unit:
                    heapq.heappush(frontier, (-int(score[other]), other))

        push(seed)
        while len(unit) < size and frontier:
            _, cell = heapq.heappop(frontier)
            if cell in unit or not self._admissible(cell, triple, unit):
                continue
            self._take(cell, triple)
            unit.add(cell)
            push(cell)
        return unit

    def _take(self, cell: int, triple: Triple) -> None:
        self._mark(cell, triple)
        self.reach.block(cell)

    # -- result --------------------------------------------------------------------------

    def _result(self, budget: int, fixed: int, forced: int, placed: int) -> WastelandPlan:
        """The plan; ``fixed`` is the cells of the budget taken before it was divided (the Wall's
        barrier and the drawn wastelands)."""
        terrain = self.terrain
        kinds = tuple(
            (CellClass.WASTELAND if self.wasteland[cell] else CellClass.LAND)
            if self.land[cell]
            else kind
            for cell, kind in enumerate(terrain.kinds)
        )
        topography = {cell: triple[2] for cell, triple in self.triple.items()}
        by_kind: dict[str, int] = defaultdict(int)
        for name, cells in self.units:
            by_kind[name] += cells
        sizes = sorted((cells for _, cells in self.units), reverse=True)
        stats: dict[str, object] = {
            "budget": budget,
            "polar": sum(1 for cell in self.triple if terrain.polar[cell]),
            "barrier": fixed - self.drawn_budgeted,
            "at_sea": sum(
                1
                for cell in self.triple
                if terrain.coastal[cell]
                and not terrain.polar[cell]
                and not terrain.barrier[cell]
                and not self.drawn[cell]
            ),
            "unreachable_forced": forced,
            "planned": placed,
            "shortfall": max(0, budget - fixed - placed),
            "by_kind": dict(by_kind),
            "units": len(sizes),
            "largest_units": sizes[:8],
        }
        if self.drawn_stats:
            stats["drawn"] = self.drawn_stats
        return WastelandPlan(kinds, topography, stats, dict(self.attributes))


def _by_kind(klass: Class) -> tuple[int, str, str]:
    return KINDS.index(klass[2]), klass[0], klass[1]


def plan_wastelands(
    terrain: Terrain, calibration: Calibration, settings: WastelandSettings, *, seed: int
) -> WastelandPlan:
    """Decide which land cells are wasteland, and of what kind, for a world of ``terrain``.

    Polar cells, the Wall's barrier and painted wastelands are fixed first. The legacy budget
    counts the barrier. With ``settings.scale``, the remaining cells set the natural budget.
    """
    return _Planner(terrain, calibration, settings, seed).run(settings.budget)
