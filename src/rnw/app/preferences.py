"""What the player chose once and the generator remembers: a JSON file in its data folder."""

from __future__ import annotations

import contextlib
import json
from dataclasses import asdict, dataclass
from typing import TYPE_CHECKING, Final, cast

if TYPE_CHECKING:
    from pathlib import Path

FILE: Final[str] = "preferences.json"


@dataclass(frozen=True, slots=True)
class Preferences:
    """The player's choices; every default keeps the New World hidden."""

    # Show the New World before it is played: in the generator's pictures, in the game's mod
    # list and on the new-game screen, where its countries can then be chosen.
    show_new_world: bool = False
    # The game's folder and the profile's, when the player chose them by hand because they were
    # not found: remembered, so that the question is asked once (ADR 0010, D).
    game_dir: str = ""
    profile_dir: str = ""
    # The window's language as the player chose it; empty follows the game's (rnw.gui.text).
    language: str = ""
    # Which window opens: empty for the Tauri window, "classic" for the Qt one (rnw.gui.start).
    window: str = ""
    # The experimental features (ADR 0013): off until the player ticks them in the settings.
    experimental: bool = False
    # Show a brief "What's new" popup when launching a new generator version for the first time.
    update_notice: bool = True
    # The last generator version seen at launch, so the update popup appears once per new version.
    seen_version: str = ""


def load(data: Path) -> Preferences:
    """The saved choices; a missing or damaged file gives the defaults."""
    with contextlib.suppress(OSError, ValueError, TypeError):
        row = cast("dict[str, object]", json.loads((data / FILE).read_text(encoding="utf-8")))
        return Preferences(
            show_new_world=row.get("show_new_world") is True,
            game_dir=str(row.get("game_dir", "")),
            profile_dir=str(row.get("profile_dir", "")),
            language=str(row.get("language", "")),
            window=str(row.get("window", "")),
            experimental=row.get("experimental") is True,
            update_notice=row.get("update_notice") is not False,
            seen_version=str(row.get("seen_version", "")),
        )
    return Preferences()


def save(data: Path, preferences: Preferences) -> None:
    """Write the choices, whole."""
    data.mkdir(parents=True, exist_ok=True)
    scratch = data / f".{FILE}.new"
    _ = scratch.write_text(json.dumps(asdict(preferences), indent=1), encoding="utf-8")
    _ = scratch.replace(data / FILE)
