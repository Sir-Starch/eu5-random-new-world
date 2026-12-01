"""Train a coarse level on one fold's first N training masks, and sample sets from it.

    T="env OMP_NUM_THREADS=2 nice -n 10 local_data/fantasy-env/bin/python \
       experiments/074-fantasy-learning-curve/train.py"
    $T train KIND FOLD COUNT          # COUNT: 100, 200, 400 or all
    $T sample KIND COUNT STEP [--below NAME]

Kinds (``KINDS``): ``base64`` makes the whole mask at 64 px from noise; ``up128`` makes 128 px
from noise and the 64 px level below it (the cascade), a fully convolutional network trained on
crops of ``crop`` px and run on the whole mask, as the plan's upper levels. The targets are the
owner's masks reduced by the harness (``levels.py``: the land share of each pixel), mapped to
-1..1, under the exact eight turns and mirrors, nothing else. One network shape and one step
budget for every COUNT, so the curve measures the masks, not the capacity. The weights are an
exponential moving average, kept at each of ``CHECKPOINTS`` (memorisation grows with training) in
``local_data/fantasy-curve/models/<kind>-n<count>/fold<k>/step<S>.pt``.

``sample`` writes, per fold, as many masks as the fold holds into the harness's level sets
(``levels/<size>/sets/<kind>-n<count>-s<S>/fold<k>/``), from noise fixed per fold (the same for
every COUNT and STEP, so runs can be compared mask by mask). An ``up128`` set takes its 64 px masks
from ``--below``, a ``base64`` set of the same fold.
"""

from __future__ import annotations

import argparse
import copy
import itertools
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path

# The compiler's workers count against the owner's load rule like any thread.
os.environ.setdefault("TORCHINDUCTOR_COMPILE_THREADS", "2")

import numpy as np
import torch
import torch.nn.functional as F
from net import UNet
from PIL import Image
from subsets import Upto, training_ids

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "073-fantasy-harness"))
import levels
from common import REPO, load
from folds import load_folds

MODELS = REPO / "local_data" / "fantasy-curve" / "models"
# While this file exists, a training run saves its state at the next thousand steps and stops (exit
# 3); started again, it continues from there. The GPU is the owner's by day.
STOP = MODELS.parent / "STOP"
# "200b" is the 200 training masks after the first 200: disjoint from "200", for the test of two
# networks trained on different masks (``curve.py twins``). "all" is the whole training part of the
# owner's first batch (574 masks); "plus" adds the second batch of 46, mostly fragmented masks.
COUNTS = {
    "100": 100,
    "200": 200,
    "400": 400,
    "all": Upto(1),
    "200b": (200, 400),
    "plus": Upto(2),
}
SEED = 7402
LEARNING_RATE = 2e-4
WARMUP = 1000
EMA = 0.9995
STEPS = 20_000
CHECKPOINTS = (5_000, 10_000, 20_000)
SAMPLE_STEPS = 40
# Conditioning augmentation of an upper level: the level below is noised as the masks are, at a
# level drawn up to ``BELOW_NOISE`` in training and ``BELOW_SAMPLE`` when sampling.
BELOW_NOISE = 0.5
BELOW_SAMPLE = 0.1
THREADS = 2


@dataclass(frozen=True)
class Kind:
    size: int
    channels: tuple[int, ...]
    batch: int
    below: int | None = None
    crop: int | None = None
    attention_at: int = 16


KINDS = {
    "base64": Kind(64, (64, 128, 256, 256), 64),
    "up128": Kind(128, (64, 128, 256), 64, below=64, crop=64, attention_at=0),
}


def network(kind: Kind) -> UNet:
    return UNet(
        kind.crop or kind.size,
        kind.channels,
        inputs=1 if kind.below is None else 2,
        attention_at=kind.attention_at,
        conditioned=kind.below is not None,
    )


def targets(paths: list[Path], device: str) -> torch.Tensor:
    stack = np.stack([load(path) for path in paths]).astype(np.float32) / 127.5 - 1
    return torch.from_numpy(stack)[:, None].to(device)


def d4(x: torch.Tensor, index: torch.Tensor) -> torch.Tensor:
    """Each picture of a batch turned and mirrored by its own index 0..7 (``common.d4``)."""
    out = torch.empty_like(x)
    for value in range(8):
        chosen = index == value
        if chosen.any():
            turned = torch.rot90(x[chosen], value % 4, dims=(2, 3))
            out[chosen] = torch.flip(turned, dims=(3,)) if value >= 4 else turned
    return out


def _enlarged(below: torch.Tensor, size: int) -> torch.Tensor:
    return F.interpolate(below, size=(size, size), mode="bilinear", align_corners=False)


def _window(kind: Kind, generator: torch.Generator) -> tuple[slice, ...]:
    """The whole picture, or one random crop of ``kind.crop`` px for the batch."""
    if kind.crop is None:
        return (slice(None),) * 4
    top, left = torch.randint(
        kind.size - kind.crop + 1, (2,), generator=generator, device=generator.device
    ).tolist()
    return (slice(None), slice(None), slice(top, top + kind.crop), slice(left, left + kind.crop))


def _batch(
    kind: Kind, data: torch.Tensor, below: torch.Tensor | None, generator: torch.Generator
) -> tuple[torch.Tensor, ...]:
    """One training batch: the masks ``x0`` turned and mirrored, their noisy ``xt`` (with the
    level below, noised to ``level``, as a second channel), the time ``t`` and the noise."""
    device = data.device
    chosen = torch.randint(len(data), (kind.batch,), device=device, generator=generator)
    index = torch.randint(8, (kind.batch,), device=device, generator=generator)
    window = _window(kind, generator)
    x0 = d4(data[chosen][window], index)
    t = torch.sigmoid(torch.randn(kind.batch, device=device, generator=generator))
    noise = torch.randn(x0.shape, device=device, generator=generator)
    xt = (1 - t)[:, None, None, None] * x0 + t[:, None, None, None] * noise
    level = None
    if below is not None:
        cond = d4(below[chosen][window], index)
        level = BELOW_NOISE * torch.rand(kind.batch, device=device, generator=generator)
        extra = torch.randn(cond.shape, device=device, generator=generator)
        cond = (1 - level)[:, None, None, None] * cond + level[:, None, None, None] * extra
        xt = torch.cat([xt, cond], dim=1)
    return x0, xt, t, noise, level


def model_dir(name: str, count: str, fold: int) -> Path:
    return MODELS / f"{name}-n{count}" / f"fold{fold}"


@dataclass
class Run:
    """A network in training, its averaged weights, optimiser and batch generator, which can be
    saved to and restored from ``state.pt`` to continue where it stopped."""

    model: UNet
    average: UNet
    optimiser: torch.optim.Optimizer
    generator: torch.Generator
    path: Path

    def save(self, step: int) -> None:
        state = {
            "model": self.model.state_dict(),
            "average": self.average.state_dict(),
            "optimiser": self.optimiser.state_dict(),
            "generator": self.generator.get_state(),
            "step": step,
        }
        torch.save(state, self.path.with_suffix(".tmp"))
        self.path.with_suffix(".tmp").replace(self.path)

    def restore(self) -> int:
        """The first step to train: 1, after the saved one, or past ``STEPS`` when done (a state
        without a step is a finished run of the first version)."""
        if not self.path.exists():
            return 1
        state = torch.load(self.path, map_location="cuda", weights_only=True)
        if state.get("step", STEPS) >= STEPS:
            return STEPS + 1
        self.model.load_state_dict(state["model"])
        self.average.load_state_dict(state["average"])
        self.optimiser.load_state_dict(state["optimiser"])
        self.generator.set_state(state["generator"].cpu())  # an RNG state is a CPU byte tensor
        return state["step"] + 1


def _data(kind: Kind, ids: list[int], device: str) -> tuple[torch.Tensor, torch.Tensor | None]:
    data = targets([levels.real_dir(kind.size) / f"{i:04d}.png" for i in ids], device)
    if kind.below is None:
        return data, None
    small = targets([levels.real_dir(kind.below) / f"{i:04d}.png" for i in ids], device)
    return data, _enlarged(small, kind.size)


def train(name: str, fold: int, count: str) -> None:
    kind = KINDS[name]
    device = "cuda"
    torch.set_num_threads(THREADS)
    torch.manual_seed(SEED + fold)
    data, below = _data(kind, training_ids(fold, COUNTS[count]), device)
    torch.backends.cudnn.benchmark = True
    model = network(kind).to(device).to(memory_format=torch.channels_last)
    folder = model_dir(name, count, fold)
    folder.mkdir(parents=True, exist_ok=True)
    run = Run(
        model,
        copy.deepcopy(model).eval().requires_grad_(requires_grad=False),
        torch.optim.AdamW(model.parameters(), lr=LEARNING_RATE, weight_decay=0.0),
        torch.Generator(device).manual_seed(SEED + 100 * fold),
        folder / "state.pt",
    )
    first = run.restore()
    if first > STEPS:
        sys.stdout.write(f"{name} fold {fold} n{count}: trained already\n")
        return
    forward = torch.compile(model)
    started = time.time()
    for step in range(first, STEPS + 1):
        x0, xt, t, noise, level = _batch(kind, data, below, run.generator)
        for group in run.optimiser.param_groups:
            group["lr"] = LEARNING_RATE * min(1.0, step / WARMUP)
        with torch.autocast(device_type="cuda", dtype=torch.bfloat16):
            velocity = forward(xt.contiguous(memory_format=torch.channels_last), t, level)
        loss = F.mse_loss(velocity.float(), noise - x0)
        run.optimiser.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        run.optimiser.step()
        decay = min(EMA, (1 + step) / (10 + step))
        with torch.no_grad():
            torch._foreach_lerp_(
                list(run.average.parameters()), list(model.parameters()), 1 - decay
            )
        if step % 1000 == 0:
            sys.stdout.write(
                f"{name} fold {fold} n{count} step {step}: loss {loss.item():.4f}, "
                f"{(time.time() - started) / (step - first + 1) * 1000:.0f} ms/step\n"
            )
            sys.stdout.flush()
        if step in CHECKPOINTS:
            torch.save(run.average.state_dict(), folder / f"step{step}.pt")
        if step in CHECKPOINTS or step == STEPS:
            run.save(step)
        elif step % 1000 == 0 and STOP.exists():
            run.save(step)
            sys.stdout.write(f"{name} fold {fold} n{count}: stopped at step {step}\n")
            raise SystemExit(3)


@torch.no_grad()
def generate(
    model: UNet, noise: torch.Tensor, below: torch.Tensor | None = None, seed: int = 0
) -> torch.Tensor:
    """Masks from ``noise`` by Heun's method on the flow, in -1..1."""
    x = noise
    count = len(x)
    level = None
    if below is not None:
        generator = torch.Generator(noise.device).manual_seed(seed)
        extra = torch.randn(below.shape, device=noise.device, generator=generator)
        below = (1 - BELOW_SAMPLE) * below + BELOW_SAMPLE * extra
        level = torch.full((count,), BELOW_SAMPLE, device=noise.device)

    def velocity(x: torch.Tensor, t: float) -> torch.Tensor:
        inputs = x if below is None else torch.cat([x, below], dim=1)
        with torch.autocast(device_type="cuda", dtype=torch.bfloat16):
            return model(inputs, torch.full((count,), t, device=x.device), level).float()

    times = np.linspace(1.0, 0.0, SAMPLE_STEPS + 1)
    for now, then in itertools.pairwise(times):
        slope = velocity(x, float(now))
        guess = x + (then - now) * slope
        if then > 0:
            slope = 0.5 * (slope + velocity(guess, float(then)))
            guess = x + (then - now) * slope
        x = guess
    return x.clamp(-1, 1)


def set_name(name: str, count: str, step: int) -> str:
    return f"{name}-n{count}-s{step // 1000}k"


def sample(
    name: str,
    count: str,
    step: int,
    below_name: str | None = None,
    folds: list[int] | None = None,
) -> str:
    kind = KINDS[name]
    device = "cuda"
    torch.set_num_threads(THREADS)
    out = set_name(name, count, step)
    for k, fold in enumerate(load_folds()):
        if folds is not None and k not in folds:
            continue
        model = network(kind).to(device)
        weights = model_dir(name, count, k) / f"step{step}.pt"
        model.load_state_dict(torch.load(weights, map_location=device, weights_only=True))
        model.eval()
        generator = torch.Generator(device).manual_seed(SEED + 1000 * k)
        noise = torch.randn(
            (len(fold), 1, kind.size, kind.size), device=device, generator=generator
        )
        below = None
        if kind.below is not None:
            if below_name is None:
                message = f"{name} needs --below, a set of {kind.below} px"
                raise ValueError(message)
            paths = sorted((levels.set_dir(kind.below, below_name) / f"fold{k}").glob("*.png"))
            below = _enlarged(targets(paths[: len(fold)], device), kind.size)
        masks = []
        for start in range(0, len(fold), 64):
            part = None if below is None else below[start : start + 64]
            masks.append(generate(model, noise[start : start + 64], part, SEED + 2000 * k + start))
        grey = ((torch.cat(masks)[:, 0] + 1) * 127.5).round().clamp(0, 255).byte().cpu().numpy()
        folder = levels.set_dir(kind.size, out) / f"fold{k}"
        folder.mkdir(parents=True, exist_ok=True)
        for n, picture in enumerate(grey):
            Image.fromarray(picture).save(folder / f"{n:04d}.png")
        del model
        torch.cuda.empty_cache()
    sys.stdout.write(f"sampled {out} -> {levels.set_dir(kind.size, out)}\n")
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", maxsplit=1)[0])
    commands = parser.add_subparsers(dest="command", required=True)
    trained = commands.add_parser("train")
    trained.add_argument("kind", choices=KINDS)
    trained.add_argument("fold", type=int)
    trained.add_argument("count", choices=COUNTS)
    sampled = commands.add_parser("sample")
    sampled.add_argument("kind", choices=KINDS)
    sampled.add_argument("count", choices=COUNTS)
    sampled.add_argument("step", type=int)
    sampled.add_argument("--below")
    sampled.add_argument("--folds", type=int, nargs="+", help="only these folds (the twin test)")
    arguments = parser.parse_args()
    if arguments.command == "train":
        train(arguments.kind, arguments.fold, arguments.count)
    else:
        sample(arguments.kind, arguments.count, arguments.step, arguments.below, arguments.folds)


if __name__ == "__main__":
    main()
