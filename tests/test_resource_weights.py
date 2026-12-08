"""RGO weights change relative placement, preserving vanilla habitat pools and defaults."""

# NumPy's array constructors and comparisons are typed as Any.
# pyright: reportAny=false
# pyright: reportPrivateUsage=false

from __future__ import annotations

from collections import Counter
from dataclasses import replace

import numpy as np
import pytest

from rnw.app import controls, worldcode
from rnw.eu5_biomes import (
    POOL_SCALE,
    Generated,
    VanillaLocations,
    _material_factors,
    _material_keys,
    _pooled,
    _raw_materials,
    _weighted,
)
from rnw.eu5_map import Eu5Map
from rnw.layers import land_key
from rnw.model import CellClass
from rnw.settings import RESOURCE_FIELDS, RESOURCES, ResourceSettings, SettingsError, build_settings


@pytest.mark.parametrize("bad", [-1, 5001, True, 1.5, "1000"])
def test_resource_settings_validate_values_and_unknown_names(bad: object) -> None:
    with pytest.raises(SettingsError):
        _ = build_settings("continents", {"resources": {"maize": bad}})
    with pytest.raises(SettingsError, match="Unknown resources"):
        _ = build_settings("continents", {"resources": {"imaginary": 1000}})


def test_defaults_preserve_documents_and_nondefaults_survive_codes_and_land_grouping() -> None:
    base = build_settings("continents")
    assert "resources" not in base.to_json_data()
    assert build_settings("continents", {"resources": dict.fromkeys(RESOURCE_FIELDS, 1000)}) == base
    changes: dict[str, object] = {"resources": {"maize": 3000, "fish": 0, "iron": 250}}
    code = worldcode.new_code("continents", 42, changes)
    encoded = worldcode.encode(code)
    assert worldcode.format_of(encoded) == 2
    again = worldcode.decode(encoded)
    settings = again.settings()
    assert (settings.resources.maize, settings.resources.fish, settings.resources.iron) == (
        3000,
        0,
        250,
    )
    assert build_settings("continents", settings.to_json_data()) == settings
    assert controls.flat(changes) == (
        {"resources.maize": 3000, "resources.fish": 0, "resources.iron": 250},
        {},
    )
    assert land_key(settings, 42) == land_key(base, 42)
    assert worldcode.rolled(again, "resources").settings().resources == settings.resources
    assert worldcode.with_new_seed(again, 43).settings().resources == settings.resources
    for name in RESOURCE_FIELDS:
        control = controls.BY_KEY[f"resources.{name}"]
        assert control.group == "resources"
        assert (control.low, control.high, control.default("continents")) == (0, 3000, 1000)


def test_integer_weights_keep_defaults_exact_and_scale_each_resource_independently() -> None:
    counts = Counter(maize=4, copper=2, silver=1)
    assert _weighted(counts, 1000) is counts
    assert _weighted(counts, 2000) == Counter(maize=4000, copper=2000, silver=2000)
    assert _weighted(counts, 2000, replace(RESOURCES, maize=3000, copper=0)) == Counter(
        maize=12000, silver=2000
    )
    assert counts == Counter(maize=4, copper=2, silver=1)


def _draw(  # noqa: PLR0913 - a tiny world needs each of its knobs.
    rows: list[tuple[str, str, str, bool]],
    *,
    resources: ResourceSettings = RESOURCES,
    precious: int = 1000,
    coast: bool = False,
    count: int = 6000,
    ground: str = "flatland",
    pooled: bool = False,
) -> tuple[str, ...]:
    # A tiny installed world: each row is one New World land location and its RGO,
    # vegetation, topography and coast; a last Old World rice donor must never be used.
    size = len(rows) + 2
    kinds = (CellClass.SEA, *(CellClass.LAND for _ in range(size - 1)))
    game = Eu5Map(
        keys=tuple(f"loc_{i}" for i in range(size)),
        colors=np.zeros((size, 3), dtype=np.int64),
        classes=kinds,
        ambiguous=np.zeros(size, dtype=bool),
        continents=("", *("america" for _ in rows), "asia"),
        rgb=np.zeros((1, size, 3), dtype=np.uint8),
        labels=np.arange(size, dtype=np.int32)[None, :],
        rivers=np.zeros((1, size), dtype=np.uint8),
        locations_chunks=(),
        rivers_chunks=(),
        points=(),
        inputs=(),
    )
    attributes: list[dict[str, str]] = (
        [dict[str, str]()]
        + [
            {
                "raw_material": material,
                "climate": "temperate",
                "vegetation": vegetation,
                "topography": topography,
            }
            for material, vegetation, topography, _ in rows
        ]
        + [
            {
                "raw_material": "rice",
                "climate": "temperate",
                "vegetation": "grasslands",
                "topography": "flatland",
            }
        ]
    )
    vanilla = VanillaLocations(
        points=np.zeros((size, 2), dtype=np.int64),
        mean_height=np.zeros(size, dtype=np.int64),
        pairs=np.array([i for i, row in enumerate(rows, 1) if row[3]], dtype=np.int64),
    )
    cells = Generated(
        kinds=(
            *(CellClass.LAND for _ in range(count)),
            CellClass.SEA,
            CellClass.LAKE,
            CellClass.WASTELAND,
        ),
        points=np.zeros((count + 3, 2), dtype=np.int64),
        mean_height=np.zeros(count + 3, dtype=np.int64),
        spread=np.zeros(count + 3, dtype=np.int64),
        edges=(),
        coastal=np.full(count + 3, coast, dtype=bool),
    )
    return _raw_materials(
        game,
        attributes=attributes,
        vanilla=vanilla,
        source=np.array([False, *(True for _ in rows), False]),
        cells=cells,
        fields=(
            ["temperate"] * (count + 3),
            ["grasslands"] * (count + 3),
            [ground] * (count + 3),
        ),
        seed=42,
        precious_permille=precious,
        resources=resources,
        pooled=pooled,
    )


def test_sliders_change_relative_frequency_deterministically_without_creating_foreign_rgos() -> (
    None
):
    rows = [("maize", "grasslands", "flatland", False), ("copper", "grasslands", "flatland", False)]
    default = _draw(rows)
    rich = _draw(rows, resources=replace(RESOURCES, maize=3000))
    assert rich == _draw(rows, resources=replace(RESOURCES, maize=3000))
    assert default == _draw(rows, resources=ResourceSettings())
    assert 2800 < default.count("maize") < 3200
    assert 4300 < rich.count("maize") < 4700
    assert set(default) == set(rich) == {"maize", "copper", ""}
    assert default[-3:] == rich[-3:] == ("", "", "")
    assert set(_draw(rows, resources=replace(RESOURCES, maize=0))) == {"copper", ""}


def test_zero_weights_use_coarser_habitats_but_never_cross_the_coast_or_restore_stone() -> None:
    rows = [
        ("maize", "grasslands", "flatland", False),
        ("copper", "grasslands", "hills", False),
        ("fish", "grasslands", "flatland", True),
    ]
    assert set(_draw(rows, resources=replace(RESOURCES, maize=0))) == {"copper", ""}
    assert set(_draw(rows, coast=True)) == {"fish", ""}
    with pytest.raises(SettingsError, match="No enabled raw materials for inland"):
        _ = _draw(rows, resources=replace(RESOURCES, maize=0, copper=0, stone=0))
    with pytest.raises(SettingsError, match="No enabled raw materials for coast"):
        _ = _draw(rows, coast=True, resources=replace(RESOURCES, fish=0))


def test_all_resources_can_be_disabled_in_settings_but_generation_fails_explicitly() -> None:
    settings = build_settings(
        "continents",
        {"new_world": {"precious_permille": 0}, "resources": dict.fromkeys(RESOURCE_FIELDS, 0)},
    )
    with pytest.raises(SettingsError, match="No enabled raw materials"):
        _ = _draw(
            [("stone", "grasslands", "flatland", False)], resources=settings.resources, precious=0
        )


def _rows(*groups: tuple[int, str, str, bool]) -> list[tuple[str, str, str, bool]]:
    # (count, material, topography, coastal) groups of grassland New World locations.
    return [
        (material, "grasslands", topography, coastal)
        for count, material, topography, coastal in groups
        for _ in range(count)
    ]


def test_pooled_small_class_borrows_the_broader_class_instead_of_deciding_alone() -> None:
    # Two hills locations with cocoa used to decide every hills cell; pooled, the 60 flatland
    # locations of the same climate and vegetation stand behind them.
    rows = _rows((2, "cocoa", "hills", False), (60, "maize", "flatland", False))
    assert set(_draw(rows, ground="hills")) == {"cocoa", ""}
    hills = Counter(_draw(rows, ground="hills", pooled=True))
    assert hills["maize"] > 3 * hills["cocoa"] > 0
    assert set(hills) == {"maize", "cocoa", ""}


def test_pooled_large_class_keeps_its_own_mix() -> None:
    rows = _rows(
        (300, "maize", "flatland", False),
        (100, "copper", "flatland", False),
        (20, "silver", "hills", False),
    )
    flat = Counter(_draw(rows, pooled=True))
    land = flat.total() - flat[""]
    assert abs(flat["maize"] * 1000 // land - 714) < 40  # 300 of 420 broader, mostly its own 750
    assert 0 < flat["silver"] < land // 20


def test_pooled_draw_keeps_the_coast_the_weights_and_the_explicit_failure() -> None:
    rows = _rows(
        (40, "maize", "flatland", False),
        (5, "copper", "hills", False),
        (30, "fish", "flatland", True),
    )
    assert "fish" not in _draw(rows, pooled=True)
    assert set(_draw(rows, coast=True, pooled=True)) == {"fish", ""}
    assert set(_draw(rows, pooled=True, resources=replace(RESOURCES, maize=0))) == {"copper", ""}
    pooled = _draw(rows, pooled=True)
    assert pooled == _draw(rows, pooled=True)
    assert pooled[-3:] == ("", "", "")
    with pytest.raises(SettingsError, match="No enabled raw materials for inland"):
        _ = _draw(rows, pooled=True, resources=replace(RESOURCES, maize=0, copper=0))


def test_material_factors_make_vanilla_classes_expect_vanilla_counts() -> None:
    finest = {
        ("t", "grasslands", "hills", "inland"): Counter(cocoa=2),
        ("t", "grasslands", "flatland", "inland"): Counter(maize=50, silver=10),
        ("t", "forest", "flatland", "inland"): Counter(lumber=30, maize=5),
        ("t", "forest", "flatland", "coast"): Counter(fish=20, pearls=1),
    }
    tables: list[dict[tuple[str, ...], Counter[str]]] = [{}, {}, {}, {}]
    for key, counter in finest.items():
        for table, level in zip(tables, _material_keys(*key), strict=True):
            table.setdefault(level, Counter()).update(counter)
    factors = _material_factors(tables)
    expected: dict[str, float] = {}
    target: Counter[str] = Counter()
    for key, counter in finest.items():
        target.update(counter)
        shares = _pooled(tables, _material_keys(*key))
        assert sum(shares.values()) <= POOL_SCALE
        weighed = {name: share * factors[name] for name, share in shares.items()}
        total = sum(weighed.values())
        for name, value in weighed.items():
            expected[name] = expected.get(name, 0.0) + counter.total() * value / total
    for name, count in target.items():
        assert abs(expected[name] - count) < 0.05 * count + 0.05
    assert _pooled(tables, _material_keys("t", "grasslands", "dunes", "inland")) == _pooled(
        tables, _material_keys("t", "grasslands", "nowhere", "inland")
    )


def test_world_resources_and_individual_missing_resources_roundtrip_and_respect_epoch() -> None:
    from rnw import epoch  # noqa: PLC0415
    from rnw.settings import EXTRA_AMERICAN_RESOURCES  # noqa: PLC0415

    plain = build_settings("continents")
    world_pool = build_settings("continents", {"new_world": {"world_resources": 1}})
    assert world_pool.new_world.world_resources == 1
    assert all(getattr(world_pool.resources, name) == 1000 for name in EXTRA_AMERICAN_RESOURCES)
    assert "resources" not in world_pool.to_json_data()
    assert build_settings("continents", world_pool.to_json_data()) == world_pool
    assert land_key(world_pool, 42) == land_key(plain, 42)

    tweaked = build_settings(
        "continents",
        {"new_world": {"world_resources": 1}, "resources": {"wheat": 0, "horses": 2500}},
    )
    assert tweaked.resources.wheat == 0
    assert tweaked.resources.horses == 2500
    assert tweaked.resources.rice == 1000
    assert build_settings("continents", tweaked.to_json_data()) == tweaked
    encoded = worldcode.encode(
        worldcode.new_code(
            "continents",
            42,
            {"new_world": {"world_resources": 1}, "resources": {"wheat": 0, "horses": 2500}},
        )
    )
    assert worldcode.format_of(encoded) == 2
    assert worldcode.decode(encoded).settings() == tweaked

    single = build_settings("continents", {"resources": {"wheat": 1500}})
    assert single.new_world.world_resources == 0
    assert single.resources.wheat == 1500
    assert single.resources.horses == 0
    assert build_settings("continents", single.to_json_data()) == single

    for old_epoch in (epoch.EXTRA_RESOURCES - 1,):
        with pytest.raises(SettingsError, match="epoch 65"):
            _ = build_settings(
                "continents", {"new_world": {"world_resources": 1}}, algorithm=old_epoch
            )
        with pytest.raises(SettingsError, match="epoch 65"):
            _ = build_settings("continents", {"resources": {"wheat": 1000}}, algorithm=old_epoch)


def test_added_non_native_resource_draws_from_matching_global_habitat() -> None:
    # America has temperate grasslands maize; Old World has temperate grasslands wheat (60) and
    # desert sand camels (60). Adding wheat to America puts wheat on temperate grasslands without
    # adding camels to temperate grasslands, and preserves default output when disabled.
    size = 123
    kinds = (CellClass.SEA, *(CellClass.LAND for _ in range(size - 1)))
    continents = ("", *("america" for _ in range(40)), *("asia" for _ in range(82)))
    game = Eu5Map(
        keys=tuple(f"loc_{i}" for i in range(size)),
        colors=np.zeros((size, 3), dtype=np.int64),
        classes=kinds,
        ambiguous=np.zeros(size, dtype=bool),
        continents=continents,
        rgb=np.zeros((1, size, 3), dtype=np.uint8),
        labels=np.arange(size, dtype=np.int32)[None, :],
        rivers=np.zeros((1, size), dtype=np.uint8),
        locations_chunks=(),
        rivers_chunks=(),
        points=(),
        inputs=(),
    )
    attributes: list[dict[str, str]] = [
        {},
        *(
            {
                "raw_material": "maize",
                "climate": "temperate",
                "vegetation": "grasslands",
                "topography": "flatland",
            }
            for _ in range(40)
        ),
        *(
            {
                "raw_material": "wheat",
                "climate": "temperate",
                "vegetation": "grasslands",
                "topography": "flatland",
            }
            for _ in range(41)
        ),
        *(
            {
                "raw_material": "camels",
                "climate": "arid",
                "vegetation": "desert",
                "topography": "flatland",
            }
            for _ in range(41)
        ),
    ]
    vanilla = VanillaLocations(
        points=np.zeros((size, 2), dtype=np.int64),
        mean_height=np.zeros(size, dtype=np.int64),
        pairs=np.zeros((0, 2), dtype=np.int64),
    )
    count = 2000
    cells = Generated(
        kinds=(*(CellClass.LAND for _ in range(count)),),
        points=np.zeros((count, 2), dtype=np.int64),
        mean_height=np.zeros(count, dtype=np.int64),
        spread=np.zeros(count, dtype=np.int64),
        edges=(),
        coastal=np.zeros(count, dtype=bool),
    )
    source = np.array([c == "america" for c in continents], dtype=bool)
    fields = (["temperate"] * count, ["grasslands"] * count, ["flatland"] * count)
    baseline = _raw_materials(
        game,
        attributes=attributes,
        vanilla=vanilla,
        source=source,
        cells=cells,
        fields=fields,
        seed=42,
        pooled=True,
        allow_world=True,
    )
    assert set(baseline) == {"maize"}
    with_wheat = _raw_materials(
        game,
        attributes=attributes,
        vanilla=vanilla,
        source=source,
        cells=cells,
        fields=fields,
        seed=42,
        resources=replace(RESOURCES, wheat=1000),
        pooled=True,
        allow_world=True,
    )
    counts = Counter(with_wheat)
    assert counts["maize"] > 500
    assert counts["wheat"] > 500
    assert counts["camels"] == 0


def test_composed_america_at_earlier_epochs_drops_epoch_65_resource_fields() -> None:
    from rnw import epoch  # noqa: PLC0415
    from rnw.eu5_biomes import MaterialRegion, _regional_materials  # noqa: PLC0415
    from rnw.eu5_nw_export import _american_region_resources  # noqa: PLC0415
    from rnw.settings import EXTRA_AMERICAN_RESOURCES  # noqa: PLC0415

    older = build_settings(
        "continents",
        {"continents": {"america": True, "africa": True}, "resources": {"maize": 1500}},
        algorithm=epoch.EXTRA_RESOURCES - 1,
    )
    american = _american_region_resources(older)
    assert american["maize"] == 1500
    assert not (american.keys() & EXTRA_AMERICAN_RESOURCES)

    # Synthetic check: _regional_materials at allow_world=False accepts the filtered weights
    # when America has only its native ordinary materials (no wheat/camels).
    size = 4
    game = Eu5Map(
        keys=("sea", "am", "af", "old"),
        colors=np.zeros((size, 3), dtype=np.int64),
        classes=(CellClass.SEA, CellClass.LAND, CellClass.LAND, CellClass.LAND),
        ambiguous=np.zeros(size, dtype=bool),
        continents=("", "america", "africa", "asia"),
        rgb=np.zeros((1, size, 3), dtype=np.uint8),
        labels=np.arange(size, dtype=np.int32)[None, :],
        rivers=np.zeros((1, size), dtype=np.uint8),
        locations_chunks=(),
        rivers_chunks=(),
        points=(),
        inputs=(),
    )
    attributes = [
        {},
        {
            "raw_material": "maize",
            "climate": "temperate",
            "vegetation": "grasslands",
            "topography": "flatland",
        },
        {
            "raw_material": "ivory",
            "climate": "tropical",
            "vegetation": "jungle",
            "topography": "flatland",
        },
        {
            "raw_material": "wheat",
            "climate": "temperate",
            "vegetation": "grasslands",
            "topography": "flatland",
        },
    ]
    # Keep only the native ordinary resources present in this synthetic America ("maize").
    narrow = {k: v for k, v in american.items() if k == "maize"}
    assert "maize" in narrow
    cells = Generated(
        kinds=(CellClass.LAND, CellClass.LAND),
        points=np.zeros((2, 2), dtype=np.int64),
        mean_height=np.zeros(2, dtype=np.int64),
        spread=np.zeros(2, dtype=np.int64),
        edges=(),
        coastal=np.zeros(2, dtype=bool),
    )
    vanilla = VanillaLocations(
        points=np.zeros((size, 2), dtype=np.int64),
        mean_height=np.zeros(size, dtype=np.int64),
        pairs=np.zeros((0, 2), dtype=np.int64),
    )
    assert _regional_materials(
        game,
        attributes=attributes,
        vanilla=vanilla,
        cells=cells,
        fields=(["temperate", "tropical"], ["grasslands", "jungle"], ["flatland", "flatland"]),
        regions={
            "america": MaterialRegion(range(1), 17, narrow),
            "africa": MaterialRegion(range(1, 2), 19, {}),
        },
        pooled=True,
        allow_world=False,
    ) == ("maize", "ivory")
    # Current epoch keeps EXTRA_AMERICAN_RESOURCES keys so explicit 0 weights stay honored.
    current = build_settings(
        "continents",
        {"continents": {"america": True, "africa": True}},
        algorithm=epoch.EXTRA_RESOURCES,
    )
    assert _american_region_resources(current).keys() >= EXTRA_AMERICAN_RESOURCES
