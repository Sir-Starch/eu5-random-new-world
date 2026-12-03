"""Fantasy lands from noise: the owner's continents learned, and new ones made like them.

A cascade of flow-matching networks, trained once on the owner's fantasy-continent masks
(experiment 075, [fantasy land plan](docs/fantasy-land-plan.md)), makes a new mask of their kind:
a 1254 px grey picture, white land on black sea with the masks' own grey edge. The land editor
lays it on its sheet as a picture layer, exactly as a picture the player brings, so a world made
from it is a drawn-land world and carries its picture; nothing of the world depends on this
module's arithmetic.

Each stage makes one size from noise: the first from noise alone, every other from noise and the
stage below, enlarged to its size. The networks are experiment 074's U-Net (``net.py``), run here
channels last, one mask at a time: the generator ships no machine-learning runtime. NumPy's matrix
products do the arithmetic of the convolutions; the generator's own kernels (``_native``,
``native/src/fantasy.rs``) gather their inputs and normalise, on every thread. Their weights are
data files of the package (``models/fantasy-*.npz``, ``pack``), which the repository holds.

Everything comes from the seed: the same seed and model make the same mask on one machine (the
last bits of a convolution may differ between machines; a world never asks for the mask again).
"""

# NumPy stubs type array shapes and arithmetic as Any.
# pyright: reportAny=false

from __future__ import annotations

import itertools
import json
import math
from dataclasses import dataclass
from functools import cache, partial
from importlib import resources
from typing import TYPE_CHECKING, Final

import numpy as np
from numpy.typing import NDArray

from rnw import _native, parallel

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from importlib.resources.abc import Traversable
    from typing import IO

Array = NDArray[np.float32]

# The model's files, in the package's ``models`` folder: parts numbered from 0, the first holding
# the settings (``config``) with the number of parts. The repository holds them, and GitHub takes
# no file over 100 MB (and warns over 50 MB).
MODEL_PART: Final[str] = "fantasy-{}.npz"
# The bytes of weights one part holds at most.
PART_BYTES: Final[int] = 40 << 20
# The format of those files this module reads.
MODEL_FORMAT: Final[int] = 2
# Floats of one strip of a convolution's gathered inputs at most (32 MB): bounds the memory of a
# convolution of a whole mask while its products stay large enough for every thread (a native
# call took 28 s at 8 MB and 21 s at 32 MB on six threads; 64 MB gained nothing).
STRIP_FLOATS: Final[int] = 1 << 23
# The taps of a 3 px convolution.
TAPS: Final[int] = 9
# The axes of a convolution's weights and of a linear layer's, as torch stores them.
CONVOLUTION_AXES: Final[int] = 4
LINEAR_AXES: Final[int] = 2
# The networks' normalisation (``torch.nn.GroupNorm``).
GROUPS_MAX: Final[int] = 32
NORM_EPSILON: Final[float] = 1e-5
# The time and noise-level features (``net.Embedding``).
EMBEDDING_PERIOD: Final[float] = 10000.0
EMBEDDING_SCALE: Final[float] = 1000.0


class FantasyError(Exception):
    """The model is missing or is not one this module reads."""


@dataclass(frozen=True, slots=True)
class Stage:
    """One size of the cascade and how it is made."""

    name: str
    size: int
    # The size of the stage below (0 for the first stage).
    below: int
    channels: tuple[int, ...]
    # Self-attention at this resolution of the training picture and below (0: none).
    attention_at: int
    # The size the network trained on (attention is placed by it).
    trained_size: int
    blocks: int
    # Steps of the flow, and whether each is Heun's (two calls) or Euler's (one).
    steps: int
    heun: bool
    # The time the flow starts from: 1 from noise, less from the stage below and noise (``flow``).
    start: float
    # The noise mixed into the enlarged stage below, as in training's conditioning augmentation.
    below_noise: float

    @property
    def multiple(self) -> int:
        """The network halves the picture this many times over: its side must divide by it."""
        return 2 ** (len(self.channels) - 1)


def _groups(channels: int) -> int:
    return min(GROUPS_MAX, channels // 4)


def _silu(x: Array) -> Array:
    out = np.negative(x)
    _ = np.exp(out, out=out)
    out += 1
    _ = np.divide(x, out, out=out)
    return out


# A residual block (its name, channels in and out, whether self-attention follows) and a halving
# or doubling of the picture (its name and channels), in the order of ``net.UNet``.
Block = tuple[str, int, int, bool]
Resample = tuple[str, int]
RESAMPLE: Final[int] = 2


def _layers(stage: Stage) -> tuple[list[Block | Resample], list[Block], list[Block | Resample]]:
    """The layers of a stage's network: the halves going down, the middle, the halves going up."""
    channels = stage.channels
    skips = [channels[0]]
    width, resolution = channels[0], stage.trained_size
    down: list[Block | Resample] = []
    index = 0
    for level, out in enumerate(channels):
        for _ in range(stage.blocks):
            down.append((f"down.{index}", width, out, resolution <= stage.attention_at))
            width = out
            skips.append(width)
            index += 1
        if level < len(channels) - 1:
            down.append((f"down.{index}", width))
            skips.append(width)
            index += 1
            resolution //= 2
    middle: list[Block] = [
        ("middle.0", width, width, stage.attention_at > 0),
        ("middle.1", width, width, False),
    ]
    up: list[Block | Resample] = []
    index = 0
    for level, out in reversed(list(enumerate(channels))):
        for _ in range(stage.blocks + 1):
            up.append((f"up.{index}", width + skips.pop(), out, resolution <= stage.attention_at))
            width = out
            index += 1
        if level > 0:
            up.append((f"up.{index}", width))
            index += 1
            resolution *= 2
    return down, middle, up


def shapes(stage: Stage) -> dict[str, tuple[int, ...]]:
    """Every weight of a stage's network and its shape, as torch keeps them."""
    base = stage.channels[0]
    embedding = 4 * base
    found: dict[str, tuple[int, ...]] = {}

    def add(name: str, weight: tuple[int, ...]) -> None:
        found[f"{name}.weight"] = weight
        found[f"{name}.bias"] = (weight[0],)

    for name in ("time", "condition") if stage.below else ("time",):
        add(f"{name}.mlp.0", (embedding, base))
        add(f"{name}.mlp.2", (embedding, embedding))
    add("stem", (base, 2 if stage.below else 1, 3, 3))
    down, middle, up = _layers(stage)
    for spec in (*down, *middle, *up):
        if len(spec) == RESAMPLE:
            add(f"{spec[0]}.conv", (spec[1], spec[1], 3, 3))
            continue
        name, inputs, outputs, attention = spec
        residual = f"{name}.residual"
        add(f"{residual}.norm1", (inputs,))
        add(f"{residual}.conv1", (outputs, inputs, 3, 3))
        add(f"{residual}.embedding", (2 * outputs, embedding))
        add(f"{residual}.norm2", (outputs,))
        add(f"{residual}.conv2", (outputs, outputs, 3, 3))
        if inputs != outputs:
            add(f"{residual}.skip", (outputs, inputs, 1, 1))
        if attention:
            add(f"{name}.attention.norm", (outputs,))
            add(f"{name}.attention.qkv", (3 * outputs, outputs, 1, 1))
            add(f"{name}.attention.project", (outputs, outputs, 1, 1))
    add("out.0", (base,))
    add("out.2", (1, base, 3, 3))
    return found


class Network:
    """One stage's U-Net, with the layers of ``net.UNet`` in its order of keys."""

    def __init__(self, stage: Stage, weights: Mapping[str, NDArray[np.generic]]) -> None:
        self.stage: Final = stage
        self._w: dict[str, Array] = {}
        for key, value in weights.items():
            array = np.asarray(value, dtype=np.float32)
            if array.ndim == CONVOLUTION_AXES:  # (out, in, k, k) -> (k k in, out): a strip's order
                out, inputs, kh, kw = array.shape
                array = array.transpose(2, 3, 1, 0).reshape(kh * kw * inputs, out)
            elif array.ndim == LINEAR_AXES:  # a linear layer, (out, in) -> (in, out)
                array = array.T
            self._w[key] = np.ascontiguousarray(array)
        self._conditioned: Final = "condition.mlp.0.weight" in self._w
        layers = _layers(stage)
        self._down: list[Block | Resample] = layers[0]
        self._middle: list[Block] = layers[1]
        self._up: list[Block | Resample] = layers[2]
        # The gathered inputs of a convolution's strip, kept between convolutions.
        self._strip: Array = np.empty(0, np.float32)

    def _linear(self, name: str, x: Array) -> Array:
        return x @ self._w[f"{name}.weight"] + self._w[f"{name}.bias"]

    def _embedding(self, name: str, value: float) -> Array:
        half = self.stage.channels[0] // 2
        frequencies = np.exp(
            np.float32(-math.log(EMBEDDING_PERIOD)) * np.arange(half, dtype=np.float32) / half
        )
        angles = np.float32(EMBEDDING_SCALE) * np.float32(value) * frequencies
        features = np.concatenate([np.sin(angles), np.cos(angles)])
        return self._linear(f"{name}.mlp.2", _silu(self._linear(f"{name}.mlp.0", features)))

    def _conv(  # noqa: PLR0913 - a convolution's own options, all by keyword
        self,
        name: str,
        x: Array,
        *,
        stride: int = 1,
        doubled: bool = False,
        residual: Array | None = None,
        skip: tuple[tuple[Array, ...], str] | None = None,
    ) -> Array:
        """A convolution of 3 px (zero border) or 1 px, as ``torch.nn.Conv2d``, of ``x`` or of
        ``x`` enlarged twice by repeating its pixels (``doubled``, an upsampling layer), plus
        ``residual``, or plus the 1 px convolution ``skip`` names of its pictures joined along
        their channels (a residual block's). The inputs of a strip of output rows are gathered
        side by side (``_native.fantasy_gather``), then multiplied at once; the residual and the
        skip are added to the strip while it is in the cache."""
        weight, bias = self._w[f"{name}.weight"], self._w[f"{name}.bias"]
        skipped: list[tuple[Array, Array]] = []
        if skip is not None:
            pictures, skip_name = skip
            bias = bias + self._w[f"{skip_name}.bias"]
            joined = self._w[f"{skip_name}.weight"]
            first = 0
            for picture in pictures:
                skipped.append((picture, joined[first : first + picture.shape[2]]))
                first += picture.shape[2]
        height, width, inputs = x.shape
        outputs = weight.shape[1]
        if weight.shape[0] == inputs:
            out = (x.reshape(-1, inputs) @ weight).reshape(height, width, outputs)
            out += bias
            if residual is not None:
                out += residual
            return out
        factor = 2 if doubled else 1
        rows_out, columns = height * factor // stride, width * factor // stride
        out = np.empty((rows_out, columns, outputs), np.float32)
        floats = TAPS * inputs * columns
        rows = max(1, min(rows_out, STRIP_FLOATS // floats))
        if self._strip.size < rows * floats:
            self._strip = np.empty(rows * floats, np.float32)
        for top in range(0, rows_out, rows):
            count = min(rows, rows_out - top)
            part = self._strip[: count * floats].reshape(count * columns, TAPS * inputs)
            _native.fantasy_gather(x, stride, doubled, top, part)
            target = out[top : top + count].reshape(count * columns, outputs)
            _ = np.matmul(part, weight, out=target)
            target += bias
            if residual is not None:
                target += residual[top : top + count].reshape(count * columns, outputs)
            for picture, part_weight in skipped:
                rows_of = picture[top : top + count].reshape(count * columns, picture.shape[2])
                target += rows_of @ part_weight
        return out

    def _normed(
        self,
        name: str,
        parts: tuple[Array, ...],
        *,
        silu: bool,
        modulation: Array | None = None,
    ) -> Array:
        """``torch.nn.GroupNorm`` over the whole picture of ``parts`` joined along their channels,
        with its scale and shift, then a block's modulation (``x * (1 + m[:c]) + m[c:]``) and
        SiLU; the statistics and the scaling are ``_native.fantasy_moments`` and ``fantasy_affine``.
        """
        height, width = parts[0].shape[:2]
        flat = [part.reshape(height * width, part.shape[2]) for part in parts]
        second = flat[1] if len(flat) > 1 else None
        channels = sum(part.shape[1] for part in flat)
        groups = _groups(channels)
        each = channels // groups
        mean, variance = _native.fantasy_moments(flat[0], second, groups)
        scale = np.repeat((1.0 / np.sqrt(variance + NORM_EPSILON)).astype(np.float32), each)
        scale *= self._w[f"{name}.weight"]
        offset = np.repeat(mean.astype(np.float32), each) * scale
        shift = (self._w[f"{name}.bias"] - offset).astype(np.float32, copy=False)
        if modulation is not None:
            factor = np.float32(1) + modulation[:channels]
            scale *= factor
            shift = (shift * factor + modulation[channels:]).astype(np.float32, copy=False)
        out = _native.fantasy_affine(flat[0], second, scale, shift, silu)
        return out.reshape(height, width, channels)

    def _block(self, spec: Block, parts: tuple[Array, ...], embedding: Array) -> Array:
        """A residual block of ``parts`` joined along their channels (the picture, and on the way up
        the picture kept on the way down)."""
        name, inputs, outputs, attention = spec
        residual = f"{name}.residual"
        h = self._conv(f"{residual}.conv1", self._normed(f"{residual}.norm1", parts, silu=True))
        modulation = self._linear(f"{residual}.embedding", _silu(embedding))
        h = self._normed(f"{residual}.norm2", (h,), silu=True, modulation=modulation)
        if inputs != outputs:
            h = self._conv(f"{residual}.conv2", h, skip=(parts, f"{residual}.skip"))
        else:
            h = self._conv(f"{residual}.conv2", h, residual=parts[0])
        return self._attention(f"{name}.attention", h) if attention else h

    def _attention(self, name: str, x: Array) -> Array:
        height, width, channels = x.shape
        heads = max(1, channels // 64)
        each = channels // heads
        qkv = self._conv(f"{name}.qkv", self._normed(f"{name}.norm", (x,), silu=False))
        qkv = qkv.reshape(height * width, 3, heads, each).transpose(1, 2, 0, 3)
        q, k, v = qkv[0], qkv[1], qkv[2]
        logits = q @ k.transpose(0, 2, 1)
        logits *= np.float32(1.0 / math.sqrt(each))
        logits -= logits.max(axis=-1, keepdims=True)
        _ = np.exp(logits, out=logits)
        logits /= logits.sum(axis=-1, keepdims=True)
        out = np.ascontiguousarray((logits @ v).transpose(1, 0, 2).reshape(height, width, channels))
        return self._conv(f"{name}.project", out, residual=x)

    def velocity(
        self,
        x: Array,
        t: float,
        below_noise: float,
        *,
        layer: Callable[[float], None] | None = None,
    ) -> Array:
        """The flow at time ``t`` of the picture ``x`` (height, width, inputs): one channel out.
        ``layer`` hears the share of the network's layers done after each (and may raise)."""
        layers = len(self._down) + len(self._middle) + len(self._up) + 2
        done = 0

        def advance() -> None:
            nonlocal done
            done += 1
            if layer is not None:
                layer(done / layers)

        embedding = self._embedding("time", t)
        if self._conditioned:
            embedding = embedding + self._embedding("condition", below_noise)
        h = self._conv("stem", np.ascontiguousarray(x))
        advance()
        kept = [h]
        for spec in self._down:
            if len(spec) == RESAMPLE:
                h = self._conv(f"{spec[0]}.conv", h, stride=2)
            else:
                h = self._block(spec, (h,), embedding)
            kept.append(h)
            advance()
        for spec in self._middle:
            h = self._block(spec, (h,), embedding)
            advance()
        for spec in self._up:
            if len(spec) == RESAMPLE:
                h = self._conv(f"{spec[0]}.conv", h, doubled=True)
            else:
                h = self._block(spec, (h, kept.pop()), embedding)
            advance()
        out = self._conv("out.2", self._normed("out.0", (h,), silu=True))[:, :, 0]
        advance()
        return out


@dataclass(frozen=True, slots=True)
class Model:
    """The cascade: its stages, smallest first, and their networks' weights."""

    side: int
    stages: tuple[Stage, ...]
    weights: Mapping[str, Mapping[str, NDArray[np.generic]]]

    def network(self, stage: Stage) -> Network:
        return Network(stage, self.weights[stage.name])

    def work(self, stage: Stage) -> float:
        """The cost of making one mask's ``stage``: its network calls times its pixels."""
        calls = 2 * stage.steps - 1 if stage.heun else stage.steps
        return float(calls * (stage.size + sum(_padding(stage))) ** 2)


def pack(config: Mapping[str, object], weights: Mapping[str, NDArray[np.generic]]) -> list[bytes]:
    """The model files (``.npz``) of ``config`` and the ``weights`` named ``stage/name``, in parts
    of at most ``PART_BYTES`` of weights, in their order; the first part holds the settings with
    the number of parts."""
    import io  # noqa: PLC0415 - only for writing a model

    groups: list[dict[str, NDArray[np.generic]]] = [{}]
    held = 0
    for key, array in weights.items():
        if array.nbytes > PART_BYTES:
            message = f"fantasy model weight {key} is larger than a part"
            raise FantasyError(message)
        if held + array.nbytes > PART_BYTES:
            groups.append({})
            held = 0
        groups[-1][key] = array
        held += array.nbytes
    settings = json.dumps({**config, "parts": len(groups)}).encode("utf-8")
    groups[0] = {"config": np.frombuffer(settings, np.uint8), **groups[0]}
    parts: list[bytes] = []
    for group in groups:
        buffer = io.BytesIO()
        np.savez(buffer, **group)  # pyright: ignore[reportArgumentType] - arrays by name
        parts.append(buffer.getvalue())
    return parts


def read(*data: bytes) -> Model:
    """The model in the parts ``data`` (``pack``), or the packaged one, read part by part."""
    import io  # noqa: PLC0415 - only for a model given as bytes

    sources = [partial(io.BytesIO, one) for one in data] if data else _packaged()
    settings = b"{}"
    found_weights: dict[str, NDArray[np.generic]] = {}
    for index, source in enumerate(sources):
        with source() as handle, np.load(handle, allow_pickle=False) as found:
            for key in found.files:
                if key != "config":
                    found_weights[key] = found[key]
                elif index:
                    message = f"part {index} of the fantasy model holds its settings"
                    raise FantasyError(message)
                else:
                    settings = bytes(found["config"])
    config = json.loads(settings.decode("utf-8"))
    if config.get("format") != MODEL_FORMAT:
        message = f"fantasy model format {config.get('format')!r}, not {MODEL_FORMAT}"
        raise FantasyError(message)
    if config.get("parts") != len(sources):
        message = f"the fantasy model has {len(sources)} parts, not {config.get('parts')!r}"
        raise FantasyError(message)
    stages = tuple(
        Stage(
            name=item["name"],
            size=int(item["size"]),
            below=int(item["below"]),
            channels=tuple(int(c) for c in item["channels"]),
            attention_at=int(item["attention_at"]),
            trained_size=int(item["trained_size"]),
            blocks=int(item["blocks"]),
            steps=int(item["steps"]),
            heun=bool(item["heun"]),
            start=float(item["start"]),
            below_noise=float(item["below_noise"]),
        )
        for item in config["stages"]
    )
    weights: dict[str, dict[str, NDArray[np.generic]]] = {s.name: {} for s in stages}
    for key, array in found_weights.items():
        stage, _, name = key.partition("/")
        if stage not in weights:
            message = f"fantasy model weight {key} belongs to no stage"
            raise FantasyError(message)
        weights[stage][name] = array
    for stage in stages:
        held = {name: tuple(array.shape) for name, array in weights[stage.name].items()}
        if held != shapes(stage):
            message = f"the fantasy model's {stage.name} weights are not its network's"
            raise FantasyError(message)
    return Model(int(config["side"]), stages, weights)


def _parts() -> list[Traversable]:
    """The package's model files, numbered from 0 without a gap."""
    folder = resources.files("rnw") / "models"
    found: list[Traversable] = []
    while (path := folder / MODEL_PART.format(len(found))).is_file():
        found.append(path)
    return found


def _packaged() -> list[Callable[[], IO[bytes]]]:
    found = _parts()
    if not found:
        message = "the fantasy land model is not in this build"
        raise FantasyError(message)
    return [partial(path.open, "rb") for path in found]


@cache
def available() -> bool:
    """Whether this build has the model (``read`` checks its parts)."""
    return bool(_parts())


def enlarge(picture: Array, size: int) -> Array:
    """A square picture enlarged to ``size`` by linear interpolation of pixel centres, as
    ``torch.nn.functional.interpolate(mode="bilinear", align_corners=False)``."""

    def axis(length: int) -> tuple[NDArray[np.intp], NDArray[np.intp], Array]:
        source = (np.arange(size, dtype=np.float32) + 0.5) * np.float32(length / size) - 0.5
        source = np.maximum(source, 0)
        first = np.floor(source).astype(np.intp)
        second = np.minimum(first + 1, length - 1)
        return first, second, (source - first).astype(np.float32)

    rows = axis(picture.shape[0])
    columns = axis(picture.shape[1])
    across = picture[:, columns[0]] * (1 - columns[2]) + picture[:, columns[1]] * columns[2]
    out = across[rows[0]] * (1 - rows[2])[:, None] + across[rows[1]] * rows[2][:, None]
    return out.astype(np.float32, copy=False)


def _padding(stage: Stage) -> tuple[int, int]:
    total = (-stage.size) % stage.multiple
    return total // 2, total - total // 2


def _noise(seed: int, stage: int, use: int, side: int) -> Array:
    """Gaussian noise of one stage and one use (the flow's start, the conditioning), from the
    seed alone."""
    generator = np.random.Generator(np.random.PCG64(np.random.SeedSequence([seed, stage, use])))
    return generator.standard_normal((side, side), dtype=np.float32)


def flow(
    network: Network,
    noise: Array,
    condition: Array | None,
    enlarged: Array | None = None,
    *,
    tick: Callable[[float], None] | None = None,
) -> Array:
    """A picture in -1..1 along the learned flow, from the stage's start to time 0. From time 1
    it starts from ``noise``; from an earlier time, from the stage below ``enlarged`` and mixed
    with the noise as training mixes a mask with it, so that fewer steps keep its detail.
    ``tick`` hears the share of each network call done, as it goes (1 when the call ends)."""
    stage = network.stage
    start, x = 1.0, noise
    if enlarged is not None and stage.start < 1:
        start = stage.start
        mixed = np.float32(1 - start) * enlarged + np.float32(start) * noise
        x = mixed.astype(np.float32, copy=False)

    def velocity(x: Array, t: float) -> Array:
        inputs = x[:, :, None] if condition is None else np.stack([x, condition], axis=2)
        return network.velocity(inputs, t, stage.below_noise, layer=tick)

    times = np.linspace(start, 0.0, stage.steps + 1)
    for now, then in itertools.pairwise(times.tolist()):
        slope = velocity(x, now)
        guess: Array = (x + np.float32(then - now) * slope).astype(np.float32, copy=False)
        if stage.heun and then > 0:
            slope = np.float32(0.5) * (slope + velocity(guess, then))
            guess = (x + np.float32(then - now) * slope).astype(np.float32, copy=False)
        x = guess
    return np.clip(x, -1, 1).astype(np.float32, copy=False)


def grey(x: Array) -> NDArray[np.uint8]:
    """-1..1 as a grey picture (half to even, as ``torch.round``)."""
    return np.clip(np.round((x + 1) * np.float32(127.5)), 0, 255).astype(np.uint8)


def make(
    model: Model,
    seed: int,
    *,
    tick: Callable[[float], None] | None = None,
    levels: list[NDArray[np.uint8]] | None = None,
) -> NDArray[np.uint8]:
    """A new mask of ``model.side`` px from ``seed``. ``tick`` hears the share of the work done
    after every layer of every network call (and may raise to stop it); ``levels`` receives every
    stage's picture, smallest first (for measuring the cascade)."""
    _ = parallel.configure()
    total = sum(model.work(stage) for stage in model.stages)
    done = 0.0
    below: NDArray[np.uint8] | None = None
    for index, stage in enumerate(model.stages):
        before, after = _padding(stage)
        side = stage.size + before + after
        each = model.work(stage) / (2 * stage.steps - 1 if stage.heun else stage.steps)

        def step(share: float, each: float = each) -> None:
            nonlocal done
            if tick is not None:
                tick(min(1.0, (done + each * share) / total))
            if share >= 1:
                done += each

        noise = _noise(seed, index, 0, side)
        condition: Array | None = None
        enlarged: Array | None = None
        if below is not None:
            enlarged = enlarge(below.astype(np.float32) / np.float32(127.5) - 1, stage.size)
            if before or after:
                enlarged = np.pad(enlarged, ((before, after), (before, after)), mode="reflect")
            extra = _noise(seed, index, 1, side)
            mixed = np.float32(1 - stage.below_noise) * enlarged
            mixed += np.float32(stage.below_noise) * extra
            condition = mixed
        x = flow(model.network(stage), noise, condition, enlarged, tick=step)
        below = grey(x[before : before + stage.size, before : before + stage.size])
        if levels is not None:
            levels.append(below)
    if below is None or below.shape != (model.side, model.side):
        message = "the fantasy land model does not end at its side"
        raise FantasyError(message)
    return below
