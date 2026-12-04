import { describe, expect, it } from "vitest";
import { WorldAtlas } from "./atlas";
import { landKeys, pendingRows, placeIndex, strokeMode } from "./editing";
import { editBundle } from "./editFixture";
import type { EditsState, Material } from "./types";

const materials: Material[] = [
  { key: "wheat", family: "food", label: "Wheat" },
  { key: "iron", family: "mines", label: "Iron" },
  { key: "fish", family: "food", label: "Fish" },
];

describe("editing", () => {
  const atlas = new WorldAtlas(editBundle());

  it("indexes locations and the places the world names, leaving the sea out", () => {
    const index = placeIndex(atlas);
    expect(index.get("rnw_loc_00001")).toEqual({ kind: "location", cell: 0 });
    expect(index.get("rnw_prov_1")).toEqual({ kind: "province", cell: 0 });
    expect(index.get("area_one")?.kind).toBe("area");
    expect(index.get("region_key")?.kind).toBe("region");
    expect(index.has("rnw_loc_00003")).toBe(false);
    expect(index.get("rnw_loc_00004")?.kind).toBe("location");
  });

  it("offers the renameable places of a location, the location first", () => {
    const facts = atlas.facts(0);
    expect(facts?.places.map((p) => [p.kind, p.key, p.name])).toEqual([
      ["location", "rnw_loc_00001", "Alta"],
      ["province", "rnw_prov_1", "Prov A"],
      ["area", "area_one", "Area One"],
      ["region", "region_key", "Region"],
    ]);
    expect(atlas.facts(2)?.places).toEqual([]);
  });

  it("keeps only ordinary land for a mark", () => {
    expect(landKeys(atlas, [0, 1, 2, 3, 9, -1])).toEqual(["rnw_loc_00001", "rnw_loc_00002"]);
  });

  it("turns a stroke into an erase when it starts on a location that already has the brush", () => {
    expect(strokeMode({ rnw_loc_00001: "fish" }, "rnw_loc_00001", "fish")).toBe("erase");
    expect(strokeMode({ rnw_loc_00001: "iron" }, "rnw_loc_00001", "fish")).toBe("paint");
    expect(strokeMode({}, "rnw_loc_00001", "fish")).toBe("paint");
  });

  it("lists what is not applied: marks first, a taken-back mark as returning to the generated one", () => {
    const edits: EditsState = {
      problem: null,
      marks: { rnw_loc_00002: "fish" },
      names: { rnw_prov_1: "Ferrovia" },
      pending: { marks: ["rnw_loc_00001", "rnw_loc_00002"], names: ["rnw_prov_1"] },
    };
    const rows = pendingRows(atlas, edits, materials);
    expect(rows.map((r) => [r.kind, r.key, r.from, r.to])).toEqual([
      ["mark", "rnw_loc_00001", "Wheat", null],
      ["mark", "rnw_loc_00002", "Iron", "Fish"],
      ["rename", "rnw_prov_1", "Prov A", "Ferrovia"],
    ]);
    expect(rows[2].place).toBe("province");
  });
});
