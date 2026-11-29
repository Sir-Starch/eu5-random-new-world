// The land editor's pictures as the page reads and writes them: PNG data URLs to and from the
// kinds of a sheet, and small coloured thumbnails of a drawing.

import { BACK, SEA, SHOWN, kindsFromRgba, rgbaFromKinds } from "./landEditor";
import { Doc, EMPTY, hashKinds, readAt, type Layer, type LayerInit } from "./layers";

function canvasOf(width: number, height: number): [HTMLCanvasElement, CanvasRenderingContext2D] {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext("2d", { willReadFrequently: true });
  if (!context) throw new Error("The page cannot draw");
  return [canvas, context];
}

async function decode(url: string): Promise<ImageData> {
  const image = new Image();
  image.src = url;
  await image.decode();
  const [, context] = canvasOf(image.naturalWidth, image.naturalHeight);
  context.drawImage(image, 0, 0);
  return context.getImageData(0, 0, image.naturalWidth, image.naturalHeight);
}

/** The kinds of a picture the generator drew, in its palette's colours. */
export async function kindsOfUrl(url: string, palette: readonly (readonly number[])[]): Promise<Uint8Array> {
  const data = await decode(url);
  return kindsFromRgba(data.data, palette);
}

/** The red channel of a grey picture: the area's classes, or the coast margin. */
export async function greysOfUrl(url: string): Promise<Uint8Array> {
  const data = await decode(url);
  const greys = new Uint8Array(data.width * data.height);
  for (let i = 0; i < greys.length; i++) greys[i] = data.data[i * 4]!;
  return greys;
}

/** A drawing as the PNG data URL the generator reads (its palette's colours, opaque). */
export function urlOfKinds(kinds: Uint8Array, width: number, height: number, palette: readonly (readonly number[])[]): string {
  const [canvas, context] = canvasOf(width, height);
  const rgba = rgbaFromKinds(kinds, palette);
  context.putImageData(new ImageData(rgba, width, height), 0, 0);
  return canvas.toDataURL("image/png");
}

/** A small picture of a drawing on the area's sea, every ``every``th pixel, for a gallery. */
export function thumbnail(kinds: Uint8Array, width: number, height: number, every: number, area: Uint8Array | null): string {
  const w = Math.ceil(width / every);
  const h = Math.ceil(height / every);
  const [canvas, context] = canvasOf(w, h);
  const out = new Uint8ClampedArray(w * h * 4);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const at = y * every * width + x * every;
      const shown = SHOWN[kinds[at]!]!;
      const outside = area !== null && area[at] === 0;
      const base = outside ? BACK.outside : BACK.area;
      const alpha = shown[3] / 255;
      const o = (y * w + x) * 4;
      out[o] = Math.round(base[0] * (1 - alpha) + shown[0] * alpha);
      out[o + 1] = Math.round(base[1] * (1 - alpha) + shown[1] * alpha);
      out[o + 2] = Math.round(base[2] * (1 - alpha) + shown[2] * alpha);
      out[o + 3] = 255;
    }
  }
  context.putImageData(new ImageData(out, w, h), 0, 0);
  return canvas.toDataURL("image/png");
}

// -- layers ---------------------------------------------------------------------------------------

/** The picture of a layer's buffer: kinds in the generator's colours, EMPTY transparent. */
export function urlOfLayer(layer: Pick<Layer, "pixels" | "bw" | "bh">, palette: readonly (readonly number[])[]): string {
  const [canvas, context] = canvasOf(layer.bw, layer.bh);
  const rgba = new Uint8ClampedArray(layer.pixels.length * 4);
  for (let i = 0; i < layer.pixels.length; i++) {
    const kind = layer.pixels[i]!;
    if (kind === EMPTY) continue;
    const colour = palette[kind] ?? palette[SEA]!;
    rgba[i * 4] = colour[0]!;
    rgba[i * 4 + 1] = colour[1]!;
    rgba[i * 4 + 2] = colour[2]!;
    rgba[i * 4 + 3] = 255;
  }
  context.putImageData(new ImageData(rgba, layer.bw, layer.bh), 0, 0);
  return canvas.toDataURL("image/png");
}

/** The buffer of a layer from its picture: a transparent pixel is EMPTY, any other the nearest kind. */
export async function layerOfUrl(
  url: string,
  palette: readonly (readonly number[])[],
): Promise<{ pixels: Uint8Array; width: number; height: number }> {
  const data = await decode(url);
  const pixels = kindsFromRgba(data.data, palette);
  for (let i = 0; i < pixels.length; i++) if (data.data[i * 4 + 3]! < 128) pixels[i] = EMPTY;
  return { pixels, width: data.width, height: data.height };
}

/** A picture of kinds from the generator as the buffer of a layer: its sea is nothing. */
export function clearSea(kinds: Uint8Array): Uint8Array {
  return kinds.map((kind) => (kind === SEA ? EMPTY : kind));
}

/** A small picture of where a layer lies on the sheet and what is on it (RGBA, ``width`` by ``height``). */
export function layerThumbRgba(layer: Layer, sheetWidth: number, sheetHeight: number, width: number, height: number): Uint8ClampedArray<ArrayBuffer> {
  const out = new Uint8ClampedArray(width * height * 4);
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const kind = readAt(layer, Math.floor(((x + 0.5) * sheetWidth) / width), Math.floor(((y + 0.5) * sheetHeight) / height));
      const o = (y * width + x) * 4;
      if (kind === EMPTY) {
        const grey = (x >> 1) + (y >> 1) & 1 ? 54 : 44;
        out[o] = grey;
        out[o + 1] = grey;
        out[o + 2] = grey + 2;
      } else {
        const shown = kind === SEA ? BACK.area : SHOWN[kind]!;
        out[o] = shown[0]!;
        out[o + 1] = shown[1]!;
        out[o + 2] = shown[2]!;
      }
      out[o + 3] = 255;
    }
  }
  return out;
}

// -- the draft: the layers kept between sittings ------------------------------------------------

interface DraftLayer {
  name: string;
  visible: boolean;
  left: number;
  top: number;
  width: number;
  height: number;
  bw: number;
  bh: number;
  image: string;
}

/** A drawing as it is kept: every layer with its place, and a hash of what they show together. */
export interface Draft {
  v: 2;
  width: number;
  height: number;
  active: number;
  hash: number;
  layers: DraftLayer[];
}

/** The draft of a drawing; ``cache`` keeps the picture made of each layer until it changes. */
export function draftOf(doc: Doc, palette: readonly (readonly number[])[], cache: Map<number, { rev: number; image: string }>): Draft {
  const alive = new Set<number>();
  const layers = doc.layers.map((layer) => {
    alive.add(layer.id);
    let kept = cache.get(layer.id);
    if (!kept || kept.rev !== layer.rev) {
      kept = { rev: layer.rev, image: urlOfLayer(layer, palette) };
      cache.set(layer.id, kept);
    }
    const { name, visible, left, top, width, height, bw, bh } = layer;
    return { name, visible, left, top, width, height, bw, bh, image: kept.image };
  });
  for (const id of cache.keys()) if (!alive.has(id)) cache.delete(id);
  return { v: 2, width: doc.width, height: doc.height, active: doc.indexOf(doc.activeId), hash: hashKinds(doc.kinds), layers };
}

/** The drawing of a draft kept before (layers, or the one flat picture older drafts hold) for a
 * sheet of this size, or null. */
export async function docOfDraft(
  raw: unknown,
  width: number,
  height: number,
  palette: readonly (readonly number[])[],
  name: string,
): Promise<{ doc: Doc; hash: number } | null> {
  const draft = raw as Partial<Draft> & { image?: string };
  if (!draft || draft.width !== width || draft.height !== height) return null;
  if (draft.v === 2 && Array.isArray(draft.layers) && draft.layers.length) {
    const inits: LayerInit[] = [];
    for (const kept of draft.layers) {
      const read = await layerOfUrl(kept.image, palette);
      if (read.width !== kept.bw || read.height !== kept.bh) return null;
      inits.push({ name: kept.name, visible: kept.visible, pixels: read.pixels, bw: kept.bw, bh: kept.bh, left: kept.left, top: kept.top, width: kept.width, height: kept.height });
    }
    const doc = Doc.of(width, height, inits, draft.active ?? inits.length - 1);
    return { doc, hash: hashKinds(doc.kinds) };
  }
  if (typeof draft.image === "string" && draft.image) {
    const kinds = await kindsOfUrl(draft.image, palette);
    if (kinds.length !== width * height) return null;
    const doc = Doc.of(width, height, [{ name, pixels: clearSea(kinds), bw: width, bh: height, left: 0, top: 0, width, height }]);
    return { doc, hash: hashKinds(doc.kinds) };
  }
  return null;
}
