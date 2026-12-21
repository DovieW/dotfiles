#!/bin/zsh
set -eu
export PATH="$HOME/.local/bin:/opt/homebrew/bin:$PATH"
studio="$HOME/.local/share/sticker-studio"
root=/Volumes/Stickers
if [[ ! -r "$root/CURRENT.md" || ! -r "$root/PROJECT.md" || ! -r "$root/Records/SHA256SUMS" ]]; then
  if [[ "${1:-}" == --check || -n "${SSH_CONNECTION:-}" ]]; then
    echo "Mount the Stickers share in Finder first." >&2
    exit 1
  fi
  /usr/bin/open "$(<"$studio/share-url")"
  for i in {1..30}; do
    [[ -r "$root/CURRENT.md" && -r "$root/PROJECT.md" && -r "$root/Records/SHA256SUMS" ]] && break
    sleep 1
  done
fi
[[ -r "$root/AGENTS.md" && -r "$root/CURRENT.md" && -r "$root/PROJECT.md" && -r "$root/Records/SHA256SUMS" && -w "$root/Projects" ]] || { echo 'Check the Stickers share in Finder.' >&2; exit 1; }
cd "$root"
source "$studio/venv/bin/activate"
if [[ "${1:-}" == --check ]]; then
  python -c 'import PIL,reportlab'
  codex --version
  rex version
  pwd
  exit 0
fi
if [[ -n "${REX_SESSION_ID:-}" || "${1:-}" == --codex ]]; then
  exec codex -C "$root"
fi
sessions="$(rex ls --json)"
present="$(python -c 'import json,sys;print(any(s["label"]=="Stickers" for s in json.load(sys.stdin)["sessions"]))' <<< "$sessions")"
if [[ "$present" == False ]]; then
  rex new Stickers --cwd "$root" --shell=none -- "$HOME/.local/bin/sticker-studio" --codex
fi
/usr/bin/open /Applications/Rex.app
echo 'Select Stickers in Rex.'
