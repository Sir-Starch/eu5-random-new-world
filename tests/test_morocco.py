"""The African start keeps the Iberian conquests under the chosen owner."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from rnw.eu5_africa_start import (
    AFRICAN_HOLDINGS,
    COUNTRIES_BLOCK,
    COUNTRIES_FILE,
    IBERIAN_HOLDINGS,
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
