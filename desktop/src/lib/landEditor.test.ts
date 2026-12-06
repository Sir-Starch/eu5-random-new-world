import { describe, expect, it } from "vitest";
import {
  BACK,
  LAND,
  MOUNTAINS,
  SEA,
  backdropRgba,
  clampZoom,
  fitCamera,
  kindsFromRgba,
  refused,
  rgbaFromKinds,
  sayReport,
  toSheet,
  zoomAt,
  type Report,
} from "./landEditor";

describe("pictures", () => {
  const palette = [
    [0, 0, 0],
    [255, 255, 255],
    [160, 82, 45],
    [218, 165, 32],
    [124, 205, 124],
    [30, 144, 255],
  ];

  it("turns kinds into the generator's colours and back", () => {
    const kinds = new Uint8Array([0, 1, 2, 3, 4, 5, 1, 0]);
    const rgba = rgbaFromKinds(kinds, palette);
    expect(Array.from(rgba.slice(8, 12))).toEqual([160, 82, 45, 255]);
    expect(Array.from(kindsFromRgba(rgba, palette))).toEqual(Array.from(kinds));
  });

  it("reads a colour that is a little off as the nearest kind", () => {
    const rgba = new Uint8ClampedArray([250, 252, 255, 255, 10, 4, 2, 255, 150, 90, 50, 255]);
    expect(Array.from(kindsFromRgba(rgba, palette))).toEqual([LAND, SEA, MOUNTAINS]);
  });

  it("draws the area, the Americas, the island groups and the coast margin", () => {
    const classes = { outside: 20, area: 90, islands: 62, americas: 118 };
    const greys = new Uint8Array([20, 90, 118, 62]);
    const margin = new Uint8Array([0, 255, 0, 0]);
    const plain = backdropRgba(greys, margin, classes, { showAmericas: true, showIslands: true, showMargin: false }, 4);
    expect(Array.from(plain.slice(0, 3))).toEqual([...BACK.outside]);
    expect(Array.from(plain.slice(4, 7))).toEqual([...BACK.area]);
    expect(Array.from(plain.slice(8, 11))).toEqual([...BACK.americas]);
    expect(Array.from(plain.slice(12, 15))).toEqual([...BACK.islands]);
    const hidden = backdropRgba(greys, margin, classes, { showAmericas: false, showIslands: false, showMargin: false }, 4);
    expect(Array.from(hidden.slice(8, 11))).toEqual([...BACK.area]);
    expect(Array.from(hidden.slice(12, 15))).toEqual([...BACK.area]);
    const hatched = backdropRgba(greys, margin, classes, { showAmericas: true, showIslands: true, showMargin: true }, 4);
    expect(Array.from(hatched.slice(4, 7))).not.toEqual([...BACK.area]);
  });
});

describe("the camera", () => {
  const box = { width: 800, height: 600 };

  it("fits the sheet in the box and centres it", () => {
    const camera = fitCamera(box, 400, 500);
    expect(camera.scale).toBeCloseTo((600 - 48) / 500);
    expect(camera.x).toBeCloseTo((800 - 400 * camera.scale) / 2);
  });

  it("keeps the pixel under the pointer while zooming, within the limits", () => {
    const camera = fitCamera(box, 400, 500);
    const before = toSheet(camera, 300, 200);
    const after = toSheet(zoomAt(camera, 3, 300, 200), 300, 200);
    expect(after[0]).toBeCloseTo(before[0]);
    expect(after[1]).toBeCloseTo(before[1]);
    expect(zoomAt(camera, 1e9, 0, 0).scale).toBe(clampZoom(1e9));
    expect(zoomAt(camera, 1e-9, 0, 0).scale).toBe(clampZoom(1e-9));
  });
});

describe("what the generator says", () => {
  const report: Report = {
    land: 213,
    mountains: 0,
    highlands: 0,
    lowlands: 0,
    lakes: 0,
    wastelands: 0,
    waste_share: 0,
    waste_high: 500,
    walled: 0,
    outside: 0,
    kept: 100,
    specks: 0,
    open_lakes: [],
    islands: 0,
    low: 30,
    high: 900,
    refusal: "",
  };

  it("is satisfied with a plain land", () => {
    expect(sayReport(report)).toEqual([{ level: "ok", key: "editor.check.land", values: { share: "21.3" } }]);
    expect(refused(report)).toBe(false);
    expect(refused(null)).toBe(true);
  });

  it("warns of what will be dropped or moved, the worst first, and refuses what cannot be made", () => {
    const warned = sayReport({ ...report, kept: 80, specks: 2, islands: 1 });
    expect(warned.map((line) => line.key)).toEqual([
      "editor.check.dropped",
      "editor.check.specks",
      "editor.check.islands",
      "editor.check.land",
    ]);
    expect(warned[0]!.values).toEqual({ dropped: 20 });
    const lake = { ...report, refusal: "lake_open" as const, open_lakes: [[3, 4] as [number, number]] };
    expect(sayReport(lake)[0]).toEqual({ level: "error", key: "editor.check.lake_open", values: { count: 1 } });
    expect(refused(lake)).toBe(true);
    expect(sayReport({ ...report, refusal: "share" })[0]!.level).toBe("error");
    expect(sayReport({ ...report, refusal: "outside", kept: 20 })[0]!.key).toBe("editor.check.outside_all");
  });

  it("tells how much is wasteland, what it walls off, and refuses too much of it", () => {
    const waste = sayReport({ ...report, wastelands: 900, waste_share: 125, walled: 12 });
    expect(waste.map((line) => line.key)).toEqual([
      "editor.check.walled",
      "editor.check.land",
      "editor.check.wasteland_share",
    ]);
    expect(waste[0]!.values).toEqual({ share: 1.2 });
    expect(waste[2]!.values).toEqual({ share: "12.5" });
    const many = { ...report, wastelands: 9000, waste_share: 612, refusal: "wastelands" as const };
    expect(sayReport(many)[0]).toEqual({
      level: "error",
      key: "editor.check.wastelands",
      values: { share: "61.2", high: 50 },
    });
    expect(refused(many)).toBe(true);
  });
});
