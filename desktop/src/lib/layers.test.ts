import { describe, expect, it } from "vitest";
import { DEFAULT_RULE, HIGHLANDS, LAKE, LAND, MOUNTAINS, SEA } from "./landEditor";
import {
  Doc,
  EMPTY,
  MAX_LAYERS,
  MAX_UNDO,
  clampRect,
  dragRect,
  fitRect,
  frameOf,
  hashKinds,
  originalFrame,
  readAt,
  type Rect,
} from "./layers";

function doc(width = 40, height = 30): Doc {
  return new Doc(width, height);
}

/** Draw as one change on the layer drawn on. */
function draw(d: Doc, work: () => void): boolean {
  expect(d.begin()).toBe(true);
  work();
  return d.commit();
}

function count(d: Doc, kind: number): number {
  return d.counts()[kind]!;
}

/** A layer with a picture of its own (``bw`` by ``bh``) at a rectangle of the sheet. */
function picture(d: Doc, name: string, bw: number, bh: number, rows: number[][], rect: Rect): void {
  const pixels = Uint8Array.from(rows.flat());
  expect(pixels.length).toBe(bw * bh);
  expect(d.addLayer(name, { pixels, bw, bh, ...rect })).not.toBeNull();
}

describe("brush", () => {
  it("dabs a round spot of the size it is given", () => {
    const d = doc();
    draw(d, () => {
      d.stamp(20, 15, 1, LAND);
      d.stamp(10, 10, 5, LAND);
    });
    expect(count(d, LAND)).toBe(1 + 21);
    expect(d.get(10, 8)).toBe(LAND);
    expect(d.get(8, 8)).toBe(SEA);
  });

  it("leaves no gap along a stroke, however fast the pointer moved", () => {
    const d = doc(100, 30);
    draw(d, () => d.stroke(2, 5, 90, 20, 3, LAND));
    for (let x = 2; x <= 90; x++) {
      const y = Math.round(5 + ((20 - 5) * (x - 2)) / (90 - 2));
      expect([d.get(x, y), d.get(x, y - 1), d.get(x, y + 1)]).toContain(LAND);
    }
    expect(d.get(90, 20)).toBe(LAND);
  });

  it("paints terrain on ground only, and a lake or land anywhere", () => {
    const d = doc();
    draw(d, () => d.rectangle(5, 5, 14, 14, 1, LAND));
    draw(d, () => d.stamp(4, 10, 9, MOUNTAINS));
    expect(d.get(8, 10)).toBe(MOUNTAINS);
    expect(d.get(1, 10)).toBe(SEA);
    draw(d, () => d.stamp(12, 8, 3, LAKE));
    expect(d.get(12, 8)).toBe(LAKE);
    draw(d, () => d.stamp(12, 8, 3, HIGHLANDS));
    expect(d.get(12, 8)).toBe(LAKE);
    draw(d, () => d.stamp(12, 8, 3, HIGHLANDS, { ...DEFAULT_RULE, terrainOnGround: false }));
    expect(d.get(12, 8)).toBe(HIGHLANDS);
  });

  it("clips at the edge of the sheet", () => {
    const d = doc(10, 10);
    draw(d, () => {
      d.stamp(0, 0, 9, LAND);
      d.stamp(9, 9, 9, LAND);
    });
    expect(d.get(0, 0)).toBe(LAND);
    expect(d.get(9, 9)).toBe(LAND);
    expect(d.get(-3, 4)).toBe(SEA);
  });

  it("erases to what is below, and the sea carves what is below", () => {
    const d = doc();
    draw(d, () => d.rectangle(0, 0, 19, 19, 1, LAND));
    expect(d.addLayer("above")).not.toBeNull();
    draw(d, () => d.stamp(5, 5, 3, SEA));
    expect(d.get(5, 5)).toBe(SEA);
    draw(d, () => d.stamp(5, 5, 3, EMPTY));
    expect(d.get(5, 5)).toBe(LAND);
  });
});

describe("shapes", () => {
  it("fills a rectangle between any two corners, and outlines it as thick as the brush", () => {
    const d = doc();
    draw(d, () => d.rectangle(12, 9, 5, 4, 1, LAND));
    expect(count(d, LAND)).toBe(8 * 6);
    const o = doc();
    draw(o, () => o.rectangle(5, 4, 12, 9, 2, LAND, { ...DEFAULT_RULE, filled: false }));
    expect(o.get(5, 4)).toBe(LAND);
    expect(o.get(8, 4)).toBe(LAND);
    expect(o.get(8, 7)).toBe(SEA);
  });

  it("fills an ellipse inside its box and leaves its corners out", () => {
    const d = doc();
    draw(d, () => d.ellipse(5, 5, 24, 18, 1, LAND));
    expect(d.get(15, 11)).toBe(LAND);
    expect(d.get(5, 5)).toBe(SEA);
    expect(d.get(24, 18)).toBe(SEA);
    const o = doc();
    draw(o, () => o.ellipse(5, 5, 24, 18, 2, LAND, { ...DEFAULT_RULE, filled: false }));
    expect(o.get(15, 11)).toBe(SEA);
    expect(o.get(5, 11)).toBe(LAND);
    expect(count(o, LAND)).toBeLessThan(count(d, LAND));
  });

  it("previews a shape from where it began: restore draws it afresh", () => {
    const d = doc();
    d.begin();
    d.rectangle(2, 2, 10, 10, 1, LAND);
    d.restore();
    expect(count(d, LAND)).toBe(0);
    d.rectangle(2, 2, 4, 4, 1, LAND);
    expect(d.commit()).toBe(true);
    expect(count(d, LAND)).toBe(9);
    d.begin();
    d.rectangle(2, 2, 10, 10, 1, LAND);
    d.cancel();
    expect(count(d, LAND)).toBe(9);
    expect(d.drawing).toBe(false);
  });
});

describe("fill", () => {
  it("floods the stretch it is in and stops at other kinds, also round bends", () => {
    const d = doc(20, 12);
    draw(d, () => d.rectangle(0, 5, 14, 5, 1, LAND)); // a wall with a gap at the right
    draw(d, () => expect(d.fill(3, 2, LAKE)).toBe(20 * 12 - 15));
    expect(d.get(3, 2)).toBe(LAKE);
    expect(d.get(19, 11)).toBe(LAKE); // round the end of the wall
    expect(d.get(3, 5)).toBe(LAND);
    expect(count(d, LAKE)).toBe(20 * 12 - 15);
    d.begin();
    expect(d.fill(3, 2, LAKE)).toBe(0);
    d.cancel();
  });

  it("leaves what is not ground alone when it is asked for terrain on ground", () => {
    const d = doc();
    d.begin();
    expect(d.fill(1, 1, MOUNTAINS)).toBe(0);
    expect(d.fill(1, 1, MOUNTAINS, { ...DEFAULT_RULE, terrainOnGround: false })).toBe(40 * 30);
    d.commit();
  });

  it("does not overflow on a large sheet and reports the dirty box", () => {
    const d = doc(800, 600);
    d.begin();
    expect(d.fill(1, 1, LAND)).toBe(800 * 600);
    d.commit();
    expect(d.takeDirty()).toEqual({ x0: 0, y0: 0, x1: 799, y1: 599 });
    expect(d.takeDirty()).toBeNull();
  });

  it("reads the sheet as it is seen, and paints on the layer drawn on only", () => {
    const d = doc(20, 10);
    draw(d, () => d.rectangle(0, 0, 9, 9, 1, LAND));
    const land = d.active;
    d.addLayer("mountains");
    draw(d, () => expect(d.fill(3, 3, MOUNTAINS)).toBe(100));
    expect(count(d, MOUNTAINS)).toBe(100);
    expect(land.pixels.some((value) => value === MOUNTAINS)).toBe(false);
    expect(count(d, LAND)).toBe(0);
  });
});

describe("undo", () => {
  it("takes back a stroke and brings it again", () => {
    const d = doc();
    draw(d, () => d.stamp(10, 10, 7, LAND));
    draw(d, () => d.stamp(10, 10, 3, MOUNTAINS));
    const mountains = count(d, MOUNTAINS);
    expect(d.undo()).toBe(true);
    expect(count(d, MOUNTAINS)).toBe(0);
    expect(d.undo()).toBe(true);
    expect(count(d, LAND)).toBe(0);
    expect(d.undo()).toBe(false);
    expect(d.canRedo).toBe(true);
    expect(d.redo()).toBe(true);
    expect(d.redo()).toBe(true);
    expect(count(d, MOUNTAINS)).toBe(mountains);
    expect(d.redo()).toBe(false);
  });

  it("forgets what can be brought again when something new is drawn", () => {
    const d = doc();
    draw(d, () => d.stamp(10, 10, 5, LAND));
    d.undo();
    draw(d, () => d.stamp(20, 10, 5, LAND));
    expect(d.canRedo).toBe(false);
  });

  it("does not keep a change that changed nothing", () => {
    const d = doc();
    d.begin();
    d.stamp(5, 5, 3, EMPTY);
    expect(d.commit()).toBe(false);
    expect(d.canUndo).toBe(false);
  });

  it("keeps only the latest changes", () => {
    const d = doc(200, 10);
    for (let i = 0; i < MAX_UNDO + 20; i++) draw(d, () => d.stamp(i, 5, 1, LAND));
    let undone = 0;
    while (d.undo()) undone++;
    expect(undone).toBe(MAX_UNDO);
    expect(count(d, LAND)).toBe(20);
  });
});

describe("layers", () => {
  it("shows the layers from the lowest up, an empty pixel showing what is below and the sea covering it", () => {
    const d = doc(10, 4);
    draw(d, () => d.rectangle(0, 0, 9, 3, 1, LAND));
    d.addLayer("up");
    draw(d, () => {
      d.rectangle(0, 0, 4, 1, 1, MOUNTAINS);
      d.rectangle(2, 0, 3, 3, 1, SEA);
    });
    expect(d.get(0, 0)).toBe(MOUNTAINS);
    expect(d.get(2, 2)).toBe(SEA);
    expect(d.get(7, 3)).toBe(LAND);
    expect(d.get(0, 3)).toBe(LAND);
    expect(d.layers).toHaveLength(2);
  });

  it("does not show a hidden layer, and does not draw on it", () => {
    const d = doc(10, 4);
    draw(d, () => d.rectangle(0, 0, 9, 3, 1, LAND));
    const land = d.active;
    d.addLayer("up");
    expect(d.setVisible(land.id, false)).toBe(true);
    expect(count(d, LAND)).toBe(0);
    d.select(land.id);
    expect(d.begin()).toBe(false);
    d.undo();
    expect(count(d, LAND)).toBe(40);
  });

  it("moves a layer without losing what leaves the sheet, and brings it back", () => {
    const d = doc(10, 4);
    picture(d, "land", 4, 2, [[1, 2, 3, 4], [4, 3, 2, 1]], { left: 8, top: 1, width: 4, height: 2 });
    expect(d.get(8, 1)).toBe(1);
    expect(d.get(9, 1)).toBe(2);
    const id = d.active.id;
    expect(d.setRect(id, { left: -2, top: 1, width: 4, height: 2 })).toBe(true);
    expect(d.get(0, 1)).toBe(3);
    expect(d.get(1, 2)).toBe(1);
    expect(d.get(8, 1)).toBe(SEA);
    expect(d.setRect(id, { left: 0, top: 1, width: 4, height: 2 })).toBe(true);
    expect([0, 1, 2, 3].map((x) => d.get(x, 1))).toEqual([1, 2, 3, 4]);
    d.undo();
    d.undo();
    expect(d.get(8, 1)).toBe(1);
    expect(d.get(9, 2)).toBe(3); // the second row, second column of the picture
  });

  it("resizes by reading the picture nearest-pixel, as the generator lays a picture on the sheet", () => {
    const d = doc(12, 12);
    // A picture of 6 columns by 3 rows on a rectangle of 10 by 5 at the sheet's top (``centered``).
    const rows = [[1, 2, 3, 4, 1, 2], [2, 3, 4, 1, 2, 3], [3, 4, 1, 2, 3, 4]];
    picture(d, "pic", 6, 3, rows, { left: 0, top: 1, width: 10, height: 5 });
    for (let y = 0; y < 5; y++) {
      for (let x = 0; x < 10; x++) {
        expect(d.get(x, 1 + y)).toBe(rows[Math.floor((y * 3) / 5)]![Math.floor((x * 6) / 10)]);
      }
    }
    expect(d.get(0, 0)).toBe(SEA);
    expect(d.get(0, 6)).toBe(SEA);
  });

  it("resizes a layer many times without losing it", () => {
    const d = doc(40, 40);
    picture(d, "pic", 2, 2, [[1, 2], [3, 4]], { left: 0, top: 0, width: 2, height: 2 });
    const id = d.active.id;
    expect(d.setRect(id, { left: 0, top: 0, width: 20, height: 20 })).toBe(true);
    expect(d.setRect(id, { left: 0, top: 0, width: 3, height: 3 })).toBe(true);
    expect(d.setRect(id, { left: 5, top: 5, width: 2, height: 2 })).toBe(true);
    expect([d.get(5, 5), d.get(6, 5), d.get(5, 6), d.get(6, 6)]).toEqual([1, 2, 3, 4]);
    expect(clampRect({ left: 1.4, top: -2.6, width: 0, height: -3 })).toEqual({ left: 1, top: -3, width: 1, height: 1 });
  });

  it("draws on a resized layer as it is shown, and what it shows stays", () => {
    const d = doc(10, 10);
    picture(d, "pic", 2, 2, [[1, 2], [3, 4]], { left: 2, top: 2, width: 4, height: 4 });
    const before = d.flatten();
    draw(d, () => d.stamp(8, 8, 1, LAKE));
    const after = d.flatten();
    expect(after[8 * 10 + 8]).toBe(LAKE);
    after[8 * 10 + 8] = SEA;
    expect(Array.from(after)).toEqual(Array.from(before));
    expect(d.undo()).toBe(true);
    expect(d.flatten()).toEqual(before);
    expect(d.redo()).toBe(true);
    expect(d.get(8, 8)).toBe(LAKE);
    expect(d.get(2, 2)).toBe(1);
    expect(d.get(5, 5)).toBe(4);
  });

  it("draws where the layer is not: it grows, and the undo goes back without a trace", () => {
    const d = doc(20, 20);
    picture(d, "small", 3, 3, [[1, 1, 1], [1, 1, 1], [1, 1, 1]], { left: 10, top: 10, width: 3, height: 3 });
    draw(d, () => d.stamp(1, 1, 3, LAND));
    expect(d.get(1, 1)).toBe(LAND);
    expect(d.get(11, 11)).toBe(1);
    draw(d, () => d.stamp(15, 15, 3, LAKE));
    expect(d.undo()).toBe(true);
    expect(d.undo()).toBe(true);
    expect(d.get(1, 1)).toBe(SEA);
    expect(d.redo()).toBe(true);
    expect(d.redo()).toBe(true);
    expect(d.get(1, 1)).toBe(LAND);
    expect(d.get(15, 15)).toBe(LAKE);
    expect(d.get(11, 11)).toBe(1);
  });

  it("keeps every step of the undo right through moves, strokes and structure", () => {
    const d = doc(30, 20);
    const states: Uint8Array[] = [d.flatten()];
    const step = (work: () => void): void => {
      work();
      states.push(d.flatten());
    };
    step(() => draw(d, () => d.rectangle(2, 2, 12, 9, 1, LAND)));
    step(() => d.addLayer("hills"));
    step(() => draw(d, () => d.stamp(6, 5, 5, HIGHLANDS)));
    step(() => d.setRect(d.active.id, { left: 8, top: 4, width: 30, height: 20 }));
    step(() => draw(d, () => d.stamp(20, 10, 3, MOUNTAINS, { ...DEFAULT_RULE, terrainOnGround: false })));
    step(() => d.setRect(d.active.id, { left: 0, top: 0, width: 15, height: 10 }));
    step(() => draw(d, () => d.stamp(3, 3, 3, LAKE)));
    step(() => d.moveLayer(d.active.id, 0));
    step(() => d.mergeDown(d.layers[1]!.id));
    for (let i = states.length - 2; i >= 0; i--) {
      expect(d.undo()).toBe(true);
      expect(d.flatten()).toEqual(states[i]);
    }
    expect(d.undo()).toBe(false);
    for (let i = 1; i < states.length; i++) {
      expect(d.redo()).toBe(true);
      expect(d.flatten()).toEqual(states[i]);
    }
  });

  it("adds, duplicates, orders, renames and removes layers, each a step of the undo", () => {
    const d = doc();
    const bottom = d.active.id;
    draw(d, () => d.rectangle(0, 0, 9, 9, 1, LAND));
    const copy = d.duplicateLayer(bottom, "copy")!;
    expect(d.layers.map((layer) => layer.name)).toEqual(["Layer 1", "copy"]);
    expect(d.active.id).toBe(copy.id);
    expect(copy.pixels).not.toBe(d.layer(bottom)!.pixels);
    draw(d, () => d.stamp(3, 3, 3, SEA));
    expect(d.get(3, 3)).toBe(SEA);
    expect(d.layer(bottom)!.pixels.some((value) => value === SEA)).toBe(false);
    expect(d.moveLayer(copy.id, 0)).toBe(true);
    expect(d.layers[0]!.id).toBe(copy.id);
    expect(d.get(3, 3)).toBe(LAND);
    expect(d.renameLayer(copy.id, "bay")).toBe(true);
    expect(d.renameLayer(copy.id, "bay")).toBe(false);
    expect(d.removeLayer(copy.id)).toBe(true);
    expect(d.layers).toHaveLength(1);
    d.undo();
    expect(d.layer(copy.id)!.name).toBe("bay");
    d.undo();
    expect(d.layer(copy.id)!.name).toBe("copy");
  });

  it("takes out the last layer by emptying it", () => {
    const d = doc();
    draw(d, () => d.stamp(5, 5, 5, LAND));
    expect(d.removeLayer(d.active.id)).toBe(true);
    expect(d.layers).toHaveLength(1);
    expect(d.blankSheet).toBe(true);
    d.undo();
    expect(count(d, LAND)).toBeGreaterThan(0);
  });

  it("merges a layer into the one below as it is shown", () => {
    const d = doc(10, 6);
    draw(d, () => d.rectangle(0, 0, 9, 5, 1, LAND));
    picture(d, "pic", 2, 2, [[MOUNTAINS, EMPTY], [EMPTY, LAKE]], { left: 8, top: 4, width: 4, height: 4 });
    const shown = d.flatten();
    expect(d.mergeDown(d.active.id)).toBe(true);
    expect(d.layers).toHaveLength(1);
    expect(d.flatten()).toEqual(shown);
    d.setVisible(d.active.id, false);
    d.addLayer("x");
    expect(d.mergeDown(d.active.id)).toBe(false);
    expect(doc().mergeDown(doc().active.id)).toBe(false);
  });

  it("adds only what a picture changes, and a picture on its own layer", () => {
    const d = doc(10, 4);
    draw(d, () => d.rectangle(0, 0, 4, 3, 1, LAND));
    const next = d.flatten();
    next[1] = MOUNTAINS;
    next[9] = LAKE;
    d.addLayer("up");
    d.select(d.layers[0]!.id);
    const layer = d.addDifference("added", next)!;
    expect(d.layers[d.layers.length - 1]).toBe(layer);
    expect(layer.pixels.filter((value) => value !== EMPTY)).toHaveLength(2);
    expect(Array.from(d.flatten())).toEqual(Array.from(next));
    expect(d.addDifference("nothing", d.flatten())).toBeNull();
    const kinds = new Uint8Array(40);
    kinds[5] = LAND;
    d.addKinds("ready", kinds);
    expect(d.get(5, 0)).toBe(LAND);
    expect(d.get(1, 0)).toBe(MOUNTAINS);
    expect(() => d.addKinds("wrong", new Uint8Array(3))).toThrow();
  });

  it("picks the layer that shows a pixel", () => {
    const d = doc(10, 4);
    draw(d, () => d.rectangle(0, 0, 3, 3, 1, LAND));
    const low = d.active;
    d.addLayer("up");
    draw(d, () => d.rectangle(2, 0, 5, 3, 1, MOUNTAINS));
    expect(d.layerAt(1, 1)?.id).toBe(low.id);
    expect(d.layerAt(3, 1)?.id).toBe(d.active.id);
    expect(d.layerAt(9, 1)).toBeNull();
    expect(readAt(low, 20, 20)).toBe(EMPTY);
  });

  it("clears every layer to one, and limits the layers", () => {
    const d = doc(10, 4);
    draw(d, () => d.stamp(2, 2, 3, LAND));
    d.addLayer("two");
    expect(d.clear("Layer 1")).toBe(true);
    expect(d.layers).toHaveLength(1);
    expect(d.blankSheet).toBe(true);
    expect(d.clear("Layer 1")).toBe(false);
    d.undo();
    expect(d.layers).toHaveLength(2);
    for (let i = d.layers.length; i < MAX_LAYERS; i++) expect(d.addLayer(`n${i}`)).not.toBeNull();
    expect(d.addLayer("one too many")).toBeNull();
  });

  it("is made of layers it is given, and knows a picture again by its hash", () => {
    const pixels = Uint8Array.from([LAND, EMPTY, MOUNTAINS, SEA]);
    const d = Doc.of(4, 2, [{ name: "a", pixels, bw: 2, bh: 2, left: 1, top: 0, width: 2, height: 2 }]);
    expect(d.get(1, 0)).toBe(LAND);
    expect(d.get(2, 0)).toBe(SEA);
    expect(d.get(1, 1)).toBe(MOUNTAINS);
    expect(d.takeDirty()).toBeNull();
    expect(hashKinds(d.flatten())).toBe(hashKinds(d.flatten()));
    expect(hashKinds(new Uint8Array(4))).not.toBe(hashKinds(new Uint8Array([0, 0, 0, 1])));
    expect(() => Doc.of(4, 2, [{ name: "bad", pixels, bw: 3, bh: 2, left: 0, top: 0, width: 3, height: 2 }])).toThrow();
  });

  it("follows a placement as it goes, and puts the layer back when it is cancelled", () => {
    const d = doc(10, 4);
    picture(d, "pic", 2, 2, [[1, 2], [3, 4]], { left: 0, top: 0, width: 2, height: 2 });
    const id = d.active.id;
    d.takeDirty();
    expect(d.beginPlace(id)).toBe(true);
    expect(d.begin()).toBe(false);
    d.place({ left: 5, top: 1, width: 2, height: 2 });
    expect(d.get(5, 1)).toBe(1);
    expect(d.get(0, 0)).toBe(SEA);
    expect(d.takeDirty()).toEqual({ x0: 0, y0: 0, x1: 6, y1: 2 });
    d.cancelPlace();
    expect(d.get(0, 0)).toBe(1);
    expect(d.placing).toBe(false);
    expect(d.endPlace()).toBe(false);
    expect(d.canUndo).toBe(true);
    d.undo();
    expect(d.canUndo).toBe(false);
  });
});

describe("dragging a layer", () => {
  const start = { left: 10, top: 20, width: 40, height: 20 };

  it("moves by whole pixels", () => {
    expect(dragRect(start, "move", 5.4, -3.6)).toEqual({ left: 15, top: 16, width: 40, height: 20 });
  });

  it("resizes by an edge, the opposite edge staying", () => {
    expect(dragRect(start, "e", 10, 99)).toEqual({ left: 10, top: 20, width: 50, height: 20 });
    expect(dragRect(start, "w", 10, 99)).toEqual({ left: 20, top: 20, width: 30, height: 20 });
    expect(dragRect(start, "n", 99, -10)).toEqual({ left: 10, top: 10, width: 40, height: 30 });
    expect(dragRect(start, "s", 99, 10)).toEqual({ left: 10, top: 20, width: 40, height: 30 });
  });

  it("keeps the proportions by a corner, unless it is freed", () => {
    expect(dragRect(start, "se", 20, 3)).toEqual({ left: 10, top: 20, width: 60, height: 30 });
    expect(dragRect(start, "nw", -20, 1)).toEqual({ left: -10, top: 10, width: 60, height: 30 });
    expect(dragRect(start, "se", 20, 3, true)).toEqual({ left: 10, top: 20, width: 60, height: 23 });
  });

  it("is never turned inside out", () => {
    expect(dragRect(start, "e", -100, 0)).toEqual({ left: 10, top: 20, width: 1, height: 20 });
    expect(dragRect(start, "nw", 100, 100, true)).toEqual({ left: 49, top: 39, width: 1, height: 1 });
  });

  it("fits in a box with the same proportions, centred", () => {
    expect(fitRect({ left: 5, top: 5, width: 200, height: 100 }, { x0: 10, y0: 10, x1: 109, y1: 79 })).toEqual({
      left: 10,
      top: 20,
      width: 100,
      height: 50,
    });
  });
});

describe("the frame of what is on a layer", () => {
  it("hugs what was drawn, not the buffer, and holds nothing of an empty layer", () => {
    const d = doc(40, 30);
    expect(frameOf(d.active)).toBeNull();
    expect(d.beginPlace(d.active.id)).toBe(false);
    draw(d, () => d.rectangle(10, 5, 19, 9, 1, LAND));
    expect(frameOf(d.active)).toEqual({ left: 10, top: 5, width: 10, height: 5 });
    expect(originalFrame(d.active)).toEqual({ left: 10, top: 5, width: 10, height: 5 });
  });

  it("moves and resizes what was drawn with its frame, and brings every step back", () => {
    const d = doc(40, 30);
    draw(d, () => d.rectangle(10, 5, 19, 9, 1, LAND));
    const first = d.flatten();
    const id = d.active.id;
    expect(d.setRect(id, { left: 20, top: 20, width: 20, height: 10 })).toBe(true);
    expect(frameOf(d.active)).toEqual({ left: 20, top: 20, width: 20, height: 10 });
    expect(d.get(20, 20)).toBe(LAND);
    expect(d.get(39, 29)).toBe(LAND);
    expect(d.get(19, 20)).toBe(SEA);
    expect(d.get(12, 6)).toBe(SEA);
    expect(originalFrame(d.active)).toEqual({ left: 20, top: 20, width: 10, height: 5 });
    expect(d.setRect(id, { left: 0, top: 0, width: 10, height: 5 })).toBe(true);
    expect(d.get(9, 4)).toBe(LAND);
    expect(d.undo()).toBe(true);
    expect(d.undo()).toBe(true);
    expect(d.flatten()).toEqual(first);
    expect(d.redo()).toBe(true);
    expect(d.get(39, 29)).toBe(LAND);
  });

  it("leaves a layer as it was when it was taken hold of and not moved", () => {
    const d = doc(40, 30);
    draw(d, () => d.stamp(20, 15, 3, LAND));
    const layer = d.active;
    const pixels = layer.pixels;
    expect(d.beginPlace(layer.id)).toBe(true);
    expect(d.endPlace()).toBe(false);
    expect(d.active.pixels).toBe(pixels);
    expect(d.canUndo).toBe(true);
    d.undo();
    expect(d.canUndo).toBe(false);
    expect(d.blankSheet).toBe(true);
  });

  it("goes through strokes made before and after a placement, undone and brought again", () => {
    const d = doc(40, 30);
    const states = [d.flatten()];
    const step = (work: () => void): void => {
      work();
      states.push(d.flatten());
    };
    step(() => draw(d, () => d.stamp(8, 8, 5, LAND)));
    step(() => d.setRect(d.active.id, { left: 25, top: 12, width: 10, height: 10 }));
    step(() => draw(d, () => d.stamp(2, 2, 3, LAND)));
    step(() => draw(d, () => d.stamp(30, 20, 3, EMPTY)));
    step(() => d.setRect(d.active.id, { left: 1, top: 1, width: 30, height: 20 }));
    for (let i = states.length - 2; i >= 0; i--) {
      expect(d.undo()).toBe(true);
      expect(d.flatten()).toEqual(states[i]);
    }
    for (let i = 1; i < states.length; i++) {
      expect(d.redo()).toBe(true);
      expect(d.flatten()).toEqual(states[i]);
    }
  });

  it("keeps a frame the sheet cannot hold: what lies outside comes back", () => {
    const d = doc(20, 10);
    picture(d, "pic", 4, 2, [[1, 2, 3, 4], [4, 3, 2, 1]], { left: 18, top: 1, width: 4, height: 2 });
    expect(frameOf(d.active)).toEqual({ left: 18, top: 1, width: 4, height: 2 });
    expect(d.get(19, 1)).toBe(2);
    expect(d.setRect(d.active.id, { left: 8, top: 1, width: 4, height: 2 })).toBe(true);
    expect([8, 9, 10, 11].map((x) => d.get(x, 1))).toEqual([1, 2, 3, 4]);
  });
});
