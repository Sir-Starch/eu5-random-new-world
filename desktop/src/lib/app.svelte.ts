// The window's state: what the bridge last sent, what the window itself chose (the panes shown
// and their widths, the inspector's tabs, the worlds ticked in the library, the open dialog) and
// the messages it shows.

import { connect, type Transport } from "./transport";
import type { State, Static } from "./types";

export type ToastKind = "info" | "success" | "warning" | "error";
export interface Toast {
  id: number;
  kind: ToastKind;
  text: string;
}

export type Modal =
  | { kind: "settings" }
  | { kind: "about" }
  | { kind: "whats_new" }
  | { kind: "compare"; layer: string }
  | { kind: "shortcuts" }
  | {
      kind: "confirm";
      title: string;
      body: string;
      confirm: string;
      danger?: boolean;
      resolve: (answer: boolean) => void;
    }
  | {
      kind: "path";
      title: string;
      value: string;
      resolve: (answer: string | null) => void;
    };

export type WorldTab = "world" | "maps" | "edit" | "notes";
export type NewTab = "world" | "advanced" | "output";

/** Which side panes are shown and how wide they are; kept per machine like the theme. */
export interface Layout {
  library: boolean;
  inspector: boolean;
  side: number;
  aside: number;
}

export const LIMITS = { side: [180, 420], aside: [280, 520] } as const;
const LAYOUT = "rnw.layout";

function storedLayout(): Layout {
  const fallback: Layout = { library: true, inspector: true, side: 240, aside: 328 };
  try {
    const value = JSON.parse(localStorage.getItem(LAYOUT) ?? "{}") as Partial<Layout>;
    const within = (n: unknown, [low, high]: readonly [number, number], d: number): number =>
      typeof n === "number" && n >= low && n <= high ? n : d;
    return {
      library: value.library ?? fallback.library,
      inspector: value.inspector ?? fallback.inspector,
      side: within(value.side, LIMITS.side, fallback.side),
      aside: within(value.aside, LIMITS.aside, fallback.aside),
    };
  } catch {
    return fallback;
  }
}

const LOCALES: Record<string, string> = {
  braz_por: "pt-BR",
  english: "en",
  french: "fr",
  german: "de",
  japanese: "ja",
  korean: "ko",
  polish: "pl",
  russian: "ru",
  simp_chinese: "zh-CN",
  spanish: "es",
  turkish: "tr",
};

class App {
  transport: Transport | null = null;
  info = $state<Static | null>(null);
  now = $state<State | null>(null);
  toasts = $state<Toast[]>([]);
  modal = $state<Modal | null>(null);
  /** The land editor covers the window. */
  editor = $state(false);
  /** The continent whose land the editor draws when it opens (it goes to the first one the world
   *  generates when this is not one of them). */
  editorContinent = $state("america");
  /** Open the land editor on a continent's land. */
  openEditor(continent?: string): void {
    if (continent) this.editorContinent = continent;
    this.editor = true;
  }
  /** A picture dropped on the window that the editor is to take onto its sheet. */
  importPath = $state("");
  /** Files are being dragged over the window. */
  dragging = $state(false);
  worldTab = $state<WorldTab>("world");
  newTab = $state<NewTab>("world");
  layout = $state<Layout>(storedLayout());
  /** The map alone: both side panes hidden until it is left, whatever the layout says. */
  focus = $state(false);
  ticked = $state<string[]>([]);
  failed = $state("");
  private toastNumber = 0;

  async start(): Promise<void> {
    try {
      this.transport = connect();
      this.transport.onState((state) => {
        this.now = state;
      });
      this.transport.onEnd((reason) => {
        this.failed = reason;
      });
      const hello = await this.transport.call<{ static: Static; state: State }>("hello");
      this.info = hello.static;
      this.now = hello.state;
      document.documentElement.lang = LOCALES[hello.static.language] ?? "en";
      if (hello.state.update_notice) {
        this.modal = { kind: "whats_new" };
        void this.call("acknowledge_update");
      } else if (hello.state.preferences.seen_version !== hello.static.version) {
        void this.call("acknowledge_update");
      }
    } catch (error) {
      this.failed = String(error);
    }
  }

  get native(): boolean {
    return this.transport?.native ?? false;
  }

  /** Call the bridge; an exception becomes an error message. */
  async call<T = unknown>(method: string, params: Record<string, unknown> = {}): Promise<T | null> {
    if (!this.transport) return null;
    try {
      return await this.transport.call<T>(method, params);
    } catch (error) {
      this.toast("error", error instanceof Error ? error.message : String(error));
      return null;
    }
  }

  /** Call an action that returns the reason it could not run, or nothing; show the reason. */
  async act(method: string, params: Record<string, unknown> = {}): Promise<boolean> {
    const problem = await this.call<string | null>(method, params);
    if (typeof problem === "string" && problem) {
      this.toast("warning", problem);
      return false;
    }
    return true;
  }

  /** Put the world chosen now, or the sketched continent `index`, on the queue; say how it went. */
  async enqueue(index?: number): Promise<boolean> {
    const seed = index === undefined ? this.now?.new.seed : this.now?.candidates[index]?.seed;
    const ok = await this.act(index === undefined ? "enqueue" : "enqueue_candidate", index === undefined ? {} : { index });
    if (ok) this.toast("success", t("queue_added", { seed: seed ?? "" }), 3);
    return ok;
  }

  /** Call an action that returns a message to show either way (saved, or why not). */
  async report(method: string, params: Record<string, unknown>, success: string): Promise<void> {
    const message = await this.call<string | null>(method, params);
    if (typeof message === "string" && message) {
      this.toast(message === success ? "success" : "warning", message);
    }
  }

  toast(kind: ToastKind, text: string, seconds = kind === "error" ? 12 : 6): void {
    const id = ++this.toastNumber;
    this.toasts = [...this.toasts.filter((item) => item.text !== text), { id, kind, text }];
    setTimeout(() => this.dismiss(id), seconds * 1000);
  }

  dismiss(id: number): void {
    this.toasts = this.toasts.filter((item) => item.id !== id);
  }

  confirm(title: string, body: string, confirm: string, danger = false): Promise<boolean> {
    return new Promise((resolve) => {
      this.modal = { kind: "confirm", title, body, confirm, danger, resolve };
    });
  }

  askPath(title: string, value = ""): Promise<string | null> {
    return new Promise((resolve) => {
      this.modal = { kind: "path", title, value, resolve };
    });
  }

  async setLanguage(language: string): Promise<void> {
    const hello = await this.call<{ static: Static; state: State }>("set_language", { language });
    if (hello) {
      this.info = hello.static;
      this.now = hello.state;
      document.documentElement.lang = LOCALES[hello.static.language] ?? "en";
    }
  }

  saveLayout(): void {
    try {
      localStorage.setItem(LAYOUT, JSON.stringify(this.layout));
    } catch {
      // Storage is a convenience.
    }
  }

  toggle(pane: "library" | "inspector"): void {
    if (this.focus) {
      this.focus = false;
      this.layout[pane] = true;
    } else {
      this.layout[pane] = !this.layout[pane];
    }
    this.saveLayout();
  }

  get locale(): string {
    return LOCALES[this.info?.language ?? "english"] ?? "en";
  }
}

export const app = new App();

/** The window's string for ``key``, with ``{name}`` fields filled in as Python's format does. */
export function t(key: string, values: Record<string, unknown> = {}): string {
  const source = app.info?.strings[key];
  if (source === undefined) return key;
  return source.replace(/\{(\w+)(?::([^}]*))?\}/g, (_whole, name: string, spec?: string) => {
    const value = values[name];
    if (value === undefined) return `{${name}}`;
    if (spec === "g" && typeof value === "number") return String(Number(value.toPrecision(6)));
    return String(value);
  });
}

/** A whole number with its digits grouped as the window's language groups them. */
export function grouped(value: number): string {
  const separator = app.info?.grouping ?? ",";
  return Math.round(value)
    .toString()
    .replace(/\B(?=(\d{3})+(?!\d))/g, separator);
}

export function when(seconds: number): string {
  return new Intl.DateTimeFormat(app.locale, { dateStyle: "medium", timeStyle: "short" }).format(
    new Date(seconds * 1000),
  );
}

export function clock(seconds: number): string {
  const total = Math.max(0, Math.ceil(seconds));
  const minutes = Math.floor(total / 60);
  const rest = total % 60;
  return `${minutes}:${rest.toString().padStart(2, "0")}`;
}
