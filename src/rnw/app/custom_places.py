"""The places of a finished world a player can mark or rename, found in its atlas.

A window shows the world's atlas, and the player picks places there: a location by its name, the
province, area and region around it by the location. This reads the atlas only (``rnw.atlas``) and
knows no window; the Tauri window does the same in ``desktop/src/lib/editing.ts`` over the same
columns, and both must list the same places.
"""

# numpy scalars read from the atlas's columns are Any to the type checker.
# pyright: reportAny=false

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from rnw import atlas
from rnw.app import custom_draft

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from rnw.app.custom_draft import Draft
    from rnw.atlas import Atlas
    from rnw.wording import Name

LOCATION: Final[str] = "location"
PROVINCE: Final[str] = "province"
AREA: Final[str] = "area"
REGION: Final[str] = "region"
_LAND: Final[int] = atlas.KINDS.index("land")
_WASTELAND: Final[int] = atlas.KINDS.index("wasteland")


@dataclass(frozen=True, slots=True)
class Place:
    """A place the player can rename: what it is, its key, and the name the map shows."""

    kind: str
    key: str
    name: str


@dataclass(frozen=True, slots=True)
class Row:
    """A mark or a rename not applied yet, with where to show it and what it was and becomes.

    ``becomes`` is None when the mark or rename was taken back: the generated one returns."""

    kind: str
    key: str
    cell: int
    place: str
    name: str
    was: str
    becomes: str | None


def places_of(found: Atlas, cell: int, name: Callable[[Name], str]) -> list[Place]:
    """The places of location ``cell`` that can be renamed: the location itself and the province,
    area and region the peoples named (a world made before the keys were recorded has none)."""
    if not 0 <= cell < found.cells or int(found.kinds[cell]) not in {_LAND, _WASTELAND}:
        return []
    facts = atlas.describe(found, cell)
    if facts is None:
        return []
    places = [Place(LOCATION, facts.key, name(facts.name))]
    for kind, key, written in (
        (PROVINCE, facts.province_key, facts.province),
        (AREA, facts.area_key, facts.area),
        (REGION, facts.region_edit_key, facts.region),
    ):
        if key and written is not None:
            places.append(Place(kind, key, name(written)))
    return places


def place_index(found: Atlas) -> dict[str, tuple[str, int]]:
    """Every key the player can rename, with what it names and the first location it is seen at."""
    index: dict[str, tuple[str, int]] = {}
    for cell in range(found.cells):
        if int(found.kinds[cell]) not in {_LAND, _WASTELAND}:
            continue
        _ = index.setdefault(found.keys[cell], (LOCATION, cell))
        for kind, keys in (
            (PROVINCE, found.province_keys),
            (AREA, found.area_keys),
            (REGION, found.region_edit_keys),
        ):
            if keys is not None and keys[cell]:
                _ = index.setdefault(keys[cell], (kind, cell))
    return index


def _folded(text: str) -> str:
    """Lower case without accents, so that a query typed in ASCII finds an accented name."""
    plain = unicodedata.normalize("NFKD", text.casefold())
    return "".join(char for char in plain if not unicodedata.combining(char))


def find_locations(
    found: Atlas, query: str, name: Callable[[Name], str], *, limit: int = 100
) -> list[tuple[int, str]]:
    """The ordinary-land locations whose written name holds ``query``, in map order, at most
    ``limit``: only these take a raw material."""
    needle = _folded(query.strip())
    if not needle:
        return []
    matches: list[tuple[int, str]] = []
    for cell in range(found.cells):
        if int(found.kinds[cell]) != _LAND:
            continue
        written = name(found.names[cell])
        if needle in _folded(written):
            matches.append((cell, written))
            if len(matches) >= limit:
                break
    return matches


def _written(found: Atlas, kind: str, cell: int, name: Callable[[Name], str]) -> str:
    match kind:
        case "province":
            return "" if found.provinces is None else name(found.provinces[cell])
        case "area":
            return name(found.areas[cell])
        case "region":
            return name(found.regions[cell])
        case _:
            return name(found.names[cell])


def pending_rows(
    found: Atlas, draft: Draft, name: Callable[[Name], str], materials: Mapping[str, str]
) -> list[Row]:
    """The marks and renames of ``draft`` that differ from the world's own, marks first, in map
    order; a place the atlas does not know (an edit of another land) is left out."""
    index = place_index(found)
    changed = custom_draft.pending(draft)
    rows: list[Row] = []
    for key in changed["marks"]:
        at = index.get(key)
        if at is None:
            continue
        material = draft.materials.get(key)
        rows.append(
            Row(
                "mark",
                key,
                at[1],
                LOCATION,
                name(found.names[at[1]]),
                found.word("material", int(found.material[at[1]])),
                None if material is None else materials.get(material, material),
            )
        )
    for key in changed["names"]:
        at = index.get(key)
        if at is None:
            continue
        shown = _written(found, at[0], at[1], name)
        rows.append(Row("rename", key, at[1], at[0], shown, shown, draft.names.get(key)))
    return sorted(rows, key=lambda row: (row.kind != "mark", row.cell))
