"""The learning curve: judge the sampled sets of every run and write the table.

    C="env OMP_NUM_THREADS=1 nice -n 10 local_data/fantasy-env/bin/python \
       experiments/074-fantasy-learning-curve/curve.py"
    $C judge SIZE NAME...    # the level harness (073 levels.py) and the memorisation check
    $C sheet SIZE NAME       # a picture of the set's first masks beside the owner's, to look at
    $C genuine SIZE          # where genuine new masks of known families lie against the copy line
    $C report                # local_data/fantasy-curve/curve.md

A set is named ``<kind>-n<count>-s<step>k`` (``train.py``). Besides the level harness's verdicts
(whole-shape rows, whole-mask novelty against all training folds, the classifier, the regimes),
``judge`` measures **memorisation** directly: each generated mask's best overlap (at the level's
size, best of the eight turns and mirrors) with the masks its own network trained on (the first
*count* of ``subsets.json``), against the owner's unseen masks' best overlap with those same
masks. A network that copies its training masks lies far above them; a network that has learned
the kind lies where unseen masks do.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from subsets import Upto, training_ids
from train import COUNTS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "073-fantasy-harness"))
import levels
from common import REPO, land, load, read_json, write_json
from folds import load_folds

CURVE = REPO / "local_data" / "fantasy-curve"
# An overlap this high with one training mask is a near copy at the level's size.
NEAR = 0.8
NAME = re.compile(r"(?P<kind>[a-z0-9]+)-n(?P<count>\w+)-s(?P<step>\d+)k$")


def _stack(paths: list[Path]) -> np.ndarray:
    return np.stack([land(load(path)) for path in paths])


def memorisation(size: int, name: str) -> dict:
    """Best overlap of each mask with its network's own training masks, the set's and the owner's
    unseen masks', per fold pooled."""
    from novelty import _overlaps

    count = COUNTS[NAME.match(name)["count"]]
    found, real = [], []
    sets = levels.set_lists(size, name)
    unseen = levels.real_paths(size)
    for k in range(len(load_folds())):
        ids = training_ids(k, count)
        train = _stack([levels.real_dir(size) / f"{i:04d}.png" for i in ids])
        found.append(_overlaps(_stack(sets[k][: len(unseen[k])]), train))
        real.append(_overlaps(_stack(unseen[k]), train))
    found_all, real_all = np.concatenate(found), np.concatenate(real)
    return {
        "median": float(np.median(found_all)),
        "real_median": float(np.median(real_all)),
        "real_max": float(real_all.max()),
        "over_real_max": float((found_all > real_all.max()).mean()),
        "over_0_8": float((found_all > NEAR).mean()),
        "real_over_0_8": float((real_all > NEAR).mean()),
    }


def _apart(masks: np.ndarray) -> np.ndarray:
    """Best overlap of each mask with any other of ``masks`` over the eight turns and mirrors,
    itself excluded in every turn (a nearly symmetric mask would find itself turned), on the CPU."""
    import torch
    from common import d4

    ref = torch.from_numpy(masks.reshape(len(masks), -1)).float()
    area = ref.sum(dim=1)
    best = torch.zeros(len(masks))
    for index in range(8):
        turned = np.stack([d4(mask, index) for mask in masks]).reshape(len(masks), -1)
        query = torch.from_numpy(np.ascontiguousarray(turned)).float()
        inter = query @ ref.T
        iou = inter / (query.sum(dim=1, keepdim=True) + area[None] - inter).clamp(min=1)
        iou.fill_diagonal_(0)
        best = torch.maximum(best, iou.max(dim=1).values)
    return best.numpy()


def genuine(size: int) -> dict:
    """Where a genuine new mask of a known family lies against the copy line of ``memorisation``.

    The folds hold out whole prompt families, so the unseen masks that draw the line are of other
    families. Here each owner's mask of a training subset is taken against the rest of it, as a
    new mask of one of its families would be; the share above the line is what a generator that
    makes new masks of the training families, and copies none, would show."""
    from novelty import _overlaps

    unseen = levels.real_paths(size)
    result = {}
    for count in ("100", "200", "400", "all", "plus"):
        apart, real = [], []
        for k in range(len(load_folds())):
            ids = training_ids(k, COUNTS[count])
            train = _stack([levels.real_dir(size) / f"{i:04d}.png" for i in ids])
            apart.append(_apart(train))
            real.append(_overlaps(_stack(unseen[k]), train))
        apart_all, real_all = np.concatenate(apart), np.concatenate(real)
        result[count] = {
            "line": float(real_all.max()),
            "median": float(np.median(apart_all)),
            "real_median": float(np.median(real_all)),
            "over_line": float((apart_all > real_all.max()).mean()),
            "masks": len(apart_all),
        }
        entry = result[count]
        sys.stdout.write(
            f"n{count}: owner's training masks apart {entry['median']:.3f} "
            f"(unseen {entry['real_median']:.3f}), over the line {entry['over_line']:.1%}\n"
        )
    write_json(CURVE / f"genuine-{size}.json", result)
    return result


def judge(size: int, names: list[str]) -> None:
    levels.judge(size, names)
    for name in names:
        path = levels.level_dir(size) / "report" / f"{name}.json"
        verdict = read_json(path)
        verdict["memorisation"] = memorisation(size, name)
        write_json(path, verdict)
        m = verdict["memorisation"]
        sys.stdout.write(
            f"{name}: own training overlap {m['median']:.3f} (unseen {m['real_median']:.3f}), "
            f"over unseen max {m['over_real_max']:.1%}\n"
        )


def sheet(size: int, name: str, count: int = 24) -> Path:
    """The set's first masks of fold 0 over the owner's unseen masks of fold 0, enlarged to 128."""
    scale = max(1, 128 // size)
    ours = sorted((levels.set_dir(size, name) / "fold0").glob("*.png"))[:count]
    theirs = levels.real_paths(size)[0][:count]
    rows = []
    for paths in (
        ours[: count // 2],
        ours[count // 2 :],
        theirs[: count // 2],
        theirs[count // 2 :],
    ):
        tiles = [np.kron(load(path), np.ones((scale, scale), np.uint8)) for path in paths]
        gap = np.full((size * scale, 4), 96, np.uint8)
        rows.append(np.concatenate([part for tile in tiles for part in (tile, gap)], axis=1))
    picture = np.concatenate(
        [part for row in rows for part in (row, np.full((4, row.shape[1]), 96, np.uint8))]
    )
    path = CURVE / "sheets" / f"{name}.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(picture).save(path)
    sys.stdout.write(f"{path}\n")
    return path


def _order(name: str) -> tuple:
    match = NAME.match(name)
    if match is None:
        return (name, 0, 0)
    count = COUNTS[match["count"]]
    if isinstance(count, Upto):
        size = 10_000 + count.batch
    else:
        size = count[1] - count[0] if isinstance(count, tuple) else count
    return (match["kind"], size, int(match["step"]))


def twins(size: int, first: str, second: str) -> dict:
    """Two networks trained on disjoint masks, sampled from the same noise: how alike their masks
    are, mask by mask, against masks of different noise and against each one's nearest own
    training mask. Networks that learned the kind make nearly the same mask from the same noise;
    networks that memorised make their own training masks (Kadkhodaie et al., 2024)."""
    from novelty import _overlaps

    result: dict[str, list[float]] = {"same_noise": [], "other_noise": [], "own_training": []}
    for k in range(len(load_folds())):
        paths = [levels.set_dir(size, name) / f"fold{k}" for name in (first, second)]
        if not all(path.is_dir() for path in paths):
            continue
        one, two = (_stack(sorted(path.glob("*.png"))) for path in paths)
        count = min(len(one), len(two))
        one, two = one[:count], two[:count]
        flat = lambda masks: masks.reshape(len(masks), -1).astype(np.float64)  # noqa: E731
        inter = flat(one) @ flat(two).T
        union = flat(one).sum(1)[:, None] + flat(two).sum(1)[None] - inter
        iou = inter / np.maximum(union, 1)
        result["same_noise"] += np.diag(iou).tolist()
        result["other_noise"] += iou[~np.eye(count, dtype=bool)].tolist()
        ids = training_ids(k, COUNTS[NAME.match(first)["count"]])
        train = _stack([levels.real_dir(size) / f"{i:04d}.png" for i in ids])
        result["own_training"] += _overlaps(one, train).tolist()
    summary = {name: float(np.median(values)) for name, values in result.items() if values}
    summary["masks"] = len(result["same_noise"])
    path = CURVE / "twins" / f"{first}+{second}.json"
    write_json(path, summary)
    sys.stdout.write(f"{first} and {second}: {summary} -> {path}\n")
    return summary


def report() -> None:
    lines = ["# Learning curve of the coarse levels", ""]
    for size in levels.LEVELS:
        folder = levels.level_dir(size) / "report"
        judged = {path.stem: read_json(path) for path in folder.glob("*.json")}
        runs = sorted((name for name in judged if NAME.match(name)), key=_order)
        if not runs:
            continue
        floor = judged["copy"]["classifier"]["interval"][1] if "copy" in judged else None
        lines += [f"## {size} px", ""]
        lines += [
            (
                "| Set | land and frame | subcontinents | novelty: overlap (unseen) | own training "
                "overlap (unseen), over unseen max | variety (unseen) | classifier | fragmented, "
                "scattered, two inland seas (owner's) |"
            ),
            "|---|---|---|---|---|---|---|---|",
        ]
        for name in runs:
            found = judged[name]
            cells = []
            for row in levels.LEVEL_ROWS:
                verdict = found["register"]["rows"][row]
                ratio, stat = verdict["worst"]
                cells.append(f"{'pass' if verdict['pass'] else 'FAIL'} {ratio:.2f} ({stat})")
            n = found["novelty"]
            m = found.get("memorisation")
            own = (
                f"{m['median']:.3f} ({m['real_median']:.3f}), {m['over_real_max']:.0%}"
                if m
                else "-"
            )
            accuracy = found["classifier"]["accuracy"]
            mark = "" if floor is None else (" pass" if accuracy <= floor else " FAIL")
            regimes = ", ".join(
                f"{entry['set']['share']:.2f} ({entry['real']['share']:.2f})"
                for entry in found["regimes"].values()
            )
            changed = found["register"]["changed_without_fold"]
            note = f" (changes without a fold: {', '.join(changed)})" if changed else ""
            lines.append(
                f"| {name}{note} | {cells[0]} | {cells[1]} | "
                f"{'pass' if n['pass'] else 'FAIL'} {n['whole_median']:.3f} "
                f"({n['real_whole_median']:.3f}) | {own} | {n['variety_median']:.3f} "
                f"({n['real_variety_median']:.3f}) | {accuracy:.3f}{mark} | {regimes} |"
            )
        lines.append("")
    path = CURVE / "curve.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    sys.stdout.write("\n".join(lines) + f"\n-> {path}\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", maxsplit=1)[0])
    commands = parser.add_subparsers(dest="command", required=True)
    judged = commands.add_parser("judge")
    judged.add_argument("size", type=int, choices=levels.LEVELS)
    judged.add_argument("names", nargs="+")
    sheeted = commands.add_parser("sheet")
    sheeted.add_argument("size", type=int, choices=levels.LEVELS)
    sheeted.add_argument("name")
    twinned = commands.add_parser("twins")
    twinned.add_argument("size", type=int, choices=levels.LEVELS)
    twinned.add_argument("first")
    twinned.add_argument("second")
    genuined = commands.add_parser("genuine")
    genuined.add_argument("size", type=int, choices=levels.LEVELS)
    commands.add_parser("report")
    arguments = parser.parse_args()
    if arguments.command == "judge":
        judge(arguments.size, arguments.names)
    elif arguments.command == "genuine":
        genuine(arguments.size)
    elif arguments.command == "sheet":
        sheet(arguments.size, arguments.name)
    elif arguments.command == "twins":
        twins(arguments.size, arguments.first, arguments.second)
    else:
        report()


if __name__ == "__main__":
    main()
