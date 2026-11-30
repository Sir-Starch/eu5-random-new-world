"""Nested training subsets of each fold, stratified over prompt families: ``subsets.json``.

    local_data/fantasy-env/bin/python experiments/074-fantasy-learning-curve/subsets.py

For fold *k* the training part is the owner's masks of the other four folds (about 460). They are
put in one order per fold, and a run on *N* masks takes the first *N*: so 100 lie inside 200, 200
inside 400 and 400 inside all, and the curve measures more masks, not other masks. The order
interleaves the families: each family's masks are shuffled, the *j*-th of a family of *n* gets the
key ``(j + u) / n`` with one random ``u`` per family, and the masks are sorted by key, so any first
*N* hold each family in about its share of the training part. The file is tracked and fixed.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "073-fantasy-harness"))
from common import manifest, read_json, write_json
from folds import load_folds

SUBSETS = HERE / "subsets.json"
SEED = 7401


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


def training_ids(fold: int, count: int | tuple[int, int] | None) -> list[int]:
    """The first ``count`` training masks of ``fold`` (all of them for None), or those from
    position ``count[0]`` up to ``count[1]``: a subset disjoint from the first ``count[0]``."""
    order = training_order(fold)
    if count is None:
        return order
    if isinstance(count, tuple):
        return order[count[0] : count[1]]
    return order[:count]


def main() -> None:
    family = {entry["id"]: entry["family"] for entry in manifest()["masks"]}
    folds = load_folds()
    rng = np.random.default_rng(SEED)
    order = []
    for k in range(len(folds)):
        ids = [mask_id for j, fold in enumerate(folds) if j != k for mask_id in fold]
        order.append(interleaved(ids, family, rng))
    write_json(
        SUBSETS,
        {
            "about": "Per fold, its training masks (the other folds) in the order whose first N "
            "make a run on N masks (experiment 074, subsets.py).",
            "seed": SEED,
            "order": order,
        },
    )
    for k, ids in enumerate(order):
        families = [len({family[i] for i in ids[:count]}) for count in (100, 200, 400, len(ids))]
        sys.stdout.write(f"fold {k}: {len(ids)} masks; families in 100/200/400/all {families}\n")


if __name__ == "__main__":
    main()
