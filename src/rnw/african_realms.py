"""The African realms a world can keep on generated land (the ``keep`` choice of Africa).

When Africa is generated its starting countries go with the land. Morocco and the Mamluks are kept
because they also own land outside Africa; the realms below are kept only when the player asks:
the real record of the realm (tag, ruler, dynasty, characters) stays, its real society is carried
onto connected generated holdings, and the generated world around it is untouched. One row per
realm is all a realm is; a further row needs no new machinery (``eu5_africa_start.reserve_realm``).

The numbers are read from the installed 1337 start of EU5 1.4.9 and are checked against it by
``tests/test_local_install.py``: the holdings of the realm, its capital and the ground it stood on.
This module holds data only, so that ``settings`` can name the realms without importing the
export. Morocco has a row too, for the one scenario in which it owns nothing outside Africa
(1444): there it is one more realm to ask for.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from rnw.scenarios import DAWN_OF_DISCOVERY_KEY

IBERIAN_HOLDINGS: Final[tuple[str, ...]] = ("ronda", "algeciras", "gibraltar", "marbella")
MOROCCO_TARGET_CAPACITY: Final[int] = 50_000


class Shore(StrEnum):
    """What a realm wants of the sea."""

    ANY = "any"
    REQUIRED = "required"
    AVOIDED = "avoided"


@dataclass(frozen=True, slots=True)
class SiteProfile:
    """The ground a realm stood on, measured on its vanilla land and asked of the generated one.

    ``topographies`` and ``climates`` name the accepted ground (empty: any); at least
    ``ground_permille`` of the holdings must stand on it. ``shore`` asks for a coast: a realm that
    needs it must have ``shore_permille`` of its holdings on the sea; one that avoids it only
    prefers the inland, since the land cannot always supply it.
    """

    topographies: frozenset[str] = frozenset()
    climates: frozenset[str] = frozenset()
    ground_permille: int = 0
    shore: Shore = Shore.ANY
    shore_permille: int = 0


@dataclass(frozen=True, slots=True)
class RealmRow:
    """One realm the world can keep: its tag, the location of its seat and its land.

    ``holdings`` is the number of locations the realm owns in the installed 1337 start and
    ``capital`` its seat there; both are checked against the installation. ``target_capacity``
    is the population (people) the terrain of its seat and holdings should be able to carry, as
    the ``MOROCCO_TARGET_CAPACITY`` of Morocco: about two and a half times the realm's mean
    holding.

    ``scenarios`` names the campaign starts that offer the realm (empty: all of them). A realm
    with ``faces`` is not searched a site by its profile: its holding grows from those places
    beyond its land, as Morocco's does from the Iberian side of the strait, and it is reserved
    before the Mamluks. ``known_by`` are surviving countries that rival it at the start and so
    must know the province of its new capital.
    """

    tag: str
    name: str
    capital: str
    holdings: int
    target_capacity: int
    profile: SiteProfile
    scenarios: frozenset[str] = frozenset()
    faces: tuple[str, ...] = ()
    known_by: tuple[str, ...] = ()


# In the order of the reservation: Morocco and the Mamluks come first, then these, each against
# what the others took. Morocco's row is its 1444 start (47 locations around Fez, none in
# Iberia), placed by the rule of its 1337 start. Measured on the 1337 start of EU5 1.4.9:
# ETH 45 holdings, all mountains (24), plateau (14) or hills (7), landlocked, 667 k people.
# ZAN 21 holdings, all tropical jungle on flatland or wetlands, every one a harbour candidate and
#     its seat a coastal town, 223 k people.
# MAL 21 holdings, all tropical, 17 flatland, 3 hills and a plateau, none on the sea, 376 k people.
REALMS: Final[tuple[RealmRow, ...]] = (
    RealmRow(
        "MOR",
        "Morocco",
        "fez",
        47,
        MOROCCO_TARGET_CAPACITY,
        SiteProfile(),
        scenarios=frozenset({DAWN_OF_DISCOVERY_KEY}),
        faces=IBERIAN_HOLDINGS,
        known_by=("CAS",),
    ),
    RealmRow(
        "ETH",
        "Ethiopia",
        "ankober",
        45,
        40_000,
        SiteProfile(
            topographies=frozenset({"hills", "plateau", "mountains"}),
            ground_permille=700,
            shore=Shore.AVOIDED,
        ),
    ),
    RealmRow(
        "ZAN",
        "Kilwa",
        "kilwa_kisiwani",
        21,
        30_000,
        SiteProfile(
            climates=frozenset({"tropical"}),
            ground_permille=600,
            shore=Shore.REQUIRED,
            shore_permille=500,
        ),
    ),
    RealmRow(
        "MAL",
        "Mali",
        "niani",
        21,
        60_000,
        SiteProfile(
            topographies=frozenset({"flatland"}),
            climates=frozenset({"tropical"}),
            ground_permille=600,
            shore=Shore.AVOIDED,
        ),
    ),
)
REALM_TAGS: Final[tuple[str, ...]] = tuple(sorted(row.tag for row in REALMS))
BY_TAG: Final[dict[str, RealmRow]] = {row.tag: row for row in REALMS}


def offered(scenario: str) -> tuple[RealmRow, ...]:
    """The realms the campaign start ``scenario`` (a scenario key) can keep, in row order."""
    return tuple(row for row in REALMS if not row.scenarios or scenario in row.scenarios)
