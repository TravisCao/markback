#!/usr/bin/env bash
# Copy markback's assets/ verbatim into the private dotfiles skill.
# markback is the single source of truth for the template; the dotfiles
# copy is generated output — never edit it by hand.
set -euo pipefail

SRC="$(cd "$(dirname "$0")/.." && pwd)/assets"
DEST="${HOME}/dotfiles/skills/review-doc/assets"

[ -f "$SRC/template.html" ] || { echo "error: $SRC/template.html not found" >&2; exit 1; }
[ -d "$DEST" ] || { echo "error: $DEST not found (dotfiles checkout missing?)" >&2; exit 1; }

rsync -a --delete "$SRC/" "$DEST/"
echo "Synced $SRC -> $DEST"

if git -C "${HOME}/dotfiles" status --short -- skills/review-doc/assets | grep -q .; then
  echo "dotfiles has changes — review and commit:"
  git -C "${HOME}/dotfiles" status --short -- skills/review-doc/assets
else
  echo "dotfiles already up to date."
fi
