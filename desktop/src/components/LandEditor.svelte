<script lang="ts">
  // The land editor: draw the land of a new world on the area the generator can fill, from a
  // ready land or from nothing, with ground kinds (mountains, highlands, lowlands, lakes), and
  // see what the generator will make of it before it begins. The drawing is layers of kinds on a
  // sheet (`lib/layers`): every picture brought in, ready land or new layer is a layer of its own
  // that can be moved and resized; the generator gets the visible layers together and makes the
  // ready lands, adds terrain, checks and takes the picture (`rnw.gui.studio`).
  import { onDestroy, onMount, tick } from "svelte";
  import { app, t } from "../lib/app.svelte";
  import {
    BACK,
    DEFAULT_RULE,
    HIGHLANDS,
    LAKE,
    LAND,
    LOWLANDS,
    MAX_SIZE,
    MIN_SIZE,
    MOUNTAINS,
    SEA,
    SHOWN,
    backdropRgba,
    fitCamera,
    refused,
    sayReport,
    toSheet,
    zoomAt,
    type Camera,
    type Report,
    type Tool,
  } from "../lib/landEditor";
  import {
    clearSea,
    docOfDraft,
    draftOf,
    greysOfUrl,
    kindsOfUrl,
    layerOfUrl,
    thumbnail,
    urlOfKinds,
  } from "../lib/landPictures";
  import {
    Doc,
    EMPTY,
    MAX_LAYERS,
    dragRect,
    fitRect,
    frameOf,
    hashKinds,
    originalFrame,
    type Grip,
    type Rect,
  } from "../lib/layers";
  import { openFile, saveFile } from "../lib/native";
  import type { EditorInfo } from "../lib/types";
  import Icon from "./Icon.svelte";
  import LayerThumb from "./LayerThumb.svelte";
  import Check from "./ui/Check.svelte";

  const IMAGES = [{ name: "PNG, JPEG, BMP, TIFF", extensions: ["png", "jpg", "jpeg", "bmp", "tif", "tiff"] }];
  // A draft is kept for each continent, so that going from one to another loses nothing.
  const DRAFT = "rnw.landeditor.draft";
  const KIND_NAMES = ["sea", "land", "mountains", "highlands", "lowlands", "lake", "wasteland"] as const;
  const TOOL_ICONS: Record<Tool, string> = {
    brush: "brush",
    eraser: "eraser",
    fill: "bucket",
    line: "line",
    rectangle: "rectangle",
    ellipse: "ellipse",
    move: "move",
    pan: "hand",
  };
  const TOOL_KEYS: Record<string, Tool> = { b: "brush", e: "eraser", g: "fill", l: "line", r: "rectangle", o: "ellipse", v: "move", h: "pan" };
  const TOOL_HOTKEY: Record<Tool, string> = { brush: "B", eraser: "E", fill: "G", line: "L", rectangle: "R", ellipse: "O", move: "V", pan: "H" };
  const TOOL_LIST: Tool[] = ["brush", "eraser", "fill", "line", "rectangle", "ellipse", "move", "pan"];
  const GRIPS: Grip[] = ["nw", "n", "ne", "e", "se", "s", "sw", "w"];
  const GRIP_CURSOR: Record<Grip, string> = {
    move: "move",
    n: "ns-resize",
    s: "ns-resize",
    e: "ew-resize",
    w: "ew-resize",
    nw: "nwse-resize",
    se: "nwse-resize",
    ne: "nesw-resize",
    sw: "nesw-resize",
  };
  // How near a handle the pointer must be to hold it, in screen pixels.
  const GRIP_REACH = 8;
  const THUMB_EVERY = 4;

  type Stage = "preparing" | "loading" | "ready" | "failed";
  interface Start {
    id: string;
    label: string;
    kinds: Uint8Array | null;
    thumb: string;
  }

  const s = $derived(app.now);
  const drawable = $derived(s?.new.drawable ?? []);
  // The continent whose land is drawn now (America when it is the world's only one).
  let continent = $state(app.editorContinent);
  let stage = $state<Stage>("preparing");
  let failure = $state("");
  let armed = $state(false);
  let startedRuns = 0;
  let info = $state<EditorInfo | null>(null);
  // The drawing: layers of kinds. It is held raw (its buffers are large); `version` says when it changed.
  let doc = $state.raw<Doc | null>(null);
  let version = $state(0);
  let greys: Uint8Array | null = null;
  let margin: Uint8Array | null = null;
  let inside: Uint8Array | null = null;
  // The smallest box that holds the area the land may lie in.
  let areaBox: { x0: number; y0: number; x1: number; y1: number } | null = null;
  // The picture made of each layer for the draft, until the layer changes.
  const kept = new Map<number, { rev: number; image: string }>();

  // What is drawn with, and how.
  let tool = $state<Tool>("brush");
  let kind = $state<number>(LAND);
  let size = $state(7);
  let terrainOnGround = $state(true);
  let filled = $state(true);
  const painting = $derived(tool === "eraser" ? EMPTY : kind);
  const rule = $derived({ ...DEFAULT_RULE, terrainOnGround, filled });

  // What is shown.
  let showDrawing = $state(true);
  let showAmericas = $state(true);
  let showIslands = $state(true);
  let showMargin = $state(true);
  let camera = $state<Camera>({ x: 0, y: 0, scale: 1 });
  let hover = $state<[number, number] | null>(null);
  let spaceDown = $state(false);

  // The elements the sheet is drawn on.
  let stageElement = $state<HTMLDivElement | null>(null);
  let backCanvas = $state<HTMLCanvasElement | null>(null);
  let drawCanvas = $state<HTMLCanvasElement | null>(null);
  let markCanvas = $state<HTMLCanvasElement | null>(null);
  let backContext: CanvasRenderingContext2D | null = null;
  let drawContext: CanvasRenderingContext2D | null = null;
  let drawImage: ImageData | null = null;
  let frame = 0;

  // The strokes in the making.
  let anchor: [number, number] | null = null;
  let last: [number, number] | null = null;
  let pan = $state<{ x: number; y: number; camera: Camera } | null>(null);
  // A layer being moved or resized: what is held, where the pointer was and the layer's rectangle then.
  let placing = $state<{ grip: Grip; from: [number, number]; frame: Rect } | null>(null);
  let gripOver = $state<Grip | null>(null);
  // The layers panel: the name being written, and a layer being dragged to another place.
  let renaming = $state<number | null>(null);
  let lifting = $state<{ id: number; over: number } | null>(null);
  let keepRatio = $state(true);

  // The ready lands, the terrain to add and what the generator says.
  let starts = $state.raw<Start[]>([]);
  let seed = $state(freshSeed());
  let startRun = 0;
  let knownRun = 0;
  let knownStarts = $state.raw<Start[]>([]);
  let sketchStarts = $state.raw<Start[]>([]);
  let sketchRun = 0;
  let sketched = "";
  let adding = $state({ mountains: true, highlands: true, lowlands: false, lakes: true });
  let decorations = 0;
  let report = $state<Report | null>(null);
  let checking = $state(false);
  let checkRun = 0;
  let checkTimer: ReturnType<typeof setTimeout> | undefined;
  let draftTimer: ReturnType<typeof setTimeout> | undefined;
  let working = $state(false);

  const canUndo = $derived.by(() => {
    void version;
    return doc?.canUndo ?? false;
  });
  const canRedo = $derived.by(() => {
    void version;
    return doc?.canRedo ?? false;
  });
  const empty = $derived.by(() => {
    void version;
    return !!doc && doc.blankSheet;
  });
  const lines = $derived(report ? sayReport(report) : []);
  const usable = $derived(!working && !checking && !refused(report));
  const under = $derived.by(() => {
    void version;
    return hover && doc ? doc.get(hover[0], hover[1]) : null;
  });
  // The layers, the highest first, as the panel lists them.
  const rows = $derived.by(() => {
    void version;
    return doc ? [...doc.layers].reverse().map((layer) => ({
      layer,
      id: layer.id,
      name: layer.name,
      visible: layer.visible,
      on: layer.id === doc!.activeId,
      stamp: `${layer.rev}:${layer.left},${layer.top},${layer.width},${layer.height}`,
    })) : [];
  });
  const activeRow = $derived(rows.findIndex((row) => row.on));
  // What is on the layer drawn on, as a rectangle of the sheet (null while it holds nothing), and
  // the same at the picture's own size.
  const contentFrame = $derived.by(() => {
    void version;
    return doc ? frameOf(doc.active) : null;
  });
  const original = $derived.by(() => {
    void version;
    return doc ? originalFrame(doc.active) : null;
  });
  // Where that lies in the stage, in screen pixels.
  const frameBox = $derived.by(() => {
    if (!contentFrame) return null;
    return {
      x: camera.x + contentFrame.left * camera.scale,
      y: camera.y + contentFrame.top * camera.scale,
      w: contentFrame.width * camera.scale,
      h: contentFrame.height * camera.scale,
    };
  });

  function freshSeed(): number {
    return Math.floor(Math.random() * 0x7fffffff);
  }

  // -- opening ---------------------------------------------------------------------------------

  onMount(() => {
    const open = app.now?.new.drawable ?? [];
    if (open.length && !open.includes(continent)) continent = open[0]!;
    begin();
  });

  /** Cut the area of the continent drawn now (a second from the land cache, else several). */
  function begin(): void {
    startedRuns = app.now?.runs ?? 0;
    armed = false;
    void app.act("prepare_land_area", { continent }).then((ok) => {
      if (ok) armed = true;
      else close();
    });
  }

  onDestroy(() => {
    cancelAnimationFrame(frame);
    clearTimeout(checkTimer);
    clearTimeout(draftTimer);
    startRun++;
    sketchRun++;
    checkRun++;
  });

  // The area is cut (a few seconds the first time, then from the land cache): open the sheet.
  $effect(() => {
    if (!armed || stage !== "preparing" || !s) return;
    if (s.new.editor_ready.includes(continent) && !s.busy) void open();
    else if (!s.busy && s.phase === "failed" && s.task === "template" && s.runs > startedRuns) {
      failure = s.message;
      stage = "failed";
    }
  });

  async function open(): Promise<void> {
    stage = "loading";
    const found = await app.call<EditorInfo>("land_editor", { continent });
    if (!found) {
      close();
      return;
    }
    try {
      const [backdrop, coast] = await Promise.all([greysOfUrl(found.backdrop), greysOfUrl(found.margin)]);
      greys = backdrop;
      margin = coast;
      inside = backdrop.map((grey) => (grey === found.classes.outside ? 0 : 1));
      areaBox = boxOfArea(inside, found.width, found.height);
      doc = await startDrawing(found);
      kept.clear();
      info = found;
    } catch (error) {
      failure = String(error);
      stage = "failed";
      return;
    }
    stage = "ready";
    await tick();
    setup();
    scheduleCheck();
    void loadStarts();
    void loadKnown();
  }

  /** The box of pixels the area takes (or the whole sheet when it has none). */
  function boxOfArea(area: Uint8Array, width: number, height: number): { x0: number; y0: number; x1: number; y1: number } {
    let x0 = width;
    let y0 = height;
    let x1 = -1;
    let y1 = -1;
    for (let y = 0; y < height; y++) {
      for (let x = 0; x < width; x++) {
        if (!area[y * width + x]) continue;
        if (x < x0) x0 = x;
        if (x > x1) x1 = x;
        if (y < y0) y0 = y;
        if (y > y1) y1 = y;
      }
    }
    return x1 < 0 ? { x0: 0, y0: 0, x1: width - 1, y1: height - 1 } : { x0, y0, x1, y1 };
  }

  function layerName(number: number): string {
    return t("editor.layers.name", { number });
  }

  /** The drawing to start from: the layers kept from the last sitting when they show the picture the
   * world has (or the world has none), else that picture as a layer, else nothing. */
  async function startDrawing(found: EditorInfo): Promise<Doc> {
    const flat = found.image ? await kindsOfUrl(found.image, found.palette) : null;
    const draft = await savedDraft(found);
    if (draft && (!flat || draft.hash === hashKinds(flat))) return draft.doc;
    if (!flat) return new Doc(found.width, found.height, layerName(1));
    return Doc.of(found.width, found.height, [
      { name: layerName(1), pixels: clearSea(flat), bw: found.width, bh: found.height, left: 0, top: 0, width: found.width, height: found.height },
    ]);
  }

  function draftKey(): string {
    return continent === "america" ? DRAFT : `${DRAFT}.${continent}`;
  }

  /** Go to another continent's sheet: this one's draft is kept, its pictures are let go. */
  function choose(key: string): void {
    if (key === continent || stage === "preparing" || stage === "loading") return;
    keepDraft();
    clearTimeout(checkTimer);
    clearTimeout(draftTimer);
    cancelAnimationFrame(frame);
    frame = 0;
    startRun++;
    knownRun++;
    sketchRun++;
    checkRun++;
    doc = null;
    info = null;
    report = null;
    checking = false;
    starts = [];
    knownStarts = [];
    sketchStarts = [];
    sketched = "";
    version = 0;
    app.editorContinent = key;
    continent = key;
    stage = "preparing";
    begin();
  }

  async function savedDraft(found: EditorInfo): Promise<{ doc: Doc; hash: number } | null> {
    try {
      const raw = JSON.parse(localStorage.getItem(draftKey()) ?? "null") as unknown;
      return await docOfDraft(raw, found.width, found.height, found.palette, layerName(1));
    } catch {
      // A draft is a convenience.
    }
    return null;
  }

  /** Keep the layers where the next sitting finds them (a draft is a convenience: when the
   * browser's store is full the flat picture is kept, and when that does not fit nothing is). */
  function keepDraft(): void {
    clearTimeout(draftTimer);
    if (!doc || !info || version === 0) return;
    try {
      localStorage.setItem(draftKey(), JSON.stringify(draftOf(doc, info.palette, kept)));
    } catch {
      try {
        const image = urlOfKinds(doc.kinds, doc.width, doc.height, info.palette);
        localStorage.setItem(draftKey(), JSON.stringify({ width: doc.width, height: doc.height, image }));
      } catch {
        // Not even that fits.
      }
    }
  }

  function saveDraft(): void {
    clearTimeout(draftTimer);
    draftTimer = setTimeout(keepDraft, 1200);
  }

  /** The canvases are there: give them the area, the drawing and a camera that shows it all. */
  function setup(): void {
    if (!doc || !info || !backCanvas || !drawCanvas || !markCanvas) return;
    for (const canvas of [backCanvas, drawCanvas, markCanvas]) {
      canvas.width = doc.width;
      canvas.height = doc.height;
    }
    backContext = backCanvas.getContext("2d");
    drawContext = drawCanvas.getContext("2d");
    drawImage = new ImageData(doc.width, doc.height);
    paintBack();
    paintAll();
    fit();
  }

  // -- drawing the sheet -------------------------------------------------------------------------

  function paintBack(): void {
    if (!greys || !margin || !info || !doc || !backContext) return;
    const rgba = backdropRgba(greys, margin, info.classes, { showAmericas, showIslands, showMargin }, doc.width);
    backContext.putImageData(new ImageData(rgba, doc.width, doc.height), 0, 0);
  }

  function paintBox(x0: number, y0: number, x1: number, y1: number): void {
    if (!doc || !drawContext || !drawImage) return;
    const data = drawImage.data;
    const width = doc.width;
    for (let y = y0; y <= y1; y++) {
      for (let x = x0; x <= x1; x++) {
        const shown = SHOWN[doc.kinds[y * width + x]!]!;
        const at = (y * width + x) * 4;
        data[at] = shown[0];
        data[at + 1] = shown[1];
        data[at + 2] = shown[2];
        data[at + 3] = shown[3];
      }
    }
    drawContext.putImageData(drawImage, 0, 0, x0, y0, x1 - x0 + 1, y1 - y0 + 1);
  }

  function paintAll(): void {
    if (!doc) return;
    doc.takeDirty();
    paintBox(0, 0, doc.width - 1, doc.height - 1);
  }

  function schedule(): void {
    if (frame) return;
    frame = requestAnimationFrame(() => {
      frame = 0;
      const box = doc?.takeDirty();
      if (box) paintBox(box.x0, box.y0, box.x1, box.y1);
    });
  }

  $effect(() => {
    void [showAmericas, showIslands, showMargin];
    if (stage === "ready") paintBack();
  });

  // The generator's marks on the sheet: where a lake opens to the sea.
  $effect(() => {
    const places = report?.open_lakes ?? [];
    if (!markCanvas || !doc) return;
    const context = markCanvas.getContext("2d");
    if (!context) return;
    context.clearRect(0, 0, markCanvas.width, markCanvas.height);
    context.strokeStyle = `rgb(${BACK.hatch.join(",")})`;
    context.lineWidth = 3;
    for (const [x, y] of places) {
      context.beginPath();
      context.arc(x + 0.5, y + 0.5, 12, 0, Math.PI * 2);
      context.stroke();
    }
  });

  // -- the camera ----------------------------------------------------------------------------------

  function box(): { width: number; height: number } {
    return { width: stageElement?.clientWidth ?? 0, height: stageElement?.clientHeight ?? 0 };
  }

  function fit(): void {
    if (doc) camera = fitCamera(box(), doc.width, doc.height);
  }

  function zoom(factor: number): void {
    const { width, height } = box();
    camera = zoomAt(camera, factor, width / 2, height / 2);
  }

  function actual(): void {
    zoom(1 / camera.scale);
  }

  function wheel(event: WheelEvent): void {
    event.preventDefault();
    const rect = stageElement!.getBoundingClientRect();
    const delta = event.deltaMode === 1 ? event.deltaY * 16 : event.deltaY;
    camera = zoomAt(camera, Math.exp(-delta * 0.0018), event.clientX - rect.left, event.clientY - rect.top);
  }

  function at(event: PointerEvent): [number, number] {
    const rect = stageElement!.getBoundingClientRect();
    const [x, y] = toSheet(camera, event.clientX - rect.left, event.clientY - rect.top);
    return [Math.floor(x), Math.floor(y)];
  }

  // -- the pointer -----------------------------------------------------------------------------------

  /** Put the cursor in a field that has just appeared, with its text chosen. */
  function focusSelect(node: HTMLInputElement): void {
    node.focus();
    node.select();
  }

  function changed(): void {
    version++;
    schedule();
    scheduleCheck();
    saveDraft();
  }

  function shape(from: [number, number], to: [number, number]): void {
    if (!doc) return;
    if (tool === "line") doc.stroke(from[0], from[1], to[0], to[1], size, painting, rule);
    else if (tool === "rectangle") doc.rectangle(from[0], from[1], to[0], to[1], size, painting, rule);
    else if (tool === "ellipse") doc.ellipse(from[0], from[1], to[0], to[1], size, painting, rule);
  }

  /** The point of the stage under the pointer, in screen pixels. */
  function inStage(event: PointerEvent): [number, number] {
    const rect = stageElement!.getBoundingClientRect();
    return [event.clientX - rect.left, event.clientY - rect.top];
  }

  /** Where a handle of the layer drawn on lies in the stage, in screen pixels. */
  function gripPoint(frame: { x: number; y: number; w: number; h: number }, grip: Grip): [number, number] {
    const x = grip.includes("w") ? frame.x : grip.includes("e") ? frame.x + frame.w : frame.x + frame.w / 2;
    const y = grip.includes("n") ? frame.y : grip.includes("s") ? frame.y + frame.h : frame.y + frame.h / 2;
    return [x, y];
  }

  /** What of the layer drawn on lies under a point of the stage: one of its handles, the layer
   * itself (inside its rectangle), or nothing. */
  function gripAt(px: number, py: number): Grip | null {
    const frame = frameBox;
    if (!frame) return null;
    // The corners first: on a small layer they lie close to the edges' handles.
    for (const grip of ["nw", "ne", "se", "sw", "n", "e", "s", "w"] as const) {
      const [x, y] = gripPoint(frame, grip);
      if (Math.abs(px - x) <= GRIP_REACH && Math.abs(py - y) <= GRIP_REACH) return grip;
    }
    return px >= frame.x && px <= frame.x + frame.w && py >= frame.y && py <= frame.y + frame.h ? "move" : null;
  }

  /** Take hold of what is on a layer with the move tool: a handle or the inside of the frame of the
   * one drawn on, else the layer that shows under the pointer (which then becomes the one drawn on). */
  function startPlacing(event: PointerEvent): void {
    if (!doc) return;
    const [px, py] = inStage(event);
    const [fx, fy] = toSheet(camera, px, py);
    let grip = gripAt(px, py);
    if (grip === null || (grip === "move" && (event.ctrlKey || event.metaKey))) {
      const hit = doc.layerAt(Math.floor(fx), Math.floor(fy));
      if (!hit) return;
      if (hit.id !== doc.activeId) {
        doc.select(hit.id);
        version++;
      }
      grip = "move";
    }
    if (!doc.beginPlace(doc.activeId)) return;
    const held = frameOf(doc.active);
    if (held) placing = { grip, from: [fx, fy], frame: held };
    else doc.cancelPlace();
  }

  function keepPlacing(event: PointerEvent): void {
    if (!doc || !placing) return;
    const [px, py] = inStage(event);
    const [fx, fy] = toSheet(camera, px, py);
    doc.place(dragRect(placing.frame, placing.grip, fx - placing.from[0], fy - placing.from[1], event.shiftKey));
    version++;
    schedule();
  }

  function endPlacing(): void {
    if (!doc || !placing) return;
    placing = null;
    if (doc.endPlace()) changed();
    else version++;
  }

  function down(event: PointerEvent): void {
    if (!doc || !stageElement) return;
    stageElement.setPointerCapture(event.pointerId);
    const point = at(event);
    if (event.button === 1 || (event.button === 0 && (tool === "pan" || spaceDown))) {
      pan = { x: event.clientX, y: event.clientY, camera };
      return;
    }
    if (event.button === 2) {
      // The right button takes the kind under the pointer, as a pipette.
      const picked = doc.get(point[0], point[1]);
      kind = picked;
      if (tool === "eraser" || tool === "pan" || tool === "move") tool = "brush";
      return;
    }
    if (event.button !== 0) return;
    if (tool === "move") {
      startPlacing(event);
      return;
    }
    if (!doc.begin()) {
      app.toast("info", t("editor.layers.hidden"), 4);
      return;
    }
    if (tool === "brush" || tool === "eraser") {
      doc.stamp(point[0], point[1], size, painting, rule);
      last = point;
    } else if (tool === "fill") {
      doc.fill(point[0], point[1], painting, rule);
      finish();
    } else {
      anchor = point;
      shape(point, point);
    }
    schedule();
  }

  function move(event: PointerEvent): void {
    if (!doc) return;
    const point = at(event);
    hover = point;
    if (pan) {
      camera = { ...pan.camera, x: pan.camera.x + event.clientX - pan.x, y: pan.camera.y + event.clientY - pan.y };
      return;
    }
    if (placing) {
      keepPlacing(event);
      return;
    }
    if (tool === "move") {
      const [px, py] = inStage(event);
      gripOver = gripAt(px, py);
    }
    if (!doc.drawing) return;
    if (last && (tool === "brush" || tool === "eraser")) {
      doc.stroke(last[0], last[1], point[0], point[1], size, painting, rule);
      last = point;
    } else if (anchor) {
      doc.restore();
      shape(anchor, point);
    }
    schedule();
  }

  function up(): void {
    pan = null;
    if (placing) endPlacing();
    else if (doc?.drawing) finish();
  }

  function finish(): void {
    if (!doc) return;
    anchor = null;
    last = null;
    if (doc.commit()) changed();
    else schedule();
  }

  function leave(): void {
    hover = null;
  }

  // -- the keys --------------------------------------------------------------------------------------

  function editing(target: EventTarget | null): boolean {
    const element = target as HTMLElement | null;
    return !!element && (element.tagName === "INPUT" || element.tagName === "TEXTAREA" || element.tagName === "SELECT");
  }

  function undo(): void {
    if (doc && !doc.drawing && !placing && doc.undo()) changed();
  }

  function redo(): void {
    if (doc && !doc.drawing && !placing && doc.redo()) changed();
  }

  /** Move the layer drawn on by a few pixels (the arrow keys of the move tool). */
  function nudge(dx: number, dy: number): void {
    if (!doc || doc.drawing || placing) return;
    const held = frameOf(doc.active);
    if (held && doc.setRect(doc.activeId, { ...held, left: held.left + dx, top: held.top + dy })) changed();
  }

  function key(event: KeyboardEvent): void {
    if (app.modal || stage !== "ready") {
      if (event.key === "Escape" && !app.modal) close();
      return;
    }
    if (editing(event.target) && event.key !== "Escape") return;
    const control = event.ctrlKey || event.metaKey;
    const letter = event.key.toLowerCase();
    if (control && letter === "z") {
      if (event.shiftKey) redo();
      else undo();
    } else if (control && letter === "y") redo();
    else if (control && letter === "j") duplicateLayer();
    else if (control && letter === "e") mergeLayer();
    else if (control && event.shiftKey && letter === "n") addLayer();
    else if (control || event.altKey) return;
    else if (tool === "move" && event.key.startsWith("Arrow")) {
      const step = event.shiftKey ? 10 : 1;
      nudge(event.key === "ArrowLeft" ? -step : event.key === "ArrowRight" ? step : 0, event.key === "ArrowUp" ? -step : event.key === "ArrowDown" ? step : 0);
    }
    else if (Object.hasOwn(TOOL_KEYS, letter)) tool = TOOL_KEYS[letter]!;
    else if (/^[1-7]$/.test(event.key)) {
      kind = Number(event.key) - 1;
      if (tool === "eraser" || tool === "pan" || tool === "move") tool = "brush";
    } else if (event.key === "[") size = Math.max(MIN_SIZE, size > 8 ? Math.round(size * 0.8) : size - 1);
    else if (event.key === "]") size = Math.min(MAX_SIZE, size >= 8 ? Math.round(size * 1.25) : size + 1);
    else if (event.key === "+" || event.key === "=") zoom(1.25);
    else if (event.key === "-") zoom(0.8);
    else if (event.key === "0") fit();
    else if (event.key === " ") spaceDown = true;
    else if (event.key === "Escape") close();
    else return;
    event.preventDefault();
  }

  function released(event: KeyboardEvent): void {
    if (event.key === " ") spaceDown = false;
  }

  // -- what the generator does -------------------------------------------------------------------

  /** The picture of every visible layer together: what the generator gets. */
  function urlOf(): string {
    return urlOfKinds(doc!.kinds, doc!.width, doc!.height, info!.palette);
  }

  function scheduleCheck(): void {
    clearTimeout(checkTimer);
    checking = true;
    checkTimer = setTimeout(() => void runCheck(), 350);
  }

  async function runCheck(): Promise<void> {
    if (!doc || !info) return;
    const run = ++checkRun;
    const found = await app.call<Report>("land_check", { image: urlOf(), continent });
    if (run !== checkRun) return;
    report = found;
    checking = false;
  }

  /** The drawing took a new layer (or could not): the layers are shown again. */
  function layered(made: unknown): boolean {
    if (!made) {
      app.toast("warning", t("editor.layers.full", { count: MAX_LAYERS }), 5);
      return false;
    }
    changed();
    return true;
  }

  /** A ready land, a sketch or the game's own land goes onto a layer of its own. */
  function addKinds(name: string, kinds: Uint8Array): boolean {
    return !!doc && !doc.drawing && !placing && layered(doc.addKinds(name, kinds));
  }

  function addLayer(): void {
    if (doc && !doc.drawing && !placing) layered(doc.addLayer(layerName(doc.layers.length + 1)));
  }

  function duplicateLayer(): void {
    if (doc && !doc.drawing && !placing) layered(doc.duplicateLayer(doc.activeId, t("editor.layers.copy", { name: doc.active.name })));
  }

  function mergeLayer(): void {
    if (!doc || doc.drawing || placing) return;
    if (doc.mergeDown(doc.activeId)) changed();
    else app.toast("info", t("editor.layers.cannot_merge"), 5);
  }

  function deleteLayer(): void {
    if (doc && !doc.drawing && !placing && doc.removeLayer(doc.activeId)) changed();
  }

  function raiseLayer(id: number, by: number): void {
    if (!doc || doc.drawing || placing) return;
    if (doc.moveLayer(id, doc.indexOf(id) + by)) changed();
  }

  function pickLayer(id: number): void {
    if (!doc || doc.drawing || placing || doc.activeId === id) return;
    doc.select(id);
    version++;
  }

  function showLayer(id: number): void {
    if (!doc || doc.drawing || placing) return;
    const layer = doc.layer(id);
    if (layer && doc.setVisible(id, !layer.visible)) changed();
  }

  function renamed(id: number, name: string): void {
    renaming = null;
    const clean = name.trim();
    if (doc && clean && doc.renameLayer(id, clean)) changed();
  }

  // Dragging a layer's row to another place in the list: the grip takes hold, the row under the
  // pointer is where it goes.
  function lift(event: PointerEvent, id: number): void {
    if (event.button !== 0 || !doc || doc.drawing || placing) return;
    (event.currentTarget as HTMLElement).setPointerCapture(event.pointerId);
    event.preventDefault();
    lifting = { id, over: doc.indexOf(id) };
  }

  function carry(event: PointerEvent): void {
    if (!lifting || !doc) return;
    const row = document.elementFromPoint(event.clientX, event.clientY)?.closest<HTMLElement>("[data-layer]");
    const over = row ? doc.indexOf(Number(row.dataset.layer)) : -1;
    if (over >= 0 && over !== lifting.over) lifting = { ...lifting, over };
  }

  function drop(): void {
    const held = lifting;
    lifting = null;
    if (held && doc && doc.moveLayer(held.id, held.over)) changed();
  }

  /** What is on the layer drawn on, in this place and at this size (a number typed, or a button). */
  function setPlace(next: Rect): void {
    if (!doc || doc.drawing || placing) return;
    if (doc.setRect(doc.activeId, next)) changed();
  }

  function typed(field: keyof Rect, event: Event): void {
    const input = event.currentTarget as HTMLInputElement;
    const value = Math.round(input.valueAsNumber);
    if (!contentFrame || !Number.isFinite(value)) {
      input.value = String(contentFrame?.[field] ?? "");
      return;
    }
    const next: Rect = { ...contentFrame };
    const ratio = contentFrame.width / contentFrame.height;
    if (field === "width") {
      next.width = Math.max(1, value);
      if (keepRatio) next.height = Math.max(1, Math.round(next.width / ratio));
    } else if (field === "height") {
      next.height = Math.max(1, value);
      if (keepRatio) next.width = Math.max(1, Math.round(next.height * ratio));
    } else next[field] = value;
    setPlace(next);
    input.value = String(frameOf(doc!.active)?.[field] ?? "");
  }

  function originalSize(): void {
    if (original) setPlace(original);
  }

  function fitLayer(): void {
    if (contentFrame && areaBox) setPlace(fitRect(contentFrame, areaBox));
  }

  async function loadStarts(): Promise<void> {
    if (!info || !inside) return;
    const run = ++startRun;
    const found = info;
    const area = inside;
    const wanted: { id: string; label: string; call: () => Promise<string | null> }[] = [
      ...found.presets.map((preset) => ({
        id: `preset:${preset}`,
        label: t(`editor.preset.${preset}`),
        call: () => app.call<string>("land_preset", { preset, seed, continent: found.continent }),
      })),
      { id: "own", label: ownLand(), call: () => app.call<string>("land_americas", { continent: found.continent }) },
    ];
    starts = wanted.map((item) => ({ id: item.id, label: item.label, kinds: null, thumb: "" }));
    for (const [index, item] of wanted.entries()) {
      const url = await item.call();
      if (run !== startRun) return;
      if (!url) continue;
      const kinds = await kindsOfUrl(url, found.palette);
      if (run !== startRun) return;
      const next = starts.slice();
      next[index] = { id: item.id, label: item.label, kinds, thumb: thumbnail(kinds, found.width, found.height, THUMB_EVERY, area) };
      starts = next;
    }
  }

  /** The famous lands: fixed outlines, laid on the sheet by the generator. */
  async function loadKnown(): Promise<void> {
    if (!info || !inside) return;
    const run = ++knownRun;
    const found = info;
    const area = inside;
    knownStarts = found.lands.map((land) => ({ id: `land:${land}`, label: t(`editor.land.${land}`), kinds: null, thumb: "" }));
    for (const [index, land] of found.lands.entries()) {
      const url = await app.call<string>("land_known", { land, continent: found.continent });
      if (run !== knownRun) return;
      if (!url) continue;
      const kinds = await kindsOfUrl(url, found.palette);
      if (run !== knownRun) return;
      const next = knownStarts.slice();
      next[index] = { ...next[index]!, kinds, thumb: thumbnail(kinds, found.width, found.height, THUMB_EVERY, area) };
      knownStarts = next;
    }
  }

  /** The continents sketched in the window (one task, six pictures) join the ready lands. */
  async function loadSketches(): Promise<void> {
    if (!info || !inside) return;
    const run = ++sketchRun;
    const found = info;
    const area = inside;
    // Sketches of several continents show the whole map, not the area drawn here: the one chosen
    // for this world has the land of this continent to start from.
    if (found.composed) {
      sketchStarts = [{ id: "composed", label: t("editor.composed_start"), kinds: null, thumb: "" }];
      const url = await app.call<string>("land_composed", { continent: found.continent });
      if (run !== sketchRun) return;
      if (url) {
        const kinds = await kindsOfUrl(url, found.palette);
        if (run !== sketchRun) return;
        sketchStarts = [{ ...sketchStarts[0]!, kinds, thumb: thumbnail(kinds, found.width, found.height, THUMB_EVERY, area) }];
      }
      return;
    }
    const count = app.now?.candidates[0]?.composed ? 0 : (app.now?.candidates.length ?? 0);
    sketchStarts = Array.from({ length: count }, (_, index) => ({
      id: `sketch:${index}`,
      label: t("editor.sketch", { number: index + 1 }),
      kinds: null,
      thumb: "",
    }));
    for (let index = 0; index < count; index++) {
      const url = await app.call<string>("land_sketch", { index, continent: found.continent });
      if (run !== sketchRun) return;
      if (!url) continue;
      const kinds = await kindsOfUrl(url, found.palette);
      if (run !== sketchRun) return;
      const next = sketchStarts.slice();
      next[index] = { ...next[index]!, kinds, thumb: thumbnail(kinds, found.width, found.height, THUMB_EVERY, area) };
      sketchStarts = next;
    }
  }

  // New sketches (another set of seeds) replace the old ones in the gallery.
  $effect(() => {
    const key = (s?.candidates ?? []).map((candidate) => candidate.seed).join(",");
    if (stage !== "ready" || key === sketched) return;
    sketched = key;
    void loadSketches();
  });

  const sketching = $derived(!!s?.busy && s.task === "candidates");

  // A fantasy land (``rnw.fantasy_land``) is made as a task of the generator; when it is done its
  // picture comes onto the sheet as a layer, as a picture the player brings.
  const inventing = $derived(!!s?.busy && s.task === "fantasy");
  let awaited = $state<{ runs: number; seed: number } | null>(null);

  async function invent(): Promise<void> {
    if (!info?.fantasy || working || s?.busy) return;
    const seed = crypto.getRandomValues(new Uint32Array(1))[0]! >>> 1;
    const runs = s?.runs ?? 0;
    if (await app.act("make_fantasy_land", { seed })) awaited = { runs, seed };
  }

  $effect(() => {
    const wanted = awaited;
    const now = s;
    if (!wanted || !now || now.busy || now.runs <= wanted.runs || now.task !== "fantasy") return;
    awaited = null;
    if (now.phase === "finished" && now.target) void bring(now.target, t("editor.fantasy_layer", { seed: wanted.seed }), true);
  });
  // The sheet's frame on the whole map; across the map's right edge it goes on at the left.
  const frames = $derived.by((): [number, number, number, number][] => {
    const frame = info?.world?.frame;
    if (!frame) return [];
    const [left, top, width, height] = frame;
    const right = left + width;
    return right <= 1 ? [frame] : [[left, top, 1 - left, height], [0, top, right - 1, height]];
  });
  // With other continents switched on, a sketch shows the whole world: it is chosen on the new
  // world's page, and the editor then offers its land of the continent drawn here.
  const composedWorld = $derived(Object.keys(s?.new.regions ?? {}).length > 0);
  const continentName = $derived(t(`continent.${continent}`));
  /** What the view of the world shows: the sketch chosen, or the game's map with this continent's
   *  area and, when the world has more, the others'. */
  function worldTip(world: NonNullable<EditorInfo["world"]>): string {
    const key = world.sketch ? "editor.world_sketch" : world.others ? "editor.world_tip_others" : "editor.world_tip";
    return t(key, { continent: continentName });
  }
  /** The game's own land of the continent drawn: its Americas, its Africa, its Oceania. */
  function ownLand(): string {
    return continent === "america" ? t("editor.americas") : t(`editor.own.${continent}`);
  }

  function again(): void {
    seed = freshSeed();
    void loadStarts();
  }

  async function decorate(): Promise<void> {
    if (!doc || !info || working || doc.drawing || placing) return;
    const parts = Object.entries(adding)
      .filter(([, on]) => on)
      .map(([name]) => name);
    if (!parts.length) return;
    working = true;
    try {
      const done = await app.call<string>("land_decorate", { image: urlOf(), seed: seed + ++decorations, parts, continent });
      if (!done) return;
      const kinds = await kindsOfUrl(done, info.palette);
      if (!doc) return;
      const layer = doc.addDifference(t("editor.decorate"), kinds);
      if (!layer) app.toast("info", t("editor.nothing_added"), 4);
      else layered(layer);
    } finally {
      working = false;
    }
  }

  async function importPicture(): Promise<void> {
    const path = await openFile(t("land_image_title"), IMAGES);
    if (path) await bring(path);
  }

  /** A picture dropped on the window, or chosen, goes onto the sheet (named after its file). */
  async function bring(path: string, title = "", fantasy = false): Promise<void> {
    if (!info || working) return;
    working = true;
    try {
      // An invented fantasy land is laid inside the area, nothing of it cut ("fitted").
      const got = await app.call<{ image: string; fit: string; rect: [number, number, number, number] }>("land_layer", { path, continent, fantasy });
      if (!got || !doc) return;
      // The picture keeps its own size: its sea is nothing, and it lies where the generator would lay
      // it on the sheet (stretched, or centred), to be moved and resized from there.
      const read = await layerOfUrl(got.image, info.palette);
      const [left, top, width, height] = got.rect;
      const name = title || (path.split(/[\\/]/).pop() ?? "").replace(/\.[^.]*$/, "") || layerName(doc.layers.length + 1);
      const layer = doc.addLayer(name, { pixels: clearSea(read.pixels), bw: read.width, bh: read.height, left, top, width, height });
      if (!layered(layer)) return;
      if (got.fit === "stretched" || got.fit === "centered") app.toast("info", t(`editor.fit.${got.fit}`), 8);
    } finally {
      working = false;
    }
  }

  // Pictures dropped on the window while it is open (or that opened it).
  $effect(() => {
    const path = app.importPath;
    if (!path || stage !== "ready" || working) return;
    app.importPath = "";
    void bring(path);
  });

  /** The picture as it is, at its own size and without the editor (finer than the sheet). */
  async function useAsIs(): Promise<void> {
    const path = await openFile(t("land_image_title"), IMAGES);
    if (!path) return;
    if (await app.act("choose_land_image", { path, continent })) {
      app.toast("success", t("editor.used"), 5);
      close();
    }
  }

  /** The grey picture of the area to paint on elsewhere, saved where the player says. */
  async function saveTemplate(): Promise<void> {
    const path = await saveFile(t("land_template"), "new-world-template.png", [{ name: "PNG", extensions: ["png"] }]);
    if (!path || !(await app.act("save_land_template", { path, continent }))) return;
    for (let waited = 0; waited < 600 && app.now?.busy; waited++) await new Promise((done) => setTimeout(done, 100));
    if (app.now?.phase === "finished") app.toast("success", t("picture_saved", { path }), 5);
  }

  async function exportPicture(): Promise<void> {
    if (!doc || !info) return;
    const path = await saveFile(t("editor.export"), "new-world-land.png", [{ name: "PNG", extensions: ["png"] }]);
    if (!path) return;
    const message = await app.call<string>("save_png", { path, data: urlOf() });
    if (message) app.toast("success", message);
  }

  async function use(): Promise<void> {
    if (!doc || !info || !usable) return;
    working = true;
    try {
      if (await app.act("use_land_picture", { image: urlOf(), continent })) {
        app.toast("success", t("editor.used"), 5);
        close();
      }
    } finally {
      working = false;
    }
  }

  function clearSheet(): void {
    if (doc && !doc.drawing && !placing && doc.clear(layerName(1))) changed();
  }

  function close(): void {
    keepDraft();
    app.editor = false;
  }

  const cursor = $derived(
    spaceDown || tool === "pan"
      ? pan
        ? "grabbing"
        : "grab"
      : tool === "move"
        ? GRIP_CURSOR[placing?.grip ?? gripOver ?? "move"]
        : tool === "fill"
          ? "cell"
          : "crosshair",
  );
  const ring = $derived(tool === "brush" || tool === "eraser" || tool === "line" ? size : 0);
</script>

<svelte:window onkeydown={key} onkeyup={released} />

<div class="editor" role="dialog" aria-modal="true" aria-label={t("editor.title")}>
  <header class="top">
    <span class="pane-title">{t("editor.title")}</span>
    {#if drawable.length > 1}
      <div class="continents" role="radiogroup" aria-label={t("editor.continent")}>
        {#each drawable as key (key)}
          <button
            class="btn small ghost"
            class:on={continent === key}
            role="radio"
            aria-checked={continent === key}
            disabled={stage === "preparing" || stage === "loading"}
            title={t("editor.continent_tip", { continent: t(`continent.${key}`) })}
            onclick={() => choose(key)}
          >{t(`continent.${key}`)}</button>
        {/each}
      </div>
    {:else}
      <span class="pane-sub">{continentName}</span>
    {/if}
    {#if info}<span class="pane-sub num">{info.width} × {info.height}</span>{/if}
    <span class="sep"></span>
    <button class="btn icon small ghost" disabled={!canUndo} title={`${t("editor.undo")} (Ctrl+Z)`} aria-label={t("editor.undo")} onclick={undo}><Icon name="undo" /></button>
    <button class="btn icon small ghost" disabled={!canRedo} title={`${t("editor.redo")} (Ctrl+Shift+Z)`} aria-label={t("editor.redo")} onclick={redo}><Icon name="redo" /></button>
    <span class="sep"></span>
    <button class="btn icon small ghost" title={`${t("editor.zoom_out")} (-)`} aria-label={t("editor.zoom_out")} onclick={() => zoom(0.8)}><Icon name="zoomOut" /></button>
    <button class="btn small ghost num zoom" title={t("editor.zoom_100")} onclick={actual}>{Math.round(camera.scale * 100)} %</button>
    <button class="btn icon small ghost" title={`${t("editor.zoom_in")} (+)`} aria-label={t("editor.zoom_in")} onclick={() => zoom(1.25)}><Icon name="zoomIn" /></button>
    <button class="btn icon small ghost" title={`${t("editor.zoom_fit")} (0)`} aria-label={t("editor.zoom_fit")} onclick={fit}><Icon name="fit" /></button>
    <span class="sep"></span>
    <button class="btn icon small ghost" class:on={showDrawing} aria-pressed={showDrawing} title={t("editor.layer.drawing")} aria-label={t("editor.layer.drawing")} onclick={() => { showDrawing = !showDrawing; }}><Icon name="eye" /></button>
    <button class="btn icon small ghost" class:on={showAmericas} aria-pressed={showAmericas} title={t("editor.layer.americas")} aria-label={t("editor.layer.americas")} onclick={() => { showAmericas = !showAmericas; }}><Icon name="mountain" /></button>
    <button class="btn icon small ghost" class:on={showIslands} aria-pressed={showIslands} title={t("editor.layer.islands")} aria-label={t("editor.layer.islands")} onclick={() => { showIslands = !showIslands; }}><Icon name="islands" /></button>
    <button class="btn icon small ghost" class:on={showMargin} aria-pressed={showMargin} title={t("editor.layer.margin")} aria-label={t("editor.layer.margin")} onclick={() => { showMargin = !showMargin; }}><Icon name="borders" /></button>
    <span class="spacer"></span>
    <button class="btn" onclick={close}>{t("editor.cancel")}</button>
    <button class="btn primary" disabled={!usable || stage !== "ready"} title={refused(report) ? t("editor.use_blocked") : t("editor.use_tip")} onclick={use}>
      <Icon name="check" />{t("editor.use")}
    </button>
  </header>

  {#if stage === "preparing" || stage === "loading"}
    <div class="wait">
      <span class="spinner"></span>
      <p>{stage === "preparing" ? t("editor.preparing") : t("editor.loading")}</p>
      <p class="faint">{t("editor.preparing_hint")}</p>
      <button class="btn" onclick={close}>{t("editor.cancel")}</button>
    </div>
  {:else if stage === "failed"}
    <div class="wait">
      <div class="msg error"><Icon name="alert" /><span class="selectable">{failure || t("editor.failed")}</span></div>
      <button class="btn" onclick={close}>{t("editor.close")}</button>
    </div>
  {:else}
    <div class="options">
      <div class="kinds" role="radiogroup" aria-label={t("editor.kinds")}>
        {#each KIND_NAMES as name, index (name)}
          <button
            class="kind"
            class:on={kind === index && tool !== "eraser"}
            role="radio"
            aria-checked={kind === index && tool !== "eraser"}
            title={`${t(`editor.kind.${name}.tip`)} (${index + 1})`}
            onclick={() => {
              kind = index;
              if (tool === "eraser" || tool === "pan") tool = "brush";
            }}
          >
            <span class="swatch" class:sea={index === SEA} style:background={index === SEA ? undefined : `rgb(${SHOWN[index]!.slice(0, 3).join(",")})`}></span>
            <span>{t(`editor.kind.${name}`)}</span>
            <kbd>{index + 1}</kbd>
          </button>
        {/each}
      </div>
      <label class="size">
        <span>{t("editor.size")}</span>
        <input type="range" min={MIN_SIZE} max={MAX_SIZE} bind:value={size} aria-label={t("editor.size")} />
        <span class="num value">{size}</span>
      </label>
      <Check checked={terrainOnGround} label={t("editor.on_ground")} info={t("editor.on_ground_tip")} onchange={(value) => (terrainOnGround = value)} />
      <Check checked={filled} label={t("editor.filled")} onchange={(value) => (filled = value)} />
    </div>

    <div class="body">
      <nav class="tools" aria-label={t("editor.tools")}>
        {#each TOOL_LIST as name (name)}
          <button
            class="btn icon ghost"
            class:on={tool === name}
            aria-pressed={tool === name}
            title={`${t(`editor.tool.${name}`)} (${TOOL_HOTKEY[name]})`}
            aria-label={t(`editor.tool.${name}`)}
            onclick={() => (tool = name)}
          >
            <Icon name={TOOL_ICONS[name]} size={18} />
          </button>
        {/each}
      </nav>

      <!-- svelte-ignore a11y_no_static_element_interactions -->
      <div
        class="stage"
        bind:this={stageElement}
        style:cursor
        onwheel={wheel}
        onpointerdown={down}
        onpointermove={move}
        onpointerup={up}
        onpointercancel={up}
        onpointerleave={leave}
        oncontextmenu={(event) => event.preventDefault()}
      >
        <div class="world" style:width={`${info?.width ?? 0}px`} style:height={`${info?.height ?? 0}px`} style:transform={`translate(${camera.x}px, ${camera.y}px) scale(${camera.scale})`} style:--scale={camera.scale}>
          <canvas class="layer back" bind:this={backCanvas}></canvas>
          <canvas class="layer" class:hidden={!showDrawing} bind:this={drawCanvas}></canvas>
          <canvas class="layer" bind:this={markCanvas}></canvas>
          {#if hover && ring && !pan && !spaceDown && tool !== "move"}
            <span class="ring" style:left={`${hover[0] - (ring - 1) / 2}px`} style:top={`${hover[1] - (ring - 1) / 2}px`} style:width={`${ring}px`} style:height={`${ring}px`}></span>
          {/if}
        </div>
        {#if tool === "move" && frameBox}
          <svg class="frame-box" aria-hidden="true">
            <rect class="outline" x={frameBox.x} y={frameBox.y} width={frameBox.w} height={frameBox.h} />
            {#each GRIPS as grip (grip)}
              {@const spot = gripPoint(frameBox, grip)}
              <rect class="grip-dot" x={spot[0] - 4} y={spot[1] - 4} width="8" height="8" />
            {/each}
          </svg>
        {/if}
        {#if empty}
          <div class="hint" aria-hidden="true">{t("editor.hint")}</div>
        {/if}
      </div>

      <aside class="side scroll">
        <section>
          <div class="head">
            <h3>{t("editor.layers")}</h3>
            <div class="stack-tools">
              <button class="btn icon small ghost" title={t("editor.layers.add")} aria-label={t("editor.layers.add")} onclick={addLayer}><Icon name="plus" /></button>
              <button class="btn icon small ghost" title={t("editor.layers.duplicate")} aria-label={t("editor.layers.duplicate")} onclick={duplicateLayer}><Icon name="copy" /></button>
              <button class="btn icon small ghost" disabled={activeRow < 0 || activeRow >= rows.length - 1} title={t("editor.layers.merge")} aria-label={t("editor.layers.merge")} onclick={mergeLayer}><Icon name="merge" /></button>
              <button class="btn icon small ghost" disabled={activeRow <= 0} title={t("editor.layers.up")} aria-label={t("editor.layers.up")} onclick={() => raiseLayer(doc!.activeId, 1)}><Icon name="chevronUp" /></button>
              <button class="btn icon small ghost" disabled={activeRow < 0 || activeRow >= rows.length - 1} title={t("editor.layers.down")} aria-label={t("editor.layers.down")} onclick={() => raiseLayer(doc!.activeId, -1)}><Icon name="chevronDown" /></button>
              <button class="btn icon small ghost" title={t("editor.layers.delete")} aria-label={t("editor.layers.delete")} onclick={deleteLayer}><Icon name="trash" /></button>
            </div>
          </div>
          <ul class="stack">
            {#each rows as row (row.id)}
              <li class="lrow" class:on={row.on} class:off={!row.visible} class:target={!!lifting && lifting.id !== row.id && lifting.over === doc!.indexOf(row.id)} data-layer={row.id}>
                <button
                  class="grip"
                  title={t("editor.layers.drag")}
                  aria-label={t("editor.layers.drag")}
                  onpointerdown={(event) => lift(event, row.id)}
                  onpointermove={carry}
                  onpointerup={drop}
                  onpointercancel={drop}
                ><Icon name="grip" /></button>
                <button class="eye" aria-pressed={row.visible} title={row.visible ? t("editor.layers.hide") : t("editor.layers.show")} aria-label={row.visible ? t("editor.layers.hide") : t("editor.layers.show")} onclick={() => showLayer(row.id)}>
                  <Icon name={row.visible ? "eye" : "eyeOff"} />
                </button>
                <button class="pick" aria-pressed={row.on} title={t("editor.layers.rename")} onclick={() => pickLayer(row.id)} ondblclick={() => { pickLayer(row.id); renaming = row.id; }}>
                  <LayerThumb layer={row.layer} stamp={row.stamp} sheetWidth={doc!.width} sheetHeight={doc!.height} />
                  {#if renaming === row.id}
                    <!-- svelte-ignore a11y_autofocus -->
                    <input
                      class="rename"
                      value={row.name}
                      maxlength="60"
                      aria-label={t("editor.layers.rename")}
                      use:focusSelect
                      onclick={(event) => event.stopPropagation()}
                      ondblclick={(event) => event.stopPropagation()}
                      onblur={(event) => renamed(row.id, event.currentTarget.value)}
                      onkeydown={(event) => {
                        event.stopPropagation();
                        if (event.key === "Enter") event.currentTarget.blur();
                        else if (event.key === "Escape") renaming = null;
                      }}
                    />
                  {:else}
                    <span class="name">{row.name}</span>
                  {/if}
                </button>
              </li>
            {/each}
          </ul>
          <p class="faint note">{t("editor.layers.tip")}</p>
        </section>

        {#if contentFrame}
          <section>
            <div class="head"><h3>{t("editor.layers.place")}</h3></div>
            <div class="place">
              <label><span>{t("editor.layers.left")}</span><input type="number" class="num" value={contentFrame.left} onchange={(event) => typed("left", event)} /></label>
              <label><span>{t("editor.layers.top")}</span><input type="number" class="num" value={contentFrame.top} onchange={(event) => typed("top", event)} /></label>
              <label><span>{t("editor.layers.width")}</span><input type="number" class="num" min="1" value={contentFrame.width} onchange={(event) => typed("width", event)} /></label>
              <label><span>{t("editor.layers.height")}</span><input type="number" class="num" min="1" value={contentFrame.height} onchange={(event) => typed("height", event)} /></label>
            </div>
            <Check checked={keepRatio} label={t("editor.layers.lock")} onchange={(value) => (keepRatio = value)} />
            <div class="pair">
              <button class="btn" disabled={!original || (contentFrame.width === original.width && contentFrame.height === original.height)} onclick={originalSize}>{t("editor.layers.original")}</button>
              <button class="btn" onclick={fitLayer}>{t("editor.layers.fit")}</button>
            </div>
          </section>
        {/if}

        {#if info?.world}
          <section>
            <div class="head"><h3>{t("editor.world")}</h3></div>
            <div class="globe" title={worldTip(info.world)}>
              <img src={info.world.picture} alt="" />
              {#each frames as part, index (index)}
                <span class="frame" style:left={`${part[0] * 100}%`} style:top={`${part[1] * 100}%`}
                  style:width={`${part[2] * 100}%`} style:height={`${part[3] * 100}%`}></span>
              {/each}
            </div>
            <p class="faint note">{worldTip(info.world)}</p>
          </section>
        {/if}
        {#if info?.fantasy}
          <section class="feature">
            <div class="head"><h3><Icon name="sparkle" size={13} />{t("editor.fantasy_head")}</h3></div>
            <p class="note">{t("editor.fantasy_about")}</p>
            {#if inventing}
              <div class="progress"><span style:width={`${Math.round((s?.fraction ?? 0) * 100)}%`}></span></div>
              <div class="inventing">
                <span class="spinner"></span>
                <span>{t("task.fantasy")} {Math.round((s?.fraction ?? 0) * 100)}%</span>
                <button class="btn" disabled={s?.phase === "cancelling"} onclick={() => app.act("cancel")}><Icon name="x" />{t("cancel")}</button>
              </div>
            {:else}
              <button class="btn primary invent" disabled={working || !!s?.busy} title={t("editor.fantasy_tip")} onclick={invent}><Icon name="sparkle" />{t("editor.fantasy")}</button>
            {/if}
          </section>
        {/if}
        <section>
          <div class="head">
            <h3>{t("editor.start")}</h3>
            <button class="btn small" title={t("editor.reroll_tip")} onclick={again}><Icon name="dice" />{t("editor.reroll")}</button>
          </div>
          {#snippet tile(item: Start)}
            <button class="start" disabled={!item.kinds} title={item.label} onclick={() => item.kinds && addKinds(item.label, item.kinds)}>
              <span class="picture">{#if item.thumb}<img src={item.thumb} alt="" />{:else}<span class="spinner"></span>{/if}</span>
              <span class="name">{item.label}</span>
            </button>
          {/snippet}
          <div class="gallery">
            <p class="group">{t("editor.group_ready")}</p>
            {#each starts as item (item.id)}{@render tile(item)}{/each}
            {#if knownStarts.length}
              <p class="group">{t("editor.group_known")}</p>
              {#each knownStarts as item (item.id)}{@render tile(item)}{/each}
            {/if}
            {#if sketchStarts.length}
              <p class="group">{t("editor.group_sketches")}</p>
              {#each sketchStarts as item (item.id)}{@render tile(item)}{/each}
            {/if}
          </div>
          {#if composedWorld}<p class="faint note">{t("editor.sketch_composed")}</p>{/if}
          <button class="btn" disabled={sketching || composedWorld || !s?.new.candidates_enabled} title={t("editor.sketch_tip")} onclick={() => app.act("sketch_candidates")}>
            {#if sketching}<span class="spinner"></span>{s?.running || t("stage.candidates")}{:else}<Icon name="dice" />{t("editor.sketch_run")}{/if}
          </button>
        </section>

        <section>
          <div class="head"><h3>{t("editor.decorate")}</h3></div>
          <p class="faint note">{t("editor.decorate_tip")}</p>
          <div class="adds">
            <Check checked={adding.mountains} label={t("editor.add.mountains")} onchange={(value) => (adding.mountains = value)} />
            <Check checked={adding.highlands} label={t("editor.add.highlands")} onchange={(value) => (adding.highlands = value)} />
            <Check checked={adding.lowlands} label={t("editor.add.lowlands")} onchange={(value) => (adding.lowlands = value)} />
            <Check checked={adding.lakes} label={t("editor.add.lakes")} onchange={(value) => (adding.lakes = value)} />
          </div>
          <button class="btn" disabled={working || empty || !Object.values(adding).some(Boolean)} onclick={decorate}><Icon name="sparkle" />{t("editor.decorate_run")}</button>
        </section>

        <section>
          <div class="head">
            <h3>{t("editor.check")}</h3>
            {#if checking}<span class="spinner"></span>{/if}
          </div>
          {#if report && !checking}
            <ul class="report">
              {#each lines as line (line.key)}
                <li class={line.level}>
                  <Icon name={line.level === "ok" ? "check" : line.level === "warn" ? "warning" : "alert"} />
                  <span>{t(line.key, line.values)}</span>
                </li>
              {/each}
            </ul>
          {:else if !report}
            <p class="faint note">{t("editor.checking")}</p>
          {/if}
        </section>

        <section>
          <div class="head"><h3>{t("editor.picture")}</h3></div>
          <div class="commands">
            <button class="btn" disabled={working} onclick={importPicture}><Icon name="open" />{t("editor.import")}</button>
            <button class="btn" disabled={working} title={t("editor.as_is_tip")} onclick={useAsIs}><Icon name="image" />{t("editor.as_is")}</button>
            <button class="btn" disabled={empty} onclick={exportPicture}><Icon name="download" />{t("editor.export")}</button>
            <button class="btn" disabled={!s?.new.template_enabled} title={t("land_template_tip")} onclick={saveTemplate}><Icon name="file" />{t("land_template")}</button>
            <button class="btn danger" disabled={empty} onclick={clearSheet}><Icon name="trash" />{t("editor.clear")}</button>
          </div>
        </section>
      </aside>
    </div>

    <footer class="status num faint">
      <span>{hover ? `${hover[0]}, ${hover[1]}` : ""}</span>
      <span>{under !== null && hover ? t(`editor.kind.${KIND_NAMES[under]}`) : ""}</span>
      {#if lines.length && !checking}
        <span class="verdict {lines[0]!.level}" title={t(lines[0]!.key, lines[0]!.values)}>
          <Icon name={lines[0]!.level === "ok" ? "check" : lines[0]!.level === "warn" ? "warning" : "alert"} size={13} />
          <span class="said">{t(lines[0]!.key, lines[0]!.values)}</span>
        </span>
      {/if}
      <span class="spacer"></span>
      <span class="keys">{t("editor.keys")}</span>
    </footer>
  {/if}
</div>

<style>
  .editor {
    position: fixed;
    inset: 0;
    z-index: 40;
    display: flex;
    flex-direction: column;
    background: var(--bg);
    color: var(--text);
  }
  .top {
    flex: none;
    display: flex;
    align-items: center;
    gap: 4px;
    height: 40px;
    padding: 0 10px;
    border-bottom: 1px solid var(--line);
    background: var(--panel);
    overflow: hidden;
  }
  .continents {
    display: inline-flex;
    gap: 2px;
    margin: 0 6px;
  }
  .sep {
    width: 1px;
    height: 18px;
    margin: 0 6px;
    background: var(--line-2);
  }
  .spacer {
    flex: 1;
  }
  .zoom {
    min-width: 54px;
  }
  .top .pane-sub {
    color: var(--text-3);
    font-size: 12px;
  }
  .wait {
    flex: 1;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 10px;
    text-align: center;
    padding: 24px;
  }
  .wait .msg {
    max-width: 560px;
  }
  .options {
    flex: none;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 16px;
    padding: 6px 10px;
    border-bottom: 1px solid var(--line);
    background: var(--panel);
  }
  .kinds {
    display: flex;
    gap: 4px;
    flex-wrap: wrap;
  }
  .kind {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    height: 26px;
    padding: 0 8px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius);
    background: var(--raised);
    color: var(--text);
    font: 400 12.5px/1 var(--font);
    cursor: default;
  }
  .kind:hover {
    background: var(--raised-hover);
  }
  .kind.on {
    border-color: var(--accent);
    background: var(--accent-soft);
  }
  .kind kbd {
    color: var(--text-3);
    font: 400 10.5px/1 var(--mono);
  }
  .swatch {
    width: 14px;
    height: 14px;
    border-radius: 2px;
    border: 1px solid rgba(255, 255, 255, 0.25);
  }
  .swatch.sea {
    background: rgb(34, 62, 100);
  }
  .size {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-size: 12.5px;
    color: var(--text-2);
  }
  .size input {
    width: 140px;
  }
  .size .value {
    min-width: 2ch;
    text-align: right;
    color: var(--text);
  }
  .body {
    flex: 1;
    min-height: 0;
    display: grid;
    grid-template-columns: 44px minmax(0, 1fr) 300px;
  }
  .tools {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 4px;
    padding: 8px 0;
    border-right: 1px solid var(--line);
    background: var(--panel);
  }
  .stage {
    position: relative;
    overflow: hidden;
    background: var(--canvas);
    touch-action: none;
    user-select: none;
    -webkit-user-select: none;
  }
  .world {
    position: absolute;
    left: 0;
    top: 0;
    transform-origin: 0 0;
    box-shadow: 0 0 0 1px var(--line-3);
  }
  .layer {
    position: absolute;
    left: 0;
    top: 0;
    width: 100%;
    height: 100%;
    image-rendering: pixelated;
  }
  .layer.hidden {
    visibility: hidden;
  }
  .ring {
    position: absolute;
    pointer-events: none;
    border-radius: 50%;
    border: calc(1.5px / var(--scale)) solid rgba(255, 255, 255, 0.9);
    box-shadow: 0 0 0 calc(1px / var(--scale)) rgba(0, 0, 0, 0.6);
  }
  .frame-box {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    overflow: hidden;
    pointer-events: none;
  }
  .frame-box .outline {
    fill: none;
    stroke: var(--accent);
    stroke-width: 1.5;
    stroke-dasharray: 6 3;
  }
  .frame-box .grip-dot {
    fill: var(--bg);
    stroke: var(--accent);
    stroke-width: 1.5;
  }
  .hint {
    position: absolute;
    left: 50%;
    bottom: 16px;
    transform: translateX(-50%);
    max-width: 80%;
    padding: 6px 12px;
    border-radius: var(--radius);
    background: rgba(0, 0, 0, 0.6);
    color: #fff;
    font-size: 12.5px;
    text-align: center;
    pointer-events: none;
  }
  .side {
    display: flex;
    flex-direction: column;
    gap: 0;
    border-left: 1px solid var(--line);
    background: var(--panel);
    overflow-y: auto;
    scrollbar-gutter: stable;
  }
  .side section {
    display: grid;
    gap: 8px;
    padding: 10px 12px 12px;
    border-bottom: 1px solid var(--line);
  }
  .head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    min-height: 22px;
  }
  .head h3 {
    margin: 0;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    color: var(--text-2);
  }
  .note {
    margin: 0;
    font-size: 12px;
    line-height: 1.45;
  }
  .globe {
    position: relative;
    aspect-ratio: 2 / 1;
    overflow: hidden;
    border-radius: 2px;
    background: var(--map-bg);
  }
  .globe img {
    display: block;
    width: 100%;
    height: 100%;
    image-rendering: pixelated;
  }
  .frame {
    position: absolute;
    box-sizing: border-box;
    border: 1.5px solid var(--map-accent, #ffd54a);
    background: color-mix(in srgb, var(--map-accent, #ffd54a) 14%, transparent);
    box-shadow: 0 0 0 1px rgba(0, 0, 0, 0.45);
    pointer-events: none;
  }
  .stack-tools {
    display: inline-flex;
    gap: 1px;
  }
  .stack {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 2px;
    max-height: 232px;
    overflow-y: auto;
  }
  .lrow {
    display: flex;
    align-items: center;
    gap: 2px;
    border: 1px solid transparent;
    border-radius: var(--radius);
    background: var(--raised);
  }
  .lrow.on {
    border-color: var(--accent);
    background: var(--accent-soft);
  }
  .lrow.target {
    box-shadow: 0 -2px 0 var(--accent);
  }
  .lrow.off .name {
    color: var(--text-3);
    font-style: italic;
  }
  .lrow button {
    border: 0;
    background: transparent;
    color: var(--text-2);
    cursor: default;
  }
  .lrow .grip,
  .lrow .eye {
    flex: none;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 22px;
    height: 34px;
    padding: 0;
  }
  .lrow .grip {
    cursor: grab;
    touch-action: none;
    color: var(--text-3);
  }
  .lrow .eye:hover,
  .lrow .grip:hover {
    color: var(--text);
  }
  .lrow .pick {
    flex: 1;
    min-width: 0;
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 3px 6px 3px 2px;
    text-align: left;
    color: var(--text);
    font: 400 12.5px/1.2 var(--font);
  }
  .lrow .name {
    flex: 1;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .lrow .rename {
    flex: 1;
    min-width: 0;
    height: 24px;
    padding: 0 6px;
    border: 1px solid var(--accent);
    border-radius: var(--radius);
    background: var(--bg);
    color: var(--text);
    font: inherit;
  }
  .place {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 6px 10px;
  }
  .place label {
    display: grid;
    gap: 2px;
    font-size: 11.5px;
    color: var(--text-2);
  }
  .place input {
    width: 100%;
    min-width: 0;
    height: 26px;
    padding: 0 6px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius);
    background: var(--bg);
    color: var(--text);
    font: 400 12.5px/1 var(--mono);
  }
  .pair {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 6px;
  }
  .gallery {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 6px;
  }
  .group {
    grid-column: 1 / -1;
    margin: 4px 0 0;
    font-size: 11px;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    color: var(--text-2);
  }
  .group:first-child {
    margin-top: 0;
  }
  .start {
    display: grid;
    gap: 3px;
    padding: 3px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius);
    background: var(--raised);
    color: var(--text);
    cursor: default;
    min-width: 0;
  }
  .start:hover:not(:disabled) {
    border-color: var(--accent);
    background: var(--raised-hover);
  }
  .start:disabled {
    opacity: 0.6;
  }
  .start .picture {
    display: flex;
    align-items: center;
    justify-content: center;
    aspect-ratio: 5 / 4;
    background: rgb(20, 22, 27);
    overflow: hidden;
  }
  .start img {
    width: 100%;
    height: 100%;
    object-fit: contain;
  }
  .start .name {
    font-size: 11px;
    line-height: 1.2;
    text-align: center;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .adds {
    display: grid;
    gap: 4px;
  }
  .report {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 6px;
  }
  .report li {
    display: grid;
    grid-template-columns: 16px 1fr;
    gap: 6px;
    font-size: 12.5px;
    line-height: 1.4;
  }
  .report li.ok {
    color: var(--ok);
  }
  .report li.warn {
    color: var(--warn);
  }
  .report li.error {
    color: var(--danger);
  }
  .report li span {
    color: var(--text);
  }
  .commands {
    display: grid;
    gap: 6px;
  }
  .commands .btn {
    justify-content: flex-start;
  }
  .inventing {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  /* Inventing a fantasy continent: a feature of its own, not one of the picture's commands. */
  .side section.feature {
    background: linear-gradient(180deg, var(--accent-soft), transparent 85%);
    box-shadow: inset 3px 0 0 var(--accent);
  }
  .feature .head h3 {
    display: flex;
    align-items: center;
    gap: 6px;
    color: var(--text);
  }
  .feature .note {
    color: var(--text-2);
  }
  .btn.invent {
    justify-content: center;
    min-height: 34px;
    font-size: 13px;
  }
  .progress {
    height: 4px;
    border-radius: 2px;
    background: var(--field);
    overflow: hidden;
  }
  .progress span {
    display: block;
    height: 100%;
    background: var(--accent);
    transition: width 0.3s;
  }
  .inventing > span:nth-child(2) {
    flex: 1;
  }
  .status {
    flex: none;
    display: flex;
    gap: 16px;
    align-items: center;
    height: 24px;
    padding: 0 10px;
    border-top: 1px solid var(--line);
    background: var(--panel);
    font-size: 11.5px;
  }
  .status > span {
    white-space: nowrap;
  }
  .status .verdict {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    min-width: 0;
    overflow: hidden;
  }
  .status .verdict .said {
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .status .verdict.ok {
    color: var(--ok);
  }
  .status .verdict.warn {
    color: var(--warn);
  }
  .status .verdict.error {
    color: var(--danger);
  }
  .status .keys {
    flex: 0 100000 auto;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  @media (max-width: 900px) {
    .body {
      grid-template-columns: 44px minmax(0, 1fr) 240px;
    }
  }
</style>
