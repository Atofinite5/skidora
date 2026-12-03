#!/usr/bin/env bash
# Drop portable Skidora boot files into any project so every agent self-starts.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TARGET="${1:-}"
if [[ -z "$TARGET" ]]; then
  echo "Usage: bash scripts/install-project.sh <project-root>" >&2
  exit 1
fi
TARGET="$(cd "$TARGET" && pwd)"
KIT="$ROOT/project-kit"

if [[ ! -f "$TARGET/AGENTS.md" ]]; then
  cp "$KIT/AGENTS.md" "$TARGET/AGENTS.md"
  echo "Wrote $TARGET/AGENTS.md"
elif ! grep -q Skidora "$TARGET/AGENTS.md"; then
  printf '\n\n%s\n' "$(cat "$KIT/AGENTS.md")" >> "$TARGET/AGENTS.md"
  echo "Appended Skidora block to $TARGET/AGENTS.md"
else
  echo "AGENTS.md already mentions Skidora"
fi

if [[ ! -f "$TARGET/CLAUDE.md" ]]; then
  cp "$KIT/CLAUDE.md" "$TARGET/CLAUDE.md"
  echo "Wrote $TARGET/CLAUDE.md"
elif ! grep -q Skidora "$TARGET/CLAUDE.md"; then
  printf '\n\n%s\n' "$(cat "$KIT/CLAUDE.md")" >> "$TARGET/CLAUDE.md"
  echo "Appended Skidora block to $TARGET/CLAUDE.md"
else
  echo "CLAUDE.md already mentions Skidora"
fi

mkdir -p "$TARGET/.skidora/tools"
if [[ ! -f "$TARGET/.skidora/recover.md" ]]; then
  slug="$(basename "$TARGET" | tr '[:upper:]' '[:lower:]' | tr -cs 'a-z0-9' '-' | sed 's/^-//;s/-$//')"
  slug="${slug:-project}"
  stamp="$(date +%Y-%m-%d)"
  cat > "$TARGET/.skidora/recover.md" <<EOF
# Recover prompt

Slug: ${slug}
Path: ${TARGET}
Updated: ${stamp}

## Goal
—

## Decisions
- none yet

## Key files
- none

## Live endpoints
- none

## NLP map
- none

## Next
load Helix and intake

## Open risks
- none

## Verified Milestones
- [${stamp}] Initialized Skidora single-file recover memory.
EOF
  echo "Initialized $TARGET/.skidora/recover.md"
elif command -v skidora >/dev/null 2>&1; then
  skidora doctor --path "$TARGET" || true
fi
