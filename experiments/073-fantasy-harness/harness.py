"""The fantasy-mask harness: judge a set of masks against the owner's, and check phase 1's gate.

    H="env OMP_NUM_THREADS=1 nice -n 10 local_data/fantasy-env/bin/python \
       experiments/073-fantasy-harness/harness.py"
    $H floor               # the owner's masks: features, the register's bands
    $H judge NAME [NAME]   # register, novelty and classifiers for local_data/.../sets/NAME
    $H judge --register NAME [NAME]   # the register again, novelty and classifiers kept
    $H probe               # the fjord row's probes, register only, into report/probes/
    $H report              # report.md of every judged set, and the gate of phase 1

A set to judge is ``local_data/fantasy-harness/sets/<NAME>/fold<k>/*.png``: per fold *k*, at least
as many masks as fold *k* holds, from a generator trained without fold *k* (``folds.json``). The
baselines (``baselines.py``) are sets of this kind. See ``README.md`` beside this file.
"""

from __future__ import annotations

import argparse
import sys

from common import OUT, read_json, write_json

REPORT = OUT / "report"
PROBES = REPORT / "probes"
FJORD_ROW = "Fjord trees (branching sea inlets)"
# The probes of the fjord row: the owner's unseen masks with their sea narrower than 16 px filled
# (defjord) or narrower than 6 px (detwig, the twigs of 64/17); and a mix (debranched) in which
# a share of each fold's masks lose their fjord trees, as when defjord fills them, while every mask
# keeps its channel length and wider networks: a set with the owner's channels but too few trees.
FILLED_PROBES = ("defjord", "detwig")
DEBRANCHED = (
    "sea_r3_trees",
    "sea_r8_trees",
    "motif_256_20",
    "motif_128_20",
    "motif_64_17",
    "sea_r8_tips",
    "sea_r8_order",
    "sea_r8_fork_angle",
)
DEBRANCHED_SHARE = 0.5
DEBRANCHED_SEED = 11
# What phase 1's gate asks of each baseline: which verdicts must fail and which must pass.
WHOLE_SHAPE_ROWS = ("Whole land and frame", "Subcontinents, necks, straits between them")
# Rows of detail under about 4 px. The fjord trees are not one: their branching lives at 4 to 35 px
# and keeps its numbers when the detail under 4 px is lost; the lobed walls of all sea channels
# (fjords' and cracks') are measured in the row of winding cracks.
DETAIL_ROWS = (
    "Coast texture",
    "Land tendrils and spits",
    "Curls, spirals, hooks",
    "Winding sea cracks and fingers",
)
EDGE_ROW = "Edge ramp"
# A band edge that moves more than this when one fold is left out is listed in the report.
FAMILY_SPREAD = 0.15


def floor() -> None:
    import register

    real = register.real_features()
    path = register.save_band(register.bands(real))
    sys.stdout.write(f"band of {sum(len(fold) for fold in real)} masks -> {path}\n")


def judge(names: list[str], *, register_only: bool = False) -> None:
    import register

    real = register.real_features()
    band = read_json(OUT / "register" / "band.json")
    if register_only:
        for name in names:
            path = REPORT / f"{name}.json"
            verdict = register.judge(register.set_features(name, OUT / "sets" / name), real, band)
            write_json(path, {**read_json(path), "register": verdict})
            sys.stdout.write(f"{name}: register judged again -> {path}\n")
        return
    import classify
    import novelty
    import torch

    found = novelty.measure({name: novelty.set_lists(OUT / "sets" / name) for name in names})
    novel = novelty.judge(found)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    for name in names:
        verdict = register.judge(register.set_features(name, OUT / "sets" / name), real, band)
        tests = _classifiers(name, classify, device)
        write_json(
            REPORT / f"{name}.json",
            {"register": verdict, "novelty": novel[name], "classifiers": tests},
        )
        sys.stdout.write(f"{name}: judged -> {REPORT / f'{name}.json'}\n")
    write_json(REPORT / "novelty-reference.json", novel["reference"])


def debranched(real: list[list[dict]], filled: list[list[dict]], share: float) -> list[list[dict]]:
    """The owner's masks per fold, a ``share`` of which take ``DEBRANCHED`` from ``filled``."""
    import numpy as np

    rng = np.random.default_rng(DEBRANCHED_SEED)
    result = []
    for fold, other in zip(real, filled, strict=True):
        chosen = set(rng.choice(len(fold), round(share * len(fold)), replace=False).tolist())
        masks = []
        for n, mask in enumerate(fold):
            if n not in chosen:
                masks.append(mask)
                continue
            scalars, items = dict(mask["scalars"]), dict(mask["items"])
            for name in DEBRANCHED:
                if name in scalars:
                    scalars[name] = other[n]["scalars"][name]
                else:
                    items[name] = other[n]["items"].get(name, [])
            masks.append({**mask, "scalars": scalars, "items": items})
        result.append(masks)
    return result


def probe() -> None:
    import register

    real = register.real_features()
    band = read_json(OUT / "register" / "band.json")
    sets = {name: register.set_features(name, OUT / "sets" / name) for name in FILLED_PROBES}
    sets["debranched"] = debranched(real, sets["defjord"], DEBRANCHED_SHARE)
    for name, features in sets.items():
        verdict = register.judge(features, real, band)
        write_json(PROBES / f"{name}.json", {"register": verdict})
        row = verdict["rows"][FJORD_ROW]
        sys.stdout.write(
            f"{name}: fjord row {'pass' if row['pass'] else 'FAIL'} {row['worst'][0]:.2f} "
            f"({row['worst'][1]}) -> {PROBES / f'{name}.json'}\n"
        )


def _classifiers(name: str, classify: object, device: str) -> dict:
    """The classifier tests of a set: from ``classify.json`` when it holds this very set."""
    cache_path = OUT / "classify.json"
    cache = read_json(cache_path) if cache_path.exists() else {}
    key = classify.cache_key(name)
    if cache.get(name, {}).get("fingerprint") != key:
        cache[name] = {"fingerprint": key}
    for test in classify.TESTS:
        if test.name not in cache[name]:
            cache[name][test.name] = classify.run(test, OUT / "sets" / name, device)
            write_json(cache_path, cache)
    return {test.name: cache[name][test.name] for test in classify.TESTS}


def _classifier_pass(test: dict, floor_test: dict) -> bool:
    return test["accuracy"] <= floor_test["interval"][1]


def report() -> None:
    sets = sorted(path.stem for path in REPORT.glob("*.json") if path.stem != "novelty-reference")
    data = {name: read_json(REPORT / f"{name}.json") for name in sets}
    lines = ["# Fantasy-mask harness report", ""]
    if not data:
        sys.stdout.write("nothing judged yet\n")
        return
    floor_tests = data["copy"]["classifiers"] if "copy" in data else None
    rows = list(next(iter(data.values()))["register"]["rows"])
    lines += ["## Register (worst statistic / band edge; pass at 1.0 or less)", ""]
    lines += ["| Row | " + " | ".join(sets) + " |", "|---|" + "---|" * len(sets)]
    for row in rows:
        cells = []
        for name in sets:
            found = data[name]["register"]["rows"][row]
            ratio, stat = found["worst"]
            cells.append(f"{'pass' if found['pass'] else 'FAIL'} {ratio:.2f} ({stat})")
        lines.append(f"| {row} | " + " | ".join(cells) + " |")
    lines.append(
        "| *verdicts changed with one fold left out* | "
        + " | ".join(
            ", ".join(data[name]["register"]["changed_without_fold"]) or "none" for name in sets
        )
        + " |"
    )
    lines += ["", "## Novelty", ""]
    lines += ["| Set | whole median | over real max | patch near share | variety | verdict |"]
    lines += ["|---|---|---|---|---|---|"]
    for name in sets:
        n = data[name]["novelty"]
        lines.append(
            f"| {name} | {n['whole_median']:.3f} | {n['whole_over_real_max']:.3f} | "
            f"{n['patch_near_share']:.3f} | {n['variety_median']:.3f} | "
            f"{'pass' if n['pass'] else 'FAIL'} |"
        )
    lines += [
        "",
        "## Classifiers (accuracy against unseen real masks; 0.5 = chance)",
        "",
    ]
    tests = list(next(iter(data.values()))["classifiers"])
    lines += ["| Set | " + " | ".join(tests) + " |", "|---|" + "---|" * len(tests)]
    for name in sets:
        cells = []
        for test in tests:
            found = data[name]["classifiers"][test]
            mark = ""
            if floor_tests is not None and name != "copy":
                mark = " pass" if _classifier_pass(found, floor_tests[test]) else " FAIL"
            cells.append(f"{found['accuracy']:.3f}{mark}")
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    probes = _probes()
    if probes:
        lines += ["", "## Probes of the fjord row (register only)", ""]
        lines += ["| Probe | Fjord row | Row with one fold left out |", "|---|---|---|"]
        for name, found in probes.items():
            row = found["register"]["rows"][FJORD_ROW]
            stable = FJORD_ROW not in found["register"]["changed_without_fold"]
            lines.append(
                f"| {name} | {'pass' if row['pass'] else 'FAIL'} {row['worst'][0]:.2f} "
                f"({row['worst'][1]}) | {'same' if stable else 'changes'} |"
            )
    lines += ["", "## Gate of phase 1", ""]
    for line in gate(data):
        lines.append(f"- {line}")
    path = OUT / "report.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    sys.stdout.write("\n".join(lines) + f"\n\n-> {path}\n")


def _probes() -> dict:
    names = [*FILLED_PROBES, "debranched"]
    return {
        name: read_json(PROBES / f"{name}.json")
        for name in names
        if (PROBES / f"{name}.json").exists()
    }


def _stable(found: dict, rows: tuple[str, ...] | None = None) -> bool:
    """Whether the set's verdicts on ``rows`` (all rows if None) hold with any fold left out."""
    changed = found["register"]["changed_without_fold"]
    return not [row for row in changed if rows is None or row in rows]


def gate(data: dict) -> list[str]:
    band = read_json(OUT / "register" / "band.json")
    moving = sorted(
        (
            (value["spread"], name)
            for name, value in band.items()
            if value["spread"] > FAMILY_SPREAD
        ),
        reverse=True,
    )
    lines = [
        f"band edges moving more than {FAMILY_SPREAD:.0%} when one fold is left out: "
        f"{len(moving)} of {len(band)} statistics"
        + (
            " (" + ", ".join(f"{name} {spread:.0%}" for spread, name in moving[:8]) + ")"
            if moving
            else ""
        )
    ]
    needed = {"copy", "noise", "detail", "edge"}
    if needed - set(data):
        return [*lines, f"baselines not all judged: {', '.join(sorted(needed - set(data)))}"]
    copy, noise, detail, edge = data["copy"], data["noise"], data["detail"], data["edge"]
    floor_tests = copy["classifiers"]
    rows = copy["register"]["rows"]
    shape_rows = tuple(row for row in rows if row != EDGE_ROW)

    def passes(found: dict, test: str) -> bool:
        return _classifier_pass(found["classifiers"][test], floor_tests[test])

    checks = {
        "copy fails novelty": not copy["novelty"]["pass"],
        "copy passes every register row": all(r["pass"] for r in rows.values()),
        "noise fails every register row": not any(
            r["pass"] for r in noise["register"]["rows"].values()
        ),
        "noise fails every classifier": not any(passes(noise, test) for test in floor_tests),
        "detail passes the whole-shape rows": all(
            detail["register"]["rows"][row]["pass"] for row in WHOLE_SHAPE_ROWS
        ),
        "detail fails the detail rows": not any(
            detail["register"]["rows"][row]["pass"] for row in DETAIL_ROWS
        ),
        "detail fails the 64 px patch classifier": not passes(detail, "patch64"),
        "detail passes novelty": detail["novelty"]["pass"],
        "edge (only the grey redrawn) passes every row but the edge row": all(
            edge["register"]["rows"][row]["pass"] for row in shape_rows
        ),
        "these verdicts hold with any one fold left out": _stable(copy)
        and _stable(noise)
        and _stable(detail, WHOLE_SHAPE_ROWS + DETAIL_ROWS)
        and _stable(edge, shape_rows),
    }
    probes = _probes()
    for name, what in (
        ("defjord", "sea narrower than 16 px filled"),
        ("detwig", "sea narrower than 6 px filled"),
        ("debranched", f"fjord trees lost in {DEBRANCHED_SHARE:.0%} of the masks, channels kept"),
    ):
        found = probes.get(name)
        checks[f"{name} ({what}) fails the fjord row, with any fold left out too"] = (
            found is not None
            and not found["register"]["rows"][FJORD_ROW]["pass"]
            and _stable(found, (FJORD_ROW,))
        )
    lines += [f"{name}: {'yes' if ok else 'NO'}" for name, ok in checks.items()]
    lines.append(f"**gate: {'passed' if all(checks.values()) else 'not passed'}**")
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", maxsplit=1)[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("floor")
    judged = commands.add_parser("judge")
    judged.add_argument("--register", action="store_true", help="keep novelty and classifiers")
    judged.add_argument("names", nargs="+")
    commands.add_parser("probe")
    commands.add_parser("report")
    arguments = parser.parse_args()
    if arguments.command == "floor":
        floor()
    elif arguments.command == "judge":
        judge(arguments.names, register_only=arguments.register)
    elif arguments.command == "probe":
        probe()
    else:
        report()


if __name__ == "__main__":
    main()
