# AutoFix 核心代码导读

本文按一次命令的调用路径解释代码。无需按文件名顺序阅读仓库。

## 1. 总览

```text
cli.py
 ├─ detectors/project.py      识别项目和 BuildStep
 ├─ config.py                 合并全局/项目配置
 ├─ builders/runner.py        本机执行
 ├─ builders/docker.py        Docker 执行
 ├─ repository.py             Git 身份、门禁和 worktree
 ├─ property_apply.py         属性回归共享写入与回执安全原语
 ├─ benchmark.py              冻结评测输入与 suite 趋势比较
 └─ agent/repair.py           修复状态机
     ├─ context.py            选择有限上下文
     ├─ ollama.py             模型协议
     ├─ patches.py            不可信提议→安全修改
     ├─ plans.py              plan v4 保存和重放
     ├─ artifacts.py          standalone patch
     └─ rollback.py           撤销
```

项目级静态分析发现位于 `static_analysis.py`。它不属于模型 agent：只读取已知配置，生成固定 `BuildStep` 并报告可用性；真正执行仍复用 `builders/runner.py`。

属性测试候选协议位于 `property_testing.py`。它先审核候选结构，再把候选和 plan 修改分别安装到两个临时副本，复用无 shell runner 形成“原始失败、修复通过、原矩阵通过”的差分证据。`promote_property_candidate()` 只生成未应用 patch；`apply_property_promotion()` 则要求修复已精确应用并提交，在显式请求后创建新测试、运行完整矩阵并在失败时回滚，始终不 commit/push。

`javascript_property.py` 是 fast-check 的独立最小切片：`inspect_javascript_property_candidate()` 固定候选文本边界，`_resolve_installed_package()` 按 nested/hoisted 顺序模拟所需的 Node 解析子集，`_declared_fast_check_packages()` 在不调用 npm 的前提下形成有界依赖闭包与摘要证据，`check_javascript_property_candidate()` 复用 baseline/fixed 双副本与 plan 验收。
`promote_javascript_property_candidate()` 是后置只读证据消费者，只生成未应用 new-file patch；`apply_javascript_property_promotion()` 则重新认证 report/candidate/plan/dependencies/patch，要求干净且已提交的修复，在 detached worktree 中复制最小依赖闭包并执行候选与原矩阵。只有清理、原仓库复检和证据复检均通过后才新增一个 Git 可见测试，失败不写回，成功也不 commit/push。JavaScript 全程使用独立 schema 和目标规则，避免继承 Python 流程的隐式权限。

两种语言的 apply 不再分别实现高权限文件操作。`property_apply.py` 提供 reviewed plan 当前状态认证、唯一 Git 变更判断、默认回滚的新文件上下文管理器和不可覆盖 JSON 发布；语言模块只负责组装自身候选与证据。这一边界使安全规则可以由同一组单元测试约束。

`benchmark.py` 不调用 `repair_project()`：`verify_frozen_benchmark()` 先验证清单覆盖与每个用例的来源/树摘要；`compare_evaluation_suites()` 再验证两份 suite 的 mode、contract 集合、模型 digest/量化身份、runner 和运行环境，最后才计算有明确好坏方向的指标差值。输入不一致属于不可比较错误，而不是零分或回归。

`evaluation_publication.py` 把私有 `suite.json` 转成公开证明，但不会简单复制文件。`prepare_evaluation_publication()` 重新认证冻结清单、case contract/元数据、模型和宿主或容器执行身份、计分与 proposal；`publish_evaluation_publication()` 要求调用者重复预览摘要，并用 release 作为不可覆盖版本。公开 case 只保留身份和结果，不携带 `evaluation`、error 日志或绝对路径。

`evaluation_signature.py` 对 publication 原始字节计算 SHA-256，再把摘要、publication 身份、release、时间、signer 标签和公钥指纹编码为排序且无多余空白的声明；Ed25519 对带域分离前缀的声明签名。验证端不从签名文件接受公钥，必须由调用者单独传入可信 PEM 公钥，并同时复核指纹、声明签名和 publication 原始字节。签名文件使用共享不可覆盖 JSON 发布原语，私钥内容不进入 stdout、日志或证据。

`evaluation_provenance.py` 不自行实现 Sigstore。它把 exact repository/workflow/source/ref/issuer/predicate 策略转换成固定 `gh attestation verify` argv，由 GitHub CLI 验证证书链和透明日志，再解析 JSON 对 publication SHA-256 subject 做防御性二次核对。离线 bundle 必须与 trusted root 成对出现；输出回执不含路径和原始证明。这样可以跟随官方 verifier 更新密码学实现，同时让 AutoFix 的业务策略、退出码和审计 schema 保持可测试。

`evaluation_release.py` 不信任“上传命令退出 0”这一单点。它消费从 Release 重新下载的文件，并将其与 publication 做逐字节比较，再把 provenance receipt 的 repository/workflow/source/tag/subject 重新绑定到规范资产名。它不调用 `gh`，因此单元测试能覆盖所有拒绝条件；GitHub API 交互留在权限可见的 workflow job。

`evaluation_publish_gate.py` 在任何 Release 写操作前，使用独立受信公钥验证 index signature，并把 publication/index/signature 的文件名、字节、大小和 GitHub asset inventory 与 repository/tag/source/workflow 策略一起复核。它只产出不可覆盖回执，不自行调用 GitHub API。

`.github/workflows/evaluation-publication-provenance.yml` 把签发权限限制在 tag-bound `attest` job；read-only `verify` job 只通过前一 job 的 artifact ID 取文件，并调用上述模块。独立 `evaluation-publish-release.yml` 只有 Release 内容写权限，且在发布前后检查状态和资产集合。workflow 契约测试不是替代 GitHub 端密码学集成，而是锁定触发方式、job 权限分离、完整 action commit pin 和 AutoFix 的全部策略参数，避免后续 YAML 维护静默放宽信任边界。

`OllamaClient.model_identity()` 从本机 `/api/tags` 精确解析已选模型，要求 64 位内容 digest，并保留 GGUF 格式、family、parameter size 与 quantization level。`evaluate_suite()` 把这些字段和 Python/系统/架构身份写入 repair suite v6，并按有效用例语言采集 Node、Go、Rust、Java 或 C/C++ 工具链。local 使用 PATH 解析后的固定 argv；Docker 先由 `resolve_docker_image_identity()` 把标签解析为 image ID，再由 `collect_docker_toolchain_identity()` 在断网、只读、降权容器中探测，同一 ID 随后用于真实构建。两者均无 shell、限时、不安装依赖；模型请求和修复判定仍使用原来的 schema 与隔离状态机。

同一模块的 `generate_property_candidate()` 调用 Ollama 的独立候选 schema，只把通过 AST/副作用边界的源码保存为 `.autofix` 审核工件。生成和执行是两个命令，模型没有直接调用 runner 或写项目测试树的能力。

`promote_property_candidate()` 再消费已确认报告，重新绑定 report/candidate/plan 三类摘要，生成一个不覆盖既有文件的新测试 unified patch。它只负责形成可审核工件，不应用 patch。

## 2. CLI：`src/autofix/cli.py`

CLI 负责参数、用户输出和退出码，不应承载核心修复算法。

重点辅助函数：

- `_selected_build_steps()`：把显式参数、配置和自动检测统一成 `BuildStep`；
- `_docker_config()`：形成受限 Docker 策略；
- `_append_static_analysis_steps()`：严格追加项目声明且本机可用的分析门禁；
- `_commit_verified_result()`：把验证结果转换为精确本地 commit 请求；
- `run()`：只执行构建；
- `repair()`：调用模型修复，默认 preview；
- `apply_plan()`：重放已审核 plan，不再次调用模型。

阅读方法：先看命令参数和异常到退出码的映射，再跟进被调用的核心函数。

## 3. 检测与配置

`detectors/project.py` 输出 `ProjectInspection`。一个仓库可以发现多个构建系统，但单次执行只选择一个。`config.py` 把用户级默认值和项目 `autofix.yml` 合并，并对未知字段和非法值提前报错。

关键问题：最终选择了哪些 `BuildStep.argv`？如果答案不正确，应先修检测或配置，而不是修模型 prompt。

## 4. 执行器

`builders/runner.py` 的核心数据结构是：

- `StepResult`：单步 argv、stdout、stderr、退出码、耗时和超时；
- `BuildResult`：按顺序执行过的步骤及聚合成功状态。

本机执行使用 `subprocess.run(..., shell=False)`。临时 Python bytecode 和 Go build cache 防止旧产物影响验证。

`builders/docker.py` 负责构造只读 root filesystem、禁网络、资源限制和 disposable copy 等参数。Docker 降低误操作风险，但不是对恶意构建脚本的强安全沙箱。

## 5. Git 边界：`repository.py`

`inspect_git_workspace()` 是只读入口，返回：

- repository root、branch、HEAD；
- porcelain changes；
- repository fingerprint 和项目子路径；
- 是否允许 repair。

`create_detached_worktree()` 从已提交 HEAD 创建临时执行空间，并在成功、失败、异常或取消时定向清理。

`create_local_repair_commit()` 是第二道显式门禁：重新检查仓库身份、HEAD、目标文件 bytes、Git 变更集合和暂存区，只对精确路径执行本地 commit。

## 6. 修复状态机：`agent/repair.py`

`repair_project()` 是核心编排函数：

1. 校验 Git baseline；
2. 创建隔离工作区；
3. 运行初始构建；
4. 把错误和有限源码交给 client；
5. 校验 proposal；
6. 应用候选并重新构建；
7. 失败时记录证据并恢复同一基线；
8. 成功时合并为最终 `ValidatedChange`；
9. 可选写回真实项目；
10. 保存 report 和 patch，清理隔离空间。

`RepairResult` 是 CLI、报告和后续 commit 之间的数据契约。修改它时必须同步检查序列化、CLI 和历史报告兼容性。

## 7. 模型边界：`context.py` 与 `ollama.py`

`context.py` 从构建输出提取直接相关文件，解析其保守的本地 import/include 边，并在数量和大小限制内生成 `SourceContext`。每个 `ContextSelection` 解释文件来自错误输出、某个本地依赖还是回退扫描，并记录截断状态。兼容入口仍返回普通文件字典。

`repair.py` 把选择原因传给 `ollama.py`，同时按 attempt 写入审计结果。`ollama.py` 只把原因作为相关性元数据；动态路径枚举仍单独决定哪些文件可编辑，因此“被选中”不会绕过测试保护。

`evaluation_suite.py` 的 `_context_quality_metrics()` 只读取这些元数据和评测清单的 `required_change_paths`。首轮选择用于召回/排名，多轮选择用于累计输入成本；它不读取模型解释，也不根据最终是否修复成功反推检索质量。

模型响应永远按不可信输入处理。JSON Schema 只是第一层格式约束，不代表路径和代码安全。

## 8. 修改安全：`patches.py`

`validate_changes()` 把 proposal 转换成 `ValidatedChange`，主要拒绝：

- 绝对路径和 `..`；
- 项目外文件、符号链接逃逸和不支持的文件类型；
- 默认受保护的测试；
- 旧文本或行号不匹配；
- 重叠、无变化和过大编辑；
- 删除大量代码或 Python 顶层定义。

应用时使用完整 replacement，但 replacement 只由经过验证的局部编辑与原文件未修改部分组合而成。换行风格以真实目标文件为准。

## 9. Plan 与 artifact

`plans.py` 保存和加载 plan v4。加载顺序很重要：先验证 schema/provenance，再验证路径和原文件 hash，最后重建 diff digest。

`artifacts.py` 只负责确定性渲染与独占写入 patch；它不判断候选是否正确，输入必须已经是 `ValidatedChange`。

## 10. 从测试学习约束

优先阅读：

- `test_repair.py`：状态机和恢复；
- `test_git_worktree.py`：真实 Git 隔离和换行差异；
- `test_plans.py`：plan 兼容与 provenance；
- `test_repository.py`：脏工作区、commit 精确范围；
- `test_artifacts.py`：patch 确定性和不可覆盖。
- `test_evaluation_provenance.py`：GitHub 策略 argv、subject 二次核对、在线/离线信任材料和失败不落盘。
- `test_evaluation_release_workflow.py`：tag 触发、environment、签发/验证权限隔离、action commit pin 和 artifact ID 传递。
- `test_evaluation_release.py`：Release 下载字节、规范资产名、provenance 身份漂移、不可覆盖回执和 CLI 闭环。
- `test_evaluation_index.py`：publication、provenance receipt 与 release binding 的摘要链，以及 Release Index 的独立 Ed25519 签名和可信公钥验证。
- `test_evaluation_publish_gate.py`：可信策略、精确三资产集合、Draft 状态、签名授权和字节漂移拒绝。
- `test_evaluation_publish_workflow.py`：独立发布 job 的 tag 限制、Environment、最小权限、action pin 和发布前后清单复核。

看到一个安全判断时，寻找对应负向测试。若没有测试，后续修改应优先补上。

## 11. 发布索引：`evaluation_index.py`

`evaluation_index.py` 是发布证据链的汇总边界。它不会只相信三个输入文件中重复出现的字符串，而会重新计算 publication、provenance verification receipt 和 release binding receipt 的 SHA-256，并核对仓库、标签、源码提交、工作流身份与资产名。

校验通过后生成确定性的 `autofix-evaluation-release-index` v1；同一组输入必须产生完全相同的字节。索引可在受控环境中使用 Ed25519 私钥签名，验证端必须显式提供受信公钥并核对预期索引摘要。GitHub Actions 只生成未签名索引，因此 CI 不需要接触长期私钥。

## 12. 发布门禁：`evaluation_publish_gate.py`

该模块把“签名有效”提升为“这一个 Draft Release 可以发布”的组合判断。输入除三个下载资产外，还包含 GitHub API 导出的 `tagName/isDraft/isImmutable/assets`、外部公钥、人工复核 index SHA、期望 authorizer 和完整来源身份。任何额外资产、文件名或大小不一致、publication 字节漂移、source/workflow 漂移、非 mutable draft 都会在权限写操作之前停止。

成功时输出 `autofix-evaluation-release-publish-gate` v1，固定记录三项资产摘要和授权公钥指纹，但不保存路径或 token。`evaluation-publish-release.yml` 消费这一门禁，仅执行 draft→published 状态转换；它不创建 Release、不覆盖资产、不持有 OIDC/attestation 权限，并把门禁回执及发布前后 API 状态作为审计 artifact。
