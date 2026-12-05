import { describe, expect, it } from "vitest";
import { ASPECT, CARD_EXTRA, GAP, MAX_CARD, MIN_CARD, PAD, sketchGrid } from "./sketchGrid";

describe("sketchGrid", () => {
  it("fills a wide, tall pane with six sketches in two rows of three", () => {
    const { columns, card } = sketchGrid(6, 1390, 900);
    expect(columns).toBe(3);
    // Far larger than the 220 px minimum the old grid used on a pane like this.
    expect(card).toBeGreaterThan(400);
    expect(3 * card + 2 * GAP + 2 * PAD).toBeLessThanOrEqual(1390);
  });

  it("never lays out more than the pane's height holds", () => {
    for (const [count, width, height] of [[6, 1390, 600], [4, 900, 700], [12, 1200, 800], [1, 1000, 500]] as const) {
      const { columns, card } = sketchGrid(count, width, height);
      const rows = Math.ceil(count / columns);
      const tall = (card - 10) / ASPECT + CARD_EXTRA;
      expect(rows * tall + (rows - 1) * GAP + 2 * PAD).toBeLessThanOrEqual(height + 1);
      expect(columns * card + (columns - 1) * GAP + 2 * PAD).toBeLessThanOrEqual(width + 1);
    }
  });

  it("takes the fewer columns when two layouts give equal cards", () => {
    expect(sketchGrid(2, 400, 4000).columns).toBe(1);
  });

  it("keeps the smallest card in a pane that is too small, and scrolls", () => {
    expect(sketchGrid(6, 200, 150)).toEqual({ columns: 1, card: MIN_CARD });
  });

  it("lays one sketch out at the pane's size, up to the largest card", () => {
    expect(sketchGrid(1, 800, 600).columns).toBe(1);
    expect(sketchGrid(1, 2000, 1500)).toEqual({ columns: 1, card: MAX_CARD });
  });

  it("puts a few sketches of the largest size side by side", () => {
    expect(sketchGrid(2, 2000, 1500)).toEqual({ columns: 2, card: MAX_CARD });
  });
});
