"""What the player writes into a world: lists of names and marks on single locations.

Two documents, kept apart because they live differently:

* **Name lists** (``NameLists``) are a setting of the world before it is made: names the peoples
  draw for their locations, provinces, areas and regions before the generator invents any. They
  do not belong to a seed, so a new seed, the queue and *New world with these settings* keep them.
* **Edits** (``Edits``) belong to one land: the raw material a location is marked to have and the
  name a place is renamed to, both by the place's key. A version of the world (new peoples, new
  resources, other settings on the same land) keeps them; a new seed is another land and drops them.

A world code cannot hold either, as it cannot hold a drawn land. The settings carry only the id of
each (``Settings.custom``: 48 bits of the hash of the document, 0 for none), and the world's
folder, a world file and a transfer carry the document itself, as they carry the drawn land
(``rnw.landmask``). The documents are untrusted input wherever they are read: ``parse_*`` checks
the shape, the sizes and every text before anything uses them. This module reads no game file.

A name is written as typed in every language: Latin letters are written in each language's own
script as the generated names are (``rnw.translit``), letters of another script and digits stay as
they are. Characters the game's text format reads as markup (``$ [ ] # @ |``, quotes, a backslash
and control characters) are refused here, so a name can never alter a localization file.
"""

from __future__ import annotations

import hashlib
import json
import unicodedata
from dataclasses import dataclass
from typing import Final, cast

from rnw.messages import say
from rnw.names import name_key
from rnw.settings import ALL_RESOURCE_FIELDS

FORMAT: Final[int] = 1
NAMES_FILE: Final[str] = "name_lists.json"
EDITS_FILE: Final[str] = "edits.json"
# The kinds of place a name list serves, in the order a window shows them.
NAME_KINDS: Final[tuple[str, ...]] = ("locations", "provinces", "areas", "regions")
MAX_NAME_LENGTH: Final[int] = 32
MAX_LIST_NAMES: Final[int] = 20_000
MAX_MARKS: Final[int] = 60_000
MAX_KEY_LENGTH: Final[int] = 96
MAX_DOCUMENT_BYTES: Final[int] = 4 * 1024 * 1024
ID_BITS: Final[int] = 48
# Every raw material a location can be marked with: the ordinary ones the generator places
# (``settings.ALL_RESOURCE_FIELDS``) and the precious ones.
PRECIOUS_MATERIALS: Final[tuple[str, ...]] = ("goods_gold", "silver", "gems", "pearls")
MATERIALS: Final[tuple[str, ...]] = (*ALL_RESOURCE_FIELDS, *PRECIOUS_MATERIALS)
_ALLOWED_PUNCTUATION: Final[str] = " -'\u2019."
_EDGE_MARKS: Final[str] = "-'\u2019"


class CustomError(ValueError):
    """A document that is damaged, too large, or not one this generator reads, or a name that
    cannot be written. What a player can fix (a name, an edit of another land) carries a
    ``messages.say`` message, so that the window tells it in its own language."""


def clean_name(text: str) -> str:
    """A name as the world writes it: one line, single spaces, composed form; or raise."""
    name = " ".join(unicodedata.normalize("NFC", text).split())
    if not name:
        raise CustomError(say("custom.empty"))
    if len(name) > MAX_NAME_LENGTH:
        raise CustomError(say("custom.long", name=name[:12], limit=MAX_NAME_LENGTH))
    for char in name:
        if not (
            char.isalpha()
            or char.isdigit()
            or char in _ALLOWED_PUNCTUATION
            or unicodedata.category(char).startswith("M")
        ):
            raise CustomError(say("custom.char", char=char, name=name[:12]))
    if not any(char.isalpha() for char in name):
        raise CustomError(say("custom.letter", name=name[:12]))
    if name[0] in _EDGE_MARKS + "." or name[-1] in _EDGE_MARKS:
        raise CustomError(say("custom.edge", name=name[:12]))
    return name


def _key(value: object) -> str:
    if not isinstance(value, str) or not value or len(value) > MAX_KEY_LENGTH:
        message = "A place is named by its key, a short text"
        raise CustomError(message)
    if not all(char.isascii() and (char.isalnum() or char in "_.-") for char in value):
        message = f"A place's key takes letters, digits and _ . - only: {value!r}"
        raise CustomError(message)
    return value


def _land(value: str) -> bool:
    return 0 < len(value) <= MAX_KEY_LENGTH and value.isascii() and value.isalnum()


def document_id(document: dict[str, object]) -> int:
    """The id the settings keep of a document: 48 bits of the hash of its canonical text."""
    text = _canonical(document)
    return int.from_bytes(hashlib.sha256(text).digest()[:6], "big")


def _canonical(document: dict[str, object]) -> bytes:
    return json.dumps(document, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )


def _load(data: bytes, what: str) -> dict[str, object]:
    if len(data) > MAX_DOCUMENT_BYTES:
        message = f"The {what} is larger than {MAX_DOCUMENT_BYTES} bytes"
        raise CustomError(message)
    try:
        loaded = cast("object", json.loads(data.decode("utf-8")))
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as error:
        message = f"The {what} is not a readable document"
        raise CustomError(message) from error
    if not isinstance(loaded, dict):
        message = f"The {what} must be an object"
        raise CustomError(message)
    document = cast("dict[str, object]", loaded)
    if document.get("format") != FORMAT:
        message = f"The {what} has format {document.get('format')!r}; this reads {FORMAT}"
        raise CustomError(message)
    return document


@dataclass(frozen=True, slots=True)
class NameLists:
    """The names the peoples draw before they invent any, one list for each kind of place."""

    lists: tuple[tuple[str, tuple[str, ...]], ...] = ()

    def of(self, kind: str) -> tuple[str, ...]:
        """The names of one kind, in the order the player wrote them."""
        return dict(self.lists).get(kind, ())

    def __bool__(self) -> bool:
        return bool(self.lists)

    def document(self) -> dict[str, object]:
        """The canonical document: only the kinds that have names."""
        return {"format": FORMAT, "lists": {kind: list(names) for kind, names in self.lists}}

    @property
    def id(self) -> int:
        """The id the settings keep: 0 for no list at all."""
        return document_id(self.document()) if self.lists else 0

    def dump(self) -> bytes:
        """The document's bytes, as the world's folder and a world file keep them."""
        return _canonical(self.document())


def name_lists(lists: dict[str, list[str]] | dict[str, tuple[str, ...]]) -> NameLists:
    """Lists from raw text: each name cleaned, names that repeat once, empty kinds dropped.

    Names that differ only in case or accents are the same name here, as the generator treats them.
    """
    unknown = sorted(set(lists) - set(NAME_KINDS))
    if unknown:
        message = f"Unknown kind of place: {', '.join(unknown)}"
        raise CustomError(message)
    kept: list[tuple[str, tuple[str, ...]]] = []
    for kind in NAME_KINDS:
        seen: set[str] = set()
        names: list[str] = []
        for raw in lists.get(kind, ()):
            if not raw.strip():
                continue
            name = clean_name(raw)
            if (folded := name_key(name)) not in seen:
                seen.add(folded)
                names.append(name)
        if len(names) > MAX_LIST_NAMES:
            message = f"A list holds at most {MAX_LIST_NAMES} names"
            raise CustomError(message)
        if names:
            kept.append((kind, tuple(names)))
    return NameLists(tuple(kept))


def parse_name_lists(data: bytes) -> NameLists:
    """Read a name-list document (a file of a world or of a world file) or raise."""
    document = _load(data, "name lists")
    lists = document.get("lists", {})
    if not isinstance(lists, dict):
        message = "The name lists must be an object"
        raise CustomError(message)
    raw: dict[str, list[str]] = {}
    for kind, names in cast("dict[str, object]", lists).items():
        if kind not in NAME_KINDS:
            message = f"Unknown kind of place: {kind!r}"
            raise CustomError(message)
        if not isinstance(names, list) or not all(
            isinstance(name, str) for name in cast("list[object]", names)
        ):
            message = f"The list of {kind} must be a list of names"
            raise CustomError(message)
        raw[kind] = cast("list[str]", names)
    return name_lists(raw)


@dataclass(frozen=True, slots=True)
class Edits:
    """What the player changed on one land: marks and renames, by the place's key."""

    materials: tuple[tuple[str, str], ...] = ()
    names: tuple[tuple[str, str], ...] = ()
    # The land they were made on (``layers.land_key``): a key counts the places of one land, so
    # edits of another would land on other places, and the export refuses them.
    land: str = ""

    def __bool__(self) -> bool:
        return bool(self.materials or self.names)

    def material_of(self, key: str) -> str | None:
        """The raw material a location is marked with, or None."""
        return dict(self.materials).get(key)

    def document(self) -> dict[str, object]:
        """The canonical document: keys sorted, an empty part left out."""
        data: dict[str, object] = {"format": FORMAT}
        if self:
            data["land"] = self.land
        if self.materials:
            data["materials"] = dict(self.materials)
        if self.names:
            data["names"] = dict(self.names)
        return data

    @property
    def id(self) -> int:
        """The id the settings keep: 0 for no edit at all."""
        return document_id(self.document()) if self else 0

    def dump(self) -> bytes:
        """The document's bytes, as the world's folder and a world file keep them."""
        return _canonical(self.document())


def edits(materials: dict[str, str], names: dict[str, str], land: str = "") -> Edits:
    """Edits from raw values: every key and name checked, every material one the game has.

    ``land`` names the land they were made on (``layers.land_key``); edits without a mark or a
    rename have none."""
    marks: list[tuple[str, str]] = []
    for key, material in sorted(materials.items()):
        if material not in MATERIALS:
            message = f"{material!r} is not a raw material the generator knows"
            raise CustomError(message)
        marks.append((_key(key), material))
    renames = [(_key(key), clean_name(name)) for key, name in sorted(names.items())]
    if len(marks) > MAX_MARKS or len(renames) > MAX_MARKS:
        message = f"A land takes at most {MAX_MARKS} marks and {MAX_MARKS} renames"
        raise CustomError(message)
    if (marks or renames) and not _land(land):
        message = "Edits belong to a land: its key is a short text of letters and digits"
        raise CustomError(message)
    return Edits(tuple(marks), tuple(renames), land if marks or renames else "")


def parse_edits(data: bytes) -> Edits:
    """Read an edits document (a file of a world or of a world file) or raise."""
    document = _load(data, "edits")
    parts: dict[str, dict[str, str]] = {"materials": {}, "names": {}}
    for part in parts:
        found = document.get(part, {})
        if not isinstance(found, dict) or not all(
            isinstance(value, str) for value in cast("dict[str, object]", found).values()
        ):
            message = f"The edits' {part} must map keys to texts"
            raise CustomError(message)
        parts[part] = cast("dict[str, str]", found)
    unknown = sorted(set(document) - {"format", "land", *parts})
    if unknown:
        message = f"Unknown part of the edits: {', '.join(unknown)}"
        raise CustomError(message)
    land = document.get("land", "")
    if not isinstance(land, str):
        message = "The edits' land must be a text"
        raise CustomError(message)
    return edits(parts["materials"], parts["names"], land)


def check_id(held: int, found: int, what: str) -> None:
    """Refuse a document that is not the one the settings name (``Settings.custom``)."""
    if held != found:
        message = f"The {what} is not the one this world was made with"
        raise CustomError(message)


@dataclass(frozen=True, slots=True)
class Customs:
    """Both documents of a world, as the export receives them."""

    names: NameLists = NameLists()
    edits: Edits = Edits()

    def __bool__(self) -> bool:
        return bool(self.names or self.edits)
