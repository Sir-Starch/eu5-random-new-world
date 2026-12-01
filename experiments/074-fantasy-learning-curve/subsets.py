"""Nested training subsets of each fold, stratified over prompt families: ``subsets.json``.

    local_data/fantasy-env/bin/python experiments/074-fantasy-learning-curve/subsets.py

For fold *k* the training part is the owner's masks of the other four folds (about 460). They are
put in one order per fold, and a run on *N* masks takes the first *N*: so 100 lie inside 200, 200
inside 400 and 400 inside all, and the curve measures more masks, not other masks. The order
interleaves the families: each family's masks are shuffled, the *j*-th of a family of *n* gets the
key ``(j + u) / n`` with one random ``u`` per family, and the masks are sorted by key, so any first
*N* hold each family in about its share of the training part. The file is tracked and fixed.

The owner's masks come in batches (experiment 072). Each batch's training masks are ordered among
themselves and follow the earlier batches' (``batch_ends``: where each batch ends in a fold's
order). A new batch therefore leaves every earlier subset, and every network trained on one, as it
was: ``Upto(1)`` is the whole training part of the first batch's 574 masks, which the curve calls
``all``.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "073-fantasy-harness"))
from common import manifest, read_json, write_json
from folds import load_folds

SUBSETS = HERE / "subsets.json"
SEED = 7401


@dataclass(frozen=True)
class Upto:
    """The whole training part of the owner's first ``batch`` batches."""

    batch: int


def interleaved(ids: list[int], family: dict[int, int], rng: np.random.Generator) -> list[int]:
    keys: dict[int, float] = {}
    members: dict[int, list[int]] = {}
    for mask_id in ids:
        members.setdefault(family[mask_id], []).append(mask_id)
    for group in members.values():
        order = rng.permutation(group).tolist()
        offset = float(rng.random())
        for j, mask_id in enumerate(order):
            keys[mask_id] = (j + offset) / len(order)
    return sorted(ids, key=lambda mask_id: (keys[mask_id], mask_id))


def training_order(fold: int) -> list[int]:
    """The training masks of ``fold`` in the fixed order of ``subsets.json``."""
    return list(read_json(SUBSETS)["order"][fold])


def training_ids(fold: int, count: int | tuple[int, int] | Upto) -> list[int]:
    """The first ``count`` training masks of ``fold``, those from position ``count[0]`` up to
    ``count[1]`` (a subset disjoint from the first ``count[0]``), or all those of the first
    ``count.batch`` batches."""
    order = training_order(fold)
    if isinstance(count, Upto):
        return order[: read_json(SUBSETS)["batch_ends"][fold][count.batch - 1]]
    if isinstance(count, tuple):
        return order[count[0] : count[1]]
    return order[:count]


def orders() -> tuple[list[list[int]], list[list[int]]]:
    """Per fold, the order of its training masks and where each batch ends in it. A batch's masks
    are interleaved with one generator per batch (the first batch's is the seed itself, as before
    there were batches), so the result does not depend on when the batches arrived."""
    masks = manifest()["masks"]
    family = {entry["id"]: entry["family"] for entry in masks}
    batch = {entry["id"]: entry.get("batch", 1) for entry in masks}
    folds = load_folds()
    order: list[list[int]] = [[] for _ in folds]
    ends: list[list[int]] = [[] for _ in folds]
    for number in range(1, max(batch.values()) + 1):
        rng = np.random.default_rng(SEED if number == 1 else [SEED, number])
        for k in range(len(folds)):
            ids = [i for j, fold in enumerate(folds) if j != k for i in fold if batch[i] == number]
            order[k] += interleaved(ids, family, rng)
            ends[k].append(len(order[k]))
    return order, ends


def main() -> None:
    family = {entry["id"]: entry["family"] for entry in manifest()["masks"]}
    order, ends = orders()
    if SUBSETS.exists():
        previous = read_json(SUBSETS)
        for k, kept in enumerate(previous["order"]):
            if order[k][: len(kept)] != kept:
                message = f"fold {k}: the earlier batches' order changed; subsets.json is fixed"
                raise SystemExit(message)
    write_json(
        SUBSETS,
        {
            "about": "Per fold, its training masks (the other folds) in the order whose first N "
            "make a run on N masks, batch after batch (experiment 074, subsets.py).",
            "seed": SEED,
            "batch_ends": ends,
            "order": order,
        },
    )
    for k, ids in enumerate(order):
        counts = (100, 200, 400, *ends[k])
        families = [len({family[i] for i in ids[:count]}) for count in counts]
        sys.stdout.write(
            f"fold {k}: {len(ids)} masks, batches end at {ends[k]}; families in the first "
            f"{'/'.join(map(str, counts))}: {families}\n"
        )


if __name__ == "__main__":
    main()
