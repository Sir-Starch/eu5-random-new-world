"""The window's language: chosen, the game's, the system's; its texts and its errors (L1)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from rnw.app.gamenames import game_names, name_patterns, shown_names
from rnw.gui import text as window
from rnw.messages import MESSAGES, say
from rnw.settings import SettingsError
from rnw.translations import WINDOW, problems
from rnw.worldfile import WorldFileError

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

OFFICIAL = tuple(window.LANGUAGE_NAMES)


@pytest.fixture(autouse=True)
def _english() -> Iterator[None]:
    yield
    window.set_language("english")


def test_every_window_text_is_translated_and_current_in_every_language() -> None:
    """The release check of the window: strings, stages and messages."""
    assert problems(WINDOW, window.sources(), OFFICIAL) == []


def test_the_choice_comes_before_the_game_and_the_game_before_the_system() -> None:
    assert window.choose_language("german", "russian", "french") == "german"
    assert window.choose_language("", "russian", "french") == "russian"
    assert window.choose_language("", None, "french") == "french"
    assert window.choose_language("", "klingon", None) == "english"


def test_the_window_speaks_the_language_it_is_given() -> None:
    window.set_language("russian")
    assert window.language() == "russian"
    assert window.text("cancel") != window.STRINGS["cancel"]
    assert window.stage_text("natives") != "Generating native societies"
    window.set_language("klingon")
    assert window.language() == "english"
    assert window.text("cancel") == "Cancel"


def test_errors_are_explained_in_the_windows_language() -> None:
    error = ValueError(say("code.short"))
    assert str(error) == MESSAGES["code.short"]
    assert window.explain(error) == MESSAGES["code.short"]
    window.set_language("german")
    assert window.explain(error) not in {MESSAGES["code.short"], ""}
    damaged = window.explain(WorldFileError("META lists no files"))
    assert "META lists no files" in damaged
    assert "Setting x must be an integer" in window.explain(
        SettingsError("Setting x must be an integer")
    )
    assert window.explain(OSError("disk full")) == "disk full"


def test_the_games_names_are_read_and_stems_completed(tmp_path: Path) -> None:
    folder = tmp_path / "game" / "main_menu" / "localization" / "russian"
    folder.mkdir(parents=True)
    lines = (
        "l_russian:",
        ' abipones_culture: "Абипонск"',
        ' goods_gold: "Золото"',
        ' scripted: "[ROOT.GetName]"',
    )
    _ = (folder / "cultures_l_russian.yml").write_text("\n".join(lines), encoding="utf-8-sig")
    keys = frozenset({"abipones_culture", "goods_gold", "scripted", "absent"})
    assert game_names(tmp_path, "russian", keys) == {
        "abipones_culture": "Абипонская",
        "goods_gold": "Золото",
    }


def test_the_window_resolves_names_made_of_other_texts_and_name_patterns(tmp_path: Path) -> None:
    """``game_names`` (the exporter's) keeps to plain names; the window's ``shown_names`` also
    follows ``$key$`` references, and ``name_patterns`` keeps a pattern's ``$SLOT$`` markers."""
    folder = tmp_path / "game" / "main_menu" / "localization" / "english"
    folder.mkdir(parents=True)
    sultanate_map = "country_name_construction_sultanate_map"
    mam_map = "country_name_construction_prefix_rank_of_name_but_map_is_just_prefix_rank_map"
    _ = (folder / "government_names_l_english.yml").write_text(
        f"""l_english:
 MOR: "Morocco"
 MAM: "Egypt"
 mamluk: "Mamlūk"
 rank_kingdom_muslim: "Sultanate"
 rank_kingdom_muslim_mamluk_prefix: "$mamluk$"
 rank_kingdom_muslim_mamluk: "$rank_kingdom_muslim$"
 {sultanate_map}: "$country_name_construction_prefix_rank_of_name_map$"
 country_name_construction_prefix_rank_of_name_map: "$NAME$"
 {mam_map}: "$PREFIX$ $RANK$"
 broken_ref: "$unknown_loc_key$"
 loop_a: "$loop_b$"
 loop_b: "$loop_a$"
 scripted: "[ROOT.GetName] of $mamluk$"
""",
        encoding="utf-8-sig",
    )
    keys = frozenset(
        {
            "MOR",
            "rank_kingdom_muslim_mamluk_prefix",
            "rank_kingdom_muslim_mamluk",
            sultanate_map,
            mam_map,
            "broken_ref",
            "loop_a",
            "scripted",
        }
    )
    assert game_names(tmp_path, "english", keys) == {"MOR": "Morocco"}
    assert shown_names(tmp_path, "english", keys) == {
        "MOR": "Morocco",
        "rank_kingdom_muslim_mamluk_prefix": "Mamlūk",
        "rank_kingdom_muslim_mamluk": "Sultanate",
    }
    assert name_patterns(tmp_path, "english", keys) == {
        sultanate_map: "$NAME$",
        mam_map: "$PREFIX$ $RANK$",
    }
