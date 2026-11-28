"""Minimal, span-based rewrites of EU5 text files for a replaced New World.

Each function receives vanilla text and returns edited text: entries that mention a
removed identifier are cut out (whole lines where they stand alone), generated entries
are inserted, and every other byte is kept as it was.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

from rnw.pdx import Block, Edits, Entry, line_span, parse

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping

WORD: Final[re.Pattern[str]] = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
CLASS_LIST_NAMES: Final[tuple[str, ...]] = (
    "sea_zones",
    "lakes",
    "impassable_mountains",
    "non_ownable",
    "volcanoes",
    "earthquakes",
)
OWNED_LOCATIONS: Final[frozenset[str]] = frozenset(
    {
        "own_control_core",
        "own_control_integrated",
        "own_control_conquered",
        "own_control_colony",
        "own_core",
    }
)
LOCATION_REFERENCES: Final[frozenset[str]] = OWNED_LOCATIONS | {
    "control",
    "our_cores_conquered_by_others",
}
PERSONAL_PLACES: Final[tuple[tuple[str, str, str], ...]] = (
    ("04_dynasties.txt", "dynasty_manager", "home"),
    ("05_characters.txt", "character_db", "birth"),
)
KINSHIP: Final[frozenset[str]] = frozenset({"father", "mother", "spouse"})
IDENTITY_MANAGERS: Final[frozenset[str]] = frozenset(
    {"dynasty_manager", "character_db", "religious_order_manager"}
)


def _delete(edits: Edits, text: str, entry: Entry) -> None:
    edits.deletions.append(line_span(text, entry.start, entry.end))


def _words(value: str | Block) -> Iterable[str]:
    if isinstance(value, str):
        yield value
        return
    for entry in value.entries:
        if entry.key is not None:
            yield entry.key
        yield from _words(entry.value)


ORGANIZATIONS: Final[str] = "15_"
SEAT_PREFIX: Final[str] = "location:"


def mentions(entry: Entry, names: set[str]) -> bool:
    """Whether an entry's key or any nested word is in ``names``."""
    if entry.key in names:
        return True
    return any(word in names for word in _words(entry.value))


def _indent_before(text: str, offset: int) -> str:
    line_start = text.rfind("\n", 0, offset) + 1
    prefix = text[line_start:offset]
    return prefix if not prefix.strip() else ""


def rewrite_named_colors(text: str, removed: set[str], added: list[tuple[str, int]]) -> str:
    """Drop removed key/colour lines; append generated declarations."""
    kept = [
        line
        for line in text.splitlines(keepends=True)
        if line.partition("#")[0].split("=", 1)[0].strip() not in removed
    ]
    body = "".join(kept)
    if body and not body.endswith("\n"):
        body += "\n"
    return body + "".join(f"{key} = {color:06x}\n" for key, color in added)


@dataclass(slots=True)
class HierarchyAdditions:
    """Generated provinces per existing area, and new areas per existing region."""

    provinces: dict[str, list[tuple[str, list[str]]]] = field(default_factory=dict)
    areas: dict[str, list[tuple[str, list[tuple[str, list[str]]]]]] = field(default_factory=dict)


def _province_lines(provinces: list[tuple[str, list[str]]], indent: str) -> str:
    return "".join(f"{indent}{name} = {{ {' '.join(keys)} }}\n" for name, keys in provinces)


def _keeps(block: Block, removed: set[str]) -> bool:
    """Whether any location word below survives the removal."""
    return any(word not in removed for word in _location_words(block))


def _location_words(block: Block) -> Iterable[str]:
    for entry in block.entries:
        if isinstance(entry.value, Block):
            yield from _location_words(entry.value)
        elif entry.key is None:
            yield entry.value


def rewrite_definitions(text: str, removed: set[str], additions: HierarchyAdditions) -> str:
    """Cut removed locations (and emptied parents); insert generated hierarchy."""
    root = parse(text)
    edits = Edits()
    for continent in root.entries:
        if not isinstance(continent.value, Block):
            continue
        _rewrite_level(text, continent, removed, additions, edits, depth=0)
    return edits.apply(text)


def _has_additions(entry: Entry, additions: HierarchyAdditions, depth: int) -> bool:
    if not isinstance(entry.value, Block):
        return False
    if depth == 2:  # noqa: PLR2004 - region level
        return bool(additions.areas.get(entry.key or "")) or any(
            _has_additions(child, additions, depth + 1) for child in entry.value.entries
        )
    if depth == 3:  # noqa: PLR2004 - area level
        return bool(additions.provinces.get(entry.key or ""))
    return any(_has_additions(child, additions, depth + 1) for child in entry.value.entries)


def _rewrite_level(  # noqa: PLR0913 - recursive walk carries the shared edit state.
    text: str,
    entry: Entry,
    removed: set[str],
    additions: HierarchyAdditions,
    edits: Edits,
    *,
    depth: int,
) -> None:
    block = entry.value
    if not isinstance(block, Block):
        return
    if not _keeps(block, removed) and not _has_additions(entry, additions, depth):
        _delete(edits, text, entry)
        return
    for child in block.entries:
        if isinstance(child.value, Block) and depth < 4:  # noqa: PLR2004 - provinces are leaves
            _rewrite_level(text, child, removed, additions, edits, depth=depth + 1)
        elif child.key is None and child.value in removed:
            edits.deletions.append((child.start, child.end))
    indent = _indent_before(text, block.close) + "\t"
    name = entry.key or ""
    if depth == 3 and additions.provinces.get(name):  # noqa: PLR2004 - area level
        edits.insert(
            _line_start(text, block.close), _province_lines(additions.provinces[name], indent)
        )
    if depth == 2 and additions.areas.get(name):  # noqa: PLR2004 - region level
        chunks: list[str] = []
        for area, provinces in additions.areas[name]:
            inner = _province_lines(provinces, indent + "\t")
            chunks.append(f"{indent}{area} = {{\n{inner}{indent}}}\n")
        edits.insert(_line_start(text, block.close), "".join(chunks))


def _line_start(text: str, offset: int) -> int:
    start = text.rfind("\n", 0, offset) + 1
    return start if not text[start:offset].strip() else offset


def rewrite_class_lists(text: str, removed: set[str], additions: dict[str, list[str]]) -> str:
    """Remove location tokens from ``default.map`` lists and append generated ones."""
    root = parse(text)
    edits = Edits()
    appended: set[str] = set()
    for entry in root.entries:
        if entry.key not in CLASS_LIST_NAMES or not isinstance(entry.value, Block):
            continue
        for item in entry.value.entries:
            if item.key is None and item.value in removed:
                edits.deletions.append((item.start, item.end))
        new = additions.get(entry.key, [])
        if new and entry.key not in appended:
            appended.add(entry.key)
            edits.insert(entry.value.close, "\n\t# RNW generated\n\t" + " ".join(new) + "\n")
    return edits.apply(text)


def sound_toll_locations(text: str) -> frozenset[str]:
    """The named sea and land endpoints of installed navigational tolls."""
    tolls = parse(text).block("sound_toll")
    if tolls is None:
        return frozenset()
    return frozenset(
        word for row in tolls.entries for word in (row.key, row.value) if isinstance(word, str)
    )


def rewrite_templates(text: str, removed: set[str], lines: list[str]) -> str:
    """Remove removed location templates and append generated template lines."""
    root = parse(text)
    edits = Edits()
    for entry in root.entries:
        if entry.key in removed:
            _delete(edits, text, entry)
    body = edits.apply(text)
    if body and not body.endswith("\n"):
        body += "\n"
    return body + "".join(f"{line}\n" for line in lines)


def _shift_row(
    fields: list[str],
    shifts: dict[str, tuple[int, int]],
    columns: tuple[tuple[int, tuple[int, int]], ...],
    width: int,
) -> list[str]:
    """``fields`` with the coordinates of moved locations shifted: x wraps, y runs north."""
    for key_column, (x_column, y_column) in columns:
        if len(fields) <= max(key_column, x_column, y_column):
            continue
        moved = shifts.get(fields[key_column].strip())
        x, y = fields[x_column].strip(), fields[y_column].strip()
        if moved is not None and x.isdigit() and y.isdigit():
            fields[x_column] = str((int(x) + moved[1]) % width)
            fields[y_column] = str(int(y) - moved[0])
    return fields


def rewrite_csv(  # noqa: PLR0913, PLR0917 - a csv rewrite names its keys, rows and the shifts.
    text: str,
    removed: set[str],
    key_columns: tuple[int, ...],
    rows: list[str],
    shifts: dict[str, tuple[int, int]] | None = None,
    shift_columns: tuple[tuple[int, tuple[int, int]], ...] = (),
    width: int = 0,
) -> str:
    """Drop rows naming removed keys; append rows; keep the header and final-newline style.

    Rows of the moved locations in ``shifts`` (key to rows and columns moved) get the
    coordinates in ``shift_columns`` (a key column and its x and y columns) shifted with them.
    """
    lines = text.split("\n")
    trailing = text.endswith("\n")
    body = [line for line in lines if line] if trailing else list(lines)
    header, data = body[0], body[1:]
    kept = [
        line
        for line in data
        if not any(
            index < len(fields) and fields[index].strip() in removed
            for fields in [line.split(";")]
            for index in key_columns
        )
    ]
    if shifts:
        kept = [
            ";".join(_shift_row(line.split(";"), shifts, shift_columns, width)) for line in kept
        ]
    out = "\n".join([header, *kept, *rows])
    return out + "\n" if trailing else out


POSITION_TEXT: Final[re.Pattern[str]] = re.compile(
    r"(position\s*=\s*\{\s*)(-?\d+(?:\.\d+)?)(\s+-?\d+(?:\.\d+)?\s+)(-?\d+(?:\.\d+)?)"
)


def _shifted_text(text: str, moved: tuple[int, int], width: int) -> str:
    """One locator instance with its position moved: x wraps round the map, z runs north."""
    down, across = moved

    def shift(match: re.Match[str]) -> str:
        x = (float(match.group(2)) + across) % width
        z = float(match.group(4)) - down
        return f"{match.group(1)}{x:.6f}{match.group(3)}{z:.6f}"

    return POSITION_TEXT.sub(shift, text, count=1)


def rewrite_locators(
    text: str,
    removed: set[str],
    instances: list[str],
    shifts: dict[str, tuple[int, int]] | None = None,
    width: int = 0,
) -> str:
    """Drop locator instances of removed locations and append generated ones.

    Instances of the moved locations in ``shifts`` (key to rows and columns moved) are
    replaced by copies at their new positions.
    """
    root = parse(text)
    edits = Edits()
    for top in root.entries:
        if not isinstance(top.value, Block):
            continue
        holder = top.value.first("instances")
        if holder is None or not isinstance(holder.value, Block):
            continue
        copies: list[str] = []
        for item in holder.value.entries:
            if isinstance(item.value, Block):
                ident = item.value.first("id")
                if ident is not None and ident.value in removed:
                    _delete(edits, text, item)
                elif shifts and ident is not None and ident.value in shifts:
                    _delete(edits, text, item)
                    copies.append(
                        "\t\t"
                        + _shifted_text(
                            text[item.start : item.end], shifts[str(ident.value)], width
                        )
                        + "\n"
                    )
        if instances or copies:
            edits.insert(_line_start(text, holder.value.close), "".join([*copies, *instances]))
    return edits.apply(text)


def rewrite_override_locators(text: str, removed: set[str]) -> str:
    """Drop override entries whose ``province`` is removed."""
    root = parse(text)
    edits = Edits()
    for entry in root.entries:
        if isinstance(entry.value, Block):
            province = entry.value.first("province")
            if province is not None and province.value in removed:
                _delete(edits, text, entry)
    return edits.apply(text)


@dataclass(slots=True)
class SetupResult:
    """Edited setup texts and what was cut."""

    texts: dict[str, str]
    deleted: dict[str, int]
    removed_ids: set[str]


def _setup_holders(name: str, root: Block, *, regional: bool) -> Iterable[tuple[Block, bool]]:
    """Each record holder and whether its keys introduce dependent identities."""
    countries = root.block("countries", "countries")
    if countries is not None:
        yield countries, not regional or name == "10_countries.txt"
        return
    for top in root.entries:
        holder = top.value
        if not isinstance(holder, Block):
            continue
        if regional and name == "13_religion.txt" and top.key == "religion_manager":
            # The religion definitions remain installed. Only the individual setup entries
            # name removable saints or modifiers, and those keys are statement types.
            for record in holder.entries:
                if isinstance(record.value, Block):
                    yield record.value, False
        else:
            yield holder, not regional or top.key in IDENTITY_MANAGERS


def retain_country_territory(
    text: str, removed: set[str], replacement_capitals: Mapping[str, str]
) -> str:
    """Keep surviving holdings before setup pruning and validate any required new capital.

    The caller supplies capital choices from its startup plan. Countries whose entire
    territory goes away still pass to the ordinary dependency pruner.
    """
    countries = parse(text).block("countries", "countries")
    if countries is None:
        message = "The setup has no countries block"
        raise ValueError(message)
    edits = Edits()
    for entry in countries.entries:
        if entry.key is None or not isinstance(entry.value, Block):
            continue
        body = entry.value
        kind = body.first("type")
        if kind is not None and kind.value == "pop":
            continue
        owned = owned_locations(body)
        retained = owned - removed
        if not retained:
            continue
        for child in body.entries:
            if child.key in LOCATION_REFERENCES and isinstance(child.value, Block):
                _cut_location_words(text, child, removed, edits)
        capital = body.first("capital")
        if capital is not None and isinstance(capital.value, str) and capital.value in removed:
            replacement = replacement_capitals.get(entry.key)
            if replacement is None or replacement not in retained:
                message = f"{entry.key} needs a replacement capital in its retained territory"
                raise ValueError(message)
            offset = capital.end - len(capital.value)
            edits.deletions.append((offset, capital.end))
            edits.insert(offset, replacement)
    return edits.apply(text)


def owned_locations(country: Block) -> set[str]:
    """The locations a 1337 country owns, including conquered land."""
    return {
        word.value
        for entry in country.entries
        if entry.key in OWNED_LOCATIONS and isinstance(entry.value, Block)
        for word in entry.value.words()
        if isinstance(word.value, str)
    }


def retained_capitals(
    text: str,
    removed: set[str],
    points: Mapping[str, tuple[int, int]],
    width: int,
    *,
    preferred: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Locate new seats for countries that retain land after their capital is replaced."""
    countries = parse(text).block("countries", "countries")
    if countries is None:
        message = "Missing the 1337 country records"
        raise ValueError(message)
    seats: dict[str, str] = {}
    for entry in countries.entries:
        if entry.key is None or not isinstance(entry.value, Block):
            continue
        capital = entry.value.first("capital")
        kept = owned_locations(entry.value) - removed
        if not kept or capital is None or not isinstance(capital.value, str):
            continue
        if capital.value not in removed:
            continue
        chosen = (preferred or {}).get(entry.key)
        if chosen in kept:
            seats[entry.key] = chosen
            continue
        row, column = points[capital.value]

        def distance(place: str, row: int = row, column: int = column) -> tuple[int, str]:
            north, east = points[place]
            across = abs(column - east) % width
            return (row - north) ** 2 + min(across, width - across) ** 2, place

        seats[entry.key] = min(kept, key=distance)
    return seats


def _cut_location_words(text: str, field: Entry, removed: set[str], edits: Edits) -> None:
    if not isinstance(field.value, Block):
        return
    gone = [
        word
        for word in field.value.words()
        if isinstance(word.value, str) and word.value in removed
    ]
    if gone and len(gone) == len(field.value.entries):
        _delete(edits, text, field)
    else:
        for word in gone:
            edits.delete(word)


def prune_regional_setup(  # noqa: PLR0913 - bound geography, surviving seats and generated populations.
    texts: dict[str, str],
    removed: set[str],
    pops_added: dict[str, list[str]],
    *,
    location_replacements: Mapping[str, str],
    replacement_capitals: Mapping[str, str],
    final_locations: set[str],
    surviving_places: Collection[str] = (),
) -> SetupResult:
    """Resolve territorial and personal geography before retiring dependent records."""
    prepared = texts.copy()
    country_file = "10_countries.txt"
    prepared[country_file] = retain_country_territory(
        prepared[country_file], removed, replacement_capitals
    )
    for name, manager, field_name in PERSONAL_PLACES:
        if name not in prepared:
            continue
        text = prepared[name]
        holder = parse(text).block(manager)
        if holder is None:
            message = f"No {manager} block in {name}"
            raise ValueError(message)
        edits = Edits()
        for record in holder.entries:
            field = record.value.first(field_name) if isinstance(record.value, Block) else None
            if (
                field is None
                or not isinstance(field.value, str)
                or field.value not in removed
                or field.value in surviving_places
            ):
                continue
            old = field.value
            target = location_replacements.get(old)
            if target is None or target in removed or target not in final_locations:
                message = f"{name}: {record.key} needs a replacement for {field_name} {old}"
                raise ValueError(message)
            offset = field.end - len(old)
            edits.deletions.append((offset, field.end))
            edits.insert(offset, target)
        prepared[name] = edits.apply(text)
    result = prune_setup(prepared, removed, pops_added, regional=True)
    for name, text in result.texts.items():
        if name.startswith(ORGANIZATIONS):
            result.texts[name] = _rebind_seats(
                name, text, removed, location_replacements, final_locations
            )
    return result


def _rebind_seats(
    name: str,
    text: str,
    removed: set[str],
    location_replacements: Mapping[str, str],
    final_locations: set[str],
) -> str:
    """Point the ``location:`` seats of the organisations that survive at the new places.

    An organisation of a country the world keeps (the Ethiopian patriarchate, seated in
    Alexandria) names a removed location by prefixed key, which the removal of records cannot
    see. It follows the same replacement as every other removed place; none is an error.
    """
    edits = Edits()

    def visit(block: Block) -> None:
        for entry in block.entries:
            if isinstance(entry.value, Block):
                visit(entry.value)
            elif entry.value.startswith(SEAT_PREFIX) and entry.value[len(SEAT_PREFIX) :] in removed:
                old = entry.value[len(SEAT_PREFIX) :]
                target = location_replacements.get(old)
                if target is None or target in removed or target not in final_locations:
                    message = f"{name}: {entry.key} needs a replacement for {old}"
                    raise ValueError(message)
                offset = entry.end - len(old)
                edits.deletions.append((offset, entry.end))
                edits.insert(offset, target)

    visit(parse(text))
    return edits.apply(text)


def _gone_kin(record: Entry, ids: set[str]) -> list[Entry]:
    if not isinstance(record.value, Block):
        return []
    return [
        field
        for field in record.value.entries
        if field.key in KINSHIP and isinstance(field.value, str) and field.value in ids
    ]


def _mentions_except(record: Entry, ids: set[str], ignored: list[Entry]) -> bool:
    if ignored and isinstance(record.value, Block):
        return record.key in ids or any(
            mentions(field, ids) for field in record.value.entries if field not in ignored
        )
    return mentions(record, ids)


def prune_setup(  # noqa: C901, PLR0912 - one fixed-point loop over all setup files.
    texts: dict[str, str],
    removed: set[str],
    pops_added: dict[str, list[str]],
    *,
    regional: bool = False,
) -> SetupResult:
    """Remove every setup record that refers to a removed identifier, to a fixed point.

    Countries are records under ``countries/countries``; members of international
    organisations are removed word by word (an organisation whose members all vanish is
    removed). Keys of deleted records (characters, dynasties, tags) join the removed set
    so dependent records disappear too. Generated locations get empty pop entries.
    Regional replacement checks religion setup entries individually and deletes optional
    kinship fields that point to a retired character.
    """
    ids = set(removed)
    trees = {name: parse(text) for name, text in texts.items()}
    holders = {
        name: list(_setup_holders(name, root, regional=regional)) for name, root in trees.items()
    }
    doomed: dict[str, set[tuple[int, int]]] = {name: set() for name in texts}
    words: dict[str, set[tuple[int, int]]] = {name: set() for name in texts}
    changed = True
    while changed:
        changed = False
        for name, record_holders in holders.items():
            characters = regional and name == "05_characters.txt"
            for holder, introduces_ids in record_holders:
                keyed = Counter(record.key for record in holder.entries if record.key)
                for record in holder.entries:
                    span = (record.start, record.end)
                    if span in doomed[name]:
                        continue
                    if name.startswith("15_") and isinstance(record.value, Block):
                        changed |= _prune_members(record, ids, words[name], doomed[name])
                        continue
                    kin = _gone_kin(record, ids) if characters else []
                    kin_spans = {line_span(texts[name], entry.start, entry.end) for entry in kin}
                    if _mentions_except(record, ids, kin):
                        words[name].difference_update(kin_spans)
                        doomed[name].add(span)
                        unique = (
                            introduces_ids and record.key is not None and keyed[record.key] == 1
                        )
                        if unique and isinstance(record.value, Block):
                            ids.add(record.key or "")
                        changed = True
                    elif kin_spans - words[name]:
                        words[name].update(kin_spans)
                        changed = True
    out: dict[str, str] = {}
    deleted: dict[str, int] = {}
    for name, text in texts.items():
        edits = Edits()
        for start, end in sorted(doomed[name]):
            edits.deletions.append(line_span(text, start, end))
        for start, end in sorted(words[name]):
            edits.deletions.append((start, end))
        if name.startswith("06_") and pops_added:
            holder = trees[name].block("locations")
            if holder is not None:
                lines = "".join(
                    f"{key} = {{\n" + "".join(f"{line}\n" for line in pops) + "}\n"
                    for key, pops in pops_added.items()
                )
                edits.insert(_line_start(text, holder.close), lines)
        out[name] = edits.apply(text)
        deleted[name] = len(doomed[name])
    return SetupResult(out, deleted, ids)


def insert_into_block(text: str, path: tuple[str, ...], addition: str) -> str:
    """Insert ``addition`` before the closing brace of the block at ``path``."""
    block = parse(text).block(*path)
    if block is None:
        message = f"No block {'/'.join(path)}"
        raise KeyError(message)
    edits = Edits()
    edits.insert(_line_start(text, block.close), addition)
    return edits.apply(text)


def drop_block_entries(text: str, path: tuple[str, ...], keys: set[str]) -> str:
    """Remove the entries keyed by ``keys`` from the block at ``path``; other bytes stay."""
    block = parse(text).block(*path)
    if block is None:
        message = f"No block {'/'.join(path)}"
        raise KeyError(message)
    edits = Edits()
    for entry in block.entries:
        if entry.key in keys:
            _delete(edits, text, entry)
    return edits.apply(text)


def _prune_members(
    record: Entry, ids: set[str], words: set[tuple[int, int]], doomed: set[tuple[int, int]]
) -> bool:
    block = record.value
    if not isinstance(block, Block):
        return False
    members = block.first("members")
    if members is None or not isinstance(members.value, Block):
        if mentions(record, ids):
            doomed.add((record.start, record.end))
            return True
        return False
    items = list(members.value.words())
    gone = [item for item in items if item.value in ids]
    others = [entry for entry in block.entries if entry is not members]
    if (items and len(gone) == len(items)) or any(mentions(entry, ids) for entry in others):
        words.difference_update((item.start, item.end) for item in gone)
        doomed.add((record.start, record.end))
        return True
    before = len(words)
    words.update((item.start, item.end) for item in gone)
    return len(words) != before
