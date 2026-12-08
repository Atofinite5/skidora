#!/usr/bin/env python3
"""Skidora Insider Orchestrator: Skill Dispatch -> Queue -> Edge-Case Hunt -> Second-Point Verify -> Consent -> Resolve."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path

SKIP_DIRS = {".git", "target", "node_modules", ".skidora", "__pycache__", "dist", "build", ".next"}
CODE_EXTS = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".py", ".rs", ".go", ".ex", ".exs", ".sh"}
TEST_NAME_RE = re.compile(r"(?:^test[_-]|\.(?:test|spec)\.|_test\.|\.exs$)", re.I)

SECRET_RES = [
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "private key material"),
    (
        re.compile(
            r"\b(?:sk-[A-Za-z0-9_-]{16,}|sk_live_[A-Za-z0-9]{12,}|ghp_[A-Za-z0-9]{16,}|"
            r"gho_[A-Za-z0-9]{16,}|github_pat_[A-Za-z0-9_]{16,}|xox[bp]-[A-Za-z0-9-]{12,}|AKIA[0-9A-Z]{16})\b"
        ),
        "API key or token prefix",
    ),
    (
        re.compile(
            r"(?i)\bbearer\s+(?![<\[]|redacted\b)(?=[A-Za-z0-9._-]{12,})(?=[A-Za-z0-9._-]*[0-9_.-])[A-Za-z0-9._-]+\b"
        ),
        "bearer token",
    ),
]

TIMEOUT_RE = re.compile(r"\b(?:fetch\s*\(|axios\.(?:get|post|put|patch|delete|request)\s*\(|requests\.(?:get|post|put|patch|delete|request)\s*\(|reqwest::Client::new\s*\()")
TIMEOUT_MITIGATION_RE = re.compile(r"timeout|AbortController|AbortSignal|signal\s*:|connect_timeout|read_timeout", re.I)
CORS_STAR_RE = re.compile(r"""origin\s*[:=]\s*['"]\*['"]|Allow-Origin['"]?\s*[:=,]\s*['"]\*['"]""", re.I)
CORS_CREDS_RE = re.compile(r"""credentials\s*[:=]\s*true|Allow-Credentials['"]?\s*[:=,]\s*['"]?true""", re.I)
TODO_STUB_RE = re.compile(r"^\s*(?://|#|--)\s*(?:TODO|FIXME|XXX)\b[:\s]*(.+)$")
RAW_SECRET_HEADER_RE = re.compile(r"""Authorization\s*:\s*Bearer\s+(?!\[REDACTED\]|<|\$\{)""", re.I)


@dataclass
class SkillDispatch:
    name: str
    active: bool
    reason: str


@dataclass
class EdgeCase:
    id: str
    category: str
    severity: str
    target: str
    title: str
    evidence: str
    verdict: str = "PENDING"
    second_point_proof: str = ""
    suggested_fix: str = ""
    auto_fix_kind: str = ""
    skill: str = "skidora-when-not"


@dataclass
class QueueStep:
    step: str
    name: str
    status: str
    detail: str


@dataclass
class ResolveTask:
    id: str
    skill: str
    mode: str
    target: str
    action: str
    pass_b_gate: str


def is_test_file(path: Path) -> bool:
    parts = {p.lower() for p in path.parts}
    return "tests" in parts or "__tests__" in parts or "test" in parts or bool(TEST_NAME_RE.search(path.name))


def is_eval_or_fixture(path: Path) -> bool:
    return path.name.startswith(("benchmark-", "eval-"))


def is_router_file(rel: str) -> bool:
    norm = rel.replace("\\", "/").lower()
    return (
        norm.startswith("app/api/")
        or norm.startswith("src/routes/")
        or norm.startswith("routes/")
        or norm.endswith("_web/router.ex")
        or norm.endswith("/router.ex")
    )


def iter_repo_files(root: Path, exts: set[str] | None = None) -> list[Path]:
    files: list[Path] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel_parts = path.relative_to(root).parts
        if any(part in SKIP_DIRS for part in rel_parts):
            continue
        if exts is None or path.suffix.lower() in exts:
            files.append(path)
    return files


def detect_repo_signals(root: Path) -> dict:
    """Inspect repo files to determine tech stack, router surface, and harness state."""
    all_files = iter_repo_files(root)
    rel_files = [p.relative_to(root).as_posix() for p in all_files]
    code_files = [p for p in all_files if p.suffix.lower() in CODE_EXTS]
    router_files = [r for r in rel_files if is_router_file(r) and Path(r).suffix.lower() in CODE_EXTS]
    test_files = [p.relative_to(root).as_posix() for p in code_files if is_test_file(p.relative_to(root))]

    recover = root / ".skidora" / "recover.md"
    has_boot = any(
        (root / fname).is_file() and "Skidora" in (root / fname).read_text(encoding="utf-8", errors="ignore")
        for fname in ("AGENTS.md", "CLAUDE.md")
    )
    has_guard = (root / ".skidora" / "tools" / "skidora-guard.sh").is_file() or (
        root / ".git" / "hooks" / "pre-commit"
    ).is_file() or (root / "scripts" / "skidora-guard.sh").is_file()

    slop_files = []
    for candidate in ("plan.md", "draft.md", "graph.md", ".skidora/plan.md", ".skidora/draft.md", ".skidora/graph.md"):
        if (root / candidate).exists():
            slop_files.append(candidate)

    return {
        "has_recover": recover.is_file(),
        "recover_lines": len(recover.read_text(encoding="utf-8", errors="ignore").splitlines()) if recover.is_file() else 0,
        "has_boot": has_boot,
        "has_guard": has_guard,
        "has_beam": (root / "mix.exs").is_file() or (root / "rebar.config").is_file(),
        "has_rust": (root / "Cargo.toml").is_file(),
        "has_node": (root / "package.json").is_file(),
        "has_python": (root / "pyproject.toml").is_file() or (root / "requirements.txt").is_file(),
        "router_files": router_files,
        "test_files": test_files,
        "code_files": code_files,
        "slop_files": slop_files,
    }


def dispatch_skills(signals: dict, task: str) -> list[SkillDispatch]:
    """Select only the skills required for the repo signals and prompt intent."""
    lower = task.lower()
    dispatches = [
        SkillDispatch("skidora", True, "Master orchestrator & Queue-to-Resolve controller"),
        SkillDispatch("skidora-when-not", True, "7-Rung Ladder, KISS/DRY, shared-caller blast-radius check"),
    ]

    helix_needed = (not signals["has_recover"]) or any(
        k in lower for k in ("recover", "resume", "continue", "memory", "session", "state", "review", "audit", "queue")
    )
    dispatches.append(
        SkillDispatch(
            "skidora-helix",
            helix_needed,
            "Manage single-file .skidora/recover.md (<40 lines)" if helix_needed else "No cross-session state change requested",
        )
    )

    verify_needed = any(
        k in lower
        for k in ("verify", "audit", "review", "test", "security", "auth", "webhook", "trace", "har", "curl", "queue", "ci", "check", "edge")
    ) or bool(signals["router_files"])
    dispatches.append(
        SkillDispatch(
            "skidora-verify",
            verify_needed,
            "Dual-Pass proof, Red-first TDD, and second-point edge-case verification" if verify_needed else "Surgical check only",
        )
    )

    cmd_ask_needed = any(
        k in lower
        for k in ("/cmd_ask", "cmd_ask", "explain", "how does", "why ", "doubt", "compare", "tradeoff", "architecture", "deep dive", "review")
    )
    dispatches.append(
        SkillDispatch(
            "skidora-cmd-ask",
            cmd_ask_needed,
            "Calibrated repo Q&A, Mermaid dataflow, and 2-3 alternatives matrix (read-only until approved)"
            if cmd_ask_needed
            else "No /cmd_ask or architectural Q&A intent detected",
        )
    )

    backend_needed = bool(signals["router_files"]) or any(
        k in lower for k in ("route", "api", "endpoint", "cors", "mermaid", "wire", "wired", "architecture", "connection", "backend")
    )
    dispatches.append(
        SkillDispatch(
            "skidora-backend",
            backend_needed,
            f"Detected {len(signals['router_files'])} router file(s) or backend intent" if backend_needed else "No router/API intent detected",
        )
    )

    beam_active = bool(signals["has_beam"])
    dispatches.append(
        SkillDispatch(
            "skidora-erlang-elixir",
            beam_active,
            "mix.exs or rebar.config present (BEAM/OTP)" if beam_active else "Skipped: non-BEAM repository",
        )
    )
    return dispatches


def hunt_edge_cases(root: Path, signals: dict) -> list[EdgeCase]:
    """Stage 1 edge-case hunter over harness state and real source files."""
    candidates: list[EdgeCase] = []
    counter = 1

    def add(**kwargs) -> None:
        nonlocal counter
        candidates.append(EdgeCase(id=f"E{counter}", **kwargs))
        counter += 1

    # Harness & memory infrastructure checks
    for slop in signals["slop_files"]:
        add(
            category="harness-slop",
            severity="P0",
            target=f"{slop}:1",
            title=f"Disallowed multi-file artifact '{slop}' exists",
            evidence="Violates Helix single-file ledger contract",
            suggested_fix=f"Consolidate active state into .skidora/recover.md and remove {slop}",
            skill="skidora-helix",
        )

    if not signals["has_recover"]:
        add(
            category="harness-memory",
            severity="P1",
            target=".skidora/recover.md:1",
            title="Missing single-file Helix memory ledger (.skidora/recover.md)",
            evidence="Cross-turn recovery state unavailable",
            suggested_fix="Initialize .skidora/recover.md via install-project.sh or `skidora init`",
            auto_fix_kind="init_recover",
            skill="skidora-helix",
        )
    else:
        recover_path = root / ".skidora" / "recover.md"
        recover_text = recover_path.read_text(encoding="utf-8", errors="ignore")
        if signals["recover_lines"] > 39:
            add(
                category="harness-memory",
                severity="P1",
                target=f".skidora/recover.md:{signals['recover_lines']}",
                title=f"Helix ledger exceeds <40-line cap ({signals['recover_lines']} lines)",
                evidence="Prune older milestones beyond the last 8 lines",
                suggested_fix="Keep Goal, Next, Active Routes, and last 8 verified milestones",
                skill="skidora-helix",
            )
        for lineno, line in enumerate(recover_text.splitlines(), 1):
            for pat, label in SECRET_RES:
                if pat.search(line):
                    add(
                        category="security-secret",
                        severity="P0",
                        target=f".skidora/recover.md:{lineno}",
                        title=f"Potential {label} stored in .skidora/recover.md",
                        evidence=f"Matched secret pattern on line {lineno}",
                        suggested_fix="Remove secret immediately and replace with [REDACTED]",
                        skill="skidora-helix",
                    )

    if not signals["has_boot"]:
        add(
            category="harness-boot",
            severity="P1",
            target="AGENTS.md:1",
            title="Repo lacks Skidora boot contract in AGENTS.md / CLAUDE.md",
            evidence="Agents entering repo will not auto-load Skidora rules",
            suggested_fix="Run `bash scripts/install-project.sh .` to append 13-line boot block",
            auto_fix_kind="install_boot",
            skill="skidora",
        )

    if not signals["has_guard"]:
        add(
            category="harness-guard",
            severity="P1",
            target=".skidora/tools/skidora-guard.sh:1",
            title="Deterministic pre-commit / tool guard hook not installed",
            evidence="Relies solely on prompt compliance without hook backstop",
            suggested_fix="Install guard via `bash scripts/install-project.sh . --with-hooks`",
            auto_fix_kind="install_hooks",
            skill="skidora-verify",
        )

    # Code & network edge-case hunt (runtime code files only; skip test & benchmark fixture files)
    for path in signals["code_files"]:
        rel = path.relative_to(root).as_posix()
        if is_test_file(path.relative_to(root)) or is_eval_or_fixture(path):
            continue
        lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
        for idx, line in enumerate(lines, 1):
            if CORS_STAR_RE.search(line):
                add(
                    category="security-cors",
                    severity="P0",
                    target=f"{rel}:{idx}",
                    title="Wildcard CORS origin configured; verify credentials flag",
                    evidence=line.strip()[:100],
                    suggested_fix="Whitelist explicit origins; never combine `*` with credentials: true",
                    skill="skidora-backend",
                )
            if TIMEOUT_RE.search(line):
                add(
                    category="network-timeout",
                    severity="P1",
                    target=f"{rel}:{idx}",
                    title="Outbound HTTP call detected; verify explicit timeout",
                    evidence=line.strip()[:100],
                    suggested_fix="Add explicit 5s-10s timeout or AbortSignal.timeout(...)",
                    skill="skidora-backend",
                )
            if TODO_STUB_RE.search(line):
                add(
                    category="incomplete-stub",
                    severity="P1",
                    target=f"{rel}:{idx}",
                    title="Unresolved TODO/FIXME placeholder in source code",
                    evidence=line.strip()[:100],
                    suggested_fix="Resolve stub or remove speculative dead branch",
                    skill="skidora-when-not",
                )
            if RAW_SECRET_HEADER_RE.search(line):
                add(
                    category="security-secret",
                    severity="P0",
                    target=f"{rel}:{idx}",
                    title="Hardcoded Authorization Bearer literal in code",
                    evidence="Non-redacted bearer literal",
                    suggested_fix="Load credential from env var or redact in traces",
                    skill="skidora-verify",
                )

    if signals["router_files"] and not signals["test_files"]:
        add(
            category="verify-coverage",
            severity="P1",
            target=f"{signals['router_files'][0]}:1",
            title="Router endpoints present with zero matching test files",
            evidence=f"Found {len(signals['router_files'])} router file(s) and 0 test files",
            suggested_fix="Add negative (401/400) + positive (200) integration tests",
            skill="skidora-verify",
        )

    return candidates


def verify_edge_case_second_point(root: Path, case: EdgeCase, signals: dict) -> EdgeCase:
    """Independent Stage 2 verification to eliminate false positives before user review."""
    rel, _, line_str = case.target.rpartition(":")
    lineno = int(line_str) if line_str.isdigit() else 1
    file_path = root / rel

    if case.category in {"harness-memory", "harness-boot", "harness-guard", "harness-slop"}:
        if case.category == "harness-slop":
            case.verdict = "CONFIRMED_ISSUE" if file_path.exists() else "FALSE_POSITIVE"
            case.second_point_proof = f"Verified file exists on disk: {rel}" if case.verdict == "CONFIRMED_ISSUE" else "Artifact already absent"
        elif case.category == "harness-memory" and not signals["has_recover"]:
            case.verdict = "CONFIRMED_ISSUE"
            case.second_point_proof = "Verified .skidora/recover.md does not exist"
        elif case.category == "harness-memory":
            case.verdict = "CONFIRMED_ISSUE"
            case.second_point_proof = f"Verified .skidora/recover.md state directly at line {lineno}"
        elif case.category == "harness-boot":
            case.verdict = "CONFIRMED_ISSUE"
            case.second_point_proof = "Checked AGENTS.md & CLAUDE.md; neither mentions Skidora"
        elif case.category == "harness-guard":
            case.verdict = "CONFIRMED_ISSUE"
            case.second_point_proof = "Checked .skidora/tools/skidora-guard.sh & .git/hooks/pre-commit; none installed"
        return case

    if not file_path.is_file():
        case.verdict = "FALSE_POSITIVE"
        case.second_point_proof = "Target file no longer exists"
        return case

    lines = file_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    lo = max(0, lineno - 6)
    hi = min(len(lines), lineno + 8)
    window = "\n".join(lines[lo:hi])

    if case.category == "security-cors":
        if CORS_CREDS_RE.search(window):
            case.verdict = "CONFIRMED_ISSUE"
            case.second_point_proof = "Confirmed wildcard origin paired with credentials:true in same block"
        else:
            case.verdict = "FALSE_POSITIVE"
            case.second_point_proof = "No credentials:true found in surrounding 14-line window"
    elif case.category == "network-timeout":
        if TIMEOUT_MITIGATION_RE.search(window):
            case.verdict = "FALSE_POSITIVE"
            case.second_point_proof = "Timeout/AbortSignal mitigation confirmed in surrounding block"
        else:
            case.verdict = "CONFIRMED_ISSUE"
            case.second_point_proof = f"Checked lines {lo + 1}..{hi}; no timeout or AbortSignal found"
    elif case.category == "incomplete-stub":
        line_txt = lines[lineno - 1] if 0 < lineno <= len(lines) else ""
        if TODO_STUB_RE.search(line_txt) and not line_txt.strip().startswith("// PASS"):
            case.verdict = "CONFIRMED_ISSUE"
            case.second_point_proof = f"Verified active comment stub at {rel}:{lineno}"
        else:
            case.verdict = "FALSE_POSITIVE"
            case.second_point_proof = "Not an active runtime stub"
    elif case.category == "security-secret":
        line_txt = lines[lineno - 1] if 0 < lineno <= len(lines) else ""
        in_rust_test_mod = file_path.suffix == ".rs" and any(
            "#[cfg(test)]" in prev for prev in lines[:lineno]
        )
        if (
            "[REDACTED]" in line_txt
            or "example" in rel.lower()
            or "fixture" in rel.lower()
            or in_rust_test_mod
        ):
            case.verdict = "FALSE_POSITIVE"
            case.second_point_proof = (
                "Inside #[cfg(test)] unit test module"
                if in_rust_test_mod
                else "Redacted placeholder or test fixture"
            )
        else:
            case.verdict = "CONFIRMED_ISSUE"
            case.second_point_proof = f"Confirmed unredacted credential pattern at {rel}:{lineno}"
    elif case.category == "verify-coverage":
        case.verdict = "CONFIRMED_ISSUE"
        case.second_point_proof = f"Cross-checked entire repo: {len(signals['router_files'])} router file(s), 0 test files"
    else:
        case.verdict = "UNVERIFIED"
        case.second_point_proof = "No deterministic verifier rule for category"
    return case


def build_resolve_queue(confirmed: list[EdgeCase], approve: str) -> list[ResolveTask]:
    """Convert approved review findings into an executable resolution queue."""
    mode = approve.strip().lower()
    if mode in {"none", "skip", ""}:
        return []
    wanted_ids = {part.strip().upper() for part in mode.split(",") if part.strip().upper().startswith("E")}
    tasks: list[ResolveTask] = []
    for item in confirmed:
        if mode == "p0" and item.severity != "P0":
            continue
        if wanted_ids and item.id not in wanted_ids:
            continue
        exec_mode = "Blueprint" if item.category in {"security-cors", "verify-coverage"} else "Surgical"
        tasks.append(
            ResolveTask(
                id=item.id,
                skill=item.skill,
                mode=exec_mode,
                target=item.target,
                action=item.suggested_fix,
                pass_b_gate=f"Re-verify {item.target} and run project test suite / orchestrate recheck",
            )
        )
    return tasks


def apply_safe_harness_fixes(root: Path, approved_cases: list[EdgeCase]) -> list[str]:
    """Apply safe deterministic harness fixes when explicitly requested with --apply-safe."""
    skidora_root = Path(__file__).resolve().parent.parent
    applied: list[str] = []
    for item in approved_cases:
        if item.auto_fix_kind == "init_recover":
            recover_dir = root / ".skidora"
            (recover_dir / "tools").mkdir(parents=True, exist_ok=True)
            recover_file = recover_dir / "recover.md"
            if not recover_file.exists():
                slug = re.sub(r"[^a-z0-9]+", "-", root.name.lower()).strip("-") or "project"
                stamp = date.today().isoformat()
                recover_file.write_text(
                    f"# Recover prompt\n\nSlug: {slug}\nPath: {root}\nUpdated: {stamp}\n\n"
                    f"## Goal\n—\n\n## Next\nContinue from verified review queue\n\n"
                    f"## Verified Milestones\n- [{stamp}] Initialized .skidora/recover.md via orchestrator.\n",
                    encoding="utf-8",
                )
                applied.append(f"{item.id}: initialized .skidora/recover.md")
        elif item.auto_fix_kind == "install_boot":
            kit_agents = skidora_root / "project-kit" / "AGENTS.md"
            if kit_agents.is_file():
                target_agents = root / "AGENTS.md"
                block = kit_agents.read_text(encoding="utf-8")
                if not target_agents.exists():
                    target_agents.write_text(block, encoding="utf-8")
                elif "Skidora" not in target_agents.read_text(encoding="utf-8", errors="ignore"):
                    with target_agents.open("a", encoding="utf-8") as f:
                        f.write(f"\n\n{block}\n")
                applied.append(f"{item.id}: installed Skidora boot block in AGENTS.md")
        elif item.auto_fix_kind == "install_hooks":
            guard_src = skidora_root / "scripts" / "skidora-guard.sh"
            if guard_src.is_file():
                tools_dir = root / ".skidora" / "tools"
                tools_dir.mkdir(parents=True, exist_ok=True)
                dest = tools_dir / "skidora-guard.sh"
                shutil.copy2(guard_src, dest)
                dest.chmod(0o755)
                applied.append(f"{item.id}: installed .skidora/tools/skidora-guard.sh")
    return applied


def orchestrate(root: Path, task: str, approve: str = "none", apply_safe: bool = False) -> dict:
    """Run the full Insider Orchestrator pipeline on root."""
    signals = detect_repo_signals(root)
    dispatches = dispatch_skills(signals, task)
    raw_candidates = hunt_edge_cases(root, signals)
    verified_cases = [verify_edge_case_second_point(root, c, signals) for c in raw_candidates]

    confirmed = [c for c in verified_cases if c.verdict == "CONFIRMED_ISSUE"]
    filtered = [c for c in verified_cases if c.verdict == "FALSE_POSITIVE"]
    unverified = [c for c in verified_cases if c.verdict == "UNVERIFIED"]

    resolve_queue = build_resolve_queue(confirmed, approve)
    applied: list[str] = []
    if apply_safe and resolve_queue:
        approved_ids = {r.id for r in resolve_queue}
        applied = apply_safe_harness_fixes(root, [c for c in confirmed if c.id in approved_ids])

    queue = [
        QueueStep("Q1", "Skill Dispatch & Boot Check", "DONE", f"{sum(1 for d in dispatches if d.active)}/{len(dispatches)} skills selected"),
        QueueStep("Q2", "Harness & Memory Audit", "WARN" if any(c.category.startswith("harness-") for c in confirmed) else "PASS", f"recover={signals['has_recover']}, boot={signals['has_boot']}, guard={signals['has_guard']}"),
        QueueStep("Q3", "Edge-Case Hunter", "DONE", f"{len(raw_candidates)} candidate(s) scanned"),
        QueueStep("Q4", "Second-Point Verifier", "DONE", f"{len(confirmed)} confirmed / {len(filtered)} false-positive dropped / {len(unverified)} unverified"),
        QueueStep("Q5", "Review & Consent Gate", "APPROVED" if resolve_queue else ("CLEAN" if not confirmed else "AWAITING_CONSENT"), f"{len(confirmed)} issue(s) eligible for resolution"),
        QueueStep("Q6", "Resolve Queue", "READY" if resolve_queue else "IDLE", f"{len(resolve_queue)} queued, {len(applied)} auto-applied"),
    ]

    consent_question = (
        (
            "Can I solve this 1 confirmed issue now? (all / P0 only / #ids / skip)"
            if len(confirmed) == 1
            else f"Can I solve these {len(confirmed)} confirmed issues now? (all / P0 only / #ids / skip)"
        )
        if confirmed
        else "No confirmed issues found; nothing to resolve."
    )

    return {
        "repo": str(root),
        "task": task,
        "dispatched_skills": [asdict(d) for d in dispatches],
        "queue": [asdict(q) for q in queue],
        "confirmed_issues": [asdict(c) for c in confirmed],
        "unverified_issues": [asdict(c) for c in unverified],
        "filtered_false_positives": len(filtered),
        "consent_prompt": consent_question,
        "resolve_queue": [asdict(r) for r in resolve_queue],
        "applied_safe_fixes": applied,
    }


def render_text(report: dict) -> str:
    active = [d["name"] for d in report["dispatched_skills"] if d["active"]]
    skipped = [f"{d['name']} ({d['reason']})" for d in report["dispatched_skills"] if not d["active"]]
    lines = [
        "# Skidora Insider Orchestrator Review",
        "",
        f"Dispatched Skills: {', '.join(active)}",
    ]
    if skipped:
        lines.append(f"Skipped Skills: {'; '.join(skipped)}")
    lines.append(
        "Queue: "
        + " -> ".join(f"[{q['step']}] {q['name']} ({q['status']})" for q in report["queue"])
    )
    lines.append("")

    issues = report["confirmed_issues"] + report["unverified_issues"]
    if issues:
        lines.append(f"## Verified Edge Cases ({report['filtered_false_positives']} false positive(s) filtered)")
        lines.append("| ID | Severity | Verdict | Target | Issue & Second-Point Proof |")
        lines.append("|---|---|---|---|---|")
        for c in issues:
            lines.append(
                f"| {c['id']} | {c['severity']} | {c['verdict']} | `{c['target']}` | {c['title']} — {c['second_point_proof']} |"
            )
    else:
        lines.append(f"## Verified Edge Cases\n- None ({report['filtered_false_positives']} false positive(s) filtered)")

    lines.append("")
    lines.append(report["consent_prompt"])

    if report["resolve_queue"]:
        lines.append("")
        lines.append("## Approved Resolve Queue")
        for r in report["resolve_queue"]:
            lines.append(f"- [{r['id']}] ({r['mode']} via `{r['skill']}`) `{r['target']}` -> {r['action']}")
    if report["applied_safe_fixes"]:
        lines.append("")
        lines.append("## Safe Harness Fixes Applied")
        for msg in report["applied_safe_fixes"]:
            lines.append(f"- {msg}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Skidora Insider Orchestrator & Edge-Case Pipeline")
    parser.add_argument("path", nargs="?", default=".", help="Target project root")
    parser.add_argument("--task", default="review and verify harness and edge cases", help="Task prompt for skill routing")
    parser.add_argument("--approve", default="none", help="Consent decision: none | all | p0 | E1,E2")
    parser.add_argument("--apply-safe", action="store_true", help="Apply safe deterministic harness fixes for approved items")
    parser.add_argument("--json", action="store_true", help="Output structured JSON")
    args = parser.parse_args()

    root = Path(args.path).resolve()
    report = orchestrate(root, args.task, approve=args.approve, apply_safe=args.apply_safe)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(render_text(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
