"""New World cells: seed-driven coasts, continuous identities and city points."""

# NumPy stubs type array comparisons, shapes and tolist() as Any.
# pyright: reportAny=false

from __future__ import annotations

from dataclasses import replace
from itertools import combinations
from typing import TYPE_CHECKING

import numpy as np

from rnw import newworld
from rnw.islands import Footprint
from rnw.model import CellClass
from rnw.newworld import (
    LAND_KINDS,
    NewWorld,
    derive_world,
    generate_new_world,
    inland_sea_min_area,
    land_stage,
    open_sea,
    seal_pockets,
    stray_strait,
    unported_cells,
    wobble_borders,
)
from rnw.noise import NOISE_SCALE
from rnw.progress import Progress, active
from rnw.sea_corridors import corridor_paths, draw_corridors
from rnw.settings import NewWorldSettings
from rnw.topology import distance_from, label_components
from tests.fakes import SIZES

if TYPE_CHECKING:
    import pytest
    from numpy.typing import NDArray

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


def _land_mask(world: NewWorld) -> NDArray[np.bool_]:
    land = np.array([kind in LAND_KINDS for kind in world.classes] + [False])
    return land[world.labels]


def test_a_coast_opening_does_not_raise_a_narrow_arm_of_the_canvas() -> None:
    domain = np.zeros((170, 210), dtype=bool)
    domain[65:155, 15:195] = True
    domain[14:65, 98:113] = True
    relief = np.full(domain.shape, 3 * NOISE_SCALE, dtype=np.int32)
    relief[14:65, 98:113] = 7 * NOISE_SCALE
    ramp = 24
    offset = np.full_like(relief, -ramp)
    settings = replace(SMALL, land_permille=250)

    legacy, _, legacy_height = newworld._coasts(  # pyright: ignore[reportPrivateUsage]
        domain, ~domain, relief, offset, ramp=ramp, settings=settings, linked_coast=True
    )
    land, shore, height = newworld._coasts(  # pyright: ignore[reportPrivateUsage]
        domain,
        ~domain,
        relief,
        offset,
        ramp=ramp,
        settings=settings,
        linked_coast=True,
        smooth_opening=True,
    )

    assert legacy[63, 105]
    assert not legacy[64, 105]
    assert legacy_height[63, 105] > legacy_height[64, 105]
    assert height[63, 105] == height[64, 105]
    assert not land[:65].any()
    assert land[110, 105]
    assert not np.any(land & shore)


def test_regional_northern_limit_can_remain_in_the_generated_sea_grid() -> None:
    domain = np.ones((260, 460), dtype=bool)
    result = generate_new_world(domain, seed=3, settings=SMALL, sizes=SIZES, reserve_north=70)
    with_land = _land_mask(result)
    sea = np.array([kind is CellClass.SEA for kind in result.classes] + [False])
    assert np.all(sea[result.labels[:70]])
    assert with_land[70:].any()


def test_finished_water_distinguishes_puddles_lakes_inland_seas_and_the_ocean() -> None:
    """A detached ocean pocket gets its physical kind before partitioning, including kept stages."""
    domain = np.ones((260, 460), dtype=bool)
    land = np.zeros_like(domain)
    land[20:240, 20:440] = True
    land[40, 40] = False  # below the minimum lake area
    land[60:63, 40:110] = False  # a small pocket formerly classified as SEA
    land[90:120, 40:70] = False  # a natural lake larger than the drawn-lake setting
    land[60:160, 160:240] = False  # substantial closed sea: 8,000 > 4 * 40**2
    land[180:220, 250:460] = False  # an ocean gulf, even with a narrow mouth
    world = generate_new_world(
        domain, seed=3, settings=SMALL, stage=(land, ~land, np.zeros_like(land)), sizes=SIZES
    )
    assert world.classes[int(world.labels[40, 40])] in LAND_KINDS
    for point in ((61, 70), (100, 50)):
        assert world.classes[int(world.labels[point])] is CellClass.LAKE
    assert world.classes[int(world.labels[100, 200])] is CellClass.SEA
    assert world.classes[int(world.labels[200, 350])] is CellClass.SEA
    assert inland_sea_min_area(SMALL) == 6400
    assert inland_sea_min_area(replace(SMALL, max_lake_px=9000)) == 9001
    assert inland_sea_min_area(replace(SMALL, min_lake_px=9000)) == 9000
    assert inland_sea_min_area(replace(SMALL, min_sea_cell_px=3000)) == 12000


def test_land_outline_changes_with_the_seed() -> None:
    """Seeds place different coasts in one domain; a thin arm of the domain stays sea."""
    settings = replace(SMALL, feature_px=240, octaves=5, land_permille=400, coast_margin_px=4)
    domain = np.zeros((300, 600), dtype=bool)
    domain[20:280, 20:400] = True
    domain[140:170, 400:590] = True
    masks = [
        _land_mask(generate_new_world(domain, seed=seed, settings=settings, sizes=SIZES))
        for seed in range(1, 5)
    ]
    overlap = [np.count_nonzero(a & b) / np.count_nonzero(a | b) for a, b in combinations(masks, 2)]
    # A ramp of feature_px / 3 gave one outline (0.83); the water band along the canvas's boundary
    # leaves this small canvas less room (0.55 without it).
    assert np.mean(overlap) < 0.65
    assert not any(np.any(mask[:, 440:]) for mask in masks)


def test_continent_cells_continue_through_the_middle_of_the_canvas() -> None:
    """A canvas has no reserved artificial boundary through its generated land."""
    domain = np.ones((160, 400), dtype=bool)
    world = generate_new_world(domain, seed=3, settings=SMALL, sizes=SIZES)
    mask = _land_mask(world)
    assert np.any(mask[:, 199] & mask[:, 200])
    assert np.any(world.labels[:, 199][mask[:, 199]] == world.labels[:, 200][mask[:, 199]])


def test_polar_contacts_are_narrow_large_and_impassable() -> None:
    """A continent may approach a pole, but cannot fill the whole map edge."""
    # Tall enough that the middle rows lie beyond the polar bands and the land widening gently
    # toward them (``watersheds.APPROACH_SLOWER``): 240 rows were band and approach throughout.
    domain = np.ones((400, 480), dtype=bool)
    worlds = [
        generate_new_world(domain, seed=seed, settings=SMALL, sizes=SIZES) for seed in range(8)
    ]
    touching = 0
    for world in worlds:
        land = _land_mask(world)
        interior = [
            int(world.pixels[i])
            for i, kind in enumerate(world.classes)
            if kind in LAND_KINDS and 160 <= world.centroids[i, 0] < 240
        ]
        for row in (0, -1):
            assert np.count_nonzero(land[row]) <= 8 * SMALL.location_px
            ids = np.unique(world.labels[row][land[row]])
            touching += len(ids)
            for index in ids:
                assert world.classes[index] is CellClass.WASTELAND
                assert world.pixels[index] > 2 * np.median(interior)
    assert touching > 0


def test_a_small_canvas_lobe_has_no_reserved_land() -> None:
    """A narrow lobe can be all ocean, or hold seed-driven land."""
    domain = np.zeros((300, 600), dtype=bool)
    domain[20:280, 170:580] = True
    domain[100:200, 20:170] = True
    settings = replace(SMALL, feature_px=160, land_permille=300, coast_margin_px=4)
    areas: list[int] = []
    for seed in range(16):
        land, ocean, lakes, _ = land_stage(domain, seed, settings)
        assert np.array_equal(land | ocean | lakes, domain)
        assert land[:, 170:].any()
        areas.append(int(np.count_nonzero(land[:, :170])))
    assert min(areas) == 0
    assert max(areas) > 0
    assert len(set(areas)) > len(areas) // 2


def test_land_can_reach_a_retained_neighbor_without_a_forced_bridge() -> None:
    domain = np.zeros((300, 520), dtype=bool)
    domain[18:282, 16:388] = True
    asia = np.zeros_like(domain)
    asia[140:224, 388:508] = True
    settings = replace(SMALL, feature_px=140, land_permille=310, wasteland_permille=0)
    passable: list[bool] = []
    for seed in (3, 4):
        world = generate_new_world(
            domain, seed=seed, settings=settings, sizes=SIZES, outside_land=asia
        )
        assert np.array_equal(world.labels >= 0, domain)
        assert np.all(world.elevation[asia] == 0)
        classes = np.array([kind is CellClass.LAND for kind in world.classes] + [False])
        passable.append(bool(np.any(classes[world.labels[140:224, 387]])))
    assert passable == [False, True]


def test_required_asian_approach_stays_playable_through_the_generated_land() -> None:
    domain = np.zeros((300, 520), dtype=bool)
    domain[18:282, 16:388] = True
    asia = np.zeros_like(domain)
    asia[140:224, 388:508] = True
    allowed = np.zeros_like(domain)
    allowed[175:196, 387] = True
    settings = replace(SMALL, feature_px=140, land_permille=310, wasteland_permille=90)
    world = generate_new_world(
        domain, seed=3, settings=settings, sizes=SIZES, outside_land=asia, land_interface=allowed
    )
    assert len(world.land_link) > 0
    assert all(world.classes[cell] is CellClass.LAND for cell in world.land_link)
    assert np.any(np.isin(world.labels[allowed], world.land_link))
    assert np.all(world.labels[asia] == -1)


def test_land_is_pulled_to_a_shore_it_must_join_and_keeps_its_share() -> None:
    domain = np.zeros((300, 520), dtype=bool)
    domain[18:282, 16:388] = True
    shore = np.zeros_like(domain)
    shore[175:196, 387] = True
    settings = replace(SMALL, feature_px=140, land_permille=310, wasteland_permille=0)
    gaps: list[tuple[int, int]] = []
    for seed in (3, 4, 5, 6):
        plain = land_stage(domain, seed, settings)[0]
        pulled = land_stage(domain, seed, settings, sites=[shore])[0]
        plain_gap = int(distance_from(plain, 400, octagonal=True)[shore].min())
        pulled_gap = int(distance_from(pulled, 400, octagonal=True)[shore].min())
        gaps.append((plain_gap, pulled_gap))
        assert (
            abs(int(np.count_nonzero(pulled)) - int(np.count_nonzero(plain)))
            <= int(np.count_nonzero(plain)) * 25 // 100
        )
    assert all(pulled <= 1 for _, pulled in gaps)
    assert any(plain > 4 * SMALL.location_px for plain, _ in gaps)


def _longest_straight(mask: NDArray[np.bool_], *, band: int, gap: int = 2, step: int = 3) -> int:
    """The longest stretch of set pixels of ``mask`` that lies within a ``band``-pixel wide strip
    along some line, at any angle (every ``step`` degrees), without a break over ``gap``."""
    ys, xs = (axis.astype(np.float64) for axis in np.nonzero(mask))
    longest = 0
    for degrees in range(0, 180, step):
        angle = np.deg2rad(degrees)
        across = xs * np.cos(angle) + ys * np.sin(angle)
        along = np.floor(-xs * np.sin(angle) + ys * np.cos(angle) + 0.5).astype(np.int64)
        for shift in (0, band // 2 + 1):
            strips = np.floor((across + shift) / band).astype(np.int64)
            order = np.lexsort((along, strips))
            strip, position = strips[order], along[order]
            cuts = np.flatnonzero((np.diff(strip) != 0) | (np.diff(position) > gap)) + 1
            starts, stops = np.concatenate([[0], cuts]), np.concatenate([cuts, [len(position)]])
            longest = max(longest, int((position[stops - 1] - position[starts] + 1).max()))
    return longest


def test_the_asian_land_bridge_winds_and_has_no_straight_walls() -> None:
    """The bridge to the retained land is a body of land with a coast, not a path with an apron."""
    height, width = 420, 720
    settings = replace(SMALL, location_px=14)
    domain = np.zeros((height, width), dtype=bool)
    domain[10:410, 10:560] = True
    rows, columns = np.mgrid[:height, :width]
    shore = distance_from(~domain, 8, octagonal=True) < 8
    outside = np.zeros_like(domain)
    outside[120:260, 561:700] = True
    interface = np.zeros_like(domain)
    interface[140:220, 559] = True
    for seed, drop in ((11, 0), (31, 20), (51, 40)):
        land = (((rows - 330 - drop) ** 2 + (columns - 140) ** 2) < 110**2) & domain & ~shore
        before = land.copy()
        approach = newworld._land_approach(  # pyright: ignore[reportPrivateUsage]
            land,
            domain,
            shore,
            interface,
            outside_land=outside,
            settings=settings,
            seed=seed,
        )
        assert approach is not None
        added = land & ~before
        path = np.zeros_like(land)
        path[approach.box] = approach.path
        parts = label_components(land.astype(np.int32))
        assert parts[330 - drop, 140] == parts[approach.point] > 0
        assert np.any(land & interface)
        # Winding, not an L or a ruled line at any angle: no strip a location wide holds most of
        # the axis.
        axis = int(np.count_nonzero(path))
        assert _longest_straight(path, band=settings.location_px) * 10 <= 7 * axis
        # A body of land, at least a location wide along its whole axis.
        reach = distance_from(path, settings.location_px, octagonal=True)
        near = (reach < settings.location_px - 1) & domain & ~shore
        assert np.all(land[near])
        # And a coast without long straight walls, at any angle.
        inner = added & (distance_from(~domain, 30, octagonal=True) > 14)
        edge = inner[1:-1, 1:-1] & ~(
            land[:-2, 1:-1] & land[2:, 1:-1] & land[1:-1, :-2] & land[1:-1, 2:]
        )
        assert _longest_straight(edge, band=2) <= 4 * settings.location_px


def test_drawn_land_crosses_the_map_seam_without_a_channel() -> None:
    """A drawn continent is continuous even when its display crosses both map edges."""
    domain = np.ones((160, 400), dtype=bool)
    drawn = np.zeros(domain.shape, dtype=bool)
    drawn[30:130, 60:340] = True
    world = generate_new_world(domain, seed=3, settings=SMALL, drawn=drawn, sizes=SIZES)
    assert np.all(_land_mask(world)[40:120, 190:210])


def test_city_points_move_away_from_the_shore() -> None:
    """A coastal land cell's point sits farther inland than its middle; sea keeps the middle."""
    labels = np.zeros((41, 90), dtype=np.int32)
    labels[:, 10:50] = 1
    labels[:, 50:] = 2
    kinds = (CellClass.SEA, CellClass.LAND, CellClass.LAND)
    world = derive_world(labels, kinds, np.zeros(labels.shape, dtype=np.int32))
    row, column = world.interior[1].tolist()
    assert labels[row, column] == 1
    assert column > 32  # the cell's middle column is 29-30
    assert world.interior[0].tolist()[1] < 10


def test_enclosed_sea_gets_a_path_to_the_open_sea() -> None:
    """Water ringing a protected hole that land encloses gets a path to open water."""
    domain = np.ones((80, 120), dtype=bool)
    domain[36:44, 56:64] = False
    domain[0:3, 100:103] = False  # a protected corner must not seed the search
    land = np.ones((80, 120), dtype=bool)
    land[:6, :] = land[-6:, :] = False
    land[:, :6] = land[:, -6:] = False
    land[32:48, 52:68] = False
    land &= domain
    shore = distance_from(~domain, 6, octagonal=True) < 6
    open_shore = distance_from(open_sea(domain), 6, octagonal=True) < 6
    path = stray_strait(domain, land, shore=shore, open_shore=open_shore)
    assert path is not None
    assert 20 <= np.count_nonzero(path) <= 30
    water = domain & ~(land & ~path)
    parts = label_components(water.astype(np.int32))
    assert parts[40, 54] == parts[2, 2]
    land[44:75, 58:62] = False
    assert stray_strait(domain, land, shore=shore, open_shore=open_shore) is None


def test_islet_inside_land_keeps_a_strait() -> None:
    """Land generated around a protected islet leaves its sea joined to open water."""
    settings = replace(SMALL, land_permille=700)
    domain = np.ones((240, 240), dtype=bool)
    domain[116:124, 116:124] = False
    world = generate_new_world(domain, seed=5, settings=settings, sizes=SIZES)
    mask = _land_mask(world)
    water = (world.labels >= 0) & ~mask
    parts = label_components(np.where(water, 1, 0).astype(np.int32))
    assert np.count_nonzero(mask) > mask.size // 3  # the islet sits inside a landmass
    ring = parts[112:128, 112:128][water[112:128, 112:128]]
    edge = parts[0, :][water[0, :]]
    assert np.intersect1d(ring, edge).size


def test_a_vanishing_cell_does_not_undo_the_wobble() -> None:
    """A one-pixel cell lost to the displacement is restored; other borders still bend.

    Before generator 0.9.1 one such cell made the whole world keep straight borders.
    """
    labels = np.zeros((160, 240), dtype=np.int32)
    labels[:, 120:] = 1
    labels[80, 119] = 2
    kinds = [CellClass.LAND] * 3
    moved = wobble_borders(labels, kinds, 2)  # seed 2 displaces the one-pixel cell away
    assert not np.array_equal(moved, labels)
    assert int(np.count_nonzero(moved == 2)) == 1
    parts = label_components(moved)
    for cell in range(3):
        assert np.unique(parts[moved == cell]).size == 1


def test_sea_cells_follow_actual_routes_without_moving_the_coast() -> None:
    domain = np.ones((160, 192), dtype=bool)
    bands = np.zeros(domain.shape, dtype=bool)
    bands[35:55, :] = True
    bands[100:120, :] = True
    plain = generate_new_world(domain, seed=3, settings=SMALL, sizes=SIZES)
    world = generate_new_world(domain, seed=3, settings=SMALL, sea_bands=bands, sizes=SIZES)
    assert np.array_equal(_land_mask(world), _land_mask(plain))
    assert np.array_equal(world.elevation, plain.elevation)
    assert np.array_equal(world.labels[_land_mask(world)], plain.labels[_land_mask(plain)])
    ocean = np.array([k is CellClass.SEA for k in world.classes])[world.labels]
    for number, kind in enumerate(world.classes):
        if kind is CellClass.SEA:
            mask = world.labels == number
            assert np.unique(label_components(mask.astype(np.int32))[mask]).size == 1
    assert np.any(ocean)


def test_a_crossing_is_a_chain_of_ordinary_cells_not_a_band_cut_out_of_the_water() -> None:
    ocean = np.zeros((300, 500), dtype=np.bool_)
    ocean[10:-10, 10:-10] = True
    bands = np.zeros(ocean.shape, dtype=np.bool_)
    spacing = 20
    paths = corridor_paths(ocean, bands, spacing)
    assert paths
    labels = newworld._sea_cells(  # pyright: ignore[reportPrivateUsage]
        ocean, key=5, spacing=spacing, smallest=40, bands=bands
    )
    assert np.array_equal(labels >= 0, ocean)
    line = draw_corridors(paths, ocean, 1)
    band = draw_corridors(paths, ocean, spacing)
    chain = np.unique(labels[line])
    assert chain.size >= 5  # about one cell per sea-cell width of the line
    for cell in chain.tolist():
        mask = labels == cell
        assert np.unique(label_components(mask.astype(np.int32))[mask]).size == 1
    # No border of the band's ruled edge: the cells of the chain reach beyond it, and no cell
    # outside the chain lies wholly within it.
    reaching = [cell for cell in chain.tolist() if np.any((labels == cell) & ~band)]
    assert len(reaching) >= chain.size - 2
    inside = [
        cell
        for cell in np.unique(labels[band]).tolist()
        if cell not in chain and not np.any((labels == cell) & ~band)
    ]
    assert not inside


def test_without_a_crossing_the_banded_partition_is_the_plain_one() -> None:
    ocean = np.ones((32, 45), dtype=np.bool_)
    ocean[12:20, 12:18] = False
    bands = np.zeros(ocean.shape, dtype=np.bool_)
    assert not corridor_paths(ocean, bands, 8)
    banded = newworld._sea_cells(  # pyright: ignore[reportPrivateUsage]
        ocean, key=11, spacing=8, smallest=4, bands=bands
    )
    plain = newworld._sea_cells(  # pyright: ignore[reportPrivateUsage]
        ocean, key=11, spacing=8, smallest=4, bands=None
    )
    assert np.array_equal(banded, plain)


def test_land_keeps_a_band_of_water_from_the_canvas_boundary() -> None:
    """No land within a share of the canvas's width of the join with the game's map."""
    domain = np.ones((300, 800), dtype=bool)
    domain[:, :100] = False
    domain[:60, 100:300] = False
    settings = replace(SMALL, feature_px=200, land_permille=350, coast_margin_px=4)
    pad = domain.shape[1] * newworld.EDGE_WATER_PERMILLE // 1000
    assert pad > settings.coast_margin_px
    outside = ~domain
    outside[:, [0, -1]] = True
    for seed in range(1, 4):
        land, _, _, _ = land_stage(domain, seed, settings)
        assert int(distance_from(outside, 4 * pad, octagonal=True)[land].min()) >= pad
        # the share of land of the canvas does not fall because of the band
        assert np.count_nonzero(land) * 1000 >= 0.85 * settings.land_permille * np.count_nonzero(
            domain
        )


def test_land_without_a_way_to_a_port_becomes_wasteland() -> None:
    """Land cells reach a port only through land: walled-in pockets turn into wasteland."""
    kinds = (
        CellClass.SEA,
        CellClass.LAND,  # coastal
        CellClass.LAND,  # joined to the coast through the previous cell
        CellClass.WASTELAND,
        CellClass.LAND,  # behind the wasteland
        CellClass.LAND,
        CellClass.LAKE,
        CellClass.LAND,  # only a lake on its far side
    )
    labels = np.arange(len(kinds), dtype=np.int32).reshape(1, -1)
    world = derive_world(labels, kinds, np.zeros((1, len(kinds)), dtype=np.int32))
    assert unported_cells(world) == [4, 5, 7]
    sealed = seal_pockets(world)
    assert sealed.classes[4:6] == (CellClass.WASTELAND, CellClass.WASTELAND)
    assert sealed.classes[7] is CellClass.WASTELAND
    assert sealed.classes[1:3] == (CellClass.LAND, CellClass.LAND)
    assert unported_cells(sealed) == []
    assert seal_pockets(sealed) is sealed
    # A cell that touches the passable land of a retained location reaches that land's ports.
    assert unported_cells(world, anchored=[5]) == [7]
    assert unported_cells(world, anchored=[3, 6]) == [4, 5, 7]


def test_the_sea_state_counts_closed_bays_and_pieces_of_open_water() -> None:
    """Land that shuts a bay's mouth cuts a sea off; walls across the sea split its open water."""
    domain = np.zeros((80, 140), dtype=bool)
    domain[1:-1, 1:-1] = True
    land = np.zeros_like(domain)
    land[20:60, 20:100] = True
    land[30:50, 30:90] = False
    land[38:42, 90:100] = False
    bay = np.zeros_like(domain)
    bay[30:50, 30:90] = True
    bay[38:42, 90:100] = True
    open_water = newworld._touching_open_sea(domain, None)  # pyright: ignore[reportPrivateUsage]
    state = newworld._sea_state  # pyright: ignore[reportPrivateUsage]
    assert state(domain, land, bay, open_water, 10) == (0, 1)
    land[38:42, 90:100] = True
    assert state(domain, land, bay, open_water, 10) == (1, 1)
    land[1:20, 60:64] = True
    land[60:79, 60:64] = True
    assert state(domain, land, bay, open_water, 10) == (1, 2)
    # Pieces smaller than the floor do not count.
    assert state(domain, land, bay, open_water, 100_000) == (1, 0)


def test_a_guarded_bridge_leaves_the_seas_as_it_found_them() -> None:
    """With ``whole`` the bridge never cuts a sea off, and never divides the open water."""
    domain = np.ones((300, 400), dtype=bool)
    domain[140:160, 190:210] = False
    rows, columns = np.mgrid[:300, :400]
    shore = distance_from(~domain, 4, octagonal=True) < 4
    land = (((rows - 150) ** 2 + (columns - 40) ** 2) < 70**2) & domain & ~shore
    interface = np.zeros_like(domain)
    interface[138:162, 188:192] = True
    open_water = newworld._touching_open_sea(domain, None)  # pyright: ignore[reportPrivateUsage]
    settings = replace(SMALL, location_px=14)
    before = newworld._sea_state(  # pyright: ignore[reportPrivateUsage]
        domain, land, shore, open_water, settings.min_sea_cell_px
    )
    for seed in (3, 8, 13):
        guarded = land.copy()
        approach = newworld._land_approach(  # pyright: ignore[reportPrivateUsage]
            guarded,
            domain,
            shore,
            interface,
            outside_land=None,
            settings=settings,
            seed=seed,
            whole=domain,
            keep_seas=True,
        )
        assert approach is not None
        assert before[0] == 0
        assert (
            newworld._sea_state(  # pyright: ignore[reportPrivateUsage]
                domain, guarded, shore, open_water, settings.min_sea_cell_px
            )
            == before
        )


def test_a_coastal_bridge_roughens_the_edge_of_its_core(monkeypatch: pytest.MonkeyPatch) -> None:
    """A straight axis close to the coast margin still has headlands and inlets."""
    domain = np.ones((280, 1000), dtype=bool)
    shore = np.zeros_like(domain)
    shore[:120] = True
    land = np.zeros_like(domain)
    land[:, -100:] = True
    window = (slice(0, 280), slice(0, 1000))
    settings = replace(SMALL, location_px=62)
    ground = newworld._BridgeGround(  # pyright: ignore[reportPrivateUsage]
        land, domain, shore, shore, land, None, settings, 1000, coastal=True
    )
    columns = np.arange(100, 901, dtype=np.int64)
    axis = np.column_stack((np.full_like(columns, 140), columns, columns - 100))

    def edge(*_args: object, shape: tuple[int, int], **_kwargs: object) -> NDArray[np.int32]:
        # A long stretch under the negative half of the coast noise field.
        cols = np.arange(shape[1])
        waves = (np.cos(cols / 15) - 2) * NOISE_SCALE / 6
        return np.tile(waves.astype(np.int32), (shape[0], 1))

    monkeypatch.setattr(newworld, "_field", edge)
    box, coast = newworld._bridge_ridge(  # pyright: ignore[reportPrivateUsage]
        ground, window, domain, axis, seed=29
    )
    visible = np.zeros_like(domain)
    visible[box] = coast

    assert visible[140, columns].all()
    south_shore = len(visible) - 1 - np.argmax(visible[::-1, 200:800], axis=0)
    breaks = np.flatnonzero(np.diff(south_shore)) + 1
    assert np.diff(np.r_[0, breaks, south_shore.size]).max() < 100


def _block(rows: slice, columns: slice, shape: tuple[int, int]) -> Footprint:
    grid = np.zeros(shape, dtype=bool)
    grid[rows, columns] = True
    found = np.nonzero(grid)
    return Footprint(found[0].astype(np.int32), found[1].astype(np.int32))


def test_island_groups_stay_or_move_and_are_holes_of_the_cells() -> None:
    """The land is made on the whole domain; each group then stands on ocean, not on land."""
    domain = np.ones((160, 400), dtype=bool)
    shape = (160, 400)
    groups = [
        _block(slice(60 + 30 * n, 64 + 30 * n), slice(40 + 90 * n, 52 + 90 * n), shape)
        for n in range(3)
    ]
    world = generate_new_world(domain, seed=3, settings=SMALL, groups=groups, sizes=SIZES)
    assert world.moves.shape == (3, 2)
    land, _ocean, _lakes, _ = land_stage(domain, 3, SMALL)
    for group, (rows, columns) in zip(groups, world.moves.tolist(), strict=True):
        target = (group.rows + rows, group.columns + columns)
        assert (world.labels[target] == -1).all()
        assert not land[target].any()
    assert (world.labels == -1).sum() == sum(group.size for group in groups)
    again = generate_new_world(domain, seed=3, settings=SMALL, groups=groups, sizes=SIZES)
    assert np.array_equal(world.labels, again.labels)
    assert np.array_equal(world.moves, again.moves)


def test_the_centre_control_moves_land_inward_and_keeps_its_share() -> None:
    domain = np.zeros((200, 600), dtype=bool)
    domain[20:180, 40:560] = True
    settings = replace(SMALL, feature_px=240, land_permille=300)
    depth = distance_from(~domain, 400, octagonal=True)
    means: list[float] = []
    shares: list[int] = []
    for centre in (0, 500, 1000):
        land, _ocean, _lakes, _ = land_stage(domain, 7, replace(settings, centre_permille=centre))
        means.append(float(depth[land].mean()))
        shares.append(int(np.count_nonzero(land)))
    assert means[0] < means[1] < means[2]
    assert max(shares) - min(shares) <= max(shares) // 20
    plain = land_stage(domain, 7, settings)[0]
    assert np.array_equal(plain, land_stage(domain, 7, replace(settings, centre_permille=0))[0])


def test_island_placement_is_published_once_before_relief_and_cell_stages() -> None:
    domain = np.ones((160, 192), dtype=bool)
    events: list[str] = []
    placements: list[tuple[tuple[int, int], ...]] = []
    job = Progress(lambda update: events.append(update.stage) if not update.finished else None)

    def placed(moves: tuple[tuple[int, int], ...]) -> None:
        placements.append(moves)
        events.append("placed")

    with active(job):
        made = generate_new_world(domain, seed=42, settings=SMALL, sizes=SIZES, on_placed=placed)
    assert placements == [tuple((int(r), int(c)) for r, c in made.moves.tolist())]
    for name in ("relief", "land cells", "sea cells"):
        assert events.index("placed") < events.index(name)


def _weld_scene() -> tuple[NDArray[np.bool_], NDArray[np.bool_], NDArray[np.bool_]]:
    """Land on the left, retained land on the right, a domain of both and the water between."""
    domain = np.ones((90, 240), dtype=np.bool_)
    land = np.zeros_like(domain)
    retained = np.zeros_like(domain)
    retained[:, 180:] = True
    domain[:, 180:] = False
    return domain, land, retained


def test_the_weld_closes_a_slit_of_sea_between_the_land_and_the_retained_land() -> None:
    domain, land, retained = _weld_scene()
    land[:, :173] = True  # a slit 7 pixels wide along the retained coast
    land[40:44, 173:176] = False  # and a pocket in the land's coast beside it
    welded = newworld._weld(land, domain, retained, np.zeros_like(domain))  # pyright: ignore[reportPrivateUsage]
    assert welded[:, 173:180].all()
    assert welded[land].all()
    assert not (welded & ~domain).any()


def test_the_weld_leaves_a_gulf_wider_than_its_reach_and_a_far_coast_alone() -> None:
    domain, land, retained = _weld_scene()
    land[:30, :160] = True  # a strip of the retained coast has land near it
    gulf = (slice(30, 90), slice(100, 180))  # but the rest is open water 20 pixels wide and more
    welded = newworld._weld(land, domain, retained, np.zeros_like(domain))  # pyright: ignore[reportPrivateUsage]
    assert not welded[gulf].any()
    # No ribbon of land lines the retained coast beyond a reach of the land.
    assert not welded[45:, 174:180].any()


def test_the_weld_keeps_off_the_coast_margin() -> None:
    domain, land, retained = _weld_scene()
    land[:, :173] = True
    shore = np.zeros_like(domain)
    shore[:, 176:180] = True
    welded = newworld._weld(land, domain, retained, shore)  # pyright: ignore[reportPrivateUsage]
    assert not welded[shore].any()


def test_protected_island_inside_africa_domain_keeps_margin_and_sea_route() -> None:
    """An island inside the domain keeps ``coast_margin_px`` and routes out to the Med sea."""
    height, width = 220, 300
    domain = np.zeros((height, width), dtype=bool)
    domain[15:205, 15:260] = True
    # Protected European island inside Africa's sea + Mediterranean sea border along the north.
    island = np.zeros_like(domain)
    island[95:115, 145:165] = True
    domain &= ~island
    med_water = np.zeros_like(domain)
    med_water[:15, 15:260] = True
    asia = np.zeros_like(domain)
    asia[90:130, 260:] = True
    interface = np.zeros_like(domain)
    interface[100:120, 259] = True

    settings = replace(SMALL, feature_px=80, land_permille=450, wasteland_permille=0)
    coasts = newworld.finished_land(
        domain.copy(),
        seed=7,
        settings=settings,
        outside_land=asia,
        land_interface=interface,
        protected_land=island,
        mediterranean_water=med_water,
    )
    clearance = distance_from(island, 4 * settings.coast_margin_px, octagonal=True)
    assert int(clearance[coasts.land].min()) >= settings.coast_margin_px
    # Island moat reaches Mediterranean water through navigable ocean pixels.
    adj = np.zeros_like(island)
    adj[1:] |= island[:-1]
    adj[:-1] |= island[1:]
    adj[:, 1:] |= island[:, :-1]
    adj[:, :-1] |= island[:, 1:]
    water = (domain & ~coasts.land) | med_water
    parts = label_components(water.astype(np.int32))
    assert np.intersect1d(np.unique(parts[adj & ~island]), np.unique(parts[med_water])).size > 0


def test_a_bridge_starts_only_where_the_protected_guard_lets_land_lie() -> None:
    """Most of the border lies in a protected coast's guard: the bridge starts on the rest."""
    height, width = 420, 720
    settings = replace(SMALL, location_px=14)
    domain = np.zeros((height, width), dtype=bool)
    domain[10:410, 10:560] = True
    rows, columns = np.mgrid[:height, :width]
    shore = distance_from(~domain, 8, octagonal=True) < 8
    outside = np.zeros_like(domain)
    outside[120:260, 561:700] = True
    interface = np.zeros_like(domain)
    interface[140:220, 559] = True
    strict = np.zeros_like(domain)
    strict[:200, 540:] = True
    shore |= strict
    land = (((rows - 330) ** 2 + (columns - 140) ** 2) < 110**2) & domain & ~shore
    approach = newworld._land_approach(  # pyright: ignore[reportPrivateUsage]
        land,
        domain,
        shore,
        interface,
        outside_land=outside,
        settings=settings,
        seed=11,
        strict_shore=strict,
    )
    assert approach is not None
    assert not strict[approach.point]
    assert not np.any(land & strict)


def test_water_too_small_for_a_lake_is_no_sea_a_bridge_cuts_off() -> None:
    domain = np.ones((20, 30), dtype=bool)
    land = np.zeros_like(domain)
    land[8:13, 8:13] = True
    land[10, 10] = False
    shore = np.zeros_like(domain)
    shore[10, 10] = True
    open_water = np.zeros_like(domain)
    open_water[:, 0] = True
    pocket = newworld._pocket_px(SMALL, shore)  # pyright: ignore[reportPrivateUsage]
    assert pocket == SMALL.min_lake_px
    assert newworld._pocket_px(SMALL, None) == 0  # pyright: ignore[reportPrivateUsage]
    state = newworld._sea_state  # pyright: ignore[reportPrivateUsage]
    assert state(domain, land, shore, open_water, 1)[0] == 1
    assert state(domain, land, shore, open_water, 1, pocket=pocket)[0] == 0
