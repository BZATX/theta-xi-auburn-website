#!/usr/bin/env bash
# Netlify ignore command. Exit 0 skips the deploy. Exit 1 builds the site.
# A docs-only push skips. A change to a page, style, script, data file, or
# image builds. The commit message is not consulted, so "[skip netlify]"
# cannot hide a real site change. Any error builds, so a broken check
# never silently skips a publish.
#
# The file list only means something against an earlier commit on the same
# line of history (on main, the commits main itself pointed at). Netlify can
# hand over something else: the new commit itself when it has no cache, or
# perhaps a pull request's preview. Either one can hide a change that is not
# live yet, which is how PR 7 was canceled on Dec 30, 2026. So anything else
# builds. An "is it an ancestor" test is not enough, because a merge commit
# makes the preview an ancestor too.

set -u

if [[ -z "${CACHED_COMMIT_REF:-}" || -z "${COMMIT_REF:-}" ]]; then
  exit 1
fi

cached="$(git rev-parse --verify --quiet "${CACHED_COMMIT_REF}^{commit}")" || exit 1
commit="$(git rev-parse --verify --quiet "${COMMIT_REF}^{commit}")" || exit 1

if [[ "$cached" == "$commit" ]]; then
  exit 1
fi

# In a shallow clone this list stops early, so an older commit builds.
history="$(git rev-list --first-parent "$commit")" || exit 1
if ! grep -qxF "$cached" <<< "$history"; then
  exit 1
fi

# --no-renames lists a page that moved out of the site under its old name too.
changed="$(git -c core.quotePath=off diff --no-renames --name-only "$cached" "$commit")" || exit 1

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
