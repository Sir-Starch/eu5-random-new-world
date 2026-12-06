"""Every law a generated state sees at the start holds a policy (``eu5_laws``)."""

from __future__ import annotations

import pytest

from rnw.eu5_laws import Facts as LawFacts
from rnw.eu5_laws import Identity, LawError, choose, complete, read_book, shown
from rnw.history_values import SHOWN

LAWS = """
royal_court_customs_law = {
\tlaw_category = administrative
\tpotential = { government_type = government_type:monarchy }
\taristocratic_court_policy = { country_modifier = { monthly_towards_aristocracy = 1 } }
\tbalanced_court_policy = { }
\tcourt_of_culture_policy = { country_modifier = { monthly_towards_innovative = 1 } }
}
cultural_traditions_law = {
\tmartial_society = { country_modifier = { monthly_towards_belligerent = 1 } }
\tcivil_society = { country_modifier = { monthly_towards_conciliatory = 1 } }
}
legal_code_law = {
\tpotential = { OR = { has_tribal_government = no religion = religion:mystery } }
\ttraditional_law_policy = { }
\tsharia_law_policy = { potential = { religion.group = religion_group:muslim } }
}
theocratic_leadership = {
\tpotential = { government_type = government_type:theocracy }
\tclerical_state = { }
}
divine_cause_law = {
\tpotential = { government_type = government_type:theocracy }
\tpursuit_of_knowledge_policy = { country_modifier = { monthly_towards_innovative = 1 } }
\tcombat_heresy_policy = { country_modifier = { monthly_towards_belligerent = 1 } }
}
slave_conversion = {
\tpotential = {
\t\tOR = {
\t\t\tpop_type_population_in_country = { pop_type = pop_type:slaves value > 0 }
\t\t\thas_law = slave_conversion
\t\t}
\t}
\tallow_slave_religion = { }
}
precious_metal_distribution_law = {
\tpotential = { produced_in_country:goods_gold > 0 }
\tgold_export_ban = { }
}
renaissance_law = { only_policy = { } }
alliance_law = { type = international_organization member_policy = { } }
"""
ADVANCES = """
written_alphabet = { age = age_1_traditions starting_technology_level = 2 }
cultural_traditions_law_advance = {
\tage = age_1_traditions
\trequires = written_alphabet
\tunlock_law = cultural_traditions_law
}
monarchy_royal_court_advance = {
\tage = age_1_traditions
\trequires = written_alphabet
\tunlock_law = royal_court_customs_law
}
theocracy_divine_cause_law_advance = {
\tage = age_1_traditions
\tunlock_law = divine_cause_law
}
university_advance = { age = age_2_renaissance unlock_law = renaissance_law }
"""
TEMPLATES = {
    "amerindian_monarchy": (
        "starting_technology_level = 0\n"
        "government = { type = monarchy laws = { legal_code_law = traditional_law_policy } }\n"
    ),
    "amerindian_advanced_monarchy_not_nahuatl": (
        "starting_technology_level = 2\n"
        "government = {\n\ttype = monarchy\n\taristocracy_vs_plutocracy = -60\n"
        "\tbelligerent_vs_conciliatory = 30\n"
        "\tlaws = { legal_code_law = traditional_law_policy }\n}\n"
    ),
    "amerindian_tribe": "government = { type = tribe }\n",
    "republic_t": "government = { type = republic }\n",
    "noble": 'include = "amerindian_monarchy"\n',
}
# Vanilla's 1337 holders: monarchies hold the aristocratic court 60 times, the balanced one 39
# and the court of culture once; martial and civil society half each; the theocracy one each.
MONARCHY = """\t\tM{n:02d} = {{ include = "noble" government = {{ laws = {{
\t\t\troyal_court_customs_law = {court} cultural_traditions_law = {society}
\t\t\tslave_conversion = allow_slave_religion
\t\t}} }} }}
"""
THEOCRACY = """\t\tTHE = { starting_technology_level = 3 government = { type = theocracy laws = {
\t\t\ttheocratic_leadership = clerical_state divine_cause_law = pursuit_of_knowledge_policy
\t\t\tcultural_traditions_law = civil_society legal_code_law = traditional_law_policy
\t\t} } }
"""
SETUP = (
    "countries = {\n\tcountries = {\n"
    + "".join(
        MONARCHY.format(n=n, court=court, society="martial_society" if n % 2 else "civil_society")
        for n, court in enumerate(
            ["aristocratic_court_policy"] * 60
            + ["balanced_court_policy"] * 39
            + ["court_of_culture_policy"]
        )
    )
    + THEOCRACY
    + '\t\tPOP = { type = pop include = "amerindian_tribe" }\n'
    + "\t}\n}\n"
)
# Every value the game defines, in its order (``history_values.SHOWN`` and the gated ones).
VALUES = "".join(
    f"{axis} = {{ }}\n"
    for axis in (
        *SHOWN,
        "mercantilism_vs_free_trade",
        "outward_vs_inward",
        "mysticism_vs_jurisprudence",
    )
)
LAW_BOOK = read_book(
    law_texts=[LAWS],
    advance_texts=[ADVANCES],
    templates=TEMPLATES,
    setup_text=SETUP,
    value_texts=[VALUES],
)


def _complete(include: str, level: int, fields: tuple[tuple[str, str], ...] = ()) -> dict[str, str]:
    return dict(
        complete(
            LAW_BOOK,
            include=include,
            fields=fields,
            laws=(),
            level=level,
            religion="mystery",
            culture="people",
        )
    )


def test_a_state_of_the_advanced_template_gets_the_laws_its_template_leaves_empty() -> None:
    """The template sets its legal code; the court and the traditions follow its values: it
    leans to aristocracy and to conciliation."""
    laws = _complete("amerindian_advanced_monarchy_not_nahuatl", 2)
    assert laws == {
        "royal_court_customs_law": "aristocratic_court_policy",
        "cultural_traditions_law": "civil_society",
        "slave_conversion": "allow_slave_religion",
    }


def test_the_countrys_own_values_choose_among_the_mainstream_policies() -> None:
    """A belligerent plutocracy keeps a martial society and the balanced court; the court of
    culture, held once in a hundred, is no choice even for an innovative country."""
    fields = (
        ("aristocracy_vs_plutocracy", "40"),
        ("belligerent_vs_conciliatory", "-20"),
        ("traditionalist_vs_innovative", "80"),
    )
    laws = _complete("amerindian_advanced_monarchy_not_nahuatl", 2, fields)
    assert laws["royal_court_customs_law"] == "balanced_court_policy"
    assert laws["cultural_traditions_law"] == "martial_society"


def test_a_law_unlocked_by_an_advance_above_the_level_stays_hidden() -> None:
    """At level 1 writing is not known, so neither the court nor the traditions are shown; a law
    no advance unlocks is shown by its potential alone."""
    laws = _complete("noble", 1)
    assert "royal_court_customs_law" not in laws
    assert "cultural_traditions_law" not in laws
    assert laws == {"slave_conversion": "allow_slave_religion"}


def test_a_theocracy_without_a_template_gets_its_own_laws() -> None:
    """Only what vanilla's theocracies hold: none holds slave conversion, so it stays empty."""
    laws = _complete("", 2, (("type", "theocracy"),))
    assert laws == {
        "legal_code_law": "traditional_law_policy",
        "theocratic_leadership": "clerical_state",
        "divine_cause_law": "pursuit_of_knowledge_policy",
        "cultural_traditions_law": "civil_society",
    }


def test_an_undecided_potential_and_an_organization_law_are_left_out() -> None:
    facts = LawFacts("monarchy", 3, "mystery", "people", {}, {})
    seen = shown(LAW_BOOK, facts)
    assert "precious_metal_distribution_law" not in seen
    assert "alliance_law" not in seen
    assert "renaissance_law" not in seen
    assert "legal_code_law" in seen


def test_written_laws_come_first_and_stay() -> None:
    written = complete(
        LAW_BOOK,
        include="amerindian_advanced_monarchy_not_nahuatl",
        fields=(),
        laws=(("royal_court_customs_law", "balanced_court_policy"),),
        level=2,
        religion="mystery",
        culture="people",
    )
    assert written[0] == ("royal_court_customs_law", "balanced_court_policy")
    assert [law for law, _ in written].count("royal_court_customs_law") == 1


def test_an_unknown_template_is_refused() -> None:
    with pytest.raises(LawError, match="not installed"):
        _ = _complete("missing_template", 2)


# The owner's ATDT sitting (2026-11-08): the game set the feudal de jure law behind the
# institution of legalism with a warning and removed the aristocratic court of every generated
# monarchy of level 2; vanilla's monarchies hold the court at level 3 only.
LEVEL_LAWS = (
    LAWS
    + """
feudal_de_jure_law = {
\tpotential = { government_type = government_type:monarchy }
\tby_tradition = { }
}
"""
)
LEVEL_ADVANCES = (
    ADVANCES
    + """
legalism_advance = {
\tage = age_1_traditions
\trequires = written_alphabet
\tallow = { has_embraced_institution = institution:legalism }
}
feudal_de_jure_law_advance = {
\tage = age_1_traditions
\trequires = legalism_advance
\tunlock_law = feudal_de_jure_law
}
"""
)
LEVEL_TEMPLATES = {
    "old_monarchy": "starting_technology_level = 3\ngovernment = { type = monarchy }\n",
    "american_monarchy": "starting_technology_level = 2\ngovernment = { type = monarchy }\n",
}
OLD_MONARCHY = """\t\tO{n:02d} = {{ include = "old_monarchy" government = {{ laws = {{
\t\t\troyal_court_customs_law = aristocratic_court_policy
\t\t\tfeudal_de_jure_law = by_tradition cultural_traditions_law = civil_society
\t\t}} }} }}
"""
AMERICAN_MONARCHY = """\t\tA{n:02d} = {{ include = "american_monarchy" government = {{ laws = {{
\t\t\tcultural_traditions_law = civil_society
\t\t}} }} }}
"""
LEVEL_SETUP = (
    "countries = {\n\tcountries = {\n"
    + "".join(OLD_MONARCHY.format(n=n) for n in range(10))
    + "".join(AMERICAN_MONARCHY.format(n=n) for n in range(10))
    + "\t}\n}\n"
)
LEVEL_BOOK = read_book(
    law_texts=[LEVEL_LAWS],
    advance_texts=[LEVEL_ADVANCES],
    templates=LEVEL_TEMPLATES,
    setup_text=LEVEL_SETUP,
    value_texts=[VALUES],
)


def _complete_levels(level: int) -> dict[str, str]:
    return dict(
        complete(
            LEVEL_BOOK,
            include="",
            fields=(("type", "monarchy"),),
            laws=(),
            level=level,
            religion="mystery",
            culture="people",
        )
    )


def test_an_advance_whose_allow_is_undecided_does_not_start_researched() -> None:
    """Legalism asks for an embraced institution, so the feudal de jure law behind it is not
    shown, at level 3 as at level 2."""
    facts = LawFacts("monarchy", 3, "mystery", "people", {}, {})
    assert "feudal_de_jure_law" not in shown(LEVEL_BOOK, facts)
    assert "feudal_de_jure_law" not in _complete_levels(3)


def test_a_law_an_advance_unlocks_is_written_where_vanilla_holds_it_at_the_level() -> None:
    """Vanilla's monarchies of level 2 hold no royal court customs, those of level 3 do; the
    cultural traditions are held at both."""
    assert _complete_levels(2) == {"cultural_traditions_law": "civil_society"}
    assert _complete_levels(3) == {
        "royal_court_customs_law": "aristocratic_court_policy",
        "cultural_traditions_law": "civil_society",
    }
    assert LEVEL_BOOK.held_levels["monarchy", "royal_court_customs_law"] == frozenset({3})


def test_a_level_without_vanilla_evidence_is_left_to_the_advances() -> None:
    """Vanilla has no theocracy of level 2: the theocracy's divine cause and traditions, which
    advances unlock, are written as the advances allow."""
    laws = _complete("", 2, (("type", "theocracy"),))
    assert "divine_cause_law" in laws
    assert "cultural_traditions_law" in laws
    assert LAW_BOOK.held_levels["theocracy", "divine_cause_law"] == frozenset({3})


MARRIAGE = """
marriage_law = {
\tmonogamous_marriage = { allow = { OR = {
\t\tgovernment_type != government_type:theocracy
\t\treligion != religion:catholic
\t} } }
\tmuslim_marriage = { potential = { religion.group = religion_group:muslim } }
}
heir_religion_law = {
\their_special_succession = { potential = {
\t\tsuccession_law = { has_tag = empty_heir_religion_law }
\t} }
\their_same_religion = {
\t\tpotential = {
\t\t\tsuccession_law = { NOT = { has_tag = empty_heir_religion_law } }
\t\t\tor = {
\t\t\t\tnot = { country_exists = this }
\t\t\t\tnot = { exists = ruler_or_heir_if_regent }
\t\t\t}
\t\t}
\t}
}
"""
CATHOLIC_TEMPLATES = {
    **TEMPLATES,
    "catholic": (
        "government = { type = monarchy laws = {"
        " marriage_law = monogamous_marriage heir_religion_law = heir_same_religion } }\n"
    ),
}
CATHOLIC_BOOK = read_book(
    law_texts=[MARRIAGE],
    advance_texts=[ADVANCES],
    templates=CATHOLIC_TEMPLATES,
    setup_text='countries = {\n\tcountries = {\n\t\tC = { include = "catholic" }\n\t}\n}\n',
    value_texts=[VALUES],
)


def _married(*, exact: bool, government: str = "monarchy") -> dict[str, str]:
    return dict(
        complete(
            CATHOLIC_BOOK,
            include="",
            fields=(("type", government),),
            laws=(),
            level=1,
            religion="dreamtime",
            culture="people",
            exact=exact,
        )
    )


def test_a_condition_of_difference_holds_when_the_values_differ() -> None:
    """Vanilla's marriage law allows a country that is no Catholic theocracy; ``!=`` was ignored."""
    assert _married(exact=True) == {
        "marriage_law": "monogamous_marriage",
        "heir_religion_law": "heir_same_religion",
    }
    assert _married(exact=False) == {}


def test_only_a_theocracy_has_a_succession_without_an_heir_religion_law() -> None:
    def chosen(government: str, *, exact: bool) -> str:
        facts = LawFacts(government, 1, "dreamtime", "people", {}, {}, exact=exact)
        return choose(CATHOLIC_BOOK, "heir_religion_law", facts)

    assert chosen("monarchy", exact=True) == "heir_same_religion"
    assert chosen("monarchy", exact=False) == ""


STRICT_LAWS = (
    LAWS
    + """
marriage_law = {
\tmonogamous_marriage = { potential = { NOT = { religion.group = religion_group:muslim } } }
\tpolygamous_marriage = { potential = { religion.group = religion_group:muslim } }
}
heir_religion_law = {
\their_any_religion = {
\t\tpotential = { succession_law = { NOT = { has_tag = empty_heir_religion_law } } }
\t}
\their_special_succession = {
\t\tpotential = { succession_law = { has_tag = empty_heir_religion_law } }
\t}
}
tribute_law = {
\tpotential = { government_type != government_type:theocracy }
\tfixed_tribute = { }
}
"""
)
STRICT_TEMPLATES = {
    **TEMPLATES,
    "muslim_court": (
        "starting_technology_level = 0\n"
        "government = { type = monarchy laws = { legal_code_law = sharia_law_policy } }\n"
    ),
}
REPUBLIC = """\t\tR{n:02d} = {{ include = "republic_t" starting_technology_level = 3 government = {{
\t\t\tlaws = {{ marriage_law = monogamous_marriage heir_religion_law = heir_any_religion
\t\t\ttribute_law = fixed_tribute }}
\t\t}} }}
"""
STRICT_THEOCRACY = """\t\tTHS = { starting_technology_level = 3 government = {
\t\t\ttype = theocracy laws = { marriage_law = monogamous_marriage
\t\t\their_religion_law = heir_special_succession
\t\t\ttribute_law = fixed_tribute
\t\t} } }
"""
STRICT_MONARCHY = """\t\tS{n:02d} = {{ include = "noble" government = {{ laws = {{
\t\t\tmarriage_law = monogamous_marriage heir_religion_law = heir_any_religion
\t\t}} }} }}
"""
STRICT_SETUP = SETUP.replace(
    "\t}\n}\n",
    "".join(REPUBLIC.format(n=n) + STRICT_MONARCHY.format(n=n) for n in range(5))
    + STRICT_THEOCRACY
    + "\t}\n}\n",
)
STRICT_BOOK = read_book(
    law_texts=[STRICT_LAWS],
    advance_texts=[ADVANCES],
    templates=STRICT_TEMPLATES,
    setup_text=STRICT_SETUP,
    value_texts=[VALUES],
)
# A faith outside the Muslim group under a succession without the theocracy's tag.
SECULAR = Identity(religion_group="folk", succession=(frozenset(), frozenset()))
SACRED = Identity(
    religion_group="folk",
    succession=(frozenset({"empty_heir_religion_law"}), frozenset({"empty_heir_religion_law"})),
)


def _strict(
    include: str,
    fields: tuple[tuple[str, str], ...],
    identity: Identity | None,
    laws: tuple[tuple[str, str], ...] = (),
    *,
    exact: bool = True,
) -> dict[str, str]:
    return dict(
        complete(
            STRICT_BOOK,
            include=include,
            fields=fields,
            laws=laws,
            level=3,
            religion="mystery",
            culture="people",
            exact=exact,
            identity=identity,
        )
    )


def test_a_republic_without_a_template_gets_the_laws_the_game_requires() -> None:
    """Epoch 64 (``exact=True``) cannot decide a faith's group and leaves ``marriage_law`` empty;
    epoch 63 (``exact=False``) leaves ``heir_religion_law`` empty too; the strict reading of
    epoch 65 decides both as vanilla's republics hold them."""
    epoch63 = _strict("", (("type", "republic"),), None, exact=False)
    assert "marriage_law" not in epoch63
    assert "heir_religion_law" not in epoch63
    epoch64 = _strict("", (("type", "republic"),), None)
    assert "marriage_law" not in epoch64
    strict = _strict("", (("type", "republic"),), SECULAR)
    assert strict["marriage_law"] == "monogamous_marriage"
    assert strict["heir_religion_law"] == "heir_any_religion"


def test_the_succession_tag_chooses_the_theocracys_heir_law() -> None:
    laws = _strict("", (("type", "theocracy"),), SACRED)
    assert laws["heir_religion_law"] == "heir_special_succession"


def test_an_unequal_government_type_is_read_by_its_operator() -> None:
    """``government_type != theocracy`` shows the tribute to a republic, not to a theocracy."""
    assert "tribute_law" in _strict("", (("type", "republic"),), SECULAR)
    assert "tribute_law" not in _strict("", (("type", "theocracy"),), SACRED)


def test_a_template_policy_the_faith_refuses_is_replaced() -> None:
    """A Muslim court's template sets sharia; a country of another faith writes its own code."""
    older = complete(
        STRICT_BOOK,
        include="muslim_court",
        fields=(),
        laws=(),
        level=0,
        religion="mystery",
        culture="people",
    )
    assert "legal_code_law" not in dict(older)
    strict = complete(
        STRICT_BOOK,
        include="muslim_court",
        fields=(),
        laws=(),
        level=0,
        religion="mystery",
        culture="people",
        identity=SECULAR,
    )
    assert dict(strict)["legal_code_law"] == "traditional_law_policy"


def test_an_undecidable_required_law_stops_generation() -> None:
    """A government whose successions differ in the tag cannot decide the heir's religion law."""
    unsure = Identity(
        religion_group="folk", succession=(frozenset(), frozenset({"empty_heir_religion_law"}))
    )
    with pytest.raises(LawError, match="heir_religion_law"):
        _ = _strict("", (("type", "republic"),), unsure)
