"""Novelty: is a set's mask a copy, whole or in part, of a mask its generator learned from?

* **Whole masks.** Each mask's best overlap (intersection over union of the land at ``WHOLE`` x
  ``WHOLE``, best of the eight turns and mirrors) with any training mask of its fold, as experiment
  072 measured between the owner's masks. Real unseen masks give the reference: a set fails when
  its median overlap lies above theirs or when more than ``COPY_SHARE`` of its masks overlap a
  training mask more than any real unseen mask does.
* **Patches.** ``QUERIES`` windows of ``PATCH`` px per mask, centred on coast pixels, described
  by their grey reduced ``REDUCE`` times; their nearest window in the training masks (every
  ``STRIDE`` px, best of the eight turns and mirrors), on the GPU. A set fails when more than
  ``COPY_SHARE`` of its windows lie nearer to a training window than the ``NEAR_PERCENTILE`` th
  percentile of real unseen windows does.
* **Variety.** Each mask's best overlap with another mask of the same set and fold: a set whose
  masks resemble each other more than real masks do is collapsing.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
import torch
from common import box, d4, land, load, mask_path, parallel, set_paths
from folds import load_folds
from scipy import ndimage

if TYPE_CHECKING:
    from pathlib import Path

WHOLE = 96
PATCH = 64
REDUCE = 8
STRIDE = 8
QUERIES = 24
COPY_SHARE = 0.02
NEAR_PERCENTILE = 1.0
SEED = 7311
BLOCK = 32


def _small(path: Path) -> np.ndarray:
    return box(land(load(path)).astype(np.uint8) * 255, WHOLE) >= 0.5


def _overlaps(test: np.ndarray, reference: np.ndarray, *, exclude_self: bool = False) -> np.ndarray:
    """Best IoU of every test mask with any reference mask over D4, both (n, side, side) bool."""
    device = "cuda" if torch.cuda.is_available() else "cpu"
    ref = torch.from_numpy(reference.reshape(len(reference), -1)).to(device, torch.float16)
    ref_area = ref.sum(dim=1)
    best = torch.zeros(len(test), device=device)
    for index in range(8):
        turned = np.stack([d4(mask, index) for mask in test]).reshape(len(test), -1)
        query = torch.from_numpy(np.ascontiguousarray(turned)).to(device, torch.float16)
        inter = (query @ ref.T).float()
        union = query.sum(dim=1, keepdim=True).float() + ref_area[None].float() - inter
        iou = inter / union.clamp(min=1)
        if exclude_self and index == 0:
            iou.fill_diagonal_(0)
        best = torch.maximum(best, iou.max(dim=1).values)
    return best.cpu().numpy()


def _windows(grey: np.ndarray, rng: np.random.Generator | None) -> np.ndarray:
    """Descriptors of windows: on a grid (``rng`` None) or at coast pixels (``QUERIES``)."""
    side = PATCH // REDUCE
    reduced = (
        grey.astype(np.float32)
        .reshape(grey.shape[0] // REDUCE, REDUCE, grey.shape[1] // REDUCE, REDUCE)
        .mean(axis=(1, 3))
        / 255
    )
    if rng is None:
        step = STRIDE // REDUCE
        top = range(0, reduced.shape[0] - side + 1, step)
        return np.stack([reduced[r : r + side, c : c + side] for r in top for c in top])
    mask = grey >= 128
    coast = mask ^ ndimage.binary_erosion(mask)
    rows, columns = np.nonzero(coast[:-PATCH, :-PATCH])
    picks = rng.choice(len(rows), size=QUERIES, replace=len(rows) < QUERIES)
    windows = []
    for r, c in zip(rows[picks] // REDUCE, columns[picks] // REDUCE, strict=True):
        r0 = int(np.clip(r - side // 2, 0, reduced.shape[0] - side))
        c0 = int(np.clip(c - side // 2, 0, reduced.shape[1] - side))
        windows.append(reduced[r0 : r0 + side, c0 : c0 + side])
    return np.stack(windows)


def _crop(grey: np.ndarray) -> np.ndarray:
    side = (grey.shape[0] // REDUCE) * REDUCE
    return grey[:side, :side]


def _grid(path: Path) -> np.ndarray:
    return _windows(_crop(load(path)), None).astype(np.float16)


def _queries(item: tuple[Path, int]) -> np.ndarray:
    path, seed = item
    return _windows(_crop(load(path)), np.random.default_rng(seed)).astype(np.float16)


def _nearest(queries: np.ndarray, index: torch.Tensor) -> np.ndarray:
    """Nearest L2 distance of each query (over D4) to the index's windows, per pixel."""
    device = index.device
    index_norm = (index.float() ** 2).sum(dim=1)
    best = torch.full((len(queries),), np.inf, device=device)
    for turn in range(8):
        turned = np.stack([d4(query, turn) for query in queries]).reshape(len(queries), -1)
        q = torch.from_numpy(np.ascontiguousarray(turned)).to(device, torch.float16)
        q_norm = (q.float() ** 2).sum(dim=1)
        for start in range(0, len(q), BLOCK):
            block = q[start : start + BLOCK]
            product = (block @ index.T).float().mul_(-2).add_(index_norm[None])
            nearest = (product.min(dim=1).values + q_norm[start : start + BLOCK]).clamp(min=0)
            del product
            best[start : start + BLOCK] = torch.minimum(best[start : start + BLOCK], nearest)
    return (best.sqrt() / (PATCH // REDUCE)).cpu().numpy()


def measure(sets: dict[str, list[list[Path]]]) -> dict:
    """Overlaps and patch distances of every set (per fold, lists of paths), the owner's
    unseen folds included as ``real``."""
    folds = load_folds()
    train_paths = [[mask_path(i) for i in fold] for fold in folds]
    every = {"real": train_paths, **sets}
    smalls = {
        name: [np.stack(parallel(_small, fold_paths, chunksize=4)) for fold_paths in fold_lists]
        for name, fold_lists in every.items()
    }
    grids = [np.concatenate(parallel(_grid, fold_paths, chunksize=4)) for fold_paths in train_paths]
    result: dict[str, dict] = {}
    device = "cuda" if torch.cuda.is_available() else "cpu"
    for name, fold_lists in every.items():
        whole, variety, patch = [], [], []
        for k in range(len(folds)):
            train_small = np.concatenate([smalls["real"][j] for j in range(len(folds)) if j != k])
            whole.append(_overlaps(smalls[name][k], train_small))
            variety.append(_overlaps(smalls[name][k], smalls[name][k], exclude_self=True))
            items = [(path, SEED + 1000 * k + n) for n, path in enumerate(fold_lists[k])]
            queries = np.concatenate(parallel(_queries, items, chunksize=4))
            index = torch.from_numpy(
                np.concatenate([grids[j] for j in range(len(folds)) if j != k]).reshape(
                    -1, (PATCH // REDUCE) ** 2
                )
            ).to(device, torch.float16)
            patch.append(_nearest(queries, index))
            del index
        result[name] = {
            "whole": np.concatenate(whole),
            "variety": np.concatenate(variety),
            "patch": np.concatenate(patch),
        }
    return result


def judge(found: dict) -> dict:
    real = found["real"]
    copy_level = float(real["whole"].max())
    near = float(np.percentile(real["patch"], NEAR_PERCENTILE))
    verdicts = {}
    for name, values in found.items():
        whole_median = float(np.median(values["whole"]))
        copies = float((values["whole"] > copy_level).mean())
        near_share = float((values["patch"] < near).mean())
        variety = float(np.median(values["variety"]))
        verdicts[name] = {
            "whole_median": whole_median,
            "whole_over_real_max": copies,
            "patch_near_share": near_share,
            "patch_median": float(np.median(values["patch"])),
            "variety_median": variety,
            "pass": bool(
                whole_median <= float(np.percentile(real["whole"], 75))
                and copies <= COPY_SHARE
                and near_share <= COPY_SHARE
                and variety <= float(np.percentile(real["variety"], 75))
            ),
        }
    verdicts["reference"] = {
        "real_whole_median": float(np.median(real["whole"])),
        "real_whole_max": copy_level,
        "real_patch_near": near,
        "real_variety_median": float(np.median(real["variety"])),
    }
    return verdicts


def set_lists(directory: Path) -> list[list[Path]]:
    return [set_paths(directory / f"fold{k}") for k in range(len(load_folds()))]
