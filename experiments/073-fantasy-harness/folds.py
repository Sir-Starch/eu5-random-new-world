"""Split the owner's masks into five folds by prompt family and write ``folds.json``.

    local_data/fantasy-env/bin/python experiments/073-fantasy-harness/folds.py

Masks of one prompt look alike in character, so a verdict on a generator is only honest when the
masks it is judged against come from prompts it never saw. Every family goes whole to one fold:
families by size, largest first, each to the fold with the fewest masks so far (ties to the lower
fold), so the folds hold nearly equal counts. For fold *k* a generator trains on the other four
and is judged against fold *k*. The file is tracked, so the folds stay fixed when masks are added:
a new family goes to the smallest fold and the old ones keep their place.
"""

from __future__ import annotations

import sys

from common import FOLDS, manifest, read_json, write_json

COUNT = 5


def assign() -> dict[str, object]:
    data = manifest()
    sizes: dict[int, int] = {}
    for entry in data["masks"]:
        sizes[entry["family"]] = sizes.get(entry["family"], 0) + 1
    previous = read_json(FOLDS)["family_fold"] if FOLDS.exists() else {}
    family_fold = {int(family): int(fold) for family, fold in previous.items()}
    counts = [0] * COUNT
    for family, fold in family_fold.items():
        counts[fold] += sizes.get(family, 0)
    for family in sorted(sizes, key=lambda item: (-sizes[item], item)):
        if family in family_fold:
            continue
        fold = min(range(COUNT), key=lambda index: (counts[index], index))
        family_fold[family] = fold
        counts[fold] += sizes[family]
    folds = [[] for _ in range(COUNT)]
    for entry in data["masks"]:
        folds[family_fold[entry["family"]]].append(entry["id"])
    return {
        "about": "Five folds of the fantasy masks by prompt family (experiment 073).",
        "family_fold": {str(family): fold for family, fold in sorted(family_fold.items())},
        "folds": folds,
    }


def load_folds() -> list[list[int]]:
    return [list(fold) for fold in read_json(FOLDS)["folds"]]


def main() -> None:
    result = assign()
    write_json(FOLDS, result)
    sizes = [len(fold) for fold in result["folds"]]
    families = [sum(1 for fold in result["family_fold"].values() if fold == k) for k in range(5)]
    sys.stdout.write(f"folds: masks {sizes}, families {families} -> {FOLDS}\n")


if __name__ == "__main__":
    main()
