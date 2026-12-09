// The data the bridge sends (rnw/gui/view.py); the names are the bridge's.

export interface ControlInfo {
  toggle?: boolean;
  label?: string;
  help?: string;
  key: string;
  group: string;
  low: number;
  high: number;
  decimals: number;
  unit: string;
  steps: number;
  logarithmic: boolean;
  advanced: boolean;
  extra?: boolean;
  /** The family a resource slider belongs to (``Static.resource_families``), null for any other. */
  family?: string | null;
  default: number;
}

/** A raw material a location can be marked with, in the order the Resources tab lists them. */
export interface Material {
  key: string;
  family: string;
  label: string;
}

export interface Static {
  title: string;
  version: string;
  release_notes_url: string;
  language: string;
  languages: { key: string; name: string }[];
  grouping: string;
  strings: Record<string, string>;
  choices: string[];
  modes: string[];
  world_types: string[];
  groups: string[];
  /** The families the resources are shown in, in order; the precious ones last. */
  resource_families: string[];
  /** Every raw material a location can be marked with. */
  materials: Material[];
  /** The kinds of place a name list serves, and the longest name that can be written. */
  name_kinds: string[];
  custom_name_limit: number;
  controls: ControlInfo[];
  quick: { name: string; levels: string[]; geography: boolean; fantasy: boolean }[];
  budget: number;
  layers: string[];
  ramps: string[];
  bordered: string[];
  parts: string[];
  destinations: string[];
  name_limit: number;
}

export interface ValueState {
  help?: string;
  shown: number;
  position: number;
  default: number;
  default_position: number;
  changed: boolean;
}

export interface NewState {
  continents: Record<string, boolean>;
  scenario?: number;
  has_scenario?: boolean;
  scenarios?: { code: number; key: string; label: string; year: number }[];
  scenario_about?: string;
  scenario_warning?: string;
  sea_circumnavigation?: boolean | null;
  choices?: string[];
  regional_types: string[];
  regions: Record<string, { preset: string; morocco: string; mamluks: string; require_asia_connection: boolean; require_vanilla_asia_connection: boolean; iberia_connection: string; has_iberia_strait?: boolean; keep: string[]; realm_options: string[]; realm_names: Record<string, string>; controls: ControlInfo[]; values: Record<string, ValueState>; quick: Record<string, string | null>; changed: number; reveal: boolean; world_resources?: boolean; has_world_resources?: boolean }>;
  choice: string;
  preset: string;
  mode: string | null;
  seed: string;
  code: string;
  /** The algorithm epoch the world is made by, and the epochs to choose from (none unless the
   *  experimental features are on), newest first. */
  algorithm: number;
  algorithms: { epoch: number; label: string }[];
  notice: string;
  values: Record<string, ValueState>;
  quick: Record<string, string | null>;
  keeps_geography: boolean;
  customs: CustomsState;
  /** Exact values changed from the type's, of all continents switched on and of each. */
  changed: number;
  changed_by: Record<string, number>;
  estimate: number | null;
  estimate_text: string;
  over_budget: boolean;
  problem: string | null;
  hint: string;
  install: boolean;
  destination: string;
  target: string;
  land_mask: string;
  land_mask_text: string;
  /** The continents the world generates, whose land can be drawn (America, Africa, Oceania). */
  drawable: string[];
  /** The id of the image each drawn continent's land is made from, by the continent's key. */
  drawn: Record<string, string>;
  candidates_enabled: boolean;
  /** Why the continents cannot be sketched, or the land editor open (other work aside). */
  sketch_problem: string | null;
  editor_problem: string | null;
  template_enabled: boolean;
  /** The continents whose area the land editor draws on has been cut for the choices made now. */
  editor_ready: string[];
  /** The new world can be changed and queued now, also while a world is being made. */
  preparable: boolean;
  /** Why the world chosen now cannot be queued, or null. */
  queue_problem: string | null;
  /** The worlds in the queue; `error` says why a world could not be made, "" when it did not fail. */
  queue: { code: string; seed: string; type: string; running: boolean; error: string }[];
  queue_done: number;
  /** How many worlds of the queue could not be made; they stay listed with their errors. */
  queue_failed: number;
  /** A world was added during a run: the queue goes on by itself when it is done. */
  queue_follows: boolean;
  retry: boolean;
  retry_enabled: boolean;
}

/** The player's own names on the new-world page: why they cannot be used, the name lists by kind
 *  of place and the marks and renames the page carries from a world. */
export interface CustomsState {
  problem: string | null;
  lists: Record<string, string[]>;
  edits: { marks: number; renames: number };
  /** The page carries edits of another land than the one chosen now; they are left out. */
  edits_left_out: boolean;
}

/** The marks and renames being made on a world (``Controller.edit_draft``). */
export interface EditsState {
  /** Why none can be made now (another epoch, the real Americas, gone files), or null. */
  problem: string | null;
  marks: Record<string, string>;
  names: Record<string, string>;
  pending?: { marks: string[]; names: string[] };
  counts?: { marks: number; renames: number; marks_changed: number; renames_changed: number };
  changed?: boolean;
  /** The locations that hold a rich lode or fishery: they keep their resource and cannot be marked. */
  places?: string[];
  /** Why the marks cannot be written into the world's own files (it is made again then), or null. */
  patch_problem?: string | null;
}

export interface LibraryEntry {
  atlas_revision?: string;
  kind: "world" | "stray";
  id: string;
  title: string;
  preset?: string;
  type?: string;
  created?: number;
  placement: "in_game" | "kept" | "code_only";
  place?: string;
  part?: string;
  depth?: number;
  starred?: boolean;
  tag?: string;
  shown?: boolean;
  picture?: string;
  folder?: string;
}

export interface WorldTask {
  running: boolean;
  line: string;
  bar: boolean;
  fraction: number;
  failed?: boolean;
}

export interface Totals {
  countries: number;
  states: number;
  tribes: number;
  cultures: number;
  religions: number;
  locations: number;
  land: number;
}

export interface WorldState {
  id: string;
  name: string;
  default_name: string;
  tag: string;
  code: string;
  preset: string;
  type: string;
  scenario?: number;
  scenario_label?: string;
  seed: string;
  custom: string;
  created: number;
  build: string;
  generator: string;
  reproduce: string;
  place: string;
  placement: "in_game" | "kept" | "code_only";
  shown: boolean;
  revealed: boolean;
  atlas: boolean;
  atlas_revision?: string;
  summary: string;
  totals: Totals | null;
  notes: string;
  user_tag: string;
  starred: boolean;
  part: string;
  note: string;
  advice: string;
  playset: string[];
  parent: string;
  parent_name: string;
  picture: string;
  add_problem: string | null;
  remove_problem: string | null;
  can_change: boolean;
  /** Why no version of this world can be made (another algorithm epoch), or null. */
  version_problem: string | null;
  resources_problem: string | null;
  edits: EditsState;
  task: WorldTask | null;
  told: string;
  compare: boolean;
}

export interface StrayState {
  folder: string;
  path: string;
  about: string;
  remove_problem: string | null;
}

export interface GameState {
  found: boolean;
  directory: string;
  build: string;
  status: string;
  profile: string;
  problem: string;
}

export type Phase = "idle" | "running" | "cancelling" | "finished" | "failed" | "cancelled";

export interface State {
  phase: Phase;
  task: string | null;
  target: string;
  busy: boolean;
  runs: number;
  fraction: number;
  generating: boolean;
  running: string;
  making: string;
  stages: { label: string; state: "done" | "running" | "partial" | "waiting"; steps: string[]; done: number; total: number }[];
  eta: number | null;
  status: string;
  message: string;
  result: { world: string; seconds: number } | null;
  game: GameState;
  games: string[];
  profiles: string[];
  preferences: { show_new_world: boolean; language: string; window: string; experimental: boolean; update_notice: boolean; seen_version: string };
  update_notice: boolean;
  resources: string;
  selection: string;
  library: LibraryEntry[];
  batch: string;
  new: NewState;
  world: WorldState | null;
  stray: StrayState | null;
  /** The sketches; ``composed``: the whole map with several continents on it. */
  candidates: { seed: string; land: number; queued: boolean; composed: boolean }[];
  /** The sketches still being made, or null: how many there are in all, and of each one not
   * ready its share done and the number of the map it has so far (0: none, ``sketch_pictures``). */
  sketch: { total: number; composed: boolean; pending: { seed: string; share: number; picture: number }[] } | null;
}

export interface LayerBundle {
  colours: string;
  classes: string;
  values: string;
  legend: [string, string, number][];
  ramp: string[];
}

export interface CountryInfo {
  tag: string;
  name: string;
  kind: string;
  color: string;
  capital: number;
  culture: number;
  religion: number;
  locations: number;
}

/** One recorded event as a timeline row; `place` is a cell index, -1 when none is named. */
export interface HistoryEntry {
  year: number;
  kind: string;
  label: string;
  text: string;
  place: number;
}

/** A society's trait: a 0-1000 scale (`number`), or a named value (`number` is -1). */
/** One line of a country's opinion of another as the game lists it (`history_presenter.Opinion`). */
export interface HistoryOpinion {
  label: string;
  value: number;
  decay: number;
  place: number;
}

/** Another country and the viewed country's opinion of it: its lines and their sum. */
export interface HistoryPartner {
  name: string;
  place: number;
  tag: string;
  total: number;
  opinions: HistoryOpinion[];
}

/** A societal value as EU5 shows it: a position from -100 (left pole) to 100 (right pole). */
export interface HistoryValue {
  key: string;
  label: string;
  left: string;
  right: string;
  position: number;
  kind: string;
  cause: string;
  year: number;
  place: number;
}

/** A country's society, chronicle and relationships (`history_presenter.Dossier`). */
export interface HistoryDossier {
  government: string;
  rank: string;
  origin: HistoryEntry;
  values: HistoryValue[];
  chronicle: HistoryEntry[];
  partners: HistoryPartner[];
  more: number;
  /** The title of the game's Our History and its story in paragraphs (`history_story`). */
  story_title?: string;
  story?: string[];
  year?: number;
}

/** A region's ownership changes, shared inheritances and aims (`history_presenter.RegionHistory`). */
export interface HistoryRegion {
  changes: {year: number; count: number; place: number}[];
  heritage: {labels: string[]; members: {name: string; place: number}[]}[];
  ambitions: {kind: string; label: string; name: string; place: number; realized: boolean}[];
  year?: number;
}

export interface AtlasBundle {
  /** The lands the world keeps from the game under the box, as runs like ``labels`` (1 kept);
   *  null when the world has no picture to read them from. */
  kept?: string | null;
  /** Each location's continent (an index into ``continents``), -1 for none. */
  continent?: number[];
  continents?: string[];
  history?: {countries: Record<string, HistoryDossier>; regions: Record<string, HistoryRegion>} | null;
  id: string;
  name: string;
  size: [number, number];
  scale: number;
  cells: number;
  labels: string;
  kinds: string[];
  keys: string[];
  names: string[];
  kind: number[];
  area: string[];
  region: string[];
  /** The places the player can rename: each location's province name and the keys of its
   *  province, area and region ("" where the world does not name it); null in a world made before
   *  they were recorded. */
  rename?: { province: string[]; province_key: string[]; area_key: string[]; region_key: string[] } | null;
  /** Each location's region by the base game's name, whose rules apply there, when the world
   *  names it otherwise; empty strings in a world made before region keys were recorded. */
  rule?: string[];
  owner: number[];
  culture: number[];
  religion: number[];
  material: number[];
  climate: number[];
  vegetation: number[];
  topography: number[];
  settlement: number[];
  population: number[];
  development: number[] | null;
  centre: number[];
  vocabulary: Record<string, string[]>;
  raw: Record<string, string[]>;
  precious: string[];
  countries: CountryInfo[];
  totals: Totals;
  layers: Record<string, LayerBundle>;
}

/** What the generator gives the land editor when it opens (``land_editor``): the sheet, the picture
 * chosen now and the ready lands. Pictures are PNG data URLs. */
export interface EditorInfo {
  /** The continent whose land this sheet draws. */
  continent: string;
  width: number;
  height: number;
  /** Pixels of the map to a pixel of the sheet. */
  step: number;
  /** The area as greys: each of ``classes`` is one of them. */
  backdrop: string;
  /** White where land is dropped for the coast margin, inside the area. */
  margin: string;
  classes: { outside: number; area: number; islands: number; americas: number };
  /** The generator's colour of each kind, for the pictures that go to it. */
  palette: number[][];
  /** The picture chosen now laid on the sheet, "" when none; ``fit`` says how. */
  image: string;
  fit: "" | "exact" | "stretched" | "centered";
  presets: string[];
  /** Ids of the known lands (famous fantasy and science-fiction outlines). */
  lands: string[];
  /** Whether this build can invent fantasy lands (it carries ``rnw.fantasy_land``'s model). */
  fantasy: boolean;
  /** Indices of the sketched continents that fit the sheet. */
  sketches: number[];
  /** The sketch chosen for the world's several continents has this one's land to start from. */
  composed: boolean;
  /** The whole map with the sheet's frame (left, top, width, height as fractions of the map;
   *  it may cross the right edge); ``sketch`` when the picture is the chosen sketch. */
  world: { picture: string; frame: [number, number, number, number]; sketch: boolean; others: boolean } | null;
}
