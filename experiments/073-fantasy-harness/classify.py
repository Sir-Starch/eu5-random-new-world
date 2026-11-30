"""Classifier two-sample tests: can a network tell a set's masks from the owner's unseen ones?

For every fold *k*, the set's masks of fold *k* (label 1) and the owner's masks of fold *k*
(label 0, prompts the set's generator never saw) are split in two halves (the owner's by prompt
family, the set's *n*-th mask with the owner's *n*-th, so a set made from the owner's own masks is
never scored by a network trained on their sources); a network trains on one half and scores the
other, then the halves swap. Every mask is
scored once, so the pooled accuracy over the five folds rests on twice the dataset's count. A set is
as indistinguishable as real masks are when its accuracy lies within the band of the ``copy``
baseline: training masks of other prompts against the unseen ones, the floor of the test.

Tests (``TESTS``): the whole mask reduced to 256 px; the whole mask at its native 1254 px; and
windows of 64, 128 and 256 native px centred on the coast, ``TEST_CROPS`` per mask, their scores
averaged into the mask's. Networks are small residual-free convolution stacks with global
pooling, trained ``EPOCHS`` epochs with random turns and mirrors (D4). They are only as strong as
they are trained: a stronger classifier can always be added as another test.

The networks see the **land** (level 128 or more, as white on black), not the grey picture: the
owner's pictures carry a few levels of noise from their source inside land and sea and a ringing
near the coast, which a network would learn to spot in place of the shape. The grey edge is judged
by the register's edge row. ``VERSION`` is part of the cache key of ``classify.json``.
"""

from __future__ import annotations

import math
import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np
import torch
from common import OUT, box, fingerprint, land, load, manifest, mask_path, set_paths, write_json
from folds import load_folds
from scipy import ndimage
from torch import nn

if TYPE_CHECKING:
    from pathlib import Path

VERSION = 3
SEED = 7313
EPOCHS = 30
BATCH = 16
LEARNING_RATE = 1e-3
TRAIN_CROPS = 16
TEST_CROPS = 32
COAST_SAMPLES = 4000


@dataclass(frozen=True)
class Test:
    name: str
    kind: str  # "whole" or "patch"
    size: int


TESTS = (
    Test("whole256", "whole", 256),
    Test("whole1254", "whole", 1248),
    Test("patch64", "patch", 64),
    Test("patch128", "patch", 128),
    Test("patch256", "patch", 256),
)


class Net(nn.Module):
    def __init__(self, size: int) -> None:
        super().__init__()
        stages = max(3, min(7, int(math.log2(size)) - 3))
        widths = [16, 32, 64, 128, 128, 192, 256][:stages]
        layers: list[nn.Module] = []
        channels = 1
        for width in widths:
            layers += [
                nn.Conv2d(channels, width, 3, stride=2, padding=1, bias=False),
                nn.BatchNorm2d(width),
                nn.ReLU(inplace=True),
                nn.Conv2d(width, width, 3, padding=1, bias=False),
                nn.BatchNorm2d(width),
                nn.ReLU(inplace=True),
            ]
            channels = width
        self.body = nn.Sequential(*layers)
        self.head = nn.Linear(channels, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.head(self.body(x).mean(dim=(2, 3))).squeeze(1)


@dataclass
class Item:
    grey: np.ndarray  # uint8, native or reduced
    coast: np.ndarray  # (m, 2) coast pixels for crops (native only)
    label: int
    group: int  # prompt family, or -1


def _item(path: Path, label: int, group: int, test: Test, rng: np.random.Generator) -> Item:
    grey = np.where(land(load(path)), 255, 0).astype(np.uint8)
    if test.kind == "whole":
        if test.size == grey.shape[0] - 6:
            grey = grey[3:-3, 3:-3]
        else:
            grey = (box(grey, test.size) * 255).astype(np.uint8)
        return Item(np.ascontiguousarray(grey), np.zeros((0, 2), int), label, group)
    inside = grey > 0
    coast = np.argwhere(inside ^ ndimage.binary_erosion(inside))
    if len(coast) > COAST_SAMPLES:
        coast = coast[rng.choice(len(coast), COAST_SAMPLES, replace=False)]
    return Item(grey, coast, label, group)


def _crop(item: Item, size: int, rng: np.random.Generator) -> np.ndarray:
    height = item.grey.shape[0]
    if len(item.coast):
        r, c = item.coast[rng.integers(len(item.coast))]
    else:
        r, c = rng.integers(height, size=2)
    r0 = int(np.clip(r - size // 2, 0, height - size))
    c0 = int(np.clip(c - size // 2, 0, height - size))
    return item.grey[r0 : r0 + size, c0 : c0 + size]


def _batch(arrays: list[np.ndarray], rng: np.random.Generator, device: str) -> torch.Tensor:
    turned = []
    for array in arrays:
        index = int(rng.integers(8))
        rotated = np.rot90(array, index % 4)
        turned.append(np.ascontiguousarray(np.fliplr(rotated) if index >= 4 else rotated))
    tensor = torch.from_numpy(np.stack(turned)).to(device).float().div_(255).sub_(0.5)
    return tensor[:, None]


def _train(test: Test, train: list[Item], seed: int, device: str) -> Net:
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    net = Net(test.size).to(device).to(memory_format=torch.channels_last)
    per_epoch = len(train) * (TRAIN_CROPS if test.kind == "patch" else 1)
    steps = EPOCHS * max(1, per_epoch // BATCH)
    optimiser = torch.optim.AdamW(net.parameters(), lr=LEARNING_RATE, weight_decay=1e-4)
    schedule = torch.optim.lr_scheduler.OneCycleLR(optimiser, LEARNING_RATE, total_steps=steps)
    loss_function = nn.BCEWithLogitsLoss()
    batch = BATCH if test.size <= 256 else 4
    net.train()
    for _ in range(steps):
        chosen = rng.integers(len(train), size=batch)
        if test.kind == "whole":
            arrays = [train[i].grey for i in chosen]
        else:
            arrays = [_crop(train[i], test.size, rng) for i in chosen]
        x = _batch(arrays, rng, device).contiguous(memory_format=torch.channels_last)
        y = torch.tensor([train[i].label for i in chosen], device=device, dtype=torch.float32)
        with torch.autocast(device_type="cuda", dtype=torch.bfloat16, enabled=device == "cuda"):
            loss = loss_function(net(x).float(), y)
        optimiser.zero_grad(set_to_none=True)
        loss.backward()
        optimiser.step()
        schedule.step()
    return net


@torch.no_grad()
def _score(net: Net, test: Test, items: list[Item], seed: int, device: str) -> np.ndarray:
    rng = np.random.default_rng(seed)
    net.eval()
    scores = []
    for item in items:
        if test.kind == "whole":
            arrays = [np.ascontiguousarray(np.rot90(item.grey, k)) for k in range(4)]
        else:
            arrays = [_crop(item, test.size, rng) for _ in range(TEST_CROPS)]
        x = _batch(arrays, rng, device).contiguous(memory_format=torch.channels_last)
        with torch.autocast(device_type="cuda", dtype=torch.bfloat16, enabled=device == "cuda"):
            scores.append(float(net(x).float().mean()))
    return np.array(scores)


def _halves(groups: list[int], rng: np.random.Generator) -> np.ndarray:
    """0/1 per item: whole families to one half."""
    groups_array = np.array(groups)
    families = list(dict.fromkeys(groups))
    rng.shuffle(families)
    half, counts = {}, [0, 0]
    for family in families:
        side = int(np.argmin(counts))
        half[family] = side
        counts[side] += int((groups_array == family).sum())
    return np.array([half[group] for group in groups])


def _auc(scores: np.ndarray, labels: np.ndarray) -> float:
    order = np.argsort(scores)
    ranks = np.empty(len(scores))
    ranks[order] = np.arange(1, len(scores) + 1)
    positives = labels == 1
    count = positives.sum()
    return float((ranks[positives].sum() - count * (count + 1) / 2) / (count * (~positives).sum()))


def run(test: Test, set_dir: Path, device: str, real_dir: Path | None = None) -> dict:
    """Accuracy of networks telling the set's masks from the owner's unseen ones, per fold and
    half; the owner's masks from ``real_dir/NNNN.png`` (reduced to a coarse level) if given."""
    folds = load_folds()
    family = {entry["id"]: entry["family"] for entry in manifest()["masks"]}
    rng = np.random.default_rng(SEED)
    all_scores, all_labels = [], []
    for k, fold in enumerate(folds):
        paths = [mask_path(i) if real_dir is None else real_dir / f"{i:04d}.png" for i in fold]
        real = [_item(path, 0, family[i], test, rng) for path, i in zip(paths, fold, strict=True)]
        fake_paths = set_paths(set_dir / f"fold{k}")[: len(fold)]
        fake = [_item(path, 1, -1, test, rng) for path in fake_paths]
        real_half = _halves([item.group for item in real], rng)
        # the set's n-th mask goes to the half of the owner's n-th: a set made from the owner's
        # own masks (detail, edge) is then never judged by a network trained on their sources
        fake_half = real_half[: len(fake)]
        for half in (0, 1):
            train = [it for it, h in zip(real, real_half, strict=True) if h != half]
            train += [it for it, h in zip(fake, fake_half, strict=True) if h != half]
            held = [it for it, h in zip(real, real_half, strict=True) if h == half]
            held += [it for it, h in zip(fake, fake_half, strict=True) if h == half]
            seed = SEED + 10 * k + half
            net = _train(test, train, seed, device)
            all_scores.append(_score(net, test, held, seed, device))
            all_labels.append(np.array([item.label for item in held]))
            del net
            torch.cuda.empty_cache()
    scores = np.concatenate(all_scores)
    labels = np.concatenate(all_labels)
    accuracy = float(((scores > 0) == (labels == 1)).mean())
    margin = 1.96 * math.sqrt(0.25 / len(labels))  # the binomial's widest interval
    return {
        "accuracy": accuracy,
        "interval": [accuracy - margin, accuracy + margin],
        "auc": _auc(scores, labels),
        "masks": len(labels),
    }


def cache_key(name: str) -> str:
    """The key of a set's results in ``classify.json``: its files and this module's version."""
    return f"{fingerprint(OUT / 'sets' / name)}-v{VERSION}"


def main() -> None:
    names = sys.argv[1:] or ["copy", "noise", "detail", "detail2", "edge"]
    device = "cuda" if torch.cuda.is_available() else "cpu"
    path = OUT / "classify.json"
    results = {}
    if path.exists():
        import json

        results = json.loads(path.read_text(encoding="utf-8"))
    for name in names:
        key = cache_key(name)
        if results.get(name, {}).get("fingerprint") != key:
            results[name] = {"fingerprint": key}
        for test in TESTS:
            found = run(test, OUT / "sets" / name, device)
            results[name][test.name] = found
            write_json(path, results)
            sys.stdout.write(
                f"{name:8s} {test.name:10s} accuracy {found['accuracy']:.3f} "
                f"[{found['interval'][0]:.3f}, {found['interval'][1]:.3f}] auc {found['auc']:.3f}\n"
            )
            sys.stdout.flush()


if __name__ == "__main__":
    main()
