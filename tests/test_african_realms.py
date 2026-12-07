"""An African realm kept on generated land: its site, its holdings and its record in the setup."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from rnw import african_realms
from rnw.african_realms import RealmRow, Shore, SiteProfile
from rnw.content_decisions import REASONS, REGIONAL_TABLE, Decision, realm_keys, realm_table
from rnw.eu5_africa_start import (
    COUNTRIES_FILE,
    AfricanGround,
    AfricanLand,
    AfricanStartError,
    RealmDonors,
    prepare_realm_start,
    realm_donors,
    realm_site,
    reserve_realm,
    verify_realm_start,
)
from rnw.eu5_nw_export import (
    ComposedStart,
    _holding_knowledge,  # pyright: ignore[reportPrivateUsage]
)
from rnw.eu5_remap import GeographicRemap
from rnw.eu5_rewrite import owned_locations, prune_regional_setup
from rnw.history_model import Route
from rnw.pdx import parse
from rnw.settings import SettingsError, build_settings

if TYPE_CHECKING:
    from collections.abc import Mapping

type Terrain = tuple[str, str, str]
HIGH: Terrain = ("grasslands", "continental", "mountains")
LOW: Terrain = ("farmland", "tropical", "flatland")
WIDTH = 10_000

HIGHLAND = SiteProfile(
    topographies=frozenset({"hills", "plateau", "mountains"}),
    ground_permille=700,
    shore=Shore.AVOIDED,
)
COAST = SiteProfile(
    climates=frozenset({"tropical"}),
    ground_permille=600,
    shore=Shore.REQUIRED,
    shore_permille=500,
)
ETHIOPIA = RealmRow("ETH", "Ethiopia", "ankober", 6, 40_000, HIGHLAND)
KILWA = RealmRow("ZAN", "Kilwa", "kilwa_kisiwani", 5, 30_000, COAST)


def _grid(
    rows: int, columns: int, kind: Mapping[tuple[int, int], Terrain], *, top: int = 0
) -> tuple[AfricanLand, AfricanGround]:
    """A land of ``rows`` x ``columns`` locations, four-connected, 100 px apart; the terrain of
    a location is in ``kind`` (flat tropical land where it names none)."""
    points: dict[str, tuple[int, int]] = {}
    routes: list[Route] = []
    terrain: dict[str, tuple[str, str, str]] = {}
    for row in range(rows):
        for column in range(columns):
            key = f"loc_{row:02d}_{column:02d}"
            points[key] = (top + row * 100, column * 100)
            terrain[key] = kind.get((row, column), LOW)
            if column:
                routes.append(Route(f"loc_{row:02d}_{column - 1:02d}", key))
            if row:
                routes.append(Route(f"loc_{row - 1:02d}_{column:02d}", key))
    ground = AfricanGround(
        capacity=dict.fromkeys(points, 60_000),
        potential=dict.fromkeys(points, 800),
        terrain=terrain,
        shore=frozenset(key for key in points if key.startswith("loc_00") or key.endswith("_00")),
    )
    return AfricanLand(points, WIDTH, tuple(routes)), ground


def _donors(row: RealmRow, *fields: tuple[str, int]) -> RealmDonors:
    keys = tuple(f"old_{row.tag.lower()}_{i}" for i in range(row.holdings))
    return RealmDonors(keys, tuple(fields))


def _origin(row: RealmRow, donors: RealmDonors, at: tuple[int, int]) -> dict[str, tuple[int, int]]:
    return dict.fromkeys(donors.keys, at) | {row.capital: at}


def test_the_realm_is_reserved_on_its_ground_even_where_the_nearer_land_is_another() -> None:
    # The realm lay in the south-west; the highland is a block in the north-east.
    highland = {(r, c): HIGH for r in range(8, 12) for c in range(8, 12)}
    land, ground = _grid(14, 14, highland)
    donors = _donors(ETHIOPIA, ("own_control_core", 4), ("own_control_integrated", 2))
    start = reserve_realm(
        land,
        ETHIOPIA,
        _origin(ETHIOPIA, donors, (1300, 100)),
        donors,
        reserved=(),
        ground=ground,
    )
    assert len(start.africa) == len(set(start.africa)) == 6
    assert all(ground.terrain[key] == HIGH for key in start.africa)
    assert start.ground_permille == 1000
    assert start.capital == start.fields[0][1][0]
    assert [(name, len(keys)) for name, keys in start.fields] == [
        ("own_control_core", 4),
        ("own_control_integrated", 2),
    ]
    assert (start.tag, start.donor_capital, start.donors) == ("ETH", "ankober", donors.keys)
    # A connected holding: every location has a neighbour in it.
    assert all(
        any(
            (a, b) in {(route.first, route.second), (route.second, route.first)}
            for route in land.routes
            for b in start.africa
            if a != b
        )
        for a in start.africa
    )


def test_the_realm_keeps_near_its_real_place_when_the_ground_serves_everywhere() -> None:
    land, ground = _grid(12, 12, {(r, c): HIGH for r in range(12) for c in range(12)})
    donors = _donors(ETHIOPIA, ("own_control_core", 6))
    near_origin = reserve_realm(
        land,
        ETHIOPIA,
        _origin(ETHIOPIA, donors, (100, 100)),
        donors,
        reserved=(),
        ground=ground,
    )
    far_origin = reserve_realm(
        land,
        ETHIOPIA,
        _origin(ETHIOPIA, donors, (1000, 1000)),
        donors,
        reserved=(),
        ground=ground,
    )
    assert all(
        land.points[key][0] < 600 and land.points[key][1] < 600 for key in near_origin.africa
    )
    assert all(land.points[key][0] > 500 and land.points[key][1] > 500 for key in far_origin.africa)


def test_what_other_countries_took_is_not_available() -> None:
    land, ground = _grid(6, 6, {(r, c): HIGH for r in range(6) for c in range(6)})
    donors = _donors(ETHIOPIA, ("own_control_core", 6))
    origin = _origin(ETHIOPIA, donors, (0, 0))
    free = reserve_realm(land, ETHIOPIA, origin, donors, reserved=(), ground=ground)
    taken = reserve_realm(land, ETHIOPIA, origin, donors, reserved=free.africa, ground=ground)
    assert not set(free.africa) & set(taken.africa)


def test_a_realm_that_needs_the_sea_takes_a_shore_and_its_capital_stands_on_it() -> None:
    land, ground = _grid(10, 10, {})
    donors = _donors(KILWA, ("own_control_core", 3), ("own_control_integrated", 2))
    start = reserve_realm(
        land,
        KILWA,
        _origin(KILWA, donors, (900, 900)),
        donors,
        reserved=(),
        ground=ground,
    )
    assert start.shore_permille >= KILWA.profile.shore_permille
    assert start.capital in ground.shore
    assert realm_site(KILWA.profile, ground, start.africa) == (
        start.ground_permille,
        start.shore_permille,
    )


def test_the_site_is_the_same_whatever_the_order_the_land_is_given_in() -> None:
    highland = {(r, c): HIGH for r in range(3, 9) for c in range(3, 9)}
    land, ground = _grid(12, 12, highland)
    donors = _donors(ETHIOPIA, ("own_control_core", 6))
    origin = _origin(ETHIOPIA, donors, (0, 0))
    expected = reserve_realm(land, ETHIOPIA, origin, donors, reserved=(), ground=ground)
    reverse = AfricanLand(dict(reversed(tuple(land.points.items()))), land.width, land.routes[::-1])
    assert reserve_realm(reverse, ETHIOPIA, origin, donors, reserved=(), ground=ground) == expected


def test_no_site_for_the_profile_stops_the_world_and_names_the_realm_and_the_ground() -> None:
    land, ground = _grid(10, 10, {})  # not one highland location
    donors = _donors(ETHIOPIA, ("own_control_core", 6))
    with pytest.raises(
        AfricanStartError, match=r"Ethiopia needs a site with 70 % of its 6 holdings"
    ):
        _ = reserve_realm(
            land, ETHIOPIA, _origin(ETHIOPIA, donors, (0, 0)), donors, reserved=(), ground=ground
        )
    scattered = {(r, c): HIGH for r in range(0, 10, 2) for c in range(0, 10, 2)}
    land, ground = _grid(10, 10, scattered)
    with pytest.raises(
        AfricanStartError, match=r"holdings on hills or mountains or plateau;"
    ) as error:
        _ = reserve_realm(
            land, ETHIOPIA, _origin(ETHIOPIA, donors, (0, 0)), donors, reserved=(), ground=ground
        )
    assert "% on that ground" in str(error.value)


def test_a_realm_that_needs_a_shore_fails_where_the_sea_is_too_far() -> None:
    land, ground = _grid(10, 10, {})
    inland = AfricanGround(ground.capacity, ground.potential, ground.terrain, frozenset())
    donors = _donors(KILWA, ("own_control_core", 5))
    with pytest.raises(AfricanStartError, match=r"Kilwa needs a site with 60 % of its 5 holdings"):
        _ = reserve_realm(
            land, KILWA, _origin(KILWA, donors, (0, 0)), donors, reserved=(), ground=inland
        )


def test_too_little_free_land_is_told_as_a_size_problem() -> None:
    land, ground = _grid(2, 2, {(r, c): HIGH for r in range(2) for c in range(2)})
    donors = _donors(ETHIOPIA, ("own_control_core", 6))
    with pytest.raises(
        AfricanStartError, match=r"needs 6 connected locations in Africa, but only 4"
    ):
        _ = reserve_realm(
            land, ETHIOPIA, _origin(ETHIOPIA, donors, (0, 0)), donors, reserved=(), ground=ground
        )
    big, ground = _grid(3, 3, {(r, c): HIGH for r in range(3) for c in range(3)})
    split = AfricanLand(
        big.points,
        big.width,
        tuple(route for route in big.routes if "loc_01" not in (route.first[:6], route.second[:6])),
    )
    with pytest.raises(AfricanStartError, match=r"largest connected stretch of free land has 3"):
        _ = reserve_realm(
            split, ETHIOPIA, _origin(ETHIOPIA, donors, (0, 0)), donors, reserved=(), ground=ground
        )


def test_water_is_crossed_only_when_the_land_alone_cannot_hold_the_realm() -> None:
    points = {f"east_{i}": (i * 100, 5000) for i in range(4)} | {
        f"west_{i}": (i * 100, 0) for i in range(8)
    }
    routes = tuple(Route(f"east_{i}", f"east_{i + 1}") for i in range(3)) + tuple(
        Route(f"west_{i}", f"west_{i + 1}") for i in range(7)
    )
    ground = AfricanGround(
        dict.fromkeys(points, 60_000),
        dict.fromkeys(points, 800),
        dict.fromkeys(points, HIGH),
        frozenset(),
    )
    donors = _donors(ETHIOPIA, ("own_control_core", 6))
    origin = _origin(ETHIOPIA, donors, (0, 5000))
    # The eastern island is nearer to where the realm lay but has four locations.
    start = reserve_realm(
        AfricanLand(points, WIDTH, routes), ETHIOPIA, origin, donors, reserved=(), ground=ground
    )
    assert all(key.startswith("west_") for key in start.africa)
    joined = AfricanLand(points, WIDTH, (*routes, Route("east_3", "west_0", sea_steps=1)))
    start = reserve_realm(joined, ETHIOPIA, origin, donors, reserved=(), ground=ground)
    assert len(start.africa) == 6


def test_the_table_rows_are_the_realms_in_the_order_of_the_reservation() -> None:
    assert [row.tag for row in african_realms.REALMS] == ["MOR", "ETH", "ZAN", "MAL"]
    assert african_realms.REALM_TAGS == ("ETH", "MAL", "MOR", "ZAN")
    assert [row.tag for row in african_realms.offered("vanilla")] == ["ETH", "ZAN", "MAL"]
    assert [row.tag for row in african_realms.offered("1444")] == ["MOR", "ETH", "ZAN", "MAL"]
    assert {row.tag: row.holdings for row in african_realms.REALMS} == {
        "MOR": 47,
        "ETH": 45,
        "ZAN": 21,
        "MAL": 21,
    }


SETUP = """countries = { countries = {
    ETH = {
        own_control_core = { ankober lalibela gonder }
        own_control_integrated = { axum }
        own_control_conquered = { harar }
        our_cores_conquered_by_others = { zula }
        capital = ankober
        government = { type = monarchy ruler = eth_ruler }
    }
    IFA = { own_control_core = { zeila } capital = zeila }
    MAM = { own_control_core = { cairo } capital = cairo }
    CAS = { own_control_core = { toledo } capital = toledo }
}
}
"""


def _row(holdings: int) -> RealmRow:
    return RealmRow("ETH", "Ethiopia", "ankober", holdings, 40_000, HIGHLAND)


def test_the_donors_are_the_land_the_realm_owns_with_its_fields_in_record_order() -> None:
    donors = realm_donors(SETUP, _row(5))
    assert donors.keys == ("ankober", "axum", "gonder", "harar", "lalibela")
    assert donors.fields == (
        ("own_control_core", 3),
        ("own_control_integrated", 1),
        ("own_control_conquered", 1),
    )


@pytest.mark.parametrize("holdings", [4, 6])
def test_a_realm_that_no_longer_owns_what_the_table_says_is_refused(holdings: int) -> None:
    with pytest.raises(AfricanStartError, match=r"should hold .* locations with ankober"):
        _ = realm_donors(SETUP, _row(holdings))


def test_a_missing_realm_is_refused() -> None:
    with pytest.raises(AfricanStartError, match="missing Ethiopia"):
        _ = realm_donors(SETUP.replace("ETH =", "EXX ="), _row(5))


def test_the_new_holdings_replace_the_old_ones_in_the_realms_own_record() -> None:
    land, ground = _grid(10, 10, {(r, c): HIGH for r in range(10) for c in range(10)})
    donors = realm_donors(SETUP, _row(5))
    origin = _origin(_row(5), donors, (0, 0)) | dict.fromkeys(donors.keys, (0, 0))
    start = reserve_realm(land, _row(5), origin, donors, reserved=(), ground=ground)
    removed = {"ankober", "lalibela", "gonder", "axum", "harar", "zeila", "zula", "cairo"}
    final = set(land.points) | {"toledo"}
    prepared = prepare_realm_start(start, SETUP, removed, final)
    result = prune_regional_setup(
        {COUNTRIES_FILE: prepared},
        removed,
        {},
        location_replacements={},
        replacement_capitals={"ETH": start.capital},
        final_locations=final,
    )
    text = result.texts[COUNTRIES_FILE]
    verify_realm_start(start, text)
    countries = parse(text).block("countries", "countries")
    assert countries is not None
    realm = countries.block("ETH")
    assert realm is not None
    assert owned_locations(realm) == set(start.africa)
    capital = realm.first("capital")
    assert capital is not None
    assert capital.value == start.capital
    assert "our_cores_conquered_by_others" not in text.split("IFA")[0]
    # The realm's subjects were African land only: their records went with it.
    assert countries.block("IFA") is None
    assert "ruler = eth_ruler" in text


ORGANIZATIONS = """international_organization_manager = {
    add_international_organization = {
        type = autocephalous_patriarchate
        members = { ETH }
        variables = { religion = religion:miaphysite seat = location:alexandria }
    }
    add_international_organization = {
        type = autocephalous_patriarchate
        members = { IFA }
        variables = { seat = location:alexandria }
    }
}
"""


def _prune_with_organizations(replacements: dict[str, str]) -> str:
    land, ground = _grid(10, 10, {(r, c): HIGH for r in range(10) for c in range(10)})
    donors = realm_donors(SETUP, _row(5))
    origin = _origin(_row(5), donors, (0, 0)) | dict.fromkeys(donors.keys, (0, 0))
    start = reserve_realm(land, _row(5), origin, donors, reserved=(), ground=ground)
    removed = {"ankober", "lalibela", "gonder", "axum", "harar", "zeila", "zula", "cairo"}
    removed |= {"alexandria"}
    final = set(land.points) | {"toledo"}
    result = prune_regional_setup(
        {
            COUNTRIES_FILE: prepare_realm_start(start, SETUP, removed, final),
            "15_orgs.txt": ORGANIZATIONS,
        },
        removed,
        {},
        location_replacements=replacements,
        replacement_capitals={"ETH": start.capital},
        final_locations=final,
    )
    return result.texts["15_orgs.txt"]


def test_the_seat_of_a_kept_realms_organization_follows_the_replacement_of_its_place() -> None:
    text = _prune_with_organizations({"alexandria": "loc_00_03"})
    assert "seat = location:loc_00_03" in text
    assert "alexandria" not in text
    # The organization of a retired country went with its only member.
    assert "IFA" not in text
    with pytest.raises(ValueError, match="needs a replacement for alexandria"):
        _ = _prune_with_organizations({})
    with pytest.raises(ValueError, match="needs a replacement for alexandria"):
        _ = _prune_with_organizations({"alexandria": "cairo"})


def test_a_realm_cannot_take_a_removed_or_missing_holding() -> None:
    land, ground = _grid(6, 6, {(r, c): HIGH for r in range(6) for c in range(6)})
    donors = realm_donors(SETUP, _row(5))
    start = reserve_realm(
        land, _row(5), _origin(_row(5), donors, (0, 0)), donors, reserved=(), ground=ground
    )
    with pytest.raises(AfricanStartError, match="distinct new holdings that exist"):
        _ = prepare_realm_start(start, SETUP, {start.capital}, set(land.points))
    with pytest.raises(AfricanStartError, match="distinct new holdings that exist"):
        _ = prepare_realm_start(start, SETUP, set(), set(land.points) - {start.africa[1]})


def test_a_world_without_realms_decides_with_the_regional_table() -> None:
    assert realm_table(()) is REGIONAL_TABLE
    assert realm_table([]) is REGIONAL_TABLE


def test_each_realm_adds_only_its_own_decisions() -> None:
    for tag in african_realms.REALM_TAGS:
        table = realm_table([tag])
        own = realm_keys(tag)
        # The regional table already decides Morocco's scripts: 1337 keeps it by default.
        assert bool(own) is (tag != "MOR"), tag
        assert table.keys() == REGIONAL_TABLE.keys() | own
        assert not own & REGIONAL_TABLE.keys()
        for key in own:
            verdict = table[key]
            assert verdict.decision is Decision.KEEP, key
            assert verdict.reason in REASONS, key
            assert key.startswith("events:"), key
    everything = realm_table(african_realms.REALM_TAGS)
    added = frozenset(key for tag in african_realms.REALM_TAGS for key in realm_keys(tag))
    assert everything.keys() == REGIONAL_TABLE.keys() | added
    assert realm_table(["ZAN", "ETH"]) == realm_table(["ETH", "ZAN", "ETH"])


def test_the_realms_do_not_share_a_decision() -> None:
    keys = [realm_keys(tag) for tag in african_realms.REALM_TAGS]
    assert sum(len(found) for found in keys) == len({key for found in keys for key in found})


def test_an_unknown_realm_has_no_decisions() -> None:
    with pytest.raises(ValueError, match="No decisions for the African realm XXX"):
        _ = realm_table(["XXX"])


def test_a_realm_that_faces_a_shore_grows_from_it_not_from_where_it_lay() -> None:
    land, ground = _grid(12, 12, {})
    row = RealmRow(
        "MOR",
        "Morocco",
        "fez",
        6,
        50_000,
        SiteProfile(),
        faces=("gibraltar",),
        known_by=("CAS",),
    )
    donors = _donors(row, ("own_control_core", 6))
    # It lay in the south-east; the shore it faces is beyond the north-west corner.
    original = _origin(row, donors, (1100, 1100)) | {"gibraltar": (0, 0)}
    start = reserve_realm(land, row, original, donors, reserved=(), ground=ground)
    assert len(start.africa) == 6
    assert all(max(land.points[key]) < 600 for key in start.africa)
    assert start.known_by == ("CAS",)
    composed = ComposedStart((), GeographicRemap({}, {}, {}), realms=(start,))
    provinces = {key: f"province_of_{key}" for key in start.africa}
    known = _holding_knowledge(composed, provinces)
    assert known == {
        "MOR": set(provinces.values()),
        "CAS": {provinces[start.capital]},
    }
    with pytest.raises(AfricanStartError, match="Missing original locations of Morocco"):
        _ = reserve_realm(
            land, row, _origin(row, donors, (0, 0)), donors, reserved=(), ground=ground
        )


def test_morocco_is_a_realm_to_keep_only_where_the_start_offers_it() -> None:
    africa: dict[str, object] = {"africa": {"keep": ["MOR"]}}
    with pytest.raises(SettingsError, match="Morocco is an African realm to keep only in"):
        _ = build_settings("continents", {"continents": africa})
    made = build_settings("continents", {"new_world": {"scenario": 1}, "continents": africa})
    assert made.continents.regions[0].keep == ("MOR",)
