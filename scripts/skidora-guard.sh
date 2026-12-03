#!/usr/bin/env bash
# Deterministic Skidora guard hook for git pre-commit and Claude Code PreToolUse.
set -euo pipefail

MODE="${1:---pre-commit}"
PROJECT_ROOT="${SKIDORA_PROJECT_ROOT:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"

check_secrets_in_text() {
  python3 -c '
import re, sys
text = sys.stdin.read()
patterns = [
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "private key material"),
    (re.compile(r"\b(?:sk-[A-Za-z0-9_-]{16,}|sk_live_[A-Za-z0-9]{12,}|ghp_[A-Za-z0-9]{16,}|gho_[A-Za-z0-9]{16,}|github_pat_[A-Za-z0-9_]{16,}|xox[bp]-[A-Za-z0-9-]{12,}|AKIA[0-9A-Z]{16})\b"), "API key or token prefix"),
    (re.compile(r"(?i)\bbearer\s+(?![<\[]|redacted\b)(?=[A-Za-z0-9._-]{12,})(?=[A-Za-z0-9._-]*[0-9_.-])[A-Za-z0-9._-]+\b"), "bearer token"),
]
for pat, label in patterns:
    if pat.search(text):
        sys.stderr.write(f"BLOCKED by skidora-guard: potential {label} detected.\n")
        sys.exit(2)
'
}

run_pre_commit() {
  if git -C "$PROJECT_ROOT" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    while IFS= read -r staged; do
      [[ -z "$staged" ]] && continue
      base="$(basename "$staged")"
      case "$base" in
        plan.md|draft.md|graph.md)
          echo "BLOCKED by skidora-guard: remove slop artifact '$staged' (use .skidora/recover.md)." >&2
          return 2
          ;;
      esac
    done < <(git -C "$PROJECT_ROOT" diff --cached --name-only --diff-filter=ACM 2>/dev/null || true)

    staged_diff="$(git -C "$PROJECT_ROOT" diff --cached --unified=0 2>/dev/null || true)"
    if [[ -n "$staged_diff" ]]; then
      added_lines="$(printf '%s\n' "$staged_diff" | grep '^+' | grep -v '^+++' || true)"
      if [[ -n "$added_lines" ]]; then
        printf '%s\n' "$added_lines" | check_secrets_in_text
      fi
    fi
  fi

  local recover="$PROJECT_ROOT/.skidora/recover.md"
  if [[ -f "$recover" ]]; then
    local lines
    lines="$(wc -l < "$recover" | tr -d ' ')"
    if [[ "$lines" -gt 39 ]]; then
      echo "BLOCKED by skidora-guard: $recover has $lines lines (must stay <40 lines)." >&2
      return 2
    fi
    check_secrets_in_text < "$recover"
  fi
}

run_claude_hook() {
  local payload
  payload="$(cat)"
  [[ -z "$payload" ]] && return 0

  PAYLOAD="$payload" python3 - <<'PY'
import json, os, re, sys

try:
    data = json.loads(os.environ["PAYLOAD"])
except json.JSONDecodeError:
    sys.exit(0)

tool = str(data.get("tool_name", ""))
tool_input = data.get("tool_input") or {}
if not isinstance(tool_input, dict):
    sys.exit(0)

if tool in {"Write", "Edit", "MultiEdit", "write_to_file", "replace_file_content"}:
    file_path = str(tool_input.get("file_path") or tool_input.get("TargetFile") or tool_input.get("path") or "")
    base = os.path.basename(file_path)
    if base in {"plan.md", "draft.md", "graph.md"}:
        sys.stderr.write(f"BLOCKED by skidora-guard: do not write '{base}' (single ledger is .skidora/recover.md).\n")
        sys.exit(2)
    if file_path.endswith(".skidora/recover.md") or file_path.endswith("recover.md"):
        body = "\n".join(str(tool_input.get(k, "")) for k in ("content", "new_string", "CodeContent", "ReplacementContent"))
        secret_pats = [
            re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
            re.compile(r"\b(?:sk-[A-Za-z0-9_-]{16,}|sk_live_[A-Za-z0-9]{12,}|ghp_[A-Za-z0-9]{16,}|gho_[A-Za-z0-9]{16,}|github_pat_[A-Za-z0-9_]{16,}|xox[bp]-[A-Za-z0-9-]{12,}|AKIA[0-9A-Z]{16})\b"),
            re.compile(r"(?i)\bbearer\s+(?![<\[]|redacted\b)(?=[A-Za-z0-9._-]{12,})(?=[A-Za-z0-9._-]*[0-9_.-])[A-Za-z0-9._-]+\b"),
        ]
        if any(p.search(body) for p in secret_pats):
            sys.stderr.write("BLOCKED by skidora-guard: potential secret in recover.md write.\n")
            sys.exit(2)

if tool in {"Bash", "run_command"}:
    cmd = str(tool_input.get("command") or tool_input.get("CommandLine") or "")
    dangerous = [
        (re.compile(r"(?:^|[;&|]\s*)rm\s+-[a-zA-Z]*r[a-zA-Z]*f[a-zA-Z]*\s+(?:/(?:\s|$)|~/?(?:\s|$)|\$HOME\b)"), "destructive root/home rm -rf"),
        (re.compile(r"\b(?:curl|wget)\b[^\n|]*\|\s*(?:ba)?sh\b", re.I), "piped remote script execution"),
    ]
    for pat, label in dangerous:
        if pat.search(cmd):
            sys.stderr.write(f"BLOCKED by skidora-guard: {label} is disallowed.\n")
            sys.exit(2)
PY
}

case "$MODE" in
  --pre-commit)
    run_pre_commit
    ;;
  --claude-hook)
    run_claude_hook
    ;;
  *)
    echo "Usage: bash scripts/skidora-guard.sh [--pre-commit|--claude-hook]" >&2
    exit 1
    ;;
esac
