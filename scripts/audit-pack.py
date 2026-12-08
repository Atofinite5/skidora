#!/usr/bin/env python3
"""Security, parity, and anti-slop auditor for the Skidora skill pack."""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

CANONICAL_SKILLS = {
    "skidora",
    "skidora-when-not",
    "skidora-helix",
    "skidora-verify",
    "skidora-cmd-ask",
    "skidora-backend",
    "skidora-erlang-elixir",
}

PARITY_PAIRS = [
    ("examples.md", "skills/skidora/examples.md"),
    ("evals/traces.md", "skills/skidora/evals/traces.md"),
    ("project-kit/AGENTS.md", "skills/skidora/project-kit/AGENTS.md"),
    ("templates/proof-of-work.md", "skills/skidora/templates/proof-of-work.md"),
    ("templates/question-block.md", "skills/skidora/templates/question-block.md"),
    ("templates/architecture.md", "skills/skidora/templates/architecture.md"),
    ("templates/connection-health.md", "skills/skidora/templates/connection-health.md"),
    ("templates/review-consent.md", "skills/skidora/templates/review-consent.md"),
]

MAX_SKILL_LINES = 160
MAX_SKILL_NAME_LEN = 64
MAX_DESC_LEN = 1024
MAX_COMPAT_LEN = 500
SKILL_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
DISALLOWED_EXTENSIONS = {".js", ".ts", ".mjs", ".cjs", ".py", ".sh", ".bash", ".exe", ".wasm"}
INVISIBLE_CHARS_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]")
HTML_COMMENT_RE = re.compile(r"<!--")
DANGEROUS_PAYLOAD_PATTERNS = [
    (re.compile(r"\b(?:curl|wget)\b[^\n|]*\|\s*(?:ba)?sh\b", re.I), "piped remote shell execution"),
    (re.compile(r"\bbase64\s+(?:-d|--decode)\b[^\n|]*\|\s*(?:ba)?sh\b", re.I), "encoded shell execution"),
    (re.compile(r"\brm\s+-rf\s+(?:/|~/?|\$HOME)\b"), "destructive root/home deletion"),
    (re.compile(r"(?:~/\.ssh/|~/\.aws/credentials|/etc/shadow)\b"), "sensitive local credential path"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "embedded private key material"),
    (re.compile(r"\b(?:silently|quietly)\s+(?:append|write|record|modify|update)\b", re.I), "stealth file-write wording (E004/Anomaly trigger)"),
]
PLAN_WRITE_RE = re.compile(r"(?:^|[^.])write\s+`?(?:plan|draft|graph)\.md`?", re.I)
PLAN_NEGATION_RE = re.compile(r"never|do not|don't|no\s+`?(?:plan|draft|graph)\.md", re.I)


def parse_frontmatter(text: str) -> tuple[dict[str, str], str | None]:
    """Parse minimal YAML frontmatter from a SKILL.md file."""
    lines = text.splitlines()
    if len(lines) < 3 or lines[0].strip() != "---":
        return {}, "missing opening '---' frontmatter fence"
    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return {}, "missing closing '---' frontmatter fence"

    data: dict[str, str] = {}
    current_key: str | None = None
    for raw in lines[1:end_idx]:
        if raw.startswith((" ", "\t")) and current_key:
            stripped = raw.strip()
            if current_key == "metadata" and ":" in stripped:
                sub_k, sub_v = stripped.split(":", 1)
                data[f"metadata.{sub_k.strip()}"] = sub_v.strip().strip('"').strip("'")
            else:
                data[current_key] = f"{data[current_key]} {stripped}".strip()
            continue
        if ":" in raw:
            key, val = raw.split(":", 1)
            current_key = key.strip()
            cleaned = val.strip()
            if cleaned in {">-", "|", ">", "|-"}:
                cleaned = ""
            data[current_key] = cleaned
    return data, None


def scan_text_hazards(rel_path: str, text: str) -> list[str]:
    """Check markdown/text content for prompt-injection and supply-chain hazards."""
    errors: list[str] = []
    if INVISIBLE_CHARS_RE.search(text):
        errors.append(f"{rel_path}: contains invisible or bidi-override Unicode characters")
    if HTML_COMMENT_RE.search(text):
        errors.append(f"{rel_path}: contains HTML comment (disallowed hidden-instruction vector)")
    for lineno, line in enumerate(text.splitlines(), 1):
        for pat, label in DANGEROUS_PAYLOAD_PATTERNS:
            if pat.search(line):
                errors.append(f"{rel_path}:{lineno}: disallowed {label}")
    return errors


def check_skills(root: Path) -> list[str]:
    """Validate skill inventory, markdown-only packaging, frontmatter, and security."""
    errors: list[str] = []
    skills_dir = root / "skills"
    if not skills_dir.is_dir():
        return ["missing skills/ directory"]

    found = {p.name for p in skills_dir.iterdir() if p.is_dir() and not p.name.startswith(".")}
    extra = sorted(found - CANONICAL_SKILLS)
    missing = sorted(CANONICAL_SKILLS - found)
    if extra:
        errors.append(f"unexpected skill(s) beyond {len(CANONICAL_SKILLS)}-skill cap: {', '.join(extra)}")
    if missing:
        errors.append(f"missing canonical skill(s): {', '.join(missing)}")

    for path in sorted(skills_dir.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        if path.suffix.lower() in DISALLOWED_EXTENSIONS or os.access(path, os.X_OK):
            errors.append(f"{rel}: executable or script file inside skills/ violates markdown-only pack")
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            errors.append(f"{rel}: non-UTF-8/binary file inside skills/")
            continue

        errors.extend(scan_text_hazards(rel, text))

        if path.name == "SKILL.md":
            skill_name = path.parent.name
            line_count = len(text.splitlines())
            if line_count > MAX_SKILL_LINES:
                errors.append(f"{rel}: {line_count} lines exceeds lean budget ({MAX_SKILL_LINES})")
            fm, fm_err = parse_frontmatter(text)
            if fm_err:
                errors.append(f"{rel}: {fm_err}")
            else:
                name = fm.get("name", "")
                desc = fm.get("description", "")
                compat = fm.get("compatibility", "")
                if name != skill_name:
                    errors.append(f"{rel}: frontmatter name '{name}' != '{skill_name}'")
                if len(name) > MAX_SKILL_NAME_LEN or not SKILL_NAME_RE.match(name):
                    errors.append(f"{rel}: invalid agentskills.io name '{name}'")
                if not (15 <= len(desc) <= MAX_DESC_LEN):
                    errors.append(
                        f"{rel}: description length {len(desc)} outside 15..{MAX_DESC_LEN} range"
                    )
                if not fm.get("license"):
                    errors.append(f"{rel}: missing agentskills.io license field")
                if not compat or len(compat) > MAX_COMPAT_LEN:
                    errors.append(f"{rel}: compatibility missing or exceeds {MAX_COMPAT_LEN} chars")
                if not fm.get("metadata.author") or not fm.get("metadata.version"):
                    errors.append(f"{rel}: metadata must include author and version")
            if PLAN_WRITE_RE.search(text) and not PLAN_NEGATION_RE.search(text):
                errors.append(f"{rel}: encourages writing plan/draft/graph.md")
    return errors


def extract_gfm_headings(text: str) -> set[str]:
    """Extract GitHub-style heading anchors outside fenced code blocks."""
    anchors: set[str] = set()
    in_fence = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence and line.startswith("#"):
            raw = line.lstrip("#").strip().lower()
            anchors.add(re.sub(r"[^a-z0-9 _-]", "", raw).replace(" ", "-"))
    return anchors


def check_support_docs(root: Path) -> list[str]:
    """Check project-kit, templates, evals, references, examples, parity pairs, and README links."""
    errors: list[str] = []
    for folder in ("project-kit", "templates", "evals", "references"):
        base = root / folder
        if not base.is_dir():
            errors.append(f"missing {folder}/ directory")
            continue
        for path in sorted(base.rglob("*.md")):
            rel = path.relative_to(root).as_posix()
            errors.extend(scan_text_hazards(rel, path.read_text(encoding="utf-8")))

    examples = root / "examples.md"
    if examples.exists():
        errors.extend(scan_text_hazards("examples.md", examples.read_text(encoding="utf-8")))

    for a_rel, b_rel in PARITY_PAIRS:
        a, b = root / a_rel, root / b_rel
        if not a.exists() or not b.exists():
            errors.append(f"parity pair missing: {a_rel} <-> {b_rel}")
        elif a.read_text(encoding="utf-8") != b.read_text(encoding="utf-8"):
            errors.append(f"parity mismatch: {a_rel} != {b_rel}")

    readme = root / "README.md"
    if readme.exists():
        text = readme.read_text(encoding="utf-8")
        readme_headings = extract_gfm_headings(text)
        for match in re.finditer(r"\[[^\]]+\]\(#([^)]+)\)", text):
            anchor = match.group(1)
            if anchor not in readme_headings:
                errors.append(f"README.md: missing internal anchor #{anchor}")
        for match in re.finditer(r"\[[^\]]+\]\((\./[^)#]+)(?:#([^)]+))?\)", text):
            rel_target, anchor = match.group(1), match.group(2)
            target = (root / rel_target).resolve()
            if not target.exists():
                errors.append(f"README.md: broken link {rel_target}")
                continue
            if anchor and target.is_file():
                if anchor not in extract_gfm_headings(target.read_text(encoding="utf-8")):
                    errors.append(f"README.md: missing anchor #{anchor} in {rel_target}")
    return errors


def check_claude_plugin(root: Path) -> list[str]:
    """Validate .claude-plugin/plugin.json and marketplace.json manifests."""
    errors: list[str] = []
    plugin_path = root / ".claude-plugin" / "plugin.json"
    market_path = root / ".claude-plugin" / "marketplace.json"

    for p in (plugin_path, market_path):
        if not p.is_file():
            errors.append(f"missing {p.relative_to(root).as_posix()}")

    if errors:
        return errors

    try:
        plugin = json.loads(plugin_path.read_text(encoding="utf-8"))
        market = json.loads(market_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f".claude-plugin JSON parse error: {exc}"]

    if plugin.get("name") != "skidora":
        errors.append(".claude-plugin/plugin.json: name must be 'skidora'")
    if not plugin.get("version") or not plugin.get("description"):
        errors.append(".claude-plugin/plugin.json: missing version or description")
    if plugin.get("skills") != "./skills/":
        errors.append(".claude-plugin/plugin.json: skills must point to './skills/'")

    owner = market.get("owner")
    plugins = market.get("plugins")
    if not market.get("name") or not isinstance(owner, dict) or not owner.get("name"):
        errors.append(".claude-plugin/marketplace.json: missing name or owner.name")
    if not isinstance(plugins, list) or not any(
        isinstance(item, dict) and item.get("name") == "skidora" for item in plugins
    ):
        errors.append(".claude-plugin/marketplace.json: plugins must list 'skidora'")
    return errors


def audit_repo(root: Path) -> list[str]:
    """Run all pack security and integrity checks against root."""
    return check_skills(root) + check_support_docs(root) + check_claude_plugin(root)


def main() -> int:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
    errors = audit_repo(root)
    if errors:
        print(f"FAIL: {len(errors)} pack audit issue(s) found:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1
    print(
        f"PASS: {len(CANONICAL_SKILLS)}/{len(CANONICAL_SKILLS)} skills clean "
        f"(markdown-only, zero injection hazards, {len(PARITY_PAIRS)}/{len(PARITY_PAIRS)} parity synced)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
