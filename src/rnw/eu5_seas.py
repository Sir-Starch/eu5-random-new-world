"""The water of a generated world in the game's terms: its ports, its coast against vanilla land,
and the currents it continues.

The game's own map meets the generated world along the canvas edge and round the islets that stay
inside it (Bermuda, Saint Helena). Three things follow from that [V-GAME 1.4.4, C232]:

* a vanilla land location whose port row names a sea zone that the canvas replaced loses the row
  and the engine says ``coastal but has no port setup``; it is given a row to a generated sea
  cell it touches (its own coordinates kept) and takes part in the choice of ports like land of
  the generated world (``rnw.ports``);
* the generated sea cells that touch vanilla land with a port of its own can only be served by
  generated land, which ``settle_seas`` sees to; from epoch 65 a cell that no generated land can
  serve gives its shore to the retained water beside it first (``trim_held_coast``);
* the game's lanes of deep water (its currents) that touch the generated water are continued
  into it, and the courses of the lanes that the canvas replaced are where the generated lanes
  run (``rnw.lanes``, ``rnw.currents``); the rest of the open ocean is closed to ships, as it
  is in the game (``ocean_wasteland``).

Reading and writing here are the game's: ``ports.csv`` rows and ``movement_assistance`` of the
location templates. Everything that is geography is in ``rnw.ports``, ``rnw.seas`` and
``rnw.currents``.
"""

# NumPy stubs type array comparisons, shapes and tolist() as Any.
# pyright: reportAny=false

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final

import numpy as np

from rnw.coast_trim import Trim, trim_cell
from rnw.continent_domains import iberian_mainland
from rnw.crossings import pixels as crossing_pixels
from rnw.crossings import sections as crossing_sections
from rnw.currents import HUNDREDTHS, Vector, check_courses, flow
from rnw.eu5_map import class_lists
from rnw.eu5_newworld import outside_contacts
from rnw.eu5_oceans import emitted_cells
from rnw.lanes import Course, plan_lanes
from rnw.model import CellClass
from rnw.newworld import derive_world
from rnw.ports import ForeignCoast, coast_links, pair_lengths, relabel, settle_seas
from rnw.sea_routes import cyclic_end, navigation_links
from rnw.seas import Topography, Waters, analyse, inland_seas
from rnw.straits import CROSSING_PX

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence

    from rnw.eu5_canvas import Canvas
    from rnw.eu5_map import Eu5Map
    from rnw.eu5_newworld import Plan
    from rnw.newworld import NewWorld

CURRENT: Final[re.Pattern[str]] = re.compile(
    r"movement_assistance\s*=\s*\{\s*(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s*\}"
)
TOPOGRAPHY: Final[re.Pattern[str]] = re.compile(r"topography\s*=\s*([A-Za-z_]+)")
# The game gives the closed ocean no stack of units and no battle: its 47 zones of
# ``ocean_wasteland`` and its wastelands have no locator of these two kinds, every other location
# has [V-LOCAL C250].
NO_UNITS: Final[tuple[str, ...]] = (
    "generated_map_object_locators_unit_stack.txt",
    "generated_map_object_locators_combat.txt",
)
VFX_LOCATORS: Final[str] = "generated_locators_vfx.txt"
LOCATOR_ID: Final[re.Pattern[str]] = re.compile(r"\bid=(\w+)")
PORT_COLUMNS: Final[int] = 4
ADJACENCY_COLUMNS: Final[int] = 8
STRIP_ROWS: Final[int] = 1024
# A crossing's centre line, one pixel wide, makes a sea cell part of the crossing when it runs at
# least this far inside it: the chain's cells hold the line for most of a sea-cell width, a
# neighbour that the line only grazes does not.
DESIGNED_MIN_PX: Final[int] = 24
LAND_LIKE: Final[frozenset[CellClass]] = frozenset(
    {CellClass.LAND, CellClass.WASTELAND, CellClass.NON_OWNABLE}
)
PERMILLE: Final[int] = 1000
# Pixels of the game's map kept round a cell whose shore is trimmed.
TRIM_MARGIN: Final[int] = 3
# No current of the game is stronger than this (vanilla 1.4.3: 54 to 125).
MAX_STRENGTH: Final[float] = 200.0


@dataclass(frozen=True, slots=True)
class VanillaPort:
    """One row of the game's ``ports.csv``: the sea zone and the coordinates, as written."""

    sea: str
    x: str
    y: str


def read_ports(text: str) -> dict[str, VanillaPort]:
    """The rows of ``ports.csv`` by land location."""
    ports: dict[str, VanillaPort] = {}
    for line in text.splitlines()[1:]:
        fields = [field.strip() for field in line.split(";")]
        if len(fields) >= PORT_COLUMNS and fields[0]:
            ports[fields[0]] = VanillaPort(fields[1], fields[2], fields[3])
    return ports


def foreign_coast(  # noqa: PLR0913 - the map, world, contacts, ports and what was replaced.
    game_map: Eu5Map,
    world: NewWorld,
    contacts: Collection[tuple[int, int]],
    ports: Mapping[str, VanillaPort],
    removed: Collection[str],
    *,
    portless_land: bool = False,
) -> ForeignCoast:
    """The vanilla land that touches generated sea cells, sorted by what becomes of its port.

    With ``portless_land`` a vanilla land location that has no port row is no coast for a port.
    The game leaves 292 sea zones without a port that touch only locations without a row: every
    coastal land without a row lacks ``natural_harbor_suitability``, every coastal land with a row
    has it, and the baseline logs of the checker hold no line about the zones [V-LOCAL 1.4.9,
    V-GAME 1.4.1 and 1.4.2]. A generated cell that touches only such land needs no port.
    """
    free: dict[str, set[int]] = {}
    held: set[int] = set()
    for label, cell in sorted(contacts):
        if (
            world.classes[cell] is not CellClass.SEA
            or game_map.classes[label] is not CellClass.LAND
        ):
            continue
        key = game_map.keys[label]
        port = ports.get(key)
        if portless_land and port is None:
            continue
        if port is not None and port.sea in removed:
            free.setdefault(key, set()).add(cell)
        else:
            held.add(cell)
    return ForeignCoast({key: frozenset(cells) for key, cells in free.items()}, frozenset(held))


def _window(mask: np.ndarray[tuple[int, ...], np.dtype[np.bool_]]) -> tuple[slice, int, int]:
    """The rows of the pixels of ``mask`` and the columns that run a few pixels beyond them (they
    may lie outside the raster, where the game's map goes on), with ``TRIM_MARGIN`` around."""
    rows, columns = np.nonzero(mask)
    height = mask.shape[0]
    return (
        slice(
            max(int(rows.min()) - TRIM_MARGIN, 0), min(int(rows.max()) + TRIM_MARGIN + 1, height)
        ),
        int(columns.min()) - TRIM_MARGIN,
        int(columns.max()) + TRIM_MARGIN + 1,
    )


def _writable[Pixel: np.generic](
    array: np.ndarray[tuple[int, ...], np.dtype[Pixel]],
) -> np.ndarray[tuple[int, ...], np.dtype[Pixel]]:
    """``array`` itself when it can be written to, else a copy."""
    return array if array.flags.writeable else array.copy()


def trim_held_coast(
    game_map: Eu5Map,
    canvas: Canvas,
    world: NewWorld,
    *,
    ports: Mapping[str, VanillaPort],
    removed: Collection[str],
) -> tuple[Eu5Map, Canvas, NewWorld, dict[str, int]]:
    """The map, canvas and world without the shores that no generated port can serve.

    A generated sea cell that touches vanilla land whose port stays with a retained zone, and no
    land of the generated world, could only be served by folding a chain of cells into it
    (``rnw.ports``). The band of the cell along that land goes to the retained water beside it
    that has a port of its own (``rnw.coast_trim``): the pixels leave the canvas and take that
    water's label and colour on the map. The export owns the arrays of the map's labels and
    colours, the canvas mask and the world's labels (the colours of the map are written into it
    as well), so they are edited where they stand, which a copy of a raster of 130 million pixels
    would cost; nothing may be reading them meanwhile. Returns the map, the canvas and the world
    (new objects sharing the edited arrays) and the counts of cells found, trimmed and left, and
    of the pixels taken; the arguments are returned as they are when no cell needs it.
    """
    contacts = outside_contacts(game_map, canvas, world, len(game_map.keys))
    foreign = foreign_coast(game_map, world, contacts, ports, removed, portless_land=True)
    links, _ = coast_links(world, foreign, pair_lengths(world))
    touched = {sea for seas in links.values() for sea in seas}
    stranded = sorted(foreign.held - touched)
    counts = {"stranded_shores": len(stranded), "trimmed_shores": 0, "trimmed_pixels": 0}
    if not stranded:
        return game_map, canvas, world, counts
    served_zones = {port.sea for key, port in ports.items() if key not in removed}
    count = len(game_map.keys)
    held = np.zeros(count + 1, dtype=bool)
    water = np.zeros(count + 1, dtype=bool)
    for label, key in enumerate(game_map.keys):
        if game_map.classes[label] is CellClass.LAND:
            port = ports.get(key)
            held[label] = port is not None and port.sea not in removed
        elif game_map.classes[label] is CellClass.SEA:
            water[label] = key not in removed and key in served_zones
    trims: list[tuple[int, int, Trim]] = []
    width = world.labels.shape[1]
    for cell in stranded:
        rows, left, right = _window(world.labels == cell)
        columns = np.arange(left, right, dtype=np.int64)
        inner = (columns >= 0) & (columns < width)
        generated = np.full((rows.stop - rows.start, columns.size), -1, dtype=np.int32)
        generated[:, inner] = np.where(
            canvas.mask[rows][:, columns[inner]], world.labels[rows][:, columns[inner]], -1
        )
        trim = trim_cell(
            generated,
            game_map.labels[rows][:, np.asarray(canvas.world_column(columns))],
            cell,
            held,
            water,
        )
        if trim is not None:
            trims.append((rows.start, left, trim))
    if not trims:
        return game_map, canvas, world, counts
    labels = _writable(world.labels)
    mask = _writable(canvas.mask)
    map_labels = _writable(game_map.labels)
    map_rgb = _writable(game_map.rgb)
    given_rows: list[np.ndarray[tuple[int, ...], np.dtype[np.int64]]] = []
    given_columns: list[np.ndarray[tuple[int, ...], np.dtype[np.int64]]] = []
    for top, left, trim in trims:
        down = trim.rows + top
        over = trim.columns + left
        labels[down, over] = -1
        mask[down, over] = False
        across = np.asarray(canvas.world_column(over))
        map_labels[down, across] = trim.labels
        packed = game_map.colors[trim.labels]
        map_rgb[down, across] = np.stack(
            [(packed >> 16) & 0xFF, (packed >> 8) & 0xFF, packed & 0xFF], axis=1
        ).astype(np.uint8)
        given_rows.append(down)
        given_columns.append(across)
    counts["trimmed_shores"] = len(trims)
    counts["trimmed_pixels"] = int(sum(part.size for part in given_rows))
    fresh = derive_world(labels, world.classes, world.elevation, wrap_x=world.wrap_x)
    return (
        replace(game_map, labels=map_labels, rgb=map_rgb),
        replace(
            canvas,
            mask=mask,
            annexed=(np.concatenate(given_rows), np.concatenate(given_columns)),
        ),
        replace(
            world,
            labels=labels,
            pixels=fresh.pixels,
            centroids=fresh.centroids,
            interior=fresh.interior,
            mean_elevation=fresh.mean_elevation,
            spread=fresh.spread,
            edges=fresh.edges,
        ),
        counts,
    )


VANILLA_TEMPLATE: Final[re.Pattern[str]] = re.compile(
    r"^(\w+)\s*=\s*\{([^\n]*)\}\s*$", re.MULTILINE
)


@dataclass(frozen=True, slots=True)
class VanillaWater:
    """What a game location template says of a zone of water: its topography, its current."""

    topography: str
    current: Vector | None


def read_waters(templates: str) -> dict[str, VanillaWater]:
    """The topography and the current (hundredths) of every template of ``location_templates``."""
    waters: dict[str, VanillaWater] = {}
    for entry in VANILLA_TEMPLATE.finditer(templates):
        topography = TOPOGRAPHY.search(entry.group(2))
        found = CURRENT.search(entry.group(2))
        if topography is not None:
            waters[entry.group(1)] = VanillaWater(
                topography.group(1),
                None
                if found is None
                else (
                    round(float(found.group(1)) * HUNDREDTHS),
                    round(float(found.group(2)) * HUNDREDTHS),
                ),
            )
    return waters


@dataclass(frozen=True, slots=True)
class Coast:
    """A world whose coastal sea zones can all have ports, and what meets the game's map.

    ``samples`` are the currents of the game's lanes that touch a generated cell, ``courses`` where
    the currents of the lanes that the canvas replaced ran over the generated cells, ``docks``
    the generated cells that touch water of the game's that ships can enter, ``shore`` those that
    touch land of the game's (an islet inside the canvas, the land at its edge).
    ``outside_water`` records all retained water contacts when a basin may share a retained shore.
    """

    world: NewWorld
    foreign: ForeignCoast
    samples: dict[int, list[Vector]]
    courses: dict[int, Course]
    docks: frozenset[int]
    shore: frozenset[int]
    merged: int
    designed: frozenset[int] = frozenset()
    source_cells: tuple[int, ...] = ()
    outside_water: frozenset[int] | None = None
    land_borders: tuple[tuple[int, int], ...] = ()

    def renumbered(self, world: NewWorld, cell_of: Sequence[int], keep: Collection[int]) -> Coast:
        """This coast in ``world``, whose cells are the old ones folded as ``cell_of`` says.

        ``keep`` are the old cells whose courses and currents stay: those that were not folded.
        """
        return Coast(
            world,
            self.foreign.renumbered(cell_of),
            {cell_of[cell]: vectors for cell, vectors in self.samples.items() if cell in keep},
            {cell_of[cell]: course for cell, course in self.courses.items() if cell in keep},
            frozenset(cell_of[cell] for cell in self.docks if cell in keep),
            frozenset(cell_of[cell] for cell in self.shore if cell in keep),
            self.merged,
            frozenset(cell_of[cell] for cell in self.designed if cell in keep),
            tuple(cell_of[cell] for cell in self.source_cells),
            None
            if self.outside_water is None
            else frozenset(cell_of[cell] for cell in self.outside_water),
            tuple((old, cell_of[cell]) for old, cell in self.land_borders),
        )


def settle_coast(  # noqa: PLR0913 - the coast reads the map, canvas, world, ports and templates.
    game_map: Eu5Map,
    canvas: Canvas,
    world: NewWorld,
    *,
    ports: Mapping[str, VanillaPort],
    vanilla: Mapping[str, VanillaWater],
    removed: Collection[str],
    designed: np.ndarray[tuple[int, ...], np.dtype[np.bool_]] | None = None,
    minimum_sea: int = 0,
    dissolve: bool = False,
    classify_shared_basins: bool = False,
    portless_land: bool = False,
) -> Coast:
    """Settle the sea cells of ``world`` against ports; collect the game's lanes beside it.

    With ``dissolve`` a sea cell without a port is divided among the served cells beside it where
    it can be (``rnw.ports.settle_seas``), not folded into one of them.
    """
    contacts = outside_contacts(game_map, canvas, world, len(game_map.keys))
    settled = settle_seas(
        world,
        foreign_coast(game_map, world, contacts, ports, removed, portless_land=portless_land),
        shared_coast=world.wrap_x,
        minimum_sea=minimum_sea,
        dissolve=dissolve,
    )
    samples: dict[int, list[Vector]] = {}
    docks: set[int] = set()
    shore: set[int] = set()
    for label, cell in sorted(contacts):
        if game_map.classes[label] in LAND_LIKE and world.classes[cell] is CellClass.SEA:
            shore.add(settled.cell_of[cell])
        water = vanilla.get(game_map.keys[label])
        if (
            game_map.classes[label] is not CellClass.SEA
            or water is None
            or water.topography == Topography.OCEAN_WASTELAND
        ):
            continue
        docks.add(settled.cell_of[cell])
        if water.topography == Topography.DEEP_OCEAN and water.current is not None:
            samples.setdefault(settled.cell_of[cell], []).append(water.current)
    designed_cells: set[int] = set()
    if designed is not None:
        if designed.shape != settled.world.labels.shape:
            message = "Designed ocean corridors do not fit the generated world"
            raise ValueError(message)
        coverage = np.zeros(len(settled.world.classes), dtype=np.int64)
        for start in range(0, designed.shape[0], STRIP_ROWS):
            rows = slice(start, min(designed.shape[0], start + STRIP_ROWS))
            labels = settled.world.labels[rows]
            inside = designed[rows] & (labels >= 0)
            coverage += np.bincount(labels[inside], minlength=len(coverage))
        designed_cells = {
            cell
            for cell, size in enumerate(coverage.tolist())
            if settled.world.classes[cell] is CellClass.SEA and size >= DESIGNED_MIN_PX
        }
    return Coast(
        settled.world,
        settled.foreign,
        samples,
        courses_over(game_map, canvas, settled.world, vanilla),
        frozenset(docks),
        frozenset(shore),
        settled.merged,
        frozenset(designed_cells),
        settled.cell_of if world.wrap_x else (),
        frozenset(
            settled.cell_of[cell]
            for label, cell in contacts
            if game_map.classes[label] in {CellClass.SEA, CellClass.LAKE}
            and world.classes[cell] is CellClass.SEA
        )
        if classify_shared_basins
        else None,
        tuple(
            (old, settled.cell_of[cell])
            for old, cell in sorted(contacts)
            if game_map.classes[old] is CellClass.LAND and world.classes[cell] is CellClass.LAND
        )
        if classify_shared_basins
        else (),
    )


def courses_over(
    game_map: Eu5Map, canvas: Canvas, world: NewWorld, vanilla: Mapping[str, VanillaWater]
) -> dict[int, Course]:
    """Where the currents of the game's deep zones that the canvas replaced ran over ``world``.

    For every generated cell, the share of its pixels (permille) that lay in such a zone, and the
    mean of their currents over those pixels.
    """
    count = len(game_map.keys)
    lane = np.zeros(count + 1, dtype=bool)
    east = np.zeros(count + 1, dtype=np.int64)
    north = np.zeros(count + 1, dtype=np.int64)
    for label, key in enumerate(game_map.keys):
        water = vanilla.get(key)
        if (
            canvas.removed[label]
            and water is not None
            and water.topography == Topography.DEEP_OCEAN
            and water.current is not None
        ):
            lane[label] = True
            east[label], north[label] = water.current
    cells = len(world.classes)
    area = np.zeros(cells, dtype=np.int64)
    east_sum = np.zeros(cells, dtype=np.float64)
    north_sum = np.zeros(cells, dtype=np.float64)
    height, crop = world.labels.shape
    columns = (np.arange(crop, dtype=np.int64) + canvas.col0 - canvas.roll) % canvas.shape[1]
    for start in range(0, height, STRIP_ROWS):
        rows = slice(start, min(height, start + STRIP_ROWS))
        old = np.take(game_map.labels[rows], columns, axis=1)
        generated = world.labels[rows]
        on = lane[old] & (generated >= 0)
        found, were = generated[on], old[on]
        area += np.bincount(found, minlength=cells)
        east_sum += np.bincount(found, weights=east[were], minlength=cells)
        north_sum += np.bincount(found, weights=north[were], minlength=cells)
    courses: dict[int, Course] = {}
    for cell in np.flatnonzero(area).tolist():
        if world.classes[cell] is CellClass.SEA:
            courses[cell] = Course(
                int(PERMILLE * area[cell] // max(1, int(world.pixels[cell]))),
                (
                    round(float(east_sum[cell]) / int(area[cell])),
                    round(float(north_sum[cell]) / int(area[cell])),
                ),
            )
    return courses


def current_bands(
    game_map: Eu5Map, canvas: Canvas, vanilla: Mapping[str, VanillaWater]
) -> np.ndarray[tuple[int, ...], np.dtype[np.bool_]]:
    """The replaced vanilla current footprints, in the generation canvas's coordinates."""
    lane = np.zeros(len(game_map.keys) + 1, dtype=np.bool_)
    for label, key in enumerate(game_map.keys):
        water = vanilla.get(key)
        if (
            canvas.removed[label]
            and water is not None
            and water.topography == Topography.DEEP_OCEAN
            and water.current is not None
        ):
            lane[label] = True
    height, crop = canvas.mask.shape
    columns = (np.arange(crop, dtype=np.int64) + canvas.col0 - canvas.roll) % canvas.shape[1]
    bands = np.empty((height, crop), dtype=np.bool_)
    for start in range(0, height, STRIP_ROWS):
        rows = slice(start, min(height, start + STRIP_ROWS))
        bands[rows] = lane[np.take(game_map.labels[rows], columns, axis=1)] & canvas.mask[rows]
    return bands


@dataclass(frozen=True, slots=True)
class Water:
    """The water of the final world: its coast, its shapes, its lanes and their currents.

    ``zones`` are the cells of impassable water (each was folded from the cells of its zone),
    ``flows`` the current of each lane cell, ``linked`` how many deep cells were made lanes to
    join water to the game's, ``sealed`` how many stretches of water no lane could join,
    ``crossings`` the pairs of lands that a strait divides narrowly enough to cross.
    ``completed`` counts deep cells opened to finish ocean-lane ends, ``uncurrented`` the
    lane cells that lie on no clear course and so have no current.
    """

    coast: Coast
    waters: Waters
    lanes: frozenset[int]
    zones: frozenset[int]
    flows: dict[int, Vector]
    linked: int
    sealed: int
    crossings: tuple[Crossing, ...] = ()
    local_pairs: int = 0
    shortcuts: int = 0
    completed: int = 0
    uncurrented: int = 0
    external_crossings: tuple[ExternalCrossing, ...] = ()


def shape_water(coast: Coast, *, regular_grid: bool = False) -> Water:
    """Choose the lanes, fold the shut deep water into zones, and give the lanes their currents.

    The lanes are the navigable deep water. A lane cell carries a current only where the cells
    form a clear course that continues a current of the game (``rnw.currents``); every other lane
    cell stays navigable deep ocean without an arrow, as one of the game's 750 deep zones is.
    """
    waters = analyse(coast.world, coast.shore, outside_water=coast.outside_water)
    original_topography = waters.topography
    original_scale = waters.scale
    chosen = plan_lanes(
        coast.world,
        waters,
        coast.courses,
        coast.samples,
        coast.docks,
        preferred=coast.designed,
    )
    if regular_grid:
        # Keep substantive deep basins. A line or group of at most two cells
        # belongs to the navigable sea grid and must not turn into a closed zone.
        minimum_basin_cells = 3
        opened = frozenset(
            cell for zone in chosen.zones if len(zone) < minimum_basin_cells for cell in zone
        )
        chosen = replace(
            chosen,
            zones=tuple(zone for zone in chosen.zones if len(zone) >= minimum_basin_cells),
            ordinary=chosen.ordinary | opened,
        )
    fold = {cell: zone[0] for zone in chosen.zones for cell in zone[1:]}
    if fold:
        world, cell_of = relabel(coast.world, fold)
        final = coast.renumbered(world, cell_of, set(range(len(coast.world.classes))) - set(fold))
        waters = analyse(world, final.shore, outside_water=final.outside_water)
    else:
        world, cell_of, final = coast.world, tuple(range(len(coast.world.classes))), coast
    lanes = frozenset(cell_of[cell] for cell in chosen.lanes)
    zones = frozenset(cell_of[zone[0]] for zone in chosen.zones)
    # Folding a basin changes the cell graph and the scale used by water analysis.
    # Reanalysis can therefore give a planned lane a different water classification.
    # Classify the surviving cells on the original geometry, where lanes were chosen.
    kept = (cell for cell in range(len(coast.world.classes)) if cell not in fold)
    kinds = {cell_of[cell]: original_topography[cell] for cell in kept}
    kinds.update({cell_of[cell]: Topography.OCEAN for cell in chosen.ordinary})
    if any(kinds[cell] is not Topography.DEEP_OCEAN for cell in lanes):
        message = "A planned ocean lane is not deep water"
        raise SeaError(message)
    over = {cell: (course.vector, course.permille) for cell, course in final.courses.items()}
    connectors = final.designed - lanes - zones
    courses = flow(world, lanes, final.samples, over, connectors=connectors)
    check_courses(world, courses.flows)
    topography = tuple(
        Topography.OCEAN_WASTELAND if cell in zones else kinds[cell]
        for cell in range(len(world.classes))
    )
    # Folding changes location areas, not physical route openings. Retain the scale
    # used to construct the lanes so a valid opening cannot become too narrow.
    waters = replace(waters, topography=topography, scale=original_scale)
    if any(
        kind is Topography.DEEP_OCEAN and cell not in lanes for cell, kind in enumerate(topography)
    ):
        message = "Deep ocean water is missing a lane"
        raise SeaError(message)
    strait_rows = tuple(crossings(world))
    result = Water(
        final,
        waters,
        lanes,
        zones,
        courses.flows,
        chosen.linked,
        chosen.sealed,
        strait_rows,
        chosen.local_pairs,
        chosen.shortcuts,
        chosen.completed,
        len(courses.dropped),
    )
    # Check the finished water graph before building expensive textures and scripts.
    _ = _verify_reach(world, final, result)
    return result


def _decimal(hundredths: int) -> str:
    whole, part = divmod(abs(hundredths), HUNDREDTHS)
    return f"{'-' if hundredths < 0 else ''}{whole}.{part:02d}"


def current_text(vector: Vector) -> str:
    """A current as the game writes it: two decimals, east then north."""
    return f"movement_assistance = {{ {_decimal(vector[0])} {_decimal(vector[1])} }}"


class SeaError(ValueError):
    """The written ports, topography or currents do not hold what the water needs."""


def verify_seas(
    texts: tuple[str, str, str], plan: Plan, world: NewWorld, coast: Coast, water: Water
) -> dict[str, object]:
    """Read ``ports.csv``, the templates and ``default.map`` (``texts``) as written; check them.

    Every land location has one port row at most, to a sea zone it touches; every land cell and
    every vanilla land of the coast that touches the sea has a row; every sea zone that touches
    a land location is named by a row; every generated sea cell has the topography and, when it
    is a lane, the current that was planned; the impassable zones are in the lists of the sea
    zones and of the impassable locations, and no other generated water is; the water ships can
    enter reaches the game's.
    """
    ports_text, templates_text, map_text = texts
    ports = _verify_ports(ports_text, plan, world, coast)
    return {
        "ports_checked": ports,
        **_verify_templates(templates_text, plan, water),
        **_verify_lists(map_text, plan, water),
        **_verify_reach(world, coast, water),
    }


def _touching(world: NewWorld) -> dict[int, set[int]]:
    touching: dict[int, set[int]] = {cell: set() for cell in range(len(world.classes))}
    for first, second in world.edges:
        touching[first].add(second)
        touching[second].add(first)
    return touching


def _verify_ports(ports_text: str, plan: Plan, world: NewWorld, coast: Coast) -> int:
    index = {cell.key: number for number, cell in enumerate(plan.cells)}
    kinds = [cell.kind for cell in plan.cells]
    lines = [line for line in ports_text.splitlines()[1:] if line.strip()]
    rows = read_ports(ports_text)
    if len(rows) != len(lines):
        message = "ports.csv names a land location twice"
        raise SeaError(message)
    touching = _touching(world)
    served: set[int] = set()
    for key, port in rows.items():
        sea = index.get(port.sea)
        if sea is None:
            continue
        land = index.get(key)
        near = touching[land] if land is not None else coast.foreign.free.get(key, frozenset())
        if land is not None and (
            kinds[land] is not CellClass.LAND or kinds[sea] is not CellClass.SEA
        ):
            message = f"Port {key} to {port.sea} is not from land to sea"
            raise SeaError(message)
        if sea not in near:
            message = f"Port {key} names {port.sea}, which it does not touch"
            raise SeaError(message)
        served.add(sea)
    for key in sorted(coast.foreign.free):
        if key not in rows or rows[key].sea not in index:
            message = f"Vanilla land {key} lost its port to a replaced sea zone and has none"
            raise SeaError(message)
    for number, cell in enumerate(plan.cells):
        near = [kinds[other] for other in touching[number]]
        if cell.kind is CellClass.LAND and CellClass.SEA in near and cell.key not in rows:
            message = f"Coastal land {cell.key} has no port"
            raise SeaError(message)
        if cell.kind is CellClass.SEA and CellClass.LAND in near and number not in served:
            message = f"Coastal sea zone {cell.key} has no port connected to it"
            raise SeaError(message)
    return len(rows)


def _verify_templates(templates_text: str, plan: Plan, water: Water) -> dict[str, object]:
    index = {cell.key: number for number, cell in enumerate(plan.cells)}
    found: Counter[str] = Counter()
    currents = 0
    for entry in VANILLA_TEMPLATE.finditer(templates_text):
        number = index.get(entry.group(1))
        if number is None or plan.cells[number].kind is not CellClass.SEA:
            continue
        body = entry.group(2)
        topography = TOPOGRAPHY.search(body)
        planned = water.waters.topography[number]
        if topography is None or planned is None or topography.group(1) != planned:
            message = f"Sea zone {entry.group(1)} is not written as {planned}"
            raise SeaError(message)
        current = CURRENT.search(body)
        if (current is not None) != (number in water.flows):
            message = f"Sea zone {entry.group(1)} ({planned}) and its current do not agree"
            raise SeaError(message)
        if current is not None:
            strength = math.hypot(float(current.group(1)), float(current.group(2)))
            if not 1.0 <= strength <= MAX_STRENGTH:
                message = f"Sea zone {entry.group(1)} has a current of strength {strength}"
                raise SeaError(message)
            currents += 1
        found[str(planned)] += 1
    # Several internal closed cells may be one connected final ocean location.
    identities = {cell.key: number for number, cell in enumerate(plan.cells)}
    expected = Counter(
        str(water.waters.topography[number])
        for number in identities.values()
        if water.waters.topography[number] is not None
    )
    if found != expected:
        message = f"Sea templates written {dict(found)}, planned {dict(expected)}"
        raise SeaError(message)
    return {"topography": dict(sorted(found.items())), "currents": currents}


def _verify_lists(map_text: str, plan: Plan, water: Water) -> dict[str, object]:
    lists = class_lists(map_text)
    seas = set(lists["sea_zones"])
    shut = set(lists["impassable_mountains"])
    for number, cell in enumerate(plan.cells):
        if cell.kind is not CellClass.SEA:
            continue
        if cell.key not in seas:
            message = f"Sea zone {cell.key} is not in the list of sea zones"
            raise SeaError(message)
        if (cell.key in shut) != (number in water.zones):
            message = f"Sea zone {cell.key} is wrongly in or out of the impassable locations"
            raise SeaError(message)
    for number in water.lanes:
        if water.waters.topography[number] is not Topography.DEEP_OCEAN:
            message = f"Lane {plan.cells[number].key} is not deep ocean"
            raise SeaError(message)
    if not set(water.flows) <= water.lanes:
        message = "A current lies on a cell that is no lane"
        raise SeaError(message)
    deep = [
        number
        for number, kind in enumerate(water.waters.topography)
        if kind is Topography.DEEP_OCEAN and number not in water.lanes
    ]
    if deep:
        message = f"{len(deep)} deep ocean cells are no lane and carry no current"
        raise SeaError(message)
    return {"impassable_checked": len(water.zones), "lanes_checked": len(water.lanes)}


def _verify_reach(world: NewWorld, coast: Coast, water: Water) -> dict[str, object]:
    """Every ocean coast is reachable; a physically enclosed inland sea is independent."""
    sea = [number for number, kind in enumerate(world.classes) if kind is CellClass.SEA]
    shut = water.zones
    reached = set(coast.docks) - shut
    touching = _touching(world)
    queue = sorted(reached)
    while queue:
        cell = queue.pop()
        for other in touching[cell]:
            if other not in reached and other not in shut and world.classes[other] is CellClass.SEA:
                reached.add(other)
                queue.append(other)
    inland = {
        cell for basin in inland_seas(world, outside_water=coast.outside_water) for cell in basin
    }
    cut_off = [
        cell for cell in sea if cell not in shut and cell not in reached and cell not in inland
    ]
    if cut_off:
        message = f"{len(cut_off)} sea cells cannot be reached by sea from the game's water"
        raise SeaError(message)
    navigable = set(sea) - shut
    terminals = (navigable - water.lanes) | set(coast.docks)
    routes = navigation_links(world, water.waters)
    for cell in sorted(water.lanes - terminals):
        neighbours = {other for other, _ in routes[cell]} & navigable
        if not neighbours & terminals and len(neighbours) <= 1:
            message = f"Ocean lane {cell} ends in closed water"
            raise SeaError(message)
    tip = cyclic_end(world, water.lanes, navigable, terminals, links=routes)
    if tip is not None:
        message = f"Ocean lane {tip} has a cyclic end in closed water"
        raise SeaError(message)
    return {"sea_cells_reached": len(reached), "sea_cells_cut_off": len(cut_off)}


@dataclass(frozen=True, slots=True)
class Crossing:
    """Two land cells without a shared border, separated by at most ``CROSSING_PX`` sea pixels.

    ``start`` and ``stop`` are (row, column) in the world's picture: a pixel of ``first`` and a
    pixel of ``second`` where the strait is narrowest; ``through`` is the sea cell between them.
    """

    first: int
    second: int
    through: int
    start: tuple[int, int]
    stop: tuple[int, int]


@dataclass(frozen=True, slots=True)
class ExternalCrossing:
    """A generated African shore and a retained European shore across one sea zone."""

    europe: str
    africa: str
    sea: str
    start: tuple[int, int]
    stop: tuple[int, int]

    def row(self, height: int) -> str:
        y1, x1 = self.start
        y2, x2 = self.stop
        return (
            f"{self.europe};{self.africa};sea;{self.sea};"
            f"{x1};{height - 1 - y1};{x2};{height - 1 - y2};xxx"
        )


def mediterranean_crossing(
    game_map: Eu5Map,
    water: Water,
    plan: Plan,
    landing: tuple[int, int],
    *,
    iberian_only: bool = False,
) -> ExternalCrossing | None:
    """Use the normal crossing detector on both sides of a cropped African approach."""
    row, column = landing
    reach = CROSSING_PX + 8
    if column < reach or column + reach >= game_map.labels.shape[1]:
        return None
    top = max(0, row - reach)
    left = column - reach
    rows = slice(top, row + reach + 1)
    columns = slice(left, column + reach + 1)
    world = water.coast.world
    offset = len(game_map.keys)
    generated = world.labels[rows, columns]
    composite = np.where(generated >= 0, generated + offset, game_map.labels[rows, columns])
    identities, compact = np.unique(composite, return_inverse=True)
    names = game_map.keys + tuple(cell.key for cell in plan.cells)
    classes = game_map.classes + world.classes
    types = tuple(classes[int(cell)] for cell in identities)
    local = derive_world(
        compact.reshape(composite.shape).astype(np.int32), types, np.zeros_like(composite)
    )
    iberian = iberian_mainland(game_map) if iberian_only else None
    for section in sorted(crossing_sections(local), key=lambda s: (s.squared, s.start, s.stop)):
        europe, africa, sea = (
            int(identities[cell]) for cell in (section.first, section.second, section.through)
        )
        if (
            europe >= offset
            or game_map.continents[europe] != "europe"
            or (iberian is not None and not iberian[europe])
            or africa < offset
            or plan.cells[africa - offset].continent != "africa"
            or (game_map.ambiguous[sea] if sea < offset else sea - offset in water.zones)
        ):
            continue
        return ExternalCrossing(
            names[europe],
            names[africa],
            names[sea],
            (section.start[0] + top, section.start[1] + left),
            (section.stop[0] + top, section.stop[1] + left),
        )
    return None


def crossings(world: NewWorld) -> list[Crossing]:
    """The crossings of ``world``, by the numbers of their cells.

    Useful water throats and vanilla-width island links, with the shortest water-only segment
    between shores. Nearby parallel candidates collapse to one section of the physical narrows.
    """
    return [
        Crossing(item.first, item.second, item.through, item.start, item.stop)
        for item in crossing_sections(world)
    ]


def straddles_seam(canvas: Canvas, item: Crossing) -> bool:
    """Whether the two points of a crossing lie on opposite edges of the map picture.

    A strait that runs through the display seam is one place on the continuous canvas, but its
    two points would be a map width apart in ``adjacencies.csv``. The game's own 184 rows are
    all 1 to 9 pixels apart and none crosses an edge [V-LOCAL 2026-10-30], so such a crossing
    is not written; the two lands stay apart by sea.
    """
    width = int(canvas.shape[1])
    first, second = (
        (column + canvas.col0 - canvas.roll) % width for column in (item.start[1], item.stop[1])
    )
    return first - second != item.start[1] - item.stop[1]


def verify_crossings(
    text: str, plan: Plan, world: NewWorld, canvas: Canvas, expected: Sequence[Crossing]
) -> dict[str, object]:
    """Read ``adjacencies.csv`` as written; every generated crossing is as the world has it.

    A row names two land cells without a shared border and a sea cell, with a point on each of
    the two land cells, at most ``CROSSING_PX`` water pixels between them, and the sea cell
    touches both; the rows are exactly the crossings of the world; no pair is twice.
    """
    index = {cell.key: number for number, cell in enumerate(plan.cells)}
    touching = _touching(world)
    height = int(world.labels.shape[0])
    width = int(canvas.shape[1])
    wanted = {
        (item.first, item.second, item.through)
        for item in expected
        if not straddles_seam(canvas, item)
    }
    sections = {
        (item.first, item.second, item.through): (item.start, item.stop)
        for item in expected
        if not straddles_seam(canvas, item)
    }
    seen: set[tuple[int, int, int]] = set()
    for line in text.splitlines()[1:]:
        fields = [field.strip() for field in line.split(";")]
        if len(fields) < ADJACENCY_COLUMNS or fields[0] not in index:
            continue
        first, second, through = (index.get(name, -1) for name in (fields[0], fields[1], fields[3]))
        if fields[2] != "sea" or min(first, second, through) < 0:
            message = (
                f"Crossing {fields[0]} to {fields[1]} is not a sea crossing of generated cells"
            )
            raise SeaError(message)
        if (first, second, through) in seen:
            message = f"Crossing {fields[0]} to {fields[1]} is written twice"
            raise SeaError(message)
        seen.add((first, second, through))
        if through not in touching[first] or through not in touching[second]:
            message = f"Crossing {fields[0]} to {fields[1]} through {fields[3]} does not touch both"
            raise SeaError(message)
        x1, y1, x2, y2 = (int(value) for value in fields[4:8])
        points: list[int] = []
        positions: list[tuple[int, int]] = []
        for x, y in ((x1, y1), (x2, y2)):
            column = (x - canvas.col0 + canvas.roll) % width
            row = height - 1 - y
            inside = 0 <= row < height and 0 <= column < world.labels.shape[1]
            points.append(int(world.labels[row, column]) if inside else -1)
            positions.append((row, column))
        if points != [first, second]:
            message = f"Crossing {fields[0]} to {fields[1]} has a point off its location"
            raise SeaError(message)
        if (x1 - x2) ** 2 + (y1 - y2) ** 2 > (CROSSING_PX + 1) ** 2:
            message = f"Crossing {fields[0]} to {fields[1]} is wider than {CROSSING_PX} pixels"
            raise SeaError(message)
        if any(
            int(world.labels[point]) != through
            for point in crossing_pixels(positions[0], positions[1])[1:-1]
        ):
            message = f"Crossing {fields[0]} to {fields[1]} leaves its through-zone"
            raise SeaError(message)
        planned = sections.get((first, second, through))
        if planned is not None and tuple(positions) != planned:
            message = f"Crossing {fields[0]} to {fields[1]} does not match its planned section"
            raise SeaError(message)
    if seen != wanted:
        message = (
            f"The generated crossings of adjacencies.csv are not the world's: "
            f"{len(seen)} written, {len(wanted)} expected, {len(seen ^ wanted)} apart"
        )
        raise SeaError(message)
    return {"crossings_checked": len(seen)}


def verify_locators(
    files: Mapping[str, str],
    plan: Plan,
    water: Water,
    *,
    all_locations: frozenset[str] | None = None,
) -> dict[str, object]:
    """Read the locators of units and battles (``files`` by their names) as written.

    Every generated land, sea and lake location has one of each and a closed zone has none, as
    the game's own map has it; the engine logs ``map object locator is incomplete`` otherwise
    (the first closed zones had them, C250).
    """
    expected = {
        cell.key
        for number, cell in enumerate(plan.cells)
        if cell.kind in {CellClass.LAND, CellClass.SEA, CellClass.LAKE}
        and number not in water.zones
    }
    ours = {cell.key for cell in plan.cells}
    for name in NO_UNITS:
        if name not in files:
            continue
        found = {key for key in LOCATOR_ID.findall(files[name]) if key in ours}
        if found != expected:
            message = (
                f"{name} has {len(found - expected)} locators too many and "
                f"{len(expected - found)} too few"
            )
            raise SeaError(message)
    if VFX_LOCATORS in files:
        expected_vfx = (
            set(all_locations)
            if all_locations is not None
            else {cell.key for cell in emitted_cells(plan)}
        )
        found_vfx = set(LOCATOR_ID.findall(files[VFX_LOCATORS]))
        if all_locations is None:
            found_vfx &= expected_vfx
        if found_vfx != expected_vfx:
            message = (
                f"{VFX_LOCATORS} has {len(found_vfx - expected_vfx)} locators too many and "
                f"{len(expected_vfx - found_vfx)} too few"
            )
            raise SeaError(message)
    for name, text in files.items():
        identifiers = LOCATOR_ID.findall(text)
        if len(identifiers) != len(set(identifiers)):
            message = f"{name} repeats a location locator"
            raise SeaError(message)
    return {"locators_checked": len(expected)}
