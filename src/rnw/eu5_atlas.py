"""Make the atlas of a world from what the export holds when its peoples are founded.

The export knows, for every generated location, its identity (``Plan``), its climate, vegetation,
topography and raw material (``CellBiomes``) and what its peoples are (``FinalStartPlan``: owner,
culture, religion, population, society complexity, settlement). This gathers them into the
``rnw.atlas.Atlas`` the viewer draws, with the New World's box of the map at a fraction of its size
(NOT GAME VALIDATED; ADR 0010, B).
"""

# NumPy stubs type array arithmetic and indexing as Any.
# pyright: reportAny=false

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

import numpy as np

from rnw.atlas import KINDS, Atlas, Country, history_links
from rnw.custom_plan import eligible
from rnw.eu5_country_names import Standing, country_names
from rnw.eu5_natives import vanilla_country_definitions
from rnw.eu5_rewrite import owned_locations
from rnw.history_archive import build as build_history
from rnw.history_archive_checks import validate as validate_history
from rnw.model import CellClass
from rnw.pdx import Block, parse
from rnw.timing import measured

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence

    from numpy.typing import NDArray

    from rnw.eu5_biomes import CellBiomes
    from rnw.eu5_newworld import Plan, PlannedCell
    from rnw.eu5_overlay import GameSource
    from rnw.eu5_start import Country as StartCountry
    from rnw.eu5_start import FinalStartPlan, PopCohort
    from rnw.newworld import NewWorld
    from rnw.wording import Name

STEP: Final[int] = 4
# Sea farther than this many pixels of the atlas from any land is left out of the picture: the
# box shows the world and its coasts, not the outline of the canvas it was cut from.
SEA_MARGIN: Final[int] = 40


@dataclass(frozen=True, slots=True)
class HeldCountry:
    """A country of the game's own that the world keeps and gives generated land (Morocco and the
    Mamluks beside a generated Africa), as the mod's ``10_countries.txt`` sets it up."""

    tag: str
    name: Name
    kind: str
    members: tuple[str, ...]
    capital: str
    culture: str
    religion: str
    color: tuple[int, int, int]


def _field(block: Block, key: str) -> str:
    entry = block.first(key)
    return entry.value if entry is not None and isinstance(entry.value, str) else ""


def held_countries_from_setup(
    game_dir: GameSource,
    countries_text: str,
    *,
    keys: Collection[str],
    exclude: Collection[str] = (),
) -> tuple[HeldCountry, ...]:
    """The countries of the written ``10_countries.txt`` that own generated locations (``keys``)
    and are not among ``exclude`` (the generated countries, which the plan already holds).

    Their colour, culture and religion are the game's definition of the tag, their land and
    capital what the mod writes, their name the one the game builds
    (``eu5_country_names``).
    """
    holder = parse(countries_text).block("countries", "countries")
    if holder is None:
        message = "Missing countries block in 10_countries.txt"
        raise ValueError(message)
    plan_keys, excluded = frozenset(keys), frozenset(exclude)
    pending = [
        (entry.key, entry.value, tuple(sorted(owned_locations(entry.value) & plan_keys)))
        for entry in holder.entries
        if entry.key and entry.key not in excluded and isinstance(entry.value, Block)
    ]
    pending = [item for item in pending if item[2]]
    if not pending:
        return ()
    definitions = vanilla_country_definitions(game_dir)
    standings: list[Standing] = []
    colors: dict[str, tuple[int, int, int]] = {}
    for tag, block, _ in pending:
        government = block.block("government")
        reforms = government.block("reforms") if government is not None else None
        defined = definitions.get(tag)
        if defined is None or defined.color is None:
            message = f"Country {tag} holds generated locations but the game does not define it"
            raise ValueError(message)
        colors[tag] = defined.color
        standings.append(
            Standing(
                tag=tag,
                rank=_field(block, "country_rank"),
                government=_field(government, "type") if government is not None else "",
                reforms=frozenset(w.value for w in reforms.words() if isinstance(w.value, str))
                if reforms is not None
                else frozenset(),
                religion=_field(block, "religion") or defined.religion,
                culture=_field(block, "culture") or defined.culture,
                country_type="pop" if _field(block, "type") == "pop" else "location",
            )
        )
    names = country_names(game_dir, standings)
    found: list[HeldCountry] = []
    for (tag, block, members), standing in zip(pending, standings, strict=True):
        capital = _field(block, "capital")
        found.append(
            HeldCountry(
                tag=tag,
                name=names[tag],
                kind="tribe" if standing.country_type == "pop" else "state",
                members=members,
                capital=capital if capital in plan_keys else "",
                culture=standing.culture,
                religion=standing.religion,
                color=colors[tag],
            )
        )
    return tuple(found)


def _vocabulary(values: list[str]) -> tuple[tuple[str, ...], dict[str, int]]:
    words = tuple(sorted({value for value in values if value}))
    return words, {word: index for index, word in enumerate(words)}


def _main_pop(rows: tuple[PopCohort, ...]) -> tuple[str, str]:
    """The largest single cohort's identities, preserving first-in-plan ties."""
    best = max(rows, key=lambda pop: pop.amount, default=None)
    return (best.culture, best.religion) if best is not None else ("", "")


def grown_mask(mask: NDArray[np.bool_], radius: int) -> NDArray[np.bool_]:
    """``mask`` widened by at least ``radius`` pixels in every direction, by doubling steps."""
    grown = mask.copy()
    reach = 0
    while reach < radius:
        step = min(max(1, reach + 1), radius - reach)
        shifted = grown.copy()
        shifted[step:, :] |= grown[:-step, :]
        shifted[:-step, :] |= grown[step:, :]
        wide = shifted.copy()
        wide[:, step:] |= shifted[:, :-step]
        wide[:, :-step] |= shifted[:, step:]
        grown, reach = wide, reach + step
    return grown


def _trim(labels: NDArray[np.int32]) -> tuple[NDArray[np.int32], int, int]:
    """``labels`` cut to where they have pixels, and the first row and column kept."""
    rows, columns = np.nonzero(labels)
    if not rows.size:
        return labels, 0, 0
    top, left = int(rows.min()), int(columns.min())
    return labels[top : rows.max() + 1, left : columns.max() + 1], top, left


def _centres(labels: NDArray[np.int32], count: int) -> NDArray[np.int32]:
    """The middle of every location in the box, as (row, column); 0, 0 for one with no pixel."""
    flat = labels.ravel().astype(np.int64)
    rows, columns = np.divmod(np.arange(flat.size, dtype=np.int64), labels.shape[1])
    total = np.bincount(flat, minlength=count + 1)[1:]
    centre = np.zeros((count, 2), dtype=np.int32)
    for axis, index in enumerate((rows, columns)):
        sums = np.bincount(flat, weights=index.astype(np.float64), minlength=count + 1)[1:]
        centre[:, axis] = np.where(total > 0, sums // np.maximum(total, 1), 0).astype(np.int32)
    return centre


@measured
def _key_if(cell: PlannedCell, key: str, named: set[str]) -> str:
    """The key of a land location's province, area or region when the peoples named it."""
    return key if cell.kind in {CellClass.LAND, CellClass.WASTELAND} and key in named else ""


def build_atlas(  # noqa: PLR0913 - the atlas gathers what the export holds
    *,
    world: NewWorld,
    plan: Plan,
    biomes: CellBiomes,
    natives: FinalStartPlan,
    mask: NDArray[np.bool_],
    development: Mapping[str, int] | None = None,
    column_shift: int = 0,
    map_shape: tuple[int, int] | None = None,
    step: int = STEP,
    margin: int = SEA_MARGIN,
    held: Sequence[HeldCountry] = (),
) -> Atlas:
    """The atlas of the generated New World.

    ``mask`` is the canvas in the crop's coordinates; ``world.labels`` is in the same. The box is
    the canvas at ``1/step`` of the map's size, trimmed to where it has pixels. ``development``
    is each land location's start development in thousandths (``Development.initial``). The
    canvas's rows are the map's. Its columns wrap at the full map width after applying
    ``column_shift`` (``Canvas.col0 - Canvas.roll``), which places the box on the map.
    """
    count = len(world.classes)
    if world.labels.shape != mask.shape:
        message = f"The labels {world.labels.shape} and the canvas {mask.shape} differ in shape"
        raise ValueError(message)
    shrunk = np.where(mask[::step, ::step], world.labels[::step, ::step] + 1, 0).astype(np.int32)
    kind_of = {name: number for number, name in enumerate(KINDS)}
    kinds = np.array([kind_of.get(kind.value, 0) for kind in world.classes], dtype=np.uint8)
    solid = np.concatenate([np.array([False]), kinds != KINDS.index("sea")])[shrunk]
    labels, top, left = _trim(np.where(grown_mask(solid, margin), shrunk, 0).astype(np.int32))
    height, width = mask.shape if map_shape is None else map_shape
    origin = (top * step, (left * step + column_shift) % width, height, width)
    keys = tuple(cell.key for cell in plan.cells)
    names = tuple(
        natives.names.get(cell.key) or plan.display_overrides.get(cell.key) or cell.name
        for cell in plan.cells
    )

    def written(key: str) -> Name:
        """What the world's localization calls ``key`` (``_localization``): its peoples' name,
        else the generator's, else the game's own (the identifier, which the window asks the
        game to name)."""
        return natives.names.get(key) or plan.display_overrides.get(key) or key

    areas = tuple(written(cell.area) for cell in plan.cells)
    regions = tuple(written(cell.region) for cell in plan.cells)
    # The places the player can rename (``rnw.custom_plan``), as the peoples name them.
    named = {kind: set(keys) for kind, keys in eligible(plan).items()}
    provinces = tuple(
        natives.names.get(cell.province) or plan.province_names.get(cell.province) or cell.province
        for cell in plan.cells
    )
    index_of = {key: number for number, key in enumerate(keys)}
    pops = [_main_pop(natives.pops.get(key, ())) for key in keys]
    all_countries: tuple[StartCountry | HeldCountry, ...] = (*natives.countries, *held)
    cultures, culture_of = _vocabulary([culture for culture, _ in pops])
    religions, religion_of = _vocabulary([religion for _, religion in pops])
    materials, material_of = _vocabulary(list(biomes.raw_material))
    climates, climate_of = _vocabulary(list(biomes.climate))
    vegetations, vegetation_of = _vocabulary(list(biomes.vegetation))
    topographies, topography_of = _vocabulary(list(biomes.topography))
    # A rural settlement (a donor of a kept realm with a town setup) is no town on the map.
    ranks = {key: rank[0] for key, rank in natives.ranks.items() if rank[0] != "rural_settlement"}
    settlements, settlement_of = _vocabulary(list(ranks.values()))

    def column(values: list[str], table: dict[str, int]) -> NDArray[np.int32]:
        return np.array([table.get(value, -1) for value in values], dtype=np.int32)

    owner = np.full(count, -1, dtype=np.int32)
    countries: list[Country] = []
    for number, country in enumerate(all_countries):
        for member in country.members:
            if member in index_of:
                owner[index_of[member]] = number
        culture, religion = (
            culture_of.get(country.culture, -1),
            religion_of.get(country.religion, -1),
        )
        countries.append(
            Country(
                tag=country.tag,
                name=country.name,
                kind=country.kind,
                color=country.color,
                capital=index_of.get(country.capital, -1),
                culture=culture,
                religion=religion,
                locations=len(country.members),
            )
        )
    population = np.array([natives.population.get(key, 0) for key in keys], dtype=np.int64)
    complexity = np.array([natives.complexity.get(key, 0) for key in keys], dtype=np.int64)
    started = (
        None
        if development is None
        else np.array([development.get(key, 0) for key in keys], dtype=np.int64)
    )
    found = Atlas(
        scale=step,
        labels=labels,
        keys=keys,
        names=names,
        kinds=kinds,
        areas=areas,
        regions=regions,
        owner=owner,
        culture=column([culture for culture, _ in pops], culture_of),
        religion=column([religion for _, religion in pops], religion_of),
        material=column(list(biomes.raw_material), material_of),
        climate=column(list(biomes.climate), climate_of),
        vegetation=column(list(biomes.vegetation), vegetation_of),
        topography=column(list(biomes.topography), topography_of),
        settlement=column([ranks.get(key, "") for key in keys], settlement_of),
        population=population,
        complexity=complexity,
        development=started,
        region_keys=tuple(cell.region for cell in plan.cells),
        provinces=provinces,
        province_keys=tuple(_key_if(c, c.province, named["provinces"]) for c in plan.cells),
        area_keys=tuple(_key_if(c, c.area, named["areas"]) for c in plan.cells),
        region_edit_keys=tuple(_key_if(c, c.region, named["regions"]) for c in plan.cells),
        origin=origin,
        centre=_centres(labels, count),
        countries=tuple(countries),
        history=build_history(natives, keys) if natives.history is not None else None,
        vocabulary={
            "culture": cultures,
            "religion": religions,
            "material": materials,
            "climate": climates,
            "vegetation": vegetations,
            "topography": topographies,
            "settlement": settlements,
        },
    )

    if found.history is not None:
        validate_history(found.history, history_links(found))
    return found
