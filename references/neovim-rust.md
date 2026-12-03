# Neovim & Rust Reference

The Rust CLI and Neovim plugin provide local manipulation of Helix memory files (`.skidora/recover.md`).

## Neovim Setup

```lua
vim.opt.runtimepath:prepend("/path/to/skidora/nvim")
```

Commands: `:SkidoraInit`, `:SkidoraStatus`, `:SkidoraDoctor`, `:SkidoraQueue`, `:SkidoraRecover`, `:SkidoraAppend`.

On `VimEnter` / `DirChanged`, if `.skidora/recover.md` exists, status is displayed.

## Agent Rules

- Do not invent a second memory format. Single-file memory lives in `.skidora/recover.md` (`<40` lines, secret-guarded).
- Run `skidora doctor` to verify `.skidora/recover.md`, boot files (`AGENTS.md`/`CLAUDE.md`), and skill hygiene; run `skidora queue` for skill dispatch and edge-case consent review.
- After CLI writes, re-read `.skidora/recover.md` (pass B).
- Rust changes in this repo: `cargo test --workspace` and `cargo clippy --workspace --all-targets -- -D warnings`.
