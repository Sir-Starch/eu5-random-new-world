"""A continent's land in the shape of a fantasy land, obeying the world type's other settings."""

# pyright: reportAny=false
from __future__ import annotations

import random
from dataclasses import replace
from typing import TYPE_CHECKING, cast

import numpy as np
import pytest

from rnw import fantasy_shape, newworld
from rnw.app import controls, random_types, worldcode
from rnw.app.worldcode import CHANGE_FIELDS, WorldCode, decode, encode
from rnw.epoch import FANTASY_LANDS
from rnw.newworld import land_stage
from rnw.settings import PRESETS, WORLD_TYPES, SettingsError, build_settings, presets_of
from rnw.topology import distance_from

if TYPE_CHECKING:
    from numpy.typing import NDArray

HEIGHT, WIDTH = 1200, 1500
SIDE = 256
FLAT = np.zeros((HEIGHT, WIDTH), dtype=np.int32)  # a relief whose land joins up


def _mask() -> NDArray[np.bool_]:
    """A synthetic fantasy land: a ring open to the east (a great bay) and an island."""
    ys, xs = np.mgrid[:SIDE, :SIDE]
    radius = (ys - 128) ** 2 + (xs - 128) ** 2
    ring = (radius < 90**2) & (radius > 40**2) & ~((xs > 128) & (abs(ys - 128) < 25))
    island = (ys - 30) ** 2 + (xs - 220) ** 2 < 12**2
    return ring | island


@pytest.fixture
def mask(monkeypatch: pytest.MonkeyPatch) -> NDArray[np.bool_]:
    land = _mask()

    def made(_seed: int, *, draft: bool = False, draw: int = 0) -> NDArray[np.bool_]:
        _ = draft, draw
        return land

    monkeypatch.setattr(fantasy_shape, "mask_land", made)
    return land


def _laid_mask(land: NDArray[np.bool_], domain: NDArray[np.bool_], share: int) -> NDArray[np.bool_]:
    """The mask where ``prepare`` lays it, as land and sea on the canvas."""
    signed = fantasy_shape._signed_distance(land, 8)  # pyright: ignore[reportPrivateUsage]
    place = fantasy_shape.place(signed, domain, share)
    laid = fantasy_shape._laid(signed, (HEIGHT, WIDTH), place, 1)  # pyright: ignore[reportPrivateUsage]
    return laid[:HEIGHT, :WIDTH] >= 0


def test_the_setting_is_off_by_default_and_left_out_of_the_document() -> None:
    for preset in PRESETS.values():
        assert preset.new_world.fantasy_permille == 0
        document = cast("dict[str, dict[str, int]]", preset.to_json_data())
        assert "fantasy_permille" not in document["new_world"]
    shaped = build_settings("islands", {"new_world": {"fantasy_permille": 600}})
    document = cast("dict[str, dict[str, int]]", shaped.to_json_data())
    assert document["new_world"]["fantasy_permille"] == 600


def test_each_continent_has_its_own_fantasy_shape() -> None:
    settings = build_settings(
        "continents",
        {"continents": {"africa": {"new_world": {"fantasy_permille": 700}}, "oceania": True}},
    )
    regions = {region.key: region for region in settings.continents.regions}
    assert settings.new_world.fantasy_permille == 0
    assert regions["africa"].new_world.fantasy_permille == 700
    assert regions["oceania"].new_world.fantasy_permille == 0
    assert "fantasy_permille" in cast(
        "dict[str, object]", regions["africa"].document()["new_world"]
    )
    assert "fantasy_permille" not in cast(
        "dict[str, object]", regions["oceania"].document()["new_world"]
    )


def test_a_fantasy_shape_needs_its_epoch_and_the_generators_own_land() -> None:
    with pytest.raises(SettingsError, match="epoch"):
        _ = build_settings(
            "continents", {"new_world": {"fantasy_permille": 500}}, algorithm=FANTASY_LANDS - 1
        )
    with pytest.raises(SettingsError, match="fantasy"):
        _ = build_settings("omerika", {"new_world": {"fantasy_permille": 500}})
    with pytest.raises(SettingsError, match="fantasy"):
        _ = build_settings("wall", {"new_world": {"fantasy_permille": 500}})
    with pytest.raises(SettingsError, match="drawn land mask"):
        _ = build_settings(
            "continents", {"new_world": {"fantasy_permille": 500}, "mask": {"id": 5}}
        )
    with pytest.raises(SettingsError, match="drawn land mask"):
        _ = build_settings(
            "continents",
            {"continents": {"africa": {"new_world": {"fantasy_permille": 500}, "mask": {"id": 5}}}},
        )
    with pytest.raises(SettingsError, match=r"\[0, 1000\]"):
        _ = build_settings("continents", {"new_world": {"fantasy_permille": 1001}})


def test_a_world_code_carries_the_fantasy_shape() -> None:
    first = CHANGE_FIELDS.index("new_world.fantasy_permille")
    assert CHANGE_FIELDS[first : first + 2] == (
        "new_world.fantasy_permille",
        "new_world.fantasy_whole",
    )
    code = WorldCode("archipelago", 42, "1.4.0", {"new_world": {"fantasy_permille": 850}})
    assert decode(encode(code)).settings().new_world.fantasy_permille == 850
    # A compact code: two or three bytes for the change, not a packed document.
    assert worldcode._compact(code.changes or {}) is not None  # pyright: ignore[reportPrivateUsage]


def test_the_control_is_offered_beside_the_land_but_not_to_the_wall_or_omerika() -> None:
    control = controls.BY_KEY["new_world.fantasy_permille"]
    assert control.group == "fantasy"
    assert control.default("continents") == 0
    assert control.allows(1000)
    shown = {
        preset
        for preset in PRESETS
        if controls.visible(control, preset, keeps=False, algorithm=FANTASY_LANDS)
    }
    # The Fantasy world type's land is a fantasy land whole: it takes no Fantasy shape besides.
    assert shown == set(PRESETS) - {"wall", "omerika", "fantasy"} or not fantasy_shape.offered()
    assert not controls.visible(control, "continents", keeps=True, algorithm=FANTASY_LANDS)
    assert not controls.visible(control, "continents", keeps=False, algorithm=FANTASY_LANDS - 1)
    for region in ("africa", "oceania"):
        offered = control in controls.regional_controls(region, algorithm=FANTASY_LANDS)
        assert offered == fantasy_shape.offered()
        assert control not in controls.regional_controls(region, algorithm=FANTASY_LANDS - 1)


def test_the_mask_grows_only_for_more_land_than_its_own() -> None:
    land = _mask()
    domain = np.ones((HEIGHT, WIDTH), dtype=bool)
    signed = fantasy_shape._signed_distance(land, 8)  # pyright: ignore[reportPrivateUsage]
    own = int(land.sum()) * HEIGHT * HEIGHT * 1000 // (SIDE * SIDE * HEIGHT * WIDTH)
    small = fantasy_shape.place(signed, domain, own // 2)
    assert small == fantasy_shape.Placement(HEIGHT // 2, WIDTH // 2, HEIGHT)
    large = fantasy_shape.place(signed, domain, own * 3 // 2)
    assert large.side > HEIGHT
    laid = _laid_mask(land, domain, own * 3 // 2)
    assert int(laid.sum()) * 1000 >= own * 3 // 2 * HEIGHT * WIDTH


def test_the_field_is_the_same_every_time_land_inside_and_sea_outside(
    mask: NDArray[np.bool_],
) -> None:
    domain = np.ones((HEIGHT, WIDTH), dtype=bool)
    settings = replace(PRESETS["continents"].new_world, fantasy_permille=1000)
    first = fantasy_shape.prepare(domain, 7, settings, FLAT)
    again = fantasy_shape.prepare(domain, 7, settings, FLAT)
    assert np.array_equal(first.field, again.field)
    laid = _laid_mask(mask, domain, settings.land_permille)
    step = fantasy_shape.STEP
    samples = first.field[: HEIGHT // step, : WIDTH // step]
    on_grid = laid[::step, ::step][: samples.shape[0], : samples.shape[1]]
    # Far from the coast the field is the full plateau or the full sea floor.
    assert int(samples.max()) == fantasy_shape.GAIN
    assert int(samples.min()) == -fantasy_shape.GAIN
    assert (samples[on_grid] > -fantasy_shape.GAIN).all()
    assert (samples[~on_grid] < fantasy_shape.GAIN).all()
    weaker = fantasy_shape.prepare(domain, 7, replace(settings, fantasy_permille=500), FLAT)
    assert int(weaker.field.max()) == fantasy_shape.GAIN // 4


def test_the_land_takes_the_fantasy_shape_at_the_world_types_land_share(
    mask: NDArray[np.bool_],
) -> None:
    domain = np.ones((HEIGHT, WIDTH), dtype=bool)
    base = PRESETS["continents"].new_world
    plain = land_stage(domain.copy(), 7, base)[0]
    shaped = land_stage(domain.copy(), 7, replace(base, fantasy_permille=1000))[0]
    laid = _laid_mask(mask, domain, base.land_permille)

    def overlap(land: NDArray[np.bool_]) -> int:
        return int((land & laid).sum()) * 1000 // int((land | laid).sum())

    assert overlap(shaped) > 600
    assert overlap(plain) < 400
    # The land share is the world type's, with the shape or without it.
    assert abs(int(shaped.sum()) - int(plain.sum())) * 20 < int(plain.sum())


@pytest.mark.parametrize("seed", [0, 10])
def test_fantasy_shape_concentrates_islands_without_joining_them(seed: int) -> None:
    side, share = 500, PRESETS["archipelago"].new_world.land_permille
    domain = np.ones((side, side), dtype=bool)
    # Fine relief: at its own share its land is a scatter of islands.
    relief = newworld._field(  # pyright: ignore[reportPrivateUsage]
        seed, "test", shape=(side, side), period=32, octaves=3, persistence_permille=500
    )
    signed = fantasy_shape._signed_distance(_mask(), 8)  # pyright: ignore[reportPrivateUsage]
    placement = fantasy_shape.place(signed, domain, share)
    plateau = fantasy_shape._plateau(relief, domain, signed, placement, share)  # pyright: ignore[reportPrivateUsage]
    assert 0 < plateau < fantasy_shape.GAIN
    laid = fantasy_shape._laid(signed, (side, side), placement, 1)[:side, :side]  # pyright: ignore[reportPrivateUsage]
    unit = fantasy_shape._unit(laid)  # pyright: ignore[reportPrivateUsage]
    density = relief + unit * plateau // 1000
    land = density >= fantasy_shape._top(density.ravel(), share)  # pyright: ignore[reportPrivateUsage]
    largest = fantasy_shape._largest(land)  # pyright: ignore[reportPrivateUsage]
    total = int(np.count_nonzero(land))
    assert largest * 100 < total * 42
    assert int(np.count_nonzero(land & (unit > 0))) * 100 > total * 80


def test_a_required_shore_does_not_override_a_strong_fantasy_shape(
    mask: NDArray[np.bool_],
) -> None:
    domain = np.zeros((HEIGHT, WIDTH), dtype=bool)
    domain[40:-40, 40:-100] = True
    shore = np.zeros_like(domain)
    shore[550:650, -101] = True
    retained = np.zeros_like(domain)
    retained[550:650, -100:] = True
    settings = replace(PRESETS["supercontinent"].new_world, feature_px=500, location_px=14)
    plain = land_stage(domain, 2, settings, sites=(shore,), retained=retained)[0]
    shaped = land_stage(
        domain, 2, replace(settings, fantasy_permille=980), sites=(shore,), retained=retained
    )[0]
    laid = _laid_mask(mask, domain, settings.land_permille) & domain
    assert int(np.count_nonzero(shaped & laid)) * 100 > 45 * int(np.count_nonzero(shaped | laid))
    assert np.any(shaped & shore)
    assert abs(int(shaped.sum()) - int(plain.sum())) * 20 < int(plain.sum())


def _laid_whole(
    land: NDArray[np.bool_], shape: tuple[int, int], placed: fantasy_shape.Placement
) -> NDArray[np.bool_]:
    signed = fantasy_shape._signed_distance(land, 2)  # pyright: ignore[reportPrivateUsage]
    return fantasy_shape._laid_land(signed, shape, placed)  # pyright: ignore[reportPrivateUsage]


def _room(height: int, width: int) -> NDArray[np.bool_]:
    """A continent's area with an old world's coast on its west: blocked where it is not."""
    rows, columns = np.mgrid[:height, :width]
    blocked = columns < 150 + 40 * np.sin(rows / 37)
    blocked[:, -1] = True
    return blocked


def test_the_fantasy_world_type_is_the_fantasy_land_whole() -> None:
    preset = PRESETS["fantasy"]
    assert preset.new_world.fantasy_whole == 1
    assert preset.new_world.fantasy_permille == 0
    assert worldcode.PRESET_IDS["fantasy"] == 8
    assert "fantasy" in presets_of(FANTASY_LANDS)
    assert "fantasy" not in presets_of(FANTASY_LANDS - 1)
    with pytest.raises(SettingsError, match="epoch"):
        _ = build_settings("fantasy", algorithm=FANTASY_LANDS - 1)
    with pytest.raises(SettingsError, match="no Fantasy shape"):
        _ = build_settings("fantasy", {"new_world": {"fantasy_permille": 500}})
    code = WorldCode("fantasy", 42, "1.4.0", {})
    assert decode(encode(code)).settings().new_world.fantasy_whole == 1
    # Every other world type leaves the field out of its document, so its codes are unchanged.
    for name, other in PRESETS.items():
        document = cast("dict[str, dict[str, int]]", other.to_json_data())
        assert ("fantasy_whole" in document["new_world"]) == (name == "fantasy")


def test_a_fitted_land_lies_whole_a_margin_inside_its_area() -> None:
    height, width, margin = 500, 900, 12
    blocked = _room(height, width)
    land = _mask()
    placed = fantasy_shape.fit(blocked, land, margin=margin)
    laid = _laid_whole(land, (height, width), placed)
    assert laid.any()
    rows, columns = np.nonzero(laid)
    # The canvas's frame is an edge too: the land keeps its margin from it as from the area's.
    frame = np.minimum(
        np.minimum(rows, height - 1 - rows), np.minimum(columns, width - 1 - columns)
    )
    edge = np.minimum(distance_from(blocked, 4 * margin, octagonal=True)[laid], frame)
    assert int(edge.min()) > margin
    # As large as the area allows: the land comes close to its edge somewhere.
    assert int(edge.min()) < 3 * margin
    assert int(rows.max() - rows.min()) > height * 7 // 10


def test_a_fitted_land_holds_no_more_than_its_share_and_a_land_that_fits_nowhere_is_refused() -> (
    None
):
    height, width = 500, 900
    blocked = _room(height, width)
    land = _mask()
    free = fantasy_shape.fit(blocked, land)
    most = int(np.count_nonzero(_laid_whole(land, (height, width), free))) // 3
    capped = fantasy_shape.fit(blocked, land, most_px=most)
    assert capped.side < free.side
    held = int(np.count_nonzero(_laid_whole(land, (height, width), capped)))
    assert most * 9 // 10 < held <= most * 21 // 20
    closed = np.ones((height, width), dtype=bool)
    closed[200:210, 400:410] = False
    with pytest.raises(fantasy_shape.FantasyShapeError, match="does not fit inside"):
        _ = fantasy_shape.fit(closed, land, margin=12)


def _shore_site(blocked: NDArray[np.bool_], rows: slice) -> NDArray[np.bool_]:
    """The open pixels beside the blocked area in ``rows``: a shore that land must meet."""
    beside = distance_from(blocked, 2, octagonal=True) == 1
    site = np.zeros_like(blocked)
    site[rows] = beside[rows] & ~blocked[rows]
    return site


def test_a_land_that_must_meet_a_shore_lies_against_it_and_keeps_its_margin_elsewhere() -> None:
    height, width, margin = 500, 900, 12
    blocked = _room(height, width)
    land = _mask()
    site = _shore_site(blocked, slice(380, 420))
    free = fantasy_shape.fit(blocked, land, margin=margin)
    placed = fantasy_shape.fit(blocked, land, margin=margin, sites=[site], open_px=260)
    gap_free = int(
        distance_from(_laid_whole(land, (height, width), free) & ~blocked, 900)[site].min()
    )
    laid = _laid_whole(land, (height, width), placed) & ~blocked
    gap = int(distance_from(laid, 900)[site].min())
    assert gap <= margin
    assert gap < gap_free
    # Beyond the reach of the site the land keeps off the shore as it does without one.
    far = distance_from(site, 400, octagonal=True) > 260 + 40
    rows, columns = np.nonzero(laid & far)
    edge = distance_from(blocked, 4 * margin, octagonal=True)[rows, columns]
    assert int(edge.min()) > margin


def test_a_land_that_cannot_meet_its_shore_is_laid_where_it_fits() -> None:
    height, width, margin = 500, 900, 12
    blocked = _room(height, width)
    land = _mask()
    # a site on the canvas's frame, where no part of a land can stand clear of it
    frame = np.zeros_like(blocked)
    frame[2, 400:450] = True
    placed = fantasy_shape.fit(blocked, land, margin=margin, sites=[frame], open_px=40)
    assert placed == fantasy_shape.fit(blocked, land, margin=margin)


def test_the_fantasy_world_types_land_is_the_fantasy_land_uncut(
    mask: NDArray[np.bool_],
) -> None:
    domain = _room(HEIGHT, WIDTH)
    domain = ~domain
    settings = PRESETS["fantasy"].new_world
    land = land_stage(domain.copy(), 7, settings)[0]
    whole = fantasy_shape.whole_land(domain, 7, settings)
    assert np.array_equal(whole, fantasy_shape.whole_land(domain, 7, settings))
    guard = ~domain
    guard[:, [0, -1]] = True
    margin = settings.coast_margin_px
    near = distance_from(guard, margin + 1, octagonal=True) <= margin
    assert not (whole & near).any()
    # The land is the fantasy land: only specks and straits narrower than a location go.
    assert int(np.count_nonzero(land & ~whole)) == 0
    assert int(np.count_nonzero(whole & ~land)) * 100 < int(np.count_nonzero(whole))
    assert (
        int(np.count_nonzero(land)) * 1000 <= int(np.count_nonzero(domain)) * settings.land_permille
    )
    _ = mask


def test_the_fantasy_world_type_hides_what_does_not_shape_its_land() -> None:
    hidden = {
        key
        for key, control in controls.BY_KEY.items()
        if not controls.type_shows(control, "fantasy")
    }
    assert hidden >= {
        "new_world.land_permille",
        "new_world.centre_permille",
        "new_world.feature_px",
        "new_world.persistence_permille",
        "new_world.octaves",
        "new_world.fantasy_permille",
    }
    land = controls.BY_KEY["new_world.land_permille"]
    assert not controls.visible(land, "fantasy", keeps=False)
    assert controls.visible(land, "continents", keeps=False)
    assert not controls.quick_shown("land", "fantasy")
    assert controls.quick_shown("land", "continents")
    assert not controls.quick_shown("land", "continents", keeps=True)
    assert "fantasy" not in controls.offered_types(WORLD_TYPES, FANTASY_LANDS - 1)
    assert ("fantasy" in controls.offered_types(WORLD_TYPES)) == fantasy_shape.offered()


def test_a_random_world_never_draws_the_fantasy_world_type() -> None:
    assert "fantasy" not in random_types.DRAWN_TYPES
    assert set(random_types.DRAWN_TYPES) == set(WORLD_TYPES) - {"fantasy"}
    source = random.Random(5)  # noqa: S311 - a reproducible draw, not a secret
    for _ in range(300):
        preset, _changes = random_types.draw(random_types.RANDOM, source)
        assert preset != "fantasy"


def test_a_whole_continent_is_the_first_draw_that_stands_clear_of_its_pictures_edge(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clear = _mask()
    cut = clear.copy()
    cut[-3:, 100:160] = True  # land that runs off the bottom of the network's picture
    assert fantasy_shape.clear_of_frame(clear, fantasy_shape.FRAME_CLEAR)
    assert not fantasy_shape.clear_of_frame(cut, 1)
    asked: list[tuple[int, bool]] = []

    def made(_seed: int, *, draft: bool = False, draw: int = 0) -> NDArray[np.bool_]:
        asked.append((draw, draft))
        return cut if draw < 2 else clear

    monkeypatch.setattr(fantasy_shape, "mask_land", made)
    assert fantasy_shape.whole_draw(7) == 2
    domain = np.ones((HEIGHT, WIDTH), dtype=bool)
    asked.clear()
    laid = fantasy_shape.whole_land(domain, 7, PRESETS["fantasy"].new_world)
    assert laid.any()
    assert asked[-1] == (2, False)
    assert fantasy_shape.model_seed(7, 2) not in {
        fantasy_shape.model_seed(7),
        fantasy_shape.model_seed(7, 1),
    }

    # A draft clear of its edge whose full picture still reaches it fails loudly.
    def refined(_seed: int, *, draft: bool = False, draw: int = 0) -> NDArray[np.bool_]:
        _ = draw
        return clear if draft else cut

    monkeypatch.setattr(fantasy_shape, "mask_land", refined)
    with pytest.raises(fantasy_shape.FantasyShapeError, match="clips the edge"):
        _ = fantasy_shape.whole_land(domain, 7, PRESETS["fantasy"].new_world)

    # Every draw cut: refused, never laid cut.
    def always_cut(_seed: int, *, draft: bool = False, draw: int = 0) -> NDArray[np.bool_]:
        _ = draft, draw
        return cut

    monkeypatch.setattr(fantasy_shape, "mask_land", always_cut)
    with pytest.raises(fantasy_shape.FantasyShapeError, match="clips the edge"):
        _ = fantasy_shape.whole_draw(7)


def test_a_whole_continent_meets_its_shore_beside_a_protected_one(
    mask: NDArray[np.bool_],
) -> None:
    """A protected coast beside the shore to meet is trimmed off the land afterwards; it does not
    send the land to the far side of its area."""
    _ = mask
    domain = ~_room(HEIGHT, WIDTH)
    site = _shore_site(~domain, slice(900, 940))
    protected = np.zeros_like(domain)
    protected[940:1000] = ~domain[940:1000]
    settings = PRESETS["fantasy"].new_world
    land = land_stage(domain.copy(), 7, settings, sites=[site], protected_land=protected)[0]
    margin = settings.coast_margin_px
    assert int(distance_from(land, WIDTH, octagonal=True)[site].min()) <= 2 * margin
    assert int(distance_from(protected, 4 * margin, octagonal=True)[land].min()) >= margin


@pytest.mark.usefixtures("mask")
def test_required_links_keep_fantasy_outline_and_avoid_straight_coast_cuts() -> None:
    domain = np.zeros_like(FLAT, dtype=bool)
    domain[170:1130, 130:1380] = True
    # A scalloped generation boundary above the land that is too narrow for a natural coast.
    domain[90:170, 410:720] = True
    domain[120:170, 790:990] = True
    retained = np.zeros_like(domain)
    retained[230:350, 50:130] = True
    retained[230:350, 1380:1450] = True
    west = np.zeros_like(domain)
    west[260:320, 130] = True
    east = np.zeros_like(domain)
    east[260:320, 1379] = True
    settings = replace(
        PRESETS["supercontinent"].new_world,
        land_permille=600,
        location_px=32,
        coast_margin_px=20,
        feature_px=460,
        min_island_px=60,
        min_lake_px=40,
        min_cell_px=40,
        min_sea_cell_px=120,
        fantasy_permille=916,
    )
    world = newworld.finished_land(
        domain,
        seed=3,
        settings=settings,
        outside_land=retained,
        land_interface=east,
        iberia_interface=west,
    )
    assert np.any(world.land & west)
    assert np.any(world.land & east)
    assert len(world.approaches) == 2

    # A straight terrain cut across the scalloped ceiling would run for hundreds of pixels.
    # Measure only generated sea-facing edges so the deliberate dry contacts do not count.
    for land, existing in ((world.land, retained), (world.land.T, retained.T)):
        coast = (land[:-1] != land[1:]) & ~(existing[:-1] | existing[1:])
        changes = np.diff(np.pad(coast.astype(np.int8), ((0, 0), (1, 1))), axis=1)
        runs = np.where(changes == -1)[1] - np.where(changes == 1)[1]
        assert int(runs.max()) < 4 * settings.location_px
    field, _ = fantasy_shape.prepare_coast(domain, 3, settings, FLAT, [east, west])
    stride = fantasy_shape.STEP
    actual = world.land[::stride, ::stride]
    outline = field.field[: actual.shape[0], : actual.shape[1]] > 0
    noise = newworld.finished_land(
        domain,
        seed=3,
        settings=replace(settings, fantasy_permille=0),
        outside_land=retained,
        land_interface=east,
        iberia_interface=west,
    ).land[::stride, ::stride]
    overlap = np.count_nonzero(actual & outline)
    assert overlap > np.count_nonzero(outline) * 0.85
    assert overlap / np.count_nonzero(actual | outline) > (
        np.count_nonzero(noise & outline) / np.count_nonzero(noise | outline) + 0.1
    )


@pytest.mark.usefixtures("mask")
def test_the_fantasy_coastal_gradient_extends_across_the_masks_original_frame(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    domain = np.ones_like(FLAT, dtype=bool)
    settings = replace(
        PRESETS["supercontinent"].new_world,
        location_px=32,
        fantasy_permille=916,
    )
    placement = fantasy_shape.Placement(600, 750, 800)

    def fixed(_domain: object, _land: object, **_kwargs: object) -> fantasy_shape.Placement:
        return placement

    monkeypatch.setattr(fantasy_shape, "fit", fixed)
    field, _ = fantasy_shape.prepare_coast(domain, 3, settings, FLAT, [])
    frame = (placement.column + placement.side // 2) // fantasy_shape.STEP
    assert np.abs(np.diff(field.field[:, frame - 2 : frame + 3], axis=1)).max() < 4000
