# AutoFix 项目记忆

> 更新日期：2026-12-09。本文是后续迭代的短上下文；完整说明见 `PROJECT_REPORT_ZH.md` 和 `ARCHITECTURE_ZH.md`。

## 当前定位

AutoFix 是 local-first、safety-first 的自动构建诊断、代码修复与评测 CLI。模型只提出候选，确定性策略和真实构建/测试决定是否接受。目标是可审计、可隔离、可重放、可回滚，不是无人值守通用程序员。

## 已完成主链路

1. 多构建系统检测与有序 BuildStep 矩阵；
2. 环境错误分类，避免用代码修改掩盖依赖和工具链问题；
3. 本地 Ollama 结构化行编辑协议与上下文选择；
4. detached Git worktree / 非 Git 临时副本隔离；
5. plan v4、standalone patch、显式 apply/commit、rollback/undo；
6. Ruff/mypy/ESLint/Clippy 静态分析；
7. Python/Hypothesis 与 JavaScript/fast-check 差分属性测试；
8. 冻结五用例 benchmark、suite v6、模型/工具链/Docker image 身份和趋势门禁；
9. publication v2、Ed25519、GitHub OIDC provenance、Draft Release byte binding；
10. Release Index v1：汇总 publication/provenance/binding，并支持独立 Ed25519 签名验证；
11. 独立 Draft→Published 门禁：可信公钥、精确三资产集合、最小 Release 写权限和发布前后审计。

## 不可破坏的安全不变量

- dirty/unborn Git 仓库在 repair 前停止；
- 模型不能直接写原工作区，也不能决定验收结果；
- 路径、old_text、修改规模、测试保护和最终 diff 均需确定性校验；
- apply 前重新检查 HEAD、仓库指纹、文件 hash 和验证策略；
- 默认不 push、merge、覆盖发布工件或发布 GitHub Release；
- 属性测试的生成、执行、晋升、写回分权；
- 私钥授权、GitHub OIDC 和普通 SHA 是不同信任域；
- 签发、验证、Release 上传使用不同权限 job；
- release asset 不使用 `--clobber`，上传后必须重新下载绑定。
- Draft 发布必须通过独立可信公钥和 out-of-band index 摘要复核；发布 job 不获得 OIDC/attestation 权限，也不替换资产。

## 当前验证基线

- Python 3.11+；包版本 0.19.0；
- Windows/Linux CI，独立 Docker integration job；
- 40 个 Python 模块，约 1.4 万行源码；
- 28 个 schema，387 项测试；最近本机结果为 386 passed、1 skipped；
- 冻结 fixture：Python synthetic、JavaScript synthetic、more-itertools/MIT、Go/BSD-3-Clause、Rust strsim/MIT。

## 最近阶段

- Stage 31：publication Ed25519；
- Stage 32：GitHub attestation 验证；
- Stage 33：tag-bound、权限隔离 provenance workflow；
- Stage 34：Draft Release 资产下载回验与 binding；
- Stage 35：确定性 Release Index 和 Index Ed25519 授权；
- Stage 36：可信签名索引与精确 Release 资产集合驱动的独立发布门禁；
- Stage 37：固定 commit、许可证和离线 Unicode 契约的 Rust `strsim` 上游样本（本轮）。
- Stage 37 收尾：整个冻结语料目录固定 LF；JavaScript 属性闭环兼容 CI 的 Node 22 参数名，并以文件产物而非终端折行验证 patch 输出。
- Stage 37 CI 收尾：Python Docker 镜像显式固定并验证 `cryptography`，同时安装并探测 Git，保持容器环境与项目运行依赖、worktree 测试契约同步。
- Stage 37 容器收尾：测试显式模拟 analyzer 可执行位，不因 Docker `/tmp:noexec` 误判；生产权限检查和容器 `noexec` 安全边界保持不变。

## 下一优先级

扩展 Java/C++ 上游冻结用例，并用固定模型 digest、runner 身份和人工审核结果发布新的五案例真实模型版本化 baseline。真实 GitHub 发布门禁仍需在仓库端配置受保护 Environment、公钥变量并完成一次现场演练；本机测试不能替代 GitHub 权限与 API 集成验收。

## 工作习惯

- 每轮更新 README、USAGE、ARCHITECTURE、ROADMAP、CHANGELOG 和相关专题文档；
- 新行为必须有正向和负向测试；
- 报告能力必须能指向代码、schema、测试或真实 artifact；
- 规划能力不得写成已实现能力；
- 用户明确要求后才提交和 push，提交前运行全量测试、schema、compileall、wheel 和 `git diff --check`。
