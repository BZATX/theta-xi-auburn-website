// Shared setup for contrast.mjs and page_checks.mjs.
import { existsSync } from "node:fs";
import { createRequire } from "node:module";
import { delimiter, join } from "node:path";

export const WIDTHS = [390, 1280];
export const SCHEMES = ["light", "dark"];
const HEIGHTS = { 390: 844, 1280: 800 };

// Playwright is never added to this repo. It is loaded from wherever the
// machine already has it: PLAYWRIGHT_DIR, NODE_PATH, or the global folder.
function loadPlaywright() {
  const folders = [
    process.env.PLAYWRIGHT_DIR,
    ...(process.env.NODE_PATH || "").split(delimiter),
    join(process.execPath, "..", "..", "lib", "node_modules"),
    process.cwd(),
  ].filter(Boolean);
  for (const folder of folders) {
    const require = createRequire(join(folder, "x.js"));
    for (const name of ["playwright", "playwright-core"]) {
      try {
        return require(name);
      } catch (error) {
        if (error.code !== "MODULE_NOT_FOUND") throw error;
      }
    }
  }
  throw new Error("Playwright was not found. Set PLAYWRIGHT_DIR to a folder outside this repo that has it in node_modules.");
}

function browserPath() {
  return [
    process.env.CHROME_PATH,
    "/opt/pw-browsers/chromium",
    "/usr/local/bin/google-chrome",
    "/usr/bin/google-chrome",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  ].find((path) => path && existsSync(path));
}

export function parseArgs(argv, extra = {}) {
  const options = { base: "http://127.0.0.1:8765", widths: WIDTHS, schemes: SCHEMES, click: null, pages: [], ...extra };
  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i];
    if (!arg.startsWith("--")) {
      options.pages.push(arg);
      continue;
    }
    const key = arg.slice(2);
    if (!(key in options) || key === "pages") throw new Error(`Unknown option: ${arg}`);
    if (typeof options[key] === "boolean") {
      options[key] = true;
      continue;
    }
    const value = argv[++i];
    if (value === undefined) throw new Error(`${arg} needs a value`);
    if (key === "widths") options.widths = value.split(",").map(Number);
    else if (key === "schemes") options.schemes = value.split(",");
    else options[key] = value;
  }
  if (!options.pages.length) options.pages.push("/");
  return options;
}

export async function launch() {
  return loadPlaywright().chromium.launch({ executablePath: browserPath() });
}

// Reduced motion shows the scroll-in sections straight away and stops moving
// photos, so the same page gives the same numbers every time.
export async function openPage(browser, options, path, width, scheme) {
  const context = await browser.newContext({
    viewport: { width, height: HEIGHTS[width] || 800 },
    colorScheme: scheme,
    reducedMotion: "reduce",
  });
  const page = await context.newPage();
  const problems = [];
  page.on("pageerror", (error) => problems.push(`script error: ${error.message}`));
  page.on("console", (message) => {
    if (message.type() === "error") problems.push(`console error: ${message.text()} ${message.location().url || ""}`.trim());
  });
  const response = await page.goto(new URL(path, options.base).href, { waitUntil: "load" });
  if (!response || !response.ok()) throw new Error(`${path} answered ${response ? response.status() : "nothing"}. Is the preview running?`);

  // Photos and cards load as the visitor nears them, so walk the page once.
  await page.evaluate(async () => {
    await document.fonts.ready;
    for (let y = 0; y < document.documentElement.scrollHeight; y += innerHeight / 2) {
      scrollTo(0, y);
      await new Promise((resolve) => setTimeout(resolve, 60));
    }
    scrollTo(0, 0);
  });
  await page.waitForTimeout(800);
  if (options.click) {
    await page.locator(options.click).first().click();
    await page.waitForTimeout(600);
  }
  return { context, page, problems };
}
