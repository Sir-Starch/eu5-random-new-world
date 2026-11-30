"""Detectors of the pattern register: what one mask holds, as numbers.

Every detector reads a grey mask (255 land) and returns *scalars* (one value per mask) and *items*
(one value per strait, inlet network, curl, island...). The register (``register.py``) compares
the distributions of these over a set of masks with the owner's. Nothing here generates anything.

The earlier measurements of experiment 072 (``analyze.py``: land, frame, coast, widths,
indentation, gulfs; ``structure.py``: subcontinents, necks, straits, rings) are run too and their
numbers kept under their own names. New here:

* **Straits** (between two land pieces of ``SIDE_PIECE`` px or more): the sea's midline between
  them (where the nearest piece changes) up to a half-width of ``STRAIT_HALF``, thinned to a line
  and cut into paths. Per path: length, tortuosity (length over chord), bend (mean absolute
  turning per pixel of a centreline smoothed by ``PATH_SIGMA``), sweep (range of its direction),
  width (twice the distance to the land) and how much the width varies along it.
* **Sea channels** (fjord trees, winding cracks, sea fingers): the sea's medial axis (the frame
  padded with sea, specks filled), without the spurs that bumps of a wall grow, and only where both
  banks are one land piece; its networks narrower than ``2 * R`` px for each R of
  ``CHANNEL_RADII``, a network's mouth where it meets the wider axis. Per network its stem (the
  longest path from the mouth: length, length over chord, bend, width and its variation, net
  turning) and, with two or more branch points, its tree: tips, Strahler order, fork angles. (The
  first version took only sea narrower than 6 px and saw the twigs of a fjord, not the fjord.)
* **Land arms** (peninsulas, swept arms, hooks): the same networks of the land's medial axis
  narrower than ``2 * ARM_RADIUS`` px, and how one-sided their bending is.
* **Island chains** (arcs and trails of islands): islands joined to their neighbours across gaps up
  to ``CHAIN_GAP`` px by a minimum spanning tree; per chain of ``MIN_CHAIN`` or more its islands,
  straightness, net turning, how much of the turning goes one way and how well its elongated
  islands lie along it.
* **Curls**: the coast traced at sub-pixel level (``find_contours`` at 127.5), smoothed at two
  scales; a curl is a stretch whose direction turns by ``CURL_DEGREES`` or more within
  ``CURL_WINDOW`` sigmas; also how one-sided they are (a mirror swaps the sides, so not which).
* **Islands**: land pieces from ``SPECK`` px up to ``MAINLAND_SHARE`` of the land; their sizes,
  their distance to the nearest mainland and to the nearest other island.
* **Inland water**: sea not reaching the frame, by size.
* **Gulfs and crescents**: the sea a closing by a disc of ``GULF_RADIUS`` fills, per gulf of
  ``BIG_GULF`` px: its size and the share of its rim that is land (a crescent's bay is nearly
  closed, ``CRESCENT_ENCLOSURE``).
* **Edge**: the share of coast pixels that are grey (neither land nor sea) and how well a grey
  level follows the land around it (Spearman correlation with the land share of its 8 neighbours):
  whether the ramp holds the shore's position inside the pixel.
* **Character along one coast**: the roughness of the coast (indentation at r = 8 and 32) in each
  cell of a 4 x 4 grid, and how much it varies between cells of one mask.
"""

from __future__ import annotations

import sys
from collections import deque
from typing import TYPE_CHECKING

import numpy as np
from common import DATASET, LAND_LEVEL, d4, load
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components, dijkstra, minimum_spanning_tree
from scipy.spatial import cKDTree
from scipy.stats import spearmanr
from skimage.measure import find_contours
from skimage.morphology import skeletonize

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

sys.path.insert(0, str(DATASET))
import analyze
import structure

# Raised whenever a detector changes: cached features of an older version are not reused.
VERSION = 4
EIGHT = np.ones((3, 3), dtype=np.uint8)
SPECK = 24
SIDE_PIECE = 200
STRAIT_HALF = 32
MIN_PATH = 24
PATH_SIGMA = 3.0
STEP = 4
# Curls are sampled every pixel: at 4 px the count at the smallest smoothing (4 px) depends on
# where along the coast the samples fall, so on how the picture is turned.
CURL_STEP = 1
# Sea channels and land arms: networks of the medial axis narrower than twice these radii.
CHANNEL_RADII = (3, 8, 20)
ARM_RADIUS = 32
MIN_CHANNEL = 40
PAD = 64
# A network bent this much from its mouth counts for the one-sidedness of a mask's networks.
ARM_TURN = 45.0
# Island chains: islands joined across gaps up to CHAIN_GAP px, groups of MIN_CHAIN or more; an
# island counts for the alignment when it is this elongated (major over minor axis).
CHAIN_GAP = 32
MIN_CHAIN = 4
ELONGATED = 1.5
FORK_REACH = 12
# Thinning is not exactly symmetric: the axis detectors run over the eight turns and mirrors.
TURNS = True
# Skeleton branches shorter than this that end freely are noise of the thinning, not forks.
SPUR = 8
CURL_SIGMAS = (4.0, 16.0)
CURL_WINDOW = 30
CURL_DEGREES = 270.0
MIN_CONTOUR = 64
MAINLAND_SHARE = 0.02
GRID = 4
ROUGH_RADII = (8, 32)
MIN_CELL_LAND = 5000
GULF_RADIUS = 64
BIG_GULF = 3000
CRESCENT_ENCLOSURE = 0.9


def _neighbours(skeleton: np.ndarray) -> np.ndarray:
    count = ndimage.convolve(skeleton.astype(np.uint8), EIGHT, mode="constant")
    return np.where(skeleton, count - 1, 0)


def _order(pixels: np.ndarray) -> np.ndarray:
    """The pixels of one chain (8-connected, one pixel wide) in order along it."""
    if len(pixels) <= 2:  # two pixels are already in order
        return pixels
    index = {(int(r), int(c)): i for i, (r, c) in enumerate(pixels)}
    links: list[list[int]] = [[] for _ in pixels]
    for i, (r, c) in enumerate(pixels):
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                j = index.get((int(r) + dr, int(c) + dc))
                if j is not None and j != i:
                    links[i].append(j)
    start = min(range(len(pixels)), key=lambda i: (len(links[i]), i))
    seen = [False] * len(pixels)
    path = [start]
    seen[start] = True
    while True:
        here = path[-1]
        nexts = [j for j in links[here] if not seen[j]]
        if not nexts:
            break
        r, c = pixels[here]
        # prefer a side neighbour to a diagonal one, so no pixel of the chain is skipped
        nexts.sort(key=lambda j: abs(pixels[j][0] - r) + abs(pixels[j][1] - c))
        path.append(nexts[0])
        seen[nexts[0]] = True
    return pixels[path]


def _chains(skeleton: np.ndarray) -> tuple[np.ndarray, int, np.ndarray]:
    """Labels of the skeleton's chains (the skeleton without its branch points), their count and
    the branch points."""
    junction = skeleton & (_neighbours(skeleton) >= 3)
    labels, count = ndimage.label(skeleton & ~junction, structure=EIGHT)
    return labels, count, junction


def _pruned(skeleton: np.ndarray) -> np.ndarray:
    """The skeleton without its spurs: free-ended branches shorter than ``SPUR`` px that leave a
    branch point. Thinning grows such spurs at bumps of the shape, and which ones it grows depends
    on how the picture is turned, so they would make counts of forks depend on it too."""
    for _ in range(2):
        labels, count, junction = _chains(skeleton)
        if not count or not junction.any():
            return skeleton
        index = np.arange(1, count + 1)
        free_end = skeleton & (_neighbours(skeleton) == 1)
        near_junction = ndimage.binary_dilation(junction, EIGHT)
        lengths = ndimage.sum(labels > 0, labels, index)
        ends = ndimage.sum(free_end, labels, index)
        joined = ndimage.maximum(near_junction, labels, index)
        spurs = index[(lengths < SPUR) & (ends >= 1) & (joined > 0)]
        if not len(spurs):
            return skeleton
        skeleton = skeleton & ~np.isin(labels, spurs)
        skeleton = skeletonize(skeleton)
    return skeleton


def _pixels_by_label(labels: np.ndarray, count: int) -> list[np.ndarray]:
    where = np.argwhere(labels > 0)
    values = labels[labels > 0]
    order = np.argsort(values, kind="stable")
    where, values = where[order], values[order]
    bounds = np.searchsorted(values, np.arange(1, count + 2))
    return [where[bounds[i] : bounds[i + 1]] for i in range(count)]


def _directions(smooth: np.ndarray, step: float = STEP) -> tuple[np.ndarray, float]:
    """Direction (radians, unwrapped) every ``step`` px along a polyline, and its length."""
    steps = np.linalg.norm(np.diff(smooth, axis=0), axis=1)
    length = np.r_[0, np.cumsum(steps)]
    if length[-1] < 2 * step:
        return np.zeros(0), float(length[-1])
    at = np.arange(0, length[-1], step)
    rows = np.interp(at, length, smooth[:, 0])
    columns = np.interp(at, length, smooth[:, 1])
    return np.unwrap(np.arctan2(np.diff(rows), np.diff(columns))), float(length[-1])


def _turning(points: np.ndarray, sigma: float, step: float = STEP) -> np.ndarray:
    """Direction (radians, unwrapped) every ``step`` px along a smoothed open polyline."""
    smooth = ndimage.gaussian_filter1d(points.astype(np.float64), sigma, axis=0, mode="nearest")
    return _directions(smooth, step)[0]


def straits(land: np.ndarray) -> tuple[dict[str, float], dict[str, list[float]]]:
    pieces, _ = ndimage.label(land)
    sizes = np.bincount(pieces.ravel())
    big = sizes >= SIDE_PIECE
    big[0] = False
    items: dict[str, list[float]] = {
        "strait_length": [],
        "strait_tortuosity": [],
        "strait_bend": [],
        "strait_sweep": [],
        "strait_width": [],
        "strait_width_variation": [],
    }
    if big.sum() < 2:
        return {"strait_paths": 0.0, "strait_total_length": 0.0}, items
    sides = big[pieces]
    distance, (rows, columns) = ndimage.distance_transform_edt(~sides, return_indices=True)
    owner = pieces[rows, columns]
    sea = ~land
    midline = np.zeros_like(land)
    across = (owner[:, 1:] != owner[:, :-1]) & sea[:, 1:] & sea[:, :-1]
    down = (owner[1:] != owner[:-1]) & sea[1:] & sea[:-1]
    midline[:, 1:] |= across
    midline[1:] |= down
    midline &= distance <= STRAIT_HALF
    skeleton = _pruned(skeletonize(midline))
    labels, count, _ = _chains(skeleton)
    total = 0.0
    for pixels in _pixels_by_label(labels, count):
        if len(pixels) < MIN_PATH:
            continue
        path = _order(pixels)
        steps = np.linalg.norm(np.diff(path, axis=0), axis=1)
        length = float(steps.sum())
        chord = float(np.linalg.norm(path[-1] - path[0]))
        direction = _turning(path, PATH_SIGMA)
        width = 2 * distance[path[:, 0], path[:, 1]]
        total += length
        items["strait_length"].append(length)
        items["strait_tortuosity"].append(length / max(chord, 1.0))
        if len(direction) > 1:
            items["strait_bend"].append(float(np.abs(np.diff(direction)).sum() / length))
            items["strait_sweep"].append(float(np.degrees(np.ptp(direction))))
        items["strait_width"].append(float(width.mean()))
        items["strait_width_variation"].append(float(width.std() / max(width.mean(), 1.0)))
    return {"strait_paths": float(len(items["strait_length"])), "strait_total_length": total}, items


def _strahler(tree: dict[int, list[int]], root: int) -> int:
    order: dict[int, int] = {}
    stack = [(root, False)]
    while stack:
        node, done = stack.pop()
        children = tree.get(node, [])
        if not done:
            stack.append((node, True))
            stack.extend((child, False) for child in children)
            continue
        if not children:
            order[node] = 1
            continue
        values = sorted((order[child] for child in children), reverse=True)
        order[node] = values[0] + 1 if len(values) > 1 and values[0] == values[1] else values[0]
    return order[root]


def _heading(near: np.ndarray, here: np.ndarray) -> np.ndarray:
    """The direction in which an arm leaves a branch point: the main axis of its pixels near it,
    pointing away. (The vector to their mean would lean with any offset of the branch point's
    centre, which thinning shifts into an acute fork.)"""
    centred = near - near.mean(axis=0)
    axis = np.linalg.svd(centred.astype(np.float64), full_matrices=False)[2][0]
    return axis if np.dot(axis, near.mean(axis=0) - here) >= 0 else -axis


def _network(  # noqa: C901, PLR0912, PLR0915 - one walk over the graph of a network
    skeleton: np.ndarray, mouth: np.ndarray, reach: np.ndarray | None = None
) -> tuple[int, int, list[float]]:
    """(tips, Strahler order, fork angles in degrees) of one branched network, in its own box. An
    arm's heading is read over ``FORK_REACH`` px of it beyond the channel's half-width at the fork
    (``reach``, when given): inside that the axis of a wide channel bends into the fork."""
    labels, count, junction = _chains(skeleton)
    clusters, cluster_count = ndimage.label(junction, structure=EIGHT)
    centre = ndimage.center_of_mass(junction, clusters, range(1, cluster_count + 1))
    # which chain touches which branch point (8-neighbourhood)
    touches: dict[int, set[int]] = {chain: set() for chain in range(1, count + 1)}
    padded_c = np.pad(clusters, 1)
    height, width = labels.shape
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            shifted = padded_c[1 + dr : 1 + dr + height, 1 + dc : 1 + dc + width]
            both = (labels > 0) & (shifted > 0)
            pairs = zip(labels[both].tolist(), shifted[both].tolist(), strict=True)
            for chain, cluster in set(pairs):
                touches[chain].add(cluster)
    chains = _pixels_by_label(labels, count)
    # nodes: branch points 1..cluster_count, and a tip node for every chain end that is free
    graph: dict[int, list[tuple[int, int]]] = {}
    tips = 0
    next_node = cluster_count + 1
    tip_of: dict[int, int] = {}
    for chain in range(1, count + 1):
        ends = sorted(touches[chain])
        while len(ends) < 2:
            ends.append(next_node)
            tip_of.setdefault(chain, next_node)
            next_node += 1
            tips += 1
        a, b = ends[0], ends[1]
        graph.setdefault(a, []).append((b, chain))
        graph.setdefault(b, []).append((a, chain))
    if not graph:
        return 0, 0, []
    # the root is the node nearest the mouth (the end that opens on wide sea)
    target = np.argwhere(mouth).mean(axis=0) if mouth.any() else np.argwhere(skeleton)[0]
    best, root = np.inf, next(iter(graph))
    for chain, pixels in enumerate(chains, start=1):
        gap = np.min(np.linalg.norm(pixels - target, axis=1))
        if gap < best:
            best = gap
            root = tip_of.get(chain, min(touches[chain]) if touches[chain] else root)
    tree: dict[int, list[int]] = {}
    seen = {root}
    via: dict[int, int] = {}
    queue = deque([root])
    while queue:
        node = queue.popleft()
        for other, chain in graph.get(node, []):
            if other not in seen:
                seen.add(other)
                tree.setdefault(node, []).append(other)
                via[other] = chain
                queue.append(other)
    if root > cluster_count:  # the mouth's end is not a tip of the network
        tips -= 1
    angles = []
    for node, children in tree.items():
        if node > cluster_count or len(children) < 2:
            continue
        here = np.array(centre[node - 1])
        arms = []
        for child in children:
            pixels = chains[via[child] - 1]
            gap = np.linalg.norm(pixels - here, axis=1)
            inner = 0.0
            if reach is not None:
                inner = float(reach[round(float(here[0])), round(float(here[1]))])
            near = pixels[(gap >= inner) & (gap <= inner + FORK_REACH)]
            if len(near) < 3:
                near = pixels[gap <= FORK_REACH]
            if len(near) >= 3:
                arms.append((len(pixels), _heading(near, here)))
        arms.sort(key=lambda arm: -arm[0])
        if len(arms) >= 2:
            u, v = arms[0][1], arms[1][1]
            cosine = float(np.dot(u, v) / max(np.linalg.norm(u) * np.linalg.norm(v), 1e-9))
            angles.append(float(np.degrees(np.arccos(np.clip(cosine, -1, 1)))))
    return tips, _strahler(tree, root), angles


def _label_max(values: np.ndarray, labels: np.ndarray, count: int) -> np.ndarray:
    """The largest of ``values`` in each label 1..count (``ndimage.maximum`` sorts the whole
    picture; this reads only the labelled pixels)."""
    found = np.full(count + 1, -np.inf)
    inside = labels > 0
    np.maximum.at(found, labels[inside], np.asarray(values, dtype=np.float64)[inside])
    return found[1:]


def _significant(skeleton: np.ndarray, reach: np.ndarray) -> np.ndarray:
    """A medial axis without the spurs that bumps of a wall grow: a free-ended chain that leaves a
    branch point stays when it is longer than the half-width where it leaves (``reach``, its largest
    along it) plus ``SPUR``, so when it reaches ``SPUR`` px beyond the wall it branches from. A twig
    of a fjord does; the lobes of a fjord's wall do not."""
    for _ in range(3):
        labels, count, junction = _chains(skeleton)
        if not count or not junction.any():
            return skeleton
        index = np.arange(1, count + 1)
        free_end = skeleton & (_neighbours(skeleton) == 1)
        near_junction = ndimage.binary_dilation(junction, EIGHT)
        lengths = ndimage.sum(labels > 0, labels, index)
        ends = ndimage.sum(free_end, labels, index)
        joined = _label_max(near_junction, labels, count)
        base = _label_max(reach, labels, count)
        spurs = index[(lengths < SPUR + base) & (ends >= 1) & (joined > 0)]
        if not len(spurs):
            return skeleton
        skeleton = skeletonize(skeleton & ~np.isin(labels, spurs))
    return skeleton


def _without_specks(land: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The land without pieces under ``SPECK`` px, and its pieces' labels (0 for sea)."""
    pieces, _ = ndimage.label(land, structure=EIGHT)
    sizes = np.bincount(pieces.ravel())
    sizes[0] = 0
    kept = sizes[pieces] >= SPECK
    return kept, np.where(kept, pieces, 0)


def _sea_axis(land: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The sea's medial axis where both its banks are one land piece (gulfs, fjords, cracks; not the
    passages between islands, nor straits, which ``straits`` measures), and the sea's half-width.
    The frame is padded with sea, so no axis runs to it, and specks are sea."""
    land, pieces = _without_specks(land)
    if not land.any():
        return np.zeros_like(land), np.full(land.shape, np.inf)
    sea = np.pad(~land, PAD, constant_values=True)
    reach = ndimage.distance_transform_edt(sea)
    axis = _significant(skeletonize(sea), reach)[PAD:-PAD, PAD:-PAD]
    reach = reach[PAD:-PAD, PAD:-PAD]
    _, (rows, columns) = ndimage.distance_transform_edt(~land, return_indices=True)
    owner = pieces[rows, columns]
    change = np.zeros_like(land)
    change[:, 1:] |= owner[:, 1:] != owner[:, :-1]
    change[1:] |= owner[1:] != owner[:-1]
    between = ndimage.binary_dilation(change, EIGHT, iterations=2)
    return axis & ~between & ~land, reach


def _land_axis(land: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The land's medial axis (specks left out) and the land's half-width."""
    land, _ = _without_specks(land)
    padded = np.pad(land, PAD, constant_values=False)
    reach = ndimage.distance_transform_edt(padded)
    axis = _significant(skeletonize(padded), reach)[PAD:-PAD, PAD:-PAD]
    return axis, reach[PAD:-PAD, PAD:-PAD]


def _stem(pixels: np.ndarray, start: int) -> np.ndarray:
    """The longest of the shortest paths from pixel ``start`` through an 8-connected set of pixels:
    a network's main course from its mouth."""
    index = {(int(r), int(c)): i for i, (r, c) in enumerate(pixels)}
    rows, columns, weights = [], [], []
    for i, (r, c) in enumerate(pixels):
        for dr, dc, weight in ((0, 1, 1.0), (1, 0, 1.0), (1, 1, np.sqrt(2)), (1, -1, np.sqrt(2))):
            j = index.get((int(r) + dr, int(c) + dc))
            if j is not None:
                rows += [i, j]
                columns += [j, i]
                weights += [weight, weight]
    graph = coo_matrix((weights, (rows, columns)), shape=(len(pixels),) * 2).tocsr()
    distance, previous = dijkstra(graph, indices=start, return_predecessors=True)
    distance[~np.isfinite(distance)] = -1
    path = [int(np.argmax(distance))]
    while path[-1] != start and previous[path[-1]] >= 0:
        path.append(int(previous[path[-1]]))
    return pixels[path[::-1]]


def _networks(
    axis: np.ndarray, reach: np.ndarray, radius: int, kind: str
) -> tuple[dict[str, float], dict[str, list[float]]]:
    """The networks of ``axis`` narrower than ``2 * radius`` px, of ``MIN_CHANNEL`` px or more; a
    network's mouth is where it meets the wider axis. Per network its stem (``_stem`` from the
    mouth): length, length over chord, bend, width and its variation, and its net turning from the
    mouth (signed: whether the networks of a mask bend the same way). Per network of two or more
    branch points its tree (``_network``): tips, Strahler order, fork angles."""
    name = f"{kind}_r{radius}"
    narrow = axis & (reach <= radius)
    near_wide = ndimage.binary_dilation(axis & (reach > radius), EIGHT)
    labels, count = ndimage.label(narrow, structure=EIGHT)
    index = np.arange(1, count + 1)
    lengths = ndimage.sum(narrow, labels, index) if count else np.zeros(0)
    clusters, cluster_count = ndimage.label(narrow & (_neighbours(narrow) >= 3), EIGHT)
    owners = _label_max(labels, clusters, cluster_count)
    forks = np.bincount(owners.astype(np.int64), minlength=count + 1)[1:]
    items: dict[str, list[float]] = {
        f"{name}_{stat}": []
        for stat in (
            "length",
            "tortuosity",
            "bend",
            "width",
            "width_variation",
            "turn",
            "tips",
            "order",
            "fork_angle",
        )
    }
    sides = {+1: 0, -1: 0}
    trees = 0
    boxes = ndimage.find_objects(labels)
    for label in index[lengths >= MIN_CHANNEL]:
        window = tuple(slice(max(s.start - 1, 0), s.stop + 1) for s in boxes[label - 1])
        own = labels[window] == label
        pixels = np.argwhere(own)
        mouth = near_wide[window] & own
        target = np.argwhere(mouth).mean(axis=0) if mouth.any() else pixels[0]
        path = _stem(pixels, int(np.argmin(np.linalg.norm(pixels - target, axis=1))))
        length = float(np.linalg.norm(np.diff(path, axis=0), axis=1).sum())
        if length < MIN_CHANNEL / 2:
            continue
        chord = float(np.linalg.norm(path[-1] - path[0]))
        width = 2 * reach[window][path[:, 0], path[:, 1]]
        direction = _turning(path, PATH_SIGMA)
        items[f"{name}_length"].append(length)
        items[f"{name}_tortuosity"].append(length / max(chord, 1.0))
        items[f"{name}_width"].append(float(width.mean()))
        items[f"{name}_width_variation"].append(float(width.std() / max(width.mean(), 1.0)))
        if len(direction) > 1:
            net = float(direction[-1] - direction[0])
            items[f"{name}_bend"].append(float(np.abs(np.diff(direction)).sum() / length))
            items[f"{name}_turn"].append(float(np.degrees(abs(net))))
            if abs(net) >= np.radians(ARM_TURN):
                sides[1 if net > 0 else -1] += 1
        if forks[label - 1] >= 2:
            tips, order, angles = _network(own, mouth, reach[window])
            trees += 1
            items[f"{name}_tips"].append(float(tips))
            items[f"{name}_order"].append(float(order))
            items[f"{name}_fork_angle"].extend(angles)
    bent = sides[1] + sides[-1]
    scalars = {
        f"{name}_networks": float(len(items[f"{name}_length"])),
        f"{name}_trees": float(trees),
        f"{name}_total_length": float(sum(items[f"{name}_length"])),
        # how one-sided the bent networks are, whichever side (a mirror swaps the sides)
        f"{name}_one_sided": abs(sides[1] - sides[-1]) / max(bent, 1),
    }
    return scalars, items


def channels(land: np.ndarray) -> tuple[dict[str, float], dict[str, list[float]]]:
    """Sea channels inside the land at the widths of ``CHANNEL_RADII``: fjord trees and their
    twigs, winding cracks and sea fingers (``_networks`` of the sea's axis, ``_sea_axis``)."""
    axis, reach = _sea_axis(land)
    scalars: dict[str, float] = {}
    items: dict[str, list[float]] = {}
    for radius in CHANNEL_RADII:
        found, more = _networks(axis, reach, radius, "sea")
        scalars.update(found)
        items.update(more)
    return scalars, items


def arms(land: np.ndarray) -> tuple[dict[str, float], dict[str, list[float]]]:
    """Land arms narrower than ``2 * ARM_RADIUS`` px: peninsulas, swept arms and hooks
    (``_networks`` of the land's axis)."""
    axis, reach = _land_axis(land)
    return _networks(axis, reach, ARM_RADIUS, "land")


def _gaps(pieces: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """For every two land pieces that face each other across the sea (neighbours in the sea's
    division by nearest piece), the narrowest gap between them, up to ``CHAIN_GAP``."""
    distance, (rows, columns) = ndimage.distance_transform_edt(pieces == 0, return_indices=True)
    owner = pieces[rows, columns]
    first, second, gap = [], [], []
    for a, b, da, db in (
        (owner[:, 1:], owner[:, :-1], distance[:, 1:], distance[:, :-1]),
        (owner[1:], owner[:-1], distance[1:], distance[:-1]),
    ):
        differ = a != b
        width = (da + db)[differ]
        close = width <= CHAIN_GAP
        first.append(np.minimum(a[differ], b[differ])[close])
        second.append(np.maximum(a[differ], b[differ])[close])
        gap.append(width[close])
    first_all, second_all, gap_all = (np.concatenate(x) for x in (first, second, gap))
    order = np.argsort(gap_all, kind="stable")
    key = first_all[order].astype(np.int64) * (int(pieces.max()) + 1) + second_all[order]
    _, unique = np.unique(key, return_index=True)
    chosen = order[unique]
    return first_all[chosen], second_all[chosen], gap_all[chosen]


def _axes(land: np.ndarray, pieces: np.ndarray, labels: np.ndarray) -> np.ndarray:
    """The main axis (unit vector, rows and columns) and elongation of each piece in ``labels``."""
    rows, columns = np.indices(land.shape, dtype=np.float64)
    mean = [ndimage.mean(x, pieces, labels) for x in (rows, columns)]
    second = [
        ndimage.mean(x, pieces, labels) for x in (rows * rows, columns * columns, rows * columns)
    ]
    var_r = np.asarray(second[0]) - np.asarray(mean[0]) ** 2
    var_c = np.asarray(second[1]) - np.asarray(mean[1]) ** 2
    cov = np.asarray(second[2]) - np.asarray(mean[0]) * np.asarray(mean[1])
    angle = 0.5 * np.arctan2(2 * cov, var_r - var_c)
    spread = np.sqrt(((var_r - var_c) / 2) ** 2 + cov**2)
    major = (var_r + var_c) / 2 + spread
    minor = np.maximum((var_r + var_c) / 2 - spread, 1e-6)
    return np.column_stack([np.cos(angle), np.sin(angle), np.sqrt(major / minor)])


def island_chains(
    land: np.ndarray,
) -> tuple[dict[str, float], dict[str, list[float]]]:
    """Island arcs and trails: islands (``SPECK`` px to ``MAINLAND_SHARE`` of the land) linked to
    their neighbours across gaps up to ``CHAIN_GAP`` px, by the shortest links that join them (a
    minimum spanning tree); a chain is a joined group of ``MIN_CHAIN`` or more. Per chain: its
    islands, its course (the longest path through the tree between island centres): straightness
    (chord over length), net turning and how much of the turning goes one way (an arc turns one
    way, a zigzag both), and how well its elongated islands lie along it."""
    _, pieces = _without_specks(land)
    sizes = np.bincount(pieces.ravel())
    sizes[0] = 0
    labels = np.nonzero((sizes > 0) & (sizes < MAINLAND_SHARE * max(int(sizes.sum()), 1)))[0]
    items: dict[str, list[float]] = {
        "chain_islands": [],
        "chain_straightness": [],
        "chain_turn": [],
        "chain_one_way": [],
        "chain_alignment": [],
    }
    scalars = {"island_chains": 0.0, "chained_share": 0.0}
    if len(labels) < MIN_CHAIN:
        return scalars, items
    index = np.full(int(pieces.max()) + 1, -1)
    index[labels] = np.arange(len(labels))
    first, second, gap = _gaps(pieces)
    keep = (index[first] >= 0) & (index[second] >= 0)
    graph = coo_matrix(
        (gap[keep] + 0.5, (index[first[keep]], index[second[keep]])), shape=(len(labels),) * 2
    )
    tree = minimum_spanning_tree(graph.tocsr())
    tree = (tree + tree.T).tocsr()
    groups, member = connected_components(tree, directed=False)
    centres = np.array(ndimage.center_of_mass(land, pieces, labels))
    shape = _axes(land, pieces, labels)
    chained = 0
    for group in range(groups):
        members = np.nonzero(member == group)[0]
        if len(members) < MIN_CHAIN:
            continue
        chained += len(members)
        sub = tree[members][:, members].tocoo()
        where = centres[members]
        span = np.linalg.norm(where[sub.row] - where[sub.col], axis=1)
        geometric = coo_matrix((span, (sub.row, sub.col)), shape=sub.shape).tocsr()
        end = int(np.argmax(dijkstra(geometric, indices=0)))
        reach, previous = dijkstra(geometric, indices=end, return_predecessors=True)
        path = [int(np.argmax(reach))]
        while path[-1] != end:
            path.append(int(previous[path[-1]]))
        course = where[path]
        steps = np.diff(course, axis=0)
        length = float(np.linalg.norm(steps, axis=1).sum())
        heading = np.unwrap(np.arctan2(steps[:, 0], steps[:, 1]))
        turns = np.diff(heading)
        items["chain_islands"].append(float(len(members)))
        items["chain_straightness"].append(float(np.linalg.norm(course[-1] - course[0]) / length))
        if len(turns):
            items["chain_turn"].append(float(np.degrees(abs(turns.sum()))))
            items["chain_one_way"].append(float(abs(turns.sum()) / max(np.abs(turns).sum(), 1e-9)))
        for n in range(1, len(path) - 1):
            axis_r, axis_c, elongation = shape[members[path[n]]]
            if elongation >= ELONGATED:
                along = course[n + 1] - course[n - 1]
                cosine = abs(axis_r * along[0] + axis_c * along[1]) / max(
                    np.linalg.norm(along), 1e-9
                )
                items["chain_alignment"].append(float(cosine))
    scalars["island_chains"] = float(len(items["chain_islands"]))
    scalars["chained_share"] = chained / len(labels)
    return scalars, items


def _net_turning(contour: np.ndarray, sigma: float, window: int) -> tuple[np.ndarray, bool]:
    """Net turning over ``window`` samples, starting at each sample of a coast line; for a closed
    coast it runs once round the loop and wraps, so it does not depend on where the loop starts."""
    if not np.allclose(contour[0], contour[-1]):
        direction = _turning(contour, sigma, CURL_STEP)
        if len(direction) <= window:
            return np.zeros(0), False
        return direction[window:] - direction[:-window], False
    loop = contour[:-1].astype(np.float64)
    smooth = ndimage.gaussian_filter1d(loop, sigma, axis=0, mode="wrap")
    length = float(np.linalg.norm(np.diff(np.vstack([smooth, smooth[:1]]), axis=0), axis=1).sum())
    samples = round(length / CURL_STEP)
    if samples <= window:
        return np.zeros(0), True
    # three times round the smoothed loop, sampled as one line; one round from the middle one
    direction = _directions(np.concatenate([smooth, smooth, smooth]), CURL_STEP)[0]
    start = round(length / CURL_STEP)
    middle = direction[start : start + samples + window]
    if len(middle) < samples + window:
        return np.zeros(0), True
    return middle[window:] - middle[:-window], True


def _disjoint_peaks(magnitude: np.ndarray, window: int, *, closed: bool) -> list[int]:
    """Stretches turning ``CURL_DEGREES`` or more: the strongest first, then each next strongest
    that is ``window`` samples or more from every one taken (round the loop for a closed coast)."""
    taken: list[int] = []
    size = len(magnitude)
    for i in np.argsort(-magnitude, kind="stable"):
        if magnitude[i] < CURL_DEGREES:
            break
        if taken:
            gaps = np.abs(np.array(taken) - i)
            if closed:
                gaps = np.minimum(gaps, size - gaps)
            if gaps.min() < window:
                continue
        taken.append(int(i))
    return taken


def curls(grey: np.ndarray) -> tuple[dict[str, float], dict[str, list[float]]]:
    scalars = {}
    items: dict[str, list[float]] = {}
    contours = find_contours(grey.astype(np.float32), LAND_LEVEL - 0.5)
    contours = [c for c in contours if len(c) >= MIN_CONTOUR]
    for sigma in CURL_SIGMAS:
        name = f"s{int(sigma)}"
        window = max(1, int(CURL_WINDOW * sigma / CURL_STEP))
        found = {+1: 0, -1: 0}
        spirals = 0
        peaks: list[float] = []
        for contour in contours:
            net, closed = _net_turning(contour, sigma, window)
            if not len(net):
                continue
            magnitude = np.degrees(np.abs(net))
            peaks.append(float(magnitude.max()))
            for i in _disjoint_peaks(magnitude, window, closed=closed):
                found[1 if net[i] > 0 else -1] += 1
                spirals += int(magnitude[i] >= 360)
        total = found[1] + found[-1]
        scalars[f"curls_{name}"] = float(total)
        # how one-sided the curls are, whichever side (a mirror swaps the sides)
        scalars[f"curls_{name}_one_sided"] = abs(found[1] - found[-1]) / max(total, 1)
        scalars[f"spirals_{name}"] = float(spirals)
        items[f"turn_peak_{name}"] = peaks
    return scalars, items


def islands(land: np.ndarray) -> tuple[dict[str, float], dict[str, list[float]]]:
    pieces, _ = ndimage.label(land)
    sizes = np.bincount(pieces.ravel())
    sizes[0] = 0
    total = max(int(sizes.sum()), 1)
    main = sizes >= MAINLAND_SHARE * total
    small = (sizes >= SPECK) & ~main
    items: dict[str, list[float]] = {"island_log_area": [], "island_to_mainland": []}
    items["island_spacing"] = []
    labels = np.nonzero(small)[0]
    if len(labels):
        reach = ndimage.distance_transform_edt(~main[pieces])
        items["island_log_area"] = np.log10(sizes[labels]).tolist()
        items["island_to_mainland"] = ndimage.minimum(reach, pieces, labels).tolist()
        if len(labels) > 1:
            centres = np.array(ndimage.center_of_mass(land, pieces, labels))
            gaps, _ = cKDTree(centres).query(centres, k=2)
            items["island_spacing"] = gaps[:, 1].tolist()
    scalars = {"islands": float(len(labels)), "mainlands": float(main.sum())}
    scalars["island_share"] = float(sizes[labels].sum() / total) if len(labels) else 0.0
    return scalars, items


def inland_water(land: np.ndarray) -> tuple[dict[str, float], dict[str, list[float]]]:
    seas, count = ndimage.label(~land)
    sizes = np.bincount(seas.ravel())
    border = np.unique(np.r_[seas[0], seas[-1], seas[:, 0], seas[:, -1]])
    inner = np.ones(count + 1, dtype=bool)
    inner[0] = False
    inner[border] = False
    kept = inner & (sizes >= SPECK)
    areas = sizes[kept]
    scalars = {
        "inland_waters": float(kept.sum()),
        "inland_seas_500": float((areas >= 500).sum()),
        "inland_water_share": float(areas.sum() / max(int(land.sum()), 1)),
    }
    return scalars, {"inland_log_area": np.log10(areas).tolist() if len(areas) else []}


def gulfs(land: np.ndarray) -> tuple[dict[str, float], dict[str, list[float]]]:
    """Gulfs and crescents: the sea that a closing by a disc of ``GULF_RADIUS`` fills, by piece.

    Per gulf of ``BIG_GULF`` px or more: its size and its enclosure, the share of its rim that is
    land (a crescent's bay is nearly all land round, a broad bight half open).
    """
    filled = analyze._closed(land, GULF_RADIUS) & ~land  # noqa: SLF001 - 072's closing
    pieces, count = ndimage.label(filled)
    sizes = np.bincount(pieces.ravel())
    big = [label for label in range(1, count + 1) if sizes[label] >= BIG_GULF]
    rim_land = ndimage.binary_dilation(land, EIGHT)
    open_sea = ~land & ~filled
    rim_sea = ndimage.binary_dilation(open_sea, EIGHT)
    items: dict[str, list[float]] = {"gulf_log_area": [], "gulf_enclosure": []}
    boxes = ndimage.find_objects(pieces)
    for label in big:
        window = tuple(slice(max(0, s.start - 1), s.stop + 1) for s in boxes[label - 1])
        own = pieces[window] == label
        rim = own & ~ndimage.binary_erosion(own, EIGHT)
        by_land = int((rim & rim_land[window]).sum())
        by_sea = int((rim & rim_sea[window]).sum())
        items["gulf_log_area"].append(float(np.log10(sizes[label])))
        items["gulf_enclosure"].append(by_land / max(by_land + by_sea, 1))
    enclosed = sum(1 for value in items["gulf_enclosure"] if value >= CRESCENT_ENCLOSURE)
    return {"gulfs": float(len(big)), "enclosed_gulfs": float(enclosed)}, items


def edge(grey: np.ndarray) -> dict[str, float]:
    land = grey >= LAND_LEVEL
    coast = land ^ ndimage.binary_erosion(land, EIGHT, border_value=1)
    coast |= ~land & ndimage.binary_dilation(land, EIGHT)
    mid = (grey > 16) & (grey < 239)
    around = ndimage.convolve(land.astype(np.float32), EIGHT.astype(np.float32), mode="nearest")
    share = (around - land) / 8
    follow = 0.0
    if mid.sum() > 50:
        follow = float(spearmanr(grey[mid], share[mid]).statistic)
    return {
        "edge_grey_share": float((mid & coast).sum() / max(int(coast.sum()), 1)),
        "edge_follows_land": follow,
    }


def character(land: np.ndarray) -> dict[str, float]:
    result = {}
    side = land.shape[0] // GRID
    for radius in ROUGH_RADII:
        closed = analyze._closed(land, radius)  # noqa: SLF001 - 072's closing
        cut = closed & ~land
        values = []
        for row in range(GRID):
            for column in range(GRID):
                rows = slice(row * side, (row + 1) * side)
                cell = (rows, slice(column * side, (column + 1) * side))
                area = int(closed[cell].sum())
                if area >= MIN_CELL_LAND:
                    values.append(cut[cell].sum() / area)
        spread = float(np.std(values) / max(np.mean(values), 1e-6)) if len(values) > 1 else 0.0
        result[f"rough_r{radius}_spread"] = spread
    return result


def _over_turns(
    detector: Callable[[np.ndarray], tuple[dict[str, float], dict[str, list[float]]]],
    land: np.ndarray,
) -> tuple[dict[str, float], dict[str, list[float]]]:
    """A detector over the eight turns and mirrors of the mask: its scalars averaged, its items
    pooled. Thinning (``skeletonize``) is not exactly symmetric, so a network near a threshold can
    count in one orientation and not in another; the average does not depend on the orientation."""
    scalars: dict[str, float] = {}
    items: dict[str, list[float]] = {}
    for turn in range(8):
        found, more = detector(np.ascontiguousarray(d4(land, turn)))
        for name, value in found.items():
            scalars[name] = scalars.get(name, 0.0) + value / 8
        for name, values in more.items():
            items.setdefault(name, []).extend(values)
    return scalars, items


def measure(path: Path) -> dict[str, dict]:
    """Every detector on the mask at ``path``: {"scalars": {...}, "items": {...}}."""
    grey = load(path)
    land = grey >= LAND_LEVEL
    scalars: dict[str, float] = {}
    items: dict[str, list[float]] = {}
    scalars.update({name: float(value) for name, value in analyze.measure(path).items()})
    found = structure.measure(path)
    scalars.update({f"sc_{name}": float(value) for name, value in found.items()})
    for detector in (straits, islands, inland_water, gulfs, island_chains):
        more_scalars, more_items = detector(land)
        scalars.update(more_scalars)
        items.update(more_items)
    for detector in (channels, arms):
        more_scalars, more_items = _over_turns(detector, land) if TURNS else detector(land)
        scalars.update(more_scalars)
        items.update(more_items)
    more_scalars, more_items = curls(grey)
    scalars.update(more_scalars)
    items.update(more_items)
    scalars.update(edge(grey))
    scalars.update(character(land))
    return {"scalars": scalars, "items": items}
