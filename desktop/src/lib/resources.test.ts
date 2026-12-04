import { describe, expect, it } from "vitest";
import { familyBlocks } from "./resources";
import type { ControlInfo, ValueState } from "./types";

const control = (name: string, family: string, extra = false): ControlInfo => ({
  key: `resources.${name}`,
  group: "resources",
  low: 0,
  high: 3000,
  decimals: 2,
  unit: "×",
  steps: 100,
  logarithmic: false,
  advanced: true,
  extra,
  family,
  default: 1,
});

const value = (shown: number, changed = false): ValueState => ({
  shown,
  position: 0,
  default: 1,
  default_position: 0,
  changed,
});

const members = [
  control("wheat", "food"),
  control("fish", "food"),
  control("rice", "food", true),
  control("iron", "mines"),
  control("tin", "mines", true),
  control("gold", "precious"),
];
const values: Record<string, ValueState> = {
  "resources.wheat": value(1, true),
  "resources.fish": value(1),
  "resources.rice": value(0.5, true),
  "resources.iron": value(1),
  "resources.tin": value(0),
  "resources.gold": value(1),
};
const names: Record<string, string> = { wheat: "Wheat", fish: "Fish", rice: "Rice", iron: "Iron", tin: "Tin", gold: "Gold" };
const label = (c: ControlInfo): string => names[c.key.split(".")[1]];
const families = ["food", "luxury", "mines", "precious"];

describe("familyBlocks", () => {
  it("puts the sliders in the families' order and leaves out an empty family", () => {
    const blocks = familyBlocks(members, values, families, label);
    expect(blocks.map((b) => b.family)).toEqual(["food", "mines", "precious"]);
    expect(blocks[0].native.map((c) => c.key)).toEqual(["resources.wheat", "resources.fish"]);
    expect(blocks[0].extra.map((c) => c.key)).toEqual(["resources.rice"]);
  });

  it("counts what differs from the world type and the extras that are switched on", () => {
    const [food, mines] = familyBlocks(members, values, families, label);
    expect(food.changed).toBe(2);
    expect(food.active).toBe(1);
    expect(mines.changed).toBe(0);
    expect(mines.active).toBe(0);
  });

  it("filters by name, ignoring case, over the native and the extra sliders", () => {
    const blocks = familyBlocks(members, values, families, label, "  I ");
    expect(blocks.map((b) => b.family)).toEqual(["food", "mines"]);
    expect(blocks[0].native.map((c) => c.key)).toEqual(["resources.fish"]);
    expect(blocks[0].extra.map((c) => c.key)).toEqual(["resources.rice"]);
    expect(blocks[1].native.map((c) => c.key)).toEqual(["resources.iron"]);
    expect(blocks[1].extra.map((c) => c.key)).toEqual(["resources.tin"]);
    expect(familyBlocks(members, values, families, label, "zzz")).toEqual([]);
  });

  it("skips a slider the world type does not offer", () => {
    const fewer = { ...values };
    delete fewer["resources.fish"];
    const [food] = familyBlocks(members, fewer, families, label);
    expect(food.native.map((c) => c.key)).toEqual(["resources.wheat"]);
  });
});
