"""The fantasy land generator, trained once on all the owner's masks: noise to 64 px, then 128,
256 and 512 px, then the native 1254 px grey mask (the plan's levels, without the harness's gates).

    X="env OMP_NUM_THREADS=2 nice -n 10 local_data/fantasy-env/bin/python \
       experiments/075-fantasy-cascade/cascade.py"
    $X prepare                 # the owner's masks at every level (CPU, once)
    $X train STAGE             # base64, up128, up256, up512, native (GPU, resumable, STOP)
    $X make COUNT [--seed S]   # COUNT new masks: native grey PNGs, a sheet, nearest owner's masks
    $X smoke                   # the whole chain on the CPU with a few steps, in its own root

The stages are experiment 074's: the network (``net.py``), flow matching, Heun's method, and the
level below noised as conditioning augmentation (``train.py``'s constants and turns).
- ``base64`` makes the whole mask at 64 px from noise. Its network, batch and 5k steps are the
  curve's judged point ``plus`` at 5k: both rows and novelty pass, the classifier is at chance
  (0.504), and copies are 1.0 %, under the genuine level.
- Every upper stage is fully convolutional. It sees the level below, enlarged to its own size, and
  is trained on crops and run on the whole mask. ``up128`` is the curve's cascade.

Targets: up to 512 px, the land share of each pixel (``levels.reduce``); at the native size, the
owner's grey picture itself, whose edge ramp is the finest level's target. Every mask trains every
stage, under the exact eight turns and mirrors and nothing else. Folds exist only to measure, and
the curve has measured.

Everything a ``make`` draws comes from its seed and each mask's number, so mask ``n`` of a seed is
the same mask in a batch of any size (up to the GPU's arithmetic).
"""

from __future__ import annotations

import argparse
import copy
import itertools
import json
import os
import sys
import time
from dataclasses import dataclass, replace
from pathlib import Path

# The compiler's workers count against the owner's load rule like any thread.
os.environ.setdefault("TORCHINDUCTOR_COMPILE_THREADS", "2")

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image
from scipy import ndimage

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "073-fantasy-harness"))
sys.path.insert(0, str(HERE.parent / "074-fantasy-learning-curve"))
import levels
import train as recipe
from common import LAND_LEVEL, REPO, SIDE, box, d4, load, mask_path, parallel
from folds import load_folds
from net import UNet

ROOT = REPO / "local_data" / "fantasy-cascade"
# The owner's masks at each level, shared by every run root (``prepare``).
DATA = ROOT / "data"
SEED = 7502
THREADS = 2
# A run in training checks for ``<root>/STOP`` every thousand steps: it saves its state and stops
# (exit 3); started again, it continues. The GPU is the owner's by day.
STOP_EVERY = 1000
SAVE_EVERY = 5000


@dataclass(frozen=True)
class Stage:
    name: str
    size: int
    channels: tuple[int, ...]
    batch: int
    steps: int
    below: int | None = None
    crop: int | None = None
    attention_at: int = 16
    # Masks per network call when making: the native stage holds a 1256 px picture's activations.
    make_batch: int = 64


STAGES = (
    Stage("base64", 64, (64, 128, 256, 256), 64, 5_000),
    Stage("up128", 128, (64, 128, 256), 64, 10_000, 64, 64, 0, 32),
    Stage("up256", 256, (64, 128, 256), 32, 10_000, 128, 128, 0, 16),
    Stage("up512", 512, (64, 128, 256), 32, 10_000, 256, 128, 0, 4),
    Stage("native", SIDE, (64, 128, 256), 32, 10_000, 512, 128, 0, 1),
)
BY_NAME = {stage.name: stage for stage in STAGES}


def stage_index(stage: Stage) -> int:
    return [s.name for s in STAGES].index(stage.name)


def mask_ids() -> list[int]:
    return sorted(i for fold in load_folds() for i in fold)


def data_path(size: int) -> Path:
    return DATA / f"{size}.npy"


def _level_job(job: tuple[int, int]) -> np.ndarray:
    mask_id, size = job
    grey = load(mask_path(mask_id))
    if grey.shape != (SIDE, SIDE):
        message = f"mask {mask_id} is {grey.shape}, not {SIDE} square"
        raise ValueError(message)
    return grey if size == SIDE else levels.reduce(grey, size)


def prepare() -> None:
    """Every level's targets as one uint8 stack per size, in ``mask_ids`` order."""
    ids = mask_ids()
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "ids.json").write_text(json.dumps(ids) + "\n", encoding="utf-8")
    for stage in STAGES:
        path = data_path(stage.size)
        if path.exists():
            continue
        stack = np.stack(parallel(_level_job, [(i, stage.size) for i in ids]))
        partial = path.with_name(f"{path.stem}.partial.npy")
        np.save(partial, stack)
        partial.replace(path)
        sys.stdout.write(f"{stage.name}: {stack.shape} -> {path}\n")


def network(stage: Stage) -> UNet:
    return UNet(
        stage.crop or stage.size,
        stage.channels,
        inputs=1 if stage.below is None else 2,
        attention_at=stage.attention_at,
        conditioned=stage.below is not None,
    )


def _unit(x: torch.Tensor) -> torch.Tensor:
    """A uint8 picture as -1..1."""
    return x.float() / 127.5 - 1


def _grey(x: torch.Tensor) -> torch.Tensor:
    """-1..1 as a uint8 picture."""
    return ((x + 1) * 127.5).round().clamp(0, 255).to(torch.uint8)


def _enlarged(below: torch.Tensor, size: int) -> torch.Tensor:
    return F.interpolate(below, size=(size, size), mode="bilinear", align_corners=False)


def _training_data(stage: Stage, device: str) -> tuple[torch.Tensor, torch.Tensor | None]:
    """The targets as uint8, and the level below enlarged to the stage's size as float16 (in
    -1..1), both on ``device``: about 3 GB at the native size."""
    target = torch.from_numpy(np.load(data_path(stage.size)))[:, None].to(device)
    if stage.below is None:
        return target, None
    small = torch.from_numpy(np.load(data_path(stage.below)))[:, None]
    parts = [
        _enlarged(_unit(small[start : start + 16].to(device)), stage.size).half()
        for start in range(0, len(small), 16)
    ]
    return target, torch.cat(parts)


def _batch(
    stage: Stage, target: torch.Tensor, below: torch.Tensor | None, generator: torch.Generator
) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor, torch.Tensor, torch.Tensor | None]:
    """One training batch as ``train._batch`` makes it, with only the crop of each mask read."""
    device = target.device
    count = stage.batch
    chosen = torch.randint(len(target), (count,), device=device, generator=generator)
    index = torch.randint(8, (count,), device=device, generator=generator)
    window: tuple[slice, ...] = (slice(None),) * 4
    if stage.crop is not None:
        top, left = torch.randint(
            stage.size - stage.crop + 1, (2,), generator=generator, device=device
        ).tolist()
        window = (
            slice(None),
            slice(None),
            slice(top, top + stage.crop),
            slice(left, left + stage.crop),
        )
    x0 = recipe.d4(_unit(target[window][chosen]), index)
    t = torch.sigmoid(torch.randn(count, device=device, generator=generator))
    noise = torch.randn(x0.shape, device=device, generator=generator)
    xt = (1 - t)[:, None, None, None] * x0 + t[:, None, None, None] * noise
    level = None
    if below is not None:
        cond = recipe.d4(below[window][chosen].float(), index)
        level = recipe.BELOW_NOISE * torch.rand(count, device=device, generator=generator)
        extra = torch.randn(cond.shape, device=device, generator=generator)
        cond = (1 - level)[:, None, None, None] * cond + level[:, None, None, None] * extra
        xt = torch.cat([xt, cond], dim=1)
    return x0, xt, t, noise, level


def model_dir(root: Path, stage: Stage) -> Path:
    return root / "models" / stage.name


def weights_path(root: Path, stage: Stage) -> Path:
    return model_dir(root, stage) / "final.pt"


def train(root: Path, stage: Stage, device: str) -> None:  # noqa: PLR0915 - one training loop
    """The stage's network on every mask, its averaged weights saved at 5k steps and at the end
    (``final.pt``); a ``STOP`` file saves the state and stops (exit 3)."""
    final = weights_path(root, stage)
    if final.exists():
        sys.stdout.write(f"{stage.name}: trained already\n")
        return
    cuda = device == "cuda"
    torch.set_num_threads(THREADS)
    torch.manual_seed(SEED)
    target, below = _training_data(stage, device)
    model = network(stage).to(device)
    if cuda:
        torch.backends.cudnn.benchmark = True
        model = model.to(memory_format=torch.channels_last)
    average = copy.deepcopy(model).eval().requires_grad_(requires_grad=False)
    optimiser = torch.optim.AdamW(model.parameters(), lr=recipe.LEARNING_RATE, weight_decay=0.0)
    generator = torch.Generator(device).manual_seed(SEED + 100 * stage_index(stage))
    folder = model_dir(root, stage)
    folder.mkdir(parents=True, exist_ok=True)
    state_path = folder / "state.pt"
    first = 1
    if state_path.exists():
        state = torch.load(state_path, map_location=device, weights_only=True)
        model.load_state_dict(state["model"])
        average.load_state_dict(state["average"])
        optimiser.load_state_dict(state["optimiser"])
        generator.set_state(state["generator"].cpu())  # an RNG state is a CPU byte tensor
        first = state["step"] + 1

    def save(step: int) -> None:
        state = {
            "model": model.state_dict(),
            "average": average.state_dict(),
            "optimiser": optimiser.state_dict(),
            "generator": generator.get_state(),
            "step": step,
        }
        torch.save(state, state_path.with_suffix(".tmp"))
        state_path.with_suffix(".tmp").replace(state_path)

    parameters = sum(p.numel() for p in model.parameters())
    sys.stdout.write(f"{stage.name}: {parameters / 1e6:.1f}M parameters, from step {first}\n")
    forward = torch.compile(model) if cuda else model
    started = time.time()
    for step in range(first, stage.steps + 1):
        x0, xt, t, noise, level = _batch(stage, target, below, generator)
        for group in optimiser.param_groups:
            group["lr"] = recipe.LEARNING_RATE * min(1.0, step / recipe.WARMUP)
        inputs = xt.contiguous(memory_format=torch.channels_last) if cuda else xt
        with torch.autocast(device_type=device, dtype=torch.bfloat16, enabled=cuda):
            velocity = forward(inputs, t, level)
        loss = F.mse_loss(velocity.float(), noise - x0)
        optimiser.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimiser.step()
        decay = min(recipe.EMA, (1 + step) / (10 + step))
        with torch.no_grad():
            torch._foreach_lerp_(list(average.parameters()), list(model.parameters()), 1 - decay)
        if step % STOP_EVERY == 0 or step == stage.steps:
            sys.stdout.write(
                f"{stage.name} step {step}: loss {loss.item():.4f}, "
                f"{(time.time() - started) / (step - first + 1) * 1000:.0f} ms/step\n"
            )
            sys.stdout.flush()
        if step == stage.steps:
            torch.save(average.state_dict(), final.with_suffix(".tmp"))
            final.with_suffix(".tmp").replace(final)
            state_path.unlink(missing_ok=True)
        elif step % SAVE_EVERY == 0:
            torch.save(average.state_dict(), folder / f"step{step}.pt")
            save(step)
        elif step % STOP_EVERY == 0 and (root / "STOP").exists():
            save(step)
            sys.stdout.write(f"{stage.name}: stopped at step {step}\n")
            raise SystemExit(3)


def _noise(shape: tuple[int, ...], seed: int, number: int, stage: int, device: str) -> torch.Tensor:
    """Noise of one mask of one stage, from the seed and the mask's number alone."""
    key = (seed * 1_000_003 + number * 101 + stage * 7) % (2**63)
    return torch.randn(shape, generator=torch.Generator(device).manual_seed(key), device=device)


@torch.no_grad()
def flow(
    model: UNet,
    noise: torch.Tensor,
    below: torch.Tensor | None,
    steps: int,
    device: str,
) -> torch.Tensor:
    """Masks from ``noise`` by Heun's method on the flow, in -1..1 (``train.generate``); ``below``
    is the level below, already enlarged and noised to ``recipe.BELOW_SAMPLE``."""
    x = noise
    count = len(x)
    level = None if below is None else torch.full((count,), recipe.BELOW_SAMPLE, device=device)

    def velocity(x: torch.Tensor, t: float) -> torch.Tensor:
        inputs = x if below is None else torch.cat([x, below], dim=1)
        with torch.autocast(device_type=device, dtype=torch.bfloat16, enabled=device == "cuda"):
            return model(inputs, torch.full((count,), t, device=device), level).float()

    times = np.linspace(1.0, 0.0, steps + 1)
    for now, then in itertools.pairwise(times):
        slope = velocity(x, float(now))
        guess = x + (then - now) * slope
        if then > 0:
            slope = 0.5 * (slope + velocity(guess, float(then)))
            guess = x + (then - now) * slope
        x = guess
    return x.clamp(-1, 1)


def _padding(stage: Stage) -> tuple[int, int]:
    """Rows before and after that make the stage's size a multiple of its network's downsampling
    (1254 is not one of 4: the strided halves and the doubling would differ by a pixel)."""
    total = (-stage.size) % (2 ** (len(stage.channels) - 1))
    return total // 2, total - total // 2


def _stage_masks(  # noqa: PLR0913 - one stage of making
    stage: Stage,
    model: UNet,
    below: torch.Tensor | None,
    numbers: list[int],
    *,
    seed: int,
    steps: int,
    device: str,
) -> torch.Tensor:
    """One stage's masks for the given mask numbers, as uint8 on the CPU; ``below`` is the level
    below as uint8 (one per number)."""
    k = stage_index(stage)
    before, after = _padding(stage)
    side = stage.size + before + after
    noise = torch.cat([_noise((1, 1, side, side), seed, n, k, device) for n in numbers])
    condition = None
    if below is not None:
        enlarged = _enlarged(_unit(below.to(device)), stage.size)
        if before or after:
            enlarged = F.pad(enlarged, (before, after, before, after), mode="reflect")
        extra = torch.cat([_noise((1, 1, side, side), seed, n, k + 50, device) for n in numbers])
        condition = (1 - recipe.BELOW_SAMPLE) * enlarged + recipe.BELOW_SAMPLE * extra
    x = flow(model, noise, condition, steps, device)
    return _grey(x[:, :, before : before + stage.size, before : before + stage.size]).cpu()


def make(  # noqa: PLR0913 - the run's settings
    root: Path,
    count: int,
    *,
    seed: int,
    device: str,
    steps: int = recipe.SAMPLE_STEPS,
    out: Path | None = None,
) -> Path:
    """``count`` new masks through every stage: ``NNNN.png`` at the native size, the levels below
    in ``levels/<size>/``, ``sheet.png``, ``nearest.json`` and ``levels.json``
    (``_consistency``)."""
    out = out or root / "made" / f"seed{seed}"
    torch.set_num_threads(THREADS)
    numbers = list(range(count))
    below = None
    timing = {}
    made: dict[int, np.ndarray] = {}
    for stage in STAGES:
        model = network(stage).to(device)
        state = torch.load(weights_path(root, stage), map_location=device, weights_only=True)
        model.load_state_dict(state)
        model.eval()
        started = time.time()
        parts = []
        for start in range(0, count, stage.make_batch):
            part = numbers[start : start + stage.make_batch]
            part_below = None if below is None else below[start : start + len(part)]
            parts.append(
                _stage_masks(stage, model, part_below, part, seed=seed, steps=steps, device=device)
            )
        below = torch.cat(parts)
        made[stage.size] = below[:, 0].numpy()
        timing[stage.name] = round((time.time() - started) / count, 2)
        folder = out if stage.size == SIDE else out / "levels" / str(stage.size)
        folder.mkdir(parents=True, exist_ok=True)
        for n, picture in zip(numbers, below[:, 0].numpy(), strict=True):
            Image.fromarray(picture).save(folder / f"{n:04d}.png")
        del model
        if device == "cuda":
            torch.cuda.empty_cache()
        sys.stdout.write(f"{stage.name}: {timing[stage.name]} s a mask\n")
        sys.stdout.flush()
    _sheet(sorted(out.glob("[0-9][0-9][0-9][0-9].png")), out / "sheet.png")
    nearest = _nearest(out / "levels" / "64")
    nearest["seconds_per_mask"] = timing
    (out / "nearest.json").write_text(json.dumps(nearest, indent=1) + "\n", encoding="utf-8")
    consistency = _consistency(made)
    (out / "levels.json").write_text(json.dumps(consistency, indent=1) + "\n", encoding="utf-8")
    for pair, found in consistency["pairs"].items():
        sys.stdout.write(
            f"{pair}: land IoU median {found['iou_median']:.3f}, min {found['iou_min']:.3f}; "
            f"land share off by {found['share_median']:.4f} (max {found['share_max']:.4f})\n"
        )
    for size, found in consistency["seas"].items():
        sys.stdout.write(
            f"enclosed seas at {size}: {found['made_mean']:.2f} a mask, "
            f"two or more in {found['made_two']:.2f} (owner's {found['owner_mean']:.2f}, "
            f"{found['owner_two']:.2f})\n"
        )
    sys.stdout.write(
        f"made {count} -> {out}; nearest owner's mask at 64 px: median "
        f"{nearest['made_median']:.3f}, max {nearest['made_max']:.3f} "
        f"(owner's masks to each other: median {nearest['owner_median']:.3f}, "
        f"max {nearest['owner_max']:.3f})\n"
    )
    return out


def _land_iou(a: np.ndarray, b: np.ndarray) -> float:
    a, b = a >= LAND_LEVEL, b >= LAND_LEVEL
    return float((a & b).sum() / max(1, (a | b).sum()))


def _pair(above: np.ndarray, below: np.ndarray, *, binarize: bool) -> dict:
    """How faithfully masks at a finer level keep the masks they were made from: each reduced to
    the coarser size (the land share of each pixel, as ``levels.reduce`` when ``binarize``)."""
    size = below.shape[-1]
    reduced = np.stack(
        [
            levels.reduce(picture, size)
            if binarize
            else np.round(box(picture, size) * 255).astype(np.uint8)
            for picture in above
        ]
    )
    ious = [_land_iou(r, b) for r, b in zip(reduced, below, strict=True)]
    shares = np.abs(reduced.mean(axis=(1, 2)) - below.mean(axis=(1, 2))) / 255
    return {
        "iou_median": float(np.median(ious)),
        "iou_min": float(np.min(ious)),
        "share_median": float(np.median(shares)),
        "share_max": float(np.max(shares)),
    }


def _enclosed_seas(picture: np.ndarray) -> int:
    """Sea pieces that do not touch the frame, of 500 native px or more (4-connected; a quick
    count beside the harness's ``enclosed_seas_ge_500``, not the same measurement)."""
    labels, count = ndimage.label(picture < LAND_LEVEL)
    if count == 0:
        return 0
    border = np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]]))
    areas = np.bincount(labels.ravel(), minlength=count + 1)
    least = 500 * (picture.shape[-1] / SIDE) ** 2
    keep = areas >= least
    keep[0] = False
    keep[border] = False
    return int(keep.sum())


def _consistency(made: dict[int, np.ndarray]) -> dict:
    """Each upper stage against the level it was made from, the whole chain (native against
    64 px), and enclosed seas at each level beside the owner's masks at that level. The upper
    stages train on crops and run on whole masks: a stage that drifts from its level shows here."""
    sizes = sorted(made)
    pairs = {
        f"{large} on {small}": _pair(made[large], made[small], binarize=large == SIDE)
        for small, large in itertools.pairwise(sizes)
    }
    pairs[f"{SIDE} on {sizes[0]}"] = _pair(made[SIDE], made[sizes[0]], binarize=True)
    seas = {}
    for size in sizes:
        owner = [_enclosed_seas(picture) for picture in np.load(data_path(size), mmap_mode="r")]
        found = [_enclosed_seas(picture) for picture in made[size]]
        seas[str(size)] = {
            "made_mean": float(np.mean(found)),
            "made_two": float(np.mean(np.asarray(found) >= 2)),
            "owner_mean": float(np.mean(owner)),
            "owner_two": float(np.mean(np.asarray(owner) >= 2)),
        }
    return {"pairs": pairs, "seas": seas}


def _sheet(paths: list[Path], target: Path, thumb: int = 256, columns: int = 8) -> None:
    """The masks in a grid, each reduced to ``thumb`` px, on a grey ground."""
    shown = paths[:48]
    rows = (len(shown) + columns - 1) // columns
    gap = 6
    sheet = Image.new("L", (columns * (thumb + gap) + gap, rows * (thumb + gap) + gap), 96)
    for n, path in enumerate(shown):
        with Image.open(path) as picture:
            small = picture.convert("L").resize((thumb, thumb), Image.Resampling.BOX)
        sheet.paste(
            small, (gap + (n % columns) * (thumb + gap), gap + (n // columns) * (thumb + gap))
        )
    sheet.save(target)


def _turned(masks: np.ndarray) -> np.ndarray:
    """Each mask's eight exact turns and mirrors, flattened: (count * 8, pixels) as float32."""
    variants = [d4(masks, index) for index in range(8)]
    return np.stack(variants, axis=1).reshape(len(masks) * 8, -1).astype(np.float32)


def _overlaps(queries: np.ndarray, owner: np.ndarray) -> np.ndarray:
    """IoU of each query's land with each owner's mask, best of the owner's eight turns:
    (queries, owner masks)."""
    turned = _turned(owner)
    a = queries.reshape(len(queries), -1).astype(np.float32)
    inter = a @ turned.T
    union = a.sum(1)[:, None] + turned.sum(1)[None] - inter
    return (inter / np.maximum(union, 1)).reshape(len(a), len(owner), 8).max(axis=2)


def _nearest(made_dir: Path) -> dict:
    """How near each made mask lies to its nearest owner's mask at 64 px (land at 128 or more,
    best of the eight turns), against how near the owner's masks lie to each other."""
    owner = np.load(data_path(64)) >= LAND_LEVEL
    made = np.stack([load(p) for p in sorted(made_dir.glob("*.png"))]) >= LAND_LEVEL
    to_owner = _overlaps(made, owner)
    among = _overlaps(owner, owner)
    np.fill_diagonal(among, 0)
    ids = mask_ids()
    best_owner = among.max(axis=1)
    return {
        "made": [
            {"mask": n, "nearest": ids[int(row.argmax())], "overlap": round(float(row.max()), 4)}
            for n, row in enumerate(to_owner)
        ],
        "made_median": float(np.median(to_owner.max(axis=1))),
        "made_max": float(to_owner.max()),
        "owner_median": float(np.median(best_owner)),
        "owner_max": float(best_owner.max()),
        "owner_p99": float(np.quantile(best_owner, 0.99)),
    }


def smoke(device: str) -> None:
    """The whole chain with every stage trained for two steps on two masks a batch, and one mask
    made with two steps of the flow, in ``<ROOT>/smoke`` (its models are thrown away first)."""
    root = ROOT / "smoke"
    for stage in STAGES:
        for path in model_dir(root, stage).glob("*.pt"):
            path.unlink()
    for stage in STAGES:
        train(root, replace(stage, batch=2, steps=2), device)
    out = make(root, 2, seed=1, device=device, steps=2)
    sys.stdout.write(f"smoke passed: {out}\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", maxsplit=1)[0])
    parser.add_argument("--root", type=Path, default=ROOT, help="where models and masks go")
    parser.add_argument("--device", default="cuda")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("prepare")
    trained = commands.add_parser("train")
    trained.add_argument("stage", choices=BY_NAME)
    made = commands.add_parser("make")
    made.add_argument("count", type=int)
    made.add_argument("--seed", type=int, default=1)
    made.add_argument("--steps", type=int, default=recipe.SAMPLE_STEPS)
    commands.add_parser("smoke")
    arguments = parser.parse_args()
    if arguments.command == "prepare":
        prepare()
    elif arguments.command == "train":
        train(arguments.root, BY_NAME[arguments.stage], arguments.device)
    elif arguments.command == "make":
        make(
            arguments.root,
            arguments.count,
            seed=arguments.seed,
            device=arguments.device,
            steps=arguments.steps,
        )
    else:
        smoke(arguments.device)


if __name__ == "__main__":
    main()
