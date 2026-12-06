"""Wastelands marked in a drawing: one natural location where the drawing allows it.

The lands, climates and calibrations here are made up; none of it needs the game.
"""

# NumPy stubs type array comparisons, shapes and tolist() as Any.
# pyright: reportAny=false

from __future__ import annotations

import io
from dataclasses import replace
from importlib import resources

import numpy as np
import pytest
from PIL import Image

from rnw import epoch, landmask
from rnw.barrens import (
    TOPOGRAPHY,
    Calibration,
    Terrain,
    WastelandPlan,
    WastelandPlanError,
    drawn_cells,
    great_size,
    plan_wastelands,
)
from rnw.landmask import KIND_COLORS, LAND, SEA, WASTELAND, LandMaskError
from rnw.model import CellClass
from tests.test_barrens import (
    CALIBRATION,
    HEIGHT,
    WIDTH,
    _grid,  # pyright: ignore[reportPrivateUsage]
    _reaches_coast,  # pyright: ignore[reportPrivateUsage]
)

COUNT = WIDTH * HEIGHT
# One size of the game's wastelands, so that the great size is known: 40 cells of 4000 pixels.
WIDE = Calibration(rates=CALIBRATION.rates, sizes={"flat": (160_000,)}, shore=CALIBRATION.shore)


def _box(left: int, top: int, right: int, bottom: int) -> set[int]:
    """The cells of the grid from column ``left`` to ``right`` and row ``top`` to ``bottom``."""
    return {
        row * WIDTH + column for row in range(top, bottom + 1) for column in range(left, right + 1)
    }


def _drawn_plan(
    drawn: set[int],
    *,
    budget: int = 0,
    calibration: Calibration = WIDE,
    connection: frozenset[int] | None = None,
) -> tuple[Terrain, WastelandPlan]:
    terrain, settings = _grid()
    flags = np.zeros(COUNT, dtype=np.bool_)
    flags[sorted(drawn)] = True
    settings = replace(
        settings, budget=budget, drawn=flags, land_connection=connection or frozenset()
    )
    return terrain, plan_wastelands(terrain, calibration, settings, seed=3)


def _attributes(terrain: Terrain, plan: WastelandPlan, cell: int) -> tuple[str, str, str]:
    climate, vegetation = plan.attributes.get(
        cell, (terrain.climate[cell], terrain.vegetation[cell])
    )
    return climate, vegetation, plan.topography[cell]


def _units(terrain: Terrain, plan: WastelandPlan, cells: set[int]) -> int:
    """How many locations the game makes of ``cells``: touching wastelands of one climate,
    vegetation and topography are one (``rnw.wastelands.location_units``)."""
    parent = {cell: cell for cell in cells}

    def root(cell: int) -> int:
        while parent[cell] != cell:
            cell = parent[cell]
        return cell

    for first, second in terrain.edges.tolist():
        if (
            first in cells
            and second in cells
            and _attributes(terrain, plan, first) == _attributes(terrain, plan, second)
        ):
            parent[max(root(first), root(second))] = min(root(first), root(second))
    return len({root(cell) for cell in cells})


def test_the_great_size_is_the_games_largest_wasteland() -> None:
    assert great_size(CALIBRATION) == 24_000
    assert great_size(WIDE) == 160_000
    assert great_size(Calibration(rates={}, sizes={})) is None


def test_a_drawn_wasteland_across_two_climates_is_one_location() -> None:
    """Most of the region is desert; its jungle corner is smaller than the game's great
    wastelands, so the region is one location of the desert's biome."""
    drawn = _box(8, 3, 16, 9)
    terrain, plan = _drawn_plan(drawn)
    assert all(plan.kinds[cell] is CellClass.WASTELAND for cell in drawn)
    assert {_attributes(terrain, plan, cell) for cell in drawn} == {
        ("arid", "desert", TOPOGRAPHY["dune"])
    }
    assert _units(terrain, plan, drawn) == 1
    stats = plan.stats["drawn"]
    assert isinstance(stats, dict)
    assert stats["regions"] == 1
    assert stats["zones"] == 1


def test_a_climate_as_large_as_the_great_wastelands_is_a_location_of_its_own() -> None:
    drawn = _box(2, 3, 17, 10)
    terrain, plan = _drawn_plan(drawn, calibration=replace(WIDE, sizes={"flat": (40_000,)}))
    found = {_attributes(terrain, plan, cell)[:2] for cell in drawn}
    assert found == {("tropical", "jungle"), ("arid", "desert")}
    for cell in drawn:
        assert _attributes(terrain, plan, cell)[0] == terrain.climate[cell]
    assert _units(terrain, plan, drawn) == 2


def test_land_walled_off_by_a_drawn_wasteland_joins_it() -> None:
    ring = _box(4, 2, 14, HEIGHT - 3) - _box(5, 3, 13, HEIGHT - 4)
    inner = _box(5, 3, 13, HEIGHT - 4)
    terrain, plan = _drawn_plan(ring, calibration=replace(WIDE, sizes={"flat": (10**6,)}))
    stats = plan.stats["drawn"]
    assert isinstance(stats, dict)
    assert stats["absorbed"] == len(inner)
    assert plan.stats["unreachable_forced"] == 0
    assert _units(terrain, plan, ring | inner) == 1
    assert _reaches_coast(terrain, plan.kinds)


def test_drawn_wastelands_count_in_the_budget() -> None:
    drawn = _box(8, 3, 12, 6)
    _, plan = _drawn_plan(drawn, budget=len(drawn))
    assert plan.stats["planned"] == 0
    assert plan.stats["shortfall"] == 0
    _, more = _drawn_plan(drawn, budget=len(drawn) + 12)
    assert more.stats["planned"] == 12


def test_a_natural_wasteland_never_touches_a_drawn_one_of_its_attributes() -> None:
    drawn = _box(15, 4, 17, 8)
    terrain, plan = _drawn_plan(drawn, budget=60, calibration=CALIBRATION)
    drawn_triple = _attributes(terrain, plan, min(drawn))
    for first, second in terrain.edges.tolist():
        if (first in drawn) == (second in drawn):
            continue
        other = second if first in drawn else first
        if plan.kinds[other] is CellClass.WASTELAND and not terrain.polar[other]:
            assert _attributes(terrain, plan, other) != drawn_triple


def test_the_overland_contact_with_kept_land_stays_passable() -> None:
    drawn = _box(8, 3, 12, 6)
    link = frozenset({8 + 3 * WIDTH})
    _, plan = _drawn_plan(drawn, connection=link)
    assert plan.kinds[8 + 3 * WIDTH] is CellClass.LAND
    assert all(plan.kinds[cell] is CellClass.WASTELAND for cell in drawn - link)


def _nothing(_climate: str, _vegetation: str, _topography: str) -> bool:
    return False


def test_a_drawn_wasteland_no_biome_can_draw_is_refused() -> None:
    terrain, settings = _grid()
    flags = np.zeros(COUNT, dtype=np.bool_)
    flags[sorted(_box(8, 3, 12, 6))] = True
    settings = replace(settings, drawn=flags, biome_ok=_nothing)
    with pytest.raises(WastelandPlanError, match="drawn wasteland"):
        _ = plan_wastelands(terrain, WIDE, settings, seed=3)


def test_no_drawing_plans_exactly_as_before() -> None:
    terrain, settings = _grid()
    before = plan_wastelands(terrain, CALIBRATION, replace(settings, budget=50), seed=3)
    empty = replace(settings, budget=50, drawn=np.zeros(COUNT, dtype=np.bool_))
    after = plan_wastelands(terrain, CALIBRATION, empty, seed=3)
    assert before.kinds == after.kinds
    assert before.topography == after.topography
    assert not after.attributes
    assert "drawn" not in after.stats


# -- from the drawing to the cells ----------------------------------------------------------


def _chain(count: int) -> np.ndarray:
    return np.array([(cell, cell + 1) for cell in range(count - 1)], dtype=np.int64)


def test_a_piece_takes_the_cells_it_covers_by_half_and_at_least_one() -> None:
    pixels = np.full(6, 100, dtype=np.int64)
    cover = np.array([80, 50, 49, 0, 10, 0], dtype=np.int64)
    piece = np.array([0, 0, 0, -1, 1, -1], dtype=np.int64)
    chosen = drawn_cells(cover, piece, pixels, _chain(6))
    assert chosen.tolist() == [True, True, False, False, True, False]


def test_a_thin_stroke_is_joined_into_one_wasteland() -> None:
    """A stroke thinner than a cell covers some cells by half and the ones between less: they
    are joined along the cells it covers the most, not left as several wastelands."""
    pixels = np.full(7, 100, dtype=np.int64)
    cover = np.array([90, 30, 20, 70, 40, 60, 0], dtype=np.int64)
    piece = np.array([0, 0, 0, 0, 0, 0, -1], dtype=np.int64)
    chosen = drawn_cells(cover, piece, pixels, _chain(7))
    assert chosen.tolist() == [True, True, True, True, True, True, False]


def test_two_pieces_drawn_apart_are_never_joined() -> None:
    pixels = np.full(5, 100, dtype=np.int64)
    cover = np.array([90, 20, 0, 20, 90], dtype=np.int64)
    piece = np.array([0, 0, -1, 1, 1], dtype=np.int64)
    chosen = drawn_cells(cover, piece, pixels, _chain(5))
    assert chosen.tolist() == [True, False, False, False, True]


def _drawing(kinds: np.ndarray) -> landmask.LandMask:
    return landmask.from_kinds(kinds.astype(np.uint8))


def test_the_cover_follows_the_drawing_onto_the_cells() -> None:
    kinds = np.full((64, 64), SEA, dtype=np.uint8)
    kinds[8:56, 8:56] = LAND
    kinds[16:32, 16:32] = WASTELAND
    kinds[40:48, 40:48] = WASTELAND
    labels = np.full((128, 128), -1, dtype=np.int32)
    labels[16:112, 16:112] = (np.arange(96)[:, None] // 32 * 3 + np.arange(96)[None, :] // 32)[
        :, :
    ].astype(np.int32)
    cover, piece = landmask.wasteland_cover(_drawing(kinds), labels, 9)
    assert int(cover[0]) > 0
    assert int(piece[0]) == 0
    assert int(piece[8]) == 1
    assert int(cover[2]) == 0
    assert int(piece[2]) == -1
    assert landmask.wasteland_cover(_drawing(kinds == LAND), labels, 9)[0].sum() == 0


def test_an_older_epoch_refuses_a_drawing_with_wastelands() -> None:
    kinds = np.full((64, 64), SEA, dtype=np.uint8)
    kinds[8:56, 8:56] = LAND
    kinds[20:30, 20:30] = WASTELAND
    with pytest.raises(LandMaskError):
        _ = landmask.fit_drawing(_drawing(kinds), (128, 128), epoch.DRAWN_WASTELANDS - 1)
    fitted = landmask.fit_drawing(_drawing(kinds), (128, 128), epoch.DRAWN_WASTELANDS)
    assert fitted.land[50, 50]


def test_too_much_wasteland_is_refused() -> None:
    kinds = np.full((64, 64), SEA, dtype=np.uint8)
    kinds[8:56, 8:56] = WASTELAND
    kinds[8:20, 8:56] = LAND
    buffer = io.BytesIO()
    Image.fromarray(np.array(KIND_COLORS, dtype=np.uint8)[kinds]).save(buffer, format="PNG")
    with pytest.raises(LandMaskError):
        _ = landmask.from_bytes(buffer.getvalue())


def test_the_wasteland_colour_is_read_back_and_takes_no_other_colour() -> None:
    kinds = np.full((64, 64), SEA, dtype=np.uint8)
    kinds[8:56, 8:56] = LAND
    kinds[20:30, 20:30] = WASTELAND
    mask = landmask.from_bytes(_drawing(kinds).png())
    assert mask.kinds is not None
    assert np.array_equal(mask.kinds, kinds)
    # Every other colour, and anything within the tolerance of it, reads as before.
    for kind, colour in enumerate(KIND_COLORS[:WASTELAND]):
        for shift in (-60, 0, 60):
            pixel = np.clip(np.array(colour, dtype=np.int32) + shift, 0, 255).astype(np.uint8)
            rgba = np.append(pixel, 255).astype(np.uint8)[None, None, :]
            grey = np.array([[int(pixel.mean())]], dtype=np.uint8)
            read = int(landmask._kinds_of(rgba, grey)[0, 0])  # pyright: ignore[reportPrivateUsage]
            assert read != WASTELAND, (kind, shift)


def test_the_known_lands_read_as_they_did() -> None:
    for entry in (resources.files("rnw") / "lands").iterdir():
        if not entry.name.endswith(".png"):
            continue
        kinds = landmask.decode_kinds(entry.read_bytes())
        assert not np.any(kinds == WASTELAND), entry.name
