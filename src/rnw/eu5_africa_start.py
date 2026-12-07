"""Start rules for African countries with retained territory outside Africa."""

# NumPy scalar conversions are typed dynamically.
# pyright: reportAny=false

from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final

from rnw.african_realms import (
    IBERIAN_HOLDINGS,
    MOROCCO_TARGET_CAPACITY,
    RealmRow,
    Shore,
    SiteProfile,
)
from rnw.eu5_natives import country_records, map_colors, new_tags
from rnw.eu5_rewrite import (
    OWNED_LOCATIONS,
    drop_block_entries,
    owned_locations,
    prune_regional_setup,
)
from rnw.eu5_start import Country
from rnw.history_model import PERMILLE, Route
from rnw.history_routes import PhysicalMap, physical_routes
from rnw.model import CellClass
from rnw.pdx import Block, Edits, parse
from rnw.progress import checkpoint
from rnw.rng import derive_seed
from rnw.settings import DEFAULT_MOROCCO_POLICY, MamlukPolicy, MoroccoPolicy
from rnw.societies import STATE

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence

    from rnw.eu5_newworld import Plan
    from rnw.eu5_rewrite import SetupResult
    from rnw.eu5_seas import Water
    from rnw.geography import Location
    from rnw.loc_keys import KeySpace

MOROCCO: Final[str] = "MOR"
MAMLUKS: Final[str] = "MAM"
CAIRO: Final[str] = "cairo"
DAMASCUS: Final[str] = "damascus"
CASTILE: Final[str] = "CAS"
GRANADA: Final[str] = "GRA"
AFRICAN_HOLDINGS: Final[int] = 86
MAMLUK_TARGET_CAPACITY: Final[int] = 100_000
_DESERT_CAPACITY_K: Final[int] = 25
_ANCHOR_WINDOW_PX: Final[int] = 200
_CAP_CAP_K: Final[int] = 125
_COHESION_WEIGHT: Final[int] = 120
SEA_REACH: Final[int] = 2  # widest crossing, in wet cells, that a holding grows across
_SEA_STEP_COST: Final[int] = 300  # what one wet cell costs, in points of habitability penalty
_MIN_ISLAND: Final[int] = 3  # an island of fewer locations pays the crossing cost again for each
COUNTRIES_FILE: Final[str] = "10_countries.txt"
COUNTRIES_BLOCK: Final[tuple[str, ...]] = ("countries", "countries")
type Point = tuple[int, int]


class AfricanStartError(ValueError):
    """The selected result cannot be built from the start map and country data."""


@dataclass(frozen=True, slots=True)
class MoroccoStart:
    """Territory reserved before any other polity can claim it."""

    policy: MoroccoPolicy
    africa: tuple[str, ...] = ()
    capital: str = ""
    capital_province: str = ""
    donors: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class MamlukStart:
    """Asian holdings and their replacement territory in Africa."""

    asia: frozenset[str]
    core: tuple[str, ...]
    integrated: tuple[str, ...]
    capital: str
    policy: MamlukPolicy
    donors: tuple[str, ...] = ()

    @property
    def africa(self) -> tuple[str, ...]:
        return self.core + self.integrated


def _distance(first: Point, second: Point, width: int) -> int:
    across = abs(first[1] - second[1]) % width
    return (first[0] - second[0]) ** 2 + min(across, width - across) ** 2


def _habitability_penalty(
    key: str,
    capacity: Mapping[str, int] | None,
    potential: Mapping[str, int] | None,
    target_capacity: int,
) -> int:
    """Penalty combining population-capacity deficit (dominant) and low farming potential."""
    deficit = 0
    if capacity is not None:
        cap_k = capacity.get(key, 0) // PERMILLE
        target_k = target_capacity // PERMILLE
        deficit = (
            max(0, _DESERT_CAPACITY_K - cap_k) * 60
            + max(0, target_k - cap_k) * 40
            - min(cap_k, _CAP_CAP_K)
        )
    pot_penalty = (PERMILLE - potential.get(key, 0)) // 2 if potential is not None else 0
    return deficit + pot_penalty


@dataclass(frozen=True, slots=True)
class AfricanLand:
    """Passable African locations, their routes and contacts with retained territory."""

    points: Mapping[str, Point]
    width: int
    routes: Sequence[Route]
    borders: Collection[tuple[str, str, int]] = ()

    def holdings(  # noqa: PLR0913 - origins, quota, reservations and optional habitability maps.
        self,
        origins: Mapping[str, Point],
        count: int,
        *,
        reserved: Collection[str] = (),
        capacity: Mapping[str, int] | None = None,
        potential: Mapping[str, int] | None = None,
        target_capacity: int = MOROCCO_TARGET_CAPACITY,
    ) -> tuple[str, ...]:
        """Grow one holding within sea reach of itself, from an owned border where possible."""
        available = self.points.keys() - reserved
        distance = {
            key: min(_distance(self.points[key], point, self.width) for point in origins.values())
            for key in available
        }
        neighbours: dict[str, list[tuple[int, int, str]]] = {key: [] for key in available}
        reaches = {0}
        for route in self.routes:
            if route.first in available and route.second in available:
                reaches.add(route.sea_steps)
                neighbours[route.first].append((route.sea_steps, route.cost, route.second))
                neighbours[route.second].append((route.sea_steps, route.cost, route.first))
        anchors: dict[str, int] = {}
        for local, old, steps in self.borders:
            if local in available and old in origins:
                anchors[local] = min(steps, anchors.get(local, steps))
        if capacity is None and potential is None:
            anchor, limit = _holding_anchor(neighbours, distance, anchors, reaches, count)
            frontier = [(0, distance[anchor], 0, anchor)]
            added: dict[str, None] = {}
            while frontier and len(added) < count:
                _, _, _, key = heapq.heappop(frontier)
                if key in added:
                    continue
                added[key] = None
                for steps, cost, other in neighbours[key]:
                    if steps <= limit and other not in added:
                        heapq.heappush(frontier, (steps, distance[other], cost, other))
        else:
            anchor, limit = _holding_anchor(
                neighbours,
                distance,
                anchors,
                reaches,
                count,
                capacity=capacity,
                potential=potential,
                target_capacity=target_capacity,
            )
            added = _habitable_holdings(
                self.points,
                self.width,
                neighbours,
                distance,
                anchor=anchor,
                limit=limit,
                count=count,
                capacity=capacity,
                potential=potential,
                target_capacity=target_capacity,
            )
        if len(added) != count:
            message = f"The African holdings have only {len(added)} connected locations of {count}"
            raise AfricanStartError(message)
        return tuple(added)


def _habitable_holdings(  # noqa: PLR0913 - graph, habitability inputs and expansion budget.
    points: Mapping[str, Point],
    width: int,
    neighbours: Mapping[str, Sequence[tuple[int, int, str]]],
    distance: Mapping[str, int],
    *,
    anchor: str,
    limit: int,
    count: int,
    capacity: Mapping[str, int] | None,
    potential: Mapping[str, int] | None,
    target_capacity: int,
    site: Mapping[str, int] | None = None,
    pieces: Mapping[str, int] | None = None,
) -> dict[str, None]:
    """Expand one cohesive holding from ``anchor``, favouring habitable ground.

    Land costs its habitability, its distance from Iberia and from the anchor, less a bonus for
    each land neighbour already taken. A sea crossing is not a lower tier that is used only when
    the land runs out: each wet cell between the holding and a location costs ``_SEA_STEP_COST``
    more, so a habitable island near the holding competes with far or poor land. An island of
    fewer than ``_MIN_ISLAND`` locations pays that cost again for each location it lacks. No
    crossing is wider than ``max(limit, SEA_REACH)`` wet cells, so every location of the holding
    stays within that reach of one already taken. ``site`` adds a penalty to the locations that
    do not suit the realm the holding is for; ``pieces`` gives the size of the land stretch of
    each location (``_piece_sizes``), made here when the caller grows many holdings from one graph
    and has not made it."""
    anchor_px = math.isqrt(distance[anchor])
    base_cache: dict[str, int] = {}
    reach = max(limit, SEA_REACH)
    sizes = _piece_sizes(neighbours) if pieces is None else pieces

    def node_base(key: str) -> int:
        cached = base_cache.get(key)
        if cached is not None:
            return cached
        radial = max(0, math.isqrt(distance[key]) - anchor_px)
        spread = math.isqrt(_distance(points[key], points[anchor], width)) // 2
        value = _habitability_penalty(key, capacity, potential, target_capacity) + radial + spread
        if site is not None:
            value += site.get(key, 0)
        base_cache[key] = value
        return value

    frontier = [(node_base(anchor), 0, anchor)]
    added: dict[str, None] = {}
    touching: dict[str, int] = {}
    crossing: dict[str, int] = {}
    while frontier and len(added) < count:
        _, _, key = heapq.heappop(frontier)
        if key in added:
            continue
        added[key] = None
        for steps, cost, other in neighbours[key]:
            if steps > reach or other in added:
                continue
            if steps:
                crossing[other] = min(steps, crossing.get(other, steps))
            else:
                touching[other] = touching.get(other, 0) + 1
            if touching.get(other):
                score = node_base(other) - touching[other] * _COHESION_WEIGHT
            else:
                small = max(0, _MIN_ISLAND - sizes[other])
                score = node_base(other) + (crossing[other] + small) * _SEA_STEP_COST
            heapq.heappush(frontier, (score, cost, other))
    return added


def _holding_anchor(  # noqa: PLR0913 - graph, reachability and optional habitability inputs.
    neighbours: Mapping[str, Sequence[tuple[int, int, str]]],
    distance: Mapping[str, int],
    anchors: Mapping[str, int],
    reaches: Collection[int],
    count: int,
    *,
    capacity: Mapping[str, int] | None = None,
    potential: Mapping[str, int] | None = None,
    target_capacity: int = MOROCCO_TARGET_CAPACITY,
) -> tuple[str, int]:
    """Choose an anchor in a component that can supply the full quota of land."""
    choices: list[tuple[int, int, int, int, str]] = []
    unconnected = max(anchors.values(), default=0) + 1
    habitable = capacity is not None or potential is not None
    for limit in sorted(reaches):
        unseen = set(neighbours)
        while unseen:
            component = [unseen.pop()]
            for key in component:
                for steps, _, other in neighbours[key]:
                    if steps <= limit and other in unseen:
                        unseen.remove(other)
                        component.append(other)
            if len(component) < count:
                continue
            if not habitable:
                anchor = min(
                    component, key=lambda key: (anchors.get(key, unconnected), distance[key], key)
                )
                choices.append(
                    (anchors.get(anchor, unconnected), limit, 0, distance[anchor], anchor)
                )
                continue
            tier = min(anchors.get(key, unconnected) for key in component)
            if tier < unconnected:
                candidates = [key for key in component if anchors.get(key, unconnected) == tier]
                base_px = min(math.isqrt(distance[key]) for key in candidates)
            else:
                base_px = min(math.isqrt(distance[key]) for key in component)
                candidates = [
                    key
                    for key in component
                    if math.isqrt(distance[key]) <= base_px + _ANCHOR_WINDOW_PX
                ]
            best = min(
                candidates,
                key=lambda key: (
                    _habitability_penalty(key, capacity, potential, target_capacity)
                    + max(0, math.isqrt(distance[key]) - base_px) * 2,
                    distance[key],
                    key,
                ),
            )
            best_score = (
                _habitability_penalty(best, capacity, potential, target_capacity)
                + max(0, math.isqrt(distance[best]) - base_px) * 2
            )
            choices.append((tier, limit, best_score, distance[best], best))
    if not choices:
        message = f"Africa has no connected territory of {count} passable locations"
        raise AfricanStartError(message)
    _, limit, _, _, anchor = min(choices)
    return anchor, limit


def african_land(
    plan: Plan,
    water: Water,
    retained: tuple[str, ...],
) -> AfricanLand:
    """Read the finished land, straits and navigable water from the sheet the game gets."""
    world = water.coast.world
    local = {
        i: cell.key
        for i, cell in enumerate(plan.cells)
        if cell.kind is CellClass.LAND and cell.continent == "africa"
    }
    points = {
        key: (int(world.centroids[i, 0]), int(world.centroids[i, 1])) for i, key in local.items()
    }
    classes = tuple(
        CellClass.WASTELAND
        if i in water.zones or (kind is CellClass.LAND and i not in local)
        else kind
        for i, kind in enumerate(world.classes)
    )
    routes = physical_routes(
        PhysicalMap(
            tuple(local.values()), tuple(local), (PERMILLE,) * len(local), classes, world.edges
        ),
        checkpoint=checkpoint,
    ) + tuple(
        Route(local[crossing.first], local[crossing.second], sea_steps=1)
        for crossing in water.crossings
        if crossing.first in local and crossing.second in local
    )
    borders = tuple(
        (local[cell], retained[old], 0) for old, cell in water.coast.land_borders if cell in local
    ) + tuple((crossing.africa, crossing.europe, 1) for crossing in water.external_crossings)
    return AfricanLand(points, int(world.labels.shape[1]), routes, borders)


def _pick_capital(
    africa: AfricanLand,
    target: Point,
    owned: Sequence[str],
    *,
    capacity: Mapping[str, int] | None,
    target_capacity: int,
) -> str:
    """Pick the nearest holding to ``target``, preferring one that meets ``target_capacity``."""
    if capacity is None:
        return min(
            owned, key=lambda key: (_distance(africa.points[key], target, africa.width), key)
        )
    return min(
        owned,
        key=lambda key: (
            max(0, target_capacity - capacity.get(key, 0)),
            _distance(africa.points[key], target, africa.width),
            key,
        ),
    )


def plan_morocco(
    africa: AfricanLand,
    original: Mapping[str, Point],
    policy: MoroccoPolicy = DEFAULT_MOROCCO_POLICY,
    *,
    capacity: Mapping[str, int] | None = None,
    potential: Mapping[str, int] | None = None,
) -> MoroccoStart:
    """Reserve land for Morocco by the Iberian holdings and put the capital near Fez."""
    if policy is not MoroccoPolicy.RESTORE:
        return MoroccoStart(policy)
    missing = {*IBERIAN_HOLDINGS, "fez"} - original.keys()
    if missing:
        message = f"Missing original Moroccan locations: {', '.join(sorted(missing))}"
        raise AfricanStartError(message)
    if africa.width <= 0 or len(africa.points) < AFRICAN_HOLDINGS:
        message = f"Morocco requires {AFRICAN_HOLDINGS} passable locations in generated Africa"
        raise AfricanStartError(message)
    owned = africa.holdings(
        {key: original[key] for key in IBERIAN_HOLDINGS},
        AFRICAN_HOLDINGS,
        capacity=capacity,
        potential=potential,
        target_capacity=MOROCCO_TARGET_CAPACITY,
    )
    capital = _pick_capital(
        africa,
        original["fez"],
        owned,
        capacity=capacity,
        target_capacity=MOROCCO_TARGET_CAPACITY,
    )
    return MoroccoStart(policy, owned, capital)


def morocco_donors(text: str) -> tuple[str, ...]:
    """The African locations Morocco owns in the installed 1337 start."""
    morocco = _countries(text).block(MOROCCO)
    if morocco is None:
        message = "The installed 1337 start is missing Morocco"
        raise AfricanStartError(message)
    donors = tuple(sorted(owned_locations(morocco) - set(IBERIAN_HOLDINGS)))
    if len(donors) != AFRICAN_HOLDINGS:
        message = f"Morocco should hold {AFRICAN_HOLDINGS} African locations, not {len(donors)}"
        raise AfricanStartError(message)
    return donors


def reserve_morocco(  # noqa: PLR0913 - finished geography, policy and optional habitability inputs.
    plan: Plan,
    africa: AfricanLand,
    original: Mapping[str, Point],
    policy: MoroccoPolicy,
    donors: tuple[str, ...] = (),
    *,
    capacity: Mapping[str, int] | None = None,
    potential: Mapping[str, int] | None = None,
) -> MoroccoStart:
    """Reserve 1337 ownership against the finished passable African locations."""
    start = plan_morocco(
        africa,
        original,
        policy,
        capacity=capacity,
        potential=potential,
    )
    if start.capital:
        province = next(cell.province for cell in plan.cells if cell.key == start.capital)
        return replace(start, capital_province=province, donors=donors)
    return start


def plan_mamluks(  # noqa: PLR0913 - original ownership and both maps.
    africa: AfricanLand,
    original: Mapping[str, Point],
    territory: Block,
    original_africa: Collection[str],
    *,
    reserved: Collection[str] = (),
    policy: MamlukPolicy = MamlukPolicy.RESTORE,
    capacity: Mapping[str, int] | None = None,
    potential: Mapping[str, int] | None = None,
) -> MamlukStart:
    """Reserve the same amount of land as in the installed 1337 start."""
    owned = owned_locations(territory)
    replaced = owned.intersection(original_africa)
    asia = owned - replaced
    core = territory.block("own_control_core")
    integrated = territory.block("own_control_integrated")
    core_count = len(replaced.intersection(word.value for word in core.words())) if core else 0
    integrated_count = (
        len(replaced.intersection(word.value for word in integrated.words())) if integrated else 0
    )
    capital = territory.first("capital")
    if (
        capital is None
        or capital.value != CAIRO
        or CAIRO not in replaced
        or not asia
        or not core_count
        or core_count + integrated_count != len(replaced)
        or (asia | {CAIRO}) - original.keys()
    ):
        message = "Missing or unexpected Mamluk territory in the installed 1337 start"
        raise AfricanStartError(message)
    if policy is MamlukPolicy.DAMASCUS:
        if DAMASCUS not in asia:
            message = "The independent sultanate needs Damascus among the retained holdings"
            raise AfricanStartError(message)
        return MamlukStart(frozenset(asia), (), (), DAMASCUS, policy)
    if africa.width <= 0 or len(africa.points.keys() - reserved) < len(replaced):
        message = f"The Mamluks require {len(replaced)} unreserved passable locations in Africa"
        raise AfricanStartError(message)
    holdings = africa.holdings(
        {key: original[key] for key in asia},
        len(replaced),
        reserved=reserved,
        capacity=capacity,
        potential=potential,
        target_capacity=MAMLUK_TARGET_CAPACITY,
    )
    ranked = sorted(
        holdings,
        key=lambda key: (_distance(africa.points[key], original[CAIRO], africa.width), key),
    )
    chosen_capital = _pick_capital(
        africa,
        original[CAIRO],
        holdings,
        capacity=capacity,
        target_capacity=MAMLUK_TARGET_CAPACITY,
    )
    if chosen_capital == ranked[0]:
        core_keys = tuple(ranked[:core_count])
        integrated_keys = tuple(ranked[core_count:])
    else:
        others = [key for key in ranked if key != chosen_capital]
        core_keys = (chosen_capital, *others[: core_count - 1])
        integrated_keys = tuple(others[core_count - 1 :])
    return MamlukStart(
        frozenset(asia),
        core_keys,
        integrated_keys,
        chosen_capital,
        policy,
        tuple(sorted(replaced)),
    )


def reserve_mamluks(  # noqa: PLR0913 - the installed setup and finished map.
    africa: AfricanLand,
    original: Mapping[str, Point],
    text: str,
    original_africa: Collection[str],
    *,
    reserved: Collection[str],
    policy: MamlukPolicy,
    capacity: Mapping[str, int] | None = None,
    potential: Mapping[str, int] | None = None,
) -> MamlukStart:
    mamluks = _countries(text).block(MAMLUKS)
    if mamluks is None:
        message = "The installed 1337 start is missing the Mamluks"
        raise AfricanStartError(message)
    return plan_mamluks(
        africa,
        original,
        mamluks,
        original_africa,
        reserved=reserved,
        policy=policy,
        capacity=capacity,
        potential=potential,
    )


def algeciras(
    seed: int,
    reserved: frozenset[str],
    keys: KeySpace,
    colors: frozenset[tuple[int, int, int]],
) -> Country:
    """Build a separate Andalusi Sunni state from the local 1337 precedent."""
    key = derive_seed(seed, "africa", "algeciras")
    (tag,) = new_tags(1, reserved, key, keys)
    ((color, color2),) = map_colors([set()], key, colors)
    return Country(
        tag=tag,
        name="Algeciras",
        kind=STATE,
        members=IBERIAN_HOLDINGS,
        capital="algeciras",
        culture="andalusi",
        religion="sunni",
        include="muslim_monarchy_no_abrahamic_dhimmi",
        areas=(),
        color=color,
        color2=color2,
        level=3,
        rank="rank_duchy",
    )


def damascus_sultanate(  # noqa: PLR0913, PLR0917 - geography and shared country allocators.
    start: MamlukStart,
    hierarchy: Mapping[str, Location],
    seed: int,
    reserved: frozenset[str],
    keys: KeySpace,
    colors: frozenset[tuple[int, int, int]],
) -> Country:
    """Build a Sunni Levantine monarchy with a new tag and capital in Damascus."""
    key = derive_seed(seed, "africa", "damascus")
    (tag,) = new_tags(1, reserved, key, keys)
    ((color, color2),) = map_colors([set()], key, colors)
    return Country(
        tag=tag,
        name="Sultanate of Damascus",
        kind=STATE,
        members=tuple(sorted(start.asia)),
        capital=DAMASCUS,
        culture="levantine_culture",
        religion="sunni",
        include="muslim_monarchy",
        areas=tuple(sorted({hierarchy[location].area for location in start.asia})),
        color=color,
        color2=color2,
        government=(("type", "monarchy"), ("heir_selection", "cognatic_primogeniture")),
        rank="rank_kingdom",
    )


def _countries(text: str) -> Block:
    countries = parse(text).block(*COUNTRIES_BLOCK)
    if countries is None:
        message = "Missing 1337 country records"
        raise AfricanStartError(message)
    return countries


def _grant(text: str, tag: str, field: str, locations: tuple[str, ...]) -> str:
    country = _countries(text).block(tag)
    if country is None:
        message = f"Missing 1337 recipient {tag}"
        raise AfricanStartError(message)
    if owned_locations(country).intersection(locations):
        message = f"Recipient {tag} already owns one of its new holdings"
        raise AfricanStartError(message)
    edits = Edits()
    members = " ".join(locations)
    current = country.block(field)
    if current is None:
        edits.insert(country.open + 1, f"\n\t\t{field} = {{ {members} }}\n")
    else:
        edits.insert(current.close, f" {members} ")
    return edits.apply(text)


def _verify_ownership(text: str, tag: str, expected: set[str]) -> None:
    owners: dict[str, list[str]] = {key: [] for key in expected}
    for entry in _countries(text).entries:
        if entry.key and isinstance(entry.value, Block):
            for key in expected.intersection(owned_locations(entry.value)):
                owners[key].append(entry.key)
    for key, tags in owners.items():
        if tags != [tag]:
            message = f"Expected {key} to belong only to {tag}, got {tags}"
            raise AfricanStartError(message)


def prepare_mamluk_start(
    start: MamlukStart,
    text: str,
    removed: set[str],
    final_locations: set[str],
    sultanate: Country | None,
) -> str:
    """Add the new owner or African holdings before pruning the original setup."""
    countries = _countries(text)
    mamluks = countries.block(MAMLUKS)
    if (
        mamluks is None
        or frozenset(owned_locations(mamluks) - removed) != start.asia
        or start.asia - final_locations
    ):
        message = "Mamluk territory must contain its retained Asian holdings"
        raise AfricanStartError(message)
    if start.policy is MamlukPolicy.DAMASCUS:
        if (
            sultanate is None
            or frozenset(sultanate.members) != start.asia
            or sultanate.capital != DAMASCUS
            or countries.first(sultanate.tag) is not None
        ):
            message = "The Sultanate of Damascus needs a fresh tag and all the Asian holdings"
            raise AfricanStartError(message)
        remaining = drop_block_entries(text, COUNTRIES_BLOCK, {MAMLUKS})
        edits = Edits()
        edits.insert(_countries(remaining).close, country_records((sultanate,)))
        return edits.apply(remaining)
    new_land = set(start.africa)
    if (
        len(new_land) != len(start.africa)
        or new_land & (start.asia | removed)
        or new_land - final_locations
        or start.capital not in start.core
    ):
        message = "Mamluk territory must contain its retained holdings and a new African capital"
        raise AfricanStartError(message)
    text = _grant(text, MAMLUKS, "own_control_core", start.core)
    if start.integrated:
        text = _grant(text, MAMLUKS, "own_control_integrated", start.integrated)
    return text


def verify_mamluk_start(start: MamlukStart, text: str, tag: str) -> None:
    _verify_ownership(text, tag, set(start.asia).union(start.africa))
    mamluks = _countries(text).block(tag)
    capital = mamluks.first("capital") if mamluks is not None else None
    if capital is None or capital.value != start.capital:
        message = f"The 1337 capital of {tag} must be {start.capital}"
        raise AfricanStartError(message)


def _province_words(known: Block | None) -> set[str]:
    return (
        set()
        if known is None
        else {word.value for word in known.words() if isinstance(word.value, str)}
    )


def discover_provinces(text: str, provinces_by_tag: Mapping[str, Collection[str]]) -> str:
    """Add explicit starting knowledge of the named provinces to each recipient."""
    if not provinces_by_tag:
        return text
    countries = _countries(text)
    edits = Edits()
    for tag, provinces in provinces_by_tag.items():
        country = countries.block(tag)
        if country is None:
            message = f"Missing 1337 discovery recipient {tag}"
            raise AfricanStartError(message)
        known = country.block("discovered_provinces")
        missing = sorted(set(provinces) - _province_words(known))
        if missing:
            members = " ".join(missing)
            if known is None:
                edits.insert(country.open + 1, f"\n\t\tdiscovered_provinces = {{ {members} }}\n")
            else:
                edits.insert(known.close, f" {members} ")
    return edits.apply(text)


def verify_province_discovery(text: str, provinces_by_tag: Mapping[str, Collection[str]]) -> None:
    """Check that the rewritten starting records still name every required province."""
    if not provinces_by_tag:
        return
    countries = _countries(text)
    for tag, provinces in provinces_by_tag.items():
        missing = set(provinces) - _province_words(countries.block(tag, "discovered_provinces"))
        if missing:
            message = f"{tag} lacks starting discovery of {', '.join(sorted(missing))}"
            raise AfricanStartError(message)


def apply_morocco_start(  # noqa: PLR0913 - the selected policy and its regional setup inputs.
    start: MoroccoStart,
    texts: dict[str, str],
    removed: set[str],
    pops_added: dict[str, list[str]],
    *,
    location_replacements: Mapping[str, str],
    replacement_capitals: Mapping[str, str],
    final_locations: set[str],
    emirate: Country | None = None,
    surviving_places: Collection[str] = (),
) -> SetupResult:
    """Apply the reservation in the 1337 setup and retire Morocco where selected."""
    prepared = texts.copy()
    text = prepared[COUNTRIES_FILE]
    countries = _countries(text)
    morocco = countries.block(MOROCCO)
    expected: set[str] = set(IBERIAN_HOLDINGS)
    if morocco is None or owned_locations(morocco) - removed != expected:
        message = "Morocco's surviving territory does not match its four 1337 Iberian holdings"
        raise AfricanStartError(message)
    if expected - final_locations:
        message = "Morocco's four Iberian holdings must exist on the finished map"
        raise AfricanStartError(message)
    capitals = dict(replacement_capitals)
    places = dict(location_replacements)
    discarded = set(removed)
    if start.policy is MoroccoPolicy.RESTORE:
        new_land = set(start.africa)
        if (
            len(start.africa) != AFRICAN_HOLDINGS
            or len(new_land) != AFRICAN_HOLDINGS
            or new_land & (expected | removed)
            or new_land - final_locations
            or start.capital not in new_land
        ):
            message = "Morocco needs 86 distinct new African holdings and a capital among them"
            raise AfricanStartError(message)
        capitals[MOROCCO] = start.capital
        places["fez"] = start.capital
        # The vanilla rivalry survives and Castile already knew Morocco's old seat.
        if countries.block(CASTILE) is None or not start.capital_province:
            message = "Castile needs the new Moroccan capital's province for its starting rivalry"
            raise AfricanStartError(message)
        prepared[COUNTRIES_FILE] = discover_provinces(
            _grant(text, MOROCCO, "own_control_core", start.africa),
            {CASTILE: (start.capital_province,)},
        )
        recipient = MOROCCO
        expected.update(start.africa)
    else:
        discarded.add(MOROCCO)
        prepared[COUNTRIES_FILE] = drop_block_entries(text, COUNTRIES_BLOCK, {MOROCCO})
        if start.policy in (MoroccoPolicy.CASTILE, MoroccoPolicy.GRANADA):
            recipient = CASTILE if start.policy is MoroccoPolicy.CASTILE else GRANADA
            prepared[COUNTRIES_FILE] = _grant(
                prepared[COUNTRIES_FILE], recipient, "own_control_integrated", IBERIAN_HOLDINGS
            )
        else:
            if (
                emirate is None
                or emirate.members != IBERIAN_HOLDINGS
                or emirate.capital not in expected
                or countries.first(emirate.tag) is not None
            ):
                message = "The Emirate needs its own unused tag and all four Iberian holdings"
                raise AfricanStartError(message)
            recipient = emirate.tag
            remaining = prepared[COUNTRIES_FILE]
            edits = Edits()
            edits.insert(_countries(remaining).close, country_records((emirate,)))
            prepared[COUNTRIES_FILE] = edits.apply(remaining)
    result = prune_regional_setup(
        prepared,
        discarded,
        pops_added,
        location_replacements=places,
        replacement_capitals=capitals,
        final_locations=final_locations,
        surviving_places=surviving_places,
    )
    _verify_ownership(result.texts[COUNTRIES_FILE], recipient, expected)
    return result


# The African realms (``rnw.african_realms``) -----------------------------------------------------
# A location off the realm's ground costs this much more than one on it, in the units of the
# habitability penalty (a farmland location of a good climate costs less than 100).
OFF_GROUND_PENALTY: Final[int] = 400
# A location on the wrong side of the realm's wish for the sea (a coast it does not want, or an
# inland one it needs).
SHORE_PENALTY: Final[int] = 150
# Pixels of distance from where the realm lay count this much (one per this many pixels) beside
# the mean habitability penalty of its holdings: the realm lies near its real place when the land
# serves, and the land decides when it does not.
_REALM_DISTANCE_DIVISOR: Final[int] = 4


@dataclass(frozen=True, slots=True)
class AfricanGround:
    """What the finished African land offers a reservation, by location key.

    ``terrain`` is (vegetation, climate, topography); ``shore`` the locations beside a sea (not a
    lake)."""

    capacity: Mapping[str, int]
    potential: Mapping[str, int]
    terrain: Mapping[str, tuple[str, str, str]]
    shore: frozenset[str]


@dataclass(frozen=True, slots=True)
class RealmDonors:
    """The land a realm owns in the installed 1337 start: its locations, and how many of them
    each ownership field of its record lists (core, integrated, conquered, in record order)."""

    keys: tuple[str, ...]
    fields: tuple[tuple[str, int], ...]


@dataclass(frozen=True, slots=True)
class RealmStart:
    """The generated holdings reserved for one African realm, by ownership field.

    ``fields`` lists the holdings each field of the realm's 1337 record is to name, the capital
    first. The realm's donors are the locations it owned, ``donor_capital`` its seat there.
    ``ground_permille`` and ``shore_permille`` are how much of the site stands on the ground the
    realm's profile asks for and on a sea shore. ``known_by`` are the countries that must know
    the province of the capital."""

    tag: str
    name: str
    capital: str
    fields: tuple[tuple[str, tuple[str, ...]], ...]
    donors: tuple[str, ...]
    donor_capital: str
    ground_permille: int
    shore_permille: int
    known_by: tuple[str, ...] = ()

    @property
    def africa(self) -> tuple[str, ...]:
        return tuple(key for _, keys in self.fields for key in keys)


def _terrain(ground: AfricanGround, key: str) -> tuple[str, str, str]:
    found = ground.terrain.get(key)
    if found is None:
        message = f"The generated African land has no terrain for {key}"
        raise AfricanStartError(message)
    return found


def _on_ground(profile: SiteProfile, terrain: tuple[str, str, str]) -> bool:
    _, climate, topography = terrain
    return (not profile.topographies or topography in profile.topographies) and (
        not profile.climates or climate in profile.climates
    )


def _site_penalties(
    profile: SiteProfile, ground: AfricanGround, keys: Collection[str]
) -> dict[str, int]:
    """What each location costs a realm for not being what its profile asks."""
    found: dict[str, int] = {}
    for key in keys:
        penalty = 0 if _on_ground(profile, _terrain(ground, key)) else OFF_GROUND_PENALTY
        beside_sea = key in ground.shore
        if (profile.shore is Shore.REQUIRED and not beside_sea) or (
            profile.shore is Shore.AVOIDED and beside_sea
        ):
            penalty += SHORE_PENALTY
        found[key] = penalty
    return found


def realm_site(
    profile: SiteProfile, ground: AfricanGround, holdings: Sequence[str]
) -> tuple[int, int]:
    """The share (permille) of ``holdings`` on the ground the profile asks for, and on a shore."""
    on = sum(_on_ground(profile, _terrain(ground, key)) for key in holdings)
    shore = sum(key in ground.shore for key in holdings)
    return on * PERMILLE // len(holdings), shore * PERMILLE // len(holdings)


def _suits(profile: SiteProfile, on_ground: int, on_shore: int) -> bool:
    return on_ground >= profile.ground_permille and (
        profile.shore is not Shore.REQUIRED or on_shore >= profile.shore_permille
    )


def _wants(profile: SiteProfile, count: int) -> str:
    """The realm's profile in words, for the message that says why no site was found."""
    ground: list[str] = []
    if profile.topographies:
        ground.append(" or ".join(sorted(profile.topographies)))
    if profile.climates:
        ground.append(f"{' or '.join(sorted(profile.climates))} climate")
    text = f"{profile.ground_permille // 10} % of its {count} holdings on {' and '.join(ground)}"
    if profile.shore is Shore.REQUIRED:
        text += f" and {profile.shore_permille // 10} % of them on a sea shore"
    return text


def _land_components(
    neighbours: Mapping[str, Sequence[tuple[int, int, str]]], limit: int
) -> list[list[str]]:
    """The connected components of the free land by routes of at most ``limit`` sea steps."""
    unseen = set(neighbours)
    found: list[list[str]] = []
    for start in sorted(neighbours):
        if start not in unseen:
            continue
        unseen.remove(start)
        component = [start]
        for key in component:
            for steps, _, other in neighbours[key]:
                if steps <= limit and other in unseen:
                    unseen.remove(other)
                    component.append(other)
        found.append(component)
    return found


def _piece_sizes(neighbours: Mapping[str, Sequence[tuple[int, int, str]]]) -> dict[str, int]:
    """The number of free locations in the stretch of land (no sea crossing) of each location."""
    return {
        key: len(component) for component in _land_components(neighbours, 0) for key in component
    }


def _realm_site(  # noqa: PLR0913 - the land, the realm, the ground and what is taken.
    africa: AfricanLand,
    row: RealmRow,
    origins: Mapping[str, Point],
    *,
    reserved: Collection[str],
    ground: AfricanGround,
    count: int,
) -> tuple[tuple[str, ...], int, int]:
    """Grow the best site for the realm; the holdings and how well the ground suits.

    Every location that stands on the realm's ground is tried as the seed of a holding of
    ``count`` locations, grown as Morocco's is (habitable ground, cohesion). The sites that meet
    the profile compete on their mean habitability penalty and on how far their seed lies from
    where the realm lay. Land joined without a sea crossing is preferred to land that needs one. No
    site that meets the profile is an ``AfricanStartError``, never a smaller or poorer realm."""
    profile = row.profile
    available = africa.points.keys() - reserved
    distance = {
        key: min(_distance(africa.points[key], point, africa.width) for point in origins.values())
        for key in available
    }
    neighbours: dict[str, list[tuple[int, int, str]]] = {key: [] for key in available}
    reaches = {0}
    for route in africa.routes:
        if route.first in available and route.second in available:
            reaches.add(route.sea_steps)
            neighbours[route.first].append((route.sea_steps, route.cost, route.second))
            neighbours[route.second].append((route.sea_steps, route.cost, route.first))
    site = _site_penalties(profile, ground, available)
    pieces = _piece_sizes(neighbours)
    seeds = sorted(
        key
        for key in available
        if _on_ground(profile, _terrain(ground, key))
        and (profile.shore is not Shore.REQUIRED or key in ground.shore)
    )
    largest = 0
    best_ground = best_shore = -1
    for limit in sorted(reaches):
        components = _land_components(neighbours, limit)
        largest = max(largest, *(len(component) for component in components), 0)
        roomy = {key for component in components if len(component) >= count for key in component}
        winner: tuple[int, int, str] | None = None
        chosen: tuple[str, ...] = ()
        for seed in (key for key in seeds if key in roomy):
            added = tuple(
                _habitable_holdings(
                    africa.points,
                    africa.width,
                    neighbours,
                    distance,
                    anchor=seed,
                    limit=limit,
                    count=count,
                    capacity=ground.capacity,
                    potential=ground.potential,
                    target_capacity=row.target_capacity,
                    site=site,
                    pieces=pieces,
                )
            )
            if len(added) != count:
                continue
            on_ground, on_shore = realm_site(profile, ground, added)
            best_ground, best_shore = max(best_ground, on_ground), max(best_shore, on_shore)
            if not _suits(profile, on_ground, on_shore):
                continue
            penalty = sum(
                _habitability_penalty(key, ground.capacity, ground.potential, row.target_capacity)
                + site[key]
                for key in added
            )
            cost = penalty // count + math.isqrt(distance[seed]) // _REALM_DISTANCE_DIVISOR
            if winner is None or (cost, distance[seed], seed) < winner:
                winner = (cost, distance[seed], seed)
                chosen = added
        if winner is not None:
            on_ground, on_shore = realm_site(profile, ground, chosen)
            return chosen, on_ground, on_shore
    if len(available) < count:
        message = (
            f"{row.name} needs {count} connected locations in Africa, "
            f"but only {len(available)} are left after Morocco and the Mamluks"
        )
    elif largest < count:
        message = (
            f"{row.name} needs {count} connected locations in Africa, "
            f"but the largest connected stretch of free land has {largest}"
        )
    else:
        message = (
            f"{row.name} needs a site with {_wants(profile, count)}; "
            f"the best that the generated Africa offers has "
            f"{max(best_ground, 0) // 10} % on that ground"
        )
        if profile.shore is Shore.REQUIRED:
            message += f" and {max(best_shore, 0) // 10} % on a shore"
    raise AfricanStartError(message)


def realm_donors(text: str, row: RealmRow, *, check_holdings: bool = True) -> RealmDonors:
    """The land ``row``'s realm owns in the installed start; ``check_holdings`` checks 1337's."""
    block = _countries(text).block(row.tag)
    if block is None:
        message = f"The installed start is missing {row.name} ({row.tag})"
        raise AfricanStartError(message)
    seen: set[str] = set()
    fields: list[tuple[str, int]] = []
    for entry in block.entries:
        if entry.key in OWNED_LOCATIONS and isinstance(entry.value, Block):
            words = [w.value for w in entry.value.words() if isinstance(w.value, str)]
            fresh = [word for word in dict.fromkeys(words) if word not in seen]
            if fresh:
                fields.append((entry.key, len(fresh)))
                seen.update(fresh)
    bad_count = len(seen) != row.holdings if check_holdings else not seen
    if bad_count or row.capital not in seen:
        message = (
            f"{row.name} should hold {row.holdings} locations with {row.capital} among them "
            f"in the installed start, not {len(seen)}"
        )
        raise AfricanStartError(message)
    return RealmDonors(tuple(sorted(seen)), tuple(fields))


def reserve_realm(  # noqa: PLR0913 - the table row, finished geography and what is taken.
    africa: AfricanLand,
    row: RealmRow,
    original: Mapping[str, Point],
    donors: RealmDonors,
    *,
    reserved: Collection[str],
    ground: AfricanGround,
) -> RealmStart:
    """Reserve connected generated holdings for ``row``'s realm, as many as it owned.

    The site is grown on habitable ground of the realm's profile near where it lay
    (``_realm_site``), or for a realm with ``faces`` from those places, as Morocco's is. The
    capital is the holding nearest the vanilla seat (on a shore where the realm needs one), and
    the holdings are named in the realm's ownership fields in the vanilla proportion, the nearest
    to the seat first. Raises ``AfricanStartError`` when the world has no such site."""
    missing = {row.capital, *donors.keys, *row.faces} - original.keys()
    if missing:
        message = f"Missing original locations of {row.name}: {', '.join(sorted(missing))}"
        raise AfricanStartError(message)
    count = len(donors.keys)
    if africa.width <= 0:
        message = f"{row.name} requires generated Africa"
        raise AfricanStartError(message)
    if row.faces:
        owned = africa.holdings(
            {key: original[key] for key in row.faces},
            count,
            reserved=reserved,
            capacity=ground.capacity,
            potential=ground.potential,
            target_capacity=row.target_capacity,
        )
        on_ground, on_shore = realm_site(row.profile, ground, owned)
    else:
        owned, on_ground, on_shore = _realm_site(
            africa,
            row,
            {key: original[key] for key in donors.keys},
            reserved=reserved,
            ground=ground,
            count=count,
        )
    seats = [key for key in owned if row.profile.shore is not Shore.REQUIRED or key in ground.shore]
    capital = _pick_capital(
        africa,
        original[row.capital],
        seats,
        capacity=ground.capacity,
        target_capacity=row.target_capacity,
    )
    nearest = sorted(
        (key for key in owned if key != capital),
        key=lambda key: (_distance(africa.points[key], original[row.capital], africa.width), key),
    )
    ranked = [capital, *nearest]
    fields: list[tuple[str, tuple[str, ...]]] = []
    start = 0
    for name, size in donors.fields:
        fields.append((name, tuple(ranked[start : start + size])))
        start += size
    return RealmStart(
        row.tag,
        row.name,
        capital,
        tuple(fields),
        donors.keys,
        row.capital,
        on_ground,
        on_shore,
        row.known_by,
    )


def prepare_realm_start(
    start: RealmStart, text: str, removed: set[str], final_locations: set[str]
) -> str:
    """Add the realm's new holdings to its 1337 record before the original land is pruned."""
    new_land = start.africa
    if (
        len(set(new_land)) != len(new_land)
        or set(new_land) & removed
        or set(new_land) - final_locations
        or start.capital not in new_land
    ):
        message = (
            f"{start.name} needs distinct new holdings that exist, with its capital among them"
        )
        raise AfricanStartError(message)
    for field, keys in start.fields:
        text = _grant(text, start.tag, field, keys)
    return text


def verify_realm_start(start: RealmStart, text: str) -> None:
    """The realm owns exactly its holdings, no other country owns one, and its capital is new."""
    _verify_ownership(text, start.tag, set(start.africa))
    record = _countries(text).block(start.tag)
    capital = record.first("capital") if record is not None else None
    if capital is None or capital.value != start.capital:
        message = f"The 1337 capital of {start.tag} must be {start.capital}"
        raise AfricanStartError(message)
