"""Epoch 64: cordilleras, rivers before cells, seeds spaced by the land, rough hills, open vote."""

# NumPy stubs type array comparisons, shapes and tolist() as Any.
# pyright: reportAny=false

from __future__ import annotations

import math
from dataclasses import replace
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import numpy as np
import pytest

from rnw import epoch, eu5_biomes, eu5_nw_export, newworld, relief, watersheds
from rnw.eu5_biomes import (
    CHUNK,
    GROUND_STEP,
    NEIGHBOURS,
    OCTAVE_PARTS,
    SIZE_STEP,
    TOPOGRAPHIES,
    GroundField,
    block_relief,
    calibrated_weights,
    cell_ground_scores,
    cell_ruggedness,
    cell_sizes,
    choose_grounds,
    chosen_pairs,
    class_sizes,
    ground_field,
    integer_cube_root,
    latitude_tenths,
    matched_weights,
    nearest_others,
    octave_parts,
    prior_weights,
    rain_root,
    size_model,
    vote_grounds,
)
from rnw.eu5_canvas import NEW_WORLD
from rnw.eu5_nw_export import NewWorldExportError
from rnw.fields import PERMILLE, upsample
from rnw.model import CellClass
from rnw.newworld import NewWorld, generate_new_world
from rnw.relief import HILL_STEP, cell_roughness
from rnw.rivers import RiverGenerationError
from rnw.settings import NewWorldSettings
from rnw.synth import grow_regions, grow_weighted
from rnw.topology import label_components
from tests.fakes import SIZES

if TYPE_CHECKING:
    from collections.abc import Callable

    from numpy.typing import NDArray

    from rnw.eu5_biomes import ClimateGrid
    from rnw.eu5_canvas import Canvas
    from rnw.eu5_map import Eu5Map
    from rnw.eu5_newworld import Plan

SMALL = NewWorldSettings(
    land_permille=450,
    feature_px=96,
    octaves=3,
    persistence_permille=500,
    coast_margin_px=6,
    min_island_px=24,
    min_lake_px=8,
    max_lake_px=400,
    location_px=14,
    sea_zone_px=40,
    min_cell_px=30,
    min_sea_cell_px=60,
    wasteland_permille=90,
    province_size=6,
    ocean_band_px=32,
)


def _fixed(value: int) -> Callable[..., int]:
    def answer(*_arguments: object, **_options: object) -> int:
        return value

    return answer


def _land(seed: int, shape: tuple[int, int]) -> np.ndarray:
    generator = np.random.default_rng(seed)
    coarse = generator.integers(0, 1000, (shape[0] // 60 + 2, shape[1] // 60 + 2))
    land = upsample(coarse, 60, shape) > 430
    land[:6] = False
    land[-6:] = False
    land[:, :6] = False
    land[:, -6:] = False
    return land


@pytest.mark.parametrize("window", [1, 200, 600])
def test_cordilleras_are_the_same_for_any_strip_height(
    monkeypatch: pytest.MonkeyPatch, window: int
) -> None:
    land = _land(5, (420, 380))
    whole = relief.generate_relief(land, seed=5, margins=True)
    monkeypatch.setattr(relief, "band_rows", _fixed(max(relief.STRIP_FLOOR, window)))
    monkeypatch.setattr(relief, "worker_count", _fixed(3))
    assert np.array_equal(relief.generate_relief(land, seed=5, margins=True), whole)
    assert not np.array_equal(whole, relief.generate_relief(land, seed=5))
    assert np.all(whole[~land] == 0)
    assert int(whole[land].min()) >= relief.COAST_HEIGHT


def test_a_plane_has_no_roughness_and_a_large_cell_reads_as_rough_as_a_small_one() -> None:
    rows, columns = np.mgrid[0:96, 0:120]
    labels = np.where(columns < 30, 0, 1).astype(np.int32)  # a small cell beside a large one
    plane = (6000 + rows * 40 + columns * 25).astype(np.int32)
    # A checkerboard of squares HILL_STEP wide: the height bends by four times 300 both ways.
    squares = np.where((rows // HILL_STEP + columns // HILL_STEP) % 2 == 0, 300, -300)
    assert cell_roughness(labels, plane, 2).tolist() == [0, 0]
    assert cell_roughness(labels, plane + squares.astype(np.int32), 2).tolist() == [1200, 1200]
    # A pixel is read along the directions whose ends are land, and only if one is.
    labels[:, 60:] = -1
    assert cell_roughness(labels, plane + squares.astype(np.int32), 2).tolist() == [1200, 1200]


def test_integer_cube_roots_and_prior_weights_are_exact() -> None:
    for value in (0, 1, 7, 8, 26, 27, 10**12, 10**12 + 1, 3**60 - 1, 3**60):
        root = integer_cube_root(value)
        assert root**3 <= value < (root + 1) ** 3
    weights = prior_weights(np.array([0, 0, 0, 1, 2, 2], dtype=np.int64), 4)
    assert weights[3] == 0
    assert weights[1] > weights[2] > weights[0]


def test_seeds_follow_the_spacing_and_reach_every_island() -> None:
    mask = np.zeros((256, 256), dtype=bool)
    mask[8:248, 8:248] = True
    mask[250:253, 250:253] = True  # a speck too small for any grid seed
    mask[248:250, :] = False
    grid = np.full((8, 8), 1000, dtype=np.int64)
    grid[:, 4:] = 2000
    sites = watersheds.spaced_sites(17, mask, 16, grid)
    again = watersheds.spaced_sites(17, mask, 16, grid)
    assert np.array_equal(sites, again)
    rows, columns = np.nonzero(sites >= 0)
    assert np.all(mask[rows, columns])
    dense = int(np.count_nonzero(columns < 128))
    sparse = int(np.count_nonzero(columns >= 128))
    assert dense > 3 * sparse
    parts = label_components(mask.astype(np.int32))
    assert set(np.unique(parts[mask]).tolist()) <= set(parts[rows, columns].tolist())
    assert sorted(sites[rows, columns].tolist()) == list(range(rows.size))
    # No two seeds of the square lie nearer than SEED_GAP of the mean of their spacings.
    square = rows < 248
    ys, xs = rows[square], columns[square]
    radius = 16 * grid[ys // watersheds.DENSITY_STEP, xs // watersheds.DENSITY_STEP] // 1000
    near = (ys[:, None] - ys[None, :]) ** 2 + (xs[:, None] - xs[None, :]) ** 2
    gap = watersheds.SEED_GAP * (radius[:, None] + radius[None, :])
    np.fill_diagonal(near, 1 << 40)
    assert np.all(4_000_000 * near >= gap * gap)


def test_spacing_powers_are_exact_integers() -> None:
    parts = watersheds.SPACING_PARTS
    exponents = np.arange(-2 * parts, 2 * parts + 1, dtype=np.int64)
    values = watersheds.spacing_permille(exponents)
    assert values[exponents == 0].tolist() == [1000]
    assert values[exponents == parts].tolist() == [2000]
    assert values[exponents == -parts].tolist() == [500]
    assert values[exponents == parts // 2].tolist() == [1414]  # 1000 sqrt(2), floored
    assert np.all(np.diff(values) > 0)
    real = 1000 * np.exp2(exponents / parts)
    assert np.all((values <= real + 1e-6) & (values > real - 2))


def test_cells_grow_up_to_the_walls_and_take_their_pixels() -> None:
    land = np.ones((120, 120), dtype=bool)
    walls = np.zeros_like(land)
    walls[:, 60] = True
    grid = np.full((4, 4), 1000, dtype=np.int64)
    cells = watersheds.river_cells(land, walls, key=3, spacing=30, grid=grid, smallest=10)
    assert np.all(cells >= 0)
    left, right = set(cells[:, :60].ravel().tolist()), set(cells[:, 61:].ravel().tolist())
    assert not left & right
    # Every wall pixel belongs to a cell of one side and touches a cell of the other.
    assert np.all((cells[:, 60] != cells[:, 59]) | (cells[:, 60] != cells[:, 61]))
    assert np.array_equal(grow_regions(land, cells), cells)


def test_a_cell_centre_is_its_own_pixel_nearest_its_mean() -> None:
    grown = np.full((600, 7), -1, dtype=np.int32)
    grown[0:3, 0:3] = 0  # a square holds its mean (1, 1)
    grown[13, :] = 1  # a cup: the mean (12, 3) lies in its hollow, the nearest pixel below it
    grown[10:13, 0] = 1
    grown[10:13, 6] = 1
    grown[20, [0, 6]] = 2  # two pixels as near to the mean (20, 3): the first in raster order
    grown[590:600, 2] = 3  # beyond the first strip of rows: the mean row 594
    grown[[500, 520], 4] = 5  # a tie across two strips keeps the earlier pixel
    flat = np.array([0, 13 * 7, 20 * 7, 590 * 7 + 2, 300 * 7, 520 * 7 + 4], dtype=np.int64)
    centres = watersheds._centre_pixels(grown, flat)  # pyright: ignore[reportPrivateUsage]
    # Cell 4 grew nothing and keeps its seed's pixel.
    assert centres.tolist() == [1 * 7 + 1, 13 * 7 + 3, 20 * 7, 594 * 7 + 2, 300 * 7, 500 * 7 + 4]


def test_shore_cells_touch_water_across_strips(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(watersheds, "CENTRE_STRIP", 2)
    land = np.ones((7, 6), dtype=bool)
    land[2, 4:] = False  # water in the second strip, beside cell 1 in the first and cell 2
    land[:, 0] = False  # and beside cell 0
    grown = np.full(land.shape, -1, dtype=np.int32)
    grown[:, 1:3] = 0
    grown[:2, 3:] = 1
    grown[3:5, 3:] = 2
    grown[5:, 3:] = 3  # inland
    shore = watersheds._shore_cells(grown, land, 5)  # pyright: ignore[reportPrivateUsage]
    # Cell 4 grew nothing.
    assert shore.tolist() == [True, True, True, False, False]


def test_relaxed_cells_are_even_up_to_the_coast(monkeypatch: pytest.MonkeyPatch) -> None:
    land = np.zeros((256, 512), dtype=bool)
    land[:, 64:] = True
    walls = np.zeros_like(land)
    grid = np.full((8, 16), 1000, dtype=np.int64)
    steps = (watersheds.RELAX_STEPS, watersheds.SHORE_FEEDBACK_STEPS)
    assert min(steps) > 0

    def sizes(relax: int, feedback: int) -> tuple[float, float]:
        """The coastal cells' mean size over the inner ones' and the inner ones' spread."""
        monkeypatch.setattr(watersheds, "RELAX_STEPS", relax)
        monkeypatch.setattr(watersheds, "SHORE_FEEDBACK_STEPS", feedback)
        cells = watersheds.river_cells(land, walls, key=5, spacing=32, grid=grid, smallest=10)
        pixels = np.bincount(cells[cells >= 0])
        coastal = np.unique(cells[:, 64])
        edges = np.unique(np.concatenate([cells[0], cells[-1], cells[:, -1], coastal]))
        inner = np.setdiff1d(np.flatnonzero(pixels), edges)
        ratio = float(pixels[coastal].mean() / pixels[inner].mean())
        return ratio, float(np.log2(pixels[inner]).std())

    thrown, relaxed = sizes(0, 0), sizes(*steps)
    assert abs(1 - relaxed[0]) < abs(1 - thrown[0])
    assert relaxed[1] < thrown[1] * 1.1


def test_a_shore_cell_is_sped_to_its_share_of_its_neighbourhood() -> None:
    grown = np.full((2, 70), -1, dtype=np.int32)
    grown[:, :5] = 0  # 10 pixels beside 1 (60): half of the 70 is its share, 35
    grown[:, 5:35] = 1
    grown[:, 36:66] = 2  # 60 pixels beside 1 across a wall pixel: not its neighbour
    grown[:, 66:] = 3  # 8 pixels beside 2: their share is 34 each
    planned = np.full(4, 1000, dtype=np.int64)
    gain = np.full(4, 1000, dtype=np.int64)
    shore = np.array([True, False, True, True])
    found = watersheds._shore_gains(grown, planned, gain, shore)  # pyright: ignore[reportPrivateUsage]
    # 0: the root of 35 over 10; 1 is inland and keeps its speed; 2: the root of 34 over 60;
    # 3: twice as fast, no more (the root of 34 over 8 is 2.06).
    assert found.tolist() == [1870, 1000, 752, 2000]
    # A twice larger spacing plans four times the land; the factors stay within their range.
    wide = watersheds._shore_gains(grown, np.array([1000, 2000, 1000, 1000]), gain, shore)  # pyright: ignore[reportPrivateUsage]
    assert int(wide[0]) == math.isqrt(14 * 1000 * 1000 // 10)
    assert watersheds._shore_gains(grown, planned, np.full(4, 3000), shore).max() == 4000  # pyright: ignore[reportPrivateUsage]


def test_a_coastal_cell_is_sped_to_its_plan_at_the_inland_density() -> None:
    grown = np.full((2, 70), -1, dtype=np.int32)
    grown[:, :5] = 0  # 10 pixels on the shore, beside the inland 1 (60 pixels)
    grown[:, 5:35] = 1
    grown[:, 36:56] = 2  # 40 inland pixels across a wall pixel
    grown[:, 56:60] = 3  # 8 pixels on the shore beside 2, its seed far from the inland seeds
    planned = np.full(4, 1000, dtype=np.int64)
    gain = np.full(4, 1000, dtype=np.int64)
    shore = np.array([True, False, False, True])
    blocks = (np.zeros(4, dtype=np.int64), np.array([0, 1, 2, 9], dtype=np.int64))

    def gains(offset: int) -> list[int]:
        offsets = np.array([offset, 0, 0, offset], dtype=np.int64)
        return watersheds._density_gains(  # pyright: ignore[reportPrivateUsage]
            grown, planned, gain, shore, blocks=blocks, shape=(1, 20), offsets=offsets
        ).tolist()

    # 0: the inland seeds within four blocks (1 and 2, the columns wrapping) grew 100 pixels for
    # two planned squares, so its plan is 50 pixels: twice as fast, no more (the root of 50 over
    # 10 is 2.24); an octave smaller, 25: the root of 25 over 10. 1 and 2 are inland and keep
    # their speed. 3 has no inland seed so near and is sped to its share of its neighbourhood: the
    # root of 24 over 8.
    assert gains(0) == [2000, 1000, 1000, 1732]
    assert gains(-1000) == [math.isqrt(25 * 1000 * 1000 // 10), 1000, 1000, 1732]


def test_an_inland_cell_is_kept_within_a_band_of_its_plan() -> None:
    grown = np.zeros((2, 51), dtype=np.int32)
    grown[:, 45:] = 1  # 10 pixels hemmed in beside 90
    grown[:, 50] = 2  # 2 pixels, planned a quarter of the area of the others
    planned = np.array([1000, 1000, 500], dtype=np.int64)
    gain = np.full(3, 1000, dtype=np.int64)
    shore = np.zeros(3, dtype=bool)
    blocks = (np.zeros(3, dtype=np.int64), np.array([0, 1, 1], dtype=np.int64))
    out = watersheds._density_gains(  # pyright: ignore[reportPrivateUsage]
        grown, planned, gain, shore, blocks=blocks, shape=(1, 8), offsets=np.zeros(3, np.int64)
    ).tolist()
    # The three grew 102 pixels for 2.25 planned squares: 45 for each square. 0 (90) lies over
    # 2^(3/4) of that (75) and is slowed to it, 1 (10) under 2^(-3/4) (26) and sped to it, 2 (2
    # against 11) to 6.
    assert out == [
        math.isqrt(75 * 1000 * 1000 // 90),
        math.isqrt(26 * 1000 * 1000 // 10),
        math.isqrt(6 * 1000 * 1000 // 2),
    ]


def test_coastal_cells_follow_their_offset_by_the_sea() -> None:
    land = np.zeros((256, 512), dtype=bool)
    land[:, 64:] = True
    walls = np.zeros_like(land)
    grid = np.full((8, 16), 1000, dtype=np.int64)

    def ratio(offset: int) -> float:
        """The coastal cells' mean size over the inner ones'."""
        cells = watersheds.river_cells(
            land,
            walls,
            key=5,
            spacing=32,
            grid=grid,
            smallest=10,
            coast=lambda _grown, count: np.full(count, offset, dtype=np.int64),
        )
        pixels = np.bincount(cells[cells >= 0])
        coastal = np.unique(cells[:, 64])
        edges = np.unique(np.concatenate([cells[0], cells[-1], cells[:, -1], coastal]))
        inner = np.setdiff1d(np.flatnonzero(pixels), edges)
        return float(pixels[coastal].mean() / pixels[inner].mean())

    level, smaller = ratio(0), ratio(-1000)
    assert abs(math.log2(level)) < 0.25
    assert smaller < level * 0.9


def test_coastal_offsets_are_the_grounds_by_the_sea() -> None:
    land = _land(9, (640, 640))
    height = relief.generate_relief(land, seed=9)
    climate = watersheds.domain_climate(land, np.zeros_like(land), height)
    ground = ground_field(SIZES, land, height, climate)
    grid = watersheds.spacing_grid(
        land, height, climate, sea=~land, polar_rows=0, sizes=SIZES, ground=ground, spacing=32
    )
    cells = watersheds.river_cells(
        land, np.zeros_like(land), key=1, spacing=32, grid=grid, smallest=40
    )
    count = int(cells.max()) + 1
    sea = ~land
    sea[: land.shape[0] // 2] = False  # the northern water is a lake: its shore is inland
    offsets = eu5_biomes.coastal_offsets(
        SIZES, cells, count, height=height, grid=climate, sea=sea, ground=ground
    )
    _, _, _, coastal = eu5_biomes.cell_readings(cells, count, height, climate, sea, ground=ground)
    assert coastal.any()
    assert not coastal.all()
    assert np.all(offsets[~coastal] == 0)
    flatland = int(SIZES.offsets[0, TOPOGRAPHIES.index("flatland")])
    allowed = {int(value) - flatland for value in SIZES.offsets[1]}
    assert set(offsets[coastal].tolist()) <= allowed


def test_the_land_widens_gently_toward_the_polar_bands() -> None:
    shape = (16, 8)
    polar = np.zeros(shape, dtype=bool)
    polar[:2] = True
    polar[-2:] = True
    share = np.full(shape, 1024, dtype=np.int64)
    small = np.full(shape, -3000, dtype=np.int64)  # dense land, narrowed further by the density
    for density, gradation in ((np.full(shape, -1000), watersheds.GRADATION), (None, 300)):
        grid = watersheds._graded_grid(  # pyright: ignore[reportPrivateUsage]
            small, share, polar, 32, density, gradation=gradation
        )
        gentle = gradation // watersheds.APPROACH_SLOWER
        half = watersheds.POLAR_SPACING * 1000 // 1414
        # The bands keep their spacing; the first blocks before them have half their cells' area
        # and the land narrows from there at the gentler rate, the density notwithstanding.
        assert np.all(grid[:2] == watersheds.POLAR_SPACING)
        assert np.all(grid[2] == half)
        assert np.all(grid[3] == half - gentle)
        assert np.array_equal(grid, grid[::-1])


def test_seeds_grow_at_their_own_speed() -> None:
    mask = np.ones((3, 31), dtype=bool)
    seeds = np.full(mask.shape, -1, dtype=np.int32)
    seeds[1, 0] = 0
    seeds[1, 30] = 1
    equal = grow_weighted(mask, seeds, np.array([5, 5], dtype=np.int64))
    assert np.array_equal(equal, grow_regions(mask, seeds))
    # The first seed is twice as fast, so it reaches twice as far before they meet.
    fast = grow_weighted(mask, seeds, np.array([2, 1], dtype=np.int64))
    assert np.flatnonzero(fast[1] == 0).max() == 20  # they meet at round 20; the west claims first
    assert np.all(fast >= 0)


def test_the_spacing_keeps_the_number_of_cells() -> None:
    land = _land(9, (640, 640))
    height = relief.generate_relief(land, seed=9)
    climate = watersheds.domain_climate(land, np.zeros_like(land), height)
    ground = ground_field(SIZES, land, height, climate)
    grid = watersheds.spacing_grid(
        land, height, climate, sea=~land, polar_rows=0, sizes=SIZES, ground=ground, spacing=32
    )
    _assert_spacing_keeps_the_cells(land, grid)
    # Neighbouring blocks of land differ by at most the gradation of a block.
    slope = watersheds.FIRST_GRADATION * watersheds.DENSITY_STEP // 32
    has = _blocks_with_land(land)
    for first, second, both in (
        (grid[:, :-1], grid[:, 1:], has[:, :-1] & has[:, 1:]),
        (grid[:-1], grid[1:], has[:-1] & has[1:]),
    ):
        assert np.all(np.abs(first - second)[both] <= slope)


def test_cells_size_the_land_by_their_own_class() -> None:
    land = _land(9, (640, 640))
    height = relief.generate_relief(land, seed=9)
    climate = watersheds.domain_climate(land, np.zeros_like(land), height)
    walls = np.zeros_like(land)
    ground = ground_field(SIZES, land, height, climate)
    grid = watersheds.spacing_grid(
        land, height, climate, sea=~land, polar_rows=0, sizes=SIZES, ground=ground, spacing=32
    )
    first = watersheds.river_cells(land, walls, key=1, spacing=32, grid=grid, smallest=40)

    def sized(key: int) -> np.ndarray:
        return watersheds.cell_spacing_grid(
            first,
            height,
            climate,
            sea=~land,
            polar_rows=0,
            sizes=SIZES,
            ground=ground,
            key=key,
            spacing=32,
        )

    final = sized(5)
    assert np.array_equal(final, sized(5))
    assert not np.array_equal(final, sized(6))
    _assert_spacing_keeps_the_cells(land, final)


def _blocks_with_land(land: np.ndarray) -> np.ndarray:
    step = watersheds.DENSITY_STEP
    rows, columns = -(-land.shape[0] // step), -(-land.shape[1] // step)
    padded = np.zeros((rows * step, columns * step), dtype=bool)
    padded[: land.shape[0], : land.shape[1]] = land
    return padded.reshape(rows, step, columns, step).any(axis=(1, 3))


def _assert_spacing_keeps_the_cells(land: np.ndarray, grid: np.ndarray) -> None:
    share = land[::32, ::32]
    spacing = grid[: share.shape[0], : share.shape[1]][share]
    expected = int((1_000_000 * 1000 // (spacing * spacing)).sum())
    assert abs(expected - int(share.sum()) * 1000) * 10 <= int(share.sum()) * 1000
    low, high = watersheds.SPACING_RANGE
    assert np.all((spacing >= low) & (spacing <= high))


def test_rivers_come_first_from_epoch_64_only() -> None:
    domain = np.ones((240, 320), dtype=bool)
    older = generate_new_world(
        domain, seed=3, settings=SMALL, algorithm=epoch.RIVERS_FIRST - 1, sizes=SIZES
    )
    other_seam = generate_new_world(
        domain, seed=3, settings=SMALL, algorithm=epoch.RIVERS_FIRST - 1, seam=100, sizes=SIZES
    )
    assert np.array_equal(older.labels, other_seam.labels)
    world = generate_new_world(
        domain, seed=3, settings=SMALL, algorithm=epoch.RIVERS_FIRST, sizes=SIZES
    )
    again = generate_new_world(
        domain, seed=3, settings=SMALL, algorithm=epoch.RIVERS_FIRST, sizes=SIZES
    )
    assert np.array_equal(world.labels, again.labels)
    assert not np.array_equal(world.labels, older.labels)

    def land(made: NewWorld) -> np.ndarray:
        kinds = [kind in (CellClass.LAND, CellClass.WASTELAND) for kind in made.classes]
        return np.array([*kinds, False])[made.labels]

    assert np.array_equal(land(world), land(older))


def test_octave_parts_are_exact() -> None:
    assert octave_parts(2, 1) == OCTAVE_PARTS
    assert octave_parts(1, 2) == -OCTAVE_PARTS
    assert octave_parts(704, 704) == 0
    assert octave_parts(705, 704) == 0
    assert octave_parts(703, 704) == -1
    assert octave_parts(3, 2) == 37  # 64 log2(1.5) = 37.4
    assert octave_parts(3 * 512, 512) == 101  # 64 log2(3) = 101.4
    assert octave_parts(1 << 20, 1) == 20 * OCTAVE_PARTS


def test_class_sizes_take_the_size_of_the_class_the_vote_chooses() -> None:
    def blocks(rows: list[tuple[int, int, int, int]]) -> np.ndarray:
        # The seasons' features, as the synthetic model reads them (``tests.fakes``).
        table = np.array(rows, dtype=np.int64)
        summer, winter = rain_root(table[:, 1] * 2 // 3), rain_root(table[:, 1] // 3)
        return np.stack([table[:, 0], summer, table[:, 2], table[:, 3], winter], axis=1)

    dry = blocks([(100, 80, 7000, 50), (500, 120, 8000, 150)])
    wet = blocks([(100, 900, 7000, 50), (500, 700, 8000, 150)])
    flat = _votes(["flatland", "flatland"])
    inland = np.zeros(2, dtype=bool)
    assert class_sizes(SIZES, dry, flat, inland).tolist() == [1000, 1000]
    assert class_sizes(SIZES, wet, flat, inland).tolist() == [-1000, -1000]
    both = np.concatenate([wet, dry])
    assert np.array_equal(
        class_sizes(SIZES, both, _votes(["flatland"] * 4), np.zeros(4, dtype=bool)),
        [-1000] * 2 + [1000] * 2,
    )
    # The block whose land votes mountain takes the size of mountains: 500 smaller, 300 on the
    # coast.
    model = replace(
        SIZES,
        offsets=np.array([[-500, 0, 0, 0, 0], [-300, 0, 0, 0, 0]]),
        ground_weights=np.ones(len(TOPOGRAPHIES), dtype=np.int64),
    )
    voted = _votes(["flatland", "mountains"])
    assert class_sizes(model, dry, voted, inland).tolist() == [1000, 500]
    assert class_sizes(model, dry, voted, np.array([False, True])).tolist() == [1000, 700]


def _votes(names: list[str]) -> np.ndarray:
    """Ground votes (``eu5_biomes.ground_scores``) all for the named ground of each row."""
    votes = np.zeros((len(names), len(TOPOGRAPHIES)), dtype=np.int64)
    votes[np.arange(len(names)), [TOPOGRAPHIES.index(name) for name in names]] = 528
    return votes


def test_cells_take_the_ground_of_the_land_they_cover() -> None:
    """A cell's ground is that of the blocks of its land, whatever the cell's size."""
    step = GROUND_STEP
    scores = np.zeros((2 * 4, len(TOPOGRAPHIES)), dtype=np.int64)
    scores[[0, 1, 4, 5]] = _votes(["wetlands"])[0]  # the left half of the land votes wetland
    scores[[2, 3, 6, 7]] = _votes(["hills"])[0]
    pixels = np.full(8, step * step, dtype=np.int64)
    field = GroundField(shape=(2, 4), scores=scores, pixels=pixels)
    labels = np.full((2 * step, 4 * step), -1, dtype=np.int32)
    labels[:4, :4] = 0  # a small cell in the wetland
    labels[4:, : 2 * step] = 1  # a large one filling the rest of it
    labels[:, 2 * step : 3 * step + 4] = 2  # most of its land in the hills, a strip in the wetland
    labels[:, 3 * step + 4 :] = 3
    labels[0, 0] = 9  # beyond the cells counted
    votes = cell_ground_scores(labels, 4, field)
    assert votes[0, TOPOGRAPHIES.index("wetlands")] == 15 * 528
    model = replace(SIZES, ground_weights=np.ones(len(TOPOGRAPHIES), dtype=np.int64))
    chosen = choose_grounds(model, votes, np.zeros(4, dtype=bool))
    assert [TOPOGRAPHIES[kind] for kind in chosen.tolist()] == ["wetlands"] * 2 + ["hills"] * 2
    # A dry cell is never wetland.
    dry = choose_grounds(model, votes, np.array([True, False, False, False]))
    assert TOPOGRAPHIES[int(dry[0])] != "wetlands"


def test_cells_take_the_size_of_the_class_they_will_be_voted() -> None:
    def blocks(rows: list[tuple[int, int, int, int]]) -> np.ndarray:
        table = np.array(rows, dtype=np.int64)
        summer, winter = rain_root(table[:, 1] * 2 // 3), rain_root(table[:, 1] // 3)
        return np.stack([table[:, 0], summer, table[:, 2], table[:, 3], winter], axis=1)

    dry = blocks([(100, 80, 7000, 50), (500, 120, 8000, 150)])
    wet = blocks([(100, 900, 7000, 50), (500, 700, 8000, 150)])
    readings = _votes(["flatland", "flatland"])
    inland = np.zeros(2, dtype=bool)
    apart = np.zeros((0, 2), dtype=np.int64)
    assert cell_sizes(SIZES, dry, dry, readings, inland, edges=apart).tolist() == [1000, 1000]
    assert cell_sizes(SIZES, wet, wet, readings, inland, edges=apart).tolist() == [-1000, -1000]
    # Its centre votes the class: dry land around a wet centre is sized as the wet class is.
    assert cell_sizes(SIZES, dry, wet, readings, inland, edges=apart).tolist() == [-1000, -1000]
    # A coastal cell moves by its ground's coastal offset.
    coast = replace(SIZES, offsets=np.array([[0] * 5, [0, 0, 0, 0, -400]]))
    sizes = cell_sizes(coast, dry, dry, readings, np.array([True, False]), edges=apart)
    assert sizes.tolist() == [600, 1000]
    # Voted as the export votes, smoothed over the cells' contacts: a cell barely wet among dry
    # neighbours is sized as dry land, read alone as wet land.
    four = blocks([(100, 80, 7000, 50)] * 2 + [(100, 300, 7000, 50)] + [(100, 80, 7000, 50)])
    chain = np.array([[0, 1], [1, 2], [2, 3]], dtype=np.int64)
    flat, inland_four = _votes(["flatland"] * 4), np.zeros(4, dtype=bool)
    alone = cell_sizes(SIZES, four, four, flat, inland_four, edges=apart)
    assert alone.tolist() == [1000, 1000, -1000, 1000]
    joined = cell_sizes(SIZES, four, four, flat, inland_four, edges=chain)
    assert joined.tolist() == [1000] * 4


def test_the_size_model_reads_locations_through_their_blocks() -> None:
    step = SIZE_STEP
    labels = np.zeros((2 * step, 2 * step), dtype=np.int32)  # "old" fills the top two blocks
    labels[step:, :step] = 3  # cultivated: the vote does not learn from it, so neither does this
    labels[step:, step : step + step // 4] = 1
    labels[step:, step + step // 4 :] = 2
    labels[0, 0] = 4  # a wasteland pixel
    namespace = SimpleNamespace(
        keys=("old", "west", "east", "fields", "waste"),
        classes=(CellClass.LAND,) * 4 + (CellClass.WASTELAND,),
        continents=("europe", NEW_WORLD, NEW_WORLD, "europe", "europe"),
        labels=labels,
    )
    game_map = cast("Eu5Map", cast("object", namespace))
    templates = {
        "old": {"climate": "arid", "vegetation": "desert", "topography": "flatland"},
        "west": {"climate": "oceanic", "vegetation": "forest", "topography": "hills"},
        "east": {"climate": "oceanic", "vegetation": "forest", "topography": "mountains"},
        "fields": {"climate": "oceanic", "vegetation": "farmland", "topography": "plateau"},
        "waste": {"climate": "arid", "vegetation": "desert", "topography": "mountains"},
    }
    height = np.full(labels.shape, 7000, dtype=np.uint16)
    height[step:, step:] = 9000
    model = size_model(game_map, templates, height, mainland=1)
    # The Old World's one passable location is its median; the Americas' lower median is the
    # smaller of their two, the larger is three times as large.
    assert model.size.tolist() == [0, 0, octave_parts(3, 1)]
    assert model.pairs.tolist() == [0, 1, 1]
    assert model.climate_of.tolist() == [0, 1]
    # Both of the Americas' locations lie in one block and read its features.
    centres = np.array([step // 2, step + step // 2, step + step // 2], dtype=np.int64)
    assert model.features[:, 0].tolist() == latitude_tenths(centres).tolist()
    assert model.features[:, 2].tolist() == [7000, 9000, 9000]
    assert np.array_equal(model.features[1], model.features[2])
    assert model.digest() == size_model(game_map, templates, height, mainland=1).digest()
    # Read without itself, each of the Americas' two forests is given the other's size; the
    # mountain lies 101/64 octave above that, the hill as far below.
    step_up = octave_parts(3, 1) * 1000 // OCTAVE_PARTS
    # No location touches the sea: the coastal offsets are none.
    assert model.offsets.tolist() == [[step_up, 0, -step_up, 0, 0], [0] * 5]
    # Landmasses of fewer locations than ``mainland`` size no class.
    assert size_model(game_map, templates, height, mainland=6).size.size == 0
    assert model.dry.tolist() == [True, False]
    # The ground vote learns from the blocks of the Old World's passable land, the field among
    # them, each given the ground of the location holding most of it: "old" fills the top half's
    # 32 blocks, the field the 16 below its left half.
    flat, plateau = TOPOGRAPHIES.index("flatland"), TOPOGRAPHIES.index("plateau")
    assert model.grounds.tolist() == [flat] * 32 + [plateau] * 16
    assert model.ground_table[:, 0].tolist() == [7000] * 48
    assert model.ground_weights.size == len(TOPOGRAPHIES)


def test_ground_offsets_are_read_against_the_flatland_beside_them() -> None:
    flat, mountains, hills = (
        TOPOGRAPHIES.index(name) for name in ("flatland", "mountains", "hills")
    )
    # A dense region (a flat and a mountain location, both small for their class) beside a sparse
    # one of large flatland; a coastal hill touches no flatland; a passable atoll (-1) sets none.
    off = np.array([-600, -700, 400, 400, 250, 900], dtype=np.int64)
    topography = np.array([flat, mountains, flat, flat, hills, -1], dtype=np.int64)
    coastal = np.array([False, False, False, False, True, False])
    pairs = np.zeros(6, dtype=np.int64)
    contacts = np.array([[0, 1], [2, 3], [1, 2], [4, 3], [5, 0]], dtype=np.int64)
    contacts[2] = [1, 4]  # a mountain beside a hill: no flatland, it counts for nothing
    offsets = eu5_biomes._local_offsets(off, topography, coastal, pairs, contacts)  # pyright: ignore[reportPrivateUsage]
    # The mountain lies 100 under the flatland beside it, not 766 under the mean flatland.
    assert int(offsets[0, mountains] - offsets[0, flat]) == -100
    # The coastal hill touches inland flatland of its pair: it is read against it.
    assert int(offsets[1, hills] - offsets[0, flat]) == 250 - 400
    # The grounds so linked keep the mean of their five locations.
    linked = 3 * int(offsets[0, flat]) + int(offsets[0, mountains]) + int(offsets[1, hills])
    assert linked == -600 + 400 + 400 - 700 + 250
    # A ground with no location sets no offset.
    assert int(offsets[0, TOPOGRAPHIES.index("plateau")]) == 0


def _chosen_without_self(train: np.ndarray, classes: np.ndarray, weights: np.ndarray) -> np.ndarray:
    """How often each pair is chosen when every row is read by its nearest other rows."""
    rank = np.arange(NEIGHBOURS, 0, -1, dtype=np.int64)
    scores = np.zeros((train.shape[0], weights.size), dtype=np.int64)
    for row in range(train.shape[0]):
        distance = ((train - train[row]) ** 2).sum(axis=1)
        distance[row] = np.iinfo(np.int64).max
        order: np.ndarray = np.lexsort((np.arange(int(train.shape[0]), dtype=np.int64), distance))
        nearest = order[:NEIGHBOURS]
        np.add.at(scores[row], classes[nearest], rank)
    climate_of = np.arange(weights.size, dtype=np.int64)
    return np.bincount(chosen_pairs(scores * weights, climate_of), minlength=weights.size)


def test_calibrated_weights_give_a_rare_class_its_share() -> None:
    # A class whose share of the neighbourhood rises from none to 60 % along the row: a plurality
    # names it only where it holds more than half, a third of the rows it holds.
    places = np.arange(1000, dtype=np.int64)
    classes = ((places * 7919) % 1000 < places * 6 // 10).astype(np.int64)
    train = np.stack([places * 10, np.zeros_like(places)], axis=1)
    held = np.bincount(classes, minlength=2)
    plain = _chosen_without_self(train, classes, np.array([1, 1], dtype=np.int64))
    assert plain[1] * 3 < held[1] * 2
    weights = calibrated_weights(train, classes, np.array([0, 1], dtype=np.int64))
    chosen = _chosen_without_self(train, classes, weights)
    assert abs(int(chosen[1]) - int(held[1])) * 10 <= int(held[1])
    assert np.array_equal(weights, calibrated_weights(train, classes, np.array([0, 1])))


def test_matched_weights_give_a_world_the_share_its_neighbours_hold() -> None:
    # Rows whose neighbours hold the second class from 20 % to 60 %: a plurality names it for a
    # quarter of the rows, though the neighbours hold 40 % of it.
    share = np.arange(200, dtype=np.int64) * 40 // 199 + 20
    scores = np.stack([(100 - share) * 5, share * 5], axis=1)
    climate_of = np.arange(2, dtype=np.int64)

    def choose(weighed: np.ndarray) -> np.ndarray:
        return chosen_pairs(weighed, climate_of)

    ones = np.ones(2, dtype=np.int64)
    held = int(share.sum()) * 200 // int((share + (100 - share)).sum())
    assert int(np.bincount(choose(scores), minlength=2)[1]) * 3 < held * 2
    weights = matched_weights(scores, ones, choose)
    found = np.bincount(choose(scores * weights), minlength=2)
    assert abs(int(found[1]) - held) <= 2
    assert np.array_equal(weights, matched_weights(scores, ones, choose))
    # Rows that are of one class each keep their choice; one row alone and a class that weighs
    # nothing are no trouble.
    pure = np.array([[160, 0], [0, 160], [160, 0]], dtype=np.int64)
    assert np.array_equal(choose(pure * matched_weights(pure, ones, choose)), [0, 1, 0])
    single = matched_weights(scores[:1], ones, choose)
    assert single.shape == (2,)
    assert matched_weights(scores, np.array([1, 0], dtype=np.int64), choose)[1] == 0


def test_a_row_never_votes_for_itself() -> None:
    train = np.zeros((CHUNK + 40, 2), dtype=np.int64)  # all alike: every tie goes by index
    train[CHUNK:, 0] = 5
    for start in (0, CHUNK):
        nearest = nearest_others(train, start, NEIGHBOURS)
        own = np.arange(start, start + int(nearest.shape[0]), dtype=np.int64)[:, np.newaxis]
        assert nearest.shape == (min(CHUNK, train.shape[0] - start), NEIGHBOURS)
        assert not np.any(nearest == own)
    # A pair no row holds weighs nothing; one row alone still gets a weight.
    weights = calibrated_weights(train, np.array([0] * (CHUNK + 39) + [2]), np.array([0, 1, 2]))
    assert weights[1] == 0
    assert weights[0] > 0
    assert weights[2] > 0


def test_the_ground_is_voted_by_vanilla_locations_alike_without_shares() -> None:
    #           mean height, ruggedness, roughness, distance to the sea
    table = np.array(
        [
            [16000, 3000, 900, 300],  # high and broken
            [12000, 300, 120, 400],  # high and smooth, far from the sea
            [6100, 60, 30, 10],  # low and smooth, at the sea
            [7600, 500, 300, 150],  # low and rough
            [7000, 150, 60, 200],
        ],
        dtype=np.int64,
    )
    intended = ["mountains", "plateau", "wetlands", "hills", "flatland"]
    grounds = np.repeat([TOPOGRAPHIES.index(name) for name in intended], NEIGHBOURS)
    model = replace(
        SIZES,
        ground_table=np.repeat(table, NEIGHBOURS, axis=0),
        grounds=grounds,
        ground_weights=np.ones(len(TOPOGRAPHIES), dtype=np.int64),
    )

    def names(query: np.ndarray, dry: np.ndarray | None = None) -> list[str]:
        found = np.zeros(len(query), dtype=bool) if dry is None else dry
        return [TOPOGRAPHIES[kind] for kind in vote_grounds(model, query, found).tolist()]

    assert names(table) == intended
    # The readings count as they are: a land of lowland marsh is all wetland, with no quota.
    marsh = np.repeat(table[2:3], 4, axis=0) + np.arange(4)[:, np.newaxis]
    assert names(marsh) == ["wetlands"] * 4
    # A dry row is never wetland, also with the weights matched to the rows voted.
    dry = np.array([False, False, True, False, False])
    assert names(table, dry)[2] != "wetlands"
    matched = vote_grounds(model, marsh, np.ones(len(marsh), dtype=bool), matched=True)
    assert TOPOGRAPHIES.index("wetlands") not in matched.tolist()
    assert vote_grounds(model, table, np.zeros(5, dtype=bool), matched=True).tolist() == [
        TOPOGRAPHIES.index(name) for name in intended
    ]


def test_block_relief_reads_the_spread_and_the_bend_of_each_block() -> None:
    rows, columns = np.mgrid[0:SIZE_STEP, 0 : 2 * SIZE_STEP]
    height = np.full(rows.shape, 7000, dtype=np.int32)
    right = columns >= SIZE_STEP
    squares = np.where((rows // HILL_STEP + columns // HILL_STEP) % 2 == 0, 300, -300)
    height[right] += squares[right].astype(np.int32)
    land = np.ones(rows.shape, dtype=bool)
    found = np.ones((1, 2), dtype=bool)
    relief = block_relief(land, height, found)
    assert relief[:, 0].tolist() == [0, 300]
    assert 0 < relief[0, 1] < relief[1, 1] <= 1200


def test_a_cell_is_as_rugged_as_its_ground_whatever_its_size() -> None:
    rows, columns = np.mgrid[0:SIZE_STEP, 0 : 5 * SIZE_STEP]
    squares = np.where((rows // HILL_STEP + columns // HILL_STEP) % 2 == 0, 300, -300)
    height = (7000 + squares + 10 * columns).astype(np.int32)  # broken ground on a slope
    labels = np.where(columns < SIZE_STEP, 0, 1).astype(np.int32)  # a small cell, a large one
    labels[:, 4 * SIZE_STEP :] = 2  # a block of water
    rugged = cell_ruggedness(labels, height, 2)
    assert rugged[0] == rugged[1] > 300
    # Vanilla's land is not its first labels: a mask of its land pixels reads the same.
    assert np.array_equal(cell_ruggedness(labels, height, 2, labels < 2), rugged)
    rough = cell_roughness(labels, height, 2)
    assert np.array_equal(cell_roughness(labels, height, 2, labels < 2), rough)
    # Their own spreads differ: the large cell spans thrice the slope.
    own = [int(height[labels == cell].std()) for cell in (0, 1)]
    assert own[1] > 3 * own[0] // 2


def test_the_world_keeps_its_drainage_plan_and_a_foreign_plan_is_refused() -> None:
    domain = np.ones((240, 320), dtype=bool)
    world = generate_new_world(
        domain, seed=3, settings=SMALL, algorithm=epoch.RIVERS_FIRST, seam=100, sizes=SIZES
    )
    plan = world.drainage
    assert plan is not None
    assert plan.seam == 100
    assert len(plan.parents) == len(watersheds.plan_spans(320, 100))
    older = generate_new_world(
        domain, seed=3, settings=SMALL, algorithm=epoch.RIVERS_FIRST - 1, sizes=SIZES
    )
    assert older.drainage is None
    for carried, roll in ((None, 100), (plan, 101)):
        canvas = cast(
            "Canvas", cast("object", SimpleNamespace(roll=roll, col0=0, shape=(240, 320)))
        )
        with pytest.raises(NewWorldExportError, match="no drainage plan split at this map's seam"):
            _ = eu5_nw_export._rivers(  # pyright: ignore[reportPrivateUsage]
                replace(world, drainage=carried),
                canvas,
                cast("ClimateGrid", cast("object", None)),
                3,
                algorithm=epoch.RIVERS_FIRST,
            )
    land = np.zeros((240, 320), dtype=bool)
    land[40:200, 60:260] = True
    lakes = np.zeros_like(land)
    whole = watersheds.plan_drainage(
        land, np.where(land, 7000, 0).astype(np.int32), lakes=lakes, seam=None, seed=5
    )
    rain = np.full((60, 80), 800, dtype=np.int64)
    rivers = watersheds.domain_rivers(land, whole, lakes=lakes, rain=rain, seed=5)
    assert rivers.stats["watershed_domains"] == 1
    split = replace(whole, seam=100)
    with pytest.raises(RiverGenerationError, match="number of spans"):
        _ = watersheds.domain_rivers(land, split, lakes=lakes, rain=rain, seed=5)


def test_the_cells_grow_along_the_rivers_of_the_worn_relief() -> None:
    land = _land(4, (240, 320))
    lakes = np.zeros_like(land)
    planned = relief.generate_relief(land, seed=4, lakes=lakes, margins=True)
    worn = planned.copy()
    _, walls, plan, _ = newworld._river_cells(  # pyright: ignore[reportPrivateUsage]
        land, lakes, worn, seed=4, settings=SMALL, seam=100, sizes=SIZES, algorithm=epoch.BASINS
    )
    assert not np.array_equal(worn, planned)
    before = watersheds.plan_drainage(land, planned, lakes=lakes, seam=100, seed=4)
    assert all(np.array_equal(a, b) for a, b in zip(plan.parents, before.parents, strict=True))
    # The export draws the rivers again with the rain of the world's (worn) elevation.
    rain = watersheds.domain_climate(land, lakes, worn).rain
    rivers = watersheds.domain_rivers(land, plan, lakes=lakes, rain=rain, seed=4)
    assert np.array_equal(walls, watersheds.border_rivers(rivers))
    older = planned.copy()
    _ = newworld._river_cells(  # pyright: ignore[reportPrivateUsage]
        land, lakes, older, seed=4, settings=SMALL, seam=100, sizes=SIZES,
        algorithm=epoch.BASINS - 1,
    )  # fmt: skip
    assert np.array_equal(older, planned)


def test_blurred_readings_are_those_of_the_whole_map_in_any_strip(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Cells of 50 pixels a side over a land of several islands.
    blocks = np.arange(300)[:, np.newaxis] // 50 * 6 + np.arange(260)[np.newaxis, :] // 50
    labels = np.where(_land(6, (300, 260)), blocks, -1).astype(np.int32)
    count = int(labels.max()) + 1
    generator = np.random.default_rng(6)
    height = (7000 + generator.integers(0, 3000, labels.shape)).astype(np.int32)
    land = labels >= 0
    whole = relief.land_blur(land, height, 8)
    expected = (
        cell_roughness(labels, whole, count),
        cell_ruggedness(labels, whole, count),
    )
    monkeypatch.setattr(relief, "ROUGHNESS_ROWS", 40)
    monkeypatch.setattr(eu5_biomes, "RELIEF_ROWS", 40)
    found = (
        cell_roughness(labels, height, count, blur=8),
        cell_ruggedness(labels, height, count, blur=8),
    )
    assert all(np.array_equal(a, b) for a, b in zip(found, expected, strict=True))


def _count(cells: np.ndarray) -> int:
    return len(np.unique(cells[cells >= 0]))


def _pieces(cells: np.ndarray, number: int) -> int:
    """The 4-connected pieces of one cell (the numbering also covers the background)."""
    inside = cells == number
    return len(np.unique(label_components(inside.astype(np.int32))[inside]))


def test_the_bound_lies_under_the_estimate_and_over_what_vanilla_draws() -> None:
    # Sara: 28,154 pixels asked for 16,719 primitives of 264 bytes; a 4 MiB stack holds 15.9k, so
    # the limit is near 26,000 pixels; vanilla's largest town or city has 4,882 pixels and its
    # largest location with the people of a city 16,931 [V-EXEC, V-LOCAL 2026-11-23].
    assert 16_931 // 2 < watersheds.MAX_LAND_PX < watersheds.LAND_PX_CEILING < 26_000
    assert epoch.SWITCHES["BOUNDED_CELLS"] == epoch.BOUNDED_CELLS == epoch.RIVERS_FIRST


def test_cells_above_the_limit_get_a_second_seed_and_nothing_else_changes() -> None:
    land = np.ones((200, 300), dtype=bool)
    walls = np.zeros_like(land)
    grid = np.full((7, 10), 3000, dtype=np.int64)  # seeds ~90 px apart: cells of ~8,000 px
    spacing = 30
    free = watersheds.river_cells(land, walls, key=4, spacing=spacing, grid=grid, smallest=10)
    sizes = np.bincount(free.ravel())
    limit = int(np.percentile(sizes, 50))
    assert sizes.max() > limit
    bounded = watersheds.river_cells(
        land, walls, key=4, spacing=spacing, grid=grid, smallest=10, limit=limit
    )
    after = np.bincount(bounded.ravel())
    assert int(after.max()) <= limit * 11 // 10  # the pixels a wall or a merge adds are few
    assert _count(bounded) > _count(free)
    assert all(_pieces(bounded, number) == 1 for number in range(len(after)))
    # A limit nothing exceeds changes no pixel.
    unbounded = watersheds.river_cells(
        land, walls, key=4, spacing=spacing, grid=grid, smallest=10, limit=int(sizes.max())
    )
    assert np.array_equal(unbounded, free)


def test_the_two_halves_of_a_divided_cell_are_near_equal() -> None:
    grown = np.full((120, 120), -1, dtype=np.int32)
    grown[10:110, 10:110] = 0
    flat = np.array([60 * 120 + 60], dtype=np.int64)
    gain = np.array([1000], dtype=np.int64)
    result = watersheds._divided_seeds(  # pyright: ignore[reportPrivateUsage]
        grown, flat, gain, 5000, columns=120, edges=(False, False)
    )
    assert result is not None
    seeds, gains = result
    assert seeds.shape == (2,)
    assert gains.tolist() == [watersheds.SPLIT_GAIN, watersheds.SPLIT_GAIN]
    assert seeds[0] != seeds[1]
    land = grown >= 0
    sites = np.full(grown.shape, -1, dtype=np.int32)
    sites.ravel()[seeds] = np.arange(2, dtype=np.int32)
    halves = np.bincount(
        grow_weighted(land, sites, np.array([1000, 1000], dtype=np.int64)).ravel()[land.ravel()]
    )
    # Four-neighbour growth measures distance in steps along the rows and columns, so the two
    # halves of a square are 44 and 56 per cent, not half each.
    assert int(halves.min()) * 10 >= int(halves.max()) * 7


def test_cells_on_the_map_edge_stay_whole_and_the_rest_are_divided() -> None:
    grown = np.full((100, 200), -1, dtype=np.int32)
    grown[:, :100] = 0  # touches the north row
    grown[:, 100:] = 1  # touches it too
    grown[50:, 100:] = 2  # below the first: touches only the south row
    flat = np.array([20 * 200 + 50, 20 * 200 + 150, 80 * 200 + 150], dtype=np.int64)
    gain = np.full(3, 1000, dtype=np.int64)
    both = watersheds._divided_seeds(  # pyright: ignore[reportPrivateUsage]
        grown, flat, gain, 4000, columns=200, edges=(True, True)
    )
    assert both is None
    north = watersheds._divided_seeds(  # pyright: ignore[reportPrivateUsage]
        grown, flat, gain, 4000, columns=200, edges=(True, False)
    )
    assert north is not None
    assert north[0].size == 4  # only the cell that never touches the north row gains a seed
    assert (
        watersheds._divided_seeds(  # pyright: ignore[reportPrivateUsage]
            grown, flat, gain, 20_000, columns=200, edges=(False, False)
        )
        is None
    )


def _sizes(kinds: list[CellClass], pixels: list[int]) -> tuple[object, object]:
    cells = [SimpleNamespace(key=f"rnw_loc_{i}", kind=kind) for i, kind in enumerate(kinds)]
    return SimpleNamespace(cells=cells), SimpleNamespace(pixels=np.array(pixels, dtype=np.int64))


def test_the_export_refuses_a_passable_location_the_game_cannot_draw_a_city_on() -> None:
    plan, world = _sizes([CellClass.LAND] * 3, [900, watersheds.LAND_PX_CEILING, 28_154])
    assert eu5_nw_export._size_problems(cast("Plan", plan), cast("NewWorld", world)) == [  # pyright: ignore[reportPrivateUsage]
        "rnw_loc_2 has 28154 pixels, above the 20000 the game can draw a city on"
    ]
    with pytest.raises(NewWorldExportError, match="Location size: rnw_loc_2 has 28154 pixels"):
        _ = eu5_nw_export.verify_sizes(cast("Plan", plan), cast("NewWorld", world))


def test_a_wasteland_may_be_as_large_as_it_grew_and_a_small_world_passes() -> None:
    plan, world = _sizes(
        [CellClass.WASTELAND, CellClass.LAND, CellClass.SEA], [90_000, 14_000, 400_000]
    )
    assert eu5_nw_export.verify_sizes(cast("Plan", plan), cast("NewWorld", world)) == {
        "largest_land_location_px": 14_000
    }


def test_cells_keep_the_area_planned_for_them() -> None:
    """Every cell's planned area is the mean over its pixels, 0 for a cell without one."""
    assert epoch.SWITCHES["SETTLED_PEOPLE"] == epoch.SETTLED_PEOPLE == epoch.RIVERS_FIRST
    labels = np.full((64, 96), -1, dtype=np.int32)
    labels[:, :32] = 0
    labels[:, 32:64] = 1
    labels[:32, 64:] = 1
    grid = np.array([[1000, 2000, 3000], [1000, 2000, 3000]], dtype=np.int64)
    kept = watersheds.cell_plans(labels, grid, location_px=10, count=3)
    # Cell 0 lies on two blocks of the first column (spacing 10 px: 100 px); cell 1 on a 32 by 32
    # block of each of the others: 400 px twice and 900 px once, of three blocks' worth.
    assert kept.tolist() == [100, (400 + 400 + 900) // 3, 0]


def test_octaves_in_64ths_undo_the_spacing_power() -> None:
    reference = np.array([1600, 1600, 1600, 1600, 1600, 900], dtype=np.int64)
    value = np.array([1600, 3200, 800, 1600 * 3 // 2, 400, 900 * 7], dtype=np.int64)
    exponent = watersheds.octaves_64ths(value, reference)
    assert exponent[:3].tolist() == [0, 64, -64]
    assert exponent[4] == -128
    # 1.5 is 0.585 octaves: 37 64ths; the 64ths floor.
    assert exponent[3] == 37
    back = reference * watersheds.spacing_permille(exponent) // PERMILLE
    assert (back <= value).all()
    assert (back * 100 >= value * 98).all()


def test_retained_locations_are_the_anchors_of_the_blocks_they_cover() -> None:
    """A block takes the spacing of the smallest retained location on it, as permille of the
    uniform spacing: the root of its pixels, exact, and no narrower than the least cell."""
    step = watersheds.DENSITY_STEP
    sizes = np.zeros((2 * step + 5, 3 * step), dtype=np.int32)
    sizes[:step, :step] = 900  # a location of 30 px of spacing
    sizes[5, 7] = 400  # a small one on the same block: 20 px
    sizes[:step, step : 2 * step] = 1  # smaller than the narrowest cell
    sizes[step + 3 :, 2 * step :] = 10_000
    anchors = watersheds.contact_anchors(sizes, spacing=40, narrowest=15)
    assert anchors.shape == (3, 3)
    assert anchors[0, 0] == 20_000 // 40  # the smaller location, 500 permille
    assert anchors[0, 1] == 15_000 // 40  # held up to the narrowest cell, 375 permille
    assert anchors[1, 2] == anchors[2, 2] == 100_000 // 40
    assert anchors[1, 0] == anchors[0, 2] == anchors[2, 0] == 0  # no retained land, no anchor
    # The root is exact for any size, not a float's rounding.
    for pixels in (2, 3, 99_999, 999_999, 4_000_001):
        wide = np.full((step, step), pixels, dtype=np.int32)
        assert watersheds.contact_anchors(wide, spacing=1, narrowest=1)[0, 0] == math.isqrt(
            pixels * PERMILLE * PERMILLE
        )


def test_the_plan_grows_from_the_anchors_and_is_the_same_beyond_their_reach() -> None:
    step = watersheds.DENSITY_STEP
    shape = (12, 40)
    land = np.ones((shape[0] * step, shape[1] * step), dtype=bool)
    plain = np.full(shape, 1500, dtype=np.int64)  # a land of large cells
    anchors = np.zeros(shape, dtype=np.int64)
    anchors[:, :2] = 350  # retained locations a third as wide as the uniform spacing
    graded = watersheds.anchored_grid(plain, anchors, land=land, polar_rows=0, spacing=32)
    slope = watersheds.ANCHOR_GRADATION * step // 32
    assert np.all(graded <= plain)
    assert np.all(graded[:, :2] <= 350)
    # Each block widens by at most the slope from the one before it, up to the plan.
    assert np.all(np.diff(graded, axis=1) <= slope)
    assert np.array_equal(graded[:, 2:5], 350 + slope * np.arange(1, 4) + np.zeros((12, 3), int))
    # Far from the anchors the plan is the plan: the retained land does not rescale the rest.
    reach = int(np.argmax(graded[0] == plain[0]))
    assert 2 < reach < 30
    assert np.array_equal(graded[:, reach:], plain[:, reach:])
    # No anchors, no change; the polar blocks and the blocks without land keep their spacing.
    nothing = np.zeros(shape, dtype=np.int64)
    assert np.array_equal(
        watersheds.anchored_grid(plain, nothing, land=land, polar_rows=0, spacing=32), plain
    )
    polar = watersheds.anchored_grid(plain, anchors, land=land, polar_rows=(step, 0), spacing=32)
    assert np.array_equal(polar[0], plain[0])
    assert np.array_equal(polar[1:], graded[1:])
    land[:, 8 * step : 12 * step] = False
    sea = watersheds.anchored_grid(plain, anchors, land=land, polar_rows=0, spacing=32)
    assert np.array_equal(sea[:, 8:12], plain[:, 8:12])
    assert np.array_equal(sea[:, :8], graded[:, :8])


def _beside_retained_land(
    algorithm: int, retained: int | None, *, land_permille: int = 420
) -> NewWorld:
    """A land whose east shore meets a retained patch of locations of ``retained`` pixels each
    along a land interface, made as the epoch ``algorithm`` makes it. From epoch 65 the land forms
    against the shore it must join, so a larger ``land_permille`` is what makes it reach far."""
    domain = np.zeros((400, 1100), dtype=bool)
    domain[18:382, 16:760] = True
    patch = np.zeros_like(domain)
    patch[120:280, 760:900] = True
    interface = np.zeros_like(domain)
    interface[175:225, 759] = True
    sizes = None if retained is None else np.where(patch, retained, 0).astype(np.int32)
    settings = replace(
        SMALL,
        location_px=40,
        min_cell_px=30,
        wasteland_permille=0,
        feature_px=300,
        land_permille=land_permille,
    )
    return generate_new_world(
        domain,
        seed=4,
        settings=settings,
        sizes=SIZES,
        outside_land=patch,
        outside_sizes=sizes,
        algorithm=algorithm,
        land_interface=interface,
    )


def _land_partition(world: NewWorld) -> NDArray[np.int32]:
    """The land cells' partition of the raster, whatever the sea cells are numbered."""
    land = np.array([kind is CellClass.LAND for kind in world.classes], dtype=bool)
    on_land = (world.labels >= 0) & land[np.maximum(world.labels, 0)]
    cells = np.where(on_land, world.labels, -1)
    present = np.unique(cells[on_land])
    return np.where(on_land, np.searchsorted(present, cells), -1).astype(np.int32)


def _px_of_cells_touching(world: NewWorld, rows: slice, column: int) -> list[int]:
    cells = np.unique(world.labels[rows, column])
    return sorted(
        int(world.pixels[cell])
        for cell in cells.tolist()
        if cell >= 0 and world.classes[cell] is CellClass.LAND
    )


def test_cells_beside_retained_land_grow_from_its_locations_from_epoch_65_only() -> None:
    assert epoch.SWITCHES["CONTACT_SIZES"] == epoch.CONTACT_SIZES
    retained = 600
    ignored = _beside_retained_land(epoch.CONTACT_SIZES - 1, None)
    # Before the epoch the retained locations are no input of the plan, and without their sizes
    # no epoch has any, as in a land beside a retained neighbour that has none.
    older = _beside_retained_land(epoch.CONTACT_SIZES - 1, retained)
    assert np.array_equal(older.labels, ignored.labels)
    # The sea is cut another way from epoch 65 (``CLEAN_SEAS``), and the land forms against the
    # shore it must join (``NATURAL_LINKS``): compare the land of epoch 65 alone.
    base = _beside_retained_land(epoch.CONTACT_SIZES, None)
    kept = _land_partition(base)
    # Locations much larger than the plan's cells do not bind it.
    huge = _beside_retained_land(epoch.CONTACT_SIZES, 10**7)
    assert np.array_equal(_land_partition(huge), kept)
    graded = _beside_retained_land(epoch.CONTACT_SIZES, retained)
    # The cell that met the patch was nearly ten times the size of its locations, and now they
    # are cells within a few times it, as the neighbours of vanilla's locations are.
    before = _px_of_cells_touching(base, slice(120, 280), 759)
    after = _px_of_cells_touching(graded, slice(120, 280), 759)
    assert before
    assert min(before) >= 9 * retained
    assert after[len(after) // 2] <= 3 * retained
    assert len(after) > len(before)
    # The land has a few cells more, the smaller ones beside the patch.
    assert sum(kind is CellClass.LAND for kind in graded.classes) > sum(
        kind is CellClass.LAND for kind in base.classes
    )


def test_the_land_beyond_the_reach_of_retained_land_keeps_its_cells() -> None:
    # A land that is mostly land, so that though it forms against the patch (epoch 65) it lies far
    # from it too.
    ignored = _beside_retained_land(epoch.CONTACT_SIZES, None, land_permille=800)
    graded = _beside_retained_land(epoch.CONTACT_SIZES, 600, land_permille=800)
    assert not np.array_equal(ignored.labels, graded.labels)
    # The plan narrows within some two hundred pixels of the patch, and the cells beyond four
    # hundred of it are the cells the land had: not the pixels, which the growth competes for
    # (a cell sped up or slowed by a neighbour), but as near as makes no difference.
    kept = 0
    for cell, kind in enumerate(ignored.classes):
        mask = ignored.labels == cell
        if kind is not CellClass.LAND or not mask.any() or int(np.nonzero(mask)[1].max()) > 360:
            continue
        found = graded.labels[mask]
        best = np.bincount(found[found >= 0]).argmax()
        shared = int(np.count_nonzero(found == best))
        union = int(mask.sum()) + int(np.count_nonzero(graded.labels == best)) - shared
        assert shared * 10 >= union * 9
        kept += 1
    assert kept >= 8


def test_the_sizes_of_retained_locations_must_cover_the_retained_land() -> None:
    domain = np.ones((60, 80), dtype=bool)
    with pytest.raises(ValueError, match="retained"):
        _ = generate_new_world(
            domain,
            seed=4,
            settings=SMALL,
            sizes=SIZES,
            outside_sizes=np.zeros((60, 80), dtype=np.int32),
            algorithm=epoch.CONTACT_SIZES,
        )
