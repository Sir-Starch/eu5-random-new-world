"""The game's own names of its identifiers, in one of its languages, for the window's maps.

The atlas of a world names cultures, religions, raw materials, climates, vegetation and
topography by the game's identifiers (``abipones_culture``, ``goods_gold``). When the game is
installed, the window shows the game's own name of each in the window's language, read from the
game's localization; without the game it shows the identifier made readable (``atlas.pretty``).

Russian and Polish culture names are stems that the game's texts complete (``Абипонск``,
``Achaguańs``, C272); the window completes them as an adjective of *culture* (``Абипонская``,
``Achaguańska``). Read only; nothing is written.

A few texts are built of others (``rank_kingdom_muslim_mamluk_prefix`` is ``$mamluk$``) or of the
slots of a country's name pattern (``$PREFIX$ $RANK$``). ``game_names`` leaves those out, as the
exporter that also uses it always has; ``shown_names`` and ``name_patterns`` resolve them for
the window.
"""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Final

from rnw.eu5_overlay import GameSource, Overlay, from_game

LOCALIZATION: Final[str] = "game/main_menu/localization"
ENTRY: Final[re.Pattern[str]] = re.compile(
    r'^[ \t]*([^\s:#"]+):\d*[ \t]*"(.*)"[ \t]*$', re.MULTILINE
)
# A text with scripted parts, references or formatting is not a plain name.
SCRIPTED: Final[re.Pattern[str]] = re.compile(r"[\[\]$#@]")
# What the window resolves too: a text with ``$key$`` references but no script or formatting.
FORMATTED: Final[re.Pattern[str]] = re.compile(r"[\[\]#@]")
REFERENCE: Final[re.Pattern[str]] = re.compile(r"\$([^$|]+)(?:\|[^$]*)?\$")
SLOT: Final[re.Pattern[str]] = re.compile(r"[A-Z][A-Z0-9_]*")
STEMS: Final[dict[str, tuple[tuple[str, ...], str]]] = {
    "russian": (("ск", "цк"), "ая"),
    "polish": (("ńs", "ws", "js", "ck"), "ka"),
}


def _complete(language: str, key: str, name: str) -> str:
    endings, ending = STEMS.get(language, ((), ""))
    if key.endswith("_culture") and name.endswith(endings):
        return name + ending
    return name


@lru_cache(maxsize=2)
def _read(overlay: Overlay, language: str) -> dict[str, str]:
    """Read one catalogue for all worlds, rather than rereading it for each set of keys."""
    found: dict[str, str] = {}
    folder = f"{LOCALIZATION}/{language}"
    for path in overlay.rfiles_in(folder, f"*_l_{language}.yml").values():
        try:
            text = path.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            continue
        pairs: list[tuple[str, str]] = ENTRY.findall(text)
        for key, value in pairs:
            if key not in found and value and not SCRIPTED.search(value):
                found[key] = _complete(language, key, value)
    return found


def game_names(game_dir: GameSource, language: str, keys: frozenset[str]) -> dict[str, str]:
    """The game's names of ``keys`` in ``language``; keys it has no plain name for are left out."""
    found = _read(from_game(game_dir), language)
    return {key: found[key] for key in keys if key in found}


@lru_cache(maxsize=2)
def _read_linked(overlay: Overlay, language: str) -> dict[str, str]:
    """The catalogue as ``_read`` has it, texts with ``$key$`` references kept unresolved."""
    found: dict[str, str] = {}
    folder = f"{LOCALIZATION}/{language}"
    for path in overlay.rfiles_in(folder, f"*_l_{language}.yml").values():
        try:
            text = path.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            continue
        pairs: list[tuple[str, str]] = ENTRY.findall(text)
        for key, value in pairs:
            if key not in found and value and not FORMATTED.search(value):
                found[key] = value
    return found


def _expand(
    key: str, raw: dict[str, str], *, slots: bool, seen: tuple[str, ...] = ()
) -> str | None:
    """The text of ``key`` with every ``$reference$`` replaced by the text it names; None when
    one names nothing, or the references loop. With ``slots`` an upper-case ``$SLOT$`` that is
    no key stays as it is, for a pattern to fill."""
    template = raw.get(key)
    if template is None or key in seen:
        return None
    parts: list[str] = []
    position = 0
    for match in REFERENCE.finditer(template):
        parts.append(template[position : match.start()])
        reference = match.group(1)
        if reference in raw:
            nested = _expand(reference, raw, slots=slots, seen=(*seen, key))
            if nested is None:
                return None
            parts.append(nested)
        elif slots and SLOT.fullmatch(reference):
            parts.append(f"${reference}$")
        else:
            return None
        position = match.end()
    parts.append(template[position:])
    return "".join(parts)


def shown_names(game_dir: GameSource, language: str, keys: frozenset[str]) -> dict[str, str]:
    """``game_names`` and, for a name made of other texts, the text they make; keys with no
    complete name are left out."""
    raw = _read_linked(from_game(game_dir), language)
    found: dict[str, str] = {}
    for key in keys:
        name = _expand(key, raw, slots=False)
        if name:
            found[key] = _complete(language, key, name)
    return found


def name_patterns(game_dir: GameSource, language: str, keys: frozenset[str]) -> dict[str, str]:
    """The game's name patterns among ``keys`` in ``language``: texts that keep ``$SLOT$``
    markers (``$PREFIX$ $RANK$``) for the parts of a country's name."""
    raw = _read_linked(from_game(game_dir), language)
    found: dict[str, str] = {}
    for key in keys:
        pattern = _expand(key, raw, slots=True)
        if pattern and REFERENCE.search(pattern):
            found[key] = pattern
    return found
