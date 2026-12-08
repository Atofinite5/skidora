#!/usr/bin/env python3
"""Unit tests for scripts/skidora-orchestrate.py covering skill dispatch, edge-case hunt, second-point verification, and consent resolve loop."""

import importlib.util
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("skidora_orchestrate", ROOT / "scripts" / "skidora-orchestrate.py")
orch = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
sys.modules[SPEC.name] = orch
SPEC.loader.exec_module(orch)


class OrchestratorTests(unittest.TestCase):
    def test_beam_skill_dispatched_only_when_mix_exists(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            node_repo = Path(tmp) / "node_app"
            node_repo.mkdir()
            (node_repo / "package.json").write_text('{"name":"demo"}', encoding="utf-8")
            node_rep = orch.orchestrate(node_repo, "fix bug in auth")
            beam = [d for d in node_rep["dispatched_skills"] if d["name"] == "skidora-erlang-elixir"][0]
            cmd_ask = [d for d in node_rep["dispatched_skills"] if d["name"] == "skidora-cmd-ask"][0]
            self.assertFalse(beam["active"])
            self.assertFalse(cmd_ask["active"])

            ask_rep = orch.orchestrate(node_repo, "/cmd_ask how does auth work here?")
            cmd_ask_on = [d for d in ask_rep["dispatched_skills"] if d["name"] == "skidora-cmd-ask"][0]
            self.assertTrue(cmd_ask_on["active"])

            beam_repo = Path(tmp) / "beam_app"
            beam_repo.mkdir()
            (beam_repo / "mix.exs").write_text("defmodule Demo.MixProject do end\n", encoding="utf-8")
            beam_rep = orch.orchestrate(beam_repo, "review otp worker")
            beam2 = [d for d in beam_rep["dispatched_skills"] if d["name"] == "skidora-erlang-elixir"][0]
            self.assertTrue(beam2["active"])

    def test_second_point_verifier_filters_false_positives_and_confirms_real_edge_cases(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "src").mkdir()
            # Real issue: fetch without timeout + wildcard CORS with credentials + TODO stub
            (repo / "src" / "bad.ts").write_text(
                'export const cors = { origin: "*", credentials: true };\n'
                'export async function callApi(url: string) {\n'
                '  // TODO: handle retries\n'
                '  return fetch(url);\n'
                '}\n',
                encoding="utf-8",
            )
            # Mitigated case: fetch WITH AbortController timeout & CORS without credentials -> should be filtered as FALSE_POSITIVE!
            (repo / "src" / "good.ts").write_text(
                'export const publicCors = { origin: "*" };\n'
                'export async function safeCall(url: string) {\n'
                '  return fetch(url, { signal: AbortSignal.timeout(5000) });\n'
                '}\n',
                encoding="utf-8",
            )

            report = orch.orchestrate(repo, "audit security and network edge cases")
            titles = [c["title"] for c in report["confirmed_issues"]]
            targets = [c["target"] for c in report["confirmed_issues"]]

            self.assertTrue(any("src/bad.ts:1" == t for t in targets))
            self.assertTrue(any("src/bad.ts:3" == t for t in targets))
            self.assertTrue(any("src/bad.ts:4" == t for t in targets))
            self.assertFalse(any("src/good.ts" in t for t in targets))
            self.assertGreaterEqual(report["filtered_false_positives"], 2)
            self.assertRegex(report["consent_prompt"], r"Can I solve th(?:is 1 confirmed issue|ese \d+ confirmed issues) now\?")

            # Now test consent -> resolve queue + safe harness auto-apply!
            approved = orch.orchestrate(repo, "audit security", approve="all", apply_safe=True)
            self.assertTrue(len(approved["resolve_queue"]) >= 3)
            self.assertTrue((repo / ".skidora" / "recover.md").is_file())
            self.assertTrue((repo / "AGENTS.md").is_file())
            self.assertTrue((repo / ".skidora" / "tools" / "skidora-guard.sh").is_file())

    def test_live_skidora_repo_has_zero_code_false_positives(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Copy live repo excluding .skidora and confirm harness audit on clean repo
            copy_dir = Path(tmp) / "skidora"
            shutil.copytree(ROOT, copy_dir, ignore=shutil.ignore_patterns(".git", "target", ".skidora"))
            rep = orch.orchestrate(copy_dir, "verify harness")
            # Code-level edge cases on live repo should be 0 confirmed (only missing .skidora/recover.md in copy without .skidora)
            code_issues = [c for c in rep["confirmed_issues"] if not c["category"].startswith("harness-")]
            self.assertEqual(code_issues, [])


if __name__ == "__main__":
    unittest.main()
