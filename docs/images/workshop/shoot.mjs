// Photographs the cards make_cards.py lays out: node shoot.mjs jobs.json
// jobs.json is a list of {html, png}. Playwright and its Chromium come from website/.
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const site = join(import.meta.dirname, "..", "..", "..", "website", "package.json");
const { chromium } = createRequire(site)("playwright");
const jobs = JSON.parse(readFileSync(process.argv[2], "utf8"));
const browser = await chromium.launch();
let failed = 0;

async function worker() {
  const page = await browser.newPage({ viewport: { width: 1260, height: 1600 } });
  for (let job = jobs.shift(); job; job = jobs.shift()) {
    await page.goto(pathToFileURL(job.html).href);
    await page.evaluate(() => document.fonts.ready);
    // Text wider than its box would be cut off in the picture, so it is an error here.
    const cut = await page.evaluate(() =>
      [...document.querySelectorAll("#card *")]
        .filter((e) => e.scrollWidth > e.clientWidth + 2 && e.clientWidth && !e.closest("svg"))
        .map((e) => `${e.className || e.tagName}: ${e.textContent.trim().slice(0, 60)}`),
    );
    const broken = await page.evaluate(() =>
      [...document.images].filter((i) => !i.naturalWidth).map((i) => i.src),
    );
    if (cut.length || broken.length) {
      failed += 1;
      console.error(job.png, { cut, broken });
    }
    await page.locator("#card").screenshot({ path: job.png });
  }
  await page.close();
}

await Promise.all([worker(), worker(), worker(), worker()]);
await browser.close();
process.exitCode = failed ? 1 : 0;
