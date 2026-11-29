"""How many thin branching networks of sea (inlets, fissures) and of land (tendrils) the masks hold.

    uv run --with scipy --with scikit-image python experiments/072-fantasy-landmasks/branching.py

A detector for the plan's pattern register (``docs/fantasy-land-plan.md``), not the algorithm. The
parts of the sea (or of the land) narrower than ``2 * RADIUS`` pixels are what an opening by a disc
of ``RADIUS`` removes; the connected networks of them whose skeleton is at least ``MIN_LENGTH``
pixels long are counted, and a network with ``JUNCTIONS`` or more branch points is *branched* (a
dendritic fjord looks like a tree). Every ``STEP``-th picture of the manifest is measured, since
skeletons of 1254 px pictures are slow.
"""

from __future__ import annotations

import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage
from skimage.morphology import disk, skeletonize

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "local_data" / "fantasy-masks"
MANIFEST = HERE / "manifest.json"
LAND_LEVEL = 128
RADIUS = 3
MIN_LENGTH = 40
JUNCTIONS = 2
STEP = 4
PERCENTILES = (10, 50, 90)


def _networks(kind: np.ndarray) -> list[tuple[int, int]]:
    """(skeleton length, branch points) of each thin network of ``kind`` that is long enough."""
    thin = kind & ~ndimage.binary_opening(kind, disk(RADIUS))
    skeleton = skeletonize(thin)
    around = ndimage.convolve(skeleton.astype(np.uint8), np.ones((3, 3), np.uint8), mode="constant")
    branches = skeleton & (around >= 4)  # the pixel itself and three neighbours
    labels, count = ndimage.label(thin, structure=np.ones((3, 3)))
    found = []
    for index in range(1, count + 1):
        inside = labels == index
        length = int((skeleton & inside).sum())
        if length >= MIN_LENGTH:
            found.append((length, int((branches & inside).sum())))
    return found


def measure(path: Path) -> dict[str, dict[str, int]]:
    with Image.open(path) as picture:
        land = np.asarray(picture) >= LAND_LEVEL
    result = {}
    for name, kind in (("sea", ~land), ("land", land)):
        found = _networks(kind)
        result[name] = {
            "networks": len(found),
            "branched": sum(1 for _, branches in found if branches >= JUNCTIONS),
            "length": sum(length for length, _ in found),
            "longest": max((length for length, _ in found), default=0),
        }
    return result


def main() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    paths = [DATA / "masks" / f"{entry['id']:04d}.png" for entry in manifest["masks"]][::STEP]
    with Pool(8) as pool:
        rows = pool.map(measure, paths, chunksize=2)
    (DATA / "branching.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    for name in ("sea", "land"):
        branched = np.array([row[name]["branched"] for row in rows])
        longest = np.array([row[name]["longest"] for row in rows])
        low, middle, high = np.percentile(branched, PERCENTILES)
        sys.stdout.write(
            f"{name}: {len(rows)} pictures; branched networks per picture 10th/50th/90th "
            f"{low:.1f}/{middle:.1f}/{high:.1f}; pictures with one or more "
            f"{(branched >= 1).sum()}, "
            f"five or more {(branched >= 5).sum()}, fifteen or more {(branched >= 15).sum()}; "
            f"longest network {longest.max()} px\n"
        )


if __name__ == "__main__":
    main()
