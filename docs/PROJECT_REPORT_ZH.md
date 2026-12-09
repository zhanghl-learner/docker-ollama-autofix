# AutoFix 项目整体汇报

> 文档日期：2026-12-04
>
> 当前版本：0.19.0
>
> 本轮起始基线：`306f601`
> 项目定位：Local-first、Safety-first 的自动化构建诊断与代码修复工具

## 1. 项目摘要

AutoFix 是一个面向真实软件仓库的本地优先代码修复 CLI。它自动识别项目构建系统，复现编译或测试失败，将经过边界控制的代码上下文交给本地 Ollama 模型，再把模型建议转换成精确的行级编辑。候选修改只有在隔离环境中通过真实构建、测试、静态分析或属性测试门禁后，才会成为可供人工审核和应用的 repair plan。

本项目并不把“大模型生成了代码”视为修复成功。它重点解决的是模型修复工程化过程中更困难的部分：

- 如何确认失败确实来自代码，而不是缺依赖、缺编译器或 Docker 环境异常；
- 如何限制模型能读取和修改的文件范围；
- 如何确保失败候选不会污染用户工作区；
- 如何用真实测试结果而不是模型自评决定是否接受修改；
- 如何保存可复核、可重放、可回滚的证据；
- 如何对模型效果进行可比较评测；
- 如何把评测结果绑定到模型、工具链、容器镜像、Git commit 和发布来源。

因此，AutoFix 更接近一个“受约束的自动修复执行与评测平台”，而不是通用聊天式编程助手。

## 2. 项目背景与问题定义

传统的 AI 代码修复流程通常是：把报错和源码发送给模型，得到一段修改建议，然后直接覆盖文件。这种方式存在五类问题：

1. **错误归因不可靠**：环境问题可能被误判为代码问题，导致模型随意修改业务代码。
2. **写入范围不可控**：模型可能修改测试、删除大量逻辑或改变无关文件。
3. **验证标准不完整**：只修复一个报错，却引入新的测试回归。
4. **执行过程不可审计**：无法回答模型看到了什么、改了哪里、为何接受该改动。
5. **结果不可比较**：模型、工具链、镜像或测试集变化后，成功率数字失去意义。

AutoFix 将这些问题拆解成检测、诊断、上下文、生成、静态校验、隔离验证、证据发布七个相互独立的工程边界。

## 3. 目标与非目标

### 3.1 项目目标

- 对可重复的编译、测试和部分运行时错误形成自动修复闭环；
- 默认使用本地 Ollama，降低代码外发和云端依赖；
- 让模型只负责提出候选修改，让确定性程序负责安全和验收；
- 支持 Python、JavaScript、Go、Rust、Java、C/C++ 等常见项目检测与验证；
- 支持本机和受限 Docker 两种执行模式；
- 提供 Git 隔离、精确 plan、patch、commit、rollback 和审计报告；
- 建立冻结评测、趋势比较、签名和来源证明体系。

### 3.2 明确的非目标

- 不把 AutoFix 定位为无人监督的通用自主程序员；
- 不承诺修复任意业务逻辑错误；
- 不把“构建通过”等同于业务正确、安全或生产可用；
- 不默认创建、删除或重命名生产文件；
- 不自动 push、merge 或发布 GitHub Release；
- 不在缺少测试和验收契约时猜测用户真实意图。

## 4. 当前能力概览

| 能力域 | 当前实现 |
| --- | --- |
| 项目检测 | Python、npm/pnpm/yarn、CMake、Maven、Gradle、Rust、Go |
| 验证命令 | 自动检测、项目配置、有序命令矩阵、CLI 临时覆盖 |
| 执行环境 | 本机无 shell 执行、受限 Docker、离线运行包 |
| 故障分类 | 依赖、编译器、JDK、Docker、Cargo 离线缓存等高置信环境错误 |
| 模型后端 | 本地 Ollama，绑定模型 digest、参数规模和量化信息 |
| 修改协议 | 结构化精确行编辑、原文匹配、路径边界和破坏性修改门禁 |
| Git 隔离 | clean HEAD 前置检查、detached worktree、并发变化复核 |
| 验收 | 编译、测试、静态分析、属性测试和自定义矩阵 |
| 结果应用 | preview、plan v4、独立 patch、显式 apply、本地精确 commit |
| 恢复 | repair history、rollback、undo、失败自动丢弃 |
| 评测 | 单用例、聚合 suite、冻结 benchmark、趋势回归门禁 |
| 发布证据 | publication、Ed25519、GitHub OIDC attestation、Release asset binding |
| 发布索引 | 确定性 Release Index、独立 Ed25519 签名与可信公钥验证 |
| 发布门禁 | 精确三资产集合、外部可信摘要/公钥、独立审批与最小 Release 写权限 |
| 自动化 | 稳定 CI JSON/退出码、Windows/Linux 测试、Docker 集成 job |

## 5. 总体架构

```mermaid
flowchart TB
    USER[开发者或 CI] --> CLI[Typer CLI]
    CLI --> CONFIG[全局配置与项目配置]
    CLI --> DETECT[项目和构建系统检测]
    CLI --> GIT[Git 状态与隔离策略]

    CONFIG --> PLAN_BUILD[BuildStep 验证矩阵]
    DETECT --> PLAN_BUILD
    GIT --> WORKTREE[Detached Git Worktree]
    GIT --> COPY[非 Git 临时副本]
    PLAN_BUILD --> EXECUTOR
    WORKTREE --> EXECUTOR[本机或 Docker 执行器]
    COPY --> EXECUTOR

    EXECUTOR --> RESULT[BuildResult]
    RESULT --> DIAG{环境故障分类}
    DIAG -->|环境问题| STOP[停止并输出诊断]
    DIAG -->|代码问题| CONTEXT[受限上下文选择]

    CONTEXT --> OLLAMA[本地 Ollama]
    OLLAMA --> PROPOSAL[结构化行编辑 Proposal]
    PROPOSAL --> POLICY[路径 原文 规模 测试保护门禁]
    POLICY --> VERIFY[隔离执行完整验证矩阵]
    VERIFY -->|失败| RETRY[累积失败证据后重试]
    RETRY --> OLLAMA
    VERIFY -->|通过| REPAIR_PLAN[Repair Plan v4]

    REPAIR_PLAN --> PREVIEW[人工预览]
    REPAIR_PLAN --> APPLY[确定性 Apply Plan]
    APPLY --> PATCH[Standalone Patch]
    APPLY --> COMMIT[可选本地 Commit]
    APPLY --> AUDIT[审计 报告 回滚]

    RESULT --> EVAL[评测与冻结基准]
    EVAL --> PUBLICATION[审核后的 Publication]
    PUBLICATION --> ED25519[Ed25519 授权]
    PUBLICATION --> ATTEST[GitHub OIDC Provenance]
    ATTEST --> RELEASE[Draft Release 字节绑定]
```

架构中的核心原则是：**生成能力与写入权限分离，模型判断与验收判断分离，签发权限与验证权限分离。**

## 6. 自动修复闭环

```mermaid
sequenceDiagram
    actor U as 用户
    participant C as AutoFix CLI
    participant G as Git Worktree
    participant B as Build Runner
    participant M as Ollama
    participant V as Patch Validator

    U->>C: autofix repair .
    C->>C: 检测项目与验证命令
    C->>C: 检查 clean HEAD 和仓库身份
    C->>G: 创建 detached worktree
    C->>B: 复现原始失败
    B-->>C: 退出码和失败输出
    C->>C: 区分环境故障与代码故障

    loop 有界尝试
        C->>C: 选择相关源码和失败上下文
        C->>M: 请求结构化行编辑
        M-->>C: diagnosis summary edits
        C->>V: 校验路径 原文 行号 修改规模
        V->>G: 仅在隔离副本应用候选
        C->>B: 执行完整验证矩阵
        alt 验证失败
            B-->>C: 新旧失败和真实 diff
            C->>C: 丢弃候选并累积证据
        else 验证通过
            B-->>C: 全部步骤通过
            C->>C: 生成 plan patch report
        end
    end

    C->>G: 清理临时 worktree
    C-->>U: 展示修改位置 diff 和验证证据
```

### 6.1 为什么先复现失败

AutoFix 要求基线命令真实失败，且评测用例还要求退出码、失败步骤和输出签名与契约匹配。这样可以防止把“依赖没有安装”“测试根本没有运行”误当成模型修复任务。

### 6.2 为什么使用 detached worktree

对于干净且已有 commit 的 Git 仓库，基线复现、模型修改和完整测试均在 detached worktree 中运行。失败候选、缓存和构建产物不会进入用户工作区。修复成功后，AutoFix 再次检查原仓库 HEAD、仓库指纹和工作区状态，避免验证期间的并发修改造成错误写回。

### 6.3 为什么采用精确行编辑

模型输出不是完整文件，而是包含文件、原始文本、替换文本、起始行和解释的结构化 proposal。验证器会检查：

- 文件是否在项目根和允许修改范围内；
- `old_text` 是否与当前文件精确匹配；
- 修改是否越过行级坐标；
- 是否删除超过安全阈值；
- 是否意外修改测试或未授权文件；
- diagnosis 是否与实际编辑和失败控制流一致。

这直接避免了早期小模型“只保留一行 import、删除原文件其余内容”的破坏性修复。

## 7. 核心实现说明

### 7.1 项目检测与构建矩阵

`detectors/project.py` 根据标志文件、配置和源码识别构建系统，并生成一个或多个 `BuildStep`。用户可以通过 `autofix.yml`、重复 `--step` 或 `--command` 明确验收命令。

所有命令使用 argv 直接执行，不通过 shell 拼接。执行结果统一保存为 `BuildResult`，包含命令、退出码、耗时、stdout、stderr 和超时状态。

### 7.2 环境故障门禁

`agent/diagnostics.py` 对高置信错误进行分类。例如：

- Python/Node 声明依赖缺失；
- 编译器、链接器或构建工具缺失；
- JDK 版本不兼容；
- Docker daemon、镜像或 CLI 不可用；
- Cargo 离线依赖缓存缺失。

被识别为环境问题时不会调用模型，从而避免用源码修改掩盖部署问题。

### 7.3 上下文选择

`agent/context.py` 从构建输出直接提到的文件开始，沿 Python import、JavaScript/TypeScript import 和 C/C++ include 做有界扩展，再使用项目源码 fallback。每个入选文件都记录：

- 相对路径；
- 入选原因；
- 是否为测试；
- 发送字符数；
- 是否发生截断。

repair suite 会计算 required-path recall、Top-5 recall、平均命中排名、字符规模和 fallback 比例，使“模型没看到正确文件”和“模型看到但没修对”能够分开分析。

### 7.4 Ollama 结构化协议

`agent/ollama.py` 使用 `/api/chat` 请求本地模型，并要求符合固定 JSON Schema 的诊断和编辑。重试不是简单重复：系统会加入持久失败、新失败、历史拒绝、重复候选和控制流可达性证据。

当模型连续给出完全相同的无效修改时，AutoFix 会拒绝 duplicate proposal，并明确要求改变编辑坐标或 corrected code。

### 7.5 Repair plan v4

验证通过后生成的 plan 不只是 diff，还绑定：

- 原文件 SHA-256；
- 修改后的规范化 diff SHA-256；
- Git 仓库指纹；
- baseline commit；
- 项目子路径；
- 实际通过的完整验证 argv；
- local/Docker runner 和资源策略；
- 每步超时。

`apply-plan` 不再次调用模型。任何文件、HEAD、仓库身份或策略漂移都会停止应用。

### 7.6 静态分析与属性测试

AutoFix 可以发现项目已经声明并安装的 Ruff、mypy、ESLint 和 Clippy。静态分析不会静默安装工具，也不会在工具缺失时假装通过。

属性测试采用差分协议：候选属性在原始版本上必须稳定失败，在修复版本上必须重复通过，并且原验证矩阵继续通过。Python 使用 Hypothesis，JavaScript 使用 fast-check。候选默认只预览；晋升和写回是不同命令，并继续在 detached worktree 验证。

### 7.7 审计、回滚与离线运行

每次运行和修复都会生成 JSON 报告。成功修复可以输出独立 unified patch；显式请求时可创建只包含已验证文件的本地 commit。rollback 会先核对当前内容与历史 diff，再备份和反向应用，避免覆盖后续人工修改。

offline bundle 可以打包 AutoFix wheelhouse、Docker image、Ollama GGUF/Modelfile 和配置，并在目标机器逐项验证 SHA-256 后安装。

## 8. 评测体系

### 8.1 为什么需要独立评测契约

普通测试通过只能说明当前代码符合当前测试。模型评测还需要确认：原始故障是否被正确复现、模型是否真的提交候选、修改是否命中必改文件、是否越界，以及运行环境是否可比较。

每个 `autofix-eval.yml` 声明：

- 语言和难度；
- 基线命令；
- 预期退出码和错误签名；
- 允许修改路径；
- 必须修改路径；
- 超时和用例身份。

### 8.2 冻结基准

当前复杂评测集包含五个 intermediate 用例：

| 用例 | 语言 | 来源 |
| --- | --- | --- |
| `python-order-service` | Python | 仓库内 synthetic fixture |
| `node-checkout-service` | JavaScript | 仓库内 synthetic fixture |
| `python-more-itertools-take` | Python | 固定 more-itertools commit，MIT |
| `go-stdlib-cutprefix` | Go | 固定 Go commit，BSD-3-Clause |
| `rust-strsim-hamming` | Rust | 固定 strsim 0.11.1 VCS commit，MIT |

`autofix-benchmark.yml` 保存来源、revision、许可证和完整源码树 SHA-256。`benchmark-verify` 会阻止用例静默变化。

### 8.3 可比较趋势

两次 suite 只有在以下身份一致时才能比较：

- mode 和 case contract 集合；
- 模型内容 digest、参数规模和量化；
- 最大尝试次数和 runner；
- Python、OS、架构；
- 相关语言工具链版本；
- Docker image ID 和容器内工具链。

这避免把“模型升级”“编译器变化”或“测试集变简单”误报成算法提升。

## 9. 评测发布与供应链证据

```mermaid
flowchart LR
    SUITE[私有 Suite JSON] --> REVIEW[人工审核]
    REVIEW --> PUB[隐私最小化 Publication]
    PUB --> HASH[精确字节 SHA-256]
    PUB --> SIGN[Ed25519 审核授权]
    PUB --> OIDC[GitHub OIDC Attestation]
    OIDC --> VERIFY[只读 Job 验证 Subject 和 Workflow]
    VERIFY --> DRAFT[上传既有 Draft Release]
    DRAFT --> DOWNLOAD[重新下载资产]
    DOWNLOAD --> BIND[Release Binding Receipt]
    BIND --> INDEX[Deterministic Release Index]
    INDEX --> INDEXSIG[Ed25519 Index Signature]
    INDEXSIG --> GATE[Exact Asset Publish Gate]
    GATE --> PUBLISHED[Published Release]

    KEY[独立可信公钥] --> SIGN
    ROOT[GitHub Sigstore Trust Root] --> VERIFY
```

证据被分成三个不同信任域：

1. **摘要**：证明文件字节是否发生变化，但不证明身份；
2. **Ed25519**：证明指定可信公钥批准了精确 publication，但不证明 GitHub workflow；
3. **GitHub OIDC Attestation**：证明 GitHub 验证的工作流身份对该 subject 作出 provenance 声明，但不证明模型结果正确或人工审核充分。

受保护工作流进一步拆分权限：

- `attest` job 独占 `id-token: write` 和 `attestations: write`；
- `verify` job 只有读取权限；
- `publish-release-asset` job 可以写既有 Draft Release，但不能签发 attestation；
- Release 资产不允许 `--clobber`，上传后必须重新下载并逐字节绑定。
- `publish` job 由独立 Environment 审批且只有 `contents: write`；它验证可信索引和精确资产集合后只改变 draft 状态，并确认资产清单未变化。

## 10. 安全设计与不变量

AutoFix 当前的重要安全不变量包括：

1. 模型不能直接决定候选是否成功；
2. 模型不能修改项目外路径；
3. Git repair 必须从干净、已提交的基线开始；
4. 失败候选不会留在原工作区；
5. apply 前必须重新验证文件 hash、HEAD 和仓库身份；
6. 提交只包含已验证的精确 pathspec；
7. AutoFix 不自动 push 或 merge；
8. 属性候选生成、执行、晋升和写回分权；
9. 私钥、公钥信任根、GitHub OIDC 是相互独立的信任来源；
10. 发布工件不可覆盖，Release 资产上传后必须下载复核。

## 11. 技术栈与代码组织

### 11.1 技术栈

| 分类 | 技术 |
| --- | --- |
| 主要语言 | Python 3.11+ |
| CLI | Typer、Rich |
| 模型通信 | Ollama HTTP API、HTTPX |
| 配置 | YAML、JSON |
| 加密 | Ed25519、cryptography |
| 隔离 | Git worktree、Docker |
| 测试 | pytest、Hypothesis、fast-check、真实 Git/Node 子进程 |
| CI/CD | GitHub Actions、Artifact Attestations |
| 打包 | setuptools、wheel、离线 wheelhouse |

### 11.2 主要目录

```text
src/autofix/
├── cli.py                       # CLI 命令和用户输出
├── config.py                    # 全局和项目配置
├── repository.py                # Git 状态、worktree 和 commit
├── static_analysis.py           # Ruff/mypy/ESLint/Clippy 发现
├── property_testing.py          # Python 属性测试协议
├── javascript_property.py       # JavaScript 属性测试协议
├── benchmark.py                 # 冻结基准与趋势比较
├── evaluation*.py               # 评测、发布、签名、来源和 Release 绑定
├── builders/                    # 本机与 Docker 执行器
├── detectors/                   # 项目检测
├── runtime/                     # doctor、offline-check 和 bundle
└── agent/
    ├── repair.py                # 修复状态机
    ├── context.py               # 上下文选择
    ├── ollama.py                # 模型协议
    ├── patches.py               # 行编辑安全校验
    ├── plans.py                 # plan v1-v4
    ├── artifacts.py             # patch 输出
    └── rollback.py              # 回滚
```

## 12. 当前工程规模与验证证据

截至本报告基线：

| 指标 | 数值 |
| --- | ---: |
| Python 模块 | 40 |
| 核心源码行数 | 约 14,000 |
| 测试文件 | 35 |
| 测试代码行数 | 约 7,700 |
| pytest 测试收集 | 387 |
| 最近本机结果 | 386 passed，1 skipped |
| JSON Schema | 28 |
| GitHub Actions 工作流 | 3 |
| 冻结复杂评测用例 | 5 |

唯一常规 skip 是需要显式开启并连接 Docker daemon 的真实 Docker 集成测试；CI 中存在独立 Docker job 构建受限镜像并运行该契约。

工程验证还包括：

- Windows 与 Linux CI；
- Python 3.11、Node 22、Go 1.21.2、Rust 1.85.0 固定工具链；
- wheel 构建与安装 smoke test；
- schema Draft 2020-12 校验；
- 真实临时 Git 仓库和 detached worktree；
- 真实 Node/fast-check 与 Python/Hypothesis 差分闭环；
- 冻结 fixture tree hash；
- Docker image ID 与容器工具链绑定；
- Ed25519 真密钥签名和篡改测试；
- GitHub provenance workflow 权限契约测试。

## 13. 项目价值

### 13.1 对真实开发的价值

- 自动完成“复现失败—定位相关代码—生成候选—执行测试—展示 diff”的重复工作；
- 适合拥有明确编译或测试门禁的中小型项目；
- 本地模型降低源码外发风险，并可在离线环境部署；
- plan 和 patch 适合接入代码评审，而不是强迫用户接受自动写回；
- 评测与来源体系使模型选择和版本迭代有客观证据。

### 13.2 作为工程项目的价值

项目覆盖的不只是模型 API 调用，还包括：

- CLI 产品设计与跨平台兼容；
- 进程执行、Docker 和 Git 隔离；
- 状态机、错误分类和恢复；
- Schema 驱动协议；
- 安全边界和负向测试；
- 多语言项目检测；
- 评测方法学；
- 密码学签名和软件供应链 provenance；
- CI/CD、打包和离线交付。

这些内容能够体现完整的软件工程、AI 工程和 DevSecOps 思维，而不仅是“调用大模型修代码”。

## 14. 建议的汇报演示流程

### 14.1 五分钟演示

1. 执行环境检查：

   ```powershell
   autofix doctor
   ```

2. 展示冻结基准没有漂移：

   ```powershell
   autofix benchmark-verify .\examples\complex-validation
   ```

3. 在故障样例中预览修复：

   ```powershell
   autofix repair .\examples\python-broken --docker --max-attempts 3
   ```

4. 重点展示终端中的 diagnosis、编辑行号、真实 diff 和验证进度；
5. 展示生成的 plan、patch 和 repair report；
6. 说明模型只提出候选，测试结果决定接受。

### 14.2 十五分钟演示

在五分钟版本基础上增加：

- `evaluate-suite --repair` 的聚合指标；
- plan 内容漂移后 `apply-plan` 拒绝；
- dirty Git workspace 前置拒绝；
- property candidate 在 baseline/fixed 上的差分证据；
- publication → signature → GitHub provenance → Release binding 的证据链。

### 14.3 汇报时应主动说明

- 当前成功率依赖模型规模、上下文命中率和项目测试质量；
- 冻结基准只有五个复杂用例，不能代表所有真实仓库；
- 该工具的优势是受控闭环和可审计性，不是声称模型能够修复一切。

## 15. 已知限制

- 单次调用只选择一个构建系统，尚未编排大型 polyglot monorepo 的多系统 DAG；
- 主要修改现有 UTF-8 文本文件，通用文件创建、删除和重命名仍受限；
- 上下文选择以规则和轻量依赖关系为主，尚无完整 AST/符号图索引；
- 小模型可能重复生成无效 proposal；
- 属性测试当前重点覆盖 Python/Hypothesis 和 JavaScript/fast-check；
- 真实上游冻结用例数量仍少，需要扩展 Java 和 C++；
- Docker 限制降低风险，但不能替代针对恶意构建脚本的虚拟机级沙箱；
- GitHub 发布流程要求人工配置 Environments、tag 和 Draft Release；
- 正式使用前仍需在真实仓库演练受保护 Environment、公钥变量、GitHub Release API 和人工审核交接；本机 workflow 契约测试不能替代现场验收；
- 没有测试契约的业务语义错误仍需要人工定义 expected behavior。

## 16. 后续迭代方向

### 近期

- 增加 Java、C++ 的真实上游冻结用例；
- 发布经人工审核的真实模型版本化 baseline；
- 对真实 GitHub 发布链执行一次带审计证据的端到端演练，并记录密钥轮换与撤销流程；
- 扩展静态分析器和环境诊断模式。

### 中期

- 引入 AST、符号图和测试到源码的语义关联；
- 支持多构建系统验证 DAG；
- 增加更强的密钥管理、可信时间和撤销公告；
- 对真实开源仓库开展更大规模模型对比评测。

### 长期

- 在受控团队环境中形成“失败工单—候选修复—代码评审—证据发布”的完整平台；
- 建立模型、上下文策略和验证策略的持续回归看板；
- 在不降低写入门禁的前提下扩展更多语言和修复类型。

## 17. 汇报结论

AutoFix 已经从最初的 Docker + Ollama 修复原型，演进为一个包含项目检测、环境诊断、本地模型、精确补丁、Git/Docker 隔离、静态分析、属性测试、冻结评测、数字签名和发布 provenance 的完整工程系统。

项目最重要的成果不是“让模型自动改代码”，而是建立了一套可回答以下问题的闭环：

- 为什么这是代码错误？
- 模型看到了哪些信息？
- 它具体改了哪一行？
- 为什么这个修改是安全的？
- 哪些真实命令证明它通过？
- 如何复现、比较、撤销和审核？
- 对外发布的结果来自哪个模型、环境、commit 和工作流？

这套边界让 AutoFix 具备继续扩展为真实开发工具和高质量简历项目的基础，同时也清楚保留了人工审核、测试契约和安全隔离的位置。

## 18. 相关文档

- [使用手册](USAGE_ZH.md)
- [实现原理与架构](ARCHITECTURE_ZH.md)
- [核心代码导读](CORE_CODE_WALKTHROUGH_ZH.md)
- [复杂项目评测](EVALUATION_ZH.md)
- [冻结基准与趋势](BENCHMARKING_ZH.md)
- [真实模型评测发布](EVALUATION_PUBLICATION_ZH.md)
- [Ed25519 签名](EVALUATION_SIGNATURE_ZH.md)
- [GitHub 来源与 Release 绑定](EVALUATION_PROVENANCE_ZH.md)
- [开发路线图](ROADMAP_ZH.md)
