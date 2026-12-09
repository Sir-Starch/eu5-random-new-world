"""The settings a player may change in the window, within the ranges that make a playable map.

Each control is one integer field of the settings (``rnw.settings``), shown in the unit a
player reads (per cent, a multiple, pixels, a count; the window names the unit). Its range
is what still makes a map EU5 plays well: odd shapes, a sea of islets or scarce gold are a
player's right, a world the generator cannot finish or the game cannot load is not. The
ranges were set from the presets, measured land shapes and exports at their edges (C118);
the one combination they cannot bound alone, the number of locations, is estimated by
``estimated_locations`` and checked before a world is made. Changes are kept as the
difference from the world type and travel in the world code.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Final, cast

from rnw import fantasy_shape
from rnw.epoch import (
    ADAPTIVE_WASTELANDS,
    CURRENT,
    DAWN_OF_DISCOVERY,
    EXTRA_RESOURCES,
    FANTASY_LANDS,
)
from rnw.scenarios import BY_CODE
from rnw.settings import (
    ALL_RESOURCE_FIELDS,
    EXTRA_AMERICAN_RESOURCES,
    NATIVE_REGION_RESOURCES,
    RESOURCE_FIELDS,
    WORLD_TYPES,
    RegionalSettings,
    Settings,
    american_resources,
    preset_settings,
    regional_resource_default,
)

STEPS: Final[int] = 1000
# Locations of a world, estimated from its settings (C118): those outside the New World on
# build 26043558, land cells per land share over the location area, sea zones per water
# share over the zone area, and a margin for lakes. The engine refuses more than about
# 32,000 (C84); the window keeps the estimate below LOCATION_BUDGET.
OUTSIDE_LOCATIONS: Final[int] = 21_975
LAND_CELLS: Final[int] = 37_500
SEA_ZONES: Final[int] = 41_000
# The expanded canvas (seven exports of build 26300913, largest error 470): its land fills 59 % of
# the pixels, and its sea zones are few, because most of its water lies in a few ocean zones.
WIDE_LAND_CELLS: Final[int] = 58_800
WIDE_SEA_ZONES: Final[int] = 31_000
LAKES: Final[int] = 100
LOCATION_BUDGET: Final[int] = 31_200
# The land of The Wall, as a share of the canvas's land area, per permille of width (54 settings
# of build 26300913: coastal irregularity 0-1000, gaps allowed or not, land 212-600; the worst case
# of each land amount): 0.77 up to the Wall's own base land share of 250, rising 1.125 per
# permille of land beyond it (1.16 at 600, where the Wall fills its whole envelope).
WALL_BASE_LAND: Final[int] = 250
WALL_SHARE_BASE: Final[int] = 770
WALL_SHARE_SLOPE: Final[int] = 1125
# What is left for the continents beside The Wall when it takes all the land share, in permille
# of the canvas's land area (the least share of the water beside it, 10, times that water's part).
WALL_SIDE_SHARE: Final[int] = 10


@dataclass(frozen=True, slots=True)
class Control:
    """One setting: where it lives, its playable range and how a slider maps onto it."""

    key: str
    group: str
    low: int
    high: int
    logarithmic: bool = False
    factor: int = 1
    decimals: int = 0
    unit: str = ""

    @property
    def section(self) -> str:
        """The settings section: ``new_world``, ``natives`` or ``resources``."""
        return self.key.split(".", 1)[0]

    @property
    def field(self) -> str:
        """The field inside the section."""
        return self.key.split(".", 1)[1]

    def default(
        self,
        preset: str,
        *,
        algorithm: int = CURRENT,
        composed: bool = False,
        world_resources: bool = False,
    ) -> int:
        """The value of the world type ``preset``."""
        if self.section == "resources":
            base_resources = american_resources(world_resources=world_resources)
            return cast("int", getattr(base_resources, self.field))
        base = preset_settings(preset, algorithm=algorithm, composed=composed)
        section = cast("object", getattr(base, self.section))
        return cast("int", getattr(section, self.field))

    def allows(self, value: int) -> bool:
        """Whether ``value`` lies in the playable range."""
        return self.low <= value <= self.high

    def for_algorithm(self, algorithm: int) -> Control:
        """A wasteland share and a wasteland multiplier have different limits."""
        if self.field == "wasteland_permille" and algorithm < ADAPTIVE_WASTELANDS:
            return replace(self, high=200)
        return self

    def position(self, value: int) -> int:
        """Where ``value`` sits on a slider of ``STEPS``."""
        value = min(self.high, max(self.low, value))
        if self.logarithmic:
            span = math.log(self.high) - math.log(self.low)
            return round(STEPS * (math.log(value) - math.log(self.low)) / span)
        return round(STEPS * (value - self.low) / (self.high - self.low))

    def value_at(self, position: int) -> int:
        """The value at ``position`` of a slider of ``STEPS``."""
        share = min(STEPS, max(0, position)) / STEPS
        if self.logarithmic:
            value = math.exp(
                math.log(self.low) + share * (math.log(self.high) - math.log(self.low))
            )
        else:
            value = self.low + share * (self.high - self.low)
        return min(self.high, max(self.low, round(value)))

    def shown(self, value: int) -> float:
        """``value`` in the unit the window shows."""
        return value / self.factor

    def stored(self, shown: float) -> int:
        """The setting for a value typed in the window's unit, kept in range."""
        return min(self.high, max(self.low, round(shown * self.factor)))


CONTROLS: Final[tuple[Control, ...]] = (
    Control("new_world.wall_allow_gaps", "wall", 0, 1),
    Control(
        "new_world.wall_width_permille", "wall", 40, 440, factor=10, decimals=1, unit="percent"
    ),
    Control(
        "new_world.wall_position_permille", "wall", 0, 1000, factor=10, decimals=1, unit="percent"
    ),
    Control(
        "new_world.wall_coast_permille", "wall", 0, 1000, factor=10, decimals=1, unit="percent"
    ),
    Control(
        "new_world.wall_ridge_permille", "wall", 0, 1000, factor=10, decimals=1, unit="percent"
    ),
    # Omerika's likeness to the Americas: from none (the generator's own land, as in every other
    # world type) to the nearest the noise allows.
    Control(
        "new_world.template_permille", "omerika", 0, 1000, factor=10, decimals=1, unit="percent"
    ),
    # A fantasy land's shape (``rnw.fantasy_shape``): from none (the generator's own land) to the
    # shape alone drawing the coast; every other land control still shapes it.
    Control(
        "new_world.fantasy_permille", "fantasy", 0, 1000, factor=10, decimals=1, unit="percent"
    ),
    Control("new_world.land_permille", "land", 150, 600, factor=10, decimals=1, unit="percent"),
    Control("new_world.centre_permille", "land", 0, 1000, factor=10, decimals=1, unit="percent"),
    Control("new_world.feature_px", "land", 250, 4000, logarithmic=True, unit="px"),
    Control("new_world.min_island_px", "land", 100, 8000, logarithmic=True, unit="px"),
    Control("new_world.persistence_permille", "land", 400, 650, factor=1000, decimals=2),
    Control("new_world.octaves", "land", 5, 8),
    Control("new_world.max_lake_px", "land", 1000, 60_000, logarithmic=True, unit="px"),
    Control("new_world.wasteland_permille", "land", 0, 2000, factor=10, decimals=1, unit="percent"),
    Control("new_world.location_px", "map", 40, 90, unit="px"),
    Control("new_world.sea_zone_px", "map", 80, 240, unit="px"),
    Control("new_world.province_size", "map", 3, 10),
    Control("new_world.expand_oceans", "map", 0, 1),
    Control("new_world.reveal_at_start", "map", 0, 1),
    Control("new_world.keep_geography", "map", 0, 1),
    Control("new_world.world_resources", "resources", 0, 1),
    Control("new_world.scenario", "map", 0, max(BY_CODE)),
    Control(
        "natives.population_permille", "peoples", 250, 3000, factor=1000, decimals=2, unit="times"
    ),
    Control(
        "natives.state_share_permille", "peoples", 30, 600, factor=10, decimals=1, unit="percent"
    ),
    Control(
        "natives.state_spread_permille", "peoples", 0, 600, factor=10, decimals=1, unit="percent"
    ),
    Control("natives.state_locations", "peoples", 2, 10),
    Control(
        "natives.organized_permille", "peoples", 200, 800, factor=10, decimals=1, unit="percent"
    ),
    Control("natives.hearths_per_10k", "peoples", 2, 12),
    Control("natives.culture_locations", "peoples", 5, 40),
    Control("natives.religion_locations", "peoples", 20, 200, logarithmic=True),
    Control("natives.tribe_locations", "peoples", 4, 15),
    Control("natives.turbulence_permille", "peoples", 0, 1000),
    Control("natives.empire_permille", "peoples", 0, 1000, factor=10, decimals=1, unit="percent"),
    Control(
        "natives.peasant_peak_permille", "peoples", 300, 800, factor=10, decimals=1, unit="percent"
    ),
    Control(
        "new_world.precious_permille", "resources", 0, 3000, factor=1000, decimals=2, unit="times"
    ),
    *(
        Control(f"resources.{name}", "resources", 0, 3000, factor=1000, decimals=2, unit="times")
        for name in ALL_RESOURCE_FIELDS
    ),
)
BY_KEY: Final[dict[str, Control]] = {control.key: control for control in CONTROLS}
GROUPS: Final[tuple[str, ...]] = (
    "wall",
    "omerika",
    "fantasy",
    "land",
    "map",
    "peoples",
    "resources",
)
# The ordinary resources by what they are, as the game's own goods files group them (the
# ``03_food`` goods; the plantation and luxury goods of ``00_raw_materials`` and
# ``01_plantation_goods``; what is mined; what is felled or gathered) [V-LOCAL 1.4.9]. The Resources
# tab and the picker that marks a location show them in these families, in this order, and the
# precious ones (``PRECIOUS_FAMILY``) after them. Every ordinary resource is in exactly one.
RESOURCE_FAMILIES: Final[tuple[tuple[str, tuple[str, ...]], ...]] = (
    (
        "food",
        (
            "wheat", "rice", "millet", "maize", "potato", "legumes", "fruit", "olives", "fish",
            "livestock", "horses", "wool", "beeswax", "wild_game", "fur",
        ),
    ),
    (
        "luxury",
        (
            "cotton", "sugar", "tobacco", "tea", "coffee", "cocoa", "pepper", "cloves", "chili",
            "saffron", "wine", "silk", "dyes", "fiber_crops", "incense", "camels", "elephants",
        ),
    ),
    (
        "mines",
        (
            "iron", "copper", "tin", "lead", "coal", "marble", "stone", "alum", "mercury",
            "saltpeter",
        ),
    ),
    ("gathered", ("lumber", "clay", "sand", "salt", "amber", "ivory", "medicaments")),
)  # fmt: skip
PRECIOUS_FAMILY: Final[str] = "precious"
RESOURCE_FAMILY_OF: Final[dict[str, str]] = {
    name: family for family, names in RESOURCE_FAMILIES for name in names
}


def resource_family(control: Control) -> str | None:
    """The family a resource's slider belongs to, or None for a setting that is no resource."""
    if control.key == "new_world.precious_permille":
        return PRECIOUS_FAMILY
    if control.section == "resources":
        return RESOURCE_FAMILY_OF[control.field]
    return None


# The checkboxes the new-world page holds itself: the oceans, the reveal and the resource pool.
PAGE_OPTIONS: Final[frozenset[str]] = frozenset(
    {"expand_oceans", "reveal_at_start", "keep_geography", "world_resources", "scenario"}
)
# A world that keeps the real Americas (ADR 0012) generates no land, coast, relief or resource: the
# groups of those settings, and the quick answers about them, do not apply to it. The reveal is the
# game's own and still does.
REAL_AMERICAS_GROUPS: Final[frozenset[str]] = frozenset(
    {"wall", "omerika", "fantasy", "land", "map", "resources"}
)
REAL_AMERICAS_KEPT: Final[frozenset[str]] = frozenset(
    {"reveal_at_start", "keep_geography", "scenario"}
)
REAL_AMERICAS_QUICK: Final[frozenset[str]] = frozenset({"land", "wealth"})
# Locations of the installed game, which a world that keeps its Americas has (EU5 1.4.x).
VANILLA_LOCATIONS: Final[int] = 27_312
# The Advanced tab's controls: all of them but the page's checkboxes. A random draw (Total Chaos)
# takes from this list too, so it never turns the reveal on.
ADVANCED: Final[tuple[Control, ...]] = tuple(
    control for control in CONTROLS if control.field not in PAGE_OPTIONS
)
NATIVE_ADVANCED: Final[tuple[Control, ...]] = tuple(
    control
    for control in ADVANCED
    if not (control.section == "resources" and control.field in EXTRA_AMERICAN_RESOURCES)
)
REGION_TYPES: Final[tuple[str, ...]] = tuple(
    preset for preset in WORLD_TYPES if preset not in {"omerika", "wall"}
)
# The Fantasy world type's land is a fantasy land whole (``fantasy_shape.whole_land``): the land
# share, the noise and the centre do not shape it, and it takes no Fantasy shape besides.
FANTASY_TYPE: Final[str] = "fantasy"
FANTASY_TYPE_HIDDEN: Final[frozenset[str]] = frozenset(
    {"land_permille", "centre_permille", "feature_px", "persistence_permille", "octaves"}
)


# The quick setting the Fantasy world type has no use for: its land is the fantasy land's.
FANTASY_TYPE_QUICK: Final[frozenset[str]] = frozenset({"land"})


def quick_shown(name: str, preset: str, *, keeps: bool = False) -> bool:
    """Whether the window asks the quick question ``name`` of the world type ``preset``;
    ``keeps``: the world keeps the real Americas."""
    if keeps and name in REAL_AMERICAS_QUICK:
        return False
    return not (preset == FANTASY_TYPE and name in FANTASY_TYPE_QUICK)


def offered_types(types: tuple[str, ...], algorithm: int = CURRENT) -> tuple[str, ...]:
    """The world types of ``types`` this build can make by epoch ``algorithm``: the Fantasy world
    type only where the fantasy lands are made (``fantasy_shape.offered``) and from their epoch."""
    fantasy = fantasy_shape.offered() and algorithm >= FANTASY_LANDS
    return tuple(preset for preset in types if preset != FANTASY_TYPE or fantasy)


def type_shows(control: Control, preset: str) -> bool:
    """Whether the world type ``preset`` (America's or a continent's) has a use for ``control``."""
    return not (
        preset == FANTASY_TYPE
        and (control.group == "fantasy" or control.field in FANTASY_TYPE_HIDDEN)
    )


# Ordinary materials present in the supported installed reference (EU5 1.4.9).
# Precious metals already have their own control.
REGION_RESOURCES: Final[dict[str, frozenset[str]]] = NATIVE_REGION_RESOURCES
REGION_BY_KEY: Final[dict[str, Control]] = {
    control.key: replace(control, low=1) if control.field == "state_share_permille" else control
    for control in CONTROLS
    if control.group not in {"wall", "omerika"}
    and control.field not in {"expand_oceans", "keep_geography"}
}


def is_extra_resource(control: Control, *, region: str = "") -> bool:
    """Whether ``control`` is an ordinary resource absent from the continent in vanilla EU5."""
    if control.section != "resources":
        return False
    native = REGION_RESOURCES[region] if region else RESOURCE_FIELDS
    return control.field not in native


def regional_controls(region: str, *, algorithm: int = CURRENT) -> tuple[Control, ...]:
    """The applicable controls for ``region`` at ``algorithm``."""
    found = tuple(
        control
        for control in REGION_BY_KEY.values()
        if control.group != "fantasy" or (algorithm >= FANTASY_LANDS and fantasy_shape.offered())
    )
    if algorithm >= EXTRA_RESOURCES:
        return found
    resources = REGION_RESOURCES[region]
    return tuple(
        control
        for control in found
        if control.field != "world_resources"
        and (control.section != "resources" or control.field in resources)
    )


def region_value(control: Control, settings: RegionalSettings) -> int:
    """Read the same control in an independently resolved regional preset."""
    if control.section == "resources":
        default = regional_resource_default(
            settings.key, control.field, world_resources=bool(settings.new_world.world_resources)
        )
        return dict(settings.resources).get(control.field, default)
    section = settings.natives if control.section == "natives" else settings.new_world
    return cast("int", getattr(section, control.field))


def visible(control: Control, preset: str, *, keeps: bool, algorithm: int = CURRENT) -> bool:
    """Whether the window shows ``control`` for the world type ``preset``; ``keeps``: the world
    keeps the real Americas, which only Omerika offers."""
    if algorithm < DAWN_OF_DISCOVERY and control.field == "scenario":
        return False
    if algorithm < EXTRA_RESOURCES and (
        control.field == "world_resources"
        or (control.section == "resources" and control.field in EXTRA_AMERICAN_RESOURCES)
    ):
        return False
    if control.field == "keep_geography":
        return preset == "omerika" or keeps
    if (control.group in {"wall", "omerika"} and control.group != preset) or not type_shows(
        control, preset
    ):
        return False
    if control.group == "fantasy" and (
        preset in {"wall", "omerika"} or algorithm < FANTASY_LANDS or not fantasy_shape.offered()
    ):
        return False
    return not (
        keeps and control.group in REAL_AMERICAS_GROUPS and control.field not in REAL_AMERICAS_KEPT
    )


def wall_share(width_permille: int, land_permille: int) -> int:
    """The land of The Wall, in permille of the canvas's land area (an upper bound, C118)."""
    per_width = WALL_SHARE_BASE + max(0, land_permille - WALL_BASE_LAND) * WALL_SHARE_SLOPE // 1000
    return width_permille * per_width // 1000


def _american_locations(settings: Settings) -> int:
    """The established budget estimate for the American exporter (C118)."""
    world = settings.new_world
    if world.keep_geography:
        return VANILLA_LOCATIONS
    wide = bool(world.expand_oceans or world.landform)
    # Measured on the shared EU5 1.4.9 canvas: America's land fits the smaller
    # coefficient even with expanded oceans. The Wall keeps its own land budget.
    wide_land = wide and (not settings.continents.regions or world.landform)
    land_area = WIDE_LAND_CELLS if wide_land else LAND_CELLS
    sea_area = WIDE_SEA_ZONES if wide else SEA_ZONES
    share = world.land_permille
    if world.landform:
        # The Wall takes its land out of the land share; the continents beside it get what is
        # left, never less than a sliver. A Wall that needs more than the share keeps its land.
        share = max(share, wall_share(world.wall_width_permille, share) + WALL_SIDE_SHARE)
    share = min(800, share)
    land = land_area * share // (world.location_px * world.location_px)
    water = 1000 - share
    sea = sea_area * water // (world.sea_zone_px * world.sea_zone_px)
    return OUTSIDE_LOCATIONS + land + sea + LAKES


def estimated_locations(settings: Settings) -> int:
    """Rough location count before building the world at the requested densities."""
    estimate = _american_locations(settings)
    if not settings.continents.regions:
        return estimate
    if not settings.continents.america or settings.new_world.keep_geography:
        estimate = 28_582
    # Seed 17 over the stock 1.4.9 footprint. Counts scale with the share and
    # sampling area. Shared seas are rounded here and checked after composition.
    for region in settings.continents.regions:
        land_area, sea_area, replaced = (
            (15_700, 18_800, 3_500) if region.key == "africa" else (13_700, 16_300, 1_867)
        )
        knobs = region.new_world
        estimate += (
            land_area * knobs.land_permille // knobs.location_px**2
            + sea_area * (1000 - knobs.land_permille) // knobs.sea_zone_px**2
            - replaced
        )
    return estimate


def nested(changes: dict[str, int]) -> dict[str, object] | None:
    """Flat ``section.field`` changes as the settings override document; None if none."""
    document: dict[str, dict[str, int]] = {}
    for key, value in sorted(changes.items()):
        section, field = key.split(".", 1)
        document.setdefault(section, {})[field] = value
    return cast("dict[str, object]", document) or None


def flat(document: dict[str, object] | None) -> tuple[dict[str, int], dict[str, object]]:
    """A world code's changes as controls this window shows, and the rest it keeps as they are."""
    shown: dict[str, int] = {}
    other: dict[str, object] = {}
    for section, fields in (document or {}).items():
        if not isinstance(fields, dict):
            other[section] = fields
            continue
        for field, value in cast("dict[str, object]", fields).items():
            key = f"{section}.{field}"
            if key in BY_KEY and isinstance(value, int) and not isinstance(value, bool):
                shown[key] = value
            else:
                section_other = cast("dict[str, object]", other.setdefault(section, {}))
                section_other[field] = value
    return shown, other
