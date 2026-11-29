// The land editor's document: layers of kinds on a sheet. A layer is its own picture (a buffer of
// kinds, or EMPTY where it shows what lies below) with a rectangle on the sheet. Moving a layer
// changes the rectangle only, and so does resizing it (the buffer is read nearest-pixel at the
// rectangle's size), so nothing is lost by either: what a layer holds outside the sheet comes back
// when it is dragged back. What the generator gets is the flattened sheet, the visible layers
// from the lowest up, with the sea beneath them all. Nothing here touches the page, so the layers
// and their tools are tested without one.

import {
  DEFAULT_RULE,
  KINDS,
  SEA,
  isGround,
  isTerrain,
  type Box,
  type Rule,
} from "./landEditor";

/** A pixel of a layer that is nothing: what is below it shows. (The sea is a kind, and covers.) */
export const EMPTY = 255;

/** How many changes can be undone. */
export const MAX_UNDO = 80;
/** The undo gives up its oldest changes beyond this many changed pixels in all. */
export const MAX_UNDO_PIXELS = 24_000_000;
/** The most layers a drawing holds. */
export const MAX_LAYERS = 64;
/** The most pixels a layer may take on the sheet (a resize stops there). */
export const MAX_LAYER_PIXELS = 16_000_000;
/** How far from the sheet a layer may be dragged. */
export const MAX_OFFSET = 60_000;

export interface Rect {
  left: number;
  top: number;
  width: number;
  height: number;
}

export interface Layer extends Rect {
  id: number;
  name: string;
  visible: boolean;
  /** The layer's own picture: kinds, or EMPTY, ``bw`` by ``bh``. */
  pixels: Uint8Array;
  bw: number;
  bh: number;
  /** Changes with every change of the layer's look, for the pictures made of it. */
  rev: number;
}

/** What a layer is made of when it is put in a drawing. */
export interface LayerInit extends Rect {
  name: string;
  visible?: boolean;
  pixels: Uint8Array;
  bw: number;
  bh: number;
}

interface Entry {
  undo(): void;
  redo(): void;
  /** What it keeps, in pixels, for the undo's limit. */
  cost: number;
}

interface Snapshot {
  layers: Layer[];
  activeId: number;
}

/** The pixel of the layer's buffer that the sheet pixel (x, y) shows: nearest, as the generator
 * lays a picture of another size on the sheet (``rnw.landeditor.to_editor``). */
export function readAt(layer: Layer, x: number, y: number): number {
  const dx = x - layer.left;
  const dy = y - layer.top;
  if (dx < 0 || dy < 0 || dx >= layer.width || dy >= layer.height) return EMPTY;
  const bx = layer.width === layer.bw ? dx : Math.floor((dx * layer.bw) / layer.width);
  const by = layer.height === layer.bh ? dy : Math.floor((dy * layer.bh) / layer.height);
  return layer.pixels[by * layer.bw + bx]!;
}

export function isStretched(layer: Layer): boolean {
  return layer.width !== layer.bw || layer.height !== layer.bh;
}

/** A box with no pixel in it: nothing to flatten again. */
const NOTHING: Box = { x0: 0, y0: 0, x1: -1, y1: -1 };

/** The rectangle as a box of pixels. */
function boxOf(rect: Rect): Box {
  return { x0: rect.left, y0: rect.top, x1: rect.left + rect.width - 1, y1: rect.top + rect.height - 1 };
}

function union(a: Box, b: Box): Box {
  return { x0: Math.min(a.x0, b.x0), y0: Math.min(a.y0, b.y0), x1: Math.max(a.x1, b.x1), y1: Math.max(a.y1, b.y1) };
}

/** A rectangle that keeps the layer's buffer a picture of at least a pixel and the layer on the
 * sheet's side of the world. */
export function clampRect(rect: Rect): Rect {
  let width = Math.max(1, Math.round(rect.width));
  let height = Math.max(1, Math.round(rect.height));
  if (width * height > MAX_LAYER_PIXELS) {
    const shrink = Math.sqrt(MAX_LAYER_PIXELS / (width * height));
    width = Math.max(1, Math.floor(width * shrink));
    height = Math.max(1, Math.floor(height * shrink));
  }
  const left = Math.max(-MAX_OFFSET, Math.min(MAX_OFFSET, Math.round(rect.left)));
  const top = Math.max(-MAX_OFFSET, Math.min(MAX_OFFSET, Math.round(rect.top)));
  return { left, top, width, height };
}

/** The buffer at the size the layer is shown, read nearest-pixel (the layer itself is not changed). */
function resampled(layer: Layer): Uint8Array {
  if (!isStretched(layer)) return layer.pixels;
  const { width, height, bw, bh } = layer;
  const out = new Uint8Array(width * height);
  const columns = new Int32Array(width);
  for (let x = 0; x < width; x++) columns[x] = Math.floor((x * bw) / width);
  for (let y = 0; y < height; y++) {
    const row = Math.floor((y * bh) / height) * bw;
    const at = y * width;
    for (let x = 0; x < width; x++) out[at + x] = layer.pixels[row + columns[x]!]!;
  }
  return out;
}

/** The layer's buffer made the size it is shown, so that one pixel of it is one pixel of the sheet. */
function bake(layer: Layer): void {
  if (!isStretched(layer)) return;
  layer.pixels = resampled(layer);
  layer.bw = layer.width;
  layer.bh = layer.height;
}

/** The layer's buffer grown, with empty pixels, until it covers the box. */
function cover(layer: Layer, box: Box): void {
  const right = layer.left + layer.width - 1;
  const bottom = layer.top + layer.height - 1;
  if (box.x0 >= layer.left && box.y0 >= layer.top && box.x1 <= right && box.y1 <= bottom) return;
  const left = Math.min(layer.left, box.x0);
  const top = Math.min(layer.top, box.y0);
  const width = Math.max(right, box.x1) - left + 1;
  const height = Math.max(bottom, box.y1) - top + 1;
  const pixels = new Uint8Array(width * height).fill(EMPTY);
  for (let row = 0; row < layer.bh; row++) {
    pixels.set(layer.pixels.subarray(row * layer.bw, (row + 1) * layer.bw), (layer.top - top + row) * width + (layer.left - left));
  }
  layer.pixels = pixels;
  layer.bw = width;
  layer.bh = height;
  layer.left = left;
  layer.top = top;
  layer.width = width;
  layer.height = height;
}

const contents = new WeakMap<Uint8Array, { rev: number; box: Box | null }>();

/** The box of the layer's buffer (in its own pixels) that holds everything on it, or null when
 * it holds nothing. */
export function contentBox(layer: Layer): Box | null {
  const kept = contents.get(layer.pixels);
  if (kept && kept.rev === layer.rev) return kept.box;
  const { pixels, bw, bh } = layer;
  let x0 = bw;
  let y0 = bh;
  let x1 = -1;
  let y1 = -1;
  for (let y = 0; y < bh; y++) {
    const row = y * bw;
    for (let x = 0; x < bw; x++) {
      if (pixels[row + x] === EMPTY) continue;
      if (x < x0) x0 = x;
      if (x > x1) x1 = x;
      if (y < y0) y0 = y;
      y1 = y;
    }
  }
  const box = x1 < 0 ? null : { x0, y0, x1, y1 };
  contents.set(pixels, { rev: layer.rev, box });
  return box;
}

/** The rectangle of the sheet that what is on the layer takes (the layer's frame), or null when it
 * holds nothing. It is what the move tool shows and holds: a layer drawn with a few strokes is
 * as large as they are, not as large as its buffer. */
export function frameOf(layer: Layer): Rect | null {
  const box = contentBox(layer);
  if (!box) return null;
  const left = layer.left + Math.ceil((box.x0 * layer.width) / layer.bw);
  const top = layer.top + Math.ceil((box.y0 * layer.height) / layer.bh);
  const right = layer.left + Math.ceil(((box.x1 + 1) * layer.width) / layer.bw);
  const bottom = layer.top + Math.ceil(((box.y1 + 1) * layer.height) / layer.bh);
  return { left, top, width: Math.max(1, right - left), height: Math.max(1, bottom - top) };
}

/** The frame the layer would have shown at its buffer's own size (one pixel of it to a pixel of the sheet). */
export function originalFrame(layer: Layer): Rect | null {
  const frame = frameOf(layer);
  const box = contentBox(layer);
  if (!frame || !box) return null;
  return { left: frame.left, top: frame.top, width: box.x1 - box.x0 + 1, height: box.y1 - box.y0 + 1 };
}

/** The layer's buffer cut down to the box (an unstretched layer: it looks the same). */
function crop(layer: Layer, box: Box): void {
  const width = box.x1 - box.x0 + 1;
  const height = box.y1 - box.y0 + 1;
  const pixels = new Uint8Array(width * height);
  for (let row = 0; row < height; row++) {
    pixels.set(layer.pixels.subarray((box.y0 + row) * layer.bw + box.x0, (box.y0 + row) * layer.bw + box.x1 + 1), row * width);
  }
  layer.pixels = pixels;
  layer.left += box.x0;
  layer.top += box.y0;
  layer.bw = width;
  layer.bh = height;
  layer.width = width;
  layer.height = height;
}

/** What of a layer a pointer holds: the layer itself, or one of its eight handles. */
export type Grip = "move" | "n" | "s" | "e" | "w" | "nw" | "ne" | "sw" | "se";

/** The rectangle a layer takes when a grip of it that began at ``start`` is dragged by (dx, dy)
 * sheet pixels. A corner keeps the proportions unless ``free``; the edge opposite the grip stays
 * where it is, and the layer is never turned inside out. */
export function dragRect(start: Rect, grip: Grip, dx: number, dy: number, free = false): Rect {
  if (grip === "move") return { ...start, left: start.left + Math.round(dx), top: start.top + Math.round(dy) };
  const west = grip.includes("w");
  const east = grip.includes("e");
  const north = grip.includes("n");
  const south = grip.includes("s");
  const right = start.left + start.width;
  const bottom = start.top + start.height;
  let width = start.width + (east ? dx : west ? -dx : 0);
  let height = start.height + (south ? dy : north ? -dy : 0);
  if (!free && grip.length === 2) {
    const wide = width / start.width;
    const tall = height / start.height;
    const factor = Math.abs(wide - 1) > Math.abs(tall - 1) ? wide : tall;
    width = start.width * factor;
    height = start.height * factor;
  }
  width = Math.max(1, Math.round(width));
  height = Math.max(1, Math.round(height));
  return { left: west ? right - width : start.left, top: north ? bottom - height : start.top, width, height };
}

/** The rectangle of the same proportions as ``rect`` that is the largest to fit in the box, centred in it. */
export function fitRect(rect: Rect, box: Box): Rect {
  const width = box.x1 - box.x0 + 1;
  const height = box.y1 - box.y0 + 1;
  const scale = Math.min(width / rect.width, height / rect.height);
  const fitted = { width: Math.max(1, Math.floor(rect.width * scale)), height: Math.max(1, Math.floor(rect.height * scale)) };
  return { left: box.x0 + Math.floor((width - fitted.width) / 2), top: box.y0 + Math.floor((height - fitted.height) / 2), ...fitted };
}

/** A hash of kinds, to know a drawing again. */
export function hashKinds(kinds: Uint8Array): number {
  let hash = 0x811c9dc5;
  for (let i = 0; i < kinds.length; i++) {
    hash ^= kinds[i]!;
    hash = Math.imul(hash, 0x01000193);
  }
  return hash >>> 0;
}

export class Doc {
  readonly width: number;
  readonly height: number;
  layers: Layer[] = [];
  activeId = 0;
  /** The flattened sheet: what the generator gets (never EMPTY). */
  readonly kinds: Uint8Array;
  private nextId = 1;
  private revision = 0;
  private undone: Entry[] = [];
  private redone: Entry[] = [];
  private pixels = 0;
  private box: Box | null = null;
  private base: Uint8Array | null = null;
  private target: Layer | null = null;
  /** The layers as they were before a stroke made the drawn-on layer fit to be drawn on. */
  private pre: Snapshot | null = null;
  private moving: { id: number; before: Snapshot; rect: Rect; frame: Rect } | null = null;

  constructor(width: number, height: number, name = "Layer 1") {
    this.width = width;
    this.height = height;
    this.kinds = new Uint8Array(width * height);
    this.layers = [this.blank(name)];
    this.activeId = this.layers[0]!.id;
  }

  /** A drawing of these layers, lowest first. */
  static of(width: number, height: number, inits: readonly LayerInit[], active = inits.length - 1): Doc {
    const doc = new Doc(width, height);
    doc.layers = [];
    for (const init of inits) doc.layers.push(doc.make(init));
    if (!doc.layers.length) doc.layers.push(doc.blank("Layer 1"));
    doc.activeId = doc.layers[Math.max(0, Math.min(active, doc.layers.length - 1))]!.id;
    doc.recomposite(doc.sheetBox());
    doc.takeDirty();
    return doc;
  }

  // -- the layers ------------------------------------------------------------------------------

  private sheetBox(): Box {
    return { x0: 0, y0: 0, x1: this.width - 1, y1: this.height - 1 };
  }

  private make(init: LayerInit): Layer {
    if (init.pixels.length !== init.bw * init.bh) throw new Error("The layer's picture is not its size");
    const rect = clampRect(init);
    return {
      id: this.nextId++,
      name: init.name,
      visible: init.visible ?? true,
      pixels: init.pixels,
      bw: init.bw,
      bh: init.bh,
      ...rect,
      rev: ++this.revision,
    };
  }

  /** A layer with nothing on it, as large as the sheet. */
  private blank(name: string): Layer {
    return this.make({
      name,
      pixels: new Uint8Array(this.width * this.height).fill(EMPTY),
      bw: this.width,
      bh: this.height,
      left: 0,
      top: 0,
      width: this.width,
      height: this.height,
    });
  }

  get active(): Layer {
    return this.layers.find((layer) => layer.id === this.activeId) ?? this.layers[this.layers.length - 1]!;
  }

  layer(id: number): Layer | undefined {
    return this.layers.find((layer) => layer.id === id);
  }

  indexOf(id: number): number {
    return this.layers.findIndex((layer) => layer.id === id);
  }

  /** Choose the layer drawn on (not a change of the drawing: the undo does not go back to it). */
  select(id: number): boolean {
    if (!this.layer(id)) return false;
    this.activeId = id;
    return true;
  }

  /** The topmost visible layer with a pixel at (x, y), or null. */
  layerAt(x: number, y: number): Layer | null {
    for (let i = this.layers.length - 1; i >= 0; i--) {
      const layer = this.layers[i]!;
      if (layer.visible && readAt(layer, x, y) !== EMPTY) return layer;
    }
    return null;
  }

  // -- what is seen ----------------------------------------------------------------------------

  get(x: number, y: number): number {
    return x < 0 || y < 0 || x >= this.width || y >= this.height ? SEA : this.kinds[y * this.width + x]!;
  }

  /** The flattened picture: a copy of the kinds of the sheet. */
  flatten(): Uint8Array {
    return this.kinds.slice();
  }

  /** How many pixels there are of each kind in the flattened sheet. */
  counts(): number[] {
    const found = new Array<number>(KINDS).fill(0);
    for (const kind of this.kinds) found[kind] = (found[kind] ?? 0) + 1;
    return found;
  }

  /** Whether nothing but sea shows. */
  get blankSheet(): boolean {
    const kinds = this.kinds;
    for (let i = 0; i < kinds.length; i++) if (kinds[i] !== SEA) return false;
    return true;
  }

  private compositeAt(x: number, y: number): number {
    for (let i = this.layers.length - 1; i >= 0; i--) {
      const layer = this.layers[i]!;
      if (!layer.visible) continue;
      const value = readAt(layer, x, y);
      if (value !== EMPTY) return value;
    }
    return SEA;
  }

  /** Flatten the layers again inside the box (of the sheet) and mark it for drawing. */
  private recomposite(box: Box): void {
    const x0 = Math.max(0, box.x0);
    const y0 = Math.max(0, box.y0);
    const x1 = Math.min(this.width - 1, box.x1);
    const y1 = Math.min(this.height - 1, box.y1);
    if (x0 > x1 || y0 > y1) return;
    const width = this.width;
    for (let y = y0; y <= y1; y++) this.kinds.fill(SEA, y * width + x0, y * width + x1 + 1);
    for (const layer of this.layers) {
      if (!layer.visible) continue;
      const lx0 = Math.max(x0, layer.left);
      const lx1 = Math.min(x1, layer.left + layer.width - 1);
      const ly0 = Math.max(y0, layer.top);
      const ly1 = Math.min(y1, layer.top + layer.height - 1);
      if (lx0 > lx1 || ly0 > ly1) continue;
      const columns = new Int32Array(lx1 - lx0 + 1);
      for (let x = lx0; x <= lx1; x++) {
        columns[x - lx0] = layer.width === layer.bw ? x - layer.left : Math.floor(((x - layer.left) * layer.bw) / layer.width);
      }
      for (let y = ly0; y <= ly1; y++) {
        const by = layer.height === layer.bh ? y - layer.top : Math.floor(((y - layer.top) * layer.bh) / layer.height);
        const row = by * layer.bw;
        const at = y * width;
        for (let x = lx0; x <= lx1; x++) {
          const value = layer.pixels[row + columns[x - lx0]!]!;
          if (value !== EMPTY) this.kinds[at + x] = value;
        }
      }
    }
    this.touchBox({ x0, y0, x1, y1 });
  }

  /** The box of pixels changed since the last call, or null. */
  takeDirty(): Box | null {
    const box = this.box;
    this.box = null;
    return box;
  }

  private touchBox(box: Box): void {
    this.box = this.box ? union(this.box, box) : { ...box };
  }

  private touch(x: number, y: number): void {
    this.touchBox({ x0: x, y0: y, x1: x, y1: y });
  }

  // -- the undo ----------------------------------------------------------------------------------

  private push(entry: Entry): void {
    this.undone.push(entry);
    this.pixels += entry.cost;
    this.redone = [];
    while (this.undone.length > MAX_UNDO || (this.pixels > MAX_UNDO_PIXELS && this.undone.length > 1)) {
      this.pixels -= this.undone.shift()!.cost;
    }
  }

  get canUndo(): boolean {
    return this.undone.length > 0;
  }

  get canRedo(): boolean {
    return this.redone.length > 0;
  }

  undo(): boolean {
    const entry = this.undone.pop();
    if (!entry) return false;
    entry.undo();
    this.pixels -= entry.cost;
    this.redone.push(entry);
    return true;
  }

  redo(): boolean {
    const entry = this.redone.pop();
    if (!entry) return false;
    entry.redo();
    this.pixels += entry.cost;
    this.undone.push(entry);
    return true;
  }

  private snapshot(): Snapshot {
    return { layers: this.layers.map((layer) => ({ ...layer })), activeId: this.activeId };
  }

  private restoreSnapshot(snapshot: Snapshot): void {
    this.layers = snapshot.layers.map((layer) => ({ ...layer, rev: ++this.revision }));
    this.activeId = snapshot.activeId;
    this.recomposite(this.sheetBox());
  }

  /** A change of the layers as one step of the undo; ``cost`` is the pixels it has made new. */
  private change(mutate: () => void, box: Box | null = null, cost = 1): void {
    const before = this.snapshot();
    mutate();
    const after = this.snapshot();
    this.recomposite(box ?? this.sheetBox());
    this.push({ undo: () => this.restoreSnapshot(before), redo: () => this.restoreSnapshot(after), cost });
  }

  // -- layers: add, remove, order, look ------------------------------------------------------------

  /** A new layer above the one drawn on (or above them all), which it becomes. */
  addLayer(name: string, init?: Omit<LayerInit, "name">, top = false): Layer | null {
    if (this.layers.length >= MAX_LAYERS) return null;
    const layer = init ? this.make({ ...init, name }) : this.blank(name);
    this.change(() => {
      this.layers.splice(top ? this.layers.length : this.indexOf(this.activeId) + 1, 0, layer);
      this.activeId = layer.id;
    }, layer.visible ? boxOf(layer) : NOTHING, layer.pixels.length);
    return layer;
  }

  /** A new layer of a flat picture of the sheet's size, whose sea shows what is below. */
  addKinds(name: string, kinds: Uint8Array): Layer | null {
    if (kinds.length !== this.width * this.height) throw new Error("The picture is not the sheet's size");
    const pixels = kinds.map((kind) => (kind === SEA ? EMPTY : kind));
    return this.addLayer(name, { pixels, bw: this.width, bh: this.height, left: 0, top: 0, width: this.width, height: this.height });
  }

  /** A new layer, above them all, of the pixels that differ between the flattened sheet and a picture of it. */
  addDifference(name: string, kinds: Uint8Array): Layer | null {
    if (kinds.length !== this.kinds.length) throw new Error("The picture is not the sheet's size");
    const pixels = new Uint8Array(kinds.length).fill(EMPTY);
    let count = 0;
    for (let i = 0; i < kinds.length; i++) {
      if (kinds[i] !== this.kinds[i]) {
        pixels[i] = kinds[i]!;
        count++;
      }
    }
    if (!count) return null;
    return this.addLayer(name, { pixels, bw: this.width, bh: this.height, left: 0, top: 0, width: this.width, height: this.height }, true);
  }

  /** Take a layer out; the last one is emptied instead (a drawing always has a layer to draw on). */
  removeLayer(id: number): boolean {
    const index = this.indexOf(id);
    if (index < 0) return false;
    const gone = this.layers[index]!;
    const name = gone.name;
    this.change(() => {
      this.layers.splice(index, 1);
      if (!this.layers.length) this.layers.push(this.blank(name));
      this.activeId = this.layers[Math.min(index, this.layers.length - 1)]!.id;
    }, null, this.layers.length === 1 ? this.width * this.height : 1);
    return true;
  }

  duplicateLayer(id: number, name: string): Layer | null {
    const index = this.indexOf(id);
    const source = this.layers[index];
    if (!source || this.layers.length >= MAX_LAYERS) return null;
    const copy = this.make({ ...source, name, pixels: source.pixels.slice() });
    this.change(() => {
      this.layers.splice(index + 1, 0, copy);
      this.activeId = copy.id;
    }, source.visible ? boxOf(copy) : NOTHING, copy.pixels.length);
    return copy;
  }

  /** Put the layer in the lowest-first position ``to`` of the list. */
  moveLayer(id: number, to: number): boolean {
    const from = this.indexOf(id);
    const target = Math.max(0, Math.min(this.layers.length - 1, to));
    if (from < 0 || from === target) return false;
    this.change(() => {
      const [layer] = this.layers.splice(from, 1);
      this.layers.splice(target, 0, layer!);
    });
    return true;
  }

  renameLayer(id: number, name: string): boolean {
    const layer = this.layer(id);
    if (!layer || layer.name === name) return false;
    this.change(() => {
      this.layer(id)!.name = name;
    }, NOTHING);
    return true;
  }

  setVisible(id: number, visible: boolean): boolean {
    const layer = this.layer(id);
    if (!layer || layer.visible === visible) return false;
    this.change(() => {
      this.layer(id)!.visible = visible;
    }, boxOf(layer));
    return true;
  }

  /** The layer joined to the one below it (both made as they are shown); false when it is the
   * lowest or one of them is hidden. */
  mergeDown(id: number): boolean {
    const index = this.indexOf(id);
    const upper = this.layers[index];
    const lower = this.layers[index - 1];
    if (!upper || !lower || !upper.visible || !lower.visible) return false;
    const box = union(boxOf(upper), boxOf(lower));
    const width = box.x1 - box.x0 + 1;
    const height = box.y1 - box.y0 + 1;
    if (width * height > MAX_LAYER_PIXELS) return false;
    const pixels = new Uint8Array(width * height).fill(EMPTY);
    for (const part of [lower, upper]) {
      const own = resampled(part);
      for (let row = 0; row < part.height; row++) {
        const at = (part.top - box.y0 + row) * width + (part.left - box.x0);
        for (let column = 0; column < part.width; column++) {
          const value = own[row * part.width + column]!;
          if (value !== EMPTY) pixels[at + column] = value;
        }
      }
    }
    const merged: Layer = {
      ...lower,
      pixels,
      bw: width,
      bh: height,
      left: box.x0,
      top: box.y0,
      width,
      height,
      rev: ++this.revision,
    };
    this.change(() => {
      this.layers.splice(index - 1, 2, merged);
      this.activeId = merged.id;
    }, null, pixels.length);
    return true;
  }

  /** Every layer taken away: one empty layer is left. */
  clear(name: string): boolean {
    const nothing = this.layers.every((layer) => !layer.pixels.some((value) => value !== EMPTY));
    if (nothing && this.layers.length === 1) return false;
    this.change(() => {
      this.layers = [this.blank(name)];
      this.activeId = this.layers[0]!.id;
    }, null, this.width * this.height);
    return true;
  }

  // -- moving and resizing -----------------------------------------------------------------------

  /** Start moving or resizing what is on a layer (its frame): ``place`` follows the pointer and
   * ``endPlace`` makes it one step of the undo. A layer that is not stretched is first cut down to
   * what is on it, so that its buffer is as large as its frame. False when it holds nothing. */
  beginPlace(id: number): boolean {
    const layer = this.layer(id);
    if (!layer || this.moving || this.base) return false;
    const box = contentBox(layer);
    if (!box) return false;
    const before = this.snapshot();
    if (!isStretched(layer) && (box.x1 - box.x0 + 1 < layer.bw || box.y1 - box.y0 + 1 < layer.bh)) {
      crop(layer, box);
      layer.rev = ++this.revision;
    }
    this.moving = {
      id,
      before,
      rect: { left: layer.left, top: layer.top, width: layer.width, height: layer.height },
      frame: frameOf(layer)!,
    };
    return true;
  }

  get placing(): boolean {
    return this.moving !== null;
  }

  /** Put the frame of the layer being placed here (the layer's rectangle follows, and what is seen at once). */
  place(frame: Rect): Rect {
    const moving = this.moving;
    const layer = moving ? this.layer(moving.id) : undefined;
    if (!moving || !layer) return frame;
    const was = moving.frame;
    const left = Math.round(frame.left);
    const top = Math.round(frame.top);
    const width = Math.max(1, Math.round(frame.width));
    const height = Math.max(1, Math.round(frame.height));
    const sx = width / was.width;
    const sy = height / was.height;
    const next = clampRect({
      left: left + (moving.rect.left - was.left) * sx,
      top: top + (moving.rect.top - was.top) * sy,
      width: moving.rect.width * sx,
      height: moving.rect.height * sy,
    });
    const old = boxOf(layer);
    layer.left = next.left;
    layer.top = next.top;
    layer.width = next.width;
    layer.height = next.height;
    if (layer.visible) this.recomposite(union(old, boxOf(layer)));
    return frameOf(layer) ?? frame;
  }

  /** End the placement; returns whether the layer lies elsewhere now. */
  endPlace(): boolean {
    const moving = this.moving;
    this.moving = null;
    const layer = moving ? this.layer(moving.id) : undefined;
    if (!moving || !layer) return false;
    const was = moving.rect;
    if (layer.left === was.left && layer.top === was.top && layer.width === was.width && layer.height === was.height) {
      // Nothing moved: the layer is put back as it was (also if it was cut down to its content).
      this.restoreSnapshot(moving.before);
      return false;
    }
    const before = moving.before;
    const after = this.snapshot();
    this.push({ undo: () => this.restoreSnapshot(before), redo: () => this.restoreSnapshot(after), cost: layer.pixels.length });
    return true;
  }

  /** Put the layer back where it was when the placement began. */
  cancelPlace(): void {
    const moving = this.moving;
    this.moving = null;
    if (!moving) return;
    this.restoreSnapshot(moving.before);
  }

  /** What is on the layer in this frame, as one step of the undo. */
  setRect(id: number, frame: Rect): boolean {
    if (!this.beginPlace(id)) return false;
    this.place(frame);
    return this.endPlace();
  }

  // -- one stroke: begin, draw, then commit (or cancel) --------------------------------------------

  /** Whether the layer is one that can be drawn on as it is: its picture is as large as it shows
   * and covers the sheet. */
  private ready(layer: Layer): boolean {
    return (
      !isStretched(layer) &&
      layer.left <= 0 &&
      layer.top <= 0 &&
      layer.left + layer.width >= this.width &&
      layer.top + layer.height >= this.height
    );
  }

  /** Start a change of the drawn-on layer; what is drawn until ``commit`` is one step of the undo.
   * False when there is nothing to draw on (the layer is hidden). */
  begin(): boolean {
    const layer = this.active;
    if (!layer.visible || this.moving) return false;
    // A layer is made fit to be drawn on (its picture is made as large as it shows and grown over the
    // sheet) with the stroke: the two are one step of the undo, and nothing is left of it if the
    // stroke changes nothing. What is seen is the same before and after.
    this.pre = this.ready(layer) ? null : this.snapshot();
    bake(layer);
    cover(layer, this.sheetBox());
    this.target = layer;
    this.base = layer.pixels.slice();
    return true;
  }

  get drawing(): boolean {
    return this.base !== null;
  }

  /** Throw away what was drawn since ``begin`` and draw again from the start (a shape's preview). */
  restore(): void {
    const base = this.base;
    const layer = this.target;
    if (!base || !layer) return;
    const pixels = layer.pixels;
    for (let i = 0; i < pixels.length; i++) {
      if (pixels[i] !== base[i]) {
        pixels[i] = base[i]!;
        const x = layer.left + (i % layer.bw);
        const y = layer.top + Math.floor(i / layer.bw);
        this.kinds[y * this.width + x] = this.compositeAt(x, y);
        this.touch(x, y);
      }
    }
  }

  /** End the change; returns whether the sheet's layer is different now. */
  commit(): boolean {
    const base = this.base;
    const layer = this.target;
    const pre = this.pre;
    this.base = null;
    this.target = null;
    this.pre = null;
    if (!base || !layer) return false;
    const pixels = layer.pixels;
    let count = 0;
    for (let i = 0; i < pixels.length; i++) if (pixels[i] !== base[i]) count++;
    if (!count) {
      if (pre) this.restoreSnapshot(pre);
      return false;
    }
    if (pre) {
      const post = this.snapshot();
      layer.rev = ++this.revision;
      this.push({ undo: () => this.restoreSnapshot(pre), redo: () => this.restoreSnapshot(post), cost: pixels.length });
      return true;
    }
    const at = new Uint32Array(count);
    const before = new Uint8Array(count);
    const after = new Uint8Array(count);
    let found = 0;
    for (let i = 0; i < pixels.length; i++) {
      if (pixels[i] !== base[i]) {
        at[found] = (layer.top + Math.floor(i / layer.bw)) * this.width + layer.left + (i % layer.bw);
        before[found] = base[i]!;
        after[found] = pixels[i]!;
        found++;
      }
    }
    layer.rev = ++this.revision;
    const id = layer.id;
    this.push({ undo: () => this.apply(id, at, before), redo: () => this.apply(id, at, after), cost: count });
    return true;
  }

  /** End the change and put the layer back as it was at ``begin``. */
  cancel(): void {
    this.restore();
    const pre = this.pre;
    this.base = null;
    this.target = null;
    this.pre = null;
    if (pre) this.restoreSnapshot(pre);
  }

  /** Put values at the pixels (sheet indices) of a layer: what an undo or a redo of a stroke does.
   * The layer is as it was when the stroke was drawn, since everything after has been undone. */
  private apply(id: number, at: Uint32Array, values: Uint8Array): void {
    const layer = this.layer(id);
    if (!layer) return;
    for (let i = 0; i < at.length; i++) {
      const x = at[i]! % this.width;
      const y = Math.floor(at[i]! / this.width);
      layer.pixels[(y - layer.top) * layer.bw + (x - layer.left)] = values[i]!;
      this.kinds[at[i]!] = this.compositeAt(x, y);
      this.touch(x, y);
    }
    layer.rev = ++this.revision;
  }

  // -- the tools: they draw on the drawn-on layer, and read what is seen -------------------------------

  private put(x: number, y: number, kind: number, rule: Rule): void {
    if (x < 0 || y < 0 || x >= this.width || y >= this.height) return;
    const layer = this.target;
    if (!layer) return;
    const at = (y - layer.top) * layer.bw + (x - layer.left);
    if (layer.pixels[at] === kind) return;
    if (isTerrain(kind) && rule.terrainOnGround && !isGround(this.kinds[y * this.width + x]!)) return;
    layer.pixels[at] = kind;
    this.kinds[y * this.width + x] = this.compositeAt(x, y);
    this.touch(x, y);
  }

  /** A round dab of ``size`` pixels across, centred on a pixel. */
  stamp(x: number, y: number, size: number, kind: number, rule: Rule = DEFAULT_RULE): void {
    const radius = (size - 1) / 2;
    const reach = Math.ceil(radius);
    const limit = (radius + 0.5) * (radius + 0.5);
    for (let dy = -reach; dy <= reach; dy++) {
      for (let dx = -reach; dx <= reach; dx++) {
        if (dx * dx + dy * dy <= limit) this.put(x + dx, y + dy, kind, rule);
      }
    }
  }

  /** Dabs along the line from one pixel to another, close enough to leave no gaps. */
  stroke(x0: number, y0: number, x1: number, y1: number, size: number, kind: number, rule: Rule = DEFAULT_RULE): void {
    const steps = Math.max(Math.abs(x1 - x0), Math.abs(y1 - y0));
    const spacing = Math.max(1, Math.floor(size / 4));
    if (!steps) {
      this.stamp(x0, y0, size, kind, rule);
      return;
    }
    for (let step = 0; step <= steps; step += spacing) {
      this.stamp(Math.round(x0 + ((x1 - x0) * step) / steps), Math.round(y0 + ((y1 - y0) * step) / steps), size, kind, rule);
    }
    this.stamp(x1, y1, size, kind, rule);
  }

  /** The rectangle with these two corners, filled or as an outline ``size`` thick. */
  rectangle(x0: number, y0: number, x1: number, y1: number, size: number, kind: number, rule: Rule = DEFAULT_RULE): void {
    const left = Math.min(x0, x1);
    const right = Math.max(x0, x1);
    const top = Math.min(y0, y1);
    const bottom = Math.max(y0, y1);
    if (rule.filled) {
      for (let y = top; y <= bottom; y++) for (let x = left; x <= right; x++) this.put(x, y, kind, rule);
      return;
    }
    this.stroke(left, top, right, top, size, kind, rule);
    this.stroke(right, top, right, bottom, size, kind, rule);
    this.stroke(right, bottom, left, bottom, size, kind, rule);
    this.stroke(left, bottom, left, top, size, kind, rule);
  }

  /** The ellipse inside the rectangle with these two corners, filled or as an outline. */
  ellipse(x0: number, y0: number, x1: number, y1: number, size: number, kind: number, rule: Rule = DEFAULT_RULE): void {
    const left = Math.min(x0, x1);
    const right = Math.max(x0, x1);
    const top = Math.min(y0, y1);
    const bottom = Math.max(y0, y1);
    const cx = (left + right) / 2;
    const cy = (top + bottom) / 2;
    const rx = (right - left) / 2 + 0.5;
    const ry = (bottom - top) / 2 + 0.5;
    const inside = (x: number, y: number, shrink: number): boolean => {
      const a = rx - shrink;
      const b = ry - shrink;
      if (a <= 0 || b <= 0) return false;
      return ((x - cx) / a) ** 2 + ((y - cy) / b) ** 2 <= 1;
    };
    const thickness = rule.filled ? Infinity : Math.max(1, size);
    for (let y = top; y <= bottom; y++) {
      for (let x = left; x <= right; x++) {
        if (inside(x, y, 0) && (rule.filled || !inside(x, y, thickness))) this.put(x, y, kind, rule);
      }
    }
  }

  /** Paint the whole stretch of equal pixels of the sheet (as it is seen) that the pixel belongs to,
   * on the drawn-on layer. Its four neighbours join it. */
  fill(x: number, y: number, kind: number, rule: Rule = DEFAULT_RULE): number {
    if (x < 0 || y < 0 || x >= this.width || y >= this.height || !this.target) return 0;
    const width = this.width;
    const height = this.height;
    const seen = this.kinds;
    const target = seen[y * width + x]!;
    if (target === kind) return 0;
    if (isTerrain(kind) && rule.terrainOnGround && !isGround(target)) return 0;
    const found = new Uint8Array(width * height);
    const seeds: number[] = [y * width + x];
    const region: number[] = [];
    while (seeds.length) {
      const seed = seeds.pop()!;
      if (found[seed] || seen[seed] !== target) continue;
      const row = Math.floor(seed / width);
      let left = seed % width;
      let right = left;
      while (left > 0 && !found[row * width + left - 1] && seen[row * width + left - 1] === target) left--;
      while (right < width - 1 && !found[row * width + right + 1] && seen[row * width + right + 1] === target) right++;
      for (let column = left; column <= right; column++) {
        found[row * width + column] = 1;
        region.push(row * width + column);
      }
      for (const next of [row - 1, row + 1]) {
        if (next < 0 || next >= height) continue;
        let inRun = false;
        for (let column = left; column <= right; column++) {
          const same = !found[next * width + column] && seen[next * width + column] === target;
          if (same && !inRun) seeds.push(next * width + column);
          inRun = same;
        }
      }
    }
    // The region is known before a pixel of it changes: the layers above may cover what is painted.
    for (const at of region) this.put(at % width, Math.floor(at / width), kind, rule);
    return region.length;
  }
}
