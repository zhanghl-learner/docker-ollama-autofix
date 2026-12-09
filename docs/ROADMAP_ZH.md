# AutoFix 开发路线图与发布准备

本文是 AutoFix 0.19.0 之后的统一路线图。功能优先级、评测目标和发布检查以本文为准；版本号是规划目标，不代表已经发布。

## 1. 项目定位

AutoFix 是一个本地优先、安全约束优先的代码修复工程原型与评测工具。它围绕一个有限但可验证的闭环工作：复现构建或测试失败，让本地模型提出受限行级编辑，在隔离环境运行真实门禁，只把通过结果交给开发者审查和应用。

核心价值不是替代开发者，而是把概率性的模型建议放进确定性的工程边界：

- 模型负责诊断和提出候选编辑；
- schema、路径、旧文本和破坏性规则负责静态约束；
- 构建矩阵和退出码负责验收；
- plan、报告、history 和 rollback 负责审计与恢复；
- evaluation 契约负责比较版本与模型，而不是依赖成功截图。

当前目标用户是希望在本地或离线环境处理可复现故障、并愿意审查 diff 的开发者和小团队。当前不是通用自主开发代理、依赖安装器、恶意代码强沙箱或无人值守生产修复服务。

## 2. 当前可证明的基线

| 维度 | 0.19.0 已有证据 | 尚不能据此声称 |
| --- | --- | --- |
| 自动回归 | Windows 本机 387 项收集（386 通过、1 项真实 Docker 集成按环境跳过）；Docker CI job 已接入真实 image identity 探测 | 覆盖更多平台和真实工具链组合 |
| 多语言闭环 | Python、Node.js、Go、C++、Java 的真实修复流程 | 对任意大型多语言仓库稳定成功 |
| Docker | Python 专用镜像下的离线、受限验证 | 容器是恶意项目的强安全沙箱 |
| 复杂评测 | 两个 synthetic 多文件边界用例，加 Python/Go/Rust 三个 commit-pinned 上游用例 | 五个样例代表实际总体成功率 |
| 模型比较 | `qwen3:0.6b` 为 0/2；`qwen2.5-coder:7b` 为 2/2 | 更大模型一定正确或没有回归 |
| 可恢复性 | preview、plan v4、apply、history、rollback、undo | 可以替代 Git 和人工审查 |

发布或简历表述必须区分自动测试、真实模型运行和合成环境错误测试。不得把“构建通过”扩写为“业务、安全或生产验证通过”。

## 3. 下一阶段总目标

下一阶段名称：**真实仓库安全接入与规模化评测**。

完成这一阶段后，项目应能在不覆盖开发者未提交工作的前提下，把修复放进可追踪的 Git 隔离环境；能批量运行一组版本固定的评测契约；能以机器可读报告回答“哪个模型、哪个版本、在哪些任务上成功或失败”。

优先级遵循三个原则：

1. 先保护用户工作，再扩展自动修改能力；
2. 先建立度量，再优化提示、上下文或模型路由；
3. 先保证失败可解释、可恢复，再追求更高通过率。

## 4. 里程碑

### 4.1 v0.20：Git 安全接入与 CI 契约

目标是让 AutoFix 可以安全进入真实仓库的日常工作流。

计划能力：

- 检测 Git 仓库、当前分支和脏工作区；默认不在存在未提交修改的原工作区直接 apply；
- 在临时 branch 或 `git worktree` 中执行模型修改和验证；
- 成功后输出 patch、变更摘要和可选 commit，不自动 push 或 merge；
- [x] 首个 CI 垂直切片定义 `ci-check` 稳定退出码与 JSON schema v1，区分通过、验证失败、环境错误、策略拒绝、配置错误和内部错误；
- [x] GitHub Actions 使用 `ci-check` 执行 pytest，并始终上传 JSON/JUnit 证据；不调用模型、应用 patch 或修改 Git；
- 报告记录基线 commit、工作树状态和最终 diff hash。

完成标准：

- 脏工作区测试证明原有未提交内容字节不变；
- worktree 成功、失败、取消和超时都能清理或留下明确可恢复信息；
- 本地 preview/apply 兼容行为不退化；
- CI 示例在干净克隆中完成单元测试和 fixture 基线验证；
- 新行为同步更新使用、架构、安全和 changelog 文档。

### 4.2 v0.21：聚合评测与多语言扩展

目标是从两个复杂案例升级为可比较的评测套件。

计划能力：

- [x] `autofix evaluate-suite` 以稳定顺序发现并批量执行 baseline 清单；
- [x] baseline 模式输出逐用例 JSON 和聚合 JSON/Markdown，并固定 schema v1；
- [x] 隔离执行批量模型 repair，并在相同契约上比较结果；
- [x] 指标包含通过率、首次通过率、平均尝试数、静态拒绝率、验证失败率、越界修改率、缺失必改文件率和耗时；
- Go、Rust、Java、C++ 分别增加跨文件业务故障和环境门禁；
- Python/Node 增加类型、异步、lint/format 或锁定依赖场景；
- 结果按 AutoFix 版本、模型名/digest、runner、工具链和契约 hash 分组。

完成标准：

- 至少覆盖五个生态，且每个主要生态不只包含算术替换；
- 套件包含成功、模型失败、静态拒绝和环境错误四类结果；
- 连续运行不会污染 fixture；
- 聚合报告不会丢弃失败用例，也不会混合契约已变化的分数；
- 发布文档提供完整复现命令和原始报告位置。

### 4.3 v0.22：安全加固与语义上下文

目标是在可度量的评测基础上提高真实仓库适应性，而不是通过放宽修改约束换取通过率。

计划能力：

- 可配置命令/路径策略和项目级信任声明；
- 非 root Docker 用户、资源上限和日志敏感信息脱敏；
- 从报错栈、import、符号和依赖关系选择上下文；
- 记录上下文选择依据，支持比较规则检索与语义检索；
- 在固定套件上做消融对比，确认上下文策略确实提高成功率或降低 token/延迟。

完成标准：安全门禁测试不减少；语义选择不能绕过路径策略；性能提升由固定契约的聚合评测证明。

### 4.4 v1.0 候选：受控团队试用

进入 1.0 候选前至少需要：

- 多平台 CI 和可复现发布包；
- 明确许可证、安全说明、支持矩阵和漏洞报告方式；
- 在若干非 fixture 仓库完成受控试用并记录失败类型；
- 稳定的配置、报告和 plan 兼容策略；
- 取消、超时、磁盘不足、Docker/Ollama 中断等故障恢复测试；
- 不依赖维护者本机隐含状态的安装与复现说明。

## 5. 暂缓事项

以下功能有扩展价值，但不应抢在 Git 隔离、聚合评测和安全策略之前：

- 自动 push、自动创建或合并 Pull Request；
- 多代理并行修改；
- 自动安装任意依赖；
- 大范围重构、创建/删除/重命名文件；
- Web 管理后台或多租户服务；
- 远端模型路由和云端源码上传；
- 仅为提高演示通过率而放宽测试保护或破坏性修改门禁。

## 6. 下一轮开发前检查清单

### 6.1 代码与测试

- [x] `python -m pytest -q`：Windows 当前 162 项通过；
- [x] `python -m compileall -q src tests`；
- [x] `autofix run . --docker --no-save`：两个步骤通过；Linux Docker 161 项通过、1 项 Windows-only 跳过；
- [x] 两个复杂 fixture 的 baseline evaluation 匹配预期失败；
- [x] 已保存 `qwen2.5-coder:7b` 的真实 evaluation 原始报告；报告位于 fixture 的 `.autofix/evaluations/`，默认不提交；
- [x] `git diff --check` 通过；当前只有 Windows 的 LF→CRLF 提示，无空白错误；
- [x] 已审核未跟踪文件和生成物；Java `.class` 已从版本控制移除并加入 `.gitignore`。

### 6.2 发布与仓库卫生

- [x] 0.19.0 源码、测试、fixture、CI 和文档已整理为统一发布提交；
- [x] 已添加 MIT License，并在 README 声明；
- [x] 已增加 Windows/Linux、Docker 自举和 wheel smoke test 的 CI workflow；README 徽章直接读取该 workflow 状态；
- [x] 已确认编译产物、模型和 `.autofix` 报告不会进入 Git；候选文件未发现明显密钥模式；
- [x] 已通过隔离 PEP 517 构建 wheel，并在临时虚拟环境验证版本和项目检测；
- [x] 已创建带说明的 `v0.19.0` tag，tag 指向完成上述验证的发布状态。

### 6.3 文档一致性

- [x] README、使用手册、架构、评测和验证报告采用统一定位；
- [x] 路线图明确适用边界、里程碑和完成定义；
- [x] 已复核当前版本号、相对链接、主要命令和验证输出；
- [x] 功能变更已同步更新 `CHANGELOG.md` 和受影响文档；
- [ ] 真实模型数字标注模型、日期、runner、工具链与 fixture 契约。

## 7. 建议的下一轮任务拆分

下一轮从 v0.20 的最小垂直切片开始：

1. [x] 定义只读 `GitWorkspaceStatus` / `GitChange` 数据模型和 direct-apply 策略；新增 `autofix git-status`，不修改 Git 或源码；
2. [x] 覆盖非 Git、干净 Git、tracked/untracked 脏工作区和 detached HEAD；CI 使用 `--require-clean` 验证干净检出契约；
3. [x] 在 preview/default-isolate 路径接入 detached worktree；基线、编辑和验证均不在原工作树运行，失败、异常和取消路径清理注册项；
4. [x] repair report v2 与 plan v4 记录仓库指纹、基线 commit、项目子路径和最终 diff SHA-256；v1–v3 继续兼容读取；
5. [x] 输出独立 patch 与原始字节 SHA-256；支持显式 `--commit` 创建只含验证文件的本地 commit，并保留 hooks 与人工确认边界；不自动 push 或 merge。

这一顺序能够先固定安全契约，再实现外部行为。前三项已经形成 Git 检测→门禁→隔离验证的垂直切片；实现没有通过自动 stash、清理或覆盖来处理脏工作区。每个步骤都必须保持现有测试和多语言 fixture 基线不退化。

第一切片已在 2026-10-28 完成本机验证：171 项测试、两个复杂 fixture 基线、源码编译和 wheel 内容检查通过；GitHub Actions 结果需在推送本次提交后单独记录，不能沿用上一次提交的绿色状态。

第二切片已在 2026-10-28 完成本机验证：180 项测试覆盖 worktree 成功、失败、脏/未提交基线拒绝、模型异常、`KeyboardInterrupt`、构建超时、子目录映射和验证后写回；两个复杂 fixture 基线及源码编译继续通过。新提交仍需由 GitHub Actions 在 Windows/Linux 上独立确认。

第三切片已在 2026-10-28 完成本机验证：189 项测试覆盖 plan v4 正常往返、Git SHA-1/SHA-256 object ID、HEAD/仓库/子路径漂移、脏工作区、diff 摘要篡改、unversioned 身份变化、规范化顺序和远端 URL 隐私；v1–v3 回归、复杂 fixture 基线及源码编译继续通过。

第四切片已在 2026-10-28 完成本机验证：199 项测试覆盖 patch 确定性顺序、拒绝覆盖、字节摘要、`git apply --check`、commit 精确 pathspec、并发内容/索引变化、意外文件阻断和 CLI 端到端提交；Python/Node 复杂 fixture 基线、源码编译、workflow YAML 与 wheel 内容检查继续通过。commit 前再次核对 provenance、目标 bytes 和完整 Git 变更集合，保留 hooks，并明确不执行 push/merge。

同日使用 `qwen2.5-coder:7b` 完成独立 Git 项目的真实闭环。首次重放暴露主工作区 LF 与 detached worktree CRLF 导致的 diff digest 漂移；安全门禁在写入前停止。修复换行归一化并加入强制 `core.autocrlf=true` 回归后，重新生成的 plan v4 成功应用，指定 patch 通过反向检查，本地 commit 仅修改一个目标源码文件且包含 `AutoFix-Diff-SHA256` trailer。

第五切片于 2026-10-29 完成首轮本机验证：新增 `ci-check` JSON envelope v1、六类保留退出码、严格 Git/clean 默认策略、原子结果文件和仓库内 JSON Schema；209 项测试覆盖通过、普通验证失败、缺工具环境错误、脏/非 Git 仓库拒绝、配置错误、显式非 Git 运行、内部异常及 stdout/文件一致性。GitHub Actions 已切换为通过该契约执行 pytest 并上传 JSON/JUnit，推送后的 Windows/Linux 结果仍需独立确认。

第六切片于 2026-10-29 进入 v0.21：新增 baseline-only `evaluate-suite`，确定性发现多级清单、跳过生成目录、完整保留失败/无效/执行异常/重复名称，并原子发布逐用例 JSON、聚合 JSON 与 Markdown。`autofix-evaluation-suite` v1 固定总数、错误分类、通过率、语言/难度分组、契约摘要和耗时。模型 repair 聚合仍明确属于下一切片，baseline 通过率不得表述为模型成功率。

第七切片继续 v0.21：`evaluate-suite --repair` 对每个匹配故障契约执行隔离模型修复，v2 报告记录模型、runner、尝试上限、首次通过率、平均尝试数、静态拒绝率、验证失败率和范围失败率。baseline v1 保持不变；模型 digest、工具链身份和跨版本排行榜仍属于后续工作。

第八切片完善失败可解释性：终端不再把普通验证失败显示为空 `Error`，逐用例 JSON 内嵌完整 repair 证据，Markdown 展开 diagnosis、diff、失败步骤和有界输出。证据来自内存结果，不在 fixture 下额外产生单用例报告；baseline v1 和 repair v2 外层字段保持兼容。

第九切片完善长任务交互：repair 状态机新增只读 progress event，套件附加用例序号，CLI 默认用 spinner 和持久里程碑展示模型等待、候选诊断、编辑位置与验证结果；汇总后直接输出成功修复的 verified diff。`--no-progress` 可关闭中间输出，`--json` 保持严格纯 JSON。

第十切片针对 diagnosis 正确但编辑语义无效的失败模式增强重试：反馈标记 persistent/new failures，要求检查失败输入对编辑位置的可达性，并明确禁止在已保证 predicate 的分支内增加等价内层条件；字节级重复候选触发更强纠偏指令和受控 0.25 温度。安全门禁与真实构建验收保持不变。

第十一切片进入 v0.22 语义上下文的最小垂直实现：构建输出直接引用文件优先，随后有界遍历 Python import、JavaScript/TypeScript 相对 import/require 与 C/C++ 本地 include，把经包重导出到达的生产实现排在无关回退源码之前。每轮 `ContextSelection` 同时进入模型提示、终端进度和 repair/evaluation JSON，记录原因与截断状态；项目边界、文件预算、测试只读和可编辑路径枚举保持独立门禁。下一步是在固定套件上增加上下文消融指标，而不是立即引入向量数据库。

第十二切片完成上下文消融度量：repair suite 升级为 JSON v3，在保留 v1/v2 schema 的同时新增 required-path recall、Top-5 recall、平均排名、累计文件/字符、截断和 fallback 指标，并同步终端与 Markdown。由此可以区分“必改文件没进入上下文”和“模型看见文件但修复失败”。下一阶段开始接入静态分析信号：先识别项目已经声明并安装的 Ruff、mypy、ESLint、Clippy 等命令，作为显式验证步骤运行，不自动安装依赖。属性测试随后采用隔离生成、先展示后验证的实验模式，不直接写入用户测试目录，也不以生成测试本身作为修复成功。

第十三切片实现声明式静态分析入口：`autofix analyze` 默认只读发现 Ruff、mypy、ESLint、Clippy，`--run` 才通过无 shell runner 执行已声明且本机可用的固定命令；缺失工具返回可操作状态但不自动安装。新增机器可读 JSON v1 schema、项目 `.venv` 路径处理、POSIX 执行权限检查和 CLI 回归。当前通过 `--step` 显式加入 repair，下一切片再设计 plan 绑定快捷选项和静态分析评测 fixture；属性测试继续排在其后。

第十四切片增加本机 `run/repair --with-static-analysis`：在原验证矩阵后严格追加全部项目声明的可用分析器，任一工具缺失即拒绝，重复 argv 去重，Docker 场景不根据主机状态猜测镜像能力。新增“编译通过、Ruff F401 失败”的固定样例，plan 保存展开后的步骤而不是动态发现规则。下一阶段进入隔离式属性测试候选协议：先限定 Python/Hypothesis 的预览、反例复现和双版本验证，不直接写入用户测试目录。

第十五切片实现 Python/Hypothesis 候选协议：默认只预览可执行源码，`--run` 才在两个临时副本中要求原始版本两次稳定失败、plan 修复版本两次通过、原验证矩阵继续通过。候选有 64 KiB/UTF-8/AST/`@given` 边界，不进入用户测试目录；plan 在执行前重新验证哈希和 provenance。新增 JSON v1 schema、固定 absolute-value 样例和失败 verdict 回归。下一阶段可以研究模型生成候选，但生成端只能产出待审文件，不能绕过本协议或把生成测试计作修复成功。

第十六切片实现本地模型候选生成：`property-generate` 只读取 plan 摘要及已审核修改的 before/after 文件，使用独立严格 JSON schema 取得 rationale/property/content；候选在落盘前通过既有 Hypothesis 结构检查和进程、网络、文件系统、动态执行静态拒绝，只能保存到 `.autofix/property-candidates/`，元数据固定为 `executed: false`。生成与 `property-check --run` 保持权限分离，下一阶段侧重把已确认候选转为人工审核的持久回归测试 patch，而不是自动写入测试树。

第十七切片实现 confirmed candidate 晋升：`property-promote` 重新验证报告完整 evidence、候选 SHA、plan diff/provenance、项目身份和新测试目标，输出 Git-compatible new-file patch 与 `applied: false` JSON；拒绝未确认/残缺报告、候选漂移、越界或非测试路径以及覆盖已有文件。命令不写测试树、不自动 apply/commit。下一阶段评估人工确认后的显式 apply 工作流及 CI artifact 集成，仍不允许默认写回。

第十八切片实现显式属性回归落地：`property-apply` 默认只预览，要求干净且已有 HEAD 的 Git 仓库、plan 修复内容逐字匹配当前生产文件，并重新校验 promotion→report→candidate→plan→patch 摘要链。只有 `--apply` 才独占创建新测试，随后执行新属性回归与 plan 原矩阵；失败或异常自动删除本轮文件，成功也不 commit/push。JSON v1 回执可直接作为 CI artifact。下一阶段侧重将该回执纳入 CI 契约示例与跨进程真实闭环，并评估对 JavaScript 属性测试的最小安全协议，不直接泛化模型写入权限。

第十九切片完成 CI 回执与真实进程闭环：`property-apply --output` 将 stdout 同构 JSON 发布到确定的非覆盖路径，完整临时文件经 `fsync` 后原子链接为最终 artifact，参数错误或发布失败保持测试树回滚。回归测试使用真实 Git 仓库、独立 CLI 子进程、真实 pytest 命令和离线 Hypothesis 最小 fixture 跑通两步验证，避免只由注入 runner 证明行为。CI 文档明确 promotion 必须先审核、普通 ci-check 与 property apply schema 分离，成功测试仍不自动提交。下一阶段先评估验证命令在真实工作树执行时的副作用隔离，再决定是否扩展 JavaScript fast-check 候选协议。

第二十切片把 property apply 验证迁入 detached worktree：候选测试、属性回归、plan 原矩阵及其全部构建副作用只发生在临时检出。清理成功后重新验证原仓库 HEAD/指纹/clean 状态和 promotion 证据才写回；写回后的 Git blocking changes 必须精确等于一个未跟踪目标测试，因 ignore 隐藏或并发额外修改均删除目标并停止。测试覆盖隔离副作用、并发用户文件、ignored 目标和 worktree 注册项清理。下一阶段可以基于同一隔离原语评估 JavaScript/fast-check，但必须先定义依赖可用性与候选静态边界。

第二十一切片实现 JavaScript/fast-check 最小差分协议：候选必须显式绑定 fast-check 与 node:test，并经过 64 KiB、具名 test、property/assert 和副作用能力门禁；执行只接受 package.json 已声明且本机安装的 fast-check，复制经过无符号链接、10,000 文件、64 MiB 限制的 dependencies 闭包，不运行包管理器或联网。Node baseline/fixed 双副本要求两次稳定失败、两次修复通过及 plan 原矩阵通过，JSON v1 独立于 Python schema。当前不开放模型生成、promotion 或写回；下一阶段先通过更多真实 fast-check 版本和嵌套依赖 fixture 验证兼容性，再决定是否增加 JavaScript 晋升协议。

第二十二切片加固 fast-check 依赖可重现性：解析器支持 requester 内嵌与项目顶层提升两种 Node 布局，保留每个包的原相对安装路径，递归处理必需 dependencies 和已安装 optionalDependencies，并继续拒绝越界名称、符号链接及超限闭包。JavaScript 报告升级为 JSON v2，为实际复制包记录 name/version/path/file count/bytes/manifest SHA-256，v1 schema 保留。真实 Node fixture 分别覆盖 hoisted 与 nested pure-rand，两种布局均完成稳定反例、修复通过和原矩阵验收。下一阶段可设计“confirmed JavaScript report→未应用 `.mjs` patch”的独立晋升协议，但仍不默认写回。

第二十三切片实现 JavaScript confirmed candidate 晋升：`property-js-promote` 只接受完整 v2 confirmed report，重新校验报告身份、候选 bytes、plan diff、两次 baseline/fixed evidence、原矩阵及当前依赖闭包，输出 Git-compatible `.js/.mjs` new-file patch 与 `applied: false` 元数据。默认目标采用 `tests/autofix_property_<sha>.test.mjs`，拒绝覆盖、越界和非测试路径；真实 patch 通过 `git apply --check`。当前不提供 JavaScript property apply，下一阶段先设计 detached-worktree 验证、依赖闭包复检和唯一写回门禁。

第二十四切片实现显式 JavaScript 属性回归落地：`property-js-apply` 默认只预览并重新认证 promotion→report→candidate→plan→dependency closure→patch 全链；`--apply` 要求已提交的干净修复，在 detached worktree 内复制已认证的离线最小依赖闭包，运行 promoted Node 回归与 plan 原矩阵。只有隔离清理、原仓库身份/clean 状态和证据二次复检全部通过才新增目标测试；写回后 Git blocking changes 必须恰好为一个可见 untracked 文件，否则删除。失败回执、确定输出路径和真实 CLI/Node/Git 闭环均纳入测试，且不安装依赖、不 commit/push。下一阶段优先把 Python/JavaScript 两套属性协议抽取为共享状态机与跨平台 CI 契约，减少安全逻辑重复，同时保持语言专用静态边界。

第二十五切片完成属性 apply 安全原语收敛：新增无模型、无 runner 的 `property_apply.py`，统一 reviewed plan 精确匹配、HEAD/仓库指纹/唯一 untracked 目标检查、默认回滚的独占文件创建，以及 fsync 后不可覆盖的 JSON 发布；Python 与 JavaScript 保留各自候选和 evidence 认证，但不再复制高权限写回代码。Windows/Linux CI 显式固定 Node 22，并单列真实 fast-check 差分及 JavaScript CLI/worktree 闭环。下一阶段应引入真实开源仓库的冻结基准清单和可比较趋势报告，优先量化可靠性而非继续扩大写权限。

第二十六切片建立冻结基准与趋势协议：`benchmark-verify` 要求清单完整覆盖所有 `autofix-eval.yml` 用例，记录 synthetic/upstream 来源、revision、license，并以有界无符号链接的源码树摘要阻止 fixture 静默漂移；`evaluation-trend` 仅在 mode 与 `relative_root → contract_sha256` 集合完全一致时比较有方向性的质量指标，可通过 `--fail-on-regression` 作为 CI 门禁。复杂边界套件先以两个 synthetic 用例验证协议，文档明确不得冒充真实上游样本。下一阶段将加入首批许可证审核、固定 commit 的 upstream fixture，并补齐模型/量化/运行环境身份，避免把运行条件差异误判为算法趋势。

第二十七切片加入首个真实上游冻结样本：`more-itertools` v11.2.1 的 `take()` 固定到完整 commit `4aeb4338ae1407d8da9723e86da99efeb446f719`，保留 MIT 许可证、最小提炼说明和独立故障注入记录，评测仍完全离线。repair suite 升级为 v4，自动从本地 Ollama `/api/tags` 绑定模型内容 digest、格式、模型族、参数规模和量化级别，并记录 Python/OS/架构；趋势比较拒绝模型、runner、尝试上限或运行身份不同的输入。下一阶段应增加第二个不同许可证/语言的上游样本、生成可版本化的历史基线，并研究容器镜像 digest 与编译器版本身份。

第二十八切片加入第二个真实上游冻结样本：Go 1.21.2 标准库 `strings.CutPrefix` 固定到完整 commit `26b5783b72376acd0386f78295e678b9a6bff30e`，保留 BSD-3-Clause 许可证、六项上游行为表和单一边界故障说明；CI 固定 Go 1.21.2 并独立复现该契约。repair suite 升级为 v5，按有效用例语言用无 shell、限时的版本命令记录 Node/Go/Rust/Java/C/C++ 工具链，趋势键同步强制一致。下一阶段应创建经真实模型运行和人工审核的版本化基线发布流程，并把 Docker image ID/digest 绑定到容器 runner 身份。

第二十九切片实现真实模型结果审核发布：`evaluation-publish` 默认只预览，重新验证冻结清单、case contract/元数据、suite v5、模型 digest、local 工具链、计数一致性和真实 proposal；失败 suite 需要 `--accept-failed`。显式发布还必须重复预览的 suite SHA-256，并以不可覆盖的 `<benchmark>/<release>.json` 输出隐私最小化证明，剔除绝对路径、日志、模型输出和源码 diff；原始 suite 继续作为私有 artifact。下一阶段应为 Docker runner 绑定 image ID/digest 和容器内工具链版本，再开放容器结果发布；随后可研究签名/来源证明，不能把普通 SHA 冒充数字签名。

第三十切片实现 Docker 评测身份闭环：repair suite 升级为 v6；CLI 在模型调用前用 `docker image inspect` 把配置标签解析为不可变 `sha256:` image ID，真实构建和容器内版本探测随后只使用该 ID。探测继续执行 `--pull never`、断网、只读根文件系统、降权和资源限制，并保存原引用、RepoDigest（若有）与套件语言对应的固定工具链命令。publication 升级为 v2，重新认证这些字段后允许 Docker 结果发布；历史 v5 local 仍兼容，`container-unresolved` 仍拒绝。Docker CI job 对真实构建镜像执行 identity/toolchain 集成测试。下一阶段研究可选的数字签名和 CI provenance：必须验证真实公钥/工作流身份与签名内容，不把普通摘要或 reviewer 字符串描述成认证身份。

第三十一切片实现 publication 的可选 Ed25519 授权层：`evaluation-sign` 要求重复已审核 publication SHA-256、显式 PEM 私钥和不可覆盖输出，签名覆盖域分离的规范声明而不只是文件摘要；`evaluation-verify-signature` 必须由调用者提供独立可信公钥，并验证原始字节、publication 身份、公钥指纹及全部已签元数据。签名/verification 各有严格 JSON schema，篡改 publication、release、signer 或换公钥均失败。该能力没有声称可信时间、证书链、吊销或 GitHub 工作流身份；下一阶段可以接入 GitHub artifact attestation/Sigstore OIDC 的验证侧，要求校验 subject digest、repository、workflow ref 与 issuer，且私钥签名和平台 provenance 保持两个独立信任域。

第三十二切片实现 GitHub artifact attestation 验证侧：`evaluation-verify-provenance` 要求调用者重复 publication SHA-256，并以 exact repository、signer workflow、source commit/ref、GitHub Actions OIDC issuer、SLSA v1 predicate、SHA-256 subject 和 hosted runner 策略调用官方 `gh` verifier。成功后再次解析 statement subject 摘要；在线模式从 API 取证明，离线模式强制 bundle 与 out-of-band trusted root 成对出现。不可覆盖回执只保存策略与摘要，不保存 token、路径、证书或 predicate；Ed25519 人工授权继续作为独立信任域。下一阶段应增加受保护的 tag/release workflow，在最小 `id-token: write` / `attestations: write` job 中对 publication 签发证明，再由无签发权限的独立 job 下载并用本命令验收。

第三十三切片实现受保护 publication provenance workflow：只接受从 Git tag 手动调度，要求 publication 已跟踪于固定结果目录、内部 release 等于文件名、无符号链接且重复 SHA-256 匹配。受 `evaluation-publication` Environment 约束的 `attest` job 独占 OIDC/attestation 写权限并使用 commit-pinned 官方 action；独立 `verify` job 只有 read 权限，通过 artifact ID 下载同一字节，绑定 repository、signer workflow、tag commit/ref 后生成验证回执。工作流契约测试锁定触发器、最小权限和 action pin。下一阶段可在验证成功后创建不可覆盖 GitHub Release asset，并再次核对 release asset digest 与 attested subject，仍不得上传私有 suite 或原始模型证据。

第三十四切片实现 Draft Release asset 字节绑定：新增 `evaluation-bind-release`，重新验证下载资产与 publication 完全相同，并把规范资产名、repository、tag/source ref、source commit、signer workflow 和 provenance receipt 摘要写入不可覆盖 JSON v1。workflow 第三 job 没有 OIDC/attestation 写权限，只在独立 Environment 批准后向预先存在的同 tag mutable Draft Release 空槽上传；不使用 `--clobber`，上传后重新下载并绑定，私有 suite/日志/diff 始终不上传。下一阶段可增加签名 release index 和单独审批的 draft→published 转换，明确处理多个资产、撤销公告和长期保留策略。

第三十五切片实现 Release Index v1：`evaluation-release-index` 重新认证 publication、provenance receipt 与 release binding 的完整摘要/身份链，生成确定性、不可覆盖、无本机路径的发布清单；独立索引签名/验证命令使用域分离 Ed25519 声明、重复审核 SHA 和外部可信公钥。GitHub workflow 只生成待审核 index，不接触私钥。下一阶段建立独立 draft→published workflow，要求可信公钥验证签名索引并确认 Release 资产集合完全匹配后才允许发布。

第三十六切片实现独立 Draft→Published 门禁：`evaluation-verify-publish-gate` 从外部可信公钥和人工复核的 index SHA 出发，重新验证 publication/index/signature 三个规范文件、repository/tag/source/workflow 身份、Ed25519 authorizer、下载字节和 Draft Release 精确资产集合。`evaluation-publish-release.yml` 只能从 tag 手动调度，受第三个 Environment 审批且仅有 `contents: write`；发布前复核 draft，发布后确认资产清单不变并保存前后状态。下一阶段扩展 Rust/Java/C++ 的固定 commit 上游用例，并建立经真实模型运行和人工审核的版本化 baseline。

第三十七切片加入 Rust `strsim` 0.11.1 Hamming 上游样本：以 crates.io 包内 `.cargo_vcs_info.json` 的完整 commit `76c5a900e6e12cfc605eee5ab6e36300384c8682` 绑定源码，保留 MIT 许可证、无依赖最小提炼、字符级多字节测试和单一 bytes/chars 故障注入。清单固定八文件树摘要，CI 固定 Rust 1.85.0 并执行 `cargo test --locked --offline`，本机无 Cargo 时不把静态门禁表述为真实 baseline。下一阶段增加 Java/C++ 上游样本，并在五案例语料上产生新的真实模型私有 suite 与人工审核 publication。

## 8. 文档维护规则

以后每轮迭代至少检查：

- CLI 行为变化：更新 `README.md` 与 `USAGE_ZH.md`；
- 状态机、安全边界或数据格式变化：更新 `ARCHITECTURE_ZH.md`；
- 指标、fixture 或模型结果变化：更新 `EVALUATION_ZH.md` 与 `MULTILANG_VALIDATION_ZH.md`；
- 版本可见变化：更新 `CHANGELOG.md`；
- 优先级或完成标准变化：只在本文件维护主版本，再从其他文档链接到这里。

文档中的能力必须能指向代码、测试或保存的真实验证结果；规划中的能力始终使用“计划”“目标”或未勾选状态，不与已实现功能混写。
