# Recover prompt

Slug: skidora
Path: .
Updated: 2026-12-03

## Goal
Top-tier lean OS & Helix memory engine for AI coding agents: 6 markdown skills, zero-injection audit gate, Dual-Pass Proof-of-Work, and Connection Health Map.

## Decisions
- Master orchestrator with Surgical (90%) and Blueprint (10%) modes + shared-caller blast-radius check
- Single ledger: `.skidora/recover.md` (<40 lines, auto-pruned to last 8 milestones, secret-guarded)
- Pack security: pure markdown `skills/`, `scripts/audit-pack.py`, Untrusted Data Boundary, and redacted/shell-safe `trace-*.js`
- Dual-pass verification: Pass A `file:line` + Pass B command (or `UNVERIFIED`), independent subagent verification
- Default `*` is 4 core + backend; erlang only on `mix.exs` / `rebar.config`; symlinks cover Cursor/Claude/Codex/Antigravity

## Key files
- skills/skidora/SKILL.md — Master orchestrator & subagent/untrusted-data guards
- skills/skidora-when-not/SKILL.md — 7-Rung Ladder, KISS, DRY, blast-radius grep
- skills/skidora-helix/SKILL.md — Single-file recover.md contract (<40 lines)
- skills/skidora-verify/SKILL.md — Dual-pass verification & anti-mock discipline
- skills/skidora-backend/SKILL.md — NLP-to-router mapping & Connection Health Map
- skills/skidora-erlang-elixir/SKILL.md — Optional BEAM/OTP module
- scripts/audit-pack.py & scripts/install.sh — Pack security gate & cross-IDE symlinker
- crates/skidora-core/src/lib.rs & .github/workflows/ci.yml — Pruning, secret guard, `skidora doctor`, and CI

## Live endpoints
- none (skill pack + optional Rust CLI, not an HTTP app)

## Next
Merge develop into main and verify CI green across all jobs.

## Verified Milestones
- [2026-12-03] Phase 3: Enforced <40-line pruning & secret guard in skidora-core, added `skidora doctor`, `:SkidoraDoctor`, and CI (PR #4).
- [2026-12-03] Phase 5: Added full agentskills.io frontmatter schema + Red-first TDD rule (PR #7).
- [2026-12-03] Phase 6: Added deterministic skidora-guard.sh hooks, --with-hooks project install, and eval-harness.py scorecard (PR #8).
- [2026-12-03] Phase 7-8: Added Insider Orchestrator Queue/Verify/Consent/Resolve + Rust `skidora queue` & `:SkidoraQueue` (PRs #10, #11).
- [2026-12-03] Phase 9-10: Added `.claude-plugin/` marketplace manifests, `benchmark-ab.py` (6/6), and `bootstrap-extras.sh` (PRs #13, #14).
- [2026-12-08] Phase 11: Added `skidora-cmd-ask` (`/cmd_ask` deep-dive & tradeoff advisor), Trace 7, and 7-skill parity.
