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
  twice: 4 tips, order 3, forks of 70 and 60 degrees), 3 px wide; the same forked tree as a fjord
  that narrows from 24 px at its mouth to 12 px branches and 5 px twigs; an arc of twelve
  elongated islands along 120 degrees of a circle; and a peninsula 30 px wide bending through 180
  degrees.

Writes ``local_data/fantasy-harness/checks.json``.
"""

from __future__ import annotations

import sys
from itertools import pairwise
from pathlib import Path

import detectors
import numpy as np
import occupancy
import register
import torch
from common import OUT, d4, load, mask_path, parallel, write_json
from PIL import Image
from scipy.spatial import cKDTree
from scipy.stats import wasserstein_distance

D4_MASKS = (1, 300, 444)
STRAIT = {"side": 600, "amplitude": 50.0, "wavelength": 300.0, "half_width": 10.0}


def _measure(path: str) -> dict:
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
    device = "cuda" if torch.cuda.is_available() else "cpu"
    for mask, share in zip(found, occupancy.shares([Path(p) for p in paths], device), strict=True):
        mask["scalars"].update(share)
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


def _carve(
    land: np.ndarray, points: np.ndarray, half_width: float, end_width: float | None = None
) -> np.ndarray:
    """Land with sea where a pixel lies within the half-width of the polyline ``points``: from
    ``half_width`` at its start to ``end_width`` (the same if None) at its end."""
    dense = [points[:1]]
    for a, b in pairwise(points):
        steps = max(int(np.ceil(np.linalg.norm(b - a) * 4)), 1)
        dense.append(a + (b - a) * np.linspace(0, 1, steps + 1)[1:, None])
    line = np.concatenate(dense)
    widths = np.linspace(half_width, half_width if end_width is None else end_width, len(line))
    tree = cKDTree(line)
    rows, columns = np.nonzero(land)
    reach = max(half_width, end_width or 0.0) + 1
    near_points = tree.query_ball_point(np.column_stack([rows, columns]), reach)
    carved = land.copy()
    for pixel, near in enumerate(near_points):
        if near:
            gaps = np.linalg.norm(line[near] - (rows[pixel], columns[pixel]), axis=1)
            if (gaps < widths[near]).any():
                carved[rows[pixel], columns[pixel]] = False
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


def _crack(lines: list[tuple[np.ndarray, np.ndarray, float, float]], radius: int) -> dict:
    """The tree of the channel network of width ``2 * radius`` that ``lines`` (start, end and
    half-widths at both) carve into a block of land with open sea on its left."""
    land = np.ones((600, 600), bool)
    land[:, :100] = False  # open sea where the crack has its mouth
    for a, b, start, end in lines:
        land = _carve(land, np.array([a, b]), start, end)
    scalars, items = detectors.channels(land)
    name = f"sea_r{radius}"
    return {
        "networks": scalars[f"{name}_trees"],
        "tips": items[f"{name}_tips"],
        "order": items[f"{name}_order"],
        "fork_angles": items[f"{name}_fork_angle"],
        "stem_width": items[f"{name}_width"],
    }


def crack_checks() -> dict:
    mouth = np.array([300.0, 95.0])
    end = np.array([300.0, 460.0])
    comb = [(mouth, end, 1.5, 1.5)]
    for n, column in enumerate((190.0, 280.0, 370.0)):
        root = np.array([300.0, column])
        comb.append((root, _branch(root, 90 if n % 2 == 0 else -90, 80), 1.5, 1.5))

    def forked(
        trunk: tuple[float, float], branch: tuple[float, float], twig: tuple[float, float]
    ) -> list:
        fork = np.array([300.0, 250.0])
        lines = [(mouth, fork, *trunk)]
        for heading in (35.0, -35.0):
            second = _branch(fork, heading, 120)
            lines.append((fork, second, *branch))
            lines.extend((second, _branch(second, heading + t, 90), *twig) for t in (30.0, -30.0))
        return lines

    tree = {"tips": 4, "order": 3, "fork_angles": [70, 60, 60]}
    return {
        "comb": {"drawn": {"tips": 4, "order": 2, "fork_angles": [90, 90, 90]}, **_crack(comb, 3)},
        "forked": {"drawn": tree, **_crack(forked((1.5, 1.5), (1.5, 1.5), (1.5, 1.5)), 3)},
        "fjord": {
            "drawn": tree,
            **_crack(forked((12.0, 8.0), (6.0, 4.0), (2.5, 2.5)), 20),
        },
    }


def island_arc_check() -> dict:
    """Twelve islands, 20 by 8 px ellipses lying along the arc, 35 px apart on a circle of 200 px
    through 120 degrees: one chain whose course turns 109 degrees one way (the angle between its
    first and last of eleven steps), straightness 0.83 (chord over the eleven steps)."""
    land = np.zeros((600, 600), bool)
    rows, columns = np.indices(land.shape)
    angles = np.radians(np.linspace(-60, 60, 12))
    for angle in angles:
        centre = np.array([300 + 200 * np.sin(angle), 150 + 200 * np.cos(angle)])
        tangent = np.array([np.cos(angle), -np.sin(angle)])
        offset_r, offset_c = rows - centre[0], columns - centre[1]
        along = offset_r * tangent[0] + offset_c * tangent[1]
        across = -offset_r * tangent[1] + offset_c * tangent[0]
        land |= (along / 10) ** 2 + (across / 4) ** 2 <= 1
    land[:, 560:] = True  # a mainland, so the islands are islands
    scalars, items = detectors.island_chains(land)
    course = 200 * np.column_stack([np.sin(angles), np.cos(angles)])
    steps = np.linalg.norm(np.diff(course, axis=0), axis=1).sum()
    return {
        "found": {"chains": scalars["island_chains"], **{k: v for k, v in items.items() if v}},
        "drawn": {
            "chains": 1,
            "chain_islands": 12,
            "chain_turn": 120 * 10 / 11,
            "chain_straightness": float(np.linalg.norm(course[-1] - course[0]) / steps),
            "chain_one_way": 1.0,
            "chain_alignment": 1.0,
        },
    }


def arm_check() -> dict:
    """A hooked peninsula 30 px wide: 80 px straight out of a mainland, then a half circle of radius
    80 px, ending free. One arm of the land's axis, turning 180 degrees, about 331 px long."""
    land = np.zeros((600, 600), bool)
    land[:, :100] = True
    bend = np.radians(np.linspace(0, 180, 181))
    course = np.vstack(
        [[[300.0, 100.0]], np.column_stack([220 + 80 * np.cos(bend), 180 + 80 * np.sin(bend)])]
    )
    land |= ~_carve(np.ones_like(land), course, 15.0)
    scalars, items = detectors.arms(land)
    longest = int(np.argmax(items["land_r32_length"])) if items["land_r32_length"] else None
    return {
        "networks": scalars["land_r32_networks"],
        "found": {
            k: v[longest] for k, v in items.items() if longest is not None and len(v) > longest
        },
        "drawn": {"land_r32_turn": 180.0, "land_r32_length": 80 + 80 * np.pi, "land_r32_width": 30},
    }


def main() -> None:
    result = {
        "strait": strait_check(),
        "cracks": crack_checks(),
        "island_arc": island_arc_check(),
        "arm": arm_check(),
        "d4": d4_check(),
    }
    write_json(OUT / "checks.json", result)
    strait = result["strait"]
    sys.stdout.write(f"strait: {strait['paths']:.0f} path(s)\n")
    for name, drawn in strait["drawn"].items():
        sys.stdout.write(f"  {name:24s} found {strait['found'][name]:9.3f}  drawn {drawn:9.3f}\n")
    for name, crack in result["cracks"].items():
        sys.stdout.write(
            f"{name}: networks {crack['networks']:.0f}, tips {crack['tips']}, "
            f"order {crack['order']}, forks {np.round(crack['fork_angles'], 0)}, "
            f"stem width {np.round(crack['stem_width'], 1)}, drawn {crack['drawn']}\n"
        )
    arc = result["island_arc"]
    sys.stdout.write(f"island arc: found {arc['found']}\n  drawn {arc['drawn']}\n")
    arm = result["arm"]
    sys.stdout.write(
        f"arm: {arm['networks']:.0f} arm(s), longest {arm['found']}\n  drawn {arm['drawn']}\n"
    )
    for kind in ("scalars", "pooled"):
        worst = sorted(((v, k) for k, v in result["d4"][kind].items()), reverse=True)[:6]
        sys.stdout.write(f"d4 {kind}, largest: " + ", ".join(f"{k} {v:.3f}" for v, k in worst))
        sys.stdout.write("\n")


if __name__ == "__main__":
    main()
