// What editing a finished world needs of its map: which place a key names, how the marks and
// renames the player has not applied yet read as rows, and how a brush stroke picks locations.

import { LAND, type Place, type WorldAtlas } from "./atlas";
import type { EditsState, Material } from "./types";

/** Where each key of a renameable place first appears on the map, and what it is. */
export interface PlaceAt {
  kind: Place["kind"];
  cell: number;
}

const cache = new WeakMap<WorldAtlas, Map<string, PlaceAt>>();

/** Every place the player can rename or mark, by its key: locations, and the provinces, areas and
 *  regions the world names. Built once for an atlas. */
export function placeIndex(atlas: WorldAtlas): Map<string, PlaceAt> {
  let found = cache.get(atlas);
  if (found) return found;
  found = new Map();
  const d = atlas.data;
  for (let cell = 0; cell < atlas.cells; cell++) {
    const kind = d.kinds[d.kind[cell]];
    if (kind !== "land" && kind !== "wasteland") continue;
    if (!found.has(d.keys[cell])) found.set(d.keys[cell], { kind: "location", cell });
    const r = d.rename;
    if (!r) continue;
    for (const [name, key] of [
      ["province", r.province_key[cell]],
      ["area", r.area_key[cell]],
      ["region", r.region_key[cell]],
    ] as const) {
      if (key && !found.has(key)) found.set(key, { kind: name, cell });
    }
  }
  cache.set(atlas, found);
  return found;
}

export interface PendingRow {
  kind: "mark" | "rename";
  key: string;
  /** The location the row can be shown at (the first of a province, an area or a region). */
  cell: number;
  /** What kind of place is renamed, for a rename. */
  place: Place["kind"];
  /** The location, province, area or region as the map names it now. */
  name: string;
  /** What it is now, and what it will be: a raw material or a name; null takes the mark or the
   *  rename back (the generated one returns). */
  from: string;
  to: string | null;
}

/** The marks and renames the player has changed and not applied, marks first, in map order. */
export function pendingRows(atlas: WorldAtlas, edits: EditsState, materials: readonly Material[]): PendingRow[] {
  const index = placeIndex(atlas);
  const label = new Map(materials.map((m) => [m.key, m.label]));
  const rows: PendingRow[] = [];
  for (const key of edits.pending?.marks ?? []) {
    const at = index.get(key);
    if (!at) continue;
    const material = edits.marks[key];
    rows.push({
      kind: "mark",
      key,
      cell: at.cell,
      place: "location",
      name: atlas.data.names[at.cell] || key,
      from: atlas.word("material", atlas.data.material[at.cell]),
      to: material ? (label.get(material) ?? material) : null,
    });
  }
  for (const key of edits.pending?.names ?? []) {
    const at = index.get(key);
    if (!at) continue;
    rows.push({
      kind: "rename",
      key,
      cell: at.cell,
      place: at.kind,
      name: writtenName(atlas, at),
      from: writtenName(atlas, at),
      to: edits.names[key] ?? null,
    });
  }
  return rows.sort((a, b) => (a.kind === b.kind ? a.cell - b.cell : a.kind === "mark" ? -1 : 1));
}

/** How the map names the place now (before the renames the player has not applied). */
export function writtenName(atlas: WorldAtlas, at: PlaceAt): string {
  const d = atlas.data;
  switch (at.kind) {
    case "province":
      return d.rename?.province[at.cell] ?? "";
    case "area":
      return d.area[at.cell];
    case "region":
      return d.region[at.cell];
    default:
      return d.names[at.cell] || d.keys[at.cell];
  }
}

/** The keys of the ordinary-land locations among ``cells``: the only places that take a mark. */
export function landKeys(atlas: WorldAtlas, cells: Iterable<number>): string[] {
  const keys: string[] = [];
  const d = atlas.data;
  for (const cell of cells) {
    if (cell >= 0 && cell < atlas.cells && d.kind[cell] === LAND) keys.push(d.keys[cell]);
  }
  return keys;
}

/** What a brush stroke does: it paints the material, or (when the first location already has it)
 *  takes the mark back from every location it crosses. */
export function strokeMode(marks: Record<string, string>, key: string, brush: string): "paint" | "erase" {
  return marks[key] === brush ? "erase" : "paint";
}

/** The pin colours by family of material. */
export const PIN_COLOURS: Record<string, string> = {
  food: "#6dba5a",
  luxury: "#e0a92f",
  mines: "#7c9cc4",
  gathered: "#b07a45",
  precious: "#f0cf4f",
};

/** A pin's colour for a material key. */
export function pinColour(materials: readonly Material[], key: string): string {
  const family = materials.find((m) => m.key === key)?.family ?? "";
  return PIN_COLOURS[family] ?? "#d0d0d0";
}
