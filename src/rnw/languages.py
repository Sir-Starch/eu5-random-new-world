"""The game's official languages, read from the installation (owner, 2026-10-23).

The mod and the generator use exactly the languages the game ships localization for, never a
fixed list: a language that a patch adds is picked up, and one it removes is dropped. The
languages are the folders of ``main_menu/localization`` that hold localization files named for
them (``*_l_<language>.yml``).
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from rnw.eu5_overlay import GameSource

LOCALIZATION: Final[str] = "game/main_menu/localization"
# The language authored text is written in; the others carry it until they are translated.
SOURCE: Final[str] = "english"


class LanguageError(ValueError):
    """An installation whose languages cannot be read."""


def official_languages(game_dir: GameSource) -> tuple[str, ...]:
    """The languages of the installation in name order; English must be among them."""
    if isinstance(game_dir, Path):
        base_dir = game_dir
        layer_roots: tuple[Path, ...] = ()
    else:
        base_dir = game_dir.game_dir
        layer_roots = tuple(layer.resolve(LOCALIZATION) for layer in game_dir.layers)
    root = base_dir / LOCALIZATION
    if not root.is_dir():
        message = f"No localization folder at {root}"
        raise LanguageError(message)
    found: set[str] = set()
    for base in (root, *layer_roots):
        if not base.is_dir():
            continue
        for folder in base.iterdir():
            if folder.is_dir() and next(folder.rglob(f"*_l_{folder.name}.yml"), None) is not None:
                found.add(folder.name)
    languages = tuple(sorted(found))
    if SOURCE not in languages:
        message = f"The installation has no {SOURCE} localization (found: {', '.join(languages)})"
        raise LanguageError(message)
    return languages
