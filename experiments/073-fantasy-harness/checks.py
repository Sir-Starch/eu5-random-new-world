"""Checks of the detectors: the same numbers under the eight turns and mirrors, and the right
numbers on drawn shapes whose answer is known.

    env OMP_NUM_THREADS=1 nice -n 10 local_data/fantasy-env/bin/python \
        experiments/073-fantasy-harness/checks.py

* **Turns and mirrors.** ``D4_MASKS`` of the owner's masks, each in its eight orientations: for
  every statistic of the register, the largest difference between orientations in units of its
  spread over the 574 masks (for a pooled statistic, the Wasserstein distance between the items of
  two orientations of one mask).
* **Drawn shapes.** A strait winding along a sine through a block of land, 20 px wide, against its
  analytic length, mean turning and sweep of direction; a comb-shaped crack (a trunk with three side
  branches: 4 tips, Strahler order 2, forks of 90 degrees) and a forked crack (a trunk that forks
  twice: 4 tips, order 3, forks of 70 and 60 degrees).

Writes ``local_data/fantasy-harness/checks.json``.
"""

from __future__ import annotations

import sys
from itertools import pairwise

import detectors
import numpy as np
import register
from common import OUT, d4, load, mask_path, parallel, write_json
from PIL import Image
from scipy.spatial import cKDTree
from scipy.stats import wasserstein_distance

D4_MASKS = (1, 300, 444)
STRAIT = {"side": 600, "amplitude": 50.0, "wavelength": 300.0, "half_width": 10.0}


def _measure(path: str) -> dict:
    from pathlib import Path

    return detectors.measure(Path(path))


def d4_check() -> dict:
    target = OUT / "checks" / "d4"
    target.mkdir(parents=True, exist_ok=True)
    paths = []
    for mask_id in D4_MASKS:
        grey = load(mask_path(mask_id))
        for turn in range(8):
            path = target / f"{mask_id:04d}-{turn}.png"
            Image.fromarray(np.ascontiguousarray(d4(grey, turn)), mode="L").save(path)
            paths.append(str(path))
    found = parallel(_measure, paths, chunksize=1)
    real = [mask for fold in register.real_features() for mask in fold]
    scalars, pooled = {}, {}
    for stat in register.statistics():
        spread = float(np.std(register.stat_values(real, stat))) or 1.0
        worst = 0.0
        for n in range(len(D4_MASKS)):
            turned = [register.stat_values([found[8 * n + t]], stat) for t in range(8)]
            if stat.kind == "scalar":
                worst = max(worst, float(np.ptp(np.concatenate(turned))) / spread)
            else:
                for other in turned[1:]:
                    if len(other) and len(turned[0]):
                        worst = max(worst, wasserstein_distance(other, turned[0]) / spread)
        (scalars if stat.kind == "scalar" else pooled)[stat.name] = worst
    return {"scalars": scalars, "pooled": pooled}


def _carve(land: np.ndarray, points: np.ndarray, half_width: float) -> np.ndarray:
    """Land with sea where a pixel lies within ``half_width`` of the polyline ``points``."""
    dense = [points[:1]]
    for a, b in pairwise(points):
        steps = max(int(np.ceil(np.linalg.norm(b - a) * 4)), 1)
        dense.append(a + (b - a) * np.linspace(0, 1, steps + 1)[1:, None])
    tree = cKDTree(np.concatenate(dense))
    rows, columns = np.nonzero(land)
    distance, _ = tree.query(np.column_stack([rows, columns]), distance_upper_bound=half_width + 1)
    carved = land.copy()
    near = distance < half_width
    carved[rows[near], columns[near]] = False
    return carved


def strait_check() -> dict:
    side, amplitude = STRAIT["side"], STRAIT["amplitude"]
    wave = 2 * np.pi / STRAIT["wavelength"]
    x = np.linspace(-40, side + 40, 20001)
    curve = np.column_stack([side / 2 + amplitude * np.sin(wave * x), x])
    land = _carve(np.ones((side, side), bool), curve, STRAIT["half_width"])
    scalars, items = detectors.straits(land)
    inside = (x >= 0) & (x <= side - 1)
    y_slope = amplitude * wave * np.cos(wave * x[inside])
    y_curve = -amplitude * wave**2 * np.sin(wave * x[inside])
    step = np.sqrt(1 + y_slope**2) * (x[1] - x[0])
    turning = np.abs(y_curve) / (1 + y_slope**2) ** 1.5
    main = int(np.argmax(items["strait_length"]))
    return {
        "paths": scalars["strait_paths"],
        "found": {name: values[main] for name, values in items.items()},
        "drawn": {
            "strait_length": float(step.sum()),
            "strait_tortuosity": float(step.sum() / (side - 1)),
            "strait_bend": float((turning * step).sum() / step.sum()),
            "strait_sweep": float(np.degrees(2 * np.arctan(amplitude * wave))),
            "strait_width": 2 * STRAIT["half_width"],
            "strait_width_variation": 0.0,
        },
    }


def _branch(start: np.ndarray, degrees: float, length: float) -> np.ndarray:
    angle = np.radians(degrees)
    return start + length * np.array([-np.sin(angle), np.cos(angle)])


def _crack(lines: list[tuple[np.ndarray, np.ndarray]]) -> dict:
    land = np.ones((600, 600), bool)
    land[:, :100] = False  # open sea where the crack has its mouth
    for a, b in lines:
        land = _carve(land, np.array([a, b]), 1.5)
    scalars, items = detectors.inlets(land)
    return {"networks": scalars["branched_inlets"], **items}


def crack_checks() -> dict:
    mouth = np.array([300.0, 95.0])
    end = np.array([300.0, 460.0])
    comb = [(mouth, end)]
    for n, column in enumerate((190.0, 280.0, 370.0)):
        root = np.array([300.0, column])
        comb.append((root, _branch(root, 90 if n % 2 == 0 else -90, 80)))
    fork = np.array([300.0, 250.0])
    forked = [(mouth, fork)]
    for heading in (35.0, -35.0):
        second = _branch(fork, heading, 120)
        forked.append((fork, second))
        forked.extend((second, _branch(second, heading + turn, 90)) for turn in (30.0, -30.0))
    return {
        "comb": {"drawn": {"tips": 4, "order": 2, "fork_angles": [90, 90, 90]}, **_crack(comb)},
        "forked": {"drawn": {"tips": 4, "order": 3, "fork_angles": [70, 60, 60]}, **_crack(forked)},
    }


def main() -> None:
    result = {"strait": strait_check(), "cracks": crack_checks(), "d4": d4_check()}
    write_json(OUT / "checks.json", result)
    strait = result["strait"]
    sys.stdout.write(f"strait: {strait['paths']:.0f} path(s)\n")
    for name, drawn in strait["drawn"].items():
        sys.stdout.write(f"  {name:24s} found {strait['found'][name]:9.3f}  drawn {drawn:9.3f}\n")
    for name, crack in result["cracks"].items():
        sys.stdout.write(
            f"{name}: networks {crack['networks']:.0f}, tips {crack['inlet_tips']}, "
            f"order {crack['inlet_order']}, forks {np.round(crack['inlet_fork_angle'], 0)}, "
            f"drawn {crack['drawn']}\n"
        )
    for kind in ("scalars", "pooled"):
        worst = sorted(((v, k) for k, v in result["d4"][kind].items()), reverse=True)[:6]
        sys.stdout.write(f"d4 {kind}, largest: " + ", ".join(f"{k} {v:.3f}" for v, k in worst))
        sys.stdout.write("\n")


if __name__ == "__main__":
    main()
