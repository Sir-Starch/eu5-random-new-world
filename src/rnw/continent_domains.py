"""Shared ownership plan for the geography of a world with selected continents."""

# NumPy stubs type boolean indexing and reductions as Any.
# pyright: reportAny=false

from __future__ import annotations

import heapq
from dataclasses import dataclass, replace
from itertools import pairwise
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

import numpy as np

from rnw import epoch, landprogress
from rnw.eu5_canvas import (
    NEW_WORLD,
    SLIT_RADIUS,
    CanvasError,
    roll_for,
    select_canvas,
    thin_arms,
)
from rnw.eu5_pacific import IslandGroup, ocean_island_groups
from rnw.islands import Footprint
from rnw.model import CellClass
from rnw.progress import checkpoint
from rnw.rng import SplitMix64, derive_seed
from rnw.settings import PRESETS, REGIONAL_PRESETS, NewWorldSettings
from rnw.topology import (
    adjacency_lengths,
    adjacency_pairs,
    distance_from,
    label_components,
    nearest_label,
    unpack_pairs,
)
from rnw.watersheds import DENSITY_STEP

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence

    from numpy.typing import NDArray

    from rnw.eu5_canvas import Canvas
    from rnw.eu5_map import Eu5Map

REFERENCE_WIDTH: Final[int] = 16_384
BAND_ROWS: Final[int] = 256
RETAINED_SHORE_PX: Final[int] = 160
CONTINENTAL_SHORE_AREA_PX: Final[int] = 131_072
OCEAN_GRID_COLUMNS: Final[int] = 512
OPEN_OCEAN_BAND_PX: Final[int] = 1850
PACIFIC_SHELF_PX: Final[int] = 2750
ISLAND_POOL: Final[int] = 8  # Coast and offshore water radius, in ocean grid columns.
# In a shared world no regional shelf gets more than this fraction of the full
# map as new ocean. Existing land is always taken in full.
SHARED_OCEAN_DIVISOR: Final[int] = 6
AFRICA_LAND_CHANCE: Final[int] = 40
ARABIAN_FRONTIER_WATERS: Final[frozenset[str]] = frozenset({"red_sea_area", "arabian_area"})
EUROPE_STRAIT_CHANCE: Final[int] = 35
EUROPE_STRAIT_GAP: Final[int] = 7
_STRAIT_LANDING: Final[int] = 2
# Where the owner allows Africa to join Iberia by land (no strait), the chance in a hundred that
# a seed does; it rules out the strait of that seed.
IBERIA_LAND_CHANCE: Final[int] = 35
IBERIA_REGION: Final[str] = "iberia_region"
# The Balearic Islands lie in the region, but joining Africa to them leaves the Mediterranean open.
IBERIA_ISLANDS: Final[frozenset[str]] = frozenset({"balearics_area"})
# A seeded stretch of shore is wide enough to try several landings a location apart.
IBERIAN_SHORE_PX: Final[int] = 180
IBERIAN_REACH_PX: Final[int] = 1120
# Earlier epochs join at the existing Strait of Gibraltar.
IBERIA_LINK_AREAS: Final[frozenset[str]] = frozenset({"andalusia_area", "granada_area"})
OCEAN_SPECK_PX: Final[int] = 1024
AFRICAN_NORTH_REACH_PX: Final[int] = 512
# Open water nearer to retained Eurasian land than to any generated continent stays
# Eurasian when Eurasian land lies within this reach on both sides of it along some
# line, as in a bay or a passage between shores. Open ocean stays generated.
EURASIAN_SPAN_PX: Final[int] = 1100
# Sight lines as (rows, columns) per step; slanted ones catch a passage between two
# shores that no row, column or diagonal joins, such as south of Greenland.
EURASIAN_LINES: Final[tuple[tuple[int, int], ...]] = (
    (0, 1),
    (1, 0),
    (1, 1),
    (1, -1),
    (1, 2),
    (1, -2),
    (2, 1),
    (2, -1),
)
# Fixed sea positions of the War of the Straits, the Battle of Lepanto and
# the installed exploration test. Their retained coasts keep these anchors.
NAVAL_ANCHORS: Final[frozenset[str]] = frozenset(
    {"cape_lecton", "dardanelles", "gulf_patras", "favaritx_cape"}
)
SLIT_ROWS: Final[int] = 512


@dataclass(frozen=True, slots=True)
class Continent:
    key: str
    preset: str
    ocean_band_px: int | None = None
    island_band_px: int = 224

    def geography(self, preset: str | None = None) -> NewWorldSettings:
        """A supported preset expressed at this continent's shore scale."""
        name = self.preset if preset is None else preset
        if name not in PRESETS:
            message = f"Unknown land preset {name}"
            raise CanvasError(message)
        settings = PRESETS[name].new_world
        _validate_geography(self, settings)
        if self.ocean_band_px is None:
            return settings
        return replace(settings, ocean_band_px=self.ocean_band_px, expand_oceans=0)


CONTINENTS: Final[Mapping[str, Continent]] = MappingProxyType(
    {
        region.key: region
        for region in (
            Continent(NEW_WORLD, "continents"),
            Continent("africa", *REGIONAL_PRESETS["africa"]),
            Continent("oceania", *REGIONAL_PRESETS["oceania"]),
        )
    }
)


AFRICA: Final[str] = "africa"
AFRICA_NUMBER: Final[int] = tuple(CONTINENTS).index(AFRICA)
# How far a plan has come (``rnw.landprogress``, 0 to 1) at the end of its stages, from their
# measured share of its time (the whole map's: about nine seconds, most of them the shared water).
PLAN_CLAIMS_DONE: Final[float] = 0.005
PLAN_SHARED_DONE: Final[float] = 0.69
PLAN_CLAIMED_DONE: Final[float] = 0.76
PLAN_SLITS_DONE: Final[float] = 0.94


def retired_atlantic_islands(game_map: Eu5Map, generated: Collection[str]) -> NDArray[np.bool_]:
    """The small islands the game files under the open Atlantic between the two continents."""
    if NEW_WORLD not in generated or AFRICA not in generated:
        return np.zeros(len(game_map.classes), dtype=bool)
    return np.fromiter(
        (
            continent == "atlantic_ocean_continent"
            and kind in {CellClass.LAND, CellClass.WASTELAND}
            for continent, kind in zip(game_map.continents, game_map.classes, strict=True)
        ),
        dtype=bool,
    )


def _release_atlantic_island_sites(game_map: Eu5Map, generated: Collection[str]) -> Eu5Map:
    """Let the surrounding sea claims cover old sites without a guard or a placement group."""
    retired = retired_atlantic_islands(game_map, generated)
    if not retired.any():
        return game_map
    return replace(
        game_map,
        classes=tuple(
            CellClass.SEA if island else kind
            for kind, island in zip(game_map.classes, retired.tolist(), strict=True)
        ),
    )


def _validate_geography(continent: Continent, settings: NewWorldSettings) -> None:
    if continent.key != NEW_WORLD and (
        settings.landform or settings.template_permille or settings.keep_geography
    ):
        message = "The Wall, Omerika and keeping vanilla geography are American options"
        raise CanvasError(message)


@dataclass(frozen=True, slots=True, eq=False)
class Domain:
    """A wrapped window with exclusive replacement pixels in its part of the map."""

    continent: Continent
    first_column: int
    map_width: int
    mask: NDArray[np.bool_]
    footprint: NDArray[np.bool_]
    first_row: int = 0
    # Local pixels where generated land can meet passable retained terrain.
    land_interface: NDArray[np.bool_] | None = None
    vanilla_asia_interface: NDArray[np.bool_] | None = None
    # Dry land of the eligible retained neighbor throughout the regional window.
    contact_land: NDArray[np.bool_] | None = None
    legacy_canvas: Canvas | None = None
    join_asia: bool = False
    # Where generated land can meet passable Iberia, when Africa joins it by land.
    iberia_interface: NDArray[np.bool_] | None = None
    join_iberia: bool = False
    # 1 keeps water at the European shore, 2 admits an African landing.
    strait: NDArray[np.uint8] | None = None
    require_strait: bool = False
    # Retained non-joinable dry land and islands that coasts and bridges must keep clear of.
    protected_land: NDArray[np.bool_] | None = None
    # Retained Mediterranean sea basin outside the domain when Gibraltar is joined by land.
    mediterranean_water: NDArray[np.bool_] | None = None
    island_sites: tuple[tuple[int, int, int], ...] = ()
    shared_ocean: bool = False
    north_water_rows: int = 0
    groups: tuple[IslandGroup, ...] = ()
    footprints: tuple[Footprint, ...] = ()

    def spans(self) -> tuple[tuple[slice, slice], ...]:
        """Regional and world column spans in west-to-east order."""
        width = int(self.mask.shape[1])
        first = min(width, self.map_width - self.first_column)
        initial = (slice(0, first), slice(self.first_column, self.first_column + first))
        if first == width:
            return (initial,)
        return (initial, (slice(first, width), slice(0, width - first)))

    @property
    def rows(self) -> slice:
        return slice(self.first_row, self.first_row + self.mask.shape[0])

    @property
    def seam(self) -> int | None:
        """Local column of the global wrap, when it lies inside the strip."""
        column = self.map_width - self.first_column
        return column if column < self.mask.shape[1] else None

    @property
    def watershed_seam(self) -> int | None:
        """The display cut when it lies within or exactly at an edge of the window."""
        if self.first_column == 0:
            return 0
        column = self.map_width - self.first_column
        return column if column <= self.mask.shape[1] else None


def _membership(game_map: Eu5Map, continent: str) -> NDArray[np.bool_]:
    return np.fromiter((name == continent for name in game_map.continents), dtype=bool)


def iberian_mainland(game_map: Eu5Map) -> NDArray[np.bool_]:
    """The locations of the Iberian peninsula (the game's ``iberia_region`` but for its islands);
    none where the map has not read its regions."""
    if not game_map.regions:
        return np.zeros(len(game_map.keys), dtype=bool)
    return np.fromiter(
        (
            region == IBERIA_REGION and area not in IBERIA_ISLANDS
            for region, area in zip(game_map.regions, game_map.areas, strict=True)
        ),
        dtype=bool,
        count=len(game_map.regions),
    )


def iberian_link_land(game_map: Eu5Map) -> NDArray[np.bool_]:
    """The locations of the peninsula a land bridge from Africa may meet (``IBERIA_LINK_AREAS``);
    none where the map has not read its areas."""
    mainland = iberian_mainland(game_map)
    if not game_map.areas:
        return mainland
    on_strait = np.fromiter(
        (area in IBERIA_LINK_AREAS for area in game_map.areas),
        dtype=bool,
        count=len(game_map.areas),
    )
    return mainland & on_strait


def location_pixels(game_map: Eu5Map) -> NDArray[np.int64]:
    """The pixels of every location of the installed map, counted a strip of rows at a time."""
    total = np.zeros(len(game_map.keys), dtype=np.int64)
    for first in range(0, int(game_map.labels.shape[0]), BAND_ROWS):
        checkpoint()
        total += np.bincount(
            game_map.labels[first : first + BAND_ROWS].ravel(), minlength=total.size
        )[: total.size]
    return total


def contact_sizes(game_map: Eu5Map, domain: Domain) -> NDArray[np.int32] | None:
    """The size, in pixels, of the retained passable location that every pixel of the domain's
    ``contact_land`` belongs to; 0 on every other pixel. None where the domain has no retained
    land beside it.

    These are the sizes the generated cells that touch retained land are graded from
    (``watersheds.contact_anchors``, epoch 65, ``epoch.CONTACT_SIZES``): the game's own locations
    at the edge of the generated land, whole as the map has them, not cut at the window. Retained
    land that is not passable (the wastelands, the impassable mountains) has no size to follow.
    """
    if domain.contact_land is None:
        return None
    pixels = location_pixels(game_map)
    passable = np.fromiter((kind is CellClass.LAND for kind in game_map.classes), dtype=bool)
    sizes = np.zeros(domain.contact_land.shape, dtype=np.int32)
    local = _read(game_map.labels[domain.rows], domain.first_column, int(sizes.shape[1]))
    for first in range(0, int(sizes.shape[0]), BAND_ROWS):
        rows = slice(first, first + BAND_ROWS)
        held = domain.contact_land[rows] & passable[local[rows]]
        sizes[rows] = np.where(held, pixels[local[rows]], 0)
    return sizes


def _coastal_claim(
    claim: NDArray[np.bool_], footprint: NDArray[np.bool_], marine: NDArray[np.bool_]
) -> NDArray[np.bool_]:
    """Keep claimed waters connected to the selected land, the sea margin or a map edge."""
    labels = label_components((claim | marine).astype(np.int32))
    open_ = np.zeros(int(labels.max()) + 1, dtype=bool)
    open_[labels[footprint]] = True
    for border in (labels[0], labels[-1], labels[:, 0], labels[:, -1]):
        open_[border] = True
    return claim & open_[labels]


def _legacy_domain(
    game_map: Eu5Map, settings: NewWorldSettings, algorithm: int = epoch.CURRENT
) -> Domain:
    canvas = select_canvas(
        game_map,
        settings.ocean_band_px,
        expanded=bool(settings.expand_oceans or settings.landform),
        algorithm=algorithm,
    )
    if canvas.template is None:
        message = "The American canvas has no vanilla footprint"
        raise CanvasError(message)
    return Domain(
        CONTINENTS[NEW_WORLD],
        int(canvas.world_column(0)),
        int(game_map.labels.shape[1]),
        canvas.mask,
        canvas.template,
        legacy_canvas=canvas,
    )


def _extent(used: NDArray[np.bool_], reach: int) -> tuple[int, int]:
    """Find the shortest wrapped column interval with enough padding for the shore."""
    roll = roll_for(used)
    columns = np.flatnonzero(np.roll(used, roll))
    if not columns.size:
        message = "A selected continent has no land footprint"
        raise CanvasError(message)
    first = max(0, int(columns[0]) - reach)
    stop = min(used.size, int(columns[-1]) + reach + 1)
    if stop - first >= used.size:
        message = "A selected continent leaves no open cut for its geography strip"
        raise CanvasError(message)
    return (first - roll) % used.size, stop - first


def _read[Pixel: np.generic](labels: NDArray[Pixel], first: int, width: int) -> NDArray[Pixel]:
    """Borrow an unwrapped window or copy only the two required pieces across the seam."""
    stop = first + width
    if stop <= labels.shape[1]:
        return labels[:, first:stop]
    return np.concatenate((labels[:, first:], labels[:, : stop - labels.shape[1]]), axis=1)


@dataclass(frozen=True, slots=True, eq=False)
class OceanClaims:
    """One coarse, wrapped claim for every open-water block in the map."""

    owners: NDArray[np.int8]
    step: int
    islands: tuple[tuple[int, int, int], ...] = ()
    # Square blocks of `step` pixels that retained Eurasian land reaches first.
    eurasian: NDArray[np.bool_] | None = None
    # First pixel row Africa may claim; its land and its water both stop above it.
    north_africa: int = 0
    # Blocks of the claim grid that Africa would have taken above that row.
    reserved: NDArray[np.bool_] | None = None

    def rows(self, rows: NDArray[np.int64]) -> NDArray[np.int64]:
        return rows // (2 * self.step)

    def columns(self, columns: NDArray[np.int64]) -> NDArray[np.int64]:
        return columns // self.step


@dataclass(frozen=True, slots=True, eq=False)
class SharedWater:
    """The preserved Eurasian waters and the continental claims around them."""

    owners: NDArray[np.int8]
    north_africa: int
    groups: tuple[tuple[int, IslandGroup], ...]


def ocean_speck_limit(width: int) -> int:
    return max(1, OCEAN_SPECK_PX * width**2 // REFERENCE_WIDTH**2)


def _continental_cores(
    game_map: Eu5Map, sea: NDArray[np.bool_]
) -> tuple[NDArray[np.bool_], NDArray[np.int8]]:
    """Keep substantial land with its own region; the shelf owns outlying islets."""
    numbers = {name: index for index, name in enumerate(CONTINENTS)}
    kinds = np.array([numbers.get(name, -1) for name in game_map.continents], dtype=np.int8)
    kinds[sea] = -1
    original = kinds[game_map.labels]
    land = original >= 0
    parts = label_components(original.astype(np.int32), wrap_x=True)
    area = np.bincount(parts[land], minlength=int(parts.max()) + 1)
    minimum = max(
        1, CONTINENTAL_SHORE_AREA_PX * game_map.labels.shape[1] ** 2 // REFERENCE_WIDTH**2
    )
    original[(area < minimum)[parts]] = -1
    return kinds >= 0, original


def _connect_owners(owners: NDArray[np.int8]) -> NDArray[np.int8]:
    """Grow each main canvas over adjacent unconnected fragments."""
    parts = label_components(owners.astype(np.int32), wrap_x=True)
    count = int(parts.max()) + 1
    values = np.full(count, -1, dtype=np.int8)
    sizes = np.zeros(count, dtype=np.int64)
    for first in range(0, len(parts), BAND_ROWS):
        rows = slice(first, first + BAND_ROWS)
        block = parts[rows]
        values[block] = owners[rows]
        sizes += np.bincount(block.ravel(), minlength=count)
    connected = np.full(count, -1, dtype=np.int8)
    for number in range(len(CONTINENTS)):
        candidates = np.flatnonzero(values == number)
        if candidates.size:
            connected[candidates[np.argmax(sizes[candidates])]] = number
    pairs, lengths = adjacency_lengths(parts, wrap_x=True)
    links: dict[int, list[tuple[int, int]]] = {}
    for (first, second), length in zip(unpack_pairs(pairs), lengths.tolist(), strict=True):
        if values[first] >= 0 and values[second] >= 0:
            links.setdefault(first, []).append((second, length))
            links.setdefault(second, []).append((first, length))
    heap = [
        (-length, int(connected[cell]), other)
        for cell in np.flatnonzero(connected >= 0).tolist()
        for other, length in links.get(cell, ())
    ]
    heapq.heapify(heap)
    while heap:
        _, number, cell = heapq.heappop(heap)
        if connected[cell] >= 0:
            continue
        connected[cell] = number
        for other, length in links.get(cell, ()):
            if connected[other] < 0:
                heapq.heappush(heap, (-length, number, other))
    return connected[parts]


def _own_enclosed_specks(
    owners: NDArray[np.int8], specks: NDArray[np.bool_], parts: NDArray[np.int32]
) -> NDArray[np.int8]:
    """Give a water speck to the one canvas that wholly surrounds it.

    A speck inside replaced land is part of that land's canvas, so its location is
    not cut. A speck that touches retained land or water stays with the retained map.
    """
    combined = np.empty(owners.shape, dtype=np.int32)
    for first in range(0, len(owners), BAND_ROWS):
        rows = slice(first, first + BAND_ROWS)
        combined[rows] = np.where(specks[rows], parts[rows] + len(CONTINENTS) + 1, owners[rows] + 1)
    around: dict[int, set[int]] = {}
    for first, second in unpack_pairs(adjacency_pairs(combined, wrap_x=True)):
        for speck, other in ((first, second), (second, first)):
            if speck > len(CONTINENTS) >= other:
                around.setdefault(speck, set()).add(other)
    del combined
    lookup = np.full(int(parts.max()) + 1, -1, dtype=np.int8)
    for speck, neighbours in around.items():
        if len(neighbours) == 1 and 0 not in neighbours:
            lookup[speck - len(CONTINENTS) - 1] = min(neighbours) - 1
    for first in range(0, len(owners), BAND_ROWS):
        rows = slice(first, first + BAND_ROWS)
        owners[rows] = np.where(specks[rows], lookup[parts[rows]], owners[rows])
    return owners


def _rejoin_fragments(
    labels: NDArray[np.int32],
    claimed: NDArray[np.int8],
    connected: NDArray[np.int8],
    solid: NDArray[np.bool_],
) -> NDArray[np.int8]:
    """Settle the fragments that touch no canvas through retained water.

    Replaced land is removed whole. A small fragment of a location whose body lies in a canvas
    stays out of it, among the retained waters round it, and the export gives it to them
    (``continent_world.absorb_land_fragments``): left with the canvas it would stand as a
    generated location of a few pixels with no neighbour. Any other fragment stays with the
    canvas that claimed it, and a larger location stranded wholly there is a planning error
    rather than a hole to leave quietly.
    """
    count = int(labels.max()) + 1
    limit = ocean_speck_limit(labels.shape[1])
    owned = np.zeros(count, dtype=np.int64)
    stranded = np.zeros(count, dtype=np.int64)
    for first in range(0, len(labels), BAND_ROWS):
        rows = slice(first, first + BAND_ROWS)
        block = labels[rows]
        owned += np.bincount(block[connected[rows] >= 0], minlength=count)
        stranded += np.bincount(
            block[(claimed[rows] >= 0) & (connected[rows] < 0)], minlength=count
        )
    whole = (stranded > 0) & (owned == 0)
    if np.any(stranded[whole] >= limit):
        message = "A generated location is stranded among retained waters"
        raise CanvasError(message)
    # The land of a location that has a body in a canvas; its stranded pieces are the fragments.
    bodied = solid & (owned > 0)
    land = np.zeros(labels.shape, dtype=bool)
    for first in range(0, len(labels), BAND_ROWS):
        rows = slice(first, first + BAND_ROWS)
        land[rows] = (claimed[rows] >= 0) & (connected[rows] < 0) & bodied[labels[rows]]
    if land.any():
        parts = label_components(land.astype(np.int32), wrap_x=True)
        sizes = np.bincount(parts[land])
        land &= (sizes < limit)[parts]
        del parts
    for first in range(0, len(labels), BAND_ROWS):
        rows = slice(first, first + BAND_ROWS)
        back = (claimed[rows] >= 0) & (connected[rows] < 0) & ~land[rows]
        connected[rows] = np.where(back, claimed[rows], connected[rows])
    return connected


def _eurasian_waters(
    game_map: Eu5Map, claims: OceanClaims, sea: NDArray[np.bool_], generated: Collection[str]
) -> NDArray[np.bool_]:
    """Open-ocean locations at least half enclosed by Eurasian shores and joined to them.

    A location the enclosure marks but that reaches no retained Eurasian location
    through other marked ones would be an isolated vanilla zone in generated water.
    """
    near, reserved = claims.eurasian, claims.reserved
    count = len(game_map.keys)
    if near is None or reserved is None:
        return np.zeros(count, dtype=bool)
    labels = game_map.labels
    columns = np.arange(labels.shape[1], dtype=np.int64)
    taken = np.zeros(count, dtype=np.int64)
    held = np.zeros(count, dtype=np.int64)
    total = np.zeros(count, dtype=np.int64)
    for first in range(0, len(labels), BAND_ROWS):
        stop = min(first + BAND_ROWS, len(labels))
        block = labels[first:stop]
        rows = np.arange(first, stop, dtype=np.int64)
        kept = reserved[np.ix_(claims.rows(rows), claims.columns(columns))]
        reached = near[np.ix_(rows // claims.step, columns // claims.step)] | kept
        total += np.bincount(block.ravel(), minlength=count)
        taken += np.bincount(block[reached], minlength=count)
        held += np.bincount(block[kept], minlength=count)
    open_water = np.fromiter(
        (name.endswith("_ocean_continent") for name in game_map.continents), dtype=bool
    )
    # Water filed under Africa is only withheld where its northern limit denied it, never
    # where Eurasian shores merely enclose it: Africa keeps its share of the Mediterranean.
    african = np.fromiter((name == "africa" for name in game_map.continents), dtype=bool)
    marked = (
        sea & (total > 0) & ((open_water & (2 * taken >= total)) | (african & (2 * held >= total)))
    )
    retained = np.fromiter(
        (
            bool(name) and name not in generated and not name.endswith("_ocean_continent")
            for name in game_map.continents
        ),
        dtype=bool,
    )
    links: dict[int, list[int]] = {}
    joined: list[int] = []
    for first, second in unpack_pairs(adjacency_pairs(labels, wrap_x=True)):
        for cell, other in ((first, second), (second, first)):
            if marked[cell]:
                if retained[other]:
                    joined.append(cell)
                elif marked[other]:
                    links.setdefault(cell, []).append(other)
    reached = np.zeros(count, dtype=bool)
    while joined:
        cell = joined.pop()
        if not reached[cell]:
            reached[cell] = True
            joined.extend(links.get(cell, ()))
    return reached


def _coastal_zones(game_map: Eu5Map, sea: NDArray[np.bool_]) -> NDArray[np.bool_]:
    """The sea zones the game files under a continent, not under an ocean."""
    return sea & np.fromiter(
        (bool(name) and not name.endswith("_ocean_continent") for name in game_map.continents),
        dtype=bool,
    )


def _released_coasts(
    game_map: Eu5Map,
    kept: NDArray[np.bool_],
    selected: Collection[str],
    spared: Collection[str],
) -> NDArray[np.int8]:
    """The continent that takes each kept coastal zone whose only shore is replaced land.

    The game files some coastal zones under a continent that stays (the Red Sea and the
    Gulf of Aden under Asia, the delta mouths under Asia, Morocco's under Europe) although
    they wash the shores of a continent that is replaced. Kept whole, such a zone would
    face the generated water along the replaced coast, whose outline is then the border of
    a vanilla location in open water, and the islets of the replaced land inside it would
    stand as tiny generated enclaves. A zone that touches replaced land and no retained
    land goes to the canvas of the continent whose land it touches most (the lower number
    on a tie), whole; a zone that also touches a retained shore stays. ``spared`` names the
    zones the plan keeps for their ships. The result is that continent's number in
    ``CONTINENTS`` for each such zone and -1 for every other location.
    """
    classes = game_map.classes
    numbers = {key: number for number, key in enumerate(CONTINENTS)}
    named = np.fromiter((bool(name) for name in game_map.continents), dtype=bool)
    chosen = np.fromiter((name in selected for name in game_map.continents), dtype=bool)
    solid = np.fromiter(
        (kind not in {CellClass.SEA, CellClass.LAKE} for kind in classes), dtype=bool
    )
    owner = np.fromiter((numbers.get(name, -1) for name in game_map.continents), dtype=np.int8)
    replaced = solid & chosen
    retained = solid & named & ~chosen
    touching = np.zeros((len(kept), len(CONTINENTS)), dtype=np.int64)
    retained_front = np.zeros(len(kept), dtype=bool)
    for first, second in unpack_pairs(adjacency_pairs(game_map.labels, wrap_x=True)):
        for zone, other in ((first, second), (second, first)):
            if kept[zone]:
                if replaced[other]:
                    touching[zone, owner[other]] += 1
                retained_front[zone] |= retained[other]
    held = np.fromiter((key in spared for key in game_map.keys), dtype=bool)
    released = kept & touching.any(axis=1) & ~retained_front & ~held
    return np.where(released, touching.argmax(axis=1), -1).astype(np.int8)


def _arabian_frontier(
    game_map: Eu5Map, sea: NDArray[np.bool_], spared: Collection[str]
) -> NDArray[np.bool_]:
    """Sea between the African and Arabian mainlands that Africa can reshape."""
    areas = getattr(game_map, "areas", ())
    if not areas:
        return np.zeros_like(sea)
    return sea & np.fromiter(
        (
            area in ARABIAN_FRONTIER_WATERS and key not in spared
            for area, key in zip(areas, game_map.keys, strict=True)
        ),
        dtype=bool,
    )


def _shared_water(  # noqa: PLR0913 - the map, shared claims and coastal exceptions.
    game_map: Eu5Map,
    claims: OceanClaims,
    sea: NDArray[np.bool_],
    selected: Collection[str],
    retained_tolls: Collection[str],
    *,
    arabian_frontier: NDArray[np.bool_],
) -> SharedWater:
    selected_land, cores = _continental_cores(game_map, sea)
    landprogress.report(0.14)
    eurasian = _eurasian_waters(game_map, claims, sea, CONTINENTS)
    landprogress.report(0.28)
    kept = sea & np.array(
        [
            continent not in selected
            and (
                not continent.endswith("_ocean_continent")
                or key in retained_tolls
                or key in NAVAL_ANCHORS
            )
            for key, continent in zip(game_map.keys, game_map.continents, strict=True)
        ],
        dtype=bool,
    ) | (sea & eurasian)
    result = np.full(len(sea), -1, dtype=np.int8)
    result[arabian_frontier] = AFRICA_NUMBER
    groups = ocean_island_groups(game_map)
    members = np.zeros(len(sea), dtype=bool)
    for group in groups:
        members[list(group.locations)] = True
    island_rows, island_columns = np.nonzero(members[game_map.labels])
    values = game_map.labels[island_rows, island_columns]
    owner = claims.owners[claims.rows(island_rows), claims.columns(island_columns)]
    found: list[tuple[int, IslandGroup]] = []
    for group in groups:
        votes = owner[np.isin(values, group.locations)]
        chosen = int(np.bincount(votes).argmax())
        whole = [*group.locations, *group.zones]
        result[whole] = chosen
        kept[whole] = False
        found.append((chosen, group))
    kept &= _released_coasts(game_map, kept, selected, {*retained_tolls, *NAVAL_ANCHORS}) < 0
    # The installed open-ocean colours include a few disconnected specks
    # inside retained land. Keep their ownership, and let the identity pass
    # handle each original remainder rather than generating isolated ports.
    landprogress.report(0.34)
    water = sea[game_map.labels]
    parts = label_components(water.astype(np.int32), wrap_x=True)
    counts = np.bincount(parts[water], minlength=int(parts.max()) + 1)
    specks = water & (counts < ocean_speck_limit(game_map.labels.shape[1]))[parts]
    labels = game_map.labels
    owners = np.full(labels.shape, -1, dtype=np.int8)
    columns = claims.columns(np.arange(labels.shape[1], dtype=np.int64))
    for first in range(0, len(labels), BAND_ROWS):
        stop = min(first + BAND_ROWS, len(labels))
        rows = slice(first, stop)
        coarse = claims.owners[np.ix_(claims.rows(np.arange(first, stop, dtype=np.int64)), columns)]
        block = labels[rows]
        water_or_land = (sea | selected_land)[block] & ~(kept[block] | specks[rows])
        belongs = np.where(cores[rows] >= 0, cores[rows], coarse)
        owners[rows] = np.where(
            result[block] >= 0, result[block], np.where(water_or_land, belongs, -1)
        )
    landprogress.report(0.67)
    owners = _own_enclosed_specks(owners, specks, parts)
    landprogress.report(0.75)
    owners = _rejoin_fragments(
        labels,
        owners,
        _connect_owners(owners),
        np.fromiter(
            (kind not in {CellClass.SEA, CellClass.LAKE} for kind in game_map.classes), dtype=bool
        ),
    )
    resolved: list[tuple[int, IslandGroup]] = []
    for _, group in found:
        picked = np.isin(values, group.locations)
        here = np.unique(owners[island_rows[picked], island_columns[picked]])
        if here.size != 1:
            message = "An installed ocean island group crosses disconnected canvases"
            raise CanvasError(message)
        if here[0] >= 0:
            resolved.append((int(here[0]), group))
    return SharedWater(owners, claims.north_africa, tuple(resolved))


def _pacific_shelf(mainland: NDArray[np.bool_], seed: int) -> NDArray[np.bool_]:
    """Put the shelf's centreline out in the Pacific.

    Its displacement varies with latitude and seed, and its ocean budget stays shared.
    """
    rows, columns = mainland.shape
    rnd = SplitMix64(derive_seed(seed, "continental_shelf"))
    bands = np.linspace(0, rows - 1, 6, dtype=np.int64)
    offsets = [-(15 + rnd.below(40)) for _ in bands]
    shift = np.zeros(rows, dtype=np.int64)
    for i, (a, b) in enumerate(pairwise(bands.tolist())):
        if a < b:
            shift[a:b] = offsets[i] + (np.arange(b - a) * (offsets[i + 1] - offsets[i]) // (b - a))
    shift[-1] = offsets[-1]
    return mainland[np.arange(rows)[:, None], (np.arange(columns) - shift[:, None]) % columns]


def _enclosed_claims(
    game_map: Eu5Map,
    sea: NDArray[np.bool_],
    solid: NDArray[np.bool_],
    selected: Collection[str],
    sample: NDArray[np.int32],
) -> NDArray[np.bool_]:
    """The blocks of the claim grid inside the whole locations that retained shores enclose."""
    step = game_map.labels.shape[1] // OCEAN_GRID_COLUMNS or 1
    square = _eurasian_blocks(game_map, solid, step, selected)
    claims = OceanClaims(
        np.zeros(sample.shape, dtype=np.int8),
        step,
        eurasian=square,
        reserved=np.zeros(sample.shape, dtype=bool),
    )
    return _eurasian_waters(game_map, claims, sea, selected)[sample]


def _ocean_claims(  # noqa: PLR0913, PLR0917 - the map, selection, water, land and retained closed water.
    game_map: Eu5Map,
    selected: Mapping[str, NewWorldSettings],
    sea: NDArray[np.bool_],
    solid: NDArray[np.bool_],
    seed: int | None,
    closed: Collection[str] = (),
) -> OceanClaims:
    """Divide competing ocean claims by distance to substantial land on a shared grid.

    A distant island retains its footprint and a local coast. It cannot reserve an
    ocean sector for its continent. Taller blocks give all continents room towards the
    poles without letting a fringe island dominate a whole latitude band. Africa and
    Oceania leave to the retained map the water that its shores enclose, and Africa
    claims nothing beyond its northern limit.
    """
    labels = game_map.labels
    height, width = labels.shape
    step = max(1, width // OCEAN_GRID_COLUMNS)
    rows = np.minimum(np.arange(0, height, 2 * step, dtype=np.int64) + step, height - 1)
    columns = np.minimum(np.arange(0, width, step, dtype=np.int64) + step // 2, width - 1)
    sample = labels[np.ix_(rows, columns)]
    best = np.full(sample.shape, max(sample.shape) + 1, dtype=np.int32)
    owners = np.full(sample.shape, -1, dtype=np.int8)
    minimum = max(1, CONTINENTAL_SHORE_AREA_PX * width**2 // REFERENCE_WIDTH**2 // (2 * step**2))
    enclosed = _enclosed_claims(game_map, sea, solid, selected, sample)
    north_africa = 0
    for number, key in enumerate(CONTINENTS):
        if key not in selected:
            continue
        land = (_membership(game_map, key) & ~sea)[sample]
        parts = label_components(land.astype(np.int32), wrap_x=True)
        sizes = np.bincount(parts[land], minlength=int(parts.max()) + 1)
        largest = int(sizes.max(initial=0))
        mainland = land & (sizes >= min(largest, minimum))[parts]
        settings = selected[key]
        reach = settings.ocean_band_px
        if key != NEW_WORLD:
            reach = reach * OPEN_OCEAN_BAND_PX // REGIONAL_PRESETS[key][1]
        if key == NEW_WORLD and (settings.expand_oceans or settings.landform):
            reach = max(reach, OPEN_OCEAN_BAND_PX)
        if key == NEW_WORLD and seed is not None and _expanded_america(settings):
            mainland = _pacific_shelf(mainland, seed)
            reach = max(reach, PACIFIC_SHELF_PX)
        radius = reach * width // (REFERENCE_WIDTH * step)
        distance = distance_from(mainland, radius + 1, octagonal=True, wrap_x=True)
        claim = (distance <= radius) & (distance < best)
        if key == AFRICA:
            north_africa = _african_limit(mainland, rows, step, width)
            claim &= (rows - step >= north_africa)[:, None]
        if key != NEW_WORLD:
            claim &= ~enclosed
        owners[claim] = number
        best[claim] = distance[claim]
    if len(selected) > 1:
        quota = sample.size // SHARED_OCEAN_DIVISOR
        marine = sea[sample]
        for number in range(len(CONTINENTS)):
            own = (owners == number) & marine
            scores = best[own]
            if len(scores) > quota:
                # Retire the farthest shell together, so a tied distance never
                # produces a straight row boundary to make a quota exact.
                cutoff = int(np.partition(scores, quota)[quota])
                owners[own & (best >= cutoff)] = -1
    islands = (
        _pacific_islands(
            game_map, sample, owners, rows, columns, step=step, seed=seed, closed=closed
        )
        if seed is not None and {"america", "oceania"}.issubset(selected)
        else ()
    )
    return OceanClaims(owners, step, islands, north_africa=north_africa)


def _expanded_america(settings: NewWorldSettings) -> bool:
    return bool(settings.expand_oceans and not (settings.landform or settings.template_permille))


def _shared_ocean_claims(
    game_map: Eu5Map, sea: NDArray[np.bool_], solid: NDArray[np.bool_], seed: int | None
) -> OceanClaims:
    """Partition every ocean block about the three substantial continental footprints.

    The retained Eurasian land competes for the nearest blocks with a bounded reach,
    so Africa and Oceania cannot dig into its bays and passages. It owns no block
    here; ``_eurasian_waters`` turns this reservation into whole retained locations.
    """
    height, width = game_map.labels.shape
    step = max(1, width // OCEAN_GRID_COLUMNS)
    rows = np.minimum(np.arange(0, height, 2 * step, dtype=np.int64) + step, height - 1)
    columns = np.minimum(np.arange(0, width, step, dtype=np.int64) + step // 2, width - 1)
    sample = game_map.labels[np.ix_(rows, columns)]
    limit = sample.shape[0] + sample.shape[1]
    minimum = max(1, CONTINENTAL_SHORE_AREA_PX * width**2 // REFERENCE_WIDTH**2 // (2 * step**2))
    north_africa = 0
    distances: list[tuple[int, NDArray[np.int32]]] = []
    for number, name in enumerate(CONTINENTS):
        core = _substantial_land(_membership(game_map, name) & ~sea, sample, minimum)
        if not core.any():
            continue
        if name == AFRICA:
            north_africa = _african_limit(core, rows, step, width)
        if seed is not None:
            shift = _shelf_drift(seed, name, len(rows), len(columns))
            core = core[
                np.arange(len(rows))[:, None],
                (np.arange(len(columns)) - shift[:, None]) % len(columns),
            ]
        distances.append((number, distance_from(core, limit, octagonal=True, wrap_x=True)))
    owners = _nearest_core(distances, sample.shape, limit, np.ones(len(rows), dtype=bool))
    held = _nearest_core(distances, sample.shape, limit, rows - step >= north_africa)
    reserved = (owners == AFRICA_NUMBER) & (held != AFRICA_NUMBER)
    return OceanClaims(
        held,
        step,
        eurasian=_eurasian_blocks(game_map, solid, step, CONTINENTS),
        north_africa=north_africa,
        reserved=reserved,
    )


def _african_limit(core: NDArray[np.bool_], rows: NDArray[np.int64], step: int, width: int) -> int:
    """The first pixel row Africa may claim: its northernmost land less its northern reach."""
    first = int(np.flatnonzero(core.any(axis=1))[0])
    return max(0, int(rows[first]) - step - AFRICAN_NORTH_REACH_PX * width // REFERENCE_WIDTH)


def _nearest_core(
    distances: list[tuple[int, NDArray[np.int32]]],
    shape: tuple[int, ...],
    limit: int,
    african: NDArray[np.bool_],
) -> NDArray[np.int8]:
    """The continent whose land is nearest each block; Africa claims only its ``african`` rows."""
    best = np.full(shape, limit + 1, dtype=np.int32)
    owners = np.zeros(shape, dtype=np.int8)
    for number, distance in distances:
        take = distance < best
        if number == AFRICA_NUMBER:
            take &= african[:, None]
        best[take] = distance[take]
        owners[take] = number
    return owners


def _substantial_land(
    land: NDArray[np.bool_], sample: NDArray[np.int32], minimum: int
) -> NDArray[np.bool_]:
    """The sampled land of a continent's largest landmasses, without its outlying islets."""
    main = land[sample]
    parts = label_components(main.astype(np.int32), wrap_x=True)
    sizes = np.bincount(parts[main], minlength=int(parts.max()) + 1)
    return main & (sizes >= min(int(sizes.max()), minimum))[parts]


def _eurasian_blocks(
    game_map: Eu5Map, solid: NDArray[np.bool_], step: int, generated: Collection[str]
) -> NDArray[np.bool_]:
    """Square blocks of water that retained shores enclose, whatever the generated continents.

    Every continent outside ``generated`` is retained land, so Eurasia and an unselected
    Africa enclose water alike.

    The claim grid is twice as coarse in latitude, so its distances would double the
    reach north and south. A square grid keeps the reach the same in every direction.
    A block is enclosed when its nearest land is Eurasian, and Eurasian land lies within
    reach on both sides of it along a row, a column or a diagonal with no generated
    continent's land in the way.
    """
    labels = game_map.labels
    height, width = labels.shape
    rows = np.minimum(np.arange(0, height, step, dtype=np.int64) + step // 2, height - 1)
    columns = np.minimum(np.arange(0, width, step, dtype=np.int64) + step // 2, width - 1)
    sample = labels[np.ix_(rows, columns)]
    limit = sample.shape[0] + sample.shape[1]
    nearest_generated = np.full(sample.shape, limit + 1, dtype=np.int32)
    minimum = max(1, CONTINENTAL_SHORE_AREA_PX * width**2 // REFERENCE_WIDTH**2 // step**2)
    for name in generated:
        core = _substantial_land(_membership(game_map, name) & solid, sample, minimum)
        if core.any():
            nearest_generated = np.minimum(
                nearest_generated, distance_from(core, limit, octagonal=True, wrap_x=True)
            )
    eurasia = np.fromiter(
        (
            bool(name) and name not in generated and not name.endswith("_ocean_continent")
            for name in game_map.continents
        ),
        dtype=bool,
    )
    land = (eurasia & solid)[sample]
    foreign = (_membership_any(game_map, generated) & solid)[sample]
    reach = max(1, EURASIAN_SPAN_PX * width // (REFERENCE_WIDTH * step))
    enclosed = np.zeros(sample.shape, dtype=bool)
    for dy, dx in EURASIAN_LINES:
        enclosed |= _sighted(land, foreign, dy, dx, reach) & _sighted(
            land, foreign, -dy, -dx, reach
        )
    nearest = distance_from(land, limit, octagonal=True, wrap_x=True)
    return enclosed & (nearest <= nearest_generated)


def _membership_any(game_map: Eu5Map, generated: Collection[str]) -> NDArray[np.bool_]:
    """Locations of any generated continent."""
    return np.fromiter((name in generated for name in game_map.continents), dtype=bool)


def _sighted(
    target: NDArray[np.bool_], blocking: NDArray[np.bool_], dy: int, dx: int, reach: int
) -> NDArray[np.bool_]:
    """Blocks with target land within ``reach`` steps in a direction before blocking land."""
    height = target.shape[0]
    found = np.zeros_like(target)
    clear = np.ones_like(target)
    for step in range(1, reach // max(abs(dy), abs(dx)) + 1):
        gone = step * dy
        if abs(gone) >= height:
            break
        hit = np.zeros_like(target)
        wall = np.zeros_like(target)
        top, bottom = max(0, -gone), height - max(0, gone)
        for source, sink in ((target, hit), (blocking, wall)):
            moved = np.roll(source, -step * dx, axis=1)
            sink[top:bottom] = moved[top + gone : bottom + gone]
        found |= clear & hit
        clear &= ~(hit | wall)
    return found


def _shelf_drift(seed: int, name: str, rows: int, columns: int) -> NDArray[np.int64]:
    """Give the shared frontier a seed-dependent drift on either side of the old shore."""
    rng = SplitMix64(derive_seed(seed, "shared_ocean_drift", name))
    reach = max(1, columns // 30)
    bands = np.linspace(0, rows - 1, 6, dtype=np.int64)
    offsets = [rng.below(2 * reach + 1) - reach for _ in bands]
    shift = np.full(rows, offsets[-1], dtype=np.int64)
    for i, (first, last) in enumerate(pairwise(bands.tolist())):
        if first < last:
            shift[first:last] = offsets[i] + (
                np.arange(last - first, dtype=np.int64)
                * (offsets[i + 1] - offsets[i])
                // (last - first)
            )
    return shift


def _pacific_islands(  # noqa: PLR0913 - reserve compact island groups on the shared ocean grid.
    game_map: Eu5Map,
    labels: NDArray[np.int32],
    owners: NDArray[np.int8],
    rows: NDArray[np.int64],
    columns: NDArray[np.int64],
    *,
    step: int,
    seed: int,
    closed: Collection[str] = (),
) -> tuple[tuple[int, int, int], ...]:
    """Reserve a few widely spaced groups inside Oceania's existing Pacific shelf.

    Keep the group clear of impassable retained water. Impassable vanilla water inside the
    Oceanian claim is part of the sea that will be generated around the group.
    """
    pacific = np.fromiter(
        (
            kind is CellClass.SEA and name in {"pacific_ocean_continent", "oceania"}
            for kind, name in zip(game_map.classes, game_map.continents, strict=True)
        ),
        dtype=bool,
    )[labels]
    radius = ISLAND_POOL
    oceanian = owners == list(CONTINENTS).index("oceania")
    room = distance_from(~pacific | ~oceanian, radius + 1, octagonal=True, wrap_x=True)
    shut = np.array([key in closed for key in game_map.keys], dtype=bool)[labels] & ~oceanian
    clear = distance_from(shut, radius + 2, octagonal=True, wrap_x=True)
    height, width = labels.shape
    yy = np.arange(height, dtype=np.int64)[:, None]
    xx = np.arange(width, dtype=np.int64)[None, :]
    seam = np.minimum(xx, width - xx)
    rng = SplitMix64(derive_seed(seed, "oceanian_pacific_islands"))
    sites: list[tuple[int, int, int]] = []
    for latitude, longitude in ((40, 2), (56, -4), (69, 8)):
        gold_y = (latitude + rng.below(9) - 4) * height // 100
        gold_x = (longitude + rng.below(7) - 3) * width // 100
        across = np.abs(xx - gold_x) % width
        distance = 2 * np.abs(yy - gold_y) + np.minimum(across, width - across)
        allowed = (
            (room > radius) & (clear > radius + 1) & (seam <= width // 7) & (distance < width // 12)
        )
        if not allowed.any():
            continue
        scores = distance.copy()
        scores[~allowed] = width
        row, column = np.unravel_index(np.argmin(scores), owners.shape)
        dx = np.abs(xx - column)
        halo = (2 * (yy - row)) ** 2 + np.minimum(dx, width - dx) ** 2 <= radius**2
        room[halo] = 0
        sites.append((int(rows[row]), int(columns[column]), step))
    return tuple(sites)


def _interface(inside: NDArray[np.bool_], neighbor: NDArray[np.bool_]) -> NDArray[np.bool_]:
    """Pixels that share an edge with retained land in the regional window."""
    touching = np.zeros(inside.shape, dtype=bool)
    touching[1:] = neighbor[:-1]
    touching[:-1] |= neighbor[1:]
    touching[:, 1:] |= neighbor[:, :-1]
    touching[:, :-1] |= neighbor[:, 1:]
    return inside & touching


def _mediterranean_basin(
    game_map: Eu5Map,
    domain: Domain,
    local: NDArray[np.int32],
    mediterranean: Collection[str],
) -> NDArray[np.bool_] | None:
    """Retained Mediterranean open water outside ``domain`` when Iberia is joined by land."""
    if not domain.join_iberia or not mediterranean or not game_map.areas:
        return None
    med_set = frozenset(mediterranean)
    med_cells = np.fromiter(
        (
            kind is CellClass.SEA and not closed and area in med_set
            for kind, closed, area in zip(
                game_map.classes, game_map.ambiguous, game_map.areas, strict=True
            )
        ),
        dtype=bool,
        count=len(game_map.keys),
    )
    if not med_cells.any():
        return None
    sea = np.fromiter(
        (
            kind is CellClass.SEA and not closed
            for kind, closed in zip(game_map.classes, game_map.ambiguous, strict=True)
        ),
        dtype=bool,
        count=len(game_map.keys),
    )
    retained_sea = (~domain.mask) & sea[local]
    parts = label_components(retained_sea.astype(np.int32))
    med_parts = np.unique(parts[retained_sea & med_cells[local]])
    med_parts = med_parts[med_parts > 0]
    if not med_parts.size:
        return None
    sizes = np.bincount(parts.ravel(), minlength=int(parts.max()) + 1)
    floor = max(1, int(sizes[med_parts].max()) // 4)
    keep = med_parts[sizes[med_parts] >= floor]
    return retained_sea & np.isin(parts, keep)


def _protected_outside_land(  # noqa: PLR0913 - dry land, join rules and local window.
    game_map: Eu5Map,
    domain: Domain,
    solid: NDArray[np.bool_],
    passable: NDArray[np.bool_],
    local: NDArray[np.int32],
    *,
    mainland_asia: NDArray[np.bool_] | None,
    coast: NDArray[np.bool_] | None,
) -> NDArray[np.bool_]:
    """Retained dry land and islands outside ``domain`` that coasts and bridges may never join."""
    member = _membership(game_map, domain.continent.key)
    protected = (solid & ~member)[local] & ~domain.mask
    if mainland_asia is not None:
        # Protect Asian sea shores (such as the Gulf of Aqaba) unless specifically targeted by a
        # planned Arabian bridge interface, while keeping dry inland Sinai joinable.
        sea = domain.mask & ~domain.footprint
        sea_edge = _interface(mainland_asia & ~domain.mask, sea)
        if coast is not None:
            sea_edge &= ~_interface(mainland_asia & ~domain.mask, coast)
        protected &= ~((mainland_asia & ~domain.mask) & ~sea_edge)
    if domain.join_iberia and domain.iberia_interface is not None:
        reach = max(1, IBERIAN_SHORE_PX * domain.map_width // REFERENCE_WIDTH)
        near = distance_from(domain.iberia_interface, reach, octagonal=True)
        protected &= ~((iberian_mainland(game_map) & passable)[local] & (near < reach))
    return protected


def _african_interfaces(  # noqa: PLR0913 - the shoreline and the requested links to it.
    game_map: Eu5Map,
    domain: Domain,
    solid: NDArray[np.bool_],
    frontier: NDArray[np.bool_],
    *,
    required: bool,
    vanilla: bool,
    variable: bool,
    mediterranean: Collection[str] = (),
    algorithm: int = epoch.CURRENT,
) -> Domain:
    local = _read(game_map.labels[domain.rows], domain.first_column, domain.mask.shape[1])
    asian = (_membership(game_map, "asia") & solid)[local]
    # All retained Asian land is a barrier for drainage. Only the mainland can be a landing.
    retained = asian if domain.contact_land is None else asian | domain.contact_land
    passable = np.fromiter((kind is CellClass.LAND for kind in game_map.classes), dtype=bool)
    mainland_body = mainland_land = None
    if vanilla or variable:
        mainland = label_components(asian.astype(np.int32))
        adjoining = mainland[_interface(asian, domain.footprint & solid[local])]
        mainland_body = asian & np.isin(mainland, np.unique(adjoining))
        # Only passable land is a landing; the whole body, wastelands too, is no island.
        mainland_land = mainland_body & passable[local]
    coast = None
    if variable and mainland_land is not None:
        coast = _interface(domain.mask & frontier[local], mainland_land)
    protected = (
        _protected_outside_land(
            game_map,
            domain,
            solid,
            passable,
            local,
            mainland_asia=mainland_body,
            coast=coast,
        )
        if algorithm >= epoch.NATURAL_LINKS
        else None
    )
    med_water = (
        _mediterranean_basin(game_map, domain, local, mediterranean)
        if algorithm >= epoch.NATURAL_LINKS
        else None
    )
    if not vanilla and not variable:
        return replace(
            domain,
            contact_land=retained,
            protected_land=protected,
            mediterranean_water=med_water,
        )
    original = _interface(domain.footprint & solid[local], asian & passable[local])
    if variable and coast is not None:
        if vanilla:
            # An extra landing must be a separate connection, away from the original border.
            separation = max(1, 300 * domain.map_width // REFERENCE_WIDTH)
            coast &= distance_from(original, separation + 1, octagonal=True) > separation
        else:
            coast |= original
    return replace(
        domain,
        land_interface=coast,
        vanilla_asia_interface=original if vanilla else None,
        contact_land=retained,
        join_asia=required,
        protected_land=protected,
        mediterranean_water=med_water,
    )


def _coastal_waters(
    footprint: NDArray[np.bool_],
    marine: NDArray[np.bool_],
    reach: int,
    island_reach: int,
    continental_area: int,
) -> NDArray[np.bool_]:
    """Use the wide coastal band around large landmasses and a local band around islands."""
    if island_reach >= reach:
        return marine & (distance_from(footprint, reach + 1, octagonal=True) <= reach)
    parts = label_components(footprint.astype(np.int32))
    sizes = np.zeros(int(parts.max()) + 1, dtype=np.int64)
    land_parts, counts = np.unique(parts[footprint], return_counts=True)
    sizes[land_parts] = counts
    shelves = (sizes >= continental_area)[parts]
    del parts
    claim = distance_from(footprint, island_reach + 1, octagonal=True) <= island_reach
    if shelves.any():
        claim |= distance_from(shelves, reach + 1, octagonal=True) <= reach
    return marine & claim


@dataclass(frozen=True, slots=True, eq=False)
class _Spread:
    """The columns and rows of the map that some zones reach, and how many pixels they have."""

    columns: NDArray[np.bool_]
    rows: NDArray[np.bool_]
    pixels: int


def _spread(labels: NDArray[np.int32], zones: NDArray[np.bool_] | None) -> _Spread:
    """Where the zones lie on the map; nowhere for ``None``."""
    columns = np.zeros(labels.shape[1], dtype=bool)
    rows = np.zeros(len(labels), dtype=bool)
    pixels = 0
    if zones is None:
        return _Spread(columns, rows, pixels)
    for first in range(0, len(labels), BAND_ROWS):
        checkpoint()
        stop = first + BAND_ROWS
        block = zones[labels[first:stop]]
        columns |= block.any(axis=0)
        rows[first:stop] = block.any(axis=1)
        pixels += int(np.count_nonzero(block))
    return _Spread(columns, rows, pixels)


def _with_released(
    mask: NDArray[np.bool_],
    released: NDArray[np.bool_] | None,
    local: NDArray[np.int32],
    taken: _Spread,
    key: str,
) -> NDArray[np.bool_]:
    """The mask with every zone released to the continent, all of it inside the window."""
    if released is None:
        return mask
    zones = released[local]
    if int(np.count_nonzero(zones)) != taken.pixels:
        message = f"A coastal zone released to {key} lies outside its window"
        raise CanvasError(message)
    return mask | zones


def _claim(  # noqa: C901, PLR0912, PLR0913, PLR0915 - domain assembly and its coast contacts.
    game_map: Eu5Map,
    continent: Continent,
    number: int,
    claims: OceanClaims,
    *,
    sea: NDArray[np.bool_],
    solid: NDArray[np.bool_],
    europe_strait: bool,
    join_iberia: bool = False,
    require_strait: bool = False,
    shared: SharedWater | None = None,
    released: NDArray[np.bool_] | None = None,
    iberia_seed: int | None = None,
    spared: Collection[str] = (),
) -> Domain:
    labels = game_map.labels
    map_height, map_width = labels.shape
    reach = continent.island_band_px * map_width // REFERENCE_WIDTH
    identity = _membership(game_map, continent.key)
    taken = _spread(labels, released)
    member = identity & ~sea
    # The American hierarchy includes coastal seas that must be replaced in
    # full to keep American and retained continental identities separated.
    original_seas = (
        identity & sea if shared is None and continent.key == NEW_WORLD else np.zeros_like(sea)
    )
    source = (member | original_seas)[labels] if shared is None else shared.owners == number
    owner = (claims.owners == number) & (shared is None)
    owner_cols = owner.any(axis=0)[claims.columns(np.arange(map_width, dtype=np.int64))]
    owner_rows = owner.any(axis=1)[claims.rows(np.arange(map_height, dtype=np.int64))]
    owner_rows |= taken.rows
    first, width = _extent(source.any(axis=0) | owner_cols | taken.columns, reach + 1)
    active_rows = np.flatnonzero(source.any(axis=1))
    del source
    # Keep the regional density grid aligned to map rows, and leave a halo past
    # the last possible sea pixel. The world rows still determine the latitude.
    top = max(0, (int(active_rows[0]) - reach - 1) // DENSITY_STEP * DENSITY_STEP)
    end = min(map_height, -(-(int(active_rows[-1]) + reach + 2) // DENSITY_STEP) * DENSITY_STEP)
    owned_rows = np.flatnonzero(owner_rows)
    if owned_rows.size:
        top = min(top, int(owned_rows[0]) // DENSITY_STEP * DENSITY_STEP)
        end = min(
            map_height, max(end, -(-(int(owned_rows[-1]) + 1) // DENSITY_STEP) * DENSITY_STEP)
        )
    local = _read(labels[top:end], first, width)
    footprint = member[local]
    marine = sea[local]
    local_owners = (
        _read(shared.owners[top:end], first, width)
        if shared is not None
        else claims.owners[
            np.ix_(
                claims.rows(np.arange(top, end, dtype=np.int64)),
                claims.columns(np.arange(first, first + width, dtype=np.int64) % map_width),
            )
        ]
    )
    if shared is not None and not europe_strait and not join_iberia:
        return _whole_domain(
            continent,
            first,
            map_width,
            top,
            number,
            local,
            footprint,
            local_owners,
            neighbor=None,
            strait=None,
            shared=shared,
        )
    open_sea = np.fromiter(
        (
            name == continent.key or name.endswith("_ocean_continent")
            for name in game_map.continents
        ),
        dtype=bool,
    )[local]
    coast = _coastal_waters(footprint, marine, reach, reach, 0)
    candidate = marine & ((local_owners == number) | ((local_owners < 0) & coast))
    claim = candidate & open_sea
    # The original footprint has priority over sea claims. Keep ocean room around
    # other land, including the islands of continental shelves and adjacent Asia.
    guard = max(1, RETAINED_SHORE_PX * map_width // REFERENCE_WIDTH)
    # A halo around the window sees land just outside its edges.
    protected = solid & ~member
    low, high = max(0, top - guard), min(map_height, end + guard)
    halo_rows = slice(top - low, end - low)
    if width + 2 * guard < map_width:
        around = _read(labels[low:high], (first - guard) % map_width, width + 2 * guard)
        near = distance_from(protected[around], guard + 1, octagonal=True)[
            halo_rows, guard : guard + width
        ]
    else:
        near = _read(
            distance_from(protected[labels[low:high]], guard + 1, octagonal=True, wrap_x=True)[
                halo_rows
            ],
            first,
            width,
        )
    neighbor = None
    close = near > guard
    del near
    strait = None
    inland = footprint & solid[local]
    forced_iberia = join_iberia or require_strait
    near_africa = (
        _near_african_shores(
            inland,
            map_width,
            IBERIAN_REACH_PX if forced_iberia and iberia_seed is not None else 720,
        )
        if europe_strait or join_iberia
        else None
    )
    passable = np.fromiter((kind is CellClass.LAND for kind in game_map.classes), dtype=bool)
    iberia = None
    if join_iberia and near_africa is not None and iberia_seed is None:
        iberian = (iberian_mainland(game_map) & solid)[local]
        link_land = iberian_link_land(game_map) & solid
        claim, close, iberia = _iberian_approach(
            link_land[local],
            (protected & ~link_land)[local],
            passable[local],
            near_africa,
            inland,
            candidate,
            claim,
            close,
            guard,
        )
        neighbor = iberian
    if (
        europe_strait
        and near_africa is not None
        and not (require_strait and iberia_seed is not None)
    ):
        claim, close, strait = _european_strait(
            game_map,
            local,
            solid,
            passable,
            protected,
            near_africa,
            candidate,
            claim,
            close,
            guard,
            require_strait=require_strait,
        )
    claim &= close
    if iberia_seed is not None and near_africa is not None and forced_iberia:
        base = (local_owners == number) if shared is not None else (footprint | claim)
        mainland = iberian_mainland(game_map) & solid
        eligible = np.fromiter(
            (key not in spared for key in game_map.keys), dtype=bool, count=len(game_map.keys)
        )
        navigable = marine & ~game_map.ambiguous[local]
        water = navigable & eligible[local]
        water[: max(0, claims.north_africa - top)] = False
        water &= (local_owners < 0) | (local_owners == number)
        # Locations in Iberia's regions can contain offshore islets. The crossing uses
        # only the connected peninsula, and the regular shore guard stays on the islets.
        peninsula = _iberian_peninsula(mainland[local])
        gap = min(guard, EUROPE_STRAIT_GAP) if require_strait else 1
        access, landing = _iberian_access(
            base,
            water,
            peninsula & passable[local],
            protected[local] & ~peninsula,
            near_africa,
            retained_sea=np.where(navigable & ~base, local, -1),
            seed=iberia_seed,
            guard=guard,
            gap=gap,
        )
        if join_iberia:
            iberia = landing
            neighbor = peninsula
        else:
            seaband = distance_from(peninsula, gap, octagonal=True)
            strait = np.where(landing, _STRAIT_LANDING, seaband < gap).astype(np.uint8)
        if shared is None:
            claim |= access & ~base
        else:
            added = access & ~base
            if added.any():
                local_owners[added] = number
                left = min(width, map_width - first)
                shared.owners[top:end, first : first + left][added[:, :left]] = number
                shared.owners[top:end, : width - left][added[:, left:]] = number
    if shared is not None:
        return _whole_domain(
            continent,
            first,
            map_width,
            top,
            number,
            local,
            footprint,
            local_owners,
            neighbor=neighbor,
            strait=strait,
            iberia=iberia,
            require_strait=require_strait,
            shared=shared,
        )
    sites = (
        tuple((row - top, (col - first) % map_width, step) for row, col, step in claims.islands)
        if continent.key == "oceania"
        else ()
    )
    mask = _attached_ocean(footprint, claim) | original_seas[local]
    sites = tuple(site for site in sites if mask[site[0], site[1]])
    mask = _with_released(mask, released, local, taken, continent.key)
    if iberia is not None:
        iberia &= mask
    if strait is not None:
        strait[~mask] = 0
    return Domain(
        continent,
        first,
        map_width,
        mask,
        footprint,
        first_row=top,
        contact_land=neighbor,
        iberia_interface=iberia,
        join_iberia=iberia is not None,
        strait=strait,
        require_strait=require_strait,
        island_sites=sites,
    )


def _iberian_approach(  # noqa: PLR0913, PLR0917 - the claim and its limits round Iberia's shore.
    iberian: NDArray[np.bool_],
    others: NDArray[np.bool_],
    passable: NDArray[np.bool_],
    near_africa: NDArray[np.bool_],
    inland: NDArray[np.bool_],
    candidate: NDArray[np.bool_],
    claim: NDArray[np.bool_],
    close: NDArray[np.bool_],
    guard: int,
) -> tuple[NDArray[np.bool_], NDArray[np.bool_], NDArray[np.bool_]]:
    """The claim and the room beside Iberia's shore, and where generated land can meet it.

    The land bridge to Iberia replaces the strait: the water along the strait's shore is claimed
    as along western Asia's, so a bridge can reach it, and it meets only passable land there. The
    room it takes stays half the retained shore away from the rest of the retained land
    (``others``), including the offshore islands.
    """
    approach = distance_from(iberian & near_africa, guard + 1, octagonal=True) <= guard
    apart = max(1, guard // 2)
    approach &= distance_from(others, apart + 1, octagonal=True) > apart
    close = close | approach
    claim = claim | (candidate & approach)
    return claim, close, _interface(inland | (claim & close), iberian & passable)


def _european_strait(  # noqa: PLR0913, PLR0917 - shore masks, limits and strait mode.
    game_map: Eu5Map,
    local: NDArray[np.int32],
    solid: NDArray[np.bool_],
    passable: NDArray[np.bool_],
    protected: NDArray[np.bool_],
    near_africa: NDArray[np.bool_],
    candidate: NDArray[np.bool_],
    claim: NDArray[np.bool_],
    close: NDArray[np.bool_],
    guard: int,
    *,
    require_strait: bool,
) -> tuple[NDArray[np.bool_], NDArray[np.bool_], NDArray[np.uint8] | None]:
    """The claim, clearance and landing strip for a European strait (Iberia only when forced)."""
    if require_strait:
        link_land = iberian_link_land(game_map) & solid
        europe = (link_land & passable)[local] & near_africa
        others = (protected & ~link_land)[local]
    else:
        europe = (_membership(game_map, "europe") & passable)[local] & near_africa
        others = None
    near_europe = distance_from(europe, guard + 1, octagonal=True)
    gap = min(guard, EUROPE_STRAIT_GAP)
    approach = near_europe <= guard
    if others is not None:
        apart = max(1, guard // 2)
        approach &= distance_from(others, apart + 1, octagonal=True) > apart
    close = close | approach
    claim = claim | (candidate & approach)
    landing = claim & (near_europe == gap) & approach
    strait = (
        np.where(landing, _STRAIT_LANDING, near_europe < gap).astype(np.uint8)
        if landing.any()
        else None
    )
    return claim, close, strait


def _iberian_peninsula(solid: NDArray[np.bool_]) -> NDArray[np.bool_]:
    parts = label_components(solid.astype(np.int32))
    sizes = np.bincount(parts[solid], minlength=1)
    return solid & (parts == sizes.argmax())


def _iberian_access(  # noqa: PLR0913 - land, available sea and the desired interface.
    base: NDArray[np.bool_],
    water: NDArray[np.bool_],
    iberia: NDArray[np.bool_],
    others: NDArray[np.bool_],
    near_africa: NDArray[np.bool_],
    *,
    retained_sea: NDArray[np.int32],
    seed: int,
    guard: int,
    gap: int,
) -> tuple[NDArray[np.bool_], NDArray[np.bool_]]:
    """Claim the water around one seeded landing with a route to the African canvas."""

    # The African canvas can stop short of Iberia even when there is navigable water all
    # the way to the coast. Consider the retained water as well as the existing African claim.
    # The entire approach keeps clear of non-Iberian coasts. A clearance check on
    # the landing alone would still allow its water claim to enclose a retained port.
    clearance = max(1, guard // 2)
    water &= distance_from(others, clearance + 1, octagonal=True) > clearance
    near = distance_from(iberia & near_africa, gap + 1, octagonal=True)
    sites = water & (near == gap)
    sites &= distance_from(base, 2 * guard, octagonal=True) < 2 * guard
    points = np.argwhere(sites)
    if not points.size:
        return base, sites
    _, patches = np.unique(points // max(2, guard // 2), axis=0, return_index=True)
    rng = SplitMix64(derive_seed(seed, AFRICA, "iberian_shore"))
    pairs, lengths = adjacency_lengths(retained_sea)
    sea_links = dict(zip(pairs.tolist(), lengths.tolist(), strict=True))
    sea_sizes = np.bincount(retained_sea[retained_sea >= 0])
    for index in sorted(patches.tolist(), key=lambda _: rng.next_u64()):
        row, col = (int(value) for value in points[index])
        radius = 3 * guard
        box = (
            slice(max(0, row - radius), row + radius + 1),
            slice(max(0, col - radius), col + radius + 1),
        )
        yy, xx = np.ogrid[
            box[0].start : min(box[0].stop, sites.shape[0]),
            box[1].start : min(box[1].stop, sites.shape[1]),
        ]
        distance = (yy - row) ** 2 + (xx - col) ** 2
        patch = water[box] & (distance < radius**2)
        attached = _attached_ocean(base[box], patch)
        landing = sites[box] & attached & (distance <= guard**2)
        if not landing.any() or _cuts_retained_seas(
            retained_sea[box], attached & ~base[box], sea_links, sea_sizes
        ):
            continue
        mask = base.copy()
        mask[box] = attached
        sites[:] = False
        sites[box] = landing
        return mask, sites
    return base, np.zeros_like(sites)


def _cuts_retained_seas(
    waters: NDArray[np.int32],
    claimed: NDArray[np.bool_],
    lengths: Mapping[int, int],
    sizes: NDArray[np.int64],
) -> bool:
    """Would this claim erase the entire common border of two retained sea zones?"""
    if not claimed.any():
        return False
    pairs, local = adjacency_lengths(waters)
    # A border is at risk only if it lies entirely in this patch. A zone that is
    # completely replaced already gets its connections from the new water cells.
    exposed = np.array(
        [
            pair
            for pair, length in zip(pairs.tolist(), local.tolist(), strict=True)
            if pair >= 0 and lengths[pair] == length
        ],
        dtype=np.int64,
    )
    if not exposed.size:
        return False
    removed = waters[claimed & (waters >= 0)]
    wholly_replaced = set(
        np.flatnonzero(np.bincount(removed, minlength=len(sizes)) == sizes).tolist()
    )
    missing = np.setdiff1d(
        exposed, adjacency_pairs(np.where(claimed, -1, waters)), assume_unique=True
    )
    return any(
        a not in wholly_replaced and b not in wholly_replaced for a, b in unpack_pairs(missing)
    )


def _whole_domain(  # noqa: PLR0913, PLR0917 - complete ownership plus retained coastal identities.
    continent: Continent,
    first: int,
    width: int,
    top: int,
    number: int,
    local: NDArray[np.int32],
    footprint: NDArray[np.bool_],
    local_owners: NDArray[np.int8],
    *,
    neighbor: NDArray[np.bool_] | None,
    strait: NDArray[np.uint8] | None,
    shared: SharedWater,
    iberia: NDArray[np.bool_] | None = None,
    require_strait: bool = False,
) -> Domain:
    mask = local_owners == number
    if iberia is not None:
        iberia = np.logical_and(iberia, mask)
    if strait is not None:
        strait[~mask] = 0
    north_water_rows = max(0, shared.north_africa - top) if continent.key == "africa" else 0
    groups = tuple(group for owner, group in shared.groups if owner == number)
    footprints: list[Footprint] = []
    for group in groups:
        member = np.isin(local, (*group.locations, *group.zones)) & mask
        rows, cols = np.nonzero(member)
        footprints.append(Footprint(rows.astype(np.int32), cols.astype(np.int32)))
    return Domain(
        continent,
        first,
        width,
        mask,
        footprint & mask,
        first_row=top,
        contact_land=neighbor,
        iberia_interface=iberia,
        join_iberia=iberia is not None,
        strait=strait,
        require_strait=require_strait,
        shared_ocean=True,
        north_water_rows=north_water_rows,
        groups=groups,
        footprints=tuple(footprints),
    )


def _attached_ocean(footprint: NDArray[np.bool_], claim: NDArray[np.bool_]) -> NDArray[np.bool_]:
    """Keep shelves continuous with the continent or with one of its outlying islands."""
    mask = footprint | claim
    parts = label_components(mask.astype(np.int32))
    anchored = np.zeros(int(parts.max()) + 1, dtype=bool)
    anchored[parts[footprint]] = True
    return mask & anchored[parts]


def _near_african_shores(
    footprint: NDArray[np.bool_], width: int, reach_px: int
) -> NDArray[np.bool_]:
    reach = max(1, width * reach_px // REFERENCE_WIDTH)
    return distance_from(footprint, reach + 1, octagonal=True) <= reach


def _claim_america(  # noqa: PLR0913 - the map, the selection, what is claimed and the epoch.
    game_map: Eu5Map,
    selected: Mapping[str, NewWorldSettings],
    occupied: NDArray[np.bool_],
    sea: NDArray[np.bool_],
    claims: OceanClaims,
    *,
    algorithm: int,
) -> Domain:
    source = _legacy_domain(game_map, selected[NEW_WORLD], algorithm)
    mask = source.mask.copy()
    if source.legacy_canvas is not None:
        for island in source.legacy_canvas.footprints:
            mask[island.rows, island.columns] = False
    marine = np.empty_like(mask)
    retained = sea & np.fromiter(
        (name in CONTINENTS and name not in selected for name in game_map.continents),
        dtype=bool,
    )
    for columns, original in source.spans():
        for top in range(0, mask.shape[0], BAND_ROWS):
            rows = slice(top, min(top + BAND_ROWS, mask.shape[0]))
            labels = game_map.labels[rows, original]
            marine[rows, columns] = sea[labels]
            allowed = source.footprint[rows, columns] | marine[rows, columns]
            if not selected[NEW_WORLD].landform:
                owners = claims.owners[
                    np.ix_(
                        claims.rows(np.arange(rows.start, rows.stop, dtype=np.int64)),
                        claims.columns(np.arange(original.start, original.stop, dtype=np.int64)),
                    )
                ]
                allowed &= source.footprint[rows, columns] | (owners == 0)
            mask[rows, columns] &= allowed & ~occupied[rows, original] & ~retained[labels]
    return Domain(
        source.continent,
        source.first_column,
        source.map_width,
        _coastal_claim(mask, source.footprint, marine),
        source.footprint,
    )


def _protected_sea(
    game_map: Eu5Map, occupied: NDArray[np.bool_], selected: Mapping[str, NewWorldSettings]
) -> NDArray[np.bool_]:
    """Leave a partly claimed sea zone whole if the cut would sever a retained shore."""
    labels = game_map.labels
    size = len(game_map.keys)
    kept = np.empty_like(labels)
    inside = np.zeros(size, dtype=np.int64)
    outside = np.zeros(size, dtype=np.int64)
    for top in range(0, len(labels), BAND_ROWS):
        checkpoint()
        rows = slice(top, top + BAND_ROWS)
        mask = occupied[rows]
        block = labels[rows]
        kept[rows] = np.where(mask, -1, block)
        inside += np.bincount(block[mask], minlength=size)
        outside += np.bincount(block[~mask], minlength=size)
    previous = set(unpack_pairs(adjacency_pairs(labels, wrap_x=True)))
    remaining = set(unpack_pairs(adjacency_pairs(kept, wrap_x=True)))
    cut = (inside > 0) & (outside > 0)
    foreign = [
        name not in selected and not name.endswith("_ocean_continent")
        for name in game_map.continents
    ]
    protect = np.zeros(size, dtype=bool)
    for first, second in previous - remaining:
        if not (outside[first] and outside[second] and (foreign[first] or foreign[second])):
            continue
        for cell in (first, second):
            if (
                cut[cell]
                and game_map.classes[cell] is CellClass.SEA
                and not game_map.ambiguous[cell]
            ):
                protect[cell] = True
    return protect


def _keep_coastal_waters(game_map: Eu5Map, domain: Domain, protected: NDArray[np.bool_]) -> Domain:
    mask = domain.mask.copy()
    for crop, original in domain.spans():
        mask[:, crop] &= ~protected[game_map.labels[domain.rows, original]]
    if np.array_equal(mask, domain.mask):
        return domain
    if domain.continent.key != NEW_WORLD:
        mask = _attached_ocean(domain.footprint, mask)
    interface, strait, iberia = domain.land_interface, domain.strait, domain.iberia_interface
    return replace(
        domain,
        mask=mask,
        island_sites=tuple(site for site in domain.island_sites if mask[site[0], site[1]]),
        land_interface=None if interface is None else interface & mask,
        iberia_interface=None if iberia is None else iberia & mask,
        strait=None if strait is None else np.where(mask, strait, 0).astype(np.uint8),
    )


def _without_islets(game_map: Eu5Map, domains: Sequence[Domain]) -> tuple[Domain, ...]:
    """Leave out of every canvas the small pieces of replaced land that no canvas water joins up.

    An islet of a replaced location that lies among retained waters, with none of its own
    water claimed round it (the retained shores keep a guard of open water), stands in a canvas
    as a piece of a few pixels and becomes a generated location with no neighbour. A piece of
    the canvases below ``ocean_speck_limit`` that holds replaced land is left out of them, and
    the export gives its land to the water round it
    (``continent_world.absorb_land_fragments``).
    """
    labels = game_map.labels
    width = labels.shape[1]
    occupied = np.zeros(labels.shape, dtype=bool)
    for domain in domains:
        for crop, original in domain.spans():
            occupied[domain.rows, original] |= domain.mask[:, crop]
    parts = label_components(occupied.astype(np.int32), wrap_x=True)
    count = int(parts.max()) + 1
    sizes = np.bincount(parts[occupied], minlength=count)
    goes = (sizes > 0) & (sizes < ocean_speck_limit(width))
    del occupied
    holds_land = np.zeros(count, dtype=bool)
    for domain in domains:
        for crop, original in domain.spans():
            holds_land[parts[domain.rows, original][domain.footprint[:, crop]]] = True
    goes &= holds_land
    if not goes.any():
        return tuple(domains)
    result: list[Domain] = []
    for domain in domains:
        mask = domain.mask.copy()
        for crop, original in domain.spans():
            mask[:, crop] &= ~goes[parts[domain.rows, original]]
        interface, strait, iberia = domain.land_interface, domain.strait, domain.iberia_interface
        result.append(
            replace(
                domain,
                mask=mask,
                footprint=domain.footprint & mask,
                island_sites=tuple(site for site in domain.island_sites if mask[site[0], site[1]]),
                land_interface=None if interface is None else interface & mask,
                iberia_interface=None if iberia is None else iberia & mask,
                strait=None if strait is None else np.where(mask, strait, 0).astype(np.uint8),
            )
        )
    return tuple(result)


def _take_slits(
    game_map: Eu5Map, domains: Sequence[Domain], waters: Collection[str], algorithm: int
) -> tuple[Domain, ...]:
    """``_without_slits`` for the retained closed waters named ``waters``, from the epoch of
    ``epoch.CLEAN_SEAS``."""
    if algorithm < epoch.CLEAN_SEAS:
        return tuple(domains)
    closed = np.fromiter((key in waters for key in game_map.keys), dtype=bool)
    return _without_slits(game_map, domains, closed)


def _without_slits(
    game_map: Eu5Map, domains: Sequence[Domain], closed: NDArray[np.bool_]
) -> tuple[Domain, ...]:
    """Give the canvases the thin arms of retained closed water that lie against them.

    A closed ocean the canvases do not replace keeps its identity and its game geometry, but
    where it is squeezed between canvas water, or between canvas water and a shore, into an
    arm thinner than ``MIN_THICKNESS_PX`` it is a strip of impassable water of a few pixels
    between two sea cells, which should simply be neighbours. Such an arm (the part of the closed
    water an opening of ``SLIT_RADIUS`` removes) is claimed by the canvas nearest to it when it
    lies within ``SLIT_RADIUS`` of that canvas. Arms far from every canvas are the game's own,
    and so is the water within ``SLIT_RADIUS`` of a shore no canvas holds.
    """
    labels = game_map.labels
    height = int(labels.shape[0])
    owner = np.full(labels.shape, -1, dtype=np.int8)
    for number, domain in enumerate(domains):
        for crop, original in domain.spans():
            view = owner[domain.rows, original]
            view[domain.mask[:, crop]] = number
    solid = np.fromiter(
        (kind not in {CellClass.SEA, CellClass.LAKE} for kind in game_map.classes), dtype=bool
    )
    taken = np.full(labels.shape, -1, dtype=np.int8)
    reach = 2 * SLIT_RADIUS + 4
    for first in range(0, height, SLIT_ROWS):
        checkpoint()
        low, high = max(0, first - reach), min(height, first + SLIT_ROWS + reach)
        own = owner[low:high]
        retained = closed[labels[low:high]] & (own < 0)
        if not retained.any():
            continue
        canvas = own >= 0
        land = solid[labels[low:high]] & ~canvas
        shore = distance_from(land, SLIT_RADIUS + 1, octagonal=True, wrap_x=True) <= SLIT_RADIUS
        arm = thin_arms(retained, canvas, shore=shore, wrap_x=True)
        if not arm.any():
            continue
        nearest = nearest_label(own.astype(np.int32), canvas, 2 * SLIT_RADIUS)
        arm &= nearest >= 0
        rows = slice(first - low, first - low + min(SLIT_ROWS, height - first))
        view = taken[first : first + SLIT_ROWS]
        view[arm[rows]] = nearest[rows][arm[rows]].astype(np.int8)
    if not (taken >= 0).any():
        return tuple(domains)
    result: list[Domain] = []
    for number, domain in enumerate(domains):
        mask = domain.mask.copy()
        for crop, original in domain.spans():
            mask[:, crop] |= taken[domain.rows, original] == number
        result.append(replace(domain, mask=mask))
    return tuple(result)


def plan_domains(  # noqa: PLR0913 - the map, the selection and the retained facts it plans around.
    game_map: Eu5Map,
    selected: Mapping[str, NewWorldSettings],
    *,
    seed: int | None = None,
    require_asia_connection: bool = False,
    require_vanilla_asia_connection: bool = False,
    iberia_connection: str = "off",
    retained_tolls: Collection[str] = (),
    closed_waters: Collection[str] = (),
    mediterranean: Collection[str] = (),
    algorithm: int = epoch.CURRENT,
) -> tuple[Domain, ...]:
    """Plan selected regions once, dividing shared oceans before generating any land.

    Preserve the legacy canvas for America on its own. With all three regions enabled,
    preserve Eurasia's original coastline and internal seas as a fourth canvas,
    and assign every other ocean pixel to one generated region.
    """
    if not selected or set(selected) - CONTINENTS.keys():
        message = "Choose at least one supported continent"
        raise CanvasError(message)
    for key, settings in selected.items():
        _validate_geography(CONTINENTS[key], settings)
    if tuple(selected) == (NEW_WORLD,):
        return (_legacy_domain(game_map, selected[NEW_WORLD], algorithm),)

    game_map = _release_atlantic_island_sites(game_map, selected)
    sea = np.fromiter((kind is CellClass.SEA for kind in game_map.classes), dtype=bool)
    solid = np.fromiter(
        (kind not in {CellClass.SEA, CellClass.LAKE} for kind in game_map.classes), dtype=bool
    )
    occupied = np.zeros(game_map.labels.shape, dtype=bool)
    planned: dict[str, Domain] = {}
    complete = len(selected) == len(CONTINENTS)
    claims = (
        _shared_ocean_claims(game_map, sea, solid, seed)
        if complete
        else _ocean_claims(game_map, selected, sea, solid, seed, closed_waters)
    )
    spared = {*retained_tolls, *closed_waters, *NAVAL_ANCHORS}
    frontier = (
        _arabian_frontier(game_map, sea, spared) if AFRICA in selected else np.zeros_like(sea)
    )
    with landprogress.span(PLAN_CLAIMS_DONE, PLAN_SHARED_DONE):
        shared = (
            _shared_water(
                game_map, claims, sea, selected, retained_tolls, arabian_frontier=frontier
            )
            if complete
            else None
        )
    released = (
        None
        if complete
        else np.where(
            frontier,
            AFRICA_NUMBER,
            _released_coasts(
                game_map,
                _coastal_zones(game_map, sea),
                selected,
                {*retained_tolls, *NAVAL_ANCHORS},
            ),
        )
    )
    vanilla = seed is not None and require_vanilla_asia_connection
    required = seed is not None and (require_asia_connection or vanilla)
    variable = seed is not None and (
        (required and not vanilla)
        or SplitMix64(derive_seed(seed, "africa", "asia_connection")).below(100)
        < AFRICA_LAND_CHANCE
    )
    # Africa joins Iberia by land where the seed is allowed to, or must (no strait then).
    # With "strait", Africa requires a water crossing to the Iberian mainland.
    iberia = seed is not None and (
        iberia_connection == "required"
        or (
            iberia_connection == "allowed"
            and SplitMix64(derive_seed(seed, "africa", "iberia_connection")).below(100)
            < IBERIA_LAND_CHANCE
        )
    )
    require_strait = seed is not None and iberia_connection == "strait"
    strait = require_strait or (
        seed is not None
        and not iberia
        and (
            SplitMix64(derive_seed(seed, "africa", "europe_strait")).below(100)
            < EUROPE_STRAIT_CHANCE
        )
    )
    for number, (key, continent) in enumerate(CONTINENTS.items()):
        if key != NEW_WORLD and key in selected:
            checkpoint()
            domain = _claim(
                game_map,
                continent,
                number,
                claims,
                sea=sea,
                solid=solid,
                europe_strait=strait and key == "africa",
                join_iberia=iberia and key == "africa",
                require_strait=require_strait and key == "africa",
                shared=shared,
                iberia_seed=seed if key == AFRICA and algorithm >= epoch.NATURAL_LINKS else None,
                spared=spared,
                released=None if released is None else released == number,
            )
            for columns, original in domain.spans():
                domain.mask[:, columns] &= ~occupied[domain.rows, original]
                occupied[domain.rows, original] |= domain.mask[:, columns]
            planned[key] = domain
            landprogress.report(
                PLAN_SHARED_DONE
                + (PLAN_CLAIMED_DONE - PLAN_SHARED_DONE) * len(planned) / len(selected)
            )
    if NEW_WORLD in selected:
        america = (
            _claim(
                game_map,
                CONTINENTS[NEW_WORLD],
                0,
                claims,
                sea=sea,
                solid=solid,
                europe_strait=False,
                shared=shared,
                released=None if released is None else released == 0,
            )
            if complete or (seed is not None and _expanded_america(selected[NEW_WORLD]))
            else _claim_america(game_map, selected, occupied, sea, claims, algorithm=algorithm)
        )
        planned[NEW_WORLD] = america
        for crop, original in america.spans():
            america.mask[:, crop] &= ~occupied[america.rows, original]
            occupied[america.rows, original] |= america.mask[:, crop]
        landprogress.report(PLAN_CLAIMED_DONE)
    if shared is not None:
        for first in range(0, len(game_map.labels), BAND_ROWS):
            rows = slice(first, first + BAND_ROWS)
            if not np.array_equal(occupied[rows], shared.owners[rows] >= 0):
                message = "The generated canvases do not partition the map around retained Eurasia"
                raise CanvasError(message)
        domains = tuple(planned[key] for key in CONTINENTS)
    else:
        protected = _protected_sea(game_map, occupied, selected)
        protected |= np.fromiter(
            (
                (key in retained_tolls or key in NAVAL_ANCHORS)
                and continent not in selected
                and is_sea
                for key, continent, is_sea in zip(
                    game_map.keys, game_map.continents, sea, strict=True
                )
            ),
            dtype=bool,
        )
        domains = _without_islets(
            game_map,
            [
                _keep_coastal_waters(game_map, planned[key], protected)
                for key in CONTINENTS
                if key in planned
            ],
        )
    landprogress.report(PLAN_CLAIMED_DONE)
    domains = _take_slits(
        game_map, domains, {*closed_waters} - {*retained_tolls, *NAVAL_ANCHORS}, algorithm
    )
    landprogress.report(PLAN_SLITS_DONE)
    return tuple(
        _african_interfaces(
            game_map,
            domain,
            solid,
            frontier,
            required=required,
            vanilla=vanilla,
            variable=variable,
            mediterranean=mediterranean,
            algorithm=algorithm,
        )
        if domain.continent.key == AFRICA
        else domain
        for domain in domains
    )
