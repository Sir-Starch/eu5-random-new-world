"""NumPy reference of the fantasy networks' passes around their products (``native/src/fantasy.rs``,
ADR 0014): a 3 px convolution over a zero border, group normalisation and SiLU, as
``torch.nn.Conv2d``, ``torch.nn.GroupNorm`` and ``torch.nn.SiLU`` compute them."""

# NumPy stubs type array arithmetic as Any.
# pyright: reportAny=false

from __future__ import annotations

import itertools

import numpy as np
from numpy.typing import NDArray

Array = NDArray[np.float32]


def silu(x: Array) -> Array:
    return (x / (1 + np.exp(-x))).astype(np.float32)


def convolution(
    x: Array, weight: Array, bias: Array, *, stride: int = 1, doubled: bool = False
) -> Array:
    """A 3 px convolution of ``x`` (height, width, inputs) with a zero border of 1 px; ``weight``
    is (9 inputs, outputs) with the taps row by row; ``doubled`` repeats every pixel twice each
    way first (nearest-neighbour enlargement)."""
    if doubled:
        x = x.repeat(2, axis=0).repeat(2, axis=1)
    height, width, inputs = x.shape
    padded = np.zeros((height + 2, width + 2, inputs), np.float32)
    padded[1:-1, 1:-1] = x
    rows, columns = height // stride, width // stride
    taps = [
        padded[
            dy : dy + stride * (rows - 1) + 1 : stride,
            dx : dx + stride * (columns - 1) + 1 : stride,
        ]
        for dy, dx in itertools.product(range(3), range(3))
    ]
    gathered = np.stack(taps, axis=2).reshape(rows * columns, 9 * inputs)
    return (gathered @ weight + bias).reshape(rows, columns, -1).astype(np.float32)


def group_norm(x: Array, groups: int, weight: Array, bias: Array, epsilon: float = 1e-5) -> Array:
    """``torch.nn.GroupNorm`` over the whole picture ``x`` (height, width, channels)."""
    height, width, channels = x.shape
    view = x.reshape(height * width, groups, channels // groups).astype(np.float64)
    mean = view.mean(axis=(0, 2), keepdims=True)
    variance = np.square(view - mean).mean(axis=(0, 2), keepdims=True)
    normed = ((view - mean) / np.sqrt(variance + epsilon)).reshape(height, width, channels)
    return (normed * weight + bias).astype(np.float32)
