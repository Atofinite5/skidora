use std::path::PathBuf;
use std::process::ExitCode;

use clap::{Parser, Subcommand};
use skidora_core::{
    append_milestone, doctor, init_project, orchestrate_queue, read_bars, read_recover,
    save_global_recover, today, write_recover, Error, ProjectPaths, RecoverPrompt, SkillPaths,
};

#[derive(Parser)]
#[command(
    name = "skidora",
    about = "Helix single-file memory engine for Skidora projects",
    version
)]
struct Cli {
    /// Project root (defaults to current directory)
    #[arg(long, global = true)]
    path: Option<PathBuf>,

    /// Skill pack root for --global recover (defaults to $SKIDORA_HOME or ~/.cursor/skills/skidora)
    #[arg(long, global = true)]
    skill_dir: Option<PathBuf>,

    #[command(subcommand)]
    command: Commands,
}

#[derive(Subcommand)]
enum Commands {
    /// Create .skidora/recover.md single ledger
    Init,
    /// Print Goal / Phase / Next from recover.md
    Status,
    /// Append one verified milestone line to .skidora/recover.md
    Append {
        /// Milestone description and proof
        #[arg(long)]
        milestone: String,
    },
    /// Backward-compatible alias to append a milestone
    Draft {
        #[arg(long)]
        phase: String,
        #[arg(long)]
        title: String,
        #[arg(long, default_value = "—")]
        evidence: String,
    },
    /// Validate recover.md (<40 lines, zero secrets), boot kit, and skill hygiene
    Doctor,
    /// Run insider skill dispatch, edge-case verification queue, and consent gate
    #[command(visible_alias = "orchestrate")]
    Queue {
        /// Task description used to dispatch matching skills
        #[arg(long, default_value = "review harness and edge cases")]
        task: String,
        /// Approve all confirmed issues into the resolve queue
        #[arg(long)]
        approve: bool,
        /// Exit non-zero if any confirmed issue remains
        #[arg(long)]
        strict: bool,
    },
    /// Print or rewrite the tiny recover prompt
    Recover {
        #[arg(long)]
        goal: Option<String>,
        #[arg(long)]
        next: Option<String>,
        #[arg(long)]
        decisions: Option<String>,
        /// Also write memory/projects/<slug>.md and upsert the skill index
        #[arg(long)]
        global: bool,
    },
}

fn project_root(cli: &Cli) -> PathBuf {
    cli.path
        .clone()
        .unwrap_or_else(|| std::env::current_dir().expect("cwd"))
}

fn main() -> ExitCode {
    if let Err(err) = run() {
        eprintln!("{err}");
        return ExitCode::from(1);
    }
    ExitCode::SUCCESS
}

fn run() -> skidora_core::Result<()> {
    let cli = Cli::parse();
    let root = project_root(&cli);
    match cli.command {
        Commands::Init => {
            let paths = init_project(&root)?;
            println!("{}", paths.recover().display());
        }
        Commands::Status => {
            let bars = read_bars(&root)?;
            println!("{}", bars.render());
        }
        Commands::Append { milestone } => {
            append_milestone(&root, &milestone)?;
            println!("Appended milestone to .skidora/recover.md");
        }
        Commands::Draft {
            phase,
            title,
            evidence,
        } => {
            let summary = format!("{phase}: {title} ({evidence})");
            append_milestone(&root, &summary)?;
            println!("Appended milestone to .skidora/recover.md");
        }
        Commands::Doctor => {
            let skill = match &cli.skill_dir {
                Some(dir) => SkillPaths::new(dir),
                None => SkillPaths::default(),
            };
            let report = doctor(&root, Some(&skill));
            println!("{}", report.render());
            if !report.all_ok() {
                return Err(Error::Msg("doctor found failing checks".into()));
            }
        }
        Commands::Queue {
            task,
            approve,
            strict,
        } => {
            let report = orchestrate_queue(&root, &task, approve);
            println!("{}", report.render());
            if strict && !report.confirmed.is_empty() {
                return Err(Error::Msg("queue found confirmed issues".into()));
            }
        }
        Commands::Recover {
            goal,
            next,
            decisions,
            global,
        } => {
            let rewrite = goal.is_some() || next.is_some() || decisions.is_some();
            if rewrite {
                let paths = ProjectPaths::new(&root);
                let existing = read_recover(&root).unwrap_or_default();
                let prompt = RecoverPrompt {
                    slug: paths.slug(),
                    path: root.display().to_string(),
                    updated: today(),
                    goal: goal.unwrap_or_else(|| {
                        value_after(&existing, "## Goal").unwrap_or_else(|| "—".into())
                    }),
                    decisions: decisions.unwrap_or_else(|| "none".into()),
                    key_files: value_after(&existing, "## Key files")
                        .unwrap_or_else(|| "none".into()),
                    live_endpoints: value_after(&existing, "## Live endpoints")
                        .unwrap_or_else(|| "none".into()),
                    nlp_map: value_after(&existing, "## NLP map").unwrap_or_else(|| "none".into()),
                    next: next.unwrap_or_else(|| {
                        value_after(&existing, "## Next").unwrap_or_else(|| "—".into())
                    }),
                    open_risks: value_after(&existing, "## Open risks")
                        .unwrap_or_else(|| "none".into()),
                };
                write_recover(&root, &prompt)?;
                if global {
                    let skill = match &cli.skill_dir {
                        Some(dir) => SkillPaths::new(dir),
                        None => SkillPaths::default(),
                    };
                    save_global_recover(&skill, &prompt)?;
                }
            } else {
                init_project(&root)?;
                if global {
                    let paths = ProjectPaths::new(&root);
                    let skill = match &cli.skill_dir {
                        Some(dir) => SkillPaths::new(dir),
                        None => SkillPaths::default(),
                    };
                    let text = read_recover(&root)?;
                    let prompt = RecoverPrompt {
                        slug: paths.slug(),
                        path: root.display().to_string(),
                        updated: today(),
                        goal: value_after(&text, "## Goal").unwrap_or_else(|| "—".into()),
                        decisions: value_after(&text, "## Decisions")
                            .unwrap_or_else(|| "none".into()),
                        key_files: value_after(&text, "## Key files")
                            .unwrap_or_else(|| "none".into()),
                        live_endpoints: value_after(&text, "## Live endpoints")
                            .unwrap_or_else(|| "none".into()),
                        nlp_map: value_after(&text, "## NLP map").unwrap_or_else(|| "none".into()),
                        next: value_after(&text, "## Next").unwrap_or_else(|| "—".into()),
                        open_risks: value_after(&text, "## Open risks")
                            .unwrap_or_else(|| "none".into()),
                    };
                    save_global_recover(&skill, &prompt)?;
                }
            }
            print!("{}", read_recover(&root)?);
        }
    }
    Ok(())
}

fn value_after(text: &str, heading: &str) -> Option<String> {
    let mut take = false;
    let mut buf = String::new();
    for line in text.lines() {
        if line.trim() == heading {
            take = true;
            continue;
        }
        if take && line.starts_with("## ") {
            break;
        }
        if take {
            buf.push_str(line);
            buf.push('\n');
        }
    }
    let v = buf.trim().to_string();
    if v.is_empty() {
        None
    } else {
        Some(v)
    }
}
