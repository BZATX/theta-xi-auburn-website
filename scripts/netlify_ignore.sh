#!/usr/bin/env bash
# Netlify ignore command. Exit 0 skips the deploy. Exit 1 builds the site.
# A docs-only push skips. A change to a page, style, script, data file, or
# image builds. The commit message is not consulted, so "[skip netlify]"
# cannot hide a real site change. Any error builds, so a broken check
# never silently skips a publish.

set -u

if [[ -z "${CACHED_COMMIT_REF:-}" || -z "${COMMIT_REF:-}" ]]; then
  exit 1
fi

if ! git rev-parse --verify --quiet "${CACHED_COMMIT_REF}^{commit}" >/dev/null; then
  exit 1
fi
if ! git rev-parse --verify --quiet "${COMMIT_REF}^{commit}" >/dev/null; then
  exit 1
fi

changed="$(git diff --name-only "$CACHED_COMMIT_REF" "$COMMIT_REF")" || exit 1

site=0
while IFS= read -r file; do
  [[ -z "$file" ]] && continue
  case "$file" in
    pages/*|css/*|js/*|data/*)
      site=1
      ;;
    assets/*)
      # The house-mark folder has a README. A note is not a site change.
      case "$file" in
        *.md) ;;
        *) site=1 ;;
      esac
      ;;
    index.html|404.html|_headers|_redirects|robots.txt|sitemap.xml|site.webmanifest)
      site=1
      ;;
    favicon*|apple-touch-icon.png|icon-*.png|og-image.png)
      site=1
      ;;
    *)
      if [[ "$file" != */* ]]; then
        case "$file" in
          *.html|*.css|*.js|*.json|*.png|*.jpg|*.jpeg|*.svg|*.gif|*.webp|*.ico|*.webmanifest|*.xml|*.txt)
            site=1
            ;;
        esac
      fi
      ;;
  esac
done <<< "$changed"

if [[ "$site" -eq 1 ]]; then
  exit 1
fi
exit 0
