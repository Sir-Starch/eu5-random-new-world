"""Random world types: *Random* draws one of the world types, *Total Chaos* also draws every
Advanced setting within its playable range.

Both are choices of the window, not world types of their own. A draw is made when the player
chooses the type; Random draws again with a new seed, Total Chaos with Randomize settings again.
The result uses the drawn type with the values drawn as changes: the world's code, name and
library record carry them, so the world reproduces like any other. A draw is kept inside the
location budget, which every window choice must keep to; the slider's own scale draws each value,
so a value is as likely as any other position on its slider.
"""

from __future__ import annotations

import secrets
from typing import TYPE_CHECKING, Final, cast

from rnw.app import controls
from rnw.epoch import CURRENT, EXTRA_RESOURCES
from rnw.settings import WORLD_TYPES, build_settings

if TYPE_CHECKING:
    import random

RANDOM: Final[str] = "random"
CHAOS: Final[str] = "chaos"
MODES: Final[tuple[str, ...]] = (RANDOM, CHAOS)
# The window's list: the two draws first, then the world types in their own order.
CHOICES: Final[tuple[str, ...]] = (*MODES, *WORLD_TYPES)
# The world types a draw takes: a fantasy land is the player's choice, never a random draw's (it
# takes half a minute to invent).
DRAWN_TYPES: Final[tuple[str, ...]] = tuple(preset for preset in WORLD_TYPES if preset != "fantasy")
# Measured on every world type, about one draw in seven goes over the location budget (C118
# estimate); the bound is only a guard, so a draw that is refused every time fails loudly.
ATTEMPTS: Final[int] = 1000


def draw(
    mode: str,
    rng: random.Random | None = None,
    *,
    algorithm: int = CURRENT,
    composed: bool = False,
    world_resources: bool = False,
) -> tuple[str, dict[str, int]]:
    """A world type and the changes of its controls that ``mode`` draws; the changes are the
    values that differ from the type's own, as the window keeps them."""
    source = rng if rng is not None else secrets.SystemRandom()
    preset = source.choice(DRAWN_TYPES)
    include_extra = world_resources and algorithm >= EXTRA_RESOURCES
    if mode == CHAOS:
        return preset, _advanced_changes(
            preset, source, algorithm, composed=composed, world_resources=include_extra
        )
    if mode == RANDOM:
        return preset, {}
    message = f"Unknown random world type: {mode!r}"
    raise ValueError(message)


def draw_extra_resources(
    preset: str,
    rng: random.Random | None = None,
    *,
    algorithm: int = CURRENT,
    composed: bool = False,
) -> dict[str, int]:
    """Draw Total Chaos values for non-native American resources when world_resources turns on."""
    source = rng if rng is not None else secrets.SystemRandom()
    native = frozenset(control.key for control in controls.NATIVE_ADVANCED)
    drawn: dict[str, int] = {}
    for control in controls.ADVANCED:
        if control.key in native:
            continue
        number = control.value_at(source.randint(0, controls.STEPS))
        if number != control.default(
            preset, algorithm=algorithm, composed=composed, world_resources=True
        ):
            drawn[control.key] = number
    return drawn


def _own_group(preset: str) -> str:
    """The Advanced group that only the world type ``preset`` has (the Wall's, Omerika's)."""
    return {"wall": "wall", "omerika": "omerika"}.get(preset, "")


def _advanced_changes(
    preset: str,
    rng: random.Random,
    algorithm: int,
    *,
    composed: bool,
    world_resources: bool = False,
) -> dict[str, int]:
    pool = controls.ADVANCED if world_resources else controls.NATIVE_ADVANCED
    for _ in range(ATTEMPTS):
        values = {
            control.key: control.for_algorithm(algorithm).value_at(rng.randint(0, controls.STEPS))
            for control in pool
            # a fantasy land is the player's choice, never a random draw's (it takes half a minute)
            if (control.group not in {"wall", "omerika"} or control.group == _own_group(preset))
            and control.group != "fantasy"
            and controls.type_shows(control, preset)
        }
        overrides = controls.nested(values) or {}
        if world_resources:
            new_world = cast("dict[str, object]", overrides.setdefault("new_world", {}))
            new_world["world_resources"] = 1
        settings = build_settings(preset, overrides, algorithm=algorithm)
        if controls.estimated_locations(settings) <= controls.LOCATION_BUDGET:
            return {
                key: number
                for key, number in values.items()
                if number
                != controls.BY_KEY[key].default(
                    preset,
                    algorithm=algorithm,
                    composed=composed,
                    world_resources=world_resources,
                )
            }
    message = f"No Advanced draw for {preset} fits the location budget in {ATTEMPTS} tries"
    raise RuntimeError(message)
