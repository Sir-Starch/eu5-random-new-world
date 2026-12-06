// The land editor's kinds (sea, land, mountains, highlands, lowlands, lake, wasteland), the colours they are
// shown and sent in, the view of the sheet and what the generator says about a picture. The
// layers and the tools that draw on them are in ``layers``. Nothing here touches the page.

export const SEA = 0;
export const LAND = 1;
export const MOUNTAINS = 2;
export const HIGHLANDS = 3;
export const LOWLANDS = 4;
export const LAKE = 5;
export const WASTELAND = 6;
export const KINDS = 7;

export type Tool = "brush" | "eraser" | "fill" | "line" | "rectangle" | "ellipse" | "move" | "pan";
export const TOOLS: readonly Tool[] = ["brush", "eraser", "fill", "line", "rectangle", "ellipse", "move", "pan"];

export const MIN_SIZE = 1;
export const MAX_SIZE = 64;
/** What the editor shows for each kind (sea lets the area under it show): red, green, blue, alpha. */
export const SHOWN: readonly (readonly [number, number, number, number])[] = [
  [0, 0, 0, 0],
  [118, 166, 92, 240],
  [128, 98, 78, 245],
  [214, 176, 80, 240],
  [176, 218, 150, 235],
  [64, 128, 214, 245],
  [150, 112, 156, 245],
];

/** The kinds that are ground: terrain is painted on these and a lake or the sea over them. */
export function isGround(kind: number): boolean {
  return kind === LAND || kind === MOUNTAINS || kind === HIGHLANDS || kind === LOWLANDS || kind === WASTELAND;
}

/** The kinds that mark the kind of ground (they are painted only on ground when asked). A wasteland
 * is ground of its own: the generator gives it the biome of its place. */
export function isTerrain(kind: number): boolean {
  return kind === MOUNTAINS || kind === HIGHLANDS || kind === LOWLANDS || kind === WASTELAND;
}

export interface Box {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
}

/** How a stroke treats what is under it. */
export interface Rule {
  /** Terrain (mountains, highlands, lowlands) is painted on ground only, never on sea or lakes. */
  terrainOnGround: boolean;
  /** Shapes: filled, or only their outline (as thick as the brush). */
  filled: boolean;
}

export const DEFAULT_RULE: Rule = { terrainOnGround: true, filled: true };

/** The kind of every pixel of an RGBA picture, each the nearest of the ``palette``'s colours. */
export function kindsFromRgba(rgba: Uint8ClampedArray | Uint8Array, palette: readonly (readonly number[])[]): Uint8Array {
  const count = rgba.length / 4;
  const kinds = new Uint8Array(count);
  const cache = new Map<number, number>();
  for (let i = 0; i < count; i++) {
    const r = rgba[i * 4]!;
    const g = rgba[i * 4 + 1]!;
    const b = rgba[i * 4 + 2]!;
    const key = (r << 16) | (g << 8) | b;
    let kind = cache.get(key);
    if (kind === undefined) {
      let best = Infinity;
      kind = SEA;
      palette.forEach((colour, index) => {
        const d = (r - colour[0]!) ** 2 + (g - colour[1]!) ** 2 + (b - colour[2]!) ** 2;
        if (d < best) {
          best = d;
          kind = index;
        }
      });
      cache.set(key, kind);
    }
    kinds[i] = kind;
  }
  return kinds;
}

/** An RGBA picture of kinds in the given colours (opaque, for the pictures sent to the generator). */
export function rgbaFromKinds(kinds: Uint8Array, colours: readonly (readonly number[])[], alpha = 255): Uint8ClampedArray<ArrayBuffer> {
  const rgba = new Uint8ClampedArray(kinds.length * 4);
  for (let i = 0; i < kinds.length; i++) {
    const colour = colours[kinds[i]!] ?? colours[0]!;
    rgba[i * 4] = colour[0]!;
    rgba[i * 4 + 1] = colour[1]!;
    rgba[i * 4 + 2] = colour[2]!;
    rgba[i * 4 + 3] = colour[3] ?? alpha;
  }
  return rgba;
}

/** The area's own classes, as the greys of the generator's picture say them. */
export interface Classes {
  outside: number;
  area: number;
  islands: number;
  americas: number;
}

export interface Backdrop {
  showAmericas: boolean;
  showIslands: boolean;
  showMargin: boolean;
}

/** What the sheet is drawn on: outside, the area's sea, the Americas, the island groups and the
 * coast margin where land is dropped, from the greys of the generator's picture. */
export const BACK = {
  outside: [20, 22, 27],
  area: [34, 62, 100],
  americas: [58, 100, 146],
  islands: [44, 96, 104],
  hatch: [226, 96, 90],
} as const;

export function backdropRgba(
  greys: Uint8Array,
  margin: Uint8Array,
  classes: Classes,
  show: Backdrop,
  width: number,
): Uint8ClampedArray<ArrayBuffer> {
  const rgba = new Uint8ClampedArray(greys.length * 4);
  for (let i = 0; i < greys.length; i++) {
    const grey = greys[i]!;
    let colour: readonly number[] = BACK.outside;
    if (grey === classes.area) colour = BACK.area;
    else if (grey === classes.americas) colour = show.showAmericas ? BACK.americas : BACK.area;
    else if (grey === classes.islands) colour = show.showIslands ? BACK.islands : BACK.area;
    let r = colour[0]!;
    let g = colour[1]!;
    let b = colour[2]!;
    if (show.showMargin && margin[i] === 255) {
      const x = i % width;
      const y = Math.floor(i / width);
      if ((x + y) % 6 < 2) {
        r = Math.round(r * 0.45 + BACK.hatch[0] * 0.55);
        g = Math.round(g * 0.45 + BACK.hatch[1] * 0.55);
        b = Math.round(b * 0.45 + BACK.hatch[2] * 0.55);
      }
    }
    rgba[i * 4] = r;
    rgba[i * 4 + 1] = g;
    rgba[i * 4 + 2] = b;
    rgba[i * 4 + 3] = 255;
  }
  return rgba;
}

// -- the view: where the sheet lies in the window --------------------------------------------

export interface Camera {
  x: number;
  y: number;
  scale: number;
}

export const MIN_ZOOM = 0.1;
export const MAX_ZOOM = 24;

export function clampZoom(scale: number): number {
  return Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, scale));
}

/** The sheet at the largest scale that fits the box with a margin, centred. */
export function fitCamera(box: { width: number; height: number }, width: number, height: number, margin = 24): Camera {
  const scale = clampZoom(Math.min((box.width - margin * 2) / width, (box.height - margin * 2) / height));
  return { scale, x: (box.width - width * scale) / 2, y: (box.height - height * scale) / 2 };
}

/** The pixel of the sheet under a point of the box (fractions: floor them for the pixel). */
export function toSheet(camera: Camera, px: number, py: number): [number, number] {
  return [(px - camera.x) / camera.scale, (py - camera.y) / camera.scale];
}

/** The camera zoomed by ``factor`` with the point under (px, py) staying where it is. */
export function zoomAt(camera: Camera, factor: number, px: number, py: number): Camera {
  const scale = clampZoom(camera.scale * factor);
  const [sx, sy] = toSheet(camera, px, py);
  return { scale, x: px - sx * scale, y: py - sy * scale };
}

// -- what the generator says about a picture ----------------------------------------------

/** The generator's report on a picture (``land_check``); the percentages are in thousandths. */
export interface Report {
  land: number;
  mountains: number;
  highlands: number;
  lowlands: number;
  lakes: number;
  /** Wasteland pixels; their share of the land, the most it may be and the share of the land
   * they wall off from the sea (all in thousandths). */
  wastelands: number;
  waste_share: number;
  waste_high: number;
  walled: number;
  outside: number;
  kept: number;
  specks: number;
  open_lakes: [number, number][];
  islands: number;
  /** The least and the most land a world may have, in thousandths of the sheet. */
  low: number;
  high: number;
  refusal: "" | "share" | "outside" | "lake_open" | "wastelands";
}

export type Level = "ok" | "warn" | "error";

export interface Line {
  level: Level;
  key: string;
  values: Record<string, unknown>;
}

/** The sentences a report is told in, as keys of the window's strings with their values, the
 * worst first. The picture can be made into a world when none of them is an error. */
export function sayReport(report: Report): Line[] {
  const lines: Line[] = [];
  const share = (report.land / 10).toFixed(1);
  if (report.refusal === "share") {
    lines.push({ level: "error", key: "editor.check.share", values: { share, low: report.low / 10, high: report.high / 10 } });
  }
  if (report.refusal === "outside") lines.push({ level: "error", key: "editor.check.outside_all", values: { kept: report.kept } });
  if (report.refusal === "lake_open") {
    lines.push({ level: "error", key: "editor.check.lake_open", values: { count: report.open_lakes.length } });
  }
  if (report.refusal === "wastelands") {
    lines.push({
      level: "error",
      key: "editor.check.wastelands",
      values: { share: (report.waste_share / 10).toFixed(1), high: report.waste_high / 10 },
    });
  }
  if (!report.refusal && report.kept < 100) {
    lines.push({ level: "warn", key: "editor.check.dropped", values: { dropped: 100 - report.kept } });
  }
  if (report.specks) lines.push({ level: "warn", key: "editor.check.specks", values: { count: report.specks } });
  if (report.islands) lines.push({ level: "warn", key: "editor.check.islands", values: { count: report.islands } });
  if (report.walled) lines.push({ level: "warn", key: "editor.check.walled", values: { share: report.walled / 10 } });
  if (!report.refusal) lines.push({ level: "ok", key: "editor.check.land", values: { share } });
  if (!report.refusal && report.wastelands) {
    lines.push({ level: "ok", key: "editor.check.wasteland_share", values: { share: (report.waste_share / 10).toFixed(1) } });
  }
  return lines;
}

export function refused(report: Report | null): boolean {
  return !report || report.refusal !== "";
}
