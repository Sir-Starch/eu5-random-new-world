"""Shared paths, loading and the symmetry group of the fantasy-mask harness.

The harness measures sets of masks (the owner's, or a generator's) against the owner's set: see
``README.md`` beside this file and ``docs/fantasy-land-plan.md``. A *set* is a directory of grey PNG
masks (white land, black sea), any names; the owner's set is ``local_data/fantasy-masks/masks``
with ids from the dataset's manifest (experiment 072).
"""

from __future__ import annotations

import hashlib
import json
import os
from multiprocessing import Pool
from pathlib import Path
from typing import TYPE_CHECKING

# One thread per worker process: the harness parallelises over masks (owner's load rule).
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import numpy as np
from PIL import Image

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator, Sequence

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
DATASET = REPO / "experiments" / "072-fantasy-landmasks"
MANIFEST = DATASET / "manifest.json"
MASKS = REPO / "local_data" / "fantasy-masks" / "masks"
OUT = REPO / "local_data" / "fantasy-harness"
FOLDS = HERE / "folds.json"
LAND_LEVEL = 128
SIDE = 1254
# The owner's load rule for long jobs: about 16 threads in all, at nice 10.
WORKERS = 12


def manifest() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def mask_path(mask_id: int) -> Path:
    return MASKS / f"{mask_id:04d}.png"


def load(path: Path) -> np.ndarray:
    """The grey mask, uint8, 255 = land."""
    with Image.open(path) as picture:
        return np.asarray(picture.convert("L"))


def land(grey: np.ndarray) -> np.ndarray:
    return grey >= LAND_LEVEL


def file_key(path: Path) -> str:
    """A cache key that changes with the file's bytes."""
    return hashlib.sha256(path.read_bytes()).hexdigest()[:24]


def fingerprint(directory: Path) -> str:
    """A key that changes with any file of a set (``directory/fold<k>/*.png``)."""
    digest = hashlib.sha256()
    for path in sorted(directory.glob("fold*/*.png")):
        digest.update(f"{path.relative_to(directory)}:{file_key(path)}\n".encode())
    return digest.hexdigest()[:24]


def set_paths(directory: Path) -> list[Path]:
    return sorted(path for path in directory.iterdir() if path.suffix.lower() == ".png")


def d4(array: np.ndarray, index: int) -> np.ndarray:
    """One of the eight exact turns and mirrors (index 0 is the identity)."""
    turned = np.rot90(array, index % 4, axes=(-2, -1))
    return np.flip(turned, axis=-1) if index >= 4 else turned


def box(array: np.ndarray, side: int) -> np.ndarray:
    """The picture reduced to ``side`` square by box averaging, as float32 in 0..1."""
    picture = Image.fromarray(np.asarray(array, dtype=np.uint8))
    return np.asarray(picture.resize((side, side), Image.Resampling.BOX), dtype=np.float32) / 255


def parallel[T, R](function: Callable[[T], R], items: Sequence[T], chunksize: int = 2) -> list[R]:
    """``function`` over ``items`` on the harness's worker count, in order (run the harness under
    ``nice -n 10``; the workers inherit it)."""
    with Pool(WORKERS) as pool:
        return pool.map(function, items, chunksize=chunksize)


def chunks[T](items: Sequence[T], size: int) -> Iterator[Sequence[T]]:
    for start in range(0, len(items), size):
        yield items[start : start + size]


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")


def read_json(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


def mean_or_zero(values: Iterable[float]) -> float:
    values = list(values)
    return float(np.mean(values)) if values else 0.0
