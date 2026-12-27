# WAAAGH's Linux Dev Env

## What's in this repo

### Desktop & Terminal
- [x] DE: [KDE Plasma](https://kde.org/) configs
- [x] Wayland desktop: [Niri](https://github.com/YaLTeR/niri) + [Noctalia v5](https://noctalia.dev/), Tokyo Night palette, Omarchy wallpaper, dual-monitor layout and native idle locking — [setup guide](docs/niri-noctalia.md)
- [x] Terminal: [Alacritty](https://alacritty.org/) (installed via mise, with a locally managed desktop entry) + [Cosmic Term](https://github.com/pop-os/cosmic-term) configs
- [x] Terminal multiplexer: [tmux](https://github.com/tmux/tmux) config only (tmux is not installed by this repo)
- [x] Terminal multiplexer: [zellij](https://zellij.dev/) (auto-installed)
- [x] Shell prompt: [Starship](https://starship.rs/) configs
- [x] Shell: [Zsh](https://zsh.org/) without a framework — hand-written `.zshrc` with lazy-loaded zsh-autosuggestions, zsh-syntax-highlighting, zsh-history-substring-search, zsh-completions and fzf integration (Ctrl+R/T, Alt+C), plus [Bash](https://www.gnu.org/software/bash/)
- [x] File manager: [Yazi](https://yazi-rs.github.io/) (auto-installed)
- [x] Font: monospace font set to [Monaspace Nerd Fonts](https://monaspace.githubnext.com/) (auto-installed)

### AI Coding Agents (all via Bitwarden secret injection)
- [x] [Claude Code](https://github.com/anthropics/claude-code) — `mise run cc`
- [x] [OpenCode](https://opencode.ai) — `mise run oc`
- [x] [Pi](https://github.com/anthropics/pi) — `mise run pi`
- [x] [Codex CLI](https://github.com/openai/codex) — `mise run codex`
- [x] [Antigravity CLI](https://github.com/google-antigravity/antigravity-cli) — `mise run agy`

### Dev Tools (managed by [mise](https://mise.jdx.dev/))
- [x] Languages: Python 3.15, Node LTS, Go latest, Rust latest
- [x] Package managers: [uv](https://docs.astral.sh/uv/), [bun](https://bun.sh/)
- [x] CLI tools: [k9s](https://k9scli.io/), [ripgrep](https://github.com/BurntSushi/ripgrep), [GitHub CLI](https://cli.github.com/), [rtk](https://github.com/anthropics/rtk)
- [x] Web / AI tools: [vibe-kanban](https://github.com/nickhould/vibe-kanban), [Orca IDE](https://github.com/stablyai/orca) (`orca-ide`), and [Magpie](https://github.com/yetone/magpie), configured in `dotfiles/dot_config/mise/conf.d/*.toml.tmpl`
- [x] Skills: [skillshare](https://github.com/runkids/skillshare) for cross-tool AI skill sync

### Dotfile management: [chezmoi](https://www.chezmoi.io/)
- [x] Pinned tools and fonts installed by chezmoi lifecycle script: mise, Monaspace fonts, skillshare, lazyssh, yazi, zellij
- [x] The external installer records installed asset checksums in `~/.local/state/chezmoi-externals/` to skip re-downloads
- [x] Alacritty desktop entry: local chezmoi template using the stable mise shim, independent of the compositor's PATH
- [x] Encryption: age-encrypted files for personal tokens. The `backup/` directory is outside the chezmoi source root (`.chezmoiroot` = `dotfiles/`) and is never applied by `chezmoi apply`.

### Other
- [x] Agent configs: GSD (`~/.gsd`), Pi (`~/.pi`)
- [x] Rust: Cargo config (`~/.cargo`)
- [x] X11: `~/.Xresources`, `~/.xinitrc`, `~/.xprofile`
- [x] SSH & OpenClaw (private dirs)
- [GPG key backup and restore guide](backup/gnupg/README.md)

### Niri / Noctalia notes

- The monitor layout targets this machine: `DP-1` at 3840×2160 / 150% scale, with `HDMI-A-1` rotated 90° on the right. Adjust connector names and geometry on other machines.
- `Super+T` opens Alacritty; `Super+D` opens the Noctalia application launcher. Alacritty launches through the mise shim because a graphical session may not inherit shell PATH settings.
- Noctalia handles notifications; the managed user-service mask disables mako to prevent competing notification daemons. The mako package is not uninstalled.
- Niri and Noctalia must already be installed. See the [desktop guide](docs/niri-noctalia.md) for first-apply state overrides, lockscreen testing and rollback details.

## Screenshot

![](./screen.png)

## How to install

### Quick start

Supported scope: Linux (Debian/Ubuntu and Arch/CachyOS) is the primary target; some managed tools have macOS/Windows definitions, but the desktop and setup scripts are Linux-oriented.

Debian/Ubuntu prerequisites:

```bash
sudo apt install git fontconfig zsh curl cmake g++ pkg-config libfontconfig1-dev libxcb-xfixes0-dev libxkbcommon-dev python3 fzf unzip zsh-autosuggestions zsh-syntax-highlighting
```

Arch/CachyOS prerequisites:

```bash
sudo pacman -S --needed git fontconfig zsh curl base-devel cmake pkgconf libxcb libxkbcommon python zsh-autosuggestions zsh-syntax-highlighting zsh-history-substring-search zsh-completions fzf unzip
```

Install chezmoi:

```bash
sh -c "$(curl -fsLS get.chezmoi.io)" -- -b "$HOME/.local/bin"
```

- This repository contains age-encrypted files. Before applying, restore the
  age private key to `~/.config/chezmoi/key.txt` and run `chmod 600
  ~/.config/chezmoi/key.txt` (see "Recovery from another device"). Without
  the private key, `chezmoi apply` cannot decrypt these files.

- Initialize, inspect the proposed changes, then apply. Always review `chezmoi diff` before applying:

```bash
chezmoi init pkking
chezmoi diff
chezmoi apply
```

### Recovery from another device

Install the prerequisites for your supported Linux distribution as listed in [Quick start](#quick-start), then install chezmoi:

```bash
sh -c "$(curl -fsLS get.chezmoi.io)" -- -b "$HOME/.local/bin"
```

- recover age key

```bash
mkdir -p ~/.config/chezmoi
# 将私钥内容写入 key.txt，并设置严格的文件权限
nano ~/.config/chezmoi/key.txt
chmod 600 ~/.config/chezmoi/key.txt
```

- The repository manages `~/.config/chezmoi/chezmoi.yaml` from its template, so no separate `chezmoi.toml` is needed. Restore `key.txt` with mode `600`, then initialize, inspect, and apply:

```bash
chezmoi init pkking
chezmoi diff
chezmoi apply
```

- Restore the GPG key used for the Debian Developer application using the [GPG key backup guide](backup/gnupg/README.md).

~~Install tmux plugins by pressing `Ctrl + a` and `Shift+i`~~

Now all `tmux plugins` will be installed on a new machine due to [this tip](https://github.com/tmux-plugins/tpm/blob/master/docs/automatic_tpm_installation.md)

### Maintenance tasks

- `mise run doctor` — report tool versions/status and check required commands.
- `mise run verify` — run offline tests and repository quality checks.
- `mise run update` — update chezmoi, mise-managed tools, and synced extensions.
- `mise run sync-ext` — manually update/sync skillshare, update Pi extensions, re-add Pi settings, and show source status.
- `mise run bootstrap` — install base languages first, then the remaining tools.
- `mise run cc`, `mise run oc`, `mise run ocacp`, `mise run agy`, `mise run codex`, and `mise run pi` — launch the respective AI agents with Bitwarden-provided Context7 credentials.

After apply, `run_after_90-sync-extensions.sh` syncs skillshare targets and Pi extensions only when the dotfiles source `HEAD` changes. Set `CHEZMOI_SKIP_SYNC_EXTENSIONS=1` to skip it for an apply.

### Handle sensitive data

- Encrypt a file with sensitive data:

```bash
chezmoi add --encrypt <path to file>
```

- Re-encrypt all files when adding a new public key:

```bash
chezmoi re-add --encrypt
```

Feel free to email me or create an issue.

Have fun :)
