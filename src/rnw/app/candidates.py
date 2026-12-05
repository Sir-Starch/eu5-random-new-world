"""Sketches of continents to choose from before a world is made (ADR 0010, F, G4).

A world takes a few minutes; the land alone, the same land model run on the same canvas with
the same seed, takes seconds. So the generator can roll several seeds, draw each one's land
and sea as a small picture, and let the player pick the continent they like and only then make the
world. The sketch is the land stage of the world and nothing else: no cells, relief, biomes or
peoples, and the coast of the finished world can move by the few pixels its cells' borders wobble.

The sketches are made beside each other, as many at once as the cores and the free memory allow;
each is the same whatever runs beside it. With a cache folder each sketch's land stage is kept
there (``rnw.landcache``), and the world made from a sketch starts from it.

This reads the installed game (the map and the canvas), so it is game-side.
"""

# NumPy stubs type array shapes and arithmetic as Any.
# pyright: reportAny=false

from __future__ import annotations

import secrets
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager
from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

import numpy as np

from rnw import fantasy_land, fantasy_shape, landcache, landprogress, tagfont
from rnw.eu5_map import load_map
from rnw.eu5_nw_export import composition_inputs, regional_coasts, regional_land_inputs
from rnw.messages import say
from rnw.model import CellClass
from rnw.newworld import land_stage
from rnw.parallel import worker_count
from rnw.progress import checkpoint, run_stage, running
from rnw.settings import AMERICA, drawn_ids

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Mapping
    from pathlib import Path

    from numpy.typing import NDArray

    from rnw.continent_domains import Domain
    from rnw.eu5_canvas import Canvas
    from rnw.eu5_map import Eu5Map
    from rnw.landmask import LandMask
    from rnw.newworld import FinishedLand
    from rnw.settings import NewWorldSettings, Settings

STEP: Final[int] = 8
# A world of several continents is sketched in the colours of a world's picture
# (``rnw.eu5_nw_export``): what it keeps from the game darker than what it generates.
KEPT_SEA: Final[tuple[int, int, int]] = (25, 45, 90)
KEPT_LAND: Final[tuple[int, int, int]] = (70, 110, 60)
GENERATED_SEA: Final[tuple[int, int, int]] = (40, 75, 160)
GENERATED_LAKE: Final[tuple[int, int, int]] = (90, 150, 220)
GENERATED_LAND: Final[tuple[int, int, int]] = (96, 160, 72)
# Peak working memory of one composed sketch per pixel of the whole map, with headroom: the plan
# of every continent's domain and their finished coasts. Measured 2026-11-21 on EU5 1.4.9 with
# America, Africa and Oceania: six seeds beside each other peaked at 14.7 GiB with the map, about
# 2.1 GiB (16 bytes a map pixel) each.
COMPOSED_BYTES_PER_PIXEL: Final[int] = 24
SEA: Final[tuple[int, int, int]] = (30, 58, 110)
LAKE: Final[tuple[int, int, int]] = (70, 120, 190)
LAND: Final[tuple[int, int, int]] = (110, 160, 80)
OUTSIDE: Final[tuple[int, int, int]] = (14, 20, 30)
LABEL: Final[tuple[int, int, int]] = (250, 250, 250)
MAX_COUNT: Final[int] = 12
# Peak working memory of one land stage per canvas pixel, with headroom (measured 2026-11-07
# on the continents canvas of EU5 1.4.7).
STAGE_BYTES_PER_PIXEL: Final[int] = 40


class CandidateError(ValueError):
    pass


def check_count(count: int) -> None:
    if not 1 <= count <= MAX_COUNT:
        message = say("candidates.count", count=MAX_COUNT)
        raise CandidateError(message)


@dataclass(frozen=True, slots=True, eq=False)
class Candidate:
    """One rolled continent: its seed, its picture and how much of the area is land."""

    seed: int
    picture: NDArray[np.uint8]
    land_permille: int
    # The whole map with the generated continents on it (a world of several continents); the
    # picture is then the map, not the area the land editor draws on.
    composed: bool = False


@dataclass(frozen=True, slots=True, eq=False)
class Moved:
    """How far one sketch is: ``share`` of its work (0 to 1) and, for a world of several
    continents, the map with the continents finished so far on it (None: nothing to show yet)."""

    index: int
    seed: int
    share: float
    picture: NDArray[np.uint8] | None = None


# What the work tells its watcher: a sketch moved, and a sketch is ready (in the order they
# finish, which is the order of the seeds when the machine can make one fantasy land at a time).
type Watch = Callable[[Moved], None]
type Ready = Callable[[Candidate], None]
# What the parts of a composed sketch cost, in seconds measured on the 1337 map at eight threads
# (the plan of the whole map, a continent's coasts by its key, and a continent that is a fantasy
# land whichever it is): the bar of a sketch moves by their shares, so that what takes longest
# moves it most and the bar says how much of the time is left.
PLAN_SECONDS: Final[float] = 9.0
LAND_SECONDS: Final[Mapping[str, float]] = MappingProxyType(
    {"america": 10.0, "africa": 8.0, "oceania": 5.0}
)
OTHER_LAND_SECONDS: Final[float] = 8.0
FANTASY_SECONDS: Final[float] = 16.0


def roll(count: int) -> list[int]:
    """``count`` fresh seeds, from the system's secure source."""
    check_count(count)
    return [secrets.randbits(64) for _ in range(count)]


def sketch(  # noqa: PLR0913 - the sketches' inputs and the two ways to hear of them
    game_dir: Path,
    settings: Settings,
    seeds: list[int],
    *,
    cache: Path | None = None,
    drawings: Mapping[str, LandMask] | None = None,
    ready: Ready | None = None,
    watch: Watch | None = None,
) -> list[Candidate]:
    """The land of each seed on the canvas of ``settings``, drawn at an eighth of the map.

    Needs the game's map; a cancel is felt within a stage of the land model. With ``cache``
    (the land cache of ``rnw.app.service``) each sketch's land stage is kept for its world.
    A world of several continents is sketched whole (``sketch_composed``); ``drawings`` are then
    the images the continents' lands are drawn from, by the continent's key, when there are any.
    ``ready`` hears each sketch as it is finished and ``watch`` how far each one is; the list
    returned is in the order of the seeds.
    """
    check_count(len(seeds))
    if settings.continents.regions:
        return sketch_composed(
            game_dir, settings, seeds, drawings=drawings, ready=ready, watch=watch
        )
    if settings.mask.id:
        message = say("candidates.drawn")
        raise CandidateError(message)
    if settings.new_world.keep_geography:
        message = say("candidates.real")
        raise CandidateError(message)
    if not settings.continents.america:
        message = "Land sketches require a generated America"
        raise CandidateError(message)
    shape = settings.new_world
    canvas = _canvas(game_dir, settings, cache)
    domain, footprint = canvas.mask, canvas.template
    del canvas
    # Only Omerika reads the Americas' template; the other world types do not hash it.
    template = footprint if shape.template_permille else None
    with running("candidates"):
        digest = None if cache is None else landcache.domain_digest(domain, template)

        def one(index: int, seed: int) -> Candidate:
            checkpoint()
            # The relief is let go at once: a sketch keeps only its masks. A fantasy shape is a
            # draft (``fantasy_shape.drafting``), so that land is not the world's to keep.
            with (
                _watched(index, seed, watch) as tell,
                fantasy_shape.drafting(),
                tell.land(0.0, 1.0),
            ):
                land, ocean, lakes = land_stage(domain.copy(), seed, shape, template)[:3]
            fantasy = shape.fantasy_permille or shape.fantasy_whole
            if cache is not None and digest is not None and not fantasy:
                key = landcache.stage_key(digest, seed, shape)
                landcache.keep_stage(cache, key, (land, ocean, lakes))
            return _draw(seed, domain, land, lakes)

        workers = worker_count(len(seeds), bytes_each=STAGE_BYTES_PER_PIXEL * domain.size)
        found = _run(seeds, workers, one, ready)
    if cache is not None:
        landcache.prune(cache)
    return found


def sketch_composed(  # noqa: PLR0913 - as ``sketch``
    game_dir: Path,
    settings: Settings,
    seeds: list[int],
    *,
    drawings: Mapping[str, LandMask] | None = None,
    ready: Ready | None = None,
    watch: Watch | None = None,
) -> list[Candidate]:
    """The whole map for each seed with the continents of ``settings`` generated on it, at an
    eighth of its size in the colours of a world's picture. ``ready`` and ``watch`` are told as
    in ``sketch``; a continent is on its map as soon as its coasts are finished.

    Each continent's area is planned for the seed and its coasts are finished exactly as its
    world makes them (``rnw.eu5_nw_export.regional_coasts``), so the sketch shows the world the
    seed makes but for the few pixels the cells' borders move the coasts. The lands the world
    keeps from the game are drawn darker. A continent drawn in an image (``drawings``, by the
    continent's key) is laid on its area as the world lays it.
    """
    check_count(len(seeds))
    drawings = dict(drawings or {})
    if any(
        key not in drawings or drawings[key].id != wanted
        for key, wanted in drawn_ids(settings).items()
        if key != AMERICA or settings.continents.america
    ):
        message = say("candidates.drawn")
        raise CandidateError(message)
    game_map = run_stage("load map", lambda: load_map(game_dir))
    composition = composition_inputs(game_dir, settings)
    base = _kept_world(game_map)
    with running("candidates"):

        def one(index: int, seed: int) -> Candidate:
            with _watched(index, seed, watch) as tell, fantasy_shape.drafting():
                return _composed_one(seed, tell)

        def _composed_one(seed: int, tell: _Tell) -> Candidate:
            checkpoint()
            picture = base.copy()
            land_pixels = area_pixels = 0
            costs = _costs(composition.geography)
            total = PLAN_SECONDS + sum(costs.values())
            start = PLAN_SECONDS / total
            with tell.land(0.0, start):
                domains = composition.plan(game_map, seed)
            tell.reached(start)
            for domain in domains:
                share = costs[domain.continent.key] / total
                checkpoint()
                inputs = regional_land_inputs(
                    game_map,
                    domain,
                    composition.geography,
                    seed=seed,
                    algorithm=settings.algorithm,
                    drawings=drawings,
                )
                with tell.land(start, start + share):
                    coasts = regional_coasts(domain, inputs)
                _paint(picture, domain, coasts)
                land_pixels += int(np.count_nonzero(coasts.land))
                area_pixels += int(np.count_nonzero(coasts.domain))
                start += share
                tell.done(start, picture)
            return Candidate(
                seed, picture, land_pixels * 1000 // max(1, area_pixels), composed=True
            )

        # Each seed plans the whole map (several of its layers at once) besides its continents.
        workers = worker_count(
            len(seeds), bytes_each=COMPOSED_BYTES_PER_PIXEL * game_map.labels.size
        )
        return _run(seeds, workers, one, ready)


def _run(
    seeds: list[int],
    workers: int,
    one: Callable[[int, int], Candidate],
    ready: Ready | None,
) -> list[Candidate]:
    """``one`` for each seed (its number and the seed), ``workers`` at a time; ``ready`` hears
    each sketch as it finishes. The sketches are returned in the order of the seeds. A sketch that
    fails or is cancelled stops the rest."""
    found: dict[int, Candidate] = {}
    if workers == 1:
        for index, seed in enumerate(seeds):
            found[index] = one(index, seed)
            if ready is not None:
                ready(found[index])
    else:
        pool = ThreadPoolExecutor(max_workers=workers)
        try:
            jobs = {pool.submit(one, index, seed): index for index, seed in enumerate(seeds)}
            for job in as_completed(jobs):
                found[jobs[job]] = job.result()
                if ready is not None:
                    ready(found[jobs[job]])
        finally:
            pool.shutdown(wait=True, cancel_futures=True)
    return [found[index] for index in range(len(seeds))]


class _Tell:
    """What one sketch tells its watcher, from its own thread."""

    def __init__(self, index: int, seed: int, watch: Watch | None) -> None:
        self._index: int = index
        self._seed: int = seed
        self._watch: Watch | None = watch
        self._share: float = 0.0
        self._start: float = 0.0
        self._end: float = 1.0

    def _tell(self, share: float, picture: NDArray[np.uint8] | None) -> None:
        # A mask that starts again (a draw that did not fit) never takes the bar back.
        if self._watch is not None and (picture is not None or share > self._share):
            self._share = max(self._share, share)
            self._watch(Moved(self._index, self._seed, self._share, picture))

    @contextmanager
    def land(self, start: float, end: float) -> Generator[None]:
        """Within it, the land built by this thread is the part of the sketch between ``start`` and
        ``end`` (0 to 1): how far its stages are (``rnw.landprogress``) and, for a fantasy land,
        how far its mask is, move the bar between them."""
        self._start, self._end = start, end
        mask = fantasy_shape.progress.set(landprogress.report)
        try:
            with landprogress.reporting(self._land):
                yield
        finally:
            fantasy_shape.progress.reset(mask)

    def _land(self, share: float) -> None:
        self._tell(self._start + (self._end - self._start) * share, None)

    def reached(self, share: float) -> None:
        """The sketch is ``share`` (0 to 1) done."""
        self._tell(share, None)

    def done(self, share: float, picture: NDArray[np.uint8]) -> None:
        """The sketch is ``share`` (0 to 1) done and ``picture`` is the map so far."""
        self._tell(share, picture.copy())


@contextmanager
def _watched(index: int, seed: int, watch: Watch | None) -> Generator[_Tell]:
    """Within it, this thread's fantasy masks are made in the turn of sketch ``index`` and report
    to the sketch's watcher."""
    tell = _Tell(index, seed, watch)
    turn = fantasy_land.turn.set(index)
    progress = fantasy_shape.progress.set(None)
    try:
        yield tell
    finally:
        fantasy_shape.progress.reset(progress)
        fantasy_land.turn.reset(turn)


def _costs(geography: Mapping[str, NewWorldSettings]) -> dict[str, float]:
    """The seconds each continent's land takes a sketch (``LAND_SECONDS``, or ``FANTASY_SECONDS``
    when it is a fantasy land), by its key."""
    return {
        key: FANTASY_SECONDS
        if settings.fantasy_whole
        else LAND_SECONDS.get(key, OTHER_LAND_SECONDS)
        for key, settings in geography.items()
    }


def _kept_world(game_map: Eu5Map) -> NDArray[np.uint8]:
    """The installed map at ``STEP``, its sea and lakes and its land in the darker colours of a
    world's picture for what the world keeps."""
    water = np.array(
        [kind in {CellClass.SEA, CellClass.LAKE} for kind in game_map.classes], dtype=bool
    )
    small = water[game_map.labels[::STEP, ::STEP]]
    return np.where(small[..., np.newaxis], KEPT_SEA, KEPT_LAND).astype(np.uint8)


def _paint(picture: NDArray[np.uint8], domain: Domain, coasts: FinishedLand) -> None:
    """Draw a continent's finished coasts on the map ``picture`` (at ``STEP``) where its domain
    replaces the game's map; the island groups' holes keep the map."""
    first_row, first_column, width = domain.first_row, domain.first_column, domain.map_width
    # The first local row and column on the map's grid of ``STEP``.
    row0, column0 = -first_row % STEP, -first_column % STEP
    inside = coasts.domain[row0::STEP, column0::STEP]
    colours = np.empty((*inside.shape, 3), dtype=np.uint8)
    colours[:] = GENERATED_SEA
    colours[coasts.lakes[row0::STEP, column0::STEP]] = GENERATED_LAKE
    colours[coasts.land[row0::STEP, column0::STEP]] = GENERATED_LAND
    local_rows, local_columns = np.nonzero(inside)
    target_rows = (first_row + row0) // STEP + local_rows
    target_columns = ((first_column + column0 + local_columns * STEP) % width) // STEP
    picture[target_rows, target_columns] = colours[local_rows, local_columns]


def _canvas(game_dir: Path, settings: Settings, cache: Path | None) -> Canvas:
    """The canvas of ``settings`` on the installed map; the map is let go on return."""
    game_map = run_stage("load map", lambda: load_map(game_dir))
    shape = settings.new_world
    return run_stage(
        "select canvas",
        lambda: landcache.get_canvas(
            cache,
            game_map,
            shape.ocean_band_px,
            expanded=bool(shape.expand_oceans or shape.landform),
            algorithm=settings.algorithm,
        ),
    )


def _draw(
    seed: int, domain: NDArray[np.bool_], land: NDArray[np.bool_], lakes: NDArray[np.bool_]
) -> Candidate:
    inside, solid, water = domain[::STEP, ::STEP], land[::STEP, ::STEP], lakes[::STEP, ::STEP]
    picture = np.empty((*inside.shape, 3), dtype=np.uint8)
    picture[:] = OUTSIDE
    picture[inside] = SEA
    picture[water] = LAKE
    picture[solid] = LAND
    share = int(np.count_nonzero(land & domain)) * 1000 // max(1, int(np.count_nonzero(domain)))
    return Candidate(seed, picture, share)


def contact_sheet(found: list[Candidate], columns: int = 3) -> NDArray[np.uint8]:
    """The candidates side by side, each marked with its number (from 1) in the corner."""
    if not found or columns < 1:
        message = "There is nothing to put on a sheet"
        raise CandidateError(message)
    height, width, _ = found[0].picture.shape
    gap = 6
    rows = -(-len(found) // columns)
    sheet = np.zeros(
        (rows * (height + gap) + gap, columns * (width + gap) + gap, 3), dtype=np.uint8
    )
    for number, item in enumerate(found, start=1):
        row, column = divmod(number - 1, columns)
        top, left = gap + row * (height + gap), gap + column * (width + gap)
        tile = item.picture.copy()
        _number(tile, number)
        sheet[top : top + height, left : left + width] = tile
    return sheet


def _number(tile: NDArray[np.uint8], number: int) -> None:
    """Stamp ``number`` large in the top-left corner of a tile, in the sheet's label colour."""
    ink = tagfont.text_mask(str(number))
    height, width = tile.shape[:2]
    scale = max(1, min(6, (height - 16) // ink.shape[0], (width - 16) // ink.shape[1]))
    big = np.repeat(np.repeat(ink, scale, axis=0), scale, axis=1)
    rows, columns = min(big.shape[0], height - 8), min(big.shape[1], width - 8)
    if min(rows, columns) <= 0:
        return
    big = big[:rows, :columns]
    tile[8 : 8 + rows, 8 : 8 + columns][big] = LABEL
