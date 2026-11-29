"""The classic window's land document: layers, the tools that draw on them, the move and resize of
a layer, and the undo through all of it (the twin of ``desktop/src/lib/layers.test.ts``)."""

# NumPy stubs type array arithmetic and indexing as Any.
# pyright: reportAny=false

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
import pytest

from rnw.gui.land_layers import (
    EMPTY,
    MAX_LAYERS,
    MAX_UNDO,
    Doc,
    LayerInit,
    Rect,
    clamp_rect,
    content_box,
    drag_rect,
    fit_rect,
    frame_of,
    original_frame,
    read_at,
)
from rnw.gui.land_sheet import (
    HIGHLANDS,
    LAKE,
    LAND,
    LOWLANDS,
    MOUNTAINS,
    SEA,
    Box,
    Rule,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from numpy.typing import NDArray

LOOSE = Rule(terrain_on_ground=False)


def draw(doc: Doc, work: Callable[[], object]) -> bool:
    """One change of the drawn-on layer: what ``work`` draws, as a step of the undo."""
    assert doc.begin()
    _ = work()
    return doc.commit()


def picture(doc: Doc, name: str, rows: list[list[int]], rect: tuple[int, int, int, int]) -> None:
    """A layer of the rows of kinds (EMPTY for nothing), lying in the rectangle (left, top, width,
    height) of the sheet."""
    pixels = np.array(rows, dtype=np.uint8)
    assert doc.add_layer(name, LayerInit(pixels, *rect)) is not None


def count(doc: Doc, kind: int) -> int:
    return int((doc.kinds == kind).sum())


# -- the brush and the shapes ---------------------------------------------------------------------


def test_a_dab_is_round_and_stays_on_the_sheet() -> None:
    doc = Doc(20, 20)
    _ = draw(doc, lambda: doc.stamp(10, 10, 1, LAND))
    assert doc.counts()[LAND] == 1
    _ = draw(doc, lambda: doc.stamp(10, 10, 7, LAND))
    shape = doc.kinds[7:14, 7:14] == LAND
    assert shape[3, 0]
    assert shape[3, 6]
    assert shape[0, 3]
    assert shape[6, 3]
    assert not shape[0, 0]
    assert not shape[6, 6]
    edge = Doc(10, 10)
    _ = draw(edge, lambda: edge.stamp(0, 0, 5, LAND))
    assert edge.get(2, 0) == LAND
    assert edge.get(-1, 0) == SEA
    assert edge.counts()[LAND] == int((edge.kinds == LAND).sum())
    far = Doc(10, 10)
    assert not draw(far, lambda: far.stamp(-30, 4, 5, LAND))  # wholly outside: nothing, no error


def test_a_stroke_leaves_no_gaps_whatever_its_size() -> None:
    for size in (1, 4, 9):
        doc = Doc(120, 60)
        _ = draw(doc, lambda size=size, doc=doc: doc.stroke(5, 5, 110, 50, size, LAND))
        columns = np.flatnonzero((doc.kinds == LAND).any(axis=0))
        assert columns.min() <= 5
        assert columns.max() >= 110
        assert np.array_equal(columns, np.arange(columns.min(), columns.max() + 1))


def test_terrain_is_painted_on_ground_only_when_the_rule_says_so() -> None:
    doc = Doc(12, 12)
    _ = draw(doc, lambda: doc.rectangle(2, 2, 5, 5, 1, LAND))
    _ = draw(doc, lambda: doc.stamp(5, 5, 5, MOUNTAINS))
    assert doc.get(4, 4) == MOUNTAINS
    assert doc.get(7, 7) == SEA  # the sea took none of it
    _ = draw(doc, lambda: doc.fill(0, 0, LAKE))
    assert doc.get(0, 0) == LAKE
    _ = draw(doc, lambda: doc.stamp(0, 0, 3, HIGHLANDS))
    assert doc.get(0, 0) == LAKE  # nor did a lake
    _ = draw(doc, lambda: doc.stamp(0, 0, 3, HIGHLANDS, LOOSE))
    assert doc.get(0, 0) == HIGHLANDS
    _ = draw(doc, lambda: doc.stamp(0, 0, 3, SEA))
    assert doc.get(0, 0) == SEA  # the sea carves what is painted


def test_a_rectangle_and_an_ellipse_are_filled_or_outlines() -> None:
    doc = Doc(40, 30)
    _ = draw(doc, lambda: doc.rectangle(20, 10, 5, 3, 1, LAND))  # corners in any order
    assert (doc.kinds[3:11, 5:21] == LAND).all()
    assert doc.counts()[LAND] == 8 * 16
    outline = Doc(40, 30)
    _ = draw(outline, lambda: outline.rectangle(5, 3, 20, 10, 2, LAND, Rule(filled=False)))
    assert outline.get(5, 3) == LAND
    assert outline.get(12, 6) == SEA
    disc = Doc(40, 30)
    _ = draw(disc, lambda: disc.ellipse(5, 5, 25, 15, 1, LAND))
    assert disc.get(15, 10) == LAND
    assert disc.get(5, 5) == SEA  # the corner of the box is outside it
    ring = Doc(40, 30)
    _ = draw(ring, lambda: ring.ellipse(5, 5, 25, 15, 3, LAND, Rule(filled=False)))
    assert ring.get(15, 10) == SEA
    assert ring.get(5, 10) == LAND
    assert 0 < ring.counts()[LAND] < disc.counts()[LAND]
    tiny = Doc(10, 10)
    _ = draw(tiny, lambda: tiny.ellipse(4, 4, 4, 4, 1, LAND))
    assert tiny.counts()[LAND] == 1


def test_a_fill_takes_the_stretch_of_equal_pixels_and_nothing_across_a_wall() -> None:
    doc = Doc(20, 10)
    _ = draw(doc, lambda: doc.rectangle(10, 0, 10, 9, 1, LAND))  # a wall splits the sea in two
    _ = doc.take_dirty()
    assert doc.begin()
    assert doc.fill(2, 4, LAKE) == 10 * 10
    assert doc.commit()
    assert (doc.kinds[:, :10] == LAKE).all()
    assert (doc.kinds[:, 11:] == SEA).all()
    assert doc.begin()
    assert doc.fill(2, 4, LAKE) == 0  # nothing to change
    assert doc.fill(-1, 4, LAKE) == 0
    assert not doc.commit()
    box = doc.take_dirty()
    assert box is not None
    assert (box.x0, box.y0, box.x1, box.y1) == (0, 0, 9, 9)


def test_a_shape_in_the_making_is_redrawn_from_its_start_and_can_be_dropped() -> None:
    doc = Doc(30, 30)
    assert doc.begin()
    doc.rectangle(2, 2, 10, 10, 1, LAND)
    doc.restore()
    assert doc.empty
    doc.rectangle(2, 2, 20, 20, 1, LAND)
    assert doc.counts()[LAND] == 19 * 19
    doc.cancel()
    assert doc.empty
    assert not doc.drawing
    assert not doc.can_undo


def test_the_sheet_reports_what_changed_for_the_canvas() -> None:
    doc = Doc(40, 40)
    assert doc.take_dirty() is None
    assert doc.begin()
    doc.stamp(10, 10, 3, LAND)
    doc.stamp(30, 20, 3, LAND)
    box = doc.take_dirty()
    assert box is not None
    assert (box.x0, box.y0, box.x1, box.y1) == (9, 9, 31, 21)
    assert doc.take_dirty() is None
    assert doc.commit()
    assert doc.counts()[SEA] + doc.counts()[LAND] == 1600


def test_the_eraser_clears_the_layer_and_the_sea_carves_what_is_below() -> None:
    doc = Doc(10, 4)
    _ = draw(doc, lambda: doc.rectangle(0, 0, 9, 3, 1, LAND))
    assert doc.add_layer("up") is not None
    _ = draw(doc, lambda: doc.rectangle(0, 0, 4, 1, 1, MOUNTAINS))
    _ = draw(doc, lambda: doc.stamp(1, 0, 1, EMPTY))  # the eraser: what is below shows
    assert doc.get(1, 0) == LAND
    assert doc.get(0, 0) == MOUNTAINS
    _ = draw(doc, lambda: doc.stamp(0, 0, 1, SEA))  # the sea covers what is below
    assert doc.get(0, 0) == SEA
    assert doc.get(0, 1) == MOUNTAINS


# -- the undo -----------------------------------------------------------------------------------


def test_a_change_is_one_step_of_the_undo_and_can_be_redone() -> None:
    doc = Doc(30, 30)
    assert not doc.can_undo
    assert doc.begin()
    assert doc.drawing
    doc.stroke(2, 2, 25, 25, 3, LAND)
    assert doc.commit()
    after = doc.kinds.copy()
    assert not doc.drawing
    assert doc.can_undo
    assert doc.undo()
    assert doc.empty
    assert doc.can_redo
    assert doc.redo()
    assert np.array_equal(doc.kinds, after)
    assert not doc.redo()
    assert doc.begin()
    assert not doc.commit()  # nothing drawn: no step
    assert doc.begin()
    doc.stamp(28, 4, 3, MOUNTAINS)  # not on ground, so nothing
    assert not doc.commit()
    assert doc.undo()
    assert not doc.undo()


def test_a_new_change_ends_the_redo_and_the_undo_is_bounded() -> None:
    doc = Doc(10, 10)
    for step in range(100):
        assert draw(doc, lambda step=step: doc.stamp(step % 10, step // 10, 1, LAND))
    undone = 0
    while doc.undo():
        undone += 1
    assert undone == MAX_UNDO
    assert doc.redo()
    assert draw(doc, lambda: doc.stamp(5, 5, 1, LAKE))
    assert not doc.can_redo


def test_every_step_of_the_undo_is_right_through_moves_strokes_and_structure() -> None:
    doc = Doc(30, 20)
    states = [doc.flatten()]

    def step(work: Callable[[], object]) -> None:
        _ = work()
        states.append(doc.flatten())

    step(lambda: draw(doc, lambda: doc.rectangle(2, 2, 12, 9, 1, LAND)))
    step(lambda: doc.add_layer("hills"))
    step(lambda: draw(doc, lambda: doc.stamp(6, 5, 5, HIGHLANDS)))
    step(lambda: doc.set_rect(doc.active_id, Rect(8, 4, 30, 20)))
    step(lambda: draw(doc, lambda: doc.stamp(20, 10, 3, MOUNTAINS, LOOSE)))
    step(lambda: doc.set_rect(doc.active_id, Rect(0, 0, 15, 10)))
    step(lambda: draw(doc, lambda: doc.stamp(3, 3, 3, LAKE)))
    step(lambda: doc.move_layer(doc.active_id, 0))
    step(lambda: doc.merge_down(doc.layers[1].id))
    for at in range(len(states) - 2, -1, -1):
        assert doc.undo()
        assert np.array_equal(doc.flatten(), states[at]), at
    assert not doc.undo()
    for at in range(1, len(states)):
        assert doc.redo()
        assert np.array_equal(doc.flatten(), states[at]), at


# -- the layers -----------------------------------------------------------------------------------


def test_layers_show_from_the_lowest_up_an_empty_pixel_showing_what_is_below() -> None:
    doc = Doc(10, 4)
    _ = draw(doc, lambda: doc.rectangle(0, 0, 9, 3, 1, LAND))
    assert doc.add_layer("up") is not None
    _ = draw(
        doc,
        lambda: (
            doc.rectangle(0, 0, 4, 1, 1, MOUNTAINS),
            doc.rectangle(2, 0, 3, 3, 1, SEA),
        ),
    )
    assert doc.get(0, 0) == MOUNTAINS
    assert doc.get(2, 2) == SEA
    assert doc.get(7, 3) == LAND
    assert doc.get(0, 3) == LAND
    assert len(doc.layers) == 2


def test_a_hidden_layer_is_not_shown_and_not_drawn_on() -> None:
    doc = Doc(10, 4)
    _ = draw(doc, lambda: doc.rectangle(0, 0, 9, 3, 1, LAND))
    land = doc.active
    assert doc.add_layer("up") is not None
    assert doc.set_visible(land.id, visible=False)
    assert count(doc, LAND) == 0
    assert doc.select(land.id)
    assert not doc.begin()
    assert doc.undo()
    assert count(doc, LAND) == 40


def test_a_layer_moves_without_losing_what_leaves_the_sheet() -> None:
    doc = Doc(10, 4)
    picture(doc, "land", [[1, 2, 3, 4], [4, 3, 2, 1]], (8, 1, 4, 2))
    assert doc.get(8, 1) == 1
    assert doc.get(9, 1) == 2
    layer_id = doc.active_id
    assert doc.set_rect(layer_id, Rect(-2, 1, 4, 2))
    assert doc.get(0, 1) == 3
    assert doc.get(1, 2) == 1
    assert doc.get(8, 1) == SEA
    assert doc.set_rect(layer_id, Rect(0, 1, 4, 2))
    assert [doc.get(x, 1) for x in range(4)] == [1, 2, 3, 4]
    assert doc.undo()
    assert doc.undo()
    assert doc.get(8, 1) == 1
    assert doc.get(9, 2) == 3


def test_a_resized_layer_reads_its_picture_as_the_generator_lays_one_on_the_sheet() -> None:
    doc = Doc(12, 12)
    rows = [[1, 2, 3, 4, 1, 2], [2, 3, 4, 1, 2, 3], [3, 4, 1, 2, 3, 4]]
    picture(doc, "pic", rows, (0, 1, 10, 5))
    for y in range(5):
        for x in range(10):
            assert doc.get(x, 1 + y) == rows[y * 3 // 5][x * 6 // 10]
    assert doc.get(0, 0) == SEA
    assert doc.get(0, 6) == SEA


def test_a_layer_is_resized_many_times_without_loss() -> None:
    doc = Doc(40, 40)
    picture(doc, "pic", [[1, 2], [3, 4]], (0, 0, 2, 2))
    layer_id = doc.active_id
    assert doc.set_rect(layer_id, Rect(0, 0, 20, 20))
    assert doc.set_rect(layer_id, Rect(0, 0, 3, 3))
    assert doc.set_rect(layer_id, Rect(5, 5, 2, 2))
    assert [doc.get(5, 5), doc.get(6, 5), doc.get(5, 6), doc.get(6, 6)] == [1, 2, 3, 4]
    assert clamp_rect(1.4, -2.6, 0, -3) == Rect(1, -3, 1, 1)


def test_rounding_goes_half_up_as_in_the_tauri_editor() -> None:
    assert clamp_rect(0.5, -0.5, 2.5, 3.5) == Rect(1, 0, 3, 4)
    assert clamp_rect(1.5, -1.5, 1.5, 0.5) == Rect(2, -1, 2, 1)
    assert drag_rect(Rect(0, 0, 10, 10), "move", 2.5, -2.5) == Rect(3, -2, 10, 10)


def test_a_resized_layer_is_drawn_on_as_it_is_shown_and_what_it_shows_stays() -> None:
    doc = Doc(10, 10)
    picture(doc, "pic", [[1, 2], [3, 4]], (2, 2, 4, 4))
    before = doc.flatten()
    _ = draw(doc, lambda: doc.stamp(8, 8, 1, LAKE))
    after = doc.flatten()
    assert after[8, 8] == LAKE
    after[8, 8] = SEA
    assert np.array_equal(after, before)
    assert doc.undo()
    assert np.array_equal(doc.flatten(), before)
    assert doc.redo()
    assert doc.get(8, 8) == LAKE
    assert doc.get(2, 2) == 1
    assert doc.get(5, 5) == 4


def test_drawing_where_a_layer_is_not_grows_it_and_the_undo_leaves_no_trace() -> None:
    doc = Doc(20, 20)
    picture(doc, "small", [[1] * 3] * 3, (10, 10, 3, 3))
    _ = draw(doc, lambda: doc.stamp(1, 1, 3, LAND))
    assert doc.get(1, 1) == LAND
    assert doc.get(11, 11) == 1
    _ = draw(doc, lambda: doc.stamp(15, 15, 3, LAKE))
    assert doc.undo()
    assert doc.undo()
    assert doc.get(1, 1) == SEA
    assert doc.redo()
    assert doc.redo()
    assert doc.get(1, 1) == LAND
    assert doc.get(15, 15) == LAKE
    assert doc.get(11, 11) == 1


def test_layers_are_added_duplicated_ordered_renamed_and_removed_each_an_undo_step() -> None:
    doc = Doc(10, 10)
    bottom = doc.active_id
    _ = draw(doc, lambda: doc.rectangle(0, 0, 9, 9, 1, LAND))
    copy = doc.duplicate_layer(bottom, "copy")
    assert copy is not None
    assert [layer.name for layer in doc.layers] == ["Layer 1", "copy"]
    assert doc.active_id == copy.id
    own = doc.layer(bottom)
    assert own is not None
    assert copy.pixels is not own.pixels
    _ = draw(doc, lambda: doc.stamp(3, 3, 3, SEA))
    assert doc.get(3, 3) == SEA
    assert not (own.pixels == SEA).any()
    assert doc.move_layer(copy.id, 0)
    assert doc.layers[0].id == copy.id
    assert doc.get(3, 3) == LAND
    assert doc.rename_layer(copy.id, "bay")
    assert not doc.rename_layer(copy.id, "bay")
    assert doc.remove_layer(copy.id)
    assert len(doc.layers) == 1
    assert doc.undo()
    assert doc.layer(copy.id) is not None
    assert doc.layer(copy.id).name == "bay"  # pyright: ignore[reportOptionalMemberAccess]
    assert doc.undo()
    assert doc.layer(copy.id).name == "copy"  # pyright: ignore[reportOptionalMemberAccess]


def test_the_last_layer_is_taken_out_by_emptying_it() -> None:
    doc = Doc(10, 10)
    _ = draw(doc, lambda: doc.stamp(5, 5, 5, LAND))
    assert doc.remove_layer(doc.active_id)
    assert len(doc.layers) == 1
    assert doc.empty
    assert doc.undo()
    assert count(doc, LAND) > 0


def test_a_layer_merges_into_the_one_below_as_it_is_shown() -> None:
    doc = Doc(10, 6)
    _ = draw(doc, lambda: doc.rectangle(0, 0, 9, 5, 1, LAND))
    picture(doc, "pic", [[MOUNTAINS, EMPTY], [EMPTY, LAKE]], (8, 4, 4, 4))
    shown = doc.flatten()
    assert doc.merge_down(doc.active_id)
    assert len(doc.layers) == 1
    assert np.array_equal(doc.flatten(), shown)
    assert doc.set_visible(doc.active_id, visible=False)
    assert doc.add_layer("x") is not None
    assert not doc.merge_down(doc.active_id)
    assert not Doc(10, 10).merge_down(Doc(10, 10).active_id)


def test_only_what_a_picture_changes_is_added_and_a_picture_comes_on_its_own_layer() -> None:
    doc = Doc(10, 4)
    _ = draw(doc, lambda: doc.rectangle(0, 0, 4, 3, 1, LAND))
    after = doc.flatten()
    after[0, 1] = MOUNTAINS
    after[0, 9] = LAKE
    assert doc.add_layer("up") is not None
    assert doc.select(doc.layers[0].id)
    added = doc.add_difference("added", after)
    assert added is not None
    assert doc.layers[-1] is added  # on top, whichever layer was drawn on
    assert int((added.pixels != EMPTY).sum()) == 2
    assert np.array_equal(doc.flatten(), after)
    assert doc.add_difference("nothing", doc.flatten()) is None
    kinds = np.zeros((4, 10), dtype=np.uint8)
    kinds[0, 5] = LAND
    assert doc.add_kinds("ready", kinds) is not None
    assert doc.get(5, 0) == LAND
    assert doc.get(1, 0) == MOUNTAINS
    with pytest.raises(ValueError, match="size"):
        _ = doc.add_kinds("wrong", np.zeros((3, 3), dtype=np.uint8))


def test_the_layer_that_shows_a_pixel_can_be_picked() -> None:
    doc = Doc(10, 4)
    _ = draw(doc, lambda: doc.rectangle(0, 0, 3, 3, 1, LAND))
    low = doc.active
    assert doc.add_layer("up") is not None
    _ = draw(doc, lambda: doc.rectangle(2, 0, 5, 3, 1, MOUNTAINS))
    found = doc.layer_at(1, 1)
    assert found is not None
    assert found.id == low.id
    found = doc.layer_at(3, 1)
    assert found is not None
    assert found.id == doc.active_id
    assert doc.layer_at(9, 1) is None
    assert read_at(low, 20, 20) == EMPTY


def test_clearing_leaves_one_layer_and_the_layers_are_limited() -> None:
    doc = Doc(10, 4)
    _ = draw(doc, lambda: doc.stamp(2, 2, 3, LAND))
    assert doc.add_layer("two") is not None
    assert doc.clear("Layer 1")
    assert len(doc.layers) == 1
    assert doc.empty
    assert not doc.clear("Layer 1")
    assert doc.undo()
    assert len(doc.layers) == 2
    while len(doc.layers) < MAX_LAYERS:
        assert doc.add_layer(f"n{len(doc.layers)}") is not None
    assert doc.add_layer("one too many") is None


def test_a_drawing_is_made_of_the_layers_it_is_given() -> None:
    pixels = np.array([[LAND, EMPTY], [MOUNTAINS, SEA]], dtype=np.uint8)
    doc = Doc.of(4, 2, [LayerInit(pixels, 1, 0, 2, 2, "a")])
    assert doc.get(1, 0) == LAND
    assert doc.get(2, 0) == SEA
    assert doc.get(1, 1) == MOUNTAINS
    assert doc.take_dirty() is None
    with pytest.raises(ValueError, match="picture"):
        _ = Doc.of(4, 2, [LayerInit(np.zeros(3, dtype=np.uint8), 0, 0, 3, 1, "bad")])


# -- placing ------------------------------------------------------------------------------------


def test_a_placement_follows_the_pointer_and_is_put_back_when_cancelled() -> None:
    pixels = np.array([[1, 2], [3, 4]], dtype=np.uint8)
    doc = Doc.of(10, 4, [LayerInit(pixels, 0, 0, 2, 2, "pic")])
    layer_id = doc.active_id
    assert doc.begin_place(layer_id)
    assert doc.placing
    assert not doc.begin()  # nothing is drawn while a layer is held
    frame = doc.place(Rect(4, 1, 2, 2))
    assert frame == Rect(4, 1, 2, 2)
    assert doc.get(4, 1) == 1
    assert doc.get(0, 0) == SEA
    doc.cancel_place()
    assert not doc.placing
    assert doc.get(0, 0) == 1
    assert not doc.can_undo
    assert doc.begin_place(layer_id)
    _ = doc.place(Rect(0, 0, 2, 2))
    assert not doc.end_place()  # it is where it was: no step
    assert not doc.can_undo


def test_a_layer_with_nothing_on_it_cannot_be_held() -> None:
    doc = Doc(10, 4)
    assert not doc.begin_place(doc.active_id)
    assert not doc.set_rect(doc.active_id, Rect(1, 1, 3, 3))
    assert frame_of(doc.active) is None


def test_the_frame_is_what_is_on_the_layer_not_the_layer() -> None:
    doc = Doc(30, 20)
    _ = draw(doc, lambda: doc.rectangle(10, 6, 14, 8, 1, LAND))
    layer = doc.active
    assert content_box(layer) == Box(10, 6, 14, 8)
    assert frame_of(layer) == Rect(10, 6, 5, 3)
    assert original_frame(layer) == Rect(10, 6, 5, 3)
    assert doc.set_rect(layer.id, Rect(0, 0, 10, 6))
    held = doc.active
    assert held.width == 10
    assert frame_of(held) == Rect(0, 0, 10, 6)
    assert original_frame(held) == Rect(0, 0, 5, 3)  # its own size, one pixel to a pixel
    assert doc.get(9, 5) == LAND
    assert doc.get(10, 6) == SEA


def test_a_stretched_layer_keeps_a_frame_in_the_sheets_pixels() -> None:
    doc = Doc(20, 20)
    picture(
        doc, "pic", [[EMPTY, EMPTY, EMPTY], [EMPTY, 1, EMPTY], [EMPTY, EMPTY, EMPTY]], (3, 3, 9, 9)
    )
    assert frame_of(doc.active) == Rect(6, 6, 3, 3)
    assert doc.get(7, 7) == 1
    assert doc.get(5, 7) == SEA


def test_dragging_a_grip_keeps_the_opposite_edge_and_the_proportions_of_a_corner() -> None:
    start = Rect(10, 10, 20, 10)
    assert drag_rect(start, "move", 5, -3) == Rect(15, 7, 20, 10)
    assert drag_rect(start, "e", 10, 99) == Rect(10, 10, 30, 10)
    assert drag_rect(start, "w", -6, 0) == Rect(4, 10, 26, 10)
    assert drag_rect(start, "n", 0, -4) == Rect(10, 6, 20, 14)
    assert drag_rect(start, "se", 10, 0) == Rect(10, 10, 30, 15)  # the proportions stay
    assert drag_rect(start, "se", 10, 0, free=True) == Rect(10, 10, 30, 10)
    assert drag_rect(start, "nw", -10, -2) == Rect(0, 5, 30, 15)
    assert drag_rect(start, "e", -50, 0).width == 1  # never turned inside out


def test_a_picture_is_fitted_to_a_box_of_the_sheet() -> None:
    wide = fit_rect(Rect(0, 0, 40, 20), Box(10, 10, 29, 29))
    assert wide == Rect(10, 15, 20, 10)
    tall = fit_rect(Rect(0, 0, 10, 40), Box(0, 0, 19, 19))
    assert tall == Rect(7, 0, 5, 20)


def test_a_layer_is_not_taken_off_the_world_or_beyond_what_memory_allows() -> None:
    far = clamp_rect(1_000_000, -1_000_000, 10, 10)
    assert (far.left, far.top) == (60_000, -60_000)
    huge = clamp_rect(0, 0, 10_000, 10_000)
    assert huge.width * huge.height <= 16_000_000
    assert huge.width == huge.height
    nothing = Doc(5, 5)
    assert read_at(nothing.active, 0, 0) == EMPTY


def test_kinds_of_a_layer_are_the_sheets_kinds_and_never_empty_in_the_flat_picture() -> None:
    doc = Doc(6, 4)
    picture(doc, "a", [[EMPTY, LOWLANDS], [LAND, EMPTY]], (0, 0, 2, 2))
    flat: NDArray[np.uint8] = doc.flatten()
    assert int(flat.max()) < EMPTY
    assert doc.get(1, 0) == LOWLANDS
    assert doc.get(0, 0) == SEA
