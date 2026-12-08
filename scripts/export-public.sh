#!/bin/bash
# Makes a clean copy of the public part of this repository in a NEW folder,
# with a fresh git history (the working history names the owner and must not ship).
# Nothing is pushed anywhere.
#
# Usage:
#   PUBLIC_GIT_NAME="nick" PUBLIC_GIT_EMAIL="<GitHub noreply address>" \
#     scripts/export-public.sh /path/to/new-folder
#
# The public name and e-mail are required and are written into the new folder's own git
# config, so the first commit there never carries your global (personal) git identity.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="${1:?usage: PUBLIC_GIT_NAME=.. PUBLIC_GIT_EMAIL=.. export-public.sh NEW_FOLDER}"
: "${PUBLIC_GIT_NAME:?set PUBLIC_GIT_NAME (a public nick, not your private name)}"
: "${PUBLIC_GIT_EMAIL:?set PUBLIC_GIT_EMAIL (e.g. a GitHub noreply address)}"
[ -e "$DEST" ] && { echo "$DEST already exists; choose a new folder" >&2; exit 1; }
if [ -n "$(git -C "$ROOT" status --porcelain)" ]; then
  echo "Note: uncommitted changes are NOT exported (only HEAD is)." >&2
fi
mkdir -p "$DEST"
cleanup() { rm -rf "${DEST:?}"; echo "Export failed; $DEST removed." >&2; }
trap cleanup ERR
# Only committed files; internal ones from .publishignore are dropped.
git -C "$ROOT" archive HEAD | tar -x -C "$DEST"
while IFS= read -r p; do
  case "$p" in ''|'#'*) continue ;; esac
  rm -rf "${DEST:?}/$p"
done < "$ROOT/.publishignore"
python3 "$ROOT/scripts/leak_check.py" --dir "$DEST" --require-denylist
git -C "$DEST" init -q
git -C "$DEST" config user.name "$PUBLIC_GIT_NAME"
git -C "$DEST" config user.email "$PUBLIC_GIT_EMAIL"
git -C "$DEST" add -A
trap - ERR
echo "Exported to $DEST (git identity: $PUBLIC_GIT_NAME). Review it, then commit there; nothing was pushed."
