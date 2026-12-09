# 真实模型评测审核与版本化发布

`evaluate-suite --repair` 的原始 `suite.json` 是私有审计证据：其中可能包含本机绝对路径、构建输出、模型 diagnosis、源码 diff 和临时报告位置，不适合未经审核直接提交到公开仓库。`autofix evaluation-publish` 建立独立的人工审核与公开发布边界。

## 1. 发布前提

当前 publication v2 接受历史 local repair suite v5 与当前 suite v6，并重新验证：

- 冻结 `autofix-benchmark.yml` 完整覆盖、来源、许可证和源码树 SHA-256；
- suite 的 `relative_root → contract_sha256` 与当前每份 `autofix-eval.yml` 逐字节一致；
- case 名称、语言和难度仍与清单一致；
- Ollama 模型 digest 已解析，不接受只有模型标签的报告；
- local runner 的工具链来自宿主；Docker runner 必须绑定经过 `docker image inspect` 解析的不可变 image ID，并在同一 ID 的受限容器内采集所需 Go/Node/编译器版本；
- case 计数、通过数、失败数、通过率、suite passed 状态相互一致；
- 至少产生过一个模型 proposal，不能把未调用模型的环境失败冒充模型评测；
- 失败 suite 必须额外提供 `--accept-failed`。失败是有价值的基线，但不能被默认发布。

Docker 评测在模型调用前把标签解析为 `sha256:` image ID，随后构建和工具链探测均使用该 ID，不再继续使用可能漂移的标签。旧 v5 `container-unresolved` 报告仍可读取，但不能发布为正式基线。

## 2. 两阶段操作

先运行真实评测并找到生成的 `suite.json`：

```powershell
autofix evaluate-suite .\examples\complex-validation `
  --repair `
  --model qwen2.5-coder:7b `
  --max-attempts 3
```

预览审核结果，不写文件：

```powershell
autofix evaluation-publish ".\.autofix\evaluation-suites\<UTC>\suite.json" `
  --benchmark .\examples\complex-validation `
  --release "2026.11-qwen25-coder-7b" `
  --reviewed-by "your-name" `
  --review-note "Reviewed model identity, per-case outcomes, diffs, and failures."
```

终端会打印原始 suite SHA-256。人工确认原始 JSON 中的逐轮 proposal、diff 和构建证据后，使用同一摘要显式发布：

```powershell
autofix evaluation-publish ".\.autofix\evaluation-suites\<UTC>\suite.json" `
  --benchmark .\examples\complex-validation `
  --release "2026.11-qwen25-coder-7b" `
  --reviewed-by "your-name" `
  --review-note "Reviewed model identity, per-case outcomes, diffs, and failures." `
  --publish `
  --expected-suite-sha256 "<预览打印的 64 位摘要>" `
  --output-root .\benchmarks\evaluation-results
```

目标为：

```text
benchmarks/evaluation-results/<benchmark-name>/<release>.json
```

同一 release 不可覆盖。若需要修订审核，使用新的 release 标识，不修改历史文件。命令不会执行 Git commit 或 push。

## 3. 公开文件包含什么

[`autofix-evaluation-publication` v2](../schemas/autofix-evaluation-publication-v2.schema.json) 保存：

- release、审核时间、审核人、审核说明，以及是否显式接受失败 suite；
- 冻结清单摘要、每个 fixture 的来源/commit/license/tree SHA；
- 原始 suite 的 SHA-256、AutoFix 版本、模型 digest/量化、runner 与工具链身份；Docker 还保存原始镜像引用、不可变 image ID 和仓库 digest（若镜像提供）；
- 聚合指标；
- 每个 case 的相对路径、契约摘要、语言、难度、状态和通过结果。

它不会复制原始 `root`、`report_path`、完整 error、模型输出、源码 diff 或构建日志。原始 suite 应作为私有 CI/release artifact 保存；公开文件通过 `source_suite_sha256` 与它绑定，但不能从公开文件恢复私有内容。

## 4. 信任边界

publication 是“结构校验 + 内容摘要 + 人工声明”，不是数字签名，也无法证明审核人真实身份。能够同时篡改原始 suite 和发布文件的人仍可伪造证据。因此公开结论应同时依赖 Git 历史、CI artifact 保留策略和代码审查；未来可增加签名或构建来源证明，但不会用一个自算 SHA 冒充可信签名。

需要对 publication 精确字节和审核声明增加公钥认证时，使用[评测发布的 Ed25519 签名与验证](EVALUATION_SIGNATURE_ZH.md)。需要证明 GitHub Actions 构建来源、并把重新下载的 Draft Release asset 绑定到相同字节时，使用独立的[GitHub Artifact Attestation 来源验证](EVALUATION_PROVENANCE_ZH.md)。两者信任根不同：本地公钥授权不能证明工作流身份，GitHub OIDC provenance 也不能证明人工审核质量。

完成来源验证和 Release asset 绑定后，可使用 `evaluation-release-index` 把 publication、provenance verification receipt 与 release binding receipt 汇总为确定性索引。索引私钥不进入 GitHub Actions：在受控签名环境运行 `evaluation-sign-release-index`，消费方再用显式受信公钥运行 `evaluation-verify-release-index`。完整命令与产物关系见[评测来源验证说明](EVALUATION_PROVENANCE_ZH.md)。

要把已审核 Draft Release 转为 Published Release，使用独立的 `evaluation-verify-publish-gate` 和 `evaluation-publish-release.yml`。门禁要求人工从独立渠道提供 index SHA-256、authorizer 标签和受信 Ed25519 公钥，且 Release 中只能存在 publication、index、index signature 三个规范资产；发布 job 仅有 `contents: write`，不会创建、覆盖或重新上传资产。具体仓库配置和操作顺序见[评测来源验证说明](EVALUATION_PROVENANCE_ZH.md)。
