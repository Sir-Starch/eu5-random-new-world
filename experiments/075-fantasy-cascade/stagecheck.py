"""One stage remade from saved levels, and the fine-scale measures of a level beside the owner's:
the test that traced the first night's gaps, and the acceptance of any fix of the upper stages.

    X="env OMP_NUM_THREADS=2 nice -n 10 local_data/fantasy-env/bin/python \
       experiments/075-fantasy-cascade/stagecheck.py"
    $X owner 48                       # probe/owner/<size>/: the levels of 48 owner's masks
    $X remake up512 probe/owner/256 probe/on-owner/512 [--aug A] [--steps N] [--weights PATH]
    $X measure 512 night=made/seed1/levels/512:made/seed1/levels/256 \
                   on-owner=probe/on-owner/512:probe/owner/256
    $X split made/seed1               # where each level's enclosed seas come from

Paths are relative to ``local_data/fantasy-cascade``. ``measure`` reads each set beside the level
it was made from. Every measure is taken on land binarized at the land level:
- enclosed seas of 500 native px or more (``cascade._enclosed_seas``);
- the share of the level below's enclosed seas that open to the frame;
- thin sea, the sea an opening removes (a disk of radius 1 below the native size, 2 at it: narrower
  than about 3 px of the level, 5 at native), in thousands of native pixels.
The owner's line is all their masks; a set made from owner's levels is read beside those masks.
"""

from __future__ import annotations

import argparse
import itertools
import json
import sys
import time
from pathlib import Path

import cascade
import numpy as np
import torch
from cascade import DATA, LAND_LEVEL, ROOT, SIDE
from PIL import Image
from scipy import ndimage

SIZES = [stage.size for stage in cascade.STAGES]


def _least(size: int) -> float:
    return 500 * (size / SIDE) ** 2


def _disk(radius: int) -> np.ndarray:
    y, x = np.ogrid[-radius : radius + 1, -radius : radius + 1]
    return x * x + y * y <= radius * radius


def _enlarge(picture: np.ndarray, size: int) -> np.ndarray:
    index = np.arange(size) * picture.shape[0] // size
    return picture[np.ix_(index, index)]


def _seas(sea: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Classes (0 land, 1 sea touching the frame, 2 enclosed sea), the sea labels, and the labels
    of the enclosed seas of 500 native px or more."""
    labels, count = ndimage.label(sea)
    border = np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]]))
    classes = np.zeros(sea.shape, np.uint8)
    classes[sea] = 2
    classes[np.isin(labels, border[border > 0])] = 1
    big = np.bincount(labels.ravel(), minlength=count + 1) >= _least(sea.shape[0])
    big[0] = False
    big[border] = False
    return classes, labels, np.flatnonzero(big)


def _read(folder: Path, number: int) -> np.ndarray:
    return np.asarray(Image.open(folder / f"{number:04d}.png").convert("L"))


def _numbers(folder: Path) -> list[int]:
    return sorted(int(path.stem) for path in folder.glob("[0-9][0-9][0-9][0-9].png"))


def owner(count: int) -> None:
    """The levels of ``count`` owner's masks as PNGs, drawn once (``probe/owner_pick.json``)."""
    pick = sorted(
        np.random.default_rng(5)
        .choice(len(np.load(DATA / "64.npy", mmap_mode="r")), count, replace=False)
        .tolist()
    )
    (ROOT / "probe").mkdir(parents=True, exist_ok=True)
    (ROOT / "probe" / "owner_pick.json").write_text(json.dumps(pick) + "\n", encoding="utf-8")
    for size in SIZES:
        stack = np.load(DATA / f"{size}.npy", mmap_mode="r")
        folder = ROOT / "probe" / "owner" / str(size)
        folder.mkdir(parents=True, exist_ok=True)
        for n, index in enumerate(pick):
            Image.fromarray(np.asarray(stack[index])).save(folder / f"{n:04d}.png")
    sys.stdout.write(f"{count} owner's masks -> {ROOT / 'probe' / 'owner'}\n")


def remake(  # noqa: PLR0913 - the probe's settings
    name: str, below: Path, out: Path, *, aug: float, steps: int, weights: Path | None, seed: int
) -> None:
    """One stage from saved levels below, at another conditioning noise, steps or checkpoint."""
    cascade.recipe.BELOW_SAMPLE = aug
    stage = cascade.BY_NAME[name]
    torch.set_num_threads(cascade.THREADS)
    model = cascade.network(stage).to("cuda")
    path = weights or cascade.weights_path(ROOT, stage)
    model.load_state_dict(torch.load(path, map_location="cuda", weights_only=True))
    model.eval()
    numbers = _numbers(below)
    stack = torch.from_numpy(np.stack([_read(below, n) for n in numbers]))[:, None]
    out.mkdir(parents=True, exist_ok=True)
    started = time.time()
    for start in range(0, len(numbers), stage.make_batch):
        part = numbers[start : start + stage.make_batch]
        made = cascade._stage_masks(  # noqa: SLF001 - one stage of making, as make does
            stage,
            model,
            stack[start : start + len(part)],
            part,
            seed=seed,
            steps=steps,
            device="cuda",
        )
        for n, picture in zip(part, made[:, 0].numpy(), strict=True):
            Image.fromarray(picture).save(out / f"{n:04d}.png")
    seconds = (time.time() - started) / len(numbers)
    sys.stdout.write(
        f"{name} aug {aug}, {steps} steps: {len(numbers)} masks, {seconds:.2f} s a mask\n"
    )


def _measure(above: np.ndarray, below: np.ndarray) -> tuple[int, int, int, float]:
    size = above.shape[0]
    sea = above < LAND_LEVEL
    classes, _, enclosed = _seas(sea)
    _, small_labels, small_enclosed = _seas(below < LAND_LEVEL)
    down = _enlarge(classes, below.shape[0])
    opened = 0
    for k in small_enclosed:
        cover = np.bincount(down[small_labels == k], minlength=3)
        opened += int(cover[1] > cover[2])
    radius = 2 if size == SIDE else 1
    thin = (sea & ~ndimage.binary_opening(sea, _disk(radius))).sum() * (SIDE / size) ** 2 / 1e3
    return len(enclosed), opened, len(small_enclosed), float(thin)


def _line(label: str, rows: list[tuple[int, int, int, float]]) -> str:
    found = np.asarray(rows, dtype=float)
    return (
        f"{label:16s} n={len(found):3d}  enclosed {found[:, 0].mean():.2f}  opened "
        f"{found[:, 1].sum() / max(1.0, found[:, 2].sum()):.2f} of the enclosed below  "
        f"thin sea {found[:, 3].mean():6.2f}k native px\n"
    )


def measure(size: int, sets: list[str]) -> None:
    """Each ``label=above:below`` set beside the owner's masks at ``size``."""
    below_size = SIZES[SIZES.index(size) - 1]
    above_stack = np.load(DATA / f"{size}.npy", mmap_mode="r")
    below_stack = np.load(DATA / f"{below_size}.npy", mmap_mode="r")
    rows = [
        _measure(np.asarray(a), np.asarray(b))
        for a, b in zip(above_stack, below_stack, strict=True)
    ]
    sys.stdout.write(_line("owner's", rows))
    for item in sets:
        label, folders = item.split("=")
        above, below = (ROOT / part for part in folders.split(":"))
        rows = [_measure(_read(above, n), _read(below, n)) for n in _numbers(above)]
        sys.stdout.write(_line(label, rows))


def _origins(small: np.ndarray, large: np.ndarray) -> dict[str, int]:
    """The larger level's enclosed seas by what lay under them one level down (most of their
    pixels): the open sea (``cut``), an enclosed sea (``kept``) or land (``new``)."""
    small_classes, _, _ = _seas(small < LAND_LEVEL)
    _, labels, enclosed = _seas(large < LAND_LEVEL)
    under = _enlarge(small_classes, large.shape[0])
    found = {"cut": 0, "kept": 0, "new": 0}
    for k in enclosed:
        cover = np.bincount(under[labels == k], minlength=3)
        found[("new", "cut", "kept")[int(np.argmax(cover))]] += 1
    return found


def split(made: Path) -> None:
    """Where each level's enclosed seas come from, made against the owner's, a mask on average."""
    stacks = {size: np.load(DATA / f"{size}.npy", mmap_mode="r") for size in SIZES}
    numbers = _numbers(made)

    def level(size: int, n: int) -> np.ndarray:
        return _read(made if size == SIDE else made / "levels" / str(size), n)

    for small, large in itertools.pairwise(SIZES):
        ours = [_origins(level(small, n), level(large, n)) for n in numbers]
        theirs = [
            _origins(np.asarray(stacks[small][i]), np.asarray(stacks[large][i]))
            for i in range(len(stacks[small]))
        ]
        sys.stdout.write(
            f"{large} from {small}: "
            + "  ".join(
                f"{key} {np.mean([r[key] for r in ours]):.2f} "
                f"(owner's {np.mean([r[key] for r in theirs]):.2f})"
                for key in ("cut", "kept", "new")
            )
            + "\n"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("owner").add_argument("count", type=int)
    r = sub.add_parser("remake")
    r.add_argument("stage", choices=list(cascade.BY_NAME))
    r.add_argument("below", type=Path)
    r.add_argument("out", type=Path)
    r.add_argument("--aug", type=float, default=cascade.recipe.BELOW_SAMPLE)
    r.add_argument("--steps", type=int, default=cascade.recipe.SAMPLE_STEPS)
    r.add_argument("--weights", type=Path)
    r.add_argument("--seed", type=int, default=1)
    m = sub.add_parser("measure")
    m.add_argument("size", type=int, choices=SIZES[1:])
    m.add_argument("sets", nargs="*")
    sub.add_parser("split").add_argument("made", type=Path)
    args = parser.parse_args()
    if args.command == "owner":
        owner(args.count)
    elif args.command == "remake":
        remake(
            args.stage,
            ROOT / args.below,
            ROOT / args.out,
            aug=args.aug,
            steps=args.steps,
            weights=args.weights,
            seed=args.seed,
        )
    elif args.command == "measure":
        measure(args.size, args.sets)
    else:
        split(ROOT / args.made)


if __name__ == "__main__":
    main()
