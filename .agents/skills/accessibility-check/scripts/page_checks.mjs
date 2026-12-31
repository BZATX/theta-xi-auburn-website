#!/usr/bin/env node
// Checks headings, names, labels, tap targets, sideways scrolling, keyboard
// focus and console errors.
//
//   node page_checks.mjs [page ...] [--click "selector"] [--tree]
//                        [--widths 390,1280] [--schemes light,dark]
//                        [--base http://127.0.0.1:8765]
//
// Label, tap target and page checks adapted from chrome-devtools-mcp, Copyright
// 2026 The Chromium Authors, BSD 3-Clause. See ../LICENSE.
//
// FAIL needs a fix. LOOK needs a person to decide. GOAL is worth improving.
import { launch, openPage, parseArgs } from "./browser.mjs";

const options = parseArgs(process.argv.slice(2), { tree: false });

// Runs in the page.
function inspect() {
  const out = [];
  const add = (level, text) => out.push({ level, text });
  const shown = (el) => el.checkVisibility({ opacityProperty: true, visibilityProperty: true }) && !el.closest("[inert], [aria-hidden='true']");
  const label = (el) => {
    const text = (el.getAttribute("aria-label") || el.textContent || el.id || "").trim().replace(/\s+/g, " ").slice(0, 40);
    return `${el.tagName.toLowerCase()}${text ? ` "${text}"` : ""}`;
  };

  if (!document.documentElement.lang) add("FAIL", "the page has no language set");
  if (!document.title.trim()) add("FAIL", "the page has no title");
  const viewport = document.querySelector("meta[name='viewport']")?.content || "";
  if (/user-scalable\s*=\s*(no|0)|maximum-scale\s*=\s*1(\.0*)?\b/.test(viewport)) add("FAIL", "the page stops visitors from zooming");
  if (document.querySelectorAll("main").length !== 1) add("FAIL", "the page needs exactly one <main>");

  const headings = [...document.querySelectorAll("h1, h2, h3, h4, h5, h6")].filter(shown);
  if (headings.filter((h) => h.tagName === "H1").length !== 1) add("FAIL", "the page needs exactly one <h1>");
  headings.forEach((heading, i) => {
    const jump = i ? heading.tagName[1] - headings[i - 1].tagName[1] : 0;
    if (jump > 1) add("FAIL", `heading level skipped before ${label(heading)}`);
  });

  for (const field of document.querySelectorAll("input:not([type='hidden']), select, textarea")) {
    if (!shown(field)) continue;
    if (!field.labels?.length && !field.getAttribute("aria-label") && !field.getAttribute("aria-labelledby")) {
      add("FAIL", `form field with no label: ${field.name || field.id || field.type}`);
    }
  }
  for (const img of document.querySelectorAll("img:not([alt])")) add("FAIL", `photo with no alt text: ${img.getAttribute("src")}`);

  const controls = [...document.querySelectorAll("a[href], button, summary, select, textarea, input:not([type='hidden'])")].filter(shown);
  const small = [];
  for (const control of controls) {
    if (control.matches("a, button")) {
      const named = control.getAttribute("aria-label") || control.getAttribute("aria-labelledby") || control.title ||
        control.textContent.trim() || [...control.querySelectorAll("img[alt], svg [title], svg title")].some((n) => (n.alt || n.textContent).trim());
      if (!named) add("FAIL", `${control.tagName.toLowerCase()} with no name: ${control.outerHTML.slice(0, 80)}`);
    }
    const { width, height } = control.getBoundingClientRect();
    const inSentence = getComputedStyle(control).display === "inline" && control.closest("p, li, dd, address");
    if (width && !inSentence && (width < 48 || height < 48)) small.push({ control, width, height });
  }
  for (const { control, width, height } of small.filter((s) => s.width < 24 || s.height < 24)) {
    add("LOOK", `under 24px, so check the space around it: ${label(control)} ${width.toFixed(1)}x${height.toFixed(1)}`);
  }
  if (small.length) add("GOAL", `${small.length} of ${controls.length} controls are under 48x48px`);

  const extra = document.documentElement.scrollWidth - document.documentElement.clientWidth;
  if (extra > 0) add("FAIL", `the page scrolls sideways by ${extra}px`);
  // The stylesheet hides sideways overflow on <body>, so look for what it hides.
  for (const el of document.querySelectorAll("main *, footer *")) {
    if (!shown(el) || !el.innerText?.trim() || el.children.length) continue;
    const box = el.getBoundingClientRect();
    if (box.width && (box.right > innerWidth + 1 || box.left < -1)) add("LOOK", `text runs past the screen edge: ${label(el)}`);
  }
  return out;
}

// Runs in the page. Describes the focused element and whether focus shows.
function focused() {
  const el = document.activeElement;
  if (!el || el === document.body) return null;
  window.__focusIds ??= new WeakMap();
  window.__focusCount ??= 0;
  if (!window.__focusIds.has(el)) window.__focusIds.set(el, ++window.__focusCount);
  const style = getComputedStyle(el);
  const box = el.getBoundingClientRect();
  return {
    id: window.__focusIds.get(el),
    name: `${el.tagName.toLowerCase()} "${(el.getAttribute("aria-label") || el.textContent || el.title || el.name || "").trim().replace(/\s+/g, " ").slice(0, 40)}"`,
    ring: (style.outlineStyle !== "none" && parseFloat(style.outlineWidth) > 0) || style.boxShadow !== "none",
    seen: box.width > 0 && box.bottom > 0 && box.top < innerHeight && box.right > 0 && box.left < innerWidth,
  };
}

async function walkKeyboard(page) {
  const out = [];
  const visited = new Set();
  // Keys pressed inside an embed (map, Instagram) belong to the other site, so
  // the walk steps over embeds.
  const embeds = await page.evaluate(() => {
    const frames = [...document.querySelectorAll("iframe")];
    frames.forEach((frame) => (frame.tabIndex = -1));
    return frames.map((frame) => frame.title || "no title");
  });
  for (const name of embeds) out.push({ level: "LOOK", text: `embed skipped, test its keyboard use by hand: ${name}` });
  for (let i = 0; i < 400; i++) {
    await page.keyboard.press("Tab");
    await page.waitForTimeout(60);
    const now = await page.evaluate(focused);
    if (!now) break;
    if (visited.has(now.id)) break;
    visited.add(now.id);
    if (!now.seen) out.push({ level: "FAIL", text: `keyboard focus goes off screen: ${now.name}` });
    if (!now.ring) out.push({ level: "FAIL", text: `no visible focus outline: ${now.name}` });
  }
  out.push({ level: "info", text: `Tab reached ${visited.size} controls` });
  return out;
}

const browser = await launch();
let failures = 0;
try {
  for (const path of options.pages) {
    for (const width of options.widths) {
      for (const scheme of options.schemes) {
        const { context, page, problems } = await openPage(browser, options, path, width, scheme);
        const found = await page.evaluate(inspect);
        found.push(...[...new Set(problems)].map((text) => ({ level: "LOOK", text })));
        found.push(...(await walkKeyboard(page)));
        console.log(`\n${path}  ${width}px  ${scheme}`);
        for (const { level, text } of found) console.log(`  ${level}  ${text}`);
        if (options.tree) console.log(await page.locator("body").ariaSnapshot());
        failures += found.filter((item) => item.level === "FAIL").length;
        await context.close();
      }
    }
  }
} finally {
  await browser.close();
}
process.exitCode = failures ? 1 : 0;
