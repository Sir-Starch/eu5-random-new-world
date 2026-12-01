"""The files of the content plan's stories and unions for one world (content plan, N3).

``content`` decides who is offered what; ``stories`` holds the static story texts. This module
turns the two into the world's mod:

* the events of each family that has a bearer (static, copied) and, per bearer, a hidden *start*
  event bound to the bearer's tag and centre;
* the static modifiers and the estate privilege the stories apply, with the payload copied from the
  vanilla modifier, building or privilege named as their source;
* for each formation a formable of a tag the game does not define (``eu5_formation``) and the
  founding modifier of its family;
* the localization of all of it, in every language.

Nothing here reads the game more than the sources it copies; a source that is gone stops the
export (``StoryError``) instead of being replaced.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from rnw import colonial_names, eu5_formation, eu5_goals, eu5_memories, eu5_missions, eu5_naming
from rnw.content import (
    NATION_FOUNDING,
    ContentPlan,
    Facts,
    HistoricalFacts,
    Opportunity,
    Place,
    State,
)
from rnw.eu5_overlay import GameSource, from_game
from rnw.formations import BY_FAMILY, SPECS, Reform
from rnw.game_texts import Text, localize
from rnw.memory_texts import EVENT_FILE as MEMORY_FILE
from rnw.pdx import Block, parse
from rnw.stories import STORIES
from rnw.storymodel import (
    BUILDING,
    CLEANUP,
    CLEANUP_MONTHS,
    HIDDEN,
    PRIVILEGE,
    PULSE_FILE,
    REFORM,
    STATIC,
    Modifier,
    Privilege,
    Source,
    Story,
    event_keys,
    render_events,
    render_hook,
)
from rnw.wording import english

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping, Sequence

    from rnw.game_texts import Entry
    from rnw.loc_keys import KeySpace
    from rnw.wording import Name

NAMESPACE: Final[str] = "rnw_story"
FIRST_START: Final[int] = 1001
STATIC_DIR: Final[str] = "game/main_menu/common/static_modifiers"
BUILDING_DIR: Final[str] = "game/in_game/common/building_types"
PRIVILEGE_DIR: Final[str] = "game/in_game/common/estate_privileges"
REFORM_DIR: Final[str] = "game/in_game/common/government_reforms"
REFORMS_FILE: Final[str] = "in_game/common/government_reforms/rnw_formations.txt"
MODIFIERS_FILE: Final[str] = "main_menu/common/static_modifiers/rnw_story_modifiers.txt"
PRIVILEGES_FILE: Final[str] = "in_game/common/estate_privileges/rnw_story.txt"
EVENTS_DIR: Final[str] = "in_game/events"
START_FILE: Final[str] = f"{EVENTS_DIR}/rnw_story.txt"
LOCALIZATION: Final[str] = "main_menu/localization"


class StoryError(ValueError):
    """A source, a colour or a name that the stories lean on is gone from the installation."""


@dataclass(frozen=True, slots=True)
class Payload:
    """The effect lines of a vanilla source, and its declared category and decay."""

    lines: tuple[str, ...]
    category: str
    decaying: bool


@dataclass(frozen=True, slots=True)
class Written:
    """The files of the stories and unions of a world, and what they hold."""

    files: dict[str, bytes]
    stats: dict[str, object]


def _entries(texts: Iterable[str]) -> dict[str, tuple[str, Block]]:
    """Every top-level block of the ``.txt`` texts with its file's text."""
    found: dict[str, tuple[str, Block]] = {}
    for text in texts:
        for entry in parse(text).entries:
            if entry.key is not None and isinstance(entry.value, Block):
                _ = found.setdefault(entry.key, (text, entry.value))
    return found


def _lines(text: str, block: Block, skip: frozenset[str]) -> tuple[str, ...]:
    return tuple(
        text[entry.start : entry.end].strip() for entry in block.entries if entry.key not in skip
    )


type Folders = dict[str, dict[str, tuple[str, Block]]]


def payload(game_dir: GameSource, source: Source, *, folders: Folders | None = None) -> Payload:
    """The effect lines of ``source`` in the installation; raises if it is gone or empty.

    ``folders`` keeps the blocks of each folder read, so the payloads of one world parse each
    of the game's files once.
    """
    overlay = from_game(game_dir)
    directory = {
        STATIC: STATIC_DIR,
        BUILDING: BUILDING_DIR,
        PRIVILEGE: PRIVILEGE_DIR,
        REFORM: REFORM_DIR,
    }[source.kind]
    if folders is None:
        blocks = _entries(overlay.dir_texts(directory, "*.txt").values())
    else:
        blocks = folders.get(directory)
        if blocks is None:
            blocks = folders[directory] = _entries(overlay.dir_texts(directory, "*.txt").values())
    found = blocks.get(source.name)
    if found is None:
        message = f"The {source.kind} {source.name} is gone from the installation"
        raise StoryError(message)
    text, block = found
    category = ""
    decaying = False
    if source.kind == STATIC:
        data = block.block("game_data")
        if data is not None:
            kind = data.first("category")
            category = kind.value if kind is not None and isinstance(kind.value, str) else ""
            flag = data.first("decaying")
            decaying = flag is not None and flag.value == "yes"
        lines = _lines(text, block, frozenset({"game_data"}))
    else:
        inner = block.block(source.block)
        if inner is None:
            message = f"The {source.kind} {source.name} has no {source.block}"
            raise StoryError(message)
        lines = _lines(text, inner, frozenset())
    if not lines:
        message = f"The {source.kind} {source.name} has nothing to copy"
        raise StoryError(message)
    return Payload(lines, category, decaying)


def modifier_block(modifier: Modifier, copied: Payload) -> str:
    """One static modifier of the mod: its category and the copied effect lines."""
    if copied.category and copied.category != modifier.category:
        message = f"{modifier.name} is {modifier.category} but its source is {copied.category}"
        raise StoryError(message)
    head = [f"{modifier.name} = {{", "\tgame_data = {", f"\t\tcategory = {modifier.category}"]
    if copied.decaying:
        head.append("\t\tdecaying = yes")
    head.append("\t}")
    return "\n".join([*head, *(f"\t{line}" for line in copied.lines), "}"]) + "\n"


def privilege_block(privilege: Privilege, copied: Payload) -> str:
    """One estate privilege of the mod, opened by a variable, with the copied modifier."""
    inner = "\n".join(f"\t\t{line}" for line in copied.lines)
    return (
        f"{privilege.name} = {{\n"
        f"\testate = {privilege.estate}\n\n"
        f"\tpotential = {{\n\t\thas_variable = {privilege.opened_by}\n\t}}\n\n"
        f"\tcountry_modifier = {{\n{inner}\n\t}}\n"
        "}\n"
    )


def reform_block(reform: Reform, copied: Payload) -> str:
    """A government reform of the mod, opened by its formation, with the copied country modifier."""
    inner = "\n".join(f"\t\t{line}" for line in copied.lines)
    return (
        f"{reform.name} = {{\n"
        "\tunique = yes\n"
        "\tpotential = {\n"
        f"\t\thas_unlocked_government_reform_trigger = {{ type = {reform.name} }}\n"
        "\t}\n"
        f"\tcountry_modifier = {{\n{inner}\n\t}}\n"
        "\tyears = 2\n"
        "}\n"
    )


def start_event(number: int, opportunity: Opportunity, story: Story) -> str:
    """The hidden event that starts a story for its bearer at its centre."""
    start = opportunity.start
    opening, closing = story.event(story.nodes[0].number), story.event(CLEANUP)
    sets = f"\t\tset_variable = {{ name = {story.centre} value = location:{opportunity.centre} }}\n"
    owns = f"\t\towns = location:{opportunity.centre}\n"
    if story.holds_other:
        owns += f"\t\towns = location:{opportunity.other}\n"
    if story.other:
        sets += (
            f"\t\tset_variable = {{ name = {story.other} value = location:{opportunity.other} }}\n"
        )
    return (
        f"{NAMESPACE}.{number} = {{\n"
        f"{HIDDEN}"
        "\tfire_only_once = yes\n\n"
        "\tdynamic_historical_event = {\n"
        f"\t\ttag = {opportunity.bearer}\n"
        f"\t\tfrom = {start.year}.1.1\n"
        f"\t\tto = {start.until}.1.1\n"
        f"\t\tmonthly_chance = {start.chance}\n"
        "\t}\n\n"
        f"\ttrigger = {{\n{owns}\t}}\n\n"
        "\timmediate = {\n"
        f"{sets}"
        f"\t\ttrigger_event_non_silently = {{ id = {opening} }}\n"
        f"\t\ttrigger_event_silently = {{ id = {closing} months = {CLEANUP_MONTHS} }}\n"
        "\t}\n"
        "}\n"
    )


def start_events(plan: ContentPlan) -> tuple[str, dict[str, str]]:
    """The script of the start events, and which event starts which opportunity."""
    by_family = {story.family: story for story in STORIES}
    ordered = sorted(plan.opportunities, key=lambda item: (item.family, item.bearer))
    blocks = [f"namespace = {NAMESPACE}\n\n"]
    ids: dict[str, str] = {}
    for offset, opportunity in enumerate(ordered):
        number = FIRST_START + offset
        ids[opportunity.ident] = f"{NAMESPACE}.{number}"
        blocks.append(start_event(number, opportunity, by_family[opportunity.family]) + "\n")
    return "".join(blocks).rstrip("\n") + "\n", ids


def _yaml(language: str, entries: Mapping[str, str]) -> bytes:
    lines = [f"l_{language}:"] + [f' {key}: "{value}"' for key, value in entries.items()]
    return ("\n".join(lines) + "\n").encode("utf-8-sig")


def _formations(  # noqa: PLR0913 - the formables read the plan, the names and the game.
    game_dir: GameSource,
    plan: ContentPlan,
    identities: Sequence[eu5_formation.Identity],
    files: dict[str, bytes],
    texts: dict[str, Entry],
    *,
    names: tuple[Mapping[str, Name], Mapping[str, Name]],
    keys: KeySpace | None,
    folders: Folders,
) -> list[str]:
    """Add the formables' files and texts; return their families' founding modifiers.

    ``names`` are the world's place names and region names, which offer founders a second name.
    """
    families = {formation.family for formation in plan.formations}
    specs = [spec for spec in SPECS if spec.family in families]
    eu5_formation.check_installation(game_dir, specs)
    choices = eu5_naming.namings(
        [(f, i.tag, i.name) for f, i in zip(plan.formations, identities, strict=True)],
        *names,
        keys,
    )
    if choices:
        files[eu5_naming.EVENT_FILE] = eu5_naming.events(list(choices.values())).encode("utf-8-sig")
        texts.update(eu5_naming.texts(list(choices.values())))
    written = eu5_formation.files(
        plan.formations,
        identities,
        {tag: eu5_naming.fires(naming) for tag, naming in choices.items()},
    )
    goals = eu5_goals.files(plan.formations, identities)
    if goals:
        eu5_goals.check_installation(game_dir)
    roads = eu5_missions.roads(plan.formations, identities, keys)
    if roads:
        eu5_missions.check_installation(game_dir)
        goals[eu5_missions.MISSIONS_FILE] = eu5_missions.missions(roads)
        texts.update(eu5_missions.texts(roads))
    for path, text in {**written, **goals}.items():
        files[path] = text.encode("utf-8-sig")
    texts.update(eu5_formation.texts(plan.formations, identities))
    for spec in specs:
        for key in (
            f"STATIC_MODIFIER_NAME_{spec.modifier.name}",
            f"STATIC_MODIFIER_DESC_{spec.modifier.name}",
        ):
            texts[key] = Text(key)
    reforms = [spec.reform for spec in specs if spec.reform is not None]
    if reforms:
        files[REFORMS_FILE] = "\n".join(
            reform_block(reform, payload(game_dir, reform.source, folders=folders))
            for reform in reforms
        ).encode("utf-8-sig")
        for reform in reforms:
            texts[reform.name] = Text(reform.name)
            texts[f"{reform.name}_desc"] = Text(f"{reform.name}_desc")
    return [
        modifier_block(spec.modifier, payload(game_dir, spec.modifier.source, folders=folders))
        for spec in specs
    ]


def build(  # noqa: PLR0913 - the stories need the plan, the installation and the world's identities.
    game_dir: GameSource,
    plan: ContentPlan,
    *,
    names: Mapping[str, Name],
    tags: Sequence[str],
    languages: Sequence[str],
    seed: int,
    taken: frozenset[tuple[int, int, int]],
    regions: Mapping[str, Name] | None = None,
    memories: Sequence[eu5_memories.Memory] = (),
    keys: KeySpace | None = None,
) -> Written:
    """Every file of the stories, formables, colonial names and memory events of one world.

    ``regions`` are the regions of the generated land with their names; each gets colonial names.
    ``memories`` are the events of the recorded past (N9). ``keys`` is the world's key space,
    which hands out the formables' own localization keys (``loc_keys``).
    """
    files: dict[str, bytes] = {}
    texts: dict[str, Entry] = {}
    present = {opportunity.family for opportunity in plan.opportunities}
    if any(BY_FAMILY[formation.family].founds for formation in plan.formations):
        present.add(NATION_FOUNDING)
    stories = [story for story in STORIES if story.pulse is not None or story.family in present]
    modifiers: list[str] = []
    privileges: list[str] = []
    overlay = from_game(game_dir)
    folders: Folders = {}
    for story in stories:
        files[f"{EVENTS_DIR}/{story.namespace}.txt"] = render_events(story).encode("utf-8-sig")
        texts.update({key: Text(key) for key in event_keys(story)})
        modifiers += [
            modifier_block(m, payload(overlay, m.source, folders=folders)) for m in story.modifiers
        ]
        privileges += [
            privilege_block(p, payload(overlay, p.source, folders=folders))
            for p in story.privileges
        ]
    ids: dict[str, str] = {}
    if plan.opportunities:
        script, ids = start_events(plan)
        files[START_FILE] = script.encode("utf-8-sig")
    if any(story.pulse is not None for story in stories):
        files[PULSE_FILE] = render_hook(stories).encode("utf-8-sig")
    identities: list[eu5_formation.Identity] = []
    if plan.formations:
        identities = eu5_formation.identities(
            plan.formations, names, tags, seed, taken, regions=regions, keys=keys
        )
        modifiers += _formations(
            overlay,
            plan,
            identities,
            files,
            texts,
            names=(names, regions or {}),
            keys=keys,
            folders=folders,
        )
    numbered: list[int] = []
    if memories:
        eu5_memories.check_installation(overlay)
        restored = eu5_memories.restorations(plan.formations, [i.tag for i in identities])
        numbered = eu5_memories.numbers(memories, keys)
        script = eu5_memories.events(memories, restored, numbered)
        files[MEMORY_FILE] = script.encode("utf-8-sig")
        texts.update(eu5_memories.texts(memories, numbered))
    if regions:
        colonial_names.check_installation(overlay)
        files[colonial_names.NAMES_FILE] = colonial_names.script(list(regions)).encode("utf-8-sig")
        texts.update(colonial_names.texts(regions))
    if modifiers:
        files[MODIFIERS_FILE] = "\n".join(modifiers).encode("utf-8-sig")
    if privileges:
        files[PRIVILEGES_FILE] = "\n".join(privileges).encode("utf-8-sig")
    if texts:
        for language in languages:
            files[f"{LOCALIZATION}/{language}/rnw_story_l_{language}.yml"] = _yaml(
                language, localize(texts, language)
            )
    stats: dict[str, object] = {
        "opportunities": plan.count(),
        "starts": ids,
        "historical_bindings": {
            opportunity.ident: list(opportunity.history_causes)
            for opportunity in plan.opportunities
            if opportunity.history_causes
        },
        "pulses": [story.family for story in stories if story.pulse is not None],
        "colonial_names": len(regions or {}) * len(colonial_names.TRADITIONS),
        "absences": {absence.family: absence.reason for absence in plan.absences},
        "restorations_passed": dict(plan.passed),
        "memories": eu5_memories.stats(memories, numbered),
        "formations": {
            identity.tag: {
                "family": formation.family,
                "name": english(identity.name),
                "places": len(formation.places),
                "states": list(formation.states),
                **({"basis": formation.basis} if formation.basis else {}),
                **({"region": formation.region} if formation.region else {}),
                **({"continent": formation.continent} if formation.continent else {}),
                **({"throne": formation.throne} if formation.throne else {}),
            }
            for formation, identity in zip(plan.formations, identities, strict=True)
        },
    }
    return Written(files, stats)


def facts_of(  # noqa: PLR0913 - the plan reads the countries, the cells, the rivers and the holy places.
    *,
    keys: Sequence[str],
    population: Mapping[str, int],
    ranks: Mapping[str, str],
    religion: Mapping[str, str],
    river: Mapping[str, int],
    states: Sequence[tuple[str, tuple[str, ...], str, str]],
    holy: Sequence[str],
    links: Sequence[tuple[str, str]],
    relief: Mapping[str, str] | None = None,
    culture: Mapping[str, str] | None = None,
    seas: Mapping[str, Collection[str]] | None = None,
    groups: Mapping[str, Collection[str]] | None = None,
    subjects: Collection[tuple[str, str]] = (),
    history: HistoricalFacts | None = None,
    regions: Mapping[str, str] | None = None,
    continents: Mapping[str, str] | None = None,
    oceans: Mapping[str, str] | None = None,
) -> Facts:
    """The facts of a world from its parts: ``states`` are (tag, members, capital, religion);
    ``regions`` and ``continents`` give each place's generated region and continent keys,
    ``oceans`` each sea zone's continent key."""
    owner: dict[str, str] = {}
    table: dict[str, State] = {}
    for tag, members, capital, faith in states:
        table[tag] = State(tag, capital, faith)
        owner.update(dict.fromkeys(members, tag))
    relief = relief or {}
    culture = culture or {}
    seas = seas or {}
    regions = regions or {}
    continents = continents or {}
    places = {
        key: Place(
            key,
            population[key],
            river.get(key, 0),
            ranks.get(key, ""),
            religion.get(key, ""),
            owner.get(key, ""),
            relief.get(key, ""),
            culture.get(key, ""),
            frozenset(seas.get(key, ())),
            regions.get(key, ""),
            continents.get(key, ""),
        )
        for key in keys
        if population.get(key, 0) > 0
    }
    present = frozenset(places)
    return Facts(
        places,
        table,
        frozenset(key for key in holy if key in present),
        frozenset((a, b) for a, b in links if a in present and b in present),
        {name: frozenset(found) for name, found in (groups or {}).items()},
        frozenset(subjects),
        history,
        dict(oceans or {}),
    )
