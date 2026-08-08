# 物理推导辅助审核系统

本项目准备实现一个面向 Markdown 物理推导文档的计算机辅助审核系统。系统不承诺自动证明整篇物理文档“绝对正确”，而是把问题拆成三个独立部分：

1. **原文保真**：公式是否从原文原样提取，位置和哈希是否可追溯；
2. **数学有效**：在明确条件下，某一步能否由前提通过可重复计算得到；
3. **物理适用**：所采用的模型和近似是否适用于当前物理系统。

系统采用模块化架构。模块之间只交换经过验证的数据对象，不读取彼此的数据库表、内部类或临时文件，也不直接调用其他模块的具体实现。

## 文档索引

项目已根据新的产品目标重写设计文档；`math-ir-v2` 的结构检查、类型/量纲/定义域检查、人工确认、确定性 Lean 发射和假客户端黄金链已落地，剩余扩展以这些文档为准：

1. [目标流程与系统边界](docs/01-目标流程与系统边界.md)
2. [形式化覆盖层与数据契约](docs/02-形式化覆盖层与数据契约.md)
3. [改造方案与模块职责](docs/03-改造方案与模块职责.md)
4. [实施顺序与验收标准](docs/04-实施顺序与验收标准.md)
5. [受限数学语言与 Lean 编译规范](docs/05-受限数学语言与Lean编译规范.md)
6. [旧版清理与主流程重构决策](docs/06-旧版清理与主流程重构决策.md)
7. [审核与结果界面设计](docs/07-审核与结果界面设计.md)

旧版六份设计文档已归档到 [docs/archive/2026-08-01-v1](docs/archive/2026-08-01-v1/README.md)，只用于解释现有代码和追溯历史决策。

## 设计依据

- [物理推导辅助审核系统设计](物理推导辅助审核系统设计.md)
- [数学与物理推导的形式化验证研究报告](数学与物理推导的形式化验证_研究报告.md)

## 目标交付流程

```text
导入只读 Markdown
  → 程序自动建立文本与公式索引
  → AI 将原文语义翻译为逻辑结构、条件和形式命题
  → 程序自动检查 AI 输出的引用、图和形式语法
  → 人类只审核 AI 新生成的语义内容
  → 程序把确认内容编译为形式化证明任务并运行
  → 程序把证明结果附着到原文副本中
```

程序负责全部机械提取、复制、编号、哈希、依赖边派生、证明任务样板和结果标注；AI 不抄写公式，也不生成最终标注文档。当前 CLI/API 仍主要实现旧版流程，迁移安排见新的实施文档。

`math-ir-v2` 的 AI 候选必须显式包含 `ir_version`、`logic_blocks`、`symbol_interpretations`、`math_expressions`、`conditions`、`formal_propositions` 和 `diagnostics`。缺失版本、未知节点/字段、未声明符号、非结构化数学内容或任意 Lean 文本都会被拒绝；`logic-ir-v1` 只有在调用方显式选择时才可使用，数学编译失败不会自动退回命题骨架。

分支命题遵守三个不同义务。设上下文为 `Γ`，分支条件为 `B_i`，分支结论为 `C_i`：

```text
覆盖：       Γ → (B₁ ∨ ... ∨ Bₙ)
分支结论：   Γ ∧ Bᵢ → Cᵢ
两两互斥：   Γ → ¬(Bᵢ ∧ Bⱼ), i ≠ j
```

没有明确的 `B_i` 到 `C_i` 结构映射时，系统只生成覆盖/互斥任务，并记录 `PROOF_BRANCH_CONCLUSION_METADATA_MISSING`，绝不把 `Γ → B_i` 当作分支定理。

## 命令行

安装项目后可以使用：

```text
pip install -e .
physics-review import 例子/优先保证driver的横向自相似性.md
physics-review inspect DOC-...
physics-review verify DOC-...
physics-review report DOC-... --output review-output
physics-review serve
physics-review build-review DOC-... --input review-graph.json
physics-review recalculate DOC-... --changed DERIV-1 CONDITION-1
physics-review decide DOC-... --input human-decision.json
physics-review generate-candidates DOC-... --input candidate-request.json
physics-review lean-verify DOC-... --input proposition.json
```

默认数据保存在当前目录的 `physics_review.db`。可以用 `--database` 指定 SQLite 文件。

可选后端通过依赖组启用：`.[units]` 提供 Pint，`.[ai-openai]` 提供 DeepSeek 所使用的 OpenAI 兼容协议客户端，`.[web]` 提供 FastAPI 和 Uvicorn。项目唯一配置的 AI 服务是 DeepSeek；AI 只产生 `candidate`，不会自动进入事实层。

## 可复现环境

使用锁定文件创建环境：

```text
conda env create -f environment.yml
conda activate physics-review
conda run -n physics-review python -m pytest -q
conda run -n physics-review python -m pip check
```

密钥只从环境变量读取，不写入数据库、报告或日志：

```text
AI_ENABLED=1
DEEPSEEK_API_KEY=...
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-v4-flash
NUMERIC_PRECISION_DIGITS=80
LEAN_PROJECT_DIR=/absolute/path/to/lean_review
LEAN_AUDIT_DIR=/absolute/path/to/lean-audits
LEAN_LAKE_COMMAND=/absolute/path/to/lake
```

默认不进行真实 DeepSeek 调用，测试使用假客户端。未设置密钥时 AI 为关闭状态。

## CLI、API 与 Web

CLI 的 `import` 只接收本地 `.md` 文件并创建不可变原文快照；`inspect` 查看公式位置和哈希；`build-review` 保存人工审核图；`verify` 执行确定性后端；`recalculate` 局部重算；`decide` 保存人工决定；`report` 生成 `review.json`、`review.html`、本地 MathJax 3.2.2 (`mathjax.js` 及字体) 和证据清单。`decide` 的输入必须包含审核人；候选只有在 `candidate_action` 与人工决定同时记录后才可追溯。

`verify` 不会自行猜测原文中的前提和推导关系；没有审核图或形式化候选时，报告中的公式会保持 `unverified`。形式化候选可以由启用的 DeepSeek 提供器生成，也可以从带有明确来源标识的本地 JSON 导入：

```text
physics-review formalize DOC-... --input formalization-candidate.json
physics-review review-queue DOC-...
physics-review report DOC-... --output review-output
```

导入候选时会核对文档 ID、不可变原文索引版本、公式引用和依赖图。报告的“形式化待审核队列”会显示候选符号、条件、命题以及人工决定状态；候选通过机械校验不等于人工确认，也不等于数学或物理验证通过。

`physics-review serve` 启动最小 Web 界面。页面工作流是：上传或导入 → 查看原文和公式定位 → 编辑符号、条件和审核图 JSON → 保存审核图 → 验证或局部重算 → 记录人工决定 → 请求并审阅 DeepSeek 候选 → 下载报告。页面显示 fidelity、mathematical、physical 三维状态、阻塞原因和证据来源；页面不直接访问 SQLite。

HTTP 接口如下：`POST /documents/import` 支持 JSON Base64 或单文件 multipart；`GET /documents/{id}` 查看快照；`PUT /documents/{id}/review` 保存审核图；`POST /documents/{id}/verify` 验证；`POST /documents/{id}/recalculate` 局部重算；`POST /documents/{id}/decisions` 保存人工决定；`POST /documents/{id}/candidates` 生成候选；`POST /documents/{id}/candidates/{candidate_id}/decision` 审阅候选；`GET /documents/{id}/report` 返回 HTML 报告。导入 API 只接受文件名形式的 `.md`，请求体上限为 8 MiB，解码后的 Markdown 上限为 4 MiB。页面和 API 都复用 application 用例，不直接操作 SQLite。

JSON 导入的最小请求为 `{"source_name":"sample.md","content_base64":"..."}`。multipart 字段名为 `file`。API 不接受服务器路径、目录名或 URL；报告生成前后会验证登记公式的 SHA-256。

## Lean + Mathlib 可选核验

Lake 工程目录由 `LEAN_PROJECT_DIR` 配置；未设置时使用当前工作目录的 `lean_review/`。工程固定 `lean-toolchain`、`lakefile.toml` 和 `lake-manifest.json`。`LEAN_AUDIT_DIR` 可将审计源文件和结果置于工程外部；未设置时使用工程内的 `audits/`。适配器只接受 `LeanProofRequest` 中人工确认的形式命题和人工提供的 Lean 源码：

```text
physics-review lean-verify DOC-... --input proposition.json
```

`proposition.json` 至少包含 `proposition_id`、`natural_language_statement`、`natural_language_confirmed`、`lean_source` 和 `source_refs`；`allowed_axioms` 默认为空。Lean 工程可在已安装 Lean/Lake 时用 `lake env lean` 单独核验；Python 适配器会把每次运行的输入、日志、返回码和版本审计文件保存到配置的审计目录。

当前 CLI 以 Python API 形式提供同一适配器；没有安装 `lake`/`lean` 时不会影响核心审核。适配器拒绝 `sorry`、`admit`、未许可的 `axiom` 和构建失败，并保存输入文件、Lean/Mathlib/项目版本、完整编译日志、返回码与结论。Lean 成功只表示 Γ ⊢ C，且 `promotable_to_review` 永远为假；自然语言回译确认、原文保真和物理适用性仍须人工独立确认。

命令运行器注入只用于 runner contract test：注入的返回码即使为 `0`，也只产生 `LEAN_CONTRACT_RUNNER`，不能产生 `proved` 证据。真实 Lean 集成测试 `test_real_lean_integration_compiles_actual_rational_identity` 使用系统实际生成的有理恒等式源码、真实 `lake env lean` 和真实退出码。环境暂不可用时测试明确标为 `REAL_LEAN_ENVIRONMENT_BLOCKED`；发布验收使用 `scripts/check_lean_environment.ps1`，它会将该状态视为失败。

只有 `scripts/check_lean_environment.ps1` 在普通 `elan`/`lake` 路径下完整通过后，项目才可宣称真实 Lean 环境验收通过。它不能由直接调用工具链目录、临时修改 `PATH` 或伪造命令运行器替代。

## 明确限制

- 原始 Markdown 与 `latex_raw` 只读；报告生成前后会重新计算公式 SHA-256。
- 数值抽查只能返回 `disproved` 或 `unknown`，不能产生 `proved`。
- 没有人工决定的 AI 候选不会修改条件、依赖图、证据或状态。
- 数学证明不等于物理模型适用，也不等于原文全文正确。
- 本项目不启用 Mathematica，不从任意 LaTeX 直接翻译 Lean，也不进行真实 AI 调用。
- 数学 Lean 编译只允许读取经过结构、类型、定义域、量纲检查和人工确认的 `math-ir-v2`；受限 LaTeX 解析器只能产生候选或诊断，不能绕过确认流程。
- `logic-ir-v1` 仍作为兼容路径保留，结果固定标记为 `propositional-only`；`math-ir-v2` 已实现受限表达式/谓词 IR、类型与量纲检查、分式定义域义务、受限 LaTeX 候选解析、逻辑任务模板和 Lean 定理/策略发射。它只接受人工确认后的结构化 IR，不能从任意 LaTeX 或公式 ID 猜测数学内容；复杂函数、多元函数、积分、极限和未解决定义域义务仍会拒绝或保持不完整。

## 验收命令

```text
conda run -n physics-review python -m pytest -q
conda run -n physics-review python -m pip check
conda run -n physics-review python -m ruff check src tests
conda run -n physics-review python -m ruff format --check src tests
conda run -n physics-review python -m mypy src
conda run -n physics-review python -m pytest -q tests/contract/test_security_and_architecture.py
```

测试包含三份示例的原文/公式哈希保护、math-ir-v2 有理恒等式黄金链、分支语义、定义域/未声明符号/隐式乘法/未知 LaTeX/任意 Lean 文本反例，以及失败后禁止退回 `logic-ir-v1` 的回归。
