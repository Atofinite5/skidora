#!/usr/bin/env bash
# Drop portable Skidora boot files into any project so every agent self-starts.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TARGET=""
WITH_HOOKS=false

for arg in "$@"; do
  case "$arg" in
    --with-hooks) WITH_HOOKS=true ;;
    -*) echo "Unknown option: $arg" >&2; exit 1 ;;
    *) TARGET="$arg" ;;
  esac
done

if [[ -z "$TARGET" ]]; then
  echo "Usage: bash scripts/install-project.sh <project-root> [--with-hooks]" >&2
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

if [[ "$WITH_HOOKS" == true ]]; then
  cp "$ROOT/scripts/skidora-guard.sh" "$TARGET/.skidora/tools/skidora-guard.sh"
  chmod +x "$TARGET/.skidora/tools/skidora-guard.sh"
  echo "Installed $TARGET/.skidora/tools/skidora-guard.sh"

  if [[ ! -f "$TARGET/.claude/settings.local.json" ]]; then
    mkdir -p "$TARGET/.claude"
    cp "$KIT/hooks/claude-settings.json" "$TARGET/.claude/settings.local.json"
    echo "Installed $TARGET/.claude/settings.local.json (PreToolUse guard)"
  else
    echo "Skipped .claude/settings.local.json (already exists; merge $KIT/hooks/claude-settings.json manually)"
  fi

  if [[ -d "$TARGET/.git" && ! -e "$TARGET/.git/hooks/pre-commit" ]]; then
    mkdir -p "$TARGET/.git/hooks"
    cat > "$TARGET/.git/hooks/pre-commit" <<'EOF'
#!/usr/bin/env bash
exec bash "$(git rev-parse --show-toplevel)/.skidora/tools/skidora-guard.sh" --pre-commit
EOF
    chmod +x "$TARGET/.git/hooks/pre-commit"
    echo "Installed $TARGET/.git/hooks/pre-commit"
  fi
fi
