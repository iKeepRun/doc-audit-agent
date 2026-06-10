---
adr_number: 0001
title: 用 LangGraph interrupt + Command(resume) 实现文档审核 HITL
status: Accepted
version: 1.0
date: 2026-06-10
authors: Teammate 2 (HITL 架构师)
upstream:
  - ../../03_业务问题建模/problem-statement-20260610.md
  - ../../04_核心交互链路设计/interaction_summary.md
  - ../../04_核心交互链路设计/teammate3_human_approval.md
scope: 不覆盖后端总览（Teammate 1 范围）；不写 langchain_hitl_arch-v1.0.md（Lead 范围）
---

# ADR-0001: 用 LangGraph interrupt + Command(resume) 实现文档审核 HITL

> 本 ADR 解决的核心问题是：**在"不能把签章责任委托给 AI"的硬约束下**（03 §1.4 R-6 签章责任红线 + R-9 HITL 不可绕过），**用 LangGraph 的 `interrupt()` + `Command(resume=...)` + checkpointer 机制实现一个"决策点可被强制中断、决策内容可被回放、决策状态可被跨会话恢复"的 HITL 编排层**。
>
> 配套 ADR：后端总览（Teammate 1）+ 04 段交互链路总览（Lead）。

---

## 1. Title

**用 LangGraph `interrupt()` + `Command(resume=...)` + `PostgresSaver` checkpointer + supervisor/subagent 编排 + LangSmith trace 实现文档审核的 HITL 工作流，决策类型严格映射 approve / edit / reject / respond 四种。**

## 2. Status

**Accepted（v1.0）**——已与 03 §6.1 R-3 / R-4 / R-6 / R-9 + 04 T3 §2.2 Accept 三步时序 + §3.1 RiskItem 状态机对齐，作为 06 阶段 HITL 编排层的唯一权威技术决策。

## 3. Context

### 3.1 业务侧硬约束（不可妥协）

| 约束 | 来源 | 含义 |
|---|---|---|
| **R-3 必留 AuditTrace** | 03 §6.1 + EU AI Act Art. 12 | 每个 Review 的 Agent 步骤不可丢失，必须可被监管回放 |
| **R-4 Accept 三步** | 03 §6.1 + 02 §4.2 避坑 1 | "查看 rule logic → 二次确认 → Accept" 三件套，Step 1 不可跳，Step 2 强制 ≥3 秒 |
| **R-6 签章责任红线** | 03 §6.1 + 01 §4.2 | 全部 AI 输出顶部强提示"参考 / 不构成决策依据"；终签页强制责任豁免 |
| **R-9 HITL 不可绕过** | 03 §6.1 + 01 §4.2 | High 风险必须人工 review；不存在"自动签字"路径 |
| **R-9' HITL 律师超时** | 03 §6.2 派生 | 24h 提醒 → 48h 自动 aborted，不允许"代签" |
| **Review 状态机 awaiting_human** | 03 §4.2 + 04 T3 §3.2 | Review 在 in_progress / awaiting_human / completed / aborted / revoked 5 态间迁移，**不存在 in_progress → completed 的快路径** |

### 3.2 交互侧硬约束

| 约束 | 来源 | 含义 |
|---|---|---|
| Accept 三步弹窗时序 | 04 T3 §2.2 | Step 1（rule logic 完整展示）→ Step 2（3 秒计时 + 签名 + 责任声明）→ Step 3（落库 + 返回列表） |
| RiskItem 状态机 | 04 T3 §3.1 | 6 态（open / viewed / accepted / rejected / edited / commented / reclassified），**open → accepted 仅 Low 可走** |
| Review 状态机 | 04 T3 §3.2 | 5 态（in_progress / awaiting_human / completed / aborted / revoked） |
| 跨会话恢复 | 04 §6.1 T1 派生 | 状态机持久化在服务端 + 用户次日登录横幅提示 |

### 3.3 反方警示（02 §4.2 避坑）

- 避坑 1：HITL auto-accept 衰减（MIT 2025 + Skitka 2000）—— 必须强制"先看理由再点接受"两步
- 避坑 3：trace 不可见 —— 必须每步 AgentStep 独立 span
- 避坑 5：无 trace 的多 Agent —— 反方事故 596 起法律 AI 幻觉程序（Sullivan & Cromwell 2026-04 道歉）

### 3.4 当前痛点

| 痛点 | 现状 | 期望 |
|---|---|---|
| 决策点无法强制中断 | 同步 LLM 调用直接出结果，人工只能事后 audit | 关键决策（High 风险、终签）必须被 runtime 强制 pause |
| 决策 payload 不可恢复 | 审批意见仅存最终态，中间决策过程丢失 | 每个决策点的 payload + reviewer + 时间戳持久化 |
| 跨会话状态丢失 | 用户关掉浏览器后回到原状态需要从头跑 | 同一个 review 在多天/多设备可继续 |
| 多 Agent 上下文污染 | 解析 / 审查 / 修订 / 引用 4 步串在同一上下文 | 上下文隔离 + supervisor 编排 |
| 没有 LLM call 级 trace | 监管来查时只能给"AI 大致是这样判断的" | LangSmith 风格 span tree + token/latency 元数据 |

## 4. Decision

### 4.1 HITL 模式选择：LangGraph `interrupt()` + `Command(resume=...)`

> 来源：[LangGraph Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)

#### 4.1.1 核心 API 模式

```python
# 关键点：interrupt() 暂停图执行 + checkpointer 保存状态 + Command(resume=...) 注入决策
from langgraph.types import interrupt, Command
from langgraph.checkpoint.postgres import PostgresSaver

def hitl_decision_node(state: ReviewState) -> Command[Literal["proceed", "abort"]]:
    """High 风险触发的人工决策点。"""
    # payload 必须 JSON-serializable；包含 rule logic 完整快照
    decision = interrupt({
        "question": "此为 High 风险条款，请确认",
        "risk_item_id": state["current_risk_item_id"],
        "rule_logic_snapshot": state["rule_logic"],   # R-1 强制引用
        "original_text": state["clause_text"],
        "severity": state["severity"],
        "playbook_ref": state["playbook_ref"],
        "allowed_decisions": ["approve", "edit", "reject"],  # R-9 不开放 auto-accept
    })
    # 决策 payload 解析（来自前端 Accept 三步弹窗的 Step 3 提交）
    return Command(
        update={"decision": decision, "decided_at": _now(), "reviewer": state["current_reviewer"]},
        goto="proceed" if decision["type"] in ("approve", "edit") else "abort",
    )
```

#### 4.1.2 三步强制映射到 04 T3 §2.2 时序

| 04 T3 §2.2 时序 | LangGraph HITL 机制 | 强制点 |
|---|---|---|
| **Step 1** "查看 rule logic" | `interrupt()` payload 必含 `rule_logic_snapshot`；前端必须等 rule logic 校验通过才能 enable checkbox | R-1 / R-4 |
| **Step 2** "二次确认 + 3 秒计时 + 签名 + 责任声明" | 前端计时器 + 表单校验；3 秒未到按钮 disable | R-4' 派生 |
| **Step 3** "落库 + 返回列表" | `Command(resume={type, signature, disclaimer_ack})` 注入；backend 校验 reviewer 角色 + RiskItem 状态 | R-4 / R-3 |

#### 4.1.3 暂停 / 恢复的生命周期

来源：LangGraph Interrupts 文档"When you call `interrupt()`..."一节：

1. `interrupt()` 触发后，**图执行在调用点精确暂停**（不是 node 边界）
2. **状态由 checkpointer 持久化**，可被恢复
3. **payload 暴露在 `stream.interrupts`**（v3 事件流）或 `result["__interrupt__"]`（invoke API）
4. **图无限等待**直到收到 `Command(resume=...)`；resume value **成为 `interrupt()` 调用的返回值**
5. **必须使用同一个 `thread_id`** 才能恢复
6. **node 在 resume 时从头执行**——`interrupt()` 之前的代码会重跑（重要：副作用必须放在 `interrupt()` 之前或之后，不能在中间）

#### 4.1.4 多 interrupt 并行处理

批量审查时（04 T2 批量子图），单次 invoke 可能触发多个并行 `interrupt()`。**使用 `interrupt.id` 配对 resume value**：

```python
# 批量审 100 份合同，每份独立 thread_id，避免单次 invoke 出现多 interrupt
# 但若必须并行：使用 resume_map = {interrupt.id: decision}
resumed = graph.stream_events(
    Command(resume={interrupt.id: decision for interrupt in stream.interrupts}),
    config=config, version="v3"
)
```

#### 4.1.5 与 04 §2.2 三种"中断"语义的对应

| 04 §2.2 中断类型 | 来源 | LangGraph 实现 | UI 语义 |
|---|---|---|---|
| T1 上传取消 | 用户行为 | `Command(resume=False)` + 写 cancelled 终态 | "取消重传" |
| T2 审核暂停 / 续跑 | 系统行为 | checkpointer 持久化 + 同 thread_id 恢复 | "暂停 / 续跑" |
| T3 误操作 30s 撤销 | 律师行为 | `update_state` 追加 correction 记录（R-3' 派生） | "撤销" |

### 4.2 多 Agent 编排：supervisor + subagent（基于 HumanInTheLoopMiddleware）

> 来源：[Human-in-the-Loop](https://docs.langchain.com/oss/python/langchain/human-in-the-loop) + [Subagents](https://docs.langchain.com/oss/python/langchain/multi-agent/subagents) + [Subgraphs](https://docs.langchain.com/oss/python/langgraph/use-subgraphs)

#### 4.2.1 决策类型与 04 T3 5 种动作的严格映射

LangChain HITL Middleware 提供 **4 种内置决策类型**：`approve` / `edit` / `reject` / `respond`。
**04 T3 §3.1 RiskItem 状态机定义 5 种动作**（Accept / Edit / Reject / Comment / Reclassify）。
**严格映射表**（这是本 ADR 的关键决策点之一）：

| 04 T3 动作 | LangChain 决策类型 | 映射规则 | 备注 |
|---|---|---|---|
| **Accept**（Step 1/2/3 强约束） | `approve` | `decisions[0].type = "approve"` | **不**直接对应：Accept 必须经过 04 T3 §2.2 三步弹窗，三步是 **前端强制**，后端只接收最终 `approve` payload；3 秒计时是前端计时器，不是 LangChain 能力 |
| **Edit**（改写条款） | `edit` | `decisions[0].type = "edit"`，`edited_action.args = {editedText, annotation}` | LangChain `edit` 语义为"修改 tool call args 后执行"，本系统将 `edit` 映射为"修改 RiskItem 关联条款 + 写 diffHash 入 AuditTrace" |
| **Reject** | `reject` | `decisions[0].type = "reject"`，`message = 拒绝理由` | 与 LangChain 默认 `reject` 一致：tool 不执行，反馈回 agent |
| **Comment** | `respond` | `decisions[0].type = "respond"`，`message = 评论内容` | **特殊映射**：Comment 业务上是"我已读，不构成决策"，映射为 `respond` 让 comment 作为 tool result 返回；**禁止**用 `respond` 否认 side-effecting 操作（按 LangChain 官方建议） |
| **Reclassify** | **不在 LangChain 4 类型中** | **不通过 LangGraph interrupt**，走**状态机显式更新 API** | Reclassify 是**业务状态变更**（severity High→Medium），不是"对 tool call 的决策"；走独立 endpoint `POST /risk-items/{id}/reclassify` + AuditTrace 追加 |

> **为何 Reclassify 不进 LangGraph interrupt**：Reclassify 是对**已生成的 RiskItem 元数据**的修改，不是对"是否执行下一步"的决策。混入会破坏 `interrupt()` 的语义清晰度（LangChain 官方建议：interrupts 用于"approve / edit / reject / respond"对 tool call 的决策）。

#### 4.2.2 supervisor 编排（解析 / 审查 / 修订 / 引用 4 subagent）

来源：Subagents 文档"In the subagents architecture, a central main agent (often referred to as a supervisor) coordinates subagents by calling them as tools"。

```python
# 4 个 subagent 通过 "task" 工具被 supervisor 调用
SUBAGENTS = {
    "parse":     parse_agent,      # 解析 Agent（OCR / 段落 / 表格 / 元数据）
    "review":    review_agent,     # 审查 Agent（规则匹配 / 风险打分）
    "redline":   redline_agent,    # 修订 Agent（diff 视图 + 改写）
    "cite":      cite_agent,       # 引用 Agent（Rule Logic + 法条引证）
}

@tool
def task(agent_name: Literal["parse", "review", "redline", "cite"], description: str) -> str:
    """派发给指定的 subagent 执行任务。每个 subagent 在自己的 context window 中运行。"""
    agent = SUBAGENTS[agent_name]
    result = agent.invoke({"messages": [{"role": "user", "content": description}]})
    return result["messages"][-1].content
```

**关键决策（subagent 模式选择）**：

| 维度 | 选择 | 理由 |
|---|---|---|
| **同步 vs 异步** | 同步（blocking） | "审查" subagent 结果是 supervisor 决策依据；T2 §3.1 顺序依赖 |
| **tool 模式** | **单 dispatch 工具**（single dispatch tool） | 4 个 subagent < 10 阈值，**enum constraint** 强类型 + system prompt 枚举更安全；避免 N 个 tool 污染 supervisor context |
| **subagent 上下文隔离** | per-invocation（默认） | 解析 / 审查 / 修订独立 context；不污染 supervisor 主对话；与 02 §4.1 借鉴 6（LangSmith trace）正交 |
| **checkpoint 模式** | supervisor `compile(checkpointer=PostgresSaver())` + subagent 不设 checkpointer | 父图持久化，子图 per-invocation 隔离；R-3 主 trace 落在 supervisor thread_id 下 |

#### 4.2.3 subgraph 嵌套（用于批量审 100 份合同）

来源：Subgraphs 文档"Subgraphs are useful for... Building multi-agent systems, Reusing a set of nodes in multiple graphs, Distributing development"。

```python
# 主图 = supervisor；每份合同 = 子图实例，namespace 隔离
class BatchReviewState(TypedDict):
    reviews: list[str]   # review_id 列表

# UC-2 批量场景：每份合同跑一个 subgraph，namespace 隔离
def fanout_to_subgraph(state):
    for review_id in state["reviews"]:
        # 关键：每份合同用独立 thread_id；namespace 自动前缀化
        subgraph.invoke(
            {"review_id": review_id},
            config={"configurable": {"thread_id": f"review-{review_id}"}}
        )
```

**子图持久化模式**（关键决策）：

| 模式 | 配置 | 用途 | 本系统选择 |
|---|---|---|---|
| **per-invocation**（默认） | `checkpointer=None` | 每次调用独立 + 父图持久化保证中断 | **✓ 选择**——supervisor subagent |
| per-thread | `checkpointer=True` | 子图累积多轮状态 | ✗（subagent 不需要跨 invocation 记忆） |
| stateless | `checkpointer=False` | 无 checkpoint，类纯函数 | ✗（失去 interrupt 能力） |

### 4.3 状态机映射：03 §4.2 状态机 ↔ LangGraph checkpointer `thread_id`

#### 4.3.1 顶层映射

| 03 §4.2 状态机 | LangGraph `thread_id` 策略 | checkpoint 含义 |
|---|---|---|
| **Document** | `thread_id = "doc-{document_id}"` | 整个上传→解析→入审核的生命周期 |
| **Review** | `thread_id = "review-{review_id}"` | 整个审核会话；HITL 中断时持久化 |
| **RiskItem** | **不独立 thread_id** | RiskItem 状态变更写入 AuditTrace + Review 主图的 state 字段；HITL interrupt 的 payload 中携带 `risk_item_id` |

**关键决策**：RiskItem **不**独立分配 `thread_id`——它是 Review 状态机的"子项"，独立 thread 会导致：
1. R-3 必留 AuditTrace 在多个 thread 分散，难以回放"一份合同的完整轨迹"
2. Accept 三步弹窗需要跨 thread 协调 `Command(resume=...)`，复杂度爆炸
3. 04 T3 §2.2 时序图显示 Issue 服务 / AuditTrace 服务都是**按 review_id** 寻址

#### 4.3.2 状态机迁移的强制实现

```python
# Review 状态机：in_progress → awaiting_human → in_progress → completed
# 关键：不存在 in_progress → completed 的"自动通过"路径（R-9）

def route_after_hitl(state) -> Literal["continue_review", "end_review", "abort"]:
    """HITL 恢复后的路由。"""
    if state["decision"]["type"] in ("approve", "edit"):
        return "continue_review"
    elif state["decision"]["type"] == "reject":
        return "abort"  # RiskItem 标 rejected，但 Review 仍可继续其他 RiskItem
    # 不存在"跳过 HITL 直通 completed"分支
```

#### 4.3.3 Awaiting human 状态的精确语义

来源：LangGraph Interrupts "After each run, check whether the graph paused; read payloads from `stream.interrupts`"。

- Review 进入 `awaiting_human` ⟺ **LangGraph 图处于"被 `interrupt()` 暂停"状态**
- Review 离开 `awaiting_human` ⟺ **调用 `Command(resume=...)` 成功**
- Review 进入 `aborted`（律师 48h 离线）⟺ **超时 cron job 调用 `Command(resume={type: "system_timeout"})` 触发 abort 分支**
- 这三种状态变更都**必须写 AuditTrace**（R-3 / R-9'）

### 4.4 持久化策略：InMemorySaver（dev） vs PostgresSaver（prod）

来源：[Memory / add-memory](https://docs.langchain.com/oss/python/langgraph/add-memory) + [Persistence](https://docs.langchain.com/oss/python/langgraph/persistence) + Human-in-the-Loop 文档"In production, use a persistent checkpointer like AsyncPostgresSaver"。

#### 4.4.1 选型决策

| 阶段 | checkpointer | 理由 |
|---|---|---|
| **开发 / 单元测试** | `InMemorySaver` | LangGraph 官方推荐"For testing or prototyping" |
| **MVP / Staging** | `PostgresSaver`（同步） | "In production, use a checkpointer backed by a database"（Memory 文档原话） |
| **生产** | `AsyncPostgresSaver`（异步） | LangChain HITL 文档原话："In production, use a persistent checkpointer like AsyncPostgresSaver" |
| **未来扩展** | `PostgresStore`（cross-thread memory） | 04 §6.2 跨会话恢复 + 律师偏好学习 |

#### 4.4.2 PostgresSaver 集成的硬约束

```python
from langgraph.checkpoint.postgres import PostgresSaver

DB_URI = "postgresql://user:pass@host:5432/doc_audit?sslmode=require"
with PostgresSaver.from_conn_string(DB_URI) as checkpointer:
    # 首次使用必须调用 setup() 创建 checkpoint 表
    # checkpointer.setup()
    builder = StateGraph(ReviewState)
    # ... 节点定义 ...
    graph = builder.compile(checkpointer=checkpointer)
```

- 首次部署必须运行 `checkpointer.setup()`（Memory 文档原话："You need to call `checkpointer.setup()` the first time you're using Postgres checkpointer"）
- `thread_id` 必须在 `config["configurable"]` 中**显式**传入；缺失会报"checkpointer cannot save state"（Persistence 文档原话）
- `checkpoint_id` 自动生成；可用于 time-travel 与故障恢复
- `checkpoint_ns` 区分父子图（`""` = 父图，`"node_name:uuid"` = 子图）——本系统用此隔离批量审的子图

#### 4.4.3 Checkpoint 频率与性能

来源：Persistence 文档"LangGraph creates a checkpoint at each super-step boundary. A super-step is a single 'tick' of the graph where all nodes scheduled for that step execute"。

- **每个 super-step 一次 checkpoint**——不是每 LLM call 一次
- 本系统的 super-step 划分：`parse → review → redline → cite → hitl_decision → finalize`
- 即每份合同产生 5-6 个 checkpoint；可承受
- pending writes 机制保证 super-step 内节点失败的恢复不需要重跑成功节点——R-3 必备

### 4.5 可观测性：LangSmith trace 集成

> 来源：[LangSmith Observability](https://docs.langchain.com/oss/python/langgraph/observability)

#### 4.5.1 启用方式

```bash
export LANGSMITH_TRACING=true
export LANGSMITH_API_KEY=<your-api-key>
export LANGSMITH_PROJECT=doc-audit-agent-prod
```

```python
import langsmith as ls
from langchain_core.tracers.langchain import LangChainTracer

# 自定义 anonymizer：屏蔽客户合同中的 PII 与机密
from langsmith.anonymizer import create_anonymizer

anonymizer = create_anonymizer([
    # 身份证号、银行卡、SSN 等敏感信息脱敏
    {"pattern": r"\b\d{17}[\dXx]\b", "replace": "<id-redacted>"},
    {"pattern": r"\b\d{4}[- ]?\d{4}[- ]?\d{4}[- ]?\d{4}\b", "replace": "<card-redacted>"},
])

tracer_client = Client(anonymizer=anonymizer)
tracer = LangChainTracer(client=tracer_client)
graph = builder.compile(checkpointer=checkpointer).with_config({'callbacks': [tracer]})
```

#### 4.5.2 Trace 必须包含的元数据（R-3 落地）

```python
response = agent.invoke(
    {"messages": [...]},
    config={
        "tags": ["doc-audit-agent", f"playbook-v{playbook_version}", f"review-{review_id}"],
        "metadata": {
            "review_id": review_id,
            "document_id": document_id,
            "reviewer_id": reviewer_id,         # 责任人
            "playbook_version": playbook_version,  # R-8 锁版本
            "tenant_id": tenant_id,             # 多租户隔离
            "environment": "production",
        }
    }
)
```

#### 4.5.3 trace 与 AuditTrace 的关系

- **LangSmith trace**：runtime 自动生成，**聚焦于 LLM call / tool call / latency / token**——用于调优、debug、监控
- **AuditTrace**（03 §4.1 实体）：**业务级不可变日志**，**聚焦于决策点 + 责任人 + 时间戳 + ruleLogicSnapshot**——用于监管回放（EU AI Act Art. 12）
- **两者映射关系**：每个 `AgentStep` 实体 = 1-2 个 LangSmith span；LangSmith span_id 写入 `AgentStep.trace_id` 字段；**任一缺失都视为违反 R-3**

## 5. Consequences

### 5.1 正向

| 收益 | 落地证据 |
|---|---|
| **合规可证（R-3）** | LangGraph checkpoint + LangSmith trace 双重记录；EU AI Act Art. 12 验收可直接拿 PDF / JSON 报告 |
| **自动日志（避免人为漏 audit）** | checkpointer 在 super-step 边界自动落盘；不需要"记得写日志" |
| **状态可恢复（跨会话）** | 同 `thread_id` + `Command(resume=...)` 即可继续；04 T2 §3.3 "跨会话恢复"开箱即用 |
| **HITL 不可绕过（R-9）** | High 风险 → `interrupt()` → 不可能跳过；LangGraph runtime 强制 pause |
| **决策 payload 强类型** | `decisions: [{type, ...}]` schema；前端必须按 schema 提交 |
| **多 Agent 上下文隔离** | subagent per-invocation 模式；不污染 supervisor |
| **LangSmith 调优** | LLM call / tool call 级别 trace；可定位慢节点、token 浪费点 |
| **故障恢复** | pending writes 机制保证 super-step 内部分失败时不重跑成功节点 |
| **time-travel debug** | `graph.get_state_history(config)` 返回完整 checkpoint 列表；R-3 反查利器 |
| **跨 thread 长期记忆**（未来） | `PostgresStore` 跨会话存律师偏好；04 §6.2 律师会签 / EX-5 仲裁可用 |

### 5.2 负向 / 风险 + 应对

| 风险 | 应对策略 | 触发条件 |
|---|---|---|
| **R-1：checkpointer 选型影响 compliance** | 必须用 `PostgresSaver` 不能用 `InMemorySaver` 进生产 | 部署 CI 强制 `if env == "prod": assert isinstance(checkpointer, PostgresSaver)` |
| **R-2：持久化开销** | PostgresSaver 写盘 ~1-3ms / checkpoint；本系统每 review 5-6 个 checkpoint；可承受 | 监控：PostgresSaver P99 latency；若 > 10ms 触发告警 |
| **R-3：HITL 衰减的 UI 风险**（auto-accept） | Accept 三步 + 3 秒计时 + 签名 + 责任声明 + 后端 reviewer 角色校验（多层防御） | 04 T3 §4.2 Step 1 不可跳 + Step 2 强制 3 秒 |
| **R-4：`interrupt()` 之前的代码会在 resume 时重跑** | 副作用（写库、发邮件）必须放在 `interrupt()` 之前或之后，不能在中间 | 04 §3.3 T2 异常 E-1 `E_LLM_TIMEOUT` 重跑时不能重复触发通知 |
| **R-5：PII 泄露到 LangSmith** | anonymizer 必装；正则覆盖身份证 / 银行卡 / 客户名 / 合同编号 | LangSmith 审计 SOP 必查 anonymizer 命中数 |
| **R-6：Reclassify 走独立 API 不经 interrupt** | 文档化映射表（§4.2.1）+ endpoint 单独 rate-limit + 写 AuditTrace | 04 T3 §3.1 EX-5 "Reclassify 后再反转" 异常路径 |
| **R-7：批量子图 namespace 污染** | 强制 `thread_id = "review-{review_id}"` 模板化；不传 thread_id 直接报错 | 04 T2 §3.3 "批量" 异常 E-5 |
| **R-8：subagent 静态发现限制** | subagent 作为 tool 时 `get_state` 拿不到子图状态——影响 debug；接受 | 04 §6.1 给后端的"状态机位置"提示 |
| **R-9：`stream.interrupts` 实时推送需要 SSE** | 后端 SSE 推送 `__interrupt__` 给前端；前端按 issue id 弹 Accept 弹窗 | 04 T3 §2.2 时序图对应 |
| **R-10：LangSmith 不可用时降级** | try/except 包 trace 初始化；失败不阻塞主流程 | 06 阶段需在 .env 加 `LANGSMITH_TRACING_OPTIONAL=true` |

## References

### LangChain 官方（≥ 3 处）

- [LangGraph Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) — `interrupt()` / `Command(resume=...)` / checkpointer / `thread_id` 机制（覆盖 04 T3 §2.2 三步时序）
- [Human-in-the-Loop](https://docs.langchain.com/oss/python/langchain/human-in-the-loop) — `HumanInTheLoopMiddleware` + 4 种决策类型（approve / edit / reject / respond）+ `AsyncPostgresSaver` 生产建议（覆盖 04 T3 §4.2 Accept 三步弹窗）
- [Subagents](https://docs.langchain.com/oss/python/langchain/multi-agent/subagents) — supervisor agent + subagent 编排 + 上下文隔离（覆盖 04 T1 §3.2 多步解析）
- [Subgraphs](https://docs.langchain.com/oss/python/langgraph/use-subgraphs) — 子图编排 + namespace 隔离 + per-invocation persistence（覆盖 03 §5.1 端到端主流程）
- [LangSmith Observability](https://docs.langchain.com/oss/python/langgraph/observability) — trace span + LLM call + tool call + anonymizer（覆盖 03 R-3 必留 AuditTrace）
- [Agentic RAG](https://docs.langchain.com/oss/python/langgraph/agentic-rag) — `generate_query_or_respond` / `grade_documents` / `rewrite_question` / `generate_answer`（覆盖 04 T1 §3.1 解析后多跳检索）
- [Memory / add-memory](https://docs.langchain.com/oss/python/langgraph/add-memory) — short-term / long-term memory + checkpointing（覆盖 04 T3 §2.2 Accept 三步时序的"决策上下文保留"）
- [Persistence](https://docs.langchain.com/oss/python/langgraph/persistence) — checkpoint / super-step / thread / store（覆盖 §4.4 持久化策略）

### 内部章节

- 03 §6.1 R-3 必留 AuditTrace / R-4 Accept 三步 / R-6 签章责任红线 / R-9 HITL 不可绕过
- 03 §6.2 R-3' 派生 / R-4' 派生（3 秒计时） / R-9' 派生（律师超时）
- 03 §4.2 Review 状态机 + RiskItem 状态机
- 03 §5.1 端到端主流程图（含 HITL 节点 G）
- 04 §6.1 状态机位置（T1/T2/T3 拼接）
- 04 T3 §2.2 Accept 三步时序
- 04 T3 §3.1 RiskItem 状态机（6 态）
- 04 T3 §3.2 Review 状态机（5 态）
- 04 T3 §4.2 Accept 三步弹窗
- 04 T3 §3.3 异常分支 EX-1 至 EX-9
- 02 §4.2 避坑 1（auto-accept） / 避坑 3（trace） / 避坑 5（无 trace 的多 Agent）
- 01 §4.2 596 起法律 AI 幻觉程序 + Sullivan & Cromwell 2026-04 道歉

### 配套 ADR（本阶段其他产出）

- **后端总览**（Teammate 1）：`docs/06_系统架构设计/architecture-overview-v1.0.md`
- **04 段交互链路总览**（Lead）：`docs/04_核心交互链路设计/interaction_summary.md`
- **本 ADR 不写 `docs/04_核心交互链路设计/langchain_hitl_arch-v1.0.md`**（Lead 范围）
