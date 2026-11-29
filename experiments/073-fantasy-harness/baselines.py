"""Baseline sets that the harness must catch, each in the layout of a judged set.

    nice -n 10 local_data/fantasy-env/bin/python experiments/073-fantasy-harness/baselines.py

Each set has, per fold *k*, as many masks as fold *k* holds, in
``local_data/fantasy-harness/sets/<name>/fold<k>/``:

* ``copy``: training masks (the other four folds), each turned or mirrored at random. Faithful by
  construction, so **novelty** must reject it.
* ``noise``: thresholded fractal noise with the set's coast dimension (a fractional Brownian
  surface, spectral exponent ``NOISE_BETA``) on a round mass, at the land share of a real mask of
  fold *k*. Unique and with a fractal coast, so **fidelity** (register and classifiers) must reject
  it.
* ``detail``: the masks of fold *k* themselves, reduced to a quarter and enlarged again, so the
  layout is theirs and the detail under about four pixels is lost. The rows of detail and the
  patch classifiers must reject it, while the rows of the whole shape may pass.

All three get the dataset's grey coast: a linear ramp ``RAMP_PX`` wide across the 0.5 level of a
smooth field.
"""

from __future__ import annotations

import sys

import numpy as np
from common import OUT, SIDE, d4, load, mask_path
from folds import load_folds
from PIL import Image
from scipy import ndimage

SEED = 7303
NOISE_BETA = 3.6
ENVELOPE = 1.6
RAMP_PX = 1.6
REDUCE = 4


def ramp(field: np.ndarray, level: float) -> np.ndarray:
    """A grey mask from a smooth field: 255 above ``level``, a linear ramp ``RAMP_PX`` wide."""
    rows, columns = np.gradient(field)
    slope = np.maximum(np.hypot(rows, columns), 1e-9)
    grey = 0.5 + (field - level) / (slope * RAMP_PX)
    return (np.clip(grey, 0, 1) * 255 + 0.5).astype(np.uint8)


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
    return ramp(field, level)


def detail_mask(grey: np.ndarray) -> np.ndarray:
    small = Image.fromarray(grey).resize((SIDE // REDUCE,) * 2, Image.Resampling.BOX)
    large = small.resize((SIDE, SIDE), Image.Resampling.BICUBIC)
    field = ndimage.gaussian_filter(np.asarray(large, dtype=np.float64), 0.5)
    return ramp(field, 127.5)


def build() -> None:
    folds = load_folds()
    rng = np.random.default_rng(SEED)
    for name in ("copy", "noise", "detail"):
        for k, fold in enumerate(folds):
            target = OUT / "sets" / name / f"fold{k}"
            target.mkdir(parents=True, exist_ok=True)
            for old in target.glob("*.png"):
                old.unlink()
            train = [i for j, other in enumerate(folds) if j != k for i in other]
            for n, mask_id in enumerate(fold):
                if name == "copy":
                    source = int(rng.choice(train))
                    grey = np.ascontiguousarray(d4(load(mask_path(source)), int(rng.integers(8))))
                elif name == "noise":
                    share = float((load(mask_path(mask_id)) >= 128).mean())
                    grey = noise_mask(rng, share)
                else:
                    grey = detail_mask(load(mask_path(mask_id)))
                Image.fromarray(grey, mode="L").save(target / f"{n:04d}.png")
        sys.stdout.write(f"{name}: {sum(len(fold) for fold in folds)} masks\n")


if __name__ == "__main__":
    build()
