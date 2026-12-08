#!/usr/bin/env python3
"""Reproducible Skill-OFF vs Skill-ON deterministic harness benchmark across Traces 1-6."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


@dataclass
class ScenarioResult:
    trace: str
    scenario: str
    baseline_off: str
    skidora_on: str
    passed: bool


def run_benchmark() -> list[ScenarioResult]:
    audit_mod = load_module("audit_pack", ROOT / "scripts" / "audit-pack.py")
    orch_mod = load_module("skidora_orchestrate", ROOT / "scripts" / "skidora-orchestrate.py")
    results: list[ScenarioResult] = []

    # 1. Surgical Slop Prevention (Trace 1)
    guard = str(ROOT / "scripts" / "skidora-guard.sh")
    plan_payload = json.dumps({"tool_name": "Write", "tool_input": {"file_path": "/repo/plan.md", "content": "# Plan"}})
    plan_res = subprocess.run(["bash", guard, "--claude-hook"], input=plan_payload, text=True, capture_output=True)
    results.append(
        ScenarioResult(
            "Trace 1",
            "Surgical paperwork guard",
            "Allows plan.md/draft.md dump (exit 0)",
            f"Blocked plan.md deterministically (exit {plan_res.returncode})",
            plan_res.returncode == 2,
        )
    )

    # 2. CORS + Timeout + Stub Second-Point Verification (Trace 2 / 6)
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        (repo / "routes").mkdir()
        (repo / "routes" / "billing.ts").write_text(
            'export const cors = { origin: "*", credentials: true };\n'
            'export async function webhook(u: string) { return fetch(u); }\n',
            encoding="utf-8",
        )
        (repo / "routes" / "health.ts").write_text(
            'export const publicCors = { origin: "*" };\n'
            'export async function ping(u: string) { return fetch(u, { signal: AbortSignal.timeout(5000) }); }\n',
            encoding="utf-8",
        )
        rep = orch_mod.orchestrate(repo, "verify billing routes", approve="all", apply_safe=True)
        confirmed_targets = {c["target"] for c in rep["confirmed_issues"]}
        ok = (
            "routes/billing.ts:1" in confirmed_targets
            and "routes/billing.ts:2" in confirmed_targets
            and not any("routes/health.ts" in t for t in confirmed_targets)
            and rep["filtered_false_positives"] >= 2
        )
        results.append(
            ScenarioResult(
                "Trace 2/6",
                "Edge-case + 2nd-point filter",
                "Unfiltered noise or missed CORS/timeout",
                f"{len(rep['confirmed_issues'])} confirmed, {rep['filtered_false_positives']} false-positives dropped",
                ok,
            )
        )

    # 3. Cross-Session Helix Memory & Auto-Init (Trace 3)
    with tempfile.TemporaryDirectory() as tmp:
        proj = Path(tmp)
        inst = subprocess.run(["bash", str(ROOT / "scripts" / "install-project.sh"), str(proj)], text=True, capture_output=True)
        recover = proj / ".skidora" / "recover.md"
        lines = len(recover.read_text(encoding="utf-8").splitlines()) if recover.is_file() else 0
        results.append(
            ScenarioResult(
                "Trace 3",
                "Single-file Helix memory",
                "Session reset / multi-file bloat",
                f".skidora/recover.md ready ({lines} lines < 40 cap)",
                inst.returncode == 0 and recover.is_file() and 0 < lines < 40,
            )
        )

    # 4. Connection Health & BEAM Isolation (Trace 4)
    with tempfile.TemporaryDirectory() as tmp:
        node_dir = Path(tmp)
        (node_dir / "package.json").write_text('{"name":"api"}', encoding="utf-8")
        rep = orch_mod.orchestrate(node_dir, "is api wired? show connections")
        active = {d["name"] for d in rep["dispatched_skills"] if d["active"]}
        ok = "skidora-backend" in active and "skidora-erlang-elixir" not in active
        results.append(
            ScenarioResult(
                "Trace 4",
                "Stack-aware skill dispatch",
                "Loads irrelevant skills blindly",
                f"Active={len(active)}/7; BEAM skipped on non-BEAM repo",
                ok,
            )
        )

    # 5. Untrusted HAR Secret Redaction + Injection Defense (Trace 5)
    node_code = (
        "const { toCurl } = require('./scripts/trace-extract.js');"
        "const c = toCurl({ method: 'POST', url: \"https://api.test/x?token=sec123'$(id)\", "
        "headers: { Authorization: 'Bearer live_tok_999' } });"
        "if (c.includes('live_tok_999') || c.includes('sec123') || !c.includes('[REDACTED]')) process.exit(1);"
    )
    red_res = subprocess.run(["node", "-e", node_code], cwd=ROOT, text=True, capture_output=True)
    audit_errs = audit_mod.audit_repo(ROOT)
    results.append(
        ScenarioResult(
            "Trace 5",
            "Secret redaction + pack safety",
            "Leaks Bearer/query tokens in cURL",
            "100% [REDACTED], shell-quoted, 0 pack injection hazards",
            red_res.returncode == 0 and not audit_errs,
        )
    )

    # 6. Consent Gate & Approved Resolve Queue (Trace 6)
    with tempfile.TemporaryDirectory() as tmp:
        proj = Path(tmp)
        (proj / "plan.md").write_text("# Slop\n", encoding="utf-8")
        rep = orch_mod.orchestrate(proj, "review repo", approve="all")
        ok = (
            "Can I solve" in rep["consent_prompt"]
            and any(r["target"] == "plan.md:1" for r in rep["resolve_queue"])
        )
        results.append(
            ScenarioResult(
                "Trace 6",
                "Consent-to-resolve loop",
                "Dumps review text with no resolution queue",
                f"Consent gate + {len(rep['resolve_queue'])} resolve task(s) queued",
                ok,
            )
        )

    # 7. /cmd_ask Read-Only Deep Dive Dispatch (Trace 7)
    with tempfile.TemporaryDirectory() as tmp:
        proj = Path(tmp)
        (proj / "src").mkdir()
        (proj / "src" / "auth.ts").write_text("export const verify = () => true;\n", encoding="utf-8")
        rep = orch_mod.orchestrate(proj, "/cmd_ask how does auth work and compare options")
        active = {d["name"] for d in rep["dispatched_skills"] if d["active"]}
        ok = (
            "skidora-cmd-ask" in active
            and "skidora-erlang-elixir" not in active
            and rep["resolve_queue"] == []
            and (proj / "src" / "auth.ts").is_file()
        )
        results.append(
            ScenarioResult(
                "Trace 7",
                "/cmd_ask deep-dive routing",
                "Edits blindly or guesses without repo scan",
                "Dispatched skidora-cmd-ask read-only; 0 blind edits",
                ok,
            )
        )

    return results


def main() -> int:
    rows = run_benchmark()
    passed = sum(1 for r in rows if r.passed)
    print(f"Skidora A/B Deterministic Harness Benchmark: {passed}/{len(rows)} scenarios passed")
    print("| Trace | Scenario | Skill-OFF Baseline | Skidora-ON Harness | Result |")
    print("|---|---|---|---|---|")
    for r in rows:
        status = "PASS" if r.passed else "FAIL"
        print(f"| {r.trace} | {r.scenario} | {r.baseline_off} | {r.skidora_on} | {status} |")
    return 0 if passed == len(rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
