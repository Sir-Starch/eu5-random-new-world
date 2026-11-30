"""The pattern register: rows of statistics, their real-vs-real bands and a set's verdict.

A *statistic* is either a per-mask scalar or the pooled items of a set (every strait's bend, every
fork's angle...). The distance of a set X from a reference set R on a statistic is the Wasserstein
distance of their values divided by the standard deviation of R's: 0 for the same distribution, 1
for a shift by one spread.

**The band.** For fold *k* the reference is the training part (the other four folds) and the real
test is fold *k* itself: masks of prompts the training part never saw. ``SUBSETS`` subsets of
``SUBSET_SHARE`` of fold *k* (without replacement) give the distances that real, unseen masks have
from the training part. A set to judge holds, per fold, masks of a generator trained without that
fold; its distance is the median over the same subsets and then the median over the folds. A
generator never makes fold *k*'s own masks, so its distance for a fold varies as much as a fresh
fold of new families would, not only as much as subsets of fold *k* do. The band therefore draws a
fold and a subset of it for each of the five places of the median (with replacement), ``DRAWS``
times; its upper edge is the ``BAND_PERCENTILE`` th percentile. With five folds of about ten
families this says about: no farther from the training part than the farthest of the owner's own
unseen folds. That is what five folds can resolve. A statistic passes inside the band, a row when
all its statistics do.

**Leaving a fold out.** Some patterns live in a few prompt families (fjord trees in about a quarter
of the masks), so a band depends on which families its folds hold. ``bands`` also builds the band
without each fold, and ``judge`` gives the verdict of every row without each fold (the set's median
over the other folds against that band): a verdict that changes when one fold is left out rests on
those families, not on the set.

**Pooled abundance.** A pattern that lives in a few families defeats the band: a fold of families
without fjord trees is as far from the training part as a set with no fjord trees at all, so the
band of a per-mask count or share is wide enough to let a set lose the pattern entirely (the owner's
fjord motifs, mean over spread 0.35 to 0.46 against band edges of 0.57 to 0.69). The picked rows
therefore also judge how much of each pattern a set holds pooled over all its folds:
``<name>.mean``, the mean per mask, and ``<name>.held``, the share of masks holding at least
``HELD_SHARE`` (a motif share) or ``HELD_COUNT`` (a count) of it. The distance is
``|log(set / owner's)|``; the band's edge is the ``BAND_PERCENTILE`` th percentile of the same
between two independent resamples of the owner's prompt families (families drawn with replacement,
all their masks with them), so it holds how much another draw of families like the owner's could
differ. Without fold *k*, the set's other folds are compared with the owner's other folds, against
a band of their families.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np
from common import (
    OUT,
    file_key,
    manifest,
    mask_path,
    parallel,
    read_json,
    set_paths,
    write_json,
)
from folds import load_folds
from scipy.stats import wasserstein_distance

if TYPE_CHECKING:
    from pathlib import Path

SUBSETS = 40
DRAWS = 20000
SUBSET_SHARE = 0.8
BAND_PERCENTILE = 97.5
SEED = 7307
HELD_SHARE = 0.05
HELD_COUNT = 1.0


@dataclass(frozen=True)
class Stat:
    name: str
    kind: str  # "scalar", "items" or "pooled"


def _s(*names: str) -> tuple[Stat, ...]:
    return tuple(Stat(name, "scalar") for name in names)


def _i(*names: str) -> tuple[Stat, ...]:
    return tuple(Stat(name, "items") for name in names)


def _mean(*names: str) -> tuple[Stat, ...]:
    return tuple(Stat(f"{name}.mean", "pooled") for name in names)


def _held(*names: str) -> tuple[Stat, ...]:
    return tuple(Stat(f"{name}.held", "pooled") for name in names)


FJORD_ROW = "Fjord trees (branching sea inlets)"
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
    # The four rows below hold the owner's picks on the motif sheets (``motifs.PICKS``): the
    # geometry of a detector where one separates the motif's windows from the rest, and the
    # share of a mask's windows in each picked group (``occupancy.py``).
    FJORD_ROW: _s(
        "sea_r3_trees",
        "sea_r8_trees",
        "sea_r20_trees",
        "sea_r8_total_length",
        "sea_r20_total_length",
        "motif_256_20",
        "motif_128_20",
        "motif_64_17",
    )
    + _i(
        "sea_r8_tips",
        "sea_r20_tips",
        "sea_r8_order",
        "sea_r20_order",
        "sea_r8_fork_angle",
        "sea_r20_fork_angle",
    )
    # sea_r3_trees is left out: 4 % of the masks (10 families) hold one, so its pooled band is
    # wider than any loss; the r3 twigs are judged by r8's order and forks. r20 trees are in 94 %
    # of the masks, so only their mean is pooled.
    + _mean("sea_r8_trees", "sea_r20_trees", "motif_256_20", "motif_128_20", "motif_64_17")
    + _held("sea_r8_trees", "motif_256_20", "motif_128_20", "motif_64_17"),
    "Winding sea cracks and fingers": _s(
        "sea_r8_networks",
        "sea_r20_networks",
        "motif_256_19",
        "motif_256_18",
        "motif_128_18",
        "motif_128_10",
        "motif_64_5",
    )
    + _i(
        "sea_r8_length",
        "sea_r8_tortuosity",
        "sea_r8_bend",
        "sea_r8_width_variation",
        "sea_r20_length",
        "sea_r20_tortuosity",
        "sea_r20_bend",
        "sea_r20_width",
        "sea_r20_width_variation",
    )
    + _mean(
        "sea_r8_networks",
        "sea_r20_networks",
        "motif_256_19",
        "motif_256_18",
        "motif_128_18",
        "motif_128_10",
        "motif_64_5",
    )
    + _held("motif_256_19", "motif_256_18", "motif_128_18", "motif_128_10", "motif_64_5"),
    "Island arcs and trails": _s(
        "island_chains",
        "chained_share",
        "motif_256_7",
        "motif_256_17",
        "motif_128_15",
        "motif_64_18",
        "motif_256_4",
    )
    + _i("chain_islands", "chain_straightness", "chain_turn", "chain_one_way", "chain_alignment")
    + _mean(
        "island_chains", "motif_256_7", "motif_256_17", "motif_128_15", "motif_64_18", "motif_256_4"
    )
    + _held("motif_256_7", "motif_256_17", "motif_128_15", "motif_64_18", "motif_256_4"),
    "Swept arms and curling bays": _s(
        "land_r32_networks",
        "land_r32_one_sided",
        "sea_r20_one_sided",
        "motif_256_8",
        "motif_256_14",
        "motif_256_15",
    )
    + _i("land_r32_length", "land_r32_width", "land_r32_bend", "land_r32_turn")
    + _mean("land_r32_networks", "motif_256_8", "motif_256_14", "motif_256_15")
    + _held("motif_256_8", "motif_256_14", "motif_256_15"),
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
    """The detectors' output for every path, with the shares of the owner's picked motifs
    (``occupancy.py``). Both are cached by the file's bytes, apart so that a change of one does not
    recompute the other: ``OUT/features/<name>-v<VERSION>.json`` (``detectors.VERSION``) and
    ``<name>-motifs-v<VERSION>.json`` (``occupancy.VERSION``)."""
    import occupancy
    from detectors import VERSION

    keys = [file_key(path) for path in paths]
    cache_path = OUT / "features" / f"{name}-v{VERSION}.json"
    cache = read_json(cache_path) if cache_path.exists() else {}
    missing = [(key, path) for key, path in zip(keys, paths, strict=True) if key not in cache]
    if missing:
        found = parallel(_measure, [path for _, path in missing], chunksize=1)
        for (key, _), value in zip(missing, found, strict=True):
            cache[key] = value
        write_json(cache_path, cache)
    share_path = OUT / "features" / f"{name}-motifs-v{occupancy.VERSION}.json"
    shares = read_json(share_path) if share_path.exists() else {}
    missing = [(key, path) for key, path in zip(keys, paths, strict=True) if key not in shares]
    if missing:
        import torch

        device = "cuda" if torch.cuda.is_available() else "cpu"
        found = occupancy.shares([path for _, path in missing], device)
        for (key, _), value in zip(missing, found, strict=True):
            shares[key] = value
        write_json(share_path, shares)
    result = []
    for key in keys:
        mask = cache[key]
        result.append({**mask, "scalars": {**mask["scalars"], **shares[key]}})
    return result


def real_families() -> list[list[int]]:
    """Per fold, the prompt family of each of the owner's masks (order of ``real_features``)."""
    family = {entry["id"]: entry["family"] for entry in manifest()["masks"]}
    return [[family[mask_id] for mask_id in fold] for fold in load_folds()]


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


def scalar_value(mask: dict, name: str) -> float:
    scalars = mask["scalars"]
    if name == "centre_offset":  # how far the land's centre is from the frame's, any direction
        return float(np.hypot(scalars["centre_down"] - 0.5, scalars["centre_across"] - 0.5))
    return scalars[name]


def stat_values(masks: list[dict], stat: Stat) -> np.ndarray:
    if stat.kind == "scalar":
        return np.array([scalar_value(mask, stat.name) for mask in masks], dtype=np.float64)
    pooled = [value for mask in masks for value in mask["items"].get(stat.name, [])]
    return np.array(pooled, dtype=np.float64)


def distance(test: np.ndarray, reference: np.ndarray) -> float:
    if len(reference) == 0:
        return 0.0 if len(test) == 0 else np.inf
    if len(test) == 0:
        return np.inf
    spread = float(np.std(reference)) or 1.0
    return float(wasserstein_distance(test, reference) / spread)


def statistics(rows: dict[str, tuple[Stat, ...]] = ROWS) -> list[Stat]:
    seen: dict[str, Stat] = {}
    for stats in rows.values():
        for stat in stats:
            seen[stat.name] = stat
    return list(seen.values())


def _per_mask(rows: dict[str, tuple[Stat, ...]] = ROWS) -> list[Stat]:
    return [stat for stat in statistics(rows) if stat.kind != "pooled"]


def _pooled(rows: dict[str, tuple[Stat, ...]] = ROWS) -> list[Stat]:
    return [stat for stat in statistics(rows) if stat.kind == "pooled"]


def _per_mask_values(masks: list[dict], name: str) -> np.ndarray:
    """A pooled statistic's per-mask values: the scalar (``.mean``) or whether the mask holds it."""
    base, how = name.rsplit(".", 1)
    values = np.array([scalar_value(mask, base) for mask in masks], dtype=np.float64)
    if how == "held":
        return (values >= (HELD_SHARE if base.startswith("motif_") else HELD_COUNT)).astype(float)
    return values


def _log_ratio(test: float, reference: float) -> float:
    floor = 1e-3 * reference if reference > 0 else 1e-9
    return float(abs(np.log((test + floor) / (reference + floor))))


def _pooled_band(values: np.ndarray, families: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """``|log ratio|`` of the means of two independent family resamples, ``DRAWS`` times."""
    found, index = np.unique(families, return_inverse=True)
    sums = np.bincount(index, weights=values, minlength=len(found))
    counts = np.bincount(index, minlength=len(found)).astype(np.float64)
    first = rng.integers(len(found), size=(DRAWS, len(found)))
    second = rng.integers(len(found), size=(DRAWS, len(found)))
    one = sums[first].sum(axis=1) / counts[first].sum(axis=1)
    two = sums[second].sum(axis=1) / counts[second].sum(axis=1)
    floor = 1e-3 * float(values.mean()) if values.mean() > 0 else 1e-9
    return np.abs(np.log((one + floor) / (two + floor)))


def _pooled_bands(real: list[list[dict]], rows: dict[str, tuple[Stat, ...]] = ROWS) -> dict:
    if not _pooled(rows):
        return {}
    families = real_families()
    if [len(fold) for fold in families] != [len(fold) for fold in real]:
        message = "the owner's features and families do not match"
        raise ValueError(message)
    rng = np.random.default_rng(SEED + 70)
    result = {}
    for stat in _pooled(rows):
        values = [_per_mask_values(fold, stat.name) for fold in real]
        everything = _pooled_band(np.concatenate(values), np.concatenate(families), rng)
        upper = float(np.percentile(everything, BAND_PERCENTILE))
        without = []
        for k in range(len(real)):
            kept = [j for j in range(len(real)) if j != k]
            left = _pooled_band(
                np.concatenate([values[j] for j in kept]),
                np.concatenate([families[j] for j in kept]),
                rng,
            )
            without.append(float(np.percentile(left, BAND_PERCENTILE)))
        result[stat.name] = {
            "upper": upper,
            "median": float(np.median(everything)),
            "fold_medians": [],
            "without_fold": without,
            "spread": max(abs(edge / max(upper, 1e-9) - 1) for edge in without),
        }
    return result


def _pooled_distances(
    test: list[list[dict]],
    real: list[list[dict]],
    folds: list[int],
    rows: dict[str, tuple[Stat, ...]] = ROWS,
) -> dict:
    """``|log ratio|`` of every pooled statistic: the set's ``folds`` against the owner's."""
    result = {}
    for stat in _pooled(rows):
        found = np.concatenate([_per_mask_values(test[k], stat.name) for k in folds])
        owner = np.concatenate([_per_mask_values(real[k], stat.name) for k in folds])
        result[stat.name] = _log_ratio(float(found.mean()), float(owner.mean()))
    return result


def _subset_distances(
    test: list[dict],
    train: list[dict],
    size: int,
    seed: int,
    rows: dict[str, tuple[Stat, ...]] = ROWS,
) -> dict:
    rng = np.random.default_rng(seed)
    stats = _per_mask(rows)
    references = {stat.name: stat_values(train, stat) for stat in stats}
    result: dict[str, list[float]] = {stat.name: [] for stat in stats}
    for _ in range(SUBSETS):
        chosen = rng.choice(len(test), size=min(size, len(test)), replace=False)
        subset = [test[i] for i in chosen]
        for stat in stats:
            result[stat.name].append(distance(stat_values(subset, stat), references[stat.name]))
    return result


def _draws(
    sets: list[list[dict]],
    real: list[list[dict]],
    seed: int,
    rows: dict[str, tuple[Stat, ...]] = ROWS,
) -> dict[str, np.ndarray]:
    """Per statistic, the subset distances of a set's masks of each fold from that fold's training
    part (the owner's other folds): folds x ``SUBSETS``. The set may be the owner's own."""
    found: dict[str, list[list[float]]] = {stat.name: [] for stat in _per_mask(rows)}
    for k, held in enumerate(real):
        train = [mask for j, fold in enumerate(real) if j != k for mask in fold]
        size = int(SUBSET_SHARE * len(held))
        for name, values in _subset_distances(sets[k], train, size, seed + k, rows).items():
            found[name].append(values)
    return {name: np.array(values) for name, values in found.items()}


def _upper(draws: np.ndarray, folds: list[int], rng: np.random.Generator) -> float:
    """The band's edge: for each of ``len(folds)`` places a fold and one of its subsets drawn with
    replacement, their median, ``DRAWS`` times."""
    chosen_folds = np.asarray(folds)[rng.integers(len(folds), size=(DRAWS, len(folds)))]
    chosen_subsets = rng.integers(draws.shape[1], size=(DRAWS, len(folds)))
    medians = np.median(draws[chosen_folds, chosen_subsets], axis=1)
    return float(np.percentile(medians, BAND_PERCENTILE))


def bands(real: list[list[dict]], rows: dict[str, tuple[Stat, ...]] = ROWS) -> dict:
    """The real-vs-real band of every statistic of ``rows``, also without each fold."""
    rng = np.random.default_rng(SEED + 50)
    everything = list(range(len(real)))
    result = {}
    for name, draws in _draws(real, real, SEED, rows).items():
        upper = _upper(draws, everything, rng)
        without = [_upper(draws, [j for j in everything if j != k], rng) for k in everything]
        result[name] = {
            "upper": upper,
            "median": float(np.median(np.median(draws, axis=1))),
            "fold_medians": np.median(draws, axis=1).tolist(),
            "without_fold": without,
            "spread": max(abs(edge / max(upper, 1e-9) - 1) for edge in without),
        }
    result.update(_pooled_bands(real, rows))
    return result


def _rows(stats: dict, rows: dict[str, tuple[Stat, ...]] = ROWS) -> dict:
    return {
        row: {
            "pass": all(stats[stat.name]["pass"] for stat in members),
            "worst": max(
                (stats[stat.name]["distance"] / max(stats[stat.name]["upper"], 1e-9), stat.name)
                for stat in members
            ),
        }
        for row, members in rows.items()
    }


def judge(
    test: list[list[dict]],
    real: list[list[dict]],
    band: dict,
    rows: dict[str, tuple[Stat, ...]] = ROWS,
) -> dict:
    """The verdict on a set given per fold, against the owner's set and its band; and the verdict
    of every row of ``rows`` with each fold left out."""
    per_fold = {
        name: np.median(draws, axis=1)
        for name, draws in _draws(test, real, SEED + 100, rows).items()
    }
    everything = list(range(len(real)))
    stats = {}
    found = {name: float(np.median(values)) for name, values in per_fold.items()}
    found.update(_pooled_distances(test, real, everything, rows))
    for name, value in found.items():
        upper = band[name]["upper"]
        stats[name] = {"distance": value, "upper": upper, "pass": bool(value <= upper)}
    verdicts = _rows(stats, rows)
    without = []
    for k in everything:
        kept = [j for j in everything if j != k]
        found = {name: float(np.median(values[kept])) for name, values in per_fold.items()}
        found.update(_pooled_distances(test, real, kept, rows))
        left = {}
        for name, value in found.items():
            upper = band[name]["without_fold"][k]
            left[name] = {"distance": value, "upper": upper, "pass": bool(value <= upper)}
        without.append({row: found["pass"] for row, found in _rows(left, rows).items()})
    changed = sorted(
        {row for left in without for row in left if left[row] != verdicts[row]["pass"]}
    )
    return {
        "stats": stats,
        "rows": verdicts,
        "without_fold": without,
        "changed_without_fold": changed,
    }


def save_band(band: dict, name: str = "band") -> Path:
    path = OUT / "register" / f"{name}.json"
    write_json(path, band)
    return path
