"""The pattern register: rows of statistics, their real-vs-real bands and a set's verdict.

A *statistic* is either a per-mask scalar or the pooled items of a set (every strait's bend, every
fork's angle...). The distance of a set X from a reference set R on a statistic is the Wasserstein
distance of their values divided by the standard deviation of R's: 0 for the same distribution, 1
for a shift by one spread.

**The band.** For fold *k* the reference is the training part (the other four folds) and the real
test is fold *k* itself: masks of prompts the training part never saw. ``SUBSETS`` subsets of
``SUBSET_SHARE`` of fold *k* (without replacement) give the distances that real, unseen masks have
from the training part. The band's upper edge is their ``BAND_PERCENTILE`` th percentile over all
folds. A set to judge holds, per fold, masks of a generator trained without that fold; it is
measured with subsets of the same size, the median over subsets and then over folds, and passes a
statistic when that lies inside the band. A row passes when all its statistics do.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np
from common import OUT, file_key, mask_path, parallel, read_json, set_paths, write_json
from folds import load_folds
from scipy.stats import wasserstein_distance

if TYPE_CHECKING:
    from pathlib import Path

SUBSETS = 40
SUBSET_SHARE = 0.8
BAND_PERCENTILE = 97.5
SEED = 7307


@dataclass(frozen=True)
class Stat:
    name: str
    kind: str  # "scalar" or "items"


def _s(*names: str) -> tuple[Stat, ...]:
    return tuple(Stat(name, "scalar") for name in names)


def _i(*names: str) -> tuple[Stat, ...]:
    return tuple(Stat(name, "items") for name in names)


# The rows of the register (docs/fantasy-land-plan.md): what the owner cares about, each by the
# statistics of its detectors.
ROWS: dict[str, tuple[Stat, ...]] = {
    "Whole land and frame": _s(
        "land",
        "box_share",
        "margin",
        "centre_offset",
        "largest_share",
        "pieces_ge_speck",
        "pieces_ge_500",
    ),
    "Subcontinents, necks, straits between them": _s(
        "sc_subcontinents",
        "sc_necks",
        "sc_separate_groups",
        "sc_straits",
        "sc_largest_share",
        "sc_neck_width_median",
        "sc_strait_gap_median",
    ),
    "Rings and crescents": _s("sc_cycles", "enclosed_gulfs") + _i("gulf_enclosure"),
    "Straits: bend, tortuosity, width profile": _s("strait_paths", "strait_total_length")
    + _i(
        "strait_length",
        "strait_tortuosity",
        "strait_bend",
        "strait_sweep",
        "strait_width",
        "strait_width_variation",
    ),
    "Branching inlets": _s("branched_inlets", "thin_sea_networks", "inlet_total_length")
    + _i("inlet_tips", "inlet_order", "inlet_fork_angle", "inlet_length"),
    "Land tendrils and spits": _s("thin_land", "land_width_p10"),
    "Curls, spirals, hooks": _s(
        "curls_s4", "curls_s16", "spirals_s4", "spirals_s16", "curls_s16_one_sided"
    )
    + _i("turn_peak_s4", "turn_peak_s16"),
    "Gulfs through a continent": _s(
        "indent_r8",
        "indent_r16",
        "indent_r32",
        "indent_r64",
        "indent_r128",
        "gulfs_r64_big",
        "gulfs",
    )
    + _i("gulf_log_area"),
    "Islands and satellite trails": _s("islands", "island_share", "sc_satellite_share")
    + _i("island_log_area", "island_to_mainland", "island_spacing"),
    "Inland seas and lakes": _s("inland_waters", "inland_seas_500", "inland_water_share")
    + _i("inland_log_area"),
    "Coast texture": _s(
        "coast_over_root_area",
        "coast_box_dimension",
        "thin_sea",
        "land_width_p50",
        "sea_width_p10",
        "sea_width_p50",
        "sea_width_p90",
    ),
    "Edge ramp": _s("edge_grey_share", "edge_follows_land", "grey_ramp"),
    "Character along one coast": _s("rough_r8_spread", "rough_r32_spread"),
}


def _measure(path: Path) -> dict:
    from detectors import measure

    return measure(path)


def features(name: str, paths: list[Path]) -> list[dict]:
    """The detectors' output for every path, cached under ``OUT/features/<name>-v<VERSION>.json``
    by the file's bytes."""
    from detectors import VERSION

    cache_path = OUT / "features" / f"{name}-v{VERSION}.json"
    cache = read_json(cache_path) if cache_path.exists() else {}
    keys = [file_key(path) for path in paths]
    missing = [(key, path) for key, path in zip(keys, paths, strict=True) if key not in cache]
    if missing:
        found = parallel(_measure, [path for _, path in missing], chunksize=1)
        for (key, _), value in zip(missing, found, strict=True):
            cache[key] = value
        write_json(cache_path, cache)
    return [cache[key] for key in keys]


def real_features() -> list[list[dict]]:
    """Per fold, the features of the owner's masks of that fold."""
    folds = load_folds()
    every = features("real", [mask_path(i) for fold in folds for i in fold])
    result, start = [], 0
    for fold in folds:
        result.append(every[start : start + len(fold)])
        start += len(fold)
    return result


def set_features(name: str, directory: Path) -> list[list[dict]]:
    """Per fold, the features of a set laid out as ``directory/fold<k>/*.png``."""
    return [features(name, set_paths(directory / f"fold{k}")) for k in range(len(load_folds()))]


def _scalar(mask: dict, name: str) -> float:
    scalars = mask["scalars"]
    if name == "centre_offset":  # how far the land's centre is from the frame's, any direction
        return float(np.hypot(scalars["centre_down"] - 0.5, scalars["centre_across"] - 0.5))
    return scalars[name]


def _values(masks: list[dict], stat: Stat) -> np.ndarray:
    if stat.kind == "scalar":
        return np.array([_scalar(mask, stat.name) for mask in masks], dtype=np.float64)
    pooled = [value for mask in masks for value in mask["items"].get(stat.name, [])]
    return np.array(pooled, dtype=np.float64)


def distance(test: np.ndarray, reference: np.ndarray) -> float:
    if len(reference) == 0:
        return 0.0 if len(test) == 0 else np.inf
    if len(test) == 0:
        return np.inf
    spread = float(np.std(reference)) or 1.0
    return float(wasserstein_distance(test, reference) / spread)


def _stats() -> list[Stat]:
    seen: dict[str, Stat] = {}
    for stats in ROWS.values():
        for stat in stats:
            seen[stat.name] = stat
    return list(seen.values())


def _subset_distances(test: list[dict], train: list[dict], size: int, seed: int) -> dict:
    rng = np.random.default_rng(seed)
    references = {stat.name: _values(train, stat) for stat in _stats()}
    result: dict[str, list[float]] = {stat.name: [] for stat in _stats()}
    for _ in range(SUBSETS):
        chosen = rng.choice(len(test), size=min(size, len(test)), replace=False)
        subset = [test[i] for i in chosen]
        for stat in _stats():
            result[stat.name].append(distance(_values(subset, stat), references[stat.name]))
    return result


def bands(real: list[list[dict]]) -> dict:
    """The real-vs-real band of every statistic, and its stability (two halves of the draws)."""
    pooled: dict[str, list[float]] = {stat.name: [] for stat in _stats()}
    per_fold: dict[str, list[float]] = {stat.name: [] for stat in _stats()}
    for k, held in enumerate(real):
        train = [mask for j, fold in enumerate(real) if j != k for mask in fold]
        size = int(SUBSET_SHARE * len(held))
        found = _subset_distances(held, train, size, SEED + k)
        for name, values in found.items():
            pooled[name].extend(values)
            per_fold[name].append(float(np.median(values)))
    result = {}
    for name, values in pooled.items():
        values_array = np.array(values)
        first, second = values_array[0::2], values_array[1::2]
        result[name] = {
            "upper": float(np.percentile(values_array, BAND_PERCENTILE)),
            "median": float(np.median(values_array)),
            "fold_medians": per_fold[name],
            "halves": [
                float(np.percentile(first, BAND_PERCENTILE)),
                float(np.percentile(second, BAND_PERCENTILE)),
            ],
        }
    return result


def judge(test: list[list[dict]], real: list[list[dict]], band: dict) -> dict:
    """The verdict on a set given per fold, against the owner's set and its band."""
    per_stat: dict[str, list[float]] = {stat.name: [] for stat in _stats()}
    for k, held in enumerate(real):
        train = [mask for j, fold in enumerate(real) if j != k for mask in fold]
        size = int(SUBSET_SHARE * len(held))
        found = _subset_distances(test[k], train, size, SEED + 100 + k)
        for name, values in found.items():
            per_stat[name].append(float(np.median(values)))
    stats = {}
    for name, values in per_stat.items():
        value = float(np.median(values))
        upper = band[name]["upper"]
        stats[name] = {"distance": value, "upper": upper, "pass": bool(value <= upper)}
    rows = {}
    for row, members in ROWS.items():
        rows[row] = {
            "pass": all(stats[stat.name]["pass"] for stat in members),
            "worst": max(
                (stats[stat.name]["distance"] / max(stats[stat.name]["upper"], 1e-9), stat.name)
                for stat in members
            ),
        }
    return {"stats": stats, "rows": rows}


def save_band(band: dict) -> Path:
    path = OUT / "register" / "band.json"
    write_json(path, band)
    return path
