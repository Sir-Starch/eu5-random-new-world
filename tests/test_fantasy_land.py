"""Fantasy lands: the cascade's networks, on a tiny model with random weights (never the
trained one), and the editor's task that writes one."""

# NumPy stubs type array arithmetic and indexing as Any.
# pyright: reportAny=false

from __future__ import annotations

import dataclasses
import hashlib
import itertools
import json
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import pytest
from PIL import Image

from rnw import fantasy_land, fantasy_shape
from rnw.app.discovery import Environment
from rnw.fantasy_land import FantasyError, Stage
from rnw.gui.controller import FANTASY_FOLDER, Controller, Phase, Task
from tests.reference import fantasy as reference

if TYPE_CHECKING:
    from numpy.typing import NDArray

# Not a multiple of the networks' halvings: the last stage is made larger and cut back.
SIDE = 9
WEIGHT_SCALE = 0.3
# GitHub warns of a file over 50 MiB.
GITHUB_WARNING_BYTES = 50 << 20


def _stages() -> tuple[Stage, ...]:
    first = Stage(
        name="first",
        size=4,
        below=0,
        channels=(4, 8),
        attention_at=4,
        trained_size=4,
        blocks=1,
        steps=3,
        heun=True,
        below_noise=0.0,
        start=1.0,
    )
    last = Stage(
        name="last",
        size=SIDE,
        below=4,
        channels=(4, 8),
        attention_at=0,
        trained_size=8,
        blocks=1,
        steps=2,
        heun=False,
        below_noise=0.1,
        start=0.5,
    )
    return first, last


def _config(
    stages: tuple[Stage, ...], *, format_: int = fantasy_land.MODEL_FORMAT
) -> dict[str, object]:
    return {
        "format": format_,
        "side": SIDE,
        "stages": [
            {
                "name": stage.name,
                "size": stage.size,
                "below": stage.below,
                "channels": list(stage.channels),
                "attention_at": stage.attention_at,
                "trained_size": stage.trained_size,
                "blocks": stage.blocks,
                "steps": stage.steps,
                "heun": stage.heun,
                "below_noise": stage.below_noise,
                "start": stage.start,
            }
            for stage in stages
        ],
    }


def _weights(wrong: str = "") -> dict[str, NDArray[np.generic]]:
    rng = np.random.default_rng(1)
    arrays: dict[str, NDArray[np.generic]] = {}
    for stage in _stages():
        for name, shape in fantasy_land.shapes(stage).items():
            held = (shape[0] + 1, *shape[1:]) if name == wrong else shape
            arrays[f"{stage.name}/{name}"] = (rng.standard_normal(held) * WEIGHT_SCALE).astype(
                np.float16
            )
    return arrays


def _model_parts(*, format_: int = fantasy_land.MODEL_FORMAT, wrong: str = "") -> list[bytes]:
    return fantasy_land.pack(_config(_stages(), format_=format_), _weights(wrong))


def test_a_mask_is_a_grey_picture_of_the_models_side() -> None:
    mask = fantasy_land.make(fantasy_land.read(*_model_parts()), 3)
    assert mask.shape == (SIDE, SIDE)
    assert mask.dtype == np.uint8


def test_the_seed_alone_decides_the_mask() -> None:
    model = fantasy_land.read(*_model_parts())
    first = fantasy_land.make(model, 3)
    np.testing.assert_array_equal(first, fantasy_land.make(model, 3))
    assert not np.array_equal(first, fantasy_land.make(model, 4))


def test_progress_grows_to_the_whole_and_can_stop_the_work() -> None:
    model = fantasy_land.read(*_model_parts())
    shares: list[float] = []
    _ = fantasy_land.make(model, 3, tick=shares.append)
    # Three Heun steps are five calls and two Euler steps two, each heard after every layer: the
    # stem, the network's layers and the output.
    stages = model.stages
    layers = [sum(map(len, fantasy_land._layers(stage))) + 2 for stage in stages]  # pyright: ignore[reportPrivateUsage] - the network's own
    assert len(shares) == 5 * layers[0] + 2 * layers[1]
    assert shares == sorted(shares)
    assert shares[-1] == pytest.approx(1.0)

    class StopError(Exception):
        pass

    def stop(_share: float) -> None:
        raise StopError

    with pytest.raises(StopError):
        _ = fantasy_land.make(model, 3, tick=stop)


def test_a_model_of_another_format_or_other_weights_is_refused() -> None:
    with pytest.raises(FantasyError, match="format"):
        _ = fantasy_land.read(*_model_parts(format_=fantasy_land.MODEL_FORMAT + 1))
    with pytest.raises(FantasyError, match="first"):
        _ = fantasy_land.read(*_model_parts(wrong="down.0.residual.conv1.weight"))


def test_a_model_in_several_parts_reads_as_one_and_needs_all_of_them(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    whole = fantasy_land.read(*_model_parts())
    monkeypatch.setattr(fantasy_land, "PART_BYTES", 8000)
    parts = _model_parts()
    assert len(parts) > 2
    split = fantasy_land.read(*parts)
    assert split.stages == whole.stages
    for stage in whole.stages:
        for name, array in whole.weights[stage.name].items():
            np.testing.assert_array_equal(split.weights[stage.name][name], array)
    with pytest.raises(FantasyError, match="parts"):
        _ = fantasy_land.read(*parts[:-1])
    with pytest.raises(FantasyError, match="settings"):
        _ = fantasy_land.read(*parts, parts[0])


def test_the_packaged_model_is_in_parts_git_and_github_take() -> None:
    # GitHub refuses files over 100 MB and warns over 50 MB; read only the settings here.
    folder = Path(fantasy_land.__file__).parent / "models"
    names = sorted(path.name for path in folder.iterdir())
    assert names == [fantasy_land.MODEL_PART.format(index) for index in range(len(names))]
    assert all((folder / name).stat().st_size < GITHUB_WARNING_BYTES for name in names)
    with np.load(folder / names[0], allow_pickle=False) as found:
        config = json.loads(bytes(found["config"]).decode("utf-8"))
    assert config["parts"] == len(names)
    assert config["format"] == fantasy_land.MODEL_FORMAT
    assert fantasy_land.available()


# The packaged model's first two stages from seed 1, as the kernels make them on every system,
# processor with fused multiply-adds and number of threads (a world with a fantasy land depends
# on every bit; CI runs this on Linux and Windows).
GOLDEN_LEVELS: tuple[str, ...] = (
    "2e4752dcf6162c4edfc0fa5eb7fc700e14f9fbfd067eca68869170c157c654d6",
    "49acb191f9bbd377417250df47803f00953a4d6f7ab092567eb5e351944edc33",
)


def test_the_packaged_model_makes_the_same_masks_everywhere() -> None:
    model = fantasy_land.read()
    short = dataclasses.replace(model, side=model.stages[1].size, stages=model.stages[:2])
    levels: list[NDArray[np.uint8]] = []
    _ = fantasy_land.make(short, 1, levels=levels)
    found = tuple(hashlib.sha256(level.tobytes()).hexdigest() for level in levels)
    assert found == GOLDEN_LEVELS


def test_enlarging_interpolates_between_pixel_centres() -> None:
    # As torch's bilinear interpolation without aligned corners: a linear picture stays linear
    # inside, and the edge pixels keep their value.
    picture = np.array([[0, 1], [2, 3]], dtype=np.float32)
    along = np.array([0, 0.25, 0.75, 1], dtype=np.float32)
    expected = 2 * along[:, None] + along[None, :]
    np.testing.assert_allclose(fantasy_land.enlarge(picture, 4), expected, atol=1e-6)


def _direct(
    x: NDArray[np.float32], weight: NDArray[np.float32], stride: int
) -> NDArray[np.float64]:
    """A convolution of 3 px with a zero border, pixel by pixel (``weight``: out, in, 3, 3)."""
    height, width, _ = x.shape
    padded = np.pad(x.astype(np.float64), ((1, 1), (1, 1), (0, 0)))
    out = np.zeros((height // stride, width // stride, weight.shape[0]))
    for y, z in itertools.product(range(height // stride), range(width // stride)):
        window = padded[stride * y : stride * y + 3, stride * z : stride * z + 3]
        out[y, z] = np.einsum("hwc,ochw->o", window, weight)
    return out


def _network(seed: int) -> tuple[fantasy_land.Network, dict[str, NDArray[np.float32]]]:
    rng = np.random.default_rng(seed)
    stage = _stages()[1]
    weights = {
        name: rng.standard_normal(shape).astype(np.float32)
        for name, shape in fantasy_land.shapes(stage).items()
    }
    return fantasy_land.Network(stage, weights), weights


def _strip_weight(weight: NDArray[np.float32]) -> NDArray[np.float32]:
    """(out, in, 3, 3) as the rows of the gathered taps: (9 in, out)."""
    return weight.transpose(2, 3, 1, 0).reshape(-1, weight.shape[0])


@pytest.mark.parametrize("stride", [1, 2])
def test_the_reference_convolution_is_one_pixel_by_pixel(stride: int) -> None:
    _, weights = _network(2)
    x = np.random.default_rng(3).standard_normal((10, 12, 4)).astype(np.float32)
    weight = weights["down.0.residual.conv1.weight"]
    found = reference.convolution(x, _strip_weight(weight), np.zeros(4, np.float32), stride=stride)
    np.testing.assert_allclose(found, _direct(x, weight, stride), rtol=1e-4, atol=1e-4)


@pytest.mark.parametrize(("stride", "doubled"), [(1, False), (2, False), (1, True)])
def test_a_convolution_in_strips_equals_the_reference(
    stride: int, *, doubled: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    network, weights = _network(2)
    rng = np.random.default_rng(4)
    x = rng.standard_normal((5, 6, 4)).astype(np.float32)
    kept = rng.standard_normal((5 * (1 + doubled) // stride, 6 * (1 + doubled) // stride, 4))
    # A strip of one or two rows: every border between strips is crossed.
    monkeypatch.setattr(fantasy_land, "STRIP_FLOATS", 9 * 4 * 12 * 2)
    name = "down.0.residual.conv1"
    found = network._conv(  # pyright: ignore[reportPrivateUsage] - the kernel itself
        name, x, stride=stride, doubled=doubled, residual=kept.astype(np.float32)
    )
    weight, bias = _strip_weight(weights[f"{name}.weight"]), weights[f"{name}.bias"]
    expected = reference.convolution(x, weight, bias, stride=stride, doubled=doubled) + kept
    np.testing.assert_allclose(found, expected, rtol=1e-5, atol=1e-5)


def test_normalising_joined_parts_equals_the_reference() -> None:
    network, weights = _network(5)
    rng = np.random.default_rng(6)
    # The first block on the way up joins 8 channels of the picture and 8 kept on the way down.
    parts = (
        (rng.standard_normal((6, 7, 8)) * 3 + 1).astype(np.float32),
        rng.standard_normal((6, 7, 8)).astype(np.float32),
    )
    joined = np.concatenate(parts, axis=2)
    name = "up.0.residual.norm1"
    modulation = rng.standard_normal(32).astype(np.float32)
    found = network._normed(name, parts, silu=True, modulation=modulation)  # pyright: ignore[reportPrivateUsage] - the kernel itself
    groups = fantasy_land._groups(16)  # pyright: ignore[reportPrivateUsage] - the network's own
    normed = reference.group_norm(
        joined, groups, weights[f"{name}.weight"], weights[f"{name}.bias"]
    )
    expected = reference.silu(normed * (1 + modulation[:16]) + modulation[16:])
    np.testing.assert_allclose(found, expected, rtol=1e-5, atol=1e-5)
    plain = network._normed(name, (joined,), silu=False)  # pyright: ignore[reportPrivateUsage] - the kernel itself
    np.testing.assert_allclose(plain, normed, rtol=1e-5, atol=1e-5)


def test_a_skip_of_joined_parts_is_one_product_of_their_join(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    network, weights = _network(7)
    rng = np.random.default_rng(8)
    parts = (
        rng.standard_normal((3, 5, 8)).astype(np.float32),
        rng.standard_normal((3, 5, 8)).astype(np.float32),
    )
    h = rng.standard_normal((3, 5, 8)).astype(np.float32)
    monkeypatch.setattr(fantasy_land, "STRIP_FLOATS", 9 * 8 * 5 * 2)
    name = "up.0.residual"
    found = network._conv(f"{name}.conv2", h, skip=(parts, f"{name}.skip"))  # pyright: ignore[reportPrivateUsage] - the kernel itself
    skip = weights[f"{name}.skip.weight"][:, :, 0, 0]
    conv = _strip_weight(weights[f"{name}.conv2.weight"])
    expected = reference.convolution(h, conv, weights[f"{name}.conv2.bias"])
    expected += np.concatenate(parts, axis=2) @ skip.T + weights[f"{name}.skip.bias"]
    np.testing.assert_allclose(found, expected, rtol=1e-5, atol=1e-5)


def _controller(tmp_path: Path) -> Controller:
    environment = Environment(system="linux", home=tmp_path / "home", variables={})
    return Controller(data=tmp_path / "data", environment=environment)


def test_the_editor_task_writes_the_land_where_it_says(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    model = fantasy_land.read(*_model_parts())
    monkeypatch.setattr(fantasy_land, "available", lambda: True)
    monkeypatch.setattr(fantasy_land, "read", lambda: model)

    # The editor invents a whole continent: the draw the Fantasy world type would take.
    def whole_draw(seed: int) -> int:
        return 3 if seed == 5 else 0

    monkeypatch.setattr(fantasy_shape, "whole_draw", whole_draw)
    controller = _controller(tmp_path)
    assert controller.make_fantasy_land(5) is None
    controller.wait(30)
    assert controller.phase is Phase.FINISHED, controller.message
    assert controller.task is Task.FANTASY
    path = controller.fantasy_land_path(5)
    assert controller.task_target == str(path)
    assert path.parent.name == FANTASY_FOLDER
    with Image.open(path) as picture:
        assert picture.mode == "L"
        assert picture.size == (SIDE, SIDE)
        drawn = np.asarray(picture)
    assert np.array_equal(drawn, fantasy_land.make(model, fantasy_shape.model_seed(5, 3)))


def test_a_build_without_the_model_says_so(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(fantasy_land, "available", lambda: False)
    controller = _controller(tmp_path)
    assert controller.make_fantasy_land(5)
    assert not controller.busy


def test_masks_are_made_in_the_order_of_their_turns_and_a_free_turn_waits_for_nobody() -> None:
    """One mask at a time, the lowest turn first (a land sketch's masks go before the next
    sketch's); the ones of a turn in the order they asked."""
    import threading  # noqa: PLC0415 - this test alone
    import time  # noqa: PLC0415 - this test alone

    turns = fantasy_land._Turns()  # pyright: ignore[reportPrivateUsage]
    order: list[int] = []
    holding = threading.Event()
    release = threading.Event()

    def first() -> None:
        with turns.hold(9):
            holding.set()
            _ = release.wait(10)

    def wait(turn: int) -> None:
        with turns.hold(turn):
            order.append(turn)

    keeper = threading.Thread(target=first)
    keeper.start()
    assert holding.wait(10)
    waiting = [threading.Thread(target=wait, args=(turn,)) for turn in (2, 0, 1, 0)]
    for thread in waiting:
        thread.start()
        time.sleep(0.05)
    release.set()
    for thread in (keeper, *waiting):
        thread.join(10)
    assert order == [0, 0, 1, 2]
    # With nobody holding, a late turn does not wait for an earlier one that never comes.
    with turns.hold(5):
        pass
