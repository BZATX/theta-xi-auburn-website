#!/usr/bin/env node
// Measures text contrast against the pixels that are really behind the text.
//
//   node contrast.mjs [page ...] [--hover "selector"] [--click "selector"]
//                     [--widths 390,1280] [--schemes light,dark]
//                     [--base http://127.0.0.1:8765] [--all]
//
// The text is made see-through, the screen is captured, and the text colour is
// compared with every pixel in the space each line of text covers. That counts
// photos, veils, glass panels, gradients and text shadows, which a computed
// background-color cannot.
import { launch, openPage, parseArgs } from "./browser.mjs";

const options = parseArgs(process.argv.slice(2), { hover: null, all: false });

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
  const floats = (el) => {
    for (; el; el = el.parentElement) if (["fixed", "sticky"].includes(getComputedStyle(el).position)) return true;
    return false;
  };
  const root = only ? document.querySelector(only) : document.body;
  if (!root) return [];
  const lines = [];
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const node = walker.currentNode;
    const element = node.parentElement;
    if (!node.textContent.trim() || element.closest("script, style, noscript, svg, [disabled]")) continue;
    const style = getComputedStyle(element);
    if (style.visibility !== "visible") continue;
    let opacity = 1;
    let gradientText = false;
    let screenReaderOnly = false;
    for (let up = element; up; up = up.parentElement) {
      const upStyle = getComputedStyle(up);
      opacity *= Number(upStyle.opacity);
      screenReaderOnly ||= upStyle.overflow !== "visible" && up.clientWidth <= 1 && up.clientHeight <= 1;
      gradientText ||= upStyle.backgroundClip === "text" || upStyle.webkitBackgroundClip === "text";
    }
    if (opacity < 0.05 || screenReaderOnly) continue;
    const size = parseFloat(style.fontSize);
    const large = size >= 24 || (size >= 18.66 && Number(style.fontWeight) >= 700);
    const [r, g, b, a] = toRgba(style.color);
    const range = document.createRange();
    range.selectNodeContents(node);
    for (const box of range.getClientRects()) {
      const x = Math.max(0, box.left);
      const y = Math.max(0, box.top);
      const right = Math.min(innerWidth, box.right);
      const bottom = Math.min(innerHeight, box.bottom);
      if (box.width < 3 || right - x < 3 || bottom - y < box.height * 0.9) continue;
      // Skip a line that the menu or another floating part covers or touches.
      // The next scroll stop shows it clear.
      const acrossLine = [0.02, 0.25, 0.5, 0.75, 0.98].map((part) => x + (right - x) * part);
      const blocks = (top) => top && !element.contains(top) && !top.contains(element);
      const covered = acrossLine.some((px) =>
        [0.05, 0.5, 0.95].some((part) => blocks(document.elementFromPoint(px, y + (bottom - y) * part))) ||
        [y - 3, bottom + 3].some((py) => {
          const top = document.elementFromPoint(px, py);
          return blocks(top) && floats(top);
        }));
      if (covered) continue;
      const name = element.tagName.toLowerCase() + (element.classList.length ? "." + [...element.classList].join(".") : "");
      lines.push({
        x, y, width: right - x, height: bottom - y,
        color: [r, g, b, a * opacity], need: large ? 3 : 4.5, gradientText,
        name, text: node.textContent.trim().replace(/\s+/g, " ").slice(0, 48),
      });
    }
  }
  return lines;
}

// Runs in a blank page, which has no security policy to block the picture.
async function compare({ picture, lines }) {
  const image = new Image();
  image.src = `data:image/png;base64,${picture}`;
  await image.decode();
  const canvas = document.createElement("canvas");
  canvas.width = image.width;
  canvas.height = image.height;
  const pen = canvas.getContext("2d", { willReadFrequently: true });
  pen.drawImage(image, 0, 0);
  const part = (v) => ((v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
  const light = (r, g, b) => 0.2126 * part(r) + 0.7152 * part(g) + 0.0722 * part(b);
  return lines.map((line) => {
    const { data } = pen.getImageData(Math.floor(line.x), Math.floor(line.y), Math.ceil(line.width), Math.ceil(line.height));
    const [r, g, b, a] = line.color;
    const ratios = [];
    for (let i = 0; i < data.length; i += 4) {
      if (!data[i + 3]) continue;
      const back = [data[i], data[i + 1], data[i + 2]];
      const front = [r, g, b].map((value, n) => value * a + back[n] * (1 - a));
      const one = light(...front);
      const two = light(...back);
      ratios.push((Math.max(one, two) + 0.05) / (Math.min(one, two) + 0.05));
    }
    ratios.sort((m, n) => m - n);
    // The 2nd percentile, so a few stray pixels in a photo don't decide it.
    return { ...line, worst: ratios[Math.floor(ratios.length * 0.02)], middle: ratios[Math.floor(ratios.length / 2)] };
  });
}

// The menu changes colour as the page scrolls, so wait until two readings match.
async function settledText(page, only) {
  let before = await page.evaluate(readText, only);
  for (let i = 0; i < 20; i++) {
    await page.waitForTimeout(80);
    const now = await page.evaluate(readText, only);
    if (JSON.stringify(now) === JSON.stringify(before)) break;
    before = now;
  }
  return before;
}

async function measure(page, blank, only) {
  for (let attempt = 0; ; attempt++) {
    const lines = await settledText(page, only);
    const byHand = lines.filter((line) => line.gradientText);
    const plain = lines.filter((line) => !line.gradientText);
    if (!plain.length) return { results: [], byHand };
    const style = await page.addStyleTag({ content: HIDE_TEXT });
    const picture = (await page.screenshot({ animations: "disabled", scale: "css" })).toString("base64");
    await style.evaluate((node) => node.remove());
    // If the page moved while the picture was taken, take it again.
    const same = JSON.stringify(await settledText(page, only)) === JSON.stringify(lines);
    if (same || attempt === 3) return { results: await blank.evaluate(compare, { picture, lines: plain }), byHand };
  }
}

function keepWorst(found, results) {
  for (const result of results) {
    const key = `${result.name}|${result.text}`;
    if (!found.has(key) || result.worst < found.get(key).worst) found.set(key, result);
  }
}

// Rounds down, so 4.496 never reads as a passing 4.50.
const show = (ratio) => (Math.floor(ratio * 100) / 100).toFixed(2);

const browser = await launch();
let failures = 0;
try {
  const blank = await browser.newPage();
  for (const path of options.pages) {
    for (const width of options.widths) {
      for (const scheme of options.schemes) {
        const { context, page } = await openPage(browser, options, path, width, scheme);
        const found = new Map();
        const manual = new Set();
        const collect = ({ results, byHand }) => {
          keepWorst(found, results);
          byHand.forEach((line) => manual.add(`${line.name} "${line.text}"`));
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
          const step = Math.floor((await page.evaluate(() => innerHeight)) * 0.6);
          for (let y = 0; ; y += step) {
            const end = await page.evaluate((top) => {
              scrollTo(0, top);
              return top + innerHeight >= document.documentElement.scrollHeight;
            }, y);
            collect(await measure(page, blank, null));
            if (end || options.click) break;
          }
        }
        const sorted = [...found.values()].sort((m, n) => m.worst / m.need - n.worst / n.need);
        const failed = sorted.filter((result) => result.worst < result.need);
        failures += failed.length;
        if (!sorted.length) failures += 1;
        console.log(`\n${path}  ${width}px  ${scheme}: ${sorted.length} pieces of text, ${failed.length} below the limit`);
        if (!sorted.length) console.log("  FAIL  nothing was measured. Check the selector.");
        for (const result of options.all ? sorted : failed.length ? failed : sorted.slice(0, 3)) {
          const mark = result.worst < result.need ? "FAIL" : "ok  ";
          console.log(`  ${mark}  worst ${show(result.worst)}  middle ${show(result.middle)}  needs ${result.need}  ${result.name}  "${result.text}"`);
        }
        for (const line of manual) console.log(`  LOOK  gradient-filled text, check by eye: ${line}`);
        await context.close();
      }
    }
  }
} finally {
  await browser.close();
}
process.exitCode = failures ? 1 : 0;
