"""The plan's alternative to the cascade: flow matching on the latent of an autoencoder.

    T="env OMP_NUM_THREADS=2 nice -n 10 local_data/fantasy-env/bin/python \
       experiments/074-fantasy-learning-curve/latent.py"
    $T train FOLD COUNT        # the autoencoder, then the flow on its latent
    $T sample COUNT STEP       # the set latent128-n<count>-s<S>k at 128 px

The autoencoder (``Autoencoder``) maps a 128 px mask (the harness's land share, -1..1) to a
latent of 4 x 16 x 16 and back: three halvings of residual convolutions, a variational latent
held near the unit normal by a weak divergence term (``KL_WEIGHT``), and an L1 loss of the mask.
It is trained on the same first *count* masks of the fold as the flow, with the eight exact turns
and mirrors. The flow is ``train.py``'s flow matching with a U-Net on the latent scaled to unit
spread, attention at every resolution of the latent. Sampling decodes the flow's latent. The
weights of both are exponential moving averages, the flow's kept at ``train.CHECKPOINTS``.
"""

from __future__ import annotations

import argparse
import copy
import sys
import time

import torch
import torch.nn.functional as F
import train
from net import UNet
from PIL import Image
from subsets import training_ids
from torch import nn

sys.path.insert(0, str(train.HERE.parent / "073-fantasy-harness"))
import levels
from folds import load_folds

SIZE = 128
LATENT = 4
LATENT_SIDE = 16
CODER_STEPS = 20_000
CODER_BATCH = 32
CODER_RATE = 2e-4
KL_WEIGHT = 1e-6
FLOW_CHANNELS = (128, 256, 256)
NAME = "latent128"


class _Residual(nn.Module):
    def __init__(self, inputs: int, outputs: int) -> None:
        super().__init__()
        self.body = nn.Sequential(
            nn.GroupNorm(min(32, inputs // 4), inputs),
            nn.SiLU(),
            nn.Conv2d(inputs, outputs, 3, padding=1),
            nn.GroupNorm(min(32, outputs // 4), outputs),
            nn.SiLU(),
            nn.Conv2d(outputs, outputs, 3, padding=1),
        )
        self.skip = nn.Conv2d(inputs, outputs, 1) if inputs != outputs else nn.Identity()

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.skip(x) + self.body(x)


class Autoencoder(nn.Module):
    def __init__(self, widths: tuple[int, ...] = (64, 128, 256)) -> None:
        super().__init__()
        layers: list[nn.Module] = [nn.Conv2d(1, widths[0], 3, padding=1)]
        width = widths[0]
        for out in widths:
            layers += [_Residual(width, out), nn.Conv2d(out, out, 3, stride=2, padding=1)]
            width = out
        layers += [_Residual(width, width), nn.Conv2d(width, 2 * LATENT, 1)]
        self.encoder = nn.Sequential(*layers)
        layers = [nn.Conv2d(LATENT, width, 3, padding=1), _Residual(width, width)]
        for out in reversed(widths):
            layers += [
                nn.Upsample(scale_factor=2.0, mode="nearest"),
                nn.Conv2d(width, out, 3, padding=1),
                _Residual(out, out),
            ]
            width = out
        layers += [
            nn.GroupNorm(min(32, width // 4), width),
            nn.SiLU(),
            nn.Conv2d(width, 1, 3, padding=1),
        ]
        self.decoder = nn.Sequential(*layers)

    def encode(self, x: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        mean, log_variance = self.encoder(x).chunk(2, dim=1)
        return mean, log_variance.clamp(-20, 10)

    def decode(self, z: torch.Tensor) -> torch.Tensor:
        return self.decoder(z)


def train_coder(fold: int, count: str, data: torch.Tensor) -> Autoencoder:
    device = data.device
    coder = Autoencoder().to(device).to(memory_format=torch.channels_last)
    average = copy.deepcopy(coder).eval().requires_grad_(requires_grad=False)
    optimiser = torch.optim.AdamW(coder.parameters(), lr=CODER_RATE, weight_decay=0.0)
    generator = torch.Generator(device).manual_seed(train.SEED + 300 * fold)
    started = time.time()
    for step in range(1, CODER_STEPS + 1):
        chosen = torch.randint(len(data), (CODER_BATCH,), device=device, generator=generator)
        index = torch.randint(8, (CODER_BATCH,), device=device, generator=generator)
        x = train.d4(data[chosen], index).contiguous(memory_format=torch.channels_last)
        with torch.autocast(device_type="cuda", dtype=torch.bfloat16):
            mean, log_variance = coder.encode(x)
            z = mean + torch.exp(0.5 * log_variance) * torch.randn(
                mean.shape, device=device, generator=generator
            )
            out = coder.decode(z)
        divergence = 0.5 * (
            mean.float() ** 2 + log_variance.float().exp() - 1 - log_variance.float()
        )
        loss = F.l1_loss(out.float(), x) + KL_WEIGHT * divergence.sum(dim=(1, 2, 3)).mean()
        optimiser.zero_grad(set_to_none=True)
        loss.backward()
        optimiser.step()
        decay = min(train.EMA, (1 + step) / (10 + step))
        with torch.no_grad():
            torch._foreach_lerp_(list(average.parameters()), list(coder.parameters()), 1 - decay)
        if step % 1000 == 0:
            sys.stdout.write(
                f"coder fold {fold} n{count} step {step}: loss {loss.item():.4f}, "
                f"{(time.time() - started) / step * 1000:.0f} ms/step\n"
            )
            sys.stdout.flush()
    return average


def flow_network() -> UNet:
    return UNet(LATENT_SIDE, FLOW_CHANNELS, inputs=LATENT, outputs=LATENT, attention_at=LATENT_SIDE)


@torch.no_grad()
def latents(coder: Autoencoder, data: torch.Tensor) -> torch.Tensor:
    """The latent means of every mask in all eight turns and mirrors."""
    found = []
    for value in range(8):
        index = torch.full((len(data),), value, device=data.device)
        turned = train.d4(data, index)
        found.extend(
            coder.encode(turned[start : start + 64])[0].float() for start in range(0, len(data), 64)
        )
    return torch.cat(found)


def run(fold: int, count: str) -> None:
    device = "cuda"
    torch.set_num_threads(train.THREADS)
    torch.manual_seed(train.SEED + fold)
    torch.backends.cudnn.benchmark = True
    ids = training_ids(fold, train.COUNTS[count])
    data = train.targets([levels.real_dir(SIZE) / f"{i:04d}.png" for i in ids], device)
    folder = train.model_dir(NAME, count, fold)
    folder.mkdir(parents=True, exist_ok=True)
    coder = train_coder(fold, count, data)
    codes = latents(coder, data)
    scale = float(codes.std())
    torch.save({"weights": coder.state_dict(), "scale": scale}, folder / "coder.pt")
    codes = codes / scale
    model = flow_network().to(device).to(memory_format=torch.channels_last)
    average = copy.deepcopy(model).eval().requires_grad_(requires_grad=False)
    forward = torch.compile(model)
    optimiser = torch.optim.AdamW(model.parameters(), lr=train.LEARNING_RATE, weight_decay=0.0)
    generator = torch.Generator(device).manual_seed(train.SEED + 100 * fold)
    batch = 64
    started = time.time()
    for step in range(1, train.STEPS + 1):
        chosen = torch.randint(len(codes), (batch,), device=device, generator=generator)
        x0 = codes[chosen]
        t = torch.sigmoid(torch.randn(batch, device=device, generator=generator))
        noise = torch.randn(x0.shape, device=device, generator=generator)
        xt = (1 - t)[:, None, None, None] * x0 + t[:, None, None, None] * noise
        for group in optimiser.param_groups:
            group["lr"] = train.LEARNING_RATE * min(1.0, step / train.WARMUP)
        with torch.autocast(device_type="cuda", dtype=torch.bfloat16):
            velocity = forward(xt.contiguous(memory_format=torch.channels_last), t)
        loss = F.mse_loss(velocity.float(), noise - x0)
        optimiser.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimiser.step()
        decay = min(train.EMA, (1 + step) / (10 + step))
        with torch.no_grad():
            torch._foreach_lerp_(list(average.parameters()), list(model.parameters()), 1 - decay)
        if step % 1000 == 0:
            sys.stdout.write(
                f"{NAME} fold {fold} n{count} step {step}: loss {loss.item():.4f}, "
                f"{(time.time() - started) / step * 1000:.0f} ms/step\n"
            )
            sys.stdout.flush()
        if step in train.CHECKPOINTS:
            torch.save(average.state_dict(), folder / f"step{step}.pt")


def sample(count: str, step: int) -> str:
    device = "cuda"
    torch.set_num_threads(train.THREADS)
    out = train.set_name(NAME, count, step)
    for k, fold in enumerate(load_folds()):
        folder = train.model_dir(NAME, count, k)
        saved = torch.load(folder / "coder.pt", map_location=device, weights_only=True)
        coder = Autoencoder().to(device).eval()
        coder.load_state_dict(saved["weights"])
        model = flow_network().to(device).eval()
        model.load_state_dict(
            torch.load(folder / f"step{step}.pt", map_location=device, weights_only=True)
        )
        generator = torch.Generator(device).manual_seed(train.SEED + 1000 * k)
        noise = torch.randn(
            (len(fold), LATENT, LATENT_SIDE, LATENT_SIDE), device=device, generator=generator
        )
        masks = []
        with torch.no_grad():
            for start in range(0, len(fold), 64):
                z = train.generate(model, noise[start : start + 64]) * saved["scale"]
                masks.append(coder.decode(z).float().clamp(-1, 1))
        grey = ((torch.cat(masks)[:, 0] + 1) * 127.5).round().clamp(0, 255).byte().cpu().numpy()
        target = levels.set_dir(SIZE, out) / f"fold{k}"
        target.mkdir(parents=True, exist_ok=True)
        for n, picture in enumerate(grey):
            Image.fromarray(picture).save(target / f"{n:04d}.png")
        del model, coder
        torch.cuda.empty_cache()
    sys.stdout.write(f"sampled {out} -> {levels.set_dir(SIZE, out)}\n")
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", maxsplit=1)[0])
    commands = parser.add_subparsers(dest="command", required=True)
    trained = commands.add_parser("train")
    trained.add_argument("fold", type=int)
    trained.add_argument("count", choices=train.COUNTS)
    sampled = commands.add_parser("sample")
    sampled.add_argument("count", choices=train.COUNTS)
    sampled.add_argument("step", type=int)
    arguments = parser.parse_args()
    if arguments.command == "train":
        run(arguments.fold, arguments.count)
    else:
        sample(arguments.count, arguments.step)


if __name__ == "__main__":
    main()
