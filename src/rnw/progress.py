"""Progress and cancellation of a long job, so an application never looks frozen.

The export is a set of named stages, some of them running beside each other. Each stage
announces itself here when it starts and ends; a listener (the application's window)
receives the stages that run now and the share of the work that is done, weighted by the
time each stage takes. Long loops call ``checkpoint`` so that a cancel is felt within a
second or two instead of at the end of a stage.

Nothing here reaches the generated files. One job runs at a time per process: the active
progress is a module-level value that stage threads read.
"""

from __future__ import annotations

import threading
import time
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from rnw.eta import Estimate
from rnw.timing import timed

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Iterable, Mapping


class Cancelled(Exception):  # noqa: N818 - a cancel is not an error, and "Cancelled" reads best
    """The job was cancelled; whatever it had written is removed."""


@dataclass(frozen=True, slots=True)
class StageInfo:
    """What the window shows for a stage and how much of the work it is."""

    label: str
    weight: int


# Weights approximate measured work in the 2026-11-17 epoch-64 reference; the
# bar moves by their share, whatever runs beside what.
STAGES: Final[dict[str, StageInfo]] = {
    "load map": StageInfo("Reading the world map", 2),
    "select canvas": StageInfo("Choosing the area to replace", 9),
    "vanilla reads": StageInfo("Reading the game's data", 2),
    "vanilla geometry": StageInfo("Measuring the game's locations", 2),
    "vanilla localization keys": StageInfo("Collecting the game's text keys", 9),
    "vanilla climate": StageInfo("Learning the game's climates", 10),
    "vanilla material levels": StageInfo("Learning the game's terrain materials", 7),
    "vanilla natives": StageInfo("Learning the game's native peoples", 6),
    "vanilla Americas": StageInfo("Reading the game's own Americas", 0),
    "generate world": StageInfo("Generating continents, seas and relief", 89),
    # Substages share their parent's weight and show what is actually running.
    "relief": StageInfo("Raising mountains and valleys", 0),
    "sea cells": StageInfo("Dividing the seas into zones", 0),
    "land cells": StageInfo("Dividing the land into locations", 0),
    "land character": StageInfo("Choosing climate, ground and wastelands", 14),
    "settle coasts": StageInfo("Giving every coast a port", 7),
    "water shapes": StageInfo("Shaping bays, straits and currents", 4),
    "identities": StageInfo("Naming locations, areas and regions", 8),
    "world checks": StageInfo("Checking the finished map", 2),
    "water textures": StageInfo("Painting water and coasts", 15),
    "biomes and rivers": StageInfo("Growing vegetation and rivers", 21),
    "slot tables": StageInfo("Preparing terrain materials", 1),
    "location rasters": StageInfo("Drawing the location map", 2),
    "png encoding": StageInfo("Compressing the maps", 2),
    "terrain decals": StageInfo("Sculpting the terrain", 56),
    "vegetation instances": StageInfo("Planting trees and grass", 22),
    "natives": StageInfo("Founding native societies", 37),
    "stories": StageInfo("Writing stories and formable countries", 1),
    "atlas": StageInfo("Drawing the generator's map of the world", 5),
    "texts": StageInfo("Writing names, setup and scripts", 12),
    "script remap": StageInfo("Fitting the game's scripts to the new map", 5),
    "spline network": StageInfo("Laying out the roads", 10),
    "selection cover": StageInfo("Hiding the new lands on the country selection screen", 10),
    "write files": StageInfo("Writing the mod's files", 6),
    # Parts of the stages above: they show in the list while they run and add no weight.
    "terrain": StageInfo("Building the terrain", 0),
    # Parts of installing, after the export (``rnw.app.service``).
    "candidates": StageInfo("Sketching continents", 0),
    "install": StageInfo("Installing the world into your profile", 0),
    "compare inputs": StageInfo("Comparing the game's files with the ones this world read", 0),
    "patch": StageInfo("Writing the marks into the world's files", 0),
    "waiting for the game": StageInfo(
        (
            "Waiting for the game to let go of the previous world: untick it in the game's "
            "playset and apply the playset, or close the game"
        ),
        0,
    ),
}
# Completed subpasses earn part of their parent's weight; the remainder includes land
# construction, calibration and final geography checks. Concurrent passes count once.
WORLD_PART_SECONDS: Final[dict[str, int]] = {"relief": 20, "sea cells": 10, "land cells": 40}
WORLD_SECONDS: Final[int] = 90
TOTAL_WEIGHT: Final[int] = sum(info.weight for info in STAGES.values())


@dataclass(frozen=True, slots=True)
class Update:
    """One change of the job: the stage that moved, what runs now and how far along it is.

    ``running`` holds the names of the running stages; the window writes them in its language
    (``rnw.gui.text``), ``label`` is the English of the stage that moved, for the log. A stage the
    job does not run is told once as finished and ``skipped``.
    """

    stage: str
    label: str
    finished: bool
    fraction: float
    running: tuple[str, ...]
    skipped: bool = False


class Progress:
    """Receives the stages of one job, tells a listener, and carries the cancel flag."""

    def __init__(self, listener: Callable[[Update], None] | None = None) -> None:
        self._listener: Callable[[Update], None] | None = listener
        self._lock: threading.Lock = threading.Lock()
        self._running: list[str] = []
        self._done: set[str] = set()
        self._stage_started: dict[str, float] = {}
        self._estimate: Estimate = self._new_estimate()
        self._cancelled: threading.Event = threading.Event()

    @property
    def cancelled(self) -> bool:
        """Whether a cancel was asked for."""
        return self._cancelled.is_set()

    @property
    def fraction(self) -> float:
        """The share of the weighted work that is finished."""
        with self._lock:
            return self._share()

    def cancel(self) -> None:
        """Ask the job to stop at its next checkpoint."""
        self._cancelled.set()

    def reset_stages(self) -> None:
        with self._lock:
            self._running.clear()
            self._done.clear()
            self._stage_started.clear()
            self._estimate = self._new_estimate()

    @staticmethod
    def _new_estimate() -> Estimate:
        return Estimate(time.monotonic())

    def configure_eta(self, learned: Mapping[str, float], *, install: bool) -> None:
        """Use local measurements of comparable generations for this job."""
        with self._lock:
            self._estimate.configure(learned, install=install)

    def skip(self, names: Iterable[str]) -> None:
        """Stages this job will not run: they count as done and take no time, and the listener
        hears of each as finished, so that a window does not wait for them."""
        found = tuple(names)
        with self._lock:
            fresh = [name for name in dict.fromkeys(found) if name not in self._done]
            self._done.update(found)
            self._estimate.skip(found)
            updates = [
                Update(
                    stage=name,
                    label=STAGES[name].label if name in STAGES else name,
                    finished=True,
                    fraction=self._share(),
                    running=tuple(self._running),
                    skipped=True,
                )
                for name in fresh
            ]
        if self._listener is not None:
            for update in updates:
                self._listener(update)

    def mark_ready(self, name: str) -> None:
        """Timestamp a dependency milestone without presenting an extra UI stage."""
        with self._lock:
            now = time.monotonic()
            self._estimate.begin(name, now)
            self._estimate.finish(name, now, completed=True)

    def stage_costs(self) -> dict[str, float]:
        """Completed critical-path costs, for learning only after a successful job."""
        with self._lock:
            return dict(self._estimate.costs)

    def estimated_remaining(self, *, now: float | None = None) -> float:
        """Seconds to the predicted completion deadline; polling counts down smoothly."""
        current = time.monotonic() if now is None else now
        with self._lock:
            return self._estimate.remaining(current)

    def checkpoint(self) -> None:
        """Raise ``Cancelled`` if a cancel was asked for."""
        if self._cancelled.is_set():
            raise Cancelled

    def begin(self, name: str) -> None:
        """A stage starts."""
        self.checkpoint()
        self._move(name, finished=False)

    def finish(self, name: str, *, completed: bool = True) -> None:
        """A stage ends; one that ended by an error or a cancel leaves the running list only."""
        self._move(name, finished=True, completed=completed)

    def _share(self) -> float:
        done = float(sum(STAGES[name].weight for name in self._done if name in STAGES))
        if "generate world" in self._running and "generate world" not in self._done:
            parts = sum(
                seconds for name, seconds in WORLD_PART_SECONDS.items() if name in self._done
            )
            done += STAGES["generate world"].weight * parts / WORLD_SECONDS
        return min(1.0, done / TOTAL_WEIGHT)

    def _move(self, name: str, *, finished: bool, completed: bool = True) -> None:
        now = time.monotonic()
        with self._lock:
            if finished:
                if name in self._running:
                    self._running.remove(name)
                _ = self._stage_started.pop(name, None)
                if completed:
                    self._done.add(name)
                self._estimate.finish(name, now, completed=completed)
            else:
                self._running.append(name)
                self._stage_started[name] = now
                self._estimate.begin(name, now)
            update = Update(
                stage=name,
                label=STAGES[name].label if name in STAGES else name,
                finished=finished,
                fraction=self._share(),
                running=tuple(self._running),
            )
        if self._listener is not None:
            self._listener(update)


_active: Progress | None = None
_quiet_stages: Final[ContextVar[bool]] = ContextVar("quiet_stages", default=False)


@contextmanager
def active(progress: Progress | None) -> Generator[None]:
    """Make ``progress`` the job that stages and checkpoints report to."""
    global _active  # noqa: PLW0603 - one job at a time per process, read by stage threads
    previous, _active = _active, progress
    try:
        yield
    finally:
        _active = previous


def skip_stages(*names: str) -> None:
    """Tell the active job that these stages will not run; nothing when there is none."""
    progress = _active
    if progress is not None:
        progress.skip(names)


def mark_ready(name: str) -> None:
    """Publish a dependency milestone to the active ETA model, if any."""
    progress = _active
    if progress is not None:
        progress.mark_ready(name)


def checkpoint() -> None:
    """Raise ``Cancelled`` if the active job was cancelled; do nothing when there is none."""
    progress = _active
    if progress is not None:
        progress.checkpoint()


@contextmanager
def quiet_stages() -> Generator[None]:
    """Keep timing and cancellation for a worker whose parent already shows its work."""
    token = _quiet_stages.set(True)
    try:
        yield
    finally:
        _quiet_stages.reset(token)


def run_stage[T](name: str, work: Callable[[], T]) -> T:
    """Run ``work`` as the stage ``name``: announced, timed and cancellable at its start."""
    with running(name):
        return timed(name, work)


@contextmanager
def running(name: str) -> Generator[None]:
    """Announce the stage ``name`` for the length of a ``with`` block."""
    progress = _active
    if progress is None or _quiet_stages.get():
        checkpoint()
        yield
        return
    progress.begin(name)
    try:
        yield
    except BaseException:
        progress.finish(name, completed=False)
        raise
    progress.finish(name)
