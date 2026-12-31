#!/usr/bin/env python3
"""Checks the site rules that used to live only in the docs.

Run from anywhere:

    python3 scripts/check_site.py
    python3 scripts/check_site.py --self-test
    python3 scripts/check_site.py --write-cards

The first command checks this repo. The second builds a tiny broken example
for each check and confirms the check reports it. The third copies the
officers, notable alumni and news posts from data/ into their pages. Uses only the Python
standard library.
"""

from __future__ import annotations

import datetime
import hashlib
import html
import json
import os
import posixpath
import re
import struct
import subprocess
import sys
import tempfile
import urllib.parse
import zlib
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOSTS = {"auburnthetaxi.com", "www.auburnthetaxi.com"}
ORIGIN = "https://www.auburnthetaxi.com"
VOID = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
}
SITE_DIRS = {"pages", "css", "js", "data", "assets"}
SITE_ROOT_FILES = {
    "index.html", "404.html", "_headers", "_redirects", "robots.txt",
    "sitemap.xml", "site.webmanifest", "favicon.svg", "favicon.ico",
    "favicon-16.png", "favicon-32.png", "favicon-48.png",
    "apple-touch-icon.png", "icon-192.png", "icon-512.png", "og-image.png",
}
ROOT_SITE_EXTS = {
    ".html", ".css", ".js", ".json", ".png", ".jpg", ".jpeg", ".svg",
    ".gif", ".webp", ".ico", ".webmanifest", ".xml", ".txt",
}
# Photos are resized to at most 1800px on the long side. This one file was
# already wider when the check was added. A new file, or a change to this
# one's size, fails. Shrinking it would change the Donate page, so it is
# left as it is.
KNOWN_OVERSIZE = {
    "assets/images/concepts/Future Concept full.jpg": (1916, 709),
}
BANNED_PHRASES = (
    "thriving",
    "more than just",
    "path to the plains",
    "auburn first",
)
MODEL_NAMES = (
    "chatgpt", "openai", "anthropic", "claude", "gemini", "grok",
    "gpt-3", "gpt-4", "gpt-5",
)
BOARD_SUFFIXES = {
    ".pdf", ".xls", ".xlsx", ".xlsm", ".csv", ".ods", ".odp", ".odt",
    ".doc", ".docx", ".rtf", ".ppt", ".pptx", ".numbers", ".pages",
    ".key", ".zip", ".7z",
}
FRAMEWORK_NAMES = {
    "package.json", "package-lock.json", "yarn.lock", "pnpm-lock.yaml",
    "tsconfig.json", "composer.json", "gemfile", "requirements.txt",
    "cargo.toml", "go.mod",
}
FRAMEWORK_EXTS = {".tsx", ".jsx", ".vue", ".svelte", ".ts"}


def is_site_path(path: str) -> bool:
    path = path.replace("\\", "/").lstrip("./")
    # Notes under assets/ (the house-mark README) are not the site visitors see.
    if path.endswith(".md"):
        return False
    if path in SITE_ROOT_FILES:
        return True
    top = path.split("/", 1)[0]
    if top in SITE_DIRS:
        return True
    if "/" not in path and Path(path).suffix.lower() in ROOT_SITE_EXTS:
        return True
    return False


def git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args],
        cwd=repo,
        check=check,
        text=True,
        capture_output=True,
    )


def html_files(root: Path) -> list[Path]:
    files = []
    index = root / "index.html"
    lost = root / "404.html"
    if index.is_file():
        files.append(index)
    if lost.is_file():
        files.append(lost)
    pages = root / "pages"
    if pages.is_dir():
        files.extend(sorted(p for p in pages.glob("*.html") if p.is_file()))
    return files


def public_pages(root: Path) -> list[Path]:
    return [p for p in html_files(root) if p.name != "404.html"]


def rel(root: Path, path: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


def page_url(repo_path: str) -> str:
    if repo_path in ("index.html", ""):
        return ORIGIN + "/"
    return ORIGIN + "/" + repo_path


def repo_path_for_url(url: str) -> str | None:
    parts = urllib.parse.urlsplit(url)
    host = (parts.hostname or "").lower()
    if host not in HOSTS:
        return None
    path = urllib.parse.unquote(parts.path)
    if path in ("", "/"):
        return "index.html"
    return path.lstrip("/")


class Page(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[str] = []
        self.errors: list[str] = []
        self.doctype = False
        self.lang = ""
        self.charset = False
        self.viewport = False
        self.description = False
        self.robots = ""
        self.title = ""
        self.in_title = False
        self.h1 = 0
        self.ids: list[str] = []
        self.data_root = None
        self.saw_body = False
        self.scripts: list[str | None] = []
        self.script_types: list[str] = []
        self.links: list[tuple[str, str, str]] = []
        self.imgs_missing_alt: list[int] = []
        self.iframes_missing_title: list[int] = []
        self.buttons_missing_type: list[int] = []
        self.refs: list[tuple[str, str, int]] = []
        self.ldjson: list[str] = []
        self._script_type = ""
        self._script_buf: list[str] = []
        self._in_script = False
        self.ns = 0
        self.ns_hrefs: list[str] = []
        self.ns_text: list[str] = []
        self.labels: set[str] = set()
        self.input_ids: list[tuple[str, int]] = []
        self.forms: list[dict] = []
        self._form = None
        self.galleries: list[str] = []
        self.classes_navbar = False

    def handle_decl(self, decl: str) -> None:
        if "doctype" in decl.lower() and "html" in decl.lower():
            self.doctype = True

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        d = {k: ("" if v is None else v) for k, v in attrs}
        line = self.getpos()[0]
        if tag not in VOID:
            self.stack.append(tag)
        if tag == "html":
            self.lang = d.get("lang", "")
        if tag == "body":
            self.saw_body = True
            self.data_root = d.get("data-root")
        if tag == "title":
            self.in_title = True
        if tag == "h1":
            self.h1 += 1
        if "id" in d and d["id"]:
            self.ids.append(d["id"])
        if tag == "meta":
            name = d.get("name", "").lower()
            prop = d.get("property", "").lower()
            if "charset" in d or d.get("http-equiv", "").lower() == "content-type":
                self.charset = True
            if name == "viewport":
                self.viewport = True
            if name == "description" and d.get("content", "").strip():
                self.description = True
            if name == "robots":
                self.robots = d.get("content", "")
            if prop == "og:url":
                self.refs.append(("content", d.get("content", ""), line))
                self.og_url = d.get("content", "")
            if name == "description" or prop.startswith("og:") or name.startswith("twitter:"):
                if d.get("content", "").startswith("http") or d.get("content", "").startswith("/"):
                    self.refs.append(("content", d.get("content", ""), line))
        if tag == "link":
            rels = d.get("rel", "")
            href = d.get("href", "")
            as_ = d.get("as", "")
            self.links.append((rels, href, as_))
            if href:
                self.refs.append(("href", href, line))
        if tag == "script":
            self.scripts.append(d.get("src") or None)
            self.script_types.append(d.get("type", ""))
            self._script_type = d.get("type", "")
            self._in_script = True
            self._script_buf = []
            if d.get("src"):
                self.refs.append(("src", d["src"], line))
        if tag == "img" and "alt" not in d:
            self.imgs_missing_alt.append(line)
        if tag == "iframe" and not d.get("title", "").strip():
            self.iframes_missing_title.append(line)
        if tag == "button" and not d.get("type", "").strip():
            self.buttons_missing_type.append(line)
        if tag == "a" and d.get("href") is not None:
            self.refs.append(("href", d.get("href", ""), line))
            if self.ns:
                self.ns_hrefs.append(d.get("href", ""))
        if tag in ("img", "iframe", "source", "audio", "video") and d.get("src"):
            self.refs.append(("src", d["src"], line))
        for key in ("data-src", "data-src-sm", "data-lightbox-src", "poster"):
            if d.get(key):
                self.refs.append((key, d[key], line))
        if d.get("srcset"):
            self.refs.append(("srcset", d["srcset"], line))
        if d.get("style") and "url" in d["style"]:
            self.refs.append(("style", d["style"], line))
        if tag == "form":
            self._form = {
                "attrs": d, "line": line, "status": False, "names": [],
            }
        elif self._form is not None and tag in ("input", "textarea", "select"):
            if d.get("name"):
                self._form["names"].append(d["name"])
        if self._form is not None and "form-status" in d.get("class", "").split():
            self._form["status"] = True
        if tag == "label" and d.get("for"):
            self.labels.add(d["for"])
        if tag in ("input", "textarea", "select") and d.get("id"):
            self.input_ids.append((d["id"], line))
        if d.get("data-gallery") is not None:
            self.galleries.append(d.get("data-gallery", ""))
        if tag == "noscript":
            self.ns += 1
        classes = d.get("class", "").split()
        if "navbar" in classes:
            self.classes_navbar = True
        if not hasattr(self, "og_url"):
            self.og_url = ""

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self.in_title = False
        if tag == "script" and self._in_script:
            if self._script_type == "application/ld+json":
                self.ldjson.append("".join(self._script_buf))
            self._in_script = False
            self._script_buf = []
        if tag == "noscript" and self.ns:
            self.ns -= 1
        if tag == "form" and self._form is not None:
            self.forms.append(self._form)
            self._form = None
        if tag in VOID:
            return
        if not self.stack:
            self.errors.append(f"extra </{tag}>")
            return
        if self.stack[-1] == tag:
            self.stack.pop()
            return
        if tag in self.stack:
            while self.stack and self.stack[-1] != tag:
                self.errors.append(f"unclosed <{self.stack[-1]}> before </{tag}>")
                self.stack.pop()
            if self.stack:
                self.stack.pop()
        else:
            self.errors.append(f"unexpected </{tag}>")

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag not in VOID and self.stack and self.stack[-1] == tag:
            self.stack.pop()

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title += data
        if self._in_script:
            self._script_buf.append(data)
        if self.ns:
            self.ns_text.append(data)

    def close(self) -> None:
        super().close()
        for tag in self.stack:
            self.errors.append(f"unclosed <{tag}>")


def parse_page(path: Path) -> Page:
    page = Page()
    page.og_url = ""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as err:
        page.errors.append(str(err))
        return page
    page.feed(text)
    page.close()
    return page


def resolve_ref(page: Path, root: Path, raw: str, mode: str) -> tuple[str | None, str | None]:
    """Return (repo-relative file, fragment) or (None, None) if not a local file."""
    raw = (raw or "").strip()
    if not raw or raw.startswith(("#", "mailto:", "tel:", "sms:", "javascript:", "data:")):
        if raw.startswith("#") and not raw.startswith("#/"):
            return None, urllib.parse.unquote(raw[1:])
        return None, None
    parts = urllib.parse.urlsplit(raw)
    if parts.scheme in ("mailto", "tel", "sms", "javascript", "data"):
        return None, None
    fragment = urllib.parse.unquote(parts.fragment) if parts.fragment else None
    if parts.scheme in ("http", "https"):
        host = (parts.hostname or "").lower()
        if host not in HOSTS:
            return None, None
        path = urllib.parse.unquote(parts.path)
        if path in ("", "/"):
            return "index.html", fragment
        return path.lstrip("/"), fragment
    path = urllib.parse.unquote(parts.path)
    if not path:
        return None, fragment
    if mode == "root" or path.startswith("/"):
        rel_path = path.lstrip("/")
    else:
        base = rel(root, page).rsplit("/", 1)[0] if rel(root, page) != page.name and "/" in rel(root, page) else ""
        if page.parent.resolve() == root.resolve():
            base = ""
        joined = posixpath.normpath(posixpath.join(base, path))
        if joined.startswith("../") or joined == "..":
            return None, fragment
        rel_path = "" if joined == "." else joined
    if rel_path in ("", "."):
        rel_path = "index.html"
    return rel_path, fragment


def urls_in_style(style: str) -> list[str]:
    found = []
    for match in re.finditer(r"url\(\s*(['\"]?)(.*?)\1\s*\)", style, re.I):
        found.append(match.group(2).strip())
    return found


def css_urls(text: str) -> list[str]:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return urls_in_style(text)


def strip_js_comments(src: str) -> str:
    out = []
    i = 0
    n = len(src)
    while i < n:
        c = src[i]
        if c == "/" and i + 1 < n and src[i + 1] == "/":
            j = src.find("\n", i)
            i = n if j < 0 else j
            continue
        if c == "/" and i + 1 < n and src[i + 1] == "*":
            j = src.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        if c == "/" and _is_regex_start(src, i):
            i = _skip_regex(src, i)
            continue
        if c in "\"'":
            j = i + 1
            while j < n:
                if src[j] == "\\":
                    j += 2
                    continue
                if src[j] == c:
                    j += 1
                    break
                j += 1
            out.append(src[i:j])
            i = j
            continue
        out.append(c)
        i += 1
    return "".join(out)


def quoted_asset_strings(src: str) -> list[str]:
    src = strip_js_comments(src)
    found = []
    for match in re.finditer(r"""["']([^"'\n]+)["']""", src):
        value = match.group(1)
        if value.startswith(("assets/", "/assets/", "/favicon", "/icon-", "/apple-touch", "/og-image")):
            found.append(value)
        elif re.search(r"\.(?:png|jpe?g|gif|webp|svg|html|css|js)$", value, re.I) and " " not in value[:1]:
            if value.startswith(("pages/", "css/", "js/", "data/", "./", "../", "/")):
                found.append(value)
    return found


def walk_strings(obj, out: list[str]) -> None:
    if isinstance(obj, dict):
        for value in obj.values():
            walk_strings(value, out)
    elif isinstance(obj, list):
        for value in obj:
            walk_strings(value, out)
    elif isinstance(obj, str):
        out.append(obj)


def looks_like_local(value: str) -> bool:
    value = value.strip()
    if not value or value.startswith(("mailto:", "tel:", "sms:", "javascript:", "data:", "#")):
        return False
    if value.startswith(("http://", "https://")):
        host = (urllib.parse.urlsplit(value).hostname or "").lower()
        return host in HOSTS
    if value.startswith(("assets/", "/assets/", "/pages/", "pages/", "css/", "js/", "data/", "./", "../", "/")):
        return True
    return bool(re.search(r"\.(?:html?|png|jpe?g|gif|webp|svg|css|js|json|webmanifest|ico)$", value, re.I))


def file_exists(root: Path, repo_path: str) -> bool:
    if repo_path.endswith("/"):
        repo_path += "index.html"
    target = (root / repo_path).resolve()
    try:
        target.relative_to(root.resolve())
    except ValueError:
        return False
    return target.is_file()


def check_links(root: Path) -> list[str]:
    errors = []
    ids_by_file: dict[str, set[str]] = {}
    pages = {}
    for path in html_files(root):
        page = parse_page(path)
        name = rel(root, path)
        ids_by_file[name] = set(page.ids)
        pages[name] = page
    for name, page in pages.items():
        path = root / name
        for _kind, raw, line in page.refs:
            values = []
            if _kind == "srcset":
                for part in raw.split(","):
                    token = part.strip().split()
                    if token:
                        values.append(token[0])
            elif _kind == "style":
                values.extend(urls_in_style(raw))
            else:
                values.append(raw)
            for value in values:
                if not value or value.startswith(("mailto:", "tel:", "sms:", "javascript:", "data:")):
                    continue
                repo_path, fragment = resolve_ref(path, root, value, "file")
                if repo_path is None and fragment and value.strip().startswith("#"):
                    if fragment not in ids_by_file.get(name, set()):
                        errors.append(f"links: {name}:{line} points at #{fragment}, and that id is not on the page")
                    continue
                if repo_path is None:
                    continue
                if not file_exists(root, repo_path):
                    errors.append(f"links: {name}:{line} missing file {repo_path} (from {value})")
                    continue
                if fragment and fragment not in ids_by_file.get(repo_path, set()):
                    # The target may not have been parsed if it is not HTML.
                    target = root / repo_path
                    if target.suffix.lower() == ".html":
                        target_ids = ids_by_file.get(repo_path)
                        if target_ids is None:
                            target_ids = set(parse_page(target).ids)
                            ids_by_file[repo_path] = target_ids
                        if fragment not in target_ids:
                            errors.append(f"links: {name}:{line} points at {repo_path}#{fragment}, and that id is not on the page")
        for blob in page.ldjson:
            for match in re.finditer(r"https?://[^\"'\s]+", blob):
                repo_path, _fragment = resolve_ref(path, root, match.group(0), "root")
                if repo_path and not file_exists(root, repo_path):
                    errors.append(f"links: {name} structured data missing file {repo_path}")
    css = root / "css" / "main.css"
    if css.is_file():
        for value in css_urls(css.read_text(encoding="utf-8")):
            repo_path, _fragment = resolve_ref(css, root, value, "file")
            if repo_path and not file_exists(root, repo_path):
                errors.append(f"links: css/main.css missing file {repo_path} (from {value})")
    for script in ("js/layout.js", "js/main.js"):
        path = root / script
        if not path.is_file():
            continue
        for value in quoted_asset_strings(path.read_text(encoding="utf-8")):
            mode = "file" if value.startswith((".",)) else "root"
            repo_path, _fragment = resolve_ref(path, root, value, mode)
            if repo_path and not file_exists(root, repo_path):
                errors.append(f"links: {script} missing file {repo_path}")
    for path in list((root / "data").glob("*.json")) if (root / "data").is_dir() else []:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        strings: list[str] = []
        walk_strings(data, strings)
        for value in strings:
            if not looks_like_local(value):
                continue
            repo_path, _fragment = resolve_ref(path, root, value, "root")
            if value.endswith(".html") and "/" not in value and not value.startswith(("/", ".")):
                if value.lower() not in ("index.html", "404.html"):
                    repo_path = "pages/" + value
            if repo_path and not file_exists(root, repo_path):
                errors.append(f"links: {rel(root, path)} missing file {repo_path}")
    for manifest in root.rglob("*.webmanifest"):
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            errors.append(f"links: {rel(root, manifest)} is not valid JSON")
            continue
        strings = []
        walk_strings(data, strings)
        for value in strings:
            if not looks_like_local(value):
                continue
            repo_path, _fragment = resolve_ref(manifest, root, value, "root")
            if repo_path and not file_exists(root, repo_path):
                errors.append(f"links: {rel(root, manifest)} missing file {repo_path}")
    return errors


# Pages that also show content from data/, for "did this page change?".
DATA_PAGES = {
    "data/members.json": ("index.html", "pages/leadership.html"),
    "data/journal.json": ("index.html", "pages/journal.html", "pages/alumni.html"),
    "data/chapter.json": ("index.html",),
    "data/gallery.json": ("pages/brotherhood.html",),
    "data/instagram.json": ("pages/journal.html", "pages/brotherhood.html"),
    "data/alumni.json": ("pages/alumni.html",),
}
# A pull request can sit for a few days between the edit and the publish.
SITEMAP_DATE_SLACK = datetime.timedelta(days=7)


def sitemap_dates(text: str) -> dict[str, str]:
    dates = {}
    for block in re.findall(r"<url>(.*?)</url>", text, re.S):
        loc = re.search(r"<loc>\s*([^<]+?)\s*</loc>", block)
        lastmod = re.search(r"<lastmod>\s*([^<]*?)\s*</lastmod>", block)
        if loc:
            dates[loc.group(1)] = lastmod.group(1) if lastmod else ""
    return dates


def check_sitemap_dates(root: Path, base: str | None = None, today: datetime.date | None = None) -> list[str]:
    errors = []
    sitemap = root / "sitemap.xml"
    if not sitemap.is_file():
        return errors
    today = today or datetime.datetime.now(datetime.timezone.utc).date()
    dates = {}
    for loc, value in sitemap_dates(sitemap.read_text(encoding="utf-8")).items():
        try:
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                raise ValueError
            dates[loc] = datetime.date.fromisoformat(value)
        except ValueError:
            errors.append(f"sitemap: {loc} needs a <lastmod> date like 2026-12-30 (found {value or 'none'})")
            continue
        if dates[loc] > today:
            errors.append(f"sitemap: {loc} says it last changed on {value}, which is in the future")
    if base is None:
        base = os.environ.get("CHECK_BASE", "").strip()
    if not base or set(base) <= {"0"}:
        return errors

    def before(name: str) -> str | None:
        shown = git(root, "show", f"{base}:{name}", check=False)
        return shown.stdout if shown.returncode == 0 else None

    def content(text: str) -> str:
        return re.sub(r"main\.css\?v=\d+", "", text)

    old_dates = sitemap_dates(before("sitemap.xml") or "")
    fed_by_changed_data = set()
    for name, pages in DATA_PAGES.items():
        path = root / name
        old = before(name)
        if old is not None and path.is_file() and path.read_text(encoding="utf-8") != old:
            fed_by_changed_data.update(pages)
    for path in public_pages(root):
        name = rel(root, path)
        loc = page_url(name)
        old = before(name)
        if old is None or loc not in dates or old_dates.get(loc) != dates[loc].isoformat():
            continue
        changed = content(old) != content(path.read_text(encoding="utf-8")) or name in fed_by_changed_data
        if changed and today - dates[loc] > SITEMAP_DATE_SLACK:
            errors.append(f"sitemap: {name} changed, but sitemap.xml still says it last changed on {dates[loc]}. Set its <lastmod> to today's date.")
    return errors


def check_sitemap(root: Path) -> list[str]:
    errors = check_sitemap_dates(root)
    sitemap = root / "sitemap.xml"
    if not sitemap.is_file():
        return ["sitemap: sitemap.xml is missing"]
    text = sitemap.read_text(encoding="utf-8")
    locs = re.findall(r"<loc>\s*([^<]+?)\s*</loc>", text)
    if len(locs) != len(set(locs)):
        errors.append("sitemap: a page is listed more than once")
    expected = {page_url(rel(root, p)): rel(root, p) for p in public_pages(root)}
    found = {}
    for loc in locs:
        repo_path = repo_path_for_url(loc.strip())
        if repo_path is None or loc.strip() != page_url(repo_path):
            errors.append(f"sitemap: {loc.strip()} is not a www.auburnthetaxi.com page address")
            continue
        if not file_exists(root, repo_path):
            errors.append(f"sitemap: {loc.strip()} has no file")
            continue
        found[loc.strip()] = repo_path
    for url, repo_path in expected.items():
        if url not in found:
            errors.append(f"sitemap: {repo_path} is a page but is not in the sitemap")
    for url, repo_path in found.items():
        if repo_path == "404.html" or url not in expected:
            if repo_path == "404.html" or repo_path not in {rel(root, p) for p in public_pages(root)}:
                errors.append(f"sitemap: {url} should not be listed")
    robots = root / "robots.txt"
    if not robots.is_file() or f"Sitemap: {ORIGIN}/sitemap.xml" not in robots.read_text(encoding="utf-8"):
        errors.append("sitemap: robots.txt should point at https://www.auburnthetaxi.com/sitemap.xml")
    for path in public_pages(root):
        page = parse_page(path)
        want = page_url(rel(root, path))
        canonical = ""
        for rels, href, _as in page.links:
            if "canonical" in rels.split():
                canonical = href
        if canonical != want:
            errors.append(f"sitemap: {rel(root, path)} canonical is {canonical or 'missing'}, expected {want}")
        if page.og_url != want:
            errors.append(f"sitemap: {rel(root, path)} preview address is {page.og_url or 'missing'}, expected {want}")
    lost = root / "404.html"
    if lost.is_file():
        page = parse_page(lost)
        if "noindex" not in page.robots.lower():
            errors.append("sitemap: 404.html should say noindex so it stays out of search")
        if page_url("404.html") in locs or f"{ORIGIN}/404.html" in text:
            errors.append("sitemap: 404.html should not be in the sitemap")
    return errors


def stylesheet_versions(root: Path) -> tuple[dict[str, str], list[str]]:
    found = {}
    errors = []
    for path in html_files(root):
        text = path.read_text(encoding="utf-8")
        matches = re.findall(r"main\.css\?v=(\d+)", text)
        if len(matches) != 1:
            errors.append(f"css-version: {rel(root, path)} should link main.css?v= exactly once (found {len(matches)})")
            continue
        found[rel(root, path)] = matches[0]
    versions = set(found.values())
    if len(versions) > 1:
        errors.append("css-version: pages do not all use the same main.css?v= number: " + ", ".join(sorted(versions)))
    return found, errors


def check_css_version(root: Path, base: str | None = None) -> list[str]:
    _found, errors = stylesheet_versions(root)
    css = root / "css" / "main.css"
    if not css.is_file():
        errors.append("css-version: css/main.css is missing")
        return errors
    if base is None:
        base = os.environ.get("CHECK_BASE", "").strip()
    if not base or set(base) <= {"0"}:
        return errors
    show = git(root, "show", f"{base}:css/main.css", check=False)
    if show.returncode != 0:
        return errors
    old_css = show.stdout
    new_css = css.read_text(encoding="utf-8")
    if old_css == new_css:
        return errors
    old_html = git(root, "show", f"{base}:index.html", check=False)
    old_match = re.search(r"main\.css\?v=(\d+)", old_html.stdout or "")
    new_match = re.search(r"main\.css\?v=(\d+)", (root / "index.html").read_text(encoding="utf-8") if (root / "index.html").is_file() else "")
    old_v = old_match.group(1) if old_match else ""
    new_v = new_match.group(1) if new_match else ""
    if old_v and old_v == new_v:
        errors.append(f"css-version: css/main.css changed but every page still says main.css?v={new_v}. Bump that number on every page.")
    return errors


def parse_csp(text: str) -> dict[str, list[str]]:
    match = re.search(r"(?m)^[ \t]*Content-Security-Policy:\s*(.+)$", text)
    if not match:
        return {}
    directives = {}
    for part in match.group(1).split(";"):
        bits = part.split()
        if bits:
            directives[bits[0]] = bits[1:]
    return directives


def host_allowed(sources: list[str], url: str) -> bool:
    parts = urllib.parse.urlsplit(url)
    host = (parts.hostname or "").lower()
    if not host:
        return True
    for src in sources:
        if src in ("'self'", "'unsafe-inline'", "'unsafe-eval'", "'none'", "'strict-dynamic'"):
            continue
        if src == "*":
            return True
        if src.endswith(":") and url.startswith(src):
            return True
        token = src if "://" in src else "https://" + src
        allowed = (urllib.parse.urlsplit(token).hostname or "").lower()
        if allowed and allowed == host:
            return True
    return False


def check_csp(root: Path) -> list[str]:
    errors = []
    headers = root / "_headers"
    if not headers.is_file():
        return ["csp: _headers is missing"]
    text = headers.read_text(encoding="utf-8")
    if not re.search(r"(?m)^[ \t]*Content-Security-Policy:\s*\S", text):
        errors.append("csp: _headers needs an enforced Content-Security-Policy. Report-Only does not block anything.")
    directives = parse_csp(text)
    if not directives:
        return errors

    def sources_for(name: str) -> list[str]:
        if name in directives:
            return directives[name]
        return directives.get("default-src", [])

    if "fonts.googleapis.com" in text and not host_allowed(sources_for("font-src"), "https://fonts.gstatic.com/x"):
        errors.append("csp: Google Fonts CSS is allowed, but font-src does not allow fonts.gstatic.com, so the font files would be blocked")
    for path in html_files(root):
        page = parse_page(path)
        name = rel(root, path)
        for rels, href, _as in page.links:
            if "stylesheet" in rels.split() and href.startswith("http"):
                if not host_allowed(sources_for("style-src"), href):
                    errors.append(f"csp: {name} stylesheet {href} is not allowed by style-src")
        for src in page.scripts:
            if src and src.startswith("http") and not host_allowed(sources_for("script-src"), src):
                errors.append(f"csp: {name} script {src} is not allowed by script-src")
        text_html = path.read_text(encoding="utf-8")
        for match in re.finditer(r"<iframe\b[^>]*\bsrc=[\"']([^\"']+)[\"']", text_html, re.I):
            src = match.group(1)
            if src.startswith("http") and not host_allowed(sources_for("frame-src"), src):
                errors.append(f"csp: {name} frame {src} is not allowed by frame-src")
        for form in page.forms:
            action = form["attrs"].get("action", "")
            if action.startswith("http") and not host_allowed(sources_for("form-action"), action):
                errors.append(f"csp: {name} form posts to {action}, which form-action blocks")
    for script in ("js/main.js", "js/layout.js"):
        path = root / script
        if not path.is_file():
            continue
        body = strip_js_comments(path.read_text(encoding="utf-8"))
        for match in re.finditer(r"https?://[^\"'\s)]+\.js", body):
            url = match.group(0)
            if not host_allowed(sources_for("script-src"), url):
                errors.append(f"csp: {script} loads {url}, which script-src does not allow")
        for match in re.finditer(r"""fetch\(\s*["'](https?://[^"']+)["']""", body):
            url = match.group(1)
            if not host_allowed(sources_for("connect-src"), url):
                errors.append(f"csp: {script} fetches {url}, which connect-src does not allow")
    return errors


def check_redirects(root: Path) -> list[str]:
    errors = []
    path = root / "_redirects"
    if not path.is_file():
        return ["redirects: _redirects is missing"]
    rules = []
    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        raw = line.split("#", 1)[0].strip()
        if not raw:
            continue
        parts = raw.split()
        if len(parts) < 3:
            errors.append(f"redirects: line {line_no} needs a from path, a to path, and 301 or 302")
            continue
        src, dst, status = parts[0], parts[1], parts[2]
        if status not in {"301", "302"}:
            errors.append(f"redirects: line {line_no} status {status} should be 301 or 302")
        rules.append((src, dst, line_no))
    mapping = {src: dst for src, dst, _line in rules}

    def to_file(url_path: str) -> str:
        path_only = urllib.parse.urlsplit(url_path).path
        rel_path = urllib.parse.unquote(path_only).lstrip("/")
        if rel_path in ("",):
            return "index.html"
        return rel_path

    for src, dst, line_no in rules:
        if file_exists(root, to_file(src)):
            errors.append(f"redirects: line {line_no} {src} is also a real file, so the forward is ambiguous")
        seen = []
        cur = src
        final = dst
        while cur in mapping and len(seen) <= len(mapping):
            if cur in seen:
                errors.append(f"redirects: {src} loops")
                final = None
                break
            seen.append(cur)
            final = mapping[cur]
            cur = final
        if final and not file_exists(root, to_file(final)):
            errors.append(f"redirects: line {line_no} sends {src} to {final}, and that page does not exist")
    return errors


def check_forms(root: Path) -> list[str]:
    errors = []
    found = 0
    for path in html_files(root):
        page = parse_page(path)
        for form in page.forms:
            found += 1
            attrs = form["attrs"]
            name = rel(root, path)
            if "data-ajax-submit" not in attrs:
                errors.append(f"forms: {name}:{form['line']} is missing data-ajax-submit, so the thank-you message will not run")
            if attrs.get("method", "").upper() != "POST":
                errors.append(f"forms: {name}:{form['line']} should use method POST")
            if not attrs.get("name", "").strip():
                errors.append(f"forms: {name}:{form['line']} needs a name")
            if not form["status"]:
                errors.append(f"forms: {name}:{form['line']} needs a form-status box so screen readers hear the result")
            honeypot = attrs.get("netlify-honeypot", "")
            if honeypot and honeypot not in form["names"]:
                errors.append(f"forms: {name}:{form['line']} names honeypot {honeypot}, but no field has that name")
            action = attrs.get("action", "")
            if action.startswith("http"):
                host = (urllib.parse.urlsplit(action).hostname or "").lower()
                if host not in HOSTS:
                    errors.append(f"forms: {name}:{form['line']} posts off-site to {action}")
    return errors


def layout_expectations(text: str) -> tuple[set[str], set[str], str]:
    def template(marker: str) -> str:
        start = text.find(marker)
        if start < 0:
            return ""
        tick = text.find("`", start)
        if tick < 0:
            return ""
        i = tick + 1
        while i < len(text):
            if text[i] == "\\":
                i += 2
                continue
            if text[i] == "`":
                return text[tick + 1:i]
            i += 1
        return ""

    nav = template("const nav")
    footer = template("const footer")
    pages = {href for href in re.findall(r'link\("([^"]+)"\)', nav) if href.endswith(".html")}
    pages.add("index.html")
    legal = {href for href in re.findall(r'link\("([^"]+)"\)', footer) if href.endswith(("privacy.html", "accessibility.html"))}
    address = ""
    match = re.search(r"<address>(.*?)</address>", footer, re.S)
    if match:
        address = re.sub(r"<br\s*/?>", "\n", match.group(1), flags=re.I)
        address = re.sub(r"<[^>]+>", " ", address)
    emails = re.findall(r"mailto:([^\"'\s<]+)", footer)
    return pages, legal, address + "\n" + "\n".join(emails)


def check_noscript(root: Path) -> list[str]:
    errors = []
    layout = root / "js" / "layout.js"
    if not layout.is_file():
        return ["noscript: js/layout.js is missing"]
    pages, legal, footer_text = layout_expectations(layout.read_text(encoding="utf-8"))
    if not pages:
        errors.append("noscript: could not read the nav links from js/layout.js")
    for path in html_files(root):
        page = parse_page(path)
        name = rel(root, path)
        have = set()
        for href in page.ns_hrefs:
            repo_path, _fragment = resolve_ref(path, root, href, "file")
            if repo_path:
                have.add(repo_path)
            elif href.strip() in ("/", "./", "../", ""):
                have.add("index.html")
        missing = sorted(pages - have)
        if missing:
            errors.append(f"noscript: {name} menu is missing {', '.join(missing)}")
        missing_legal = sorted(legal - have)
        if missing_legal:
            errors.append(f"noscript: {name} footer is missing {', '.join(missing_legal)}")
        blob = " ".join(page.ns_text)
        for line in footer_text.splitlines():
            bit = " ".join(line.split())
            if bit and bit not in " ".join(blob.split()) and bit not in "".join(page.ns_hrefs):
                errors.append(f"noscript: {name} footer should include {bit}")
    return errors


def check_html(root: Path) -> list[str]:
    errors = []
    for path in html_files(root):
        page = parse_page(path)
        name = rel(root, path)
        if not page.doctype:
            errors.append(f"html: {name} needs <!DOCTYPE html> at the top")
        if page.lang.lower() != "en":
            errors.append(f"html: {name} needs <html lang=\"en\">")
        if not page.charset:
            errors.append(f"html: {name} needs a charset")
        if not page.viewport:
            errors.append(f"html: {name} needs a viewport meta tag")
        if not page.title.strip():
            errors.append(f"html: {name} needs a title")
        if name != "404.html" and not page.description:
            errors.append(f"html: {name} needs a meta description")
        if page.h1 != 1:
            errors.append(f"html: {name} should have exactly one h1 (found {page.h1})")
        for line in page.imgs_missing_alt:
            errors.append(f"html: {name}:{line} an image is missing alt (use alt=\"\" if the caption is next to it)")
        for line in page.iframes_missing_title:
            errors.append(f"html: {name}:{line} a frame is missing a title")
        for line in page.buttons_missing_type:
            errors.append(f"html: {name}:{line} a button is missing type")
        dupes = sorted({item for item in page.ids if page.ids.count(item) > 1})
        for item in dupes:
            errors.append(f"html: {name} id {item} is used more than once")
        for err in page.errors:
            errors.append(f"html: {name} {err}")
        for input_id, line in page.input_ids:
            if input_id not in page.labels:
                errors.append(f"html: {name}:{line} field {input_id} has no label")
        if page.classes_navbar:
            errors.append(f"html: {name} has a navbar class. The menu lives in js/layout.js. Pages only keep the noscript menu.")
        expect_root = {"index.html": "", "404.html": "/"}.get(name, "../")
        if page.data_root != expect_root:
            errors.append(f"html: {name} data-root should be {expect_root!r}")
        if "site-nav" not in page.ids or "site-footer" not in page.ids:
            errors.append(f"html: {name} needs id site-nav and id site-footer")
        srcs = [src for src in page.scripts if src]
        if not any(src.endswith("js/layout.js") or src.endswith("/layout.js") for src in srcs):
            errors.append(f"html: {name} should load js/layout.js")
        if not any(src.endswith("js/main.js") or src.endswith("/main.js") for src in srcs):
            errors.append(f"html: {name} should load js/main.js")
        extra = [src for src in srcs if not src.endswith(("layout.js", "main.js"))]
        if extra:
            errors.append(f"html: {name} loads an extra script: {', '.join(extra)}")
        if any(page.scripts[i] is None and page.script_types[i] not in ("application/ld+json",) for i in range(len(page.scripts))):
            errors.append(f"html: {name} has an inline script. Keep behavior in js/main.js.")
        preloads = [href for rels, href, as_ in page.links if "preload" in rels.split() and as_ == "image"]
        if not preloads:
            errors.append(f"html: {name} should preload its top photo")
        if name == "404.html" and "noindex" not in page.robots.lower():
            errors.append("html: 404.html should say noindex")
    return errors


def check_json(root: Path) -> list[str]:
    errors = []
    data = root / "data"
    if not data.is_dir():
        return ["json: data/ is missing"]
    galleries = []
    for path in html_files(root):
        galleries.extend(parse_page(path).galleries)
    gallery_filters = {item for item in galleries if item}

    def load(name: str):
        path = data / name
        try:
            return json.loads(path.read_text(encoding="utf-8")), path
        except FileNotFoundError:
            errors.append(f"json: data/{name} is missing")
        except json.JSONDecodeError as err:
            errors.append(f"json: data/{name} is not valid JSON ({err})")
        return None, data / name

    members, _path = load("members.json")
    if isinstance(members, dict):
        for i, member in enumerate(members.get("members") or []):
            # A blank name, photo or bio shows as "Coming Soon".
            if not str(member.get("role", "")).strip():
                errors.append(f"json: data/members.json member {i + 1} needs role")
            photo = str(member.get("photo", ""))
            if photo and not re.search(r"\.(?:jpe?g|png|webp|gif|svg)$", photo, re.I):
                errors.append(f"json: data/members.json photo for {member.get('name', i)} is not an image path")
    journal, _path = load("journal.json")
    if isinstance(journal, dict):
        for i, post in enumerate(journal.get("posts") or []):
            if not str(post.get("title", "")).strip():
                errors.append(f"json: data/journal.json post {i + 1} needs a title")
            date = str(post.get("date", ""))
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
                errors.append(f"json: data/journal.json post {i + 1} date should be YYYY-MM-DD")
            for key in ("cover",):
                photo = str(post.get(key, "")).strip()
                if photo and not re.search(r"\.(?:jpe?g|png|webp|gif|svg)$", photo, re.I):
                    errors.append(f"json: data/journal.json {key} is not an image path")
            for photo in post.get("photos") or []:
                if not re.search(r"\.(?:jpe?g|png|webp|gif|svg)$", str(photo), re.I):
                    errors.append(f"json: data/journal.json photo {photo} is not an image path")
            link = str(post.get("link", "")).strip()
            if link.lower().startswith("javascript:"):
                errors.append("json: data/journal.json has a javascript: link")
    alumni, _path = load("alumni.json")
    if isinstance(alumni, dict):
        for i, person in enumerate(alumni.get("alumni") or []):
            if not str(person.get("name", "")).strip() or not str(person.get("photo", "")).strip():
                errors.append(f"json: data/alumni.json card {i + 1} needs a name and a photo")
            link = str(person.get("link", "")).strip()
            if link.lower().startswith("javascript:"):
                errors.append("json: data/alumni.json has a javascript: link")
    gallery, _path = load("gallery.json")
    if isinstance(gallery, dict):
        for i, photo in enumerate(gallery.get("photos") or []):
            category = str(photo.get("category", "")).strip()
            if category not in gallery_filters:
                errors.append(
                    f"json: data/gallery.json photo {i + 1} is category {category or '(blank)'}. "
                    "No page shows that category, so the photo would never appear."
                )
    chapter, _path = load("chapter.json")
    if isinstance(chapter, dict):
        stats = chapter.get("stats") or {}
        for key in ("founded", "yearsAtAuburn", "activeBrothers", "serviceHours"):
            if not isinstance(stats.get(key), (int, float)):
                errors.append(f"json: data/chapter.json stats.{key} should be a number")
    instagram, _path = load("instagram.json")
    if isinstance(instagram, dict):
        for url in instagram.get("posts") or []:
            if not re.fullmatch(r"https://(www\.)?instagram\.com/\S+", str(url)):
                errors.append(f"json: data/instagram.json post is not an Instagram address: {url}")
    return errors


# The officers, notable alumni and news posts are written into their pages as well as
# read from data/, because most search and AI tools don't run scripts. These
# follow the card templates in js/main.js, which leaves matching cards alone.
CARD_PAGES = {
    "index.html": ('data-members="4"', "data/members.json"),
    "pages/leadership.html": ("data-members", "data/members.json"),
    "pages/alumni.html": ("data-alumni", "data/alumni.json"),
    "pages/journal.html": ("data-journal", "data/journal.json"),
}
WRITE_CARDS = "python3 scripts/check_site.py --write-cards"


def _card_photo(value: object) -> str:
    path = str(value or "").strip()
    if not path:
        return ""
    if not re.match(r"[a-z][a-z0-9+.-]*:|/", path, re.I):
        path = "/" + path
    url = urllib.parse.quote(path, safe="/:?#[]@!$&*+,;=%~")
    return f""" data-bg style="--bg:url('{html.escape(url)}')\""""


def _card_link(value: object, label: str) -> str:
    link = str(value or "").strip()
    if not link:
        return ""
    if re.match(r"https?://", link, re.I):
        attrs = f'href="{html.escape(link)}" target="_blank" rel="noopener"'
    elif re.fullmatch(r"[\w-]+\.html(?:#[\w-]+)?", link):
        attrs = f'href="../pages/{html.escape(link)}"'
    else:
        raise ValueError(f"the link {link!r} should be a full https:// address or a page such as update-info.html")
    return f'<a class="card-link" {attrs}>{html.escape(label, quote=False)} <span class="arrow">&rarr;</span></a>'


def _phone_links(value: object) -> str:
    number = html.escape(str(value))
    digits = re.sub(r"\D", "", str(value))
    digits = digits[1:] if len(digits) == 11 and digits[0] == "1" else digits
    return (
        f'<p class="member-contact member-phone"><a href="tel:+1{digits}" aria-label="Call {number}">Call</a> or '
        f'<a href="sms:+1{digits}" aria-label="Text {number}">text</a> <span style="display:inline-block">{number}</span></p>'
    )


def _member_card(member: dict, i: int) -> list[str]:
    def text(key: str) -> str:
        return html.escape(str(member.get(key) or ""), quote=False)
    photo = _card_photo(member.get("photo"))
    name, role, email = text("name"), text("role"), html.escape(str(member.get("email") or ""))
    meta = " · ".join(part for part in (text("major"), text("hometown")) if part)
    bio = text("bio") or (f"{'Bio' if photo else 'Photo and bio'} coming soon." if name else "")
    return [
        f'<article class="glass-card member-card reveal d{i % 4 + 1}">',
        f'  <div class="member-photo{"" if photo else " photo-soon"}"{photo}></div>',
        '  <div class="member-body">',
        f'    <h3>{name or role}</h3>',
        f'    <span class="member-role">{role if name else "Coming Soon"}</span>',
        f'    <p class="member-meta">{meta}</p>' if meta else "",
        f'    <p class="member-bio">{bio}</p>' if bio else "",
        f'    <a class="member-contact" href="mailto:{email}">{email}</a>' if email else "",
        "    " + _phone_links(member["phone"]) if member.get("phone") else "",
        "  </div>",
        "</article>",
    ]


def _alumni_card(person: dict, i: int) -> list[str]:
    def text(key: str) -> str:
        return html.escape(str(person.get(key) or ""), quote=False)
    return [
        f'<article class="glass-card alumni-card reveal d{i % 3 + 1}">',
        f'  <div class="alumni-photo"{_card_photo(person.get("photo"))}></div>',
        '  <div class="alumni-body">',
        f'    <h3>{text("name")}</h3>',
        f'    <span class="member-role">{text("role")}</span>',
        f'    <p>{text("bio")}</p>',
        "    " + _card_link(person.get("link"), str(person.get("linkLabel") or "Learn more")),
        "  </div>",
        "</article>",
    ]


def _journal_card(post: dict, i: int) -> list[str]:
    def text(key: str) -> str:
        return html.escape(str(post.get(key) or ""), quote=False)
    photos = [p for p in post.get("photos") or [] if str(p or "").strip()]
    cover = _card_photo(post.get("cover"))
    day = datetime.date.fromisoformat(str(post.get("date")))
    button = (
        f'<button type="button" class="card-link journal-photos-btn" data-post="{i}">'
        f'View photos ({len(photos)}) <span class="arrow">&rarr;</span></button>'
    )
    return [
        f'<article class="glass-card journal-card reveal d{i % 3 + 1}">',
        f'  <div class="journal-cover{" has-photos" if photos else ""}"{cover}></div>' if cover else "",
        '  <div class="journal-body">',
        f'    <span class="journal-date">{day:%B} {day.day}, {day.year}</span>',
        f'    <h3>{text("title")}</h3>',
        f'    <span class="journal-place">{text("location")}</span>' if text("location") else "",
        f'    <p>{text("excerpt")}</p>',
        "    " + button if photos else "",
        "    " + _card_link(post.get("link"), "Read more"),
        "  </div>",
        "</article>",
    ]


def cards_html(root: Path, page: str) -> str:
    data = json.loads((root / CARD_PAGES[page][1]).read_text(encoding="utf-8"))
    if CARD_PAGES[page][1] == "data/members.json":
        limit = re.search(r'"(\d+)"', CARD_PAGES[page][0])
        members = data["members"][: int(limit.group(1)) if limit else None]
        cards = [_member_card(member, i) for i, member in enumerate(members)]
    elif page == "pages/alumni.html":
        cards = [_alumni_card(person, i) for i, person in enumerate(data["alumni"])]
    else:
        posts = sorted(data["posts"], key=lambda post: str(post.get("date")), reverse=True)
        cards = [_journal_card(post, i) for i, post in enumerate(posts)]
    lines = [" " * 10 + line for card in cards for line in card if line.strip()]
    return "\n" + "\n".join(lines) + "\n" + " " * 8


def _with_cards(root: Path, page: str) -> tuple[str, str]:
    """Return the page as it is, and as it should be."""
    text = (root / page).read_text(encoding="utf-8")
    pattern = rf'(<div class="[^"]*" {CARD_PAGES[page][0]}>)(?:\s*<article\b.*?</article>)*\s*(</div>)'
    cards = cards_html(root, page)
    filled, count = re.subn(pattern, lambda m: m.group(1) + cards + m.group(2), text, flags=re.S)
    if count != 1:
        raise ValueError(f"expected one empty or filled {CARD_PAGES[page][0]} box, found {count}")
    return text, filled


def check_cards(root: Path) -> list[str]:
    errors = []
    for page, (_box, data) in CARD_PAGES.items():
        try:
            text, filled = _with_cards(root, page)
        except (OSError, ValueError, KeyError, TypeError) as err:
            errors.append(f"cards: could not compare {page} with {data}: {err}")
            continue
        if text != filled:
            errors.append(f"cards: {page} does not match {data}. Run {WRITE_CARDS} to copy the data into the page.")
    return errors


def write_cards(root: Path) -> None:
    for page in CARD_PAGES:
        text, filled = _with_cards(root, page)
        if text != filled:
            (root / page).write_text(filled, encoding="utf-8")
        print(f"{'Updated' if text != filled else 'Already matches'}: {page}")


def _prev_nonspace(src: str, i: int) -> str:
    j = i - 1
    while j >= 0 and src[j] in " \t\n\r":
        j -= 1
    return src[j] if j >= 0 else ""


def _is_regex_start(src: str, i: int) -> bool:
    prev = _prev_nonspace(src, i)
    if prev in "([{:;,=!?&|~^+-":
        return True
    j = i - 1
    while j >= 0 and src[j] in " \t\n\r":
        j -= 1
    k = j
    while k >= 0 and (src[k].isalnum() or src[k] in "_$"):
        k -= 1
    word = src[k + 1:j + 1]
    return word in {
        "return", "case", "throw", "typeof", "delete", "void", "in", "of",
        "yield", "await", "else", "do",
    }


def _skip_regex(src: str, i: int) -> int:
    """i points at the opening slash of a regular expression."""
    i += 1
    in_class = False
    while i < len(src):
        c = src[i]
        if c == "\\":
            i += 2
            continue
        if c == "[" and not in_class:
            in_class = True
        elif c == "]" and in_class:
            in_class = False
        elif c == "/" and not in_class:
            i += 1
            while i < len(src) and src[i].isalpha():
                i += 1
            return i
        elif c == "\n":
            return i
        i += 1
    return i


def _skip_string(src: str, i: int) -> int:
    quote = src[i]
    i += 1
    while i < len(src):
        if src[i] == "\\":
            i += 2
            continue
        if src[i] == quote:
            return i + 1
        i += 1
    return i


def html_template_expressions(src: str) -> list[str]:
    found: list[str] = []

    def parse_template(i: int) -> int:
        i += 1
        parts: list[str] = []
        local: list[str] = []
        while i < len(src):
            if src[i] == "\\":
                parts.append(src[i:i + 2])
                i += 2
                continue
            if src[i] == "`":
                if "<" in "".join(parts):
                    found.extend(local)
                return i + 1
            if src[i] == "$" and i + 1 < len(src) and src[i + 1] == "{":
                expr, i = parse_expr(i + 2)
                local.append(expr)
                continue
            parts.append(src[i])
            i += 1
        return i

    def parse_expr(i: int) -> tuple[str, int]:
        start = i
        depth = 1
        while i < len(src):
            c = src[i]
            if c == "/" and i + 1 < len(src) and src[i + 1] == "/":
                j = src.find("\n", i)
                i = len(src) if j < 0 else j
                continue
            if c == "/" and i + 1 < len(src) and src[i + 1] == "*":
                j = src.find("*/", i + 2)
                i = len(src) if j < 0 else j + 2
                continue
            if c == "/" and _is_regex_start(src, i):
                i = _skip_regex(src, i)
                continue
            if c in "\"'":
                i = _skip_string(src, i)
                continue
            if c == "`":
                i = parse_template(i)
                continue
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    return src[start:i], i + 1
            i += 1
        return src[start:], i

    i = 0
    while i < len(src):
        c = src[i]
        if c == "/" and i + 1 < len(src) and src[i + 1] == "/":
            j = src.find("\n", i)
            i = len(src) if j < 0 else j
            continue
        if c == "/" and i + 1 < len(src) and src[i + 1] == "*":
            j = src.find("*/", i + 2)
            i = len(src) if j < 0 else j + 2
            continue
        if c == "/" and _is_regex_start(src, i):
            i = _skip_regex(src, i)
            continue
        if c in "\"'":
            i = _skip_string(src, i)
            continue
        if c == "`":
            i = parse_template(i)
            continue
        i += 1
    return found


def _strip_nested(expr: str) -> str:
    out = []
    i = 0
    while i < len(expr):
        c = expr[i]
        if c in "\"'":
            j = _skip_string(expr, i)
            out.append('""')
            i = j
            continue
        if c == "`":
            depth_expr = 0
            i += 1
            while i < len(expr):
                if expr[i] == "\\":
                    i += 2
                    continue
                if expr[i] == "`" and depth_expr == 0:
                    i += 1
                    break
                if expr[i] == "$" and i + 1 < len(expr) and expr[i + 1] == "{":
                    depth_expr += 1
                    i += 2
                    continue
                if expr[i] == "}" and depth_expr:
                    depth_expr -= 1
                i += 1
            out.append('""')
            continue
        out.append(c)
        i += 1
    return "".join(out)


def _strip_calls(code: str, names: tuple[str, ...]) -> str:
    pattern = re.compile(r"\b(?:" + "|".join(names) + r")\s*\(")
    while True:
        match = pattern.search(code)
        if not match:
            return code
        i = match.end() - 1
        depth = 0
        k = i
        while k < len(code):
            if code[k] == "(":
                depth += 1
            elif code[k] == ")":
                depth -= 1
                if depth == 0:
                    k += 1
                    break
            k += 1
        code = code[:match.start()] + '""' + code[k:]


def unsafe_members(expr: str) -> list[str]:
    code = _strip_calls(_strip_nested(expr), ("esc", "linkHtml", "phoneLinks", "bgImage", "mailLink"))
    bad = []
    for match in re.finditer(r"\b([A-Za-z_$][\w$]*)\s*\.\s*([A-Za-z_$][\w$]*)", code):
        prop = match.group(2)
        if prop == "length":
            continue
        after = code[match.end():].lstrip()
        if after.startswith(("?", "||", "&&")):
            continue
        bad.append(match.group(0).replace(" ", ""))
    return bad


def check_escape(root: Path) -> list[str]:
    errors = []
    path = root / "js" / "main.js"
    if not path.is_file():
        return ["escape: js/main.js is missing"]
    text = path.read_text(encoding="utf-8")
    start = text.find("const esc")
    window = text[start:start + 500] if start >= 0 else ""
    for needle in (".replace(/&/g", ".replace(/</g", ".replace(/>/g", '.replace(/"/g', ".replace(/'/g"):
        if needle not in window:
            errors.append(f"escape: esc() in js/main.js no longer replaces {needle}")
            break
    for expr in html_template_expressions(text):
        bad = unsafe_members(expr)
        if bad:
            snippet = " ".join(expr.split())
            if len(snippet) > 80:
                snippet = snippet[:77] + "..."
            errors.append(f"escape: put this through esc() before it goes into HTML: {', '.join(bad)} in ${{{snippet}}}")
    return errors


def image_size(path: Path) -> tuple[int, int] | None:
    data = path.read_bytes()
    suffix = path.suffix.lower()
    if suffix == ".png" and data.startswith(b"\x89PNG\r\n\x1a\n"):
        if data[12:16] != b"IHDR":
            return None
        width, height = struct.unpack(">II", data[16:24])
        return width, height
    if suffix in {".jpg", ".jpeg"} and data.startswith(b"\xff\xd8"):
        i = 2
        while i < len(data) - 8:
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            if marker in (0xD8, 0xD9) or marker == 0x01 or 0xD0 <= marker <= 0xD7:
                i += 2
                continue
            if i + 4 > len(data):
                break
            seglen = struct.unpack(">H", data[i + 2:i + 4])[0]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                height, width = struct.unpack(">HH", data[i + 5:i + 9])
                return width, height
            i += 2 + seglen
        return None
    if suffix == ".gif" and data.startswith((b"GIF87a", b"GIF89a")) and len(data) >= 10:
        width, height = struct.unpack("<HH", data[6:10])
        return width, height
    return None


def check_images(root: Path) -> list[str]:
    errors = []
    folder = root / "assets" / "images"
    if not folder.is_dir():
        return errors
    for path in folder.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in {".jpg", ".jpeg", ".png", ".gif", ".webp"}:
            continue
        name = rel(root, path)
        size = image_size(path)
        if size is None:
            errors.append(f"images: could not read the pixel size of {name}")
            continue
        long_side = max(size)
        if long_side <= 1800:
            continue
        if KNOWN_OVERSIZE.get(name) == size:
            continue
        errors.append(f"images: {name} is {size[0]} by {size[1]}. Photos are kept to 1800 pixels on the long side.")
    return errors


def check_copy(root: Path) -> list[str]:
    errors = []
    files = list(html_files(root))
    data = root / "data"
    if data.is_dir():
        files.extend(sorted(data.glob("*.json")))
    for path in files:
        text = path.read_text(encoding="utf-8")
        folded = text.casefold()
        name = rel(root, path)
        if "\u2014" in text or "&mdash;" in folded or "&#8212;" in folded or "&#x2014;" in folded:
            errors.append(f"copy: {name} has an em dash. Use a period, a comma, or a colon.")
        for phrase in BANNED_PHRASES:
            if phrase in folded:
                errors.append(f"copy: {name} contains {phrase!r}")
        for name_token in MODEL_NAMES:
            if re.search(r"\b" + re.escape(name_token) + r"\b", folded):
                errors.append(f"copy: {name} names an AI model ({name_token}). Leave model names out of the site.")
    return errors


def check_framework(root: Path) -> list[str]:
    errors = []
    for path in root.rglob("*"):
        if not path.is_file():
            if path.name == "node_modules":
                errors.append("framework: node_modules should not be in the site")
            continue
        try:
            path.relative_to(root / ".git")
            continue
        except ValueError:
            pass
        if path.name.lower() in FRAMEWORK_NAMES:
            errors.append(f"framework: {rel(root, path)} does not belong on this plain HTML site")
        if path.suffix.lower() in FRAMEWORK_EXTS:
            errors.append(f"framework: {rel(root, path)} does not belong on this plain HTML site")
    return errors


def check_board_files(root: Path) -> list[str]:
    errors = []
    if not (root / ".git").is_dir():
        return errors
    listed = git(root, "ls-files", check=False)
    if listed.returncode != 0:
        return errors
    key_needle = "-----BEGIN " + "PRIVATE KEY-----"
    for name in listed.stdout.splitlines():
        suffix = Path(name).suffix.lower()
        base = Path(name).name
        if suffix in BOARD_SUFFIXES or base == ".env" or base.startswith(".env."):
            errors.append(f"secrets: {name} is a board or secret file and must not be committed")
            continue
        if suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".zip", ".pdf"}:
            continue
        file_path = root / name
        if not file_path.is_file() or file_path.stat().st_size > 1_000_000:
            continue
        try:
            text = file_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if key_needle in text:
            errors.append(f"secrets: {name} contains a private key")
    return errors


def check_workflows(root: Path) -> list[str]:
    errors = []
    folder = root / ".github" / "workflows"
    if not folder.is_dir():
        return errors
    for path in sorted(folder.iterdir()):
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        if re.search(r"\bgit\s+push\b", text):
            errors.append(f"workflows: {rel(root, path)} can push to the repo. An old photo workflow did that and could publish on its own.")
    return errors


def check_brand(root: Path) -> list[str]:
    errors = []
    listing = root / "scripts" / "brand-artwork.sha256"
    folder = root / "assets" / "images" / "brand"
    if not listing.is_file():
        return ["brand: scripts/brand-artwork.sha256 is missing"]
    expected = {}
    for line in listing.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        digest, _sep, name = line.partition("  ")
        if not name:
            errors.append(f"brand: bad hash line {line}")
            continue
        expected[name] = digest
    if not folder.is_dir():
        return errors + ["brand: assets/images/brand is missing"]
    actual = {}
    for path in folder.rglob("*"):
        if path.is_file() and path.name != "README.md":
            actual[rel(root, path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    for name in sorted(set(expected) - set(actual)):
        errors.append(f"brand: {name} is in the hash list but the file is gone")
    for name in sorted(set(actual) - set(expected)):
        errors.append(f"brand: {name} is not in the hash list. House marks are final artwork.")
    for name, digest in sorted(expected.items()):
        if name in actual and actual[name] != digest:
            errors.append(f"brand: {name} changed. House marks are used as supplied, not redrawn or optimized.")
    return errors


def check_img_css(root: Path) -> list[str]:
    path = root / "css" / "main.css"
    if not path.is_file():
        return ["img-css: css/main.css is missing"]
    css = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
    blocks = re.findall(r"(?m)(?:^|[},])\s*img\s*\{([^}]*)\}", css)
    if not blocks:
        return ["img-css: css/main.css needs an img rule with height: auto, or photos get stretched"]
    errors = []
    if not any(re.search(r"height\s*:\s*auto\b", block) for block in blocks):
        errors.append("img-css: the img rule needs height: auto so a width and height on a photo cannot stretch it")
    for block in blocks:
        if re.search(r"height\s*:\s*(?!auto\b)\S+", block):
            errors.append("img-css: a bare img rule sets a fixed height. That is what stretched the Philanthropy photos.")
    return errors


def skip_netlify_problem(message: str, paths: list[str]) -> str | None:
    if "[skip netlify]" not in message.casefold():
        return None
    site = [path for path in paths if is_site_path(path)]
    if not site:
        return None
    shown = ", ".join(site[:6])
    return f"skip-netlify: this commit says [skip netlify] but it changes the site ({shown}). The label cannot hide a real site change."


def check_skip_netlify(root: Path, base: str | None = None) -> list[str]:
    errors = []
    if base is None:
        base = os.environ.get("CHECK_BASE", "").strip()
    if not base or set(base) <= {"0"} or not (root / ".git").exists():
        return errors
    log = git(root, "log", "--format=%H", f"{base}..HEAD", check=False)
    if log.returncode != 0:
        return errors
    for sha in log.stdout.splitlines():
        msg = git(root, "log", "-1", "--format=%B", sha, check=False).stdout
        files = git(root, "diff-tree", "--no-commit-id", "--name-only", "-r", "--root", sha, check=False).stdout.splitlines()
        problem = skip_netlify_problem(msg, files)
        if problem:
            errors.append(problem + f" ({sha[:7]})")
    return errors


CHECKS = [
    ("links", check_links),
    ("sitemap", check_sitemap),
    ("css-version", check_css_version),
    ("csp", check_csp),
    ("redirects", check_redirects),
    ("forms", check_forms),
    ("noscript", check_noscript),
    ("html", check_html),
    ("json", check_json),
    ("cards", check_cards),
    ("escape", check_escape),
    ("images", check_images),
    ("copy", check_copy),
    ("framework", check_framework),
    ("secrets", check_board_files),
    ("workflows", check_workflows),
    ("brand", check_brand),
    ("img-css", check_img_css),
    ("skip-netlify", check_skip_netlify),
]


def run_checks(root: Path) -> list[str]:
    errors = []
    for _name, fn in CHECKS:
        errors.extend(fn(root))
    return errors


def _png(width: int, height: int) -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + (b"\x00\x00\x00" * width) for _ in range(height))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def _page(body: str, root_attr: str = "../", head: str = "") -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Example</title>
<meta name="description" content="Example page">
<link rel="canonical" href="https://www.auburnthetaxi.com/pages/t.html">
<meta property="og:url" content="https://www.auburnthetaxi.com/pages/t.html">
<link rel="preload" as="image" href="a.jpg">
<link rel="stylesheet" href="../css/main.css?v=1">
{head}
</head>
<body data-root="{root_attr}">
<div id="site-nav"></div>
<main><h1>Example</h1>{body}</main>
<div id="site-footer"></div>
<script src="../js/layout.js"></script>
<script src="../js/main.js"></script>
</body>
</html>
"""


ESC_FN = (
    'const esc = (s) => String(s == null ? "" : s)'
    '.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")'
    '.replace(/"/g, "&quot;").replace(/\'/g, "&#39;");'
)


def self_test() -> list[str]:
    problems = []

    def fails(errors: list[str], label: str, tried: str) -> None:
        if not errors:
            problems.append(f"{label}: did not fail. Tried: {tried}")
        else:
            print(f"FAILS  {label}: {errors[0]}")
            print(f"        tried: {tried}")

    def passes(errors: list[str], label: str) -> None:
        if errors:
            problems.append(f"{label}: a good example failed: {errors[0]}")
        else:
            print(f"PASSES {label}")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "pages").mkdir()
        (root / "pages" / "t.html").write_text(_page('<img src="missing.jpg">'), encoding="utf-8")
        fails(check_links(root), "links", "an image src pointing at missing.jpg")
        (root / "pages" / "t.html").write_text(_page('<img src="a.jpg" alt="">'), encoding="utf-8")
        (root / "pages" / "a.jpg").write_bytes(b"jpg")
        # a.jpg is next to the page, so the good page resolves. Don't require a full pass
        # if other refs (preload a.jpg) exist. Preload also points at a.jpg beside the page.
        link_errors = [e for e in check_links(root) if "missing.jpg" in e]
        passes(link_errors, "links good example has no missing.jpg")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "pages").mkdir()
        (root / "index.html").write_text("<html></html>", encoding="utf-8")
        (root / "pages" / "about.html").write_text("<html></html>", encoding="utf-8")
        (root / "sitemap.xml").write_text(
            "<?xml version='1.0'?><urlset>"
            f"<loc>{ORIGIN}/pages/missing.html</loc></urlset>",
            encoding="utf-8",
        )
        (root / "robots.txt").write_text(f"Sitemap: {ORIGIN}/sitemap.xml\n", encoding="utf-8")
        fails(check_sitemap(root), "sitemap", "sitemap lists pages/missing.html, which is not a file")

        def dated(value: str) -> None:
            (root / "sitemap.xml").write_text(f"<urlset><url><loc>{ORIGIN}/</loc>{value}</url></urlset>", encoding="utf-8")

        day = datetime.date(2026, 12, 30)
        identity = ("-c", "user.email=t@example.com", "-c", "user.name=T", "-c", "core.hooksPath=/dev/null")
        dated("")
        fails(check_sitemap_dates(root, "", day), "sitemap-date", "a page with no last-changed date")
        dated("<lastmod>2027-01-15</lastmod>")
        fails(check_sitemap_dates(root, "", day), "sitemap-date-future", "a last-changed date in the future")
        dated("<lastmod>2026-12-01</lastmod>")
        git(root, "init", "-b", "main")
        git(root, "add", ".")
        git(root, *identity, "commit", "-m", "base")
        (root / "index.html").write_text("<html>new words</html>", encoding="utf-8")
        fails(check_sitemap_dates(root, "HEAD", day), "sitemap-date-stale", "a page changed and its date stayed on December 1")
        dated("<lastmod>2026-12-30</lastmod>")
        passes(check_sitemap_dates(root, "HEAD", day), "sitemap date moved with the page")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "css").mkdir()
        (root / "css" / "main.css").write_text("img { height: auto; }", encoding="utf-8")
        (root / "index.html").write_text('<link rel="stylesheet" href="css/main.css?v=1">', encoding="utf-8")
        (root / "pages").mkdir()
        (root / "pages" / "a.html").write_text('<link rel="stylesheet" href="../css/main.css?v=2">', encoding="utf-8")
        fails(check_css_version(root), "css-version", "two pages use different main.css?v= numbers")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "css").mkdir()
        (root / "index.html").write_text('<link rel="stylesheet" href="css/main.css?v=1">', encoding="utf-8")
        (root / "css" / "main.css").write_text("body{}", encoding="utf-8")
        git(root, "init", "-b", "main")
        git(root, "add", "index.html", "css/main.css")
        git(root, "-c", "user.email=t@example.com", "-c", "user.name=T", "-c", "core.hooksPath=/dev/null", "commit", "-m", "base")
        base = git(root, "rev-parse", "HEAD").stdout.strip()
        (root / "css" / "main.css").write_text("body{color:red}", encoding="utf-8")
        git(root, "add", "css/main.css")
        git(root, "-c", "user.email=t@example.com", "-c", "user.name=T", "-c", "core.hooksPath=/dev/null", "commit", "-m", "css without a version bump")
        fails(check_css_version(root, base=base), "css-version-bump", "css/main.css changed and main.css?v= stayed 1")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "_headers").write_text(
            "/*\n  Content-Security-Policy: default-src 'self'; frame-src https://www.google.com\n",
            encoding="utf-8",
        )
        (root / "pages").mkdir()
        (root / "pages" / "t.html").write_text(
            '<iframe src="https://evil.example/embed" title="Bad"></iframe>',
            encoding="utf-8",
        )
        fails(check_csp(root), "csp", "an iframe to https://evil.example, which frame-src does not allow")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "_redirects").write_text("/old.html /pages/missing.html 301\n", encoding="utf-8")
        fails(check_redirects(root), "redirects", "a 301 whose target page does not exist")
        (root / "_redirects").write_text("/a.html /b.html 301\n/b.html /a.html 301\n", encoding="utf-8")
        fails(check_redirects(root), "redirects-loop", "two forwards that point at each other")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "pages").mkdir()
        (root / "pages" / "t.html").write_text(
            '<form name="rush-interest" method="POST"><input name="x"></form>',
            encoding="utf-8",
        )
        fails(check_forms(root), "forms", "a form with no data-ajax-submit")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "js").mkdir()
        (root / "js" / "layout.js").write_text(
            'const nav = `\n<a href="${link("pages/about.html")}">About</a>\n`;\n'
            'const footer = `\n<address>835 West Magnolia Ave<br>Auburn, AL 36832</address>\n'
            '<a href="mailto:thetaxibz@gmail.com">x</a>\n${link("pages/privacy.html")}\n'
            '${link("pages/accessibility.html")}\n`;\n',
            encoding="utf-8",
        )
        (root / "pages").mkdir()
        (root / "pages" / "about.html").write_text(
            "<html><body><noscript><a href=\"../\">Home</a></noscript></body></html>",
            encoding="utf-8",
        )
        fails(check_noscript(root), "noscript", "layout.js links to About, and the page's noscript menu does not")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "pages").mkdir()
        good = _page("<p>Hello</p>")
        (root / "pages" / "t.html").write_text(good, encoding="utf-8")
        # Canonical and og:url in the fixture point at pages/t.html. data-root and ids are set.
        # check_html does not require the canonical file to exist.
        passes(check_html(root), "html good page")
        (root / "pages" / "t.html").write_text(_page('<img src="a.jpg">'), encoding="utf-8")
        fails(check_html(root), "html-alt", "an img with no alt attribute")
        (root / "pages" / "t.html").write_text(_page("<div><span></div>"), encoding="utf-8")
        fails(check_html(root), "html-tags", "a div closed by a span's end, left unclosed")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "data").mkdir()
        (root / "pages").mkdir()
        (root / "pages" / "b.html").write_text('<div data-gallery="brotherhood"></div>', encoding="utf-8")
        (root / "data" / "gallery.json").write_text(
            json.dumps({"photos": [{"src": "assets/images/x.jpg", "category": "service"}]}),
            encoding="utf-8",
        )
        for name in ("members.json", "journal.json", "alumni.json", "chapter.json", "instagram.json"):
            (root / "data" / name).write_text("{}", encoding="utf-8")
        fails(check_json(root), "json", "a gallery photo tagged service, which no page shows")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "data").mkdir()
        (root / "pages").mkdir()
        (root / "data" / "alumni.json").write_text(
            json.dumps({"alumni": [{"name": "A. Brother", "role": "Pilot", "photo": "assets/a b.jpg", "bio": "Flies.", "link": "update-info.html"}]}),
            encoding="utf-8",
        )
        (root / "data" / "journal.json").write_text(
            json.dumps({"posts": [{"title": "Old", "date": "2025-01-02"}, {"title": "New", "date": "2026-01-02", "cover": "assets/n.jpg", "photos": ["assets/n.jpg"]}]}),
            encoding="utf-8",
        )
        (root / "data" / "members.json").write_text(
            json.dumps({"members": [{"name": "", "role": "President"}, {"name": "B. Brother", "role": "Treasurer", "phone": "(555) 555-0100"}]}),
            encoding="utf-8",
        )
        (root / "index.html").write_text('<div class="member-grid" data-members="4"></div>', encoding="utf-8")
        (root / "pages" / "leadership.html").write_text('<div class="member-grid" data-members></div>', encoding="utf-8")
        (root / "pages" / "alumni.html").write_text('<div class="alumni-grid" data-alumni></div>', encoding="utf-8")
        (root / "pages" / "journal.html").write_text('<div class="journal-grid" data-journal></div>', encoding="utf-8")
        fails(check_cards(root), "cards", "an alumni page with no cards in it")
        write_cards(root)
        passes(check_cards(root), "cards after --write-cards")
        news = (root / "pages" / "journal.html").read_text(encoding="utf-8")
        if news.index("New") > news.index("Old"):
            problems.append("cards: news posts should be newest first")
        (root / "pages" / "alumni.html").write_text(
            (root / "pages" / "alumni.html").read_text(encoding="utf-8").replace("Pilot", "Captain"), encoding="utf-8"
        )
        fails(check_cards(root), "cards-drift", "a job title edited in the page but not in data/alumni.json")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "js").mkdir()
        (root / "js" / "main.js").write_text(ESC_FN + "\nconst html = `<h1>${esc(m.name)}</h1>`;\n", encoding="utf-8")
        passes(check_escape(root), "escape good example")
        (root / "js" / "main.js").write_text(ESC_FN + "\nconst html = `<h1>${m.name}</h1>`;\n", encoding="utf-8")
        fails(check_escape(root), "escape", "HTML template inserts ${m.name} without esc()")
        (root / "js" / "main.js").write_text(
            'const esc = (s) => String(s).replace(/&/g, "&amp;");\nconst html = `<h1>${esc(m.name)}</h1>`;\n',
            encoding="utf-8",
        )
        fails(check_escape(root), "escape-fn", "esc() no longer replaces < > quotes")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "assets" / "images").mkdir(parents=True)
        (root / "assets" / "images" / "ok.png").write_bytes(_png(10, 10))
        passes(check_images(root), "images good 10px png")
        (root / "assets" / "images" / "wide.png").write_bytes(_png(1801, 1))
        fails(check_images(root), "images", "a new PNG 1801 pixels wide")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "index.html").write_text("<p>Brothers on the Plains.</p>", encoding="utf-8")
        passes(check_copy(root), "copy good sentence")
        (root / "index.html").write_text("<p>It is thriving \u2014 more than just a house. Path to the Plains.</p>", encoding="utf-8")
        fails(check_copy(root), "copy", "page text with an em dash, 'thriving', and 'Path to the Plains'")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "readme.txt").write_text("hi", encoding="utf-8")
        passes(check_framework(root), "framework empty site")
        (root / "package.json").write_text("{}", encoding="utf-8")
        fails(check_framework(root), "framework", "a package.json in the site root")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        git(root, "init", "-b", "main")
        (root / "notes.pdf").write_bytes(b"%PDF-1.4")
        git(root, "add", "notes.pdf")
        git(root, "-c", "user.email=t@example.com", "-c", "user.name=T", "-c", "core.hooksPath=/dev/null", "commit", "-m", "add a board pdf")
        fails(check_board_files(root), "secrets", "a committed notes.pdf")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        folder = root / ".github" / "workflows"
        folder.mkdir(parents=True)
        (folder / "ok.yml").write_text("name: Check\njobs: {}\n", encoding="utf-8")
        passes(check_workflows(root), "workflows that only check")
        (folder / "bad.yml").write_text("run: git push origin main\n", encoding="utf-8")
        fails(check_workflows(root), "workflows", "a workflow that runs git push")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        art = root / "assets" / "images" / "brand" / "svg"
        art.mkdir(parents=True)
        (art / "mark.svg").write_text("<svg></svg>", encoding="utf-8")
        digest = hashlib.sha256(b"<svg></svg>").hexdigest()
        (root / "scripts").mkdir()
        (root / "scripts" / "brand-artwork.sha256").write_text(f"{digest}  assets/images/brand/svg/mark.svg\n", encoding="utf-8")
        passes(check_brand(root), "brand matching hash")
        (art / "mark.svg").write_text("<svg>redrawn</svg>", encoding="utf-8")
        fails(check_brand(root), "brand", "an SVG house mark edited after its hash was recorded")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "css").mkdir()
        (root / "css" / "main.css").write_text("img { max-width: 100%; height: auto; display: block; }\n", encoding="utf-8")
        passes(check_img_css(root), "img height auto")
        (root / "css" / "main.css").write_text("img { height: 500px; }\n", encoding="utf-8")
        fails(check_img_css(root), "img-css", "img { height: 500px } with no height: auto")

    passes([] if skip_netlify_problem("[skip netlify] docs", ["README.md"]) is None else ["nope"], "skip-netlify docs-only label")
    if is_site_path("assets/images/brand/README.md"):
        problems.append("markdown under assets was treated as a site change")
    else:
        print("PASSES markdown in assets is not a site change")
    passes([] if skip_netlify_problem("Update the home page", ["index.html"]) is None else ["nope"], "skip-netlify site change without the label")
    problem = skip_netlify_problem("[skip netlify] tweak", ["index.html", "README.md"])
    fails([problem] if problem else [], "skip-netlify", "commit message [skip netlify] together with a change to index.html")

    script = Path(__file__).resolve().parents[0] / "netlify_ignore.sh"
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        git(root, "init", "-b", "main")
        (root / "index.html").write_text("home", encoding="utf-8")
        git(root, "add", "index.html")
        git(root, "-c", "user.email=t@example.com", "-c", "user.name=T", "-c", "core.hooksPath=/dev/null", "commit", "-m", "site")
        base = git(root, "rev-parse", "HEAD").stdout.strip()
        (root / "README.md").write_text("docs", encoding="utf-8")
        git(root, "add", "README.md")
        git(root, "-c", "user.email=t@example.com", "-c", "user.name=T", "-c", "core.hooksPath=/dev/null", "commit", "-m", "docs only")
        head = git(root, "rev-parse", "HEAD").stdout.strip()
        env = os.environ.copy()
        env["CACHED_COMMIT_REF"] = base
        env["COMMIT_REF"] = head
        ran = subprocess.run(["bash", str(script)], cwd=root, env=env)
        if ran.returncode != 0:
            problems.append(f"netlify-ignore: docs-only change should skip the deploy (exit 0), got {ran.returncode}")
        else:
            print("FAILS  netlify-ignore docs-only: exit 0, deploy skipped")
            print("        tried: a second commit that only changes README.md")
        note = root / "assets" / "images" / "brand"
        note.mkdir(parents=True)
        (note / "README.md").write_text("marks", encoding="utf-8")
        git(root, "add", "assets/images/brand/README.md")
        git(root, "-c", "user.email=t@example.com", "-c", "user.name=T", "-c", "core.hooksPath=/dev/null", "commit", "-m", "brand note")
        env["COMMIT_REF"] = git(root, "rev-parse", "HEAD").stdout.strip()
        ran = subprocess.run(["bash", str(script)], cwd=root, env=env)
        if ran.returncode != 0:
            problems.append(f"netlify-ignore: a house-mark README should skip the deploy (exit 0), got {ran.returncode}")
        else:
            print("FAILS  netlify-ignore brand note: exit 0, deploy skipped")
            print("        tried: a commit that only changes assets/images/brand/README.md")
        (root / "index.html").write_text("home changed", encoding="utf-8")
        git(root, "add", "index.html")
        git(root, "-c", "user.email=t@example.com", "-c", "user.name=T", "-c", "core.hooksPath=/dev/null", "commit", "-m", "real site change")
        env["COMMIT_REF"] = git(root, "rev-parse", "HEAD").stdout.strip()
        ran = subprocess.run(["bash", str(script)], cwd=root, env=env)
        if ran.returncode != 1:
            problems.append(f"netlify-ignore: a home page change should build (exit 1), got {ran.returncode}")
        else:
            print("FAILS  netlify-ignore site change: exit 1, deploy runs")
            print("        tried: a commit that changes index.html")
        env["CACHED_COMMIT_REF"] = ""
        ran = subprocess.run(["bash", str(script)], cwd=root, env=env)
        if ran.returncode != 1:
            problems.append(f"netlify-ignore: a missing previous deploy should build (exit 1), got {ran.returncode}")
        else:
            print("PASSES netlify-ignore with no previous deploy still builds")

    # What Netlify compares with is not always the last publish. On Dec 30, 2026
    # that canceled a real site change (PR 7).
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "site"
        root.mkdir()

        def commit(name: str, text: str) -> str:
            (root / name).write_text(text, encoding="utf-8")
            git(root, "add", name)
            git(root, *identity, "commit", "-m", f"change {name}")
            return git(root, "rev-parse", "HEAD").stdout.strip()

        def decides(want: int, cached: str, new: str, label: str, where: Path = root) -> None:
            env = os.environ.copy()
            env["CACHED_COMMIT_REF"] = cached
            env["COMMIT_REF"] = new
            got = subprocess.run(["bash", str(script)], cwd=where, env=env).returncode
            if got != want:
                problems.append(f"netlify-ignore: {label} should {'build' if want else 'skip'} (exit {want}), got {got}")
            else:
                print(f"PASSES netlify-ignore {'builds' if want else 'skips'}: {label}")

        identity = ("-c", "user.email=t@example.com", "-c", "user.name=T", "-c", "core.hooksPath=/dev/null")
        git(root, "init", "-b", "main")
        published = commit("index.html", "home")
        git(root, "checkout", "-q", "-b", "squashed")
        squashed_preview = commit("index.html", "home, squashed change")
        git(root, "checkout", "-q", "main")
        docs = commit("README.md", "docs")
        squash = commit("index.html", "home, squashed change")
        decides(1, squash, squash, "a site change compared with itself")
        decides(1, squashed_preview, squash, "a squash merge compared with its own preview")
        decides(1, docs, squash, "a squash merge compared with the last commit on main")
        decides(0, published, docs, "notes only since the last publish")

        git(root, "checkout", "-q", "-b", "merged")
        merged_preview = commit("index.html", "home, merged change")
        second_push = commit("README.md", "docs from the branch")
        decides(0, merged_preview, second_push, "a preview when only notes changed since the last preview")
        git(root, "checkout", "-q", "main")
        docs_again = commit("NOTES.md", "more docs")
        git(root, *identity, "merge", "--no-ff", "-m", "merge", "merged")
        merge = git(root, "rev-parse", "HEAD").stdout.strip()
        decides(1, second_push, merge, "a merge commit compared with its own preview")
        decides(1, docs_again, merge, "a merge commit compared with the last commit on main")
        after = commit("NOTES.md", "docs after the merge")
        decides(0, merge, after, "notes only after a merge commit")

        (root / "pages").mkdir()
        page = commit("pages/old.html", "a page long enough to be seen as moved")
        (root / "archive").mkdir()
        git(root, "mv", "pages/old.html", "archive/old.html")
        git(root, *identity, "commit", "-m", "move a page out of the site")
        moved = git(root, "rev-parse", "HEAD").stdout.strip()
        decides(1, page, moved, "a page moved out of the site")

        for depth, want, label in ((1, 1, "the last publish is outside a shallow clone"), (2, 0, "notes only inside a shallow clone")):
            last = commit("NOTES.md", f"docs {depth}")
            before = git(root, "rev-parse", "HEAD^").stdout.strip()
            shallow = Path(tmp) / f"shallow-{depth}"
            git(root, "clone", "-q", "--depth", str(depth), root.as_uri(), str(shallow))
            decides(want, before, last, label, shallow)

    return problems


def main(argv: list[str]) -> int:
    if "--self-test" in argv:
        problems = self_test()
        if problems:
            print("\nSelf-test problems:")
            for problem in problems:
                print(" -", problem)
            return 1
        print("\nSelf-test: every check failed on its broken example, and the good examples passed.")
        return 0
    if "--write-cards" in argv:
        write_cards(ROOT)
        return 0
    errors = run_checks(ROOT)
    if errors:
        print(f"{len(errors)} problem(s):")
        for error in errors:
            print(" -", error)
        return 1
    print("Site checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
