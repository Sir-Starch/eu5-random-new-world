"""The network of a coarse level: a U-Net that predicts the flow of flow matching.

A level's mask ``x0`` (the land share of each pixel, mapped to -1..1) and Gaussian noise ``e`` are
joined as ``x_t = (1 - t) x0 + t e``; the network sees ``x_t`` and ``t`` and predicts ``e - x0``,
the velocity that carries noise (``t = 1``) to a mask (``t = 0``). An upper level of the cascade
also sees the level below it, enlarged to its size, as a second input channel, and that input's
own noise level (its conditioning augmentation).

The shape is the usual one of diffusion U-Nets: residual blocks with the time in a scale and shift
of their normalised features, self-attention at 16 px and below, skip connections between the
halves, the last layer of each residual branch started at zero. A network without attention
(``attention_at = 0``) is fully convolutional: an upper level trains on crops and runs on the
whole mask.
"""

from __future__ import annotations

import math

import torch
import torch.nn.functional as F
from torch import nn


def _groups(channels: int) -> int:
    return min(32, channels // 4)


def _zero(module: nn.Module) -> nn.Module:
    for parameter in module.parameters():
        nn.init.zeros_(parameter)
    return module


class Embedding(nn.Module):
    """Sinusoidal features of a value in 0..1, through a small MLP."""

    def __init__(self, width: int, out: int) -> None:
        super().__init__()
        self.width = width
        self.mlp = nn.Sequential(nn.Linear(width, out), nn.SiLU(), nn.Linear(out, out))

    def forward(self, value: torch.Tensor) -> torch.Tensor:
        half = self.width // 2
        frequencies = torch.exp(
            -math.log(10000.0) * torch.arange(half, device=value.device, dtype=torch.float32) / half
        )
        angles = 1000.0 * value[:, None].float() * frequencies[None]
        return self.mlp(torch.cat([angles.sin(), angles.cos()], dim=1))


class Residual(nn.Module):
    def __init__(self, inputs: int, outputs: int, embedding: int, dropout: float) -> None:
        super().__init__()
        self.norm1 = nn.GroupNorm(_groups(inputs), inputs)
        self.conv1 = nn.Conv2d(inputs, outputs, 3, padding=1)
        self.embedding = nn.Linear(embedding, 2 * outputs)
        self.norm2 = nn.GroupNorm(_groups(outputs), outputs)
        self.dropout = nn.Dropout(dropout)
        self.conv2 = _zero(nn.Conv2d(outputs, outputs, 3, padding=1))
        self.skip = nn.Conv2d(inputs, outputs, 1) if inputs != outputs else nn.Identity()

    def forward(self, x: torch.Tensor, embedding: torch.Tensor) -> torch.Tensor:
        h = self.conv1(F.silu(self.norm1(x)))
        scale, shift = self.embedding(F.silu(embedding))[:, :, None, None].chunk(2, dim=1)
        h = self.norm2(h) * (1 + scale) + shift
        h = self.conv2(self.dropout(F.silu(h)))
        return self.skip(x) + h


class Attention(nn.Module):
    def __init__(self, channels: int) -> None:
        super().__init__()
        self.heads = max(1, channels // 64)
        self.norm = nn.GroupNorm(_groups(channels), channels)
        self.qkv = nn.Conv2d(channels, 3 * channels, 1)
        self.project = _zero(nn.Conv2d(channels, channels, 1))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        batch, channels, height, width = x.shape
        qkv = self.qkv(self.norm(x)).reshape(
            batch, 3, self.heads, channels // self.heads, height * width
        )
        q, k, v = qkv.transpose(-1, -2).unbind(1)
        out = F.scaled_dot_product_attention(q, k, v)
        return x + self.project(out.transpose(-1, -2).reshape(batch, channels, height, width))


class Block(nn.Module):
    def __init__(
        self, inputs: int, outputs: int, embedding: int, dropout: float, *, attention: bool
    ) -> None:
        super().__init__()
        self.residual = Residual(inputs, outputs, embedding, dropout)
        self.attention = Attention(outputs) if attention else None

    def forward(self, x: torch.Tensor, embedding: torch.Tensor) -> torch.Tensor:
        x = self.residual(x, embedding)
        return self.attention(x) if self.attention is not None else x


class Down(nn.Module):
    def __init__(self, channels: int) -> None:
        super().__init__()
        self.conv = nn.Conv2d(channels, channels, 3, stride=2, padding=1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.conv(x)


class Up(nn.Module):
    def __init__(self, channels: int) -> None:
        super().__init__()
        self.conv = nn.Conv2d(channels, channels, 3, padding=1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.conv(F.interpolate(x, scale_factor=2.0, mode="nearest"))


class UNet(nn.Module):
    """``inputs`` channels in (the noisy mask, and the level below for an upper level), the
    velocity out; ``conditioned`` adds the embedding of the level below's noise level."""

    def __init__(  # noqa: PLR0913 - the shape of the network
        self,
        size: int,
        channels: tuple[int, ...],
        *,
        inputs: int = 1,
        outputs: int = 1,
        blocks: int = 2,
        attention_at: int = 16,
        dropout: float = 0.1,
        conditioned: bool = False,
    ) -> None:
        super().__init__()
        embedding = 4 * channels[0]
        self.time = Embedding(channels[0], embedding)
        self.condition = Embedding(channels[0], embedding) if conditioned else None
        self.stem = nn.Conv2d(inputs, channels[0], 3, padding=1)
        self.down = nn.ModuleList()
        skips = [channels[0]]
        width, resolution = channels[0], size
        for level, out in enumerate(channels):
            for _ in range(blocks):
                self.down.append(
                    Block(width, out, embedding, dropout, attention=resolution <= attention_at)
                )
                width = out
                skips.append(width)
            if level < len(channels) - 1:
                self.down.append(Down(width))
                skips.append(width)
                resolution //= 2
        self.middle = nn.ModuleList(
            [
                Block(width, width, embedding, dropout, attention=attention_at > 0),
                Block(width, width, embedding, dropout, attention=False),
            ]
        )
        self.up = nn.ModuleList()
        for level, out in reversed(list(enumerate(channels))):
            for _ in range(blocks + 1):
                self.up.append(
                    Block(
                        width + skips.pop(),
                        out,
                        embedding,
                        dropout,
                        attention=resolution <= attention_at,
                    )
                )
                width = out
            if level > 0:
                self.up.append(Up(width))
                resolution *= 2
        self.out = nn.Sequential(
            nn.GroupNorm(_groups(width), width),
            nn.SiLU(),
            _zero(nn.Conv2d(width, outputs, 3, padding=1)),
        )

    def forward(
        self, x: torch.Tensor, t: torch.Tensor, noise_level: torch.Tensor | None = None
    ) -> torch.Tensor:
        embedding = self.time(t)
        if self.condition is not None:
            if noise_level is None:
                noise_level = torch.zeros_like(t)
            embedding = embedding + self.condition(noise_level)
        h = self.stem(x)
        kept = [h]
        for layer in self.down:
            h = layer(h, embedding) if isinstance(layer, Block) else layer(h)
            kept.append(h)
        for layer in self.middle:
            h = layer(h, embedding)
        for layer in self.up:
            if isinstance(layer, Block):
                h = layer(torch.cat([h, kept.pop()], dim=1), embedding)
            else:
                h = layer(h)
        return self.out(h)
