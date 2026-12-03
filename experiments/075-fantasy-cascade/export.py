"""The cascade's averaged weights as the generator's model file (``rnw.fantasy_land``), and the
check that the generator's numpy networks make what torch makes from the same noise.

    X="env OMP_NUM_THREADS=4 nice -n 10 local_data/fantasy-env/bin/python \
       experiments/075-fantasy-cascade/export.py"
    $X write [--steps up512=2e@0.5,...]  # src/rnw/models/fantasy-*.npz (float16 weights); the
                                          # steps of each stage, Heun (h) or Euler (e), from a time
    $X check [--stages base64,up128] [--seed 1]  # numpy against torch, as the file makes them
    $X fp16 up512                                  # what float16 weights change

The files hold each stage's shape, its steps of the flow and its weights in float16 (the networks
compute in float32), in parts GitHub takes (``fantasy_land.pack``). The repository holds them and
every package carries them; each export adds its bytes to the history for good, so write the
model again only when its weights or its steps change.
"""

from __future__ import annotations

import argparse
import importlib
import itertools
import sys
import types
from pathlib import Path

import cascade
import numpy as np
import torch
from cascade import REPO, ROOT, SIDE
from PIL import Image

# The generator's runtime and its kernels, from the source tree: ``rnw`` as a bare package (its
# ``__init__`` needs installed metadata, which this environment has none of). ``_native`` is the
# one ``uv sync`` built into ``src/rnw``.
_package = types.ModuleType("rnw")
_package.__path__ = [str(REPO / "src" / "rnw")]
sys.modules.setdefault("rnw", _package)
fantasy_land = importlib.import_module("rnw.fantasy_land")

OUT = REPO / "src" / "rnw" / "models"


def _steps(text: str) -> dict[str, tuple[int, bool, float]]:
    """``name=40h,name=2e@0.5``: steps of Heun's (h) or Euler's (e) method per stage, and the
    time the flow starts from (1 when not given)."""
    found = {stage.name: (cascade.recipe.SAMPLE_STEPS, True, 1.0) for stage in cascade.STAGES}
    for item in filter(None, text.split(",")):
        name, value = item.split("=")
        value, _, start = value.partition("@")
        found[name] = (int(value[:-1]), value[-1] == "h", float(start or 1.0))
    return found


def _config(steps: dict[str, tuple[int, bool, float]]) -> dict:
    return {
        "format": fantasy_land.MODEL_FORMAT,
        "side": SIDE,
        "stages": [
            {
                "name": stage.name,
                "size": stage.size,
                "below": stage.below or 0,
                "channels": list(stage.channels),
                "attention_at": stage.attention_at,
                "trained_size": stage.crop or stage.size,
                "blocks": 2,
                "steps": steps[stage.name][0],
                "heun": steps[stage.name][1],
                "start": steps[stage.name][2],
                "below_noise": cascade.recipe.BELOW_SAMPLE if stage.below else 0.0,
            }
            for stage in cascade.STAGES
        ],
    }


def _state(stage: cascade.Stage) -> dict[str, torch.Tensor]:
    path = cascade.weights_path(ROOT, stage)
    return torch.load(path, map_location="cpu", weights_only=True)


def _parts(folder: Path) -> list[Path]:
    return sorted(folder.glob(fantasy_land.MODEL_PART.format("*")))


def write(steps: dict[str, tuple[int, bool, float]], folder: Path) -> None:
    """The model's parts in ``folder``, replacing every part there was."""
    weights = {
        f"{stage.name}/{key}": value.numpy().astype(np.float16)
        for stage in cascade.STAGES
        for key, value in _state(stage).items()
    }
    parts = fantasy_land.pack(_config(steps), weights)
    folder.mkdir(parents=True, exist_ok=True)
    for old in _parts(folder):
        old.unlink()
    for index, data in enumerate(parts):
        path = folder / fantasy_land.MODEL_PART.format(index)
        partial = path.with_suffix(".partial")
        partial.write_bytes(data)
        partial.replace(path)
        sys.stdout.write(f"{path}: {len(data) / 2**20:.1f} MiB\n")


def _read() -> fantasy_land.Model:
    return fantasy_land.read(*(path.read_bytes() for path in _parts(OUT)))


@torch.no_grad()
def _torch_flow(
    net: torch.nn.Module,
    stage: fantasy_land.Stage,
    noise: np.ndarray,
    condition: np.ndarray | None,
    enlarged: np.ndarray | None,
) -> np.ndarray:
    """``fantasy_land.flow`` written again with torch's network (fp32 on the CPU)."""
    x = torch.from_numpy(noise)[None, None]
    start = 1.0
    if enlarged is not None and stage.start < 1:
        start = stage.start
        x = (1 - start) * torch.from_numpy(enlarged)[None, None] + start * x
    below = None if condition is None else torch.from_numpy(condition)[None, None]
    level = None if below is None else torch.full((1,), stage.below_noise)

    def velocity(x: torch.Tensor, t: float) -> torch.Tensor:
        inputs = x if below is None else torch.cat([x, below], dim=1)
        return net(inputs, torch.full((1,), t), level)

    times = np.linspace(start, 0.0, stage.steps + 1).tolist()
    for now, then in itertools.pairwise(times):
        slope = velocity(x, now)
        guess = x + (then - now) * slope
        if stage.heun and then > 0:
            slope = 0.5 * (slope + velocity(guess, then))
            guess = x + (then - now) * slope
        x = guess
    return x.clamp(-1, 1)[0, 0].numpy()


def check(names: list[str], seed: int) -> None:
    """The named stages (the first ones), each made once as the model file says, by
    ``rnw.fantasy_land`` and by torch (fp32, CPU, the weights rounded to float16 as the file
    holds them), from the same noise and the same level below (torch's)."""
    model = _read()
    below = None
    for index, (stage, mine) in enumerate(zip(cascade.STAGES, model.stages, strict=True)):
        if stage.name not in names:
            break
        before, after = fantasy_land._padding(mine)  # noqa: SLF001 - the same padding
        side = stage.size + before + after
        noise = fantasy_land._noise(seed, index, 0, side)  # noqa: SLF001 - the same noise
        condition = enlarged = None
        if below is not None:
            enlarged = fantasy_land.enlarge(below.astype(np.float32) / 127.5 - 1, stage.size)
            reference = cascade._enlarged(  # noqa: SLF001 - torch's enlargement
                torch.from_numpy(below.astype(np.float32) / 127.5 - 1)[None, None], stage.size
            )[0, 0].numpy()
            sys.stdout.write(
                f"{stage.name}: enlargement off by {np.abs(enlarged - reference).max():.1e}\n"
            )
            if before or after:
                enlarged = np.pad(enlarged, ((before, after), (before, after)), mode="reflect")
            extra = fantasy_land._noise(seed, index, 1, side)  # noqa: SLF001
            condition = (1 - mine.below_noise) * enlarged + mine.below_noise * extra
            condition = condition.astype(np.float32)
        ours = fantasy_land.flow(model.network(mine), noise, condition, enlarged)
        net = cascade.network(stage)
        net.load_state_dict({k: v.half().float() for k, v in _state(stage).items()})
        net.eval()
        theirs = _torch_flow(net, mine, noise, condition, enlarged)
        crop = slice(before, before + stage.size)
        a, b = fantasy_land.grey(ours[crop, crop]), fantasy_land.grey(theirs[crop, crop])
        sys.stdout.write(
            f"{stage.name} ({mine.steps} {'Heun' if mine.heun else 'Euler'} steps from "
            f"{mine.start}): max |diff| {np.abs(ours - theirs).max():.1e}, grey pixels that "
            f"differ {int((a != b).sum())} of {a.size}\n"
        )
        below = b


def fp16(name: str, seed: int) -> None:
    """One stage's flow by torch with the trained float32 weights against the float16 the file
    holds, from the same noise and the night's level below of mask 0."""
    stage = cascade.BY_NAME[name]
    mine = next(s for s in _read().stages if s.name == name)
    before, after = fantasy_land._padding(mine)  # noqa: SLF001
    side = stage.size + before + after
    index = cascade.stage_index(stage)
    noise = fantasy_land._noise(seed, index, 0, side)  # noqa: SLF001
    condition = enlarged = None
    if stage.below:
        level = cascade.ROOT / "made/seed1/levels" / str(stage.below) / "0000.png"
        below = np.asarray(Image.open(level).convert("L"))
        enlarged = fantasy_land.enlarge(below.astype(np.float32) / 127.5 - 1, stage.size)
        if before or after:
            enlarged = np.pad(enlarged, ((before, after), (before, after)), mode="reflect")
        extra = fantasy_land._noise(seed, index, 1, side)  # noqa: SLF001
        condition = ((1 - mine.below_noise) * enlarged + mine.below_noise * extra).astype(
            np.float32
        )
    made = []
    for rounded in (False, True):
        net = cascade.network(stage)
        state = _state(stage)
        net.load_state_dict({k: v.half().float() if rounded else v for k, v in state.items()})
        net.eval()
        made.append(fantasy_land.grey(_torch_flow(net, mine, noise, condition, enlarged)))
    sys.stdout.write(
        f"{name}: float16 weights change {int((made[0] != made[1]).sum())} grey pixels of "
        f"{made[0].size}, at most by {np.abs(made[0].astype(int) - made[1]).max()}\n"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = parser.add_subparsers(dest="command", required=True)
    w = sub.add_parser("write")
    w.add_argument("--steps", default="")
    w.add_argument("--out", type=Path, default=OUT)
    c = sub.add_parser("check")
    c.add_argument("--stages", default="base64,up128,up256")
    c.add_argument("--seed", type=int, default=1)
    h = sub.add_parser("fp16")
    h.add_argument("stage", choices=list(cascade.BY_NAME))
    h.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()
    torch.set_num_threads(4)
    if args.command == "write":
        write(_steps(args.steps), args.out)
    elif args.command == "check":
        check(args.stages.split(","), args.seed)
    else:
        fp16(args.stage, args.seed)


if __name__ == "__main__":
    main()
