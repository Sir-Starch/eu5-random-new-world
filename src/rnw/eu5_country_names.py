"""How the game names a country on its map, for the countries a world keeps (Morocco, the Mamluks).

A generated country has a name the generator wrote. A country the world keeps has the game's:
its tag's text (``MOR: "Morocco"``), or one of the game's *name constructions*
(``country_name_construction.txt``) that builds it from the country's rank and religion, as the
Mamluks' ``$PREFIX$ $RANK$`` (``Mamlūk Sultanate``). The window shows what the game shows, so the
atlas keeps the construction and its parts as data (``wording.reference`` with ``SLOT=key`` fields)
and each window language fills them from the game's own texts.

The rules are read from the installed game, not copied. Only the conditions a generated start can
answer are evaluated: tag, rank, government, reforms, religion and its group, culture and the
type of the country. A condition about anything else (a variable, a game rule, a revolution, a
subject type, a court language) is false, as it is in a start with no history behind it; the
installed-game check in ``tests/test_local_install.py`` names the result for Morocco and the
Mamluks, so a patch that changes it does not pass unseen. Read only.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from rnw.app.gamenames import name_patterns, shown_names
from rnw.eu5_overlay import GameSource, from_game
from rnw.languages import official_languages
from rnw.pdx import Block, Entry, parse
from rnw.wording import Name, reference

if TYPE_CHECKING:
    from collections.abc import Sequence

NAME_CONSTRUCTION: Final[str] = (
    "game/in_game/common/customizable_localization/country_name_construction.txt"
)
COUNTRY_RANKS: Final[str] = "game/in_game/common/customizable_localization/country_ranks.txt"
RELIGIONS: Final[str] = "game/in_game/common/religions"
# A pattern that is only the country's own name (``$NAME$``) needs no construction.
PLAIN: Final[str] = "$NAME$"
RANK_TIERS: Final[dict[str, str]] = {
    "country_rank_is_empire": "rank_empire",
    "country_rank_is_kingdom": "rank_kingdom",
    "country_rank_is_duchy": "rank_duchy",
    "country_rank_is_county": "rank_county",
}


@dataclass(frozen=True, slots=True)
class Standing:
    """What the name rules ask of a country: the entry of ``10_countries.txt`` that sets it up."""

    tag: str
    rank: str
    government: str
    reforms: frozenset[str]
    religion: str
    culture: str
    country_type: str


def religion_groups(game_dir: GameSource) -> dict[str, str]:
    """Religion to its group (``sunni`` to ``muslim``), from the game's religion definitions."""
    overlay = from_game(game_dir)
    groups: dict[str, str] = {}
    if not overlay.is_dir(RELIGIONS):
        return groups
    for text in overlay.dir_texts(RELIGIONS, "*.txt").values():
        for entry in parse(text).entries:
            if entry.key and isinstance(entry.value, Block):
                group = entry.value.first("group")
                if group is not None and isinstance(group.value, str):
                    groups[entry.key] = group.value
    return groups


def _holds(node: Block | None, standing: Standing, group: str) -> bool:
    if node is None:
        return True
    return all(_condition(entry, standing, group) for entry in node.entries if entry.key)


def _condition(entry: Entry, standing: Standing, group: str) -> bool:  # noqa: PLR0911 - the rules
    key, value = entry.key, entry.value
    if key == "AND" and isinstance(value, Block):
        return _holds(value, standing, group)
    if key == "OR" and isinstance(value, Block):
        return any(_condition(child, standing, group) for child in value.entries if child.key)
    if key in {"NOT", "not"} and isinstance(value, Block):
        return not _holds(value, standing, group)
    if key == "religion" and isinstance(value, Block):
        wanted = value.first("group")
        return (
            wanted is not None
            and isinstance(wanted.value, str)
            and wanted.value.removeprefix("religion_group:") == group
        )
    if not isinstance(value, str):
        return False
    if key in RANK_TIERS:
        return (value == "yes") == (standing.rank == RANK_TIERS[key])
    asked = {
        "tag": (value, standing.tag),
        "country_rank": (value.removeprefix("country_rank:"), standing.rank),
        "country_type": (value, standing.country_type),
        "government_type": (value.removeprefix("government_type:"), standing.government),
        "religion": (value.removeprefix("religion:"), standing.religion),
        "religion.group": (value.removeprefix("religion_group:"), group),
        "culture": (value.removeprefix("culture:"), standing.culture),
    }
    if key in asked:
        wanted_value, actual = asked[key]
        return wanted_value == actual
    return key == "has_reform" and value.removeprefix("government_reform:") in standing.reforms


def _localization_key(rules: Block, standing: Standing, group: str) -> str:
    """The key of the first rule whose condition holds, else of the rule marked ``fallback``."""
    fallback = ""
    for entry in rules.find("text"):
        if not isinstance(entry.value, Block):
            continue
        key = entry.value.first("localization_key")
        if key is None or not isinstance(key.value, str):
            continue
        marked = entry.value.first("fallback")
        if marked is not None and marked.value == "yes":
            fallback = key.value
        elif _holds(entry.value.block("trigger"), standing, group):
            return key.value
    return fallback


def _rules(game_dir: GameSource, relative: str, root: str) -> Block:
    found = parse(from_game(game_dir).read_text(relative)).block(root)
    if found is None:
        message = f"{relative} has no {root} rules"
        raise ValueError(message)
    return found


def country_names(game_dir: GameSource, standings: Sequence[Standing]) -> dict[str, Name]:
    """Each country's name on the game's map, as data: its tag's own text, or the name pattern the
    game builds it by with the keys of its parts (``PREFIX``, ``RANK``, ``ADJ`` and the country's
    own ``NAME``) for every window language to fill."""
    construction = _rules(game_dir, NAME_CONSTRUCTION, "country_name_construction")
    ranks = _rules(game_dir, COUNTRY_RANKS, "country_flavor")
    groups = religion_groups(game_dir)
    built = {
        s.tag: (
            _localization_key(construction, s, groups.get(s.religion, "")),
            _localization_key(ranks, s, groups.get(s.religion, "")),
        )
        for s in standings
    }
    wanted = frozenset(f"{base}_map" for base, _ in built.values() if base)
    patterns: dict[str, list[str]] = {key: [] for key in wanted}
    for language in official_languages(game_dir):
        for key, pattern in name_patterns(game_dir, language, wanted).items():
            patterns[key].append(pattern)
    names: dict[str, Name] = {}
    for tag, (base, rank) in built.items():
        found = patterns.get(f"{base}_map", [])
        if all(pattern == PLAIN for pattern in found):
            names[tag] = reference(tag)
            continue
        slots = {
            "PREFIX": f"{rank}_prefix",
            "RANK": rank,
            "NAME": tag,
            "ADJ": f"{tag}_ADJ",
        }
        fields = [
            f"{slot}={key}"
            for slot, key in slots.items()
            if any(f"${slot}$" in pattern for pattern in found) or slot == "NAME"
        ]
        spoken = shown_names(game_dir, "english", frozenset(f.split("=", 1)[1] for f in fields))
        missing = [field for field in fields if field.split("=", 1)[1] not in spoken]
        if missing and all(field.startswith("PREFIX=") for field in missing):
            # The game builds the name with a prefix of the rank that no text defines (Mali's
            # ``rank_empire_mali_prefix``): what it shows is not in its files, so the map shows the
            # country's own name and says nothing of a prefix or a rank [UNKNOWN: in-game text].
            names[tag] = reference(tag)
            continue
        if missing:
            message = (
                f"The game builds the map name of {tag} by {base}, but has no plain text for "
                f"{', '.join(missing)}"
            )
            raise ValueError(message)
        names[tag] = reference(f"{base}_map", *fields)
    return names
