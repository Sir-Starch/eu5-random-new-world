"""An arm of closed retained water thinner than a canvas may leave lies against the canvases:
from epoch 65 they take it, so no sea cell has an impassable strip of a few pixels beside it."""

# NumPy stubs type array indexing as Any.
# pyright: reportAny=false
from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import numpy as np

from rnw import epoch
from rnw.continent_domains import (
    CONTINENTS,
    Domain,
    _without_slits,  # pyright: ignore[reportPrivateUsage]
)
from rnw.eu5_canvas import MIN_THICKNESS_PX, SLIT_RADIUS, thin_arms
from rnw.model import CellClass

if TYPE_CHECKING:
    from rnw.eu5_map import Eu5Map

ARM = 6


def _squeezed() -> tuple[np.ndarray, np.ndarray]:
    """Water ``ARM`` wide between two canvas parts that opens into a large body of water."""
    taken = np.zeros((300, 300), dtype=np.bool_)
    taken[:120, :100] = True
    taken[:120, 100 + ARM : 206] = True
    retained = np.zeros_like(taken)
    retained[:120, 100 : 100 + ARM] = True
    retained[120:, :] = True
    return retained, taken


def test_the_switch_is_part_of_the_epoch_table() -> None:
    assert epoch.SWITCHES["CLEAN_SEAS"] == epoch.CLEAN_SEAS == 65
    assert SLIT_RADIUS * 2 == MIN_THICKNESS_PX


def test_an_arm_squeezed_between_canvas_parts_is_taken_and_the_body_of_water_is_not() -> None:
    retained, taken = _squeezed()
    arm = thin_arms(retained, taken)
    assert arm[:60, 100 : 100 + ARM].all()
    assert not arm[120:].any()
    assert int(np.count_nonzero(arm)) <= ARM * 120


def test_an_arm_against_one_canvas_edge_is_taken_too() -> None:
    retained, taken = _squeezed()
    taken[:120, 100 + ARM :] = False  # only the west canvas is left
    arm = thin_arms(retained, taken)
    assert arm[:60, 100 : 100 + ARM].all()


def test_a_part_that_touches_the_canvas_only_at_a_corner_is_left() -> None:
    taken = np.zeros((300, 300), dtype=np.bool_)
    taken[:120, :100] = True
    retained = np.zeros_like(taken)
    retained[120:140, 100 : 100 + ARM] = True  # meets the canvas only diagonally, at (120, 100)
    assert not thin_arms(retained, taken).any()
    retained[120:140, 99] = True  # one column more and it joins edge to edge
    assert thin_arms(retained, taken)[120:130, 99].all()


def test_an_arm_far_from_the_canvas_is_the_game_s_own() -> None:
    retained, taken = _squeezed()
    far = retained.copy()
    far[:120, 100 : 100 + ARM] = False
    far[:120, 250 : 250 + ARM] = True  # the same arm, 44 px from the nearest canvas
    arm = thin_arms(far, taken)
    assert not arm[:60, 250 : 250 + ARM].any()


def test_a_wide_gap_is_water() -> None:
    retained, taken = _squeezed()
    wide = MIN_THICKNESS_PX + 8
    retained[:120, 100 : 100 + wide] = True
    taken[:120, 100 + ARM : 100 + wide] = False
    arm = thin_arms(retained, taken)
    assert not arm[:60, 100 : 100 + wide].any()


def _game(labels: np.ndarray) -> Eu5Map:
    """Location 0 is open water, 1 the closed zone, 2 land of the old world."""
    classes = (CellClass.SEA, CellClass.SEA, CellClass.LAND)
    return cast("Eu5Map", cast("object", SimpleNamespace(labels=labels, classes=classes)))


def _domains(labels: np.ndarray) -> tuple[Domain, Domain]:
    masks = [np.zeros(labels.shape, dtype=np.bool_) for _ in range(2)]
    masks[0][:120, :100] = True
    masks[1][:120, 100 + ARM : 206] = True
    keys = ("america", "africa")
    return cast(
        "tuple[Domain, Domain]",
        tuple(
            Domain(CONTINENTS[key], 0, int(labels.shape[1]), mask, np.zeros_like(mask))
            for key, mask in zip(keys, masks, strict=True)
        ),
    )


def test_the_domains_share_a_thin_arm_between_them_and_stay_exclusive() -> None:
    retained, _ = _squeezed()
    labels = np.where(retained, 1, 0).astype(np.int32)
    game = _game(labels)
    domains = _domains(labels)
    result = _without_slits(game, domains, np.array([False, True, False]))
    west, east = result
    assert not (west.mask & east.mask).any()
    arm = retained.copy()
    arm[120:] = False
    taken = west.mask | east.mask
    assert taken[:60, 100 : 100 + ARM].all()
    assert not taken[120:].any()
    assert (west.mask[:60, 100:103]).all()
    assert (east.mask[:60, 103 : 100 + ARM]).all()
    assert int(np.count_nonzero(taken)) > sum(int(np.count_nonzero(d.mask)) for d in domains)


def test_a_zone_the_plan_does_not_name_closed_is_left_alone() -> None:
    retained, _ = _squeezed()
    labels = np.where(retained, 1, 0).astype(np.int32)
    game = _game(labels)
    domains = _domains(labels)
    result = _without_slits(game, domains, np.array([False, False, False]))
    assert all(np.array_equal(a.mask, b.mask) for a, b in zip(result, domains, strict=True))


def test_an_arm_along_a_shore_no_canvas_holds_stays_a_coast_of_water() -> None:
    retained, _ = _squeezed()
    labels = np.where(retained, 1, 0).astype(np.int32)
    labels[:120, 100 + ARM : 300] = 2  # the old world's land where the east canvas stood
    game = _game(labels)
    west = _domains(labels)[0]
    result = _without_slits(game, (west,), np.array([False, True, False]))
    assert np.array_equal(result[0].mask, west.mask)
