"""The classic window's land kinds: what the editor shows for each and the dab it paints with."""

# NumPy stubs type array arithmetic and indexing as Any.
# pyright: reportAny=false

from __future__ import annotations

from rnw.gui.land_sheet import KINDS, SEA, SHOWN, disc
from rnw.landmask import KIND_COLORS


def test_the_editor_shows_what_the_generator_reads() -> None:
    assert len(SHOWN) == KINDS == len(KIND_COLORS)
    assert SHOWN[SEA][3] == 0  # the sea lets the area under it show
    assert all(SHOWN[kind][3] > 200 for kind in range(1, KINDS))


def test_a_dab_is_a_disc_of_the_size_it_is_given() -> None:
    assert disc(1).tolist() == [[True]]
    assert disc(7).shape == (7, 7)
    assert disc(7)[3, 0]
    assert not disc(7)[0, 0]
