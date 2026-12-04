// @vitest-environment happy-dom
import { afterEach, expect, it, vi } from "vitest";
import { flushSync, mount, unmount } from "svelte";
import NewWorldPanel from "../components/NewWorldPanel.svelte";
import { app } from "./app.svelte";
import type { NewState, State, Static } from "./types";

let panel: ReturnType<typeof mount> | undefined;

afterEach(async () => {
  if (panel) await unmount(panel);
  panel = undefined;
  app.now = null;
  app.info = null;
  vi.restoreAllMocks();
});

it("offers a separate settings draw only for Total Chaos and respects preparation locks", () => {
  const call = vi.spyOn(app, "call").mockResolvedValue(undefined);
  app.newTab = "world";
  app.info = { strings: { randomize_settings: "Randomize settings again" } } as unknown as Static;
  // America's own choices (the Total Chaos draw among them) show while America is on.
  const settings = {
    mode: "chaos", choice: "chaos", preset: "islands", queue: [], values: {}, quick: {}, algorithm: 63, algorithms: [],
    continents: { america: true, africa: false, oceania: false }, regions: {}, changed_by: {},
  } as unknown as NewState;
  app.now = { busy: false, preferences: { show_new_world: false }, new: settings } as State;
  panel = mount(NewWorldPanel, { target: document.body });
  flushSync();
  const findButton = () => Array.from(document.querySelectorAll("button")).find(
    (button) => button.textContent === "Randomize settings again",
  );
  const button = findButton();
  expect(button).toBeDefined();
  button!.click();
  expect(call).toHaveBeenCalledWith("randomize_settings");
  app.now = { ...app.now!, busy: true, task: "template", new: { ...settings, preparable: false } };
  flushSync();
  expect(findButton()?.disabled).toBe(true);
  app.now = { ...app.now!, task: "generate", new: { ...settings, preparable: true } };
  flushSync();
  expect(findButton()?.disabled).toBe(false);
  app.now = { ...app.now!, new: { ...settings, mode: null, choice: "islands" } };
  flushSync();
  expect(findButton()).toBeUndefined();
});

it("shows the world resource pool checkbox on the World tab and collapsible non-native sliders in Advanced", () => {
  const call = vi.spyOn(app, "call").mockResolvedValue(undefined);
  app.newTab = "world";
  app.info = {
    groups: ["resources"],
    resource_families: ["food"],
    controls: [
      { key: "new_world.world_resources", group: "resources", low: 0, high: 1, decimals: 0, unit: "", steps: 1000, logarithmic: false, advanced: false, toggle: true, default: 0 },
      { key: "resources.maize", group: "resources", low: 0, high: 3, decimals: 2, unit: "×", steps: 1000, logarithmic: false, advanced: true, extra: false, family: "food", default: 1 },
      { key: "resources.wheat", group: "resources", low: 0, high: 3, decimals: 2, unit: "×", steps: 1000, logarithmic: false, advanced: true, extra: true, family: "food", default: 0 },
    ],
    strings: {
      "control.new_world.world_resources": "All world resources",
      "control.new_world.world_resources.about": "Individual resources in Advanced",
      "control.new_world.world_resources.info": "Info",
      "control.resources.maize": "Maize",
      "control.resources.maize.about": "Weight",
      "control.resources.wheat": "Wheat",
      "control.resources.wheat.about": "Weight",
      "family.food": "Food and animals",
      "resources.find": "Find a resource",
      "resources.reset_family": "Reset this group",
      "group.resources": "Resources",
      "group.resources.about": "About",
      "resources.missing": "Non-native resources",
      "resources.missing.about": "Missing about",
      "continent.america": "America",
      "continent.oceania": "Oceania",
      "type.continents": "Continents",
      "type.continents.about": "About",
      "type.archipelago": "Archipelago",
      "type.archipelago.about": "About",
    },
  } as unknown as Static;
  const values = {
    "new_world.world_resources": { shown: 0, position: 0, default: 0, default_position: 0, changed: false },
    "resources.maize": { shown: 1, position: 333, default: 1, default_position: 333, changed: false },
    "resources.wheat": { shown: 1, position: 333, default: 0, default_position: 0, changed: true },
  };
  app.now = {
    busy: false,
    preferences: { show_new_world: false },
    new: {
      mode: null, choice: "continents", preset: "continents", queue: [], quick: {}, algorithm: 65, algorithms: [],
      continents: { america: true, oceania: true },
      regions: {
        oceania: {
          preset: "archipelago", morocco: "", mamluks: "", require_asia_connection: false, require_vanilla_asia_connection: false,
          iberia_connection: "off", keep: [], realm_options: [], realm_names: {},
          controls: [
            { key: "resources.alum", label: "Alum", help: "Weight", group: "resources", low: 0, high: 3, decimals: 2, unit: "×", steps: 1000, logarithmic: false, advanced: true, extra: true, family: "food", default: 0 },
          ],
          values: {
            "resources.alum": { shown: 0, position: 0, default: 0, default_position: 0, changed: false },
          },
          quick: {}, changed: 0, reveal: false, world_resources: false, has_world_resources: true,
        },
      },
      changed_by: { america: 1, oceania: 0 },
      values,
    },
  } as unknown as State;
  panel = mount(NewWorldPanel, { target: document.body });
  flushSync();
  const checkboxes = Array.from(document.querySelectorAll<HTMLInputElement>("input[type='checkbox']"));
  const worldPoolChecks = checkboxes.filter((input) => input.closest("label")?.textContent?.includes("All world resources"));
  expect(worldPoolChecks).toHaveLength(2);
  worldPoolChecks[0].click();
  expect(call).toHaveBeenCalledWith("set_value", { key: "new_world.world_resources", value: 1 });
  worldPoolChecks[1].click();
  expect(call).toHaveBeenCalledWith("set_region_value", { region: "oceania", key: "new_world.world_resources", value: 1 });

  app.newTab = "advanced";
  flushSync();
  const toggle = Array.from(document.querySelectorAll("button.more")).find((b) => b.textContent?.includes("Non-native resources"));
  expect(toggle).toBeDefined();
  expect(toggle?.textContent).toContain("1");
  expect(document.body.textContent).not.toContain("Wheat");
  (toggle as HTMLButtonElement).click();
  flushSync();
  expect(document.body.textContent).toContain("Wheat");
  // The family names its sliders and counts the one that differs from the world type.
  expect(document.body.textContent).toContain("Food and animals");
  const filter = document.querySelector<HTMLInputElement>("input[type='search']");
  expect(filter).not.toBeNull();
  filter!.value = "mai";
  filter!.dispatchEvent(new Event("input", { bubbles: true }));
  flushSync();
  expect(document.body.textContent).toContain("Maize");
  expect(document.body.textContent).not.toContain("Wheat");
});
