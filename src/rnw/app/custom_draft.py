"""The marks and renames a player is making on a finished world, before they are applied.

A draft starts as the world's own edits (``rnw.customs.Edits``) and holds the whole of what the
edits should be; the player marks locations with a raw material, renames places, and takes either
back, one by one. Applying the draft makes a version of the world whose edits are the draft's. The
draft knows no game file and no atlas: it checks every name and material, and the place keys are
checked against the world when the version is made (``rnw.custom_plan.check``).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from rnw import customs

if TYPE_CHECKING:
    from collections.abc import Iterable

MAX_MARKED_AT_ONCE = 5_000


@dataclass(slots=True)
class Draft:
    """The edits of one world as the player has them now, and the edits the world was made with."""

    world: str
    committed: customs.Edits
    land: str
    materials: dict[str, str] = field(default_factory=dict)
    names: dict[str, str] = field(default_factory=dict)

    @classmethod
    def of(cls, world: str, committed: customs.Edits, land: str) -> Draft:
        """A draft that has changed nothing: it holds the world's edits. ``land`` is the key of
        the world's land (``layers.land_key``), which the edits made of the draft carry."""
        return cls(world, committed, land, dict(committed.materials), dict(committed.names))

    def mark(self, keys: Iterable[str], material: str | None) -> int:
        """Mark each location of ``keys`` with ``material``, or with None take its mark back (the
        location has the material the generator drew). Returns how many locations changed."""
        if material is not None and material not in customs.MATERIALS:
            message = f"{material!r} is not a raw material the generator knows"
            raise customs.CustomError(message)
        wanted = list(dict.fromkeys(keys))
        if len(wanted) > MAX_MARKED_AT_ONCE:
            message = f"At most {MAX_MARKED_AT_ONCE} locations are marked at once"
            raise customs.CustomError(message)
        changed = 0
        for key in wanted:
            before = self.materials.get(key)
            if material is None:
                _ = self.materials.pop(key, None)
            else:
                self.materials[key] = material
            changed += before != material
        return changed

    def rename(self, key: str, name: str | None) -> None:
        """Give the place ``key`` the name ``name`` (cleaned), or with None or an empty name take
        its rename back."""
        if name is None or not name.strip():
            _ = self.names.pop(key, None)
            return
        self.names[key] = customs.clean_name(name)

    def edits(self) -> customs.Edits:
        """The draft as edits, every key and text checked."""
        return customs.edits(self.materials, self.names, self.land)

    def discard(self) -> None:
        """Go back to the edits the world was made with."""
        self.materials = dict(self.committed.materials)
        self.names = dict(self.committed.names)

    @property
    def changed(self) -> bool:
        """Whether the draft differs from the world's own edits."""
        return sorted(self.materials.items()) != list(self.committed.materials) or sorted(
            self.names.items()
        ) != list(self.committed.names)

    def counts(self) -> dict[str, int]:
        """How many marks and renames the draft holds, and how many of each differ from the
        world's own."""
        was_marks, was_names = dict(self.committed.materials), dict(self.committed.names)
        return {
            "marks": len(self.materials),
            "renames": len(self.names),
            "marks_changed": _differing(was_marks, self.materials),
            "renames_changed": _differing(was_names, self.names),
        }


def pending(draft: Draft) -> dict[str, list[str]]:
    """The keys of the places whose mark or rename differs from the world's own edits, sorted: a
    place whose mark or rename was taken back is among them, so a window can show it."""
    return {
        "marks": sorted(_changed_keys(dict(draft.committed.materials), draft.materials)),
        "names": sorted(_changed_keys(dict(draft.committed.names), draft.names)),
    }


def _changed_keys(before: dict[str, str], after: dict[str, str]) -> list[str]:
    return [key for key in before.keys() | after.keys() if before.get(key) != after.get(key)]


def _differing(before: dict[str, str], after: dict[str, str]) -> int:
    return sum(before.get(key) != after.get(key) for key in before.keys() | after.keys())
