# PROJECT KNOWLEDGE BASE

**Generated:** 2026-12-26
**Branch:** master

> **SYNC RULE**: `CLAUDE.md` is a thin `@AGENTS.md` import and is enforced by `scripts/check-doc-entrypoints.sh`. `AGENTS.md` is the single source of truth; update only this file.

## OVERVIEW
A chezmoi-managed Linux development environment (KDE Plasma, Niri/Noctalia, terminals, shells, and developer tools) with Claude Code, OpenCode, Pi, Codex, and Antigravity CLI launched through mise tasks using Bitwarden secret injection.

## STRUCTURE
```text
.
├── .github/                           # GitHub workflows/templates
├── .chezmoiroot                       # Chezmoi source root pointer
├── .pre-commit-config.yaml            # Local repository hooks
├── README.md                          # User setup and task documentation
├── AGENTS.md                          # Project guidance (single source of truth)
├── CLAUDE.md                          # Thin @AGENTS.md import
├── docs/                              # User guides and historical design notes
├── scripts/                           # Repository checks and maintenance scripts
├── tests/                             # Python contract/unit tests
├── backup/                            # Encrypted GPG key backup (outside chezmoi source)
└── dotfiles/                          # Chezmoi source root; maps to ~/
    ├── .chezmoiignore                # Source ignore rules
    ├── .chezmoidata.toml             # Pinned external asset versions and checksums
    ├── .chezmoiscripts/              # Lifecycle and checksum-pinned external asset installers
    ├── dot_config/
    │   ├── alacritty/                # Terminal and themes
    │   ├── chezmoi/                  # Managed chezmoi.yaml template
    │   ├── cosmic/                   # Cosmic Term
    │   ├── environment.d/            # Environment variables
    │   ├── ezwallpaper/              # Wallpaper rotation config/assets
    │   ├── fontconfig/               # Font configuration
    │   ├── mise/                     # Shared agent-env.sh helper
    │   │   └── conf.d/               # Magpie and Orca tool templates
    │   ├── niri/                     # Niri compositor
    │   ├── noctalia/                 # Noctalia shell and palettes
    │   ├── opencode/                 # OpenCode config and skills
    │   ├── plasma-workspace/         # KDE workspace scripts
    │   ├── sddm-wallpaper-sync/      # SDDM wallpaper config
    │   ├── skillshare/               # Cross-agent skill targets
    │   ├── systemd/user/             # User services
    │   ├── mise.toml                 # Tools and mise tasks
    │   └── starship.toml             # Prompt config
    ├── dot_local/bin/                # User commands, including sync-extensions.sh
    ├── dot_local/lib/                # User command support modules
    ├── dot_local/share/              # User-managed shared assets
    ├── dot_profile                    # Login shell profile
    ├── dot_pi/agent/                 # Pi agent settings
    ├── dot_gsd/agent/                # GSD agent settings
    ├── dot_opencodereview/           # Open Code Review config
    ├── dot_cargo/                    # Rust Cargo config
    ├── dot_bashrc                   # Bash configuration
    ├── dot_bashrc.d/                 # Bash snippets
    ├── dot_zshrc                     # Framework-less Zsh; lazy-loaded plugins and cached init files
    ├── dot_tmux.conf                 # tmux configuration
    ├── dot_xinitrc / dot_xprofile    # X session startup
    ├── dot_Xresources                # X11 resources
    ├── private_dot_ssh/              # Private SSH config
    └── private_dot_openclaw/         # Private OpenClaw config
```

## WHERE TO LOOK
| Task | Location | Notes |
|------|----------|-------|
| Add/Edit Skills | `dotfiles/dot_config/opencode/skills/` | Use skillshare sync workflow |
| Change CLI tools/tasks | `dotfiles/dot_config/mise.toml` | Tool versions and all managed tasks |
| Add mise tool templates | `dotfiles/dot_config/mise/conf.d/` | Per-platform Magpie/Orca definitions |
| Shared agent secrets | `dotfiles/dot_config/mise/agent-env.sh` | Bitwarden unlock and export helpers |
| Setup scripts | `dotfiles/.chezmoiscripts/` | Idempotent lifecycle and checksum-pinned external asset scripts |
| User commands | `dotfiles/dot_local/bin/` | Deployed to `~/.local/bin` |
| Repository checks | `scripts/` | Staged secrets, docs, and CI quality checks |
| Tests | `tests/` | Offline stdlib tests and contracts |
| Templates | `*.tmpl`, `.chezmoidata.toml` | Go-style chezmoi templates |
| AI agent config | `dotfiles/dot_pi/agent/`, `dotfiles/dot_gsd/agent/` | Managed agent settings |
| Shell / prompt / completion | `dotfiles/dot_zshrc`, `dotfiles/dot_config/starship.toml` | Framework-less zsh; caches live in `~/.cache/zsh/` |
| GPG key backup | `backup/gnupg/` | Recovery steps in its README |

## CONVENTIONS
- **Chezmoi**: Never apply automatically without explicit request. Always inspect with `chezmoi diff` before applying.
- **Python**: PEP 8, Google-style docstrings, `snake_case`; type hints recommended.
- **Bash**: Idempotent lifecycle scripts; use `set -euo pipefail` where appropriate.
- **Secrets**: Inject dynamically through Bitwarden/mise; never hardcode.
- **mise tasks**: Agent launch tasks share `agent-env.sh` for Bitwarden and restore the original working directory.

## ANTI-PATTERNS
- Hardcoding secrets.
- Running `chezmoi apply` blindly.
- Ignoring idempotency in `.chezmoiscripts`.

## UNIQUE STYLES
- `mise` manages tools and `chezmoi` manages user dotfiles.
- Zsh has no framework and loads compinit, fzf, syntax-highlighting, and autosuggestions lazily after the first prompt; do not add synchronous `source` calls at the top level of `.zshrc`.
- mise uses shims plus a cached global `[env]` file (`~/.cache/zsh/mise-env.zsh`), rebuilt when mise config, installs, or binary changes, instead of a per-prompt `mise activate` hook.
- Starship is invoked through its real binary with a cached init script (`~/.cache/zsh/starship-init.zsh`) to avoid mise shim overhead per prompt.
- Agent launch tasks use Bitwarden-injected secrets; Pi uses the managed Magpie integration.
- External tools and fonts are installed by checksum-pinned chezmoi lifecycle scripts; versions and asset digests live in `.chezmoidata.toml`.
- Chinese mirrors are configured for Rust and Python; `GOTOOLCHAIN=local` is intentional.

## COMMANDS
```bash
chezmoi diff              # Review changes before applying
chezmoi apply             # Apply reviewed changes
chezmoi add <path>        # Add a managed path
chezmoi edit <path>       # Edit a managed path
chezmoi add --encrypt <p> # Add an encrypted path

mise install              # Install managed tools
mise run bootstrap        # Install languages first, then remaining tools
mise run doctor           # Report versions/status and check required commands
mise run verify           # Run offline tests and quality checks
mise run update           # Update chezmoi, mise tools, and extensions
mise run sync-ext         # Manual skillshare/Pi sync, re-add settings, show status
mise run cc               # Launch Claude Code with Bitwarden secret injection
mise run oc               # Launch OpenCode with Bitwarden secret injection
mise run ocacp            # Launch OpenCode ACP bridge
mise run pi               # Launch Pi with Bitwarden secret injection
mise run codex            # Launch Codex CLI with Bitwarden secret injection
mise run agy              # Launch Antigravity CLI with Bitwarden secret injection
```

`run_after_90-sync-extensions.sh` syncs skillshare targets and Pi extensions after apply when dotfiles `HEAD` changes. Set `CHEZMOI_SKIP_SYNC_EXTENSIONS=1` to skip it.

## ISSUE CHECKPOINTS
- **Resume**: For Issue-driven work, read the Issue and local checkpoint; reconcile discrepancies before continuing.
- **Triggers**: Checkpoint at implementation/review milestones, blocker or authorization changes, and handoff. Coalesce unchanged progress rather than commenting after every tool call.
- **Authorization**: Resolve permission to post checkpoint comments separately from push/PR/merge/deployment permissions. Clarify ambiguous local-only scope; a checkpoint rule grants no remote-write permission.
- **Content**: Record status, branch/exact commit, observed checks and evidence scope, remaining gaps, next action and approval gates. Distinguish local from pushed/deployed work and reported from independently verified results. Exclude secrets and unnecessary machine-specific details.
- **Ownership**: The lead agent reconciles subagent results and owns Issue synchronization; a completed workflow or local documentation commit is not a published checkpoint.
- **Publication**: When authorized, append a checkpoint, preserve history, and update completion checkboxes only against actual acceptance. Read the comment back and record its URL locally.
- **Handoff gate**: Before reporting a milestone complete or handing off, save the local checkpoint and provide either the verified Issue-comment URL or an explicit **Issue not synchronized** notice with the authorization/error blocker and recovery point. Do not silently defer synchronization or treat posting failure as implementation failure.

## DELEGATION AND CONTEXT
- Delegate every repository implementation change—including code, config, scripts, tests, documentation, and agent rules—to subagents; there is no small-change exception. The main session owns overall design, task scope, authorization, orchestration, reconciliation, checkpoints, and final communication. It may perform bounded, read-only verification, but must not implement through shell writes or another workaround.
- Run every implementation and review subagent explicitly on `openai/gpt-6-luna`; the main session uses `gpt-6.1-sol` for overall design and orchestration. If the required subagent model is unavailable, report the blocker; do not fall back to another model or implement in the main session.
- Partition delegated work by task in private branches or worktrees, and preserve pre-existing dirty files. Keep main-session context bounded to relevant excerpts, diff stats, exact commit/worktree status, and concise gate results. Delegate bulk investigation, review, and log reading; retain full outputs and evidence as files, with paths and digests, and request targeted details only for decisions. Avoid routine full-source, transcript, or log dumps.
- Require each handoff to be at most 400 words and state: scope/files and commit or uncommitted status; checks with exit codes/counts; findings, risks, and approval needs; next action; evidence paths. Summaries do not replace verification: distinguish reported results from checks independently verified by the main session and do not overclaim.
- Save a durable local checkpoint before handoff or compaction. For Issue-driven work, follow **ISSUE CHECKPOINTS** above.
