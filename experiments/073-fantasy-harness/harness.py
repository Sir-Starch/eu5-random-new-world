"""The fantasy-mask harness: judge a set of masks against the owner's, and check phase 1's gate.

    H="env OMP_NUM_THREADS=1 nice -n 10 local_data/fantasy-env/bin/python \
       experiments/073-fantasy-harness/harness.py"
    $H floor               # the owner's masks: features, the register's bands
    $H judge NAME [NAME]   # register, novelty and classifiers for local_data/.../sets/NAME
    $H report              # report.md of every judged set, and the gate of phase 1

A set to judge is ``local_data/fantasy-harness/sets/<NAME>/fold<k>/*.png``: per fold *k*, at least
as many masks as fold *k* holds, from a generator trained without fold *k* (``folds.json``). The
baselines (``baselines.py``) are sets of this kind. See ``README.md`` beside this file.
"""

from __future__ import annotations

import argparse
import sys

from common import OUT, fingerprint, read_json, write_json

REPORT = OUT / "report"
# What phase 1's gate asks of each baseline: which verdicts must fail and which must pass.
WHOLE_SHAPE_ROWS = ("Whole land and frame", "Subcontinents, necks, straits between them")
DETAIL_ROWS = (
    "Coast texture",
    "Land tendrils and spits",
    "Curls, spirals, hooks",
    "Branching inlets",
)
STABLE_HALVES = 0.15


def floor() -> None:
    import register

    real = register.real_features()
    path = register.save_band(register.bands(real))
    sys.stdout.write(f"band of {sum(len(fold) for fold in real)} masks -> {path}\n")


def judge(names: list[str]) -> None:
    import classify
    import novelty
    import register
    import torch

    real = register.real_features()
    band = read_json(OUT / "register" / "band.json")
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


def _classifiers(name: str, classify: object, device: str) -> dict:
    """The classifier tests of a set: from ``classify.json`` when it holds this very set."""
    cache_path = OUT / "classify.json"
    cache = read_json(cache_path) if cache_path.exists() else {}
    key = fingerprint(OUT / "sets" / name)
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
    lines += ["", "## Gate of phase 1", ""]
    for line in gate(data):
        lines.append(f"- {line}")
    path = OUT / "report.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    sys.stdout.write("\n".join(lines) + f"\n\n-> {path}\n")


def gate(data: dict) -> list[str]:
    band = read_json(OUT / "register" / "band.json")
    unstable = [
        name
        for name, value in band.items()
        if abs(value["halves"][0] - value["halves"][1]) > STABLE_HALVES * max(value["upper"], 1e-9)
    ]
    lines = [
        f"floor stable (band edges of two halves of the draws within {STABLE_HALVES:.0%}): "
        + ("yes" if not unstable else f"NO: {', '.join(unstable)}")
    ]
    if {"copy", "noise", "detail"} - set(data):
        return [*lines, "baselines not all judged"]
    copy, noise, detail = data["copy"], data["noise"], data["detail"]
    floor_tests = copy["classifiers"]
    checks = {
        "copy fails novelty": not copy["novelty"]["pass"],
        "copy passes every register row": all(r["pass"] for r in copy["register"]["rows"].values()),
        "noise fails every register row": not any(
            r["pass"] for r in noise["register"]["rows"].values()
        ),
        "noise fails every classifier": not any(
            _classifier_pass(t, floor_tests[n]) for n, t in noise["classifiers"].items()
        ),
        "detail passes the whole-shape rows": all(
            detail["register"]["rows"][row]["pass"] for row in WHOLE_SHAPE_ROWS
        ),
        "detail fails the detail rows": not any(
            detail["register"]["rows"][row]["pass"] for row in DETAIL_ROWS
        ),
        "detail fails the 64 px patch classifier": not _classifier_pass(
            detail["classifiers"]["patch64"], floor_tests["patch64"]
        ),
        "detail passes novelty": detail["novelty"]["pass"],
    }
    lines += [f"{name}: {'yes' if ok else 'NO'}" for name, ok in checks.items()]
    verdict = not unstable and all(checks.values())
    lines.append(f"**gate: {'passed' if verdict else 'not passed'}**")
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", maxsplit=1)[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("floor")
    judged = commands.add_parser("judge")
    judged.add_argument("names", nargs="+")
    commands.add_parser("report")
    arguments = parser.parse_args()
    if arguments.command == "floor":
        floor()
    elif arguments.command == "judge":
        judge(arguments.names)
    else:
        report()


if __name__ == "__main__":
    main()
