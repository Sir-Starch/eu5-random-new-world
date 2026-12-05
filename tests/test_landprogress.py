from __future__ import annotations

import itertools

import numpy as np
import pytest

from rnw import landprogress
from rnw.newworld import land_stage
from tests.test_newworld import SMALL


def test_a_span_places_what_its_parts_report_between_its_ends() -> None:
    heard: list[float] = []
    with landprogress.reporting(heard.append), landprogress.span(0.2, 0.6):
        landprogress.report(0.5)
        with landprogress.span(0.0, 0.5):
            landprogress.report(0.5)
    # A part's share inside a span, and the span's own end once it is over.
    assert heard == pytest.approx([0.4, 0.3, 0.4, 0.6])


def test_nothing_is_told_when_nobody_listens() -> None:
    landprogress.report(0.5)
    with landprogress.span(0.0, 1.0):
        landprogress.report(1.0)
    heard: list[float] = []
    with landprogress.reporting(heard.append):
        pass
    landprogress.report(0.5)
    assert heard == []


def test_a_share_outside_zero_to_one_is_held_to_it() -> None:
    heard: list[float] = []
    with landprogress.reporting(heard.append):
        landprogress.report(-1.0)
        landprogress.report(2.0)
    assert heard == [0.0, 1.0]


def test_a_land_stage_tells_a_growing_share_that_ends_at_one() -> None:
    """The relief, the coasts and the shaping tell how far a land is, so a bar can follow it."""
    domain = np.ones((120, 200), dtype=np.bool_)
    heard: list[float] = []
    with landprogress.reporting(heard.append):
        _ = land_stage(domain, 5, SMALL)
    assert heard[-1] == 1.0
    assert len(heard) >= 6
    assert all(0.0 <= share <= 1.0 for share in heard)
    assert all(a <= b for a, b in itertools.pairwise(heard))
