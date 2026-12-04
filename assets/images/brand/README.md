# Beta Zeta house marks

Final artwork of the chapter house at 835 W Magnolia Ave. Use the files as they are. Don't redraw them, restyle them, or run them through an optimizer. `scripts/check_site.py` keeps a hash of every file in this folder except this note, and it fails if a mark changes.

Where the live site uses them today. Don't swap these unless the owner asks.

- Navbar, home hero, and About hero: the Theta Xi crest at `assets/images/system/crest traditional.png`, not a house mark.
- Footer: `svg/bz-house-mark-2a-two-tone-seal-dark.svg`.
- Donate header: `svg/bz-house-mark-1a-roofline-wordmark-dark.svg`.
- Parents page: `svg/bz-house-mark-1b-circular-seal-light.svg`, and the dark file when the device is in dark mode.

## Files

- `svg/`: each mark as `-light` (navy on white), `-dark` (white on navy), and `-themable`. The themable file takes colors from CSS only when the SVG is pasted into the page. Used as an image, it shows the light colors.
- `png/`: the same marks at 1×, 2×, and 3×, for email and anywhere SVG isn't supported.
- `icons/`: favicon, home-screen icons, and the link-preview image. The copies the site serves are at the repo root (`favicon.svg`, the png icons, `site.webmanifest`, `og-image.png`).

| Mark | File stem | On the site today |
| --- | --- | --- |
| Roofline wordmark | bz-house-mark-1a-roofline-wordmark | Donate header |
| Circular seal | bz-house-mark-1b-circular-seal | Parents page |
| Two-tone seal | bz-house-mark-2a-two-tone-seal | Footer |
| Vintage stamp | bz-house-mark-2d-vintage-postage-stamp | Not on a page |
| Letterhead | bz-house-mark-2e-letterhead-lockup | Not on a page |

Smallest useful sizes: letterhead 240px wide, seals and stamp 120px, wordmark 180px. Smaller than that, use the favicon.

If a themable file is inlined, the colors are `--bz-ink` #03244D, `--bz-paper` #FFFFFF, `--bz-accent` #DD550C, and `--bz-bite` #EDF2F9 for the stamp perforations. Each SVG already has a title, "Beta Zeta Association of Theta Xi". A mark next to the chapter name should use `alt=""`. A mark that is the only label needs a real alt.

The lettering is shapes, not a font. The files are large because of the house drawing. Don't run SVGO with `removeUselessDefs` or `cleanupIds` changed. The marks use `<symbol>` and `<use>`.
