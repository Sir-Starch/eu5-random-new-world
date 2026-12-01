"""Construction invariants shared by history transitions and replay validation."""

from __future__ import annotations

from collections import Counter
from typing import TYPE_CHECKING, final

from rnw.history_model import (
    END,
    PERMILLE,
    START,
    YEARS,
    Action,
    Actor,
    Cohort,
    Geography,
    HistoryError,
    Settlement,
    Snapshot,
    Society,
    Tenure,
    TrajectoryKind,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable


def require(condition: bool, message: str) -> None:  # noqa: FBT001 - invariant predicate
    if not condition:
        raise HistoryError(message)


def unique(keys: Iterable[str], what: str) -> None:
    counts = Counter(keys)
    require(all(key and count == 1 for key, count in counts.items()), f"Duplicate/empty {what}")


def alive_at(actor: Actor, year: int) -> bool:
    end = actor.ended
    return actor.born <= year and (end is None or year <= end)


@final
class Index:
    """Sparse physical graph and per-actor holdings of one immutable round snapshot."""

    def __init__(
        self,
        geography: Geography,
        state: Snapshot,
        checkpoint: Callable[[], None],
        *,
        physical: Index | None = None,
    ) -> None:
        self.geography = geography
        checkpoint()
        require(physical is None or physical.geography is geography, "Different indexed geography")
        self.places = (
            physical.places if physical is not None else {p.key: p for p in geography.districts}
        )
        self.settlements = {place.district: place for place in state.settlements}
        self.capacities = (
            physical.capacities
            if physical is not None
            else {place.key: place.population + place.headroom for place in geography.districts}
        )
        self.populations: dict[str, int] = {}
        self.farmers: dict[str, int] = {}
        self.supports: dict[tuple[str, Tenure, frozenset[str]], bool] = {}
        self.actors = {actor.key: actor for actor in state.actors}
        self.owner = {holding.district: holding.actor for holding in state.holdings}
        self.members: dict[str, set[str]] = {actor.key: set() for actor in state.actors}
        for holding in state.holdings:
            require(holding.actor in self.members, "Holding refers to an unknown actor")
            self.members[holding.actor].add(holding.district)
        self.adjacency: dict[str, dict[str, int]] = (
            physical.adjacency if physical is not None else {key: {} for key in self.places}
        )
        if physical is None:
            for number, route in enumerate(geography.routes):
                if number % 128 == 0:
                    checkpoint()
                if route.sea_steps <= geography.rules.max_sea_steps:
                    self.adjacency[route.first][route.second] = route.cost
                    self.adjacency[route.second][route.first] = route.cost
        # Facts of the geography alone, shared by every round's index.
        self.passages: tuple[tuple[str, str, int, int], ...] = (
            physical.passages
            if physical is not None
            else tuple(
                (route.first, route.second, route.cost, route.sea_steps)
                for route in geography.routes
                if route.sea_steps <= geography.rules.max_sea_steps
            )
        )
        self.inhabited: frozenset[str] = (
            physical.inhabited
            if physical is not None
            else frozenset(key for key, place in self.places.items() if place.population > 0)
        )
        self.budget: tuple[Counter[tuple[str, str]], Counter[tuple[str, str]]] = (
            physical.budget
            if physical is not None
            else _population_totals(pop for place in geography.districts for pop in place.cohorts)
        )
        # Settlements already found valid. A settlement is immutable and its check reads
        # only itself and the fixed capacities, so an unchanged one is not checked again;
        # holding it here keeps its identity from being reused.
        self.valid_settlements: dict[int, Settlement] = (
            physical.valid_settlements if physical is not None else {}
        )

    def cohorts(self, key: str) -> tuple[Cohort, ...]:
        return self.settlements[key].cohorts

    def population(self, key: str) -> int:
        if key not in self.populations:
            self.populations[key] = sum(pop.population for pop in self.cohorts(key))
        return self.populations[key]

    def peasants(self, key: str) -> int:
        if key not in self.farmers:
            self.farmers[key] = sum(pop.peasants for pop in self.cohorts(key))
        return self.farmers[key]

    def connected(self, members: set[str], seat: str) -> bool:
        if seat not in members:
            return False
        seen, pending = {seat}, [seat]
        while pending:
            for other in self.adjacency[pending.pop()].keys() & members - seen:
                seen.add(other)
                pending.append(other)
        return seen == members

    def supported(self, actor: Actor, members: set[str]) -> bool:
        # Connectivity, tenure and food depend only on this immutable snapshot, seat
        # and exact members. Keep no result across demographic/ownership transitions.
        key = actor.seat, actor.tenure, frozenset(members)
        if key not in self.supports:
            self.supports[key] = self._supported(actor, members)
        return self.supports[key]

    def _supported(self, actor: Actor, members: set[str]) -> bool:
        if not members or not self.connected(members, actor.seat):
            return False
        if any(self.places[key].tenure != actor.tenure for key in members):
            return False
        if actor.tenure is not Tenure.LAND:
            return True
        rules = self.geography.rules

        def viable(keys: set[str]) -> bool:
            people = sum(self.population(key) for key in keys)
            farmers = sum(self.peasants(key) for key in keys)
            return farmers >= rules.minimum_peasants and farmers * PERMILLE >= (
                people * rules.minimum_share
            )

        return viable(members) and viable({actor.seat})


def validate_geography(geography: Geography) -> None:
    unique((place.key for place in geography.districts), "district")
    places = {place.key: place for place in geography.districts}
    rules = geography.rules
    require(
        rules.minimum_peasants > 0
        and 0 < rules.minimum_share <= PERMILLE
        and rules.max_sea_steps >= 0
        and 0 < rules.union_trust <= PERMILLE
        and rules.minimum_overlord_technology >= 0,
        "Invalid history rules",
    )
    require(
        rules.empire_locations > 0
        and rules.league_technology >= 0
        and rules.confederation_density > 0,
        "Invalid extraordinary society rules",
    )
    pairs: set[tuple[str, str]] = set()
    for place in geography.districts:
        require(
            bool(place.region)
            and place.defence > 0
            and place.headroom >= 0
            and 0 <= place.complexity <= PERMILLE,
            "Invalid district conditions",
        )
        for cohort in place.cohorts:
            require(
                bool(cohort.culture)
                and bool(cohort.religion)
                and 0 <= cohort.peasants <= cohort.population
                and cohort.population > 0,
                "Invalid population cohort",
            )
    for route in geography.routes:
        require(
            route.first in places
            and route.second in places
            and route.first != route.second
            and route.cost > 0
            and route.sea_steps >= 0,
            "Invalid physical route",
        )
        pair = (min(route.first, route.second), max(route.first, route.second))
        require(pair not in pairs, "Duplicate physical route")
        pairs.add(pair)
        require(
            not route.sea_steps or (places[route.first].coastal and places[route.second].coastal),
            "A sea route needs two physical coasts",
        )
    unique((hearth.key for hearth in geography.hearths), "hearth")
    for hearth in geography.hearths:
        require(
            hearth.centre in hearth.domain
            and set(hearth.domain) <= places.keys()
            and len(set(hearth.domain)) == len(hearth.domain),
            "Invalid hearth domain",
        )


def validate_society(society: Society) -> None:
    require(
        all(
            0 <= value <= PERMILLE
            for value in (
                society.centralization,
                society.religious_authority,
                society.integration,
                society.tradition,
            )
        ),
        "Invalid society dimension",
    )


def _population_totals(
    cohorts: Iterable[Cohort],
) -> tuple[Counter[tuple[str, str]], Counter[tuple[str, str]]]:
    people: Counter[tuple[str, str]] = Counter()
    peasants: Counter[tuple[str, str]] = Counter()
    for cohort in cohorts:
        people[cohort.culture, cohort.religion] += cohort.population
        peasants[cohort.culture, cohort.religion] += cohort.peasants
    return people, peasants


def _validate_population(index: Index, state: Snapshot) -> None:
    unique((place.district for place in state.settlements), "settlement")
    require(
        set(index.settlements) == set(index.owner), "Settlements differ from inhabited holdings"
    )
    valid = index.valid_settlements
    for place in state.settlements:
        if valid.get(id(place)) is place:
            continue
        require(bool(place.cause) and bool(place.cohorts), "Unexplained/empty settlement")
        unique((f"{pop.culture}\0{pop.religion}" for pop in place.cohorts), "cohort identity")
        require(
            all(
                pop.culture
                and pop.religion
                and 0 <= pop.peasants <= pop.population
                and pop.population > 0
                for pop in place.cohorts
            )
            and index.population(place.district) <= index.capacities[place.district],
            "Invalid population/capacity",
        )
        valid[id(place)] = place
    require(
        _population_totals(pop for place in state.settlements for pop in place.cohorts)
        == index.budget,
        "Population or identity budget changed",
    )


def validate_snapshot(index: Index, state: Snapshot, *, end_year: int = END) -> None:
    start = end_year - (END - START)
    require(
        start <= state.year <= end_year and (state.year - start) % YEARS == 0,
        "Invalid round",
    )
    unique((actor.key for actor in state.actors), "actor")
    unique((holding.district for holding in state.holdings), "holding")
    require(
        index.owner.keys() == index.inhabited, "Every inhabited district needs exactly one holder"
    )
    _validate_population(index, state)
    for actor in state.actors:
        validate_society(actor.society)
        require(
            start <= actor.born <= state.year
            and bool(actor.origin)
            and bool(actor.society_cause)
            and actor.technology >= 0
            and bool(actor.homeland)
            and set(actor.homeland) <= index.places.keys(),
            "Invalid actor lifecycle",
        )
        require(
            all(
                parent in index.actors
                and index.actors[parent].ended == actor.born
                and index.actors[parent].born <= actor.born
                for parent in actor.parents
            ),
            "Invalid predecessor lifecycle",
        )
        if actor.living:
            require(not actor.end_cause, "Living actor has an extinction cause")
            require(
                index.supported(actor, index.members[actor.key]), "Unsupported/disconnected actor"
            )
        else:
            require(
                actor.ended is not None
                and actor.born <= actor.ended <= state.year
                and bool(actor.end_cause)
                and not index.members[actor.key],
                "Extinct actor retains holdings or has an invalid lifecycle",
            )
    living = {actor.key for actor in state.actors if actor.living}
    bond_keys: set[tuple[Action, str, str, str]] = set()
    lords: dict[str, str] = {}
    for bond in state.bonds:
        require(
            bond.first in living and bond.second in living and bond.first != bond.second,
            "Bond needs two living actors",
        )
        key = (bond.kind, bond.first, bond.second, bond.place)
        require(key not in bond_keys and bool(bond.cause), "Duplicate/unexplained bond")
        bond_keys.add(key)
        if bond.kind is Action.DEPENDENCY:
            require(bond.first not in lords, "Subject has more than one overlord")
            lords[bond.first] = bond.second
    for subject in lords:
        seen: set[str] = set()
        current = subject
        while current in lords:
            require(current not in seen, "Dependency cycle")
            seen.add(current)
            current = lords[current]
    require(
        all(
            bond.kind is not Action.PACT or not {bond.first, bond.second} & lords.keys()
            for bond in state.bonds
        ),
        "A subject cannot hold an independent defence pact",
    )
    known: set[tuple[str, str]] = set()
    for knowledge in state.knowledge:
        pair = (knowledge.first, knowledge.second)
        require(
            knowledge.first in living
            and knowledge.second in living
            and knowledge.first != knowledge.second
            and pair not in known
            and bool(knowledge.cause),
            "Invalid/duplicate knowledge",
        )
        known.add(pair)
    actors = index.actors
    for memory in state.memories:
        first, second = actors.get(memory.first), actors.get(memory.second)
        require(
            first is not None
            and alive_at(first, memory.year)
            and second is not None
            and alive_at(second, memory.year),
            "Memory touches an actor outside its lifetime",
        )
        require(
            memory.first in index.actors
            and memory.second in index.actors
            and memory.first != memory.second
            and start <= memory.year <= state.year
            and 0 < memory.weight <= PERMILLE
            and memory.decay >= 0
            and bool(memory.cause),
            "Invalid directed memory",
        )
    unique((item.hearth for item in state.trajectories if item.hearth), "trajectory hearth")
    # Hearth domains may overlap; regional aims hold one anchor each.
    unique((item.anchor for item in state.trajectories if not item.hearth), "regional aim anchor")
    hearths = {hearth.key: hearth for hearth in index.geography.hearths}
    regional = {TrajectoryKind.REGIONAL_POWER, TrajectoryKind.PARAMOUNT}
    for item in state.trajectories:
        placed = (
            item.kind not in regional
            and not item.region
            and item.hearth in hearths
            and item.anchor in hearths[item.hearth].domain
        ) or (
            item.kind in regional
            and not item.hearth
            and bool(item.region)
            and item.anchor in index.places
            and index.places[item.anchor].region == item.region
        )
        require(
            item.kind is not TrajectoryKind.FRACTURED_REALM
            and placed
            and item.anchor in index.owner
            and bool(item.members)
            and set(item.members) <= index.actors.keys()
            and len(set(item.members)) == len(item.members)
            and bool(item.cause),
            "Invalid trajectory",
        )
