"""The harness at a coarse level's own size (phase 2 of the fantasy land plan).

    L="env OMP_NUM_THREADS=1 nice -n 10 local_data/fantasy-env/bin/python \
       experiments/073-fantasy-harness/levels.py"
    $L reduce SIZE            # the owner's masks, the baselines and the probe at SIZE px
    $L floor SIZE             # whole-shape features of the owner's reduced masks; their band
    $L judge SIZE NAME...     # register, novelty, classifier and regimes of levels/SIZE/sets/NAME
    $L report                 # levels.md: every judged set of every level, and each level's gate

A coarse level of a generator makes the whole mask at ``SIZE`` px (64 or 128). It is judged
against the owner's masks reduced the same way, ``reduce``: the land (level 128 or more) averaged
over the boxes of the level's pixels, a grey picture of the land share of each pixel
(``levels/<SIZE>/real/NNNN.png``). It is a box average of the land, not of the grey picture: the
grey carries a few levels of noise from the pictures' source, which a network could learn in place
of the shape. Only what the level can hold is judged:

* **Register**: the whole-shape rows (``LEVEL_ROWS``). A level's mask is enlarged back to the
  native 1254 px (bicubic, clamped to 0..255 by its 8 bits) and experiment 072's whole-shape
  measurements (``analyze``, ``structure``) run on it, so the owner's reduced masks and a
  generator's masks pass one pipeline and the detectors keep their sizes in native pixels. The band
  is the owner's reduced masks' own, by the register's procedure (``register/band-<SIZE>.json``).
* **Novelty**: each mask's best overlap at SIZE px (best of the eight turns and mirrors) with the
  owner's reduced masks of the other folds, against the owner's unseen fold's; and variety within
  the set, as ``novelty.py`` judges whole masks.
* **Classifier**: networks telling the set from the owner's reduced unseen masks, the whole mask at
  SIZE px, both thresholded at the land level (``classify.py``'s whole test).
* **Regimes**: the share of fragmented masks (the largest piece under half the land), scattered
  (under a quarter) and masks with two or more inland seas of 500 px, against the owner's reduced
  masks, and how near those masks lie to a training mask: the rare kinds are where a generator
  first copies or fails to make them.

Baselines (``reduce``), in ``levels/<SIZE>/sets/``: ``copy`` and ``noise`` are phase 1's sets
reduced; ``coarse`` holds the owner's unseen masks reduced further to half the level and enlarged
back, so necks and straits under about two of the level's pixels are lost. The gate of a level:
``copy`` fails novelty and passes both rows, ``noise`` fails both rows and the classifier,
``coarse`` fails the row of subcontinents, and these verdicts hold with any fold left out.
"""

from __future__ import annotations

import argparse
import io
import sys
from typing import TYPE_CHECKING

import numpy as np
import register
from common import (
    DATASET,
    OUT,
    SIDE,
    box,
    file_key,
    fingerprint,
    land,
    load,
    mask_path,
    parallel,
    read_json,
    set_paths,
    write_json,
)
from folds import load_folds
from PIL import Image

if TYPE_CHECKING:
    from pathlib import Path

sys.path.insert(0, str(DATASET))
import analyze
import structure

LEVELS = (64, 128)
# Raised whenever the reduction, the enlargement or the measurements change.
VERSION = 1
LEVELS_DIR = OUT / "levels"
LEVEL_ROWS = {
    row: register.ROWS[row]
    for row in ("Whole land and frame", "Subcontinents, necks, straits between them")
}
BASELINES = ("copy", "noise")
COARSE = "coarse"
REGIMES = {
    "fragmented": lambda scalars: scalars["largest_share"] < 0.5,
    "scattered": lambda scalars: scalars["largest_share"] < 0.25,
    "two inland seas": lambda scalars: scalars["enclosed_seas_ge_500"] >= 2,
}


def level_dir(size: int) -> Path:
    return LEVELS_DIR / str(size)


def real_dir(size: int) -> Path:
    return level_dir(size) / "real"


def set_dir(size: int, name: str) -> Path:
    return level_dir(size) / "sets" / name


def reduce(grey: np.ndarray, size: int) -> np.ndarray:
    """A native mask's land as the land share of each of ``size`` x ``size`` pixels, uint8."""
    return np.round(box(land(grey).astype(np.uint8) * 255, size) * 255).astype(np.uint8)


def enlarge(small: np.ndarray, side: int = SIDE) -> np.ndarray:
    """A level's mask at ``side`` px: bicubic, clamped to 0..255 by its 8 bits."""
    picture = Image.fromarray(np.asarray(small, dtype=np.uint8))
    return np.asarray(picture.resize((side, side), Image.Resampling.BICUBIC))


def _save(array: np.ndarray, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(array).save(path)


def _reduce_job(job: tuple[Path, Path, int]) -> None:
    source, target, size = job
    _save(reduce(load(source), size), target)


def _coarse_job(job: tuple[Path, Path, int]) -> None:
    source, target, size = job
    half = np.round(box(load(source), size // 2) * 255).astype(np.uint8)
    _save(enlarge(half, size), target)


def build(size: int) -> None:
    """The owner's masks, the baselines and the probe at ``size`` px."""
    folds = load_folds()
    jobs = [(mask_path(i), real_dir(size) / f"{i:04d}.png", size) for f in folds for i in f]
    for name in BASELINES:
        for k in range(len(folds)):
            source = OUT / "sets" / name / f"fold{k}"
            target = set_dir(size, name) / f"fold{k}"
            jobs += [(path, target / path.name, size) for path in set_paths(source)]
    parallel(_reduce_job, jobs, chunksize=8)
    coarse = [
        (real_dir(size) / f"{i:04d}.png", set_dir(size, COARSE) / f"fold{k}" / f"{i:04d}.png", size)
        for k, fold in enumerate(folds)
        for i in fold
    ]
    parallel(_coarse_job, coarse, chunksize=8)
    sys.stdout.write(f"{size} px: {len(jobs)} reduced, {len(coarse)} coarse -> {level_dir(size)}\n")


def _measure(path: Path) -> dict:
    """072's whole-shape measurements of a level's mask enlarged to the native size."""
    buffer = io.BytesIO()
    Image.fromarray(enlarge(load(path))).save(buffer, format="PNG", compress_level=1)
    scalars: dict[str, float] = {}
    buffer.seek(0)
    scalars.update({name: float(value) for name, value in analyze.measure(buffer).items()})
    buffer.seek(0)
    found = structure.measure(buffer)
    scalars.update({f"sc_{name}": float(value) for name, value in found.items()})
    return {"scalars": scalars, "items": {}}


def features(name: str, paths: list[Path], size: int) -> list[dict]:
    """The measurements of every path, cached by the file's bytes in
    ``features/<name>-L<size>-v<VERSION>.json``."""
    keys = [file_key(path) for path in paths]
    cache_path = OUT / "features" / f"{name}-L{size}-v{VERSION}.json"
    cache = read_json(cache_path) if cache_path.exists() else {}
    missing = [(key, path) for key, path in zip(keys, paths, strict=True) if key not in cache]
    if missing:
        found = parallel(_measure, [path for _, path in missing], chunksize=4)
        for (key, _), value in zip(missing, found, strict=True):
            cache[key] = value
        write_json(cache_path, cache)
    return [cache[key] for key in keys]


def real_paths(size: int) -> list[list[Path]]:
    return [[real_dir(size) / f"{i:04d}.png" for i in fold] for fold in load_folds()]


def set_lists(size: int, name: str) -> list[list[Path]]:
    return [set_paths(set_dir(size, name) / f"fold{k}") for k in range(len(load_folds()))]


def real_features(size: int) -> list[list[dict]]:
    return [features("real", paths, size) for paths in real_paths(size)]


def set_features(size: int, name: str) -> list[list[dict]]:
    return [features(name, paths, size) for paths in set_lists(size, name)]


def floor(size: int) -> None:
    """The band of the level's rows, and how each statistic's spread compares with the native."""
    real = real_features(size)
    band = register.bands(real, LEVEL_ROWS)
    path = register.save_band(band, f"band-{size}")
    native = [mask for fold in register.real_features() for mask in fold]
    reduced = [mask for fold in real for mask in fold]
    lines = [f"band of {len(reduced)} masks at {size} px -> {path}", ""]
    lines.append(f"{'statistic':24s}{'native sd':>11s}{'level sd':>10s}{'values':>8s}{'edge':>8s}")
    for stat in register.statistics(LEVEL_ROWS):
        here = register.stat_values(reduced, stat)
        there = register.stat_values(native, stat)
        lines.append(
            f"{stat.name:24s}{np.std(there):11.4g}{np.std(here):10.4g}"
            f"{len(np.unique(here)):8d}{band[stat.name]['upper']:8.3f}"
        )
    sys.stdout.write("\n".join(lines) + "\n")


def _small(path: Path) -> np.ndarray:
    return land(load(path))


def novelty(size: int, names: list[str]) -> dict:
    """Whole-mask overlaps at the level's size: every set's per fold against the owner's reduced
    masks of the other folds, and within the set; the owner's own unseen folds as ``real``."""
    from novelty import _overlaps

    every = {"real": real_paths(size)} | {name: set_lists(size, name) for name in names}
    smalls = {
        name: [np.stack([_small(path) for path in paths]) for paths in lists]
        for name, lists in every.items()
    }
    result = {}
    for name in every:
        whole, variety = [], []
        for k in range(len(smalls["real"])):
            train = np.concatenate([fold for j, fold in enumerate(smalls["real"]) if j != k])
            whole.append(_overlaps(smalls[name][k], train))
            variety.append(_overlaps(smalls[name][k], smalls[name][k], exclude_self=True))
        result[name] = {"whole": whole, "variety": np.concatenate(variety)}
    return result


def novelty_verdict(found: dict, real: dict) -> dict:
    """As ``novelty.judge`` for whole masks: the set's median overlap with a training mask and its
    variety no higher than the owner's unseen masks' upper quartile, and no more than
    ``COPY_SHARE`` of its masks nearer to a training mask than any unseen mask is."""
    from novelty import COPY_SHARE

    whole = np.concatenate(found["whole"])
    real_whole = np.concatenate(real["whole"])
    copy_level = float(real_whole.max())
    median = float(np.median(whole))
    copies = float((whole > copy_level).mean())
    variety = float(np.median(found["variety"]))
    return {
        "whole_median": median,
        "whole_over_real_max": copies,
        "variety_median": variety,
        "real_whole_median": float(np.median(real_whole)),
        "real_whole_max": copy_level,
        "real_variety_median": float(np.median(real["variety"])),
        "pass": bool(
            median <= float(np.percentile(real_whole, 75))
            and copies <= COPY_SHARE
            and variety <= float(np.percentile(real["variety"], 75))
        ),
    }


def regimes(
    features_set: list[list[dict]],
    features_real: list[list[dict]],
    whole_set: list[np.ndarray],
    whole_real: list[np.ndarray],
) -> dict:
    """Per regime: its share of the set's masks and of the owner's, and the median overlap of
    those masks with their nearest training mask."""
    result = {}
    for regime, test in REGIMES.items():
        entry = {}
        for label, found, whole in (
            ("set", features_set, whole_set),
            ("real", features_real, whole_real),
        ):
            flags, near = [], []
            for fold, overlaps in zip(found, whole, strict=True):
                for mask, overlap in zip(fold, overlaps, strict=False):
                    flags.append(bool(test(mask["scalars"])))
                    if flags[-1]:
                        near.append(float(overlap))
            entry[label] = {
                "share": float(np.mean(flags)),
                "masks": int(np.sum(flags)),
                "near_median": float(np.median(near)) if near else None,
            }
        result[regime] = entry
    return result


def classifier(size: int, name: str, device: str) -> dict:
    """The whole-mask classifier at the level's size, cached in ``levels/<SIZE>/classify.json``
    while the set's files and ``classify.VERSION`` are the same."""
    import classify

    cache_path = level_dir(size) / "classify.json"
    cache = read_json(cache_path) if cache_path.exists() else {}
    key = f"{fingerprint(set_dir(size, name))}-v{classify.VERSION}-L{VERSION}"
    if cache.get(name, {}).get("key") != key:
        test = classify.Test(f"whole{size}", "whole", size)
        found = classify.run(test, set_dir(size, name), device, real_dir(size))
        cache[name] = {"key": key, "result": found}
        write_json(cache_path, cache)
    return cache[name]["result"]


def judge(size: int, names: list[str]) -> None:
    import torch

    device = "cuda" if torch.cuda.is_available() else "cpu"
    real = real_features(size)
    band = read_json(OUT / "register" / f"band-{size}.json")
    found = novelty(size, names)
    for name in names:
        features_set = set_features(size, name)
        verdict = {
            "register": register.judge(features_set, real, band, LEVEL_ROWS),
            "novelty": novelty_verdict(found[name], found["real"]),
            "classifier": classifier(size, name, device),
            "regimes": regimes(features_set, real, found[name]["whole"], found["real"]["whole"]),
        }
        path = level_dir(size) / "report" / f"{name}.json"
        write_json(path, verdict)
        sys.stdout.write(f"{name} at {size} px: judged -> {path}\n")


def _judged(size: int) -> dict:
    folder = level_dir(size) / "report"
    return {path.stem: read_json(path) for path in sorted(folder.glob("*.json"))}


def gate(data: dict) -> list[str]:
    needed = {"copy", "noise", COARSE}
    if needed - set(data):
        return [f"baselines not all judged: {', '.join(sorted(needed - set(data)))}"]
    copy, noise, coarse = data["copy"], data["noise"], data[COARSE]
    floor_interval = copy["classifier"]["interval"]
    structure_row = "Subcontinents, necks, straits between them"

    def stable(found: dict, rows: tuple[str, ...] | None = None) -> bool:
        changed = found["register"]["changed_without_fold"]
        return not [row for row in changed if rows is None or row in rows]

    checks = {
        "copy fails novelty": not copy["novelty"]["pass"],
        "copy passes both rows": all(r["pass"] for r in copy["register"]["rows"].values()),
        "noise fails both rows": not any(r["pass"] for r in noise["register"]["rows"].values()),
        "noise fails the classifier": noise["classifier"]["accuracy"] > floor_interval[1],
        f"{COARSE} (necks and straits under 2 px lost) fails the row of subcontinents": not coarse[
            "register"
        ]["rows"][structure_row]["pass"],
        "these verdicts hold with any one fold left out": stable(copy)
        and stable(noise)
        and stable(coarse, (structure_row,)),
    }
    lines = [f"{name}: {'yes' if ok else 'NO'}" for name, ok in checks.items()]
    lines.append(f"**gate: {'passed' if all(checks.values()) else 'not passed'}**")
    return lines


def report() -> None:
    lines = ["# Harness at the coarse levels", ""]
    for size in LEVELS:
        data = _judged(size)
        if not data:
            continue
        names = list(data)
        floor_interval = data["copy"]["classifier"]["interval"] if "copy" in data else None
        lines += [f"## {size} px", "", "| Set | " + " | ".join(LEVEL_ROWS) + " | novelty | "]
        lines[-1] += "whole overlap (real) | variety (real) | classifier | regimes: set (real) |"
        lines.append("|---|" + "---|" * (len(LEVEL_ROWS) + 5))
        for name in names:
            found = data[name]
            cells = []
            for row in LEVEL_ROWS:
                verdict = found["register"]["rows"][row]
                ratio, stat = verdict["worst"]
                cells.append(f"{'pass' if verdict['pass'] else 'FAIL'} {ratio:.2f} ({stat})")
            n = found["novelty"]
            accuracy = found["classifier"]["accuracy"]
            mark = ""
            if floor_interval is not None and name != "copy":
                mark = " pass" if accuracy <= floor_interval[1] else " FAIL"
            share = ", ".join(
                f"{regime} {entry['set']['share']:.2f} ({entry['real']['share']:.2f})"
                for regime, entry in found["regimes"].items()
            )
            changed = found["register"]["changed_without_fold"]
            note = f" (changes without a fold: {', '.join(changed)})" if changed else ""
            lines.append(
                f"| {name}{note} | "
                + " | ".join(cells)
                + f" | {'pass' if n['pass'] else 'FAIL'} | "
                f"{n['whole_median']:.3f} ({n['real_whole_median']:.3f}) | "
                f"{n['variety_median']:.3f} ({n['real_variety_median']:.3f}) | "
                f"{accuracy:.3f}{mark} | {share} |"
            )
        lines += ["", f"Gate of the {size} px harness:", ""]
        lines += [f"- {line}" for line in gate(data)]
        lines.append("")
    path = OUT / "levels.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    sys.stdout.write("\n".join(lines) + f"\n-> {path}\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", maxsplit=1)[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("reduce", "floor"):
        commands.add_parser(command).add_argument("size", type=int, choices=LEVELS)
    judged = commands.add_parser("judge")
    judged.add_argument("size", type=int, choices=LEVELS)
    judged.add_argument("names", nargs="+")
    commands.add_parser("report")
    arguments = parser.parse_args()
    if arguments.command == "reduce":
        build(arguments.size)
    elif arguments.command == "floor":
        floor(arguments.size)
    elif arguments.command == "judge":
        judge(arguments.size, arguments.names)
    else:
        report()


if __name__ == "__main__":
    main()
