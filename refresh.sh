#!/usr/bin/env bash
# Rebuild the site data from the latest transcripts and republish the gh-pages branch.
# Usage: ./refresh.sh
set -euo pipefail
cd "$(dirname "$0")"

# 1. regenerate site/data from transcripts + summaries
python build_site.py

# 2. publish site/ (including data) to the gh-pages branch, isolated from main
TMP="$(mktemp -d)"
cp -R site/. "$TMP/"
touch "$TMP/.nojekyll"
REMOTE="$(git config --get remote.origin.url)"
(
  cd "$TMP"
  git init -q
  git checkout -q -b gh-pages
  git add -A
  git -c user.email=36649895+dsbuddy@users.noreply.github.com -c user.name=dsbuddy commit -qm "Publish site"
  git push -q -f "$REMOTE" gh-pages
)
rm -rf "$TMP"
echo "Published. Live at https://dsbuddy.github.io/spillthebrew/ (rebuilds in ~30-60s)"
