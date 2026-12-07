# WAAAGH's Linux Dev Env

## What's in this repo

### Desktop & Terminal
- [x] DE: [KDE Plasma](https://kde.org/) configs
- [x] Wayland desktop: [Niri](https://github.com/YaLTeR/niri) + [Noctalia v5](https://noctalia.dev/), Tokyo Night palette, Omarchy wallpaper, dual-monitor layout and native idle locking — [setup guide](docs/niri-noctalia.md)
- [x] Terminal: [Alacritty](https://alacritty.org/) (installed via mise, with a locally managed desktop entry) + [Cosmic Term](https://github.com/pop-os/cosmic-term) configs
- [x] Terminal multiplexer: [tmux](https://github.com/tmux/tmux) configs
- [x] Terminal multiplexer: [zellij](https://zellij.dev/) (auto-installed)
- [x] Shell prompt: [Starship](https://starship.rs/) configs
- [x] Shell: [Zsh](https://zsh.org/) (with [Oh My Zsh](https://ohmyz.sh/)) + [Bash](https://www.gnu.org/software/bash/)
- [x] File manager: [Yazi](https://yazi-rs.github.io/) (auto-installed)
- [x] Font: monospace font set to [Monaspace Nerd Fonts](https://monaspace.githubnext.com/) (auto-installed)

### AI Coding Agents (all via Bitwarden secret injection)
- [x] [Claude Code](https://github.com/anthropics/claude-code) — `mise run cc`
- [x] [OpenCode](https://opencode.ai) — `mise run oc`
- [x] [Pi](https://github.com/anthropics/pi) — `mise run pi`
- [x] [Codex CLI](https://github.com/openai/codex) — `mise run codex`
- [x] [Antigravity CLI](https://github.com/google-antigravity/antigravity-cli) — `mise run agy`

### Dev Tools (managed by [mise](https://mise.jdx.dev/))
- [x] Languages: Python 3.13, Node 24, Go, Rust (latest)
- [x] Package managers: [uv](https://docs.astral.sh/uv/), [bun](https://bun.sh/)
- [x] CLI tools: [k9s](https://k9scli.io/), [ripgrep](https://github.com/BurntSushi/ripgrep), [GitHub CLI](https://cli.github.com/), [rtk](https://github.com/anthropics/rtk)
- [x] Web: [vibe-kanban](https://github.com/nickhould/vibe-kanban), [@termly-dev/cli](https://github.com/termly-dev/cli)
- [x] Skills: [skillshare](https://github.com/runkids/skillshare) for cross-tool AI skill sync

### Dotfile management: [chezmoi](https://www.chezmoi.io/)
- [x] External tools auto-installed: mise, oh-my-zsh, monaspace fonts, skillshare, lazyssh, yazi, zellij
- [x] Alacritty desktop entry: local chezmoi template using the stable mise shim, independent of the compositor's PATH
- [x] Encryption: age-encrypted files for personal tokens. The `backup/` directory is outside the chezmoi source root (`.chezmoiroot` = `dotfiles/`) and is never applied by `chezmoi apply`.

### Other
- [x] Agent configs: GSD (`~/.gsd`), Pi (`~/.pi`)
- [x] Rust: Cargo config (`~/.cargo`)
- [x] X11: `~/.Xresources`, `~/.xinitrc`, `~/.xprofile`
- [x] SSH & OpenClaw (private dirs)
- [x] [GPG key backup and restore guide](backup/gnupg/README.md)

### Niri / Noctalia notes

- The monitor layout targets this machine: `DP-1` at 3840×2160 / 150% scale, with `HDMI-A-1` rotated 90° on the right. Adjust connector names and geometry on other machines.
- `Super+T` opens Alacritty; `Super+D` opens the Noctalia application launcher. Alacritty launches through the mise shim because a graphical session may not inherit shell PATH settings.
- Noctalia handles notifications; the managed user-service mask disables mako to prevent competing notification daemons. The mako package is not uninstalled.
- Niri and Noctalia must already be installed. See the [desktop guide](docs/niri-noctalia.md) for first-apply state overrides, lockscreen testing and rollback details.

## Screenshot

![](./screen.png)

## How to install

### Quick start

- Install `git` and `fontconfig` which are used in the process below

For Debian/Ubuntu users:

```bash
sudo apt install git fontconfig zsh curl
sudo apt install cmake g++ pkg-config libfontconfig1-dev libxcb-xfixes0-dev libxkbcommon-dev python3
sh -c "$(curl -fsLS get.chezmoi.io)" -- -b $HOME/.local/bin
```

- This repository contains age-encrypted files. Before applying, restore the
  age private key to `~/.config/chezmoi/key.txt` and run `chmod 600
  ~/.config/chezmoi/key.txt` (see "Recovery from another device"). Without
  the private key, `chezmoi apply` cannot decrypt these files.

- Then initialize and apply the configuration:

```bash
chezmoi init pkking
chezmoi apply
```

### Recovery from another device 

- install deps

```bash
sudo apt install git fontconfig zsh curl
sudo apt install cmake g++ pkg-config libfontconfig1-dev libxcb-xfixes0-dev libxkbcommon-dev python3
sh -c "$(curl -fsLS get.chezmoi.io)" -- -b $HOME/.local/bin
```

- recover age key

```bash
mkdir -p ~/.config/chezmoi
# 将私钥内容写入 key.txt，并设置严格的文件权限
nano ~/.config/chezmoi/key.txt
chmod 600 ~/.config/chezmoi/key.txt
```

- Restore the GPG key used for the Debian Developer application using the [GPG key backup guide](backup/gnupg/README.md).

- place chezmoi age key config in `~/.config/chezmoi/chezmoi.toml`

```toml
# cat ~/.config/chezmoi/chezmoi.toml
encryption = "age"
[age]
    identity = "~/.config/chezmoi/key.txt"
    recipient = "age1..." # 你的公钥（可选配置，解密阶段主要依赖 identity）
```

- init dotfiles

```bash
chezmoi init --apply pkking
```

~~Install tmux plugins by pressing `Ctrl + a` and `Shift+i`~~

Now all `tmux plugins` will be installed on a new machine due to [this tip](https://github.com/tmux-plugins/tpm/blob/master/docs/automatic_tpm_installation.md)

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
