"""Ingest the fantasy land-mask dataset into ``local_data/fantasy-masks`` and write its manifest.

The dataset is the owner's: black-and-white pictures of fantasy continents (white land, black
sea), 1254 x 1254, made with an image generator, about ten per prompt, in batches: one folder of
pictures per day the owner made them (2026-11-29, 2026-12-02). The pictures are not tracked in git
(they stay in ``local_data/``, see ``README.md``); this script makes the copy reproducible and
checkable from the manifest, which is tracked.

    uv run python experiments/072-fantasy-landmasks/ingest.py ingest --source DIR1 --source DIR2
    uv run python experiments/072-fantasy-landmasks/ingest.py verify

``ingest`` reads the batches in the order given, every picture of each but the ``EXCLUDED`` ones,
checks that its three colour channels are equal (the pictures are greys saved as RGB), writes the
grey as a one-channel PNG named by its id and records the hashes. Nothing is thresholded: the grey
ramp at a coast is kept. A picture's id is its number in its folder plus ``BATCH_STRIDE`` times
the batch's place (0001 of the second batch is 1001). A family is one prompt of one batch: the file
names keep only the prompt's first 80 characters, and two batches' prompts that start alike are
not the same prompt. ``verify`` reads the copies again and compares their pixels with the manifest.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
DEFAULT_DEST = REPO / "local_data" / "fantasy-masks"
DEFAULT_MANIFEST = HERE / "manifest.json"
EXPECTED_SIDE = 1254
LAND_LEVEL = 128
# The source's three channels differ by a few levels at most pixels (colour noise, no shape): the
# mean spread of the set is 0.3 levels and the largest of a picture 36. A picture whose channels
# differ by more than ``MAX_MEAN_SPREAD`` on average is a coloured one and is refused.
MAX_MEAN_SPREAD = 3.0
NAME = re.compile(r"^(\d{4})-(.*)\.png$")
BATCH_STRIDE = 1000
# Source pictures left out of the set, by the SHA-256 of the original file, with the reason.
EXCLUDED = {
    "0c9bf3f3f127cb3fee39ffbbc53a6d585526115c58edd63a0462eac054080e51": (
        "picture 0328: a collage of ten small lands in one frame, not one continent (owner)"
    ),
}


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _grey(path: Path) -> tuple[np.ndarray, int]:
    """The picture's luminance and its channels' largest spread; refuses a coloured picture."""
    with Image.open(path) as picture:
        rgb = np.asarray(picture.convert("RGB"))
        grey = np.asarray(picture.convert("L"))
    spread = rgb.max(axis=2).astype(np.int16) - rgb.min(axis=2)
    if spread.mean() > MAX_MEAN_SPREAD:
        message = f"{path.name} is not a grey picture (channels differ by {spread.mean():.1f})"
        raise SystemExit(message)
    grey = np.ascontiguousarray(grey)
    if grey.shape != (EXPECTED_SIDE, EXPECTED_SIDE):
        message = (
            f"{path.name} is {grey.shape[1]} x {grey.shape[0]}, expected {EXPECTED_SIDE} square"
        )
        raise SystemExit(message)
    return grey, int(spread.max())


def ingest(sources: list[Path], dest: Path, manifest_path: Path) -> None:
    masks = dest / "masks"
    masks.mkdir(parents=True, exist_ok=True)
    families: dict[tuple[int, str], int] = {}
    entries = []
    excluded = []
    batches = []
    for batch, source in enumerate(sources, start=1):
        files = sorted(path for path in source.iterdir() if path.suffix == ".png")
        if not files:
            message = f"no pictures in {source}"
            raise SystemExit(message)
        before = len(entries)
        for path in files:
            digest = _sha256(path.read_bytes())
            if digest in EXCLUDED:
                excluded.append({"original": path.name, "original_sha256": digest})
                excluded[-1]["reason"] = EXCLUDED[digest]
                continue
            found = NAME.match(path.name)
            if found is None or not 0 < int(found.group(1)) < BATCH_STRIDE:
                message = f"unexpected file name {path.name!r}"
                raise SystemExit(message)
            number, prompt = (batch - 1) * BATCH_STRIDE + int(found.group(1)), found.group(2)
            grey, spread = _grey(path)
            target = masks / f"{number:04d}.png"
            Image.fromarray(grey, mode="L").save(target, optimize=True)
            with Image.open(target) as written:
                if not np.array_equal(np.asarray(written), grey):
                    message = f"{target.name} does not read back as {path.name}"
                    raise SystemExit(message)
            family = families.setdefault((batch, prompt), len(families))
            entries.append(
                {
                    "id": number,
                    "batch": batch,
                    "original": path.name,
                    "family": family,
                    "original_sha256": digest,
                    "pixels_sha256": _sha256(grey.tobytes()),
                    "channel_spread": spread,
                    "land_permille": int((grey >= LAND_LEVEL).sum() * 1000 // grey.size),
                }
            )
        batches.append({"batch": batch, "label": source.name, "masks": len(entries) - before})
    for key in ("id", "original_sha256"):
        values = [entry[key] for entry in entries]
        if len(set(values)) != len(values):
            message = f"two pictures share an {key}"
            raise SystemExit(message)
    manifest = {
        "about": "Fantasy land masks (white land, black sea), 1254 square, one grey channel.",
        "side": EXPECTED_SIDE,
        "land_level": LAND_LEVEL,
        "batches": batches,
        # One prompt of one batch each, in first-seen order; the masks name theirs by its place.
        "families": [prompt for _, prompt in families],
        "masks": entries,
        "excluded": excluded,
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    sys.stdout.write(
        f"{len(entries)} masks in {len(batches)} batches, {len(families)} prompt families -> "
        f"{masks}\n"
    )


def verify(dest: Path, manifest_path: Path) -> None:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    bad = []
    for entry in manifest["masks"]:
        target = dest / "masks" / f"{entry['id']:04d}.png"
        if not target.exists():
            bad.append(f"{target.name} missing")
            continue
        with Image.open(target) as picture:
            grey = np.asarray(picture)
        if (
            grey.shape != (manifest["side"],) * 2
            or _sha256(grey.tobytes()) != entry["pixels_sha256"]
        ):
            bad.append(f"{target.name} differs from the manifest")
    if bad:
        raise SystemExit("\n".join(bad))
    sys.stdout.write(f"{len(manifest['masks'])} masks match the manifest\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", maxsplit=1)[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("ingest", "verify"):
        command = commands.add_parser(name)
        command.add_argument("--dest", type=Path, default=DEFAULT_DEST)
        command.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
        if name == "ingest":
            command.add_argument(
                "--source",
                type=Path,
                action="append",
                required=True,
                help="one per batch, in order",
            )
    arguments = parser.parse_args()
    if arguments.command == "ingest":
        ingest(arguments.source, arguments.dest, arguments.manifest)
    else:
        verify(arguments.dest, arguments.manifest)


if __name__ == "__main__":
    main()
