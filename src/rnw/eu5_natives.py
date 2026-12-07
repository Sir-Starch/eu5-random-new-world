"""EU5 1.4.1 native start state for a generated New World (R6a).

NOT GAME VALIDATED. Calibrated on the vanilla 1337 Americas, read-only: tribal
population density per climate, population per land location, and the homeland of
every American culture and religion (pop-weighted climate, vegetation, topography,
latitude, coast and share living in states) [V-EXEC C67]. ``rnw.societies`` makes the
societies; each religion zone takes the unused vanilla American religion whose
homeland fits best, and each culture zone a culture of that religion. Countries get
new tags; their coats of arms are left to the engine, which already draws them for 635
vanilla tags without one [V-LOCAL C67].
"""

# NumPy stubs type array comparisons, shapes and tolist() as Any.
# pyright: reportAny=false

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field, replace
from itertools import combinations
from typing import TYPE_CHECKING, Final, cast

import numpy as np

from rnw import opinions, wording
from rnw.archetypes import (
    FRACTURED_REALM,
    HIGHLAND_CONFEDERATION,
    KINDS,
    SACRED_CENTRE,
    SEA_LEAGUE,
    Group,
    Rules,
    Structure,
    alliance_pairs,
    options,
    plan_archetypes,
    rival_pairs,
)
from rnw.custom_plan import pooled_names, words_to_keep_free
from rnw.eu5_archetypes import (
    ArchetypeCalibration,
    american_includes,
    archetype_calibration,
    archetype_report,
    currency_lines,
    government_fields,
    merge_knowledge,
    partner_knowledge,
)
from rnw.eu5_biomes import coastal_locations, latitude_tenths
from rnw.eu5_canvas import NEW_WORLD
from rnw.eu5_empires import (
    EmpireCalibration,
    empire_calibration,
    empire_opinions,
    empire_roads,
    extraordinary_report,
    median,
    opinion_knowledge,
    road_targets,
    share,
    travel_steps,
    unlinked,
)
from rnw.eu5_establishment import EstablishmentBook, read_establishment
from rnw.eu5_history_values import check_shown, position_ranges
from rnw.eu5_holdings import BuildingBook, read_buildings
from rnw.eu5_laws import LawBook, read_book
from rnw.eu5_overlay import GameSource, Overlay, encode_like, from_game
from rnw.eu5_remap import GeographicRemap, remap_text
from rnw.eu5_rewrite import OWNED_LOCATIONS
from rnw.eu5_start import Country, FinalStartPlan, PopCohort
from rnw.eu5_technology import (
    TRIGGER_FILE,
    Families,
    agreement_permille,
    families,
    family_shares,
    homeland_distance,
    majority,
    starting_technology,
    state_levels,
    technology_report,
    template_for_level,
    vanilla_state_levels,
    without_families,
)
from rnw.history_routes import routed_graph
from rnw.model import CellClass
from rnw.names import MarkovNames, name_key
from rnw.pdx import Block, parse
from rnw.rng import SplitMix64, derive_seed, hash_grid
from rnw.societies import (
    CITY,
    MINIMUM_STATE_SUPPORT,
    PERMILLE,
    STATE,
    STEP_COST,
    TOWN,
    LandGraph,
    Societies,
    StateFloor,
    bootstrap_societies,
    generate_societies,
    hearth_domains,
    regional_markets,
    travel_from,
)
from rnw.watersheds import octaves_64ths, spacing_permille
from rnw.wording import Name, Phrase

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence

    from numpy.typing import NDArray

    from rnw.eu5_biomes import CellBiomes, VanillaLocations
    from rnw.eu5_map import Eu5Map
    from rnw.eu5_newworld import Plan, VanillaGeometry
    from rnw.geography import Location
    from rnw.history_model import Route
    from rnw.loc_keys import KeySpace
    from rnw.newworld import NewWorld
    from rnw.settings import NativeSettings

SETUP: Final[str] = "game/main_menu/setup/1337"
TEMPLATE_DIR: Final[str] = "game/main_menu/setup/templates"
# Government fields a country entry adds when its template leaves the type open.
GOVERNMENT_FIELDS: Final[tuple[str, ...]] = ("type", "heir_selection")
COUNTRY_DIR: Final[str] = "game/in_game/setup/countries"
RANK_DIR: Final[str] = "game/in_game/common/country_ranks"
BIAS_DIR: Final[str] = "game/in_game/common/biases"
ROADS_FILE: Final[str] = f"{SETUP}/09_roads.txt"
DIPLOMACY_FILE: Final[str] = f"{SETUP}/12_diplomacy.txt"
RIVALS_FILE: Final[str] = f"{SETUP}/20_rivals.txt"
ORGANIZATIONS_FILE: Final[str] = f"{SETUP}/15_international_organizations.txt"
GOVERNMENT_TYPE_DIR: Final[str] = "game/in_game/common/government_types"
SOCIETAL_VALUE_DIR: Final[str] = "game/in_game/common/societal_values"
LAW_DIR: Final[str] = "game/in_game/common/laws"
ADVANCE_DIR: Final[str] = "game/in_game/common/advances"
PRIVILEGE_DIR: Final[str] = "game/in_game/common/estate_privileges"
REFORM_DIR: Final[str] = "game/in_game/common/government_reforms"
HEIR_DIR: Final[str] = "game/in_game/common/heir_selections"
RELIGION_DIR: Final[str] = "game/in_game/common/religions"
BUILDING_DIR: Final[str] = "game/in_game/common/building_types"
TOWN_SETUP_DIR: Final[str] = "game/in_game/common/town_setups"
ORGANIZATION_TYPE_DIR: Final[str] = "game/in_game/common/international_organizations"
HOLY_SITE_DIR: Final[str] = "game/in_game/common/holy_sites"
NAMED_COLORS: Final[str] = "game/main_menu/common/named_colors/02_map.txt"
COUNTRY_NAME: Final[re.Pattern[str]] = re.compile(
    r'^\s*([A-Za-z0-9_]+):\d*\s+"([^"]*)"', re.MULTILINE
)
COUNTRY_NAMES: Final[str] = "game/main_menu/localization/english/country_names_l_english.yml"
LOCATION_NAMES: Final[str] = "game/main_menu/localization/english/location_names"
CULTURE_DIR: Final[str] = "game/in_game/common/cultures"
LANGUAGE_DIR: Final[str] = "game/in_game/common/languages"
NAME_LINE: Final[re.Pattern[str]] = re.compile(r'^ *([A-Za-z0-9_]+):\d* *"([^"]*)"', re.MULTILINE)
# A place-name corpus needs this many vanilla names; smaller ones back off from the
# language to its family, then to the culture's religion, then to the whole Americas.
MIN_CORPUS: Final[int] = 40
DEFINITION_FILE: Final[str] = "in_game/setup/countries/rnw_natives.txt"
CLIMATES: Final[tuple[str, ...]] = (
    "arctic", "subpolar", "continental", "oceanic", "mediterranean", "subtropical",
    "tropical", "arid", "hot_semi_arid", "cold_arid", "cold_semi_arid",
)  # fmt: skip
VEGETATIONS: Final[tuple[str, ...]] = (
    "desert", "sparse", "grasslands", "farmland", "woods", "forest", "jungle",
)  # fmt: skip
TOPOGRAPHIES: Final[tuple[str, ...]] = ("flatland", "hills", "plateau", "mountains", "wetlands")
HIGHLAND_TOPOGRAPHIES: Final[frozenset[str]] = frozenset({"hills", "mountains", "plateau"})
# Farming potential (permille) by template field [INFERRED design]: warm wet climates and
# open land farm best; cool tropical highlands farm like lowlands elsewhere; rivers
# lift dry land most (irrigation), coasts a little.
CLIMATE_FARMING: Final[dict[str, int]] = {
    "tropical": 900, "subtropical": 1000, "mediterranean": 1000, "oceanic": 800,
    "continental": 700, "hot_semi_arid": 600, "cold_semi_arid": 400, "arid": 300,
    "cold_arid": 200, "subpolar": 100, "arctic": 0,
}  # fmt: skip
VEGETATION_FARMING: Final[dict[str, int]] = {
    "farmland": 1000, "grasslands": 1000, "woods": 900, "sparse": 700, "forest": 700,
    "jungle": 600, "desert": 300,
}  # fmt: skip
TOPOGRAPHY_FARMING: Final[dict[str, int]] = {
    "flatland": 1000, "hills": 900, "plateau": 800, "wetlands": 500, "mountains": 400,
}  # fmt: skip
HIGHLAND_CLIMATES: Final[frozenset[str]] = frozenset({"tropical", "arid", "hot_semi_arid"})
HIGHLAND_FARMING: Final[dict[str, int]] = {"plateau": 1000, "mountains": 700}
RIVER_FARMING: Final[int] = 500
# Growing seasons shorten towards the poles: full potential up to 40 degrees, none at 65.
FARMING_LATITUDES: Final[tuple[int, int]] = (400, 650)
COAST_FARMING: Final[int] = 100
# Tribal density by topography relative to flatland [INFERRED; the vanilla fit gives
# mountains 3.0 only because of the Andes].
TOPOGRAPHY_DENSITY: Final[dict[str, int]] = {
    "flatland": 1000, "hills": 900, "plateau": 800, "wetlands": 800, "mountains": 600,
}  # fmt: skip
WATER_DENSITY: Final[int] = 1200
# How the people of a location follow the area the planner gave it (epoch 64,
# ``epoch.SETTLED_PEOPLE``, ``NewWorld.planned``): within its class, climate and topography, they
# go as that area, relative to the class's median, to the power of ``SETTLEMENT_EXPONENT``
# (``settled_land``) instead of as the pixels it grew to. Vanilla's locations hold alike or fewer
# people the larger they are: the slope of log population on log area within climate and topography
# is -0.39 in its Americas (4,404 locations, r -0.21), +0.18 in Africa (2,418, r +0.10), -0.05 in
# Oceania (710, r -0.03), -0.25 in Asia and in Europe, -0.22 pooled within continents and -0.55
# pooled across them, where the Old World's small dense locations meet the Americas' large sparse
# ones; the Americas' smallest fifth stands out (+0.8 octaves of population), the rest runs level
# or falls (-0.5 in the largest fifth) [V-LOCAL 1.4.9, 1337 start; passable land with people].
# Before, people went as the pixels (+0.7 to +1.2 within class in six worlds, r +0.5 to +0.8
# [V-EXEC 2026-11-23]). The planned area is 0.7 to 0.8 of the variance of a finished location's log
# within a class, the growth of the cells the rest [V-EXEC], so the people follow the plan and not
# the luck of the growth. The exponents were chosen offline, on the captured inputs of two worlds
# (the societies' complexity and noise run as they do), so that the finished slope falls where
# vanilla's does: -0.6 for the Americas, -0.1 for Africa, -0.2 for Oceania, which are exponents,
# not the slopes [INFERRED]. Six exported worlds then gave, within climate and topography, the
# Americas -0.43 to -0.23 (mean -0.32; vanilla -0.39), Africa -0.27 to +0.16 (three worlds, mean
# -0.01; vanilla +0.18) and Oceania -0.24 to -0.01 (three worlds; vanilla -0.05) [V-EXEC
# 2026-11-23]. The worlds differed before as well (Africa +0.72 to +1.20), and a continent can
# stand outside its counterpart's slope. Any other continent takes the Americas'.
SETTLEMENT_EXPONENT: Final[dict[str, int]] = {"america": -600, "africa": -100, "oceania": -200}
# A class of fewer cells than this takes the median of its climate, or of all, as its reference.
SETTLEMENT_CLASS: Final[int] = 30
# Cost of entering a location, in steps of 1000.
TOPOGRAPHY_COST: Final[dict[str, int]] = {
    "flatland": 1000, "hills": 1300, "plateau": 1300, "wetlands": 1800, "mountains": 2500,
}  # fmt: skip
VEGETATION_COST: Final[dict[str, int]] = {"jungle": 500, "forest": 200, "desert": 700}
MATCH_NOISE: Final[int] = 200
# An unused candidate is taken over reusing a better one if it is at most this much worse.
MATCH_SLACK: Final[int] = 1000
# Elites in state capitals and burghers in towns, as (minimum milli-pops, per 10,000 of
# the location): vanilla capitals hold nobles 0.012-0.085 (0.7 per 10,000 of big ones),
# clergy 0.030-0.344 (about 25) and town burghers 2.4-10.7 (about 400) [V-EXEC C67].
NOBLES: Final[tuple[int, int]] = (15, 7)
CLERGY: Final[tuple[int, int]] = (30, 25)
BURGHERS: Final[tuple[int, int]] = (0, 400)
MYRIAD: Final[int] = 10_000
ELITES: Final[tuple[tuple[str, tuple[int, int]], ...]] = (("nobles", NOBLES), ("clergy", CLERGY))
DEFAULT_STATE: Final[str] = "amerindian_monarchy"
ADVANCED_STATE: Final[str] = "amerindian_advanced_monarchy_not_nahuatl"
DEFAULT_TRIBE: Final[str] = "amerindian_tribe"
DEFAULT_CITY: Final[str] = "mexican_city"
DEFAULT_TOWN: Final[str] = "south_east_woodlands_town"
# Vanilla 1337 sets up 4 vassals among 223 American states (C70). The most populous 5%
# of states take up to three bordering states of their religion with under a third of
# their population as vassals.
OVERLORD_PERMILLE: Final[int] = 50
MAX_VASSALS: Final[int] = 3
VASSAL_SHARE: Final[int] = 3
COLOR_CHANNELS: Final[int] = 3
# EU5 logged every vassal of a lord whose template sets no starting technology (the
# default `amerindian_monarchy`, tribes) as invalid at the start, and none of the lords with
# a technology of at least 2 [V-GAME 1.4.2, C99]; vanilla's lords all have one. Overlords
# therefore come only from templates at the lowest technology level a vanilla lord has.
VASSAL_LORD: Final[re.Pattern[str]] = re.compile(
    r"first\s*=\s*(\w+)\s+second\s*=\s*\w+\s+subject_type\s*=\s*vassal"
)
# EU5 logs every enabled culture and religion without a pop in the setup [V-GAME 1.4.2,
# C95], and vanilla has none. Each one the zones did not take gets a small pop of its own
# in the zone whose homeland fits it best.
DIASPORA_MILLI: Final[int] = 50
NO_COAST: Final[str] = "_no_coast"
TAG_WORD: Final[re.Pattern[str]] = re.compile(r"(?<![A-Za-z0-9_])([A-Z]{3})(?![A-Za-z0-9_])")
OPERATORS: Final[frozenset[str]] = frozenset({"AND", "NOT", "NOR", "ALL", "ANY", "YES"})
LETTERS: Final[str] = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
COLOR_TRIES: Final[int] = 6
COLOR_DEFINITION: Final[re.Pattern[str]] = re.compile(
    r"^\s*([A-Za-z0-9_]+)\s*=\s*(rgb|hsv360|hsv)\s*\{([^{}]*)\}", re.MULTILINE
)
COUNTRY_COLOR: Final[re.Pattern[str]] = re.compile(
    r"^\s*color\s*=\s*(?:(rgb|hsv360|hsv)\s*\{([^{}]*)\}|([A-Za-z0-9_]+))", re.MULTILINE
)


class NativesError(ValueError):
    """Vanilla native data is missing or inconsistent."""


@dataclass(frozen=True, slots=True)
class Culture:
    """A vanilla culture: religion, homeland and the setups it used."""

    religion: str
    homeland: tuple[int, ...]
    population: int
    state_include: str
    tribe_include: str
    city_setup: str
    town_setup: str
    family: str = ""


@dataclass(frozen=True, slots=True)
class RegionalPopulation:
    """One continent's 1337 homeland, population and naming calibration."""

    land_locations: int
    owned_locations: int
    population: int
    density: dict[str, int]
    cultures: dict[str, Culture]
    religions: dict[str, tuple[tuple[int, ...], int]]
    places: tuple[tuple[str, str], ...]
    languages: dict[str, tuple[str, str]]
    state_levels: tuple[int, ...]
    state_floor: StateFloor | None
    template_levels: dict[str, int]

    @property
    def population_per_location(self) -> int:
        return self.population // self.land_locations


@dataclass(frozen=True, slots=True)
class HolySite:
    """A holy site of a vanilla religion and its vanilla location."""

    name: str
    location: str
    religion: str
    importance: int


@dataclass(frozen=True, slots=True)
class RegionalTemplates:
    """Usable local government and settlement precedents for projection."""

    monarchies: tuple[str, ...]
    tribe: str
    city: str
    town: str


@dataclass(frozen=True, slots=True)
class VanillaCountryDefinition:
    """Country setup attributes defined in ``in_game/setup/countries/*.txt``."""

    color: tuple[int, int, int] | None
    culture: str
    religion: str


@dataclass(frozen=True, slots=True, eq=False)
class VanillaNatives:
    """Calibration read from the vanilla 1337 Americas."""

    density: dict[str, int]
    population_per_location: int
    cultures: dict[str, Culture]
    religions: dict[str, tuple[tuple[int, ...], int]]
    templates: frozenset[str]
    reserved_tags: frozenset[str]
    holy_sites: tuple[HolySite, ...]
    places: tuple[tuple[str, str], ...] = ()
    languages: dict[str, tuple[str, str]] = field(default_factory=dict)
    reserved_names: frozenset[str] = frozenset()
    governments: dict[str, tuple[tuple[str, str], ...]] = field(default_factory=dict)
    colors: frozenset[tuple[int, int, int]] = frozenset()
    levels: dict[str, int] = field(default_factory=dict)
    overlord_level: int = 0
    families: Families = field(default_factory=lambda: Families({}, {}))
    state_levels: tuple[int, ...] = ()
    empire: EmpireCalibration | None = None
    archetypes: ArchetypeCalibration | None = None
    state_floor: StateFloor = MINIMUM_STATE_SUPPORT
    history_positions: dict[str, tuple[int, int]] = field(default_factory=dict)
    history_governments: dict[str, tuple[tuple[str, str], ...]] = field(default_factory=dict)
    reformed: frozenset[str] = frozenset()
    law_book: LawBook | None = None
    regional_templates: RegionalTemplates | None = None
    establishment: EstablishmentBook | None = None
    buildings: BuildingBook | None = None


def _milli(value: str) -> int:
    whole, _, fraction = value.partition(".")
    return int(whole or "0") * PERMILLE + int((fraction + "000")[:3])


def _size(milli: int) -> str:
    return f"{milli // PERMILLE}.{milli % PERMILLE:03d}"


def _text(game_dir: GameSource, relative: str) -> str:
    return from_game(game_dir).read_text(relative)


def _templates(overlay: Overlay) -> dict[str, str]:
    return {
        path.stem: overlay.read_layer_aware(path, f"{TEMPLATE_DIR}/{name}")
        for name, path in overlay.files_in(TEMPLATE_DIR, "*.txt").items()
    }


def _shares(values: list[str], weights: list[int], vocabulary: tuple[str, ...]) -> list[int]:
    total = max(1, sum(weights))
    sums = dict.fromkeys(vocabulary, 0)
    for value, weight in zip(values, weights, strict=True):
        if value in sums:
            sums[value] += weight
    return [sums[name] * PERMILLE // total for name in vocabulary]


def homeland(  # noqa: PLR0913, PLR0917 - a homeland combines every template field.
    climates: list[str],
    vegetations: list[str],
    topographies: list[str],
    latitudes: list[int],
    coastal: list[bool],
    state: list[bool],
    weights: list[int],
    members: list[str],
) -> tuple[int, ...]:
    """L1 feature vector: climate and the family of each location count double, latitude half."""
    total = max(1, sum(weights))
    latitude = sum(abs(lat) * w for lat, w in zip(latitudes, weights, strict=True)) // total
    coast = sum(w for flag, w in zip(coastal, weights, strict=True) if flag) * PERMILLE // total
    states = sum(w for flag, w in zip(state, weights, strict=True) if flag) * PERMILLE // total
    return (
        *(2 * share for share in _shares(climates, weights, CLIMATES)),
        *_shares(vegetations, weights, VEGETATIONS),
        *_shares(topographies, weights, TOPOGRAPHIES),
        2 * states,
        latitude // 2,
        coast // 2,
        *family_shares(members, weights),
    )


def _pops(text: str) -> dict[str, list[tuple[str, int, str, str]]]:
    holder = parse(text).block("locations")
    out: dict[str, list[tuple[str, int, str, str]]] = {}
    if holder is None:
        return out
    for entry in holder.entries:
        if entry.key is None or not isinstance(entry.value, Block):
            continue
        rows: list[tuple[str, int, str, str]] = []
        for pop in entry.value.find("define_pop"):
            if isinstance(pop.value, Block):
                fields = {e.key: e.value for e in pop.value.entries if isinstance(e.value, str)}
                rows.append(
                    (
                        fields.get("type", ""),
                        _milli(fields.get("size", "0")),
                        fields.get("culture", ""),
                        fields.get("religion", ""),
                    )
                )
        out[entry.key] = rows
    return out


def _countries(
    text: str, *, complete_ownership: bool = False
) -> dict[str, tuple[str, list[str], list[str]]]:
    """Tag -> (kind, locations, includes) of the 1337 setup."""
    holder = parse(text).block("countries", "countries")
    out: dict[str, tuple[str, list[str], list[str]]] = {}
    if holder is None:
        return out
    fields = (
        (*sorted(OWNED_LOCATIONS), "add_pops_from_locations")
        if complete_ownership
        else ("own_control_core", "own_control_integrated", "add_pops_from_locations")
    )
    for entry in holder.entries:
        if entry.key is None or not isinstance(entry.value, Block):
            continue
        kind = entry.value.first("type")
        pop = kind is not None and kind.value == "pop"
        locations: list[str] = []
        for key in fields:
            block = entry.value.block(key)
            if block is not None:
                locations += [word.value for word in block.words() if isinstance(word.value, str)]
        includes = [
            e.value.strip('"') for e in entry.value.find("include") if isinstance(e.value, str)
        ]
        out[entry.key] = ("pop" if pop else "land", locations, includes)
    return out


def _definitions(game_dir: GameSource) -> tuple[dict[str, str], set[str]]:
    cultures: dict[str, str] = {}
    words: set[str] = set()
    for text in _texts(game_dir, COUNTRY_DIR):
        words |= set(TAG_WORD.findall(text))
        for entry in parse(text).entries:
            if entry.key and isinstance(entry.value, Block):
                tag = entry.key.removeprefix("REPLACE:")
                culture = entry.value.first("culture_definition")
                if culture is not None and isinstance(culture.value, str):
                    cultures[tag] = culture.value
    return cultures, words


def _holy_sites(game_dir: GameSource) -> tuple[HolySite, ...]:
    sites: list[HolySite] = []
    for text in _texts(game_dir, HOLY_SITE_DIR):
        for entry in parse(text).entries:
            if entry.key is None or not isinstance(entry.value, Block):
                continue
            location = entry.value.first("location")
            religions = entry.value.block("religions")
            importance = entry.value.first("importance")
            if location is None or religions is None or not isinstance(location.value, str):
                continue
            names = [word.value for word in religions.words() if isinstance(word.value, str)]
            level = importance.value if importance is not None else "1"
            if names:
                sites.append(
                    HolySite(
                        entry.key,
                        location.value,
                        names[0],
                        int(level) if isinstance(level, str) and level.isdigit() else 1,
                    )
                )
    return tuple(sites)


def template_governments(
    templates: dict[str, str], setup_text: str
) -> dict[str, tuple[tuple[str, str], ...]]:
    """Government fields a generated country writes with each usable template.

    A generated country writes what the vanilla countries with the same template write
    most often. Vanilla templates may set no type (Tlaxcala adds ``type = republic`` to
    ``amerindian_advanced_republic_not_nahuatl_no_coast``) or a heir selection that every
    user overrides (``amerindian_advanced_monarchy*`` set ``tribal_oldest_male``; all their
    users write ``cognatic_primogeniture``). A template is usable only if its fields, the
    template itself or a template it includes give a government type.
    """
    roots = {name: parse(text) for name, text in templates.items()}

    def typed(name: str, seen: frozenset[str]) -> bool:
        root = roots.get(name)
        if root is None or name in seen:
            return False
        government = root.block("government")
        if government is not None and government.first("type") is not None:
            return True
        return any(
            typed(include.value.strip('"'), seen | {name})
            for include in root.find("include")
            if isinstance(include.value, str)
        )

    holder = parse(setup_text).block("countries", "countries")
    used: dict[str, Counter[tuple[tuple[str, str], ...]]] = {}
    for entry in holder.entries if holder is not None else []:
        if not isinstance(entry.value, Block):
            continue
        government = entry.value.block("government")
        fields = tuple(
            (key, value.value)
            for key in GOVERNMENT_FIELDS
            if government is not None
            and (value := government.first(key)) is not None
            and isinstance(value.value, str)
        )
        for include in entry.value.find("include"):
            name = include.value.strip('"') if isinstance(include.value, str) else ""
            if name in roots:
                used.setdefault(name, Counter())[fields] += 1
    out: dict[str, tuple[tuple[str, str], ...]] = {}
    for name in roots:
        counts = used.get(name, Counter())
        fields = min(counts, key=lambda each: (-counts[each], each), default=())
        if any(key == "type" for key, _ in fields) or typed(name, frozenset()):
            out[name] = fields
    return out


def _most_common(values: list[str]) -> str:
    if not values:
        return ""
    counts = Counter(values)
    return min(counts, key=lambda value: (-counts[value], value))


def reformed_templates(templates: dict[str, str]) -> frozenset[str]:
    """Templates that give their countries a government reform, directly or by inclusion.

    Vanilla reforms of a template are country-specific: each one's potential names the
    culture, religion or region of the nations that use it (``wayfinders_reform`` needs a
    Micronesian or Polynesian culture). The game removes a reform from a country that does
    not qualify, so only a culture that vanilla itself gave the template may take it.
    """
    roots = {name: parse(text) for name, text in templates.items()}

    def reformed(name: str, seen: frozenset[str]) -> bool:
        root = roots.get(name)
        if root is None or name in seen:
            return False
        government = root.block("government")
        block = government.block("reforms") if government is not None else None
        if block is not None and any(True for _ in block.words()):
            return True
        return any(
            reformed(include.value.strip('"'), seen | {name})
            for include in root.find("include")
            if isinstance(include.value, str)
        )

    return frozenset(name for name in roots if reformed(name, frozenset()))


def effective_governments(
    templates: dict[str, str], overrides: dict[str, tuple[tuple[str, str], ...]]
) -> dict[str, tuple[tuple[str, str], ...]]:
    """Resolve template identity fields before applying calibrated country overrides.

    ``template_governments`` deliberately returns only the fields a country must
    write. Historical institutional choices also need the inherited type.
    """
    roots = {name: parse(text) for name, text in templates.items()}

    def fields(name: str, seen: frozenset[str]) -> dict[str, str]:
        if name in seen:
            message = f"Cyclic government template {name}"
            raise NativesError(message)
        root = roots.get(name)
        if root is None:
            return {}
        found: dict[str, str] = {}
        for include in root.find("include"):
            if isinstance(include.value, str):
                found.update(fields(include.value.strip('"'), seen | {name}))
        government = root.block("government")
        for key in GOVERNMENT_FIELDS:
            own = government.first(key) if government is not None else None
            if own is not None and isinstance(own.value, str):
                found[key] = own.value
        return found

    result: dict[str, tuple[tuple[str, str], ...]] = {}
    for name, written in overrides.items():
        full = {**fields(name, frozenset()), **dict(written)}
        if not full.get("type"):
            message = f"No effective government type in template {name}"
            raise NativesError(message)
        result[name] = tuple(sorted(full.items()))
    return result


@dataclass(frozen=True, slots=True, eq=False)
class _PopulationTerrain:
    attributes: Mapping[str, Mapping[str, str]]
    index: dict[str, int]
    rows: NDArray[np.int64]
    coastal: set[str]
    owned: set[str]
    families: dict[str, str]

    def profile(self, rows_of: list[tuple[str, int]]) -> tuple[int, ...]:
        keys = [key for key, _ in rows_of]
        return homeland(
            [self.attributes.get(key, {}).get("climate", "") for key in keys],
            [self.attributes.get(key, {}).get("vegetation", "") for key in keys],
            [self.attributes.get(key, {}).get("topography", "") for key in keys],
            [int(self.rows[self.index[key]]) for key in keys],
            [key in self.coastal for key in keys],
            [key in self.owned for key in keys],
            [amount for _, amount in rows_of],
            [self.families.get(key, "") for key in keys],
        )


def _ownership(
    countries: Mapping[str, tuple[str, list[str], list[str]]],
) -> set[str]:
    return {
        location
        for kind, locations, _ in countries.values()
        if kind == "land"
        for location in locations
    }


def _culture_includes(
    countries: Mapping[str, tuple[str, list[str], list[str]]],
    tag_cultures: Mapping[str, str],
) -> dict[tuple[str, str], str]:
    includes: dict[tuple[str, str], list[str]] = {}
    for tag, (kind, _, names) in countries.items():
        culture = tag_cultures.get(tag, "")
        chosen = [name for name in names if not name.startswith("expl_")]
        if culture and chosen:
            includes.setdefault((culture, kind), []).append(chosen[0])
    return {key: _most_common(names) for key, names in includes.items()}


def _identity_profiles(  # noqa: PLR0913 - population, geography and setup are separate inputs.
    keys: list[str],
    pops: dict[str, list[tuple[str, int, str, str]]],
    terrain: _PopulationTerrain,
    includes: Mapping[tuple[str, str], str],
    setups: Mapping[tuple[str, str], str],
    *,
    legacy: bool = False,
) -> tuple[dict[str, Culture], dict[str, tuple[tuple[int, ...], int]]]:
    culture_rows, religion_rows = _pop_rows(pops, keys)
    faiths: dict[str, Counter[str]] = {}
    if legacy:
        # Older worlds counted each location once per cohort of its culture.
        for culture, rows_of in culture_rows.items():
            votes = faiths.setdefault(culture, Counter())
            for key, _ in rows_of:
                for _, amount, name, religion in pops[key]:
                    if name == culture:
                        votes[religion] += amount
    else:
        for key in keys:
            for _, amount, culture, religion in pops.get(key, []):
                faiths.setdefault(culture, Counter())[religion] += amount
    cultures = {
        culture: Culture(
            religion=min(faiths[culture], key=lambda r: (-faiths[culture][r], r)),
            homeland=terrain.profile(rows_of),
            population=sum(amount for _, amount in rows_of),
            state_include=includes.get((culture, "land"), ""),
            tribe_include=includes.get((culture, "pop"), ""),
            city_setup=setups.get((culture, CITY), ""),
            town_setup=setups.get((culture, TOWN), ""),
            family=majority(
                [terrain.families.get(key, "") for key, _ in rows_of],
                [amount for _, amount in rows_of],
            ),
        )
        for culture, rows_of in sorted(culture_rows.items())
    }
    religions = {
        religion: (terrain.profile(rows_of), sum(amount for _, amount in rows_of))
        for religion, rows_of in sorted(religion_rows.items())
    }
    return cultures, religions


def _population_density(
    keys: Collection[str],
    pops: Mapping[str, list[tuple[str, int, str, str]]],
    terrain: _PopulationTerrain,
    pixels: NDArray[np.int64],
) -> dict[str, int]:
    counts: dict[str, list[int]] = {}
    for key in keys:
        size = sum(row[1] for row in pops.get(key, []))
        climate = terrain.attributes.get(key, {}).get("climate", "")
        entry = counts.setdefault(climate, [0, 0])
        entry[0] += size
        entry[1] += int(pixels[terrain.index[key]])
    return {climate: size * PERMILLE // max(1, area) for climate, (size, area) in counts.items()}


def regional_populations(
    game_dir: GameSource,
    game_map: Eu5Map,
    vanilla: VanillaLocations,
    attributes: dict[str, dict[str, str]],
    selected: Collection[str],
) -> dict[str, RegionalPopulation]:
    """Read the start-date files together, then build the profiles of the chosen continents."""
    if vanilla.pixels is None:
        message = "Continent population calibration requires measured vanilla locations"
        raise NativesError(message)
    overlay = from_game(game_dir)
    keys_by_region: dict[str, list[str]] = {name: [] for name in sorted(selected)}
    for key, continent, kind in zip(
        game_map.keys, game_map.continents, game_map.classes, strict=True
    ):
        if kind is CellClass.LAND and continent in keys_by_region:
            keys_by_region[continent].append(key)
    if missing := [name for name, keys in keys_by_region.items() if not keys]:
        message = f"No vanilla land locations in {', '.join(missing)}"
        raise NativesError(message)
    pops = _pops(_text(overlay, f"{SETUP}/06_pops.txt"))
    setup = _text(overlay, f"{SETUP}/10_countries.txt")
    countries = _countries(setup, complete_ownership=True)
    landed = parse(setup).block("countries", "countries")
    if landed is None:
        message = "Missing the 1337 country records"
        raise NativesError(message)
    country_blocks = {
        entry.key: entry.value
        for entry in landed.entries
        if entry.key and isinstance(entry.value, Block)
    }
    levels = template_levels(_templates(overlay))
    tag_cultures, _ = _definitions(overlay)
    towns = parse(_text(overlay, f"{SETUP}/07_cities_and_buildings.txt")).block("locations")
    place_names = _location_names(overlay)
    coastal = coastal_locations(game_map, vanilla.pairs)
    terrain = _PopulationTerrain(
        attributes,
        {key: index for index, key in enumerate(game_map.keys)},
        latitude_tenths(vanilla.points[:, 0]),
        {key for key, near in zip(game_map.keys, coastal, strict=True) if near},
        _ownership(countries),
        {},
    )
    profiles: dict[str, RegionalPopulation] = {}
    for continent, keys in keys_by_region.items():
        members = set(keys)
        local = {key: [row for row in pops[key] if row[1] > 0] for key in keys if key in pops}
        countries_here = {
            tag: row for tag, row in countries.items() if members.intersection(row[1])
        }
        cultures, religions = _identity_profiles(
            keys,
            local,
            terrain,
            _culture_includes(countries_here, tag_cultures),
            _town_setups_at(towns, local),
        )
        if not cultures or "" in cultures or "" in religions:
            message = f"Incomplete 1337 culture or religion populations in {continent}"
            raise NativesError(message)
        technology, floor = regional_state_baseline(
            members, local, countries_here, country_blocks, levels
        )
        profiles[continent] = RegionalPopulation(
            land_locations=len(keys),
            owned_locations=len(members & terrain.owned),
            population=sum(culture.population for culture in cultures.values()),
            density=_population_density(keys, local, terrain, vanilla.pixels),
            cultures=cultures,
            religions=religions,
            places=tuple(
                (place_names[key], _main_culture(local[key]))
                for key in keys
                if key in place_names and local.get(key)
            ),
            languages={},
            state_levels=technology,
            state_floor=floor,
            template_levels=levels,
        )
    languages = _languages(overlay, {name for p in profiles.values() for name in p.cultures})
    return {
        name: replace(profile, languages={key: languages[key] for key in profile.cultures})
        for name, profile in profiles.items()
    }


def regional_state_baseline(
    members: set[str],
    pops: dict[str, list[tuple[str, int, str, str]]],
    countries: dict[str, tuple[str, list[str], list[str]]],
    blocks: dict[str, Block],
    levels: dict[str, int],
) -> tuple[tuple[int, ...], StateFloor | None]:
    """Use the land and technology of states with seats within this region."""
    technology: list[int] = []
    people: list[tuple[int, int]] = []
    for tag, (kind, locations, _) in countries.items():
        if kind != "land":
            continue
        block = blocks[tag]
        seat = block.first("capital")
        if seat is None or not isinstance(seat.value, str) or seat.value not in members:
            continue
        level = starting_technology(block, levels)
        if level is not None:
            technology.append(level)
        cohorts = [row for key in set(locations) & members for row in pops.get(key, ())]
        total = sum(row[1] for row in cohorts)
        farming = sum(amount for pop, amount, _, _ in cohorts if pop == "peasants")
        if farming > 0:
            people.append((total, farming))
    floor = (
        StateFloor(
            peasants=min(farming for _, farming in people),
            share=max(1, min(farming * PERMILLE // total for total, farming in people)),
        )
        if people
        else None
    )
    return tuple(sorted(technology)), floor


def vanilla_natives(
    game_dir: GameSource,
    game_map: Eu5Map,
    geometry: VanillaGeometry,
    attributes: dict[str, dict[str, str]],
    hierarchy: dict[str, Location],
) -> VanillaNatives:
    """Calibrate density, totals and homelands on the vanilla/scenario Americas."""
    overlay = from_game(game_dir)
    index = {key: number for number, key in enumerate(game_map.keys)}
    american = [
        key
        for key, location in hierarchy.items()
        if location.continent == NEW_WORLD
        and key in index
        and game_map.classes[index[key]] is CellClass.LAND
    ]
    if not american:
        message = "No vanilla American land locations"
        raise NativesError(message)
    regional = _regional_families(overlay, hierarchy)
    pixels = np.bincount(game_map.labels.ravel(), minlength=len(game_map.keys))
    pops = _pops(_text(overlay, f"{SETUP}/06_pops.txt"))
    setup_text = _text(overlay, f"{SETUP}/10_countries.txt")
    countries = _countries(setup_text)
    tag_cultures, words = _definitions(overlay)
    owned = _ownership(countries)
    terrain = _PopulationTerrain(
        attributes,
        index,
        latitude_tenths(geometry.rows),
        _vanilla_coastal(game_map, american, index),
        owned,
        {key: regional.of(hierarchy[key].region, hierarchy[key].area) for key in american},
    )
    density = _population_density(
        [key for key in american if key not in owned], pops, terrain, pixels
    )
    total = sum(row[1] for key in american for row in pops.get(key, []))
    cultures, religions = _identity_profiles(
        american,
        pops,
        terrain,
        _culture_includes(countries, tag_cultures),
        _town_setups(_text(overlay, f"{SETUP}/07_cities_and_buildings.txt"), pops),
        legacy=True,
    )
    template_texts = _templates(overlay)
    templates = frozenset(template_texts)
    levels = template_levels(template_texts)
    state_levels_of = vanilla_state_levels(setup_text, levels, set(american))
    country_text = _text(overlay, COUNTRY_NAMES)
    if overlay.layers:
        country_loc_dir = "game/main_menu/localization/english"
        extras = [
            overlay.read_layer_aware(path, f"{country_loc_dir}/{name}")
            for name, path in overlay.files_in(country_loc_dir, "*country_names*.yml").items()
            if f"{country_loc_dir}/{name}" != COUNTRY_NAMES
        ]
        if extras:
            country_text = "\n".join([country_text, *extras])
    names = set(TAG_WORD.findall(country_text))
    country_words = {
        name for key, name in COUNTRY_NAME.findall(country_text) if not key.endswith("_ADJ")
    }
    reserved = frozenset(words | names | set(countries) | OPERATORS) | _scenario_setup_tags(overlay)
    place_names = _location_names(overlay)
    places = tuple(
        (place_names[key], _main_culture(pops[key]))
        for key in american
        if key in place_names and pops.get(key)
    )
    governments = template_governments(template_texts, setup_text)
    # The window lists the values the game shows in the game's order without reading it.
    value_texts = _texts(overlay, SOCIETAL_VALUE_DIR)
    _ = check_shown(value_texts)
    advance_texts = _texts(overlay, ADVANCE_DIR)
    law_book = read_book(
        law_texts=_texts(overlay, LAW_DIR),
        advance_texts=advance_texts,
        templates=template_texts,
        setup_text=setup_text,
        value_texts=value_texts,
    )
    return VanillaNatives(
        density=density,
        population_per_location=total // len(american),
        cultures=cultures,
        religions=religions,
        templates=templates,
        reserved_tags=reserved,
        holy_sites=_holy_sites(overlay),
        places=places,
        languages=_languages(overlay, set(cultures)),
        reserved_names=frozenset(
            name_key(name) for name in (*place_names.values(), *country_words)
        ),
        governments=governments,
        history_governments=effective_governments(template_texts, governments),
        reformed=reformed_templates(template_texts),
        colors=vanilla_colors(overlay),
        levels=levels,
        overlord_level=overlord_level(
            setup_text, _text(overlay, f"{SETUP}/12_diplomacy.txt"), levels
        ),
        families=regional,
        state_levels=state_levels_of,
        empire=_empire_calibration(
            overlay,
            setup_text=setup_text,
            levels=levels,
            state_levels=state_levels_of,
            american=american,
            pops=pops,
            tag_cultures=tag_cultures,
        ),
        archetypes=_archetype_calibration(
            overlay,
            setup_text=setup_text,
            american=american,
            levels=levels,
            templates=template_texts,
            pops=pops,
        ),
        state_floor=state_population_floor(set(american), pops, countries),
        history_positions=position_ranges(
            template_texts,
            american_includes(setup_text, set(american)),
            value_texts,
        ),
        law_book=law_book,
        establishment=read_establishment(
            privilege_texts=_texts(overlay, PRIVILEGE_DIR),
            reform_texts=_texts(overlay, REFORM_DIR),
            government_texts=_texts(overlay, GOVERNMENT_TYPE_DIR),
            heir_texts=_texts(overlay, HEIR_DIR),
            religion_texts=_texts(overlay, RELIGION_DIR),
            culture_texts=_texts(overlay, CULTURE_DIR),
            law_book=law_book,
            setup_text=setup_text,
        ),
        buildings=read_buildings(
            building_texts=_texts(overlay, BUILDING_DIR),
            advance_texts=advance_texts,
            town_setup_texts=_texts(overlay, TOWN_SETUP_DIR),
            setup_text=_text(overlay, f"{SETUP}/07_cities_and_buildings.txt"),
        ),
    )


def _texts(game_dir: GameSource, directory: str) -> list[str]:
    return list(from_game(game_dir).dir_texts(directory).values())


def state_population_floor(
    american: set[str],
    pops: dict[str, list[tuple[str, int, str, str]]],
    countries: dict[str, tuple[str, list[str], list[str]]],
) -> StateFloor:
    """The least peasant population and share of landed American agrarian countries.

    This is an input eligibility baseline, not an estimate of engine income. Pop-only
    countries and countries outside America never lower the required farming support;
    populated tribal states without peasants do not block calibration provided at least
    one agrarian landed state exists (matching ``regional_state_baseline``).
    """
    totals = [
        (
            sum(amount for key in members for _, amount, _, _ in pops.get(key, [])),
            sum(
                amount
                for key in members
                for kind, amount, _, _ in pops.get(key, [])
                if kind == "peasants"
            ),
        )
        for kind, members, _ in countries.values()
        if kind == "land" and members and set(members) <= american
    ]
    agrarian = [(population, peasants) for population, peasants in totals if peasants > 0]
    if not agrarian or any(population <= 0 for population, _ in totals):
        message = "Vanilla American landed countries lack a positive agrarian baseline"
        raise NativesError(message)
    return StateFloor(
        peasants=min(peasants for _, peasants in agrarian),
        share=max(1, min(peasants * PERMILLE // population for population, peasants in agrarian)),
    )


def _pop_rows(
    pops: dict[str, list[tuple[str, int, str, str]]], keys: list[str]
) -> tuple[dict[str, list[tuple[str, int]]], dict[str, list[tuple[str, int]]]]:
    """(location, size) of the pops of each culture and of each religion."""
    by_culture: dict[str, list[tuple[str, int]]] = {}
    by_religion: dict[str, list[tuple[str, int]]] = {}
    for key in keys:
        for _, amount, culture, religion in pops.get(key, []):
            by_culture.setdefault(culture, []).append((key, amount))
            by_religion.setdefault(religion, []).append((key, amount))
    return by_culture, by_religion


def _empire_calibration(  # noqa: PLR0913 - the calibration reads the setup, templates and pops.
    game_dir: GameSource,
    *,
    setup_text: str,
    levels: dict[str, int],
    state_levels: tuple[int, ...],
    american: list[str],
    pops: dict[str, list[tuple[str, int, str, str]]],
    tag_cultures: dict[str, str],
) -> EmpireCalibration:
    """Level, rank, road bound and opinions of a great empire from the vanilla files."""
    overlay = from_game(game_dir)
    biases = _texts(overlay, BIAS_DIR)
    # The historical and treaty opinions copy vanilla values; a patch that changes them stops here.
    opinions.check(biases)
    return empire_calibration(
        levels=levels,
        state_levels=state_levels,
        setup_text=setup_text,
        rank_texts=_texts(overlay, RANK_DIR),
        roads_text=_text(overlay, ROADS_FILE),
        bias_texts=biases,
        american=american,
        pops=pops,
        cultures=tag_cultures,
    )


def _archetype_calibration(  # noqa: PLR0913 - the calibration reads the setup, templates and pops.
    game_dir: GameSource,
    *,
    setup_text: str,
    american: list[str],
    levels: dict[str, int],
    templates: dict[str, str],
    pops: dict[str, list[tuple[str, int, str, str]]],
) -> ArchetypeCalibration:
    """Governments, confederation, positions and precedents of the four societies (R7d)."""
    overlay = from_game(game_dir)
    return archetype_calibration(
        setup_text=setup_text,
        diplomacy_text=_text(overlay, DIPLOMACY_FILE),
        rivals_text=_text(overlay, RIVALS_FILE),
        io_text=_text(overlay, ORGANIZATIONS_FILE),
        american=american,
        governments=template_governments(templates, setup_text),
        levels=levels,
        templates=templates,
        government_texts=_texts(overlay, GOVERNMENT_TYPE_DIR),
        law_texts=_texts(overlay, LAW_DIR),
        heir_texts=_texts(overlay, "game/in_game/common/heir_selections"),
        parliament_texts=_texts(overlay, "game/in_game/common/parliament_types"),
        value_texts=_texts(overlay, SOCIETAL_VALUE_DIR),
        io_type_texts=_texts(overlay, ORGANIZATION_TYPE_DIR),
        pops=pops,
        year=str(overlay.start_year),
    )


def _regional_families(game_dir: GameSource, hierarchy: dict[str, Location]) -> Families:
    """Families of the vanilla American regions and areas the scripted triggers list."""
    american = [location for location in hierarchy.values() if location.continent == NEW_WORLD]
    return families(
        _text(game_dir, TRIGGER_FILE),
        {location.region for location in american},
        {location.area for location in american},
    )


def _rgb(kind: str, body: str) -> tuple[int, int, int] | None:
    """8-bit RGB of an ``rgb``, ``hsv360`` or ``hsv`` colour body, None if malformed."""
    try:
        values = [float(word) for word in body.split()]
    except ValueError:
        return None
    if len(values) != COLOR_CHANNELS:
        return None
    if kind == "rgb":
        return (int(values[0]), int(values[1]), int(values[2]))
    if kind == "hsv360":
        return hsv_rgb(int(values[0]) % 360, round(values[1] * 10), round(values[2] * 10))
    return hsv_rgb(
        int(values[0] * 360) % 360, round(values[1] * PERMILLE), round(values[2] * PERMILLE)
    )


def template_levels(templates: dict[str, str]) -> dict[str, int]:
    """Starting technology level of each template that sets one, itself or through includes."""
    roots = {name: parse(text) for name, text in templates.items()}

    def level(name: str, seen: frozenset[str]) -> int | None:
        root = roots.get(name)
        if root is None or name in seen:
            return None
        own = root.first("starting_technology_level")
        if own is not None and isinstance(own.value, str) and own.value.isdigit():
            return int(own.value)
        known = [
            found
            for include in root.find("include")
            if isinstance(include.value, str)
            if (found := level(include.value.strip('"'), seen | {name})) is not None
        ]
        return max(known) if known else None

    return {name: found for name in roots if (found := level(name, frozenset())) is not None}


def overlord_level(setup_text: str, diplomacy_text: str, levels: dict[str, int]) -> int:
    """The lowest technology level among the vanilla vassal lords whose template has one."""
    lords = set(VASSAL_LORD.findall(diplomacy_text))
    holder = parse(setup_text).block("countries", "countries")
    found: list[int] = []
    for entry in holder.entries if holder is not None else []:
        if entry.key in lords and isinstance(entry.value, Block):
            known = [
                levels[name]
                for include in entry.value.find("include")
                if isinstance(include.value, str)
                if (name := include.value.strip('"')) in levels
            ]
            found += [max(known)] if known else []
    if not found:
        message = "No vanilla vassal lord has a template with a starting technology level"
        raise NativesError(message)
    return min(found)


def _named_colors(game_dir: GameSource) -> dict[str, tuple[int, int, int]]:
    overlay = from_game(game_dir)
    texts = (
        list(overlay.dir_texts("game/main_menu/common/named_colors").values())
        if overlay.layers
        else [_text(overlay, NAMED_COLORS)]
    )
    named: dict[str, tuple[int, int, int]] = {}
    for text in texts:
        for match in COLOR_DEFINITION.finditer(text):
            color = _rgb(match.group(2), match.group(3))
            if color is not None:
                named[match.group(1)] = color
    return named


def _match_color(
    match: re.Match[str], named: Mapping[str, tuple[int, int, int]]
) -> tuple[int, int, int] | None:
    return _rgb(match.group(1), match.group(2)) if match.group(1) else named.get(match.group(3))


def vanilla_colors(game_dir: GameSource) -> frozenset[tuple[int, int, int]]:
    """Map colours of every vanilla country definition, named ones resolved.

    EU5 logs two countries with the same colour [V-GAME 1.4.2, C95], so generated colours
    avoid these. HSV colours are converted with this module's rounding, which can differ
    from the engine's by one unit; a clash is logged only for an exact match.
    """
    overlay = from_game(game_dir)
    named = _named_colors(overlay)
    colors: set[tuple[int, int, int]] = set()
    for text in _texts(overlay, COUNTRY_DIR):
        for match in COUNTRY_COLOR.finditer(text):
            color = _match_color(match, named)
            if color is not None:
                colors.add(color)
    return frozenset(colors)


def _block_color(
    text: str, block: Block, named: Mapping[str, tuple[int, int, int]]
) -> tuple[int, int, int] | None:
    for index, item in enumerate(block.entries):
        if item.key != "color" or not isinstance(item.value, str):
            continue
        if item.value in {"rgb", "hsv360", "hsv"} and index + 1 < len(block.entries):
            body = block.entries[index + 1].value
            if isinstance(body, Block):
                return _rgb(item.value, text[body.open + 1 : body.close])
        return named.get(item.value)
    return None


def vanilla_country_definitions(game_dir: GameSource) -> dict[str, VanillaCountryDefinition]:
    """Tag -> resolved colour, primary culture and religion from ``COUNTRY_DIR/*.txt``."""
    overlay = from_game(game_dir)
    named = _named_colors(overlay)
    found: dict[str, VanillaCountryDefinition] = {}
    for text in _texts(overlay, COUNTRY_DIR):
        for entry in parse(text).entries:
            if not entry.key or not isinstance(entry.value, Block):
                continue
            tag = entry.key.removeprefix("REPLACE:")
            color = _block_color(text, entry.value, named)
            culture = entry.value.first("culture_definition")
            religion = entry.value.first("religion_definition")
            found[tag] = VanillaCountryDefinition(
                color=color,
                culture=str(culture.value) if culture and isinstance(culture.value, str) else "",
                religion=str(religion.value)
                if religion and isinstance(religion.value, str)
                else "",
            )
    return found


def _main_culture(rows: list[tuple[str, int, str, str]]) -> str:
    sizes = Counter[str]()
    for _, amount, culture, _ in rows:
        sizes[culture] += amount
    return min(sizes, key=lambda culture: (-sizes[culture], culture))


def _location_names(game_dir: GameSource) -> dict[str, str]:
    """English display names of every location (all ``location_names`` files)."""
    overlay = from_game(game_dir)
    names: dict[str, str] = {}
    for text in overlay.dir_texts(LOCATION_NAMES, "*.yml").values():
        names.update(NAME_LINE.findall(text))
    return names


def _languages(game_dir: GameSource, cultures: set[str]) -> dict[str, tuple[str, str]]:
    """Language and language family of the given cultures ("" where unknown)."""
    overlay = from_game(game_dir)
    language: dict[str, str] = {}
    for text in _texts(overlay, CULTURE_DIR):
        for entry in parse(text).entries:
            if entry.key in cultures and isinstance(entry.value, Block):
                value = entry.value.first("language")
                if value is not None and isinstance(value.value, str):
                    language[entry.key] = value.value
    family: dict[str, str] = {}
    wanted = set(language.values())
    for text in _texts(overlay, LANGUAGE_DIR):
        for entry in parse(text).entries:
            if entry.key in wanted and isinstance(entry.value, Block):
                value = entry.value.first("family")
                if value is not None and isinstance(value.value, str):
                    family[entry.key] = value.value
    return {
        culture: (language.get(culture, ""), family.get(language.get(culture, ""), ""))
        for culture in sorted(cultures)
    }


def _vanilla_coastal(game_map: Eu5Map, keys: list[str], index: dict[str, int]) -> set[str]:
    sea = np.array([kind is CellClass.SEA for kind in game_map.classes], dtype=bool)
    wanted = np.zeros(len(game_map.keys), dtype=bool)
    wanted[[index[key] for key in keys]] = True
    labels = game_map.labels
    found = np.zeros(len(game_map.keys), dtype=bool)
    for first, second in ((labels[:, :-1], labels[:, 1:]), (labels[:-1], labels[1:])):
        touch = sea[first] & wanted[second]
        found[second[touch]] = True
        touch = sea[second] & wanted[first]
        found[first[touch]] = True
    return {key for key in keys if found[index[key]]}


def _town_setups(
    text: str, pops: dict[str, list[tuple[str, int, str, str]]]
) -> dict[tuple[str, str], str]:
    return _town_setups_at(parse(text).block("locations"), pops)


def _town_setups_at(
    holder: Block | None, pops: dict[str, list[tuple[str, int, str, str]]]
) -> dict[tuple[str, str], str]:
    found: dict[tuple[str, str], list[str]] = {}
    if holder is None:
        return {}
    for entry in holder.entries:
        if entry.key not in pops or not isinstance(entry.value, Block) or not pops[entry.key]:
            continue
        fields = {e.key: e.value for e in entry.value.entries if isinstance(e.value, str)}
        rank, setup = fields.get("rank", ""), fields.get("town_setup", "")
        if rank and setup:
            main = max(pops[entry.key], key=lambda row: (row[1], row[2]))[2]
            found.setdefault((main, rank), []).append(setup)
    return {key: _most_common(values) for key, values in found.items()}


@dataclass(frozen=True, slots=True, eq=False)
class _Cells:
    """Generated land cells in societies order, with their template fields."""

    cells: list[int]
    climate: list[str]
    vegetation: list[str]
    topography: list[str]
    latitude: list[int]
    coastal: list[bool]
    seas: list[list[int]]
    family: list[str] = field(default_factory=list)


def settlement_exponent(continent: str) -> int:
    """The power, permille, of its planned area relative to its class by which the people of a
    location of a generated ``continent`` grow (``SETTLEMENT_EXPONENT``)."""
    return SETTLEMENT_EXPONENT.get(continent, SETTLEMENT_EXPONENT[NEW_WORLD])


def settled_land(
    planned: NDArray[np.int64], classes: Sequence[tuple[str, str]], exponent: int
) -> NDArray[np.int64]:
    """The pixels the people of every cell are counted on (epoch 64, ``epoch.SETTLED_PEOPLE``): its
    class's median planned area (``classes``: climate and topography of every cell, as many as
    ``planned``; a class of fewer than ``SETTLEMENT_CLASS`` cells has the median of its climate, or
    of all) times its own planned area over that median to the power ``exponent`` (permille). At 0
    every cell of a class holds the people of the median one, at 1000 the people follow the
    planned area. Integers."""
    ids = {key: number for number, key in enumerate(dict.fromkeys(classes))}
    by_class = np.array([ids[key] for key in classes], dtype=np.int64)
    climates = {name: number for number, name in enumerate(dict.fromkeys(c for c, _ in classes))}
    by_climate = np.array([climates[c] for c, _ in classes], dtype=np.int64)
    everything = np.sort(planned)[len(planned) // 2] if len(planned) else 0
    median_of_class = np.zeros(len(ids), dtype=np.int64)
    for key, number in ids.items():
        members = planned[by_class == number]
        if len(members) < SETTLEMENT_CLASS:
            members = planned[by_climate == climates[key[0]]]
        if len(members) < SETTLEMENT_CLASS:
            median_of_class[number] = everything
        else:
            median_of_class[number] = np.sort(members)[len(members) // 2]
    reference = np.maximum(1, median_of_class[by_class])
    octaves = octaves_64ths(np.maximum(1, planned), reference)
    return reference * spacing_permille(np.floor_divide(octaves * exponent, PERMILLE)) // PERMILLE


def land_graph(  # noqa: PLR0913 - the world, its biomes and rivers, the calibration, the slice.
    world: NewWorld,
    biomes: CellBiomes,
    river_pixels: NDArray[np.int64],
    vanilla: VanillaNatives | RegionalPopulation,
    *,
    selection: Collection[int] | None = None,
    continent: str = NEW_WORLD,
) -> tuple[LandGraph, _Cells]:
    """Capacity, farming potential, travel cost and contacts of generated land. From epoch 64 a
    location's people are counted on the area the planner gave it (``settled_land``, with the
    exponent of the vanilla ``continent`` it stands for), not on the pixels it grew to."""
    land = [
        i
        for i, kind in enumerate(world.classes)
        if kind is CellClass.LAND and (selection is None or i in selection)
    ]
    position = np.full(len(world.classes), -1, dtype=np.int64)
    position[land] = np.arange(len(land))
    water = np.array([kind in {CellClass.SEA, CellClass.LAKE} for kind in world.classes])
    sea = np.array([kind is CellClass.SEA for kind in world.classes])
    pairs = np.array(world.edges, dtype=np.int64).reshape(-1, 2)
    both = (position[pairs[:, 0]] >= 0) & (position[pairs[:, 1]] >= 0)
    edges = position[pairs[both]]
    shores: dict[int, list[int]] = {}
    for first, second in pairs.tolist():
        for wet, dry in ((first, second), (second, first)):
            if water[wet] and position[dry] >= 0:
                shores.setdefault(wet, []).append(int(position[dry]))
    links = sorted(
        {
            (a, b)
            for members in shores.values()
            for i, a in enumerate(sorted(set(members)))
            for b in sorted(set(members))[i + 1 :]
        }
    )
    is_coastal = np.zeros(len(land), dtype=bool)
    seas: list[list[int]] = [[] for _ in land]
    for wet, members in sorted(shores.items()):
        if sea[wet]:
            is_coastal[members] = True
            for member in sorted(set(members)):
                seas[member].append(wet)
    climate = [biomes.climate[cell] for cell in land]
    vegetation = [biomes.vegetation[cell] for cell in land]
    topography = [biomes.topography[cell] for cell in land]
    river = river_pixels[land] > 0
    latitudes = latitude_tenths(world.centroids[land, 0].astype(np.int64)).tolist()
    low, high = FARMING_LATITUDES
    capacity: list[int] = []
    potential: list[int] = []
    cost: list[int] = []
    counted = (
        world.pixels[land]
        if world.planned is None
        else settled_land(
            world.planned[land],
            list(zip(climate, topography, strict=True)),
            settlement_exponent(continent),
        )
    )
    for n in range(len(land)):
        highland = climate[n] in HIGHLAND_CLIMATES
        farm_topography = HIGHLAND_FARMING.get(topography[n]) if highland else None
        farm = (
            CLIMATE_FARMING.get(climate[n], 0)
            * VEGETATION_FARMING.get(vegetation[n], 700)
            // PERMILLE
            * (farm_topography or TOPOGRAPHY_FARMING.get(topography[n], 700))
            // PERMILLE
        )
        if river[n]:
            farm += (PERMILLE - farm) * RIVER_FARMING // PERMILLE
        if is_coastal[n]:
            farm += (PERMILLE - farm) * COAST_FARMING // PERMILLE
        season = min(high - low, max(0, high - abs(latitudes[n])))
        potential.append(farm * season // (high - low))
        dense = (
            PERMILLE
            if highland and farm_topography
            else TOPOGRAPHY_DENSITY.get(topography[n], PERMILLE)
        )
        wet = WATER_DENSITY if river[n] or is_coastal[n] else PERMILLE
        capacity.append(
            int(counted[n]) * vanilla.density.get(climate[n], 0) // PERMILLE
            * dense // PERMILLE * wet // PERMILLE
        )  # fmt: skip
        cost.append(land_travel_cost(topography[n], vegetation[n]))
    graph = LandGraph(
        capacity=np.array(capacity, dtype=np.int64),
        potential=np.array(potential, dtype=np.int64),
        cost=np.array(cost, dtype=np.int64),
        edges=edges.reshape(-1, 2),
        links=np.array(links, dtype=np.int64).reshape(-1, 2),
        coastal=is_coastal,
    )
    cells = _Cells(
        cells=land,
        climate=climate,
        vegetation=vegetation,
        topography=topography,
        latitude=latitudes,
        coastal=is_coastal.tolist(),
        seas=seas,
    )
    return graph, cells


def land_travel_cost(topography: str, vegetation: str) -> int:
    """The common movement cost of entering a generated land location."""
    return TOPOGRAPHY_COST.get(topography, STEP_COST) + VEGETATION_COST.get(vegetation, 0)


def _zone_homelands(
    zones: NDArray[np.int64], cells: _Cells, societies: Societies, state: NDArray[np.bool_]
) -> list[tuple[tuple[int, ...], int]]:
    out: list[tuple[tuple[int, ...], int]] = []
    for zone in range(int(zones.max()) + 1 if zones.size else 0):
        members = np.flatnonzero(zones == zone).tolist()
        weights = [max(1, int(societies.population[n])) for n in members]
        out.append(
            (
                homeland(
                    [cells.climate[n] for n in members],
                    [cells.vegetation[n] for n in members],
                    [cells.topography[n] for n in members],
                    [cells.latitude[n] for n in members],
                    [cells.coastal[n] for n in members],
                    [bool(state[n]) for n in members],
                    weights,
                    [cells.family[n] for n in members],
                ),
                sum(int(societies.population[n]) for n in members),
            )
        )
    return out


@dataclass(frozen=True, slots=True, eq=False)
class RegionalSocieties:
    """Population and polities before regional history, from the common physical map."""

    graph: LandGraph
    cells: _Cells
    societies: Societies
    cultures: list[str]
    religions: list[str]
    pops: dict[str, list[PopCohort]]


def regional_societies(  # noqa: PLR0913 - physical cells, local calibration and player settings.
    world: NewWorld,
    plan: Plan,
    biomes: CellBiomes,
    river_pixels: NDArray[np.int64],
    *,
    continent: str,
    vanilla: RegionalPopulation,
    settings: NativeSettings,
    seed: int,
    reserved: Collection[str] = (),
    routes: Sequence[Route] | None = None,
    dispersed: bool = False,
) -> RegionalSocieties:
    """Use local cultural and religious profiles on a slice of the shared world."""
    if vanilla.state_floor is None:
        message = f"No regional agrarian baseline for {continent}"
        raise NativesError(message)
    selection = {i for i, cell in enumerate(plan.cells) if cell.continent == continent}
    graph, cells = land_graph(
        world, biomes, river_pixels, vanilla, selection=selection, continent=continent
    )
    keys = [plan.cells[cell].key for cell in cells.cells]
    if routes is not None:
        places = set(keys)
        graph = routed_graph(
            graph,
            keys,
            [route for route in routes if route.first in places and route.second in places],
        )
    cells = replace(cells, family=[""] * len(keys))
    held = np.array([key in reserved for key in keys], dtype=bool)
    societies = bootstrap_societies(
        graph,
        settings,
        seed=seed,
        target=vanilla.population_per_location * len(keys),
        state_floor=vanilla.state_floor,
        reserved=held,
        dispersed=dispersed,
    )
    religions, cultures, _ = _identities(societies, cells, vanilla, seed, settled=held)
    return RegionalSocieties(
        graph,
        cells,
        societies,
        cultures,
        religions,
        _pop_cohorts(societies, keys, religions, cultures),
    )


def match_homelands(
    zones: list[tuple[tuple[int, ...], int]],
    candidates: list[tuple[str, tuple[int, ...]]],
    *,
    key: int,
    preferred: list[list[int]] | None = None,
) -> list[str]:
    """Greedy best fit, biggest zone first.

    A zone takes the best unused candidate of its preferred list (or of all, without
    one) unless reusing the best of that list fits better by more than MATCH_SLACK.
    """
    if not candidates:
        return [""] * len(zones)
    vectors = np.array([vector for _, vector in candidates], dtype=np.int64)
    used = np.zeros(len(candidates), dtype=bool)
    everyone = list(range(len(candidates)))
    order = sorted(range(len(zones)), key=lambda z: (-zones[z][1], z))
    chosen = [""] * len(zones)
    for zone in order:
        distance = np.abs(vectors - np.array(zones[zone][0], dtype=np.int64)).sum(axis=1)
        noise = hash_grid(
            key, np.full(len(candidates), zone, dtype=np.int64), np.arange(len(candidates))
        ) % np.uint64(MATCH_NOISE)
        score = (distance + noise.astype(np.int64)).tolist()
        own = preferred[zone] if preferred is not None and preferred[zone] else everyone
        best = min(own, key=lambda c: (score[c], c))
        free = [c for c in own if not used[c]]
        pick = best
        if free:
            fresh = min(free, key=lambda c: (score[c], c))
            if score[fresh] <= score[best] + MATCH_SLACK:
                pick = fresh
        used[pick] = True
        chosen[zone] = candidates[pick][0]
    return chosen


def _scenario_setup_tags(overlay: Overlay) -> frozenset[str]:
    """Every tag-like word of the start setup of a scenario, none without a scenario mod.

    A mod's setup may name a country that no country file defines (1444 lists ``COH`` among the
    members of the Holy Roman Empire); a generated country given that tag would join what the
    mod meant for the other.
    """
    if not overlay.layers:
        return frozenset()
    return frozenset(
        word
        for name, path in overlay.files_in(SETUP, "*.txt").items()
        for word in TAG_WORD.findall(overlay.read_layer_aware(path, f"{SETUP}/{name}"))
    )


def new_tags(count: int, reserved: frozenset[str], seed: int, keys: KeySpace) -> list[str]:
    """Fresh three-letter tags whose name and adjective keys have free hashes."""
    rng = SplitMix64(derive_seed(seed, "natives", "tags"))
    taken = set(reserved)
    tags: list[str] = []
    while len(tags) < count:
        tag = "".join(LETTERS[rng.below(len(LETTERS))] for _ in range(3))
        if tag not in taken and keys.claim((tag, f"{tag}_ADJ")):
            taken.add(tag)
            tags.append(tag)
    return tags


def hsv_rgb(hue: int, saturation: int, value: int) -> tuple[int, int, int]:
    """Integer HSV (hue 0-359, saturation and value permille) to 8-bit RGB."""
    chroma = value * saturation // PERMILLE
    sector, rest = divmod(hue, 60)
    middle = chroma * (rest if sector % 2 == 0 else 60 - rest) // 60
    low = value - chroma
    table = (
        (chroma, middle, 0), (middle, chroma, 0), (0, chroma, middle),
        (0, middle, chroma), (middle, 0, chroma), (chroma, 0, middle),
    )  # fmt: skip
    red, green, blue = table[sector % 6]
    return (
        (red + low) * 255 // PERMILLE,
        (green + low) * 255 // PERMILLE,
        (blue + low) * 255 // PERMILLE,
    )


def map_colors(
    neighbours: list[set[int]], seed: int, taken: frozenset[tuple[int, int, int]]
) -> list[tuple[tuple[int, int, int], tuple[int, int, int]]]:
    """Map colours that differ from coloured neighbours and are unused, plus a second colour."""
    rng = SplitMix64(derive_seed(seed, "natives", "colors"))
    used = set(taken)
    out: list[tuple[tuple[int, int, int], tuple[int, int, int]]] = []

    def draw() -> tuple[int, int, int]:
        return hsv_rgb(rng.below(360), 350 + rng.below(450), 400 + rng.below(450))

    for number, near in enumerate(neighbours):
        options = [draw() for _ in range(COLOR_TRIES)]
        nearby = [out[other][0] for other in near if other < number]

        def spread(color: tuple[int, int, int], nearby: list[tuple[int, int, int]] = nearby) -> int:
            if not nearby:
                return 0
            return min(sum(abs(a - b) for a, b in zip(color, t, strict=True)) for t in nearby)

        ranked = sorted(range(COLOR_TRIES), key=lambda i: (-spread(options[i]), i))
        free = [options[i] for i in ranked if options[i] not in used]
        chosen = free[0] if free else draw()
        while chosen in used:
            chosen = draw()
        used.add(chosen)
        second = hsv_rgb(rng.below(360), 300 + rng.below(500), 300 + rng.below(600))
        out.append((chosen, second))
    return out


def _include(
    vanilla: VanillaNatives,
    culture: str,
    *,
    level: int | None,
    coastal: bool,
    empire: bool = False,
) -> str:
    """Template of a state of ``level`` or, without one, of a tribe, with its coast variant."""
    info = vanilla.cultures.get(culture)
    regional = vanilla.regional_templates
    if regional is not None:
        if level is None:
            name = (info.tribe_include if info else "") or regional.tribe
        else:
            candidates = [
                candidate
                for candidate in regional.monarchies
                if vanilla.levels.get(candidate, 0) <= level <= vanilla.levels.get(candidate, 0) + 1
                and (not empire or vanilla.levels.get(candidate, -1) >= vanilla.overlord_level)
            ]
            own = info.state_include if info else ""
            # A template with a reform belongs to the nations that used it: the reform's
            # potential names their culture, and the game removes it from anyone else.
            open_candidates = [name for name in candidates if name not in vanilla.reformed]
            name = own if own in candidates else next(iter(open_candidates), "")
    elif level is None:
        name = (info.tribe_include if info else "") or DEFAULT_TRIBE
    else:
        name = template_for_level(
            info.state_include if info else "",
            level,
            vanilla.levels,
            advanced=ADVANCED_STATE,
            default=DEFAULT_STATE,
        )
    if regional is None and empire and vanilla.levels.get(name, -1) < vanilla.overlord_level:
        # A great empire leads vassals, which a lord without a starting technology cannot (C99).
        name = ADVANCED_STATE
    base = name.removesuffix(NO_COAST)
    if not coastal and base + NO_COAST in vanilla.templates:
        return base + NO_COAST
    if coastal and base in vanilla.templates:
        return base
    return name


def regional_projection_inputs(
    base: VanillaNatives,
    profile: RegionalPopulation,
    continent: str,
) -> VanillaNatives:
    """Use the common EU5 rules with local identities and compatible local templates."""
    if profile.state_floor is None or base.archetypes is None or base.empire is None:
        message = f"Missing historical projection calibration for {continent}"
        raise NativesError(message)
    governments = base.history_governments or base.governments
    landed = Counter(c.state_include for c in profile.cultures.values() if c.state_include)
    tribal = Counter(c.tribe_include for c in profile.cultures.values() if c.tribe_include)
    town = Counter(c.town_setup for c in profile.cultures.values() if c.town_setup)
    city = Counter(c.city_setup for c in profile.cultures.values() if c.city_setup)

    def candidates(counts: Counter[str], government: str) -> tuple[str, ...]:
        return tuple(
            template
            for template in sorted(counts, key=lambda name: (-counts[name], name))
            if dict(governments.get(template, ())).get("type") == government
        )

    monarchies = candidates(landed, "monarchy")
    tribes = [name for name in candidates(tribal, "tribe") if name not in base.reformed]
    if not monarchies or not tribes:
        message = f"No installed local monarchy or tribal template for {continent}"
        raise NativesError(message)
    regional = RegionalTemplates(
        monarchies,
        tribes[0],
        city.most_common(1)[0][0] if city else "south_east_asia_city",
        town.most_common(1)[0][0] if town else "south_east_asia_town",
    )
    levels = sorted(set(profile.state_levels))
    capable = [
        level
        for level in levels
        if any(
            base.overlord_level <= base.levels.get(name, 0) <= level <= base.levels.get(name, 0) + 1
            for name in monarchies
        )
    ]
    if not capable:
        message = f"No local government can represent a great realm in {continent}"
        raise NativesError(message)
    return replace(
        base,
        density=profile.density,
        population_per_location=profile.population_per_location,
        cultures=profile.cultures,
        religions=profile.religions,
        places=profile.places,
        languages=profile.languages,
        families=Families({}, {}),
        state_levels=profile.state_levels,
        state_floor=profile.state_floor,
        empire=replace(base.empire, level=capable[-1], largest=()),
        archetypes=replace(
            base.archetypes,
            republic_include="",
            republic_government=(("type", "republic"),),
        ),
        regional_templates=regional,
    )


def _identities(  # noqa: PLR0913 - identity matching uses the terrain, settlement and profiles.
    societies: Societies,
    cells: _Cells,
    vanilla: VanillaNatives | RegionalPopulation,
    seed: int,
    *,
    with_families: bool = True,
    settled: NDArray[np.bool_] | None = None,
) -> tuple[list[str], list[str], NDArray[np.bool_]]:
    """Religion per religion zone and culture per culture zone; state land mask.

    Without ``with_families`` the regional families weigh nothing, as with a family weight of
    0; the report compares the cultures this chooses with the ones the families choose.
    """
    state = np.zeros(len(cells.cells), dtype=bool) if settled is None else settled.copy()
    for polity in societies.polities:
        if polity.kind == STATE:
            state[list(polity.members)] = True

    def vector(homeland_vector: tuple[int, ...]) -> tuple[int, ...]:
        return homeland_vector if with_families else without_families(homeland_vector)

    def zones_of(zones: NDArray[np.int64]) -> list[tuple[tuple[int, ...], int]]:
        return [
            (vector(homeland_vector), people)
            for homeland_vector, people in _zone_homelands(zones, cells, societies, state)
        ]

    religion_names = sorted(vanilla.religions)
    religions = match_homelands(
        zones_of(societies.religion),
        [(name, vector(vanilla.religions[name][0])) for name in religion_names],
        key=derive_seed(seed, "natives", "religions"),
    )
    culture_zones = zones_of(societies.culture)
    culture_names = sorted(vanilla.cultures)
    zone_religion = [""] * len(culture_zones)
    for node, zone in enumerate(societies.culture.tolist()):
        zone_religion[zone] = religions[int(societies.religion[node])]
    by_religion: dict[str, list[int]] = {}
    for number, name in enumerate(culture_names):
        by_religion.setdefault(vanilla.cultures[name].religion, []).append(number)
    cultures = match_homelands(
        culture_zones,
        [(name, vector(vanilla.cultures[name].homeland)) for name in culture_names],
        key=derive_seed(seed, "natives", "cultures"),
        preferred=[by_religion.get(name, []) for name in zone_religion],
    )
    return religions, cultures, state


def diaspora(  # noqa: PLR0913 - a diaspora needs the zones, identities and vanilla tables.
    societies: Societies,
    keys: list[str],
    *,
    zones: list[tuple[tuple[int, ...], int]],
    state: NDArray[np.bool_],
    religions: list[str],
    cultures: list[str],
    vanilla: VanillaNatives,
    seed: int,
) -> dict[str, list[PopCohort]]:
    """Small pops of the vanilla cultures and religions no zone took, by best homeland fit."""
    inhabited = np.flatnonzero(societies.population > 0).tolist()
    by_zone: dict[int, list[int]] = {}
    for node in inhabited:
        by_zone.setdefault(int(societies.culture[node]), []).append(node)
    if not by_zone:
        return {}
    zone_ids = np.array(sorted(by_zone), dtype=np.int64)
    vectors = np.array([zones[int(zone)][0] for zone in zone_ids], dtype=np.int64)
    used_cultures = {cultures[int(societies.culture[node])] for node in inhabited}
    used_religions = {religions[int(societies.religion[node])] for node in inhabited}

    def place(name: str, homeland_vector: tuple[int, ...]) -> tuple[int, int]:
        """(node, culture zone) best fitting ``homeland_vector``; ties by noise and key."""
        stream = derive_seed(seed, "natives", "diaspora", name)
        noise = hash_grid(stream, zone_ids, np.zeros(zone_ids.size, dtype=np.int64)) % np.uint64(
            MATCH_NOISE
        )
        distance = np.abs(vectors - np.array(homeland_vector, dtype=np.int64)).sum(axis=1)
        zone = int(zone_ids[int(np.argmin(distance + noise.astype(np.int64)))])
        members = by_zone[zone]
        return members[SplitMix64(stream).below(len(members))], zone

    pops: dict[str, list[PopCohort]] = {}

    def add(node: int, culture: str, religion: str) -> None:
        kind = "peasants" if state[node] else "tribesmen"
        pops.setdefault(keys[node], []).append(PopCohort(kind, DIASPORA_MILLI, culture, religion))

    for name in sorted(set(vanilla.cultures) - used_cultures):
        info = vanilla.cultures[name]
        node, _ = place(name, info.homeland)
        add(node, name, info.religion)
        used_religions.add(info.religion)
    for name in sorted(set(vanilla.religions) - used_religions):
        node, _ = place(name, vanilla.religions[name][0])
        add(node, cultures[int(societies.culture[node])], name)
    return pops


def _pop_cohorts(
    societies: Societies, keys: list[str], religions: list[str], cultures: list[str]
) -> dict[str, list[PopCohort]]:
    """Typed cohorts per inhabited location: elites, peasants, tribesmen."""
    pops: dict[str, list[PopCohort]] = {}
    elite = {polity.capital for polity in societies.polities if polity.kind == STATE}
    for node, key in enumerate(keys):
        total = int(societies.population[node])
        if total <= 0:
            continue
        culture = cultures[int(societies.culture[node])]
        religion = religions[int(societies.religion[node])]
        rows: list[tuple[str, int]] = []
        if node in elite:
            rows += [(kind, max(low, total * share // MYRIAD)) for kind, (low, share) in ELITES]
        if node in societies.ranks:
            rows.append(("burghers", max(BURGHERS[0], total * BURGHERS[1] // MYRIAD)))
        rows.append(("peasants", int(societies.peasants[node])))
        rows.append(("tribesmen", total - sum(amount for _, amount in rows)))
        pops[key] = [
            PopCohort(kind, amount, culture, religion) for kind, amount in rows if amount > 0
        ]
    return pops


def pop_lines(pops: Mapping[str, Sequence[PopCohort]]) -> dict[str, list[str]]:
    """Serialize the plan's cohorts once at the script-output boundary, in original order."""
    return {
        key: [
            (
                f"\tdefine_pop = {{\ttype = {pop.kind}\tsize = {_size(pop.amount)}\t"
                f"culture = {pop.culture}\treligion = {pop.religion} }}"
            )
            for pop in rows
        ]
        for key, rows in pops.items()
    }


class PlaceNamer:
    """Place names in a culture's language: one Markov chain per vanilla name corpus."""

    __slots__: tuple[str, ...] = ("_chains", "_corpora", "_seed", "_used", "_vanilla")

    def __init__(self, vanilla: VanillaNatives, seed: int) -> None:
        self._vanilla: VanillaNatives = vanilla
        self._seed: int = seed
        self._used: set[str] = set(vanilla.reserved_names)
        self._chains: dict[str, MarkovNames] = {}
        self._corpora: dict[str, list[str]] = {}
        for name, culture in vanilla.places:
            for key in [*self._keys(culture), "all"]:
                self._corpora.setdefault(key, []).append(name)

    def _keys(self, culture: str) -> list[str]:
        language, family = self._vanilla.languages.get(culture, ("", ""))
        info = self._vanilla.cultures.get(culture)
        religion = info.religion if info is not None else ""
        pairs = (("language", language), ("family", family), ("religion", religion))
        return [f"{kind}:{value}" for kind, value in pairs if value]

    def reserve(self, words: Collection[str]) -> None:
        """Keep already composed location names free of later country-name collisions."""
        self._used.update(name_key(word) for word in words)

    def name(self, culture: str) -> str:
        """A new place name for ``culture``, unique among all names drawn."""
        key = next(
            (key for key in self._keys(culture) if len(self._corpora.get(key, ())) >= MIN_CORPUS),
            "all",
        )
        chain = self._chains.get(key)
        if chain is None:
            chain = MarkovNames(self._corpora.get(key, []), self._seed, key, self._used)
            self._chains[key] = chain
        return chain.next()


def _majority(cultures: list[str]) -> str:
    counts = Counter(cultures)
    return min(counts, key=lambda culture: (-counts[culture], culture)) if counts else ""


def _place_names(
    world: NewWorld,
    plan: Plan,
    cells: _Cells,
    culture_of: list[str],
    namer: PlaceNamer,
) -> dict[str, Name]:
    """Names of land and wasteland locations, provinces, areas and regions in local languages:
    a province, an area or a region after the culture most of its land speaks."""
    culture: dict[int, str] = dict(zip(cells.cells, culture_of, strict=True))
    # The player's lists first: a place with a name of theirs does not draw one of ours.
    dealt = pooled_names(plan)
    namer.reserve(words_to_keep_free(plan))
    names: dict[str, Name] = {
        plan.cells[cell].key: dealt.get(plan.cells[cell].key) or namer.name(culture[cell])
        for cell in cells.cells
    }
    near: dict[int, list[str]] = {}
    for first, second in world.edges:
        for waste, land in ((first, second), (second, first)):
            if world.classes[waste] is CellClass.WASTELAND and land in culture:
                near.setdefault(waste, []).append(culture[land])
    for waste in sorted(near):
        culture[waste] = _majority(near[waste])
        # the planned name's term stays (a highland, a wild or a desert); its word is local
        planned = plan.cells[waste].name
        term = planned.term if isinstance(planned, Phrase) else wording.HIGHLANDS
        key = plan.cells[waste].key
        names[key] = Phrase(term, dealt.get(key) or namer.name(culture[waste]))
    members: dict[str, list[str]] = {}
    regions: dict[str, list[str]] = {}
    for cell, value in sorted(culture.items()):
        members.setdefault(plan.cells[cell].province, []).append(value)
        members.setdefault(plan.cells[cell].area, []).append(value)
        regions.setdefault(plan.cells[cell].region, []).append(value)
    for key in sorted(set(plan.province_names) | set(plan.display_overrides)):
        if members.get(key):
            names[key] = dealt.get(key) or namer.name(_majority(members[key]))
    # Regions last, so the names drawn before them stay as they were.
    for key in sorted(regions.keys() & plan.display_overrides.keys()):
        names[key] = dealt.get(key) or namer.name(_majority(regions[key]))
    # What the player renamed by hand is the last word: a wasteland keeps its term.
    for key, written in plan.customs.edits.names:
        if key in names:
            old = names[key]
            names[key] = (
                Phrase(old.term, written, old.sectors) if isinstance(old, Phrase) else written
            )
    return names


def _neighbours(societies: Societies, edges: NDArray[np.int64]) -> list[set[int]]:
    owner = np.full(len(societies.population), -1, dtype=np.int64)
    for number, polity in enumerate(societies.polities):
        owner[list(polity.members)] = number
    neighbours: list[set[int]] = [set() for _ in societies.polities]
    for first, second in edges.tolist():
        a, b = int(owner[first]), int(owner[second])
        if a >= 0 and b >= 0 and a != b:
            neighbours[a].add(b)
            neighbours[b].add(a)
    return neighbours


def _countries_of(  # noqa: PLR0913 - a country draws on every identity table.
    societies: Societies,
    *,
    cells: _Cells,
    plan: Plan,
    vanilla: VanillaNatives,
    religions: list[str],
    cultures: list[str],
    neighbours: list[set[int]],
    seed: int,
    names: dict[str, Name],
    namer: PlaceNamer,
    loc_keys: KeySpace,
) -> list[Country]:
    keys = [plan.cells[cell].key for cell in cells.cells]
    tags = new_tags(len(societies.polities), vanilla.reserved_tags, seed, loc_keys)
    colors = map_colors(neighbours, seed, vanilla.colors)
    levels = _state_levels(societies, tags, vanilla)
    religion_areas: dict[int, set[str]] = {}
    for node, zone in enumerate(societies.religion.tolist()):
        known = religion_areas.setdefault(zone, set())
        known.add(plan.cells[cells.cells[node]].area)
        known.update(plan.cells[sea].area for sea in cells.seas[node])
    countries: list[Country] = []
    for number, polity in enumerate(societies.polities):
        is_state = polity.kind == STATE
        areas = religion_areas[int(societies.religion[polity.capital])] | {
            plan.cells[cells.cells[node]].area for node in polity.members
        }
        name = (
            _word(names[keys[polity.capital]]) if is_state else namer.name(cultures[polity.culture])
        )
        include = _include(
            vanilla,
            cultures[polity.culture],
            level=levels.get(number),
            coastal=any(cells.coastal[node] for node in polity.members),
            empire=polity.great,
        )
        if include not in vanilla.governments:
            message = f"Template {include} has no government type, and no vanilla country sets one"
            raise NativesError(message)
        countries.append(
            Country(
                tag=tags[number],
                name=name,
                kind=polity.kind,
                members=tuple(keys[node] for node in polity.members),
                capital=keys[polity.capital],
                culture=cultures[polity.culture],
                religion=religions[int(societies.religion[polity.capital])],
                include=include,
                areas=tuple(sorted(areas)),
                color=colors[number][0],
                color2=colors[number][1],
                government=vanilla.governments[include],
                level=levels.get(number),
                great=polity.great,
                rank=vanilla.empire.rank if polity.great and vanilla.empire else "",
            )
        )
    return countries


def _state_levels(societies: Societies, tags: list[str], vanilla: VanillaNatives) -> dict[int, int]:
    """Starting technology level of each state polity, by polity number.

    Ordinary states take the vanilla American distribution by the rising complexity of their
    capitals; a great empire takes the calibrated level, ``min(T, S + 1)`` (R7b, R7c).
    """
    polities = societies.polities
    states = [number for number, polity in enumerate(polities) if polity.kind == STATE]
    if states and not vanilla.state_levels:
        message = "No vanilla state levels to give the generated states"
        raise NativesError(message)
    ordinary = [number for number in states if not polities[number].great]
    order = [
        (
            int(societies.complexity[polities[number].capital]),
            int(societies.population[polities[number].capital]),
            tags[number],
        )
        for number in ordinary
    ]
    levels = dict(zip(ordinary, state_levels(order, vanilla.state_levels), strict=True))
    great = [number for number in states if polities[number].great]
    if great and vanilla.empire is None:
        message = "No empire calibration to give the great empires their level"
        raise NativesError(message)
    if great and vanilla.empire is not None:
        levels.update(dict.fromkeys(great, vanilla.empire.level))
    return levels


def vassal_pairs(
    societies: Societies, religions: list[str], neighbours: list[set[int]], able: set[int]
) -> list[tuple[int, int]]:
    """(overlord, vassal) polity pairs among neighbouring states of one religion.

    Overlords are the most populous states in ``able``; their number is the share of all
    states.
    """
    states = [n for n, polity in enumerate(societies.polities) if polity.kind == STATE]
    people = {
        n: int(societies.population[list(societies.polities[n].members)].sum()) for n in states
    }
    faith = {n: religions[int(societies.religion[societies.polities[n].capital])] for n in states}
    ranked = sorted(states, key=lambda n: (-people[n], n))
    count = max(1, (len(ranked) * OVERLORD_PERMILLE + PERMILLE // 2) // PERMILLE)
    overlords = [n for n in ranked if n in able][:count]
    taken = set(overlords)
    pairs: list[tuple[int, int]] = []
    for lord in overlords:
        options = sorted(
            (n for n in neighbours[lord] if n in people and n not in taken),
            key=lambda n: (-people[n], n),
        )
        chosen = [
            n
            for n in options
            if faith[n] == faith[lord] and VASSAL_SHARE * people[n] < people[lord]
        ][:MAX_VASSALS]
        taken.update(chosen)
        pairs += [(lord, n) for n in chosen]
    return pairs


def _rank_setups(
    societies: Societies, keys: list[str], cultures: list[str], vanilla: VanillaNatives
) -> dict[str, tuple[str, str]]:
    """Rank and the town setup the culture used in vanilla, else a plain American one."""
    ranks: dict[str, tuple[str, str]] = {}
    for node, rank in sorted(societies.ranks.items()):
        info = vanilla.cultures.get(cultures[int(societies.culture[node])])
        if rank == CITY:
            setup = (info.city_setup if info else "") or DEFAULT_CITY
        else:
            setup = (info.town_setup if info else "") or DEFAULT_TOWN
        ranks[keys[node]] = (rank, setup)
    return ranks


def build_static_start_plan(  # noqa: PLR0913 - the start state reads the whole generated world.
    *,
    world: NewWorld,
    plan: Plan,
    biomes: CellBiomes,
    river_pixels: NDArray[np.int64],
    vanilla: VanillaNatives,
    settings: NativeSettings,
    seed: int,
    loc_keys: KeySpace,
) -> FinalStartPlan:
    """Societies, their cultures and religions, countries and their names."""
    graph, cells = land_graph(world, biomes, river_pixels, vanilla)
    cells = replace(
        cells,
        family=[
            vanilla.families.of(plan.cells[cell].region, plan.cells[cell].area)
            for cell in cells.cells
        ],
    )
    target = vanilla.population_per_location * len(cells.cells)
    societies = generate_societies(
        graph, settings, seed=seed, target=target, state_floor=vanilla.state_floor
    )
    keys = [plan.cells[cell].key for cell in cells.cells]
    religions, cultures, state = _identities(societies, cells, vanilla, seed)
    namer = PlaceNamer(vanilla, seed)
    culture_of = [cultures[int(zone)] for zone in societies.culture.tolist()]
    names = _place_names(world, plan, cells, culture_of, namer)
    countries = _countries_of(
        societies,
        cells=cells,
        plan=plan,
        vanilla=vanilla,
        religions=religions,
        cultures=cultures,
        neighbours=_neighbours(societies, graph.edges),
        seed=seed,
        names=names,
        namer=namer,
        loc_keys=loc_keys,
    )
    able = {
        number
        for number, country in enumerate(countries)
        if country.level is not None
        and country.level >= vanilla.overlord_level
        and vanilla.levels.get(country.include, -1) >= vanilla.overlord_level
    }
    near = _neighbours(societies, graph.edges)
    pairs = vassal_pairs(societies, religions, near, able)
    vassals = tuple((countries[lord].tag, countries[vassal].tag) for lord, vassal in pairs)
    node_areas = [plan.cells[cell].area for cell in cells.cells]
    roads, opinions, extraordinary = _empires(
        societies,
        graph,
        vanilla,
        tuple(countries),
        areas=node_areas,
        keys=keys,
        neighbours=near,
        pairs=pairs,
        religions=religions,
        cultures=cultures,
    )
    varied = _archetypes(
        societies,
        graph,
        cells,
        vanilla,
        tuple(countries),
        near=near,
        bound={number for pair in pairs for number in pair},
        chance=settings.empire_permille,
        seed=seed,
    )
    societies, countries = varied.societies, list(varied.countries)
    ranks = _rank_setups(societies, keys, cultures, vanilla)
    # An opinion or a relation needs its holder to know the partner's capital (C170): the area is
    # discovered.
    capital_areas = {
        country.tag: node_areas[polity.capital]
        for country, polity in zip(countries, societies.polities, strict=True)
    }
    before = sum(len(country.areas) for country in countries)
    countries = list(
        discover_areas(
            countries,
            merge_knowledge(
                opinion_knowledge(opinions, capital_areas),
                partner_knowledge(varied.pairs, capital_areas),
            ),
        )
    )
    discovered = sum(len(country.areas) for country in countries) - before
    pops = _pop_cohorts(societies, keys, religions, cultures)
    for where, rows in diaspora(
        societies,
        keys,
        zones=_zone_homelands(societies.culture, cells, societies, state),
        state=state,
        religions=religions,
        cultures=cultures,
        vanilla=vanilla,
        seed=seed,
    ).items():
        pops.setdefault(where, []).extend(rows)
    holy = _place_holy_sites(vanilla, religions, societies, keys)
    stats: dict[str, object] = {
        "land_locations": len(keys),
        "population_milli": int(societies.population.sum()),
        "inhabited_locations": int(np.count_nonzero(societies.population)),
        "hearths": len(societies.hearths),
        "state_locations": int(np.count_nonzero(state)),
        "states": sum(1 for c in countries if c.kind == STATE),
        "great_empires": [len(polity.members) for polity in societies.polities if polity.great],
        "largest_ordinary_state": max(
            (len(p.members) for p in societies.polities if p.kind == STATE and not p.great),
            default=0,
        ),
        "tribes": sum(1 for c in countries if c.kind != STATE),
        "tribe_locations": sum(len(c.members) for c in countries if c.kind != STATE),
        "religion_zones": int(societies.religion.max()) + 1 if keys else 0,
        "religions": len(set(religions)),
        "culture_zones": int(societies.culture.max()) + 1 if keys else 0,
        "cultures": len(set(cultures)),
        "peasants_milli": int(societies.peasants.sum()),
        "ranks": dict(Counter(rank for rank, _ in ranks.values())),
        "markets": len(societies.markets),
        "holy_sites_placed": len(holy),
        "names_in_local_languages": len(names),
        "vassals": len(vassals),
        "extraordinary_societies": dict(
            Counter(str(group["kind"]) for group in groups_of(varied.report))
        ),
        "areas_discovered_for_opinions": discovered,
        "state_economy": state_economy(societies, near, vanilla.state_floor),
    }
    return FinalStartPlan(
        pops={key: tuple(rows) for key, rows in pops.items()},
        countries=tuple(countries),
        ranks=ranks,
        markets=tuple(keys[node] for node in societies.markets),
        holy_sites=holy,
        names=names,
        vassals=vassals,
        complexity=dict(zip(keys, societies.complexity.tolist(), strict=True)),
        population=dict(zip(keys, societies.population.tolist(), strict=True)),
        stats=stats,
        roads=roads,
        opinions=opinions,
        extraordinary=extraordinary,
        alliances=varied.alliances,
        rivals=varied.rivals,
        confederations=varied.confederations,
        confederation_date=(
            vanilla.archetypes.confederation_date if vanilla.archetypes is not None else ""
        ),
        archetypes=varied.report,
        technology=_technology(
            societies,
            cells,
            vanilla,
            tuple(countries),
            keys=keys,
            state=state,
            cultures=cultures,
            plain_cultures=_identities(societies, cells, vanilla, seed, with_families=False)[1],
            vassals=len(vassals),
        ),
    )


def state_economy(
    societies: Societies, near: Sequence[set[int]], floor: StateFloor
) -> dict[str, object]:
    """Reject unsupported landed countries and report the population behind the verdict.

    Confederation members are landed too. These are demographic checks; actual income
    and later AI development still depend on the game's economy and require game evidence.
    """
    landed = {
        number
        for number, polity in enumerate(societies.polities)
        if polity.kind == STATE or polity.landed
    }
    peasants: list[int] = []
    shares: list[int] = []
    isolated: list[int] = []
    for number in sorted(landed):
        members = list(societies.polities[number].members)
        population = int(societies.population[members].sum())
        farmers = int(societies.peasants[members].sum())
        if not floor.supports(population, farmers):
            message = (
                f"Landed country at {societies.polities[number].capital} lacks farming support"
            )
            raise NativesError(message)
        peasants.append(farmers)
        shares.append(farmers * PERMILLE // max(1, population))
        if not near[number] & landed:
            isolated.append(farmers)
    return {
        "minimum_peasants_milli": floor.peasants,
        "minimum_peasant_share_permille": floor.share,
        "landed_countries": len(landed),
        "without_peasants": peasants.count(0),
        "least_peasants_milli": min(peasants, default=0),
        "least_peasant_share_permille": min(shares, default=0),
        "isolated_countries": len(isolated),
        "least_isolated_peasants_milli": min(isolated, default=0),
    }


def groups_of(report: Mapping[str, object]) -> list[Mapping[str, object]]:
    """The groups of an ``archetypes`` report section, none for a world without calibration."""
    groups = report.get("groups", [])
    return cast("list[Mapping[str, object]]", groups)


def discover_opinion_partners(
    countries: Sequence[Country],
    opinions: Sequence[tuple[str, str, str]],
    capital_areas: Mapping[str, str],
) -> tuple[Country, ...]:
    """The countries, each discovering the areas ``opinion_knowledge`` names; the others stay."""
    return discover_areas(countries, opinion_knowledge(opinions, capital_areas))


def discover_areas(
    countries: Sequence[Country], known: Mapping[str, frozenset[str]]
) -> tuple[Country, ...]:
    """The countries, each discovering the areas ``known`` names for it; the others stay."""
    return tuple(
        replace(country, areas=tuple(sorted({*country.areas, *known[country.tag]})))
        if country.tag in known
        else country
        for country in countries
    )


def _empires(  # noqa: PLR0913 - the empires read the graph, the polities and the people.
    societies: Societies,
    graph: LandGraph,
    vanilla: VanillaNatives,
    countries: tuple[Country, ...],
    *,
    areas: list[str],
    keys: list[str],
    neighbours: list[set[int]],
    pairs: list[tuple[int, int]],
    religions: list[str],
    cultures: list[str],
) -> tuple[tuple[tuple[str, str], ...], tuple[tuple[str, str, str], ...], dict[str, object]]:
    """Royal roads, fear and resentment of every great empire, and the report section.

    Roads run over land contacts from the capital through the empire's and its vassals'
    locations; the independent states in land contact fear the empire and its vassals resent
    it. No random number is drawn (R7c).
    """
    calibration = vanilla.empire
    great = [number for number, polity in enumerate(societies.polities) if polity.great]
    if calibration is None:
        if great:
            message = "No empire calibration for the great empires"
            raise NativesError(message)
        return (), (), {}
    people = societies.population.tolist()
    subjects = {vassal for _, vassal in pairs}
    roads: set[tuple[str, str]] = set()
    opinions: list[tuple[str, str, str]] = []
    records: list[dict[str, object]] = []
    for number in great:
        polity = societies.polities[number]
        tag = countries[number].tag
        vassal_ids = [vassal for lord, vassal in pairs if lord == number]
        vassal_nodes = [
            node for vassal in vassal_ids for node in societies.polities[vassal].members
        ]
        targets = road_targets(
            capital=polity.capital,
            vassal_capitals=[societies.polities[vassal].capital for vassal in vassal_ids],
            members=polity.members,
            ranked=societies.ranks,
            markets=societies.markets,
            areas=areas,
            population=people,
            keys=keys,
        )
        built = empire_roads(
            graph,
            capital=polity.capital,
            members=polity.members,
            vassal_members=vassal_nodes,
            targets=targets,
        )
        roads |= {(min(keys[a], keys[b]), max(keys[a], keys[b])) for a, b in built}
        feared = [
            countries[other].tag
            for other in sorted(neighbours[number])
            if societies.polities[other].kind == STATE and other not in subjects
        ]
        vassal_tags = [countries[vassal].tag for vassal in vassal_ids]
        opinions += empire_opinions(tag, feared, vassal_tags)
        culture, religion = (
            cultures[polity.culture],
            religions[int(societies.religion[polity.capital])],
        )
        total = sum(people[node] for node in polity.members)
        foreign_culture = sum(
            people[node]
            for node in polity.members
            if cultures[int(societies.culture[node])] != culture
        )
        foreign_religion = sum(
            people[node]
            for node in polity.members
            if religions[int(societies.religion[node])] != religion
        )
        on_road = {node for pair in built for node in pair}
        reach = travel_steps(
            graph, {*polity.members, *vassal_nodes}, polity.capital, polity.members
        )
        records.append(
            {
                "tag": tag,
                "name": countries[number].name,
                "capital": keys[polity.capital],
                "locations": len(polity.members),
                "vassals": len(vassal_ids),
                "vassal_locations": len(vassal_nodes),
                "population_milli": total,
                "population_share_permille": share(total, int(societies.population.sum())),
                "level": countries[number].level,
                "rank": countries[number].rank,
                "road_targets": len(targets),
                "road_pairs": len(built),
                "road_pairs_per_location_permille": share(
                    len(built), len(polity.members) + len(vassal_nodes)
                ),
                "unlinked_targets": len(unlinked(built, polity.capital, targets)),
                "feared_neighbours": len(feared),
                "resentful_vassals": len(vassal_tags),
                "unwritten_weaknesses": [
                    text
                    for text, missing in (
                        ("fear: no independent state in land contact", not feared),
                        ("resentment: no vassal", not vassal_tags),
                    )
                    if missing
                ],
                "foreign_culture_permille": share(foreign_culture, total),
                "foreign_religion_permille": share(foreign_religion, total),
                "median_travel_steps": median(reach),
                "off_road_permille": share(
                    sum(1 for node in polity.members if node not in on_road), len(polity.members)
                ),
            }
        )
    return tuple(sorted(roads)), tuple(opinions), extraordinary_report(calibration, records)


@dataclass(frozen=True, slots=True, eq=False)
class _Varied:
    """The extraordinary societies of R7d, applied: the peoples and countries they change and what
    they write."""

    societies: Societies
    countries: tuple[Country, ...]
    alliances: tuple[tuple[str, str], ...]
    rivals: tuple[tuple[str, str], ...]
    confederations: tuple[tuple[str, ...], ...]
    pairs: tuple[tuple[str, str], ...]
    report: dict[str, object]


# What each kind writes and what it costs its members, for the report [INFERRED design].
CAUSES: Final[dict[str, tuple[str, ...]]] = {
    SEA_LEAGUE: (
        "republic government, as Tlaxcala",
        "a port town for every member; a city and a market at the hub's port",
        "naval position on land_vs_naval",
    ),
    HIGHLAND_CONFEDERATION: (
        "landed tribes of one religion, as the Haudenosaunee",
        "membership of one tribal confederation (mutual defence)",
        "the confederates' tribal cohesion",
    ),
    FRACTURED_REALM: ("one religion and complex capitals; no centre dominant",),
    SACRED_CENTRE: (
        "theocracy, as Tibet and Venda",
        "spiritualist and traditionalist positions",
        "the most populous place of the faith",
    ),
}
WEAKNESSES: Final[dict[str, tuple[str, ...]]] = {
    SEA_LEAGUE: ("alliances, not subjects: no member leads", "separated by water"),
    HIGHLAND_CONFEDERATION: ("no leader country", "tribal technology", "highland travel costs"),
    FRACTURED_REALM: ("every centre is the rival of the centres it touches",),
    SACRED_CENTRE: ("the competitors of its faith are its rivals",),
}
UNWRITTEN: Final[dict[str, tuple[str, ...]]] = {
    SEA_LEAGUE: ("diversity: cultures and religions differ, reported only",),
    HIGHLAND_CONFEDERATION: ("diversity: reported only",),
    FRACTURED_REALM: ("diversity: reported only",),
    SACRED_CENTRE: ("diversity: reported only",),
}


def archetype_structure(  # noqa: PLR0913 - the selection reads the peoples, the map and the bonds.
    societies: Societies,
    graph: LandGraph,
    cells: _Cells,
    countries: Sequence[Country],
    *,
    near: Sequence[set[int]],
    bound: Collection[int],
    state_floor: StateFloor = MINIMUM_STATE_SUPPORT,
) -> Structure:
    """What ``rnw.archetypes`` reads of the generated peoples."""
    polities = societies.polities
    population = societies.population
    owner = np.full(len(population), -1, dtype=np.int64)
    for number, polity in enumerate(polities):
        owner[list(polity.members)] = number
    cradle: set[int] = set()
    for zone in range(int(societies.religion.max()) + 1 if len(population) else 0):
        members = np.flatnonzero(societies.religion == zone)
        top = int(members[int(np.argmax(population[members]))])
        if owner[top] >= 0:
            cradle.add(int(owner[top]))
    domain = hearth_domains(graph, societies.hearths)
    elsewhere = len(societies.hearths)
    ports: list[dict[int, int]] = []
    for polity in polities:
        best: dict[int, int] = {}
        for node in sorted(polity.members):
            for sea in cells.seas[node]:
                if sea not in best or population[node] > population[best[sea]]:
                    best[sea] = node
        ports.append(best)
    return Structure(
        state=[polity.kind == STATE for polity in polities],
        free=[
            not polity.great
            and number not in bound
            and state_floor.supports(
                int(population[list(polity.members)].sum()),
                int(societies.peasants[list(polity.members)].sum()),
            )
            for number, polity in enumerate(polities)
        ],
        level=[-1 if country.level is None else country.level for country in countries],
        population=[int(population[list(polity.members)].sum()) for polity in polities],
        locations=[len(polity.members) for polity in polities],
        near=near,
        religion=[int(societies.religion[polity.capital]) for polity in polities],
        complexity=[int(societies.complexity[polity.capital]) for polity in polities],
        highland=[
            PERMILLE
            * sum(1 for node in polity.members if cells.topography[node] in HIGHLAND_TOPOGRAPHIES)
            // len(polity.members)
            for polity in polities
        ],
        ports=ports,
        domain=[
            int(domain[polity.capital]) if domain[polity.capital] >= 0 else elsewhere
            for polity in polities
        ],
        domains=elsewhere + 1,
        cradle=frozenset(cradle),
    )


def _league_ranks(
    societies: Societies, groups: Sequence[Group]
) -> tuple[dict[int, str], tuple[int, ...]]:
    """Ranks and markets with the league's ports: a city and a market at the hub's, a town each.

    A rank that a port has already is never lowered.
    """
    ranks = dict(societies.ranks)
    markets = list(societies.markets)
    for group in groups:
        if group.kind != SEA_LEAGUE:
            continue
        for number, port in enumerate(group.ports):
            if number == 0:
                ranks[port] = CITY
                if port not in markets:
                    markets.append(port)
            else:
                _ = ranks.setdefault(port, TOWN)
    return ranks, tuple(markets)


def _group_record(  # noqa: PLR0913 - a record names each number of its group.
    group: Group,
    societies: Societies,
    graph: LandGraph,
    countries: Sequence[Country],
    *,
    near: Sequence[set[int]],
    relations: tuple[int, int],
) -> dict[str, object]:
    """One group of the ``archetypes`` report."""
    polities = [societies.polities[number] for number in group.members]
    total = sum(int(societies.population[list(p.members)].sum()) for p in polities)
    cost = travel_from(graph, societies.polities[group.hub].capital)
    steps = [
        (int(cost[p.capital]) + STEP_COST // 2) // STEP_COST
        for p in polities[1:]
        if cost[p.capital] >= 0
    ]
    apart = sum(1 for a, b in combinations(group.members, 2) if b not in near[a])
    return {
        "kind": group.kind,
        "domain": group.domain,
        "hub": countries[group.hub].tag,
        "tags": [countries[number].tag for number in group.members],
        "locations": sum(len(p.members) for p in polities),
        "population_milli": total,
        "population_share_permille": share(total, int(societies.population.sum())),
        "religions": len({int(societies.religion[p.capital]) for p in polities}),
        "cultures": len({p.culture for p in polities}),
        "median_steps_to_hub": median(steps),
        "pairs_without_land_contact": apart,
        "alliances": relations[0],
        "rivalries": relations[1],
        "causes": list(CAUSES[group.kind]),
        "weaknesses": list(WEAKNESSES[group.kind]),
        "unwritten": list(UNWRITTEN[group.kind]),
    }


def _archetypes(  # noqa: PLR0913 - the societies read the peoples, the bonds and the chance.
    societies: Societies,
    graph: LandGraph,
    cells: _Cells,
    vanilla: VanillaNatives,
    countries: tuple[Country, ...],
    *,
    near: Sequence[set[int]],
    bound: Collection[int],
    chance: int,
    seed: int,
) -> _Varied:
    """Sea leagues, highland confederations, fractured realms and sacred centres (R7d).

    The rare-empire chance decides, once for every hearth's domain, whether the domain has one and
    which. The peoples change only where a group says so: a league's members take the republic and
    its ports ranks and a market; a confederation's tribes own their land; a sacred centre takes
    the theocracy. The rest is relations: alliances, rivalries, one organization.
    """
    calibration = vanilla.archetypes
    rules = (
        Rules(calibration.republic_level, calibration.confederate_density)
        if calibration is not None
        else Rules(0, 0)
    )
    structure = archetype_structure(
        societies,
        graph,
        cells,
        countries,
        near=near,
        bound=bound,
        state_floor=vanilla.state_floor,
    )
    found = options(structure, rules)
    groups = plan_archetypes(structure, rules, chance=chance, seed=seed)
    if groups and calibration is None:
        message = "No archetype calibration for the extraordinary societies"
        raise NativesError(message)
    if calibration is None:
        return _Varied(societies, countries, (), (), (), (), {})
    polities = list(societies.polities)
    changed = list(countries)
    alliances: list[tuple[str, str]] = []
    rivals: list[tuple[str, str]] = []
    confederations: list[tuple[str, ...]] = []
    knowledge: list[tuple[str, str]] = []
    records: list[dict[str, object]] = []
    for group in groups:
        tags = [countries[number].tag for number in group.members]
        bonds = alliance_pairs(group)
        feuds = rival_pairs(group, near)
        sliders = calibration.sliders.get(group.kind, ())
        for number in group.members:
            changed[number] = replace(changed[number], archetype=group.kind)
        if group.kind == SEA_LEAGUE:
            for number in group.members:
                changed[number] = replace(
                    changed[number],
                    include=calibration.republic_include,
                    government=government_fields(calibration.republic_government, (), sliders),
                )
        elif group.kind == HIGHLAND_CONFEDERATION:
            for number in group.members:
                polities[number] = replace(polities[number], landed=True)
                changed[number] = replace(
                    changed[number], landed=True, currency=calibration.cohesion
                )
            confederations.append(tuple(tags))
            knowledge += [(a, b) for a in tags for b in tags if a != b]
        elif group.kind == SACRED_CENTRE:
            institutions = calibration.theocracy_institutions
            if changed[group.hub].religion in institutions.excluded_religions:
                message = f"The sacred centre {tags[0]} has no compatible marriage policy"
                raise NativesError(message)
            changed[group.hub] = replace(
                changed[group.hub],
                # Tibet's vanilla theocracy needs no country template. The American
                # monarchy templates contain laws and privileges forbidden to it.
                include="",
                laws=institutions.laws,
                parliament=institutions.parliament,
                government=government_fields(
                    changed[group.hub].government, calibration.theocracy, sliders
                ),
            )
        alliances += [(countries[a].tag, countries[b].tag) for a, b in bonds]
        rivals += [(countries[a].tag, countries[b].tag) for a, b in feuds]
        knowledge += [(countries[a].tag, countries[b].tag) for a, b in (*bonds, *feuds)]
        knowledge += [(countries[b].tag, countries[a].tag) for a, b in bonds]
        records.append(
            _group_record(
                group, societies, graph, countries, near=near, relations=(len(bonds), len(feuds))
            )
        )
    ranks, markets = _league_ranks(societies, groups)
    settled = replace(societies, polities=tuple(polities), ranks=ranks, markets=markets)
    if confederations:
        settled = regional_markets(graph, settled)
    return _Varied(
        societies=settled,
        countries=tuple(changed),
        alliances=tuple(alliances),
        rivals=tuple(rivals),
        confederations=tuple(confederations),
        pairs=tuple(knowledge),
        report=archetype_report(calibration, {kind: len(found[kind]) for kind in KINDS}, records),
    )


def _technology(  # noqa: PLR0913 - the report reads the countries, the zones and both choices.
    societies: Societies,
    cells: _Cells,
    vanilla: VanillaNatives,
    countries: tuple[Country, ...],
    *,
    keys: list[str],
    state: NDArray[np.bool_],
    cultures: list[str],
    plain_cultures: list[str],
    vassals: int,
) -> dict[str, object]:
    """The ``technology`` section of the report: levels, templates, families and distances."""
    states = [country for country in countries if country.kind == STATE]
    tribes = [country for country in countries if country.kind != STATE]
    where = dict(zip(keys, cells.family, strict=True))

    def agrees(country: Country) -> bool:
        return vanilla.cultures[country.culture].family == where[country.capital]

    def lives_with(node: int) -> bool:
        culture = cultures[int(societies.culture[node])]
        return vanilla.cultures[culture].family == cells.family[node]

    people = [int(amount) for amount in societies.population]
    agreeing = sum(amount for node, amount in enumerate(people) if lives_with(node))
    homelands = {name: info.homeland for name, info in vanilla.cultures.items()}
    zones = _zone_homelands(societies.culture, cells, societies, state)

    def base(name: str) -> str:
        return name.removesuffix(NO_COAST)

    replaced = sum(
        1
        for country in states
        if (own := vanilla.cultures[country.culture].state_include)
        and base(own) != base(country.include)
    )
    return technology_report(
        states=[(c.tag, c.level) for c in states if c.level is not None],
        vanilla=vanilla.state_levels,
        tribes=[vanilla.levels.get(c.include) for c in tribes],
        replaced=replaced,
        agreement={
            "states": agreement_permille(sum(agrees(c) for c in states), len(states)),
            "tribes": agreement_permille(sum(agrees(c) for c in tribes), len(tribes)),
            "population": agreement_permille(agreeing, sum(people)),
        },
        distance={
            "with_families": homeland_distance(zones, cultures, homelands),
            "without_families": homeland_distance(zones, plain_cultures, homelands),
        },
        vassals=vassals,
    )


def _place_holy_sites(
    vanilla: VanillaNatives, religions: list[str], societies: Societies, keys: list[str]
) -> dict[str, str]:
    """Vanilla location -> generated location for holy sites of placed religions."""
    ranked: dict[str, list[int]] = {}
    for node in np.argsort(-societies.population, kind="stable").tolist():
        if societies.population[node] > 0:
            ranked.setdefault(religions[int(societies.religion[node])], []).append(node)
    taken: set[int] = set()
    moved: dict[str, str] = {}
    sites = sorted(vanilla.holy_sites, key=lambda s: (s.religion, -s.importance, s.name))
    for site in sites:
        options = [node for node in ranked.get(site.religion, []) if node not in taken]
        if options and site.location not in moved:
            taken.add(options[0])
            moved[site.location] = keys[options[0]]
    return moved


def _locations_block(keys: tuple[str, ...], indent: str) -> str:
    lines = [" ".join(keys[i : i + 8]) for i in range(0, len(keys), 8)]
    return "".join(f"{indent}\t{line}\n" for line in lines)


def country_records(countries: tuple[Country, ...]) -> str:
    """Records for ``countries = { countries = { ... } }`` of ``10_countries.txt``."""
    parts: list[str] = ["\n\t# RNW generated natives\n"]
    for country in countries:
        lines = [f"\t{country.tag} = {{\n"]
        if country.kind == STATE or country.landed:
            lines.append("\t\town_control_core = {\n")
            lines.append(_locations_block(country.members, "\t\t"))
            lines.append("\t\t}\n")
            lines.append(f"\t\tcapital = {country.capital}\n")
        else:
            lines.append("\t\ttype = pop\n")
            lines.append("\t\tadd_pops_from_locations = {\n")
            lines.append(_locations_block(country.members, "\t\t"))
            lines.append("\t\t}\n")
        if country.include:
            lines.append(f'\t\tinclude = "{country.include}"\n')
        if country.level is not None:
            lines.append(f"\t\tstarting_technology_level = {country.level}\n")
        if country.rank:
            lines.append(f"\t\tcountry_rank = {country.rank}\n")
        lines.append("\t\tdiscovered_areas = {\n")
        lines.append(_locations_block(country.areas, "\t\t"))
        lines.append("\t\t}\n")
        lines.append("\t\tgovernment = {\n")
        lines.extend(f"\t\t\t{key} = {value}\n" for key, value in country.government)
        if country.laws:
            lines.append("\t\t\tlaws = {\n")
            lines.extend(f"\t\t\t\t{key} = {value}\n" for key, value in country.laws)
            lines.append("\t\t\t}\n")
        if country.parliament:
            lines.append("\t\t\tparliament = {\n")
            lines.append(f"\t\t\t\tparliament_type = {country.parliament}\n\t\t\t}}\n")
        if country.privileges:
            lines.append("\t\t\tprivilege = {\n")
            lines.extend(f"\t\t\t\t{name}\n" for name in country.privileges)
            lines.append("\t\t\t}\n")
        if country.reforms:
            lines.append("\t\t\treforms = {\n")
            lines.extend(f"\t\t\t\t{name}\n" for name in country.reforms)
            lines.append("\t\t\t}\n")
        lines.append("\t\t\truler = random\n\t\t}\n")
        if country.currency:
            lines.append(currency_lines(country.currency))
        lines.append("\t}\n")
        parts.append("".join(lines))
    return "".join(parts)


def country_definitions(countries: tuple[Country, ...]) -> bytes:
    """``in_game/setup/countries`` file with colours, culture and religion per tag."""
    lines: list[str] = []
    for country in countries:
        red, green, blue = country.color
        red2, green2, blue2 = country.color2
        body = [
            f"{country.tag} = {{",
            f"\tcolor = rgb {{ {red} {green} {blue} }}",
            f"\tcolor2 = rgb {{ {red2} {green2} {blue2} }}",
            "",
            f"\tculture_definition = {country.culture}",
            f"\treligion_definition = {country.religion}",
            "}",
        ]
        lines.append("\n".join(body) + "\n")
    return "\n".join(lines).encode("utf-8-sig")


def country_names(countries: tuple[Country, ...]) -> dict[str, Name]:
    """Localization keys of the country names and adjectives (each language forms its own)."""
    names: dict[str, Name] = {}
    for country in countries:
        names[country.tag] = country.name
        names[f"{country.tag}_ADJ"] = wording.adjective(country.name)
    return names


def _word(name: Name) -> str:
    """The proper word of a settled place's name, which is never a phrase."""
    if not isinstance(name, str):
        message = f"A settled place has the composed name {name}"
        raise TypeError(message)
    return name


def city_lines(ranks: dict[str, tuple[str, str]]) -> str:
    """Entries for ``locations = { ... }`` of ``07_cities_and_buildings.txt``."""
    body = "".join(
        f"\t{key} = {{ rank = {rank} town_setup = {setup} }}\n"
        for key, (rank, setup) in ranks.items()
    )
    return "\n\t# RNW generated natives\n" + body if body else ""


def vassal_lines(vassals: tuple[tuple[str, str], ...]) -> str:
    """Entries for ``diplomacy_manager = { ... }`` of ``12_diplomacy.txt``."""
    body = "".join(
        f"\tdependency = {{ first = {lord} second = {vassal} subject_type = vassal }}\n"
        for lord, vassal in vassals
    )
    return "\n\t# RNW generated natives\n" + body if body else ""


def market_lines(markets: tuple[str, ...]) -> str:
    """Entries for ``market_manager = { ... }`` of ``03_markets.txt``."""
    body = "".join(f"\tadd_market = {key}\n" for key in markets)
    return "\n\t# RNW generated natives\n" + body if body else ""


def holy_site_outputs(
    game_dir: GameSource, remap: dict[str, str], moved: dict[str, str]
) -> dict[str, bytes]:
    """Holy site files with removed locations remapped and placed religions' sites moved.

    Only sites on removed vanilla locations (keys of ``remap``) move.
    """
    overlay = from_game(game_dir)
    changes = {key: value for key, value in moved.items() if key in remap}
    merged = (
        remap.with_locations(changes) if isinstance(remap, GeographicRemap) else remap | changes
    )
    outputs: dict[str, bytes] = {}
    for name, text in overlay.dir_texts(HOLY_SITE_DIR).items():
        new, count = remap_text(text, merged)
        if count:
            relative = f"{HOLY_SITE_DIR}/{name}"
            outputs[relative.removeprefix("game/")] = encode_like(overlay, relative, new)
    return outputs
