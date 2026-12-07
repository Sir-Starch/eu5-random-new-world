// @vitest-environment happy-dom
import { afterEach, describe, expect, it, vi } from "vitest";
import { flushSync, mount, unmount } from "svelte";
import WhatsNew from "../components/WhatsNew.svelte";
import { app } from "./app.svelte";
import * as native from "./native";
import * as transport from "./transport";
import type { State, Static } from "./types";

let mounted: ReturnType<typeof mount> | undefined;

afterEach(async () => {
  if (mounted) await unmount(mounted);
  mounted = undefined;
  app.now = null;
  app.info = null;
  app.modal = null;
  app.transport = null;
  vi.restoreAllMocks();
});

function fakeInfo(version = "1.4.0"): Static {
  return {
    title: "Random New World",
    version,
    release_notes_url: `https://github.com/Sir-Starch/eu5-random-new-world/releases/tag/v${version}`,
    language: "english",
    strings: {
      close: "Close",
      "settings.update_notice": "Show update summary on launch",
      "update.title": "What’s new in {version}",
      "update.heading": "Random New World has been updated to {version}.",
      "update.patch_notes": "Detailed patch notes",
      "update.summary": "• Summary line one.\n• Summary line two.",
    },
  } as unknown as Static;
}

describe("update notice modal", () => {
  it("opens on start when update_notice is pending and acknowledges once", async () => {
    const call = vi.fn(async (method: string) => {
      if (method === "hello") {
        return {
          static: fakeInfo("1.4.0"),
          state: {
            update_notice: true,
            preferences: {
              show_new_world: false,
              language: "",
              window: "",
              experimental: false,
              update_notice: true,
              seen_version: "1.3.0",
            },
          } as State,
        };
      }
      return null;
    });
    vi.spyOn(transport, "connect").mockReturnValue({
      native: false,
      call: call as unknown as transport.Transport["call"],
      onState: () => {},
      onEnd: () => {},
    });

    await app.start();
    expect(app.modal).toEqual({ kind: "whats_new" });
    expect(call).toHaveBeenCalledWith("acknowledge_update", {});
  });

  it("renders summary, opens patch notes, and toggles preference", async () => {
    const call = vi.fn(async () => null);
    app.transport = {
      native: false,
      call: call as unknown as transport.Transport["call"],
      onState: () => {},
      onEnd: () => {},
    };
    app.info = fakeInfo("1.4.0");
    app.now = {
      update_notice: false,
      preferences: {
        show_new_world: false,
        language: "",
        window: "",
        experimental: false,
        update_notice: true,
        seen_version: "1.4.0",
      },
    } as State;
    const openUrl = vi.spyOn(native, "openUrl").mockResolvedValue();

    mounted = mount(WhatsNew, { target: document.body });
    flushSync();

    expect(document.body.textContent).toContain("Random New World has been updated to 1.4.0.");
    expect(document.body.textContent).toContain("Summary line one.");

    const notes = Array.from(document.querySelectorAll("button")).find((btn) =>
      btn.textContent?.includes("Detailed patch notes"),
    );
    expect(notes).toBeDefined();
    notes!.click();
    expect(openUrl).toHaveBeenCalledWith(
      "https://github.com/Sir-Starch/eu5-random-new-world/releases/tag/v1.4.0",
    );

    const checkbox = document.querySelector<HTMLInputElement>('input[type="checkbox"]');
    expect(checkbox).not.toBeNull();
    expect(checkbox!.checked).toBe(true);
    checkbox!.checked = false;
    checkbox!.dispatchEvent(new Event("change", { bubbles: true }));
    expect(call).toHaveBeenCalledWith("set_update_notice", { value: false });
  });
});
