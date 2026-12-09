"""Versioned generator settings, presets and canonical JSON.

Every value is an integer (fractions are permille), so canonical JSON and generated
geometry contain no platform-dependent floating-point text. Changing output for the
same seed and settings requires a new product version (ADR 0003).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, fields, replace
from enum import StrEnum
from typing import TYPE_CHECKING, Final, cast

from rnw import scenarios
from rnw.african_realms import BY_TAG, REALM_TAGS, offered
from rnw.epoch import (
    ADAPTIVE_WASTELANDS,
    CUSTOM_WORDS,
    DAWN_OF_DISCOVERY,
    DISPERSED_STATES,
    EXTRA_RESOURCES,
    FANTASY_LANDS,
    HABITABLE_AFRICAN_HOLDINGS,
    NATURAL_LINKS,
    REGIONAL_LOCATION_DEFAULTS,
)
from rnw.epoch import (
    CURRENT as ALGORITHM,
)
from rnw.rng import RNG_VERSION, check_seed

if TYPE_CHECKING:
    from pathlib import Path

SCHEMA_VERSION: Final[int] = 1
GENERATOR: Final[str] = "rnw-geo"
WINDOW_SIZE: Final[int] = 4


class SettingsError(ValueError):
    """Settings are unknown, mistyped or out of range."""


class MoroccoPolicy(StrEnum):
    """Selectable results for the 1337 start when Africa is generated."""

    RESTORE = "restore"
    EMIRATE = "emirate"
    CASTILE = "castile"
    GRANADA = "granada"


class MamlukPolicy(StrEnum):
    """Selectable results for the Mamluks when Africa is generated."""

    RESTORE = "restore"
    DAMASCUS = "damascus"


DEFAULT_MOROCCO_POLICY: Final[MoroccoPolicy] = MoroccoPolicy.RESTORE
REGIONAL_PRESETS: Final[dict[str, tuple[str, int]]] = {
    "africa": ("supercontinent", 820),
    "oceania": ("archipelago", 560),
}


@dataclass(frozen=True, slots=True)
class SyntheticSettings:
    """Canvas of the committed synthetic fixture world."""

    width: int = 384
    height: int = 192
    old_world_columns: int = 96


@dataclass(frozen=True, slots=True)
class GeographySettings:
    """Shape controls for generating new land, sea and cells (T3-capable model)."""

    land_permille: int
    feature_px: int
    octaves: int
    persistence_permille: int
    coast_margin_px: int
    min_island_px: int
    min_lake_px: int
    location_px: int
    sea_zone_px: int
    min_cell_px: int
    group_size: int


@dataclass(frozen=True, slots=True)
class CoastSettings:
    """Controls for moving land-sea pixel boundaries between existing IDs (T2)."""

    window: tuple[int, int, int, int]
    feature_px: int
    octaves: int
    persistence_permille: int
    passes: int
    threshold_base_permille: int
    threshold_step_permille: int
    min_keep_permille: int
    max_growth_permille: int
    locator_radius_px: int
    river_radius_px: int
    border_px: int


@dataclass(frozen=True, slots=True)
class NewWorldSettings:
    """Controls for replacing the whole New World with generated cells (T3)."""

    land_permille: int
    feature_px: int
    octaves: int
    persistence_permille: int
    coast_margin_px: int
    min_island_px: int
    min_lake_px: int
    max_lake_px: int
    location_px: int
    sea_zone_px: int
    min_cell_px: int
    min_sea_cell_px: int
    wasteland_permille: int
    province_size: int
    ocean_band_px: int
    # Gold, silver, gems and pearls against their vanilla frequency (1000: as in vanilla).
    precious_permille: int = 1000
    # 1: a fixed ocean sector; 0: the original distance band around vanilla America.
    expand_oceans: int = 1
    # 0: ordinary geography; 1: a continuous north-south barrier (The Wall).
    landform: int = 0
    wall_width_permille: int = 140
    wall_position_permille: int = 700
    wall_coast_permille: int = 600
    wall_ridge_permille: int = 800
    wall_allow_gaps: int = 1
    # 0: land lies where the density field puts it; more lifts the land density in the middle of
    # the canvas, away from the Old World's shores (same land share).
    centre_permille: int = 0
    # 1: at the start of a campaign every country that a human plays discovers every area of the
    # generated New World (for multiplayer, W6). 0: the New World stays to be discovered, as in
    # the game.
    reveal_at_start: int = 0
    # 0: the land is the generator's own; more makes it keep the general shape of the Americas
    # (Omerika, ``rnw.omerika``): the weight of the vanilla Americas' low-frequency template in the
    # land density, in permille of the weight at which the template alone decides far from a coast.
    template_permille: int = 0
    # 1: the Americas stay exactly as the installed game draws them and only their societies are
    # generated (ADR 0012, ``rnw.vanilla_world``); every land and map setting of the New World is
    # then without effect. 0: the New World is generated.
    keep_geography: int = 0
    # 1: non-native vanilla resources from anywhere in the world also default to 1x on this
    # continent in their matching habitats (epoch 65). 0: only native resources by default.
    world_resources: int = 0
    # 0: vanilla 1337 start; 1: 1444 - The Dawn of Discovery (epoch 65).
    scenario: int = 0
    # 0: the land is the generator's own; more gives it the shape of a fantasy land the networks of
    # ``rnw.fantasy_land`` invent from the continent's seed (``rnw.fantasy_shape``, epoch 65): the
    # weight of that shape in the land density, in permille of the weight at which the shape
    # alone draws the coast and the noise only roughens it.
    fantasy_permille: int = 0
    # 1: the land is that fantasy land itself, whole (the Fantasy world type, epoch 65): laid as
    # large as fits the area a coast margin from its edge, nothing of it cut, holding at most
    # ``land_permille`` of the area (``fantasy_shape.whole_land``); the land share, noise and
    # centre settings are then without effect. 0: the land is the generator's own.
    fantasy_whole: int = 0


@dataclass(frozen=True, slots=True)
class NativeSettings:
    """Controls for native societies of the New World (location counts are means)."""

    population_permille: int
    hearths_per_10k: int
    hearth_reach_steps: int
    state_share_permille: int
    state_locations: int
    culture_locations: int
    religion_locations: int
    tribe_locations: int
    organized_permille: int
    # Share of the state land given to lone states away from the hearths' clusters.
    state_spread_permille: int = 0
    # Chance, per hearth, that a great empire rises around it (EU4's fantasy native empires):
    # one state of many times the usual size with an advanced government. The same chance, per
    # hearth's domain, raises a sea league, a highland confederation, a fractured realm or a
    # sacred centre (R7d). 0: none of them.
    empire_permille: int = 0
    # Peasant share at full societal complexity; lower-complexity land remains more tribal.
    peasant_peak_permille: int = 600
    turbulence_permille: int = 500


EXTRA_AMERICAN_RESOURCES: Final[frozenset[str]] = frozenset(
    {
        "camels",
        "cloves",
        "coffee",
        "elephants",
        "horses",
        "millet",
        "olives",
        "pepper",
        "rice",
        "saffron",
        "silk",
        "sugar",
        "tea",
        "wheat",
        "wine",
    }
)


@dataclass(frozen=True, slots=True)
class ResourceSettings:
    """Relative ordinary New World RGO weights, in permille of vanilla frequencies."""

    alum: int = 1000
    amber: int = 1000
    beeswax: int = 1000
    camels: int = 0
    chili: int = 1000
    clay: int = 1000
    cloves: int = 0
    coal: int = 1000
    cocoa: int = 1000
    coffee: int = 0
    copper: int = 1000
    cotton: int = 1000
    dyes: int = 1000
    elephants: int = 0
    fiber_crops: int = 1000
    fish: int = 1000
    fruit: int = 1000
    fur: int = 1000
    horses: int = 0
    incense: int = 1000
    iron: int = 1000
    ivory: int = 1000
    lead: int = 1000
    legumes: int = 1000
    livestock: int = 1000
    lumber: int = 1000
    maize: int = 1000
    marble: int = 1000
    medicaments: int = 1000
    mercury: int = 1000
    millet: int = 0
    olives: int = 0
    pepper: int = 0
    potato: int = 1000
    rice: int = 0
    saffron: int = 0
    salt: int = 1000
    saltpeter: int = 1000
    sand: int = 1000
    silk: int = 0
    stone: int = 1000
    sugar: int = 0
    tea: int = 0
    tin: int = 1000
    tobacco: int = 1000
    wheat: int = 0
    wild_game: int = 1000
    wine: int = 0
    wool: int = 1000


RESOURCES: Final[ResourceSettings] = ResourceSettings()
ALL_RESOURCE_FIELDS: Final[tuple[str, ...]] = tuple(item.name for item in fields(RESOURCES))
RESOURCE_FIELDS: Final[tuple[str, ...]] = tuple(
    name for name in ALL_RESOURCE_FIELDS if name not in EXTRA_AMERICAN_RESOURCES
)
NATIVE_REGION_RESOURCES: Final[dict[str, frozenset[str]]] = {
    "africa": frozenset(
        [
            "alum",
            "amber",
            "beeswax",
            "camels",
            "clay",
            "coal",
            "coffee",
            "copper",
            "cotton",
            "dyes",
            "fiber_crops",
            "fish",
            "fruit",
            "horses",
            "incense",
            "iron",
            "ivory",
            "lead",
            "legumes",
            "livestock",
            "lumber",
            "marble",
            "medicaments",
            "mercury",
            "millet",
            "olives",
            "rice",
            "saffron",
            "salt",
            "saltpeter",
            "sand",
            "stone",
            "sugar",
            "tin",
            "wheat",
            "wild_game",
            "wine",
            "wool",
        ]
    ),
    "oceania": frozenset(
        [
            "beeswax",
            "clay",
            "coal",
            "copper",
            "fiber_crops",
            "fish",
            "fruit",
            "iron",
            "legumes",
            "livestock",
            "lumber",
            "medicaments",
            "millet",
            "salt",
            "sand",
            "stone",
            "sugar",
            "wild_game",
        ]
    ),
}
_WORLD_EXTRA_DEFAULTS: Final[dict[str, int]] = dict.fromkeys(EXTRA_AMERICAN_RESOURCES, 1000)


def american_resources(*, world_resources: bool = False) -> ResourceSettings:
    """Default ordinary resource weights for America, with or without the world resource pool."""
    return replace(RESOURCES, **_WORLD_EXTRA_DEFAULTS) if world_resources else RESOURCES


def regional_resource_default(region: str, name: str, *, world_resources: bool = False) -> int:
    """Default ordinary resource weight for ``region``."""
    return 1000 if world_resources or name in NATIVE_REGION_RESOURCES[region] else 0


@dataclass(frozen=True, slots=True)
class RollSettings:
    """Rerolls of a part of a world on the same seed (``rnw.layers``): 0 is the seed's own."""

    resources: int = 0
    peoples: int = 0


ROLLS: Final[RollSettings] = RollSettings()


@dataclass(frozen=True, slots=True)
class MaskSettings:
    """The land drawn in an image instead of by the generator (``rnw.landmask``): the id of the
    image, 48 bits of the hash of what it draws, or 0 for land the generator makes itself. The
    image is not in the settings, only its id; the world's folder and a world file carry it."""

    id: int = 0


MASK: Final[MaskSettings] = MaskSettings()


@dataclass(frozen=True, slots=True)
class CustomSettings:
    """What the player wrote into the world (``rnw.customs``): the id of the name lists the
    peoples draw from and the id of the edits made on the land (marks and renames), 48 bits of
    the hash of each document, or 0 for none. The documents are not in the settings, only their
    ids; the world's folder and a world file carry them."""

    names: int = 0
    edits: int = 0


CUSTOM: Final[CustomSettings] = CustomSettings()
# The key of America among the continents a world is made of (``eu5_canvas.NEW_WORLD``).
AMERICA: Final[str] = "america"
NATIVES: Final[NativeSettings] = NativeSettings(
    population_permille=1000,
    hearths_per_10k=6,
    hearth_reach_steps=16,
    state_share_permille=110,
    state_locations=3,
    culture_locations=10,
    religion_locations=80,
    tribe_locations=6,
    organized_permille=450,
    # Vanilla 1337 America: 15 % of its states lie in small groups apart from the two great
    # centres (C117).
    state_spread_permille=150,
    # "Seldom" of the four levels the window offers (0, 250, 500, 800), as EU4's default of
    # its fantasy setting.
    empire_permille=250,
)
# The state share of each continent that is not America, by the epoch's rule: the share the
# 1.3.0 epoch planned (calibrated to vanilla Africa's owned share, but placed only as far as one or
# two hearths' reach carried it) and the share dispersed states plan (``DISPERSED_STATES``).
REGIONAL_STATE_SHARE: Final[dict[str, int]] = {"africa": 443, "oceania": 24}
DISPERSED_STATE_SHARE: Final[dict[str, int]] = {"africa": 250, "oceania": 24}


def regional_state_share(key: str, algorithm: int) -> int:
    """The default share of inhabited land in states of a continent other than America."""
    return (DISPERSED_STATE_SHARE if algorithm >= DISPERSED_STATES else REGIONAL_STATE_SHARE)[key]


# Africa's connection to Iberia: "off" leaves the strait by chance; "allowed" may join them
# by land; "required" always joins them by land; "strait" requires a strait crossing between
# Iberia and Africa.
IBERIA_OFF: Final[str] = "off"
IBERIA_ALLOWED: Final[str] = "allowed"
IBERIA_REQUIRED: Final[str] = "required"
IBERIA_STRAIT: Final[str] = "strait"
IBERIA_CONNECTIONS: Final[tuple[str, ...]] = (
    IBERIA_OFF,
    IBERIA_ALLOWED,
    IBERIA_REQUIRED,
    IBERIA_STRAIT,
)


@dataclass(frozen=True, slots=True)
class RegionalSettings:
    """One enabled continent's independent generation controls."""

    key: str
    preset: str
    new_world: NewWorldSettings
    natives: NativeSettings
    resources: tuple[tuple[str, int], ...] = ()
    morocco: MoroccoPolicy | None = None
    require_asia_connection: bool = False
    mamluks: MamlukPolicy | None = None
    iberia_connection: str = IBERIA_OFF
    # The land drawn in an image instead of by the generator, as America's ``Settings.mask``.
    mask: MaskSettings = MASK
    require_vanilla_asia_connection: bool = False
    # The African realms kept on generated land (``rnw.african_realms``), tags in sorted order.
    # Only Africa has them, and none is the default.
    keep: tuple[str, ...] = ()

    def document(self) -> dict[str, object]:
        world = asdict(self.new_world)
        # Settings that came later are written only when they are set.
        for later in ("world_resources", "scenario", "fantasy_permille", "fantasy_whole"):
            if world[later] == 0:
                del world[later]
        data: dict[str, object] = {
            "preset": self.preset,
            "new_world": world,
            "natives": asdict(self.natives),
        }
        if self.mask != MASK:
            data["mask"] = asdict(self.mask)
        if self.resources:
            data["resources"] = dict(self.resources)
        if self.morocco is not None:
            data["morocco"] = self.morocco.value
        if self.mamluks is MamlukPolicy.DAMASCUS:
            data["mamluks"] = self.mamluks.value
        keep_mamluks = self.mamluks is MamlukPolicy.RESTORE
        if self.require_asia_connection or keep_mamluks:
            data["require_asia_connection"] = self.require_asia_connection
        if self.require_vanilla_asia_connection or (keep_mamluks and self.require_asia_connection):
            data["require_vanilla_asia_connection"] = self.require_vanilla_asia_connection
        if self.iberia_connection != IBERIA_OFF:
            data["iberia_connection"] = self.iberia_connection
        if self.keep:
            data["keep"] = list(self.keep)
        return data


@dataclass(frozen=True, slots=True)
class ContinentSettings:
    """Legacy American controls remain at the root; additional regions are independent."""

    america: bool = True
    regions: tuple[RegionalSettings, ...] = ()
    sea_circumnavigation: bool = True

    def document(self) -> dict[str, object]:
        return {
            "america": self.america,
            **({} if self.sea_circumnavigation else {"sea_circumnavigation": False}),
            **{region.key: region.document() for region in self.regions},
        }


@dataclass(frozen=True, slots=True)
class Settings:
    """A complete settings document."""

    preset: str
    synthetic: SyntheticSettings
    geography: GeographySettings
    coast: CoastSettings
    new_world: NewWorldSettings
    natives: NativeSettings = NATIVES
    rolls: RollSettings = ROLLS
    mask: MaskSettings = MASK
    resources: ResourceSettings = RESOURCES
    custom: CustomSettings = CUSTOM
    # The algorithm epoch the world is made by (``rnw.epoch``): never a setting of the world
    # (a code and a record carry it as the release and the ``algorithm``), so it is no part of
    # the document and of no digest of it. Whoever asks for an older epoch passes it here.
    algorithm: int = ALGORITHM
    continents: ContinentSettings = ContinentSettings()

    def to_json_data(self) -> dict[str, object]:
        """Return the schema-tagged document; no rolls are written while all are 0, so that the
        document, and every digest of it, is what it was before rolls existed."""
        data = cast("dict[str, object]", asdict(self))
        del data["algorithm"]
        if self.continents == ContinentSettings():
            del data["continents"]
        else:
            data["continents"] = self.continents.document()
        coast = cast("dict[str, object]", data["coast"])
        coast["window"] = list(self.coast.window)
        # Keep pre-Wall settings documents byte-identical, including old world codes.
        world = cast("dict[str, object]", data["new_world"])
        defaults = {
            "landform": 0,
            "wall_width_permille": 140,
            "wall_position_permille": 700,
            "wall_coast_permille": 600,
            "wall_ridge_permille": 800,
            "wall_allow_gaps": 1,
            "centre_permille": 0,
            "reveal_at_start": 0,
            "template_permille": 0,
            "keep_geography": 0,
            "world_resources": 0,
            "scenario": 0,
            "fantasy_permille": 0,
            "fantasy_whole": 0,
        }
        for key in (
            "landform",
            "wall_width_permille",
            "wall_position_permille",
            "wall_coast_permille",
            "wall_ridge_permille",
            "wall_allow_gaps",
            "centre_permille",
            "reveal_at_start",
            "template_permille",
            "keep_geography",
            "world_resources",
            "scenario",
            "fantasy_permille",
            "fantasy_whole",
        ):
            if world[key] == defaults[key]:
                del world[key]
        if self.rolls == ROLLS:
            del data["rolls"]
        if self.mask == MASK:
            del data["mask"]
        held = {
            name: value
            for name, value in cast("dict[str, int]", asdict(self.custom)).items()
            if value
        }
        _ = data.pop("custom")
        data.update({"custom": held} if held else {})
        expected_resources = american_resources(
            world_resources=bool(self.new_world.world_resources)
        )
        if self.resources == expected_resources:
            del data["resources"]
        else:
            resource_data = cast("dict[str, int]", data["resources"])
            for name in EXTRA_AMERICAN_RESOURCES:
                if resource_data[name] == getattr(expected_resources, name):
                    del resource_data[name]
        # Default worlds keep the settings document they had before this control existed.
        natives = cast("dict[str, object]", data["natives"])
        if natives["peasant_peak_permille"] == NATIVES.peasant_peak_permille:
            del natives["peasant_peak_permille"]
        return {"schema": SCHEMA_VERSION, **data}


EU5_WINDOW: Final[tuple[int, int, int, int]] = (3700, 1700, 4700, 2700)
RANGES: Final[dict[str, tuple[int, int]]] = {
    "width": (64, 4096),
    "height": (32, 4096),
    "old_world_columns": (16, 2048),
    "land_permille": (50, 800),
    "feature_px": (4, 4096),
    "octaves": (1, 8),
    "persistence_permille": (100, 900),
    "coast_margin_px": (2, 256),
    "min_island_px": (1, 100_000),
    "min_lake_px": (1, 100_000),
    "location_px": (3, 512),
    "sea_zone_px": (4, 2048),
    "min_cell_px": (1, 10_000),
    "group_size": (1, 64),
    "passes": (0, 64),
    "threshold_base_permille": (0, 1000),
    "threshold_step_permille": (0, 1000),
    "min_keep_permille": (100, 1000),
    "max_growth_permille": (1000, 10_000),
    "locator_radius_px": (0, 64),
    "river_radius_px": (0, 64),
    "border_px": (1, 64),
    "window": (0, 1 << 20),
    "min_sea_cell_px": (1, 100_000),
    "max_lake_px": (1, 1_000_000),
    "wasteland_permille": (0, 2000),
    "province_size": (1, 32),
    "ocean_band_px": (0, 8192),
    "expand_oceans": (0, 1),
    "landform": (0, 1),
    "wall_width_permille": (40, 440),
    "wall_position_permille": (0, 1000),
    "wall_coast_permille": (0, 1000),
    "wall_ridge_permille": (0, 1000),
    "wall_allow_gaps": (0, 1),
    "centre_permille": (0, 1000),
    "reveal_at_start": (0, 1),
    "template_permille": (0, 1000),
    "fantasy_permille": (0, 1000),
    "fantasy_whole": (0, 1),
    "keep_geography": (0, 1),
    "world_resources": (0, 1),
    "scenario": (scenarios.VANILLA_CODE, max(scenarios.BY_CODE)),
    "population_permille": (0, 5000),
    "hearths_per_10k": (0, 100),
    "hearth_reach_steps": (1, 100),
    "state_share_permille": (1, 1000),
    "state_locations": (1, 100),
    "culture_locations": (1, 1000),
    "religion_locations": (1, 10_000),
    "tribe_locations": (1, 100),
    "organized_permille": (0, 1000),
    "precious_permille": (0, 5000),
    "state_spread_permille": (0, 1000),
    "empire_permille": (0, 1000),
    "peasant_peak_permille": (300, 800),
    "turbulence_permille": (0, 1000),
    "resources": (0, 65_535),
    "peoples": (0, 65_535),
    "id": (0, (1 << 48) - 1),
    "names": (0, (1 << 48) - 1),
    "edits": (0, (1 << 48) - 1),
    **dict.fromkeys(ALL_RESOURCE_FIELDS, (0, 5000)),
}
PRESETS: Final[dict[str, Settings]] = {
    "continents": Settings(
        preset="continents",
        synthetic=SyntheticSettings(),
        geography=GeographySettings(
            land_permille=420,
            feature_px=96,
            octaves=4,
            persistence_permille=450,
            coast_margin_px=6,
            min_island_px=24,
            min_lake_px=10,
            location_px=10,
            sea_zone_px=32,
            min_cell_px=6,
            group_size=4,
        ),
        coast=CoastSettings(
            window=EU5_WINDOW,
            feature_px=64,
            octaves=3,
            persistence_permille=450,
            passes=10,
            threshold_base_permille=40,
            threshold_step_permille=30,
            min_keep_permille=600,
            max_growth_permille=1600,
            locator_radius_px=3,
            river_radius_px=2,
            border_px=2,
        ),
        new_world=NewWorldSettings(
            land_permille=340,
            feature_px=1600,
            octaves=7,
            persistence_permille=520,
            coast_margin_px=48,
            min_island_px=600,
            min_lake_px=80,
            max_lake_px=25_000,
            location_px=53,
            sea_zone_px=120,
            min_cell_px=300,
            min_sea_cell_px=2000,
            wasteland_permille=90,
            province_size=6,
            ocean_band_px=1600,
        ),
        natives=NATIVES,
    ),
    "archipelago": Settings(
        preset="archipelago",
        synthetic=SyntheticSettings(),
        geography=GeographySettings(
            land_permille=260,
            feature_px=28,
            octaves=4,
            persistence_permille=600,
            coast_margin_px=6,
            min_island_px=6,
            min_lake_px=10,
            location_px=9,
            sea_zone_px=28,
            min_cell_px=4,
            group_size=4,
        ),
        coast=CoastSettings(
            window=EU5_WINDOW,
            feature_px=20,
            octaves=3,
            persistence_permille=650,
            passes=14,
            threshold_base_permille=30,
            threshold_step_permille=22,
            min_keep_permille=500,
            max_growth_permille=2000,
            locator_radius_px=3,
            river_radius_px=2,
            border_px=2,
        ),
        new_world=NewWorldSettings(
            land_permille=255,
            feature_px=520,
            octaves=7,
            persistence_permille=580,
            coast_margin_px=48,
            min_island_px=250,
            min_lake_px=80,
            max_lake_px=25_000,
            location_px=46,
            sea_zone_px=120,
            min_cell_px=300,
            min_sea_cell_px=2000,
            wasteland_permille=90,
            province_size=6,
            ocean_band_px=1600,
        ),
        natives=replace(NATIVES, hearths_per_10k=8, religion_locations=60),
    ),
}
# The land shares are of the whole canvas. The Pacific side made the expanded canvas 17 % larger
# (62.5 against 53.2 million pixels), so the shares are 15 % lower than before: a world keeps the
# land and the locations it had, and the extra water is room for the continents to lie in.
# More kinds of New World from the same model: its scale (``feature_px``), land share and
# smallest island decide whether the land joins into one mass or falls apart. Measured on
# seeds 42, 7 and 1000 (share of the land in masses of at least 3 %): continents 84-92 %
# in one mass with its isthmuses, like the Americas; supercontinent about 95 %; small
# continents three or four masses (48/35/12, 49/24/18, 44/22/17); archipelago five to eleven
# islands, the largest 21-42 %; islands six to twelve, the largest 13-25 % (C116).
PRESETS["supercontinent"] = replace(
    PRESETS["continents"],
    preset="supercontinent",
    new_world=replace(
        PRESETS["continents"].new_world,
        land_permille=460,
        feature_px=3600,
        persistence_permille=470,
        min_island_px=6000,
        # More land, so larger locations keep the map under the engine's location cap.
        location_px=61,
    ),
)
PRESETS["small_continents"] = replace(
    PRESETS["continents"],
    preset="small_continents",
    new_world=replace(
        PRESETS["continents"].new_world,
        land_permille=255,
        location_px=47,
        feature_px=1000,
        min_island_px=1200,
    ),
)
PRESETS["archipelago"] = replace(
    PRESETS["archipelago"],
    new_world=replace(PRESETS["archipelago"].new_world, land_permille=170, feature_px=420),
)
PRESETS["islands"] = replace(
    PRESETS["archipelago"],
    preset="islands",
    new_world=replace(
        PRESETS["archipelago"].new_world,
        land_permille=153,
        feature_px=300,
        octaves=6,
        persistence_permille=600,
        min_island_px=120,
    ),
    natives=replace(NATIVES, hearths_per_10k=10, religion_locations=50),
)
PRESETS["wall"] = replace(
    PRESETS["continents"],
    preset="wall",
    new_world=replace(
        PRESETS["continents"].new_world,
        landform=1,
        land_permille=212,
        feature_px=1000,
        location_px=53,
    ),
)
# Omerika keeps the general shape of the Americas: their low-frequency template (``rnw.omerika``) in
# the land density, and nothing else of them. The land share is the vanilla Americas' own (about
# 20 % of the canvas); the noise draws the coasts at a finer scale than the continents preset's.
PRESETS["omerika"] = replace(
    PRESETS["continents"],
    preset="omerika",
    new_world=replace(
        PRESETS["continents"].new_world,
        template_permille=500,
        land_permille=215,
        feature_px=900,
        min_island_px=400,
    ),
)
# The Fantasy world type: the land is a fantasy land the networks of ``rnw.fantasy_land`` invent
# from the seed, whole and as large as fits the area (``fantasy_shape.whole_land``). Its land share
# is not a share the land is cut to but the most it may hold, that of a supercontinent, so that the
# locations stay within the game's budget; the rest is the continents preset's.
PRESETS["fantasy"] = replace(
    PRESETS["continents"],
    preset="fantasy",
    new_world=replace(PRESETS["continents"].new_world, fantasy_whole=1, land_permille=460),
)
_LEGACY_PRESETS = PRESETS.copy()
# Calibrated against passable land locations in EU5 1.4.9. Larger land presets
# use more space per cell. The location slider still sets the spacing directly.
_AMERICAN_LOCATION_PX: Final[dict[str, int]] = {
    "continents": 66,
    "supercontinent": 73,
    "small_continents": 57,
    "archipelago": 51,
    "islands": 51,
    "omerika": 57,
    "fantasy": 66,
}
_REGIONAL_LOCATION_PX: Final[dict[str, int]] = {
    "america": 51,
    "africa": 66,
    "oceania": 72,
}
for _name, _spacing in _AMERICAN_LOCATION_PX.items():
    _preset = PRESETS[_name]
    PRESETS[_name] = replace(_preset, new_world=replace(_preset.new_world, location_px=_spacing))
for _name, _preset in PRESETS.items():
    PRESETS[_name] = replace(_preset, new_world=replace(_preset.new_world, wasteland_permille=1000))


# The epoch from which a world type is made; the others are as old as the epochs.
PRESET_SINCE: Final[dict[str, int]] = {"fantasy": FANTASY_LANDS}


def presets_of(algorithm: int) -> tuple[str, ...]:
    """The world types epoch ``algorithm`` makes."""
    return tuple(name for name in PRESETS if algorithm >= PRESET_SINCE.get(name, 0))


def preset_settings(preset: str, *, algorithm: int = ALGORITHM, composed: bool = False) -> Settings:
    """The preset's defaults in the epoch in which they will be used."""
    if algorithm < REGIONAL_LOCATION_DEFAULTS:
        return replace(_LEGACY_PRESETS[preset], algorithm=algorithm)
    settings = PRESETS[preset]
    if composed:
        # America has less land when the continents share the oceans.
        spacing = _regional_location_px("america", preset, "continents")
        settings = replace(settings, new_world=replace(settings.new_world, location_px=spacing))
    if algorithm < ADAPTIVE_WASTELANDS:
        settings = replace(settings, new_world=replace(settings.new_world, wasteland_permille=90))
    return settings if settings.algorithm == algorithm else replace(settings, algorithm=algorithm)


def _regional_location_px(key: str, preset: str, default: str) -> int:
    """Keep a regional baseline and the spacing differences between world types."""
    offset = (
        _LEGACY_PRESETS[preset].new_world.location_px
        - _LEGACY_PRESETS[default].new_world.location_px
    )
    return _REGIONAL_LOCATION_PX[key] + offset


# English names, for a mod's metadata and the window's default text.
TITLES: Final[dict[str, str]] = {
    "omerika": "Omerika",
    "wall": "The Wall",
    "fantasy": "Fantasy continent",
    "supercontinent": "Supercontinent",
    "continents": "Continents",
    "small_continents": "Small continents",
    "archipelago": "Archipelago",
    "islands": "Scattered islands",
}
# The order in which the generator's window offers them.
WORLD_TYPES: Final[tuple[str, ...]] = (
    "omerika",
    "wall",
    "fantasy",
    "supercontinent",
    "continents",
    "small_continents",
    "archipelago",
    "islands",
)


def _checked_int(name: str, value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        message = f"Setting {name} must be an integer"
        raise SettingsError(message)
    low, high = RANGES[name]
    if not low <= value <= high:
        message = f"Setting {name} must be in [{low}, {high}]: {value}"
        raise SettingsError(message)
    return value


def _checked_window(value: object) -> tuple[int, int, int, int]:
    if not isinstance(value, list | tuple):
        message = "Setting window must be a list of four integers"
        raise SettingsError(message)
    items = [_checked_int("window", item) for item in cast("list[object]", value)]
    if len(items) != WINDOW_SIZE or items[0] >= items[2] or items[1] >= items[3]:
        message = "Setting window must be [x0, y0, x1, y1] with x0 < x1 and y0 < y1"
        raise SettingsError(message)
    return (items[0], items[1], items[2], items[3])


LEGACY_WASTELAND_MAX: Final[int] = 500


def _check_wasteland(settings: NewWorldSettings, algorithm: int) -> None:
    # Older epochs store a share of land, with a historical ceiling of 50%.
    if algorithm < ADAPTIVE_WASTELANDS and settings.wasteland_permille > LEGACY_WASTELAND_MAX:
        message = (
            f"Setting wasteland_permille must be in [0, {LEGACY_WASTELAND_MAX}]: "
            f"{settings.wasteland_permille}"
        )
        raise SettingsError(message)


def _merge[
    T: (
        SyntheticSettings,
        GeographySettings,
        CoastSettings,
        NewWorldSettings,
        NativeSettings,
        RollSettings,
        MaskSettings,
        CustomSettings,
        ResourceSettings,
    )
](base: T, section: str, override: object) -> T:
    if not isinstance(override, dict):
        message = f"Settings section {section} must be an object"
        raise SettingsError(message)
    values = cast("dict[str, object]", override)
    known = {item.name for item in fields(base)}
    unknown = sorted(set(values) - known)
    if unknown:
        message = f"Unknown {section} settings: {', '.join(unknown)}"
        raise SettingsError(message)
    changes: dict[str, object] = {
        name: _checked_window(value) if name == "window" else _checked_int(name, value)
        for name, value in sorted(values.items())
    }
    return replace(base, **changes)


def _regional_settings(key: str, fields_: dict[str, object], algorithm: int) -> RegionalSettings:
    fallback, band = REGIONAL_PRESETS[key]
    allowed = {"preset", "new_world", "natives", "resources", "mask"}
    if key == "africa":
        allowed.update(
            (
                "morocco",
                "mamluks",
                "require_asia_connection",
                "require_vanilla_asia_connection",
                "iberia_connection",
                "keep",
            )
        )
    if unknown := fields_.keys() - allowed:
        message = f"Unknown {key} settings: {', '.join(sorted(unknown))}"
        raise SettingsError(message)
    preset = fields_.get("preset", fallback)
    if not isinstance(preset, str) or preset not in PRESETS or preset in {"wall", "omerika"}:
        message = f"Invalid {key} preset: {preset}"
        raise SettingsError(message)
    base = preset_settings(preset, algorithm=algorithm)
    spacing = base.new_world.location_px
    if algorithm >= REGIONAL_LOCATION_DEFAULTS:
        spacing = _regional_location_px(key, preset, fallback)
    land = _merge(
        replace(base.new_world, ocean_band_px=band, expand_oceans=0, location_px=spacing),
        f"{key} geography",
        fields_.get("new_world", {}),
    )
    _check_wasteland(land, algorithm)
    if (
        land.expand_oceans
        or land.landform
        or land.template_permille
        or land.keep_geography
        or land.scenario
    ):
        message = f"The selected geography options apply only to America, not {key}"
        raise SettingsError(message)
    if land.world_resources and algorithm < EXTRA_RESOURCES:
        message = (
            f"Adding missing world resources needs algorithm epoch {EXTRA_RESOURCES} or later, "
            f"not {algorithm}"
        )
        raise SettingsError(message)
    _check_fantasy(land, algorithm)
    weights = fields_.get("resources", {})
    if not isinstance(weights, dict):
        message = f"{key} resource settings must be an object"
        raise SettingsError(message)
    resources = _resource_weights(key, cast("dict[object, object]", weights), algorithm=algorithm)
    morocco = (
        _morocco_policy(fields_.get("morocco", DEFAULT_MOROCCO_POLICY)) if key == "africa" else None
    )
    mamluks = (
        _mamluk_policy(fields_.get("mamluks", MamlukPolicy.RESTORE)) if key == "africa" else None
    )
    keep_mamluks = mamluks is MamlukPolicy.RESTORE
    connection = fields_.get(
        "require_asia_connection",
        keep_mamluks or fields_.get("require_vanilla_asia_connection") is True,
    )
    vanilla_connection = fields_.get("require_vanilla_asia_connection", keep_mamluks and connection)
    if type(connection) is not bool or type(vanilla_connection) is not bool:
        message = "Africa's land connection requirement must be on or off"
        raise SettingsError(message)
    if vanilla_connection and not connection:
        message = "Requiring the vanilla land connection also requires a land connection to Asia"
        raise SettingsError(message)
    iberia = fields_.get("iberia_connection", IBERIA_OFF)
    if not isinstance(iberia, str) or iberia not in IBERIA_CONNECTIONS:
        message = f"Iberia's land connection must be one of {', '.join(IBERIA_CONNECTIONS)}"
        raise SettingsError(message)
    if iberia == IBERIA_STRAIT and algorithm < NATURAL_LINKS:
        message = (
            f"Requiring an Iberian strait needs algorithm epoch {NATURAL_LINKS} or later, "
            f"not {algorithm}"
        )
        raise SettingsError(message)
    return RegionalSettings(
        key,
        preset,
        land,
        _merge(
            replace(base.natives, state_share_permille=regional_state_share(key, algorithm)),
            f"{key} societies",
            fields_.get("natives", {}),
        ),
        resources,
        morocco,
        connection,
        mamluks,
        iberia,
        _merge(MASK, f"{key} drawing", fields_.get("mask", {})),
        require_vanilla_asia_connection=vanilla_connection,
        keep=_realms(fields_.get("keep", []), algorithm),
    )


def _resource_weights(
    region: str, data: dict[object, object], *, algorithm: int = ALGORITHM
) -> tuple[tuple[str, int], ...]:
    weights: dict[str, int] = {}
    low, high = RANGES["precious_permille"]
    allowed = (
        set(ALL_RESOURCE_FIELDS)
        if algorithm >= EXTRA_RESOURCES
        else set(NATIVE_REGION_RESOURCES[region])
    )
    for name, value in data.items():
        if not isinstance(name, str) or not name or not name.replace("_", "").isalnum():
            message = f"Invalid resource name in {region}: {name}"
            raise SettingsError(message)
        if name not in allowed:
            if name in ALL_RESOURCE_FIELDS:
                message = (
                    f"Adding {name} in {region} needs algorithm epoch {EXTRA_RESOURCES} or later, "
                    f"not {algorithm}"
                )
            else:
                message = f"Unknown resource in {region}: {name}"
            raise SettingsError(message)
        if type(value) is not int or not low <= value <= high:
            message = (
                f"Resource weight for {name} in {region} must be an integer in [{low}, {high}]"
            )
            raise SettingsError(message)
        weights[name] = value
    return tuple(sorted(weights.items()))


def _realms(value: object, algorithm: int) -> tuple[str, ...]:
    """The African realms to keep, sorted; a list of tags, none by default."""
    if not isinstance(value, list) or not all(
        isinstance(tag, str) for tag in cast("list[object]", value)
    ):
        message = "The African realms to keep must be a list of tags"
        raise SettingsError(message)
    tags = cast("list[str]", value)
    unknown = sorted(set(tags) - set(REALM_TAGS))
    if unknown:
        message = (
            f"Unknown African realm: {', '.join(unknown)}; choose from {', '.join(REALM_TAGS)}"
        )
        raise SettingsError(message)
    if len(set(tags)) != len(tags):
        message = "An African realm is listed twice"
        raise SettingsError(message)
    if tags and algorithm < HABITABLE_AFRICAN_HOLDINGS:
        message = (
            f"Keeping African realms needs algorithm epoch {HABITABLE_AFRICAN_HOLDINGS} or later, "
            f"not {algorithm}"
        )
        raise SettingsError(message)
    return tuple(sorted(tags))


def _check_realms(continents: ContinentSettings, scenario: int) -> None:
    """The kept African realms are ones the campaign start offers."""
    available = {row.tag for row in offered(scenarios.spec_of(scenario).key)}
    for region in continents.regions:
        for tag in region.keep:
            if tag not in available:
                row = BY_TAG[tag]
                starts = ", ".join(scenarios.spec_of(key).title for key in sorted(row.scenarios))
                message = f"{row.name} is an African realm to keep only in the {starts} start"
                raise SettingsError(message)


def _morocco_policy(value: object) -> MoroccoPolicy:
    if isinstance(value, str):
        try:
            return MoroccoPolicy(value)
        except ValueError as error:
            message = f"Unknown Morocco option: {value}"
            raise SettingsError(message) from error
    message = "Morocco's option must be a name"
    raise SettingsError(message)


def _mamluk_policy(value: object) -> MamlukPolicy:
    if isinstance(value, str):
        try:
            return MamlukPolicy(value)
        except ValueError as error:
            message = f"Unknown Mamluk option: {value}"
            raise SettingsError(message) from error
    message = "The Mamluk option must be a name"
    raise SettingsError(message)


def _continents(raw: object, algorithm: int) -> ContinentSettings:
    if not isinstance(raw, dict):
        message = "Continent settings must be an object"
        raise SettingsError(message)
    values = cast("dict[str, object]", raw)
    america = values.get("america", True)
    if not isinstance(america, bool):
        message = "The America switch must be true or false"
        raise SettingsError(message)
    circumnavigation = values.get("sea_circumnavigation", True)
    if not isinstance(circumnavigation, bool):
        message = "The sea circumnavigation switch must be true or false"
        raise SettingsError(message)
    if unknown := values.keys() - {"america", "sea_circumnavigation", *REGIONAL_PRESETS}:
        message = f"Unknown continents: {', '.join(sorted(unknown))}"
        raise SettingsError(message)
    configured: list[RegionalSettings] = []
    for key in REGIONAL_PRESETS:
        value = values.get(key, False)
        if value is False:
            continue
        if value is True:
            value = {}
        if not isinstance(value, dict):
            message = f"Settings for {key} must be an object or a switch"
            raise SettingsError(message)
        configured.append(_regional_settings(key, cast("dict[str, object]", value), algorithm))
    if not (america or configured):
        message = "Choose at least one continent"
        raise SettingsError(message)
    return ContinentSettings(america, tuple(configured), circumnavigation)


def drawn_ids(settings: Settings) -> dict[str, int]:
    """The id of the image each continent's land is drawn from, by the continent's key: America's
    and the other continents' that the world makes. A continent whose land the generator draws
    has none."""
    found = {AMERICA: settings.mask.id} if settings.mask.id else {}
    for region in settings.continents.regions:
        if region.mask.id:
            found[region.key] = region.mask.id
    return found


def build_settings(
    preset: str, overrides: dict[str, object] | None = None, *, algorithm: int = ALGORITHM
) -> Settings:
    """Apply a JSON-like override object to a named preset and validate it."""
    data = dict(overrides or {})
    schema = data.pop("schema", SCHEMA_VERSION)
    if schema != SCHEMA_VERSION:
        message = f"Unsupported settings schema: {schema}"
        raise SettingsError(message)
    name = data.pop("preset", preset)
    if not isinstance(name, str) or name not in PRESETS:
        message = f"Unknown preset: {name}; choose one of {', '.join(sorted(PRESETS))}"
        raise SettingsError(message)
    unknown = sorted(
        set(data)
        - {
            "synthetic",
            "geography",
            "coast",
            "new_world",
            "natives",
            "rolls",
            "mask",
            "resources",
            "custom",
            "continents",
        }
    )
    if unknown:
        message = f"Unknown settings sections: {', '.join(unknown)}"
        raise SettingsError(message)
    continents = _continents(data.get("continents", {}), algorithm)
    base = preset_settings(name, algorithm=algorithm, composed=bool(continents.regions))
    synthetic = _merge(base.synthetic, "synthetic", data.get("synthetic", {}))
    if synthetic.old_world_columns * 2 > synthetic.width:
        message = "Setting old_world_columns must leave at least half of the canvas"
        raise SettingsError(message)
    new_world = _merge(base.new_world, "new_world", data.get("new_world", {}))
    _check_wasteland(new_world, algorithm)
    if new_world.world_resources and algorithm < EXTRA_RESOURCES:
        message = (
            f"Adding missing world resources needs algorithm epoch {EXTRA_RESOURCES} or later, "
            f"not {algorithm}"
        )
        raise SettingsError(message)
    if new_world.scenario and algorithm < DAWN_OF_DISCOVERY:
        message = (
            f"Scenario compatibility requires algorithm epoch {DAWN_OF_DISCOVERY} or later, "
            f"not {algorithm}"
        )
        raise SettingsError(message)
    _check_fantasy(new_world, algorithm)
    _check_realms(continents, new_world.scenario)
    custom = _merge(base.custom, "custom", data.get("custom", {}))
    if (custom.names or custom.edits) and algorithm < CUSTOM_WORDS:
        message = (
            f"Name lists and marks on locations need algorithm epoch {CUSTOM_WORDS} or later, "
            f"not {algorithm}"
        )
        raise SettingsError(message)
    resource_overrides = data.get("resources", {})
    resources = _merge(
        american_resources(world_resources=bool(new_world.world_resources)),
        "resources",
        resource_overrides,
    )
    if (
        isinstance(resource_overrides, dict)
        and algorithm < EXTRA_RESOURCES
        and (
            extra_used := sorted(
                name
                for name in EXTRA_AMERICAN_RESOURCES
                if name in cast("dict[str, object]", resource_overrides)
            )
        )
    ):
        message = (
            f"Adding non-native resources ({', '.join(extra_used)}) needs algorithm epoch "
            f"{EXTRA_RESOURCES} or later, not {algorithm}"
        )
        raise SettingsError(message)
    resolved = Settings(
        preset=name,
        synthetic=synthetic,
        geography=_merge(base.geography, "geography", data.get("geography", {})),
        coast=_merge(base.coast, "coast", data.get("coast", {})),
        new_world=new_world,
        natives=_merge(base.natives, "natives", data.get("natives", {})),
        rolls=_merge(base.rolls, "rolls", data.get("rolls", {})),
        mask=_merge(base.mask, "mask", data.get("mask", {})),
        resources=resources,
        custom=custom,
        continents=continents,
        algorithm=algorithm,
    )

    _validate_resolved_settings(resolved)
    return resolved


def _check_fantasy(land: NewWorldSettings, algorithm: int) -> None:
    """A fantasy land's shape needs its epoch and the generator's own land to give it to; the
    Fantasy world type's land is the fantasy land whole and takes no shape besides."""
    if not land.fantasy_permille and not land.fantasy_whole:
        return
    if algorithm < FANTASY_LANDS:
        message = f"A fantasy land needs algorithm epoch {FANTASY_LANDS} or later, not {algorithm}"
        raise SettingsError(message)
    if land.landform or land.template_permille or land.keep_geography:
        message = "A fantasy land cannot be combined with The Wall, Omerika or the real Americas"
        raise SettingsError(message)
    if land.fantasy_whole and land.fantasy_permille:
        message = "The Fantasy world type's land is the fantasy land itself, with no Fantasy shape"
        raise SettingsError(message)


def _validate_resolved_settings(resolved: Settings) -> None:
    if resolved.new_world.landform and resolved.mask.id:
        message = "The Wall cannot be combined with a drawn land mask"
        raise SettingsError(message)
    if resolved.new_world.template_permille and resolved.mask.id:
        message = "Omerika cannot be combined with a drawn land mask"
        raise SettingsError(message)
    drawn_fantasy = [
        region.key
        for region in resolved.continents.regions
        if region.mask.id and region.new_world.fantasy_permille
    ]
    if (resolved.new_world.fantasy_permille and resolved.mask.id) or drawn_fantasy:
        message = "A fantasy land cannot be combined with a drawn land mask"
        raise SettingsError(message)
    if resolved.new_world.template_permille and resolved.new_world.landform:
        message = "Omerika cannot be combined with The Wall"
        raise SettingsError(message)
    if resolved.new_world.keep_geography and (resolved.mask.id or resolved.new_world.landform):
        message = "The real Americas cannot be combined with a drawn land mask or The Wall"
        raise SettingsError(message)
    if (
        (resolved.custom.names or resolved.custom.edits)
        and resolved.new_world.keep_geography
        and not resolved.continents.regions
    ):
        message = "The real Americas have no generated names or resources to change"
        raise SettingsError(message)


def load_settings(preset: str, path: Path | None) -> Settings:
    """Load an optional UTF-8 JSON override file on top of a preset."""
    if path is None:
        return build_settings(preset)
    loaded = cast("object", json.loads(path.read_text(encoding="utf-8")))
    if not isinstance(loaded, dict):
        message = "Settings file must contain a JSON object"
        raise SettingsError(message)
    return build_settings(preset, cast("dict[str, object]", loaded))


def canonical_json(data: object) -> str:
    """Serialize with sorted keys, compact separators, ASCII and a final LF."""
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n"


def run_spec(seed: int, settings: Settings) -> dict[str, object]:
    """Everything that determines generated output apart from game input files.

    The algorithm epoch (``rnw.epoch``), not the release, so that a release that changes nothing a
    world is made of leaves the specification, and every digest of it, as it was."""
    return {
        "generator": GENERATOR,
        "algorithm": settings.algorithm,
        "rng": RNG_VERSION,
        "seed": check_seed(seed),
        "settings": settings.to_json_data(),
    }


def spec_digest(spec: dict[str, object]) -> str:
    """SHA-256 of a run specification's canonical JSON."""
    return hashlib.sha256(canonical_json(spec).encode("ascii")).hexdigest()
