"""Overlay EU5 base/DLC files with scenario mod layers (read only).

Vanilla EU5 places virtual files under ``<game_dir>/game/...``. Mod layers such as
``1444 - The Dawn of Discovery`` place overrides and additions directly under ``<mod_dir>/...``
with the same virtual relative paths (``in_game/...``, ``main_menu/...``, ``loading_screen/...``).
Only text, setup, country, script and localization lookups pass through the overlay; binary map,
terrain, water and shader reads remain untouched under ``game_dir``.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, cast

from rnw import scenarios
from rnw.messages import say

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping
    from pathlib import Path

WORKSHOP_APP: Final[str] = "3450310"
# 1444 v0.4.0 has two isolated syntax slips that stop the strict PDX parser. Fix only those exact
# substrings when reading from the 1444 mod layer so later fixes pass through unchanged and any
# other malformed file still fails explicitly.
_BOURBON_END_DATE_TYPO: Final[tuple[str, str]] = (
    "end_date = 1341.1.1 end_date =  regnal_number = 1",
    "end_date = 1341.1.1 regnal_number = 1",
)
_TIMUR_COMMENT_BRACE: Final[re.Pattern[str]] = re.compile(
    r"(#\troot = \{ trigger_event_non_silently = rise_of_timur\.3 \}\r?\n\t\t)\}",
)
# A third slip passes the strict parser but not the engine: ``TRG`` is defined in no setup file of
# EU5 1.4.9 or of the mod itself, so the engine logs "Unknown country 'TRG'", reads the block's keys
# as countries and silently drops every entry after it (all later 1444 tags and, in a generated
# world, the appended natives). Observed with 1444 v0.4.0 on 1.4.9 [V-GAME]. Remove the entry.
_TRG_ENTRY: Final[re.Pattern[str]] = re.compile(
    r"\n    TRG = \{\r?\n(?:(?!\n    \}).)*\n    \}\r?\n(?:\r?\n    # --- TRG ---\r?\n)?",
    re.DOTALL,
)
_MOD_ROOT_PARTS: Final[int] = 2


class ScenarioLayerError(ValueError):
    """A required scenario mod layer is missing or unreadable."""


@dataclass(frozen=True, slots=True)
class ModLayer:
    """One active compatibility mod layer overlaid on top of vanilla + DLCs."""

    key: str
    root: Path
    scenario: str = scenarios.DAWN_OF_DISCOVERY_KEY

    @property
    def prefix(self) -> str:
        """Manifest key prefix recorded in ``inputs.json``."""
        return f"mods/{self.key}"

    def resolve(self, virtual_relative: str) -> Path:
        """Path inside ``root`` for a virtual ``game/...`` or bare mod path."""
        sub = "" if virtual_relative == "game" else virtual_relative.removeprefix("game/")
        return self.root / sub if sub else self.root

    def normalize(self, virtual_relative: str, text: str) -> str:
        """Normalize known syntax slips in pinned third-party mod text without silent fallbacks."""
        sub = "" if virtual_relative == "game" else virtual_relative.removeprefix("game/")
        if self.scenario == scenarios.DAWN_OF_DISCOVERY_KEY:
            if sub == "main_menu/setup/1337/10_countries.txt":
                old, new = _BOURBON_END_DATE_TYPO
                text = text.replace(old, new, 1)
                text = _TRG_ENTRY.sub("\n", text, count=1)
                if "\n    TRG = {" in text:
                    message = f"{scenarios.DAWN_OF_DISCOVERY_TITLE}: undefined country TRG remains."
                    raise ScenarioLayerError(message)
                return text
            if sub == "in_game/common/on_action/_hardcoded.txt":
                fixed, count = _TIMUR_COMMENT_BRACE.subn(r"\1#}", text, count=1)
                if count:
                    return fixed
        return text


@dataclass(frozen=True, slots=True)
class Overlay:
    """Effective game tree formed by ``game_dir`` followed by zero or more ``ModLayer``s."""

    game_dir: Path
    layers: tuple[ModLayer, ...] = ()
    scenario: str = scenarios.VANILLA_KEY

    @property
    def start_year(self) -> int:
        """Campaign start year for this overlay."""
        return scenarios.start_year_of(self.scenario)

    def extra_roots(self) -> dict[str, Path]:
        """Extra manifest roots keyed by ``layer.prefix`` for input recording."""
        return {layer.prefix: layer.root for layer in self.layers}

    def locate(self, relative: str) -> tuple[Path, ModLayer | None]:
        """Winning path on disk and its owning layer (``None`` for base ``game_dir``)."""
        for layer in reversed(self.layers):
            candidate = layer.resolve(relative)
            if candidate.exists():
                return candidate, layer
        return self.game_dir / relative, None

    def is_file(self, relative: str) -> bool:
        """Whether ``relative`` resolves to a regular file in the overlay."""
        path, _ = self.locate(relative)
        return path.is_file()

    def is_dir(self, relative: str) -> bool:
        """Whether any source holds a directory at ``relative``."""
        if (self.game_dir / relative).is_dir():
            return True
        return any(layer.resolve(relative).is_dir() for layer in self.layers)

    def read_bytes(self, relative: str) -> bytes:
        """Raw bytes of the winning file at ``relative``."""
        path, _ = self.locate(relative)
        return path.read_bytes()

    def has_bom(self, relative: str) -> bool:
        """Whether the winning file at ``relative`` starts with a UTF-8 BOM."""
        return self.read_bytes(relative).startswith(b"\xef\xbb\xbf")

    def read_text(self, relative: str) -> str:
        """Normalized text of the winning file at ``relative``."""
        path, layer = self.locate(relative)
        text = path.read_text(encoding="utf-8-sig")
        return layer.normalize(relative, text) if layer is not None else text

    def read_layer_aware(self, path: Path, virtual_relative: str) -> str:
        """Read ``path`` and apply layer normalization if ``path`` belongs to an active layer."""
        text = path.read_text(encoding="utf-8-sig")
        for layer in reversed(self.layers):
            try:
                _ = path.relative_to(layer.root)
            except ValueError:
                continue
            return layer.normalize(virtual_relative, text)
        return text

    def files_in(self, directory: str, pattern: str = "*.txt") -> dict[str, Path]:
        """Sorted mapping ``filename -> Path`` merging ``game_dir`` and active mod layers."""
        found: dict[str, Path] = {}
        base = self.game_dir / directory
        if base.is_dir():
            for path in sorted(base.glob(pattern)):
                found[path.name] = path
        for layer in self.layers:
            folder = layer.resolve(directory)
            if folder.is_dir():
                for path in sorted(folder.glob(pattern)):
                    found[path.name] = path
        return dict(sorted(found.items()))

    def dir_texts(self, directory: str, pattern: str = "*.txt") -> dict[str, str]:
        """Read all matching files under ``directory``, layered and normalized."""
        prefix = directory.rstrip("/")
        return {
            name: self.read_layer_aware(path, f"{prefix}/{name}")
            for name, path in self.files_in(directory, pattern).items()
        }

    def rfiles_in(self, directory: str, pattern: str) -> dict[str, Path]:
        """Sorted mapping ``relative_subpath -> Path`` recursively across ``directory``."""
        found: dict[str, Path] = {}
        base = self.game_dir / directory
        if base.is_dir():
            for path in sorted(base.rglob(pattern)):
                if path.is_file():
                    found[path.relative_to(base).as_posix()] = path
        for layer in self.layers:
            folder = layer.resolve(directory)
            if folder.is_dir():
                for path in sorted(folder.rglob(pattern)):
                    if path.is_file():
                        found[path.relative_to(folder).as_posix()] = path
        return dict(sorted(found.items()))


type GameSource = Path | Overlay


def from_game(source: GameSource) -> Overlay:
    """Coerce a bare ``Path`` or ``Overlay`` into an ``Overlay``."""
    return source if isinstance(source, Overlay) else Overlay(source)


def encode_like(source: GameSource, relative: str, text: str) -> bytes:
    """Encode ``text`` preserving UTF-8 BOM status of ``relative`` in ``source``."""
    return text.encode("utf-8-sig" if from_game(source).has_bom(relative) else "utf-8")


def _metadata_id(mod_dir: Path) -> str:
    try:
        raw = cast(
            "dict[str, object]",
            json.loads((mod_dir / ".metadata/metadata.json").read_text(encoding="utf-8-sig")),
        )
    except (OSError, ValueError):
        return ""
    value = raw.get("id")
    return value if isinstance(value, str) else ""


def _workshop_dir(game_dir: Path, workshop: Path | None) -> Path | None:
    if workshop is not None:
        return workshop
    parent = game_dir.parent
    steamapps = parent.parent if parent.name == "common" else None
    if steamapps is not None and steamapps.name == "steamapps":
        candidate = steamapps / "workshop" / "content" / WORKSHOP_APP
        if candidate.is_dir():
            return candidate
    return None


def _is_mod_dir(path: Path, expected_id: str) -> bool:
    if not path.is_dir():
        return False
    return _metadata_id(path) == expected_id or (
        path.name == expected_id and (path / "main_menu").is_dir()
    )


def find_scenario_mod(
    game_dir: Path,
    scenario: int | str,
    *,
    profile: Path | None = None,
    workshop: Path | None = None,
    overrides: Mapping[str, Path] | None = None,
) -> Path | None:
    """Locate the installed mod folder required by ``scenario``, or None when not required/found."""
    spec = scenarios.spec_of(scenario)
    if spec.workshop_id is None:
        return None
    if overrides:
        for key in (spec.key, spec.workshop_id):
            chosen = overrides.get(key)
            if chosen is not None:
                return chosen
    shop = _workshop_dir(game_dir, workshop)
    candidates: list[Path] = []
    if shop is not None:
        candidates.append(shop / spec.workshop_id)
    if profile is not None:
        mods_dir = profile / "mod"
        if mods_dir.is_dir():
            candidates.append(mods_dir / spec.workshop_id)
            candidates.extend(sorted(p for p in mods_dir.iterdir() if p.is_dir()))
    for candidate in candidates:
        if _is_mod_dir(candidate, spec.workshop_id):
            return candidate
    return None


def resolve_overlay(
    game_dir: Path,
    scenario: int | str = scenarios.VANILLA_CODE,
    *,
    profile: Path | None = None,
    workshop: Path | None = None,
    overrides: Mapping[str, Path] | None = None,
) -> Overlay:
    """Build the ``Overlay`` for ``scenario``; raises ``ScenarioLayerError`` if mod missing."""
    spec = scenarios.spec_of(scenario)
    if spec.workshop_id is None:
        return Overlay(game_dir, (), spec.key)
    mod_dir = find_scenario_mod(
        game_dir,
        spec.code,
        profile=profile,
        workshop=workshop,
        overrides=overrides,
    )
    if mod_dir is None or not mod_dir.is_dir():
        message = say("scenario.missing", mod=spec.title, workshop_id=spec.workshop_id)
        raise ScenarioLayerError(message)
    if not (mod_dir / "main_menu").is_dir() and not (mod_dir / "in_game").is_dir():
        message = say("scenario.invalid", mod=spec.title, path=str(mod_dir))
        raise ScenarioLayerError(message)
    return Overlay(
        game_dir,
        (ModLayer(key=spec.workshop_id, root=mod_dir, scenario=spec.key),),
        spec.key,
    )


def extra_roots_for_manifest(
    game_dir: Path,
    relatives: Iterable[str],
    *,
    profile: Path | None = None,
    workshop: Path | None = None,
    overrides: Mapping[str, Path] | None = None,
) -> dict[str, Path]:
    """Resolve ``mods/<id>`` roots referenced in ``relatives`` for input verification."""
    roots: dict[str, Path] = {}
    needed = {
        parts[1]
        for rel in relatives
        if rel.startswith("mods/")
        and len(parts := rel.split("/", 2)) >= _MOD_ROOT_PARTS
        and parts[1]
    }
    for mod_id in sorted(needed):
        for spec in scenarios.SCENARIOS:
            if spec.workshop_id == mod_id:
                found = find_scenario_mod(
                    game_dir,
                    spec.code,
                    profile=profile,
                    workshop=workshop,
                    overrides=overrides,
                )
                if found is not None:
                    roots[f"mods/{mod_id}"] = found
                break
        else:
            if overrides and mod_id in overrides:
                roots[f"mods/{mod_id}"] = overrides[mod_id]
    return roots
