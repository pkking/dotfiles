# Niri + Noctalia：Tokyo Night 双屏桌面

配置适配本机 Niri 26.04 / Noctalia 5.6.0。使用原生 TOML、锁屏和空闲管理，不依赖旧版 Quickshell IPC、swayidle 或终端屏保。Noctalia 由 systemd user unit 托管；Niri 配置 include 的色彩文件由 Noctalia 的 palette template 更新。本文描述目标配置和手动部署流程；本机部分运行行为已由操作者手工验证，范围见下文，其余验收项仍未验证。

## 效果

- Tokyo Night 深蓝灰底色，蓝色焦点环、紫色辅助色；12px 圆角、12px 窗口间距、柔和阴影。
- Omarchy Tokyo Night 的 sunset lake 壁纸：主屏独立 4K 裁切，副屏独立竖版裁切，避免将横图拉伸变形。
- 悬浮顶栏：主屏保留媒体/托盘/网络，竖屏精简控件；不启动第二套 Waybar。
- 总览显示模糊壁纸背景；桌面不添加时钟/Dock，保持工作空间干净。
- 屏保式锁屏：空闲 5 分钟后渐暗并安全锁屏，双屏大时钟和日期、紧凑密码框；空闲 10 分钟熄屏，输入自动亮屏。不会自动挂起桌面机。
- 这不是 Omarchy 的 terminaltexteffects 动画屏保；全屏终端动画不能代替安全锁屏。

## 显示器布局

```text
                         HDMI-A-1 顶部 y=-240
┌──────────────────────┐ ┌───────────┐
│ DP-1 / G320PRO        │ │ Dell      │
│ 3840×2160 @ 60 Hz     │ │ S2415H    │
│ scale 1.5            │ │ 1920×1080 │
│ 逻辑 2560×1440        │ │ scale 1   │
│ position (0, 0)      │ │ 旋转 90°  │
└──────────────────────┘ │ 1080×1920 │
                         └───────────┘
                         position (2560, -240)
```

副屏与主屏垂直居中，边缘相邻，鼠标可直接跨屏。Niri 的 `transform "90"` 是**逆时针**；若物理屏幕是顺时针转的，改为 `"270"`。若希望顶部对齐，将副屏 `y=-240` 改成 `y=0`。主屏选择已报告支持的 60Hz，不擅自启用 75Hz。

配置启用 `focus-follows-mouse max-scroll-amount="0%"`，让 focused output 跟随指针，使新窗口打开在鼠标所在显示器；`outputs-only=true` 需使用高于 26.04 的 Niri 版本。

副屏窗口也遵循 Niri 滚动平铺：移到竖屏后按 `Super+F` 让当前列占满可用宽度，避免半宽窗口过窄。

## 源文件

| 文件 | 用途 |
|---|---|
| `dotfiles/dot_config/niri/private_config.kdl` | Niri 配置：显示器、窗口外观、include、快捷键和启动项 |
| `dotfiles/dot_config/niri/create_colors.kdl` | create-if-absent 的初始色彩文件；仅首次创建，chezmoi 不覆盖后续内容 |
| `dotfiles/dot_config/noctalia/desktop.toml.tmpl` | 顶栏、壁纸、锁屏、时钟、空闲管理、hooks 和 shell 选项；home 路径由 chezmoi 渲染 |
| `dotfiles/dot_config/noctalia/templates/niri-colors.kdl` | 从当前 Noctalia palette 渲染 `~/.config/niri/colors.kdl` |
| `dotfiles/dot_config/systemd/user/noctalia.service` | 从 Noctalia 上游 unit 复制的 systemd user service，随 Niri 启动 |
| `dotfiles/dot_config/noctalia/palettes/TokyoNight.json` | 自定义 Noctalia v5 配色，不自动修改 GTK、终端或编辑器主题 |
| `dotfiles/dot_local/share/wallpapers/omarchy/` | 原壁纸与横/竖屏裁切，应用到 `~/.local/share/wallpapers/omarchy/` |
| `dotfiles/dot_local/share/applications/alacritty.desktop.tmpl` | 本地管理 Alacritty 桌面条目，使用 mise shim 的绝对路径 |
| `dotfiles/dot_config/systemd/user/symlink_mako.service` | 指向 `/dev/null` 的用户服务 mask，让 Noctalia 接管通知 |

连接器名称针对本机；换显卡接口后需要同时更新 Niri output、Noctalia bar monitor、wallpaper monitors 和 lockscreen widgets output。

### Palette 与配置所有权

Niri 配置以 `include "colors.kdl"` 作为第一个 node。Noctalia `[theme.templates.user.niri]` 从当前 palette 渲染 `~/.config/noctalia/templates/niri-colors.kdl` 到 `$XDG_CONFIG_HOME/niri/colors.kdl`。**颜色键归 Noctalia，结构归 chezmoi**：Niri 配置结构由 chezmoi 管理，palette 颜色文件由 Noctalia 生成，不应把两个所有者混成一个覆盖流程。`dotfiles/dot_config/niri/create_colors.kdl` 只在目标不存在时播种初值，不会覆盖 Noctalia 后续写入的颜色；这样新机器即使 Noctalia 尚未首次启动，也能先通过 Niri include 并启动桌面。

### 窗口模糊

Niri 26.04 的全局窗口模糊使用 `window-rule background-effect`；Noctalia layer-shell 窗口用 `layer-rule`，`noctalia-window-switcher` 单独配置规则。效果参数为 `blur { passes 2; offset 3.0; noise 0.02; saturation 1.0 }`。另外，`debug { honor-xdg-activation-with-invalid-serial }` 是通知触发窗口激活所必需的。Xray 会让模糊背景效果透过窗口显示；非 xray 则仅作用于窗口背景。圆角透明边缘可能露出壁纸（wallpaper bleed），属于合成效果边界。较大的 blur offset 会让顶栏与附着面板之间的接缝更明显，因此保持较低 passes/offset，而非追求强模糊。

### Noctalia shell、hooks 与 nightlight

`[shell]` 启用 `niri_overview_type_to_launch_enabled`、`niri_overview_close_on_launch_enabled` 和 `launch_apps_as_systemd_services`。前两项是 opt-in：允许在 Niri overview 中键入启动应用并在启动后关闭 overview，但会放弃完全一致的原生 overview 键盘焦点状态。

`[hooks]` 除现有 mpvpaper 锁屏/解锁 hooks 外，包含 `wallpaper_changed`（环境变量 `$NOCTALIA_WALLPAPER_CONNECTOR`、`$NOCTALIA_WALLPAPER_PATH`）、`theme_mode_changed`、`logging_out`、`rebooting` 和 `shutting_down` 事件。Hook 命令失败是 non-fatal，不应阻断桌面操作。Wi-Fi、Bluetooth、power 等外部状态变化已有 Noctalia OSD，不额外重复接管。

`[nightlight]` 配置段存在但功能保持 disabled。Niri 支持 gamma control；色温计划跟随 Noctalia `[location]`，不代表本机已启用或验证地理位置/调度行为。

## 首次启用（手动执行）

**不要在此流程中执行全仓库 apply。** Niri 会热加载显示布局，鼠标和窗口位置可能变化；先保存工作。`colors.kdl` 的 include 必须在 Niri 配置可用时存在：chezmoi 的 `create_colors.kdl` 只在文件缺失时播种初值，后续颜色由 Noctalia 管理。

按顺序迁移 Noctalia 到 systemd user unit；应用前备份现有配置，并检查 Noctalia GUI override：Noctalia 5.6 最后加载 `~/.local/state/noctalia/settings.toml`，会覆盖 chezmoi 管理的 `~/.config/noctalia/desktop.toml`。该 override 文件可能不存在；在 Noctalia Settings UI 修改设置会重新创建它，其 `[wallpaper.*]`、`[lockscreen_widgets.*]`（包括旧显示器尺寸）等值可能静默胜出。需要可复现的设置优先改 chezmoi template，而非 GUI。

```bash
# 1. 备份当前配置到时间戳目录；仅备份存在的路径
backup="$HOME/.local/share/niri-noctalia-backups/$(date +%Y%m%d-%H%M%S)"
mkdir -p "$backup"
for path in .config/niri .config/noctalia; do
  if [ -e "$HOME/$path" ]; then cp -a "$HOME/$path" "$backup/"; fi
done

# 2. 检查 GUI override；若存在，备份并检查相关段落
settings="$HOME/.local/state/noctalia/settings.toml"
if [ -e "$settings" ]; then
  cp -a "$settings" "$backup/settings.toml.before"
  less "$settings"  # 检查 [wallpaper.*]、[lockscreen_widgets.*] 等覆盖项
else
  echo "No GUI override at $settings"
fi

# 3. 审阅变化，确认目标范围
chezmoi diff

# 4. 仅应用本次涉及的目标；先核对 diff 中的实际目标路径
chezmoi apply ~/.config/niri ~/.config/noctalia ~/.config/systemd/user/noctalia.service ~/.local/share/wallpapers/omarchy

# 5. 再检查 override；如存在，留存应用后的副本并检查相关段落
if [ -e "$settings" ]; then
  cp -a "$settings" "$backup/settings.toml.after"
  less "$settings"
else
  echo "No GUI override at $settings"
fi

# 6. systemd 重新读取 unit，停止旧实例，再启用并立即启动
systemctl --user daemon-reload
pkill -x noctalia
systemctl --user enable --now noctalia.service
```

`pkill` 这一步是必要的：Niri 会热加载配置，但 `spawn-at-startup` 只在会话启动时执行，因此移除它不会停止已经运行的 Noctalia；若直接启用 unit，可能出现双顶栏，或第二个实例因单实例限制而拒绝启动。只有检查并处理该 override 后，才判断主题和桌面设置是否按 managed template 生效。应用与 service 启动之间可能短暂没有顶栏。迁移完成后 Noctalia shell 必须由 systemd 管理，**不要手动运行 `noctalia -d`**。该 unit 基于 `/usr/share/noctalia/assets/noctalia.service`，`Type=notify`、`Restart=on-failure`、`WantedBy=niri.service`。由 systemd 管理可避免 Niri XDG-autostart 与托盘时序竞态，崩溃后自动重启并拥有独立 cgroup，也使 Noctalia `[shell].launch_apps_as_systemd_services` 生效。完成后可检查 `systemctl --user status noctalia.service` 和 `journalctl --user -u noctalia.service`。

Niri 中旧的 v2rayN 启动项已移除：当前机器使用 Clash Verge TUN，不再依赖该旧客户端。

**回滚：**先 `systemctl --user disable --now noctalia.service`，再恢复 Niri `spawn-at-startup "noctalia"` 并移除/还原 unit；需要还原原文件时，从上述 `$backup` 时间戳目录恢复 `niri/`、`noctalia/`（以及存在时的 `settings.toml.before`），并重新加载 Niri 配置。最后重新启动 shell：重新登录，或在当前会话手动运行一次 `noctalia -d`。这样回到 compositor 启动 Noctalia 的方式。

## 快捷键

`Mod` 在本机 Niri 会话中为 `Super`。

| 快捷键 | 动作 |
|---|---|
| `Super+Shift+Comma` | Noctalia 设置 |
| `Super+N` | 显示最新通知（notification-invoke-latest） |
| `Alt+Tab` / `Alt+Shift+Tab` | Noctalia window-switcher；选择它而非 Niri `recent-windows`，不要同时启用两套切换器 |
| `Super+Print` | Noctalia 标注区域截图；`Print` / `Ctrl+Print` / `Alt+Print` 仍由 Niri 处理 |
| 音量 / 亮度媒体键 | 通过 `noctalia msg` 调整；亮度命令覆盖 DDC/外接屏，本机 `brightnessctl --class=backlight` 不适用 |
| `Super+T` | 通过 mise shim 打开 Alacritty |
| `Super+D` | Noctalia 应用启动器 |
| `Super+Shift+D` | 壁纸选择面板，可选 ALL 或单个输出 |
| `Super+Shift+S` | 控制中心 |
| `Super+Shift+C` | 剪贴板历史 |
| `Super+Alt+L` | 安全锁屏 |
| `Super+Ctrl+P` | Caffeine 开关：临时禁止自动锁屏/熄屏，用于演示或长时间阅读；完成后关闭 |
| `Super+Shift+←/→` | 切换左/右显示器 |
| `Super+Ctrl+Shift+←/→` | 将当前列移到左/右显示器 |
| `Super+F` | 当前列最大化，特别适合竖屏 |
| `Super+Shift+P` | 原有 Niri 手动熄屏（不等于锁屏） |

## Alacritty 与 mise 的 PATH

本机 Alacritty 通过 mise 的 `cargo:alacritty` 安装。交互式 shell 可以找到它，但 Niri 会话的 PATH 不含 mise 工具目录；单纯在终端里运行 `which alacritty` 成功，不代表 compositor 能执行同一个裸命令。

这里采用稳定 shim，不绑定随升级变化的安装版本目录：

- Niri `Super+T` 使用 `spawn-sh "exec \"$HOME/.local/share/mise/shims/alacritty\""`。
- 桌面条目的 `Exec`、`TryExec` 和 New Terminal 动作使用 `{{ home }}/.local/share/mise/shims/alacritty`，其中 home 由 chezmoi 模板渲染。
- `.chezmoiexternal.toml.tmpl` 不再下载 upstream Alacritty.desktop，避免覆盖本地条目及额外 GitHub API 请求。
- `dotfiles/dot_config/environment.d/10-mise.conf` 仍保留，但修复不依赖当前图形会话是否加载它。

前提是 mise 已安装 Alacritty，并存在 `~/.local/share/mise/shims/alacritty`。缺失时执行 `mise install cargo:alacritty`、`mise reshim`。快捷键是 **Super+T / Super+D**，不是 Ctrl+D。

## 通知服务

Noctalia 与 mako 都会争用 `org.freedesktop.Notifications`，不能同时接管应用通知。目标配置由 chezmoi 管理 `~/.config/systemd/user/mako.service -> /dev/null` mask；部署并重载 systemd 后，它会阻止 mako 登录启动和 D-Bus 激活，不卸载软件包。本文不声称该目标已在本机应用。

应用 mask 后执行 `systemctl --user daemon-reload`，再重启 Noctalia。可以用以下命令确认通知归属并发送测试：

```bash
systemctl --user is-enabled mako.service  # 预期 masked（非零退出码正常）
busctl --user status org.freedesktop.Notifications
notify-send '通知测试' '应由 Noctalia 显示'
```

若改回 mako，先从 chezmoi 源中移除 mask，再取消运行系统的 mask；同时关闭 Noctalia 的通知 daemon，并重启 shell，之后才能启用 mako。否则下次 chezmoi apply 会重新屏蔽 mako。

## 验证

`niri validate` 会相对配置文件解析 include；仓库配置引用 `colors.kdl`，因此直接对源文件运行会因旁边没有该文件而失败。用临时目录把 create-if-absent 种子复制为 include 目标，再验证：

```bash
tmpdir=$(mktemp -d)
cp dotfiles/dot_config/niri/private_config.kdl "$tmpdir/config.kdl"
cp dotfiles/dot_config/niri/create_colors.kdl "$tmpdir/colors.kdl"
niri validate -c "$tmpdir/config.kdl"
rm -rf "$tmpdir"

chezmoi execute-template --init=false \
  < dotfiles/dot_config/noctalia/desktop.toml.tmpl > /tmp/noctalia-desktop.toml
noctalia config validate /tmp/noctalia-desktop.toml
python3 -B -m unittest discover -s tests -p 'test_*.py'
```

测试套件包含新的 Niri config contract test，并覆盖已协调更新的 Noctalia contract。需要验证运行时的命令（不是静态验收）包括 `niri msg outputs`、`systemctl --user status noctalia.service` 和 `noctalia msg wallpaper-get DP-1` / `HDMI-A-1`。

### 本机已手工验证（操作者，2026-11-25）

以下为操作者在本机 live session 的手工验证，不是自动化测试覆盖：

- 新窗口会打开在鼠标指针所在的显示器；`focus-follows-mouse max-scroll-amount="0%"` 在两个输出上按预期工作。
- 音量和亮度媒体键可用，包括 session 锁定时；它们经由 `noctalia msg ... || wpctl/brightnessctl ...` 处理。
- `Alt+Tab` / `Alt+Shift+Tab` 会打开 Noctalia window switcher。
- `Super+Shift+Comma` 会以 floating `1080x920` 窗口打开 Noctalia settings，而不是作为 tiled column。

### 本机未验收

静态校验不代表 live session 的其他行为已验收。窗口模糊效果的实际观感（仅启用状态有配置依据）、monitor hotplug/disconnect、suspend/resume，以及 idle lock 后通过 PAM 解锁的具体行为仍**尚未验证**；锁定时媒体键可用不代表已验证 PAM 解锁。其他机器上的行为也未验证。不要据此声称这些项目已验收。

已核实本机未安装 DankMaterialShell（DMS），且 chezmoi-managed config 从未 include DMS drop-ins。2026-11-25，旧 drop-ins 已移动（未删除）到 `~/.local/share/niri-noctalia-backups/dms-removed-20261125-092439/dms`，需要时可从该处恢复。现在 `~/.config/niri/` 仅有 managed `config.kdl` 和由 Noctalia 渲染的 `colors.kdl`。若今后重新安装 DMS，它会在 `~/.config/niri/dms/` 重写自己的 drop-ins；managed config 仍不会 include 它们。

## ezwallpaper 双屏小时轮换（已纳入 chezmoi，默认不启用）

这是一套**配置交付**，不是已经完成的本机部署：chezmoi 新增 `~/.config/ezwallpaper/rotation.json` 和 `~/.config/systemd/user/ezwallpaper-rotation.{service,timer}`，仅管理源文件，**not automatically** installed/enabled by this PR. 不自动下载、执行 `chezmoi apply`、启用定时器、修改 Noctalia 或终止旧服务。使用已有 [ezwallpaper Noctalia v5 接口](https://github.com/pkking/ezwallpaper/blob/master/docs/examples/rotation-profile.json)，明确调用 `--rotation-backend noctalia`；Noctalia 是 renderer，不是另一个轮换 scheduler。

**Scheduler ownership:** Noctalia native `[wallpaper.automation].enabled` is `false` in the managed template. Both opt-in ezwallpaper timer pairs, `ezwallpaper-rotation.{service,timer}` (this #91 integration) and `ezwallpaper-rotate.{service,timer}` (#95 guarded alternative), are initially disabled. Select and explicitly enable **at most one** pair; never enable both. Do not enable native Noctalia wallpaper automation. The scheduler choice is an operator decision, not implied by this source configuration.

**准备条件：** 你的 DP-1 是 3840×2160 / scale 1.5，HDMI-A-1 旋转后是 1080×1920。模板分别使用两个**实际普通文件**池：`~/.local/share/wallpapers/landscape` 和 `~/.local/share/wallpapers/portrait`。不修改原有 `omarchy/` 壁纸。profile 设置 `follow_symlinks=false`，所以原先可能存在的指向 `omarchy/` 的符号链接**不会**加入候选；请把经过解码验证的图像实际复制进对应池。每个池需要 **two distinct**（至少两个 SHA-256 不同、且画面确实不同）的候选才能保证相邻小时有机会换新图；现有 omarchy 的 sunset-lake 单图/裁切版本不构成两个独立主题。任一池为空或只有单张时 CLI 会返回 `empty_local_pool` / `no_distinct_candidate`，不是成功换新。下载补池 **尚未自动化**，`wallpaper-daily` 旧任务不能被此 timer 代替。

**先只读盘点和检查差异**（可在本人终端操作，但本 PR 不执行）：

```sh
# 查看所有现有换图/场景/状态服务，先识别真实运行者。
systemctl --user list-timers --all
systemctl --user list-unit-files | grep -E 'wallpaper|ezwallpaper|beautify-scene-follow|agent-status'
systemctl --user show-environment | grep -E '^(WAYLAND_DISPLAY|XDG_SESSION_TYPE|XDG_CURRENT_DESKTOP)='
niri msg outputs
noctalia msg wallpaper-get DP-1
noctalia msg wallpaper-get HDMI-A-1

# 只预览将部署的文件；不会对整个 dotfiles 仓库盲目 apply。
chezmoi diff ~/.config/ezwallpaper/rotation.json \
  ~/.config/systemd/user/ezwallpaper-rotation.service \
  ~/.config/systemd/user/ezwallpaper-rotation.timer
```

**本机准备及只读验证（先经人工确认）**：

```sh
# 确认自构建且版本功能匹配的 ezwallpaper 二进制在此路径。
test -x "$HOME/.local/bin/ezwallpaper"
"$HOME/.local/bin/ezwallpaper" --help

# 建议每池 >= 2 个经验证的不同图片，按物理尺寸准备（不是逻辑尺寸）。
mkdir -p "$HOME/.local/share/wallpapers/landscape" \
  "$HOME/.local/share/wallpapers/portrait"
"$HOME/.local/bin/ezwallpaper" probe /absolute/path/example.png --json
# 手动将合适的真实图像文件复制到各自池中，勿启用越界符号链接。

# 完成 chezmoi 的限定部署后，先 dry-run：不连接 Noctalia、不写 rotation state。
"$HOME/.local/bin/ezwallpaper" rotate next \
  --profile "$HOME/.config/ezwallpaper/rotation.json" \
  --rotation-backend noctalia --dry-run --json
```

`ezwallpaper` 当前是 source-first CLI；此配置**不自动安装二进制**，使用 `%h/.local/bin/ezwallpaper` 作为固定且可审计的路径。来自不同发行版本的二进制不应未经检查就假定支持 `--rotation-backend noctalia`。手动下载时优先 Wallhaven SFW：`ezwallpaper --backend wallhaven --orientation landscape --min-width 3840 --min-height 2160 --count 12 -d "$HOME/.local/share/wallpapers/landscape" fetch --json`，竖屏改为 `--orientation portrait --min-width 1080 --min-height 1920`；远端尺寸只是候选元数据，仍要用 `probe` 验证解码。此处仅是**可选人工命令**，没有定时/凭据/网络副作用。

**受控切换与回滚**：先为已有 `wallpaper-daily.*`、`wallpaper-hourly.*`、`beautify-scene-follow.*`、壁纸 hooks/follower、Noctalia 自带 automation 做运行中控制权盘点；它们可能覆盖壁纸。不要批量 `disable` 或 `pkill`，尤其不能停掉无关的 `agent-status`。备份当前 `noctalia msg wallpaper-get` 的两个路径、旧任务的 enabled/active 状态和配置，再在**获得部署授权**后通过 scoped `chezmoi apply` 安装新文件。只有确认唯一调度者和可回退后，才可手动运行一次 `systemctl --user start ezwallpaper-rotation.service`，读取 `journalctl --user -u ezwallpaper-rotation.service -n 60 --no-pager`，分别检查两屏 IPC 与实际画面；最后再**显式启用** `systemctl --user enable --now ezwallpaper-rotation.timer`。服务文件缺少二进制或图像池目录会失败，不会启动其他 renderer、自动获取图片或伪报换图成功。用户管理器必须能访问当前 Wayland/Noctalia 会话，缺环境时先排查，不盲目导入密码或 token。

回退新调度：`systemctl --user disable --now ezwallpaper-rotation.timer`；停止尚在执行的新 service、恢复事先记录的两个 Noctalia wallpaper 路径及原有 scheduler 状态。归档/移除本次三个 chezmoi 目标前必须先从 chezmoi 源中去掉对应文件，否则后续 `chezmoi apply` 会再次部署。**本机正式 niri 物理双屏/缩放、锁屏 PAM、热插拔、休眠、每日自动补池、SDDM/Plymouth 仍未验收**。现有虚拟 Niri PR #3800 证据不能替代它们。

设计/代码依据：[dotfiles #84](https://github.com/pkking/dotfiles/issues/84) · [本次集成 #91](https://github.com/pkking/dotfiles/issues/91) · [ezwallpaper Noctalia backend](https://github.com/pkking/ezwallpaper/blob/master/src/backend/noctalia.rs) · [持久化轮换状态机](https://github.com/pkking/ezwallpaper/blob/master/src/rotation_cli.rs)。

## Noctalia presentation update (#106)

The managed Noctalia 5.6.0 template preserves the Tokyo Night palette, built-in Alacritty theme import, two-output bar and lockscreen presentation, idle behavior, notifications, and OSD placement. Wallpaper directories and per-output defaults are presentation only; native wallpaper automation stays disabled as described above. Weather remains disabled. Static validation cannot establish live-session behavior; see 本机未验收.

Render and validate without applying configuration using the hermetic sequence in 验证 above; the contract suite is run as a whole so both Niri and Noctalia contracts are covered.

## 参考

- [Noctalia documentation](https://docs.noctalia.dev/)
- [Noctalia v5.6.0 release](https://github.com/noctalia-dev/noctalia/releases/tag/v5.6.0)
- [Noctalia source](https://github.com/noctalia-dev/noctalia)
- [Niri Window Rules](https://niri-wm.github.io/niri/Configuration:-Window-Rules)
- [Niri Layer Rules](https://niri-wm.github.io/niri/Configuration:-Layer-Rules)
- [Niri Outputs](https://niri-wm.github.io/niri/Configuration:-Outputs)
- [Omarchy Tokyo Night](https://github.com/omacom/omarchy/tree/492b8837deea69663c7a5418871f07ed075a9686/themes/tokyo-night)
