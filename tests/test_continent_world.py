"""Regional rasters share one world and remain continuous at its longitude wrap."""

# NumPy stubs type array operations as Any.
# pyright: reportAny=false
from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import numpy as np
import pytest

from rnw.continent_domains import CONTINENTS, Domain
from rnw.continent_world import (
    WorldRegion,
    absorb_land_fragments,
    absorb_ocean_specks,
    compose_regions,
    relocated_canvas,
)
from rnw.eu5_biomes import CellBiomes
from rnw.eu5_canvas import Canvas, CanvasError, OceanRemainder
from rnw.eu5_map import RIVER_LAND, RIVER_WATER, Eu5Map
from rnw.eu5_newworld import outside_contacts, regional_geometry
from rnw.eu5_nw_export import (
    NewWorldExportError,
    _check_africa_coasts_and_seas,  # pyright: ignore[reportPrivateUsage]
    _replacement_water_links,  # pyright: ignore[reportPrivateUsage]
    _wasteland_shore,  # pyright: ignore[reportPrivateUsage]
    settled_biomes,
)
from rnw.eu5_seas import Coast, mediterranean_crossing
from rnw.model import CellClass
from rnw.newworld import STRAIT_LANDING, NewWorld, derive_world, finished_land
from rnw.ports import ForeignCoast, pair_lengths, relabel
from rnw.settings import preset_settings
from rnw.topology import adjacency_pairs, unpack_pairs

if TYPE_CHECKING:
    from numpy.typing import NDArray

    from rnw.eu5_newworld import Plan
    from rnw.eu5_seas import Water


def _game() -> Eu5Map:
    labels = np.tile(np.array([1, 1, 1, 1, 1, 1, 1, 0], dtype=np.int32), (5, 1))
    labels[1:3, 7] = 2
    labels[1:3, 0] = 2
    return cast(
        "Eu5Map",
        cast(
            "object",
            SimpleNamespace(
                labels=labels,
                keys=("old", "sea", "isle"),
                classes=(CellClass.LAND, CellClass.SEA, CellClass.LAND),
                ambiguous=np.zeros(3, dtype=bool),
                continents=("europe", "africa", "oceania"),
            ),
        ),
    )


def _region(name: str, first: int, values: list[int]) -> WorldRegion:
    labels = np.tile(np.array(values, dtype=np.int32), (2, 1))
    domain = Domain(CONTINENTS[name], first, 8, labels >= 0, labels == 0, first_row=1)
    kinds = (CellClass.LAND, CellClass.SEA) if name == "oceania" else (CellClass.LAND,)
    return WorldRegion(domain, derive_world(labels, kinds, np.ones_like(labels)))


def test_a_wrapped_location_keeps_one_identity_and_a_local_centre() -> None:
    game = _game()
    africa = _region("africa", 2, [0, 0])
    oceania = _region("oceania", 7, [0, 0, 1])
    out = compose_regions(game, (africa, oceania))
    assert out.world.wrap_x
    assert out.world.classes == (CellClass.LAND, CellClass.LAND, CellClass.SEA)
    assert out.cell_ids["africa"].tolist() == [0]
    assert out.cell_ids["oceania"].tolist() == [1, 2]
    assert out.world.labels[1].tolist() == [1, 2, 0, 0, -1, -1, -1, 1]
    assert out.world.labels[0].tolist() == [-1] * 8
    assert out.world.centroids[1].tolist() == [1, 7]
    assert out.canvas.removed.tolist() == [False, False, True]
    contacts = outside_contacts(game, out.canvas, out.world, offset=len(game.keys))
    assert all(old != 2 for old, _ in contacts)
    # A shared pass sees both landmasses on the same sea location.
    assert pair_lengths(out.world) == {(0, 2): 2, (1, 2): 2}
    local = regional_geometry(game, oceania.domain, {})
    assert local.pixels[2] == 4
    assert local.columns[2] == 0


def test_distinct_labels_across_the_wrap_share_a_real_border() -> None:
    data = np.array([[0, -1, 1], [0, 2, 1]], dtype=np.int32)
    world = derive_world(data, (CellClass.LAND,) * 3, np.zeros_like(data), wrap_x=True)
    assert (0, 1) in world.edges
    assert pair_lengths(world)[0, 1] == 2


def test_biome_tables_follow_the_final_cell_numbers_after_coastal_folds() -> None:
    labels = np.array([[0, 1, 2, 2, 3]], dtype=np.int32)
    world = derive_world(
        labels, (CellClass.LAND, CellClass.SEA, CellClass.SEA, CellClass.LAKE), labels
    )
    final, translated = relabel(world, {2: 1})
    coast = Coast(
        final, ForeignCoast(), {}, {}, frozenset(), frozenset(), 1, source_cells=translated
    )
    biomes = CellBiomes(
        ("temperate", "cold", "arid", "tropical"),
        ("woods", "", "", ""),
        ("flatland", "", "", ""),
        ("wool", "", "", ""),
    )
    result = settled_biomes(biomes, world, coast)
    assert result.climate == ("temperate", "arid", "tropical")
    assert result.vegetation == ("woods", "", "")
    assert result.topography == ("flatland", "", "")
    assert result.raw_material == ("wool", "", "")


def test_cut_retained_sea_records_each_connected_remainder() -> None:
    labels = np.zeros((3, 7), dtype=np.int32)
    game = cast(
        "Eu5Map",
        cast(
            "object",
            SimpleNamespace(
                labels=labels,
                keys=("open_sea",),
                classes=(CellClass.SEA,),
                ambiguous=np.array([False]),
            ),
        ),
    )
    stripe = np.zeros((3, 1), dtype=np.int32)
    world = derive_world(stripe, (CellClass.LAND,), stripe)
    regions = [
        WorldRegion(Domain(CONTINENTS[name], col, 7, stripe == 0, stripe == 0), world)
        for name, col in (("africa", 1), ("oceania", 4))
    ]
    shared = compose_regions(game, regions)
    assert shared.canvas.trimmed.tolist() == [True]
    assert [part.pixels for part in shared.canvas.ocean_parts] == [9, 6]
    assert all(part.source == 0 for part in shared.canvas.ocean_parts)


def test_an_enclosed_closed_ocean_speck_follows_its_actual_land_location() -> None:
    labels = np.zeros((5, 1024), dtype=np.int32)
    labels[2, 100] = 1
    labels[2, 200:220] = 1
    rgb = np.zeros((*labels.shape, 3), dtype=np.uint8)
    game = Eu5Map(
        ("land", "ocean"),
        np.array([0x123456, 0], dtype=np.int64),
        (CellClass.LAND, CellClass.SEA),
        np.array([False, True]),
        ("asia", "pacific_ocean_continent"),
        rgb,
        labels,
        rgb,
        (),
        (),
        (),
        (),
    )
    canvas = Canvas(
        0,
        0,
        labels == 0,
        labels.shape,
        np.zeros(2, dtype=bool),
        np.array([False, True]),
        (OceanRemainder(1, np.array([[2, 100, 101]], dtype=np.int64), 1),),
    )
    result, fixed = absorb_ocean_specks(game, canvas)
    assert result.labels[2, 100] == 0
    assert result.rgb[2, 100].tolist() == [0x12, 0x34, 0x56]
    assert np.all(result.labels[2, 200:220] == 1)
    assert game.labels[2, 100] == 1
    assert fixed.enclosed_ocean == ((canvas.ocean_parts[0], 0x123456),)


def _islet_map() -> tuple[Eu5Map, Canvas]:
    # Replaced land (location 1) with a stray piece inside a retained sea zone (location 2).
    labels = np.full((8, 16384), 2, dtype=np.int32)
    labels[:, :100] = 0
    labels[2:6, 100:140] = 1
    labels[3, 500:503] = 1
    labels[4, 500] = 1
    rgb = np.zeros((*labels.shape, 3), dtype=np.uint8)
    game = Eu5Map(
        ("shore", "islet", "bay"),
        np.array([0x111111, 0x222222, 0x336699], dtype=np.int64),
        (CellClass.LAND, CellClass.LAND, CellClass.SEA),
        np.array([False, False, False]),
        ("asia", "africa", "asia"),
        rgb,
        labels,
        rgb,
        (),
        (),
        (),
        (),
    )
    mask = labels == 1
    mask[3, 500:503] = False
    mask[4, 500] = False
    canvas = Canvas(0, 0, mask, labels.shape, np.zeros(3, dtype=bool), np.zeros(3, dtype=bool))
    return game, canvas


def test_a_stray_piece_of_replaced_land_takes_the_colour_of_the_retained_water_round_it() -> None:
    game, canvas = _islet_map()
    result, fixed = absorb_land_fragments(game, canvas, {"africa"})
    assert (result.labels[3, 500:503] == 2).all()
    assert result.labels[4, 500] == 2
    assert result.rgb[3, 501].tolist() == [0x33, 0x66, 0x99]
    # The islet's body is untouched, the original map is not edited in place.
    assert (result.labels[2:6, 100:140] == 1).all()
    assert game.labels[3, 500] == 1
    ((part, colour),) = fixed.enclosed_ocean
    assert colour == 0x336699
    assert part.source == 2
    assert part.pixels == 4
    assert sorted(part.runs.tolist()) == [[3, 500, 503], [4, 500, 501]]


def test_an_islet_left_out_of_every_canvas_whole_is_drowned_and_counted_as_removed() -> None:
    game, canvas = _islet_map()
    nothing = Canvas(0, 0, game.labels == 9, game.labels.shape, canvas.removed, canvas.trimmed)
    result, fixed = absorb_land_fragments(game, nothing, {"africa"})
    assert (result.labels == 1).sum() == 0
    assert fixed.drowned is not None
    assert fixed.drowned.tolist() == [False, True, False]
    # A location with no pixel left is removed from the map, with no canvas of its own.
    counted = relocated_canvas(result, fixed)
    assert counted.removed.tolist() == [False, True, False]
    assert not counted.trimmed.any()


def test_retired_atlantic_islet_outside_the_canvas_becomes_water() -> None:
    game, canvas = _islet_map()
    game = replace(
        game,
        continents=("asia", "atlantic_ocean_continent", "atlantic_ocean_continent"),
        rivers=np.full(game.labels.shape, RIVER_LAND, dtype=np.uint8),
    )
    untouched, _ = absorb_land_fragments(game, canvas, {"africa"})
    assert untouched is game
    result, fixed = absorb_land_fragments(game, canvas, {"america", "africa"})
    (flooded,) = fixed.flooded_land
    assert flooded.pixels == 4
    assert result.labels[3, 501] == 2
    assert result.rivers[3, 501] == RIVER_WATER
    assert result.rivers[3, 503] == RIVER_LAND
    assert not relocated_canvas(result, fixed).trimmed[1]
    assert relocated_canvas(result, fixed).removed[1]


def test_a_canvas_that_leaves_no_replaced_land_out_is_not_changed() -> None:
    game, canvas = _islet_map()
    whole = Canvas(0, 0, game.labels == 1, game.labels.shape, canvas.removed, canvas.trimmed)
    result, fixed = absorb_land_fragments(game, whole, {"africa"})
    assert result is game
    assert fixed is whole


def test_a_large_piece_of_replaced_land_left_out_of_every_canvas_is_an_error() -> None:
    game, canvas = _islet_map()
    labels = game.labels.copy()
    labels[:, 1000:3000] = 1
    with pytest.raises(CanvasError, match="too large"):
        _ = absorb_land_fragments(
            replace(game, labels=labels),
            Canvas(0, 0, labels == 0, labels.shape, canvas.removed, canvas.trimmed),
            {"africa"},
        )


def test_cut_coastal_route_needs_a_new_navigable_connection() -> None:
    game = cast(
        "Eu5Map",
        cast(
            "object",
            SimpleNamespace(
                keys=("coast", "sea"),
                classes=(CellClass.SEA, CellClass.SEA),
                ambiguous=np.zeros(2, dtype=bool),
                continents=("europe", "africa"),
            ),
        ),
    )
    links = {0: [2], 2: [0, 3], 3: [2, 1], 1: [3]}
    lost = [(0, 1)]
    assert _replacement_water_links(game, lost, links, frozenset({"africa"}), ()) == {(0, 1)}
    assert not _replacement_water_links(game, lost, links, frozenset({"africa"}), (1,))
    assert not _replacement_water_links(game, lost, links, frozenset({"oceania"}), ())


def test_only_a_wasteland_and_its_sea_carry_no_contact() -> None:
    game = cast(
        "Eu5Map",
        cast(
            "object",
            SimpleNamespace(
                classes=(CellClass.WASTELAND, CellClass.SEA, CellClass.LAND, CellClass.WASTELAND)
            ),
        ),
    )
    assert _wasteland_shore(game, (0, 1))
    assert not _wasteland_shore(game, (1, 2))
    assert not _wasteland_shore(game, (0, 3))


def test_mediterranean_crossing_uses_the_retained_and_generated_shores() -> None:
    installed = np.ones((100, 164), dtype=np.int32)
    installed[:, :74] = 0
    generated = np.full(installed.shape, -1, dtype=np.int32)
    generated[:, 74:81] = 0
    generated[:, 81:] = 1
    world = derive_world(generated, (CellClass.SEA, CellClass.LAND), np.zeros_like(generated))
    game = cast(
        "Eu5Map",
        cast(
            "object",
            SimpleNamespace(
                labels=installed,
                keys=("european", "old_sea"),
                continents=("europe", "africa"),
                classes=(CellClass.LAND, CellClass.SEA),
            ),
        ),
    )
    plan = cast(
        "Plan",
        cast(
            "object",
            SimpleNamespace(
                cells=[
                    SimpleNamespace(key="new_sea", continent="africa"),
                    SimpleNamespace(key="new_coast", continent="africa"),
                ]
            ),
        ),
    )
    water = cast(
        "Water", cast("object", SimpleNamespace(coast=SimpleNamespace(world=world), zones=set()))
    )
    result = mediterranean_crossing(game, water, plan, (50, 81))
    assert result is not None
    assert result.row(100).startswith("european;new_coast;sea;new_sea;")
    assert result.start[1] == 73
    assert result.stop[1] == 81


def test_composed_continents_keep_the_area_planned_for_each_cell() -> None:
    game = _game()
    africa = _region("africa", 2, [0, 0])
    oceania = _region("oceania", 7, [0, 0, 1])
    counted = (
        replace(africa.world, planned=np.array([40], dtype=np.int64)),
        replace(oceania.world, planned=np.array([55, 0], dtype=np.int64)),
    )
    out = compose_regions(
        game, (replace(africa, world=counted[0]), replace(oceania, world=counted[1]))
    )
    assert out.world.planned is not None
    # The land cells come first, then the sea, as the composed world numbers its cells.
    assert out.world.planned.tolist() == [40, 55, 0]
    with pytest.raises(CanvasError, match="area planned for their cells"):
        _ = compose_regions(game, (replace(africa, world=counted[0]), oceania))


def _mediterranean_export_fixture(
    *, sever_med: bool = False, island_touches_africa: bool = False
) -> tuple[
    Eu5Map, Canvas, NewWorld, Plan, set[tuple[int, int]], set[tuple[int, int]], NDArray[np.int64]
]:
    # 0=mainland Europe (Spain/Aragon coast), 1=Malta island, 2=western Med,
    # 3=central Med (replaced by generated Africa), 4=Atlantic ocean.
    installed = np.full((12, 20), 4, dtype=np.int32)
    installed[0:4, 0:6] = 0
    installed[0:4, 6:18] = 2
    installed[4:12, 6:18] = 3
    installed[7:9, 10:12] = 1
    game = cast(
        "Eu5Map",
        cast(
            "object",
            SimpleNamespace(
                keys=("aragon", "malta", "west_med", "central_med", "atlantic"),
                continents=("europe", "europe", "europe", "africa", "atlantic_ocean_continent"),
                classes=(
                    CellClass.LAND,
                    CellClass.LAND,
                    CellClass.SEA,
                    CellClass.SEA,
                    CellClass.SEA,
                ),
                ambiguous=np.zeros(5, dtype=bool),
                areas=("valencia_area", "sicily_area", "west_med", "central_med", "atlantic"),
                regions=("iberia_region", "italy_region", "med_region", "med_region", "oceans"),
                labels=installed,
            ),
        ),
    )
    canvas = Canvas(
        0,
        0,
        (installed == 3),
        installed.shape,
        np.array([False, False, False, True, False]),
        np.zeros(5, dtype=bool),
    )
    gen = np.full((12, 20), -1, dtype=np.int32)
    gen[4:12, 6:18] = 0  # replaced sea
    if sever_med:
        gen[4:6, 6:18] = 1  # ring sealing Malta's sea pocket from west_med and atlantic
        gen[10:12, 6:18] = 1
        gen[4:12, 6:8] = 1
        gen[4:12, 16:18] = 1
    if island_touches_africa:
        gen[6:10, 9:13] = 1
    gen[7:9, 10:12] = -1  # keep Malta itself outside generated cells
    world = derive_world(gen, (CellClass.SEA, CellClass.LAND), np.zeros_like(gen), wrap_x=False)
    plan = cast(
        "Plan",
        cast(
            "object",
            SimpleNamespace(
                cells=[
                    SimpleNamespace(key="rnw_sea", continent="africa"),
                    SimpleNamespace(key="rnw_land", continent="africa"),
                ]
            ),
        ),
    )
    final = np.where(gen >= 0, gen + 5, installed)
    before = set(unpack_pairs(adjacency_pairs(installed, wrap_x=False)))
    after = set(unpack_pairs(adjacency_pairs(final, wrap_x=False)))
    present = np.bincount(final.ravel(), minlength=7).astype(np.int64)
    return game, canvas, world, plan, before, after, present


def test_check_africa_coasts_and_seas_catches_island_touch_and_med_disconnect() -> None:
    game, canvas, world, plan, before, after, present = _mediterranean_export_fixture()
    _check_africa_coasts_and_seas(
        game,
        canvas,
        world,
        plan,
        before=before,
        after=after,
        present=present,
        impassable=set(),
        iberian_link=False,
        mediterranean=("west_med", "central_med"),
        checks={},
    )

    game, canvas, world, plan, before, after, present = _mediterranean_export_fixture(
        island_touches_africa=True
    )
    with pytest.raises(NewWorldExportError, match="Retained island malta"):
        _check_africa_coasts_and_seas(
            game,
            canvas,
            world,
            plan,
            before=before,
            after=after,
            present=present,
            impassable=set(),
            iberian_link=False,
            mediterranean=("west_med", "central_med"),
            checks={},
        )

    game, canvas, world, plan, before, after, present = _mediterranean_export_fixture(
        sever_med=True
    )
    with pytest.raises(NewWorldExportError, match="cut off from the Mediterranean sea network"):
        _check_africa_coasts_and_seas(
            game,
            canvas,
            world,
            plan,
            before=before,
            after=after,
            present=present,
            impassable=set(),
            iberian_link=False,
            mediterranean=("west_med", "central_med"),
            checks={},
        )


@pytest.mark.parametrize("coast", ["procedural", "drawn", "asia"])
def test_forced_iberian_strait_shapes_a_broad_coast(coast: str) -> None:
    shape = (450, 700)
    domain = np.ones(shape, dtype=bool)
    domain[:52] = False
    domain[:90, 390:450] = False
    protected = np.zeros(shape, dtype=bool)
    protected[:90, 390:450] = True
    strait = np.zeros(shape, dtype=np.uint8)
    strait[90:97, 390:450] = 1
    strait[97, 390:450] = STRAIT_LANDING
    settings = replace(
        preset_settings("continents", algorithm=65).new_world,
        land_permille=320,
        feature_px=160,
        coast_margin_px=12,
        min_island_px=60,
        min_lake_px=40,
        max_lake_px=4000,
        location_px=16,
        sea_zone_px=32,
        min_cell_px=40,
        min_sea_cell_px=120,
    )
    drawn = asian_interface = None
    outside = protected
    if coast == "drawn":
        drawn = np.zeros(shape, dtype=bool)
        drawn[278:430, 245:602] = True
    if coast == "asia":
        asia = np.zeros(shape, dtype=bool)
        asia[90:420, -80:] = True
        domain &= ~asia
        outside = protected | asia
        asian_interface = np.zeros(shape, dtype=bool)
        asian_interface[120:230, -81] = True
        settings = replace(settings, feature_px=220)
    land = finished_land(
        domain,
        seed=2,
        settings=settings,
        drawn=drawn,
        outside_land=outside,
        land_interface=asian_interface,
        strait=strait,
        require_strait=True,
        protected_land=protected,
    )
    assert land.landing is not None
    assert not np.any(land.land & (strait == 1))
    assert np.any(land.land & (strait == STRAIT_LANDING))
    if coast == "drawn":
        # A long approach to a fixed drawing broadens before it reaches the main landmass.
        assert np.count_nonzero(land.land[190]) >= 8 * settings.location_px
    elif coast == "asia":
        # A water margin separates the dry land from the artificial northern edge.
        assert np.count_nonzero(land.land[52:72]) < 4 * settings.location_px**2
    else:
        # The generated mainland itself reaches the crossing.
        approach = next(approach for approach in land.approaches if approach.point == land.landing)
        assert np.count_nonzero(approach.path) <= 4 * settings.location_px
    with pytest.raises(ValueError, match="no strait landing"):
        _ = finished_land(
            domain,
            seed=2,
            settings=settings,
            outside_land=protected,
            strait=None,
            require_strait=True,
            protected_land=protected,
        )
