"""How often a mask holds the owner's picked motifs: the share of its coast windows that the motif
model (``motifs.py``) puts in each picked group.

The model and the windows see the land (level 128 or more), not the grey: the grey edge is the
register's edge row. For each window size of ``motifs.SCALES`` and each of the eight turns and
mirrors of the mask, ``WINDOWS // 8`` windows centred on coast pixels (drawn by a generator seeded
from that turned picture's bytes) are embedded by the model's encoder and given to the nearest
centre of the owner's groups (``motifs.transfer``). The share of all these windows in a picked
group is the scalar ``motif_<size>_<row>`` (``row`` as on the owner's sheet). Every turn of a mask
has the same eight turned pictures, so the shares do not depend on how the mask is turned (windows
drawn from one orientation varied by up to one spread of the owner's set between turns of a mask).

The register compares the distribution of these shares over a set's masks with the owner's: a set
must hold each picked motif as often, and in as many masks, as the owner's set does. Where a
detector of the motif's geometry exists (``detectors.py``) the register has its numbers too; the
shares cover what no hand-written detector separates (``README.md``: swept arms, curling bays).
"""

from __future__ import annotations

import hashlib
from functools import cache
from typing import TYPE_CHECKING

import motifs
import numpy as np
import torch
from common import LAND_LEVEL, d4, load, read_json
from scipy import ndimage

if TYPE_CHECKING:
    from pathlib import Path

# Raised whenever the shares change: cached shares of an older version are not reused.
VERSION = 3
WINDOWS = 600
BATCH = 2048


@cache
def _model(device: str) -> tuple[motifs.Encoder, dict[int, torch.Tensor], dict[str, int]]:
    encoder = motifs.Encoder().to(device)
    encoder.load_state_dict(torch.load(motifs.MODEL / "encoder.pt", map_location=device))
    encoder.eval()
    centres = {
        size: torch.from_numpy(np.load(motifs.MODEL / f"owners{size}.npy")).to(device).float()
        for size in motifs.SCALES
    }
    picked_json = read_json(motifs.MOTIFS / "picked.json")
    picked = {key: value["model_row"] for key, value in picked_json.items()}
    return encoder, centres, picked


def names() -> list[str]:
    return [f"motif_{size}_{row}" for size, rows in motifs.PICKS.items() for row in rows]


def _windows(grey: np.ndarray, size: int) -> list[np.ndarray]:
    """``WINDOWS`` windows of the mask: ``WINDOWS // 8`` from each of its eight turns."""
    found = []
    picture = motifs.land_picture(grey)
    for turn in range(8):
        turned = np.ascontiguousarray(d4(picture, turn))
        land = turned >= LAND_LEVEL
        coast = np.argwhere(land ^ ndimage.binary_erosion(land))
        if not len(coast):
            continue
        seed = int.from_bytes(hashlib.sha256(turned.tobytes()).digest()[:8], "little")
        rng = np.random.default_rng([seed, size])
        count = WINDOWS // 8
        chosen = coast[rng.choice(len(coast), count, replace=len(coast) < count)]
        found += [motifs._view(turned, c, size, rng, jitter=False) for c in chosen]  # noqa: SLF001
    return found


@torch.no_grad()
def shares(paths: list[Path], device: str) -> list[dict[str, float]]:
    """``motif_<size>_<row>`` of every mask at ``paths``."""
    encoder, centres, picked = _model(device)
    result: list[dict[str, float]] = [{} for _ in paths]
    for size in motifs.SCALES:
        windows, owner = [], []
        for n, path in enumerate(paths):
            found = _windows(load(path), size)
            windows += found
            owner += [n] * len(found)
        groups = []
        for start in range(0, len(windows), BATCH):
            batch = motifs._tensor(windows[start : start + BATCH], device)  # noqa: SLF001
            embedded = torch.nn.functional.normalize(encoder.features(batch))
            groups.append(torch.cdist(embedded, centres[size]).argmin(dim=1).cpu().numpy() + 1)
        group = np.concatenate(groups) if groups else np.zeros(0, dtype=int)
        owner_array = np.array(owner, dtype=int)
        counts = np.bincount(owner_array, minlength=len(paths)).astype(np.float64)
        for row in motifs.PICKS[size]:
            inside = np.bincount(
                owner_array, weights=group == picked[f"{size}/{row}"], minlength=len(paths)
            )
            share = inside / np.maximum(counts, 1)
            for n in range(len(paths)):
                result[n][f"motif_{size}_{row}"] = float(share[n])
    return result
