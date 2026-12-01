"""Campaign start scenarios and optional base-mod compatibility layers (viewer safe).

This module holds pure scenario metadata and identifiers only, so the world viewer and library
can read scenario settings and years without depending on game files (ADR 0010, H).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

VANILLA_CODE: Final[int] = 0
DAWN_OF_DISCOVERY_CODE: Final[int] = 1
VANILLA_KEY: Final[str] = "vanilla"
DAWN_OF_DISCOVERY_KEY: Final[str] = "1444"
DAWN_OF_DISCOVERY_WORKSHOP_ID: Final[str] = "3620871699"
DAWN_OF_DISCOVERY_TITLE: Final[str] = "1444 - The Dawn of Discovery"
DEFAULT_START_YEAR: Final[int] = 1337
HISTORY_SPAN_YEARS: Final[int] = 300


@dataclass(frozen=True, slots=True)
class ScenarioSpec:
    """Static definition of one campaign start scenario."""

    code: int
    key: str
    start_year: int
    title: str
    workshop_id: str | None = None
    america_only: bool = False


SCENARIOS: Final[tuple[ScenarioSpec, ...]] = (
    ScenarioSpec(
        code=VANILLA_CODE,
        key=VANILLA_KEY,
        start_year=DEFAULT_START_YEAR,
        title="1337",
        workshop_id=None,
        america_only=False,
    ),
    ScenarioSpec(
        code=DAWN_OF_DISCOVERY_CODE,
        key=DAWN_OF_DISCOVERY_KEY,
        start_year=1444,
        title=DAWN_OF_DISCOVERY_TITLE,
        workshop_id=DAWN_OF_DISCOVERY_WORKSHOP_ID,
        america_only=True,
    ),
)
BY_CODE: Final[dict[int, ScenarioSpec]] = {spec.code: spec for spec in SCENARIOS}
BY_KEY: Final[dict[str, ScenarioSpec]] = {spec.key: spec for spec in SCENARIOS}


def spec_of(scenario: int | str) -> ScenarioSpec:
    """Resolve scenario code or key; raises ``ValueError`` if unknown."""
    if isinstance(scenario, int) and not isinstance(scenario, bool):
        if scenario in BY_CODE:
            return BY_CODE[scenario]
    elif isinstance(scenario, str) and scenario in BY_KEY:
        return BY_KEY[scenario]
    message = f"Unknown scenario: {scenario!r}"
    raise ValueError(message)


def start_year_of(scenario: int | str = VANILLA_CODE) -> int:
    """Campaign start year for ``scenario`` (1337 for vanilla, 1444 for Dawn of Discovery)."""
    return spec_of(scenario).start_year


def history_bounds(end_year: int = DEFAULT_START_YEAR) -> tuple[int, int]:
    """Return ``(start_year, end_year)`` preserving the 300-year pre-campaign window."""
    return end_year - HISTORY_SPAN_YEARS, end_year
