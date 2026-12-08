"""The African start keeps the Iberian conquests under the chosen owner."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from rnw.african_realms import IBERIAN_HOLDINGS
from rnw.eu5_africa_start import (
    AFRICAN_HOLDINGS,
    COUNTRIES_BLOCK,
    COUNTRIES_FILE,
    SEA_REACH,
    AfricanLand,
    AfricanStartError,
    algeciras,
    apply_morocco_start,
    plan_morocco,
)
from rnw.eu5_nw_export import (
    _apply_african_shore_votes,  # pyright: ignore[reportPrivateUsage]
)
from rnw.eu5_rewrite import owned_locations
from rnw.history_model import Route
from rnw.loc_keys import KeySpace
from rnw.model import CellClass
from rnw.pdx import parse
from rnw.settings import MoroccoPolicy

AFRICA = {f"loc_{i:03d}": (i + 5, 4) for i in range(110)}
ROUTES = tuple(Route(f"loc_{i:03d}", f"loc_{i + 1:03d}") for i in range(109))
LAND = AfricanLand(AFRICA, 1000, ROUTES)
ORIGINAL = dict.fromkeys(IBERIAN_HOLDINGS, (4, 4)) | {"fez": (12, 4)}
SETUP = f"""countries = {{ countries = {{
    CAS = {{ capital = toledo own_control_core = {{ toledo }} }}
    GRA = {{ capital = granada own_control_core = {{ granada }} }}
    MOR = {{
        capital = fez
        own_control_core = {{ fez {" ".join(IBERIAN_HOLDINGS)} }}
        government = {{ type = monarchy ruler = ruler_mor }}
    }}
}}
}}
"""


def test_reservation_uses_passable_candidates_and_wraps_distance() -> None:
    points = AFRICA | {"at_wrap": (4, 998), "isolated": (4, 4)}
    routes = (*ROUTES, Route("at_wrap", "loc_000"))
    start = plan_morocco(AfricanLand(points, 1000, routes), ORIGINAL)
    assert start.policy is MoroccoPolicy.RESTORE
    assert len(start.africa) == AFRICAN_HOLDINGS
    assert "at_wrap" in start.africa
    assert "isolated" not in start.africa
    assert start.capital == "loc_007"
    assert "loc_109" not in start.africa
    reverse = AfricanLand(dict(reversed(tuple(points.items()))), 1000, routes[::-1])
    assert plan_morocco(reverse, ORIGINAL) == start


def test_reservation_grows_from_a_passable_iberian_border() -> None:
    grounded = replace(LAND, borders=(("loc_109", "gibraltar", 0), ("loc_000", "ronda", 1)))
    start = plan_morocco(grounded, ORIGINAL)
    assert start.africa[0] == "loc_109"
    assert set(start.africa) == {f"loc_{i:03d}" for i in range(24, 110)}


def test_reservation_requires_enough_land_for_the_exact_holdings() -> None:
    with pytest.raises(AfricanStartError, match="requires 86 passable locations"):
        _ = plan_morocco(AfricanLand({"tiny": (8, 4)}, 1000, ()), ORIGINAL)


@pytest.mark.parametrize("policy", list(MoroccoPolicy))
def test_policy_has_one_iberian_owner_and_never_changes_its_population(
    policy: MoroccoPolicy,
) -> None:
    start = plan_morocco(LAND, ORIGINAL, policy)
    if policy is MoroccoPolicy.RESTORE:
        start = replace(start, capital_province="province_of_morocco")
    emirate = algeciras(42, frozenset({"MOR", "CAS", "GRA"}), KeySpace(set()), frozenset())
    texts = {
        COUNTRIES_FILE: SETUP,
        "05_characters.txt": "character_db = { ruler_mor = { tag = MOR birth = fez } }",
        "06_pops.txt": "locations = { algeciras = { define_pop = { culture = andalusi } } }",
        "12_diplomacy.txt": "diplomacy_manager = { rival = { first = CAS second = MOR } }",
    }
    result = apply_morocco_start(
        start,
        texts,
        {"fez"},
        {},
        location_replacements={"fez": "loc_033"},
        final_locations={*ORIGINAL.keys() - {"fez"}, "granada", "toledo", *AFRICA},
        replacement_capitals={},
        emirate=emirate if policy is MoroccoPolicy.EMIRATE else None,
    )
    countries = parse(result.texts[COUNTRIES_FILE]).block(*COUNTRIES_BLOCK)
    assert countries is not None
    recipient = {
        MoroccoPolicy.RESTORE: "MOR",
        MoroccoPolicy.EMIRATE: emirate.tag,
        MoroccoPolicy.CASTILE: "CAS",
        MoroccoPolicy.GRANADA: "GRA",
    }[policy]
    country = countries.block(recipient)
    assert country is not None
    expected = {
        MoroccoPolicy.RESTORE: {*IBERIAN_HOLDINGS, *start.africa},
        MoroccoPolicy.EMIRATE: set(IBERIAN_HOLDINGS),
        MoroccoPolicy.CASTILE: {*IBERIAN_HOLDINGS, "toledo"},
        MoroccoPolicy.GRANADA: {*IBERIAN_HOLDINGS, "granada"},
    }[policy]
    assert owned_locations(country) == expected
    assert result.texts["06_pops.txt"] == texts["06_pops.txt"]
    assert countries.block("GRA") is not None
    if policy is MoroccoPolicy.GRANADA:
        assert (capital := country.first("capital")) is not None
        assert capital.value == "granada"
        assert (integrated := country.block("own_control_integrated")) is not None
        assert [word.value for word in integrated.words()] == list(IBERIAN_HOLDINGS)
    if policy is MoroccoPolicy.RESTORE:
        assert "MOR" not in result.removed_ids
        assert (castile := countries.block("CAS")) is not None
        assert (discoveries := castile.block("discovered_provinces")) is not None
        assert [word.value for word in discoveries.words()] == [start.capital_province]
        assert f"capital = {start.capital}" in result.texts[COUNTRIES_FILE]
        assert "ruler = ruler_mor" in result.texts[COUNTRIES_FILE]
        assert f"birth = {start.capital}" in result.texts["05_characters.txt"]
    else:
        assert "MOR" in result.removed_ids
        assert "ruler_mor" in result.removed_ids
        assert "second = MOR" not in result.texts["12_diplomacy.txt"]


def test_a_forged_reservation_cannot_take_a_vanilla_holding() -> None:
    start = plan_morocco(LAND, ORIGINAL)
    bad = replace(start, africa=("ronda", *start.africa[1:]))
    with pytest.raises(AfricanStartError, match="86 distinct new African holdings"):
        _ = apply_morocco_start(
            bad,
            {COUNTRIES_FILE: SETUP},
            {"fez"},
            {},
            location_replacements={},
            final_locations={*IBERIAN_HOLDINGS, *AFRICA},
            replacement_capitals={},
        )


def test_habitable_reservation_avoids_desert_while_legacy_path_stays_unchanged() -> None:
    points: dict[str, tuple[int, int]] = {"hub": (10, 22)}
    routes: list[Route] = []
    capacity: dict[str, int] = {"hub": 125_000}
    potential: dict[str, int] = {"hub": 800}
    # Desert block closer to Iberia (x in 2..5) than green block (x in 40..43).
    for r in range(22):
        for c in range(4):
            d_key = f"d_{r:02d}_{c}"
            points[d_key] = (10 + r, 2 + c)
            capacity[d_key] = 10_000
            potential[d_key] = 100
            if c > 0:
                routes.append(Route(f"d_{r:02d}_{c - 1}", d_key))
            if r > 0:
                routes.append(Route(f"d_{r - 1:02d}_{c}", d_key))

            g_key = f"g_{r:02d}_{c}"
            points[g_key] = (10 + r, 40 + c)
            capacity[g_key] = 125_000
            potential[g_key] = 850
            if c > 0:
                routes.append(Route(f"g_{r:02d}_{c - 1}", g_key))
            if r > 0:
                routes.append(Route(f"g_{r - 1:02d}_{c}", g_key))
    routes.extend((Route("hub", "d_00_3"), Route("hub", "g_00_0")))
    land = AfricanLand(points, 1000, tuple(routes))

    legacy = plan_morocco(land, ORIGINAL)
    assert len(legacy.africa) == AFRICAN_HOLDINGS
    assert sum(key.startswith("d_") for key in legacy.africa) == 85
    assert legacy.capital.startswith("d_")

    habitable = plan_morocco(land, ORIGINAL, capacity=capacity, potential=potential)
    assert len(habitable.africa) == AFRICAN_HOLDINGS
    assert sum(key.startswith("g_") for key in habitable.africa) == 85
    assert capacity[habitable.capital] == 125_000


def test_habitable_border_anchor_prefers_fertile_crossing_over_closer_desert() -> None:
    points = AFRICA | {"desert_gate": (6, 4), "green_gate": (10, 4)}
    routes = (*ROUTES, Route("desert_gate", "loc_000"), Route("green_gate", "loc_109"))
    borders = (("desert_gate", "gibraltar", 0), ("green_gate", "ronda", 0))
    land = AfricanLand(points, 1000, routes, borders)
    capacity = dict.fromkeys(points, 125_000) | {"desert_gate": 10_000}
    potential = dict.fromkeys(points, 800) | {"desert_gate": 100}

    legacy = plan_morocco(land, ORIGINAL)
    assert legacy.africa[0] == "desert_gate"

    habitable = plan_morocco(land, ORIGINAL, capacity=capacity, potential=potential)
    assert habitable.africa[0] == "green_gate"


def _strait_land(
    sea_steps: int, isle_rows: int = 5
) -> tuple[AfricanLand, dict[str, int], dict[str, int]]:
    """A green mainland joined by land to a long desert, and a green island nearer Iberia across a
    strait of ``sea_steps`` wet cells (with ``isle_rows`` rows of six locations)."""
    points: dict[str, tuple[int, int]] = {}
    routes: list[Route] = []
    capacity: dict[str, int] = {}
    potential: dict[str, int] = {}

    def block(name: str, row0: int, rows: int, *, green: bool) -> None:
        for r in range(rows):
            for c in range(6):
                key = f"{name}_{r:02d}_{c}"
                points[key] = (row0 + r, 4 + c)
                capacity[key] = 125_000 if green else 10_000
                potential[key] = 850 if green else 100
                if c:
                    routes.append(Route(f"{name}_{r:02d}_{c - 1}", key))
                if r:
                    routes.append(Route(f"{name}_{r - 1:02d}_{c}", key))

    block("isle", 5, isle_rows, green=True)
    block("main", 11, 5, green=True)
    block("waste", 16, 10, green=False)
    for c in range(6):
        routes.append(Route(f"main_04_{c}", f"waste_00_{c}"))
        routes.append(Route(f"isle_{isle_rows - 1:02d}_{c}", f"main_00_{c}", sea_steps=sea_steps))
    return AfricanLand(points, 1000, tuple(routes)), capacity, potential


def test_habitable_reservation_crosses_a_strait_to_a_good_island_before_poor_land() -> None:
    land, capacity, potential = _strait_land(1)
    habitable = plan_morocco(land, ORIGINAL, capacity=capacity, potential=potential)
    assert len(habitable.africa) == AFRICAN_HOLDINGS
    assert sum(key.startswith("isle_") for key in habitable.africa) == 30
    assert sum(key.startswith("main_") for key in habitable.africa) == 30
    assert sum(key.startswith("waste_") for key in habitable.africa) == 26

    legacy = plan_morocco(land, ORIGINAL)
    assert not any(key.startswith("isle_") for key in legacy.africa)


def test_habitable_reservation_does_not_cross_more_wet_cells_than_the_reach() -> None:
    land, capacity, potential = _strait_land(SEA_REACH + 1)
    habitable = plan_morocco(land, ORIGINAL, capacity=capacity, potential=potential)
    assert not any(key.startswith("isle_") for key in habitable.africa)
    assert sum(key.startswith("waste_") for key in habitable.africa) == 56


def test_a_crossing_prefers_an_island_of_three_locations_to_an_islet() -> None:
    land, capacity, potential = _strait_land(1, isle_rows=1)
    points = {**land.points, "islet": (5, 20)}
    routes = (*land.routes, Route("islet", "main_00_0", sea_steps=1))
    capacity["islet"] = 125_000
    potential["islet"] = 850
    land = AfricanLand(points, land.width, routes)
    # The 30 mainland and the island's 6 locations are cheaper than anything else; the islet, one
    # location by itself, comes last of the green ground and loses to the cost of its crossing.
    origin = dict.fromkeys(IBERIAN_HOLDINGS, (4, 4))
    holding = land.holdings(origin, 36, capacity=capacity, potential=potential)
    assert "islet" not in holding
    assert sum(key.startswith("isle_") for key in holding) == 6


def test_african_shore_votes_anchor_maghreb_and_replace_dry_sinai_border_votes() -> None:
    keys = ["marbella", "algeciras", "gibraltar", "ronda", "alexandria", "el_arish", "jeddah"]
    donor_points = np.array(
        [
            [2764, 7459],
            [2780, 7440],
            [2781, 7447],
            [2753, 7451],
            [3102, 9043],
            [3104, 9243],
            [3665, 9484],
        ],
        dtype=np.int64,
    )
    attributes = {
        "marbella": {"climate": "mediterranean", "vegetation": "grasslands"},
        "alexandria": {"climate": "mediterranean", "vegetation": "farmland"},
        "el_arish": {"climate": "arid", "vegetation": "desert"},
        "jeddah": {"climate": "arid", "vegetation": "desert"},
    }
    # 0: Morocco landing shore, 1: Sinai contact cell, 2: Nile Delta inland,
    # 3: Red Sea South touching Jeddah, 4: deep Sahara (> 440 px from both shores).
    centroids = np.array(
        [
            [2820, 7440],
            [3140, 9240],
            [3160, 8920],
            [3680, 9460],
            [4500, 8200],
        ],
        dtype=np.int64,
    )
    votes: dict[int, tuple[int, int]] = {
        1: (keys.index("el_arish"), 1000),
        3: (keys.index("jeddah"), 1000),
    }
    _apply_african_shore_votes(
        keys,
        width=16_384,
        col_offset=0,
        classes=(CellClass.LAND,) * 5,
        centroids=centroids,
        africa_cells=[0, 1, 2, 3, 4],
        donor_points=donor_points,
        attributes=attributes,
        votes=votes,
    )
    assert votes[0] == (keys.index("marbella"), 900)
    assert votes[1][0] == keys.index("alexandria")
    assert votes[2][0] == keys.index("alexandria")
    assert votes[2][1] > 0
    assert votes[3] == (keys.index("jeddah"), 1000)
    assert 4 not in votes


def test_african_shore_votes_scale_maghreb_reach_when_cells_are_sparse() -> None:
    keys = ["marbella", "algeciras", "gibraltar", "ronda"]
    donor_points = np.array(
        [[2764, 7459], [2780, 7440], [2781, 7447], [2753, 7451]],
        dtype=np.int64,
    )
    attributes = {"marbella": {"climate": "mediterranean", "vegetation": "grasslands"}}
    # 140 African land cells stepped 5 px south each from [3200, 7450], plus one deep Sahara cell
    # far beyond the scaled outer limit: 140th cell sits at 695 px (> 440 px).
    centroids = np.array(
        [[3200 + 5 * i, 7450] for i in range(140)] + [[4600, 7450]],
        dtype=np.int64,
    )
    votes: dict[int, tuple[int, int]] = {}
    _apply_african_shore_votes(
        keys,
        width=16_384,
        col_offset=0,
        classes=(CellClass.LAND,) * len(centroids),
        centroids=centroids,
        africa_cells=list(range(len(centroids))),
        donor_points=donor_points,
        attributes=attributes,
        votes=votes,
    )
    assert votes[0] == (0, 900)
    assert votes[139][0] == 0
    assert votes[139][1] > 0
    assert 140 not in votes
