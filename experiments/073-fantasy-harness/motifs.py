"""Motif discovery: sheets of the forms the owner's masks repeat, for the owner to name; and the
model that measures how often a mask holds the forms the owner picked.

    M="nice -n 10 local_data/fantasy-env/bin/python experiments/073-fantasy-harness/motifs.py"
    $M sheets       # new sheets and their grey model in motifs/model-grey/ (replaces it)
    $M grey-model   # a new grey model, without sheets (replaces motifs/model-grey/)
    $M picks        # the owner's picked rows (PICKS) found in the grey model: motifs/picked.json
    $M model        # the measuring model on the land, with the owner's groups: motifs/model/

A small network learns, without labels, which windows of the masks look alike (contrastive
learning: two random views of one window, turned, mirrored, shifted and scaled a little, must
land near each other and away from other windows). Windows of 64, 128 and 256 native px, each
reduced to ``INPUT`` px, are embedded; k-means makes ``CLUSTERS`` groups per window size, and each
group's sheet row shows the windows nearest its centre, from different masks.

**The owner's picks.** The owner picked the rows in ``PICKS`` on the sheets of 2026-11-30 (rows of
those sheets). Training on the GPU is not bit-for-bit repeatable, so a model trained again numbers
and bounds its groups a little differently; ``picks`` finds every picked row in the grey model by
the very windows the sheet shows (their centres do not depend on the network) and records how many
of them fall in one group. The grey model kept in ``model-grey/`` was trained again by the same
procedure after the sheets were drawn; it put 7 or 8 of the 8 shown windows of every picked row in
one group, so its groups are the owner's. Training it again renumbers the groups: ``picks`` and
``model`` must then be run again, and their counts checked.

**Measuring on the land.** The sheets' network saw the grey pictures and is sensitive to the grey:
given the same windows as land (level 128 or more), it put only 20 to 44 % of them in their own
groups. Land pictures lie outside what it was trained on, so this does not show that its groups are
made of grey rather than form (the sheets look coherent in form), but as a statistic it would
answer to the grey of a generator's masks as well as their forms (the grey edge is the register's
edge row). ``model`` therefore trains the same network on the land and
takes, for every group of the grey model, the mean of its windows' land embeddings as the group's
centre: a land window goes to the nearest. This keeps the owner's groups as the owner saw them;
how well the land alone finds them (recall and precision over all windows) is in
``model/transfer.json``. A land model's own groups found the picks less well. ``occupancy.py``
measures with this model.

Writes into ``local_data/fantasy-harness/motifs/``: ``scale<size>.png``, ``motifs.json``,
``shown.json`` (the windows each sheet row shows), ``model-grey/``, ``picked.json`` and ``model/``.
"""

from __future__ import annotations

import sys
from collections import Counter

import numpy as np
import torch
import torch.nn.functional as F
from common import LAND_LEVEL, OUT, load, manifest, mask_path, read_json, write_json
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
MOTIFS = OUT / "motifs"
GREY_MODEL = MOTIFS / "model-grey"
MODEL = MOTIFS / "model"
# The rows the owner picked on the sheets of 2026-11-30, per window size: the rarer forms to keep
# (all rows matter to the owner; many are alike). Marked most important: 256/20, 128/20 (fjord
# trees), 256/19 (winding cracks) and 64/17 (fjord twigs).
PICKS = {64: (5, 17, 18), 128: (10, 15, 18, 20), 256: (4, 7, 8, 14, 15, 17, 18, 19, 20)}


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


def _windows(
    greys: list[np.ndarray], coasts: list[np.ndarray], ids: list[int]
) -> dict[int, tuple[list[np.ndarray], list[int], list[list[int]]]]:
    """Per window size: ``PER_MASK`` windows of every mask, their masks and centres. The centres
    come from their own generator, so they are the same whatever the network learnt."""
    rng = np.random.default_rng(SEED + 1)
    found = {}
    for size in SCALES:
        windows, owners, centres = [], [], []
        for n, (grey, coast) in enumerate(zip(greys, coasts, strict=True)):
            for centre in coast[rng.choice(len(coast), PER_MASK, replace=False)]:
                windows.append(_view(grey, centre, size, rng, jitter=False))
                owners.append(ids[n])
                centres.append([int(centre[0]), int(centre[1])])
        found[size] = (windows, owners, centres)
    return found


def _sheet(
    size: int,
    windows: list[np.ndarray],
    owners: list[int],
    labels: np.ndarray,
    distance: np.ndarray,
) -> list[dict]:
    sheet = Image.new("L", (SHOWN * TILE + 120, CLUSTERS * TILE), 40)
    draw = ImageDraw.Draw(sheet)
    groups = []
    for row in range(CLUSTERS):
        members = np.nonzero(labels == row)[0]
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
        draw.text((8, row * TILE + 20), f"{row + 1:2d}\n{len(members)} w\n{masks_with} m", fill=230)
        groups.append(
            {
                "row": row + 1,
                "windows": len(members),
                "masks": masks_with,
                "examples": [int(owners[m]) for m in shown],
            }
        )
    sheet.save(MOTIFS / f"scale{size}.png")
    return groups


def train(*, land: bool, sheets: bool) -> None:
    """Train the encoder (on the land, or the grey pictures), group every size's windows and keep
    the model in ``MODEL`` or ``GREY_MODEL``; with ``sheets`` also draw the sheets for the owner
    (which renumbers the groups the owner's picks refer to)."""
    device = "cuda" if torch.cuda.is_available() else "cpu"
    target = MODEL if land else GREY_MODEL
    ids = [entry["id"] for entry in manifest()["masks"]]
    greys = [load(mask_path(i)) for i in ids]
    if land:
        greys = [land_picture(grey) for grey in greys]
    coasts = [_coast(grey) for grey in greys]
    encoder = _train(greys, coasts, device)
    target.mkdir(parents=True, exist_ok=True)
    torch.save(encoder.state_dict(), target / "encoder.pt")
    members, summary = {}, {}
    for size, (windows, owners, centres) in _windows(greys, coasts, ids).items():
        embedded = _embed(encoder, windows, device)
        np.save(target / f"embedded{size}.npy", embedded)
        kmeans = KMeans(CLUSTERS, n_init=4, random_state=SEED).fit(embedded)
        # rows by size, largest group first, as on the sheets
        order = np.argsort(-np.bincount(kmeans.labels_, minlength=CLUSTERS))
        row_of = np.empty(CLUSTERS, dtype=int)
        row_of[order] = np.arange(CLUSTERS)
        labels = row_of[kmeans.labels_]
        np.save(target / f"centres{size}.npy", kmeans.cluster_centers_[order])
        members[str(size)] = {"owners": owners, "centres": centres, "rows": (labels + 1).tolist()}
        if sheets:
            distance = np.linalg.norm(embedded - kmeans.cluster_centers_[kmeans.labels_], axis=1)
            summary[str(size)] = _sheet(size, windows, owners, labels, distance)
            sys.stdout.write(f"scale {size}: {CLUSTERS} groups -> {MOTIFS / f'scale{size}.png'}\n")
    write_json(target / "members.json", members)
    if sheets:
        write_json(MOTIFS / "motifs.json", summary)
    if land:
        transfer()


def transfer() -> None:
    """The grey model's groups as centres in the land model's embedding (``MODEL/owners{size}.npy``,
    rows of the grey model), and how well nearest-centre assignment of the land windows finds each
    picked group: ``MODEL/transfer.json``."""
    grey = read_json(GREY_MODEL / "members.json")
    picked = read_json(MOTIFS / "picked.json")
    report = {}
    for size in SCALES:
        embedded = np.load(MODEL / f"embedded{size}.npy")
        rows = np.array(grey[str(size)]["rows"])
        centres = np.stack([embedded[rows == row].mean(axis=0) for row in range(1, CLUSTERS + 1)])
        np.save(MODEL / f"owners{size}.npy", centres)
        squared = (embedded**2).sum(1)[:, None] - 2 * embedded @ centres.T + (centres**2).sum(1)
        found = squared.argmin(axis=1) + 1
        for row in PICKS[size]:
            group = picked[f"{size}/{row}"]["model_row"]
            truth, chosen = rows == group, found == group
            report[f"{size}/{row}"] = {
                "recall": float(chosen[truth].mean()),
                "precision": float(truth[chosen].mean()),
            }
            sys.stdout.write(f"{size}/{row}: {report[f'{size}/{row}']}\n")
    write_json(MODEL / "transfer.json", report)


def land_picture(grey: np.ndarray) -> np.ndarray:
    """The land as a picture: 255 where the level is 128 or more, else 0."""
    return np.where(grey >= LAND_LEVEL, 255, 0).astype(np.uint8)


def shown() -> dict[str, list[dict]]:
    """The windows each row of the sheets shows: for every example mask of a row, the one of its
    windows whose tile is the sheet's (all match exactly: the centres are reproducible). Tiles are
    matched against the grey pictures (the sheets of 2026-11-30) and against the land."""
    ids = [entry["id"] for entry in manifest()["masks"]]
    greys = {i: load(mask_path(i)) for i in ids}
    coasts = [_coast(greys[i]) for i in ids]
    rng = np.random.default_rng(SEED + 1)
    candidates = {}
    for size in SCALES:
        for n, coast in enumerate(coasts):
            candidates[size, ids[n]] = coast[rng.choice(len(coast), PER_MASK, replace=False)]
    summary = read_json(MOTIFS / "motifs.json")
    found = {}
    for size in SCALES:
        sheet = np.asarray(Image.open(MOTIFS / f"scale{size}.png"), dtype=np.float32)
        for group in summary[str(size)]:
            top = (group["row"] - 1) * TILE + 2
            row = []
            for column, mask_id in enumerate(group["examples"]):
                left = 120 + column * TILE + 2
                tile = sheet[top : top + TILE - 4, left : left + TILE - 4]
                best = (np.inf, None)
                for centre in candidates[size, mask_id]:
                    for picture in (greys[mask_id], land_picture(greys[mask_id])):
                        window = _view(picture, centre, size, rng, jitter=False)
                        drawn = np.asarray(Image.fromarray(window).resize((TILE - 4,) * 2))
                        error = float(np.abs(drawn.astype(np.float32) - tile).mean())
                        best = min(
                            best, (error, [int(centre[0]), int(centre[1])]), key=lambda b: b[0]
                        )
                row.append({"mask": mask_id, "centre": best[1], "error": best[0]})
            found[f"{size}/{group['row']}"] = row
    write_json(MOTIFS / "shown.json", found)
    return found


def picks() -> None:
    """Find the owner's picked rows (``PICKS``, rows of the sheets) in the grey model by their shown
    windows; ``picked.json`` holds, per pick, the model's row and how many shown windows agree."""
    windows = shown()
    members = read_json(GREY_MODEL / "members.json")
    result = {}
    for size, rows in PICKS.items():
        model = members[str(size)]
        rows_of = zip(model["owners"], model["centres"], model["rows"], strict=True)
        where = {(owner, *centre): row for owner, centre, row in rows_of}
        for row in rows:
            found = [where[(w["mask"], *w["centre"])] for w in windows[f"{size}/{row}"]]
            model_row, agree = Counter(found).most_common(1)[0]
            result[f"{size}/{row}"] = {"model_row": model_row, "agree": agree, "shown": len(found)}
            sys.stdout.write(f"{size}/{row}: model row {model_row}, {agree} of {len(found)}\n")
    write_json(MOTIFS / "picked.json", result)


def main() -> None:
    command = sys.argv[1] if len(sys.argv) > 1 else "sheets"
    if command == "picks":
        picks()
    elif command == "model":
        train(land=True, sheets=False)
    else:
        train(land=False, sheets=command == "sheets")


if __name__ == "__main__":
    main()
