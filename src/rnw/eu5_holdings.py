"""A generated state starts with a fortified seat and villages that fit its land (epoch 65).

The owner's sitting of 2026-11-20 found the generated states of an Africa world without a
building ([V-GAME] EU5 1.4.9; [V-LOCAL] world ``kqagfx4u4d``: 191 market villages for 592
states, nothing else). Vanilla's 1337 start is sparse too, but its buildings show what a state of
the period holds [V-LOCAL, EU5 1.4.9 / build 26655995, ``07_cities_and_buildings.txt``]: the
stockade is its commonest building (557, in all location ranks, 229 at a capital), and the
villages, the peasants' rural buildings, are what its American states hold (119 market villages,
93 at a capital). The owner asked for at least a couple of fitting buildings in every state.

Every generated state therefore takes:

* **A fortified seat**: the installation's commonest start fortification (the defence building
  of one level that no advance unlocks and no condition limits, most often written by vanilla:
  the stockade) at its capital, unless the capital is a town whose setup already builds it.
* **Villages**: one per five of its locations, at least one and at most three, on its rural
  locations, the capital first and then the most populous. Each takes the village whose
  ``location_potential`` holds there and names the most specific thing the location is: its
  raw material (a farming village on wheat or maize, a forest village on wild game), then its
  vegetation, topography or climate, then its coast or river (a fishing village); the market
  village, which asks nothing, only where nothing else fits. A location already holding the
  planned market village keeps it and counts as one of the state's villages.

No building is placed whose installed conditions the generator cannot decide: a village needs no
country condition and no advance, a coast or river it cannot see is not assumed, and a rank the
building does not allow is never used.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from rnw.eu5_laws import named_blocks
from rnw.pdx import Block, Entry, parse

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence

    from rnw.eu5_start import Country

# A location's rank in the setup and the building flag that allows it.
RURAL: Final[str] = ""
RANK_FLAGS: Final[dict[str, str]] = {
    RURAL: "rural_settlement",
    "town": "town",
    "city": "city",
    "megalopolis": "megalopolis",
}
DEFENCE: Final[str] = "defense_category"
LOCATIONS_PER_VILLAGE: Final[int] = 5
MOST_VILLAGES: Final[int] = 3
# How specific a true condition of a village's ``location_potential`` is.
SPECIFIC: Final[dict[str, int]] = {
    "raw_material": 3,
    "vegetation": 2,
    "topography": 2,
    "climate": 2,
    "is_coastal": 1,
    "has_river": 1,
}
# Conditions that make a building a vanilla tag's, a faith's or an estate's own.
LIMITS: Final[tuple[str, ...]] = ("country_potential", "allow", "remove_if", "obsolete")
FLAGS: Final[tuple[str, ...]] = ("is_special", "is_foreign")
HEADER: Final[str] = "\n\t# RNW established states\n"


class HoldingsError(ValueError):
    """The installation lacks the buildings the holdings read, or a plan breaks their rules."""


@dataclass(frozen=True, slots=True)
class Building:
    name: str
    ranks: frozenset[str]
    potential: Block | None
    started: int


@dataclass(frozen=True, slots=True, eq=False)
class BuildingBook:
    """The villages and the fortification a generated state may start with."""

    villages: tuple[Building, ...]
    fort: Building
    # Town setup -> the buildings it gives a town or city.
    setups: Mapping[str, frozenset[str]]


@dataclass(frozen=True, slots=True)
class Spot:
    """What a location's conditions can ask of it, as the world writes it."""

    rank: str
    setup: str
    raw_material: str
    vegetation: str
    topography: str
    climate: str
    coastal: bool
    river: bool


@dataclass(frozen=True, slots=True)
class Holding:
    building: str
    tag: str
    location: str


def _word(block: Block, key: str) -> str:
    entry = block.first(key)
    return str(entry.value) if entry is not None and isinstance(entry.value, str) else ""


def read_buildings(
    *,
    building_texts: Sequence[str],
    advance_texts: Sequence[str],
    town_setup_texts: Sequence[str],
    setup_text: str,
) -> BuildingBook:
    """The installation's start villages and fortification, with how often vanilla writes each."""
    unlocked = {
        str(entry.value)
        for _, advance in named_blocks(advance_texts)
        for entry in advance.find("unlock_building")
    }
    manager = parse(setup_text).block("building_manager")
    started = Counter(
        entry.key for entry in (manager.entries if manager is not None else ()) if entry.key
    )
    villages: list[Building] = []
    forts: list[Building] = []
    for name, body in named_blocks(building_texts):
        if (
            name in unlocked
            or any(body.first(key) is not None for key in LIMITS)
            or any(_word(body, flag) == "yes" for flag in FLAGS)
            or body.first("estate") is not None
        ):
            continue
        ranks = frozenset(rank for rank, flag in RANK_FLAGS.items() if _word(body, flag) == "yes")
        building = Building(name, ranks, body.block("location_potential"), started[name])
        if _word(body, "is_village") == "yes" and RURAL in ranks:
            villages.append(building)
        elif (
            _word(body, "category") == DEFENCE
            and _word(body, "max_levels") == "1"
            and building.potential is None
            and ranks == frozenset(RANK_FLAGS)
            and building.started > 0
        ):
            forts.append(building)
    if not villages or not forts:
        message = "The installation has no free village or start fortification"
        raise HoldingsError(message)
    fort = min(forts, key=lambda b: (-b.started, b.name))
    setups = {
        name: frozenset(entry.key for entry in body.entries if entry.key)
        for name, body in named_blocks(town_setup_texts)
    }
    return BuildingBook(tuple(villages), fort, setups)


def _all(results: Sequence[bool | None]) -> bool | None:
    return False if False in results else None if None in results else True


def _any(results: Sequence[bool | None]) -> bool | None:
    return True if True in results else None if None in results else False


def _leaf(key: str, word: str, site: Spot) -> bool | None:  # noqa: PLR0911 - one per trigger.
    if key == "raw_material":
        return word.removeprefix("goods:") == site.raw_material
    if key == "vegetation":
        return word == site.vegetation
    if key == "topography":
        return word == site.topography
    if key == "climate":
        return word == site.climate
    # The world sees the sea beside a location and a river through it, not a lake's shore.
    if key == "is_coastal":
        return (word == "yes") if site.coastal else None
    if key == "has_river":
        return (word == "yes") if site.river else None
    return None


def site_holds(block: Block | None, site: Spot) -> bool | None:
    """Whether a ``location_potential`` holds at a site; ``None`` when undecided."""
    if block is None:
        return True
    return _all([_entry(entry, site) for entry in block.entries])


def _entry(entry: Entry, site: Spot) -> bool | None:
    key, value = entry.key or "", entry.value
    if isinstance(value, Block):
        inner = [_entry(item, site) for item in value.entries]
        logic = key.upper()
        if logic == "AND":
            return _all(inner)
        if logic == "OR":
            return _any(inner)
        if logic in {"NOT", "NOR"}:
            # As ``eu5_laws`` reads them: none of the inner conditions holds.
            either = _any(inner)
            return None if either is None else not either
        return None
    if entry.op not in {"=", "?="}:
        return None
    return _leaf(key, value, site)


def _specificity(block: Block | None, site: Spot) -> int:
    """The most specific condition outside a negation that holds at the site."""
    best = 0
    for entry in block.entries if block is not None else ():
        key = entry.key or ""
        if key.upper() in {"NOT", "NOR"}:
            continue
        if isinstance(entry.value, Block):
            best = max(best, _specificity(entry.value, site))
        elif key in SPECIFIC and _leaf(key, entry.value, site) is True:
            best = max(best, SPECIFIC[key])
    return best


def village_for(book: BuildingBook, site: Spot) -> str:
    """The village that fits a rural site best, or ``""`` where none is allowed."""
    fitting = [
        village
        for village in book.villages
        if site.rank in village.ranks and site_holds(village.potential, site) is True
    ]
    if not fitting:
        return ""
    best = min(fitting, key=lambda v: (-_specificity(v.potential, site), -v.started, v.name))
    return best.name


def plan_holdings(
    book: BuildingBook,
    countries: Sequence[Country],
    *,
    sites: Mapping[str, Spot],
    population: Mapping[str, int],
    villages: Collection[tuple[str, str]],
) -> tuple[Holding, ...]:
    """The fortified seat and villages of every generated state (the module's note), after the
    planned market ``villages`` (tag, location)."""
    taken = {where for _, where in villages}
    holdings: list[Holding] = []
    for country in countries:
        if country.kind != "state":
            continue
        capital = sites.get(country.capital)
        if capital is None:
            message = f"The capital of {country.tag} has no site"
            raise HoldingsError(message)
        if capital.rank != RURAL and capital.setup not in book.setups:
            message = f"The town setup {capital.setup} of {country.tag} is not installed"
            raise HoldingsError(message)
        # A town or city whose setup already builds the fort keeps the setup's.
        if capital.rank in book.fort.ranks and book.fort.name not in book.setups.get(
            capital.setup, frozenset()
        ):
            holdings.append(Holding(book.fort.name, country.tag, country.capital))
        wanted = min(MOST_VILLAGES, 1 + (len(country.members) - 1) // LOCATIONS_PER_VILLAGE)
        rural = sorted(
            (key for key in country.members if key in sites and sites[key].rank == RURAL),
            key=lambda key: (key != country.capital, -population.get(key, 0), key),
        )
        held = sum(key in taken for key in rural)
        for key in rural:
            if held >= wanted:
                break
            if key in taken:
                continue
            if name := village_for(book, sites[key]):
                holdings.append(Holding(name, country.tag, key))
                held += 1
    return tuple(holdings)


def holding_lines(holdings: Sequence[Holding]) -> str:
    """Entries for ``building_manager = { ... }`` of ``07_cities_and_buildings.txt``."""
    body = "".join(
        f"\t{h.building} = {{ tag = {h.tag} level = 1 location = {h.location} }}\n"
        for h in holdings
    )
    return HEADER + body if body else ""


def verify_holdings(  # noqa: PLR0913 - the written block against every planned record.
    manager: Block | None,
    countries: Sequence[Country],
    holdings: Sequence[Holding],
    book: BuildingBook,
    *,
    market: Collection[tuple[str, str]],
    market_name: str,
) -> int:
    """The generated states' written villages and forts are exactly the planned market villages
    and holdings: on the state's own locations, the fort at its capital, at most one village a
    location and nothing repeated."""
    states = {c.tag: c for c in countries if c.kind == "state"}
    villages = {village.name for village in book.villages}
    names = villages | {book.fort.name, market_name}
    found: list[Holding] = []
    for entry in manager.entries if manager is not None else ():
        if entry.key not in names or not isinstance(entry.value, Block):
            continue
        tag, where = entry.value.first("tag"), entry.value.first("location")
        if tag is not None and where is not None and str(tag.value) in states:
            found.append(Holding(entry.key, str(tag.value), str(where.value)))
    planned = [*holdings, *(Holding(market_name, tag, where) for tag, where in market)]
    placed = [(h.location, h.building in villages | {market_name}) for h in planned]
    if (
        any(h.location not in states[h.tag].members for h in planned)
        or any(
            h.building == book.fort.name and h.location != states[h.tag].capital for h in planned
        )
        or len(set(placed)) != len(placed)
        or Counter(found) != Counter(planned)
    ):
        message = "The written holdings of the generated states differ from the plan"
        raise HoldingsError(message)
    return len(holdings)
