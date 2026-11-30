"""Baseline sets that the harness must catch, each in the layout of a judged set.

    env OMP_NUM_THREADS=1 nice -n 10 local_data/fantasy-env/bin/python \
        experiments/073-fantasy-harness/baselines.py [NAME...]   # all sets and probes

Each set has, per fold *k*, as many masks as fold *k* holds, in
``local_data/fantasy-harness/sets/<name>/fold<k>/``:

* ``copy``: training masks (the other four folds, none twice), each turned or mirrored at random.
  Faithful by construction, so **novelty** must reject it.
* ``noise``: thresholded fractal noise with the set's coast dimension (a fractional Brownian
  surface, spectral exponent ``NOISE_BETA``) on a round mass, at the land share of a real mask of
  fold *k*. Unique and with a fractal coast, so **fidelity** (register and classifiers) must reject
  it.
* ``detail``: the masks of fold *k* themselves, reduced to a quarter and enlarged again, so the
  layout is theirs and the detail under about four pixels is lost. The rows of detail and the
  patch classifiers must reject it, while the rows of the whole shape may pass.
* ``detail2``: the same reduced to a half: detail under about two pixels lost. A probe of how fine a
  loss the harness sees, not part of the gate.
* ``edge``: the masks of fold *k* with only their grey redrawn (``render`` of the mask itself,
  each pixel kept on its side of level 128). The land is the owner's own, so every detector of the
  land gives the owner's numbers and the classifiers (which see the land) see the owner's masks; it
  tests the detectors that read the grey: curls (traced at sub-pixel level) and the edge row.

* ``defjord`` and ``detwig`` (probes of the fjord row, judged by the register only): the masks of
  fold *k* with their sea channels filled with land, those narrower than 16 px (fjords, cracks)
  or only those narrower than 6 px (the fjords' twigs). The sea filled is what an opening of the
  sea by a disc of radius 8 or 3 does not reach.

``noise``, ``detail``, ``detail2`` and ``edge`` get one edge: ``render`` thresholds a smooth field
at ``SUPER`` times the resolution and reduces it with a bilinear filter, which gives the dataset's
share of grey coast pixels and how a grey level follows the land around it (experiment 073's edge
row). Inside land and sea they are exactly 255 and 0, where the owner's pictures carry a few levels
of noise from their source: a difference the register's edge row sees and the classifiers, which
judge the land (level 128 or more), do not.
"""

from __future__ import annotations

import sys

import numpy as np
from common import LAND_LEVEL, OUT, SIDE, d4, load, mask_path, parallel
from folds import load_folds
from PIL import Image
from scipy import ndimage

SEED = 7303
NOISE_BETA = 3.6
ENVELOPE = 1.6
SUPER = 4
REDUCE = {"detail": 4, "detail2": 2, "edge": 1}
FILL = {"defjord": 8, "detwig": 3}


def render(field: np.ndarray, level: float) -> np.ndarray:
    """A grey mask of ``SIDE`` px from a smooth field given at ``SIDE * SUPER`` px: land where
    the field exceeds ``level``, reduced with a bilinear filter (a grey edge, 0 and 255 inside)."""
    inside = Image.fromarray(np.where(field > level, 255.0, 0.0).astype(np.float32), mode="F")
    grey = np.asarray(inside.resize((SIDE, SIDE), Image.Resampling.BILINEAR))
    return np.clip(grey + 0.5, 0, 255).astype(np.uint8)


def _enlarged(picture: np.ndarray) -> np.ndarray:
    image = Image.fromarray(picture.astype(np.float32), mode="F")
    return np.asarray(image.resize((SIDE * SUPER,) * 2, Image.Resampling.BICUBIC))


def noise_mask(rng: np.random.Generator, land_share: float) -> np.ndarray:
    frequency = np.fft.fftfreq(SIDE)
    radius = np.hypot(*np.meshgrid(frequency, frequency, indexing="ij"))
    radius[0, 0] = 1.0
    spectrum = radius ** (-NOISE_BETA / 2) * np.exp(2j * np.pi * rng.random((SIDE, SIDE)))
    spectrum[0, 0] = 0
    field = np.fft.ifft2(spectrum).real
    field /= field.std()
    y, x = np.mgrid[:SIDE, :SIDE] / (SIDE - 1) - 0.5
    field += ENVELOPE * (1 - 4 * (x**2 + y**2) / 0.45**2) * 0.5
    level = float(np.quantile(field, 1 - land_share))
    return render(_enlarged(field), level)


def reduced_mask(grey: np.ndarray, reduce: int) -> np.ndarray:
    """The mask reduced ``reduce`` times and drawn again at its size. With ``reduce`` 1 only the
    grey is redrawn: every pixel keeps its side of level 128, so the land is the mask's own."""
    if reduce == 1:
        drawn = render(_enlarged(grey), 127.5)
        land = grey >= LAND_LEVEL
        return np.where(land, np.maximum(drawn, LAND_LEVEL), np.minimum(drawn, LAND_LEVEL - 1))
    side = SIDE // reduce
    small = np.asarray(Image.fromarray(grey).resize((side, side), Image.Resampling.BOX))
    return render(_enlarged(small), 127.5)


def filled_mask(grey: np.ndarray, radius: float) -> np.ndarray:
    """The mask with land where its sea is narrower than ``2 * radius``: sea that the opening of
    the sea by a disc of ``radius`` (exact distance transforms) does not reach."""
    sea = grey < LAND_LEVEL
    inner = ndimage.distance_transform_edt(sea) > radius
    reached = ndimage.distance_transform_edt(~inner) <= radius
    return np.where(sea & ~reached, 255, grey).astype(np.uint8)


def _filled(job: tuple[str, int]) -> np.ndarray:
    name, mask_id = job
    return filled_mask(load(mask_path(mask_id)), FILL[name])


def _reduced(job: tuple[str, int]) -> np.ndarray:
    name, mask_id = job
    return reduced_mask(load(mask_path(mask_id)), REDUCE[name])


def _write(name: str, masks: list[list[np.ndarray]]) -> None:
    for k, fold in enumerate(masks):
        target = OUT / "sets" / name / f"fold{k}"
        target.mkdir(parents=True, exist_ok=True)
        for old in target.glob("*.png"):
            old.unlink()
        for n, grey in enumerate(fold):
            Image.fromarray(grey, mode="L").save(target / f"{n:04d}.png")
    sys.stdout.write(f"{name}: {sum(len(fold) for fold in masks)} masks\n")
    sys.stdout.flush()


def build(names: list[str]) -> None:
    folds = load_folds()
    if "copy" in names:
        rng = np.random.default_rng(SEED)
        copies = []
        for k, fold in enumerate(folds):
            # distinct sources: a mask twice in one fold could be learnt from one half of the
            # classifier test and recognised in the other
            train = [i for j, other in enumerate(folds) if j != k for i in other]
            sources = rng.choice(train, size=len(fold), replace=False)
            turns = rng.integers(8, size=len(fold))
            copies.append(
                [
                    np.ascontiguousarray(d4(load(mask_path(int(i))), int(turn)))
                    for i, turn in zip(sources, turns, strict=True)
                ]
            )
        _write("copy", copies)
    if "noise" in names:
        rng = np.random.default_rng(SEED + 1)
        noises = []
        for fold in folds:
            shares = [float((load(mask_path(i)) >= 128).mean()) for i in fold]
            noises.append([noise_mask(rng, share) for share in shares])
        _write("noise", noises)
    for table, function in ((REDUCE, _reduced), (FILL, _filled)):
        for name in table:
            if name in names:
                jobs = [(name, mask_id) for fold in folds for mask_id in fold]
                found = iter(parallel(function, jobs))
                _write(name, [[next(found) for _ in fold] for fold in folds])


SETS = ("copy", "noise", *REDUCE)
PROBES = tuple(FILL)


if __name__ == "__main__":
    build(sys.argv[1:] or [*SETS, *PROBES])
