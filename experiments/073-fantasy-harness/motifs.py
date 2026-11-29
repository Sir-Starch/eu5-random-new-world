"""Motif discovery: sheets of the forms the owner's masks repeat, for the owner to name.

    nice -n 10 local_data/fantasy-env/bin/python experiments/073-fantasy-harness/motifs.py

A small network learns, without labels, which windows of the masks look alike (contrastive
learning: two random views of one window, turned, mirrored, shifted and scaled a little, must
land near each other and away from other windows). Windows of 64, 128 and 256 native px, each
reduced to ``INPUT`` px, are embedded; k-means makes ``CLUSTERS`` groups per window size, and each
group's sheet row shows the windows nearest its centre, from different masks. A group the owner
calls a pattern becomes a row of the register (``register.py``) with a detector of its own.

Writes ``local_data/fantasy-harness/motifs/scale<size>.png`` and ``motifs.json``.
"""

from __future__ import annotations

import sys

import numpy as np
import torch
import torch.nn.functional as F
from common import OUT, load, manifest, mask_path, write_json
from PIL import Image, ImageDraw
from scipy import ndimage
from sklearn.cluster import KMeans
from torch import nn

SEED = 7317
SCALES = (64, 128, 256)
INPUT = 64
STEPS = 3000
BATCH = 256
TEMPERATURE = 0.2
PER_MASK = 30
CLUSTERS = 20
SHOWN = 8
TILE = 96


class Encoder(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        layers: list[nn.Module] = []
        channels = 1
        for width in (32, 64, 128, 256):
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
        self.project = nn.Sequential(
            nn.Linear(256, 256), nn.ReLU(inplace=True), nn.Linear(256, 128)
        )

    def features(self, x: torch.Tensor) -> torch.Tensor:
        return self.body(x).mean(dim=(2, 3))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return F.normalize(self.project(self.features(x)), dim=1)


def _coast(grey: np.ndarray) -> np.ndarray:
    land = grey >= 128
    return np.argwhere(land ^ ndimage.binary_erosion(land))


def _view(
    grey: np.ndarray, centre: np.ndarray, size: int, rng: np.random.Generator, *, jitter: bool
) -> np.ndarray:
    if jitter:
        size = int(size * rng.uniform(0.85, 1.15))
        centre = centre + rng.integers(-size // 8, size // 8 + 1, size=2)
    side = grey.shape[0]
    size = min(size, side)
    r0 = int(np.clip(centre[0] - size // 2, 0, side - size))
    c0 = int(np.clip(centre[1] - size // 2, 0, side - size))
    window = Image.fromarray(grey[r0 : r0 + size, c0 : c0 + size])
    array = np.asarray(window.resize((INPUT, INPUT), Image.Resampling.BOX))
    if jitter:
        index = int(rng.integers(8))
        array = np.rot90(array, index % 4)
        array = np.fliplr(array) if index >= 4 else array
    return np.ascontiguousarray(array)


def _tensor(arrays: list[np.ndarray], device: str) -> torch.Tensor:
    return torch.from_numpy(np.stack(arrays)).to(device).float().div_(255).sub_(0.5)[:, None]


def _train(greys: list[np.ndarray], coasts: list[np.ndarray], device: str) -> Encoder:
    torch.manual_seed(SEED)
    rng = np.random.default_rng(SEED)
    encoder = Encoder().to(device)
    optimiser = torch.optim.AdamW(encoder.parameters(), lr=1e-3, weight_decay=1e-4)
    schedule = torch.optim.lr_scheduler.CosineAnnealingLR(optimiser, STEPS)
    for step in range(STEPS):
        first, second = [], []
        for _ in range(BATCH):
            i = int(rng.integers(len(greys)))
            centre = coasts[i][rng.integers(len(coasts[i]))]
            size = int(rng.choice(SCALES))
            first.append(_view(greys[i], centre, size, rng, jitter=True))
            second.append(_view(greys[i], centre, size, rng, jitter=True))
        z = encoder(_tensor(first + second, device))
        similarity = z @ z.T / TEMPERATURE
        similarity.fill_diagonal_(-1e9)
        targets = torch.arange(2 * BATCH, device=device).roll(BATCH)
        loss = F.cross_entropy(similarity, targets)
        optimiser.zero_grad(set_to_none=True)
        loss.backward()
        optimiser.step()
        schedule.step()
        if step % 500 == 0:
            sys.stdout.write(f"step {step} loss {loss.item():.3f}\n")
            sys.stdout.flush()
    return encoder


@torch.no_grad()
def _embed(encoder: Encoder, windows: list[np.ndarray], device: str) -> np.ndarray:
    encoder.eval()
    found = [
        F.normalize(encoder.features(_tensor(windows[start : start + 512], device)))
        for start in range(0, len(windows), 512)
    ]
    return torch.cat(found).cpu().numpy()


def main() -> None:
    device = "cuda" if torch.cuda.is_available() else "cpu"
    ids = [entry["id"] for entry in manifest()["masks"]]
    greys = [load(mask_path(i)) for i in ids]
    coasts = [_coast(grey) for grey in greys]
    encoder = _train(greys, coasts, device)
    rng = np.random.default_rng(SEED + 1)
    target = OUT / "motifs"
    target.mkdir(parents=True, exist_ok=True)
    summary = {}
    for size in SCALES:
        windows, owners = [], []
        for n, (grey, coast) in enumerate(zip(greys, coasts, strict=True)):
            for centre in coast[rng.choice(len(coast), PER_MASK, replace=False)]:
                windows.append(_view(grey, centre, size, rng, jitter=False))
                owners.append(ids[n])
        embedded = _embed(encoder, windows, device)
        kmeans = KMeans(CLUSTERS, n_init=4, random_state=SEED).fit(embedded)
        distance = np.linalg.norm(embedded - kmeans.cluster_centers_[kmeans.labels_], axis=1)
        order = np.argsort(-np.bincount(kmeans.labels_, minlength=CLUSTERS))
        sheet = Image.new("L", (SHOWN * TILE + 120, CLUSTERS * TILE), 40)
        draw = ImageDraw.Draw(sheet)
        groups = []
        for row, cluster in enumerate(order):
            members = np.nonzero(kmeans.labels_ == cluster)[0]
            members = members[np.argsort(distance[members])]
            shown, seen = [], set()
            for member in members:
                if owners[member] not in seen:
                    shown.append(member)
                    seen.add(owners[member])
                if len(shown) == SHOWN:
                    break
            for column, member in enumerate(shown):
                tile = Image.fromarray(windows[member]).resize((TILE - 4, TILE - 4))
                sheet.paste(tile, (120 + column * TILE + 2, row * TILE + 2))
            masks_with = len({owners[m] for m in members})
            label = f"{row + 1:2d}\n{len(members)} w\n{masks_with} m"
            draw.text((8, row * TILE + 20), label, fill=230)
            groups.append(
                {
                    "row": row + 1,
                    "windows": len(members),
                    "masks": masks_with,
                    "examples": [int(owners[m]) for m in shown],
                }
            )
        sheet.save(target / f"scale{size}.png")
        summary[str(size)] = groups
        sys.stdout.write(f"scale {size}: {CLUSTERS} groups -> {target / f'scale{size}.png'}\n")
    write_json(target / "motifs.json", summary)


if __name__ == "__main__":
    main()
