"""A generated state starts with the privileges and the reform its vanilla peers hold (epoch 65).

The owner's sitting of 2026-11-20 compared a generated county with vanilla Morocco and found it
bare ([V-GAME] EU5 1.4.9, screenshots 20261120170903/170907). The lobby's *Content* tab counts
the content unique to a country's tag, culture, religion or government
(``SUBTAB_COUNTRY_CONTENT_TT_TITLE: "Country Unique Content"``), so a new tag shows little there
by construction. What the installation shows a generated state lacks [V-LOCAL, world
``kqagfx4u4d``, EU5 1.4.9 / build 26655995]:

* **Privileges.** Vanilla's 1337 countries hold 13 to 19 on average whatever their government
  (theocracies 15.5, republics 13.9, monarchies of level 3 14.6). The theocracy of a sacred
  centre writes no template, nor does the republic of a region without a vanilla republic, so
  all 52 generated theocracies and all 41 template-less republics held none.
* **Reforms.** A third of vanilla's monarchies of level 2 and most of its theocracies hold one
  reform, never more than four, almost always one whose ``potential`` names their culture,
  region or religion (``altepetl`` 51, ``andean_monarchy`` 31, ``mandala_system`` 61). A reform
  without such a condition (``feudal_nobility``, ``autocracy``) is held by a handful of the 1,252
  monarchies and is no precedent.

Construction completes both, as ``eu5_laws`` completes the laws: a privilege is a candidate when
vanilla's countries of the same government hold it, its estate is one every state has, and its
``potential`` and ``allow`` hold under the strict reading; the most widely held come first, then
the one drifting furthest toward where the state stands, then the name. Privileges are added
until the state holds the median count of vanilla's countries of its government and level. A
reform is written only when vanilla's countries of the government hold it, its ``potential``
names something that holds for the state, and its ``allow`` holds: the generated Nahua monarchy
takes ``altepetl`` like the vanilla ones, the generated African republic none.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final

from rnw.eu5_laws import (
    FIRST_AGE,
    Facts,
    Identity,
    LawBook,
    complete,
    country_facts,
    drifts,
    holds,
    leaning,
    merged_fields,
    named_blocks,
    setup_level,
)
from rnw.pdx import Block, parse

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

# The estates every state has; the tribes, the dhimmi and the cossacks follow its pops.
ESTATES: Final[frozenset[str]] = frozenset(
    {"nobles_estate", "clergy_estate", "burghers_estate", "peasants_estate"}
)
# The triggers by which a reform's ``potential`` names what a country is.
NAMING: Final[frozenset[str]] = frozenset(
    {"culture", "religion", "religion.group", "has_culture_group", "capital.sub_continent"}
)
# A setup block that applies only with a DLC is a vanilla tag's own and not counted.
CONDITIONAL: Final[str] = "has_dlc"
ANY_LEVEL: Final[int] = -1


class EstablishmentError(ValueError):
    """The installed privileges, reforms or successions lack what the completion reads."""


@dataclass(frozen=True, slots=True)
class Privilege:
    name: str
    estate: str
    potential: Block | None
    allow: Block | None
    drifts: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Reform:
    name: str
    government: str
    age: str
    potential: Block | None
    allow: Block | None
    drifts: tuple[str, ...]


@dataclass(frozen=True, slots=True, eq=False)
class EstablishmentBook:
    """What the installation says of privileges, reforms and successions, and vanilla's 1337."""

    privileges: Mapping[str, Privilege]
    reforms: Mapping[str, Reform]
    # Heir selection -> its ``custom_tags``; government type -> its heir selections.
    heir_selections: Mapping[str, frozenset[str]]
    successions: Mapping[str, tuple[str, ...]]
    religion_groups: Mapping[str, str]
    culture_groups: Mapping[str, frozenset[str]]
    # Government type -> how many vanilla countries hold each privilege or reform.
    held_privileges: Mapping[str, Counter[str]]
    held_reforms: Mapping[str, Counter[str]]
    # (government type, level or ``ANY_LEVEL``) -> the median privilege count of vanilla's.
    privilege_counts: Mapping[tuple[str, int], int]


def _word(block: Block, key: str) -> str:
    entry = block.first(key)
    return str(entry.value) if entry is not None and isinstance(entry.value, str) else ""


def _listed(block: Block, key: str) -> list[str]:
    found: list[str] = []
    for entry in block.find(key):
        if isinstance(entry.value, Block) and entry.value.first(CONDITIONAL) is None:
            found.extend(str(word.value) for word in entry.value.words())
    return found


def _holdings(
    block: Block, templates: Mapping[str, Block], trail: tuple[str, ...] = ()
) -> tuple[str, list[str], list[str]]:
    """The government type, privileges and reforms of a setup entry with its includes."""
    kind, privileges, reforms = "", list[str](), list[str]()
    for include in block.find("include"):
        name = str(include.value).strip('"')
        if name in trail or name not in templates:
            message = f"The template {name} is missing or includes itself"
            raise EstablishmentError(message)
        inner, more, extra = _holdings(templates[name], templates, (*trail, name))
        kind = inner or kind
        privileges += more
        reforms += extra
    government = block.block("government")
    if government is not None:
        kind = _word(government, "type") or kind
        privileges += _listed(government, "privilege")
        reforms += _listed(government, "reforms")
    return kind, privileges, reforms


def inherited(book: LawBook, include: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """The privileges and reforms a state's template gives it."""
    if not include:
        return (), ()
    if include not in book.templates:
        message = f"The template {include} is not installed"
        raise EstablishmentError(message)
    _, privileges, reforms = _holdings(book.templates[include], book.templates)
    return tuple(dict.fromkeys(privileges)), tuple(dict.fromkeys(reforms))


def _lower_median(values: Sequence[int]) -> int:
    ordered = sorted(values)
    return ordered[(len(ordered) - 1) // 2]


def read_establishment(  # noqa: PLR0913 - each input is a separate installed folder.
    *,
    privilege_texts: Sequence[str],
    reform_texts: Sequence[str],
    government_texts: Sequence[str],
    heir_texts: Sequence[str],
    religion_texts: Sequence[str],
    culture_texts: Sequence[str],
    law_book: LawBook,
    setup_text: str,
) -> EstablishmentBook:
    """Read the installation's privileges, reforms and successions and vanilla's 1337 holdings."""
    privileges = {
        name: Privilege(
            name,
            _word(body, "estate"),
            body.block("potential"),
            body.block("allow"),
            drifts(body),
        )
        for name, body in named_blocks(privilege_texts)
    }
    reforms = {
        name: Reform(
            name,
            _word(body, "government"),
            _word(body, "age"),
            body.block("potential"),
            body.block("allow"),
            drifts(body),
        )
        for name, body in named_blocks(reform_texts)
    }
    heirs = {
        name: frozenset(str(word.value) for word in (body.block("custom_tags") or Block()).words())
        for name, body in named_blocks(heir_texts)
    }
    successions = {
        name: tuple(str(entry.value) for entry in body.find("heir_selection"))
        for name, body in named_blocks(government_texts)
    }
    religions = {name: _word(body, "group") for name, body in named_blocks(religion_texts)}
    cultures = {
        name: frozenset(
            str(word.value) for word in (body.block("culture_groups") or Block()).words()
        )
        for name, body in named_blocks(culture_texts)
    }
    if not privileges or not reforms or not heirs or not successions:
        message = "The installation has no privileges, reforms or heir selections"
        raise EstablishmentError(message)
    holder = parse(setup_text).block("countries", "countries")
    if holder is None:
        message = "The 1337 setup has no countries"
        raise EstablishmentError(message)
    held_privileges: dict[str, Counter[str]] = {}
    held_reforms: dict[str, Counter[str]] = {}
    counts: dict[tuple[str, int], list[int]] = {}
    for entry in holder.entries:
        if not isinstance(entry.value, Block) or entry.value.first("type") is not None:
            continue
        kind, held, enacted = _holdings(entry.value, law_book.templates)
        if not kind:
            continue
        unique = set(held)
        held_privileges.setdefault(kind, Counter()).update(unique)
        held_reforms.setdefault(kind, Counter()).update(set(enacted))
        level = setup_level(entry.value, law_book.templates)
        counts.setdefault((kind, ANY_LEVEL), []).append(len(unique))
        if level is not None:
            counts.setdefault((kind, level), []).append(len(unique))
    return EstablishmentBook(
        privileges,
        reforms,
        heirs,
        successions,
        religions,
        cultures,
        held_privileges,
        held_reforms,
        {key: _lower_median(found) for key, found in counts.items()},
    )


def identity_of(  # noqa: PLR0913 - the template, own fields and identity of one state.
    book: EstablishmentBook,
    law_book: LawBook,
    *,
    include: str,
    fields: Sequence[tuple[str, str]],
    religion: str,
    culture: str,
) -> Identity:
    """What the strict reading knows of a state before its laws are complete."""
    if religion not in book.religion_groups or culture not in book.culture_groups:
        message = f"The religion {religion} or the culture {culture} is not installed"
        raise EstablishmentError(message)
    merged = merged_fields(law_book, include=include, fields=fields)
    selection = merged.get("heir_selection")
    succession: tuple[frozenset[str], frozenset[str]] | None = None
    if selection is not None:
        if selection not in book.heir_selections:
            message = f"The heir selection {selection} is not installed"
            raise EstablishmentError(message)
        tags = book.heir_selections[selection]
        succession = (tags, tags)
    else:
        options = [
            book.heir_selections[name]
            for name in book.successions.get(merged.get("type", ""), ())
            if name in book.heir_selections
        ]
        if options:
            first, *others = options
            succession = (first.intersection(*others), first.union(*others))
    return Identity(
        religion_group=book.religion_groups[religion],
        culture_groups=book.culture_groups[culture],
        succession=succession,
    )


def names_identity(block: Block) -> bool:
    """Whether a trigger asks, outside a negation, the country's culture, faith or region."""
    for entry in block.entries:
        key = entry.key or ""
        if key.upper() in {"NOT", "NOR"}:
            continue
        if key in NAMING:
            return True
        if isinstance(entry.value, Block) and names_identity(entry.value):
            return True
    return False


def _drift(facts: Facts, axes: Sequence[str], poles: Sequence[str]) -> int:
    return sum(leaning(facts.values, axes, pole) for pole in poles)


def _with(facts: Facts, *, privileges: Sequence[str], reforms: Sequence[str] = ()) -> Facts:
    identity = facts.identity or Identity()
    return replace(
        facts,
        identity=replace(identity, privileges=frozenset(privileges), reforms=frozenset(reforms)),
    )


def _admitted(privilege: Privilege, facts: Facts, *, strict: bool) -> bool:
    """Whether the potential and the allow of a privilege hold (``strict``) or are not refused."""
    results = (holds(privilege.potential, facts), holds(privilege.allow, facts))
    return all(result is True for result in results) if strict else False not in results


def complete_privileges(
    book: EstablishmentBook,
    facts: Facts,
    *,
    axes: Sequence[str],
    given: Sequence[str],
) -> tuple[str, ...]:
    """The privileges a state adds to its template's ``given`` ones, most widely held first,
    until it holds the median count of vanilla's countries of its government and level."""
    held = book.held_privileges.get(facts.government, Counter[str]())
    target = book.privilege_counts.get(
        (facts.government, facts.level), book.privilege_counts.get((facts.government, ANY_LEVEL), 0)
    )
    standing = _with(facts, privileges=given)
    kept = [
        name
        for name in given
        if (privilege := book.privileges.get(name)) is None
        or (
            holds(privilege.potential, standing) is not False
            and holds(privilege.allow, standing) is not False
        )
    ]
    pool = sorted(
        (
            privilege
            for privilege in book.privileges.values()
            if held[privilege.name] > 0 and privilege.estate in ESTATES
        ),
        key=lambda p: (-held[p.name], -_drift(facts, axes, p.drifts), p.name),
    )
    added: list[str] = []
    for privilege in pool:
        if len(kept) + len(added) >= target:
            break
        if privilege.name in given or privilege.name in added:
            continue
        current = _with(facts, privileges=(*given, *added))
        after = _with(facts, privileges=(*given, *added, privilege.name))
        if (
            _admitted(privilege, current, strict=True)
            and all(_admitted(book.privileges[name], after, strict=True) for name in added)
            and all(
                _admitted(book.privileges[name], after, strict=False)
                for name in kept
                if name in book.privileges
            )
        ):
            added.append(privilege.name)
    return tuple(added)


def choose_reform(
    book: EstablishmentBook,
    facts: Facts,
    *,
    axes: Sequence[str],
    given: Sequence[str],
    privileges: Sequence[str],
) -> tuple[str, ...]:
    """The one reform vanilla's peers of a state hold for what it is, if any (module note)."""
    if given:
        return ()
    held = book.held_reforms.get(facts.government, Counter[str]())
    current = _with(facts, privileges=privileges)
    candidates = [
        reform
        for reform in book.reforms.values()
        if held[reform.name] > 0
        and reform.government in {"", facts.government}
        and reform.age in {"", FIRST_AGE}
        and reform.potential is not None
        and names_identity(reform.potential)
        and holds(reform.potential, current) is True
        and holds(reform.allow, current) is True
    ]
    if not candidates:
        return ()
    best = min(candidates, key=lambda r: (-held[r.name], -_drift(facts, axes, r.drifts), r.name))
    return (best.name,)


@dataclass(frozen=True, slots=True)
class Established:
    """A state's laws, the privileges and the reform it adds to its template's."""

    laws: tuple[tuple[str, str], ...]
    privileges: tuple[str, ...]
    reforms: tuple[str, ...]


def establish(  # noqa: PLR0913 - a state's template, own fields and identity.
    law_book: LawBook,
    book: EstablishmentBook,
    *,
    include: str,
    fields: Sequence[tuple[str, str]],
    laws: Sequence[tuple[str, str]],
    level: int,
    religion: str,
    culture: str,
) -> Established:
    """Complete a state's laws under the strict reading, then its privileges and reform."""
    identity = identity_of(
        book, law_book, include=include, fields=fields, religion=religion, culture=culture
    )
    completed = complete(
        law_book,
        include=include,
        fields=fields,
        laws=laws,
        level=level,
        religion=religion,
        culture=culture,
        identity=identity,
    )
    facts = country_facts(
        law_book,
        include=include,
        fields=fields,
        laws=completed,
        level=level,
        religion=religion,
        culture=culture,
        identity=identity,
    )
    given, enacted = inherited(law_book, include)
    privileges = complete_privileges(book, facts, axes=law_book.axes, given=given)
    reform = choose_reform(
        book, facts, axes=law_book.axes, given=enacted, privileges=(*given, *privileges)
    )
    return Established(completed, privileges, reform)
