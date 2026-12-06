"""A generated state starts with a fortified seat and villages that fit its land."""

from __future__ import annotations

import pytest

from rnw.eu5_development import VILLAGE, building_lines
from rnw.eu5_holdings import (
    Holding,
    HoldingsError,
    Spot,
    holding_lines,
    plan_holdings,
    read_buildings,
    site_holds,
    verify_holdings,
    village_for,
)
from rnw.eu5_start import Country
from rnw.pdx import parse

BUILDINGS = """
fishing_village = {
\tis_village = yes
\tcategory = village_category
\tmax_levels = rural_building_cap
\trural_settlement = yes
\tlocation_potential = { OR = { is_coastal = yes has_river = yes } }
}
farming_village = {
\tis_village = yes
\trural_settlement = yes
\tlocation_potential = { OR = { raw_material = goods:wheat raw_material = goods:maize } }
}
forest_village = {
\tis_village = yes
\trural_settlement = yes
\tlocation_potential = { OR = { raw_material = goods:wild_game vegetation = forest } }
}
market_village = { is_village = yes rural_settlement = yes }
royal_village = {
\tis_village = yes
\trural_settlement = yes
\tcountry_potential = { has_or_had_tag = FRA }
}
stockade = {
\tcategory = defense_category
\tmax_levels = 1
\trural_settlement = yes
\ttown = yes
\tcity = yes
\tmegalopolis = yes
}
castle = {
\tcategory = defense_category
\tmax_levels = 1
\trural_settlement = yes
\ttown = yes
\tcity = yes
\tmegalopolis = yes
}
palisade = {
\tcategory = defense_category
\tmax_levels = 1
\trural_settlement = yes
\ttown = yes
\tcity = yes
\tmegalopolis = yes
}
"""
ADVANCES = "castles = { unlock_building = castle }\n"
TOWN_SETUPS = (
    "fortified_town = { stockade = 1 marketplace = 1 }\nplain_town = { marketplace = 1 }\n"
)
SETUP = """building_manager = {
\tstockade = { tag = AAA level = 1 location = a }
\tstockade = { tag = BBB level = 1 location = b }
\tpalisade = { tag = CCC level = 1 location = c }
\tcastle = { tag = DDD level = 1 location = d }
\tcastle = { tag = EEE level = 1 location = e }
\tcastle = { tag = FFF level = 1 location = f }
\tmarket_village = { tag = AAA level = 1 location = a }
\tmarket_village = { tag = BBB level = 1 location = b }
\tfishing_village = { tag = CCC level = 1 location = c }
}
"""
BOOK = read_buildings(
    building_texts=[BUILDINGS],
    advance_texts=[ADVANCES],
    town_setup_texts=[TOWN_SETUPS],
    setup_text=SETUP,
)


def _spot(  # noqa: PLR0913 - every field a location condition reads.
    raw: str,
    vegetation: str = "grasslands",
    *,
    coastal: bool = False,
    river: bool = False,
    rank: str = "",
    setup: str = "",
) -> Spot:
    return Spot(rank, setup, raw, vegetation, "flatland", "temperate", coastal, river)


def _state(tag: str, members: tuple[str, ...], kind: str = "state") -> Country:
    return Country(
        tag, tag, kind, members, members[0], "people", "faith", "", (), (0, 0, 0), (0, 0, 0)
    )


def test_the_fort_is_the_commonest_free_one_and_villages_need_no_country() -> None:
    """The castle needs an advance; the stockade is written more often than the palisade."""
    assert BOOK.fort.name == "stockade"
    assert [village.name for village in BOOK.villages] == [
        "fishing_village",
        "farming_village",
        "forest_village",
        VILLAGE,
    ]


@pytest.mark.parametrize(
    ("spot", "wanted"),
    [
        (_spot("wheat", coastal=True), "farming_village"),
        (_spot("wild_game", "forest", coastal=True), "forest_village"),
        (_spot("lumber", "forest"), "forest_village"),
        (_spot("fish", coastal=True), "fishing_village"),
        (_spot("iron", river=True), "fishing_village"),
        (_spot("iron"), VILLAGE),
    ],
)
def test_a_village_names_the_most_specific_thing_the_location_is(spot: Spot, wanted: str) -> None:
    """The raw material first, then the vegetation, then the coast or a river; the market
    village where nothing else fits."""
    assert village_for(BOOK, spot) == wanted


def test_an_unseen_coast_is_not_assumed() -> None:
    """A location the world does not see beside the sea may still lie on a lake."""
    block = parse("location_potential = { is_coastal = no }").block("location_potential")
    assert site_holds(block, _spot("iron")) is None
    assert site_holds(block, _spot("iron", coastal=True)) is False


def test_every_state_takes_a_fortified_seat_and_villages_by_its_size() -> None:
    """One village a five locations: the capital first, then the most populous; the planned
    market village counts; a town capital whose setup builds the fort keeps the setup's."""
    sites = {
        "c1": _spot("wheat"),
        "r1": _spot("wild_game", "forest"),
        "r2": _spot("fish", coastal=True),
        "r3": _spot("iron"),
        "r4": _spot("iron"),
        "r5": _spot("iron"),
        "t1": _spot("wheat", rank="town", setup="fortified_town"),
        "s1": _spot("iron"),
        "u1": _spot("wheat", rank="town", setup="plain_town"),
        "u2": _spot("wheat"),
    }
    population = {"r1": 10, "r2": 30, "r3": 20, "r4": 5, "r5": 1}
    countries = (
        _state("BIG", ("c1", "r1", "r2", "r3", "r4", "r5")),
        _state("TWN", ("t1", "s1")),
        _state("PLN", ("u1", "u2")),
        _state("TRB", ("x1",), kind="tribe"),
    )
    holdings = plan_holdings(
        BOOK, countries, sites=sites, population=population, villages=(("BIG", "c1"),)
    )
    assert holdings == (
        Holding("stockade", "BIG", "c1"),
        Holding("fishing_village", "BIG", "r2"),
        Holding(VILLAGE, "TWN", "s1"),
        Holding("stockade", "PLN", "u1"),
        Holding("farming_village", "PLN", "u2"),
    )
    manager = parse(
        "building_manager = {\n"
        + building_lines((("BIG", "c1"),), holdings)
        + "\tstockade = { tag = OLD level = 1 location = o }\n}\n"
    ).block("building_manager")
    assert verify_holdings(
        manager, countries, holdings, BOOK, market=(("BIG", "c1"),), market_name=VILLAGE
    ) == len(holdings)
    with pytest.raises(HoldingsError, match="differ from the plan"):
        _ = verify_holdings(
            manager, countries, holdings[:-1], BOOK, market=(("BIG", "c1"),), market_name=VILLAGE
        )


def test_older_epochs_write_the_same_building_lines() -> None:
    """Without holdings the market villages are written byte for byte as before."""
    assert building_lines((("BIG", "c1"),)) == (
        "\n\t# RNW generated natives\n\tmarket_village = { tag = BIG level = 1 location = c1 }\n"
    )
    assert not holding_lines(())


def test_an_unknown_town_setup_is_refused() -> None:
    sites = {"t1": _spot("wheat", rank="town", setup="missing")}
    with pytest.raises(HoldingsError, match="not installed"):
        _ = plan_holdings(BOOK, (_state("TWN", ("t1",)),), sites=sites, population={}, villages=())
