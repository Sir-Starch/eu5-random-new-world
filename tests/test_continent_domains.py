"""The shared canvas preserves land ownership and resolves overlapping coastal domains."""

# NumPy stubs type array comparisons as Any.
# pyright: reportAny=false

from __future__ import annotations

from itertools import combinations
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import numpy as np
import pytest

from rnw.continent_domains import (
    CONTINENTS,
    Domain,
    _coastal_claim,  # pyright: ignore[reportPrivateUsage]
    _coastal_waters,  # pyright: ignore[reportPrivateUsage]
    _cuts_retained_seas,  # pyright: ignore[reportPrivateUsage]
    _iberian_access,  # pyright: ignore[reportPrivateUsage]
    _pacific_islands,  # pyright: ignore[reportPrivateUsage]
    _protected_sea,  # pyright: ignore[reportPrivateUsage]
    _rejoin_fragments,  # pyright: ignore[reportPrivateUsage]
    _released_coasts,  # pyright: ignore[reportPrivateUsage]
    _sighted,  # pyright: ignore[reportPrivateUsage]
    _without_islets,  # pyright: ignore[reportPrivateUsage]
    contact_sizes,
    location_pixels,
    plan_domains,
)
from rnw.eu5_biomes import EQUATOR_ROW, block_features, climate_grid, land_features, latitude_tenths
from rnw.eu5_canvas import CanvasError, select_canvas
from rnw.eu5_map import Eu5Map
from rnw.model import CellClass
from rnw.settings import PRESETS
from rnw.topology import adjacency_lengths, adjacency_pairs, distance_from, unpack_pairs

if TYPE_CHECKING:
    from numpy.typing import NDArray

    from rnw.settings import NewWorldSettings


def test_a_water_pocket_inside_retained_land_is_outside_the_american_claim() -> None:
    marine = np.ones((9, 11), dtype=bool)
    marine[2:7, 2:7] = False
    marine[4, 4] = True
    footprint = np.zeros_like(marine)
    footprint[5, 9] = True
    claimed = marine | footprint
    protected = _coastal_claim(claimed, footprint, marine)
    assert not protected[4, 4]
    assert protected[0, 0]
    assert protected[5, 9]
    assert np.count_nonzero(claimed ^ protected) == 1


def _map() -> Eu5Map:
    labels = np.zeros((400, 800), dtype=np.int32)
    labels[40:350, 190:245] = 1
    labels[70:290, 620:724] = 2
    labels[45:70, 660:715] = 3
    labels[205:228, :42] = 4
    labels[205:228, -25:] = 4
    labels[270:325, 16:108] = 4
    labels[180:188, 695:703] = 5
    return cast(
        "Eu5Map",
        cast(
            "object",
            SimpleNamespace(
                keys=("ocean", "america", "africa", "asia", "oceania", "lake"),
                labels=labels,
                continents=(
                    "pacific_ocean_continent",
                    "america",
                    "africa",
                    "asia",
                    "oceania",
                    "africa",
                ),
                classes=(CellClass.SEA, *(CellClass.LAND for _ in range(4)), CellClass.LAKE),
                ambiguous=np.array([True, False, False, False, False, False]),
            ),
        ),
    )


def _settings(names: tuple[str, ...]) -> dict[str, NewWorldSettings]:
    return {name: PRESETS[CONTINENTS[name].preset].new_world for name in names}


def _in_world(
    domain: Domain, local: NDArray[np.bool_], shape: tuple[int, int]
) -> NDArray[np.bool_]:
    result = np.zeros(shape, dtype=bool)
    for crop, original in domain.spans():
        result[domain.rows, original] = local[:, crop]
    return result


SELECTIONS = tuple(
    names for size in range(1, len(CONTINENTS) + 1) for names in combinations(CONTINENTS, size)
)


@pytest.mark.parametrize("names", SELECTIONS)
def test_all_selections_cover_their_land_once(names: tuple[str, ...]) -> None:
    game = _map()
    labels = game.labels
    domains = plan_domains(game, _settings(names[::-1]))
    assert tuple(domain.continent.key for domain in domains) == names
    owners = np.full(labels.shape, -1, dtype=np.int8)
    for index, domain in enumerate(domains):
        mask = _in_world(domain, domain.mask, labels.shape)
        footprint = _in_world(domain, domain.footprint, labels.shape)
        member = np.array([tag == domain.continent.key for tag in game.continents], dtype=bool)
        assert np.array_equal(footprint, member[labels])
        assert not np.any(footprint & ~mask)
        assert np.all(owners[mask] == -1)
        assert not np.any(mask & (labels == 3))
        if names != ("america",):
            assert not np.any(mask & ~(member[labels] | (labels == 0)))
        owners[mask] = index


def test_original_african_land_interface_and_oceanian_wrap() -> None:
    game = _map()
    africa, oceania = plan_domains(
        game, _settings(("africa", "oceania")), seed=42, require_vanilla_asia_connection=True
    )
    assert africa.vanilla_asia_interface is not None
    interface = _in_world(africa, africa.vanilla_asia_interface, game.labels.shape)
    expected = np.zeros(game.labels.shape, dtype=bool)
    expected[70, 660:715] = True
    assert np.array_equal(interface, expected)
    assert oceania.land_interface is None
    assert oceania.seam is not None
    assert oceania.first_row > 0
    rows = slice(205 - oceania.first_row, 228 - oceania.first_row)
    assert np.all(oceania.footprint[rows, oceania.seam - 1 : oceania.seam + 1])


def test_shared_southern_ocean_and_seeded_african_boundary() -> None:
    game = _map()
    selected = {member: CONTINENTS[member].geography() for member in CONTINENTS}
    america, africa, oceania = plan_domains(game, selected, seed=42, require_asia_connection=True)
    assert africa.join_asia
    assert africa.land_interface is not None
    assert africa.land_interface.any()
    assert oceania.rows.stop == game.labels.shape[0]
    assert oceania.mask[-1].any()
    assert america.shared_ocean
    assert africa.north_water_rows > 0
    plans = plan_domains(game, selected, seed=42)
    assert not plans[1].join_asia
    assert plans[1].land_interface is None


@pytest.mark.parametrize("selected", [("africa",), tuple(CONTINENTS)])
def test_the_african_canvas_reaches_arabia_in_each_connection_mode(
    selected: tuple[str, ...],
) -> None:
    game = _map()
    labels = game.labels.copy()
    labels[70:210, 724:735] = 6
    labels[45:210, 735:755] = 3
    labels[45:70, 715:735] = 3
    source = cast(
        "Eu5Map",
        cast(
            "object",
            SimpleNamespace(
                **(
                    vars(game)
                    | {
                        "keys": (*game.keys, "red_sea"),
                        "areas": ("",) * len(game.keys) + ("red_sea_area",),
                        "labels": labels,
                        "classes": (*game.classes, CellClass.SEA),
                        "continents": (*game.continents, "asia"),
                        "ambiguous": np.append(game.ambiguous, False),
                    }
                )
            ),
        ),
    )
    modes = (
        plan_domains(source, _settings(selected), seed=42),
        plan_domains(source, _settings(selected), seed=42, require_asia_connection=True),
        plan_domains(source, _settings(selected), seed=7, require_vanilla_asia_connection=True),
    )
    optional, required, vanilla = (
        next(domain for domain in domains if domain.continent.key == "africa") for domains in modes
    )
    for domain in (optional, required, vanilla):
        mask = _in_world(domain, domain.mask, labels.shape)
        assert np.all(mask[labels == 6])
        assert not mask[labels == 3].any()
    assert optional.land_interface is None
    assert required.land_interface is not None
    assert vanilla.land_interface is not None
    assert vanilla.vanilla_asia_interface is not None
    variable_shore = _in_world(required, required.land_interface, labels.shape)
    original_border = _in_world(vanilla, vanilla.vanilla_asia_interface, labels.shape)
    extra_shore = _in_world(vanilla, vanilla.land_interface, labels.shape)
    assert np.all(variable_shore[70:210, 734])
    assert np.all(original_border[70, 660:724])
    assert np.any(extra_shore[70:210, 734])
    assert not np.any(extra_shore & original_border)


def test_three_canvases_partition_the_whole_ocean_and_share_borders() -> None:
    game = _map()
    names = tuple(CONTINENTS)
    owner = np.full(game.labels.shape, -1, dtype=np.int32)
    for number, domain in enumerate(plan_domains(game, _settings(names), seed=739)):
        mask = _in_world(domain, domain.mask, game.labels.shape)
        assert np.all(owner[mask] == -1)
        owner[mask] = number
    water = game.labels == 0
    assert np.all(owner[water] >= 0)
    ocean_owner = np.where(water, owner, -1).astype(np.int32)
    pairs = set(unpack_pairs(adjacency_pairs(ocean_owner, wrap_x=True)))
    assert {(0, 1), (0, 2), (1, 2)} <= pairs


def test_africa_claims_no_water_beyond_its_northern_limit() -> None:
    game = _map()
    africa = plan_domains(game, _settings(tuple(CONTINENTS)), seed=739)[1]
    limit = africa.first_row + africa.north_water_rows
    assert limit > 0
    mask = _in_world(africa, africa.mask, game.labels.shape)
    assert mask[limit:].any()
    assert not mask[:limit].any()


def _northern_sea_map() -> tuple[Eu5Map, int, int]:
    """Africa's own sea above its limit beside European land, and another sea to its west."""
    base = _map()
    labels = base.labels.copy()
    labels[5:40, 640:700] = 6
    labels[5:40, 700:760] = 7
    labels[100:140, 560:620] = 8
    game = _with_locations(
        base,
        labels,
        ("northern_sea", CellClass.SEA, "africa"),
        ("european_shore", CellClass.LAND, "europe"),
        ("western_sea", CellClass.SEA, "africa"),
    )
    return game, 6, 8


def test_water_africa_is_denied_above_its_limit_stays_with_the_retained_map() -> None:
    game, north, west = _northern_sea_map()
    owner = _owners(game, tuple(CONTINENTS))
    assert np.all(owner[game.labels == north] == -1)
    assert np.all(owner[game.labels == west] >= 0)


@pytest.mark.parametrize("names", [("oceania",), ("africa", "oceania")])
def test_a_partial_selection_leaves_enclosed_water_to_the_retained_map(
    names: tuple[str, ...],
) -> None:
    game, passage = _passage_map(gap=0)
    owner = _owners(game, names)
    assert np.all(owner[game.labels == passage] == -1)


def test_a_partial_african_world_claims_no_water_beyond_its_limit() -> None:
    game, north, _ = _northern_sea_map()
    owner = _owners(game, ("africa",))
    assert np.all(owner[game.labels == north] == -1)
    assert not (owner[:45] >= 0).any()


def test_vanilla_water_speck_inside_asia_stays_in_the_preserved_canvas() -> None:
    game = _map()
    game.labels[55, 680] = 0
    domains = plan_domains(game, _settings(tuple(CONTINENTS)), seed=739)
    given = [_in_world(domain, domain.mask, game.labels.shape) for domain in domains]
    assert not any(mask[55, 680] for mask in given)


def test_eurasian_canvas_keeps_native_inner_waters_and_leaves_africa_its_shore() -> None:
    game = _map()
    labels = game.labels.copy()
    labels[45:70, 655:660] = 6
    labels[120:170, 610:620] = 7
    game = cast(
        "Eu5Map",
        cast(
            "object",
            SimpleNamespace(
                labels=labels,
                keys=(*game.keys, "eurasian_strait", "african_sea"),
                classes=(*game.classes, CellClass.SEA, CellClass.SEA),
                continents=(*game.continents, "asia", "africa"),
                ambiguous=np.append(game.ambiguous, (False, False)),
            ),
        ),
    )
    domains = plan_domains(game, _settings(tuple(CONTINENTS)), seed=739)
    owner = np.zeros(labels.shape, dtype=np.int8)
    for number, domain in enumerate(domains, 1):
        area = _in_world(domain, domain.mask, labels.shape)
        assert not np.any(owner[area])
        owner[area] = number
    assert np.all(owner[(labels == 3) | (labels == 6)] == 0)
    assert np.all(owner[labels == 7] == 2)
    assert np.all(owner[labels == 0] > 0)


def test_an_islet_of_a_replaced_continent_does_not_punch_a_hole_in_another_canvas() -> None:
    game = _map()
    game.labels[240, 270] = 4
    names = tuple(CONTINENTS)
    domains = plan_domains(game, _settings(names), seed=739)
    given = {
        domain.continent.key: _in_world(domain, domain.mask, game.labels.shape)
        for domain in domains
    }
    assert given["america"][240, 270]
    assert not given["oceania"][240, 270]
    assert not any(domain.groups for domain in domains)


def test_open_ocean_island_enters_placement_inside_its_canvas() -> None:
    game = _map()
    labels = game.labels.copy()
    labels[260:265, 430:435] = 6
    with_island = cast(
        "Eu5Map",
        cast(
            "object",
            SimpleNamespace(
                labels=labels,
                keys=(*game.keys, "island"),
                classes=(*game.classes, CellClass.LAND),
                continents=(*game.continents, "pacific_ocean_continent"),
                ambiguous=np.append(game.ambiguous, False),
            ),
        ),
    )
    domains = plan_domains(with_island, _settings(tuple(CONTINENTS)), seed=739)
    holder = next(domain for domain in domains if domain.groups)
    assert holder.groups[0].locations == (6,)
    points = holder.footprints[0]
    assert points.size == 25
    assert np.all(holder.mask[points.rows, points.columns])


@pytest.mark.parametrize("names", [("america", "africa"), tuple(CONTINENTS)])
def test_replaced_atlantic_islet_leaves_no_hole_or_placement_group(names: tuple[str, ...]) -> None:
    base = _map()
    base.labels[205:209, 585:589] = 6
    game = Eu5Map(
        keys=(*base.keys, "islet"),
        colors=np.arange(7, dtype=np.int64),
        classes=(*base.classes, CellClass.WASTELAND),
        ambiguous=np.append(base.ambiguous, False),
        continents=(*base.continents, "atlantic_ocean_continent"),
        rgb=np.empty((0, 0, 3), dtype=np.uint8),
        labels=base.labels,
        rivers=np.empty((0, 0), dtype=np.uint8),
        locations_chunks=(),
        rivers_chunks=(),
        points=(),
        inputs=(),
    )
    domains = plan_domains(game, _settings(names), seed=739)
    africa = next(domain for domain in domains if domain.continent.key == "africa")
    mask = _in_world(africa, africa.mask, game.labels.shape)
    assert mask[200:215, 580:595].all()
    assert not any(domain.footprints for domain in domains)
    keep = plan_domains(game, _settings(("africa", "oceania")), seed=739)[0]
    assert not _in_world(keep, keep.mask, game.labels.shape)[205:209, 585:589].any()


def _with_locations(
    game: Eu5Map, labels: NDArray[np.int32], *added: tuple[str, CellClass, str]
) -> Eu5Map:
    """The test map with extra locations numbered after the existing ones."""
    return cast(
        "Eu5Map",
        cast(
            "object",
            SimpleNamespace(
                labels=labels,
                keys=(*game.keys, *(key for key, _, _ in added)),
                classes=(*game.classes, *(kind for _, kind, _ in added)),
                continents=(*game.continents, *(name for _, _, name in added)),
                ambiguous=np.append(game.ambiguous, np.zeros(len(added), dtype=bool)),
            ),
        ),
    )


def _owners(game: Eu5Map, selected: tuple[str, ...]) -> NDArray[np.int8]:
    """The canvas of each pixel in order of selection, -1 where the map is retained."""
    owner = np.full(game.labels.shape, -1, dtype=np.int8)
    for number, domain in enumerate(plan_domains(game, _settings(selected), seed=739)):
        owner[_in_world(domain, domain.mask, game.labels.shape)] = number
    return owner


def _passage_map(gap: int) -> tuple[Eu5Map, int]:
    """Two European shores with an open-ocean location in the passage between them."""
    base = _map()
    labels = base.labels.copy()
    labels[330:370, 300 : 330 - gap] = 6
    labels[330:370, 380 + gap : 410] = 7
    labels[330:370, 330:380] = 8
    return (
        _with_locations(
            base,
            labels,
            ("west_shore", CellClass.LAND, "europe"),
            ("east_shore", CellClass.LAND, "europe"),
            ("passage", CellClass.SEA, "atlantic_ocean_continent"),
        ),
        8,
    )


def test_open_water_between_eurasian_shores_stays_retained() -> None:
    game, passage = _passage_map(gap=0)
    owner = _owners(game, tuple(CONTINENTS))
    assert np.all(owner[game.labels == passage] == -1)
    assert owner[310, 355] >= 0
    assert owner[390, 355] >= 0


def test_enclosed_water_detached_from_the_eurasian_map_is_regenerated() -> None:
    game, passage = _passage_map(gap=3)
    owner = _owners(game, tuple(CONTINENTS))
    assert np.all(owner[game.labels == passage] >= 0)


def test_a_sight_line_stops_at_the_land_of_a_generated_continent() -> None:
    target = np.zeros((3, 12), dtype=bool)
    blocking = np.zeros_like(target)
    target[1, 10] = True
    blocking[1, 5] = True
    seen = _sighted(target, blocking, 0, 1, 12)
    assert seen[1, 5:10].all()
    assert not seen[1, :5].any()
    assert not seen[0].any()
    assert _sighted(target, blocking, 0, -1, 12)[1, 11]


def test_a_water_speck_inside_replaced_land_belongs_to_its_canvas() -> None:
    game = _map()
    game.labels[100, 210] = 0
    america = plan_domains(game, _settings(tuple(CONTINENTS)), seed=739)[0]
    assert _in_world(america, america.mask, game.labels.shape)[100, 210]


def _stranded(
    *, solid: tuple[bool, bool, bool]
) -> tuple[NDArray[np.int32], NDArray[np.int8], NDArray[np.int8], NDArray[np.bool_]]:
    labels = np.zeros((2, 16384), dtype=np.int32)
    labels[:, :100] = 1
    labels[1, 200:205] = 2
    claimed = np.where(labels > 0, 0, -1).astype(np.int8)
    connected = claimed.copy()
    connected[0, 50] = -1
    connected[1, 200:205] = -1
    return labels, claimed, connected, np.array(solid, dtype=bool)


def test_a_small_piece_of_replaced_land_cut_off_by_retained_water_stays_out_of_the_canvas() -> None:
    labels, claimed, connected, solid = _stranded(solid=(False, True, True))
    joined = _rejoin_fragments(labels, claimed, connected, solid)
    # The piece of location 1, whose body is in the canvas, is left to the water round it.
    assert joined[0, 50] == -1
    # Location 2 lies wholly there: it is removed whole, so it stays with its canvas.
    assert (joined[1, 200:205] == 0).all()
    assert np.array_equal(joined >= 0, claimed >= 0) is False


def test_a_cut_off_piece_of_water_stays_with_its_canvas() -> None:
    labels, claimed, connected, solid = _stranded(solid=(False, False, False))
    joined = _rejoin_fragments(labels, claimed, connected, solid)
    assert joined[0, 50] == 0
    assert np.array_equal(joined >= 0, claimed >= 0)


def test_a_large_location_stranded_among_retained_waters_is_an_error() -> None:
    labels = np.zeros((2, 16384), dtype=np.int32)
    labels[:, 100:2000] = 2
    claimed = np.where(labels > 0, 1, -1).astype(np.int8)
    with pytest.raises(CanvasError, match="stranded"):
        _ = _rejoin_fragments(
            labels, claimed, np.full_like(claimed, -1), np.array([False, False, True])
        )


def _coasts() -> Eu5Map:
    # Replaced land (africa) in the middle; retained land (asia) at the right edge; sea zones
    # filed under the retained continent wash one or both.
    labels = np.zeros((4, 12), dtype=np.int32)
    labels[:, 4:6] = 1  # africa
    labels[:, 6:8] = 2  # sea that washes only africa
    labels[:, 8:10] = 3  # sea that washes africa through 2 and asia
    labels[:, 10:11] = 4  # asia, with open sea beyond it across the seam
    labels[:, 2:4] = 5  # a sea that washes only africa but is kept for its ships
    return cast(
        "Eu5Map",
        cast(
            "object",
            SimpleNamespace(
                keys=("deep", "africa", "bay", "strait", "asia", "ships"),
                labels=labels,
                continents=("pacific_ocean_continent", "africa", "asia", "asia", "asia", "asia"),
                classes=(
                    CellClass.SEA,
                    CellClass.LAND,
                    CellClass.SEA,
                    CellClass.SEA,
                    CellClass.LAND,
                    CellClass.SEA,
                ),
            ),
        ),
    )


def test_a_kept_coast_that_washes_only_replaced_land_goes_to_the_canvas_that_replaces_it() -> None:
    game = _coasts()
    kept = np.array([False, False, True, True, False, True])
    released = _released_coasts(game, kept, {"africa"}, ())
    # `bay` touches africa and `strait`; `strait` touches `bay` and asia: only `bay` is released,
    # and to africa, the second of the continents.
    assert released.tolist() == [-1, -1, 1, -1, -1, 1]


def test_a_coast_kept_for_its_ships_stays() -> None:
    game = _coasts()
    kept = np.array([False, False, True, True, False, True])
    released = _released_coasts(game, kept, {"africa"}, {"ships"})
    assert released.tolist() == [-1, -1, 1, -1, -1, -1]


def test_a_coast_between_two_replaced_continents_goes_to_the_one_it_touches_most() -> None:
    # africa 1 | bay 3 | oceania 2, and a second africa location beyond the bay; then the same
    # without it, where each continent touches the bay once and the lower number wins.
    labels = np.zeros((2, 12), dtype=np.int32)
    labels[:, 1] = 1
    labels[:, 2] = 3
    labels[:, 3] = 2
    labels[0, 2] = 4
    game = cast(
        "Eu5Map",
        cast(
            "object",
            SimpleNamespace(
                keys=("deep", "africa", "oceania", "bay", "more"),
                labels=labels,
                continents=("pacific_ocean_continent", "africa", "oceania", "asia", "africa"),
                classes=(
                    CellClass.SEA,
                    CellClass.LAND,
                    CellClass.LAND,
                    CellClass.SEA,
                    CellClass.LAND,
                ),
            ),
        ),
    )
    kept = np.array([False, False, False, True, False])
    both = {"africa", "oceania"}
    assert _released_coasts(game, kept, both, ())[3] == 1
    labels[0, 2] = 3
    assert _released_coasts(game, kept, both, ())[3] == 1
    labels[:, 1] = 0
    assert _released_coasts(game, kept, both, ())[3] == 2


def _released_map() -> Eu5Map:
    """The synthetic map with two coastal zones filed under asia beside africa's coast."""
    base = _map()
    labels = base.labels.copy()
    labels[100:140, 724:790] = 6  # washes only africa, and reaches far beyond its water band
    labels[250:285, 724:745] = 7  # washes africa and a retained shore
    labels[250:285, 745:760] = 3
    return cast(
        "Eu5Map",
        cast(
            "object",
            SimpleNamespace(
                keys=(*base.keys, "bay", "gulf"),
                labels=labels,
                continents=(*base.continents, "asia", "asia"),
                classes=(*base.classes, CellClass.SEA, CellClass.SEA),
                ambiguous=np.array([*base.ambiguous.tolist(), False, False]),
            ),
        ),
    )


def test_africa_takes_the_whole_coastal_zone_that_washes_only_its_land() -> None:
    game = _released_map()
    (africa,) = plan_domains(game, _settings(("africa",)))
    mask = _in_world(africa, africa.mask, game.labels.shape)
    assert mask[game.labels == 6].all()
    assert not mask[game.labels == 7].any()
    assert not mask[game.labels == 3].any()


def _islets(*, site: bool = False, neighbour: bool = False) -> tuple[Eu5Map, tuple[Domain, ...]]:
    labels = np.zeros((6, 16384), dtype=np.int32)
    labels[1:5, 100:400] = 1  # the body of location 1, with a wide shelf of water
    labels[2, 9000:9004] = 1  # its stray piece among retained water
    labels[2, 12000:12020] = 2  # location 2, a small island that lies wholly there
    mask = np.zeros(labels.shape, dtype=bool)
    mask[:, 50:2000] = True
    mask[2, 9000:9004] = True
    mask[2, 12000:12020] = True
    footprint = (labels > 0) & mask
    game = cast(
        "Eu5Map",
        cast(
            "object",
            SimpleNamespace(
                keys=("deep", "one", "two"),
                labels=labels,
                continents=("pacific_ocean_continent", "africa", "africa"),
                classes=(CellClass.SEA, CellClass.LAND, CellClass.LAND),
            ),
        ),
    )
    domain = Domain(
        CONTINENTS["africa"],
        0,
        16384,
        mask,
        footprint,
        island_sites=((2, 9001, 1),) if site else (),
    )
    domains = [domain]
    if neighbour:
        # Another canvas touches the small island: together they are no small piece.
        other = np.zeros(labels.shape, dtype=bool)
        other[:, 12020:15000] = True
        domains.append(Domain(CONTINENTS["oceania"], 0, 16384, other, np.zeros_like(other)))
    return game, tuple(domains)


def test_a_small_piece_of_replaced_land_among_retained_water_is_left_out_of_the_canvases() -> None:
    game, domains = _islets()
    (result,) = _without_islets(game, domains)
    assert not result.mask[2, 9000:9004].any()
    assert not result.footprint[2, 9000:9004].any()
    # The small island that lies wholly there goes too, and the main piece stays.
    assert not result.mask[2, 12000:12020].any()
    assert result.mask[:, 50:2000].all()


def test_an_island_site_does_not_keep_a_disconnected_piece_in_the_canvas() -> None:
    game, domains = _islets(site=True)
    (result,) = _without_islets(game, domains)
    assert not result.mask[2, 9000:9004].any()
    assert not result.island_sites
    assert not result.mask[2, 12000:12020].any()


def test_a_piece_that_another_canvas_touches_is_not_a_small_piece() -> None:
    game, domains = _islets(neighbour=True)
    africa, oceania = _without_islets(game, domains)
    assert africa.mask[2, 12000:12020].all()
    assert oceania.mask[:, 12020:15000].all()


def test_canvases_without_small_pieces_are_not_changed() -> None:
    game, (domain,) = _islets()
    domain.mask[2, 9000:9004] = False
    domain.mask[2, 12000:12020] = False
    assert _without_islets(game, (domain,)) == (domain,)


def test_open_pacific_islands_stay_inside_the_existing_oceanian_shelf() -> None:
    labels = np.zeros((128, 512), dtype=np.int32)
    owners = np.full(labels.shape, -1, dtype=np.int8)
    owners[:, 40:110] = 0
    owners[:, :40] = 2
    owners[:, -55:] = 2
    original = owners.copy()
    first = _pacific_islands(
        _map(),
        labels,
        owners,
        np.arange(128, dtype=np.int64),
        np.arange(512, dtype=np.int64),
        step=1,
        seed=17,
    )
    assert len(first) == 3
    assert all(owners[row, col] == 2 for row, col, _ in first)
    assert np.array_equal(owners, original)
    assert not _pacific_islands(
        _map(),
        labels,
        np.minimum(owners, 0),
        np.arange(128, dtype=np.int64),
        np.arange(512, dtype=np.int64),
        step=1,
        seed=17,
    )


def test_an_oceanian_water_zone_can_hold_an_island_group() -> None:
    shape = (128, 512)
    game = cast(
        "Eu5Map",
        cast(
            "object",
            SimpleNamespace(keys=("shelf",), continents=("oceania",), classes=(CellClass.SEA,)),
        ),
    )
    sites = _pacific_islands(
        game,
        np.zeros(shape, dtype=np.int32),
        np.full(shape, 2, dtype=np.int8),
        np.arange(shape[0], dtype=np.int64),
        np.arange(shape[1], dtype=np.int64),
        step=1,
        seed=17,
    )
    assert len(sites) == 3


def test_pacific_islands_keep_away_from_impassable_retained_water() -> None:
    labels = np.zeros((128, 512), dtype=np.int32)
    labels[:, 440:] = 1
    owners = np.full(labels.shape, 2, dtype=np.int8)
    owners[:, 40:110] = 0
    game = cast(
        "Eu5Map",
        cast(
            "object",
            SimpleNamespace(
                keys=("ocean", "shut"),
                continents=("pacific_ocean_continent", "pacific_ocean_continent"),
                classes=(CellClass.SEA, CellClass.SEA),
            ),
        ),
    )
    rows, columns = np.arange(128, dtype=np.int64), np.arange(512, dtype=np.int64)

    regenerated = _pacific_islands(
        game, labels, owners, rows, columns, step=1, seed=17, closed=("shut",)
    )
    assert any(col >= 440 for _, col, _ in regenerated)
    owners[:, 440:] = -1
    retained = _pacific_islands(
        game, labels, owners, rows, columns, step=1, seed=17, closed=("shut",)
    )
    assert retained
    assert all(8 < col < 440 - 9 for _, col, _ in retained)


def test_a_partly_claimed_retained_gulf_keeps_its_whole_shore() -> None:
    labels = np.zeros((20, 24), dtype=np.int32)
    labels[5:15, 10:16] = 1
    labels[5:15, 6:10] = 2
    game = cast(
        "Eu5Map",
        cast(
            "object",
            SimpleNamespace(
                keys=("ocean", "shore", "gulf"),
                labels=labels,
                continents=("indian_ocean_continent", "asia", "asia"),
                classes=(CellClass.SEA, CellClass.LAND, CellClass.SEA),
                ambiguous=np.array([True, False, False]),
            ),
        ),
    )
    claim = np.zeros(labels.shape, dtype=bool)
    claim[5:15, 9] = True
    protected = _protected_sea(game, claim, {"africa": CONTINENTS["africa"].geography()})
    assert protected.tolist() == [False, False, True]


def test_an_unselected_navigational_toll_reserves_its_sea_zone() -> None:
    game = _map()
    settings = {"africa": CONTINENTS["africa"].geography()}
    (domain,) = plan_domains(game, settings, retained_tolls={"ocean"})
    assert np.array_equal(domain.mask, domain.footprint)


def test_america_only_uses_the_current_canvas() -> None:
    game = _map()
    selected = _settings(("america",))
    (domain,) = plan_domains(game, selected)
    expected = select_canvas(game, selected["america"].ocean_band_px, expanded=True)
    assert domain.legacy_canvas is not None
    assert np.array_equal(domain.mask, expected.mask)
    assert domain.spans() == tuple(expected.spans())
    assert [(group.locations, group.zones) for group in domain.legacy_canvas.groups] == [
        (group.locations, group.zones) for group in expected.groups
    ]
    assert np.array_equal(domain.legacy_canvas.removed, expected.removed)


def test_small_islands_do_not_claim_the_full_continental_band() -> None:
    footprint = np.zeros((48, 64), dtype=bool)
    footprint[10:20, 10:20] = True
    footprint[25:27, 40:42] = True
    seas = ~footprint
    seas[23, 13] = False  # A retained location in the large landmass's band.
    coastal = _coastal_waters(footprint, seas, reach=8, island_reach=3, continental_area=64)
    assert coastal[26, 12]
    assert coastal[29, 40]
    assert not coastal[30, 40]
    assert not coastal[23, 13]
    assert not np.any(coastal & footprint)


def test_continents_resolve_their_own_presets() -> None:
    selected = {
        "america": CONTINENTS["america"].geography("wall"),
        "africa": CONTINENTS["africa"].geography("archipelago"),
        "oceania": CONTINENTS["oceania"].geography("supercontinent"),
    }
    assert selected["america"] == PRESETS["wall"].new_world
    assert selected["africa"].land_permille == PRESETS["archipelago"].new_world.land_permille
    assert selected["oceania"].land_permille == PRESETS["supercontinent"].new_world.land_permille
    assert not selected["africa"].expand_oceans
    assert not selected["oceania"].expand_oceans


@pytest.mark.parametrize("name", ["wall", "omerika"])
def test_american_landforms_cannot_be_applied_to_other_continents(name: str) -> None:
    for key in ("africa", "oceania"):
        with pytest.raises(CanvasError, match="American options"):
            _ = CONTINENTS[key].geography(name)
        with pytest.raises(CanvasError, match="American options"):
            _ = plan_domains(_map(), {key: PRESETS[name].new_world})


@pytest.mark.parametrize("names", [(), ("asia",)])
def test_rejects_empty_and_unsupported_selections(names: tuple[str, ...]) -> None:
    selected = dict.fromkeys(names, PRESETS["continents"].new_world)
    with pytest.raises(CanvasError, match="Choose at least one supported continent"):
        _ = plan_domains(_map(), selected)


def test_window_climate_and_cell_size_votes_use_global_latitude() -> None:
    land = np.zeros((64, 64), dtype=bool)
    land[3:12, 5:25] = True
    heights = np.full(land.shape, 7000, dtype=np.int32)
    row0 = EQUATOR_ROW - 256
    grid = climate_grid(~land, heights, seasonal=True, row0=row0)
    points = np.array([[7, 12]], dtype=np.int64)
    cell = land_features(grid, points, np.array([7000], dtype=np.int64))
    assert cell[0, 0] == latitude_tenths(np.array([row0 + points[0, 0]]))[0]
    regional, local = block_features(land, heights, grid)
    legacy, base = block_features(land, heights, climate_grid(~land, heights, seasonal=True))
    assert np.array_equal(regional, legacy)
    assert np.all(local[:, 0] < base[:, 0])


def _iberian_map() -> Eu5Map:
    """The test map with a European peninsula (area ``andalusia_area``) of the region
    ``iberia_region``, a strait west of Africa, an island of that region nearer to Africa than
    the peninsula is, a Portuguese location (area ``north_portugal_area``) of the same peninsula
    that lies as near to Africa, and another European location."""
    base = cast("SimpleNamespace", cast("object", _map()))
    labels = base.labels.copy()
    labels[130:200, 590:604] = 6
    labels[100:130, 560:604] = 7
    labels[140:160, 608:613] = 8
    labels[200:240, 590:604] = 9
    return cast(
        "Eu5Map",
        cast(
            "object",
            SimpleNamespace(
                keys=(*base.keys, "iberia", "france", "balearic", "portugal"),
                labels=labels,
                continents=(*base.continents, "europe", "europe", "europe", "europe"),
                classes=(*base.classes, *(CellClass.LAND,) * 4),
                ambiguous=np.zeros(len(base.keys) + 4, dtype=bool),
                regions=("",) * len(base.keys)
                + ("iberia_region", "france_region", "iberia_region", "iberia_region"),
                areas=("",) * len(base.keys)
                + ("andalusia_area", "paris_area", "balearics_area", "north_portugal_area"),
            ),
        ),
    )


def _africa(game: Eu5Map, *, seed: int | None = 42, mode: str = "off") -> Domain:
    selected = {"africa": CONTINENTS["africa"].geography()}
    return plan_domains(game, selected, seed=seed, iberia_connection=mode)[0]


def test_the_iberian_link_is_off_by_default_and_changes_nothing() -> None:
    game = _iberian_map()
    default, off = _africa(game), _africa(game, mode="off")
    assert not default.join_iberia
    assert default.iberia_interface is None
    assert np.array_equal(default.mask, off.mask)
    assert (default.contact_land is None) == (off.contact_land is None)
    if default.contact_land is not None and off.contact_land is not None:
        assert np.array_equal(default.contact_land, off.contact_land)


def _adjacent(mask: NDArray[np.bool_]) -> NDArray[np.bool_]:
    adjacent = np.zeros_like(mask)
    adjacent[1:] |= mask[:-1]
    adjacent[:-1] |= mask[1:]
    adjacent[:, 1:] |= mask[:, :-1]
    adjacent[:, :-1] |= mask[:, 1:]
    return adjacent


def test_new_iberian_water_keeps_the_whole_approach_clear_of_other_shores() -> None:
    base = np.zeros((80, 80), dtype=bool)
    base[40:] = True
    iberia = np.zeros_like(base)
    iberia[:25, 30:50] = True
    island = np.zeros_like(base)
    island[30:34, 55:60] = True
    water = ~(iberia | island)
    access, landing = _iberian_access(
        base,
        water,
        iberia,
        island,
        np.ones_like(base),
        retained_sea=np.where(water & ~base, 0, -1).astype(np.int32),
        seed=3,
        guard=16,
        gap=1,
    )
    added = access & ~base
    assert np.any(landing & added)
    assert not np.any(added & (distance_from(island, 9, octagonal=True) <= 8))


def test_an_iberian_approach_can_shorten_but_cannot_erase_a_retained_sea_border() -> None:
    waters = np.array([[0, 0, 1, 1], [0, 0, 1, 1]], dtype=np.int32)
    pairs, lengths = adjacency_lengths(waters)
    existing = dict(zip(pairs.tolist(), lengths.tolist(), strict=True))
    sizes = np.bincount(waters.ravel())
    claimed = np.zeros_like(waters, dtype=bool)
    claimed[0, 2] = True
    assert not _cuts_retained_seas(waters[:1], claimed[:1], existing, sizes)
    claimed[1, 2] = True
    assert _cuts_retained_seas(waters, claimed, existing, sizes)
    claimed[:, 3] = True
    assert not _cuts_retained_seas(waters, claimed, existing, sizes)


def test_a_required_iberian_link_picks_different_mainland_shores() -> None:
    game = _iberian_map()
    mainland = np.isin(game.labels, (6, 9))
    touched: set[int] = set()
    for seed in range(12):
        domain = _africa(game, mode="required", seed=seed)
        assert domain.join_iberia
        assert domain.strait is None
        assert domain.iberia_interface is not None
        interface = _in_world(domain, domain.iberia_interface, game.labels.shape)
        assert interface.any()
        assert np.all(_adjacent(mainland)[interface])
        assert not np.any(_adjacent(np.isin(game.labels, (7, 8))) & interface)
        touched.update(key for key in (6, 9) if np.any(interface & _adjacent(game.labels == key)))
    assert touched == {6, 9}


def test_an_allowed_iberian_link_is_drawn_per_seed_and_rules_out_the_strait() -> None:
    game = _iberian_map()
    drawn = [_africa(game, seed=seed, mode="allowed") for seed in range(60)]
    joined = [domain for domain in drawn if domain.join_iberia]
    assert 0 < len(joined) < len(drawn)
    assert all(domain.strait is None for domain in joined)
    assert all(domain.iberia_interface is not None for domain in joined)
    assert all(domain.iberia_interface is None for domain in drawn if not domain.join_iberia)
    # A seed drawn without the link keeps what it had with the option off.
    kept = next(domain for domain in drawn if not domain.join_iberia)
    seed = drawn.index(kept)
    assert np.array_equal(kept.mask, _africa(game, seed=seed, mode="off").mask)


def test_a_forced_iberian_strait_picks_different_mainland_shores() -> None:
    game = _iberian_map()
    mainland = np.isin(game.labels, (6, 9))
    gap = max(1, game.labels.shape[1] * 160 // 16384)
    shore = distance_from(mainland, gap + 1, octagonal=True)
    reached: set[int] = set()
    for seed in range(12):
        domain = _africa(game, seed=seed, mode="strait")
        assert domain.require_strait
        assert not domain.join_iberia
        assert domain.iberia_interface is None
        assert domain.mediterranean_water is None
        assert domain.strait is not None
        assert np.any(domain.strait == 1)
        landing = _in_world(domain, domain.strait == 2, game.labels.shape)
        assert landing.any()
        assert np.all(shore[landing] == gap)
        assert not np.any(landing & _adjacent(np.isin(game.labels, (7, 8))))
        for key in (6, 9):
            near = distance_from(game.labels == key, gap + 1, octagonal=True)
            if np.any(landing & (near == gap)):
                reached.add(key)
        assert domain.protected_land is not None
        assert _in_world(domain, domain.protected_land, game.labels.shape)[mainland].all()
    assert reached == {6, 9}


def test_the_retained_land_beside_a_domain_carries_the_size_of_its_location() -> None:
    """The pixels of the whole retained passable location on each pixel of the retained land that
    the domain meets; nothing for water, for impassable land or for a domain with none."""
    game = _map()
    counts = location_pixels(game)
    assert counts.tolist() == np.bincount(game.labels.ravel(), minlength=6).tolist()
    africa = next(d for d in plan_domains(game, _settings(("africa",))))
    retained = africa.contact_land
    assert retained is not None
    sizes = contact_sizes(game, africa)
    assert sizes is not None
    assert sizes.shape == africa.mask.shape
    assert sizes.dtype == np.int32
    assert np.array_equal(_in_world(africa, retained, game.labels.shape), game.labels == 3)
    assert np.all(sizes[retained] == counts[3])
    assert not np.any(sizes[~retained])
    # Retained land that is not passable has no size to follow.
    classes = list(game.classes)
    classes[3] = CellClass.WASTELAND
    impassable = cast(
        "Eu5Map", cast("object", SimpleNamespace(**{**vars(game), "classes": tuple(classes)}))
    )
    kept = contact_sizes(impassable, africa)
    assert kept is not None
    assert not kept.any()
    america = next(d for d in plan_domains(game, _settings(("america",))))
    assert america.contact_land is None
    assert contact_sizes(game, america) is None


def test_africa_keeps_islands_and_non_target_iberia_protected_and_exposes_mediterranean() -> None:
    """Islands and non-link European mainland stay in ``protected_land`` even when Iberia joins."""
    base = _iberian_map()
    labels = base.labels.copy()
    labels[100:130, 560:590] = 10  # retained European Mediterranean sea beside Iberia/France
    game = cast(
        "Eu5Map",
        cast(
            "object",
            SimpleNamespace(
                **{
                    **vars(base),
                    "keys": (*base.keys, "med_sea"),
                    "continents": (*base.continents, "europe"),
                    "classes": (*base.classes, CellClass.SEA),
                    "ambiguous": np.array([*base.ambiguous, False]),
                    "labels": labels,
                    "regions": (*base.regions, "med_region"),
                    "areas": (
                        "atlantic_sea_area",
                        "america_area",
                        "africa_area",
                        "asia_area",
                        "africa_west_area",
                        "atlantic_south_area",
                        "andalusia_area",
                        "paris_area",
                        "balearics_area",
                        "north_portugal_area",
                        "med_sea_area",
                    ),
                }
            ),
        ),
    )
    selected = {"africa": CONTINENTS["africa"].geography()}
    joined = plan_domains(
        game,
        selected,
        seed=42,
        iberia_connection="required",
        mediterranean=("med_sea_area",),
    )[0]
    assert joined.protected_land is not None
    protected = _in_world(joined, joined.protected_land, game.labels.shape)
    assert protected[game.labels == 8].all()  # Balearics island stays protected
    assert joined.iberia_interface is not None
    joined_shore = _in_world(joined, joined.iberia_interface, game.labels.shape)
    mainland = np.isin(game.labels, (6, 9))
    assert np.any(mainland & ~protected & _adjacent(joined_shore))
    assert protected[mainland & ~_adjacent(joined_shore)].any()
    assert joined.mediterranean_water is not None
    assert np.any(_in_world(joined, joined.mediterranean_water, game.labels.shape))

    strait = plan_domains(
        game,
        selected,
        seed=42,
        iberia_connection="off",
        mediterranean=("med_sea_area",),
    )[0]
    assert strait.mediterranean_water is None
    assert strait.protected_land is not None
    assert _in_world(strait, strait.protected_land, game.labels.shape)[game.labels == 6].all()


def test_a_mainland_wasteland_behind_the_border_is_not_a_protected_shore() -> None:
    """A protected shore keeps water off itself; the impassable inland of the mainland Africa
    joins must not push that water through the border in front of it."""
    base = _map()
    labels = base.labels.copy()
    labels[52:62, 670:705] = 6  # inland of Asia, behind the original border at row 70
    game = cast(
        "Eu5Map",
        cast(
            "object",
            SimpleNamespace(
                **{
                    **vars(base),
                    "keys": (*base.keys, "asian_desert"),
                    "continents": (*base.continents, "asia"),
                    "classes": (*base.classes, CellClass.WASTELAND),
                    "ambiguous": np.array([*base.ambiguous, False]),
                    "labels": labels,
                }
            ),
        ),
    )
    africa = plan_domains(
        game, _settings(("africa",)), seed=42, require_vanilla_asia_connection=True
    )[0]
    assert africa.protected_land is not None
    protected = _in_world(africa, africa.protected_land, game.labels.shape)
    assert not protected[game.labels == 6].any()
