"""Split every mask into subcontinents and necks: how a fantasy continent is put together.

    uv run --with scipy --with scikit-image python experiments/072-fantasy-landmasks/structure.py

A measurement for the plan (``docs/fantasy-land-plan.md``), not the algorithm. On the mask reduced
by ``SCALE`` (box average, land at 128) the distance to the sea is taken; its maxima that stand
``HEIGHT`` over their surroundings seed a watershed, which cuts the land into *lobes*. Two
neighbouring lobes whose saddle (the largest distance to the sea along their common border) is at
least ``RATIO`` of the smaller lobe's radius are one subcontinent; a smaller saddle is a **neck**
(an isthmus, or the waist of a peninsula). Only subcontinents of ``MIN_SHARE`` of the land count;
the rest of the land is satellites. A neck's width is twice its saddle, in picture pixels.

Writes ``structure.json`` beside the masks and prints percentiles per picture: subcontinents,
necks, cycles of the graph (necks minus subcontinents plus its pieces: a ring of lobes round a
sea), the pieces of that graph, the straits (subcontinents with no neck between them but within
``STRAIT`` reduced pixels), the largest subcontinent's share of the land, the satellites' share and
the necks' median width.
"""

from __future__ import annotations

import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage
from skimage.morphology import h_maxima
from skimage.segmentation import watershed

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "local_data" / "fantasy-masks"
MANIFEST = HERE / "manifest.json"
LAND_LEVEL = 128
SCALE = 4
HEIGHT = 1.5
RATIO = 0.72
MIN_SHARE = 0.012
SPECK = 6
PERCENTILES = (10, 50, 90)
# Two subcontinents with no neck between them that lie within this many reduced pixels of each
# other are a strait apart.
STRAIT = 16


def _lobes(land: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    distance = ndimage.distance_transform_edt(land)
    seeds, _ = ndimage.label(h_maxima(distance, HEIGHT))
    return watershed(-distance, seeds, mask=land), distance


def _saddles(lobes: np.ndarray, distance: np.ndarray) -> dict[tuple[int, int], float]:
    saddles: dict[tuple[int, int], float] = {}
    pairs = (
        (lobes[:, :-1], lobes[:, 1:], distance[:, :-1], distance[:, 1:]),
        (lobes[:-1], lobes[1:], distance[:-1], distance[1:]),
    )
    for first, second, d_first, d_second in pairs:
        touching = (first != second) & (first > 0) & (second > 0)
        for a, b, value in zip(
            first[touching], second[touching], np.minimum(d_first, d_second)[touching], strict=True
        ):
            key = (int(min(a, b)), int(max(a, b)))
            saddles[key] = max(saddles.get(key, 0.0), float(value))
    return saddles


def measure(path: Path) -> dict[str, float]:
    with Image.open(path) as picture:
        side = picture.size[0] // SCALE
        small = np.asarray(picture.resize((side, side), Image.Resampling.BOX))
    land = small >= LAND_LEVEL
    pieces, _ = ndimage.label(land)
    land &= (np.bincount(pieces.ravel()) >= SPECK)[pieces]
    lobes, distance = _lobes(land)
    count = int(lobes.max())
    radius = ndimage.maximum(distance, lobes, index=np.arange(1, count + 1))
    saddles = _saddles(lobes, distance)
    parent = list(range(count + 1))

    def find(node: int) -> int:
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    def ratio(pair: tuple[int, int]) -> float:
        return saddles[pair] / min(radius[pair[0] - 1], radius[pair[1] - 1])

    for pair in sorted(saddles, key=ratio, reverse=True):
        if ratio(pair) >= RATIO:
            parent[find(pair[0])] = find(pair[1])
    owner = np.array([find(node) for node in range(count + 1)])[lobes]
    owner[~land] = 0
    sizes = np.bincount(owner.ravel(), minlength=count + 1)
    sizes[0] = 0
    kept = {int(node) for node in np.nonzero(sizes >= MIN_SHARE * land.sum())[0]}
    necks = {}
    for pair, value in saddles.items():
        first, second = find(pair[0]), find(pair[1])
        if first != second and first in kept and second in kept:
            key = (min(first, second), max(first, second))
            necks[key] = max(necks.get(key, 0.0), value)
    # The pieces of the graph of subcontinents (by necks), not of the land: union the necks.
    link = {node: node for node in kept}

    def root(node: int) -> int:
        while link[node] != node:
            node = link[node]
        return node

    for first, second in necks:
        link[root(first)] = root(second)
    graph_pieces = len({root(node) for node in kept})
    widths = [2 * SCALE * value for value in necks.values()]
    gaps = []
    for node in kept:
        reach = ndimage.distance_transform_edt(owner != node)
        gaps += [
            float(reach[owner == other].min())
            for other in kept
            if other > node and (node, other) not in necks
        ]
    straits = [gap for gap in gaps if gap <= STRAIT]
    result = {
        "subcontinents": float(len(kept)),
        "necks": float(len(necks)),
        "separate_groups": float(graph_pieces),
        "straits": float(len(straits)),
        "cycles": float(len(necks) - len(kept) + graph_pieces),
        "largest_share": float(sizes.max() / land.sum()),
        "satellite_share": float(1 - sizes[list(kept)].sum() / land.sum()),
    }
    result["strait_gap_median"] = float(SCALE * np.median(straits)) if straits else 0.0
    result["neck_width_median"] = float(np.median(widths)) if widths else 0.0
    return result


def main() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    paths = [DATA / "masks" / f"{entry['id']:04d}.png" for entry in manifest["masks"]]
    with Pool(8) as pool:
        rows = pool.map(measure, paths, chunksize=4)
    stats = {f"{entry['id']:04d}": row for entry, row in zip(manifest["masks"], rows, strict=True)}
    (DATA / "structure.json").write_text(json.dumps(stats, indent=1), encoding="utf-8")
    sys.stdout.write(f"{'metric':22s}{'p10':>9s}{'p50':>9s}{'p90':>9s}{'total':>9s}\n")
    for name in next(iter(stats.values())):
        values = np.array([row[name] for row in stats.values()])
        low, middle, high = np.percentile(values, PERCENTILES)
        sys.stdout.write(f"{name:22s}{low:9.2f}{middle:9.2f}{high:9.2f}{values.sum():9.0f}\n")


if __name__ == "__main__":
    main()
