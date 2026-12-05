"""How far one land's construction has come, for the sketches that show it.

A sketch of a world with several continents builds each continent's coasts one after the other
and shows a bar. The bar is only as honest as the work that tells it: a bar that moves when a
continent is finished is three steps for three continents, and the first of them takes most of
the time. The stages of a land's construction therefore tell how far they are here, as a share
of the land (0 to 1), and whoever watches (``reporting``) turns that into the share of its own
work.

A stage that has parts opens a ``span`` of its share: what its parts report, as 0 to 1 of their
own, is placed inside the span. Nothing reports when nobody watches (a world's own export), and
nothing here reaches a generated file.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Callable, Generator

# Where a land's own stages end, as a share of the land (``rnw.newworld.finished_land``): the
# first land (the relief and coasts, or the fantasy mask), the bridges and straits to the
# retained land, the weld to it and the narrowing, and the classification that ends it.
FIRST_LAND: Final[float] = 0.70
APPROACHES: Final[float] = 0.80
WELDED: Final[float] = 0.85

type Report = Callable[[float], None]

# Per thread: a sketch's thread listens to its own land, and a context is not shared with another.
_listener: ContextVar[Report | None] = ContextVar("rnw_land_progress", default=None)


@contextmanager
def reporting(listener: Report | None) -> Generator[None]:
    """Within it, the land built by this thread tells ``listener`` how far it is (0 to 1)."""
    token = _listener.set(listener)
    try:
        yield
    finally:
        _listener.reset(token)


def report(share: float) -> None:
    """The land has come ``share`` (0 to 1) of the way, within the span it is in."""
    listener = _listener.get()
    if listener is not None:
        listener(min(1.0, max(0.0, share)))


@contextmanager
def span(start: float, end: float) -> Generator[None]:
    """Within it, what is reported (0 to 1) lies between ``start`` and ``end`` of the span
    outside, and the end is reported when the block ends without an error."""
    outer = _listener.get()
    if outer is None:
        yield
        return

    def inside(share: float) -> None:
        outer(start + (end - start) * share)

    token = _listener.set(inside)
    try:
        yield
    finally:
        _listener.reset(token)
    outer(end)
