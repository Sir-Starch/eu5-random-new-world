"""The generator's own fantasy lands (``rnw.fantasy_land`` and its kernels, as the model file
makes them), measured as a whole chain against the owner's masks and the first night's masks: the
acceptance of a model file before it ships.

    X="env OPENBLAS_NUM_THREADS=16 RNW_THREADS=16 nice -n 10 \
       local_data/fantasy-env/bin/python experiments/075-fantasy-cascade/chain.py"
    $X make 48 --out probe/chain/NAME [--seed 1]   # native PNGs, levels/<size>/, timing.json
    $X measure probe/chain/NAME [made/seed1 ...]   # each set beside the owner's masks

Paths are relative to ``local_data/fantasy-cascade``. ``measure`` reads, at every level: enclosed
seas of 500 native px or more (a mask on average, and the share with two or more); thin sea (the
sea an opening removes, ``stagecheck``); specks, the pieces of sea and of land under 30 px of the
level; at the native size the mean grey one pixel into the sea and into the land; and how near
each mask lies to its nearest owner's mask at 64 px.
"""

from __future__ import annotations

import argparse
import json
import resource
import sys
import time
from pathlib import Path

import cascade
import numpy as np
import stagecheck
from cascade import DATA, LAND_LEVEL, ROOT, SIDE
from export import OUT, fantasy_land
from PIL import Image
from scipy import ndimage

SIZES = [stage.size for stage in cascade.STAGES]
# A speck: a piece of sea or land smaller than this many pixels of its level.
SPECK = 30


def make(count: int, out: Path, seed: int) -> None:
    """``count`` masks of seeds ``seed`` .. ``seed + count - 1``, with every level and the time
    of each."""
    model = fantasy_land.read(OUT.read_bytes())
    seconds = []
    for n in range(count):
        levels: list[np.ndarray] = []
        started = time.time()
        _ = fantasy_land.make(model, seed + n, levels=levels)
        seconds.append(time.time() - started)
        for stage, picture in zip(model.stages, levels, strict=True):
            folder = out if stage.size == model.side else out / "levels" / str(stage.size)
            folder.mkdir(parents=True, exist_ok=True)
            Image.fromarray(picture).save(folder / f"{n:04d}.png")
        sys.stdout.write(f"{n:04d}: {seconds[-1]:.1f} s\n")
        sys.stdout.flush()
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20
    timing = {
        "seconds_median": float(np.median(seconds)),
        "peak_gib": round(peak, 2),
        "stages": [
            {"name": s.name, "steps": s.steps, "heun": s.heun, "start": s.start}
            for s in model.stages
        ],
    }
    (out / "timing.json").write_text(json.dumps(timing, indent=1) + "\n", encoding="utf-8")
    sys.stdout.write(json.dumps(timing) + "\n")


def _ramp(picture: np.ndarray) -> tuple[float, float]:
    land = picture >= LAND_LEVEL
    distance = np.where(
        land, ndimage.distance_transform_edt(land), -ndimage.distance_transform_edt(~land)
    )
    step = np.round(distance).astype(int)
    return float(picture[step == -1].mean()), float(picture[step == 1].mean())


def _thin(picture: np.ndarray) -> float:
    sea = picture < LAND_LEVEL
    radius = 2 if picture.shape[0] == SIDE else 1
    opened = ndimage.binary_opening(sea, stagecheck._disk(radius))  # noqa: SLF001
    return float((sea & ~opened).sum() * (SIDE / picture.shape[0]) ** 2 / 1e3)


def _specks(picture: np.ndarray) -> tuple[int, int]:
    """Pieces of sea and of land smaller than ``SPECK`` pixels of the level: the grain a flow
    of too few steps leaves near a coast."""
    land = picture >= LAND_LEVEL
    found = []
    for field in (~land, land):
        labels, _ = ndimage.label(field)
        found.append(int((np.bincount(labels.ravel())[1:] < SPECK).sum()))
    return found[0], found[1]


def _row(label: str, pictures: list[np.ndarray]) -> str:
    seas = np.asarray([cascade._enclosed_seas(p) for p in pictures])  # noqa: SLF001
    thin = np.mean([_thin(p) for p in pictures])
    specks = np.asarray([_specks(p) for p in pictures])
    text = (
        f"  {label:14s} n={len(pictures):3d}  enclosed {seas.mean():.2f} "
        f"(two+ {np.mean(seas >= 2):.2f})  thin sea {thin:5.2f}k  "
        f"specks sea/land {specks[:, 0].mean():5.1f}/{specks[:, 1].mean():5.1f}"
    )
    if pictures[0].shape[0] == SIDE:
        ramps = np.asarray([_ramp(p) for p in pictures])
        text += f"  grey at -1/+1 px {ramps[:, 0].mean():.1f}/{ramps[:, 1].mean():.1f}"
    return text + "\n"


def _set(folder: Path, size: int) -> list[np.ndarray]:
    level = folder if size == SIDE else folder / "levels" / str(size)
    return [stagecheck._read(level, n) for n in stagecheck._numbers(level)]  # noqa: SLF001


def measure(folders: list[Path]) -> None:
    for size in SIZES[1:]:
        sys.stdout.write(f"{size} px\n")
        owner = [np.asarray(p) for p in np.load(DATA / f"{size}.npy", mmap_mode="r")]
        sys.stdout.write(_row("owner's", owner))
        for folder in folders:
            sys.stdout.write(_row(folder.name, _set(folder, size)))
    for folder in folders:
        nearest = cascade._nearest(folder / "levels" / "64")  # noqa: SLF001
        sys.stdout.write(
            f"{folder.name}: nearest owner's mask at 64 px, median {nearest['made_median']:.3f} "
            f"max {nearest['made_max']:.3f} (the owner's masks to each other: median "
            f"{nearest['owner_median']:.3f}, max {nearest['owner_max']:.3f})\n"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = parser.add_subparsers(dest="command", required=True)
    m = sub.add_parser("make")
    m.add_argument("count", type=int)
    m.add_argument("--out", type=Path, required=True)
    m.add_argument("--seed", type=int, default=1)
    e = sub.add_parser("measure")
    e.add_argument("folders", type=Path, nargs="+")
    args = parser.parse_args()
    if args.command == "make":
        make(args.count, ROOT / args.out, args.seed)
    else:
        measure([ROOT / folder for folder in args.folders])


if __name__ == "__main__":
    main()
