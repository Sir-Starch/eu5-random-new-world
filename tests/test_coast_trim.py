"""A generated sea cell beside retained land that it cannot be given a port for."""

# NumPy stubs type array comparisons, shapes and tolist() as Any.
# pyright: reportAny=false

from __future__ import annotations

import numpy as np

from rnw.coast_trim import trim_cell
from rnw.eu5_canvas import Canvas
from rnw.eu5_map import Eu5Map
from rnw.eu5_seas import VanillaPort, trim_held_coast
from rnw.model import CellClass
from rnw.newworld import derive_world
from rnw.topology import adjacency_pairs, unpack_pairs

LAND, WATER, OTHER = 1, 2, 3


def _window(rows: int, columns: int) -> tuple[np.ndarray, np.ndarray]:
    """A cell that fills the window right of column 10, the game's water on its left."""
    generated = np.full((rows, columns), -1, dtype=np.int32)
    generated[:, 10:] = 0
    vanilla = np.full((rows, columns), WATER, dtype=np.int32)
    vanilla[18:22, :10] = LAND
    return generated, vanilla


def _flags(water: tuple[int, ...] = (WATER,)) -> tuple[np.ndarray, np.ndarray]:
    held = np.zeros(8, dtype=bool)
    held[LAND] = True
    flags = np.zeros(8, dtype=bool)
    flags[list(water)] = True
    return held, flags


def test_the_band_along_the_land_goes_to_the_water_that_touches_it() -> None:
    generated, vanilla = _window(40, 60)
    held, water = _flags()
    trim = trim_cell(generated, vanilla, 0, held, water)
    assert trim is not None
    assert set(trim.labels.tolist()) == {WATER}
    assert 0 < trim.rows.size <= 0.3 * (generated == 0).sum()
    generated[trim.rows, trim.columns] = -1
    vanilla[trim.rows, trim.columns] = trim.labels
    combined = np.where(generated >= 0, generated + 100, vanilla)
    pairs = unpack_pairs(adjacency_pairs(combined, wrap_x=False))
    assert not [pair for pair in pairs if LAND in pair and 100 in pair]


def test_a_cell_that_touches_no_such_land_is_left() -> None:
    generated, vanilla = _window(40, 60)
    held, water = _flags()
    held[LAND] = False
    assert trim_cell(generated, vanilla, 0, held, water) is None


def test_a_cell_with_no_water_beside_it_is_left() -> None:
    generated, vanilla = _window(40, 60)
    vanilla[vanilla == WATER] = OTHER
    held, water = _flags()
    assert trim_cell(generated, vanilla, 0, held, water) is None


def test_a_cell_that_would_lose_much_of_itself_is_left() -> None:
    generated = np.full((12, 14), -1, dtype=np.int32)
    generated[:, 10:] = 0
    vanilla = np.full(generated.shape, WATER, dtype=np.int32)
    vanilla[4:8, :10] = LAND
    held, water = _flags()
    assert trim_cell(generated, vanilla, 0, held, water) is None


def _map(labels: np.ndarray) -> Eu5Map:
    colors = np.array([0x112233, 0x445566, 0x778899], dtype=np.int64)
    rgb = np.stack([(colors >> 16) & 0xFF, (colors >> 8) & 0xFF, colors & 0xFF], axis=-1)
    return Eu5Map(
        keys=("islet", "strait", "gone"),
        colors=colors,
        classes=(CellClass.LAND, CellClass.SEA, CellClass.SEA),
        ambiguous=np.zeros(3, dtype=bool),
        continents=("asia", "asia", "asia"),
        rgb=rgb.astype(np.uint8)[labels],
        labels=labels,
        rivers=np.zeros(labels.shape, dtype=np.uint8),
        locations_chunks=(),
        rivers_chunks=(),
        points=(),
        inputs=(),
    )


def _coast_of_an_islet() -> tuple[Eu5Map, Canvas, np.ndarray]:
    labels = np.full((48, 96), 1, dtype=np.int32)
    labels[:, 16:80] = 2
    labels[20:24, 10:16] = 0
    mask = np.zeros(labels.shape, dtype=bool)
    mask[:, 16:80] = True
    canvas = Canvas(
        roll=0,
        col0=16,
        mask=mask[:, 16:80],
        shape=labels.shape,
        removed=np.array([False, False, True]),
        trimmed=np.zeros(3, dtype=bool),
    )
    return _map(labels), canvas, labels


def test_a_shore_that_no_generated_land_serves_leaves_the_canvas_for_the_retained_water() -> None:
    game_map, canvas, labels = _coast_of_an_islet()
    cells = np.zeros(canvas.mask.shape, dtype=np.int32)
    world = derive_world(cells, (CellClass.SEA,), np.zeros(cells.shape, dtype=np.int32))
    ports = {"islet": VanillaPort("strait", "1", "1")}
    before = labels.copy()
    fixed_map, fixed_canvas, fixed_world, counts = trim_held_coast(
        game_map, canvas, world, ports=ports, removed={"gone"}
    )
    taken = counts["trimmed_pixels"]
    assert counts == {"stranded_shores": 1, "trimmed_shores": 1, "trimmed_pixels": taken}
    assert taken > 0
    # The arrays are edited where they stand, and the new objects share them.
    assert fixed_map.labels is game_map.labels
    assert fixed_canvas.mask is canvas.mask
    assert fixed_world.labels is world.labels
    assert (fixed_world.labels == -1).sum() == taken
    assert int(fixed_world.pixels[0]) == cells.size - taken
    assert (~fixed_canvas.mask).sum() == taken
    assert fixed_canvas.annexed is not None
    assert fixed_canvas.annexed[0].size == taken
    gone = (fixed_map.labels != before) & (before == 2)
    assert gone.sum() == taken
    assert (fixed_map.labels[gone] == 1).all()
    assert (fixed_map.rgb[gone] == [0x44, 0x55, 0x66]).all()
    assert fixed_map.labels[20:24, 15].tolist() == [0, 0, 0, 0]


def test_a_raster_that_cannot_be_written_is_copied_not_edited() -> None:
    game_map, canvas, labels = _coast_of_an_islet()
    cells = np.zeros(canvas.mask.shape, dtype=np.int32)
    world = derive_world(cells, (CellClass.SEA,), np.zeros(cells.shape, dtype=np.int32))
    for array in (game_map.labels, canvas.mask, world.labels):
        array.flags.writeable = False
    before = labels.copy()
    fixed_map, fixed_canvas, fixed_world, counts = trim_held_coast(
        game_map,
        canvas,
        world,
        ports={"islet": VanillaPort("strait", "1", "1")},
        removed={"gone"},
    )
    assert counts["trimmed_pixels"] > 0
    assert (game_map.labels == before).all()
    assert canvas.mask.all()
    assert (world.labels == 0).all()
    assert fixed_map.labels is not game_map.labels
    assert (~fixed_canvas.mask).sum() == counts["trimmed_pixels"]
    assert (fixed_world.labels == -1).sum() == counts["trimmed_pixels"]


def test_nothing_is_changed_where_a_land_of_the_world_serves_the_cell() -> None:
    game_map, canvas, _labels = _coast_of_an_islet()
    cells = np.zeros(canvas.mask.shape, dtype=np.int32)
    cells[:, 40:] = 1
    world = derive_world(
        cells, (CellClass.SEA, CellClass.LAND), np.zeros(cells.shape, dtype=np.int32)
    )
    ports = {"islet": VanillaPort("strait", "1", "1")}
    same = trim_held_coast(game_map, canvas, world, ports=ports, removed={"gone"})
    assert same[0] is game_map
    assert same[1] is canvas
    assert same[2] is world
    assert same[3] == {"stranded_shores": 0, "trimmed_shores": 0, "trimmed_pixels": 0}
