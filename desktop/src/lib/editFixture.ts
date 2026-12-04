// A tiny atlas for tests of editing: four locations in a row. Not a test file itself.

import type { AtlasBundle } from "./types";

export function editBundle(): AtlasBundle {
  const runs = new Uint32Array([1, 2, 2, 2, 3, 2, 4, 2]);
  const raw = new Uint8Array(runs.buffer);
  let text = "";
  for (const byte of raw) text += String.fromCharCode(byte);
  return {
    id: "w", name: "W", size: [1, 8], scale: 1, cells: 4, labels: btoa(text),
    kinds: ["land", "wasteland", "sea", "lake"],
    keys: ["rnw_loc_00001", "rnw_loc_00002", "rnw_loc_00003", "rnw_loc_00004"],
    names: ["Alta", "Beru", "Mare", "Waste"],
    kind: [0, 0, 2, 1],
    area: ["Area One", "Area One", "", "Area One"],
    region: ["Region", "Region", "", "Region"],
    rename: {
      province: ["Prov A", "Prov A", "", "Prov A"],
      province_key: ["rnw_prov_1", "rnw_prov_1", "", "rnw_prov_1"],
      area_key: ["area_one", "area_one", "", "area_one"],
      region_key: ["region_key", "region_key", "", "region_key"],
    },
    owner: [-1, -1, -1, -1], culture: [0, 0, -1, -1], religion: [0, 0, -1, -1], material: [0, 1, -1, -1],
    climate: [0, 0, 0, 0], vegetation: [0, 0, 0, 0], topography: [0, 0, 0, 0], settlement: [0, 0, 0, 0],
    population: [0, 0, 0, 0], development: null, centre: [1, 0, 3, 0, 5, 0, 7, 0],
    vocabulary: { material: ["Wheat", "Iron"], culture: ["c"], religion: ["r"], climate: ["x"], vegetation: ["x"], topography: ["x"], settlement: ["x"] },
    raw: { material: ["wheat", "iron"] }, precious: [], countries: [], totals: {} as AtlasBundle["totals"], layers: {},
  } as unknown as AtlasBundle;
}
