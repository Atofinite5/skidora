mod error;
mod paths;
mod templates;

pub use error::{Error, Result};
pub use paths::{default_skill_dir, slug_from_path, ProjectPaths, SkillPaths};

use std::fs;
use std::path::{Path, PathBuf};

use chrono::Local;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Bars {
    pub phase: String,
    pub done: String,
    pub blocked: String,
    pub next: String,
}

impl Default for Bars {
    fn default() -> Self {
        Self {
            phase: "execute".into(),
            done: "—".into(),
            blocked: "—".into(),
            next: "continue from recover.md".into(),
        }
    }
}

impl Bars {
    pub fn render(&self) -> String {
        format!(
            "Phase: {}\nDone: {}\nBlocked: {}\nNext: {}",
            self.phase, self.done, self.blocked, self.next
        )
    }
}

#[derive(Debug, Clone)]
pub struct DraftEntry {
    pub phase: String,
    pub title: String,
    pub intent: String,
    pub did: String,
    pub evidence: String,
    pub open: String,
    pub timestamp: Option<String>,
}

#[derive(Debug, Clone)]
pub struct RecoverPrompt {
    pub slug: String,
    pub path: String,
    pub updated: String,
    pub goal: String,
    pub decisions: String,
    pub key_files: String,
    pub live_endpoints: String,
    pub nlp_map: String,
    pub next: String,
    pub open_risks: String,
}

impl RecoverPrompt {
    pub fn render(&self) -> String {
        format!(
            "# Recover prompt\n\nSlug: {slug}\nPath: {path}\nUpdated: {updated}\n\n## Goal\n{goal}\n\n## Decisions\n{decisions}\n\n## Key files\n{key_files}\n\n## Live endpoints\n{live_endpoints}\n\n## NLP map\n{nlp_map}\n\n## Next\n{next}\n\n## Open risks\n{open_risks}\n",
            slug = self.slug,
            path = self.path,
            updated = self.updated,
            goal = self.goal,
            decisions = dash_block(&self.decisions),
            key_files = dash_block(&self.key_files),
            live_endpoints = dash_block(&self.live_endpoints),
            nlp_map = dash_block(&self.nlp_map),
            next = self.next,
            open_risks = dash_block(&self.open_risks),
        )
    }
}

fn dash_block(value: &str) -> String {
    let trimmed = value.trim();
    if trimmed.is_empty() {
        return "- none".into();
    }
    if trimmed.starts_with('-') || trimmed.starts_with('#') {
        trimmed.to_string()
    } else {
        format!("- {trimmed}")
    }
}

const MAX_RECOVER_LINES: usize = 39;
const MAX_KEPT_MILESTONES: usize = 8;
const ZOMBIE_SKILLS: &[&str] = &[
    "skidora-planning",
    "skidora-gsd",
    "skidora-network",
    "skidora-intake",
    "skidora-graphifier",
    "skidora-frontend",
    "skidora-cd",
    "skidora-security",
    "skidora-agent-handling",
];

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct DoctorCheck {
    pub name: String,
    pub ok: bool,
    pub detail: String,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct DoctorReport {
    pub checks: Vec<DoctorCheck>,
}

impl DoctorReport {
    pub fn all_ok(&self) -> bool {
        self.checks.iter().all(|c| c.ok)
    }

    pub fn render(&self) -> String {
        self.checks
            .iter()
            .map(|c| {
                let tag = if c.ok { "PASS" } else { "FAIL" };
                format!("[{tag}] {}: {}", c.name, c.detail)
            })
            .collect::<Vec<_>>()
            .join("\n")
    }
}

/// Detect common API keys, bearer tokens, or private key blocks before writing memory.
pub fn contains_secret(text: &str) -> Option<&'static str> {
    if text.contains("-----BEGIN ") && text.contains("PRIVATE KEY-----") {
        return Some("private key material");
    }

    let prefixes = [
        "sk-",
        "sk_live_",
        "ghp_",
        "gho_",
        "github_pat_",
        "xoxb-",
        "xoxp-",
        "AKIA",
    ];
    for word in text.split_whitespace() {
        let trimmed = word.trim_matches(|c: char| matches!(c, '"' | '\'' | ',' | ';' | '(' | ')'));
        if prefixes
            .iter()
            .any(|p| trimmed.starts_with(p) && trimmed.len() >= p.len() + 12)
        {
            return Some("API key or token prefix");
        }
    }

    let lower = text.to_ascii_lowercase();
    for part in lower.split("bearer ") {
        if part.len() == lower.len() {
            continue;
        }
        let token = part.split_whitespace().next().unwrap_or("");
        let has_token_shape = token
            .chars()
            .any(|c| c.is_ascii_digit() || matches!(c, '_' | '-' | '.'))
            || token.len() >= 24;
        if token.len() >= 12
            && has_token_shape
            && !token.contains("redacted")
            && !token.starts_with('<')
            && !token.starts_with('[')
        {
            return Some("bearer token");
        }
    }

    None
}

fn ensure_no_secret(text: &str) -> Result<()> {
    if let Some(kind) = contains_secret(text) {
        return Err(Error::Msg(format!(
            "refusing to persist potential {kind} in Helix memory"
        )));
    }
    Ok(())
}

/// Enforce the <40-line Helix ledger contract by keeping header + last 8 milestones.
pub fn prune_recover(text: &str) -> String {
    let lines: Vec<&str> = text.lines().collect();
    if lines.len() <= MAX_RECOVER_LINES {
        let mut out = lines.join("\n");
        if !out.is_empty() {
            out.push('\n');
        }
        return out;
    }

    let marker = "## Verified Milestones";
    let Some(idx) = lines.iter().position(|l| l.trim() == marker) else {
        let mut out = lines
            .iter()
            .take(MAX_RECOVER_LINES)
            .copied()
            .collect::<Vec<_>>()
            .join("\n");
        out.push('\n');
        return out;
    };

    let header: Vec<&str> = lines[..=idx].to_vec();
    let mut milestones: Vec<&str> = lines[idx + 1..]
        .iter()
        .copied()
        .filter(|l| !l.trim().is_empty())
        .collect();

    if milestones.len() > MAX_KEPT_MILESTONES {
        milestones = milestones.split_off(milestones.len() - MAX_KEPT_MILESTONES);
    }

    while header.len() + milestones.len() > MAX_RECOVER_LINES && milestones.len() > 1 {
        milestones.remove(0);
    }

    let mut combined = header;
    combined.extend(milestones);
    let mut out = combined.join("\n");
    out.push('\n');
    out
}

pub fn now_stamp() -> String {
    Local::now().format("%Y-%m-%d %H:%M").to_string()
}

pub fn today() -> String {
    Local::now().format("%Y-%m-%d").to_string()
}

fn write_if_missing(path: &Path, body: &str) -> Result<()> {
    if path.exists() {
        return Ok(());
    }
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent)?;
    }
    fs::write(path, body)?;
    Ok(())
}

pub fn init_project(root: &Path) -> Result<ProjectPaths> {
    let paths = ProjectPaths::new(root);
    fs::create_dir_all(paths.skidora_dir())?;
    fs::create_dir_all(paths.tools())?;
    let recover = templates::RECOVER
        .replace("{slug}", &paths.slug())
        .replace("{path}", &root.display().to_string())
        .replace("{updated}", &today());
    write_if_missing(&paths.recover(), &recover)?;
    Ok(paths)
}

pub fn parse_bars(text: &str) -> Bars {
    let mut bars = Bars::default();
    let mut in_goal = false;
    let mut in_next = false;
    for line in text.lines() {
        let trimmed = line.trim();
        if trimmed == "## Goal" {
            in_goal = true;
            in_next = false;
            continue;
        } else if trimmed == "## Next" {
            in_next = true;
            in_goal = false;
            continue;
        } else if trimmed.starts_with("## ") {
            in_goal = false;
            in_next = false;
        }

        if in_goal && !trimmed.is_empty() && trimmed != "—" {
            bars.done = trimmed.trim_start_matches('-').trim().to_string();
            in_goal = false;
        } else if in_next && !trimmed.is_empty() && trimmed != "—" {
            bars.next = trimmed.trim_start_matches('-').trim().to_string();
            in_next = false;
        } else if let Some(v) = line.strip_prefix("Phase:") {
            bars.phase = v.trim().to_string();
        } else if let Some(v) = line.strip_prefix("Done:") {
            bars.done = v.trim().to_string();
        } else if let Some(v) = line.strip_prefix("Blocked:") {
            bars.blocked = v.trim().to_string();
        } else if let Some(v) = line.strip_prefix("Next:") {
            bars.next = v.trim().to_string();
        }
    }
    bars
}

pub fn read_bars(root: &Path) -> Result<Bars> {
    let paths = ProjectPaths::new(root);
    if !paths.recover().exists() {
        return Err(Error::Missing(paths.recover()));
    }
    let text = fs::read_to_string(paths.recover())?;
    Ok(parse_bars(&text))
}

pub fn append_milestone(root: &Path, milestone: &str) -> Result<()> {
    ensure_no_secret(milestone)?;
    let paths = init_project(root)?;
    let mut text = fs::read_to_string(paths.recover())?;
    let stamp = today();
    let clean = milestone.split_whitespace().collect::<Vec<_>>().join(" ");
    let line = format!("- [{stamp}] {clean}\n");
    if !text.contains("## Verified Milestones") {
        text.push_str("\n## Verified Milestones\n");
    }
    text.push_str(&line);
    let pruned = prune_recover(&text);
    fs::write(paths.recover(), pruned)?;
    Ok(())
}

pub fn append_draft(root: &Path, entry: &DraftEntry, bars: Option<&Bars>) -> Result<Bars> {
    let _paths = init_project(root)?;
    let summary = format!("{}: {} ({})", entry.phase, entry.title, entry.evidence);
    append_milestone(root, &summary)?;
    let mut current = read_bars(root).unwrap_or_default();
    if let Some(b) = bars {
        current = b.clone();
    } else {
        current.phase = entry.phase.clone();
        current.done = entry.title.clone();
    }
    Ok(current)
}

pub fn read_recover(root: &Path) -> Result<String> {
    let paths = ProjectPaths::new(root);
    if !paths.recover().exists() {
        return Err(Error::Missing(paths.recover()));
    }
    Ok(fs::read_to_string(paths.recover())?)
}

pub fn write_recover(root: &Path, prompt: &RecoverPrompt) -> Result<PathBuf> {
    let rendered = prompt.render();
    ensure_no_secret(&rendered)?;
    let paths = init_project(root)?;
    let existing = fs::read_to_string(paths.recover()).unwrap_or_default();
    let mut combined = rendered;
    if let Some(pos) = existing.find("## Verified Milestones") {
        let suffix = existing[pos..].trim();
        if !suffix.is_empty() {
            combined.push('\n');
            combined.push_str(suffix);
            combined.push('\n');
        }
    }
    let pruned = prune_recover(&combined);
    fs::write(paths.recover(), pruned)?;
    Ok(paths.recover())
}

pub fn upsert_index(
    skill: &SkillPaths,
    slug: &str,
    path: &str,
    state: &str,
    updated: &str,
) -> Result<PathBuf> {
    let index_path = skill.index();
    if let Some(parent) = index_path.parent() {
        fs::create_dir_all(parent)?;
    }
    let mut text = if index_path.exists() {
        fs::read_to_string(&index_path)?
    } else {
        templates::INDEX.to_string()
    };
    let row = format!("| {slug} | {path} | {state} | {updated} |");
    let mut found = false;
    let mut lines: Vec<String> = Vec::new();
    for line in text.lines() {
        let is_row = line.starts_with('|')
            && !line.contains("---")
            && !line.to_ascii_lowercase().contains("| slug |");
        if is_row {
            let cells: Vec<&str> = line.split('|').map(|s| s.trim()).collect();
            if cells.get(1) == Some(&slug) {
                lines.push(row.clone());
                found = true;
                continue;
            }
        }
        lines.push(line.to_string());
    }
    text = lines.join("\n");
    if !text.ends_with('\n') {
        text.push('\n');
    }
    if !found {
        if !text.ends_with('\n') {
            text.push('\n');
        }
        text.push_str(&row);
        text.push('\n');
    }
    fs::write(&index_path, text)?;
    Ok(index_path)
}

pub fn save_global_recover(skill: &SkillPaths, prompt: &RecoverPrompt) -> Result<PathBuf> {
    let rendered = prompt.render();
    ensure_no_secret(&rendered)?;
    let dest = skill.project_prompt(&prompt.slug);
    if let Some(parent) = dest.parent() {
        fs::create_dir_all(parent)?;
    }
    fs::write(&dest, rendered)?;
    upsert_index(
        skill,
        &prompt.slug,
        &prompt.path,
        prompt.goal.lines().next().unwrap_or("—"),
        &prompt.updated,
    )?;
    Ok(dest)
}

pub fn doctor(root: &Path, skill: Option<&SkillPaths>) -> DoctorReport {
    let mut checks = Vec::new();
    let paths = ProjectPaths::new(root);

    if paths.recover().exists() {
        match fs::read_to_string(paths.recover()) {
            Ok(text) => {
                let count = text.lines().count();
                let line_ok = count <= MAX_RECOVER_LINES;
                let secret_found = contains_secret(&text);
                let ok = line_ok && secret_found.is_none();
                let detail = match (line_ok, secret_found) {
                    (_, Some(kind)) => format!("contains potential {kind}"),
                    (false, None) => format!("{count} lines exceeds <40-line cap"),
                    (true, None) => format!("{count} lines (<40 cap), zero secrets"),
                };
                checks.push(DoctorCheck {
                    name: "recover.md".into(),
                    ok,
                    detail,
                });
            }
            Err(err) => checks.push(DoctorCheck {
                name: "recover.md".into(),
                ok: false,
                detail: format!("unreadable ({err})"),
            }),
        }
    } else {
        checks.push(DoctorCheck {
            name: "recover.md".into(),
            ok: false,
            detail: "missing .skidora/recover.md (run `skidora init`)".into(),
        });
    }

    let has_boot = ["AGENTS.md", "CLAUDE.md"].iter().any(|name| {
        fs::read_to_string(root.join(name))
            .map(|c| c.contains("Skidora"))
            .unwrap_or(false)
    });
    checks.push(DoctorCheck {
        name: "project-kit".into(),
        ok: has_boot,
        detail: if has_boot {
            "AGENTS.md or CLAUDE.md contains Skidora boot contract".into()
        } else {
            "missing Skidora block in AGENTS.md/CLAUDE.md (run scripts/install-project.sh)".into()
        },
    });

    if let Some(parent) = skill.and_then(|sk| sk.root.parent()).filter(|p| p.is_dir()) {
        let zombies: Vec<&str> = ZOMBIE_SKILLS
            .iter()
            .copied()
            .filter(|z| parent.join(z).exists())
            .collect();
        checks.push(DoctorCheck {
            name: "skill-hygiene".into(),
            ok: zombies.is_empty(),
            detail: if zombies.is_empty() {
                format!("clean ({})", parent.display())
            } else {
                format!("legacy v1/v2 skills found: {}", zombies.join(", "))
            },
        });
    }

    DoctorReport { checks }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct SkillRoute {
    pub name: String,
    pub active: bool,
    pub reason: String,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct VerifiedEdgeCase {
    pub id: String,
    pub severity: String,
    pub target: String,
    pub title: String,
    pub proof: String,
    pub skill: String,
    pub action: String,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct QueueReport {
    pub dispatched: Vec<SkillRoute>,
    pub confirmed: Vec<VerifiedEdgeCase>,
    pub filtered_false_positives: usize,
    pub consent_prompt: String,
    pub resolve_queue: Vec<String>,
}

impl QueueReport {
    pub fn render(&self) -> String {
        let active: Vec<&str> = self
            .dispatched
            .iter()
            .filter(|s| s.active)
            .map(|s| s.name.as_str())
            .collect();
        let skipped: Vec<String> = self
            .dispatched
            .iter()
            .filter(|s| !s.active)
            .map(|s| format!("{} ({})", s.name, s.reason))
            .collect();

        let mut out = vec![
            "# Skidora Insider Queue Review".to_string(),
            String::new(),
            format!("Dispatched Skills: {}", active.join(", ")),
        ];
        if !skipped.is_empty() {
            out.push(format!("Skipped Skills: {}", skipped.join("; ")));
        }
        out.push(format!(
            "Queue: [Q1] Dispatch (DONE) -> [Q2] Hunt/Verify ({} confirmed / {} filtered) -> [Q3] Consent",
            self.confirmed.len(),
            self.filtered_false_positives
        ));
        out.push(String::new());
        if self.confirmed.is_empty() {
            out.push("## Verified Edge Cases\n- None".into());
        } else {
            out.push("## Verified Edge Cases".into());
            for item in &self.confirmed {
                out.push(format!(
                    "- [{}] ({}) `{}` — {} [{}]",
                    item.id, item.severity, item.target, item.title, item.proof
                ));
            }
        }
        out.push(String::new());
        out.push(self.consent_prompt.clone());
        if !self.resolve_queue.is_empty() {
            out.push(String::new());
            out.push("## Approved Resolve Queue".into());
            out.extend(self.resolve_queue.iter().cloned());
        }
        out.join("\n")
    }
}

/// Run the local Insider Queue: dispatch matching skills, hunt & second-point verify edge cases,
/// and generate the Consent Gate + Resolve Queue.
pub fn orchestrate_queue(root: &Path, task: &str, approve_all: bool) -> QueueReport {
    let lower = task.to_ascii_lowercase();
    let has_beam = root.join("mix.exs").is_file() || root.join("rebar.config").is_file();
    let has_router = ["app/api", "src/routes", "routes"]
        .iter()
        .any(|p| root.join(p).is_dir());
    let has_tests = ["tests", "test", "__tests__"]
        .iter()
        .any(|p| root.join(p).is_dir());
    let paths = ProjectPaths::new(root);
    let has_recover = paths.recover().is_file();
    let has_boot = ["AGENTS.md", "CLAUDE.md"].iter().any(|f| {
        fs::read_to_string(root.join(f))
            .map(|c| c.contains("Skidora"))
            .unwrap_or(false)
    });
    let has_guard = paths.tools().join("skidora-guard.sh").is_file()
        || root.join("scripts/skidora-guard.sh").is_file()
        || root.join(".git/hooks/pre-commit").is_file();

    let helix_needed = !has_recover
        || ["recover", "resume", "memory", "review", "audit", "queue"]
            .iter()
            .any(|k| lower.contains(k));
    let verify_needed = has_router
        || ["verify", "audit", "review", "test", "security", "queue"]
            .iter()
            .any(|k| lower.contains(k));
    let backend_needed = has_router
        || [
            "route", "api", "endpoint", "cors", "mermaid", "wire", "backend",
        ]
        .iter()
        .any(|k| lower.contains(k));
    let cmd_ask_needed = [
        "/cmd_ask",
        "cmd_ask",
        "explain",
        "how does",
        "why ",
        "doubt",
        "compare",
        "tradeoff",
        "architecture",
        "review",
    ]
    .iter()
    .any(|k| lower.contains(k));

    let dispatched = vec![
        SkillRoute {
            name: "skidora".into(),
            active: true,
            reason: "Master orchestrator & queue controller".into(),
        },
        SkillRoute {
            name: "skidora-when-not".into(),
            active: true,
            reason: "7-Rung Ladder, KISS/DRY, caller blast-radius grep".into(),
        },
        SkillRoute {
            name: "skidora-helix".into(),
            active: helix_needed,
            reason: if helix_needed {
                "Manage single-file .skidora/recover.md (<40 lines)".into()
            } else {
                "No session memory update requested".into()
            },
        },
        SkillRoute {
            name: "skidora-verify".into(),
            active: verify_needed,
            reason: if verify_needed {
                "Dual-pass proof and second-point verification".into()
            } else {
                "Surgical mode only".into()
            },
        },
        SkillRoute {
            name: "skidora-cmd-ask".into(),
            active: cmd_ask_needed,
            reason: if cmd_ask_needed {
                "Calibrated /cmd_ask Q&A, diagram, and 2-3 alternatives matrix".into()
            } else {
                "No /cmd_ask or architectural Q&A intent detected".into()
            },
        },
        SkillRoute {
            name: "skidora-backend".into(),
            active: backend_needed,
            reason: if backend_needed {
                "Router surface or backend intent detected".into()
            } else {
                "No router/API intent detected".into()
            },
        },
        SkillRoute {
            name: "skidora-erlang-elixir".into(),
            active: has_beam,
            reason: if has_beam {
                "mix.exs or rebar.config present (BEAM/OTP)".into()
            } else {
                "Skipped: non-BEAM repository".into()
            },
        },
    ];

    let mut confirmed = Vec::new();
    let mut filtered_false_positives = 0usize;
    let mut next_id = 1usize;
    let mut push_issue =
        |severity: &str, target: &str, title: &str, proof: &str, skill: &str, action: &str| {
            confirmed.push(VerifiedEdgeCase {
                id: format!("E{next_id}"),
                severity: severity.into(),
                target: target.into(),
                title: title.into(),
                proof: proof.into(),
                skill: skill.into(),
                action: action.into(),
            });
            next_id += 1;
        };

    for slop in [
        "plan.md",
        "draft.md",
        "graph.md",
        ".skidora/plan.md",
        ".skidora/draft.md",
        ".skidora/graph.md",
    ] {
        if root.join(slop).exists() {
            push_issue(
                "P0",
                &format!("{slop}:1"),
                "Disallowed multi-file paperwork artifact exists",
                "Verified file present on disk",
                "skidora-helix",
                &format!("Consolidate into .skidora/recover.md and remove {slop}"),
            );
        }
    }

    if !has_recover {
        push_issue(
            "P1",
            ".skidora/recover.md:1",
            "Missing single-file Helix memory ledger",
            "Verified .skidora/recover.md does not exist",
            "skidora-helix",
            "Run `skidora init` to create .skidora/recover.md",
        );
    } else if let Ok(text) = fs::read_to_string(paths.recover()) {
        let count = text.lines().count();
        if count > MAX_RECOVER_LINES {
            push_issue(
                "P1",
                &format!(".skidora/recover.md:{count}"),
                "Helix ledger exceeds <40-line cap",
                "Line count verified above 39",
                "skidora-helix",
                "Prune older milestones beyond last 8",
            );
        }
        if let Some(kind) = contains_secret(&text) {
            push_issue(
                "P0",
                ".skidora/recover.md:1",
                "Potential secret stored in recover.md",
                &format!("Second-point scan matched {kind}"),
                "skidora-helix",
                "Remove secret and replace with [REDACTED]",
            );
        }
    }

    if !has_boot {
        push_issue(
            "P1",
            "AGENTS.md:1",
            "Repo lacks Skidora boot contract",
            "Checked AGENTS.md & CLAUDE.md; neither mentions Skidora",
            "skidora",
            "Run scripts/install-project.sh to append boot contract",
        );
    }

    if !has_guard {
        push_issue(
            "P1",
            ".skidora/tools/skidora-guard.sh:1",
            "Deterministic guard hook not installed",
            "Checked .skidora/tools & .git/hooks/pre-commit; none present",
            "skidora-verify",
            "Install guard hook with --with-hooks",
        );
    }

    if has_router {
        if has_tests {
            filtered_false_positives += 1;
        } else {
            push_issue(
                "P1",
                "routes:1",
                "Router directory present with no tests directory",
                "Checked tests/, test/, __tests__; none found",
                "skidora-verify",
                "Add negative (401/400) + positive (200) integration tests",
            );
        }
    }

    let consent_prompt = match confirmed.len() {
        0 => "No confirmed issues found; nothing to resolve.".into(),
        1 => "Can I solve this 1 confirmed issue now? (all / P0 only / #ids / skip)".into(),
        n => format!("Can I solve these {n} confirmed issues now? (all / P0 only / #ids / skip)"),
    };

    let resolve_queue = if approve_all {
        confirmed
            .iter()
            .map(|c| {
                format!(
                    "- [{}] (via `{}`) `{}` -> {}",
                    c.id, c.skill, c.target, c.action
                )
            })
            .collect()
    } else {
        Vec::new()
    };

    QueueReport {
        dispatched,
        confirmed,
        filtered_false_positives,
        consent_prompt,
        resolve_queue,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tempfile::tempdir;

    #[test]
    fn slug_from_folder() {
        assert_eq!(slug_from_path(Path::new("/tmp/My App")), "my-app");
        assert_eq!(slug_from_path(Path::new("/tmp/skidora")), "skidora");
    }

    #[test]
    fn init_is_idempotent_and_creates_recover_only() {
        let dir = tempdir().unwrap();
        init_project(dir.path()).unwrap();
        assert!(dir.path().join(".skidora/recover.md").exists());
        // Verify that draft.md, plan.md, graph.md are NOT created!
        assert!(!dir.path().join(".skidora/draft.md").exists());
        assert!(!dir.path().join(".skidora/plan.md").exists());
        assert!(!dir.path().join(".skidora/graph.md").exists());
        assert!(dir.path().join(".skidora/tools").is_dir());
    }

    #[test]
    fn milestone_appends_to_recover() {
        let dir = tempdir().unwrap();
        init_project(dir.path()).unwrap();
        append_milestone(dir.path(), "Fixed 14/14 tests in auth module").unwrap();
        let text = fs::read_to_string(dir.path().join(".skidora/recover.md")).unwrap();
        assert!(text.contains("Fixed 14/14 tests in auth module"));
    }

    #[test]
    fn recover_round_trip() {
        let dir = tempdir().unwrap();
        init_project(dir.path()).unwrap();
        append_milestone(dir.path(), "Verified initial setup").unwrap();
        let prompt = RecoverPrompt {
            slug: "demo".into(),
            path: dir.path().display().to_string(),
            updated: "2026-09-16".into(),
            goal: "ship memory cli".into(),
            decisions: "rust core plus nvim shim".into(),
            key_files: "crates/skidora-core/src/lib.rs — memory".into(),
            live_endpoints: "none".into(),
            nlp_map: "recover -> skidora recover".into(),
            next: "wire nvim".into(),
            open_risks: "none".into(),
        };
        write_recover(dir.path(), &prompt).unwrap();
        let text = read_recover(dir.path()).unwrap();
        assert!(text.contains("Slug: demo"));
        assert!(text.contains("ship memory cli"));
        assert!(text.contains("Verified initial setup"));
    }

    #[test]
    fn append_prunes_to_stay_under_40_lines() {
        let dir = tempdir().unwrap();
        init_project(dir.path()).unwrap();
        for i in 1..=25 {
            append_milestone(dir.path(), &format!("Milestone #{i}")).unwrap();
        }
        let text = read_recover(dir.path()).unwrap();
        assert!(text.lines().count() < 40);
        assert!(text.contains("Milestone #25"));
        assert!(!text.contains("Milestone #1\n"));
    }

    #[test]
    fn rejects_secrets_in_memory() {
        let dir = tempdir().unwrap();
        init_project(dir.path()).unwrap();
        let err = append_milestone(dir.path(), "Used ghp_1234567890abcdef123456").unwrap_err();
        assert!(err.to_string().contains("API key or token prefix"));
        let bearer_err =
            append_milestone(dir.path(), "Authorization: Bearer super_secret_token_1234")
                .unwrap_err();
        assert!(bearer_err.to_string().contains("bearer token"));
        append_milestone(
            dir.path(),
            "Enabled Bearer authentication and redacted header",
        )
        .unwrap();
        append_milestone(dir.path(), "Authorization: Bearer [REDACTED]").unwrap();
    }

    #[test]
    fn doctor_checks_recover_boot_and_zombies() {
        let dir = tempdir().unwrap();
        let skills_root = tempdir().unwrap();
        let skill_dir = skills_root.path().join("skidora");
        fs::create_dir_all(&skill_dir).unwrap();
        let skill = SkillPaths::new(&skill_dir);

        let initial = doctor(dir.path(), Some(&skill));
        assert!(!initial.all_ok());

        init_project(dir.path()).unwrap();
        fs::write(dir.path().join("AGENTS.md"), "# Skidora\n").unwrap();
        let healthy = doctor(dir.path(), Some(&skill));
        assert!(healthy.all_ok());

        fs::create_dir_all(skills_root.path().join("skidora-planning")).unwrap();
        let zombie = doctor(dir.path(), Some(&skill));
        assert!(!zombie.all_ok());
        assert!(zombie.render().contains("skidora-planning"));
    }

    #[test]
    fn queue_dispatches_beam_strictly_and_filters_mitigated_routes() {
        let dir = tempdir().unwrap();
        fs::create_dir_all(dir.path().join("routes")).unwrap();
        fs::create_dir_all(dir.path().join("tests")).unwrap();
        let node_rep = orchestrate_queue(dir.path(), "review routes", false);
        assert!(node_rep
            .dispatched
            .iter()
            .any(|s| s.name == "skidora-erlang-elixir" && !s.active));
        assert_eq!(node_rep.filtered_false_positives, 1);
        assert!(node_rep.consent_prompt.contains("Can I solve these"));

        let approved = orchestrate_queue(dir.path(), "review routes", true);
        assert_eq!(approved.resolve_queue.len(), approved.confirmed.len());

        fs::write(dir.path().join("mix.exs"), "defmodule Demo do end\n").unwrap();
        let beam_rep = orchestrate_queue(dir.path(), "review otp", false);
        assert!(beam_rep
            .dispatched
            .iter()
            .any(|s| s.name == "skidora-erlang-elixir" && s.active));
        let ask_rep = orchestrate_queue(dir.path(), "/cmd_ask how does otp work", false);
        assert!(ask_rep
            .dispatched
            .iter()
            .any(|s| s.name == "skidora-cmd-ask" && s.active));
    }

    #[test]
    fn index_upsert_replaces_same_slug() {
        let dir = tempdir().unwrap();
        let skill = SkillPaths::new(dir.path());
        upsert_index(&skill, "my-app", "/a", "wip", "2026-09-16").unwrap();
        upsert_index(&skill, "other", "/b", "done", "2026-09-16").unwrap();
        upsert_index(&skill, "my-app", "/a", "done", "2026-09-17").unwrap();
        let text = fs::read_to_string(skill.index()).unwrap();
        assert_eq!(text.matches("| my-app |").count(), 1);
        assert!(text.contains("| my-app | /a | done | 2026-09-17 |"));
        assert!(text.contains("| other | /b | done | 2026-09-16 |"));
    }
}
