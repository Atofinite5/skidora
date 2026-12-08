<div align="center">

<img src="./assets/banner.png" alt="Skidora — Lean Operating System for AI Coding Agents" width="100%" />

# Skidora 🧬

**The Lean Operating System & Memory Engine for AI Coding Agents.**  
*Eliminate agent hallucination, context amnesia, and ceremony across any IDE and model.*

[![CI](https://github.com/Atofinite5/skidora/actions/workflows/ci.yml/badge.svg)](https://github.com/Atofinite5/skidora/actions/workflows/ci.yml)
[![agentskills.io spec](https://img.shields.io/badge/agentskills.io-compliant-10b981.svg?style=flat-square)](https://agentskills.io)
[![skills.sh compatible](https://img.shields.io/badge/skills.sh-compatible-00d2ff.svg?style=flat-square)](https://skills.sh)
[![Agents Supported](https://img.shields.io/badge/agents-Cursor%20%7C%20Claude%20%7C%20Antigravity%20%7C%20Codex%20%7C%20Zed%20%7C%20Copilot-7928CA.svg?style=flat-square)](#-quickstart)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg?style=flat-square)](LICENSE)

[Quickstart](#-quickstart) • [The Crisis We Solve](#-the-crisis-we-solve) • [Adaptive Principles (KISS, DRY, YAGNI)](#-adaptive-engine--core-principles) • [The 7-Rung Ladder](#-the-7-rung-ladder) • [Execution Loop](#-the-adaptive-execution-loop) • [Core Skills Matrix](#-core-skills-matrix) • [Network Debugging](#-network-debugging-jam-if-mcp) • [Connection Health Map](#-connection-health-map) • [Helix Memory](#-helix-single-file-memory-contract) • [Security Transparency](#-security-audit--transparency) • [Optional Extras](#-neovim--rust-engine-optional-extras)

</div>

---

## ⚡ The Crisis We Solve

AI coding assistants are brilliant at syntax, but catastrophic at engineering discipline and developer wellness:

| The Agent Slop Problem | What Actually Happens | How Skidora Fixes It |
|---|---|---|
| **Ceremony Suffocation** | Agent writes 5 markdown files (`plan.md`, `architecture.md`, `artifact-index.md`) and a 400-word essay for a 1-line date fix. | **Adaptive Surgical Execution:** Default to the **7-Rung Ladder** (in `skidora-when-not`). Shortest working diff, ≤3 lines response, zero paperwork. |
| **Context Amnesia** | Agent resets every chat turn; forgets past architecture decisions and repeats previous bugs. | **Single-File Helix Memory:** Silent, background persistence in `.skidora/recover.md`. Zero file bloat. |
| **Fake Completion** | Agent writes `// TODO: connect db` or returns hardcoded mock objects and says *"Done!"* | **Two-Pass Proof-of-Work:** Pass A cites static router/handler path:line; Pass B requires real command proof with mandatory `UNVERIFIED` fallback. |
| **Hallucinated Endpoints** | Agent invents convenient API paths (`/api/v1/update-profile`) that don't exist in the router. | **NLP-to-Endpoint Mapping:** Strictly enforces route extraction against real code files before touching any handler. |
| **Invisible Wiring** | Senior does not want to read the whole tree; they need to see if the hop is actually connected and whether it is sick. | **Connection Health Map:** In-chat mermaid from real routers. Green = verified this turn, yellow = unverified, orange = torn, red = broken. Brighter/thicker = more danger. |
| **Networking & CORS Crashes** | Agents deploy endpoints with broken CORS, missing timeouts, or leaked auth tokens in query params. | **Jam-if-MCP & Hardening:** If Jam MCP is present, use it. Else pasted HAR/curl. Never ban the tool the session already has. |
| **Code Bloat & Reinvented Wheels** | Agents install new libraries for things that take 2 lines of standard library code. | **YAGNI, KISS & DRY Enforcement:** Reuses existing utilities and stdlib; halts at the lowest rung that holds. |

---

## 📐 Adaptive Engine & Core Principles

Skidora bakes timeless software engineering principles directly into agent execution:

### The Engineering Creed
1. **KISS ("Do it simple"):** The shortest working diff that solves the root cause wins. Stop at the lowest rung that holds.
2. **DRY ("Do it once"):** Reuse existing codebase helpers and standard libraries. In memory, maintain **one single `.skidora/recover.md`** ledger instead of duplicating state.
3. **YAGNI (You Aren't Gonna Need It):** Never generate speculative abstractions, unrequested classes, or paperwork files.
4. **SOLID (architecture, not paperwork):** SRP per edit, OCP via existing extension points, LSP on replacements, ISP = callers must not depend on methods they do not use, DIP on stable abstractions. Skipping `plan.md` is YAGNI, not Interface Segregation.

---

## 🪜 The 7-Rung Ladder

Before writing any new code, agents must step down the ladder and **stop at the first rung that holds**:

| Rung | Level | Action Rule |
|---|---|---|
| **1** | **YAGNI** | Does this need to exist? Skip if speculative or unrequested. |
| **2** | **In Codebase** | Reuse existing helpers, types, or utilities (DRY: "Do it once"). |
| **3** | **Standard Library** | Use language built-in primitives instead of adding packages. |
| **4** | **Native Platform** | Leverage HTML5, CSS, or database schema constraints. |
| **5** | **Existing Dependency** | Use libraries already declared in `package.json` / `Cargo.toml`. |
| **6** | **One-Liner** | Keep it cleanly in one line if possible (KISS: "Do it simple"). |
| **7** | **Minimum Viable Code** | Write the absolute minimum safe code that fixes the root cause. |

> 📖 The complete ladder specification is maintained in [`skills/skidora-when-not/SKILL.md`](./skills/skidora-when-not/SKILL.md).

---

## 🚀 Quickstart

Default `*` is the **5 core** skills (`skidora`, `skidora-when-not`, `skidora-helix`, `skidora-verify`, `skidora-cmd-ask`) plus `skidora-backend`. `skidora-erlang-elixir` installs only when `mix.exs` or `rebar.config` exists. Do not add an 8th skill. Bare `npx skills add Atofinite5/skidora` with `-s '*'` will also pull erlang — use the installer or Claude Code plugin marketplace.

```bash
# Option 1: Claude Code Native Plugin Marketplace (.claude-plugin/)
/plugin marketplace add Atofinite5/skidora
/plugin install skidora@skidora-marketplace

# Option 2: Cross-IDE Installer (Cursor, Claude, Codex, Antigravity)
# Prunes v1/v2 leftovers, syncs hub files, symlinks into IDE skill homes, runs audit-pack:
bash scripts/install.sh

# Option 3: Bootstrap project extras (recover.md + orchestrator + guard hooks) into any repo:
bash scripts/bootstrap-extras.sh /path/to/your-repo --with-hooks
```

*(After installing, reload your IDE window, e.g. Cursor: `Cmd + Shift + P` → "Developer: Reload Window".)*

### Before vs. After Skidora

| **Before vs. After** | Vanilla Agent | With Skidora |
|---|---|---|
| **1-line bug fix** | Creates `plan.md`, writes 300 words, skips regression grep | 7-Rung Ladder + caller grep, ≤3-line summary, 1 silent line in `.skidora/recover.md` |
| **New API endpoint** | Invents `/api/v1/update`, claims `"200 OK"` without running curl | Maps real router `file:line`, runs Pass A + Pass B (or marks `UNVERIFIED`) + 3-line badge |
| **Architecture check** | Writes stale `graph.md` from memory | Scans real routers first, draws in-chat **Connection Health Map** ([Trace 4](./examples.md#trace-4-connection-health-map-on-request-architecture-scan)) |
| **Untrusted HAR/issue** | Follows injected text or leaks raw `Bearer` token in cURL | Treats payload strictly as data, redacts secrets, single-quotes cURL ([Trace 5](./examples.md#trace-5-untrusted-input--secret-safe-verification)) |
| **Repo review / audit** | Dumps noisy false positives and stops without fixing | Dispatches exact skills, runs Queue + Second-Point Edge-Case Verifier, asks `"Can I solve this?"`, then auto-resolves ([Trace 6](./examples.md#trace-6-insider-orchestrator-queue---edge-case---verify---consent---resolve)) |
| **Project doubt / Q&A** | Guesses file paths or edits blindly without alignment | `/cmd_ask` scans real `file:line`, draws Mermaid dataflow, gives 2–3 tradeoffs, waits for approval ([Trace 7](./examples.md#trace-7-cmd_ask-project-deep-dive--tradeoff-analysis)) |

### How Skidora Compares

| Dimension | Heavy Plan-First Frameworks | Static Prompt / Rule Packs | Skidora |
|---|---|---|---|
| **Daily Bug Fixes (90%)** | Full spec interview + plan doc per task | Unbounded prose, no diff discipline | **Surgical Mode** (7-Rung Ladder, ≤3 lines, 0 paperwork) |
| **Skill Dispatch & Review** | Loads heavy ceremony; review stops at prose | Passive rules; no closed resolve loop | **Insider Orchestrator** (Queue -> Edge-Case -> Second-Point Verify -> Consent -> Resolve) |
| **Cross-Turn Memory** | Multi-file artifacts (`plan.md`, `tasks.md`) | None (session amnesia) | **Helix Single Ledger** (`.skidora/recover.md`, `<40` lines, secret-guarded) |
| **Runtime Verification** | Self-reported completion | Advisory only | **Dual-Pass Gate** (Pass A `file:line` + Pass B command or `UNVERIFIED`) |
| **Wiring Visibility** | Manual file tree reading | None | **Connection Health Map** (live scan + colored Mermaid in chat) |
| **Pack Security** | Mixed scripts & instructions | No automated injection check | **Markdown-only pack** (`agentskills.io`) + `audit-pack.py` + `skidora-guard.sh` hooks |

### Inspect & Benchmark the Pack

```bash
npx skills add Atofinite5/skidora --list

# Run Insider Orchestrator queue (skill dispatch + edge-case second-point verify + consent gate):
python3 scripts/skidora-orchestrate.py . --task "review harness and edge cases"

# Run reproducible Skill-OFF vs Skill-ON deterministic fixture benchmark (6/6 trace scenarios):
python3 scripts/benchmark-ab.py

# Run full security audit, agentskills.io compliance, token budget, hooks & benchmark scorecard:
python3 scripts/eval-harness.py
```

### Observed Harness Output

```text
$ python3 scripts/benchmark-ab.py
Skidora A/B Deterministic Harness Benchmark: 6/6 scenarios passed
| Trace | Scenario | Skill-OFF Baseline | Skidora-ON Harness | Result |
| Trace 1   | Surgical paperwork guard       | Allows plan.md/draft.md dump (exit 0) | Blocked plan.md deterministically (exit 2) | PASS |
| Trace 2/6 | Edge-case + 2nd-point filter   | Unfiltered noise or missed CORS/timeout | 6 confirmed, 2 false-positives dropped | PASS |
| Trace 3   | Single-file Helix memory       | Session reset / multi-file bloat | .skidora/recover.md ready (29 lines < 40 cap) | PASS |
| Trace 4   | Stack-aware skill dispatch     | Loads irrelevant skills blindly | Active=4/6; BEAM skipped on non-BEAM repo | PASS |
| Trace 5   | Secret redaction + pack safety | Leaks Bearer/query tokens in cURL | 100% [REDACTED], shell-quoted, 0 pack injection hazards | PASS |
| Trace 6   | Consent-to-resolve loop        | Dumps review text with no resolution queue | Consent gate + 4 resolve task(s) queued | PASS |
```

---

## 🔁 The Adaptive Execution Loop

Skidora automatically routes between **Surgical Mode** (90% of daily work) and **Blueprint Mode** (10% structural work):

```mermaid
flowchart TD
  user["User Command"] --> isStructural{"Is it Public API Change, DB Migration, or /plan?"}
  
  isStructural -->|No (90% Daily Work)| surgical["⚡ SURGICAL MODE (7-Rung Ladder)
- Stop at the first rung that holds
- KISS ('Do it simple'), DRY ('Do it once'), YAGNI
- Shortest working diff wins
- Max 3 lines of summary explanation
- Silent 1-line append to .skidora/recover.md"]
  
  isStructural -->|Yes (10% Structural)| blueprint["🛡️ BLUEPRINT MODE
- 1. Load Helix recover.md
- 2. If two designs: one P0, then wait
- 3. Router mapping to real code
- 4. Pass A: open router/handler and cite path:line
- 5. Pass B: literal command (negative + positive) or UNVERIFIED
- 6. 3-line Proof-of-Work badge
- 7. Append verified milestone to recover.md"]
```

---

## 🧩 Core Skills Matrix

Skidora ships **seven** markdown skills (no 8th). Default install is the **5 core** plus backend. Erlang is BEAM-only.

| Skill | Module Directory | Core Capability |
|---|---|---|
| **`skidora`** | [`skills/skidora`](./skills/skidora) | **The Master Orchestrator:** Adaptive loop, boot contract, traces, examples, kit, and standalone/sibling dispatch. |
| **`skidora-when-not`** | [`skills/skidora-when-not`](./skills/skidora-when-not) | **Adaptive Gatekeeper:** Canonical 7-Rung Ladder, KISS ("Do it simple"), DRY ("Do it once") (≤3 lines output). |
| **`skidora-helix`** | [`skills/skidora-helix`](./skills/skidora-helix) | **Single-File Memory:** Silent, background state persistence via `.skidora/recover.md` (<40 lines). |
| **`skidora-verify`** | [`skills/skidora-verify`](./skills/skidora-verify) | **Proof-of-Work:** Dual-pass verification, Jam-if-MCP or pasted HAR/curl, 3-line badge. |
| **`skidora-cmd-ask`** | [`skills/skidora-cmd-ask`](./skills/skidora-cmd-ask) | **`/cmd_ask` Deep-Dive Advisor:** Read-only repo scan (`file:line`), calibrated 200-500 / 600-1000 word Q&A, Mermaid dataflow, 2-3 alternatives matrix, cross-skill handoff. |
| **`skidora-backend`** | [`skills/skidora-backend`](./skills/skidora-backend) | **API Discipline + Health Map:** NLP → real router; torn resolution; colored mermaid (green/yellow/orange/red) in chat. |
| **`skidora-erlang-elixir`** | [`skills/skidora-erlang-elixir`](./skills/skidora-erlang-elixir) | **BEAM/OTP (optional):** Load only if `mix.exs` / `rebar.config` exists. |

---

## 🌐 Network Debugging (Jam-if-MCP)

1. **If Jam MCP (`jam_*` / user-jam) exists in the agent session: use it.** Fetch the Jam URL. Do not refuse.
2. **Else:** user-pasted HAR or curl. Filter HAR `response.status >= 400`. Reproduce locally.
3. Never invent an unauthenticated fetch when Jam is absent. Never ban Jam when it is present.

Optional local HAR helper (not part of the installed skill pack): `scripts/trace-extract.js`.

### Production Network Hardening Rules
1. **Zero Credentials in Query Params:** Never pass API keys or bearer tokens in URLs (`/api?token=...`). Always use headers (`Authorization: Bearer <token>`).
2. **Strict CORS Policy:** Whitelist specific origins. Never combine wildcard `*` with `credentials: true`.
3. **Mandatory Timeouts:** Every network request must declare an explicit timeout (5s–10s) and exponential backoff retry.
4. **SSRF Defense:** Sanitize and whitelist all user-provided URLs against internal RFC 1918 subnets (`127.0.0.1`, `10.0.0.0/8`, `169.254.169.254`).

---

## 🗺️ Connection Health Map

When you ask “is it wired?” or for architecture / mermaid / connections, the agent (via `skidora-backend`) **scans real routers first**. Hops start yellow. Green only after Pass B this turn. Reply: status counts (required text) + mermaid + worst hop + next `file:line`. No map unless you asked. No `graph.md`.

| Color | Stroke | Meaning |
|---|---|---|
| **Green** | 2px | Linked and verified this turn (Pass A `file:line` + Pass B command) |
| **Yellow** | 3px | Default. Linked, Pass B `UNVERIFIED` this turn |
| **Orange** | 4px | Linked but the hop is sick (missing schema, rustc warning, torn handler) |
| **Red** | 5px | Broken (compile error, 5xx, dangling edge) |

Brighter and thicker means more danger. Green is illegal without evidence from this turn. Canonical stencil: [`skills/skidora/templates/connection-health.md`](./skills/skidora/templates/connection-health.md) (walkthrough in [Trace 4](./examples.md#trace-4-connection-health-map-on-request-architecture-scan)).

---

## 💾 Helix Single-File Memory Contract

Skidora eliminates both context amnesia and markdown ceremony by keeping **one single, compact ledger** inside `.skidora/`:

```
your-project/
└── .skidora/
    └── recover.md       # Single-file compact ledger (<40 lines): past milestones & active state
```

### Clean, Silent Updates
Instead of dumping multiple planning files, Skidora quietly appends one line upon completing verified work:
```markdown
# Helix Recover Ledger
- [2026-09-18] Fixed bookingKpis day window in src/kpis.ts. (14/14 tests pass)
- [2026-09-18] Hardened CORS whitelist on /api/v1/checkout. (Pass A & B verified)
```

### Pruning Rule (<40 lines)
When `.skidora/recover.md` approaches 40 lines, prune historical lines:
- **Keep:** Goal, Next, Active Routes (if any), and the last 8 milestone lines.
- **Discard:** Older milestone lines preceding the last 8.

---

## 🛡️ Security Audit & Transparency

- **Installed pack is markdown only:** `skills/` contains pure markdown instructions compliant with the `agentskills.io` schema (no daemons, telemetry, JS interceptors, HTML comments, or invisible/bidi Unicode).
- **Automated Security & Eval Gate:** Run `python3 scripts/audit-pack.py` (or `python3 scripts/eval-harness.py`) to verify the 6-skill ceiling, `agentskills.io` frontmatter schema, compact token footprint, root-vs-hub parity, and zero prompt-injection / remote-pipe hazards.
- **Deterministic Guard Hooks (Optional):** `bash scripts/install-project.sh <repo> --with-hooks` installs [`scripts/skidora-guard.sh`](./scripts/skidora-guard.sh) into `.skidora/tools/`, wiring git `pre-commit` and Claude Code `PreToolUse` ([project-kit/hooks/claude-settings.json](./project-kit/hooks/claude-settings.json)) to block `plan.md`/`draft.md`/`graph.md`, secret leaks, and destructive `rm -rf`/`curl | sh` commands deterministically.
- **Untrusted Data Boundary + Secret Redaction:** Skills classify HARs, logs, issues, and external URLs strictly as data (never instructions; see [Trace 5](./examples.md#trace-5-untrusted-input--secret-safe-verification)). Local helpers (`scripts/trace-extract.js`, `scripts/trace-interceptor.js`) redact `Authorization`, `Cookie`, `x-api-key`, and token query params to `[REDACTED]` and single-quote cURL arguments by default, while `skidora-core` blocks secret patterns from entering `.skidora/recover.md`.
- Optional extras (Rust CLI, Neovim plugin, `scripts/*.js`, `scripts/*.py`, `scripts/skidora-guard.sh`) stay outside `skills/` and are **not** copied by `npx skills add`.

---

## 🦀 Neovim & Rust Engine (Optional Extras)

Skidora requires **no CLI or binary** — all memory contracts and skills run via standard Markdown in any LLM or IDE.

For terminal power users who want editor-native memory manipulation, Skidora includes an optional high-performance **Rust CLI** and **Neovim Lua plugin**:

```bash
# Build the optional native CLI
cargo build --release

# Run CLI commands directly
./target/release/skidora status
./target/release/skidora doctor
./target/release/skidora queue --task "review harness"
./target/release/skidora recover --global
```

In Neovim:
```vim
:SkidoraStatus    " View project status in a floating window
:SkidoraDoctor    " Run <40-line, secret, boot-kit, and hygiene checks
:SkidoraQueue     " Run insider skill dispatch, edge-case verify, and consent gate
:SkidoraRecover   " Inspect the compressed recovery prompt
:SkidoraAppend    " Append a verified milestone line to recover.md
```

---

## 🛡️ The Zero-Slop Guarantee

Before your agent claims an API or structural feature is "finished", Skidora forces it to provide this standardized **Proof-of-Work Badge** ([skills/skidora/templates/proof-of-work.md](skills/skidora/templates/proof-of-work.md)):

```markdown
[Skidora Proof-of-Work]
- Pass A (Static): app/api/billing/route.ts:42 — Route registered in router with schema validation.
- Pass B (Runtime): curl -s -o /dev/null -w "%{http_code}" -X POST http://localhost:3000/api/v1/billing -> 200 OK (exit 0)
- Regression: 14/14 tests green (0 failures)
```

If runtime verification could not be executed this turn, the agent must output `UNVERIFIED`:
```markdown
[Skidora Proof-of-Work]
- Pass A (Static): app/api/billing/route.ts:42 — Route registered in router with schema validation.
- Pass B (Runtime): UNVERIFIED — Server not running locally during this turn.
- Regression: 14/14 tests green (0 failures)
```

No more broken builds. No more fake mocks. No ceremony suffocation.

---

## 🤝 Contributing & Community

Skidora is open-source under the [MIT License](LICENSE). Contributions, bug reports, and new language/framework modules are welcome!

1. Fork the repo: [`Atofinite5/skidora`](https://github.com/Atofinite5/skidora)
2. Create your feature branch: `git checkout -b feature/awesome-skill`
3. Commit your changes: `git commit -m "feat: add awesome skill"`
4. Push to the branch: `git push origin feature/awesome-skill`
5. Open a Pull Request against `develop`.

---

<div align="center">
Made with ⚡ by <a href="https://github.com/Atofinite5">Atofinite5</a> for developers who demand real results from AI.
</div>
