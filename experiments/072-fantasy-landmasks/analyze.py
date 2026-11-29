"""Measure the fantasy land-mask dataset: the numbers the plan (docs/fantasy-land-plan.md) rests on.

    uv run --with scipy python experiments/072-fantasy-landmasks/analyze.py

(SciPy is an analysis tool here, not a dependency of the generator.) Reads
``local_data/fantasy-masks`` and writes ``stats.json`` beside the masks; the summary goes to stdout.
Everything is measured on the land at level 128 of the grey picture.

Per picture: land share; pieces (4-connected) and how many reach 24 pixels (the land editor's
``SPECK``); the largest piece's share of the land; enclosed seas; the box of the land, its margin
to the frame and its centre; the coast's length against the root of the land's area (a disc is
3.5); the coast's box-counting dimension; the widths of land and of strait (twice the distance to
the other kind, at the 10th, 50th and 90th percentile of its pixels); the share of land and of sea
that a 3 x 3 opening or closing removes (features of two pixels or less); and the width of the
grey ramp at the coast (between levels 64 and 192, per coast pixel).

The indentation at radius r is the share of the land closed by a disc of r pixels that is sea: the
bays, gulfs and channels narrower than 2r. Its rise with r is the spectrum of the coast's cuts, from
capes to gulfs through a whole continent, which the generator has to reproduce.

Across pictures: for each picture the best overlap (intersection over union at 96 x 96, over the
eight turns and mirrors) with any other, and with any other of another prompt family. That is the
distance a generated land must keep from the pictures it learned from, and the baseline of the
novelty measure.
"""

from __future__ import annotations

import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "local_data" / "fantasy-masks"
MANIFEST = HERE / "manifest.json"
LAND_LEVEL = 128
SPECK = 24
BIG_PIECE = 500
RAMP_LOW, RAMP_HIGH = 64, 192
BOX_SCALES = (2, 4, 8, 16, 32, 64)
SMALL = 96
PERCENTILES = (10, 50, 90)
# Radii of the discs that close the land: bays and gulfs narrower than twice the radius fill up.
CLOSING_RADII = (8, 16, 32, 64, 128)
BIG_GULF = 3000


def _box_dimension(coast: np.ndarray) -> float:
    counts = []
    for size in BOX_SCALES:
        rows, columns = (coast.shape[0] // size) * size, (coast.shape[1] // size) * size
        blocks = coast[:rows, :columns].reshape(rows // size, size, columns // size, size)
        counts.append(blocks.any(axis=(1, 3)).sum())
    slope = np.polyfit(np.log(1 / np.array(BOX_SCALES, dtype=float)), np.log(counts), 1)[0]
    return float(slope)


def _closed(land: np.ndarray, radius: int) -> np.ndarray:
    """The land closed by a disc of ``radius`` (dilated, then eroded, by distance transforms)."""
    dilated = ndimage.distance_transform_edt(~land) <= radius
    return ndimage.distance_transform_edt(dilated) > radius


def measure(path: Path) -> dict[str, float]:
    with Image.open(path) as picture:
        grey = np.asarray(picture).astype(np.float32)
    land = grey >= LAND_LEVEL
    area = int(land.sum())
    coast = land & ~ndimage.binary_erosion(land)
    pieces, count = ndimage.label(land)
    sizes = np.bincount(pieces.ravel())[1:]
    seas, sea_count = ndimage.label(~land)
    sea_sizes = np.bincount(seas.ravel())[1:]
    outside = set(np.unique(np.r_[seas[0], seas[-1], seas[:, 0], seas[:, -1]])) - {0}
    enclosed = np.array([i not in outside for i in range(1, sea_count + 1)], dtype=bool)
    rows, columns = np.nonzero(land)
    height, width = land.shape
    land_width = 2 * ndimage.distance_transform_edt(land)[land]
    sea_width = 2 * ndimage.distance_transform_edt(~land)[~land]
    three = np.ones((3, 3), dtype=bool)
    ramp = ((grey > RAMP_LOW) & (grey < RAMP_HIGH)).sum() / coast.sum()
    result = {
        "land": area / land.size,
        "pieces": float(count),
        "pieces_ge_speck": float((sizes >= SPECK).sum()),
        "pieces_ge_500": float((sizes >= BIG_PIECE).sum()),
        "largest_share": float(sizes.max() / area),
        "enclosed_seas": float(enclosed.sum()),
        "enclosed_seas_ge_500": float((sea_sizes[enclosed] >= BIG_PIECE).sum()),
        "box_share": float((np.ptp(rows) + 1) * (np.ptp(columns) + 1) / land.size),
        "margin": float(
            min(rows.min(), columns.min(), height - 1 - rows.max(), width - 1 - columns.max())
        ),
        "centre_down": float(rows.mean() / height),
        "centre_across": float(columns.mean() / width),
        "coast_over_root_area": float(coast.sum() / np.sqrt(area)),
        "coast_box_dimension": _box_dimension(coast),
        "thin_land": float(1 - ndimage.binary_opening(land, three).sum() / area),
        "thin_sea": float((ndimage.binary_closing(land, three) & ~land).sum() / (~land).sum()),
        "grey_ramp": float(ramp),
    }
    for radius in CLOSING_RADII:
        bays = _closed(land, radius) & ~land
        result[f"indent_r{radius}"] = float(bays.sum() / (land | bays).sum())
        if radius == CLOSING_RADII[-2]:
            gulfs = np.bincount(ndimage.label(bays)[0].ravel())[1:]
            result["gulfs_r64_big"] = float((gulfs >= BIG_GULF).sum())
    for name, widths in (("land_width", land_width), ("sea_width", sea_width)):
        for percentile, value in zip(PERCENTILES, np.percentile(widths, PERCENTILES), strict=True):
            result[f"{name}_p{percentile}"] = float(value)
    return result


def _small(path: Path) -> np.ndarray:
    with Image.open(path) as picture:
        reduced = picture.resize((SMALL, SMALL), Image.Resampling.BOX)
    return np.asarray(reduced, dtype=np.float32).reshape(-1) >= LAND_LEVEL


def overlaps(paths: list[Path], families: list[int]) -> dict[str, np.ndarray]:
    flat = np.stack([_small(path) for path in paths]).astype(np.float32)
    grid = flat.reshape(-1, SMALL, SMALL)
    best = np.zeros((len(paths), len(paths)), dtype=np.float32)
    for turns in range(4):
        for mirror in (False, True):
            turned = np.rot90(grid, turns, axes=(1, 2))
            turned = turned[:, :, ::-1] if mirror else turned
            both = flat @ turned.reshape(len(paths), -1).T
            union = flat.sum(1)[:, None] + turned.reshape(len(paths), -1).sum(1)[None, :] - both
            best = np.maximum(best, both / union)
    np.fill_diagonal(best, 0)
    other = np.array(families)[:, None] != np.array(families)[None, :]
    return {"any": best.max(axis=1), "other_family": np.where(other, best, 0).max(axis=1)}


def main() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    paths = [DATA / "masks" / f"{entry['id']:04d}.png" for entry in manifest["masks"]]
    families = [entry["family"] for entry in manifest["masks"]]
    with Pool(8) as pool:
        rows = pool.map(measure, paths, chunksize=4)
    stats = {f"{entry['id']:04d}": row for entry, row in zip(manifest["masks"], rows, strict=True)}
    near = overlaps(paths, families)
    for index, key in enumerate(stats):
        stats[key]["nearest_any"] = float(near["any"][index])
        stats[key]["nearest_other_family"] = float(near["other_family"][index])
    (DATA / "stats.json").write_text(json.dumps(stats, indent=1), encoding="utf-8")
    sys.stdout.write(
        f"{'metric':26s}{'p10':>10s}{'p50':>10s}{'p90':>10s}{'min':>10s}{'max':>10s}\n"
    )
    for name in next(iter(stats.values())):
        values = np.array([row[name] for row in stats.values()])
        low, middle, high = np.percentile(values, PERCENTILES)
        sys.stdout.write(
            f"{name:26s}{low:10.3f}{middle:10.3f}{high:10.3f}{values.min():10.3f}{values.max():10.3f}\n"
        )
    tails = {
        "fragmented (largest piece < 50 % of the land)": lambda row: row["largest_share"] < 0.5,
        "scattered (largest piece < 25 %)": lambda row: row["largest_share"] < 0.25,
        "two or more inner seas of 500 px": lambda row: row["enclosed_seas_ge_500"] >= 2,
        "box under 75 % of the frame": lambda row: row["box_share"] < 0.75,
        "land touches the frame (margin < 8)": lambda row: row["margin"] < 8,
        "land under 20 %": lambda row: row["land"] < 0.2,
        "land over 45 %": lambda row: row["land"] > 0.45,
    }
    sys.stdout.write(f"\ntails (pictures of {len(stats)})\n")
    for label, test in tails.items():
        sys.stdout.write(f"{label:50s}{sum(test(row) for row in stats.values()):6d}\n")


if __name__ == "__main__":
    main()
