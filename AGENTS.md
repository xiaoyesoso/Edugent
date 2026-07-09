# AGENTS.md

> 给在本项目协作的 AI 助手（Claude / Codex / Trae 等）的约定文件。

## 项目一句话

建设 **DeepAgents** —— 以 Agentic AI 为技术基座的教育场景垂类 Agent 能力，端到端成功率 **>= 95%**。落地在「AI 自主学习 Claw」与「备课场景 Agent」两条业务线。

> **命名约定**：DeepAgents = 平台名；`classmind` = Python 包名（`src/classmind/`）。两者不混用。

## 协作约定

1. **任何变更先看 `openspec/`**。所有功能 / 重构 / 修复都从 OpenSpec 变更开始：先 `/opsx:propose`、再 `/opsx:apply`、最后 `/opsx:archive`。
2. **spec 是契约**。`openspec/changes/<id>/specs/<capability>/spec.md` 中的 `### Requirement` 与 `#### Scenario`（4 个 `#`）就是测试用例，不要在未更新 spec 的情况下改动行为。
3. **SHALL / MUST 是硬约束**，should / may 是软约束。新建需求时优先使用 SHALL。
4. **跨 spec 改动**需要先在 proposal 的「Impact」段列出影响面，并在相关 spec 中加 `## Dependencies` 段。
5. **不要直接改 `openspec/specs/`** 下的文件（已归档 spec）——任何变更都走 change 目录 + `openspec sync-specs`。
6. **需求改动必须先更新 `openspec/`，再写代码**。所有需求 / 行为 / 接口的变更**必须**先在 `openspec/changes/<id>/`（新需求走 `/opsx:propose`）落 spec 与 design，再基于 spec 编写或改动代码；不允许「先写代码再补 spec」或「代码与 spec 漂移」。即使是单条 Scenario 的微调，也要走 `openspec sync-specs` 或在 change 目录里加补丁。
7. **SDD 流程（PRD §9）**。每个 Sub Agent / Tool / Orchestrator 场景**必须**有对应的标准化 Spec 文档：
   - 模板生成：`PYTHONPATH=src python -m classmind.sdd.generate --type agent --id agent://edu/xxx`
   - Spec 校验：Pydantic 模型 `AgentSpec` / `ToolSpec` / `OrchestratorSpec`（`src/classmind/sdd/spec_models.py`）
   - Spec 评审：`PYTHONPATH=src python scripts/check_spec.py <spec.md>`（7 项 checklist，PRD §9.4）
   - 测试分层：`make test-l1` ~ `make test-l5`（L1 单元 → L5 评估，PRD §10.3）
   - CI 门禁：`PYTHONPATH=src python -m classmind.evaluation.ci_gates`（7 项门限，PRD §10.6）

## 关键路径

- 项目 context / 规则：`openspec/config.yaml`
- 顶层说明 / Glossary / 命令：`openspec/README.md`
- 当前变更：`openspec/changes/classmind/`
- 主线 spec：`openspec/specs/<capability>/spec.md`（归档后才有内容）

## 5 大能力（spec 边界）

- `agent-core-loop`：Orchestrator 核心循环
- `working-context-memory`：数据资产 + 三级记忆
- `sub-agents-tools`：skill 样板间
- `agent-runtime`：agentscope 2.0 运行时
- `agent-evaluation`：评估模块，驱动 95% 成功率

## 技术栈（库选型）

> 本节是「**用什么库**」的硬约束，源于对 `openspec/changes/classmind/` 五份 spec 的逐条映射，
> 并已通过 context7 调研过 API。所有 AI 助手 / 协作者在实现上述 5 大能力时，**必须**使用本节列出的库，
> 不允许自选「等效」替代品（替换需在 proposal 的 Impact 段申请并同步更新本节）。
>
> 已装包以 `pip list` 当前环境为准；`未装` 标记的需要在首次落地相应能力时再 `pip install`，
> 但选型不再变更。

### 总览表

| # | 库 | 版本 | 对应 spec / 任务 | 用途 | 状态 |
|---|---|---|---|---|---|
| 1 | `agentscope` | 0.1.0+ | `agent-runtime` / 阶段一 1.6–1.7 | Agent 基座 runtime（`ReActAgent`、`Toolkit`、`InMemoryMemory`、`MsgHub`） | 已装 0.1.0 |
| 2 | `openai` | 1.83.0 | `agent-runtime` / 阶段一 1.9 | DashScope 兼容端点（`AsyncOpenAI` + `OpenAICredential` + `stream_options`） | 已装 1.83.0 |
| 3 | `pydantic` | 2.11.10 | `sub-agents-tools` / 3.6 + `agent-core-loop` / 1.5 | Skill 输入输出 schema、评估事件 schema、数据资产结构化抽取 | 已装 2.11.10 |
| 4 | `tenacity` | 9.1.2 | `agent-runtime` | LLM 调用重试 + 指数退避 | 已装 9.1.2 |
| 5 | `jinja2` | 3.1.6 | `sub-agents-tools` / `agent-evaluation` | Prompt / 评估周报模板 | 已装 3.1.6 |
| 6 | `tiktoken` | 0.8.0 | `agent-evaluation` 1.5 | token 消耗统计（过程指标） | 已装 0.8.0 |
| 7 | `httpx` | 0.28.1 | `agent-runtime` | DashScope 兼容端点底层 HTTP；异步调用 | 已装 0.28.1 |
| 8 | `redis` | 7.1.0 | `working-context-memory` 3.2 | 中期记忆 24h TTL KV | 已装 7.1.0 |
| 9 | `fakeredis` | 2.33.0 | 测试 | 中期记忆单元测试 | 已装 2.33.0 |
| 10 | `chromadb` | 1.1.1 | `working-context-memory` 3.3 | 长期记忆向量库（跨应用画像 + RAG） | 已装 1.1.1 |
| 11 | `openpyxl` | 3.1.5 | `working-context-memory` 阶段二 2.7–2.8 | 数学 / 物理 / 化学 / 生物题库 Excel 解析 | 已装 3.1.5 |
| 12 | `pypdf` | 6.5.0 | `working-context-memory` 阶段二 2.7–2.8 | 教材 PDF 抽取 | 已装 6.5.0 |
| 13 | `Pillow` | 10.4.0 | `working-context-memory` 阶段二 2.10 / 阶段四 4.5 | 教材配图 DPI 校验（>= 300dpi） | 已装 10.4.0 |
| 14 | `pytest` + `pytest-asyncio` | pytest-asyncio 1.3.0 | 全 spec | 单元 / 集成 / 端到端测试 | 已装 |
| 15 | `opik` | 待定（>= 0.x） | `agent-evaluation` 阶段二 2.4 / 横切 5.4 | LLM 观测性、trace 链路、回归评估 | **未装**（选型确定，落地阶段二 2.4 再装） |
| 16 | `RestrictedPython` | 待定（>= 6.x） | `agent-runtime` 横切 5.1 | Coding agent / Sub Agent Python 代码沙箱 | **未装**（落地横切 5.1 时再装） |

> 备注：当前环境装的是 `agentscope 0.1.0`（含 `agentscope.model.OpenAIChatModel` / `agentscope.credential.OpenAICredential`），
> `src/classmind/runtime/dashscope_compat.py` 已基于该版本封装了 DashScope 兼容端点。
> 阶段一 1.6 选型报告中说明升级到 agentscope 2.0 时需做一次 API 适配，但**本次 Change 内先沿用 0.1.0**，避免跨大版本。

### 库 × Spec 映射

下表把每个库精确钉到 spec 的某条 `### Requirement` 或任务号。后续 AI 助手写新模块时，先看本表确认用哪个库。

| 库 | 落地位置（建议模块） | 对应 spec Requirement | 关键 API |
|---|---|---|---|
| agentscope | `src/classmind/runtime/llm.py` + `dashscope_compat.py` | `agent-runtime`: 主流 Agent 框架选型 / 企业级运行时 | `ReActAgent`, `Toolkit`, `InMemoryMemory`, `DashScopeChatFormatter`, `OpenAIChatModel`, `OpenAICredential` |
| openai | `src/classmind/runtime/dashscope_compat.py` | `agent-runtime`: 主流 Agent 框架选型 | `AsyncOpenAI`, `client.chat.completions.stream()` |
| pydantic | `src/classmind/skills/contract.py` / `evaluation/schema.py` / `data_assets/extractors.py` | `sub-agents-tools`: 输入输出契约校验；`agent-evaluation`: 指标 schema | `BaseModel`, `ConfigDict`, `Field(strict=True)`, `model_json_schema()` |
| tenacity | `src/classmind/runtime/retry.py`（建议新建） | `agent-runtime`: 企业级运行时（健壮性） | `@retry(stop=stop_after_attempt(N), wait=wait_exponential(...), reraise=True)` |
| jinja2 | `src/classmind/skills/description.py` / `evaluation/reports.py` | `sub-agents-tools`: 工具 skill 化样板间；`agent-evaluation`: 评估报告按周输出 | `Environment`, `FileSystemLoader`, `FileSystemBytecodeCache`, `template.render(**vars)` |
| tiktoken | `src/classmind/evaluation/instrumentation.py` | `agent-evaluation`: 过程指标 token 消耗 | `tiktoken.encoding_for_model("gpt-4o")`, `enc.encode(text)` |
| httpx | `src/classmind/runtime/dashscope_compat.py`（间接）/ `evaluation/sink.py`（上报） | `agent-runtime` / `agent-evaluation` | `httpx.AsyncClient(timeout=...)`, `client.post(url, json=...)` |
| redis | `src/classmind/memory/medium_term.py` | `working-context-memory`: 中期记忆 24h TTL | `redis.asyncio.Redis(host, port, decode_responses=True)`, `r.set(key, val, ex=86400)`, `r.ttl(key)` |
| fakeredis | `tests/test_working_context_memory.py` | 测试 `working-context-memory` | `fakeredis.FakeAsyncRedis` |
| chromadb | `src/classmind/memory/long_term.py` | `working-context-memory`: 长期记忆跨应用 | `chromadb.PersistentClient(path=...)`, `collection.upsert(ids, documents, metadatas)`, `collection.query(query_embeddings, n_results, where=...)` |
| openpyxl | `src/classmind/data_assets/ingest/excel.py`（阶段二 / 阶段四新建） | `working-context-memory`: 资产清洗与入库时间窗 | `load_workbook(path)`, `ws.iter_rows(values_only=True)` |
| pypdf | `src/classmind/data_assets/ingest/pdf.py` | `working-context-memory`: 资产清洗与入库时间窗 | `PdfReader(path)`, `page.extract_text()` / `extraction_mode="layout"` |
| Pillow | `src/classmind/data_assets/assets.py` 配图校验 | `working-context-memory`: 教材配图与版权审核 | `Image.open(path)`, `im.info["dpi"]`（返回 `(xdpi, ydpi)` 元组） |
| pytest / pytest-asyncio | `tests/**/*.py` | 全部 spec 的 Scenario 验收 | `pytest`, `@pytest.mark.asyncio` |
| opik | `src/classmind/evaluation/tracer.py` 增强 | `agent-evaluation`: 失败任务 trace 下钻；横切 5.4 trace 链路 | `@opik.track(name=...)`, 层次化 span |
| RestrictedPython | `src/classmind/runtime/sandbox.py`（横切 5.1 新建） | `agent-runtime`: 沙箱执行 | `compile_restricted(src, '<inline>', 'exec')`, `safe_builtins`, `full_write_guard` |

### 库使用约定（强制）

1. **LLM 调用统一走 `src/classmind/runtime/`**。所有上层模块（Sub Agent、Skill、demo）禁止直接 `import openai` / `import agentscope.model`，必须用 `classmind.runtime.create_chat_model(...)` 工厂。
2. **所有跨模块 IO 必须用 Pydantic schema**。`Context` / `ModuleResult` / 评估事件 / 数据资产结构化抽取结果都必须是 `BaseModel` 子类，**禁止**用裸 `dict` 传递。
3. **LLM 调用必须包 `tenacity` 重试**。默认 `stop_after_attempt(3)` + `wait_exponential(multiplier=1, min=0, max=10)` + `reraise=True`。
4. **短期记忆**（30min TTL）走进程内 `OrderedDict` LRU；**中期记忆**（24h TTL）走 `redis.asyncio`；**长期记忆**（跨应用画像）走 `chromadb.PersistentClient`。三者统一接口在 `classmind.memory.MemoryStore`。
5. **token 计数走 tiktoken**。编码器按当前模型 `encoding_for_model()` 选取，写入 `StepRecord.token_in / token_out`。
6. **Prompt 模板走 Jinja2**。所有 prompt 必须 `Environment(loader=FileSystemLoader(...))` 加载，**禁止** `f-string` 拼 prompt（不利于回归测试）。
7. **教材配图校验走 Pillow**。`im.info["dpi"]` 缺省值或 < 300 时必须拒绝入库。
8. **数据资产解析走 openpyxl + pypdf**。题库 Excel / 教材 PDF 解析封装在 `classmind.data_assets.ingest` 子包，外部 Sub Agent 不直接依赖这两个库。
9. **沙箱执行走 RestrictedPython**（横切 5.1 落地时引入）。Coding agent 输出 Python 可视化代码时必须经 `compile_restricted` + `safe_builtins` 包裹。
10. **观测性走 opik**（阶段二 2.4 落地时引入）。`@opik.track` 包裹 `tracer.record_step()`，span 父子关系 = 调用栈。

### 反例（**禁止**）

- ❌ 自行挑选向量库（FAISS / Milvus / Qdrant）。本项目用 ChromaDB，理由：单进程 `PersistentClient` 满足长期画像 + RAG，跨平台零运维；与 agentscope 无冲突。
- ❌ 自行挑选沙箱（Pyodide / Docker / subprocess）。Coding agent 用 RestrictedPython 即可，**不允许**联网 / 写文件。
- ❌ 用 `requests` 替代 `httpx`。理由：`httpx` 原生 async，dashscope 端到端是 async pipeline。
- ❌ 用 `json` 手写 schema 校验。统一 `pydantic.BaseModel.model_validate`。
- ❌ 用 `threading` 替代 `asyncio` 做并发。agentscope 0.1.0 是 async-first，所有 Sub Agent 必须 `async def`。
- ❌ 用 `f-string` 拼 prompt。统一 Jinja2，便于模板回归。

### 选型变更流程

若未来需要替换某个库（版本升级 / 切到 opik 替代品 / 切到 Pyodide），必须：

1. 在 `openspec/changes/classmind/proposal.md` 的 `## Impact` 段列出影响面。
2. 在相关 spec 中加 `## Dependencies` 段说明版本变化。
3. 同步更新本节「总览表」与「库 × Spec 映射」。
4. 跑通 `pytest -q` 全量。

## 不要做

- 不做跨校 / 跨学区多租户隔离（见 proposal Non-goals）。
- 不重做教师画像 data agent 的算法选型。
- 不提交 `openspec/` 目录到 git。
- 不使用 should / may 描述已经达成共识的需求。

## 沟通语言

文档以中文为主，技术名词保留英文（Agent / Sub Agent / skill / schema 等）。术语定义见 `openspec/README.md` Glossary。
