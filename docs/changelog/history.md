# 协作修改记录（截至 2026-12-15 分拆前）

### 2026-12-14 合并远端桌面更新与本机启动器功能

- **修改简介** 在 `76773c2` 上合入三套启动器的 API 归档与恢复、Codex 桌面偏好和全局规则同步、Claude 更新校验与回滚。保留 `apicodex --help` 和 Antigravity 账号标签，补测隐藏 AnyRouter 时的桌面菜单。
- **修改原因** 两端都改动了命令分发、桌面菜单和协作记录，需要保留双方功能与记录。
- **验证情况** Windows 全量 736 项通过、38 项跳过，专项 106 项通过。Python 3.10 语法、PowerShell 解析、三个启动器帮助和 Git 差异检查通过。
- **本机规则** 按用户授权，GitHub 小流量查询及增量传输可使用现有代理。大文件、批量下载和明确要求直连的任务沿用原规则。已核对本机全局 `AGENTS.md` 与 18 份副本一致。

### 2026-12-14：更新 zzzcoding666 桌面设置和上游模型目录

- 修改简介：同步官方字号、系统配色和上下文显示，保留本机完全访问。按用户指定，只显示新密钥返回的 GPT-6.3 Astra、GPT-6.2 Sol 和 GPT-5.3 Codex Spark，默认 GPT-6.3 Astra / xhigh。
- 修改原因：原密钥在模型接口返回 HTTP 401，原默认模型未列入新目录。用户通过本机遮蔽输入框提供新密钥，验证后更新加密存储和该实例的系统凭据。
- 验证情况：真实模型接口和常规刷新预览通过，CLI 与桌面后端在隔离环境中均仅列出三个模型，配置、推理档位和登录状态读回通过。未向模型发送生成请求，未打开或重启桌面窗口。
- 保存边界：旧 15 项模型目录、刷新信息和默认选择保存在 `~/.codex-api/configuration-backups/zzzcoding666-models-20261214-120223-341849/`，旧偏好保存在 `~/.codex-api/configuration-backups/defaults-20261214-115957-721920/`。未修改启动器代码、其他上游或聊天历史。

### 2026-12-14：为 apicodex 新增官方桌面偏好初始化和全局规则同步

- 修改简介：新增 `apicodex defaults` 并在本机启用。新建或导入 API 配置时初始化桌面外观、推理设置和本机权限，显式或导入的推理强度优先。后续启动只刷新全局 `AGENTS.md`，保留各实例的个人偏好。
- 修改原因：减少逐个上游重复设置的操作。已有实例中只为 chatflowsai 应用偏好，保留 keyruo 的设置。17 个 API 配置（含 11 个归档项）和 1 个具名账号均已同步官方全局规则。
- 验证情况：专项 8 项通过，两次全量均为 703 passed、38 skipped。18 份规则逐字节一致，仓库外复检无待改项。隔离桌面后端读回字号 16/16/11、系统配色、默认 xhigh 和 Astra 七档推理，目标本机权限读回 full-access，其他 39 项桌面状态未变。
- 保存边界：仅同步本机桌面的权限选择，保留确认提示和 CLI 权限策略。旧设置与旧规则备份在 `~/.codex-api/configuration-backups/defaults-20261214-092138-*/`。未重启运行中的实例，未验证重开后的实际界面或上游各档推理请求。

### 2026-12-14：修正 keyruo 和 chatflowsai 的 Astra 上下文窗口

- 修改简介：按本机 Codex CLI 0.177.4 内置目录，仅更新两个 API Profile 的 `models.json` 中 `gpt-6.3-astra` 的默认窗口至 272000、最大窗口至 872000。原文件保存在 `~/.codex-api/configuration-backups/astra-context-20261214-090002/`。
- 修改原因：两个节点仍沿用旧目录的 128000 回退值，按 95% 计算只有 121600 个可用 token。
- 验证情况：隔离目录与本机模拟接口复现旧值 121600，CLI 和桌面端自带后端分别加载两份新目录，四次测试的启动事件和用量回报均为 258400。复检无待改字段，登记文件、两个配置文件和其他节点目录哈希不变。未重启桌面端，未向真实上游请求或验证其长上下文上限。

### 2026-12-14：Codex 同上游使用原生子代理，另开聊天和 CLI 保持可见

- 修改简介：更新本机 `~/.agents/skills/codex-tui`。同一 API Profile 的委派沿用原生子代理，“另开对话”在目标桌面建聊，CLI 新建或恢复必须核实当前聊天右侧终端。旧的内部终端直接启动会被拒绝。
- 修改原因：keyruo 缺少订阅账号标识，旧路由误选内部 TUI，用户无法看到执行过程。
- 验证情况：21 项路由和隔离检查、9 项桌面检查、5 项面板检查通过。实测 keyruo 历史读取、当前聊天右侧终端绑定和无模型命令回读。桌面新建和 CLI 启动参数使用模拟验证，未派真实任务。
- 保存边界：Claude、Antigravity 及共用脚本等 62 个文件哈希一致。原有任务未中断，技能备份和检查脚本保存在 `~/.agents/backups/codex-tui-visible-20261213-235831/`。

### 2026-12-14 合并本机启动器改动与仓库已有功能

- 修改简介：收录 apicodex 帮助、具名账号的内置插件市场路径修复、apiagy 账号菜单与窗口标签、官方插件及规则同步、流式首段等待和通用工具接入。保留独立插件和本地设置，核对插件清单中的目录边界。
- 修改原因：安装版有尚未进入仓库的功能，仓库同时包含更新的跨设备同步和多密钥兼容代码。按功能合并，避免用旧安装文件覆盖新版逻辑。
- 验证情况：Windows 全量 705 passed、38 skipped、324 subtests，专项 73 passed。Python 3.10 语法、PowerShell 7 解析和 Git 差异检查通过。用临时账号目录和模拟窗口验证本批合并，未启动真实窗口或改动本机安装。

### 2026-12-13：补齐 keyruo 桌面端的看板项目与侧栏分组

- 修改简介：通过官方 `--open-project` 在现有 keyruo 实例添加看板目录，用 app-server 把原对话关联到桌面创建的项目，清理先前导入且已确认空置的临时项目。
- 修改原因：用户确认单独导入后侧栏未出现项目和对话。此版本单独维护桌面项目清单，并将添加目录前已存在的对话标记为无项目。
- 验证情况：备份后在独立桌面偏好库 `.codex-global-state.sqlite` 中更新分组、无项目列表、项目顺序和展开状态。读回桌面项目与后端 ID 映射一致，目录和项目筛选均命中原对话，旧项目分组不变，偏好库完整性检查通过。
- 窗口验收：将原对话链接交给 keyruo 实例后，用户截图确认已打开对话并显示历史。左侧项目仍为「暂无聊天」，CLI 持有写入权，桌面端暂时只读。未重启实例或中断任务。
- 保存边界：未手工改写会话库或来源。四项偏好原值保存在本机 `~/.codex-api/configuration-backups/keyruo-sidebar-01a26ffd-7a73-7122-8357-4c20554035a3.json`。

### 2026-12-13：将本地模型训练看板加入 keyruo 桌面项目

- 修改简介：通过 keyruo 的官方 app-server 导入项目目录和既有 CLI 对话「开发中文本地模型训练看板」，保留原会话 ID 和历史。
- 修改原因：独立对话所在的同级目录尚未登记到该桌面实例，用户希望从侧栏项目找到它。
- 验证情况：重新连接后按项目、目录和两者组合查询均返回原对话，当前账号筛选也通过，父对话归属未变。运行中的 keyruo 桌面端已重新请求会话列表，未重启实例，侧栏实际显示尚未核实。

### 2026-12-13：三个启动器支持本机 API 归档与恢复

- 修改简介：新增 `archive`、`restore`、`list --archived` 和 `list --all`，apiagy 通过 `api` 子命令管理。启动菜单、默认同步和 Codex 自动及批量模型刷新跳过归档项，按名启动和桥接仍可用。
- 修改原因：按用户确认将本机 11 个 Codex 和 6 个 Claude 旧入口收起。Codex 保留 anyrouter、prism、tiantiansub2api、zzzcoding666，Claude 保留 anyrouter 和 anyrouter-neon，账号菜单照旧。
- 验证情况：修正旧测试使用真实归档路径的问题后，Windows 全量 695 passed、38 skipped。仓库外命令读回名单、模拟各启动菜单选择与按名启动、恢复预览、Python 3.10 语法和 diff 检查通过。
- 保存边界：归档状态只写入本机独立文件，三份原登记文件哈希一致。未删除历史或凭据，未切换账号、打开应用窗口、请求上游或同步到其他设备。

### 2026-12-13 同步官方 Antigravity 的通用技能和 Overleaf 到 AnyRouter 桌面

- 修改简介：AnyRouter 桌面启动时单向更新 codex-tui 和 remote-desktop-kiwi 的说明及脚本入口。子进程调用官方脚本，TUI 当前线程指针单独保存，桌面对话继续共用绑定检查。保留同名本地内容、专用插件和各自的账号与历史。
- 修改原因：原有同步只覆盖插件和全局规则。隔离环境的用户目录不同，直接复制脚本找不到账号。官方 Overleaf 配置与公共定义使用同一环境变量，桌面直读会原样发送占位符。用户同意同步，验收仅检查连接及工具清单。
- 验证情况：全量 698 passed、38 skipped、324 subtests。安装版测试副本按本机已有启动参数和窗口等待接口适配，29 passed。当前 AnyRouter 后端技能数从 18 增至 20，刷新后 Overleaf 33 项、Quick Open 2 项就绪。窗口进程不变。启动器原件和原空 MCP 文件在 C:/tools/backups/apiagy-shared-20261213-135703/。
- 安全说明：Overleaf 仅由专用标准输入输出进程在运行时读取公共变量。核对两处定义、交大域名和项目路径，拒绝重定向，未将凭据写入新配置。未调用论文工具、连接 Kiwi、发送对话消息或修改官方环境。

### 2026-12-13 延长 AnyRouter 桌面流式请求的等待时间

- 修改简介：仅更新 AnyRouter 桌面网关。首段最多等 180 秒，等待期间每 30 秒向桌面发送空行。开始转发后不插入保活内容，非流式接口沿用原逻辑。
- 修改原因：Neon 偶尔超过 60 秒才响应，桌面端等不到响应头会重试。仅修改原来 90 秒的上游超时无法避免这个问题。
- 验证情况：全量 685 passed、38 skipped、324 subtests，安装版网关 27 passed。真实 Antigravity 后端配模拟 Neon 上游，延迟 119 和 170 秒都只请求一次正文并收齐三段。只重开了 AnyRouter 窗口，桥接确认原对话仍可读取。原件位于 C:/tools/backups/apiagy-sse-timeout-20261213-1105/。
- 错误处理：发出响应头前保留上游 HTTP 错误码，之后使用流内错误事件。未向真实上游发送测试消息，未改变限流策略。

### 2026-12-06：为 apicodex 添加 `--help`，更新官方 Codex CLI

- 修改简介：单独运行 `apicodex --help` 可直接查看启动器帮助，与 `--api-help` 等效。子命令帮助仍传给对应入口。已同步到 `C:/tools/apiagent.py`，原件备份在 `C:/tools/backups/apicodex-help-20261206-161820-234377/`。
- 修改原因：用户希望少记一个专用帮助选项，并升级本机终端使用的 Codex CLI。
- 验证情况：全量 675 passed、38 skipped、324 subtests。安装版两种帮助输出一致，`exec --help` 继续显示原生帮助。`apicodex --up` 将官方 CLI 从 0.169.1 升至 0.174.0，直接运行及经 AnyRouter Profile 调用均读回 0.174.0。

### 2026-12-03：配置 AnyRouter Neon CCFormat 的 Claude Code 入口

- 修改简介：新增本机隔离节点 `anyrouter-neon`，默认使用 `gemini-4-neon-cc-format`。从现有 AnyRouter 节点加密复制两把已登记密钥，初始选择 `account-2`。
- 修改原因：AnyRouter 的模型目录已列出该模型的 Anthropic 接口，用户希望在 Claude Code 里试用并保留独立会话。
- 验证情况：`apiclaude --api-list` 可见新节点，Claude Code 2.1.332 通过 `apiclaude --api-profile anyrouter-neon` 实际调用 `Read` 并准确回复测试文件内容。核对其他节点和原选中节点一致。

### 2026-12-03：在 Claude Code 的 AnyRouter 节点加入 Gemini 4 Neon CCFormat

- 修改简介：在 `~/.apiclaude/nodes/anyrouter/settings.json` 加入 `/model` 自定义选项 `Gemini 4 Neon (AnyRouter CCFormat)`，实际模型 ID 为 `gemini-4-neon-cc-format`。启动默认 `claude-fable-5-2[1m]`、节点登记和密钥选择保持原值。
- 修改原因：用户希望在原有 AnyRouter 节点里试用上游新增的 Claude Code 兼容模型，沿用节点的聊天历史和已存密钥。
- 验证情况：两把密钥的 `/v1/models` 均列出该 ID，Anthropic Messages 实际文本回复均通过。Claude Code 2.1.334 使用 account-1 调用 `Read`，正确返回临时测试文件内容。从安装版 CLI 初始化响应核对了保存后的菜单项，未操作交互窗口。原配置备份在 `~/.apiclaude/backups/anyrouter-neon-cc-format-20261203-011215-018073/settings.json`。无启动器源码改动。

### 2026-11-29：将切换前的官方 Antigravity 账号登记为 A

- 修改简介：将切换到 B 前保存在 SecureStore 的官方登录登记为 `apiagy` 账号 A。
- 修改原因：用户希望以后通过 `apiagy` 在 A 与 B 之间切换，本次继续使用 B 启动官方 App。
- 验证情况：`apiagy account list` 列出了 A 和 B；从 SecureStore 读回核对两项登录及原备份，确认 A 和 B 是不同账号。登记前后从 Windows 凭据管理器读回的官方登录均为 B。

### 2026-11-29：将本机官方 Antigravity 登录切换到 B

- 修改简介：按用户要求，通过 `apiagy default B` 将 Windows 凭据管理器中的官方 Antigravity 登录切换到 B，并在命令退出后保留。
- 修改原因：用户希望随后点击官方 App 时直接使用 B 账号。
- 验证情况：切换前确认官方进程已退出，且没有优先于 Windows 凭据的登录文件。官方 CLI 1.5.20 版本探测成功，退出后从 Windows 凭据管理器读回的登录与已登记 B 完全一致，先前登录从 SecureStore 备份读回一致。用户从原官方 App 入口打开，完成首次使用确认并确认当前账号为 B。

### 2026-11-29：直连下载官方 CLI 并打开 B 的登录页

- 修改简介：经用户批准，通过本机 WLAN 直连下载 Google Antigravity CLI 1.5.20 到独立目录，仅为本次 `apiagy account login B` 设置进程 PATH。
- 修改原因：本机原有 CLI 1.2.16 缺少 B 登录所需的 `acp` 子命令。
- 验证情况：下载的 246,657,264 字节与 Google 发布清单 SHA-512 一致，Google LLC Authenticode 签名有效，二进制报告 1.5.20。启动器收到官方 OAuth 地址并在默认浏览器打开，交由用户完成授权；原 CLI 和用户 PATH 保留。

### 2026-11-29：拉取远端并验收本机 apiagy 注册条件

- 修改简介：将本机 `main` 从 `f492dee` 快进至 `aa12217`，恢复原有未提交改动并合并双方协作记录。同步前快照保留于 stash `02475b0fd122821b1cfc9145c29c60196377fb68`。
- 修改原因：确认远端发布的 `apiagy` 能否通过本机 PATH 调用，以及本机是否具备账号登记条件。
- 验证情况：仓库已在用户 PATH，PowerShell 和 CMD 从仓库外可运行 `apiagy`，Git Bash 可运行 `apiagy.bat`。临时目录用合成登录完成 EFS 导入和 DPAPI 读回，本机凭据管理器中的现有 Antigravity 登录格式可用，AnyRouter 的预检可读取两把已存密钥。官方 Desktop 2.36.0 被启动器找到，当前 `agy.exe` 1.2.16 拒绝新登录所需的 `acp` 子命令。全量 687 passed、38 skipped，Python 3.10 语法和 diff 检查通过。
- 保存边界：未登记真实账号或 AnyRouter 配置，未启动 OAuth 或 Desktop，未更新官方 CLI 或修改 PATH。

### 2026-11-29：合入远端同步功能并发布本机 apiagy

- 修改简介：保留远端跨设备加密同步和 macOS 桌面选择入口，发布本机 apiagy、Codex 外置数据目录与 Claude 的 Codex 密钥导入。新 Claude 节点采用远端多密钥格式，旧 Windows 节点继续沿用已登记格式，两种格式均能参与同步。
- 修改原因：用户要求合入远端两个提交并保留本机改动。双方 Claude 多密钥使用不同字段，统一通过同一读取和写入逻辑兼容，保留当前密钥、历史路径及独立凭据。
- 验证情况：Windows 全量 673 passed、38 skipped、322 subtests，专项 134 passed、17 subtests。Python 3.10 语法、macOS 入口脚本语法、CLI 帮助及 diff 检查通过。旧登记选钥、Codex 密钥导入、向新设备同步及旧登记原格式回写均有回归。
- 发布边界：本批提交源码、测试、说明和协作记录。账号数据、密钥、本机验收文件和安装目录留在本机。

### 2026-11-29：apiagy 随官方 CLI 与 Desktop 安装使用

- 修改简介：移除 CLI 和 Desktop 的固定版本启动门槛。CLI 从 PATH 查找 `agy.exe`，Desktop 使用官方安装目录中的 `Antigravity.exe`。保留管理员策略、EFS 登录暂存、账号隔离、身份核对和网关就绪检查；隔离实例仍关闭自身自动更新，由官方环境维护共享安装。
- 修改原因：用户要求像 apicodex 一样复用当前官方安装。官方 Desktop 已更新到 2.36.0，旧启动器还要求 2.35.2，导致所有 `apiagy --desktop` 入口无法启动。
- 验证情况：全量 651 passed、38 skipped、319 subtests；安装版专项 80 passed，Python 3.10 语法和部署哈希通过。安装入口解析到官方 CLI 1.5.14 与 Desktop 2.36.0。临时环境使用真实 2.36.0 App 无窗口启动，AnyRouter 原生网关认证与七个模型 ID 检查通过；使用合成密钥，无上游请求。Google A/B 实际登录、Default 换号及可见窗口交互未重验。
- 保存边界：已更新 `C:/tools` 三个 apiagy 模块，原版备份 `C:/tools/backups/apiagy-use-installed-version-20261129-145829/`。原 19 个相关进程 PID 和启动时间核对一致，未操作正在使用的窗口或切换账号；无提交或推送。

### 2026-11-28：统一 `claude update` 与 `apiclaude` 的更新入口

- 修改简介：Windows 的 PowerShell、CMD、Git Bash 都可从用户 PATH 调用统一入口。`claude update`、`apiclaude update` 和 `apiclaude --up` 共用更新及校验逻辑，其余 `claude` 参数转交给实际 CLI。
- 修改原因：用户需要原生命令与 `apiclaude` 更新命令互换，并共用失败处理。
- 验证情况：本机以 npm 缓存分别完成三条真实更新命令，均验证为 `2.1.332`。原生入口缺缓存时返回失败并保留原执行文件。三个 shell 的校验入口通过，全量测试 573 passed、38 skipped。

### 2026-11-28：修复 Windows 上 Claude Code 的 npm 更新与启动校验

- 修改简介：统一 `apiclaude --up` 与 `apiclaude update`。npm 版先安装并校验候选，切换后再验，切换失败时恢复原版本。原生版沿用官方更新命令并校验启动。增加 `update --check` 和 npm 占位文件的识别。
- 修改原因：npm 全局更新可能在原生二进制安装失败后返回成功，留下不能执行的占位文件。
- 验证情况：本机已安装 Anthropic 签名的 `2.1.332`，正式入口通过一次隔离节点的本地 Messages 往返。实测 npm 离线更新成功及缺缓存时保留原执行文件。完整测试 568 passed、38 skipped。28 份节点配置及会话文件哈希一致。
- 保存边界：首次运行旧测试时因模拟范围不足触发一次真实 npm 升级，已补齐测试隔离。API 节点凭据与真实上游未参与验证。

### 2026-11-27：补齐 Google 账号 Desktop，并纠正 Default 的官方环境语义

- 修改简介：`apiagy --desktop` 现与 CLI 使用同一层级：Default 下选 A/B，外侧 A/B 为隔离入口，AnyRouter 保持原有两把密钥及七档模型。Default 改为真正的官方 Windows 登录与官方历史，旧 `~/.apiagy/profiles/default` 历史快照保留原位；外侧账号的 Desktop 通过已验证的目录联接共用对应 CLI 数据，Electron 状态各自独立，同一账号串行、不同账号可并行。
- 修改原因：用户明确 Default 是原本官方环境，只切登录、不换历史；此前 CLI Default 实际使用初始快照，且 Google 账号没有 Desktop 入口。本批新增 `apiagy_account_desktop.py`、`apiagy_official.py`，提取共用桌面环境与身份检查，保留 AnyRouter 行为。官方进程未退出时拒绝 Default 换号，切换前将原登录保存到 SecureStore；隔离桌面凭据仅在运行期以 EFS 文件提供，身份核对、刷新读回、异常恢复及残留后端保护均纳入验证。
- 验证情况：全量 649 passed、38 skipped、319 subtests；安装专项 78 passed，Python 3.10 语法/diff/部署哈希通过。A/B 临时官方后端身份均正确；A 桌面聊天被 CLI 列出并加载，CLI 新聊天及回复被桌面真正的历史列表接口读取，B 未混入 A 聊天。两个完整官方 App 的无窗口 worker 可并行，退出后暂存登录和标记清理通过。Windows 凭据合成项写入/更新/读回/清理及真实官方进程阻止换号通过；没有对正在使用的官方窗口执行真实 Default 换号，也未验收可见 GUI 点击。
- 保存边界：原 17 个相关进程 PID/创建时间和受保护配置不变；仅测试自建临时 App 进程树的退出，未操作用户窗口。受管 B 凭据在验证时正常刷新并加密保存，原官方 Windows 登录未被本任务替换，A/B/AnyRouter 登记及旧 Default 快照保留。部署四个相关模块，备份 `C:/tools/backups/apiagy-google-desktop-20261127-133723/`，证据 `native-audit/apiagy-accounts-desktop-20261127/`；未提交或推送，其他已有未提交改动保留。

### 2026-11-26：补齐 AnyRouter Desktop 原生思考档位

- 修改简介：继续使用 `apiagy --desktop`，Neon 增加 Low / Medium / High / XHigh，Carbon 增加 Low / Medium / High。仅部署 `apiagy_gateway.py`；保留原 Neon High、Carbon Medium 标识及默认辅助任务模型，原生后端按选择发送思考参数，网关仍只转发两个基础模型路径。
- 修改原因：此前每个模型只登记一个原生 ID，界面因而只有固定档位；现在使用本机 2.35.2 已识别的七个原生 ID，不修改应用包或自行编造 Carbon XHigh。磁盘更新只在下次启动生效。
- 验证情况：全量 627 passed、38 skipped、319 subtests；安装模块专项 56 passed，Python 3.10 语法、diff、部署哈希通过。临时隔离原生后端的七项模型、选择清单、健康检查及实际请求参数逐项通过，均保留 18 项工具定义；Neon 四档最小真实请求均获回复。Carbon Low 真实请求仍为上游空响应，结合此前两把密钥的空流结果，不声称 Carbon 生成已通过；未操作实际 GUI 选择器。
- 保存边界：33 个原有相关进程的 PID/创建时间、运行状态、密钥选择、桌面配置、CLI API 登记及 Google 账号登记不变。未操作窗口、重启进程、改写活跃配置或提交推送；备份 `C:/tools/backups/apiagy-thinking-20261126-202244/`，证据 `native-audit/apiagy-thinking-20261126/`。两把密钥继续共用隔离 Desktop 历史，既有未提交改动保留。

### 2026-11-26：Desktop 模型列表加入 Carbon，保留原命令格式

- 修改简介：按用户后续纠正，保留 `apiagy --desktop`，不增加 CLI/Desktop 二级菜单或其他命令；仅将 `gemini-4-carbon` 加入 Desktop 原生网关模型列表和严格限定的转发路由。原生显示 Carbon Medium、Neon High，保留 Neon 初始默认及用户已保存的选择。只部署 `apiagy_desktop.py`、`apiagy_gateway.py`，新选项下次启动生效。
- 修改原因：需要可选 Carbon，同时用户正在使用现有窗口，禁止为更新模型而重启或切换实例。运行中的 worker 已加载旧代码，因此磁盘更新不改变当前窗口的环境和模型列表。
- 验证情况：全量 619 passed、38 skipped、319 subtests；预加载安装模块专项 48 passed，Python 3.10 语法、diff、部署哈希通过。临时隔离后端列出两个模型且健康检查通过，Carbon 路由转发及保留模型选择回归通过；实际 Carbon 生成未通过，两把密钥的直接简单请求均 HTTP 200 空内容，桌面工具试验报上游空响应，不声称 Carbon 已能正常回复。
- 保存边界：现有 worker/Desktop/后端 PID 及创建时间不变；运行状态、密钥选择、桌面模型配置、CLI API 登记、Google 账号登记哈希不变。没有 Computer Use、窗口操作、进程停止或配置改写；安装备份 `C:/tools/backups/apiagy-carbon-20261126-195852/`，证据 `native-audit/apiagy-carbon-20261126/verification.json`。未提交或推送，既有未提交改动保留。

### 2026-11-26：原生网关接通隔离的 AnyRouter Desktop

- 修改简介：新增 `apiagy_desktop.py`、`apiagy_gateway.py` 和 `apiagy --desktop [anyrouter] [--key NAME]`，已部署至 `C:/tools`。两把已存密钥共用 `~/.apiagy/desktop/anyrouter/home` 的桌面历史，Electron 数据独立放在相邻 `electron`；Desktop 单独记住密钥选择，与已有 API CLI 及 Google A/B/Default 分开。后台 worker 随该 App 进程维护本机网关，活动实例拒绝重开或换钥。
- 修改原因：纠正前轮只测 CLI API 变量得出的不完整结论；官方 Desktop 2.35.2 支持 Enterprise Gateway。AnyRouter 对原生工具 schema 中字符串形式的 `maxItems` 等整数返回空流，仅转换这些数值即可正常生成并保留工具。网关限回环地址、临时鉴权和固定 Neon 路由，不修改官方安装包；真实上游 key 仅在 SecureStore/worker 内存，Desktop 只收到临时本机 token。
- 验证情况：全量 618 passed、38 skipped、319 subtests passed；安装版专项 47 passed，Python 3.10 语法、diff 和部署哈希通过。两把真实密钥在同一官方 Desktop 后端会话 `3bad7224-0421-4c57-aeba-090cd3319136` 中成功续聊。安装入口打开新窗口、显示 Neon High、网关认证成功，并在其真实后端读取测试文件返回预期内容；会话 `210d9b1d-94b2-4562-a78e-4044293de3f0` 已在新窗口侧栏可见。Computer Use 仅列窗口/读取新窗口状态，没有点击、输入、激活或关闭原窗口；最终保留 account-1 新窗口。实际 GUI 关闭后再选 account-2 的完整操作未执行；其他模型、档位、可选功能未逐项验收。
- 保存边界：原进程 ID/创建时间、原 Google 账号登记、API CLI 登记、普通 agy 设置、原 Desktop 配置及官方包哈希不变。新目录可读文件扫描未发现上游明文 key；运行中被锁的缓存等 41 项未读取，不宣称全文件扫描完成。后台无控制台，隔离实例关闭后台驻留和自动 App 更新；只锁定已验证版本，有管理员策略时拒绝自行覆盖。安装备份 `C:/tools/backups/apiagy-desktop-gateway-20261126-192153/`，证据 `native-audit/apiagy-desktop-20261126/`。未提交、推送或修改原密钥；已有未提交改动保留。

### 2026-11-26：核查 AnyRouter 的 Antigravity Desktop 接入可行性

> 后续纠正：此项只验证了 `GEMINI_API_KEY`，未覆盖原生 Enterprise Gateway，不能据此否定 Desktop API 接入。后续网关路径已实测接通，以上一条记录为准。

- 修改简介：核查本机 Antigravity App 2.35.2 安装包、启动参数和前端，使用新建临时目录运行官方桌面后端做有限验证；未增加正式 Desktop 启动入口，未修改启动器或官方程序。
- 结论与原因：后端支持独立 `gemini_dir` / `app_data_dir`，但设置非空测试 `GEMINI_API_KEY`、本地测试 endpoint、CLI 的 modelProvider 配置，并显式选择 `model_api_client_type=gemini` 后，桌面认证仍报告 no_token，GetAuthStatus 返回空 authResult，headless 路径要求 Google OAuth。桌面登录前端未找到 Gemini API key 入口；官方文档的 API key 指引明确针对 CLI。因此当前正常配置路径尚不能得到可用的 AnyRouter Desktop，不把“支持 Gemini 模型客户端”误认为“支持 API key 登录”。
- 验证与边界：临时后端正常退出，确认采用文件式凭据存储且未生成 Google 登录文件；只用合成密钥、未调用真实模型，原有 16 个 Antigravity 进程均仍存在。未开窗口、改应用包、替换后端或改登录状态；完整隔离 Desktop 窗口及其他改造方案未验证。本批无产品源码改动，不重复跑全量测试；证据 `native-audit/apiagy-desktop-20261126/backend-probe.json`，未提交或推送。

### 2026-11-26：apiagy 增加隔离的 AnyRouter Neon 入口

- 修改简介：新增 `apiagy_api.py` 与主菜单 AnyRouter 入口，支持 `apiagy anyrouter`、密钥预检导入、列出及选择。按用户确认，两把已存 AnyRouter 密钥复制为独立 SecureStore 凭据，内部共用历史，数据放在 `~/.apiagy/api-profiles/anyrouter`，与 Google A/B、Default、普通 agy 分开。已部署至 `C:/tools`，默认内置 `Gemini 4 Neon (Medium)`、`account-1`。
- 修改原因：AnyRouter 新增 `gemini-4-neon`，原 apiagy 只有 Google 登录入口；需要隔离 API 配置、历史、缓存与密钥选择。实测自定义 `gemini-api://gemini-4-neon` 能列出但生成时报模型解析错误，最终采用已验证的内置 Neon，不保留该自定义配置。
- 验证情况：完整 pytest 595 passed、38 skipped、319 subtests passed，安装模块专项 24 passed；Python 3.10 语法与 diff 检查通过。真实官方 TUI 下 account-1 收到预期回复，切 account-2 恢复同一会话并成功读取测试文件、返回内容；测试会话 `77e130e0-6f9b-4b3a-b3fd-9ffb0cc70224` 保留。其他模型及推理档位未逐项验证，未新增 Desktop 集成。
- 保存边界：两把密钥不写参数或明文文件；目标目录扫描无明文密钥，退出后无活动标记及 Google 登录暂存文件。验收期间 Google 账号登记、普通 agy 设置、Codex/Claude 登记哈希不变，未操作用户窗口或停止用户进程；新实例首次设置已取消可选的交互数据收集。备份 `C:/tools/backups/apiagy-anyrouter-20261126/`，验证摘要 `native-audit/apiagy-anyrouter-20261126/verification.json`，无提交或推送。

### 2026-11-24：新增 Windows apiagy 账号入口和默认共享历史

- 修改简介：新增 `apiagy`。菜单 0 首次快照导入现有 Antigravity CLI 历史，再选 A 或 B，菜单 1 和 2 保持各自空起步的独立历史。已安装到 `C:/tools`，登记当前 Windows 登录 A 和已验证的 B。
- 修改原因：按用户确认的双层菜单实现同一组 Google 登录复用，支持默认历史换号续接和两账号独立并行。
- 验证情况：42 个会话数据库全部复制，原 43 个数据库哈希保留。官方 ACP 下 A/B 共用入口返回相同的 41 个可列出会话，并各自成功恢复同一条旧聊天。两个独立入口均列出 0 条且可并行，官方 `agy` 1.5.14 原生模型列表及已安装菜单 `0 → 2` 的账号 B 识别通过。全量 580 passed、38 skipped、319 subtests，Python 3.10 语法与 diff 检查通过。全屏启动首次主题选择后的工作区交互及真实生成未验。
- 安全说明：长期凭据走 SecureStore。仅按用户确认给这条路径在运行期提供 EFS 加密的官方文件，退出后核对刷新结果并清理运行文件。版本或存储参数不符合已验证条件时拒绝启动，现有官方账号与 App 保留。本轮没有提交或推送。

### 2026-12-02：配置 AnyRouter 的 Gemini 4 Neon Claude Code 节点

- 修改简介：新增本机隔离节点 `anyrouter-neon`，默认模型为 `gemini-4-neon-cc-format`，沿用 AnyRouter 代理设置，独立凭据保存在 macOS Keychain。
- 修改原因：为 AnyRouter 新上线的 Claude Code 兼容模型提供独立启动入口与会话目录。
- 验证情况：AnyRouter 模型目录返回该 ID。Claude Code 2.1.330 通过新节点成功调用 `Read` 读取合成测试文件并原样返回内容，实际用量记录指向该模型。核对原节点配置，恢复测试前的菜单默认项。

### 2026-11-22：对齐 xingchi Profile 的 GPT-6.1 Sol 上下文窗口

- 将本机 `sync-xingchi/models.json` 中 GPT-6.1 Sol 的 `context_window` 从 272000 更新为官方目录的 500000，并备份原目录文件。
- Profile 的模型刷新保留已有条目，导致该模型继续使用旧窗口，按 95% 计算后显示 258400。
- 使用 Desktop 0.171.0-alpha.13 引擎和本地模拟服务核对。同一 app-server 在目录更新后，新会话读取 475000，已打开的会话继续使用 258400。星驰模型列表未提供窗口大小，实际长输入上限未经实测。

### 2026-11-21：发布 Mac 多实例桌面选择入口

- 修改简介：新增可移植的 `apicodex-desktop.command`，安装器通过 `--desktop-shortcut` 按需安装“ChatGPT 多实例”桌面入口；使用已有 Profile 菜单与菜单栏切换，保留不同内容的已有入口并提示处理。补充安装说明，纠正具名账号 Desktop 的平台描述。
- 修改原因：Mac 核心隔离适配已在 `8090b78` 发布，本次将已验收的本机桌面入口整理成其他 Mac 可直接安装的功能。
- 验证情况：默认安装、重复安装、参数传递、不同文件和链接保护、缺失入口提示均通过，真实桌面安装及帮助入口通过；官方账号与两个 API 实例并存、重复启动复用与菜单切换已实测。全量 541 passed、42 skipped、15 failed、299 subtests passed，与未修改远端基线的失败集合完全一致；Shell 语法及 diff 检查通过。本次发布仅包含桌面入口、安装器、说明和相关记录。

### 2026-11-21：确保 Mac 菜单切换实例时窗口置前

- 修改简介：菜单栏切换目标进程时同时请求激活该进程的所有窗口，避免菜单标题更新而目标窗口仍留在后面；补充回归检查和 README 说明。
- 修改原因：用户报告选择 `xingchi` / `zzzcoding` 后顶部名称变化，但窗口没有出现在桌面最前方。实测菜单回调已选中正确进程；此前只调用忽略其他应用的激活选项，不明确要求抬升该实例窗口。
- 验证情况：以真实 `ChatGPT.app` 两个独立实例从重载后的原生菜单双向切换；每次目标 PID 均成为前台，目标窗口在 CoreGraphics 当前屏幕窗口序列中位于另一个实例之前。菜单栏与 macOS 启动专项 22 passed、2 subtests passed，Python 编译与 `git diff --check` 通过。全量测试 411 passed、42 skipped、178 failed、266 subtests passed；失败分布在多组非菜单栏测试，未逐项判定基线关系。

### 2026-11-21：启用并验收 Mac 官方与 API Desktop 多实例

- 修改简介：复用已有 Mac Desktop 启动与菜单栏支持，打开 zzzcoding、xingchi 两个隔离实例；桌面新增 `ChatGPT 多实例.command`，调用现有 `apicodex --desktop` 选择菜单。本次未修改启动器源码。
- 修改原因：用户希望 Mac 具备 Windows 的多实例使用方式，需确认当前 ChatGPT 版本的实例隔离与切换正常。
- 验证情况：ChatGPT 26.1117.41037 上官方账号与两个 API 窗口同时运行，分别打开各自 `state_5.sqlite`；重复启动两个 API 节点复用原 PID，菜单 0→1 准确激活原官方 PID，原生菜单显示两个节点。Mac 启动、菜单栏及 CLI 30 项既有测试通过；桌面入口语法与实际选择 Profile 6 通过，未发送模型生成请求。配置备份及验收记录位于 `~/.codex-api/backups/mac-desktop-multi-20261121-203226/`。

### 2026-11-21：补回计数状态栏的原有显示项目

- 修改简介：状态栏渲染改为遵循 TUI 快照的 `config.statusline_items` 及用户顺序，补回模型推理档位（含 max）、目录、会话名、累计输入/输出 token 等可用字段，最后追加请求次数；未选中的上下文项目不再额外插入。新增四项显示与缺省值回归测试，更新 README。
- 修改原因：首版自定义 provider 接管整行后只渲染模型名与上下文，漏接用户已有的 statusline 显示项目；真实 `model_reasoning_effort = "max"` 和原有 `tui.status_line` 配置未被覆盖。
- 验证情况：专项 19 passed；全量 560 passed、42 skipped、15 failed、299 subtests passed，失败集合与修改前基线一致。真实安装 Profile 新开无消息 TUI 已显示 `GPT-6.1-Sol max`、当前目录及请求次数；代表性快照验证会话名、累计输入/输出 token、零值与用户顺序。此次仅改渲染和测试，不改 Profile 配置、模型参数、请求计数或接续逻辑；已运行的 provider 进程在重开 TUI 后加载新代码。

### 2026-11-21：为 xingchi Profile 安装请求计数与自动接续

- 修改简介：新增 `codex_request_counter.py` 与 `apicodex counter install/status/disable`，使用原生 MCP 状态栏在输入栏下方显示请求次数、模型和上下文；PreModelRequest Hook 独立持久计数，默认 90/100 在下一次采样前暂停旧轮次，或在 Stop 后通过本机控制 socket 和原生 TUI 工具创建接续任务。继承目录、模型、推理和权限，发送“接续”及可见历史交接文件；保留接续链，异常结果不重复建任务。增加 15 项测试和 README 使用说明。
- 修改原因：`sync-xingchi` 日志明确返回 `session_request_limit_exceeded`，限制为每会话 100 次请求；诊断日志每线程仅保留约 1,000 行，不能据此完整计数。旧历史由 token 快照变化估算并显示 `≈`；新计数记录采样、压缩和 harness 重试，给底层 HTTP 重试与上游差异预留十次余量。
- 验证情况：新增专项 15 passed；全量 556 passed、42 skipped、15 failed、299 subtests passed，失败集合与修改前基线完全一致。真实 0.171.0 TUI 接本地模拟上游，以阈值 2 分别验证 Stop 与长任务采样边界接续，旧会话实际仅两次请求，新会话收到接续且仅一次请求，目录/模型/推理/权限完全相同，无重复任务。真实 Profile 新开空白 TUI 已渲染 `请求 0/100 · 90 次自动续聊`；两个 Hook 均为 enabled/trusted，严格配置校验、Python 3.10 语法、diff 检查通过。
- 保存边界：仅在本机 `sync-xingchi` Profile 启用，配置备份于该 Profile 的 `request-counter/backups/20261121-130510-c5a146`；对比确认其原有配置语义完整保留。未改凭据或原生聊天数据库，未重启现有 TUI/daemon，未发真实模型测试请求、提交或推送。原生接口将新会话放入左侧任务列表并启动，键盘焦点保留在旧会话，需选择“接续 · …”进入。安装前已运行的 TUI 重开后加载状态栏。模拟验收产物在 `/private/tmp/counter-tui-e2e-d2ovvvko` 与 `/private/tmp/counter-boundary-e2e-u20xjyel`，全量结果 `/tmp/apicodex-counter-pytest-final.log`。

### 2026-11-20：Mac 同步上游加密同步与 Claude 多 Key 更新

- 修改简介：本机 `main` 从 `4254e3d` 快进到 GitHub `origin/main` 的 `f492dee`，保留 Mac 原有协作记录。新增跨设备上游同步、Claude 多密钥与默认模型选择调整；现有启动入口直接链接本仓库，并已在用户级 Python 包目录补齐 `cryptography`。
- 修改原因：用户要求更新本机 API Codex 仓库。首次检查远端尚无新提交，先验证宿舍源码；复查时新提交已发布，11 个非日志文件与已验证快照逐字节一致，最终按远端提交快进同步。
- 验证情况：全量测试为 541 passed、42 skipped、15 failed、299 subtests passed；更新前同环境为 524 passed、39 skipped、15 failed、296 subtests passed，失败项完全相同。上游同步、Claude 多密钥、Mac 启动专项为 26 passed、3 skipped、7 subtests passed。实际入口帮助、xingchi 密钥名称列表、实际 Python 加密往返、Python 3.10 语法和 diff 检查通过。macOS 测试使用解析符号链接后的 TMPDIR；全量遗留失败保留，未为通过测试改动功能。
- 保存边界：原始文件、来源快照和测试日志在 `/Users/wupanyu/Desktop/codex工作区/tailscale下的互联/apicodex同步备份-20261120-143948`；快进前工作区另留 stash `d6c8ef3b6a6a33c62f50107bcbe0c2e0c9908098`。本次未改真实 API 凭据、上游或聊天，不重启客户端，未创建新提交或推送。

### 2026-11-20：发布上游加密同步与 Claude 多 Key

- 修改简介：为三个启动入口加入编号选择、加密导出和导入预览；原生 Claude 节点支持多 Key。未显式要求覆盖时，由 Claude Code 读取保存的模型选择。
- 修改原因：让多设备复用上游配置，并让 Claude 节点在同一会话目录中切换 API Key。
- 验证情况：`python -m pytest tests/ -q` 为 559 passed、38 skipped。Codex 和 Claude 同步入口、Claude 密钥管理帮助及 Python 3.10 语法通过检查。
- 安全说明：同步包使用 AES-GCM 加密，凭据导入各平台 SecureStore。

### 2026-11-20：将 Xingchi 上游同步至工位与 Mac

- 修改简介：以本机 `apicodex` 的 `xingchi` 为源，经已校验主机身份的 SSH 在工位和 Mac 新增同名 API Profile，同步 `astra专用`、`default` 两把 Key、当前选择及 16 项模型目录。
- 修改原因：用户要求三端共用已配置的 Xingchi 上游。
- 验证情况：两个接收端均从各自的 SecureStore 读回两把 Key，并在内存中与源数据逐项比对。核对上游、默认模型 `gpt-6-astra`、推理强度 `high`、模型目录及其他登记项。三端常规 `apicodex keys list xingchi` 都显示 `astra专用` 为当前选择。
- 保存边界：Key 经加密 SSH 标准输入传输，落地为 Windows DPAPI 或 macOS 钥匙串条目。Mac 的临时用户会话任务已卸载。未发送上游模型请求。

### 2026-11-20：授权 Mac 使用公钥登录本机 Windows

- 修改简介：将用户提供的 Mac Ed25519 公钥追加到 `神风默` 的 `.ssh/authorized_keys_tailnet`。
- 修改原因：Mac 已抵达本机 SSH 服务，但该账户的授权文件为空，公钥认证被拒绝。
- 验证情况：写入前计算指纹并与用户给出的指纹比对；写入后由 `ssh-keygen` 读回确认，原文件内容和访问控制均经比对保留。等待 Mac 重试以验证实际登录。

### 2026-11-20：移除桌面 SSH 授权快捷方式

- 修改简介：将「启用本机 Tailscale SSH」桌面快捷方式移入回收站。
- 修改原因：入站已配置完成，用户不再需要桌面授权入口。
- 验证情况：桌面已无该快捷方式，`sshd` 仍在运行且设为自动启动。

### 2026-11-20：完成本机 SSH 入站并验证工位可达

- 修改简介：管理员授权后将三把 SSH 主机私钥的访问限定为 SYSTEM 与 Administrators，启动本机 `sshd` 并设为自动启动。增加桌面快捷方式「启用本机 Tailscale SSH」，由用户主动打开授权窗口。
- 修改原因：解决主机密钥权限导致的 1067 启动失败，避免授权窗口在用户暂离时关闭后必须等待重发。
- 验证情况：`sshd` 运行，仅监听本机 Tailscale 地址的 TCP 22。读回有效防火墙规则仅允许工位和 Mac 的 Tailscale 地址，系统通用规则已禁用。工位连入端口后收到的 ED25519 主机公钥与本机匹配。
- 保存边界：本机授权文件尚未登记两端的用户公钥。实际账号登录和 Mac 到本机的连通性仍待验证。

### 2026-11-20：安装本机 OpenSSH Server 并准备修复启动权限

- 修改简介：本机管理员授权通过后，经 Windows Update 安装 OpenSSH Server；写入仅绑定本机 Tailscale 地址、仅允许工位和 Mac 使用公钥登录的服务配置，并禁用 Windows 安装时建立的通用入站规则。
- 修改原因：用户要求完成本机 SSH 入站，范围仅限工位与 Mac。
- 验证情况：服务首次启动返回 1067，`sshd -t` 通过，目标 Tailscale 地址可以绑定。读回发现三把新建服务器主机私钥均由普通账户拥有且对该账户可写，已在本机脚本加入 ACL 收紧与读回验证。
- 保存边界：修复阶段的 UAC 返回操作取消，未执行权限修复。最终确认 `sshd` 已安装但仍停止、22 端口未监听、Windows 默认入站规则已禁用。部署日志位于本机 LocalAppData 的 `ApiAgentSync/ssh`。
- 授权复查：按用户要求再次弹出 UAC。窗口关闭时 Windows 仍返回操作取消；复查确认修复脚本未启动，`sshd` 仍停止，22 端口未监听，通用规则已禁用。

### 2026-11-20：请求管理员授权启用本机 SSH 入站

- 修改简介：把本机入站脚本调整为可从 Windows Update 安装官方 OpenSSH Server 可选组件，并以 Windows UAC 发起管理员授权。入站配置仍限定为工位和 Mac 的 Tailscale 地址。
- 修改原因：用户要求在 Windows 系统窗口输入管理员凭据，完成本机入站配置。
- 验证情况：脚本预检通过，系统授权窗口出现后返回操作取消。复查确认管理员脚本未启动，本机仍没有 `sshd` 服务、配置和 22 端口监听。

### 2026-11-20：准备本机三端 SSH 的客户端和入站配置

- 修改简介：新增本机 `macbook-air` 客户端别名和独立 Ed25519 密钥，首次连接要求核验 Mac 主机指纹；准备仅接受工位与 Mac 的 Tailscale 入站脚本和本机公钥授权文件。
- 修改原因：用户要求先把本机设置妥当，再完成本机、工位和 Mac 三端互联。
- 验证情况：原有五个客户端别名解析一致，工位公钥登录复验通过；Mac 别名与密钥对校验通过，两个本机凭据相关文件的 ACL 仅许可本机用户与 SYSTEM。入站脚本语法、目标地址及管理员权限守卫已验证；当前标准账户没有启动服务或应用防火墙规则的权限。
- 保存边界：原客户端配置备份为 `~/.ssh/config.before-macbook-air-20261120-101657`；入站脚本暂存在本机 LocalAppData 的 `ApiAgentSync/ssh`。工位和 Mac 的入站公钥、Mac 端登录资料及本机管理员执行仍待补齐。

### 2026-11-20：配置本机通过 SSH 连接工位

- 修改简介：在本机 SSH 客户端添加 `beyonder` 别名，沿用工位专用公钥认证和既有主机指纹，经 Tailscale 登录工位的 `sfm` 用户。
- 修改原因：用户希望本机与工位建立 SSH 连接，供后续设备间操作使用。
- 验证情况：`ssh beyonder whoami` 返回 `beyonder\sfm`，原有四个别名的解析设置与备份一致。工位默认 SFTP 子系统在认证后关闭，显式调用工位安装的 SFTP 程序后可读取远端工作目录。工位连回本机的 22 端口超时，本机当前没有运行 SSH 服务。
- 保存边界：本机原 SSH 配置备份为 `~/.ssh/config.before-beyonder-20261120-101401`。未改工位或 Mac 的服务，也未传输上游配置或 Key。

### 2026-11-20：标记本机 Xingchi 的两把 Key

- 修改简介：将本机 `apicodex` 的 `xingchi` 第一把 Key 命名为 `astra专用`，第二把命名为 `default`。
- 修改原因：用户希望在启动菜单中按用途区分两把 Key。
- 验证情况：安装版 `apicodex keys list xingchi` 显示新名称，第一把仍为当前选择。读回确认凭据引用及其余登记字段一致。

### 2026-11-20：在同步命令中按编号选择上游和接收设备

- 修改简介：直接运行 `apicodex sync`、`apiclaude sync` 或 `apiagent sync` 即可选择上游与 Taildrop 设备，支持多选和仅保存加密包。Codex 和 Claude 的同名上游可分别选择。
- 修改原因：用户希望从编号菜单同步选中的上游，免输入上游名称和文件参数。
- 验证情况：改前专项 5 passed，新增四项回归复现功能缺失，改后专项 9 passed、全量 559 passed / 38 skipped，Python 3.10 语法与 diff 检查通过。本机 npm 入口已备份并更新，三个入口均到达实际设备列表且取消时不读取 Key；模拟 Key 多选和离线保存通过。
- 保存边界：工位已收到新版代码包。Mac 的 Taildrop 返回 502，复查时仍无响应，本机保留新版包。真实上游配置和 Key 仍在本机。
- 复查：Mac 的 Tailscale 隧道和 Peer API 恢复响应后，同一新版代码包经 Taildrop 重发成功。此前断连的设备端原因未确认。

### 2026-11-20：跨设备同步 ApiCodex 和 ApiClaude 上游

- 修改简介：三个入口共用 `sync export/import`。支持按名称打包、多 Key、Taildrop 多目标发送、导入预览；默认保留同名条目，可显式更新同地址的 Key。接收端用自身 SecureStore 保存凭据。
- 修改原因：用户希望本机、工位和 Mac 复用上游配置，避免逐台录入 Key。
- 验证情况：改前专项 112 passed、9 skipped，改后全量 555 passed、38 skipped，Python 3.10 语法和 diff 检查通过。本机 npm 入口已备份升级，真实 DPAPI 隔离环境通过加密包往返、重复导入和两个启动器入口检查。工位和 Mac 均通过 Tailscale 直连，Taildrop 已接收工具包和模拟 Key 包。
- 保存边界：本机可导出的 18 个上游共 20 把 Key。未向设备发送真实 Key，未调用上游。工位缺少可用的 SSH 登录凭据，Mac 的 SSH 端口未开放，两端安装、真实导入和启动验证待接收端有可用执行入口后完成。

### 2026-11-17：完成剩余 API 迁移并将 C 原件移入回收站

- 修改简介：完成 muyuan、prism、zzzcoding 三个桥接 API 的本地迁移，保留桥接上游与 prism 视觉配置。按用户明确选择，为 root API 增加 `keepRootHome`，AnyRouter 的 11 个数据子目录及 Desktop/VS Code 迁至 E，数据库、配置、凭据和管理根留 C；当前 11 个 API 均按各自方案使用 E。只部署 codex_api_storage.py，备份在 `C:/tools/backups/root-api-data-only-20261117-1625/`。
- 验证情况：新增三个桥接实例共 15,040 文件及 AnyRouter 10,786 文件复制哈希、目录、访问规则和所有者通过；三桥接 71 条旧聊天、5 条恢复，AnyRouter 44 条旧聊天、2 条恢复、257 张内嵌图片、原 keyring 登录通过，既有图片缺失未增加。AnyRouter 21 处旧继承权限保留为同等显式规则；新测试聊天写入 E、数据库留 C，但真实请求约 138 秒后 turn.failed，未收到回复、原因未确认，不声称在线验收通过。全量 571 passed / 38 skipped / 319 subtests，安装专项 15 passed / 14 subtests、Python 3.10 语法和 diff 检查通过；实际 UI 和桥接模型请求未单独验收。
- 清理与恢复：按用户要求将 11 份 C 盘旧副本送入系统回收站，59,394 文件、约 12.632 GiB，回收后逐文件 SHA-256、目录、链接与 E 活跃路径复核通过；未永久删除或清空回收站，空间待用户自行删除条目后释放。位置、最终汇总和恢复说明在 `E:/ApiAgentData/migrations/20261117-final-api/`；AnyRouter 单独位置记录在相邻实例目录。旧回退脚本需先从回收站还原备份，Apply 未演练；AnyRouter 需分目录回退并保留最新 C 数据库。tiantian 旧 Chrome 版本仍在备份，其绝对链接需完整回退后才能对应旧目录。
- 并发与保存边界：没有操作界面、停止或重启用户进程；官方 PID 63764、CC PID 63584/67360 仍运行，旧 PID 50484 后来不再可见，未由本任务停止。Claude 配置、公用 MCP 同步器、AnyRouter root config 及安装市场补丁哈希不变；登记只有 AnyRouter 测试和 wup 正常调用的使用时间更新。wup 源目录仍在 C、E 准备副本过期，account-storage.json 仍未创建；不影响运行调用，不继续迁该账号。源码及原有多密钥改动未提交/推送，接续记录已整篇更新。

### 2026-11-17：接受试迁界面验收并完成五个 API 的后续迁移

- 修改简介：用户反馈 tiantiansub2api 除项目下拉列表文字拥挤外使用正常，截图显示旧聊天可见且新消息回复成功；记录基本界面验收通过，排版问题原因未确认。继续将 zzzcoding666、muyuanpub、wuming、aihub、tiantiansub2apitest 的本地数据迁至 E，当前共 7 个 API 使用 E 盘。旧节点上游故障按用户意见不排查、不更新密钥，只验本地迁移。
- 验证情况：本批 24,092 个文件、约 5.107 GiB 的复制哈希与回退原件复核通过；SQLite、71 条旧聊天读取、9 条抽查恢复、归档状态、757 张内嵌图片、插件路径及新 home 的 keyring 登录识别通过。zzzcoding666 原安装入口真实请求成功，新聊天写入 E；其他四个节点迁移前已分别有 404、TLS 断连、证书错误、401，未声称在线可用。141 个桌面组件路径保留原权限为显式规则，权限顺序与所有者核对通过；其他继承状态保留。回退脚本默认预览通过，未演练 Apply，五个实例未逐一打开实际界面。本批没有启动器源码变动，沿用此前 569 passed / 38 skipped / 319 subtests，diff 检查通过。
- 并发保护：muyuanpub 切换前检测到 Claude 配置更新，先停止切换，复查仍只有原三个 Codex 桥接引用后保留更新并继续；未覆盖配置或停止进程。原官方窗口和 tiantian 窗口保持运行，Claude 正在使用的进程仍在；期间一份 Claude 进程由其他操作换新，不把原 PID 全部不变作为本批结论。profiles.json 仅 zzzcoding666 使用时间更新，账号映射仍未创建，本机市场路径补丁未变。
- 保存边界：本批汇总 `E:/ApiAgentData/migrations/20261117-batch-api/batch-verification.json`，每实例证据在相邻 `20261117-<ID>/`，C 原件在 `C:/Users/SFM/.codex-api/migration-backups/20261117-<ID>/`，全部保留、未释放备份占用的 C 空间。AnyRouter 的根 home 与公共登记混用，三个 Claude 桥接 API 及 CC 正在调用的 wup 保留原处，后续需分别处理。未操作界面、重启用户进程、删除、提交或推送。

### 2026-11-17：改选 tiantiansub2api 完成 E 盘后台试迁验证

- 修改简介：用户确认 CC 正在调用 wupanyu24，暂缓该账号迁移，改将已退出且无 ApiClaude 桥接依赖的 tiantiansub2api 的 home、Desktop、VS Code 数据切至 E:/ApiAgentData；原 C 路径保留兼容联接，原件移入独立回退目录。此次沿用已验证的外部路径代码，没有扩大迁移或修改账号映射。
- 修改原因：按用户最新选择验证常用 API 实例，同时保持运行中的 CC、wupanyu24 和默认官方窗口可继续使用。
- 验证情况：6,704 个文件复制前后 SHA-256 一致，SQLite 完整性、登录及路径检查通过；官方内核读取 87 条旧聊天、抽查恢复 3 条，87 条归档状态不变，原安装入口真实请求成功且新聊天写入 E。保留 845 张内嵌图片；34 次本地图片引用对应的 30 个 Temp 文件迁移前已缺失，无新增缺失。工作副本的 259 个文件、16 项未提交状态、HEAD、Git 管理文件和登记均未变，C 旧入口与 E 实体路径均可读取。访问规则和所有者核对通过，38 个保留旧继承权限的组件路径改为同等显式规则，后续不继承父目录 ACL 变化；差异详见本地证据。源码此前全量 569 passed、38 skipped、319 subtests passed，本批无源码变动；diff 检查通过。Desktop/VS Code 实际界面与插件交互尚待用户验收。
- 保存边界：C 原件在 `C:/Users/SFM/.codex-api/migration-backups/20261117-tiantiansub2api/{home,desktop,vscode}`，6,704 个回退文件复核未变；证据及回退预检脚本在 `E:/ApiAgentData/migrations/20261117-tiantiansub2api/`。登记仅目标使用时间更新；Claude 配置及本机市场补丁哈希不变，两份 Claude 与原官方窗口进程仍运行。wup 原目录仍在 C，E 准备副本不可直接激活。未操作窗口、停止进程、删除、提交或推送，C 盘备份空间尚未释放。

### 2026-11-17：准备迁移 wupanyu24 登录账号，等待后台调用暂停

- 修改简介：按用户最新指定，为具名 ChatGPT 账号增加独立 `account-storage.json` 外部目录选择；账号启动、分享、占用检查与归档统一使用新路径，默认官方账号和未选择的账号保持原路由。已部署两个相关模块并制作 wupanyu24 的 E 盘准备副本，尚未创建账号映射、迁移登录凭据或切换 C 盘目录。
- 修改原因：用户改选最近在用的 wupanyu24 登录账号作为验收对象。准备期间多次捕获该账号的 CLI 调用及源目录写入，调用链继承 ApiClaude AnyRouter 的环境；为遵守不影响运行中 ApiClaude 的要求，暂缓最终复制和切换，等待用户暂停调用方。
- 验证情况：完整 pytest 569 passed、38 skipped、319 subtests passed；预加载安装版模块专项 68 passed、22 subtests passed；Python 3.10 语法与 diff 检查通过。首轮复制 7,940 个文件 SHA-256 与 SQLite 完整性通过，随后源端日志、模型缓存发生更新且 SQLite 临时文件释放；更新副本时再次遇到活动 CLI 的文件锁，因此首轮数据验证不代表当前副本可切换。访问权限仍在核对，SYSTEM/沙盒所有者不强制改写；新目录登录与真实请求尚未验证。
- 保存边界：源码及安装更新保留原有 Claude 多密钥和本机市场路径补丁；安装备份 `C:/tools/backups/account-storage-20261117-003813/`，准备证据 `E:/ApiAgentData/migrations/20261117-account-wupanyu24/`。原账号仍为 C 盘实体目录，未停止进程、操作窗口、删除文件、提交或推送；此前 API 单实例试迁及其回退副本保持现状。

### 2026-11-16：API 数据根目录支持与单实例 E 盘试迁

- 修改简介：新增 `codex_api_storage.py`，用独立的 `api-storage.json` 按 API ID 选择外部数据根目录，统一 CLI、Desktop、VS Code、分享和桥接的路径；保留原登记、账号锁、凭据和订阅账号路由。已部署并将无运行进程、无 Claude 依赖的 `myxiaoji_sfm_gpt` 试迁到 `E:/ApiAgentData`，旧路径保留兼容联接，C 盘原件独立保留；其余实例未切换。
- 修改原因：用户要求分批迁移 API 数据以释放 C 盘，先验证一个实例，保留回退副本且不影响运行中的 ApiClaude 和官方账号。初选测试实例原密钥返回 401，切换前改选可正常请求的实例。
- 验证情况：完整 pytest 564 passed、38 skipped、314 subtests passed；预加载安装版模块的专项 36 passed、9 subtests passed；Python 3.10 语法与 diff 检查通过。复制前后 2,772 个文件 SHA-256 一致，权限、目录联接和 SQLite 完整性通过；官方内核读取/恢复 4 条旧聊天、保留 19 张内嵌图片，原安装入口真实请求成功，新聊天写入 E 盘。原件再次校验未变；两份 ApiClaude 和原官方窗口进程仍运行，Claude 配置及安装版本机市场补丁哈希不变。Desktop 实际界面和插件交互等待用户验收，尚未扩大迁移或释放 C 盘备份空间。
- 保存边界：证据及回退预检脚本在 `E:/ApiAgentData/migrations/20261116-pilot-myxiaoji/`，C 盘原件在 `~/.codex-api/migration-backups/20261116-pilot-myxiaoji/`，安装备份在 `C:/tools/backups/api-storage-20261116-2310/`。无窗口操作、进程重启、删除、提交或推送；保留原有 Claude 多密钥未提交改动。另观察到具名订阅账号的使用时间在期间更新，其余登记配置未变，未覆盖该正常使用状态。

### 2026-11-15：Claude 多密钥切换并导入已保存的 Codex 密钥

- 修改简介：新增 `claude_api_keys.py` 与 `apiclaude keys add/list/use/import-codex`，导入支持只读预检；原生 Claude 节点的 CLI、VS Code、停止后的 Desktop 启动增加密钥选择，单密钥及非交互启动兼容原行为。复用节点历史及窗口路径，更新节点只更新所选密钥，注销清理该节点已登记凭据；Codex 导入为独立加密凭据，避免一侧更新或注销影响另一侧。补充 README 和 17 项回归。
- 修改原因：用户要求给 apiclaude 补齐相同能力，并直接使用刚添加到 Codex AnyRouter 的两把密钥，无需重复输入。
- 验证情况：完整 pytest 为 556 passed、38 skipped、305 subtests passed；预加载安装版实际模块后的专项为 94 passed、15 subtests passed；Python 3.10 语法及 diff 检查通过。验证导入、来回切换、取消/失败保护、并发配置合并及 CLI/VS Code/Desktop 启动前传值与路径；进程启动使用桩，未发送上游模型请求或重开实际 UI。
- 本机配置与保存边界：已部署源码并给原生 AnyRouter 节点导入两把已存密钥，保留原 `account-1` 为当前选择，原有加密文件及 Codex 配置字节不变，Claude 除新增命名密钥登记外的节点设置和路径不变；两边分别记住选择。安装备份 `C:/tools/backups/claude-api-keys-20261115-175854/`，配置原文备份在本机 Claude backups 的 `claude-api-keys-20261115-175915/config.json`。保留安装版市场路径补丁；未操作运行窗口，本批未提交或推送。

### 2026-11-15：将本机 Codex AnyRouter 第二把密钥复制到 Claude

- 修改简介：按用户要求将本机 `apicodex` 的 AnyRouter `account-2` 复制到原生 `apiclaude` 的同名节点，登记为 `account-2`。
- 修改原因：两个节点都使用 `anyrouter.top`，用户希望复用已保存的第二把密钥。
- 验证情况：从 SecureStore 读回并在内存中核对两把 `account-2` 完全一致。实际 `apiclaude keys list anyrouter` 显示两项，`account-1` 仍为当前选择；核对了两个节点的其余登记信息。未向上游发出请求。

### 2026-11-15：为原生 Claude 节点增加多 API Key 选择

- 修改简介：新增 `apiclaude keys add/list/use`。既有密钥保留为 `account-1`，第二把密钥从隐藏提示录入；CLI、Windows Desktop 和 VS Code 的交互启动可选择密钥，非交互启动沿用上次选择。使用同一个节点及其会话目录。更新只替换当前选中的密钥，注销归档后清理已登记的密钥。
- 修改原因：用户要求原生 `apiclaude` 的 AnyRouter 节点也能在两把密钥之间切换，同时保留现有会话。
- 验证情况：相关基线 123 passed，原实现未通过 6 项新增回归。修复后多密钥专项 25 passed，全量 550 passed、38 skipped。Python 3.10 语法及 `git diff --check` 通过。从用户主目录确认实际 `apiclaude.bat` 入口可用，`keys list anyrouter` 显示 `account-1 (current)`。
- 保存边界：Key 值由 SecureStore 保存，Desktop 子进程只接收凭据引用。启动与切换使用合成密钥验证，真实第二把密钥尚未录入，未验证 AnyRouter 上游请求及切换后的实际窗口。改动保存在本地工作区。

### 2026-11-15：同步远端 main 的 Codex 多密钥与账号配置修复

- 修改简介：将 `main` 从 `a2dabee` 快进至 `4254e3d`，恢复 6 个本地未提交文件并合并双方协作记录。同步前快照保留于 stash `7d822edf5af46f8e5998d7333d57c2142556a001`。
- 修改原因：按用户要求拉取远端最新提交，保留本机已有的 Claude Code 模型选择改动和协作记录。
- 验证情况：`main` 与 `origin/main` 一致，原有改动逐文件与快照核对一致，完整 pytest 为 539 passed、38 skipped，`git diff --check` 通过。

### 2026-11-15：同一 API 配置保存多把密钥并在启动时选择

- 修改简介：新增 `codex_api_keys.py` 与 `apicodex keys add/list/use`；现有密钥保留为 `account-1`，新密钥经隐藏提示录入并在 SecureStore 写入、读回验证后登记名称及引用。多密钥配置的交互启动增加选择菜单，回车沿用上次选择；非交互启动使用已选密钥。沿用同一聊天目录和 Desktop 数据目录；更新密钥只替换当前所选项，注销配置清理全部已登记凭据，模型目录缓存随所选密钥失效。更新 README 和回归测试。
- 修改原因：用户有两个 AnyRouter 账号，要求共用现有聊天记录并免重复输入密钥；已确认采用“选中 anyrouter 后再选账号”的方式，切换在退出并重开该实例后生效。
- 验证情况：完整 pytest 为 539 passed、38 skipped、305 subtests passed；安装版实际模块专项为 45 passed、1 skipped、16 subtests passed；Python 3.10 语法与 diff 检查通过。合成密钥验证真实加密保存、来回切换、取消及失败保护，菜单→AnyRouter→密钥选择到达启动调用，两把密钥传入值不同但聊天与窗口目录相同，进程启动使用桩。安装入口 `keys list anyrouter` 及帮助输出正常；真实第二把密钥需用户在本机录入，未验证其上游请求或切换后的实际 UI。
- 保存边界：已部署 `apiagent.py` 与新模块到 `C:/tools`，原入口备份于 `C:/tools/backups/named-api-keys-20261115-160257/`；保留资源模块既有市场路径补丁。未修改真实密钥或配置登记、未启动/重启窗口或发送模型请求；按用户要求发布本批源码、测试、README 和本条记录，不包含本机密钥、账号配置或备份。

### 2026-11-15：修复具名账号配置重复项目表导致 Desktop 同步失败

- 修改简介：备份并移除目标账号配置中一段内容相同的重复项目表；当前项目信任检查按解码后的 TOML 表名比较，兼容单引号、双引号及空白写法，保留已有信任设置；共享资源同步现在明确指出配置错误来源，补充回归测试。已部署三个相关模块到 `C:/tools`，保留安装版原有的账号本地市场路径补丁。
- 修改原因：启动器此前只比较表头原文，未识别官方客户端写入的单引号项目路径，可能追加语义相同的双引号表头；下一次同步因无效 TOML 失败，具体原因又被通用错误覆盖。
- 验证情况：新回归先在旧判断中复现失败；合入远端 `a2dabee` 的 Claude 启动兼容修复后，完整 pytest 为 524 passed、38 skipped、305 subtests passed。此前预加载安装版三个实际模块后的专项为 47 passed、23 subtests passed；Python 3.10 语法及 diff 检查通过。目标账号真实同步退出码 0，再次预检无配置差异；菜单 0→3 使用真实同步到达 Desktop 启动调用，进程启动及窗口操作用桩替代，未验收重开后的 UI。
- 保存边界：配置原文与安装模块均已备份并读回校验；安装备份位于 `C:/tools/backups/account-resource-sync-20261115-150843/`。未读写认证内容、发送模型请求或重启现有窗口；按用户要求发布本次源码、回归测试和本条记录，本机账号配置与备份不纳入 Git。

### 2026-11-14：由 Claude Code 默认选择 API 节点模型

- 修改简介：原生 API 节点只有显式设置 `cli_force_default_model: true` 才启用启动器的默认模型覆盖。更新了 README 和现有 CLI 回归用例，并同步本机 npm 启动副本。
- 修改原因：`coarena.ai` 的本机登记后来缺少该开关，旧缺省值让新进程再次收到 `--model opus[1m]` 和 `ANTHROPIC_MODEL`。取消缺省覆盖后，Claude Code 可读取自己保存的模型。
- 验证情况：旧实现下三项 CLI 回归复现覆盖，修复后完整 pytest 为 520 passed / 38 skipped。仓库和 npm 实际入口均启动 Claude Code 2.1.325，检查子进程参数和环境确认覆盖及继承的 Opus 变量均已清除，节点保存的模型仍为 `fable`。验证使用 `--version`，未发送模型请求。

### 2026-11-14：兼容 Claude Code 的 npm 与原生启动入口

- 修改简介：启动时优先沿用 PATH；命令缺失或已知 npm shim 失效时，查找官方原生位置与 npm 安装目录，兼容原生程序、旧版 cli.js、自定义 npm prefix，更新命令复用同一逻辑。新增 12 项回归测试并更新 README。
- 修改原因：现有安装可用时，启动器仍可能因 npm 命令文件缺失或 PATH 未包含原生目录而报告 command not found。保留自定义 wrapper 优先级及 Windows 参数安全检查；原生路径依据 [Claude Code 官方安装文档](https://code.claude.com/docs/en/troubleshoot-install#verify-your-path)。
- 验证情况：新测试在旧实现上 8 failed / 4 passed；修复后专项 52 passed，完整 `python -m pytest tests/ -q` 为 520 passed / 38 skipped，安装副本专项 52 passed。仓库和 npm 两个启动入口在普通及视频 venv 环境的版本检查通过，真实二进制的缺失 shim 回退和原生路径回退通过；Python 3.10 语法与 `git diff --check` 通过。非 Windows 实机未验证。
- 发布范围：仅包含启动兼容代码、测试、使用说明和本条记录；本机原有协作记录及备份保留在本地。启动查找不安装软件、不修改全局 PATH，也不切换 API 节点或模型。

### 2026-11-14：取消本机 coarena.ai 的 Opus 1M 启动覆盖

- 修改简介：在本机节点登记中将 `coarena.ai` 的 `cli_force_default_model` 设为 `false`，由 Claude Code 读取已保存的模型选择。
- 修改原因：启动器注入的 `--model opus[1m]` 和 `ANTHROPIC_MODEL` 优先于模型设置，覆盖了该节点保存的 `fable`。已核对 [Claude Code 设置优先级](https://code.claude.com/docs/en/settings)。
- 验证情况：配置写回后逐项核对，只有该节点的开关发生变化。通过普通 CLI 启动入口捕获参数和环境，确认模型覆盖已移除，节点设置原样保留。验证未发出模型请求。

### 2026-11-14：合并远端修复并发布本地积累改动

- 修改简介：按用户要求将 `main` 快进至远端 `8a409c7`，恢复本地改动并合并双方 `AGENTS.md` 记录；本批发布 Claude 规则与 skills 共享、模型发现 TLS 断连重试、Windows CLI 更新入口及跨账户委派目录/额度/简短任务改进，包含对应测试、Skill 和历史验收资料。
- 修改原因：本机已积累多批未发布改动，同时缺少远端 Windows Desktop 输入管道 BOM 修复，需要合并验证后供其他机器通过 Git 获取。
- 验证情况：合并时除 `AGENTS.md` 外的 20 个改动文件均与同步前快照一致，双方协作记录完整保留；完整 `python -m pytest tests/ -q` 为 508 passed、38 skipped、302 subtests passed。发布版验收 JSON 的真实账号标识改为 `account-b`，其他历史验收内容保留。
- 保存边界：同步前全部已跟踪和未跟踪改动保存在 stash `64b620d45b0f677284f72eadad542af98a4fdd1c`，未删除该快照；本轮不更新 `C:/tools`、不改认证或节点配置、不重启用户进程。既有真实新密钥添加及 Claude 启动刷新等未验证项继续留在项目接续记录中。

### 2026-11-13：账户 CLAUDE.md 与 skills 下发到隔离 Claude 节点

- 修改简介：新增 `claude_shared_files.py`，`apiclaude shared` 增加 `--instructions`、`--skills`、`--mcp`、`--all`；启用后每次启动经统一入口 `refresh_claude_shared` 刷新。`~/.claude/CLAUDE.md` 按字节复制到各隔离节点，账户 skill 以目录联接（Windows Junction，其他系统符号链接）挂进节点 `skills/`。状态独立存于 `~/.apiclaude/shared-files.json`，被替换的副本备份到 `shared-files-backups`。不带组件旗标的 `enable`/`disable` 仍只管 MCP。
- 修改原因：隔离节点不读 `~/.claude`，启动器此前只同步 MCP，全局规则和 skills 要逐节点手工复制，新建节点没有规则，旧副本也会与账户版本漂移。
- 验证情况：新增 `tests/test_claude_shared_files.py`；完整 `python -m pytest tests/ -q` 为 507 passed、38 skipped、298 subtests passed；Python 3.10 语法解析与 `git diff --check` 通过。已同步到 `C:/tools`（部署前备份 `C:/tools/backups/claude-shared-files-20261113-195023/apiagent.py`）并在本机启用：5 个隔离节点的 `CLAUDE.md` 与账户文件哈希一致，各有 7 个可读的技能联接；改动账户文件后 `apiclaude shared sync` 更新了 5 份副本并留有备份，重复同步无变化。经真实启动路径触发的刷新和非 Windows 的符号链接分支未实测。未提交或推送。
- 安全说明：只在显式 `--account` 启用后读取 `~/.claude/CLAUDE.md` 与 `~/.claude/skills`，不写入账号目录，不涉及凭据。节点里非本工具建立的文件、目录和链接一律保留并报冲突；删除只针对本工具建立且未被改动的副本与链接，从不删除链接指向的真实目录。文件与技能刷新失败时只告警、不阻止启动。

### 2026-11-08：修复本机胡桃工具箱更新后快捷方式失效

- 修改简介：将桌面原快捷方式改为 Windows AppsFolder 中的胡桃重制版应用入口，保留文件名；原文件及修复记录备份在本机 LocalAppData/ShortcutBackups/Hutao/20261108-173150。
- 修改原因：原快捷方式直接指向 WindowsApps 下含 2.0.1.0 版本号的 EXE，更新更换目录后会失效；应用标识不依赖版本目录。
- 验证情况：原文件备份及新文件写回均核对 SHA-256，Windows Shell 解析名称和 AppUserModel.ID 与已安装胡桃工具箱一致，新快捷方式无固定版本路径；尚未经历下一次真实更新。
- 安全说明：未下载文件、改动应用包或配置、启动或关闭现有工具箱；本仓库仅按协作约定追加此记录，未修改源码或提交推送。


### 2026-11-08：修复 UTF-8 Windows 下 Desktop 审计入口添加 BOM

- 修改简介：Windows 审计 EXE 仅在隐藏启动、重定向标准输入时显式使用无 BOM 的 UTF-8 编码；新增实际编译入口的字节管道回归，覆盖审计与备用原生启动、中文和跨缓冲区消息。
- 修改原因：本机账号登录菜单 2 卡在 ChatGPT 标志；.NET Framework 创建子进程标准输入时提前写入 UTF-8 BOM，导致官方 app-server 无法解析首条 initialize 消息。测试在旧实现明确复现额外的 `EF BB BF`。
- 验证情况：专项基线 29 passed，修复后 30 passed；完整 `python -m pytest tests/ -q` 为 452 passed / 38 skipped。通过正常启动菜单 0→2 打开原具名账号，真实日志确认新入口完成 initialize 且进入 connected，用户明确确认主界面已加载；Python 3.10 语法及 `git diff --check` 通过。
- 文档与安全说明：依据 Microsoft 官方 [Console.InputEncoding](https://learn.microsoft.com/en-us/dotnet/api/system.console.inputencoding?view=netframework-4.8.1) 与 [UTF8Encoding(Boolean)](https://learn.microsoft.com/en-us/dotnet/api/system.text.utf8encoding.-ctor?view=netframework-4.8.1) 确认编码可显式设置且 false 不提供 BOM；仅修启动器，不更改 Windows 编码、认证或官方应用。未发送模型任务或下载依赖，其他既有 Desktop 实例及正常打开的目标窗口保留；按用户要求将本次源码、回归测试和本条记录提交并推送远端，不包含本机诊断文件或账号数据。

### 2026-11-04：模型发现遇到 TLS 意外断连时有限重试

- 修改简介：交互添加 API Profile 的模型发现对 `SSLEOFError`（含 `URLError.reason` 包装）最多重试一次，提示网络断连；证书校验错误、认证错误仍立即失败，重试失败不保存密钥。同步更新 README、回归测试及 `C:/tools/apiagent.py` 安装入口。
- 修改原因：用户在 403 修复后遇到 TLS `UNEXPECTED_EOF_WHILE_READING`；本机经系统代理可进入密钥校验，直连超时，连接存在偶发中断，适合对只读模型列表请求做一次有界复试。
- 验证情况：回归测试先复现失败，修复后 `tests/test_apiagent_auth.py` 为 64 passed、18 subtests passed；Python 3.10 语法解析及 `git diff --check` 通过。安装版模拟断连后成功，站点无效测试密钥返回 HTTP 401。真实新密钥仍待用户重试验证；安装副本备份 `C:/tools/backups/model-discovery-tls-eof-20261104-212853/apiagent.py`，未提交或推送。

### 2026-11-04：同步模型发现修复到本机 apicodex 安装入口

- 修改简介：确认全局 `apicodex.bat` 调用 `C:/tools/apiagent.py`，其旧版缺少远端 `64d9e8a` 的模型发现修复；备份原文件后，仅将已合并修复的 `apiagent.py` 同步到该入口，保留安装副本原有的更新脚本改动。
- 修改原因：仓库虽已拉取，用户实际运行的安装副本未更新，添加 `zzzcoding666` 仍因旧请求标识返回 HTTP 403。
- 验证情况：安装文件与工作区 SHA-256 一致；专项 6 passed、10 subtests passed；安装模块的无密钥模拟检查确认请求标识、60 秒超时及一次重试。站点无效测试密钥实测旧标识 HTTP 403、新标识 HTTP 401；用户的新密钥未保存，实际添加仍需本人重新输入。原文件备份于 `C:/tools/backups/model-discovery-20261104-2109/apiagent.py`。

### 2026-11-04：拉取远端最新提交

- 修改简介：`main` 快进到 `origin/main` 的 `64d9e8a`；原有未提交改动先临时保存，拉取后无冲突恢复，未提交或推送本地改动。
- 修改原因：用户要求拉取最新远端，同时保留当前工作区内容。
- 验证情况：`main` 与 `origin/main` SHA 一致；`git diff --check` 通过；`tests/test_apiagent_auth.py` 和 `tests/test_codex_upgrade.py` 共 66 passed、12 subtests passed。

### 2026-11-04：发布模型发现 403 与超时修复

- 修改简介：按用户要求整理并发布 Codex 模型发现的请求标识、60 秒交互等待及一次超时重试修复，包含对应测试、README 和本日协作记录，供另一台电脑更新启动器。
- 修改原因：另一台电脑添加 `zzzcoding666` 时仍报模型发现 HTTP 403，今天的请求标识修复此前仅在本机，需发布后才能通过 Git 获取。
- 验证情况：先快进合并远端 4 个提交至 `b9c5474`，保留双方协作记录；合并后完整 `python -m pytest tests/ -q` 为 451 passed / 38 skipped，Python 3.10 语法及 `git diff --check` 通过。另一台拉取后的真实添加结果仍待用户验证。
- 安全说明：发布限启动器源码、测试与文档，不含密钥、Profile 数据或 Clash 配置；未操作窗口或重启用户进程。合并前本地改动留存于 stash `c9958faff0702c2f8bc06c86b44d5778d77725cd`。

### 2026-11-04：确认 Profile 14 中文与完整推理档位恢复

- 修改简介：完成 `zzzcoding666` 的 Desktop 语言与 Max/Ultra 缺失排查；用户手动开启系统代理并重启后，明确确认中文和 Max/Ultra 均恢复，本轮仅补充排查记录。
- 修改原因：本地模型目录原已包含六档推理强度；只读核对发现界面语言及完整档位入口依赖在线功能配置，旧正常实例有相关缓存，目标实例未发现对应缓存。通过现有代理请求官方初始化服务返回 HTTP 200，相关功能配置均启用，证据指向此前在线配置初始化未完成，未捕获原窗口的具体网络失败原因。
- 验证情况：重启进程已由后台确认，最终界面结果由用户确认；此前再次核对 Clash 为规则模式且目标上游直连规则仍在首位。未实测 Max/Ultra 模型请求，不以界面恢复代表上游已执行这些档位。
- 安全说明：用户提出不使用 Computer Use 后，后续只做后台检查并由用户自行重启和验收；未修改官方应用、功能开关缓存、认证或启动器源码，未提交或推送。

### 2026-11-04：为 Profile 14 上游持久设置 Clash 全局直连

- 修改简介：按用户要求仅在本机 Clash 全局 `profiles/Script.js` 增加 `DOMAIN,api666.zzzcoding.org,DIRECT`，普通与排除订阅分支均在最终返回前置该规则；原脚本留有时间戳备份，同步当前生成配置并通过官方控制 API 热加载。
- 修改原因：`zzzcoding666` 上游要求国内出口，用户准备手动开启代理，需要此域名在 Clash 规则模式下保持直连。
- 验证情况：Node 验证正常/排除分支与重复规则共 4 项通过，除前置该规则外输出配置一致；运行规则从 259 条变为 260 条，其余规则顺序保持。经本机 Clash 端口 CONNECT 并完成证书校验的 TLS 握手后，连接 API 确认命中目标域名且出口链为 `[DIRECT]`。首次仅 CONNECT 即查询早于连接登记，补充 TLS 握手后复验通过。
- 安全说明：未开启系统代理或 TUN，未切换模式/节点，未修改 API 密钥、Desktop 或启动器源码；全局代理模式不执行此分流规则。语言和推理档位排查按用户要求暂缓。依据 Mihomo 官方 rules / API 文档，未提交或推送。

### 2026-11-04：延长密钥更新时模型发现的等待并处理瞬时超时

- 修改简介：交互添加/更新 Profile 的模型发现使用 60 秒网络超时，仅对连接或读取超时自动重试一次，沿用内存中的本次密钥；显示获取和重试提示，失败明确说明未保存。正常启动的模型刷新仍使用原有 5 秒超时且不重试，补充 README 与回归测试。
- 修改原因：修复请求标识后，本机再次复现读取超时；代理和直连探测均出现超时，更长等待下旧密钥请求在 21.18 秒返回 HTTP 401，超过原设置流程 20 秒等待。新密钥尚未保存，不能将网络超时当作密钥失效或更新成功。
- 验证情况：专项基线 76 passed / 1 skipped，新增超时恢复及有界重试等测试在旧实现失败；修复后专项 80 passed / 1 skipped，完整 `python -m pytest tests/ -q` 为 417 passed / 38 skipped。覆盖连接/读取及 URLError 包装的超时、失败保留原数据、重试成功只询问并保存一次密钥、401/403/503 等错误不重试。Python 3.10 语法与 `git diff --check` 通过。
- 文档核对：Python 3.10 官方 [urllib.error](https://docs.python.org/3.10/library/urllib.error.html) 与 [socket.timeout](https://docs.python.org/3.10/library/socket.html#socket.timeout)，确认 URLError.reason 可包含原异常且 socket.timeout 为 TimeoutError 别名。
- 安全说明：真实请求只从 SecureStore 读取原密钥并访问该节点模型列表，未改写真实密钥、Profile 或账号状态；不自动绕过代理，用户新密钥有效性尚未验证。未下载依赖、提交或推送。

### 2026-11-04：修复 zzzcoding 更新密钥时模型发现被拦截

- 修改简介：Codex 模型发现请求显式使用 `User-Agent: apicodex/1.0`；新增防火墙拦截复现与发现失败保留原凭据、配置的回归测试，适用于添加、更新和模型列表刷新。
- 修改原因：本机实测 zzzcoding 对 Python 默认请求标识返回 Cloudflare HTTP 403 / 1010，使用启动器自身标识后进入正常认证检查；当前已保存的旧密钥返回 401，用户本次输入的新密钥未保存，需重新输入。
- 验证情况：相关基线 74 passed / 1 skipped；新增防火墙回归在旧代码上失败，修复后专项 76 passed / 1 skipped；完整 `python -m pytest tests/ -q` 为 413 passed / 38 skipped。Python 3.10 语法及 `git diff --check` 通过。
- 文档核对：[Python 3.10 urllib.request 官方文档](https://docs.python.org/3.10/library/urllib.request.html#urllib.request.Request) 确认通过请求 headers 设置 User-Agent；未改变 API 接口、认证或响应格式。
- 安全说明：真实验证仅请求该节点模型列表，凭据只从 SecureStore 读入内存；未改写真实密钥、配置、模型目录或账号登录状态，未下载依赖、提交或推送。

### 2026-10-28：对齐 macOS 官方 CLI 与 API 后台版本

- 修改简介：使用官方 `codex update` 将本机独立 CLI 从 0.162.0 更新至 0.165.0，与 anyrouter 的现有 0.165.0 后台对齐；启动器源码未改动。
- 修改原因：旧 CLI 将 `mcp_oauth_refresh_coordination` 默认设为 false，新后台默认 true，正常 `apicodex --yolo` 因而触发共享功能设置不兼容提示；单元测试未覆盖两个实际版本之间的启动检查。
- 验证情况：新进程原样通过 `apicodex --yolo` 菜单 1 启动，附带简短无工具测试请求，原生会话记录确认 CLI 0.165.0 / apicodex provider，`task_complete` 完整返回 `MAC_CLI_2208B08964_OK`。anyrouter 的配置及后台 PID 记录 SHA-256 与验收前一致，验收客户端已退出；未重启用户后台、修改功能开关或使用 `--no-daemon`。官方下载超时后由官方更新器自动改用 GitHub Releases 完成安装，旧终端进程需取消后重新启动。

### 2026-10-15：浏览器控制进程继承 Windows 系统代理

- 修改简介：Desktop 原生启动器在启动时读取当前 Windows HTTP(S) 系统代理；仅对 thread/start、thread/resume、thread/fork 中已生成的 node_repl 环境变量名单补入代理变量，避免 Desktop 重建配置时丢失。源码已同步 C:/tools。
- 修改原因：Chrome 已跟随系统代理，但 node_repl 子进程没有 HTTP(S)_PROXY，TUN 关闭时页面读取的认证联网请求失败；修复启动链路，避免依赖临时 TUN 或反复编辑生成配置。
- 验证情况：完整 pytest 457 passed、38 skipped、278 subtests；安装模块专项29 passed。真实原生 app-server 的隔离、临时线程对照验证：旧版 MCP 子进程无代理，源码版与安装版均获得127.0.0.1:7897；无模型调用或持久聊天。作者重启后真实Chrome页面读取及截图均成功，已读取交大LaTeX项目文件树、英文编辑器与PDF预览；TUN前后均为false、系统代理127.0.0.1:7897，完成验收。
- 安全说明：只转发标准代理变量名，不改 MCP 命令、可信代码目录或安全策略，不写代理凭据到参数或日志；未知请求逐字节转发，不记录正文。原文件、测试脚本及验证清单见 C:/tools/backups/browser-system-proxy-20261015。


### 2026-10-10：本机 SFM 联合同步 TPS 日志只读方案

- 修改简介：main 快进至 16d9d49，保存并恢复本地委派、额度保底改动及协作记录，账号连接采用远端官方直连规则；联合 TPS 恢复 10 个 API 旧采集地址，正常关闭旧后台，同步 C:/tools 全局运行模块。
- 修改原因：本机仍运行旧 TPS 转发和旧启动器；需按用户确认的只读方案消除监控对账号/API 请求路由的依赖，并保留未提交的委派功能。
- 验证情况：完整 pytest 423 passed、38 skipped、258 subtests；预加载 26 个 C:/tools 实际模块后专项 90 passed、1 skipped、38 subtests。TPS 完整测试 109 passed、6 subtests；13 份真实配置 features list 通过，监控启停及默认启动配置哈希不变，旧采集端口无监听。
- 保存边界：本地改动完整保存在 joint-tps-readonly-20261010 Git stash，旧账号采集补丁仅保留在快照；7 个运行文件部署前备份至 C:/tools/backups/tps-readonly-joint-20261010-115728。未改认证或重启用户 Codex，未发送模型请求；本地修改未提交/推送。详细验收见 TPS 仓库 VALIDATION.md 本机 SFM 联合更新章节。
- 后续正式接入：用户确认先修 Desktop 与 exec/e，普通交互 CLI 继续研究。新增 codex_native_audit.py，在内存过滤 HTTP/SSE/压缩 WebSocket 诊断并再次限制落盘字段；接入 API、具名账号及官方默认账号的 Windows 启动分支，TPS 自动发现各 home 的审计文件。Windows 入口保留参数和包身份、回收子进程，辅助客户端缺少收集上下文时退回原生程序；临时 shell 设置防止 TRACE 传给嵌套命令。写入或编译失败仅提示，连接不依赖 TPS。
- 验证与部署：完整 pytest 447 passed、38 skipped、263 subtests，TPS 111 passed、6 subtests；预加载 C:/tools 实际模块的专项 117 passed、17 subtests。源码和安装副本各完成 API/具名账号/默认账号 exec 与同包 Desktop 内核的隔离请求，low 出站、high 回显及缺失回显均按预期显示，重开 TPS 仍可读，新增诊断无合成正文标记及原始收发负载。三个模块部署前备份至 C:/tools/backups/native-metadata-desktop-exec-20261010-162239；独立 Desktop 窗口启动成功，界面回复验证未完成。用户指出焦点干扰后停止 computer-use，精确清理测试进程，后续全用隐藏后台验证。未重启用户客户端或提交推送。
- CLI 研究边界：TUI 原生文件日志会先落完整内容，remote 会改变 worktree/resume 等行为，OTel 默认事件还含工具输出片段且手册未列服务端 effort 回显。暂未发现同时满足必要字段和原生行为的接入方式；不启用这些替代路线，不调整 Windows 权限。现有客户端需由用户方便时通过 ApiCodex 重开，服务端未返回等级仍为无法审计。
- 实际生产补证：只读发现用户新启动的 tiantiansub2api Desktop 已使用安装入口；48 个新增元数据事件关联 16 条回复，其中 14 条出站/回显 xhigh 一致，2 条缺少可靠出站为 unknown，读取错误 0。此项无请求发送或窗口操作；保留用户进程。真实 13 个连接字段均与恢复基线一致，12 份全文件哈希不变，一份在期间更新而未覆盖。
- 发布范围：按用户要求将本轮 Desktop/exec 审计、启动接入与对应测试独立提交；此前委派、额度保底及个人 Skill 改动继续留在本机，不纳入本批发布。 按暂存内容导出的独立发布快照完整 pytest 435 passed、38 skipped、246 subtests；该结果排除本机未提交的委派测试。

### 2026-10-10：提交 Mac Desktop 适配与菜单栏方案

- 修改简介：用户确认暂时采用单一菜单栏入口，整理 Codex Desktop 的 Mac 启动、实例隔离和节点菜单栏功能为独立提交；与此前 CLI 提交 `55bc1b8` 一并同步至 `origin/main`。
- 修改原因：按用户明确要求保存并推送当前成果；保留现有交互，不扩展为 Windows 式独立托盘图标，普通默认账号暂不加入节点菜单。
- 验证情况：提交前完整 pytest 395 passed / 23 skipped / 227 subtests，13 个既有失败与上一轮一致，无新增失败；`git diff --check` 通过。远端 main 无新增提交；只提交源码、测试和说明，临时测试产物、运行状态及凭据未纳入 Git。

### 2026-10-10：增加 Mac Desktop 节点菜单栏标识与实例切换

- 修改简介：新增标准库 Python + 系统 JXA/AppKit 菜单栏 helper；API 与具名账号 Desktop 启动后自动登记节点，前台对应实例显示 `Codex (节点名)`，点击菜单切换窗口。单一管理进程通过文件锁去重，关闭实例后移除条目、全部关闭后退出；长名称只在菜单栏缩写，菜单保留完整名称。
- 修改原因：用户选择系统菜单栏方案，以区分多个 Mac Desktop。官方应用没有实例标题配置，本机也未开放辅助功能权限；采用独立原生菜单，不修改应用包或开启正式实例调试端口。
- 验证情况：新增 9 项菜单栏测试，相关测试 45 passed / 10 subtests；完整 pytest 395 passed / 23 skipped / 227 subtests，13 个既有失败无新增。真实原生菜单动作在两个临时 Desktop 间切换，前台 PID 与 `Codex (mac-test-a/b)` 同步变化；重复登记复用同一 helper，错误启动时间记录被拒绝，关闭窗口后条目及 helper 回收。正常 `apicodex --desktop --api-profile anyrouter` 已接入菜单且原 PID 32768 保持；编译检查、`git diff --check` 通过。
- 安全说明：helper 仅接收名称、路径、PID 和启动时间等非敏感元数据；环境使用白名单，校验官方可执行文件、进程身份和实例锁后才切换。临时测试窗口、认证和 daemon 已清理，未触及普通账号认证或 Web/Tauri；更改仍留在工作区，未推送。

### 2026-10-09：适配 Codex Desktop 的 macOS 启动与多实例隔离

- 修改简介：按 `com.openai.codex` 识别 Mac `ChatGPT.app` / `Codex.app`，支持 `.app` 覆盖路径；API 与具名账号同时设置 Codex home 和 Electron 数据目录，清除父 Desktop 运行期环境，使用官方 Keychain 登录及按 PID 激活窗口。默认官方账号通过 macOS 激活已有应用；不在 Mac 调用 Windows 标题、托盘或皮肤脚本。凭据读取异常停止启动，拒绝重定向的数据目录，补充测试及 README。
- 修改原因：原 Desktop 入口拒绝 Mac；新版应用会重设 `--user-data-dir`，且仅在显式 `CODEX_ELECTRON_USER_DATA_PATH` 下保留启动时的 `CODEX_HOME` 并启用独立实例锁。直接启动默认账号还可能重复打开普通应用。
- 验证情况：macOS 26.6.2 arm64 / 官方 Desktop 26.1007.21159，独立临时实例通过真实 Desktop 输入框使用 anyrouter、6 Astra / 高，完整收到 `MAC_DESKTOP_OK`；两个实例的数据库和锁分别独立，重复启动复用原实例。正常 `apicodex --desktop --api-profile anyrouter` 不附加调试参数启动成功并保留运行。专项 55 passed / 14 subtests；全量 386 passed / 23 skipped / 227 subtests，原有失败从 14 降至 13、无新增；`py_compile` 与 `git diff --check` 通过。具名订阅账号验证限单元测试，未登录真实订阅账号。
- 安全说明：真实密钥只经 SecureStore、子进程环境/stdin 和官方 Keychain 流转；测试 UI 调试端口仅限临时实例，测试应用、临时认证与对应 daemon 已关闭/清理。未改官方应用包、普通账号登录目录或 Web/Tauri；Claude Desktop 不在本轮范围。CLI 基线已独立提交为 `55bc1b8`，本轮 Desktop 改动留在工作区待审阅。

### 2026-10-09：本地保存 macOS CLI 适配基线

- 修改简介：按用户要求，将现有 Mac CLI、Keychain 修复及对应测试、说明保存为独立本地 Git 提交；后续聚焦 Desktop，Web/Tauri 不在本轮范围内。
- 修改原因：在继续 Desktop 适配前保留可回溯的 CLI 工作快照。
- 验证情况：隔离测试环境下专项 19 passed / 3 skipped / 4 subtests；完整 pytest 373 passed / 23 skipped / 225 subtests，14 个失败与此前记录的 Mac 基线一致；`git diff --check` 通过。本轮未重复真实模型请求，未推送远端。

### 2026-10-09：恢复 macOS 原生 ApiCodex CLI 启动与钥匙串输入

- 修改简介：macOS 钥匙串写入 helper 脱离控制终端，使用 stdin 保存密钥；区分凭据缺失与读取/冲突错误，后者保留凭据并停止启动。Mac API Profile 将官方临时认证设置持久化到隔离配置并保留原备份，正常启动原样透传参数；帮助/版本查询跳过凭据与运行期准备，Mac/Linux 更新调用官方 `codex update`，保留 Windows 安装及启动参数路径。
- 修改原因：`security` 优先从控制终端读取导致重复的 password data 输入；读取异常此前被误认为缺少 API key。实机 anyrouter 新旧钥匙串值冲突，新值返回 401、旧值返回 200；恢复可用旧值并读回确认后清理旧条目，错误值仅保留在钥匙串备份。本机该节点旧默认模型不在当前列表中，保留配置备份后改用已实际验证的 `gpt-6-astra`。
- 验证情况：真实 PTY 下临时 Keychain 条目新增、更新、读回、删除均无额外密码输入；原样 `apicodex` 默认菜单选择 anyrouter，官方 0.162.0 CLI 无强制嵌入模式警告，以默认 on-request 完整回复 `MAC_CLI_NATIVE_OK` 并退出码 0（上游繁忙时由官方重试后完成）。专项 19 passed / 3 skipped / 4 subtests；完整 pytest 373 passed / 23 skipped / 225 subtests，14 个失败与修改前 HEAD 在 Mac 上的基线一致，无新增失败；使用实体 TMPDIR 排除 macOS 临时目录软链接差异，`py_compile`、`git diff --check` 通过。
- 安全说明：密钥仅经 SecureStore 和子进程环境/stdin 流转，无明文凭据文件、参数或日志；修复限本机 API Profile，配置与错误凭据保留备份，本轮范围为 CLI，Desktop 的 Mac 适配仍待后续处理。

### 2026-10-03：同步本机 npm 安装副本并核对全局入口

- 修改简介：确认本机没有 `C:\tools`，持久 PATH 中三个主命令直接使用仓库；将 `C:\Users\神风默\AppData\Roaming\npm` 的备用安装同步为当前 23 个根目录 Python 模块及 3 个 CMD 入口，新增 7 个模块、更新 10 个文件。覆盖前的 19 个文件及 SHA-256 清单保存在 `C:\Users\神风默\AppData\Local\ApiAgent\backups\cli-20261003-202849`。
- 修改原因：用户要求同步实际运行版本；纠正先前对 `C:\tools` 安装位置的假定，避免 npm 备用入口继续使用旧模块或缺少新模块。
- 验证情况：26 个运行文件与仓库 SHA-256 一致；在用户主目录验证全局三个命令的帮助输出，npm 三个入口帮助检查通过；预加载并核对 23 个 npm 模块实际路径后运行完整 pytest，392 passed、17 skipped，测试结束路径仍全部位于安装目录；安装版启动器直启 Claude `--version` 返回 2.1.280。
- 安全说明：只备份和同步启动器代码，不操作账号认证、配置、历史或运行中的官方后台；无依赖下载，未发送模型任务。

### 2026-10-03：加固 CLI 参数透传、配置更新及异常恢复

- 修改简介：Windows Claude npm shim 直启已安装的原生 EXE 或 JS 入口，未知批处理拒绝不安全参数；Claude 配置改为进程锁、原子保存及并发差异合并，损坏文件和同字段冲突明确报错；API Profile 先归档再注销，登记失败时恢复原目录或保留归档；委派异常回合响应释放运行时和账号租约；旧 Python 入口统一错误提示，更新 README 并新增 14 个回归测试。
- 修改原因：用户要求移除弃用 GUI 后优化实际使用的 CLI；解决参数被 shell 解释、配置写坏或覆盖其他进程修改、删除失败丢失登记凭据及委派账号锁未释放等已复现问题。
- 验证情况：首批 10 个新增回归在旧代码上失败，补充的 2 个恢复/兼容边界先失败后通过；最终专项 151 passed、1 skipped，完整 pytest 392 passed、17 skipped；Python 3.10 语法、编译及 `git diff --check` 通过。本机仓库启动器直启 Claude `--version` 返回 2.1.280，两侧包装器帮助输出正常。
- 安全说明：沿用原 JSON 格式并保留未知字段；配置冲突不静默覆盖，回滚不合并进其他进程新建的目录；只使用临时数据、模拟运行时及版本/帮助检查，未发送真实模型任务、修改真实账号认证或重启后台，无依赖下载。

### 2026-10-03：移除弃用的 Web 与 Tauri 管理界面

- 修改简介：移除 `web/`、`tauri-app/`、Web 专属测试及迁移面板设计验收文档；更新 README 与项目说明，将会话迁移说明统一到现有 CLI。
- 修改原因：用户确认两个管理界面已弃用，要求精简项目，并在移除前、移除后及后续优化完成后分别保存 Git 提交。
- 验证情况：移除前检查点为 `3ca3dee`；移除后完整 pytest 378 passed、17 skipped，CLI 会话迁移与官方 Desktop 集成测试保持；`git diff --check` 通过。
- 安全说明：删除目标先核对为仓库内实体路径，再使用 Windows 回收站移除，包含 GUI 的本地构建依赖；未操作账号数据、凭据或运行中的官方 Desktop。

### 2026-10-01：同步官方后台版本并恢复原样 Sol CLI 回复

- 修改简介：确认旧后台无活跃或排队任务后，用官方 `app-server daemon update --from-cli --yes` 复用本机已安装的 0.159.3 包，将 wup 后台从 0.157.1 更新并重启为 0.159.3；未改运行源码，旧 release 保留，任务与验收留存在 `子代理任务/2026-10-01_135056_wup_GPT-6.1-Sol_正常CLI修复/`。
- 修改原因：用户明确授权修复正常启动；此前旧后台路径返回 Sol 不支持的 HTTP 400，不能以临时绕过后台的成功代替修复。
- 验证情况：原样 `apicodex`、菜单 0→2、默认 `gpt-6.1-sol` / `xhigh` 完整回复三行 haiku，不加 daemon、模型、权限或审批开关；官方版本、原生会话和完成事件确认后台 0.159.3、默认 `on-request` / workspace-write、最终文本一致。专项回归 31 passed、1 skipped；Desktop 四个关联引擎的 PID/创建时间保持，源码及测试仍与远端一致。
- 安全边界：只更新目标账号后台，无包下载，不手工改认证、默认模型、插件或官方数据库，不恢复旧补丁；官方本地复制模式固定当前 CLI 包，后续可用官方 `daemon update` 返回生产通道。保留原会话与旧 release，只归档可见记录和必要元数据，未宣称全部闪窗已修复。

### 2026-10-01：原样正常启动复测确认 Sol 仍失败

- 修改简介：按用户要求原样运行 `apicodex`，只附初始 haiku 请求并选择菜单 0→2；不使用 `--no-daemon` 或额外模型、权限、审批开关，在 `子代理任务/2026-10-01_134446_wup_GPT-6.1-Sol_正常CLI复测/` 留存可见失败记录和验收结论。
- 修改原因：需要回答正常 CLI 是否真正恢复，不能把此前临时绕过后台的成功当作默认路径已修复。
- 验证情况：默认 `gpt-6.1-sol` / `xhigh` 请求再次返回模型不支持的 HTTP 400，未收到诗词；前端为 0.159.3，原生会话确认实际后台仍为 0.157.1，默认审批保留 `on-request`。源码仍与远端一致，旧补丁未应用，正常交互路径尚未修复。
- 安全边界：仅退出已报错的测试客户端，旧 daemon 和当前 Desktop 相关进程的 PID/创建时间保持；未改代码、配置、认证或插件，未升级或重启后台，只保存可见内容和必要元数据。

### 2026-10-01：确认旧补丁未应用并以原生直连交互复验 Sol

- 修改简介：确认当前入口和账号源码已是远端 `c0f26c0`，旧长路径补丁仅在 stash 中、未参与运行；本轮未改运行源码，在 `子代理任务/2026-10-01_133346_wup_GPT-6.1-Sol_去补丁重试/` 留存交互重试结果。
- 修改原因：用户要求撤去旧补丁后重新测试；此前失败路径实际仍经过官方 daemon 0.157.1，因此单次临时使用官方 `--no-daemon` 区分旧后台与新版 CLI，未重新加入自动补丁。
- 验证情况：菜单 0→2、`gpt-6.1-sol` / `xhigh` 的交互 TUI 完整回复三行 haiku；原生会话记录 CLI 0.159.3，`task_complete` 与最终文本一致，测试客户端退出码 0。源码及测试仍与远端一致，旧 daemon 和当前 Desktop 相关进程的 PID/创建时间保持；未验证默认后台路径或全部闪窗已修复。
- 安全边界：未把临时选项持久化，未升级、重启或停止后台，未改账号认证、默认模型或插件，保留补丁备份和原会话；任务目录 Git 忽略，只归档可见内容和必要元数据。

### 2026-10-01：实测 Sol 回复并复现交互 CLI 旧后台失败

- 修改简介：在本机忽略目录 `子代理任务/2026-10-01_115726_wup_GPT-6.1-Sol_haiku-CLI验收/` 留存任务说明、最终诗词、可见执行记录及验收；两轮均经当前 `apicodex` 菜单 0→2，使用 `gpt-6.1-sol` / `xhigh`，未改运行源码。
- 修改原因：用户要求实际测试完整回复，并追问启动时闪过的终端窗口；需要区分 exec 成功与交互 CLI 可用，不能仅凭单元测试作结论。
- 验证情况：官方 CLI 0.159.3 的 exec 在 40.02 秒内完整回复，退出码 0，完成事件、最终文件和实际模型一致；交互 CLI 复现 HTTP 400 模型不支持，原生会话记录及启动警告确认实际后台仍为 0.157.1，并缺少 Sol 模型元数据。旧 daemon 启动 `filesystem` 的 `npx.cmd` / `cmd.exe` / Node 子进程链已核对；尚未逐一捕获闪窗或确认创建标志，不宣称修复。
- 安全边界：原生会话保留，只归档可见输出及必要元数据，不保存隐藏推理、加密内容或凭据；仅退出测试客户端，未升级、重启或停止 daemon，未关闭当前 Desktop，未改账号或插件配置。任务目录由 Git 忽略。

### 2026-10-01：快进同步远端并暂存本地 CLI 补丁

- 修改简介：本地 `main` 从 `81dbb1f` 快进到远端 `c0f26c0`，接入独立 Desktop 托盘修复；原四个未提交文件完整保存在 Git stash `5d4e101b222aa67beb86f0e7083295e22fae7e0f`（`codex-local-before-remote-sync-20261001`）。只恢复历史协作记录，不重新应用 daemon 长路径补丁及其说明、测试。
- 修改原因：用户反馈 Sol CLI 不可用且启动时弹窗较多，要求直接同步远端；旧补丁仅针对 daemon socket 路径长度，本轮不继续修补或宣称解决上述问题。
- 验证情况：同步前专项 33 passed、1 skipped；同步后专项 38 passed、1 skipped，完整 pytest 383 passed、17 skipped；本地与 `origin/main` 提交一致，源码及测试与远端一致，`git diff --check` 通过。
- 安全边界：保留完整 stash 和历史记录，未修改账号目录、凭据、全局部署副本或运行中的 Desktop；本轮未复现或实测修复用户反馈的 CLI 问题。
### 2026-10-07：官方账号 TPS 默认关闭并保留显式采集

- 修改简介：TPS 普通启动仅采集 API，增加单次 `--include-official`；具名账号启动器仅接受已安装 TPS 的显式采集记录、匹配账号/官方上游/标记及实际 Windows 监听进程，配置同步后再次校验。账号模块已备份部署至 C:/tools。
- 修改原因：TPS 默认接管官方账号连接，与具名账号禁止地址覆盖的规则冲突；用户要求官方默认不开启，但保留以后按需审计的能力。
- 验证情况：apicodex 完整 pytest 398 passed、17 skipped、256 subtests；TPS 101 passed、4 subtests。隔离真实进程/端口校验、无关 PID 拒绝及恢复通过；两个真实具名账号经部署入口执行 features list 均退出 0。三个官方配置已按恢复记录撤销采集地址，10 个 API 配置哈希及监听端口保持。
- 验收边界：未发送额外模型请求，未重启 Desktop；现有旧 TPS 进程继续承载 API 流量，新默认策略在下次实际启动采集器时加载。详见 `关于账户登录的更新/TPS可选官方采集验收-20261007.md`；备份 `C:/tools/backups/tps-optional-20261007`。

### 2026-09-29：独立恢复多实例官方托盘

- 修改简介：新增标准库 Windows 托盘 helper，成功启动已打包 Desktop 后自动启用；默认账号、具名账号及 API 实例各保留官方菜单和独立图标，不依赖皮肤管理器。
- 修改原因：当前 Desktop 多进程共享生产托盘 GUID，原皮肤管理器停用后仅剩一个入口。
- 验证情况：本次提交快照完整 pytest 383 passed、17 skipped、224 subtests；完整工作区此前 395 passed、17 skipped、241 subtests。用户已确认修复；测试实例退出后，四个正式实例的 PID/创建时间和独立图标保持。启动入口、源码与 C:/tools 部署一致；补充 Git 更新与复制安装需携带新模块的说明，纳入本次 Git 更新。提交内容的独立验证结果见 `.work-progress/state.md`。
- 安全边界：核对官方包、可执行文件路径、宿主窗口 PID 与进程创建时间；凭据不传给 helper，不改官方包，不代替官方实现退出。

### 2026-09-28：将本机具名账号迁至短实体目录并恢复共享 daemon

- 修改简介：仅迁移本机 wup 具名账号的实体 home 到 `.codex-api/accounts/wup24`，保持账号 ID 和 Desktop 数据目录；复制、校验后只更新登记中的相对 `home`，将 daemon 的 `current` junction 指向新目录，并为新路径单独登记原加密文件所需的 Windows 凭据库密钥。原账号目录和登记备份保留，未改其他账号或运行中的 Desktop。
- 修改原因：旧 socket 路径为 122 UTF-8 字节，官方 daemon 报 `path must be shorter than SUN_LEN`；迁移后路径 87 字节。官方加密凭据库键与实体 home 路径绑定，直接复制文件无法解密，需在不输出明文的前提下匹配新路径；两个 daemon 私有目录须保留原 ACL。
- 验证情况：迁移前重现 daemon 启动失败；复制前后 1219 个目录项/文件哈希及 junction 核对一致，目标 SQLite 中唯一旧 rollout 绝对路径更新后可读。迁移后官方 `login status`、`account/read` 身份比对及 `daemon start/version` 正常；`codex doctor` 显示后台服务、认证、网络和历史索引检查均为 ok（另有配置/MCP 等 warning）。仓库入口不带 `--no-daemon` 启动 TUI，约 30 秒内模型从 loading 变为 GPT-6-Sol high，目录及输入框就绪，Ctrl-C 正常退出；未发送模型请求。完整测试 378 passed、17 skipped，`git diff --check` 通过。具名 Desktop 迁移后未重启验证；原目录及旧 `current.migration-backup` junction 暂不清理。

### 2026-09-28：具名账号 CLI 避开过长的 daemon socket

- 修改简介：Windows 具名账号交互 CLI、`resume`/`fork` 的控制 socket 路径过长时自动传 `--no-daemon`；不改 Desktop、账号目录和凭据，补回归与 README。
- 修改原因：实机重试时 0.157.1 daemon 安装成功，但控制 socket 路径 122 UTF-8 字节，启动报 `path must be shorter than SUN_LEN`；先前 `os error 5` 具体原因仍未确认。
- 验证情况：新回归先失败后通过；专项 26 passed、完整 378 passed / 17 skipped，`git diff --check` 通过；从仓库入口实测具名账号 CLI 进入模型界面并正常退出。未发送模型请求；共享 daemon 仍需将物理账号目录安全迁至较短路径。

### 2026-09-28：快进同步 Desktop 包身份修复并保留本地记录

- 修改简介：本地 `main` 快进到远端 `81dbb1f`，保留本地未提交的 9 月 23 日及 9 月 12 日协作记录。
- 修改原因：用户要求同步远端；远端和本地均新增 `AGENTS.md` 记录，按日期合并避免覆盖。
- 验证情况：同步前完整测试 371 passed、16 skipped；同步后 Desktop 专项 7 passed、1 skipped，完整测试 376 passed、17 skipped，`git diff --check` 通过；本地与 `origin/main` 提交一致。

### 2026-09-27：修复 Desktop 启动缺少 Windows 程序包身份

- 修改简介：已安装 MSIX Desktop 经 PowerShell 7 启动带包身份的短时助手，用进程管道传递隔离环境并核对新进程身份；普通账号、具名账号和普通 API Desktop 共用入口，非打包覆盖路径保持原行为。
- 修改原因：直接运行 EXE 导致当前 Desktop 26.924.2738.0 启动失败并报“该进程没有程序包标识符”；单独调用系统激活接口又会丢失 `CODEX_HOME`，需要保留完整环境。
- 验证情况：完整 pytest 388 passed、17 skipped、241 subtests；含真实包身份与环境/中文参数探针的针对性测试 42 passed、14 subtests。仓库 `--desktop → 0 → 3` 冷启动 B 窗口成功，原窗口保持；已部署入口同菜单复验成功，两个模块哈希一致。备份 `C:/tools/backups/desktop-package-20260927-091323`。
- 安全边界：凭据只经环境和内存管道传递；未重置登录、修改安装包或全局系统环境。修复使用 Windows 包上下文激活工具，实测限定上述版本；未发送模型任务，Dream Skin 自定义脚本仍负责自己的启动流程。详见 `关于账户登录的更新/Desktop包身份修复验收-20260927.md`。

### 2026-09-23：快进同步远端提交并保留本地记录

- 修改简介：将本地 `main` 从 `68adf45` 快进到 `origin/main` 的 `8f72f3c`；
  合并本地未提交的 9 月 12 日协作记录，按日期放回记录列表。
- 修改原因：用户要求审查破坏性变更后拉取远端；远端与本地只在 `AGENTS.md`
  记录区重叠，需要保留双方内容。
- 验证情况：审查默认行为、配置兼容与历史迁移；完整 `pytest` 371 项通过、
  16 项跳过，`git diff --check` 通过，`main` 与 `origin/main` 提交一致。

### 2026-09-23：修复 ApiClaude 更新时误删终端代理

- 修改简介：`apiclaude --up` 清理节点专用环境时保留终端的 HTTP(S) 代理变量，普通节点启动仍按原规则隔离代理；增加更新环境回归测试。
- 修改原因：9 月 3 日远程代理整合后，代理变量进入通用清理列表，导致关闭 Clash TUN 时更新器直连下载站失败。
- 验证情况：关闭 TUN 时已部署入口实测更新检查成功；仓库针对性测试 8 passed、4 subtests，完整测试 383 passed、16 skipped、235 subtests。

### 2026-09-23：Codex 状态栏额度改为显示剩余

- 修改简介：将 token-tracker 的 Codex hook 中 5h/7d 百分比和进度条改为剩余额度，保留 Ctx 的已用口径；同步源码模板、安装模板和当前运行脚本。
- 修改原因：原界面只显示已用 43%，容易被误认为剩余；现明确标记“剩余 57%”。
- 验证情况：按已用 0%、43%、100% 检查限额显示，检查 Ctx 9% 保持原口径及风险颜色；生成脚本语法编译通过。

### 2026-09-22：撤销 AWPL 项目推理强度覆盖

- 修改简介：按用户要求删除 `C:/Users/SFM/Desktop/AWPL数据/AWPL论文/.codex/config.toml` 中的 `high` 设置及对应注释，并在论文项目记录撤销原因。
- 修改原因：日常写作建议被固化为优先级更高的项目配置，覆盖 tiantiansub2api 的 `xhigh`，干扰用户在 Desktop 选择推理强度。
- 验证情况：读回解析确认项目配置为空、TOML 有效，profile 默认仍为 `xhigh`；未修改启动器源码或进行 Desktop 界面复验。

### 2026-09-21：移除委派的父会话历史注入

- 修改简介：spawn 默认仅发送简短任务说明，移除父历史读取、JSON 拼接及 fork；旧 auto 参数兼容为无历史。旧历史任务禁止追问、仍可等待或中断；全局 Skill、工具说明及两项目约定同步。
- 修改原因：用户实测发现大量无关父对话占用 B 输入额度，要求停止整段历史传入；由主代理只提供当前任务必要事实和验收条件。
- 验证情况：完整 pytest 382 passed、16 skipped、235 subtests；官方隔离空线程验证 1 passed，未启动模型请求。覆盖大父历史不读取、默认/none/auto 仅发送原说明、旧任务禁止 steer/resume 且保留结果；Skill 校验、Python 3.10 语法/编译、部署读回通过。两来源新 MCP 均返回 7 工具、默认 none 与 task-brief-only。
- 部署边界：C:/tools 与全局 Skill 已备份更新，备份 delegate-brief-20260921-124117。当前会话实查仍连接旧进程，须重启 MCP 或退出对应 Codex 实例再打开；仅新建对话不保证重载。旧服务上显式 context=none 可避免新派发附带历史。保留原额度保底、认证、沙箱和历史记录。详见 `关于账户登录的更新/简短任务委派验收-20260921.md`。

### 2026-09-21：额度查询工具与 10% 委派保底

- 修改简介：新增只读 `get_usage` 和独立额度解析模块；新派发、续聊及追加指令前经官方接口重新查额度。任一返回的 5h/7d 窗口剩余 ≤10%、官方限制或数据不可确认时返回 quota_blocked，已有任务继续，等待和手动中断保持可用；Skill 同步查询与恢复规则。
- 修改原因：用户明确选择保留 10%，让当前任务完成、停止后续派发和追问；把保底置于控制器入口，避免仅靠模型提醒，查询失败先暂停。
- 验证情况：完整 pytest 382 passed、16 skipped、232 subtests；覆盖两个窗口边界、多个计费桶、无效/过期/缺失数据、运行中阻止追问但可完成、恢复保留原线程及客户端清理。新 MCP 真实只读查询 B 成功（5h/7d 均已用 0%），两个来源官方发现 7 个工具；没有运行模型回复或消耗重置额度。Skill 校验、Python 3.10 语法/编译、部署哈希和 diff 检查通过。
- 部署边界：模块和全局 Skill 已备份部署；账号、沙箱及工具信任不变，重载 MCP 或新开任务生效。10% 是准入保底，当前任务或其他客户端仍可能继续消耗；详见 `关于账户登录的更新/额度保底验收-20260921.md`。

### 2026-09-21：全局项目目录与 Plus 子代理 Skill

- 修改简介：新增显式 `--all-workspaces` / `workspacePolicy=any`，在任意已有项目目录委派，每次必须传绝对 cwd；旧白名单模式兼容。新增可维护的 `skills/plus-agent`，安装到用户级 `.agents/skills`，支持 `$plus-agent` 和正常隐式匹配。
- 修改原因：用户要求换文件夹无需登记，且通过 Skill 调用；保留 B 账号、workspace-write 沙箱和已批准的三个工具信任，不放大全盘写权限或修改其他 profile。
- 验证情况：完整 pytest 372 passed、16 skipped、218 subtests；Skill 官方校验通过。官方 app-server 在旧白名单之外的临时项目中，从当前 API profile 和账号 A 均发现唯一、启用的 user-scope plus-agent；两入口发现 6 个 MCP 工具，无错误。新测试覆盖跨目录派发 cwd/沙箱绑定、恢复、缺省及相对路径拒绝、安装预览与互斥参数。
- 部署说明：两个控制器模块备份部署至 C:/tools（保留并带上 9 月 19 日已入库的异常处理修补），两入口 settings 备份后切为全局目录，账号/沙箱/原 MCP 信任读回保持；没有运行额外真实模型任务，现有窗口需重载 MCP 或新开任务。详见 `关于账户登录的更新/全局Plus-Skill验收-20260921.md`。

### 2026-09-19：委派控制器审查修补（非破坏性）

- 修改简介：`codex_delegate_runtime` 读线程逐行容忍非 JSON 输出，事件队列满时丢最旧、保留最新（`dropped_events` 计数），不再因此断线；`codex_delegate.spawn` 对“启动失败且未创建线程”的记录允许同 request_id、同参数重试（旧归档目录保留，同秒重试目录加后缀），有线程的失败记录仍保持原样；`_turn` 未确认的 turn/start 改抛 `TurnUnconfirmed`，调用方不再把已记录的 `interrupted`/“显式恢复”状态覆盖成 `failed`；官方响应结构异常（KeyError/TypeError）按失败处理并释放账号租约，fork 响应异常回落到可见历史路径。
- 修改原因：Claude Code 对未提交改动做 review，发现 request_id 重试与工具描述矛盾、一行杂散输出即断线、异常响应会让任务卡在 starting 并长期占用账号锁。均为异常路径，不改变正常路径行为、工具契约、记录格式或配置。
- 验证情况：新增 4 个单测（同 request_id 重试与有线程失败保留、未确认首轮保留可恢复状态、异常响应释放租约、读线程容错与满队列保序）；完整 pytest 370 passed、16 skipped、218 subtests。未做真实账号实机验收。
- 未处理：`account status` 持全局操作锁期间并发启动会快速失败（保守但安全，保持不变）；`check_update` 对非 ChatGPT 结构的既有 store 报错文案指向导入文件（仅在 API-key home 上做 OAuth `--update` 时出现，保持不变）。

### 2026-09-18：接入原版 Codex 跨账户子代理 MCP

- 修改简介：新增 `apicodex delegate install/serve`，经官方 app-server 在独立订阅账号执行、追问、等待、中断与恢复；接入父会话归属、跨进程去重/账号锁、任务归档，并保留按来源独立的 MCP 配置。
- 修改原因：让主模型主动利用闲置 Plus 账号，不切换主窗口，不维护定制 Codex 或订阅转 API 代理；旧会话优先官方 fork，新版分页会话使用明确标记的可见上下文适配。
- 验证情况：完整 pytest 366 passed、16 skipped、218 subtests；另行官方原生历史兼容测试 1 passed。B/Sol 完成上下文标记、实际读文件和同会话追问；首次 A→MCP→B 被确认规则阻止后停止，用户明确同意仅信任三个委派工具，再测 A/Astra 自动派发 B/Sol、继承上下文、写入并读回 9 字节标记和父模型验收全部通过。详细记录见 `关于账户登录的更新/跨账户子代理验收-20260918.md`。
- 边界：固定宿主沙箱，不继承父窗口实时权限；保留官方凭证维护，不复制凭据。分页适配不等同完整原生内部状态或子代理 UI；现有窗口未重启，重新加载工具后生效。


### 2026-09-18：借鉴 Cockpit 加固具名账号凭证维护

- 修改简介：以每账号官方存储为唯一凭证源；认证检查按账号加锁，运行中登录只读缓存，显式刷新避开活动会话；认证失效且密文版本变化时仅重读一次。显式导入更新校验身份与时间顺序，相同凭证不重写，写入和回滚检查密文及密钥版本。
- 修改原因：用户选择借鉴 Cockpit 的协调方法，由 apicodex 官方客户端维护导入后的凭证，避免旧导出覆盖或失败回滚破坏已刷新的登录；不接入 Cockpit 账户库或增加刷新循环。
- 验证情况：完整 pytest 349 passed、15 skipped、218 subtests；官方引擎临时模拟账户原生验证 2 passed、3 subtests；Python 3.10 语法、编译及 diff 检查通过。首次原生验证引用了已被更新移除的旧引擎路径，改用本机当前引擎后通过。
- 安全边界：使用模拟凭据验收，未刷新或替换真实账户凭证；包装器锁不覆盖绕过启动器的外部客户端，时间比较不证明服务器端令牌有效。两模块备份部署到 `C:/tools`，部署副本针对性回归 43 passed、2 skipped、12 subtests；详细验收见 `关于账户登录的更新/凭证维护加固验收-20260918.md`。

### 2026-09-17：在任务目录重测 Luna/max 并接入 Desktop 项目

- 修改简介：用官方 app-server 以“子代理任务”项目根目录创建 wup 账号 Luna/max
  持久会话，在任务子目录保存输入、结果、可见会话及验收记录。
- 修改原因：用户明确要求任务实际在留存目录运行，且可在该账号 Desktop 查看。
- 验证情况：实际工具命令退出码 0，4 笔/8 件/76.00 核算一致，约 56 秒完成；
  实际模型/推理强度、项目目录筛选与 projectId 读回通过；目录 Git 忽略有效。
  Desktop 重启截图确认位于该项目下，其他三个 Desktop 进程保持；任务服务已退出。
  初次命令引号错误后模型自行重试成功，过程完整留存；本轮未修改运行源码。

### 2026-09-17：集中保存子代理任务记录

- 修改简介：新增本机 `子代理任务/` 目录和索引，归档本次 Luna/max 的任务说明、
  模拟输入、结果、可见执行过程及验收记录；以后调用按独立任务目录留存。
- 修改原因：后台任务不出现在 Desktop 默认列表，用户需要方便查阅执行记录。
- 验证情况：归档输入/结果与原件 SHA-256 相等，可见记录保留调用及失败重试，
  原始会话保持不变；目录加入 Git 忽略，仅提交保存约定及协作记录。

### 2026-09-17：实测具名账号 Luna/max 任务派发与结果回收

- 修改简介：修复启动器将 `exec --json` 误判为管理列表参数的问题，`exec`/`e`
  的 JSON 参数现在透传官方 CLI；新增回归与 README 示例，备份部署全局入口。
- 修改原因：用户要求用 wup 账号启动 Luna/max 小任务并回收结果，实际调用暴露
  参数冲突；本轮验证单次显式调用，不新增自动账号调度或连接器授权功能。
- 验证情况：新增回归先失败后通过，完整 pytest 337 passed、15 skipped、208 subtests；
  编译、Python 3.10 语法和 diff 检查通过。全局入口真实任务读取模拟订单并通过
  PowerShell decimal 计算 5 行/11 件/83.00，回收 JSON 与独立期望一致；会话记录
  模型为 gpt-5.6-luna/max，仅存入目标账号，默认 Sol 和保存权限保持。
  首次工具调用 UAC 返回 1223，后续重试成功；总耗时 214.38 秒，观测到的 7 个
  任务进程全部自然退出。20 个部署模块一致，原 Desktop 窗口保持；复核后本地提交。

### 2026-09-17：完成双账号 Windows 初始化并纠正连接器验收证据

- 修改简介：完成双账号官方 elevated 沙箱设置，保留原权限偏好，仅设置/探测进程使用
  workspace-write；备份并重建 A 的管理员所有程序目录，由官方重新设置权限。
  修正“连接器列表为空”的结论，原检查程序实际禁用了 apps。
- 修改原因：用户要求解释为何未完成初始化；此前将可用性收尾留给用户处理不充分。
- 验证情况：两账号均为 ready，Desktop 自带引擎实际沙箱 PowerShell 命令退出码 0；
  再次重启后设置提示消失，身份、原认证/历史哈希及资源联接通过，其他窗口保持。
  20 个部署模块一致，本轮仅本机初始化及文档改动，沿用 336 项回归通过的源码。
  取消 apps 启动覆盖后尚未取得连接器清单，具体服务授权仍未验；本机目录修复
  不作为新账号自动修复功能。本轮复核后本地提交，不推送。

### 2026-09-17：完成具名 Desktop 重启并修复插件备份长路径

- 修改简介：资源复制使用 Windows 扩展绝对路径，避免插件移入备份后超过路径限制
  而失败或漏拷；两个具名 Desktop 已完整退出并重新启动，插件缓存共享已完成。
- 修改原因：用户确认重启验收后，B 的深层插件文件实际触发长路径错误。
- 验证情况：新增回归先失败后通过；完整 pytest 336 passed、15 skipped、206 subtests，
  编译/diff 检查通过。补丁备份部署，20 模块一致；34 个旧关联进程全部退出，
  两个新窗口登录身份及 Astra/Sol 正确，其他 Desktop 保持，原认证/历史哈希不变。
- 验收边界：两个窗口仍提示首次 Windows 设置；官方连接器列表为空，未新做授权。
  详见 `关于账户登录的更新/多账户升级验收-20260917.md`，本轮不重放旧 OAuth。

### 2026-09-17：修复多账户共享配置并完成提交前复核

- 修改简介：共享 features 保留嵌套表、点号键及内联结构，仅过滤认证存储子树；
  重复导入明确提示未检查或恢复登录，README 同步 Desktop 实际反馈。
- 修改原因：独立验收复现合法嵌套配置阻断具名账号启动；用户要求修复、review 后入库。
- 验证情况：完整 pytest 335 passed、15 skipped、206 subtests；官方 0.154.0
  原生配置/假凭据测试 2 passed、3 subtests；编译及 diff 检查通过。
  三个模块备份部署，20 个模块哈希一致；两账号身份读回、启动认证哈希保持通过。
- 验收边界：两 Desktop 仍运行，完整进程重启待用户确认可中断；插件缓存仍未联接，
  连接器授权未验。不宣称全部验收通过，详见 `关于账户登录的更新/多账户升级验收-20260917.md`。

### 2026-09-17：接入 Token Tracker 两行额度状态

- 修改简介：按用户确认的截图效果，在独立 Python 环境安装固定版本 Token Tracker
  0.5.7，仅注册 Codex Stop Hook；默认官方账号与两个具名账号在回答后显示彩色
  5h/7d 已用额度、重置倒计时、模型与上下文用量。具名账号启动同步 `hooks.json`，
  各账号的 Hook 信任状态继续独立。共享模块已备份部署至 `C:\tools`。
- 修改原因：用户希望保留官方 CLI，采用现成项目的两行状态显示；不需定制 Codex。
- 安全说明：已审查固定提交的 Hook，仅按精确命令定义记录官方信任哈希；无全局
  信任绕过。配置写前备份，不安装侧边栏或 Claude/Kimi 集成，不读取登录凭据。
- 验证情况：完整 pytest 332 passed、14 skipped、197 subtests；模拟双账号额度
  隔离和 UTF-8 彩色渲染通过。三个目录官方 hooks/list 均为 enabled/trusted；账号 B
  真实回复后 Stop Hook completed，347 ms，输出两行状态且无模型上下文注入。
  余额字段不在此渲染器内，现有 CLI 需重启；其消息使用官方 warning 展示通道。

### 2026-09-17：部署账号新版到全局 apicodex

- 修改简介：按用户要求更新 `C:\tools` 全局运行副本，替换 3 个模块并新增 4 个
  账号模块；现有 `apicodex.bat` 已在 PATH 中，直接复用。覆盖前创建完整模块备份。
- 修改原因：仅更新仓库入口无法让用户通过日常 `apicodex` 命令验证新版菜单。
- 验证情况：20 个运行模块与仓库 SHA-256 全部一致；从 `C:\Users\SFM` 调用
  全局命令，官方二级菜单、两个账号旧别名、Desktop 菜单、账号列表和 ApiClaude
  帮助共 6 项检查通过。源码未再改动，沿用前轮 331 项测试通过的版本；未提交推送。

### 2026-09-17：账号二级菜单、邮箱命名与官方资源共享

- 修改简介：`apicodex` 固定 0 号为账号菜单，首项复用普通官方登录，支持浏览器/
  设备登录及指定 OAuth 文件新增；邮箱默认命名、可改短名、旧别名继续可用。
  具名账号的 Skills/rules/prompts 与插件缓存使用官方共享源，配置和规则按启动同步。
- 修改原因：用户确认账号独立登录，但新增 Skill 应直接进入官方共享目录；
  Windows 使用无需提权的 Junction，MCP/插件管理命令回写默认配置。
- 安全说明：模型、认证、历史及运行数据独立；替换资源前保留备份、同名冲突以
  默认源为准；运行中的 Desktop 锁住插件缓存时保留并提示下次启动重试。
  本机 A/B 已按邮箱改名并保留原别名；默认账号凭据未修改，未部署、提交或推送。
- 验证情况：完整 pytest 331 passed、14 skipped、197 subtests，编译及 diff
  检查通过；官方 0.154.0 实测双层菜单及旧别名启动、两账号身份读回、共享 Skill
  写穿与发现、MCP 定义相等，具名凭据和历史哈希保持。两个插件缓存因现有窗口
  占用暂未联接；用户已反馈登录进入 Desktop，完整进程重启与连接器授权仍未复验。

### 2026-09-17：OAuth 加密导入与真实双账户链路验证

- 修改简介：新增 `codex_oauth.py`，支持指定官方/Cockpit OAuth JSON、数组选项、
  脱敏预览、重复导入复用及显式更新；使用可选 `cryptography` 写入官方 age 文件，
  解密密钥按独立目录保存在 Windows 凭据库，覆盖前备份并验证，失败回滚。
- 修改原因：用户授权自行判断实现细节，随后指定 `关于账户登录的更新/oauth`；
  完整 OAuth 超出 Windows 直接凭据长度限制，必须适配官方加密文件存储。
- 安全说明：两份源文件保持不变，目录已加入本地 `.git/info/exclude`；仅导入为
  `account-a` / `account-b`，默认 Astra / Sol。默认账号凭据未读写；未部署、提交或推送。
- 验证情况：完整 pytest 313 passed、14 skipped、194 subtests；另行原生假凭据
  双账号/重启/独立退出测试 1 passed，编译及 diff 检查通过。真实两账号分别回复、
  访问令牌与刷新令牌轮换、重启后回复、A→B 历史接续及源文件哈希保持均通过。
  Desktop 26.908.9136.0 两窗口并存；B 进入 Sol 主界面，A 初次空白窗口关闭再打开后
  进入官方首次职业/偏好设置，仍待用户填写；不宣称已完成全部桌面交互与重启验收。

### 2026-09-17：订阅账户命令行与隔离启动首轮实现

- 修改简介：新增 `codex_accounts.py`，提供具名 ChatGPT Profile、凭据复用/官方
  登录、CLI/Desktop 分流、模型选择、退出及保留凭据的归档；会话交接新增命令行
  targets/threads/copy。旧 GUI 不扩展功能，仅阻断可能损坏订阅配置的旧操作。
- 修改原因：用户要求默认官方账号与 apicodex 指定账号并存，主要使用命令行；
  正常启动不重复登录，也不误入 API Key、模型刷新、视觉代理或 CPA 分支。
- 验证情况：完整 pytest 299 passed、13 skipped、194 subtests，Python 编译及
  diff 检查通过；官方 CLI 0.154.0 分别读回两个临时空账户目录为未登录。OAuth
  导入的可选加密依赖尚待用户决定，真实账户刷新/回复与 Desktop OAuth 双开未验，
  不作为完成项；未读取真实凭据、未部署或提交。详见 `.work-progress/state.md`。

### 2026-09-16：阻断用户主目录项目设置覆盖隔离模型

- 修改简介：隔离 Claude CLI 在 OS 用户主目录启动时默认加 `--setting-sources user`；
  正常项目目录、账号 CLI 和用户显式指定的来源保持原有行为，原生与桥接 CLI 共用
  启动边界保护。已备份并部署 `C:\tools\apiagent.py`，补充测试及 README。
- 修改原因：上一轮仅在仓库目录验收；在 `C:\Users\SFM` 启动时，账号的
  `.claude/settings.json` 又被当作项目设置读取，覆盖独立节点的 `/model` 默认值。
- 验证情况：旧代码实机显示 Opus 来自项目设置，新用例先失败再通过；完整 pytest
  281 passed、13 skipped、194 subtests，编译/diff 检查通过。部署后在用户主目录
  验证 `/model fable` 无重启覆盖提示，退出再启动仍为 Fable 5.1 / API Usage Billing；
  账号设置哈希、56 个迁移历史/附件文件哈希及安装模块一致性校验通过。

### 2026-09-16：修复本机 AnyRouter 账号配置混用并完整迁移历史

- 修改简介：将 anyrouter 显式设为 isolated，使用 `~/.apiclaude/nodes/anyrouter`，
  独立保存 Fable 5.1 `[1m]`；复制共享历史、旧 Desktop 独有会话、工具输出、文件
  修改历史及必要偏好/Skill，保留现有 MCP 共享。补充 README 的旧节点共用说明。
- 修改原因：旧节点缺少 isolation 且沿用保存的模型选择，导致账号 `/model` 改动
  影响 AnyRouter。旧历史没有可靠节点标记，采用全量共享历史副本避免漏迁，可能
  包含其他共享节点或账号会话；未改变其他节点的隔离模式。
- 安全说明：配置修改前备份，私有暂存目录逐文件 SHA-256 校验后切换；所有历史
  原件保留，不复制账号 OAuth 或凭据文件。具体清单和备份路径见工作记录。
- 验证情况：34 份会话文件及附件/Skill 等共 148 文件、52,535,444 字节校验通过；
  Claude Code 2.1.272 原生 `/resume` 读到旧历史，实际启动显示 Fable 5.1 / API
  Usage Billing，无连接器冲突提示；账号模型仍为 opus，CLI/Desktop 解析到同一
  独立目录。此轮仅验证仓库目录；用户主目录下仍有项目设置覆盖，见上方后续修复。

### 2026-09-15：收拢本机更新与 Claude 模型选择补丁

- 修改简介：纳入安装版的 `cli_force_default_model` 开关；设为 `false` 时保留
  Claude Code 已保存的模型选择，同时提供 1M 家族别名，显式 `--model` 继续优先。
  补充配置说明和回归测试，并将此前 Desktop、模型刷新及分页迁移改动一并入库。
- 修改原因：9 月 4–6 日的功能仍未提交，9 月 10 日的模型选择补丁仅存在于
  `C:\tools`，需要统一仓库与安装版，避免后续部署覆盖已有行为。
- 验证情况：新增用例先在旧代码复现模型覆盖，再随补丁通过；完整 `pytest`
  278 passed、13 skipped、188 subtests passed，`git diff --check` 通过，
  16 个运行模块与 `C:\tools` 的 SHA-256 全部一致。

### 2026-09-12：拉取最新版并对齐当前 Profile 默认模型

- 修改简介：将本地 `main` 快进到 `origin/main` 的 `68adf45`；本机
  `tiantiansub2api` 的 Profile 登记和模型目录统一默认使用 `gpt-6-astra` / `high`，
  Astra 排到目录首位并设为 `priority = 1`，既有 `config.toml` 已符合目标。
- 修改原因：用户要求更新仓库并设置当前 Profile 默认模型；原登记和目录默认项仍为
  `gpt-6`，与当前配置不一致。
- 安全说明：配置修改前创建时间戳备份，原子替换后读回验证；未访问账号态或凭据，
  其他 Profile 登记保持不变。
- 验证情况：配置、登记与目录默认值一致，目录支持 `high`；完整 `pytest`
  220 项通过、12 项按平台或集成环境跳过，`git diff --check` 通过。

### 2026-09-06：ApiCodex 模型目录自动刷新

- 修改简介：CLI、VS Code、Desktop 启动前每 6 小时检查本地覆盖模型目录；新增
  `apicodex models refresh [--api-profile NAME | --all] [--dry-run]`，复用保存的 Key。
- 修改原因：旧 `models.json` 不随 Desktop 更新，导致上游新增 Astra 后仍无法选择。
  刷新只追加新模型并补入官方元数据，保留旧模型、定制参数、默认项和原配置。
- 安全说明：覆盖前备份并校验，文件锁及原子替换保护并发；失败保留旧目录，错误
  只输出安全类别；不读取账号态、不输出 Key。内置/外部目录跳过，可用环境变量停用。
- 验证情况：完整 pytest 275 passed、13 skipped、184 subtests；编译与 diff 检查通过。
  安装版经本地 HTTP 上游添加 Astra 后由真实 0.153.4 引擎读回，6 档推理及缓存通过。
  `C:\tools` 已备份部署并核对哈希；tiantiansub2api 当前目录已含 Astra、刷新无变更；
  zzzcoding 当前上游返回无效 JSON，保留旧目录，待上游恢复后自动重试。见工作记录。

### 2026-09-05：ApiCodex 分页会话迁移及显示修复

- 修改简介：展平 7 段分页历史；历史操作选择最新本机运行时，分页快照以独立 UUID
  新建自包含 rollout 后由 `thread/resume` 索引，旧会话继续使用 fork。
- 修改原因：初次验收只核对模型历史，漏掉了 UI 条目；缺失 history_mode 的快照
  经 legacy fork 会过滤除 Plan 外的 item_completed。单独升级运行时不能修复此问题。
- 安全说明：只独占创建新文件，不覆盖原会话或写 SQLite；保持清洗规则，登记前
  核对全部完成事件载荷及 UI 条目 ID，失败拒绝登记。详情见 `.work-progress/state.md`。
- 验证情况：257 项测试及 168 subtest 通过（12 skipped），真实副本
  `91bb06eb-6385-4234-a6fd-8ffd621fb779` 的 429 条 UI 记录已由 Desktop 读回，状态 clean。

### 2026-09-04：Claude Desktop 1M 请求与流式转发修复

- 修改简介：原生 Desktop 代理会把 `[1m]` 模型规范化为裸上游 ID 并合并 1M
  beta，SSE 改为逐行即时转发，普通响应使用单次底层读取；新增模型详情 GET、有效
  `Claude-3p` 数据目录状态，并拒绝 CPA 节点的无效 `--1m`。已迁移会话在 canonical
  副本仅追加时不再被误判为冲突，真正分叉仍拒绝覆盖。
- 修改原因：Desktop 主进程不会自行构造 Claude Code 的 1M 请求，旧代理又会把
  小型 SSE 缓冲至 EOF；状态显示的根目录也不是新版实际 userData。实机复核时另发现
  合法追加的共享 transcript 会阻断后续 Desktop 启动。
- 安全说明：1M 改写仅发生在已认证的回环 worker；上游 Token 仍不进入配置、命令行、
  runtime 或日志。会话兼容判断只逐块比较字节前缀，不输出或覆盖内容。
- 验证情况：聚焦 69 项、完整 `pytest` 252 项和 `unittest` 264 项通过（12 项按平台
  跳过），根模块 `py_compile` 与 `git diff --check` 通过。部署后 16 个模块哈希一致；
  AnyRouter 模型详情真实返回 200，健康状态由模型拒绝变为上游 `provider_error`，两次
  1M 回复探测均因上游 503 未完成，待服务恢复后复核最终回复与标题。

### 2026-09-04：ApiClaude 原生节点默认 1M 与自动压缩

- 修改简介：普通 Anthropic 节点的 Claude Code 与 Desktop 现在默认使用 1M
  上下文；CLI 会把默认或显式 Claude 模型切换到 `[1m]` 变体，并在用户未指定时
  注入 `--autocompact auto`。`desktop-models NODE --standard` 可持久关闭 1M。
- 修改原因：同一 Desktop 会话恢复到普通 CLI 时，裸模型会把可用窗口重新限制为
  200k，导致超过 200k 的 1M 会话在自动压缩前直接溢出；AnyRouter 又要求 1M
  请求变体才能服务 Opus 5 / Fable 5.1。
- 安全说明：上下文和压缩设置均为非敏感参数；上游 Token 仍只经 SecureStore
  注入进程环境。Codex/CPA 桥接节点默认保持标准上下文，避免误用 Anthropic 语义。
- 验证情况：聚焦 123 项、完整 `pytest` 245 项和 `unittest` 257 项通过（12 项按
  平台跳过），根模块 `py_compile` 与 `git diff --check` 通过。已安装版 AnyRouter
  实际生成 Opus 5 / Fable 5.1 的 `[1m]` 参数及 `--autocompact auto`，Claude Code
  2.1.260 确认支持该选项；部署备份后 16 个运行模块 SHA-256 全部一致。

### 2026-09-04：ApiClaude CLI 与 Desktop 共用节点会话目录

- 修改简介：Claude Desktop 的 Code/Cowork 改为复用同节点 CLI、VS Code 的
  canonical `CLAUDE_CONFIG_DIR`，只继续隔离 Electron、普通聊天库、3P 配置和本地
  令牌；首次启动会把旧 Desktop 目录中的合法 JSONL transcript 复制到共享目录。
- 修改原因：此前同一个 ApiClaude 节点在 CLI 与 Desktop 中使用不同会话根，导致
  Desktop 产生的 Claude Code session 无法在 CLI 原生 `/resume` 搜索器中出现，
  与 ApiCodex 复用 Profile `CODEX_HOME` 的行为不一致。
- 安全说明：迁移仅接受 UUID 命名的直接 JSONL，复制后校验 SHA-256 且保留源文件；
  已存在的相同文件跳过，异内容冲突拒绝覆盖。Desktop 上游 Token 与本地令牌的
  隔离方式不变，普通 Desktop chat 数据不会混入 Claude Code session。
- 验证情况：聚焦 51 项（含 5 个 subtest）、完整 `pytest` 242 项和
  `unittest` 254 项通过（12 项按平台跳过），`py_compile` 与 `git diff --check`
  通过。anyrouter 旧会话 `5b89d641-4840-4f82-8237-08461ab2c023` 已保留源
  文件并同哈希复制到 `~/.claude`，普通 `apiclaude --resume` 选择器实际
  显示标题“你好”。备份部署后 16 个运行模块哈希一致，728 个文件及
  进程命令行审计无上游 Token 命中。

### 2026-09-04：Claude Desktop 节点级 1M 上下文模式

- 修改简介：`apiclaude desktop-models` 新增 `--1m` / `--standard`，以节点级
  非敏感配置控制上下文模式；1M 模式为所有原生模型写入 `supports1m`，并为列表
  第一项写入 `prefer1m`。模型显式排序、自动发现和 JSON 状态输出均支持该开关。
- 修改原因：AnyRouter 已全量切换到 1M 上下文，标准 `claude-opus-5` 探测返回
  HTTP 400 并明确要求启用 1M；仅调整模型顺序不能改变 Desktop 请求变体。
- 安全说明：开关只声明模型能力，不涉及凭据；上游 Token 仍不进入节点配置、
  Desktop 命令行、运行状态或日志，其他上游默认保持标准上下文。
- 验证情况：聚焦 60 项、完整 `pytest` 238 项和 `unittest` 250 项通过（12 项按
  平台跳过），`py_compile` 与 `git diff --check` 通过。anyrouter 已配置 Opus 5 /
  Fable 5.1 且两项均启用 `supports1m`，Opus 5 启用 `prefer1m`；标准请求的 1M 400
  在加入 1M beta 后消失。运行模块备份部署后哈希一致，等待实际 Desktop 回复确认。

### 2026-09-04：修复 Claude Desktop 1.44121.4 的 3P 配置发现

- 修改简介：每个 Desktop 节点新增私有 `.desktop-localappdata`，将 3P 配置同时
  写入旧根目录与新版实际读取的 `Claude-3p` 子目录；启动时显式设置节点级
  `LOCALAPPDATA`，并继续使用 Electron `--user-data-dir` 隔离进程与会话。
- 修改原因：上一轮只恢复了独立窗口，新版 packaged build 会删除
  `CLAUDE_USER_DATA_DIR` 并从 `%LOCALAPPDATA%\Claude-3p` 解析网关配置，导致窗口
  实际仍以 `deploymentMode=1p` 打开官方 Sign In 页面。
- 安全说明：新增目录仍位于节点私有 ACL 下，只保存 Desktop 必需的随机回环令牌；
  上游 Token 继续仅由 worker 从 `SecureStore` 读取，普通账号态未读写。
- 验证情况：专项 45 项、完整 `pytest` 237 项和 `unittest` 249 项通过（12 项按
  平台跳过），`py_compile` 与 `git diff --check` 通过；部署备份后仓库与
  `C:\tools` SHA-256 一致。anyrouter 实机渲染进程为 `deploymentMode=3p`、非 `1p`，
  14 个模型、Anthropic worker、无 CPA、官方账号实例并存及无认证头日志均通过。

### 2026-09-04：适配 Claude Desktop 1.44121.4 启动隔离

- 修改简介：Claude Desktop 启动时除保留 `CLAUDE_USER_DATA_DIR` 外，显式传入
  Electron `--user-data-dir`，使新版 MSIX 继续创建并维持每节点独立进程和窗口。
- 修改原因：自动更新到 `1.44121.4.0` 后环境变量不再决定 Chromium 用户目录；
  新启动器会激活已有账号实例后以退出码 0 结束，被 worker 误判为启动失败。
- 验证情况：专项 27 项、完整 `pytest` 237 项及 `unittest` 249 项通过（12 项按
  平台跳过），`py_compile`、`git diff --check` 通过。运行模块备份并同步到
  `C:\tools` 后，anyrouter 真实隔离窗口保持运行，命令行目录、可见窗口、14 个模型、
  Anthropic worker 状态及官方账号实例并存均验证通过。

### 2026-09-04：ApiClaude Desktop 原生 Claude 上游

- 修改简介：普通 `apiclaude --api-add` 节点现可直接通过回环 Anthropic 透传代理
  启动隔离 Claude Desktop；新增 `desktop-models` 自动发现/显式覆盖命令，并保留
  Codex Profile + CPA 桥接路径、Desktop 生命周期和共享 MCP 行为。
- 修改原因：原 Desktop 入口只接受 Codex 桥节点，原生 Claude Messages 上游也被
  强制转换成 Responses，无法获得与 `apicodex --desktop` 对等的直接节点体验。
- 安全说明：上游 Token 仅由隐藏 worker 从 `SecureStore` 读取；父进程、命令行、
  Desktop 配置、运行状态和日志均不含真实 Token。代理只监听 `127.0.0.1`，校验
  节点本地令牌，替换客户端认证头，并对上游错误中的 Token 做有界脱敏。
- 验证情况：聚焦 62 项及完整 `unittest` 249 项通过（12 项按平台跳过），
  `py_compile`、`git diff --check` 通过；`pytest` 未安装。`anyrouter` 经 7897 自动
  发现 14 个模型并通过新代理返回原生 `NATIVE_OK`；`zzzcoding` direct worker 发现
  `claude-opus-5`，其真实回复因上游 504 未完成。两节点均无 CPA 或凭据泄漏，测试
  实例已停止；3 个运行模块已备份后部署到 `C:\tools`，16 个模块哈希全部一致。

### 2026-09-03：合并远端 Profile 代理与本地 Codex CLI 选择

- 修改简介：将远端 `8385f3b` 的 ApiClaude Profile 代理和 Codex/Claude 共享 MCP
  更新合并进本地 `main`，同时保留本地 `useCustomCodexCli` 迁移、`--cus` 开关及
  认证自愈改动；16 个运行模块已同步到 `C:\tools`。
- 修改原因：远端与本地从共同基线分别演进，功能不重复但在入口、文档和测试文件上
  存在重叠，需要三方合并而不能覆盖任一侧。
- 安全说明：合并前本地修改保存在 `stash@{0}`，原修改增删行数与恢复后完全一致；
  部署及 ApiClaude 配置迁移前均创建时间戳备份，未自动启用账号 MCP 共享。
- 验证情况：冲突区域 73 项、完整 `unittest` 232 项通过（12 项按平台跳过），
  `py_compile`、`git diff --check` 和 16 个部署模块 SHA-256 校验通过；6 个 Claude
  节点均迁移为 Profile 代理开启，当前 7897 端口可连接，9 个 Codex Profile 的
  官方/订做 CLI 选择字段保持可读。当前 Python 环境未安装 `pytest`。

### 2026-09-03：合并远端 macOS 凭据支持与 ApiClaude 权限快捷参数

- 修改简介：先将本地 MCP 全局共享与 ApiClaude 节点代理功能提交，再基于最新
  `origin/main` 完成 rebase；保留远端 macOS Keychain 后端、免重复授权改进、
  `apiclaude --yolo` 和凭据展示收紧，并按时间顺序合并双方协作记录。
- 修改原因：本地工作区包含尚未提交的大型功能，同时远端领先 3 个提交且修改了
  相同入口与文档，需要先固定本地改动再进行可审计的功能合并。
- 验证情况：合并前完整测试 209 项通过、3 项跳过；合并态聚焦测试 85 项通过、
  9 项跳过；合并后完整 `pytest` 211 项通过、12 项按平台或集成环境跳过，
  `py_compile` 与 `git diff --check` 通过。

### 2026-09-03：SDW Search 跨 ApiCodex / ApiClaude 全局共享

- 修改简介：将 `SDW_Search` 注册进 Codex 账号 MCP 源与 Claude user-scope MCP；
  新增 `apiclaude shared enable/sync/status/disable`，把 `~/.claude.json` 中的
  `mcpServers` 原子同步到现有及未来的隔离 CLI、VS Code、桥接与 Desktop 节点。
- 修改原因：论文与增强搜索 MCP 此前只存在于 zzzcoding Codex Profile，其他
  ApiCodex Profile 和 ApiClaude 隔离节点无法共用。
- 安全说明：首次启用必须显式传入 `--account`；Claude 侧只复制 `mcpServers`，
  不复制账号、会话、项目或缓存状态。同名本地修改保留为冲突，配置变更前自动
  备份且原子替换；MCP 环境值不写入状态或命令输出。
- 验证情况：新增 5 项共享 JSON/同步回归测试，完整 `pytest` 209 项通过、3 项
  按集成环境跳过，`py_compile` 与 `git diff --check` 通过。13 个 ApiCodex
  Profile、3 个隔离 ApiClaude 节点均通过定义哈希校验，另 3 个 shared 节点直接
  使用账号源；二次 dry-run 无待更新项。Claude 账号态和隔离节点均实测 MCP
  `Connected`，tiantiansub2api 的 Codex 列表显示已启用；全局部署 SHA-256 一致。

### 2026-09-03：ApiClaude 节点默认代理与交互开关

- 修改简介：所有 ApiClaude 节点新增 `proxy_enabled` / `proxy_url`，默认启用
  `http://127.0.0.1:7897`；普通 Claude CLI/VS Code 注入 `HTTP_PROXY` 与
  `HTTPS_PROXY`，CPA CLI/Desktop 桥复用同一代理状态。新增节点默认勾选代理，
  `apiclaude --proxy [--api-profile NAME]` 可选择节点并随时启停。
- 修改原因：AnyRouter 等上游在未开启系统 TUN 时需要显式代理，而开启 TUN 又会
  影响部分 tiantiansub2api 节点；节点级代理可让两类上游独立运行。
- 安全说明：关闭时会清除继承的 HTTP(S) 代理环境，代理地址不含凭据；旧节点仅
  迁移非敏感代理字段，不读取或修改 `~/.claude` 账号态。部署和迁移前均已创建
  时间戳备份。
- 验证情况：新增 7 项代理回归测试先失败后通过；相关测试 101 项通过，完整
  `pytest` 204 项通过、3 项按集成环境跳过；`py_compile` 与 `git diff --check`
  通过。全局运行文件与仓库 SHA-256 一致，本机 6 个 ApiClaude 节点均迁移为
  代理开启；真实 `--proxy` 交互通过，经 7897 访问 AnyRouter 返回 HTTP 200。

### 2026-09-02：账号 Skill 与 MCP 跨 ApiCodex Profile 共享

- 修改简介：新增 `apicodex shared enable/sync/status/disable`，以账号态
  `~/.codex/config.toml` 的 MCP 区段为受管共享源，在所有隔离 Profile 启动前
  原子合并；Profile 配置重写会保留既有 MCP，用户 Skill 统一迁入
  `~/.agents/skills`。本机全局启动器已同步部署并启用共享。
- 修改原因：各 API 上游使用独立 `CODEX_HOME`，此前不会继承官网账号的 Skill
  和 MCP，且更新 Profile 可能清空已有 MCP 配置。
- 安全说明：功能必须通过 `--account` 显式启用，只读取账号 `config.toml` 的
  `[mcp_servers.*]`，不复制认证、会话、数据库或 API Key；`node_repl`、
  `cua_repl` 与 `apicodex_*` 保持 Profile 自有，本地冲突保留且修改前自动备份。
- 验证情况：聚焦测试 52 项通过；完整 `pytest` 197 项通过、3 项按集成环境跳过；
  本机 14 个自定义 Skill 逐文件 SHA-256 校验后迁入共享目录，4 个用户 MCP 已同步
  到 13 个 Profile，二次 dry-run 无待更新项，账号态与 API Profile 列表均验证通过。

### 2026-09-03：ApiCodex 默认使用官方 CLI 并支持按 Profile 切换

- 修改简介：Codex CLI 解析改为默认选择官方独立安装版或 PATH 中的非订做版本；
  Profile 新增非敏感的 `useCustomCodexCli` 布尔字段，旧 Profile 与新建 Profile
  均默认为 `false`。新增 `apicodex --cus [--api-profile NAME]`，交互默认 `No`，
  仅明确选择 `Yes` 时使用 `~/.codex-local/bin/codex` 订做版。
- 修改原因：此前解析器会无条件优先订做版，无法让不同 Profile 稳定选择官方 CLI，
  也会使 PATH 中的官方更新对 ApiCodex 启动路径不生效。
- 安全说明：迁移只增加非敏感布尔元数据，不读取或复制 API Key；真实
  `profiles.json` 与 `C:\tools` 运行模块覆盖前均已创建时间戳快照，显式
  `APICODEX_CODEX_EXE` 诊断覆盖继续保持最高优先级。
- 验证情况：本机 9 个 Profile 均读回 `useCustomCodexCli=false`，部署后的
  `--cus` 默认 No 路径解析到官方 `codex-cli 0.153.0`；聚焦测试 52 项、完整
  `unittest` 211 项通过（12 项按环境跳过），`py_compile`、`git diff --check`
  与 14 个部署模块 SHA-256 校验通过。当前环境未安装 `pytest`。

### 2026-09-03：恢复本机 ApiCodex 默认上下文配置

- 修改简介：移除 `tiantiansub2api` Profile 中显式的 512k 上下文窗口与 456k
  自动压缩阈值覆盖，恢复使用模型目录提供的 272k 上下文及 Codex 默认压缩策略。
- 修改原因：本机临时放大的上下文配置不再需要，按用户要求恢复模型默认值。
- 验证情况：读取配置确认两个覆盖字段已移除，模型目录中 `gpt-5.6-sol` 的
  `context_window` 与 `max_context_window` 均为 272000，并通过 Codex 模型探测复核。

### 2026-08-27：macOS ApiClaude 钥匙串免重复授权

- 修改简介：macOS 凭据新增免交互 v2 Keychain service，同一登录用户会话内不再按
  可变的 Python 可执行文件身份重复弹窗；旧 v1 条目首次使用时读回并复制到 v2，
  精确读回校验后删除旧副本；双版本值冲突时拒绝静默选择。SecureStore 增加
  进程内缓存，ApiClaude 节点列表不再为了脱敏展示而读取 Token。
- 修改原因：本机 `uv Python` 更新后代码身份变化，macOS 会重新要求授权；无参数
  ApiClaude 又在节点列表和实际启动阶段各读取一次，导致同次加载连续输入两次密码。
- 安全说明：Token 仍只存于登录钥匙串且不进入命令行或明文文件；v2 放宽为当前登录
  用户会话内免确认访问，以匹配个人 Mac 的明确使用需求。旧 v1 条目暂留作回退。
- 验证情况：ApiClaude CLI 17 项、macOS 路由 7 项与真实 Keychain 新增/更新/读取/
  删除 2 项通过；新增回归覆盖迁移读回校验、同值旧副本清理与异值冲突拒绝。
  本机 `qiandao`、`anyrouter` 已迁移并分别在约 0.12/0.08 秒内无弹窗
  启动，节点列表无弹窗。`muyuan` 无活动会话，保留首次使用时的一次惰性迁移。
  全量 `unittest` 199 项中 29 失败 / 4 错误 / 14 跳过，均为既有临时目录边界、
  Windows 平台假设或 FastAPI 缺失；`pytest` 未安装。中止测试遗留的 1 个随机
  `apiagent-test:` 钥匙串条目已精确删除；验证 v2 可用后，`qiandao`、`anyrouter`
  的旧 v1 副本亦已删除，v2 生产凭据保持可用。

### 2026-08-25：ApiClaude 完全权限快捷参数

- 修改简介：新增 `apiclaude --yolo`，启动 Claude Code 时将其展开为
  `--permission-mode bypassPermissions`，并补充帮助、README 与 CLI 回归测试。
- 修改原因：让 ApiClaude 与现有 `apicodex --yolo` 保持一致的简便调用方式。
- 验证情况：ApiClaude CLI 聚焦测试 17 项通过，`py_compile`、`git diff --check`
  与已安装全局入口的帮助检查通过。全量 `unittest` 运行 195 项，其中本次新增
  用例通过；其余 27 个失败和 23 个错误来自既有 macOS/Windows 平台假设、
  Python 3.9 缺少新版标准库参数及 FastAPI 未安装。

### 2026-08-25：macOS 凭据存储与新版 CLI 启动修复

- 修改简介：`SecureStore` 新增 macOS 登录钥匙串后端，通过 Security
  framework 在进程内完成凭据的新增、更新、读取和删除；Windows DPAPI
  与现有凭据迁移格式保持不变，并补充 macOS 路由与参数校验回归测试。
- 修改原因：macOS 安装路径会在首次读取 ApiCodex/ApiClaude 配置时
  触发明文凭据迁移，原实现却仅支持 Windows DPAPI，导致两个 CLI 启动崩溃。
- 安全说明：密钥直接经 Security framework 写入当前用户钥匙串，不进入
  子进程命令行或明文文件；迁移仍在读回验证成功后才清理旧凭据。
- 测试隔离：新增 `tests/support.py` 的 `KeychainIsolationMixin`，在 macOS 上把
  `SecureStore` 的钥匙串调用替换为内存假实现，并应用到 6 个会写入凭据的测试类。
  macOS 后端的 service 名由 store root 派生，临时目录每次运行都不同，若不隔离
  会在开发者登录钥匙串里按次累积无法读回的 generic password。真实后端改由
  `MacOSKeychainBackendTests` 覆盖，用 `addCleanup` 保证断言失败也会清理。
- 验证情况：`tests/test_secure_store.py` 9 项（6 通过 + 3 项 Windows 用例按
  平台跳过），含真实 Keychain 新增/更新/读取/删除闭环；从仓库外调用已安装
  `apicodex` / `apiclaude` 的列表和版本链路均通过，迁移后明文字段、旧
  `auth.json` 密钥与不可读凭据引用均为 0。全量 `unittest` 195 项，钥匙串条目
  净增 0；与 `origin/main` 逐用例比对无回归，坏项由 64 项降至 50 项。
  `pytest` 因本机未安装未运行；剩余失败来自既有 Python 3.9 标准库参数缺失、
  Windows 专用用例与 FastAPI 未安装。
### 2026-08-07：ApiCodex 认证缓存自动自愈与终端临时认证

- 修改简介：终端启动使用 `ephemeral` 认证并由 DPAPI SecureStore 经环境注入 API Key；Desktop 遇到明确解密失败时自动归档旧缓存并通过 stdin 重建。
- 修改原因：多个隔离 Profile 的加密文件仍存在，但 Windows 凭据库中按 `CODEX_HOME` 绑定的配套密码已失配。
- 安全说明：旧缓存只改名归档；API Key 不进入命令行或明文文件，普通 `~/.codex` 账号态保持隔离。
- 验证情况：新增可恢复归档、自动重建及终端临时认证测试，并逐个验证本机 Profile。

### 2026-08-07：ApiCodex 固定优先使用本地自定义 Codex CLI

- 修改简介：ApiCodex 启动、API Key keyring 同步及内置模型目录探测统一通过同一
  解析器选择 Codex CLI；优先读取 `APICODEX_CODEX_EXE` 显式覆盖，其次使用
  `~/.codex-local/bin/codex.exe`，最后才回退 PATH。
- 修改原因：官方 Codex Desktop 的 `codex.exe` 在 PATH 中排在本地编译版本之前，
  导致 ApiCodex 未加载 `E:\新版codex工作区\cli美化改造` 编译安装的自定义状态栏。
- 验证情况：新增本地安装优先级与显式覆盖回归测试；认证、启动和模型目录聚焦测试、
  `py_compile` 与 `git diff --check` 通过，并验证本机解析到本地自定义 CLI。

### 2026-08-07：同步本机全局 ApiCodex 运行文件

- 修改简介：将当前仓库 14 个 Python 运行模块同步到 Windows npm 全局目录
  `C:\Users\神风默\AppData\Roaming\npm`，保留既有 `.cmd` 入口，并创建部署后
  时间戳快照；既有 2026-07-27/28 备份与 Git 历史继续可用于回滚。
- 修改原因：仓库 `git pull` 不会自动更新 PATH 中的 npm 部署副本，导致在
  其他目录执行 `apicodex --api-add` 时仍可能使用旧的动态模型目录逻辑。
- 验证情况：部署后 14 个文件与仓库 SHA-256 逐一一致；从仓库外显式调用
  全局 `apicodex.cmd --api-list --json` 退出码为 0 并读取 13 个 Profile，
  `--api-help` 显示新版模型发现说明，隔离目录探测返回 8 个 Codex 内置模型。

### 2026-08-06：动态模型目录保留 OpenAI 推理档位

- 修改简介：动态生成第三方模型目录时，将 `gpt-5*`、Codex 与 o 系列模型识别为
  OpenAI 推理模型，写入 low/medium/high/xhigh 可选档位；同时新增按 slug 合并
  Codex 内置官方模型元数据的能力，保留官方推理档位、上下文、图像和搜索能力。
- 修改原因：此前仅按 DeepSeek 等名称判断推理能力，导致聚合上游中的
  `gpt-5.6-sol` 被错误写成无推理档位、界面显示 `none`，且 `/model` 无法正常切换。
- 验证情况：新增回归测试覆盖 OpenAI 推理模型、普通聊天模型及官方元数据合并；
  内置目录探测使用临时隔离 `CODEX_HOME` 且不继承 API Key。全量测试
  188 项通过、3 项按集成环境跳过，`py_compile` 与
  `git diff --check` 通过。本机 `tiantiansub2api` 目录已按 Codex 内置目录修复，
  `gpt-5.6-sol` 恢复 low/medium/high/xhigh/max/ultra，`codex debug models`
  显示上下文 272k、图像及搜索能力均已恢复。

### 2026-08-05：修复 Windows 下视觉 MCP 的 UTF-8 握手失败

- 修改简介：`apicodex_vision` STDIO MCP 启动时显式将输入输出切换为 UTF-8，
  JSON-RPC 响应额外使用 ASCII 安全转义；生成的 MCP 配置同时注入
  `PYTHONIOENCODING=utf-8` 与 `PYTHONUTF8=1`。本机 Prism 配置和 `C:\tools`
  运行文件已同步，旧 `apiagent.py` 已留时间戳备份。
- 修改原因：Windows 管道继承本地代码页时，含中文状态说明的初始化响应不是合法
  UTF-8；Codex 丢弃该响应后，在必需 MCP 的默认 10 秒期限到达时报告握手超时。
- 验证情况：新增初始化帧 ASCII 安全与配置环境回归测试；故意设置 GBK 并关闭
  Python UTF-8 模式时，部署后的 MCP 约 195 ms 完成握手且中文说明正确还原；真实
  Prism `gpt-5.5` Codex 会话返回 `MCP_OK`，视觉 MCP 正常初始化且本轮未调用 Gemini。
  全量 `unittest` 运行 188 项通过、3 项按集成环境跳过，`py_compile` 与
  `git diff --check` 通过；当前环境未安装 `pytest`，因此未运行该入口。

### 2026-08-05：Gemini 视觉辅助改为主模型按需调用与哈希缓存

- 修改简介：Codex 视觉 Profile 新增本地 `apicodex_vision` STDIO MCP 工具；代理对
  图片计算 SHA-256、以内存句柄替代原图，主模型仅在现有视觉观察不足或用户明确要求
  重看时调用 Gemini。文字观察按图片哈希、关注点、模型与提示词版本持久缓存；最终
  答复按工具结果标注本轮 Gemini 调用、缓存复用或未调用状态。Claude 桥保留原有
  eager 兼容路径。
- 修改原因：Codex 会在后续纯文本轮次重放历史 `input_image`，旧代理因此反复调用
  Gemini 并消耗日限额；应把是否补充视觉信息的判断交给主模型，同时由确定性缓存
  阻止完全相同的识图请求重复计费。
- 安全说明：原始图片只登记在回环 worker 内存，不新增图片落盘副本；持久缓存仅保存
  Gemini 文字观察。MCP 命令行只含 Profile ID，控制令牌与 Gemini Key 继续仅从
  DPAPI SecureStore 读取；代理仍不向文本主模型转发原图。
- 验证情况：完整测试 166 项通过、2 项按集成环境跳过，`py_compile` 与
  `git diff --check` 通过。真实 Prism `gpt-5.5` 验证首次同图调用为
  `gemini_invoked=true/cache_hit=false`，第二次为
  `gemini_invoked=false/cache_hit=true`；纯文本轮次不调用并输出未调用状态。
  持久缓存经检查仅含文字观察，不含图片 data URL 或 Base64 数据。

### 2026-08-05：ApiCodex 按 Profile 配置 Gemini 视觉辅助

- 修改简介：新增 `apicodex vision setup/status/disable`，允许为指定 Codex API
  Profile 启用 `gemini-3.5-flash-lite` 视觉辅助；本地回环 Responses 代理只在请求
  含图片时调用 Gemini，将视觉描述替换回原请求后交给 DeepSeek、Prism 等主模型，
  纯文本请求保持透传。CLI、VS Code、Codex Desktop 与 Claude 桥启动路径均会按需
  拉起对应 Profile 的隔离 worker。
- 修改原因：DeepSeek 原生不接受多模态输入，Prism 当前上游关闭了多模态，需要在
  不改变其他 Profile、也不把完整对话交给辅助模型的前提下补充视觉理解能力。
- 安全说明：Gemini Key 与每 Profile 控制令牌只存入 DPAPI SecureStore，不进入
  JSON/TOML、命令行或日志；代理仅监听 `127.0.0.1`，校验原上游 Bearer Token，
  Gemini 请求设置 `store: false`，只提交当前用户提示和本轮内联图片。配置过程先做
  真实图片验证，写文件或凭据失败时回滚。
- 验证情况：单元测试覆盖 Gemini 请求契约、图片替换、纯文本透传、代理鉴权与路径、
  按 Profile 启停、无密钥命令行及配置失败回滚；完整测试 157 项通过、2 项按集成
  环境跳过，`py_compile` 与 `git diff --check` 通过。真实 Key 验证后，DeepSeek 图片
  辅助链路返回 HTTP 200 / completed；Prism `gpt-5.5` 的纯文本与图片辅助链路均返回
  HTTP 200 且无错误；两节点 worker 健康，代理 `/models` 鉴权请求均返回 HTTP 200。

### 2026-08-03：ApiCodex 动态模型目录默认项对齐

- 修改简介：动态生成 `models.json` 时，将用户在 `--api-add` 中选择的模型稳定
  排到目录首位并赋予 `priority = 1`，其余候选模型保持原发现顺序。
- 修改原因：此前目录优先级直接沿用上游 `/models` 返回顺序，导致 `config.toml`
  已选择 `DeepSeek-V4-Flash-0731`，但 Desktop 的后台标题任务仍使用目录默认
  `DeepSeek-V3`，失败后产生多次重试。
- 实例与验证：现有 `myxiaoji_sfm_qq` Profile 已同步为
  `DeepSeek-V4-Flash-0731` 唯一 `isDefault = true`；回归测试覆盖选择第二个模型后
  目录顺序和优先级同步更新。

### 2026-08-03：ApiCodex 通用第三方模型添加命令

- 修改简介：`apicodex --api-add` 改为引导式上游接入；输入 Profile 名称、
  OpenAI-compatible base URL 与隐藏 API Key 后，通过认证的 `GET /models` 拉取
  该令牌可用模型，过滤明显的非 Agent 模型并提供编号选择。候选模型会生成到隔离
  Profile 的 `models.json`，通过 `model_catalog_json` 进入后续 Codex 模型选择栏。
  原有显式参数与外部模型目录仍作为兼容路径保留。
- 修改原因：此前 DeepSeek 作为第九个供应商通过一次性配置迁入隔离目录，通用
  `--api-add` 仍要求用户预先知道模型 slug；对于 New API/Sub2API 聚合上游，应以
  实际令牌权限返回的模型清单为准，并允许在 Codex 内继续切换全部候选模型。
- 安全与兼容：API Key 仍仅由隐藏输入读取并写入 DPAPI SecureStore，不新增密钥
  命令行参数；模型查询只在内存中使用密钥，限制响应大小且不记录认证头。普通
  Codex `--model` 保持透传，配置继续使用 Responses wire API、`env_key` 和隔离
  `CODEX_HOME`。
- 实例与验证：第十个 `myxiaoji_sfm_qq` Profile 已从 Sub2API 实际发现 33 个模型，
  排除 FLUX 图像模型后导入 32 个，默认设为 `DeepSeek-V4-Flash-0731`；
  `codex debug models` 确认目标为 `visibility=list` / `supported_in_api=true`。
  对该模型的真实 `/v1/responses` 请求返回 HTTP 200。全量测试为 144 passed、
  2 skipped，`py_compile` 与 `git diff --check` 通过。

### 2026-08-03：清理两个误建 ApiCodex Profile

- 修改简介：移除 `myxiaji_sfm_qq` 与 `myxiaoji_gpt` 两个误建节点，清除对应
  凭据登记，并将各自 Profile 目录归档到 `~/.codex-api/archived-profiles`。
- 修改原因：两个节点名称录入有误，用户明确要求删除。
- 验证情况：重新读取 `apicodex --api-list --json`，确认两个节点均已不存在；
  两个归档目录均存在，其他 11 个 Profile 保持登记。

### 2026-07-31：LiteLLM 旧桥移出默认测试集

- 修改简介：将会真实启动 LiteLLM 的客户端断流用例迁入已有的
  `APICLAUDE_LITELLM_INTEGRATION=1` 可选集成测试类；默认单元测试仍保留
  LiteLLM 最低版本与错误路径验证，但不再要求本机安装该可选依赖。
- 修改原因：当前新建桥节点均使用 CPA，LiteLLM 只服务于旧节点兼容，不应让
  未安装可选依赖的日常全量测试产生错误。
- 验证情况：`python -m unittest discover -s tests -v` 运行 159 项，156 项
  通过、3 项可选集成测试跳过且无错误；迁移后的 LiteLLM 断流用例在默认环境
  明确跳过。Python 编译检查与 `git diff --check` 通过；当前环境未安装
  `pytest`，因此未运行该入口。

### 2026-07-31：ApiClaude 托管 WebSearch 优先与 zzzcoding Fable 节点

- 修改简介：`apiclaude-web` 的 `web_search` 改为优先通过节点回环
  认证转发器调用 Responses 托管搜索，仅实际返回 `web_search_call`
  时判定成功；上游不支持、静默忽略或连接失败时自动降级为
  Bing RSS。普通 Claude Code 桥与 Desktop 桥共用该 MCP。本机新增
  `codex-zzzcoding` 隔离节点，将 `gpt-5.6-sol` 映射为
  `claude-fable-5`，并部署当前仓库运行文件到 `C:\tools`。
- 修改原因：GPT Responses 上游支持 Codex 同款托管 `web_search`时，
  Claude Code 应优先获得结构化来源与更完整的联网能力；Prism 实测会
  对该工具返回普通消息，不能将 HTTP 200 误判为搜索成功，因此仍需
  保留无密钥 Bing 降级链路。
- 安全说明：上游 API Key 仍只从 DPAPI 进入内存转发器；搜索子通道
  使用独立随机回环令牌，仅经 Claude 子进程环境传递，不写入 MCP 配置、
  命令行、运行状态或日志。部署前备份旧文件，节点目录继续使用私有
  ACL，未读写普通 `~/.claude` 账号态。
- 验证情况：zzzcoding / `gpt-5.6-sol` 直连 Responses 真实产生
  `web_search_call`，经转发器搜索返回 25 个来源；Prism / `gpt-5.5`
  无搜索事件并正确降级。真实 Claude Code 中 zzzcoding Fable 调用 MCP
  后返回 `backend=hosted`，Prism Sonnet 5 返回 `backend=bing_rss`。聚焦
  24 项通过，CPA 二进制集成测试 1 项通过且无 `ResourceWarning`；全量
  `unittest` 运行 159 项，156 项通过、2 项按集成环境跳过，唯一错误仍为
  本机未安装可选 LiteLLM 的旧桥测试。`py_compile`、`git diff --check`、
  部署 SHA-256、Fable 目录映射、回环端口、私有 ACL 和无凭据日志均通过。

### 2026-07-31：Codex ↔ Claude Code 双向会话迁移

- 修改简介：将此前一次性的 Claude Fable 5 故障会话恢复固化到现有会话迁移
  流程；新增 Claude Code 会话发现、安全快照与可续聊 transcript 物化，Web 面板
  可在 Codex 账号态、任意 ApiCodex Profile 和已添加的 Claude 节点之间选择来源
  与目标，覆盖 Codex→Codex、Claude→Codex、Codex→Claude 和 Claude→Claude。
  每次迁移均生成独立会话 ID，Claude 目标额外返回可直接使用的 `--resume` 命令。
- 修改原因：Claude Code 上游 API 中断后不应再依赖手工查找、转换会话 ID；
  同一套本机安全迁移入口也应支持将 Codex 可见上下文交给 Claude Code 继续处理。
- 安全说明：源会话保持不变；跨运行时仅迁移可见用户/助手消息与用户图片，清除
  隐藏推理、签名、密文、凭据、用量及不可移植的原始工具协议。目标目录做边界
  校验，Claude transcript 以原子方式安装并审计父链，Codex 继续只经 app-server
  创建线程，不直接修改数据库。
- 验证情况：新增转换器、服务与 Web 安全回归，聚焦 14 项通过；全量
  `unittest` 运行 154 项，151 项通过、2 项按集成环境跳过，唯一错误仍为本机
  未安装可选 LiteLLM 的旧桥兼容测试。真实 Codex→Claude 生成的新会话已被
  Claude CLI `--resume` 接受（Prism 上游在长上下文续答时超时），随后
  Claude→Codex 反向克隆并由 Codex app-server 读回完整可见历史。浏览器以本机
  真实配置确认 Claude 来源、Codex/Claude 目标和“待继续”状态均正确，控制台
  无 warning/error；`py_compile`、前端语法检查与聚焦测试通过。

### 2026-07-31：本机 ApiClaude Desktop、Prism 原生多模型与联网工具

- 修改简介：将 Windows PATH 中 `C:\tools` 的旧版启动器替换为当前仓库版本，
  安装 Anthropic 官方 Claude Desktop MSIX `1.24012.9.0` 与固定版
  CLIProxyAPI `7.2.101`，并从现有 Codex Profile 建立 `codex-muyuan` 和
  `codex-prism` 两个隔离 Desktop 桥节点。CPA 与 Desktop 配置新增可重复的
  `--desktop-model` 原名映射，Prism 节点加入 `claude-sonnet-5`、
  `claude-sonnet-4-6` 和 `claude-haiku-4-5`，同时保留 GPT 兼容路由。Desktop
  Code 再使用节点级 `CLAUDE_CONFIG_DIR` 自动加载无密钥 `apiclaude-web` MCP，
  提供 Bing RSS 搜索和 Open-Meteo 天气；认证转发器兼容还原 Prism 缩短的唯一
  MCP 工具名，并将 CPA 工具结果块规范化为 Responses 字符串。
- 修改原因：本机原启动器尚不支持 `--desktop` 生命周期命令，且当前用户未注册
  Claude Desktop 包、没有可用 CPA 二进制，无法使用仓库已有的多实例桥接能力；
  Prism 又已提供可经 Responses 调用的原生 Claude 模型，需要让同一隔离窗口按
  Sonnet/Haiku 家族显示并选择这些上游模型，而不是固定映射到单个 GPT 模型。
  Claude Code 对 `gateway` 供应方明确禁用内置 WebSearch，且 Prism 会缩短 MCP
  调用名、CPA 会输出块数组，需在不修改签名程序的前提下补齐本地联网和工具循环。
- 安全说明：旧程序与节点配置均先做可恢复备份；上游凭据继续只从 DPAPI 进入
  内存认证转发器，节点目录 ACL 仅允许当前用户、SYSTEM 和管理员，网关只监听
  `127.0.0.1`；联网 MCP 不保存凭据，节点配置不读取普通 `~/.claude` 账号态，
  部署和验证输出未包含本地令牌或上游密钥。
- 验证情况：部署文件与仓库 SHA-256 一致且 `py_compile`、`git diff --check`
  通过；本次新增 11 项联网/协议兼容测试全部通过。全量 `unittest` 共运行 151 项，
  148 项通过、2 项按集成环境跳过，唯一错误仍是本机未安装可选 LiteLLM 的旧桥
  兼容测试；`pytest` 同样未安装。三个 Prism 模型经上游 Responses 与本地 Messages
  网关均保持模型名并返回 HTTP 200；部署后的 Sonnet 5 分别真实调用 `get_weather`
  与 `web_search`，均在两轮内完成，天气结果为 2026-08-01 上海
  39.5/29.2°C、最大降雨概率 80%。进程、回环端口、私有 ACL 和无凭据日志均通过。

### 2026-07-28：Claude Desktop 按节点隔离多实例与无感生命周期

- 修改简介：`apiclaude --desktop [--api-profile NODE]` 改为隐藏 worker 管理，
  每节点使用独立 `CLAUDE_USER_DATA_DIR`、动态回环端口、Desktop 配置和运行状态；
  新增状态、停止、前台诊断命令。worker 等待真实主窗口后才就绪，并在关闭动作将
  Claude 隐藏到托盘时识别主窗口持续消失，自动退出所属 Desktop 和 CPA 进程。
- 修改原因：需要达到与 `apicodex --desktop` 一致的选择上游即打开隔离窗口体验，
  支持多个 GPT Profile 并行使用，同时不保留桥接控制台或要求手工维护网关进程。
- 安全说明：上游密钥仍只从 DPAPI 进入内存认证转发器；每节点本地令牌彼此独立，
  Desktop 目录使用仅当前用户、SYSTEM 和管理员可访问的非继承 ACL。worker 命令行、
  环境和日志不含上游凭据，端口只监听回环地址，运行状态不记录令牌。
- 验证情况：官方 MSIX `1.24012.9.0` 包状态为 `Ok`；真实并行启动
  `codex-muyuan / gpt-5.6-sol` 与 `codex-prism / gpt-5.5`，确认端口、PID、令牌、
  用户数据和会话目录均分离，交叉令牌双向返回 401。使用指定问句时 prism 返回
  HTTP 200，muyuan 由真实上游报告 default 组暂无可用通道（HTTP 503）；停止前者
  不影响后者。修复 Claude 关闭到托盘后，模拟右上角关闭在 4.2 秒内清除窗口、
  worker、CPA、监听端口和运行状态。聚焦测试 39 项、全量测试 138 项通过，2 项
  按集成环境跳过，`py_compile` 与 `git diff --check` 通过。

### 2026-07-28：ApiCodex 全 Profile 会话迁移面板

- 修改简介：在既有 Web 管理器中新增会话迁移视图和服务接口，账号态及所有已添加
  的 ApiCodex Profile 均可作为来源或目标；支持真实会话检索、固定安全策略、
  目标模型摘要、EFS 共享池记录和单次创建独立会话副本。提取 `codex_share_cli`
  公共服务函数，前端不直接接触 rollout 路径或凭据。
- 修改原因：日常手工让 AI 查找会话 ID 并调用共享池流程耗费上下文，且目标不应
  固定为 `muyuan`；需要一个可发现、可选择、可重复使用的一键标准流程，同时只
  展示项目当前确实支持的功能。
- 安全说明：复用既有清洗、不可变版本、EFS/ACL 和目标 app-server 克隆流程；
  源会话保持不变，目标生成新线程 ID，目标自动排除来源，接口仅返回非敏感元数据。
- 验证情况：服务测试覆盖账号态与任意 Profile 双向发现、安全列表和独立克隆；
  Web 安全测试覆盖接口无凭据泄漏及真实控件。浏览器以 1514×1017 视口连接本机
  真实配置验收，完成 Profile→账号态、账号态→指定 Profile 的选择流程，迁移按钮
  状态与摘要同步，控制台无 warning/error；聚焦测试 11 项、全量测试 132 项通过，
  2 项按集成环境跳过，视觉对照和迭代记录见 `design-qa.md`。

### 2026-07-28：Claude Desktop 3P 接入 Codex Profile 原型

- 修改简介：CPA 桥支持固定回环端口和稳定本地认证令牌；新增
  `apiclaude --desktop --api-profile NODE [--desktop-port PORT]` 持久桥命令及
  `desktop-token` 显式取令牌命令，并补充官方 Desktop 3P 配置说明。Desktop
  专用桥对外使用目录可识别的 `claude-fable-5` 路由，CPA 内部强制映射到节点的
  真实 GPT 模型；CLI 桥模型名不变，Desktop 显示名要求标明真实 GPT 上游。
- 修改原因：Claude Desktop 已正式开放无需 Anthropic 账号登录的第三方推理网关，
  可复用现有 Codex Profile，让同一 GPT 上游同时体验 Claude Code 与 Desktop 外壳。
- 安全说明：本地网关令牌按节点随机生成并由 DPAPI 保存；上游 API Key 仍只在
  内存认证转发器中注入，不进入 CPA YAML、命令行或日志，桥仅监听回环地址。
- 验证情况：聚焦测试 23 项通过且测试前后真实配置哈希一致；CPA 集成 1 项通过、
  1 项旧 LiteLLM 路径跳过；全量测试 119 项通过、2 项按环境跳过，`py_compile`
  与 `git diff --check` 通过。使用指定问句经固定 `127.0.0.1:18765` 和真实
  `muyuan / gpt-5.6-sol` 验证返回 HTTP 200；同时发现节点旧 CPA 构建不识别禁图
  配置，已从干净 v7.2.101 tag 构建新版到 F 盘并在读回验证后切换节点引用；
  新版 Windows MSIX `1.24012.9.0` 的受限 AppUserModelID 启动回退亦有测试覆盖。
  针对 Desktop 拒绝非 Anthropic 目录路由的校验，新增 Fable 路由映射断言，并以
  `/v1/models` 确认只广告该别名；指定问句经别名真实请求再次返回 HTTP 200。

### 2026-07-27：共享会话兼容 Codex 延迟工具搜索记录

- 修改简介：共享池清洗器新增成对识别并保留 `tool_search_call` /
  `tool_search_output`，同时纳入调用与输出配对审计。
- 修改原因：当前 Codex Desktop 会话包含延迟工具发现记录，旧允许列表将其视为
  未知类型，导致安全发布在首个该记录处停止。
- 安全说明：仅新增两个已实测的记录类型；未知类型、孤立输出、隐藏推理、
  `encrypted_content` 与凭据清洗规则均保持不变。
- 验证情况：新增配对保留与 ID 清洗回归测试，先复现失败后修复；`py_compile`
  通过，全量测试 115 项通过、2 项按集成环境跳过。

### 2026-07-27：ApiCodex 共享池默认路径去除固定盘符

- 修改简介：移除 `E:\CodexConversationPool` 模块级硬编码；首次使用且尚无本地
  配置时改为 `%USERPROFILE%\CodexConversationPool`，`--pool` 与已保存路径仍
  保持优先。本机共享池已显式初始化到 `F:\CodexConversationPool`。
- 修改原因：原默认值来自另一台电脑，跨机器照搬会误用不存在或不应使用的 E 盘。
- 安全说明：误建的 E 盘共享池已移入回收站；F 盘池通过 EFS 与专属 ACL 验证，
  本地配置已写入并读回为 F 盘路径。
- 验证情况：新增默认路径跟随当前用户目录的回归测试；聚焦测试 23 项通过，
  `python -m py_compile` 通过，全量测试 114 项通过、2 项按集成环境跳过；
  `apicodex share doctor --api-profile muyuan` 确认池完整且克隆能力可用。

### 2026-07-27：GPT 桥节点限制 Claude API Skill 自动加载

- 修改简介：GPT 桥节点启动前无损合并隔离 `settings.json`，在用户未显式配置时
  将内置 `claude-api` Skill 设为 `user-invocable-only`；保留 `/claude-api`
  手动入口、既有设置及显式 Skill 选择，普通 Claude 节点不受影响。
- 修改原因：`gpt-5.6-sol` 在首轮模型身份问句中自动调用该 Skill，Claude Code
  2.1.220 将约 86 万字符的整套 API 参考注入消息，使一次问答从约 26k 跳至
  234.1k/200k；依赖不同模型自行判断是否调用不够稳定。
- 验证情况：测试先复现缺失默认值，再验证写入并保留主题及其他 Skill 设置；
  `python -m py_compile` 通过，全量测试 112 项通过、2 项按集成环境跳过。使用指定
  问句完成真实 `muyuan / gpt-5.6-sol` 新会话验证，仅调用 WebSearch/WebFetch，
  `Skill` 调用为 0，最终上下文约 25.1k。

### 2026-07-27：CPA 桥 Windows 流式断流处理修复

- 修改简介：将 `ConnectionAbortedError` 纳入桥接器已知客户端断流类型，在 CPA
  认证转发、Anthropic 请求入口及 SSE 写流层统一静默收尾；真正的 HTTP、上游
  连接与协议转换错误仍沿用原有报告路径。
- 修改原因：CPA 关闭已完成或取消的本地流后，Windows 可能在转发器下一次
  `wfile.write()` 抛出 `[WinError 10053]`；此前只处理 `BrokenPipeError` /
  `ConnectionResetError`，导致正常断流向终端打印 traceback。
- 验证情况：新增确定性测试模拟 CPA 在转发器写流时中止 socket，先复现未捕获
  `ConnectionAbortedError`，修复后通过；桥接聚焦测试 8 项通过，
  `python -m py_compile` 通过，全量测试 113 项通过、2 项按集成环境跳过。

### 2026-07-27：Claude-Codex 桥切换为 CPA

- 修改简介：新建或更新 `apiclaude bridge` 节点时改用 CLIProxyAPI v7.2.101
  执行 Anthropic Messages → OpenAI Responses 转换，新增 `--cpa-exe` 与可选
  `--proxy-url`；既有无 `gateway` 字段节点继续走 LiteLLM，保持向后兼容。
- 修改原因：以更轻量且针对 Codex Responses 内建适配的 CPA 取代新节点的
  LiteLLM 路径，同时复用现有 apicodex URL、模型和 DPAPI 凭据。
- 安全说明：CPA 临时 YAML 只包含固定的非秘密本地占位值；真实上游 API Key
  从 SecureStore 读入后仅保存在进程内存，由回环认证转发器注入，不写配置、
  不进命令行或日志；CPA、转发器及临时目录均随 Claude 进程退出清理。
- 验证情况：先以测试锁定 CPA 参数、节点元数据与配置无密钥，再用官方
  v7.2.101 二进制和模拟 Responses 上游验证 `/v1/messages` 流式往返；聚焦测试
  8 项通过、1 项按 LiteLLM 环境跳过，全量 `python -m pytest tests/ -q` 为
  112 项通过、2 项按显式集成环境跳过。真实 `muyuan / gpt-5.6-sol` 使用指定
  问句返回退出码 0；首轮发现并通过 `disable-image-generation: true` 修复上游
  分组无图像权限的 403，文本与普通工具链路保留。当前版本已部署到 Windows
  全局 npm PATH 目录；`apiclaude --api-profile codex-muyuan --version` 确认
  `gateway=cpa`，旧安装已从 Git 对应 blob 恢复并保存在时间戳备份目录。

### 2026-07-27：Claude-Codex 桥接日志告警修复

- 修改简介：将桥接器最低 LiteLLM 版本收紧到 1.93.0，并在启动时拒绝已知有
  Responses 日志缺陷的旧版本；本机仅升级 LiteLLM 本体，保留现有 Python
  依赖版本。README 同步最低版本和故障说明。
- 修改原因：LiteLLM 1.83.3 会在成功请求后错误序列化 Responses usage，
  1.83.14 至 1.84.10 又会把完成事件错误校验为 AnthropicResponse，分别造成
  Pydantic 警告和未回收的异步日志异常，污染 Claude Code 界面。
- 验证情况：集成测试新增连续两轮工具流、目标 Pydantic 警告和 asyncio 后台
  异常断言；LiteLLM 1.93.0 下单测 6 项、集成测试 1 项通过，全量
  `python -m pytest tests/ -q` 为 111 项通过、1 项按环境变量跳过；真实
  `codex-muyuan / gpt-5.6-sol` 多轮请求退出码 0，终端无警告或 traceback。

### 2026-07-26：ApiClaude 引用 Codex Profile 的 GPT 桥接原型

- 修改简介：新增 `apiclaude bridge CODEX_PROFILE [--name/--model]`，将现有
  Codex API Profile 引用为隔离 Claude CLI 节点；节点运行期在 `127.0.0.1`
  启动短时 Anthropic Messages → OpenAI Responses 流式桥，并注入主模型、
  子代理模型及默认模型映射；VS Code 暂明确拒绝该实验节点。
- 修改原因：在不复制 Profile 凭据、不混用 Claude 账号态的前提下，让同一套
  GPT API 模型也能使用 Claude Code 的交互与工具外壳，便于并行体验两种客户端。
- 安全说明：桥节点只保存 Codex Profile ID 和模型名；上游密钥运行时从 DPAPI
  读取且仅留内存，本机桥使用每次启动随机令牌并只监听回环地址；实验性 beta、
  自适应 thinking 与归因头默认关闭。2026-07-27 补充透明的 Codex 兼容客户端
  标识，兼容会拒绝 LiteLLM 默认 User-Agent 的 Profile 网关，不冒充官方版本。
- 验证情况：新增 5 项单元测试及 1 项可选协议集成测试，覆盖无凭据复制、CLI
  路由、运行期环境隔离、VS Code 边界，以及工具调用的双向流式转换；集成测试
  1 项通过，全量 `python -m pytest tests/ -q` 为 110 项通过、1 项按环境变量
  跳过，`py_compile` 通过。真机建立 `codex-muyuan` 隔离节点并以
  `claude --version` 完成无模型调用启动冒烟；2026-07-27 进一步以真实
  `claude -p` 请求验证 `muyuan / gpt-5.6-sol` 返回 `OK`。

### 2026-07-26：ApiClaude 命令风格对齐 ApiCodex

- 修改简介：`apiclaude` 支持与 `apicodex` 完全一致的旗标命令（`--api-add/--setup`、
  `--api-list [--json]`、`--api-profile <name>`、`--api-remove`、
  `--vscode [--api-profile]`、`--up`、`--api-help`），解析逻辑镜像 `codex_main`；
  `--api-profile` 带来免交互指定节点启动能力；`--api-remove` 无名字时进入
  交互式列表选择；旧子命令全部保留为别名。
- 修改原因：用户日常以 apicodex 的旗标习惯操作，要求两工具仅差 `claude`/`codex`
  一词；同时补齐"指定节点直接启动"这一原本缺失的能力。
- 验证情况：新增 11 项 CLI 路由测试（JSON 契约、--api-profile 直启与透传、
  错误路径、别名路由、交互删除、裸参数透传）；调整 1 项旧测试适配 `--vscode`
  新语义（位置参数改经 `vscode` 子命令）。全量 `python -m pytest tests/ -q`
  105 项通过；真机 `--api-list`、`--api-profile ghost` 错误路径冒烟通过。

- 修改简介：接通 `apiclaude list --json` 非敏感元数据契约、`--vscode [NAME]`
  节点级 VS Code 用户目录与环境隔离、`--up` 官方更新命令及对应子命令别名；
  CLI/VS Code 启动会持久化 `lastUsedAt`，普通列表显示最近使用时间。
- 修改原因：完成 Fable 5 预留的 ApiClaude 阶段二骨架，使启动器与外部工具可以
  安全发现节点，并让 Claude 节点具备与 ApiCodex 对应的 VS Code 和更新入口。
- 安全说明：JSON 不读取或输出 token/凭据标识；VS Code 凭据仅经子进程环境传递，
  且清除父进程遗留的 Claude/API 环境；删除隔离节点改为归档成功后才删除登记与
  DPAPI 凭据，危险路径或归档失败会保留原状态。
- 验证情况：新增 7 项测试覆盖 JSON 无凭据泄漏与危险路径、CLI 路由、隔离/共用
  VS Code 环境、`lastUsedAt`、删除危险路径及归档失败保留状态；`python -m py_compile
  apiagent.py` 通过，完整 `python -m pytest tests/ -q` 共 94 项通过。
  2026-07-26 真机验收通过：5 个既有节点以共用模式正常列出且 JSON 契约无泄漏；
  临时隔离节点完成 添加→选择启动（`CLAUDE_CONFIG_DIR` 正确注入与建目录、
  `home`/`lastUsedAt` 持久化）→双向切换→删除归档→凭据清除 全链路，
  真实节点与 `current` 未受影响。注意：`add` 的 token 输入经 `getpass`
  读控制台而非 stdin，自动化调用需绕开（交互使用不受影响）。

### 2026-07-26：ApiClaude 节点隔离/共用双模式（阶段一）

- 修改简介：Claude 节点新增 `isolation` 字段与 `apiclaude mode NAME isolated|shared`
  切换命令；隔离节点以 `CLAUDE_CONFIG_DIR=~/.apiclaude/nodes/<slug>` 启动，
  新节点默认隔离、旧节点保持共用 `~/.claude`；`list`/`current` 显示模式；
  删除节点时归档隔离目录到 `~/.apiclaude/archived-nodes`；同名 slug 冲突自动
  追加摘要后缀。另为 `tests/` 补充 `__init__.py`，避免环境级 `PYTHONPATH` 中
  他项目的顶层 `tests` 包遮蔽本仓库测试导致收集失败。
- 修改原因：apiclaude 功能对齐 apicodex 的阶段一——此前所有节点共用 `~/.claude`，
  会话与配置互相污染；按协作决定做成隔离/共用可随时切换，切换不迁移不删除数据。
- 安全与验证：隔离目录路径经安全校验（拒绝绝对路径、`..`、符号链接逃逸与指向
  `~/.claude` 账号态）；token 仍仅经环境变量传递。新增 7 项单元测试覆盖共用回退、
  隔离注入与持久化、不安全路径拒绝、双向切换保留数据、slug 冲突、删除归档；
  全量 `python -m pytest tests/ -q` 87 项通过。

- 修改简介：新增 `CLAUDE.md`，收录项目概览、协作规则（改动必录、先测后交、
  向后兼容）、安全边界（凭据不落明文与命令行、不碰账号态、隐藏字符清洗、
  dry-run/确认）与代码风格；`AGENTS.md` 顶部加入指引，明确本文件为共享改动日志。
- 修改原因：apiclaude 将对齐 apicodex 的多项功能，工作由多个模型协作完成，
  需要统一的协作约定与共享记录入口。
- 验证情况：纯文档改动，无代码变更；已确认与现有条目格式一致。

### 2026-07-25：Codex Desktop 历史图片自愈

- 修改简介：新增 session 历史图片索引与安全恢复引擎，为 `apicodex` 接入显式修复命令、Desktop 启动前自动修复、账号与 API Profile 分流，并补充测试和使用文档。
- 修改原因：部分历史消息虽然仍在 session JSONL 中保存了图片数据，但对应的 Windows 临时文件已被清理，导致 Codex Desktop 持续显示图片加载状态；本次修改用于从本地 session 安全重建缺失文件。
- 验证情况：核心解析、安全边界、幂等性及 CLI 接入均有单元测试覆盖；提交前再次执行完整测试。

### 2026-07-25：ApiCodex 本机会话共享池

- 修改简介：新增 `apicodex share` 独立命令组、可移植会话清洗、EFS/专属 ACL 共享池、不可变版本对象、本地线程映射，以及通过目标 Codex app-server 创建独立线程的克隆流程。
- 修改原因：需要让账号与不同 API Profile 在不共用线程 ID、不复制隐藏加密推理、也不修改源会话的前提下，手动发布和接续同一份可见对话上下文。
- 验证情况：清洗、密文剔除、工具关联、compaction、篡改、路径、快进/分叉、dry-run、失败回滚及 CLI 均有测试；真实 EFS 池已建立，并保留跨 Profile 克隆用于 Desktop 验收。2026-07-26 修复了 `apicodex-portable` 模型占位符泄漏：池对象不再保存可被续聊误用的模型，克隆前按目标 Profile 临时物化 model/provider/cwd，并在登记映射前审计最终 rollout；旧会话和源会话均未修改或删除。

### 2026-07-26：统一启动器启停响应优化

- 修改简介：在 `E:\新版codex工作区\codex皮肤` 中让统一启动器先显示 Profile 列表、后台扫描状态，并将启动器明确确认的停止操作正常退出宽限期由 15 秒缩短为 5 秒。
- 修改原因：减少管理器初次打开和 Electron 残留子进程关闭时的等待感，同时保留脚本默认行为及跨 Profile 隔离。
- 安全与验证：结束残留进程前仍校验精确 Profile、官方可执行文件路径和进程身份；Windows 回归与 WPF 测试通过，发布版替换前后现有 ChatGPT 进程 ID 保持不变。

### 2026-07-26：ApiCodex 与 Dream Skin 统一托盘整合

- 修改简介：API Desktop 启动成功后按官方可执行文件和精确 `user-data-dir` 自动标记主窗口为 `ChatGPT (Profile名)`；Dream Skin WPF 启动器作为统一托盘与可视化控制面，保留原三栏皮肤功能。
- 修改原因：本机并行运行账号与多个 API Profile 时，官方窗口和托盘名称相同，难以识别和安全管理。
- 安全边界：不修改官方 Store 包、`app.asar`、签名、认证或会话；标题失败不阻断启动，托盘退出不关闭 ChatGPT，停止与聚焦只使用已验证实例归属。


### 2026-07-31：账号态 DeepSeek 覆盖回滚与 ApiCodex 隔离 Profile

- 修改简介：将账号端 `~/.codex/config.toml` 中误写入的 DeepSeek 默认模型、provider、模型目录覆盖项移除，恢复账号态默认模型为 `gpt-5.6-sol`；新增 `~/.codex-api` 下的 `deepseek` ApiCodex Profile，模型为 `deepseek-v4-flash`，上游为 `https://api.deepseek.com/`。
- 修改原因：DeepSeek 配置脚本直接写入账号态 `~/.codex`，导致账号端 Codex 被切到第三方 provider；需要把第三方上游迁移到 ApiCodex 隔离 Profile。
- 安全说明：DeepSeek 密钥仅从当前用户环境变量读取并写入 DPAPI `SecureStore`，Profile 文件只保存非敏感 base URL、模型和凭据 ID；账号态回滚前已创建时间戳备份。
- 验证情况：写入后读回账号态配置确认不再包含 `model_provider = "deepseek"`、`model_catalog_json` 或 `[model_providers.deepseek]`；读回 `profiles.json` 与 Profile `config.toml` 确认 `deepseek` Profile 存在，DPAPI 凭据可读取非空值。

### 2026-10-06：图片转接启动兼容 Codex TPS 全 Profile 采集

- 修改简介：图片运行时准备后，校验 TPS 显式标记、匹配的有效恢复记录及本机监听，将启动器刚重建的连接地址接回正在运行的采集器；普通 Profile 行为保留，异常使用固定英文提示，不输出配置值。
- 修改原因：用户要求一次采集全部 Profile；图片功能每次启动会生成本机转接地址，覆盖已接入的 TPS 地址，导致该 Profile 漏采。
- 验证情况：新增测试先复现 2 失败、1 通过，修复后 3 项全部通过；完整 pytest 395 passed、17 skipped；TPS 临时目录与真实本机监听集成通过，关闭后恢复上游并保留图片设置；Python 编译、git diff --check 通过。
- 安全说明：仅处理已明确开启采集的 API Profile 连接字段；不读取或更改认证文件，不新增凭据存储或模型请求，不下载依赖，不重启用户客户端。

### 2026-10-10：TPS 失效时恢复 API 连接，避免监控阻断启动

- 修改简介：普通 API Profile 与图片转接 Profile 都在客户端启动前核对 TPS 入口；有效恢复记录下，入口不可连接或已停止时还原登记的原 API/图片转接地址、移除该次标记并明确提示本次无实时审计。保留普通 API 的用户地址修改；不匹配或损坏的记录仍输出固定错误。
- 修改原因：用户要求账号登录只读统计、ApiCodex 保留实时审计，但采集器停止不能导致客户端一直连接拒绝或阻止启动。
- 验证情况：旧代码复现失效入口、旧 inactive 残留和用户地址被重接入的失败；专项 7 项通过，完整 pytest 399 passed、17 skipped，编译与 git diff --check 通过。真实 TPS 后台的 13 个 API 上游与本机登记一致，未发送模型请求。
- 安全说明：不操作账号登录配置、认证文件或密钥；沿用 API Profile 路由与图片运行时。备份与恢复由 TPS 侧完成，未重启用户客户端、下载依赖或提交推送。

### 2026-10-10：明确菜单 0 内所有账号使用只读审计

- 修改简介：README 明确 `[0] Account login` 内官方默认账号与独立账号均按账号登录处理；补充默认及独立账号 CLI/Desktop 回归检查，断言不进入 API 采集准备、不读取 API 密钥，独立账号配置字节不变且移除继承的 API 地址变量。
- 修改原因：用户明确 ApiCodex 的菜单 0 账号不得因为启动命令为 apicodex 而采用 API 实时采集。
- 验证情况：菜单基线 10 项通过，补充后 11 项通过；完整 pytest 400 passed、17 skipped、27.61 秒，编译与 git diff --check 通过。实机官方目录与所有两个账号目录均无连接覆盖和采集标记；13 个 API 入口仍正常。
- 安全说明：既有账号/API 启动分支已符合要求，本次仅补充说明与验证；未启动真实账号客户端、发送模型请求或改动认证。

### 2026-10-10：账号与 API 统一 TPS 日志只读，取消采集依赖

- 修改简介：API 启动不再保留 TPS 转发或检查采集端口。完整旧标记仅用于恢复登记的 API/图片路由及移除自身标记；缺失、失效或损坏的 TPS 记录不阻止启动。有效旧记录只辅助识别用户改过的本机地址，不采用其中的上游；用户直连修改保留。账号启动分支保留。
- 修改原因：用户要求账号与 API 均不经过 TPS 转发，监控未启动或关闭不得影响 Codex 使用。
- 验证情况：原专项 18 项通过后新增预期先复现 4 失败；修复后 TPS 兼容 9 项通过，完整 pytest 402 passed、17 skipped、28.93 秒，编译及 git diff --check 通过。TPS 侧 109 项通过，实机 13 个接管地址恢复、3 份账号配置不变，旧端口关闭；全局只读窗口启动前后 16 份配置哈希不变。
- 安全说明：原图片运行时路由保留，不检查或操作账号认证、密钥、会话数据库；未下载依赖、发送模型探测、重启用户 Codex 或提交推送。

### 2026-10-10：TPS 关闭验收并合并远端发布

- 修改简介：保存日志只读兼容修复，保留本地既有提交及远端 Mac CLI/Desktop/菜单栏支持；协作记录冲突保留双方内容。
- 修改原因：用户要求重开 AnyRouter Astra API 窗口、发送“你好”，确认 TPS 未启动时账号与 API 均可用，并推送远端。
- 验证情况：AnyRouter Astra、默认官方账号和实际菜单 0 的官方账号共三次请求均收到完整回复，各次请求前后配置哈希不变；15 份完整配置在重启前后不变，AnyRouter 普通启动同步 MCP/通知/项目及界面设置，请求地址不变。旧采集 inactive、端口无监听。完整 pytest 411 passed、38 skipped，编译与 diff 检查通过；合并后发布两个仓库 main。
- 安全说明：请求使用现有登录与 SecureStore，不打印或提交密钥；未退出当前官方账号主窗口，验证对话仅本机保存。

### 2026-10-14：修复具名账号浏览器代码加载

- 修改简介：插件缓存由根目录共享联接迁移为账号内真实目录；保留旧联接备份，后续同步保留本地缓存，并排除账号专属的 node_repl 生成配置。源码与 C:/tools 部署一致。
- 修改原因：Desktop 每次启动重写可信代码路径，原共享缓存的真实路径位于账号外，导致 Trusted RPC 依赖无法加载；单次追加路径会在下次启动失效。
- 验证情况：完整测试450 passed、38 skipped、263 subtests；两个账号各2863个文件逐项哈希一致，真实路径位于各自 home，重复迁移不移动本地缓存，配置合并保留账号 node_repl。重置内核后已能发现Chrome、Edge及内置浏览器。
- 边界：浏览器标签页通信仍报 nodeRepl.fetch request failed，扩展及本地通信注册检查通过。实测桌面/内核继承7897代理，但node_repl进程没有代理变量；直连DNS失败。等待作者批准临时TUN验证，尚未访问或修改Overleaf。未复制凭据或改网站权限，备份与部署清单见 C:/tools/backups/browser-local-cache-20261014。

### 2026-10-24 09:33:48 +08:00 · Codex / 未提供 / 未提供 · 接入方式未提供：修复 Windows CLI 更新入口

- 修改简介：Windows 更新从官方 releases.openai.com 下载独立安装器，下载失败时尝试 openai/codex 官方仓库；临时脚本以文件执行并清理，显式选择 latest，失败返回非零。源码 apiagent.py 已同步 C:/tools，README 与对应测试同步更新。
- 修改原因：原 chatgpt.com/codex/install.ps1 实测返回 404；保留现有官方独立安装目录与原有 CLI 选择规则，无需引入 npm 运行依赖。更新子进程清除继承的 Codex 账号/认证环境，保留终端代理。
- 验证情况（已验证）：PowerShell 主源成功、备用源成功、双源失败、安装失败 4 项真实脚本测试通过；专项 69 passed / 4 subtests，完整 pytest 461 passed / 38 skipped / 278 subtests；Python 3.10 语法与 diff check 通过。真实 apicodex --up 将 0.156.0 升至 0.164.0，再次更新退出码 0；普通 codex 和 ApiCodex 官方解析器均报告 0.164.0，current 联接指向新版本。
- 保存边界：改动前源码/部署入口及已有 README、AGENTS 修改保存在 C:/tools/backups/codex-upgrade-20261024；0.156.0 原官方包仍保留。未提交或推送；原有 delegate、skills、README、AGENTS 未提交内容保留。未主动关闭用户窗口、未修改认证或模型配置。
- 未关问题与下一步：本次修复与升级已完成，无待用户决定事项；后续仍使用 apicodex --up 更新官方 CLI。未来若两个官方来源都失效，按明确错误提示检查来源，避免改为第三方二进制。
