"""A generated state starts with its peers' privileges and reform (``eu5_establishment``)."""

from __future__ import annotations

import pytest

from rnw.eu5_establishment import (
    EstablishmentError,
    choose_reform,
    complete_privileges,
    identity_of,
    names_identity,
    read_establishment,
)
from rnw.eu5_laws import Facts, country_facts
from rnw.pdx import parse

from .test_laws import LAW_BOOK

PRIVILEGES = """
nobles_land_rights = {
\testate = nobles_estate
\tcountry_modifier = { monthly_towards_aristocracy = 1 }
}
clergy_literacy_rights = { estate = clergy_estate }
market_fairs = { estate = burghers_estate }
peasant_militias = {
\testate = peasants_estate
\tallow = { has_estate_privilege = nobles_land_rights }
}
peasant_freedoms = {
\testate = peasants_estate
\tallow = { NOT = { has_estate_privilege = nobles_land_rights } }
}
free_cities = {
\testate = burghers_estate
\tallow = { NOT = { has_estate_privilege = royal_monopoly } }
}
royal_monopoly = { estate = nobles_estate }
foreign_merchants = {
\testate = burghers_estate
\tpotential = { religion.group = religion_group:muslim }
}
tribal_council = { estate = tribes_estate }
sacred_groves = { estate = clergy_estate potential = { religion = religion:mystery } }
"""
REFORMS = """
altepetl = {
\tgovernment = monarchy
\tage = age_1_traditions
\tpotential = { culture = { has_culture_group = culture_group:nahua_group } }
}
feudal_nobility = { government = monarchy potential = { always = yes } }
temple_state = { government = theocracy potential = { religion = religion:mystery } }
"""
GOVERNMENTS = """
monarchy = { heir_selection = cognatic_primogeniture }
theocracy = { heir_selection = theocratic_elective }
republic = { heir_selection = oligarchic_elective }
tribe = { heir_selection = tribal_oldest_male }
"""
HEIRS = """
cognatic_primogeniture = { }
theocratic_elective = { custom_tags = { empty_heir_religion_law } }
oligarchic_elective = { }
tribal_oldest_male = { }
"""
RELIGIONS = "mystery = { group = folk }\nfaith = { group = muslim }\n"
CULTURES = (
    "people = { culture_groups = { nahua_group } }\n"
    "strangers = { culture_groups = { other_group } }\n"
)


def _monarchy(n: int) -> str:
    """Ten monarchies of level 0: two privileges each, the others fewer and fewer."""
    held = ["nobles_land_rights", "clergy_literacy_rights"]
    held += ["market_fairs"] * (n < 6) + ["foreign_merchants"] * (n < 8)
    held += ["tribal_council"] * (n < 9) + ["peasant_militias"] * (n < 5)
    held += ["peasant_freedoms"] * (n < 7) + ["free_cities"] * (n < 9)
    held += ["royal_monopoly"] * (n < 3)
    reforms = "altepetl" if n < 3 else "feudal_nobility" if n < 5 else ""
    return (
        f'\t\tM{n:02d} = {{ include = "noble" government = {{\n'
        f"\t\t\tprivilege = {{ {' '.join(held)} }} reforms = {{ {reforms} }}\n\t\t}} }}\n"
    )


THEOCRACIES = """\t\tT01 = { starting_technology_level = 3 government = { type = theocracy
\t\t\tprivilege = { clergy_literacy_rights sacred_groves market_fairs } reforms = { temple_state }
\t\t} }
\t\tT02 = { starting_technology_level = 3 government = { type = theocracy
\t\t\tprivilege = { clergy_literacy_rights sacred_groves } reforms = { temple_state }
\t\t} }
\t\tT03 = { starting_technology_level = 3 government = { type = theocracy
\t\t\tprivilege = { clergy_literacy_rights sacred_groves }
\t\t} }
"""
SETUP = (
    "countries = {\n\tcountries = {\n"
    + "".join(_monarchy(n) for n in range(10))
    + THEOCRACIES
    + '\t\tPOP = { type = pop include = "amerindian_tribe" }\n'
    + "\t}\n}\n"
)
ESTABLISHMENT = read_establishment(
    privilege_texts=[PRIVILEGES],
    reform_texts=[REFORMS],
    government_texts=[GOVERNMENTS],
    heir_texts=[HEIRS],
    religion_texts=[RELIGIONS],
    culture_texts=[CULTURES],
    law_book=LAW_BOOK,
    setup_text=SETUP,
)


def _facts(
    include: str,
    fields: tuple[tuple[str, str], ...] = (),
    *,
    level: int,
    religion: str = "mystery",
    culture: str = "people",
) -> Facts:
    identity = identity_of(
        ESTABLISHMENT, LAW_BOOK, include=include, fields=fields, religion=religion, culture=culture
    )
    return country_facts(
        LAW_BOOK,
        include=include,
        fields=fields,
        laws=(),
        level=level,
        religion=religion,
        culture=culture,
        identity=identity,
    )


def _privileges(facts: Facts) -> tuple[str, ...]:
    return complete_privileges(ESTABLISHMENT, facts, axes=LAW_BOOK.axes, given=())


def test_vanillas_holdings_are_counted_per_government_and_level() -> None:
    assert ESTABLISHMENT.held_privileges["monarchy"]["nobles_land_rights"] == 10
    assert ESTABLISHMENT.held_reforms["theocracy"]["temple_state"] == 2
    # Counts 2..9 over the ten monarchies; the lower median is 7.
    assert ESTABLISHMENT.privilege_counts["monarchy", 0] == 7
    assert ESTABLISHMENT.privilege_counts["theocracy", 3] == 2
    assert "pop" not in ESTABLISHMENT.held_privileges


def test_a_monarchy_takes_the_widely_held_privileges_its_conditions_allow() -> None:
    """Most held first; the Muslim merchants are refused to a folk faith, the peasants'
    freedoms once the nobles hold their land rights, the tribes' council always (no estate),
    and the royal monopoly because the free cities, added before it, would lose their allow."""
    added = _privileges(_facts("noble", level=0))
    assert added == (
        "clergy_literacy_rights",
        "nobles_land_rights",
        "free_cities",
        "market_fairs",
        "peasant_militias",
    )


def test_privileges_stop_at_the_median_count_of_the_peers() -> None:
    """Vanilla's theocracies hold two: the third, held once, is not added."""
    facts = _facts("", (("type", "theocracy"), ("heir_selection", "theocratic_elective")), level=3)
    assert _privileges(facts) == ("clergy_literacy_rights", "sacred_groves")


def test_a_level_without_vanilla_peers_takes_the_governments_median() -> None:
    facts = _facts("", (("type", "theocracy"), ("heir_selection", "theocratic_elective")), level=2)
    assert len(_privileges(facts)) == ESTABLISHMENT.privilege_counts["theocracy", -1]


def test_a_reform_is_written_only_for_what_the_state_is() -> None:
    """The Nahua monarchy takes the altepetl like its peers; a monarchy of another culture
    takes none, not even the feudal nobility, which names nothing it is."""
    nahua = _facts("noble", level=0)
    assert choose_reform(
        ESTABLISHMENT, nahua, axes=LAW_BOOK.axes, given=(), privileges=_privileges(nahua)
    ) == ("altepetl",)
    other = _facts("noble", level=0, culture="strangers")
    assert choose_reform(ESTABLISHMENT, other, axes=LAW_BOOK.axes, given=(), privileges=()) == ()
    assert not names_identity(parse("always = yes"))


def test_a_template_reform_stays_the_only_one() -> None:
    facts = _facts("noble", level=0)
    assert (
        choose_reform(ESTABLISHMENT, facts, axes=LAW_BOOK.axes, given=("x",), privileges=()) == ()
    )


def test_a_sacred_state_takes_its_faiths_reform() -> None:
    facts = _facts("", (("type", "theocracy"), ("heir_selection", "theocratic_elective")), level=3)
    assert choose_reform(
        ESTABLISHMENT, facts, axes=LAW_BOOK.axes, given=(), privileges=_privileges(facts)
    ) == ("temple_state",)


def test_the_succession_is_known_from_the_government() -> None:
    sacred = identity_of(
        ESTABLISHMENT,
        LAW_BOOK,
        include="",
        fields=(("type", "theocracy"),),
        religion="mystery",
        culture="people",
    )
    assert sacred.succession == (
        frozenset({"empty_heir_religion_law"}),
        frozenset({"empty_heir_religion_law"}),
    )
    assert sacred.religion_group == "folk"
    assert sacred.culture_groups == frozenset({"nahua_group"})


def test_an_unknown_heir_selection_is_refused() -> None:
    with pytest.raises(EstablishmentError, match="not installed"):
        _ = identity_of(
            ESTABLISHMENT,
            LAW_BOOK,
            include="",
            fields=(("type", "monarchy"), ("heir_selection", "missing")),
            religion="mystery",
            culture="people",
        )
