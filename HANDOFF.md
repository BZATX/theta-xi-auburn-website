# Website handoff: current state

**Last updated: Dec 30, 2026.** Update this file when a publish changes what's
live, what's waiting, or what's open. Dates are US Eastern time. Rules for
any AI tool are in `AGENTS.md`.

## At a glance

- **Backlog fixes pushed to `main` on Oct 21 (evening).** The owner asked
  for all 32 open items in `BACKLOG.md` to be fixed and said "push to main"
  after reviewing screenshots. 30 are fixed (see "Last publish" below); #22
  no longer applies and the owner dropped #26 (see `BACKLOG.md`). The
  later `/admin` removal (`6499e06`, which includes this batch) is live: the
  owner confirmed `/admin` shows "Page not found" on Oct 21. A look over the
  main pages on a phone and a laptop is still worth doing.
- **Who manages the site:** Ben Waters (Alumni Relations governor) and Shaun,
  through AI coding assistants and GitHub. The `/admin` browser editor was
  decommissioned in Oct 2026 (owner, Oct 21), and its files were removed
  from the site in a third publish that evening.
- **Live site:** the label cleanup (`678866c`, PR #9) went live Dec 30, after the
  contrast fixes (`732d70c`, PR #8, with PR #7, stylesheet
  `main.css?v=51`). Anything newer is under "Search and AI fixes" below.
  Before that: Dec 10 alumni year fields (`1052828`, PR #5, v49), Dec 1
  ChatGPT-findings batch, Nov 28 timeline spine (`e61f0c9`, v48), Nov 28
  polish (`1c65147`, v46), Nov 13 polish (`5ee7602`), then Oct 24
  security/privacy. A push that does not change a page, stylesheet,
  script, data file, or image does not publish: Netlify skips it
  (`netlify.toml`). `[skip netlify]` is not required for that, and the
  check rejects that label on a commit that does change the site.
  **Owner follow-up:** the Alumni Inbox Monitor should look for
  `initiationYear` and `graduationYear` instead of a single `year`
  field.
- **Branches:** Netlify's production branch is `main`, and since Oct 21
  GitHub's default branch is `main` too. A GitHub ruleset, "Protect Main"
  (added Oct 21), stops anyone deleting `main` or force-pushing to it;
  normal pushes work as before. Don't rebase or rewrite `main`'s history.
  Claude's working branch is `claude/great-sagan-6b17gi` (its nav-contrast
  site change is now live via the Nov 28 Cursor batch; leftover on that
  branch is mainly `BACKLOG.md` status notes). Other tools use their own
  (`cursor/…`, `grok/…`). Only one tool works on the site at a time.
- **Instagram columns went live** Oct 22, 2026, at 1:49 PM Eastern
  (`main` `e0ce474`, stylesheet `main.css?v=44`). Journal and Brotherhood
  were checked at laptop and phone width. The security policy is still
  enforced, and that check found no violations. Claude's two other
  Instagram layouts were dropped (owner, Oct 22) and deleted from its
  branch.
- **Instagram list went live** Oct 22, 2026, at 2:07 PM Eastern
  (`main` `b82651b`). The initiation post is first on Journal and
  Brotherhood, and the summer rush schedule post is gone.
- **Search and AI fixes** (branch `cursor/ai-search-invisible-fixes-8a30`,
  stylesheet `main.css?v=52`). Pending until this entry is on `main`; once it
  is, they are published. Nothing on the pages looks different.
  - The five notable alumni and the three news posts are now written into
    `pages/alumni.html` and `pages/journal.html`, because most AI tools don't
    run scripts. After editing `data/alumni.json` or `data/journal.json`, run
    `python3 scripts/check_site.py --write-cards`. The check fails if the page
    and the data file don't match. The officer cards work the same way.
  - New titles for Recruitment, Scholarships, Academic Support
    (`scholarship.html`), Alumni and Donate. The Scholarships description now
    gives the two award amounts.
  - `sitemap.xml` has a last-changed date for every page. Change a page's date
    when its content changes.
  - The home page's structured data links to the chapter's AUinvolve page.
- **`www.auburnthetaxi.com` is the primary domain** in Netlify. The owner set it
  on Dec 30, 2026, at about 9:40 PM Eastern. The plain address forwards to it
  (301), and all 17 pages in the sitemap open there. The page tags and sitemap
  already used `www`, so no page changed. This closed backlog #52.
- **Dues in the Rush FAQ** (branch `cursor/rush-faq-dues-8a30`, stylesheet
  `main.css?v=55`). Pending until this entry is on `main`; once it is, it is
  published. "Does rushing cost anything?" gives the 2026 dues and a cost table
  that opens on click. The figures are from Auburn's IFC dues page and need the
  treasurer's OK before publishing. Check them each year.
- **Spring rush, rush chair and service hours** (branch
  `cursor/spring-rush-2027-8a30`, stylesheet `main.css?v=54`). Pending until
  this entry is on `main`; once it is, they are published.
  - **Take these down in February 2027:** Auburn's spring dates, the four
    chapter events and the Instagram link in the "When can I rush?" card
    (`pages/recruitment.html`), and the spring rush post in
    `data/instagram.json`, which shows on Social and Brotherhood. The card's
    `faq-dates` styles in `css/main.css` can go too.
  - The rush contacts are Michael Askew, Recruitment Chairman,
    (205) 601-9385, and Austin Ward, Assistant Recruitment Chairman,
    (513) 704-2130. The email is still the chapter's shared address.
  - **A new exec board is in place. Its names, photos and bios are still to
    come from the owner.** The 2026 board is off the site, and its photos are
    only in git history. Meet the Officers and Home show each position with
    "Coming Soon". To fill one in:
    1. Ask the officer whether his name, photo and bio may go on the site.
    2. Save the photo as a 4:5 JPEG in
       `assets/images/portraits/officers-2027/`.
    3. In `data/members.json`, fill in the fields for his position. Anything
       left blank keeps showing as "Coming Soon" or is left out.
    4. Run `python3 scripts/check_site.py --write-cards` and set new dates for
       Home and Meet the Officers in `sitemap.xml`.
    5. For the group photo, the two `photo-soon` frames in `index.html` and
       `pages/leadership.html` go back to
       `<div class="media-bg" data-bg style="--bg:url('/assets/images/…'); …">`.
       Update the caption, and the line under "The Executive Board".
  - Home shows 587 service hours for 2025-26, from Auburn's Greek Life report
    (485 in fall, 102 in spring). Update it when the next report comes out.
  - The Instagram list stays at four. The Oct 2025 Taxi Bash post came off.
- **Label cleanup went live** Dec 30, 2026, at 9:05 PM Eastern (`678866c`,
  PR #9, one Netlify deploy). It removed seven small labels that
  repeated the heading below them: Home "Visit the House", Why Theta Xi "Why
  Join", Recruitment "Common Questions", Social "Chapter News", History
  "Timeline", Scholarships "Academics First", and Meet the Officers "Chapter
  Officers". No stylesheet change.
- **Contrast fixes went live** Dec 30, 2026, at 8:49 PM Eastern (`732d70c`, PR #8,
  owner's approval, one Netlify deploy, stylesheet `main.css?v=51`). It took
  PR #7 (`6934040`) live too. An assistant checked the live site afterwards:
  every page serves v51, and a sample of the changed text on a phone and a
  laptop, light and dark, reads 4.6:1 or higher.
  - PR #7: 20 small texts and lines over photos now reach 4.5:1. Small gray
    and small blue text is a little stronger on every page, and the Auburn
    sign and tailgate photos are slightly darker.
  - PR #8: see-through buttons on the photo banners turn darker under the
    mouse instead of lighter; the plain Instagram link and the "404" label
    reach 4.5:1; the small "For Families" label above "For Parents" is gone;
    and the skip rule is fixed (next item).
- **Why PR #7 did not publish at first:** not credits. Netlify's message was "Canceled
  build due to no content change", which is what it says when
  `scripts/netlify_ignore.sh` decides to skip. The script gives the right
  answer against every earlier commit on `main`. It only skipped when compared
  with PR #7's own commit or its preview, so Netlify gave it one of those. The
  log doesn't settle which. The script now builds in both cases, and whenever
  the comparison isn't an earlier commit on `main`'s own history. If Netlify
  ever has nothing saved to compare with, a notes-only push will publish too
  and use 15 credits.
- **Alumni year fields pushed to `main` on Dec 10, 2026, about 4:45 PM Eastern**
  (`1052828` from `cursor/alumni-year-fields-aea4`, PR #5, owner's
  "push to main", one Netlify deploy). No stylesheet bump. What it shipped:
  - Update Your Info: Initiation Year and Graduation Year are separate;
    name plus at least one year are required.
  - Privacy page lists both year fields and the same required rule.
  Owner should hard-refresh Update Your Info, and update the Alumni Inbox
  Monitor rules for the new field names.
- **ChatGPT-findings batch pushed to `main` on Dec 1, 2026, about 11:20 AM Eastern**
  (from `cursor/chatgpt-findings-verify-9ec5`, owner's "push to main", one
  Netlify deploy). Stylesheet is now `main.css?v=49`. What it shipped:
  - Page-hero / hero / CTA eyebrow labels over photos (backlog #10):
    near-white; measured min was 1.6:1, now at least 4.8:1 at 390 and
    1280px, light and dark.
  - Explore desktop dropdown: fast Tab enters the menu while it opens
    (no skip to Scholarships).
  - Backlog #3 closed (owner confirmed a Grok bot monitors the alumni
    inbox). Do not reopen unless the owner asks; do not invent process
    details in the website docs.
  Owner should hard-refresh Scholarships and try Tab through Explore on a
  laptop.
- **Backlog #3 closed (Dec 1, 2026).** Owner confirmed a Grok bot monitors
  the alumni inbox. Closed in `BACKLOG.md`. Do not reopen unless the owner
  asks. Do not invent further process details in the website docs.
- **Timeline spine fix pushed to `main` on Nov 28, 2026, about 9:25 PM Eastern**
  (`e61f0c9` from `cursor/timeline-spine-full-42d3`, owner's "push to main",
  one Netlify deploy). Stylesheet was `main.css?v=48` until the Dec 1
  batch. Soft track + progress are real DOM nodes; when every step is
  filled, dark progress matches the soft track bottom (no light stub under
  the last marker).
- **Polish batch pushed to `main` on Nov 28, 2026, about 8:35 PM Eastern**
  (`1c65147` from `cursor/ship-polish-batch-42d3`, owner's "push to main",
  one Netlify deploy). Stylesheet went to `main.css?v=46` (later bumped to
  v48 by the spine fix). What it shipped:
  - Philanthropy Taxi Bash + Habitat photos and Brotherhood gallery open
    the existing full-screen photo viewer.
  - Five heavy hero JPEGs recompressed (~40–45% smaller, same pixels).
  - Menu text over top photos: darker top veil + full white nav text
    (Claude's unpublished nav fix folded in) and narrow-phone logo line.
  - Home crest settle + one-shot Rush button breath (reduced-motion safe).
  - Recruitment + History timeline Option B: soft past fills, one solid
    active step, azure spine, scroll-triggered smooth CSS easing.
  Gallery/news photo fills (items 1–2) still wait on real photos. Owner
  should hard-refresh Home, Philanthropy, Recruitment, Brotherhood, and
  About on a phone and a laptop.
- **Polish pass pushed to `main` on Nov 13, 2026, about 9:20 PM Eastern**
  (`5ee7602`, owner's "push to main", one Netlify deploy). Found by looking
  at every page at phone, tablet and laptop width in light and dark mode.
  Stylesheet was `main.css?v=45` until the Nov 28 batch.
  The owner should check the Philanthropy photos on the live site, plus
  the Instagram posts and maps, which can't be loaded in Claude's cloud
  sessions. `AGENTS.md` now tells every tool to check for stretched photos.
  What it fixed:
  - Philanthropy: the Taxi Bash and Habitat photos were stretched tall
    (a 4:5 photo shown 407 by 1250). They got width and height tags in the
    Oct 21 photo-speed change and nothing kept their shape. `img` now has
    `height: auto`.
  - Footer, every page: the Instagram and Facebook icons sat in the corner
    of their buttons; now centered. The motto's long dash is a comma.
  - Phones: officer and alumni card photos run edge to edge (they were
    inset, with the text indented further), so home page officer names
    fit on one line.
  - Card links ("Learn more", "Explore") line up along the bottom of a row.
  - Home page: two section gaps were 230px where every other gap on the
    site is 115px.
  - Headings, short intros and button labels break into even lines
    (`text-wrap: balance`); the home page label fits on one line on phones.
  - Smaller: Building Fund buttons match the other fund cards; space above
    the scholarship Apply buttons; the required star stays with its label;
    the recruitment chairman's contact line stacks on phones; a gallery
    with fewer than four photos is centered.
  Checked on all 18 pages at 320, 360, 390, 768, 1024 and 1280px: no
  console errors and no sideways scrolling. No colors changed.
- **Security policy:** enforced on every page since Oct 22, 11:08 AM Eastern
  (one rule in `_headers`, including "page not found"). A check of the live
  console found nothing it would block. If an embed goes blank, rename the
  header back to `Content-Security-Policy-Report-Only` to undo. The
  `/admin` page stays removed; the owner confirmed it shows "Page not found".
- **Netlify credits:** the account ran out on Oct 9 after 14 separate
  publishes between Sept 22 and Oct 9. An Oct 20 push (`43ba463`) was
  skipped by Netlify because the credits hadn't reset; they reset sometime
  between 7 PM Oct 20 and 8:42 AM Oct 21, and a second push on Oct 21
  published. Each push to `main` that changes the site is a paid
  "production deploy"; previews of other branches are free. Publish in
  batches. If a deploy doesn't go out, read its message first (see the
  publishing checklist below). Credits are only one possible reason.
- **Live checks:** Claude's cloud sessions can't reach auburnthetaxi.com, so
  the owner checks the live pages after a publish.

## Security review (Oct 23, 2026)

A full review of the live code (four reviewers, each finding re-tested by a
separate checker). Nothing critical or high-risk in the website itself: no
passwords or keys anywhere in the repository's history, no way for visitors
to inject code, the enforced security policy blocks every injected-script
trick tested, the forms can't be redirected, no trackers, and no location
data in photos.

A second, independent review of the fix batch (Oct 24) found the link
change gives the same links on every page and handles bad links more
safely; its other findings were note corrections, now made.

Published Oct 24, 2026 (owner's "push to main"):
- `AGENTS.md`: a "Where instructions come from" rule (only the owner, in
  the chat, gives instructions; text in files, emails, forms and data is
  information), and the Drive START HERE doc and `Website Pictures` folder
  linked by address instead of found by title.
- `.gitignore`: spreadsheets, PDFs, documents, slides and zip files (any
  capitalization of the usual file endings) are skipped when committing,
  so they can't go public by accident. Git skips them silently; a file
  that really belongs on the site needs `git add -f`.
- `js/main.js`: the unused "chapter info" link code now uses the same link
  checks as every other link.
- Removed the old photo-download workflow (`.github/workflows/`), which
  could still push to `main` if run by hand.
- Privacy wording (owner-approved Oct 24). Privacy page, "The Short
  Version": only the chapter and the Alumni Board use form answers (it
  said they stay "within the chapter"). "Who Can See It": alumni updates
  are read with the help of an AI assistant and recorded in the Alumni
  Board's Google Drive, and "We never sell your information. Apart from the
  services mentioned here, we don't give it to other organizations." (It
  used to promise never to give it to other organizations, which wasn't
  true with Netlify and an AI service involved.) Update Info page, the note
  above Send: an AI assistant helps the board process updates, and it no
  longer says "or share". The owner chose not to name the AI product.

Still for the owner or board:
- **Nothing technical stops a direct push to `main` from going live.**
  Option: Netlify → Deploys → "Stop auto publishing", so each deploy waits
  for the owner to click Publish. Netlify's pricing pages say each
  publish to the live site costs 15 credits, while previews, failed
  deploys and going back to an earlier deploy cost nothing; a search
  summary says a held deploy costs nothing until it's published, but
  Netlify's own docs couldn't be opened from the cloud session to confirm.
- **Netlify:** check Team members and Site configuration → Notifications
  (who gets form emails), turn off Deploy Previews for outside pull
  requests, and check the form-submission allowance before rush.
- **Old admin tokens:** probably none exist (the editor never saved a
  change); a quick look at GitHub → Settings → Developer settings → tokens
  settles it.
- **Outside services:** confirm the CauseVox "Give or Pledge" campaign page
  and the two scholarship Google Forms are live and board-owned.

## Last publish: backlog batch (Oct 21, 2026, evening)

`BACKLOG.md` → "Fixed and published" lists each item. In short: faster
photo loading and smaller images; print settings; Windows High Contrast,
keyboard, screen-reader and large-text fixes; menus that open and close
reliably; separate Call and Text links; no-JavaScript menu, footer and
photos; "couldn't load" notes when a data file fails; form autofill and GPA
checks; darker example text in form fields (4.5:1); page titles,
descriptions and link previews; a content security policy (test mode on
public pages); and many fixes to the `/admin` editor, which was retired
soon after (see below).

Versions on the live site: `main.css?v=51` on every page since the Dec 30
contrast publish (v50 was PR #7 and never went out on its own; v49 the Dec 1
ChatGPT-findings publish; v48 the Nov 28 spine fix; v46 the earlier Nov 28
polish; v45 the Nov 13 polish; v44 the Instagram columns on Oct 22).
The next stylesheet change needs 52.

Testing: three rounds of independent checks before publishing (every page at
320 to 1280px, light and dark, JavaScript off, print, large text, keyboard,
the admin editor against a mock of GitHub, and contrast measurements). Most
problems they found were fixed and re-checked; the few small ones left are
"Still" notes in `BACKLOG.md` (#13, #17, #19).

Still to do now that it's pushed:
- The owner checks that Netlify published it (Deploys list) and looks at
  Home, Recruitment, Meet the Officers and Donate on a phone and a laptop.
- Security policy (#30): done Oct 22. Grok checked the live pages' browser
  console and found nothing the test-mode policy would block, so it was
  switched to enforced (see "Security policy" above).

## Previous publish (Oct 21, 2026, morning)

`main` moved from `d496d10` (Oct 9) to `d0ff607`. The site changes:

| Commit | Change |
| --- | --- |
| `70fc306` | Removes the "Welcome, New Associate Members" news post. It used an alumni tailgate photo as a stand-in; there is no photo of the new member class. |
| `837e3c8` | Phone menu: the current page and hovered items are blue instead of bright orange (which failed contrast at about 2.6 to 3:1), and the menu background is a little more solid so the blue passes over dark photos. Officer email links are blue and stay blue on hover. |
| `abcec2c` | Phone menu: the current page's marker bar uses the deeper orange so it stands out (5.1:1 or better). |
| `43ba463` | This file, `CLAUDE.md` (now `AGENTS.md`), corrected `README.md` and `PLAN.md`, and the stylesheet bump to 41 on every page that `837e3c8` and `abcec2c` left out, so visitors get the new menu colors. |

## Publishing checklist

1. The owner confirms the Netlify account has credits.
2. `python3 scripts/check_site.py` passes. If `css/main.css` changed, the
   check also requires the `main.css?v=` number on every page to move.
3. The owner says "push to main". Push once.
4. The owner checks the changed pages on the live site, on a phone and a
   laptop. If the change isn't live, open the deploy in Netlify → Deploys and
   read its message. "Canceled build due to no content change" is the skip
   rule, not credits: ask the assistant to look at `scripts/netlify_ignore.sh`.
   A 2022 answer on Netlify's forum says Trigger deploy runs the same rule, so
   it may be canceled again. If the message is about credits or a paused
   project, sort that out, then use Trigger deploy → Deploy site. Don't push
   again to force it.
5. If a page looks unstyled, refresh once. The stylesheet version number is
   what tells a returning browser to fetch the new file.
6. Update this file.

## Things only a person can do

- **Netlify and domain ownership.** The site was copied into a new
  repository owned by the `BZATX` organization on Sept 22, 2026 (`2f2473c`;
  earlier history is in the old `theta-xi-auburn-website-archive` repo,
  which is private and doesn't affect the site). Per the owner (Oct 23,
  2026): Ben Waters owns the Netlify account, and Shaun owns the
  auburnthetaxi.com domain. Still to set up: a second board member with
  access to each, so the site doesn't depend on one person. The migration
  worklist is in the Drive handoff doc in Alumni Relations / Website &
  Digital Infrastructure, titled "Website Operations & Ownership Handoff -
  Current State".
- **Drive and this repo (owner, Nov 13, 2026).** The board's Drive rules
  were rewritten in late Oct and Nov 2026: the Drive handoff doc is kept
  by the board's Website agent alone, and coding tools don't write to
  Drive (see `AGENTS.md`, "Board records"). This file is the record of
  what's live and what changed. Open: the owner is asking the Website
  agent to take the publish-by-publish history out of the Drive doc so it
  can't go stale. Until that's done, the Drive doc's publish list stops at
  Oct 24 and still shows stylesheet v44.
- **Reunion photos in Drive.** The Board Dashboard asks for Rev's four Oct 3
  reunion photos (posted in the board Slack channel on Oct 9) to be saved in
  Drive under Alumni Relations / Alumni Events & Communications. They can't
  be uploaded through Claude's Drive connector; drag them in by hand.
- Done Oct 21: GitHub's default branch switched to `main`. The owner
  cancelled the planned test rush form.

## Open items and options

Not yet approved; ask the owner before doing these.

- **Form stars:** the required-field stars (\*) on the Rush and Update Info
  forms are still dark orange. They pass contrast, so changing them is only
  a matter of looks. Owner's call.
- **White menu text over top photos:** fixed and published Nov 28
  (`1c65147`, stylesheet v46). Found Oct 10.
- **Old reunion photo:** the photo from the removed reunion banner (in git
  history at `acd6ccf^:assets/images/dynamic/alumni-reunion-beer-hog.jpg`)
  shows a different venue. Drive has a "2024 Birmingham Alumni Reunion"
  folder; if it's that event, it could become a second archive entry.
- **Photo sources:** see PLAN.md (several photos have no recorded source).
- **Older scan items:** the rest of the Oct 1 site scan (partly done items
  and ones waiting on the owner or board) is in `BACKLOG.md`. Those aren't
  approved.

## Decisions already made (don't reopen)

- The `/admin` browser editor is decommissioned (Oct 21, 2026). The site is
  managed by Ben Waters and Shaun through AI coding assistants and GitHub.
- No photo credit for Eric O'Neill's notable-alumni photo (backlog #26,
  dropped by the owner Oct 21, 2026).
- Keep "72+ years". Keep the refounding references as they are; people with
  questions can ask the chapter.
- Don't mention "Auburn first" students or the "Path to the Plains".
- No mention of game results (the 2025 tailgate game was a loss).
- Brothers' campus involvement stays general ("active in organizations
  across campus"), not named groups.
- The privacy page stays general: rush and update submissions are internal
  and never sold. It says an AI assistant helps read alumni updates,
  without naming the product (owner, Oct 24, 2026).
- Buttons use the deep orange (`#b23909` → `#c94a08`). Small text links use
  the `--azure-text` blue. Orange stays on buttons and accents only.
- Scholarship stats on the site are correct as they are.
- Recruitment stats: 97.5% first-year retention (vs 94% for all Auburn
  students) and 82.3% four-year graduation rate, with sources cited on the
  page.
- Reunion date in the archive: Oct 3, 2026 (the banner's date; a Slack
  caption said 10/02).
- The three landing-page redesign concepts (Oct 2026) were turned down; the
  home page stays as it is.

## Oct 21, 2026, 9:11 PM Eastern: smaller photos are live

Published to `main` as `0b4480c` after the owner said "push to main".
Netlify was serving `main.css?v=43` by 9:11 PM Eastern. A phone-width
check of Home, Philanthropy, Parents, Scholarship, Brotherhood, and
Journal found the new smaller photos, no broken images, and the
stylesheet at version 43. On a slow phone the top photo was about 2.7
seconds on Home and 3.6 seconds on Philanthropy.

Phones get a 1200px JPEG for the full-width top photos (house, Auburn
sign, tailgate, Jordan-Hare dusk, Hargis Hall). Laptops keep the 1800px
file. The Taxi Bash top photo already had its own 1080px phone crop, so
that one was left as it is. The three home cards and the tailgate news
cover are about 800px wide. The full-size tailgate photo is still what
opens when someone taps "View photos".

On Philanthropy, Parents, Scholarship, and Brotherhood, photos below the
first screen wait until the top photo has finished. The card fade-in is
0.3 seconds (it was 0.9). People who ask for less motion still see the
cards right away. The Journal and Brotherhood Instagram area holds its
height (four boxes on a phone, two rows on a laptop, each about 600px)
so the page below it doesn't jump when the posts fill in.

Stylesheet is `main.css?v=43` on every page.

## Recent history (Sept 22 to Oct 21, 2026)

- **Sept 22:** site moved into `BZATX/theta-xi-auburn-website` (`2f2473c`);
  Beta Zeta house-mark icons and branding (`0c716eb`).
- **Sept 22 to 23:** top-of-page photo and page "sheet" redesign; menu
  contrast, focus rings and large-text fixes; plain-language pass over all
  copy (`f1c1a8f`).
- **Sept 30:** fact corrections, form message fix (`data-ajax-submit`),
  `_redirects` for old addresses, deeper orange buttons, sourced recruitment
  stats (`8e977c5`, `d723663`).
- **Oct 9:** reunion banner removed (`acd6ccf`); Past Alumni Events archive
  and photo viewer (`931bc76`, `fe65a73`); small links changed to blue
  (`d496d10`). Netlify credits ran out.
- **Oct 9 to 11:** new-member post removed; phone menu and email colors;
  docs refresh and stylesheet v41. Published Oct 21 (the Oct 20 push was
  skipped by Netlify while credits were out).
- **Oct 21:** GitHub default branch set to `main`; `CLAUDE.md` became
  `AGENTS.md` for any AI tool; `BACKLOG.md` added from the Oct 1 scan. The
  owner asked for all 32 open backlog items to be fixed; 30 fixed, tested
  and pushed to `main` that evening (#22 no longer applies; the owner
  dropped #26).

## How to check work

- `python3 scripts/check_site.py` checks links, the sitemap, page structure,
  the security policy, forms, the no-JavaScript menu, photo size, and the
  house-mark files. GitHub runs the same check on pull requests.
- Preview: `python3 -m http.server 8765` from the repo root.
- A person still looks. The script cannot see contrast, sideways scrolling,
  or a stretched photo. Check changed pages at phone and laptop width, in
  light and dark. Measure contrast against the real background, including
  hover and the current page. Details are in `AGENTS.md`.
