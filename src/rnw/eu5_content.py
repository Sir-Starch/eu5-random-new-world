"""Script edits that carry the content decisions out (content plan, N1).

``content_decisions`` says what becomes of every vanilla object that names the replaced
Americas; this module writes it into the world's mod:

* **Guard.** An object that names a historical American person, place or incident, or that
  needs the vanilla isthmus, is *neutralized* by closing the gate vanilla gives it: the
  ``trigger`` of an event, the ``potential`` of a decision, an advance, a formable or a
  generic action, the ``country_trigger`` of a scripted country name. The object stays in the
  file, so no reference to it dangles, and nothing can fire, offer or apply it.
* **Rebind.** A historical formable gated by a culture that the generated world reuses
  (``AZT_f``, ``INC_f``, ``IRO_f``, ``MAY_f``, ``PUE_f``) keeps its gating and takes as its
  territory the places where that culture lives, as many as the vanilla territory had; its
  start-effect twin in ``on_game_start`` finds the seat of the same religion. A culture too
  thin to carry the formable neutralizes it instead. ``settle_the_frontier_advance`` keeps its
  Old World and Oceanian capitals and takes the whole New World in place of the American
  regions vanilla names, since a generated land country can border unowned land in any of
  them (W7).

Only the lines of the objects named are touched; every other byte of a file stays.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

from rnw.content_decisions import Decision
from rnw.epoch import CURRENT, FORMABLE_REBINDING
from rnw.eu5_canvas import NEW_WORLD
from rnw.eu5_overlay import GameSource, Overlay, from_game
from rnw.eu5_remap import script_files
from rnw.pdx import Block, Edits, Entry, PdxSyntaxError, line_span, parse

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence
    from collections.abc import Set as AbstractSet
    from pathlib import Path

    from rnw.content_check import Checked
    from rnw.content_decisions import Verdict
    from rnw.content_inventory import Consumer
    from rnw.eu5_start import PopCohort
    from rnw.geography import Location

# The block through which vanilla gates each kind of object.
GATES: Final[Mapping[str, str]] = {
    "events": "trigger",
    "common/decisions": "potential",
    "common/advances": "potential",
    "common/generic_actions": "potential",
    "common/formable_countries": "potential",
    "common/building_types": "country_potential",
    "common/scripted_effects": "",
    "common/scripted_country_names": "country_trigger",
}
# Objects that need no edit once the ones that offer them are guarded.
UNGATED: Final[frozenset[str]] = frozenset(
    {"common/scripted_geography", "gfx/map", "menu/achievements"}
)
NEUTRALIZED_REASONS: Final[frozenset[str]] = frozenset(
    {"identity", "canal", "suez", "absent_start"}
)
ALWAYS_NO: Final[str] = "always = no"
FORMABLES: Final[str] = "common/formable_countries"
GAME_START: Final[str] = "common/on_action:on_game_start"
DISCOVERY: Final[str] = "common/scripted_triggers:discovered_any_in_americas_trigger"
FRONTIER: Final[str] = "common/advances:settle_the_frontier_advance"
FRONTIER_ADVANCE: Final[str] = "settle_the_frontier_advance"
# The geographic comparisons of a capital, and the level of the hierarchy each one reads.
GEOGRAPHY: Final[Mapping[str, str]] = {
    "continent": "continent",
    "sub_continent": "subcontinent",
    "region": "region",
    "area": "area",
    "province": "province",
    "location": "key",
}
NAHUATL: Final[str] = "nahuatl"
TENOCHTITLAN: Final[str] = "tenochtitlan"
TERRITORY_KEYS: Final[frozenset[str]] = frozenset({"regions", "areas", "provinces", "locations"})
CULTURE: Final[re.Pattern[str]] = re.compile(r"\bculture\s*=\s*culture:([A-Za-z0-9_]+)")
LANGUAGE: Final[re.Pattern[str]] = re.compile(r"\blanguage\s*=\s*language:([A-Za-z0-9_]+)")
GROUP: Final[re.Pattern[str]] = re.compile(r"\bculture_group:([A-Za-z0-9_]+)")
RELIGION: Final[re.Pattern[str]] = re.compile(r"\breligion\s*=\s*religion:([A-Za-z0-9_]+)")
OWNS_SEAT: Final[re.Pattern[str]] = re.compile(r"(\bowns\s*=\s*location:)([A-Za-z0-9_]+)")
POP_LINE: Final[re.Pattern[str]] = re.compile(
    r"size\s*=\s*([0-9.]+)\s+culture\s*=\s*([A-Za-z0-9_]+)\s+religion\s*=\s*([A-Za-z0-9_]+)"
)
# A culture must hold at least a third of small vanilla territories, capped at one zone's
# core (matching content.RESTORATION_PLACES), and never fewer than three places.
MIN_SHARE: Final[int] = 3
MIN_PLACES: Final[int] = 3
ZONE_MIN_PLACES: Final[int] = 6
LIST_WIDTH: Final[int] = 8
DECISIONS: Final[str] = "common/decisions"
SCALED_CATEGORIES: Final[frozenset[str]] = frozenset({DECISIONS, FORMABLES})
AREA_ITERATORS: Final[frozenset[str]] = frozenset(
    {"any_location_in_area", "any_ownable_location_in_area"}
)
REGION_ITERATORS: Final[frozenset[str]] = frozenset(
    {"any_location_in_region", "any_ownable_location_in_region"}
)
OWNED_ITERATORS: Final[frozenset[str]] = frozenset(
    {"any_owned_location", "any_owned_rural_location"}
)
COUNT_ITERATORS: Final[frozenset[str]] = AREA_ITERATORS | REGION_ITERATORS | OWNED_ITERATORS


class ContentError(ValueError):
    """A decision that the installed scripts cannot carry out."""


@dataclass(frozen=True, slots=True)
class Target:
    """One object to guard: where it stands and the gate that closes it."""

    file: str
    category: str
    ident: str
    gate: str


def guard_targets(
    consumers: Mapping[str, Consumer], verdicts: Mapping[str, Verdict | None]
) -> list[Target]:
    """The objects whose decision is to be neutralized now, with their files and gates."""
    targets: list[Target] = []
    for key, consumer in consumers.items():
        verdict = verdicts[key]
        if consumer.retired or verdict is None or verdict.reason not in NEUTRALIZED_REASONS:
            continue
        if verdict.decision not in {Decision.NEUTRALIZE, Decision.REPLACE}:
            continue
        gate = GATES.get(consumer.category)
        if gate is None:
            if consumer.category in UNGATED:
                continue
            message = f"No gate for {key}: {consumer.category} is neither gated nor ungated"
            raise ContentError(message)
        targets.extend(
            Target(file, consumer.category, consumer.ident, gate) for file in consumer.files
        )
    return targets


def _gate_edit(text: str, entry: Entry, gate: str, edits: Edits) -> None:
    block = entry.value
    if not isinstance(block, Block):
        message = f"{entry.key} is not a block"
        raise ContentError(message)
    if not gate:
        edits.deletions.append((block.open + 1, block.close))
        return
    existing = block.first(gate)
    if existing is None:
        line = text.rfind("\n", 0, block.close) + 1
        if text[line : block.close].strip():  # the brace shares its line with other text
            edits.insert(block.close, f"{gate} = {{ {ALWAYS_NO} }} ")
        else:
            edits.insert(line, f"\t{gate} = {{ {ALWAYS_NO} }}\n")
    elif isinstance(existing.value, Block):
        edits.insert(existing.value.open + 1, f"\n\t\t{ALWAYS_NO}")
    else:
        message = f"{entry.key}: {gate} is not a block"
        raise ContentError(message)


def guard_text(text: str, idents: Iterable[str], gate: str) -> tuple[str, int]:
    """``text`` with the gate of every top-level object in ``idents`` closed; and how many."""
    wanted = set(idents)
    edits = Edits()
    count = 0
    for entry in parse(text).entries:
        if entry.key in wanted:
            _gate_edit(text, entry, gate, edits)
            count += 1
    return (edits.apply(text) if count else text), count


def _decode(raw: bytes) -> tuple[str, str]:
    bom = "\ufeff" if raw.startswith(b"\xef\xbb\xbf") else ""
    return raw.decode("utf-8-sig"), bom


class Scripts:
    """The script files being written: a mod copy where there is one, else the game's file."""

    def __init__(
        self,
        files: Mapping[str, Path],
        outputs: Mapping[str, bytes],
        *,
        overlay: Overlay | None = None,
    ) -> None:
        self._files: Mapping[str, Path] = files
        self._overlay: Overlay | None = overlay
        self._text: dict[str, tuple[str, str]] = {
            relative: _decode(data) for relative, data in outputs.items() if relative in files
        }
        self._dirty: set[str] = set()

    def _source_text(self, relative: str) -> tuple[str, str]:
        path = self._files[relative]
        raw = path.read_bytes()
        bom = "\ufeff" if raw.startswith(b"\xef\xbb\xbf") else ""
        if self._overlay is not None:
            return self._overlay.read_layer_aware(path, f"game/{relative}"), bom
        return raw.decode("utf-8-sig"), bom

    def read(self, relative: str) -> str:
        """The current text of one script file."""
        if relative not in self._text:
            self._text[relative] = self._source_text(relative)
        return self._text[relative][0]

    def original(self, relative: str) -> str:
        """The text the game ships for one script file."""
        return self._source_text(relative)[0]

    def write(self, relative: str, text: str) -> None:
        """Replace the text of one script file."""
        _ = self.read(relative)
        self._text[relative] = (text, self._text[relative][1])
        self._dirty.add(relative)

    def changed(self) -> dict[str, bytes]:
        """The files written to, as bytes, with the byte order mark they had."""
        return {
            relative: (self._text[relative][1] + self._text[relative][0]).encode("utf-8")
            for relative in sorted(self._dirty)
        }


def guard_scripts(scripts: Scripts, targets: Sequence[Target]) -> dict[str, int]:
    """Close the gate of every target; returns the number of objects guarded per category."""
    grouped: dict[tuple[str, str, str], set[str]] = {}
    for target in targets:
        grouped.setdefault((target.file, target.category, target.gate), set()).add(target.ident)
    counts: dict[str, int] = {}
    for (file, category, gate), idents in sorted(grouped.items()):
        text, found = guard_text(scripts.read(file), idents, gate)
        if found < len(idents):
            message = f"{file}: {len(idents) - found} of the objects to neutralize are missing"
            raise ContentError(message)
        scripts.write(file, text)
        counts[category] = counts.get(category, 0) + found
    return dict(sorted(counts.items()))


@dataclass(frozen=True, slots=True)
class _Clause:
    """Boolean combination of culture, language, culture-group and religion predicates."""

    op: str
    value: str = ""
    children: tuple[_Clause, ...] = ()


@dataclass(frozen=True, slots=True)
class Selector:
    """What a formable's ``potential`` asks of a country's culture or religion."""

    cultures: frozenset[str]
    languages: frozenset[str]
    groups: frozenset[str]
    religions: frozenset[str]
    clause: _Clause | None = None

    def empty(self) -> bool:
        """Whether the formable asks for no culture at all."""
        return not (self.cultures or self.languages or self.groups)


def _clause_of(block: Block, *, op: str = "all") -> _Clause | None:
    """Build the boolean predicate tree from a parsed ``potential`` block."""
    children: list[_Clause] = []
    for entry in block.entries:
        if isinstance(entry.value, Block):
            if entry.key == "OR":
                child = _clause_of(entry.value, op="any")
            elif entry.key in {"AND", "culture", "hidden_trigger", "potential"}:
                child = _clause_of(entry.value, op="all")
            else:
                child = None
            if child is not None:
                children.append(child)
            continue
        if entry.key == "culture" and entry.value.startswith("culture:"):
            children.append(_Clause("culture", entry.value.removeprefix("culture:")))
        elif entry.key == "culture.language" and entry.value.startswith("language:"):
            children.append(_Clause("language", entry.value.removeprefix("language:")))
        elif entry.key == "has_culture_group" and entry.value.startswith("culture_group:"):
            children.append(_Clause("group", entry.value.removeprefix("culture_group:")))
        elif entry.key == "religion" and entry.value.startswith("religion:"):
            children.append(_Clause("religion", entry.value.removeprefix("religion:")))
    if not children:
        return None
    return children[0] if len(children) == 1 else _Clause(op, children=tuple(children))


def selector_of(potential: str) -> Selector:
    """The cultures, languages, culture groups and religions a ``potential`` names."""
    try:
        root = parse(potential)
    except PdxSyntaxError:
        clause = None
    else:
        inner = root.block("potential") if len(root.entries) == 1 else None
        clause = _clause_of(inner if inner is not None else root)
    return Selector(
        frozenset(CULTURE.findall(potential)),
        frozenset(LANGUAGE.findall(potential)),
        frozenset(GROUP.findall(potential)),
        frozenset(RELIGION.findall(potential)),
        clause,
    )


@dataclass(frozen=True, slots=True)
class Place:
    """A generated location with the culture and religion that hold most of it."""

    key: str
    culture: str
    religion: str
    population: int


def places(pops: Mapping[str, Sequence[str]]) -> list[Place]:
    """The inhabited generated locations, from the pop lines of the start state."""
    found: list[Place] = []
    for key in sorted(pops):
        size_of: dict[tuple[str, str], int] = {}
        for line in pops[key]:
            match = POP_LINE.search(line)
            if match:
                milli = round(float(match.group(1)) * 1000)
                pair = (match.group(2), match.group(3))
                size_of[pair] = size_of.get(pair, 0) + milli
        if size_of:
            (culture, religion), _ = max(size_of.items(), key=lambda item: (item[1], item[0]))
            found.append(Place(key, culture, religion, sum(size_of.values())))
    return found


def cohort_places(pops: Mapping[str, Sequence[PopCohort]]) -> list[Place]:
    """Inhabited places from the final plan; aggregate cohorts before choosing identity."""
    found: list[Place] = []
    for key in sorted(pops):
        size_of: dict[tuple[str, str], int] = {}
        for pop in pops[key]:
            pair = (pop.culture, pop.religion)
            size_of[pair] = size_of.get(pair, 0) + pop.amount
        if size_of:
            (culture, religion), _ = max(size_of.items(), key=lambda item: (item[1], item[0]))
            found.append(Place(key, culture, religion, sum(size_of.values())))
    return found


def culture_traits(game_dir: GameSource) -> dict[str, tuple[str, frozenset[str]]]:
    """Language and culture groups of every vanilla culture, from ``common/cultures``."""
    overlay = from_game(game_dir)
    traits: dict[str, tuple[str, frozenset[str]]] = {}
    for text in overlay.dir_texts("game/in_game/common/cultures", "*.txt").values():
        for entry in parse(text).entries:
            if entry.key is None or not isinstance(entry.value, Block):
                continue
            language = entry.value.first("language")
            groups = entry.value.block("culture_groups")
            traits[entry.key] = (
                language.value if language and isinstance(language.value, str) else "",
                frozenset(word.value for word in groups.words() if isinstance(word.value, str))
                if groups is not None
                else frozenset(),
            )
    return traits


def _eval_clause(clause: _Clause, place: Place, language: str, groups: frozenset[str]) -> bool:
    """Evaluate a parsed ``potential`` predicate tree against ``place``."""
    if clause.op == "all":
        return all(_eval_clause(child, place, language, groups) for child in clause.children)
    if clause.op == "any":
        return any(_eval_clause(child, place, language, groups) for child in clause.children)
    if clause.op == "culture":
        return place.culture == clause.value
    if clause.op == "language":
        return language == clause.value
    if clause.op == "group":
        return clause.value in groups
    return place.religion == clause.value


def matches(
    selector: Selector,
    place: Place,
    traits: Mapping[str, tuple[str, frozenset[str]]],
    *,
    legacy: bool = False,
) -> bool:
    """Whether the culture and/or religion of ``place`` satisfy ``selector``."""
    if legacy:
        if selector.empty():
            return place.religion in selector.religions
        language, groups = traits.get(place.culture, ("", frozenset()))
        return (
            place.culture in selector.cultures
            or language in selector.languages
            or bool(groups & selector.groups)
        )
    language, groups = traits.get(place.culture, ("", frozenset()))
    if selector.clause is not None:
        return _eval_clause(selector.clause, place, language, groups)
    if selector.empty():
        return place.religion in selector.religions
    culture_ok = (
        place.culture in selector.cultures
        or language in selector.languages
        or bool(groups & selector.groups)
    )
    if selector.religions:
        return culture_ok and place.religion in selector.religions
    return culture_ok


def min_formable_places(vanilla_size: int) -> int:
    """Minimum inhabited locations needed to keep a rebound formable enabled.

    Small vanilla territories keep ``vanilla_size // MIN_SHARE`` down to ``MIN_PLACES``.
    Larger territories cap the floor at ``ZONE_MIN_PLACES`` (matching ``content.RESTORATION_PLACES``
    and two average starting states), because generated continents split cultures into ~10-location
    zones rather than 40-100+ location vanilla blocs.
    """
    return max(MIN_PLACES, min(vanilla_size // MIN_SHARE, ZONE_MIN_PLACES))


def _territory_keys(block: Block, hierarchy: Mapping[str, Location]) -> set[str]:
    """Which vanilla locations the territory lists of a formable cover."""
    wanted: dict[str, set[str]] = {}
    for entry in block.entries:
        if entry.key in TERRITORY_KEYS and isinstance(entry.value, Block):
            wanted[entry.key] = {
                word.value for word in entry.value.words() if isinstance(word.value, str)
            }
    found: set[str] = set()
    for key, location in hierarchy.items():
        if (
            location.region in wanted.get("regions", ())
            or location.area in wanted.get("areas", ())
            or location.province in wanted.get("provinces", ())
            or key in wanted.get("locations", ())
        ):
            found.add(key)
    return found


def territory_size(block: Block, hierarchy: Mapping[str, Location]) -> int:
    """How many vanilla locations the territory lists of a formable cover."""
    return len(_territory_keys(block, hierarchy))


def _list(keys: Sequence[str]) -> str:
    rows = [" ".join(keys[start : start + LIST_WIDTH]) for start in range(0, len(keys), LIST_WIDTH)]
    return "\tlocations = {\n" + "".join(f"\t\t{row}\n" for row in rows) + "\t}\n"


@dataclass(frozen=True, slots=True)
class Basis:
    """What a rebinding reads: the inhabited places, the cultures' traits and the vanilla map."""

    candidates: Sequence[Place]
    traits: Mapping[str, tuple[str, frozenset[str]]]
    hierarchy: Mapping[str, Location]
    continents: Mapping[str, str] = field(default_factory=dict[str, str])
    algorithm: int = CURRENT


@dataclass(frozen=True, slots=True)
class Rebinding:
    """What one formable was bound to."""

    formable: str
    places: tuple[str, ...]
    seat: str
    vanilla_size: int


def rebind_formable(
    text: str,
    entry: Entry,
    vanilla: Block,
    basis: Basis,
    edits: Edits,
) -> Rebinding | None:
    """Edits that give ``entry`` the places of its culture; ``None`` if the culture is too thin."""
    block = entry.value
    if not isinstance(block, Block) or entry.key is None:
        message = "A formable is a block"
        raise ContentError(message)
    potential = block.first("potential")
    if potential is None:
        message = f"{entry.key} has no potential to read a culture from"
        raise ContentError(message)
    selector = selector_of(text[potential.start : potential.end])
    original = _territory_keys(vanilla, basis.hierarchy)
    size = len(original)
    if size == 0:
        message = f"{entry.key}: the vanilla territory names no known location"
        raise ContentError(message)
    legacy = basis.algorithm < FORMABLE_REBINDING
    continents = {basis.hierarchy[key].continent for key in original}
    ranked = sorted(
        (
            place
            for place in basis.candidates
            if (not basis.continents or basis.continents.get(place.key) in continents)
            and matches(selector, place, basis.traits, legacy=legacy)
        ),
        key=lambda place: (-place.population, place.key),
    )
    chosen = ranked[:size]
    minimum = max(MIN_PLACES, size // MIN_SHARE) if legacy else min_formable_places(size)
    if len(chosen) < minimum:
        return None
    territory = [entry_ for entry_ in block.entries if entry_.key in TERRITORY_KEYS]
    for old in territory:
        edits.deletions.append(line_span(text, old.start, old.end))
    keys = sorted(place.key for place in chosen)
    edits.insert(line_span(text, territory[0].start, territory[0].end)[0], _list(keys))
    allow = block.first("allow")
    seat = chosen[0].key
    if allow is not None:
        for match in OWNS_SEAT.finditer(text, allow.start, allow.end):
            edits.deletions.append((match.start(2), match.end(2)))
            edits.insert(match.start(2), seat)
    return Rebinding(entry.key, tuple(keys), seat, size)


def rebind_formables(
    scripts: Scripts,
    basis: Basis,
    rebound: Mapping[str, Sequence[str]],
) -> tuple[dict[str, Rebinding], list[Target]]:
    """Rebind the formables named in ``rebound`` (file -> formable keys).

    Returns what each was bound to and the formables to neutralize instead, because their
    culture is too thin in this world.
    """
    done: dict[str, Rebinding] = {}
    thin: list[Target] = []
    for file, keys in sorted(rebound.items()):
        text = scripts.read(file)
        vanilla = {
            entry.key: entry.value
            for entry in parse(scripts.original(file)).entries
            if entry.key is not None and isinstance(entry.value, Block)
        }
        edits = Edits()
        for entry in parse(text).entries:
            if entry.key is None or entry.key not in keys:
                continue
            found = rebind_formable(text, entry, vanilla[entry.key], basis, edits)
            if found is None:
                thin.append(Target(file, FORMABLES, entry.key, GATES[FORMABLES]))
            else:
                done[entry.key] = found
        scripts.write(file, edits.apply(text))
        missing = set(keys) - done.keys() - {target.ident for target in thin}
        if missing:
            message = f"{file}: formables to rebind are missing: {', '.join(sorted(missing))}"
            raise ContentError(message)
    return done, thin


def rebind_game_start(scripts: Scripts, file: str, *, old_seat: str, seat: str | None) -> bool:
    """Point the start effect for the Nahuatl god at the seat of the religion; ``False`` if none.

    ``old_seat`` is the location the remap put in place of Tenochtitlan. Without a seat
    (the religion is absent from this world) the clause that needed it can never hold.
    """
    text = scripts.read(file)
    for entry in parse(text).entries:
        if entry.key != "on_game_start" or not isinstance(entry.value, Block):
            continue
        body = text[entry.start : entry.end]
        pattern = re.compile(rf"scope:current_country\s*=\s*location:{re.escape(old_seat)}\.owner")
        if not pattern.search(body):
            message = f"on_game_start no longer names location:{old_seat}.owner"
            raise ContentError(message)
        replacement = (
            f"scope:current_country = location:{seat}.owner" if seat is not None else ALWAYS_NO
        )
        scripts.write(
            file, text[: entry.start] + pattern.sub(replacement, body) + text[entry.end :]
        )
        return seat is not None
    message = "No on_game_start in the file"
    raise ContentError(message)


def rebind_discovery(text: str, areas: Sequence[str]) -> str:
    """Bind the installed coastal-discovery trigger to the actual generated sea areas."""
    block = parse(text).block("discovered_any_in_americas_trigger")
    gate = None if block is None else block.block("OR")
    if not areas or block is None or gate is None or len(block.entries) != 1:
        message = "The American coastal-discovery trigger has no expected OR or sea areas"
        raise ContentError(message)
    if any(
        entry.key != "has_discovered_area"
        or not isinstance(entry.value, str)
        or not entry.value.startswith("area:")
        for entry in gate.entries
    ):
        message = "The American coastal-discovery trigger's installed shape changed"
        raise ContentError(message)
    body = (
        "\n\tOR = {\n"
        + "".join(f"\t\thas_discovered_area = area:{area}\n" for area in sorted(set(areas)))
        + "\t}\n"
    )
    return text[: block.open + 1] + body + text[block.close :]


def american_keys(hierarchy: Mapping[str, Location]) -> dict[str, frozenset[str]]:
    """The vanilla New World's keys at each geographic level a script can compare."""
    return {
        level: frozenset(
            getattr(location, field)
            for location in hierarchy.values()
            if location.continent == NEW_WORLD
        )
        for level, field in GEOGRAPHY.items()
    }


def _capital_places(block: Block) -> Iterable[Block]:
    """The ``OR`` lists of every ``original_capital`` comparison inside ``block``."""
    for entry in block.entries:
        if not isinstance(entry.value, Block):
            continue
        if entry.key == "original_capital":
            places_ = entry.value.block("OR")
            if places_ is None or len(entry.value.entries) != 1:
                message = f"{FRONTIER_ADVANCE}: original_capital is not one OR of places"
                raise ContentError(message)
            yield places_
        else:
            yield from _capital_places(entry.value)


def rebind_frontier(text: str, american: Mapping[str, frozenset[str]]) -> tuple[str, int]:
    """``text`` with the advance's American capitals replaced by the New World's continent.

    Vanilla grants settling the frontier to land countries whose original capital lies in
    some named regions; the African and Oceanian ones stay. Returns the text and how many
    American comparisons it replaced. Any other shape of the installed gate stops.
    """
    entry = parse(text).first(FRONTIER_ADVANCE)
    potential = (
        entry.value.block("potential")
        if entry is not None and isinstance(entry.value, Block)
        else None
    )
    if potential is None:
        message = f"{FRONTIER_ADVANCE} has no potential"
        raise ContentError(message)
    lists = list(_capital_places(potential))
    if len(lists) != 1:
        message = f"{FRONTIER_ADVANCE}: expected one original_capital list, found {len(lists)}"
        raise ContentError(message)
    edits = Edits()
    replaced: list[Entry] = []
    for place in lists[0].entries:
        kind, _, key = place.value.partition(":") if isinstance(place.value, str) else ("", "", "")
        if place.key not in GEOGRAPHY or place.op != "=" or kind != place.key:
            message = f"{FRONTIER_ADVANCE}: the installed shape of its capitals changed"
            raise ContentError(message)
        if key in american[place.key]:
            replaced.append(place)
            edits.deletions.append(line_span(text, place.start, place.end))
    if not replaced:
        message = f"{FRONTIER_ADVANCE} no longer names an American capital"
        raise ContentError(message)
    first = replaced[0]
    start = line_span(text, first.start, first.end)[0]
    indent = text[start : first.start] if start < first.start else ""
    ending = "\n" if start < first.start else " "
    edits.insert(start, f"{indent}continent = continent:{NEW_WORLD}{ending}")
    return edits.apply(text), len(replaced)


def _bind_nahuatl_start(
    scripts: Scripts, file: str, candidates: Sequence[Place], remap: Mapping[str, str]
) -> bool:
    if not file:
        message = f"{GAME_START} is no longer to be rebound"
        raise ContentError(message)
    nahuatl = [place for place in candidates if place.religion == NAHUATL]
    seat = max(nahuatl, key=lambda place: (place.population, place.key)).key if nahuatl else None
    return rebind_game_start(scripts, file, old_seat=remap[TENOCHTITLAN], seat=seat)


def geography_sizes(locations: Iterable[Location]) -> dict[tuple[str, str], int]:
    """Location counts by ``("area", name)`` and ``("region", name)``."""
    counts: Counter[tuple[str, str]] = Counter()
    for location in locations:
        counts[("area", location.area)] += 1
        counts[("region", location.region)] += 1
    return dict(counts)


def _inline_scope(block: Block) -> tuple[str, str] | None:
    for entry in block.entries:
        if (
            entry.key in {"area", "region"}
            and entry.op == "="
            and isinstance(entry.value, str)
            and entry.value.startswith(f"{entry.key}:")
        ):
            return entry.key, entry.value.split(":", 1)[1]
    return None


def _iterator_scope(
    key: str, block: Block, enclosing: tuple[str, str] | None
) -> tuple[str, str] | None:
    if key in AREA_ITERATORS:
        return enclosing if enclosing is not None and enclosing[0] == "area" else None
    if key in REGION_ITERATORS:
        return enclosing if enclosing is not None and enclosing[0] == "region" else None
    if key in OWNED_ITERATORS:
        return _inline_scope(block)
    return None


def _scaled_threshold(op: str, current: int, vanilla_size: int, generated_size: int) -> int:
    required = current + 1 if op == ">" else current
    scaled_required = max(
        1, min(generated_size, (required * generated_size + vanilla_size // 2) // vanilla_size)
    )
    return scaled_required - 1 if op == ">" else scaled_required


def _scale_block(
    block: Block,
    enclosing: tuple[str, str] | None,
    vanilla_sizes: Mapping[tuple[str, str], int],
    generated_sizes: Mapping[tuple[str, str], int],
    edits: Edits,
) -> int:
    changed = 0
    for entry in block.entries:
        if not isinstance(entry.value, Block) or entry.key is None:
            continue
        if entry.key.startswith(("area:", "region:")):
            kind, _, name = entry.key.partition(":")
            changed += _scale_block(
                entry.value, (kind, name), vanilla_sizes, generated_sizes, edits
            )
            continue
        target = _iterator_scope(entry.key, entry.value, enclosing)
        if target is not None:
            vanilla_size = vanilla_sizes.get(target, 0)
            generated_size = generated_sizes.get(target, 0)
            if vanilla_size > 0 and generated_size > 0 and generated_size != vanilla_size:
                for child in entry.value.entries:
                    if (
                        child.key == "count"
                        and child.op in {">", ">="}
                        and isinstance(child.value, str)
                        and child.value.isdigit()
                    ):
                        current = int(child.value)
                        if current <= 0:
                            continue
                        updated = _scaled_threshold(child.op, current, vanilla_size, generated_size)
                        if updated != current:
                            start = child.end - len(child.value)
                            edits.deletions.append((start, child.end))
                            edits.insert(start, str(updated))
                            changed += 1
        changed += _scale_block(entry.value, enclosing, vanilla_sizes, generated_sizes, edits)
    return changed


def scale_decision_counts(
    text: str,
    idents: AbstractSet[str],
    vanilla_sizes: Mapping[tuple[str, str], int],
    generated_sizes: Mapping[tuple[str, str], int],
) -> tuple[str, int]:
    """Scale fixed ``count > N`` / ``count >= N`` area/region thresholds to generated sizes."""
    edits = Edits()
    changed = 0
    for entry in parse(text).entries:
        if entry.key in idents and isinstance(entry.value, Block):
            changed += _scale_block(entry.value, None, vanilla_sizes, generated_sizes, edits)
    return (edits.apply(text) if changed else text), changed


def _scale_decisions(
    store: Scripts,
    checked: Checked,
    hierarchy: Mapping[str, Location],
    generated_geography: Mapping[tuple[str, str], int],
) -> int:
    """Scale fixed area/region count comparisons in reused decisions and formables."""
    vanilla_sizes = geography_sizes(hierarchy.values())
    by_file: dict[str, set[str]] = {}
    for key, consumer in checked.consumers.items():
        if (
            consumer.category in SCALED_CATEGORIES
            and checked.verdicts[key].decision in {Decision.KEEP, Decision.REBIND}
            and not consumer.retired
        ):
            for file in consumer.files:
                by_file.setdefault(file, set()).add(consumer.ident)
    scaled_counts = 0
    for file, idents in sorted(by_file.items()):
        rewritten, count = scale_decision_counts(
            store.read(file), idents, vanilla_sizes, generated_geography
        )
        if count:
            store.write(file, rewritten)
            scaled_counts += count
    return scaled_counts


def carry_out(  # noqa: PLR0913, PLR0917 - the decisions need the scripts, the world and the remap.
    game_dir: GameSource,
    scripts: dict[str, bytes],
    checked: Checked,
    candidates: Sequence[Place],
    hierarchy: Mapping[str, Location],
    remap: Mapping[str, str],
    *,
    sea_areas: Sequence[str] = (),
    american_geography: bool = True,
    american_societies: bool | None = None,
    continents: Mapping[str, str] | None = None,
    generated_geography: Mapping[tuple[str, str], int] | None = None,
    algorithm: int = CURRENT,
) -> dict[str, object]:
    """Write every decision of the table that edits scripts into ``scripts``; return the counts.

    Neutralizations close their gates; rebinds read the final plan's population facts.
    The result names what each rebound formable was bound to, so the report shows it.
    """
    overlay = from_game(game_dir)
    store = Scripts(script_files(overlay), scripts, overlay=overlay)
    basis = Basis(candidates, culture_traits(overlay), hierarchy, continents or {}, algorithm)
    american_start = american_geography if american_societies is None else american_societies
    rebound: dict[str, list[str]] = {}
    seat_file = ""
    frontier = 0
    for key, consumer in checked.consumers.items():
        if checked.verdicts[key].decision is not Decision.REBIND:
            continue
        if (key == GAME_START and not american_start) or (
            key in {DISCOVERY, FRONTIER} and not american_geography
        ):
            continue
        if consumer.category == FORMABLES:
            rebound.setdefault(consumer.files[0], []).append(consumer.ident)
        elif key == GAME_START:
            seat_file = consumer.files[0]
        elif key == DISCOVERY:
            file = consumer.files[0]
            store.write(file, rebind_discovery(store.read(file), sea_areas))
        elif key == FRONTIER:
            file = consumer.files[0]
            text, frontier = rebind_frontier(store.read(file), american_keys(hierarchy))
            store.write(file, text)
        else:
            message = f"{key} is to be rebound, and nothing here knows how"
            raise ContentError(message)
    done, thin = rebind_formables(store, basis, rebound)
    generated = {place.key for place in basis.candidates}
    for rebinding in done.values():
        stray = sorted(set(rebinding.places) - generated)
        if stray:
            message = f"{rebinding.formable} is bound to places that are not generated: {stray[:5]}"
            raise ContentError(message)
    scaled_counts = (
        _scale_decisions(store, checked, hierarchy, generated_geography)
        if algorithm >= FORMABLE_REBINDING and generated_geography is not None
        else 0
    )
    guarded = guard_scripts(store, [*guard_targets(checked.consumers, checked.verdicts), *thin])
    start_bound = american_start and _bind_nahuatl_start(store, seat_file, basis.candidates, remap)
    changed = store.changed()
    for relative, data in changed.items():
        try:
            _ = parse(data.decode("utf-8-sig"))
        except PdxSyntaxError as error:
            message = f"{relative} no longer reads after the decisions: {error}"
            raise ContentError(message) from error
    scripts.update(changed)
    return {
        "guarded": guarded,
        "formables": {
            tag: {
                "places": len(found.places),
                "seat": found.seat,
                "vanilla_places": found.vanilla_size,
            }
            for tag, found in sorted(done.items())
        },
        "formables_too_thin": sorted(target.ident for target in thin),
        "frontier_capitals_replaced": frontier,
        "game_start_bound": start_bound,
        "decision_counts_scaled": scaled_counts,
    }
