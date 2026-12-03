# ezwallpaper 迁移：进展、能力缺口与续接

> **Historical context:** This recovered working document records the staged migration and
> review history for Issue #84, including machine-state observations and authorization
> boundaries from October 2026. Those observations, approvals, deployment states, source
> revisions, and test counts are historical—not current operating instructions or proof
> of present state. Its early proposed hourly scheduler, pool paths, and readiness notes
> are superseded by the current integrations documented in [rotation B](ezwallpaper-rotation-b.md),
> [configuration](ezwallpaper-config.md), and [acquisition](ezwallpaper-acquire.md).
> Current source templates use schema-v1 `rotation.json` (`owner` plus outputs with
> `name`, `dir`, `recursive`, and `follow_symlinks`) and schema-v1 `rotation-profile.json`
> (`owner` plus outputs with `name`, `dir`, and `recursive`). Rotation B is a distinct
> alternative profile/integration; do not infer deployment or enablement from this record.
>
> The source tree now uses `dotfiles/dot_config/niri/private_config.kdl`,
> `dotfiles/dot_config/systemd/user/`, and `dotfiles/dot_local/bin/`; consult those
> current locations rather than the obsolete Niri config path referenced below.

关联：[Issue #84](https://github.com/pkking/dotfiles/issues/84)（OPEN）。阶段 1 已记录技术基线，阶段 2 已完成隔离构建、真实取图与解码、离线选择预览；生产保留策略、实屏应用、调度迁移和生命周期尚未验收。用户已授权构建安装和独立取图，但**桌面应用、timer 迁移和 `chezmoi apply` 仍需展示 scoped diff 与恢复方案后确认**。文档或配置完成不代表整个 Issue 完成。

## 阶段 1 盘点

以下记录来自本次只读盘点及 Issue #84 已提供的证据；实施前仍须重新核查运行状态。

- 桌面：Niri 26.04、Noctalia 5.2.1。DP-1 为 3840×2160、scale 1.5；HDMI-A-1 物理 1920×1080，transform 90 后逻辑 1080×1920、scale 1。
- `wallpaper-get`：DP-1 为 `~/.local/share/wallpapers/landscape/sunset-lake-center.webp`；HDMI-A-1 为 `~/.local/share/wallpapers/portrait/sunset-lake-portrait.webp`。
- Noctalia automation：运行配置为 `true / 1800` 秒；源模板为 `false / 3600` 秒。源与 live 配置不一致，不能以源模板推断当前行为。
- `wallpaper-daily.timer` 为 enabled/active，但 service 结果为 `203/EXEC`，部署脚本权限为 `0644`；timer active 不代表任务成功。hourly、follower、agent-status 单元存在于源树，但未部署。mpvpaper 的锁屏/解锁 hooks 属独立生命周期控制，不应误停。
- 现有 `landscape/` 与 `portrait/` 两池的符号链接指向池外的 sibling `omarchy` 目录；ezwallpaper 会拒绝越过各池 canonical root 的链接。若后续获准实施，建议新建独立实体文件池，不改动或搬迁原有资产。
- 上游盘点基线：master HEAD `5f11267361aec1b4f847e24169701d0dd2e39f66`；crate 版本为 `0.2.1`，tag 为 `v0.2.0`，仓库无 `Cargo.lock`。这些信息不构成依赖已固定或可复现安装的证明，实施时需重新核对并选定可复现版本。
- 上游新虚拟屏像素/生命周期 CI 使用实验 Niri PR #3800；不能替代本机正式版 Niri 的物理双屏验收，也不能据此推断真实热插拔自动恢复。
- 当前未发现运行中的 root beautify timer、用户 scene follower 或 hourly 单元；相关候选源文件不能当作 live 控制链。已部署配置未发现 `wallpaper_changed` hook。当前控制关系是 Noctalia 内建轮换 + 执行失败的旧 daily setter；未来部署 follower 时须防止它反向覆盖桌面。
- 当前工作树源与 live 状态不同且有大量既有改动。`docs/niri-noctalia.md` 已脏，本轮盘点不修改；后续更新文档须保留既有改动，只提交本次增量。
- 上述是首次只读盘点的历史状态；后续获授权后已完成下节的隔离构建和独立取图，始终未改变桌面或 systemd 状态。

**阶段 1 结论：** 已有本机技术基线和隔离安装记录；具体部署目标、备份/恢复命令以及实屏部署授权仍需在部署关口补齐。不能将当前轮换/定时状态视为已迁移或已验收。

## 阶段 2 已执行证据

- 上游固定 revision：`5f11267361aec1b4f847e24169701d0dd2e39f66`；Rust/Cargo 1.99.1。先解析生成 `Cargo.lock`，再 `cargo build --release --locked`，并非上游天然含锁文件。
- `cargo check --workspace` 与 release 构建均成功；安装到 `~/.local/lib/ezwallpaper/5f11267361aec1b4f847e24169701d0dd2e39f66/bin/ezwallpaper`，未创建/替换稳定入口。
- 二进制 SHA-256：`84787d1605deb09b15aac6992dfb2d594f5835d4d827873401bb29cbc8875752`。生成锁文件、工具链记录、构建日志和 probe/preview JSON 已持久化至该安装目录的 `build-evidence/`，不是仅保留在 `/tmp`。
- Wallhaven SFW、`query=nature` 显式 fetch 后 probe：横图 `wallhaven-qrpx17.jpg` 实际解码 6046×3401、16,667,201 bytes；竖图 `wallhaven-8g8kmo.jpg` 实际解码 1200×2133、351,730 bytes。候选位于隔离临时目录，尚未导入生产池；临时图片可能被清理。
- 双输出 `rotate next --dry-run --json` 成功，无 state/lock 创建，无 setter；返回的 `applied_path_observed` / `visually_verified` 均为 false。
- 上游离线验证：`cargo test --workspace --locked` 共 72 项通过；Python suite 共 83 项通过（显式设置 `EZ_WALLPAPER_TEST_BINARY` 指向 release 二进制）。首次 Python 运行因默认 debug CLI 尚未构建而失败，补齐显式路径后重跑通过；不属于实屏验证。
- 失败注入、预算/清理与长期运行尚未验收。

## 上游能力缺口与依赖

配置表达需求不代表上游已发布实现；生产获取与调度仍保持阻塞，不在 dotfiles 重写 downloader/GC。来源基线为上述固定安装 revision；另有下节记录的本地上游候选分支，未合并、未安装到桌面环境。

| 缺口 | 上游跟踪 | 本仓库处理 |
|---|---|---|
| 任意正周期及同周期部分失败重试幂等 | [#54 需求细化](https://github.com/pkking/ezwallpaper/issues/54#issuecomment-6321506337) | 保留秒级配置与只读预览；`--force` 可预览候选，但不当成生产幂等调度替代方案 |
| 按容量/时间保留、500 MB 总预算、停止新增/安全删旧与引用保护 | [#57 需求细化](https://github.com/pkking/ezwallpaper/issues/57#issuecomment-6321507997) | 仅验证配置，不在本仓库删除资产或声称策略生效 |
| 流式下载字节上限与 staging 预算统计 | [#79](https://github.com/pkking/ezwallpaper/issues/79) | 上游下载后原子发布不等于过程硬限额；生产 fetch 保持阻塞 |

500 MB 是持久图片池预算；下载暂存所需的额外空间/上限应另行明确，不能把用户的保留预算偷换为已经验证的下载过程硬限额。[本仓库映射评论](https://github.com/pkking/dotfiles/issues/84#issuecomment-6321523988)。升级时以实际版本、测试和能力核验解除阻塞，不以 Issue 已创建/关闭或版本字符串自动判定安全。

## 上游本地候选分支：2026-10-22 最终检查点

这些提交在独立开发 clone 中，**未 push、未开 PR、未合并或部署**；不能把候选代码当作已安装固定版的能力，也不能据此解除当前 planner 的 `readiness=blocked`。

### #79：本地离线验收通过

- 开发目录：`~/.local/share/ezwallpaper-development/issue-79`；分支 `feature/issue-79-bounded-downloads`；最终受审提交 `4edece8c8a7dc42d3d67e2f3e1295e160f350473`。
- 公开 Core `FetchOptions` / `DownloadBudget` / `DownloadUsage` 与 Bing、Pexels、Wallhaven 接线完成。CLI 显式支持 `--max-download-bytes`、`--max-transfer-bytes`；默认未指定仍兼容旧不限额行为，Manifest v1 不变。零/耗尽预算在新请求/读取前拒绝，失败计量不退款。
- 显式 `--download-usage-json` 在 stderr 输出独立 schema-v1 事件：`actual_asset_read_bytes`、`staged_bytes_written`、`published_bytes`。分别计实际 Reader 字节（含超限探针）、成功 Write 返回量（含失败暂存已写部分）、persist 成功发布的 payload；均为累计量，不是当前磁盘占用、净增长或并发暂存峰值。metadata 与 HTTP buffering 不包含在 asset 读量中。
- 限额探测可能额外读取一个字节，但不把超额字节写入 stage；`u128` 计量与报告保留该字节。失败 stage 清理且不替换旧 final；部分 batch 已成功发布的文件不回滚。
- localhost HTTP → reqwest → 同一受限 writer 夹具覆盖 chunked/未知长度、精确限额、超限、声明过大后断连、低报 Content-Length。低报时只验证 HTTP framing 交付的字节，不承诺识别 framing 外额外数据或图像解码完整。另有 partial write、Interrupted、WriteZero、跨 u64 计量及报告测试。
- 主会话在最终 HEAD 复跑：fmt、workspace check、完整 `cargo clippy --workspace --all-targets --all-features -- -D warnings -W clippy::unwrap_used`、86 项 Rust 测试、二进制构建、94 项 Python 离线测试、diff check 全部通过。公开 Rustdoc 和 `cargo doc` 亦有通过记录。两位独立 `gpt-6-luna` reviewer 的 Standards / Spec 最终审查均为 0 项发现。
- remote CI、跨平台、live provider 仍未评估；不保证跨进程/多 job 总预算、暂存峰值或 #57 持久 500 MB 池。上游 plan 保持 active，PR/CI/合并/关单尚未完成。开发 clone 中生成的 Cargo.lock / Python 缓存不属于已提交源码，不清理未知用户文件。

### #54 / #57：提案等待人审，未实现

- #54 开发目录 `~/.local/share/ezwallpaper-development/issue-54`，分支 `feature/issue-54-configurable-period`，文档提交 `ae7538ef846d9b5ac7c5b6b6438e014e023c6caf`。ADR 0010 提议显式周期进入独立 `rotation-v2.json`，保留 v1；待应用目标先原子保存、确认后提升，identity 不匹配/目标变更 fail closed。仍为 PROPOSED，不能宣称任意周期持久协议已实现。
- #57 开发目录 `~/.local/share/ezwallpaper-development/issue-57-design`，分支 `design/issue-57-retention-policy`，文档提交 `b566620d189155c074b44278239461ccffd69964`。ADR 0011 已消除编号碰撞及 OS atime 不变的过强承诺；时间模式 `stop` 只报告过期、不保证严格最大年龄的语义待确认。引用/时间账本和安全删除执行器尚需具体设计及批准，不从已配置 `delete_oldest` 推定任意删除实现已获准。

上述为 2026-10-22 历史检查点；后续批准和恢复情况以下节为准。最终仍需 #84 的 scoped 部署与实屏/timer 验收。

### 2026-10-23：用户批准本地实现，#79 需恢复或重建

用户在续接会话明确要求“按照推荐来”，批准范围为：

- #54：批准 ADR 0010 的独立 v2 周期/pending 状态协议；不迁移 v1，失败/重启仍重试同一目标，目标丢失、内容改变或配置 identity 不匹配时 fail closed。允许本地实现、测试、提交，不是部署授权。
- #57：批准 ADR 0011 的 `time + stop` 语义：过期时停止新增并报告，现有可用图片继续轮换，不删除，也不保证严格最大年龄。默认仍为总容量 500,000,000 bytes + stop。尚未定义的引用/时间账本与安全删除执行器不在此次批准内，仍须具体设计人审。
- #79：先有界恢复原开发分支，无法恢复时允许重新实现下载限额 slice，重新测试、审查；不继承旧实现的验收结论。新本地提交另存经验证的 Git bundle 备份。
- 以上均只授权本地工作，不推送、开 PR、合并、部署或启停 timer，不调用真实 setter，不执行 `chezmoi apply`。

本轮恢复核查：#54 和 #57 clone 均存在、工作树干净，HEAD 与上节一致。原 `~/.local/share/ezwallpaper-development/issue-79` 目录不存在；记录的最终 SHA 在已检查的另外两个上游 clone 中无法解析，GitHub commit API 亦返回找不到。已在有限深度下检查本机相关 clone/备份位置，未发现可用 bundle；这不证明机器上所有位置均无备份，也不否定历史测试记录，但当前不能据此复验或准备该旧分支的 PR。

已启动本地并行工作：#54 实现、#57 已批准语义与未批准协议的边界整理、#79 有界恢复/重建。Workflow run：`75c9ce57-dff6-4cf6-b17e-af8740f61af2`。运行中不等于实现或验收完成；后续须记录实际提交、测试结果及独立审查。本仓库 planner 仍为 `readiness=blocked`，不切换已安装版本。

本仓库只读 CLI 回归：`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_*.py' -v`，11 项通过。首次以 30 秒工具超时运行时被中断，改为 180 秒超时后完整通过（suite 31.325 秒）；不是上游新功能或实屏验收。

## 2026-10-24：本地交付复验，尚未远端或生产验收

实施 workflow `75c9ce57-dff6-4cf6-b17e-af8740f61af2` 已完成。以下提交与测试由主会话重新核对，不仅引用 subagent 的汇总：

| 上游 clone / 分支 | 核验 HEAD | 实际交付 | 主会话离线复验 |
|---|---|---|---|
| `issue-54` / `feature/issue-54-configurable-period` | `0f9ba3bc3b7bc2698b5c41a75c5b9cf53a17930d`（实现 `529d32b46069b781f248cb1a4a171db2dfc01348`） | 显式周期 v2、原子 pending/ack 与同目标失败重试；省略周期保留 v1 | Rust 72、Python 100 通过；单独 Core 53 通过 |
| `issue-79` / `feature/issue-79-bounded-downloads` | `9b4ea3c1abfbbd45345de6eea1f98497d2bcf1c2`（实现 `dd92a34e640e9d5f40cca44d0bdb9b99ffc6e80e`） | 重新实现 Core/三 provider/CLI 流式限额与累计 usage；不是恢复旧 SHA | Rust 88、Python 91 通过；单独 Core 69 通过 |
| `issue-57-design` / `design/issue-57-retention-policy` | `df928ba0d16961bf476fc6765bfc9de2f537b303` | 文档记录已批准语义，明确未批准账本与执行器；无运行时保留策略 | governance 22 通过；本次未为纯文档变更复跑 Rust |

#54/#79 在上述最终 HEAD 上的主会话复验还包括：`cargo fmt --all -- --check`、offline workspace/Core check、完整 strict Clippy（all-targets/all-features/unwrap_used）、workspace all-targets test、构建、`cargo doc --offline --workspace --no-deps`、help/version、清除图形会话环境后的只读 doctor、`git diff --check`，均 exit 0。Python 显式使用各自 debug binary、`PYTHONDONTWRITEBYTECODE=1`。完整命令结果与日志存于 `~/.local/share/ezwallpaper-development/evidence/lead-verification-20261024T133009Z-1F8tkv/`。两边最终 checkpoint 相对实现提交只改 active plan，且本轮已直接测试最终 HEAD。

三个 Git bundle 已由主会话 `git bundle verify`（exit 0）、list-heads 和 SHA-256 复核，包含相应 HEAD：

- #54：`backups/issue-54-20261023T160558.372490900Z/issue-54-20261023T160558.372490900Z.bundle`；SHA-256 `2dd979f07dee999feeed9d507517610ad35f14fd0e37629db513568688fbbd48`。
- #79：`backups/issue-79-20261023T155901Z-PnGtlA/issue-79-final.bundle`；SHA-256 `c2951e01e9b6c382495c882519344e0070bb7872fb6f51aaf2414d4c39a79159`。
- #57：`backups/issue-57-design-20261023T155121208633090Z.bundle`；SHA-256 `146d4ac1a5b65fc9ea3a18f77d19ff672d3c49ba0f0c86cdd9d89503c8ed222f`。

以上备份路径均相对 `~/.local/share/ezwallpaper-development/`。#54/#79 tracked tree 干净，原先生成的未跟踪 Cargo.lock/Python 缓存保留；#57 当次检查干净，不清理未知文件。

独立两轴审查：首轮 `cc26b318-3a97-4468-ab87-e689e6516859` 因 workflow child 内部中断失败；核查终态后使用 `expectedState=failed` 恢复到 `5ff4d8db-90f0-4f2d-a267-d3ed1c8a1279`，已完成。四份只读审查针对表中固定提交，而非后续修复：

- #54 Standards：1 项 P2，same-bucket 测试使用真实 1800 秒桶，跨半小时可能偶发失败；另指出精确秒/日边界测试未完成。Spec：2 项 P2，其一是已 acknowledged 的输出仍先枚举 live pool，若该池损坏/超量，会阻断后续输出的有效 pending 重试；其二是精确时间与逐个发布故障边界测试尚不完整。
- #79 Standards：1 项 P2，新增 manager 测试在预算耗尽时即返回，未进入 provider 获取路径。Spec：2 项 P2，分别为三个 provider 的真实预算接线未被集成测试覆盖，以及 CLI 仅验证 invalid-backend 的零 usage 失败，未覆盖成功/部分读取失败的非零报告。这是可检测回归的测试缺口，审查没有发现生产限额绕过的具体实现错误。
- #57：两位相关 reviewer 均未发现批准越界；仍没有运行时保留/admission 实现。

已启动本地修复 workflow `2b5b591e-e3a4-44fd-a5c0-6397047f4228`，分别处理 #54 逻辑/确定性与 #79 provider/CLI 集成测试。禁止通过生产测试专用 URL 参数、放宽 TLS/CDN 校验或擅自设计新 provider 协议补测试；必要新公共 seam 先留提案。修复中的代码不继承本表原提交的测试或审查结论。#57 具体账本/引用/时间协议草案由 subagent `5959ff9e-089d-42bf-8d13-f7eb1e2a70c4` 继续整理，仍为 PROPOSED，尚未批准或实现。

### 修复交付与再次复验

修复 workflow `2b5b591e-e3a4-44fd-a5c0-6397047f4228` 已完成；主会话已重新测试修复提交，不沿用上表旧提交的结论：

- #54 新 HEAD `efde1ed969cbc71986d3e0e8ee81ad66acc520c4`：在 live inventory 枚举之前判断已确认的同/早 bucket；新增 A 已成功但池超量、B pending 仍可重试的公开 CLI 回归。同 bucket 测试改用稳定周期；新增生产所用 bucket helper 的确定性秒/日/非整除边界，以及 pending/ack 的 10 种 storage 发布结果组合。主会话复跑 Rust **74**、Python **101**，单独 Core **53**，全部通过。
- #79 新 HEAD `e997baf4ed951396aa69a8585a4d996450cfc4aa`：新增 **30** 项内置 provider/manager 获取测试及 **5** 项 CLI orchestration 测试。Core 只在 per-instance `cfg(test)` HTTP-send 边界替换 transport，CLI 在私有获取调用边界注入 fixture，使用实际 dispatcher/budget/report/Manifest 序列化；没有生产 URL 参数或 TLS/CDN 放宽。主会话复跑 Rust **123**、Python **91**，单独 Core **99**，全部通过。实现 agent 报告 7 个已恢复的行为变异被新测试拒绝，主会话未重复运行变异实验。
- 两提交的主会话 fmt、offline workspace check、完整 strict Clippy、workspace/Core test、build、doc、help/version/headless doctor、diff check 均 exit 0。日志：`~/.local/share/ezwallpaper-development/evidence/lead-remediation-20261024T140255Z-1NXv9p/`。
- 为避免将唯一备份留在可清理的 Cargo target 或 clone 内，主会话将两个新 bundle 复制到独立 `~/.local/share/ezwallpaper-development/backups/lead-remediation-20261024T140255Z-uXxV0W/`，文件为 `issue-54.bundle`、`issue-79.bundle`。两者 `git bundle verify`、HEAD 与 `SHA256SUMS` 校验均通过，未覆盖旧备份。
- 最终两轴复审 workflow `5d0112a0-8fdc-4637-864e-e344363e0eaf` 已完成，两轴一致确认 #54 原问题在局部范围内关闭，#79 Core forwarding 关闭、reporting 逻辑覆盖显著改善，但保留 **1 项 P2 binary-chain 验收缺口**。复审没有发现新的生产正确性或 URL/TLS 回归。#79 CLI fixture 替换了 `acquire_assets`（含 provider 构造与 manager 接线），子进程为测试 harness，不能证明发布二进制的正向获取与失败进程退出码；不能用 Core 测试替代这一连接。#54 storage 注入不等于真实断电、kernel/media 故障或原生非 Unix durability 验收。
- 已启动 subagent `a91a1459-558f-4d56-9b06-1092fe893f31` 做有界可行性探针：当前真实二进制通过标准 HTTPS 代理及仅子进程信任的临时 CA，连接严格 loopback fixture，保持生产 hostname/TLS/CDN 校验。若可行则补 binary 获取/部分失败与 usage/退出码测试；不可行则记录实际阻碍、保留 P2，不添加生产测试开关或自行豁免。当前尚无探针或新测试通过结论。

### #79 真实二进制 fixture：实现与主会话复验

#79 clone 新 HEAD `083677fb1d63744e1e5136dd48ed8bc571f2e69d` 仅改测试、测试指南、active plan 与 CI，未改生产代码或依赖。标准 HTTPS_PROXY 指向仅接受 loopback 的终止式 CONNECT/TLS fixture，无上游转发；临时 CA/SAN 证书只通过子进程 SSL_CERT_FILE/SSL_CERT_DIR 获信任，无系统 trust 修改，保留真实生产 hostname、TLS 和 CDN 校验。Pexels 仅用假 token；证书/私钥不入库。5 个方法覆盖 22 次真实二进制调用，包含三 provider 正向获取、精确/超额/耗尽预算、部分 body 失败、usage/Manifest/实际退出码，以及不受信任 CA、错误 SAN 拒绝。

主会话在该精确提交重新运行：fmt、offline check、完整 strict Clippy、Rust workspace **123**、独立 Core **99**、debug build、Python **96**（无跳过）、release build、release binary fixture **5**、diff check，均 exit 0。证据：`~/.local/share/ezwallpaper-development/evidence/lead-binary-20261024T143041Z-qHYN7t/`。原实现 agent 的 syscall tracer 报告所有 58 次 connect 均为 127.0.0.1、0 非 loopback 和 0 sendto；这是其留存的局部 syscall 证据，主会话未重复运行 tracer，不外推为 packet capture 或跨平台隔离保证。

新 bundle：`~/.local/share/ezwallpaper-development/backups/issue-79-binary-20261024T142036Z-k77_4gy0/issue-79.bundle`，主会话 verify exit 0、list-heads 对应 `083677f`；SHA-256 `11f32469d98ed9d8a9a03577424a90f4f90d610716cc54b89ee2692add52975d`。这是 Linux/OpenSSL 真实二进制 + 合成网络证据，不是 live provider、解码像素、GUI、Windows/macOS 或 remote CI 验收。

二进制 fixture 复审 `4cad8f06-195c-4f35-99d5-74dda573cc38` 与 `cc94f789-ac80-41b4-a346-fe13a4b89e85` 均被取消，无可接受结论。按用户最新模型策略，所有 subagent（包括复审）显式固定 `openai/gpt-6-luna:high`，整体设计/统筹留在当前 `openai/gpt-6.1-sol` 主会话；不再用 sol 或动态别名启动 subagent。新两轴审查 run `05d2e3c9-eafe-47af-b6f3-c01b82d823cb` 已完成：两位 `gpt-6-luna` reviewer 分别作 Standards / Spec 只读审查，均 **0 项发现**，一致确认原 binary-chain **P2 在 Linux 真实二进制 + 合成网络范围内关闭**。结合主会话对精确 `083677f` 的复跑，#79 本地离线 slice 验收已通过；不是远端 CI、发布、跨平台、live provider 或 #84 生产部署验收。result 保存在该 run 的 `result.json`。

### Issue 同步与收尾检查

用户明确授权后，已于 2026-10-24 追加 [#84 最新 checkpoint](https://github.com/pkking/dotfiles/issues/84#issuecomment-6385509053)，并 API 回读确认。该评论记录 `efde1ed` / `083677f` / `db3439a`、实测/审查范围、备份、未部署边界和 ADR0012 第1–3项待批准；旧评论保留为历史，不关闭 Issue。

此前同步滞后的原因：主 agent 将 local-only 工作边界也按禁止远端评论处理，却没有及时说明 Issue 同步暂停或申请评论授权；阶段收尾只核对本地文档，没有单独核对远端 checkpoint。通用同步与收尾规则已固化到根目录 [AGENTS.md 的 ISSUE CHECKPOINTS](../AGENTS.md#issue-checkpoints)，`CLAUDE.md` 通过 `@AGENTS.md` 引用同一规则；本节仅保留本次同步记录与原因。此次追加评论不扩张 push/PR/部署权限。

### #57 下一次人审材料

设计 clone 新提交 `db3439a1902eb1eeeb855658a96df95dd0733b36` 增加 `docs/adr/0012-owned-store-admission-ledger-proposal.md`，明确 **PROPOSED / NOT APPROVED / UNIMPLEMENTED**。主会话核实工作树干净、governance **22** 通过、commit diff check 与 bundle verify 成功；独立只读技术审查未发现阻塞协议矛盾，建议向用户申请第 1–3 项批准，未代替用户批准。

建议分阶段选择：1）fresh opt-in store-v2 和独立 admission-v1 ledger，旧 writer 拒绝新 marker，无迁移/收编；2）先做非删除 capacity+stop，双屏共享 500,000,000 bytes 唯一 payload，精确等额允许；3）后做显式 duration、首次入池时间、高水位/回拨/未知年龄处理的 time+stop。第 4 项引用桥接仍待单独实现/审查，第 5 项明确延期删除。新备份：`~/.local/share/ezwallpaper-development/backups/issue-57-design-20261024T133929054135905Z-0UpVmH/final.bundle`，包含 `db3439a`。在用户明确批准前不实现账本或时间协议，不将语义批准扩张成 ADR0012 批准。

当前本地审查结论：#54 原问题已在 `efde1ed` 的批准范围内关闭；#79 最后一项 P2 已在 `083677f` 的 Linux synthetic-binary 范围内关闭。仍待验收：分支组合兼容、#57 admission/时间账本及未来删除器、跨平台与远端 CI。#54 的同目标重试不保证 setter 恰好执行一次，也不证明像素；确定性秒/日边界和 storage 发布错误注入已在修复中覆盖，但实际断电、kernel/media 失败及每次 write/flush 故障仍未验证。#79 只约束单 fetch 的 asset Reader 字节，至多额外 1 字节探针，不保证 socket/metadata、跨进程、暂存峰值或持久 500 MB 总池。未推送/PR/合并/升级安装/实际取图/实屏应用/服务操作。已安装 pin 与本仓库 `readiness=blocked` 均不变，#84 保持未完成。

## 本仓库已实现的非部署入口

- 配置模板：`dotfiles/dot_config/ezwallpaper/integration.json.tmpl`。
- 只读 CLI：`dotfiles/dot_local/bin/executable_ezwallpaper-plan.py`；用法见 [配置说明](ezwallpaper-config.md)。默认只校验策略并输出 `readiness=blocked`，不启动外部进程，不执行获取、清理或调度。
- 显式 `--preview` 仅用临时 profile/state 路径调用已安装固定版的 `rotate next --dry-run --force --json`，不传 `--apply`，不触碰生产 state。校验完整双输出、未应用/未视觉验证标记及所选路径归属。临时 profile 自动清理，不创建生产图片池。
- 公开 CLI 测试：`python3 -m unittest discover -s tests -p 'test_*.py' -v`，11 项通过；覆盖配置边界、模式/满池策略、fake 上游异常/超时、临时文件与生产 state 隔离。这里只验证策略能被表达，不是 500 MB 清理算法的实现测试。
- 既有 Python suite：`python3 -m unittest discover -s docs/beautify/tests -p 'test_*.py' -v`，1 项通过、1 项既有占位跳过。未运行无关的 shell/实屏测试，不能概括为整个仓库所有测试均通过。
- `py_compile`、PEP 8 行长检查通过；本仓库未配置/安装静态类型检查器，不把语法检查当作类型检查。
- `chezmoi execute-template` 渲染成功；仅新增配置和脚本目标的 scoped `chezmoi diff` 成功，未 apply。
- 主会话额外使用真实固定版二进制与候选图，在隔离临时 HOME/实体池执行新入口的 `--preview`：两屏均返回 `select`，未创建生产 state，仍为 `readiness=blocked`、未应用/未视觉验证。证据保存在安装目录 `build-evidence/integration-preview.json`，其中临时路径只用于当次证据，不可作为下一轮生产路径。
- 独立 Standards / Spec 审查已执行；格式、输入空字节/链接循环异常及文档表述问题已修复。尚未部署任何新脚本/配置/单元，也未停止旧 timer。

## 2026-10-22 只读复核：仍有生产能力阻塞

本节为当天快照，续接时须重查，不能替代实时状态：

- 上游 `master`：`950370647a74a24917b5cc1342eee8917ef3ddc9`。相对已安装的 `5f11267361aec1b4f847e24169701d0dd2e39f66`，`src/`、`crates/`、`Cargo.toml` 无差异；7 个变更文件均为文档、测试或计划归档。没有生产能力升级，故未重新构建、升级或更改固定版本。
- 新分数缩放验证（实现提交 `6f642add095da37aad871b02eaab6607d8a4d06d`）在实验 Niri PR #3800 的虚拟输出上测试 scale 1.0 → 1.25 → 1.0。上游记录 CI `39658921993`、artifact `12376415061` 的双输出截图/几何/恢复证据；这是上游报告，并非本轮复跑。不能外推本机正式版 Niri、DP-1 物理 4K/scale 1.5、GPU、热插拔或锁屏已经通过。
- provider-pools #52 的新计划归档没有新增 provider 生产实现；该能力已被原固定版本继承。#54/#57/#79 保持开放，结合无生产代码差异，当前没有解除这些阻塞的实现证据。
- 固定版二进制仍可用、版本 0.2.1、SHA-256 与前文一致；`~/.local/bin/ezwallpaper` 稳定入口不存在。新 `~/.config/ezwallpaper/integration.json` 和 `~/.local/bin/ezwallpaper-plan.py` 也未部署。
- live Noctalia automation 仍为 true/1800；只读回读壁纸为 DP-1 的 `landscape/sunset-lake-center.webp`、HDMI-A-1 的 `portrait/sunset-lake-portrait-east.webp`。与首次盘点的竖屏路径不同是快照差异，不代表发生过本任务的 setter 调用。
- 旧 daily timer 仍 enabled/active，最近 service 结果 203/EXEC，脚本仍 0644。明确检查的 hourly、scene-follow、agent-status 用户 timer 尚未部署，候选源文件不能等同于运行单元。不把本结论扩展为所有系统服务都已审计。
- 本轮未更改桌面、timer、生产文件或源树既有改动；未截图、锁屏、构建或安装。现阶段只更新文档和 Issue，阶段 3–5 不标完成，#84 保持 OPEN。

### 后续部署的定点备份与恢复关口

在任何已获批准的部署开始前，先按最终 scoped diff 确定准确目标，并把以下方案落实成当次操作清单；本节不授权执行：

1. 在 `~/.local/state/ezwallpaper-migration-backup/<timestamp>/` 建立权限 0700 的备份目录。逐项记录目标原先是否存在、文件类型与权限；存在者用 `cp -a` 备份，不存在者记为 `absent`。目标限新 integration 配置/plan 脚本，以及本次实际要调整的 Noctalia 配置和旧 daily 单元/脚本；不回灌整份 state、不触碰 dirty source。
2. 用 `systemctl --user show wallpaper-daily.timer wallpaper-daily.service` 记录 enable/active/result/ExecStart，用 getter 记录双屏路径。只保存 Noctalia `[wallpaper.automation]` 字段及必要的 GUI 覆盖作为恢复依据，不删除整份 GUI state。
3. 如迁移确需停旧任务，仅在批准后操作精确的 `wallpaper-daily.timer`；不误停 mpvpaper hooks、agent-status 或其他未涉及单元。不要顺手修复旧脚本执行权限，否则可能使此前失败的旧 setter 突然执行。
4. 回滚只处理本次目标：原先不存在且仍为本次部署内容的新文件可移除；原先存在者先对照变更后记录，避免覆盖用户后续编辑。Noctalia 只恢复被改字段，逐屏恢复前先核实 setter 语法并获确认。不覆盖整份旧 TOML 或工作树。
5. 恢复旧 timer 的 enable 与 active 状态必须分别按备份判断，并在执行前提醒其已知失败状态；重新启用可能补触发 Persistent 任务，不得无人确认地运行。具体命令、文件差异与恢复演练结果应留在当次 #84 评论后再做实屏/调度验收。

## 单一控制者原则

目标仍是保留 Noctalia 作为唯一壁纸渲染器，由一个经确认的调度/轮换控制者决定双屏图像；避免 Noctalia automation、旧 daily/hourly、follower 或其他 hooks 并行覆盖。mpvpaper 锁/解锁 hooks 不属于换图控制者，不应因迁移而默认停用。控制者切换、旧任务处理及 Noctalia automation 调整都必须等用户确认并经阶段验收，不可从此方案推定授权。

## 续接检查点（六阶段）

1. **只读盘点与恢复方案**：重查版本、输出、live/源配置、所有换图 timer/hook/follower 的控制关系、enable/active 状态和脚本权限；核验可用版本与固定方式；记录两屏壁纸和最小备份/恢复命令。完成前不变更桌面。
2. **独立获取与校验**：仅经授权后使用独立测试池；分别验证横竖图真实解码像素、方向和尺寸，记录来源、版本及失败路径。失败不得删除原有可用壁纸；凭据不得进入仓库、日志或命令历史。
3. **手动双屏应用**：无调度，先 dry-run；经单独授权后在正式版 Niri + Noctalia 验证 DP-1 与 HDMI-A-1 实屏效果、互不覆盖及恢复能力。IPC 回读不替代实屏像素验收。
4. **调度与旧任务迁移**：实现默认 1800 秒、可配置任意正整数秒的周期，明确离线补跑、幂等及双屏部分失败策略；区分获取与应用。检查图形会话环境、绝对路径、权限、锁和日志；scoped `chezmoi diff` 后仅在明确授权范围内部署。先手动运行 service，再验收 timer 的真实触发。不得停用无关任务或仅凭 timer active 判定成功。
5. **生命周期及扩展验收**：分别经确认测试热插拔、锁屏/解锁；区分实测、失败、未评估。实验虚拟屏 CI 不替代物理热插拔、PAM/SDDM/Plymouth 验收；这些扩展另行授权，不从桌面换图成功外推。
6. **文档与交接**：仅在实际实施后记录版本、来源、调度、保留策略、排错、回滚和未验证项；按 Issue 分阶段更新证据。本文件不是阶段 6 的实施完成证明。

## 已确认需求与剩余关口

- 获取工具使用 ezwallpaper；两屏分别选图，不承诺热门排行。其他依此前建议，先接 Wallhaven SFW 自然风景，不引入凭据。
- 周期可配置，默认 1800 秒（30 分钟），支持任意正整数秒；不能被上游小时桶静默限制。
- 新管理的双屏图片池合计默认 500 MB（500,000,000 bytes），支持按容量或时间保留；时间模式显式指定时长，不擅自添加默认天数。
- 容量满支持停止或删除旧图，默认停止新增下载、保留已有池继续轮换。删除范围仅新管理资产，保护两屏当前/待应用图，不删除原池。
- 通用缺失能力在上游提 Issue 并在 #84 跟踪；本仓库只做配置与集成，不另写下载器/GC 替代上游。
- 用户已允许固定版本构建、隔离安装、独立取图验证并要求继续；公开配置/计划 CLI 与 fake 外部工具调用是当前测试边界，非实屏验收。

仍待部署关口确认：最终具体文件 diff、备份/恢复命令、旧 timer/follower 的停用清单、实屏应用和新 timer 启用。未确认前不运行 `chezmoi apply`、不启停 timer、不触碰旧图片池；不把缺少能力的配置部署当作策略已生效。

## 后续执行前的验证边界与命令

以下为续接时的只读重查命令；其中版本、IPC、timer 和权限已在盘点时检查，仍需实施前重查。命令不等于部署授权；`chezmoi diff` 可能受外部资源影响，应限定目标并设置超时：

```sh
niri --version
noctalia --version
noctalia msg wallpaper-get DP-1
noctalia msg wallpaper-get HDMI-A-1
systemctl --user list-timers --all
systemctl --user status wallpaper-daily.timer wallpaper-daily.service wallpaper-hourly.timer wallpaper-hourly.service
systemctl --user cat wallpaper-daily.service wallpaper-hourly.service
stat -c '%a %n' ~/.local/bin/wallpaper-daily.sh
chezmoi diff -- ~/.config/noctalia/desktop.toml ~/.config/systemd/user/wallpaper-daily.service ~/.config/systemd/user/wallpaper-daily.timer
```

部署前须对每个具体单元单独核实 `is-enabled`、`is-active`、ExecStart、目标脚本权限及日志；记录命令退出码与时间。`status`/IPC 仅是状态证据，不能证明实屏像素、定时器成功或热插拔恢复。实屏、锁屏、失败重试和任何危险/可见变更均须先获用户授权。测试时保留本机证据，不默认分享截图。

## 备份与回滚计划（仅获授权后执行）

变更前记录两屏当前壁纸、Noctalia live 与源配置、涉及单元原始 enable/active 状态及相关文件权限；备份限于实际要改的配置、unit、脚本和状态文件，存放在用户目录下带时间戳的独立目录。记录备份路径和校验信息。回滚只恢复本次触碰的文件/状态、恢复原有单元状态及两屏壁纸；不清理其他目录、不覆盖工作树既有改动、不停用 mpvpaper hooks。回滚命令须在实施计划中按实际目标写明并经用户确认，不能在此预设或执行。

## 现有参考

- `docs/niri-noctalia.md`：桌面、Noctalia 壁纸配置和既有任务说明（当前为脏文件；仅供只读参考，本次不修改）。
- `dotfiles/dot_config/noctalia/desktop.toml.tmpl`：Noctalia 源模板。
- `dotfiles/dot_config/niri/private_config.kdl`：当前 Niri 显示器配置。
- `dotfiles/dot_config/systemd/user/`：当前用户单元；轮换相关模板包括 `ezwallpaper-rotate.{service,timer}` 与 `ezwallpaper-rotation.{service,timer}`，具体选择见对应集成文档。
- `dotfiles/dot_local/bin/`：当前壁纸相关入口包括 `executable_ezwallpaper-plan.py`、`executable_ezwallpaper-rotation-preflight.py`、`executable_ezwallpaper-sddm-rotate.py` 与 `symlink_ezwallpaper`。
- `dotfiles/dot_config/ezwallpaper/rotation.json.tmpl` 与 `rotation-profile.json.tmpl`：当前 schema-v1 profile 模板；不要将早期的 pool/rotation 提案描述视为已实现的调度或保留策略。
- Issue #84：完整目标、上游证据、阶段验收清单及后续会话入口。
