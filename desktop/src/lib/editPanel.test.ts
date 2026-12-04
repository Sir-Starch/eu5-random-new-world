// @vitest-environment happy-dom
import { afterEach, expect, it, vi } from "vitest";
import { flushSync, mount, unmount } from "svelte";
import EditPanel from "../components/EditPanel.svelte";
import { app } from "./app.svelte";
import { WorldAtlas } from "./atlas";
import { editBundle } from "./editFixture";
import { map } from "./mapSession.svelte";
import type { State, Static } from "./types";

let panel: ReturnType<typeof mount> | undefined;

afterEach(async () => {
  if (panel) await unmount(panel);
  panel = undefined;
  app.now = null;
  app.info = null;
  map.atlas = null;
  map.pinned = -1;
  map.brush = "";
  vi.restoreAllMocks();
});

function open(edits: Record<string, unknown>): ReturnType<typeof vi.spyOn> {
  const call = vi.spyOn(app, "call").mockResolvedValue(null);
  app.info = {
    resource_families: ["food", "mines"],
    materials: [
      { key: "wheat", family: "food", label: "Wheat" },
      { key: "iron", family: "mines", label: "Iron" },
      { key: "fish", family: "food", label: "Fish" },
    ],
    custom_name_limit: 32,
    strings: {
      "tab.edit": "Edit",
      "edit.brush": "Resource to paint",
      "edit.brush_none": "No resource chosen",
      "edit.pending": "Not applied yet",
      "edit.pending_none": "Nothing yet",
      "edit.apply": "Apply as a new version",
      "edit.how": "How to apply",
      "edit.mode_patch": "Write into this world",
      "edit.mode_patch_tip": "Rewrites only the marked locations.",
      "edit.mode_rebuild": "Make the world again",
      "edit.mode_rebuild_tip": "Runs the whole generator again.",
      "edit.discard": "Discard changes",
      "edit.take_back": "Take this back",
      "edit.names": "Names here",
      "edit.names_hint": "Pick a location",
      "edit.summary": "{marks} marked · {renames} renamed",
      "edit.place.location": "Location",
      "edit.place.province": "Province",
      "edit.place.area": "Area",
      "edit.place.region": "Region",
      "edit.renamed": "Renamed by you",
      "edit.rename_field": "New name for {place}",
      "edit.rename_back": "Take the rename back",
      "family.food": "Food and animals",
      "family.mines": "Metals",
    },
  } as unknown as Static;
  map.atlas = new WorldAtlas(editBundle());
  app.now = {
    busy: false,
    preferences: { show_new_world: false },
    world: { id: "w", name: "W", atlas: true, revealed: true, placement: "kept", edits },
  } as unknown as State;
  panel = mount(EditPanel, { target: document.body });
  flushSync();
  return call;
}

const button = (label: string): HTMLButtonElement | undefined =>
  Array.from(document.querySelectorAll("button")).find((b) => b.textContent?.trim() === label || b.getAttribute("aria-label") === label);

it("lists what is not applied and applies or discards it", () => {
  const call = open({
    problem: null,
    marks: { rnw_loc_00002: "fish" },
    names: {},
    pending: { marks: ["rnw_loc_00001", "rnw_loc_00002"], names: [] },
    counts: { marks: 1, renames: 0, marks_changed: 2, renames_changed: 0 },
    changed: true,
  });
  expect(document.body.textContent).toContain("Alta");
  expect(document.body.textContent).toContain("Beru");
  expect(document.body.textContent).toContain("Iron → Fish");
  button("Apply as a new version")!.click();
  expect(call).toHaveBeenCalledWith("apply_edits", { keep_both: false, rebuild: false });
  button("Discard changes")!.click();
  expect(call).toHaveBeenCalledWith("discard_edits", {});
  // Each row can be taken back by itself.
  document.querySelectorAll<HTMLButtonElement>("button[aria-label='Take this back']")[0].click();
  expect(call).toHaveBeenCalledWith("mark_locations", { keys: ["rnw_loc_00001"], material: null });
});

it("keeps apply and discard off while nothing has changed", () => {
  open({ problem: null, marks: {}, names: {}, pending: { marks: [], names: [] }, counts: { marks: 0, renames: 0, marks_changed: 0, renames_changed: 0 }, changed: false });
  expect(button("Apply as a new version")!.disabled).toBe(true);
  expect(button("Discard changes")!.disabled).toBe(true);
  expect(document.body.textContent).toContain("Nothing yet");
});

it("chooses the brush from the families' resources", () => {
  open({ problem: null, marks: {}, names: {}, pending: { marks: [], names: [] }, counts: { marks: 0, renames: 0, marks_changed: 0, renames_changed: 0 }, changed: false });
  const select = document.querySelector<HTMLSelectElement>("select")!;
  expect(Array.from(select.querySelectorAll("optgroup")).map((g) => g.label)).toEqual(["Food and animals", "Metals"]);
  select.value = "iron";
  select.dispatchEvent(new Event("change", { bubbles: true }));
  flushSync();
  expect(map.brush).toBe("iron");
});

it("renames the places of the pinned location and sends the typed name", () => {
  const call = open({ problem: null, marks: {}, names: {}, pending: { marks: [], names: [] }, counts: { marks: 0, renames: 0, marks_changed: 0, renames_changed: 0 }, changed: false });
  map.pinned = 0;
  flushSync();
  const input = document.querySelector<HTMLInputElement>("input[aria-label='New name for Prov A']")!;
  expect(input.value).toBe("Prov A");
  input.value = "Ferrovia";
  input.dispatchEvent(new Event("input", { bubbles: true }));
  input.dispatchEvent(new Event("blur"));
  expect(call).toHaveBeenCalledWith("rename_place", { key: "rnw_prov_1", name: "Ferrovia" });
});

it("tells why nothing can be edited", () => {
  open({ problem: "The real Americas have nothing of their own to change.", marks: {}, names: {} });
  expect(document.body.textContent).toContain("real Americas");
  expect(button("Apply as a new version")).toBeUndefined();
});

it("keeps the brush while the bridge sends new states of the same world", () => {
  const clean = { problem: null, marks: {}, names: {}, pending: { marks: [], names: [] }, counts: { marks: 0, renames: 0, marks_changed: 0, renames_changed: 0 }, changed: false };
  open(clean);
  map.brush = "iron";
  flushSync();
  app.now = { ...app.now!, world: { ...app.now!.world!, edits: { ...clean, marks: { rnw_loc_00001: "iron" }, pending: { marks: ["rnw_loc_00001"], names: [] }, changed: true } } } as unknown as State;
  flushSync();
  expect(map.brush).toBe("iron");
  app.now = { ...app.now!, world: { ...app.now!.world!, id: "other" } } as unknown as State;
  flushSync();
  expect(map.brush).toBe("");
});

const changedEdits = {
  problem: null,
  marks: { rnw_loc_00001: "iron" },
  names: {},
  pending: { marks: ["rnw_loc_00001"], names: [] },
  counts: { marks: 1, renames: 0, marks_changed: 1, renames_changed: 0 },
  changed: true,
};

const radio = (label: string): HTMLInputElement =>
  Array.from(document.querySelectorAll("label"))
    .find((l) => l.textContent?.includes(label))!
    .querySelector<HTMLInputElement>("input[type=radio]")!;

it("offers writing into the world's files first and makes it again on request", () => {
  const call = open({ ...changedEdits, patch_problem: null });
  expect(radio("Write into this world").checked).toBe(true);
  expect(radio("Write into this world").disabled).toBe(false);
  expect(document.body.textContent).toContain("Rewrites only the marked locations.");
  expect(document.body.textContent).toContain("Runs the whole generator again.");
  button("Apply as a new version")!.click();
  expect(call).toHaveBeenLastCalledWith("apply_edits", { keep_both: false, rebuild: false });
  radio("Make the world again").click();
  flushSync();
  expect(radio("Make the world again").checked).toBe(true);
  button("Apply as a new version")!.click();
  expect(call).toHaveBeenLastCalledWith("apply_edits", { keep_both: false, rebuild: true });
});

it("says why the world cannot take its marks into its files and makes it again", () => {
  const call = open({ ...changedEdits, patch_problem: "A rename is written into the texts of every language." });
  expect(radio("Write into this world").disabled).toBe(true);
  expect(radio("Write into this world").checked).toBe(false);
  expect(radio("Make the world again").checked).toBe(true);
  expect(document.body.textContent).toContain("A rename is written into the texts of every language.");
  button("Apply as a new version")!.click();
  expect(call).toHaveBeenLastCalledWith("apply_edits", { keep_both: false, rebuild: true });
});

it("shows no choice while nothing has changed", () => {
  open({ ...changedEdits, marks: {}, pending: { marks: [], names: [] }, changed: false, patch_problem: null });
  expect(document.querySelector("input[type=radio]")).toBeNull();
});
