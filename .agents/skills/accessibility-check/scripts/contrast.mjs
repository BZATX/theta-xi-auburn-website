#!/usr/bin/env node
// Measures text contrast against the pixels right next to the letters.
//
//   node contrast.mjs [page ...] [--hover "selector"] [--click "selector"]
//                     [--widths 390,1280] [--schemes light,dark]
//                     [--base http://127.0.0.1:8765] [--all]
//
// The screen is captured twice, with and without the text. Where the two differ
// is a letter, and the text-free picture shows what is behind it. That counts
// photos, veils, glass panels, gradients and text shadows, which a computed
// background-color cannot. Measuring the background "immediately next to the
// letter" is W3C technique G18.
import { launch, openPage, parseArgs } from "./browser.mjs";

const options = parseArgs(process.argv.slice(2), { hover: null, all: false });

// The page background is fixed to the screen, so the same text gets a different
// background as it scrolls. Bigger steps miss the weakest spot.
const SCROLL_STEP = 100;

const HIDE_TEXT = `*, *::before, *::after {
  color: transparent !important;
  -webkit-text-fill-color: transparent !important;
  text-decoration-color: transparent !important;
  caret-color: transparent !important;
  transition: none !important;
}
::placeholder { color: transparent !important; }`;

// Runs in the page. Returns one entry for each line of text on screen.
function readText(only) {
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = 1;
  const pen = canvas.getContext("2d", { willReadFrequently: true });
  const toRgba = (color) => {
    pen.clearRect(0, 0, 1, 1);
    pen.fillStyle = color;
    pen.fillRect(0, 0, 1, 1);
    const [r, g, b, a] = pen.getImageData(0, 0, 1, 1).data;
    return [r, g, b, a / 255];
  };

  // The menu, the back-to-top button and other parts that float over the page,
  // each with the room its shadow takes up.
  const shadowReach = (style) => {
    if (style.boxShadow === "none" || Number(style.opacity) < 0.05) return 0;
    const sizes = style.boxShadow.replace(/\w+\([^)]*\)/g, "").match(/-?[\d.]+px/g).map(parseFloat);
    let reach = 0;
    for (let i = 0; i + 3 < sizes.length; i += 4) {
      const offset = Math.max(Math.abs(sizes[i]), Math.abs(sizes[i + 1]));
      reach = Math.max(reach, offset + sizes[i + 2] + sizes[i + 3]);
    }
    return reach;
  };
  const isFloating = (style) => ["fixed", "sticky"].includes(style.position) && !(Number(style.zIndex) < 0);
  const floating = [];
  for (const el of document.querySelectorAll("body *")) {
    const style = getComputedStyle(el);
    if (!isFloating(style) || !el.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue;
    const box = el.getBoundingClientRect();
    if (!box.width || !box.height) continue;
    const reach = 2 + Math.max(shadowReach(style), shadowReach(getComputedStyle(el, "::before")), shadowReach(getComputedStyle(el, "::after")));
    floating.push({ left: box.left - reach, top: box.top - reach, right: box.right + reach, bottom: box.bottom + reach });
  }

  const pathTo = (el) => {
    const steps = [];
    for (; el && el !== document.body; el = el.parentElement) {
      if (el.id) {
        steps.unshift(`#${el.id}`);
        break;
      }
      steps.unshift([...el.parentElement.children].indexOf(el));
    }
    return steps.join("/");
  };
  const nameOf = (el) => el.tagName.toLowerCase() + (el.classList.length ? `.${[...el.classList].join(".")}` : "");
  const short = (text) => text.trim().replace(/\s+/g, " ").slice(0, 60);

  const root = only ? document.querySelector(only) : document.body;
  if (!root) return [];
  const lines = [];
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const node = walker.currentNode;
    const element = node.parentElement;
    if (!node.textContent.trim() || element.closest("script, style, noscript, svg, :disabled, [aria-disabled='true']")) continue;
    const style = getComputedStyle(element);
    if (style.visibility !== "visible") continue;
    let opacity = 1;
    let gradientText = false;
    let screenReaderOnly = false;
    let floats = false;
    for (let up = element; up; up = up.parentElement) {
      const upStyle = getComputedStyle(up);
      opacity *= Number(upStyle.opacity);
      floats ||= isFloating(upStyle);
      screenReaderOnly ||= upStyle.overflow !== "visible" && up.clientWidth <= 1 && up.clientHeight <= 1;
      gradientText ||= upStyle.backgroundClip === "text" || upStyle.webkitBackgroundClip === "text";
    }
    if (opacity < 0.05 || screenReaderOnly) continue;

    // Links and bold words belong to the paragraph, label or button they sit in.
    let owner = element;
    while (getComputedStyle(owner).display === "inline" && owner !== root && owner.parentElement) owner = owner.parentElement;

    const size = parseFloat(style.fontSize);
    const large = size >= 24 || (size >= 18.5 && Number(style.fontWeight) >= 700);
    const symbol = !/[\p{L}\p{N}]/u.test(node.textContent) && /[\p{S}\u2022\u2039\u203a\u00ab\u00bb]/u.test(node.textContent);
    const [r, g, b, a] = toRgba(style.color);
    const range = document.createRange();
    range.selectNodeContents(node);
    for (const box of range.getClientRects()) {
      const x = Math.max(0, box.left);
      const y = Math.max(0, box.top);
      const right = Math.min(innerWidth, box.right);
      const bottom = Math.min(innerHeight, box.bottom);
      if (box.width < 3 || right - x < 3 || bottom - y < box.height * 0.9) continue;
      // Skip a line that something floats over, or that sits in its shadow. The
      // line is clear at another scroll stop.
      if (!floats && floating.some((f) => x < f.right && right > f.left && y < f.bottom && bottom > f.top)) continue;
      const covered = [0.02, 0.25, 0.5, 0.75, 0.98].some((across) => [0.05, 0.5, 0.95].some((down) => {
        const top = document.elementFromPoint(x + (right - x) * across, y + (bottom - y) * down);
        return top && !element.contains(top) && !top.contains(element);
      }));
      if (covered) continue;
      lines.push({
        x, y, width: right - x, height: bottom - y,
        color: [r, g, b, a * opacity], need: large || symbol ? 3 : 4.5, gradientText,
        path: pathTo(owner), name: nameOf(owner), text: short(symbol ? node.textContent : owner.textContent),
        // The menu and footer are the same on every page.
        shared: Boolean(element.closest(".navbar, .mobile-drawer, .site-footer")),
      });
    }
  }
  return lines;
}

// Runs in a blank page, which has no security policy to block the pictures.
async function compare({ withText, withoutText, lines }) {
  const load = async (picture) => {
    const image = new Image();
    image.src = `data:image/png;base64,${picture}`;
    await image.decode();
    const canvas = document.createElement("canvas");
    canvas.width = image.width;
    canvas.height = image.height;
    const pen = canvas.getContext("2d", { willReadFrequently: true });
    pen.drawImage(image, 0, 0);
    return pen.getImageData(0, 0, image.width, image.height);
  };
  const front = await load(withText);
  const back = await load(withoutText);
  const { width, height } = back;
  const part = (v) => ((v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
  const light = (r, g, b) => 0.2126 * part(r) + 0.7152 * part(g) + 0.0722 * part(b);
  const letter = new Uint8Array(width * height);
  for (let p = 0; p < letter.length; p++) {
    const i = p * 4;
    const change = Math.abs(front.data[i] - back.data[i]) + Math.abs(front.data[i + 1] - back.data[i + 1]) + Math.abs(front.data[i + 2] - back.data[i + 2]);
    if (change > 8) letter[p] = 1;
  }
  // Averages 3x3 pixels, so the page's faint grain doesn't count as a colour.
  const average = (p, n) => {
    let sum = 0;
    for (const row of [p - width, p, p + width]) sum += back.data[(row - 1) * 4 + n] + back.data[row * 4 + n] + back.data[(row + 1) * 4 + n];
    return sum / 9;
  };

  return lines.map((line) => {
    const left = Math.max(1, Math.floor(line.x));
    const right = Math.min(width - 1, Math.ceil(line.x + line.width));
    const top = Math.max(1, Math.floor(line.y));
    const bottom = Math.min(height - 1, Math.ceil(line.y + line.height));
    const [r, g, b, a] = line.color;
    const ratios = [];
    const measure = (nextToLetters) => {
      for (let y = top; y < bottom; y++) {
        for (let x = left; x < right; x++) {
          const p = y * width + x;
          if (nextToLetters && !(letter[p] || letter[p - 1] || letter[p + 1] || letter[p - width] || letter[p + width])) continue;
          const red = average(p, 0);
          const green = average(p, 1);
          const blue = average(p, 2);
          const one = light(r * a + red * (1 - a), g * a + green * (1 - a), b * a + blue * (1 - a));
          const two = light(red, green, blue);
          ratios.push((Math.max(one, two) + 0.05) / (Math.min(one, two) + 0.05));
        }
      }
    };
    measure(true);
    // Text the same colour as its background leaves no letters to find.
    if (ratios.length < 10) measure(false);
    ratios.sort((m, n) => m - n);
    return {
      ...line,
      weakest: ratios[0],
      typical: ratios[Math.floor(ratios.length / 2)],
      share: ratios.filter((ratio) => ratio < line.need).length / ratios.length,
    };
  });
}

// The menu changes colour as the page scrolls, so wait until two readings match.
async function settledText(page, only) {
  let before = await page.evaluate(readText, only);
  for (let i = 0; i < 20; i++) {
    await page.waitForTimeout(60);
    const now = await page.evaluate(readText, only);
    if (JSON.stringify(now) === JSON.stringify(before)) break;
    before = now;
  }
  return before;
}

async function measure(page, blank, only) {
  const shoot = async () => (await page.screenshot({ animations: "disabled", scale: "css" })).toString("base64");
  for (let attempt = 0; ; attempt++) {
    const lines = await settledText(page, only);
    const byHand = lines.filter((line) => line.gradientText);
    const plain = lines.filter((line) => !line.gradientText);
    if (!plain.length) return { results: [], byHand };
    const withText = await shoot();
    const style = await page.addStyleTag({ content: HIDE_TEXT });
    const withoutText = await shoot();
    await style.evaluate(async (node) => {
      node.remove();
      await new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    });
    // If the page moved while the pictures were taken, take them again.
    const same = JSON.stringify(await page.evaluate(readText, only)) === JSON.stringify(lines);
    if (same || attempt === 3) return { results: await blank.evaluate(compare, { withText, withoutText, lines: plain }), byHand };
  }
}

// One entry for each element, however many lines, scroll stops, widths, themes
// and pages it was measured in.
const elements = new Map();
const manual = new Set();

function record({ results, byHand }, path, view) {
  for (const line of byHand) manual.add(`${path}  ${line.name} "${line.text}"`);
  for (const line of results) {
    const key = [line.shared ? "" : path, line.path, line.text, line.need].join("|");
    let entry = elements.get(key);
    if (!entry) {
      entry = { ...line, weakest: Infinity, typical: Infinity, share: 0, pages: new Set(), shortAt: new Set() };
      elements.set(key, entry);
    }
    entry.pages.add(path);
    entry.weakest = Math.min(entry.weakest, line.weakest);
    entry.typical = Math.min(entry.typical, line.typical);
    entry.share = Math.max(entry.share, line.share);
    if (line.weakest < line.need) entry.shortAt.add(view);
  }
}

async function measureView(browser, blank, { path, width, scheme }) {
  const { context, page } = await openPage(browser, options, path, width, scheme);
  let measured = 0;
  const collect = (found) => {
    measured += found.results.length + found.byHand.length;
    record(found, path, `${width}px ${scheme}`);
  };
  if (options.hover) {
    const targets = page.locator(options.hover);
    for (let i = 0; i < (await targets.count()); i++) {
      const target = targets.nth(i);
      if (!(await target.isVisible())) continue;
      await target.hover();
      await target.evaluate((node) => node.setAttribute("data-contrast-target", ""));
      collect(await measure(page, blank, "[data-contrast-target]"));
      await target.evaluate((node) => node.removeAttribute("data-contrast-target"));
    }
  } else {
    for (let y = 0; ; y += SCROLL_STEP) {
      const end = await page.evaluate((top) => {
        scrollTo(0, top);
        return top + innerHeight >= document.documentElement.scrollHeight;
      }, y);
      collect(await measure(page, blank, null));
      if (end || options.click) break;
    }
  }
  await context.close();
  return measured;
}

const views = options.pages.flatMap((path) => options.widths.flatMap((width) => options.schemes.map((scheme) => ({ path, width, scheme }))));
const total = views.length;
const empty = [];
let done = 0;
const browser = await launch();
try {
  // Four views at a time, because each one is captured at every scroll stop.
  await Promise.all(Array.from({ length: 4 }, async () => {
    const blank = await browser.newPage();
    for (let view = views.shift(); view; view = views.shift()) {
      const name = `${view.path} at ${view.width}px ${view.scheme}`;
      if (!(await measureView(browser, blank, view))) empty.push(name);
      console.error(`${++done}/${total}  ${name}`);
    }
  }));
} finally {
  await browser.close();
}
for (const name of empty) console.log(`FAIL  nothing was measured on ${name}. Check the selector.`);

// Rounds down, so 4.496 never reads as a passing 4.50.
const show = (ratio) => (Math.floor(ratio * 100) / 100).toFixed(2);
const all = [...elements.values()].sort((m, n) => m.weakest / m.need - n.weakest / n.need);
const failed = all.filter((entry) => entry.shortAt.size);
console.log(`\n${all.length} elements measured on ${options.pages.length} page(s), ${failed.length} below the limit\n`);
for (const entry of options.all ? all : failed.length ? failed : all.slice(0, 3)) {
  const pages = entry.pages.size > 3 ? `${entry.pages.size} pages` : [...entry.pages].join(", ");
  console.log(`${entry.shortAt.size ? "FAIL" : "ok  "}  weakest ${show(entry.weakest)}  typical ${show(entry.typical)}  needs ${entry.need}  ${pages}  ${entry.name}  "${entry.text}"`);
  if (entry.shortAt.size) console.log(`      at ${[...entry.shortAt].join(", ")}, for up to ${Math.max(1, Math.round(entry.share * 100))}% of a line`);
}
for (const line of manual) console.log(`LOOK  gradient-filled text, check by eye: ${line}`);
process.exitCode = failed.length || empty.length ? 1 : 0;
