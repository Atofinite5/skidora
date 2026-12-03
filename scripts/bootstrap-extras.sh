#!/usr/bin/env bash
# Bootstrap Skidora project boot kit, Helix memory, orchestrator, and guard hooks into any repo
# without copying executable scripts into global ~/.agents/skills/ (keeps skills/ pure markdown).
set -euo pipefail

TARGET="."
WITH_HOOKS=false
SKIDORA_REPO="${SKIDORA_REPO:-https://github.com/Atofinite5/skidora.git}"
SKIDORA_REF="${SKIDORA_REF:-main}"

for arg in "$@"; do
  case "$arg" in
    --with-hooks) WITH_HOOKS=true ;;
    -*) echo "Unknown option: $arg" >&2; exit 1 ;;
    *) TARGET="$arg" ;;
  esac
done

TARGET="$(cd "$TARGET" && pwd)"

TMP_CLONE=""
cleanup() {
  if [[ -n "$TMP_CLONE" && -d "$TMP_CLONE" ]]; then
    rm -rf "$TMP_CLONE"
  fi
}
trap cleanup EXIT

if [[ -n "${SKIDORA_SRC:-}" && -f "$SKIDORA_SRC/scripts/install-project.sh" ]]; then
  SRC="$(cd "$SKIDORA_SRC" && pwd)"
elif [[ -f "$(cd "$(dirname "$0")/.." && pwd)/scripts/install-project.sh" ]]; then
  SRC="$(cd "$(dirname "$0")/.." && pwd)"
else
  TMP_CLONE="$(mktemp -d)"
  git clone --depth 1 --branch "$SKIDORA_REF" "$SKIDORA_REPO" "$TMP_CLONE" >/dev/null
  SRC="$TMP_CLONE"
fi

if [[ "$WITH_HOOKS" == true ]]; then
  bash "$SRC/scripts/install-project.sh" "$TARGET" --with-hooks
else
  bash "$SRC/scripts/install-project.sh" "$TARGET"
fi

mkdir -p "$TARGET/.skidora/tools"
cp "$SRC/scripts/skidora-orchestrate.py" "$TARGET/.skidora/tools/skidora-orchestrate.py"
chmod +x "$TARGET/.skidora/tools/skidora-orchestrate.py"
cp "$SRC/scripts/trace-extract.js" "$TARGET/.skidora/tools/trace-extract.js"
chmod +x "$TARGET/.skidora/tools/trace-extract.js"

echo "Ready in $TARGET:"
echo "  - Run review/edge-case queue: python3 .skidora/tools/skidora-orchestrate.py . --task \"review harness\""
echo "  - Extract failing HAR cURL:   node .skidora/tools/trace-extract.js failure.har"
