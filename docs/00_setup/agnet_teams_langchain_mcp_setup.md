# Agent Teams × LangChain MCP 环境检查与梳理

> 本文档由 Claude Code 在 `doc-audit-agent` 仓库中实地检查 + LangChain 官方文档 MCP 检索生成。
> 创建日期:2026-06-09

---

## 1. Claude Code Agent Teams — 环境检查

### 1.1 检查结论:已就绪 ✅

| 检查项 | 结果 | 证据 |
|---|---|---|
| 全局权限 | ✅ 已开启 | `.claude/settings.local.json` 中 `globalSettings.permissions.bash = "allowed"` |
| 用户级权限 | ✅ 已开启 | `.claude/settings.local.json` 中 `userSettings.permissions.tools` 包含 `Bash / Edit / Write / Read / Glob / Grep / WebFetch / WebSearch` |
| Skills 目录 | ✅ 存在 | `.claude/skills/` 下已注册 3 个 skill |
| Skills 清单 | ✅ 完整 | `arch-audit / doc-review / report-gen` 三个角色齐备 |
| AGENTS.md | ✅ 存在 | 已说明 Codex 入口规则、Agent Teams 分工与 Codex Areas |

### 1.2 当前项目的 Agent Teams 结构

```
.claude/
├── settings.local.json       # 全局 + 用户级权限
└── skills/
    ├── arch-audit/           # Architecture Auditor — 架构与领域模型审计
    ├── doc-review/           # Doc Reviewer — 规格、需求、产品简审计
    └── report-gen/           # Report Generator — 审计报告、SDD 规格、合规文档生成
```

**并行编排模式**(来自 `AGENTS.md`):
> 当任务跨多个领域时,并行运行 skill 处理独立维度,然后再综合结果。

对应到本项目:
- 评审文档 → `doc-review`
- 评审架构 → `arch-audit`
- 输出报告 → `report-gen`

---

## 2. LangChain MCP — 接入情况

### 2.1 检查结论:已接入 ✅

当前会话中,以下两个 LangChain MCP 工具可用(已通过实际调用验证):

- `mcp__docs-langchain__search_docs_by_lang_chain` — 在 `docs.langchain.com` 知识库上做语义检索
- `mcp__docs-langchain__query_docs_filesystem_docs_by_lang_chain` — 在沙箱化的文档文件系统里执行 `rg / cat / head / tree` 等只读命令

本次报告所有 LangChain 引用都来自这两个工具的实时检索结果,不是模型记忆。

### 2.2 ⚠️ 关键澄清:"LangChain MCP" 的两种含义

在 LangChain 生态中,**"MCP"** 一词同时指代两个完全不同层次的东西,文档检索和后续开发时需要明确区分:

| 层次 | 名称 | 作用 | 适用对象 |
|---|---|---|---|
| **L1 · 客户端库** | `langchain-mcp-adapters`(Python) / `@langchain/mcp-adapters`(JS) | 让 LangChain / LangGraph / Deep Agents **消费** 任何 MCP 服务器暴露的工具(数据库、API、文件系统等) | 应用开发者,在代码里 `import` |
| **L2 · 文档/平台 MCP** | `docs.langchain.com` MCP + LangSmith Remote MCP | 把 LangChain 官方文档、LangSmith 平台能力以 MCP 协议**暴露**给 Claude/VSCode 等 IDE | 主机端配置,用来给模型挂实时知识 |

**本次会话使用的就是 L2** —— 它让我们能直接读到最新官方文档,因此结论里说的"获取官方最新文档规范"是 L2 的作用,不是 `langchain-mcp-adapters` 这个客户端库的作用(后者是用来**给应用接 MCP 工具**,不是给模型接文档的)。

---

## 3. LangChain MCP 适配器(L1)的作用

来源:`/oss/python/langchain/mcp.mdx` / `/oss/javascript/langchain/mcp.mdx`(本次 MCP 实时检索)

### 3.1 一句话定义

> **MCP(Model Context Protocol)** 是一个开放协议,标准化了应用向 LLM 提供**工具**和**上下文**的方式。LangChain 借助 `langchain-mcp-adapters`,让 agent 能使用任何 MCP 服务器上定义的工具。

### 3.2 核心组件

| 组件 | 角色 |
|---|---|
| `MultiServerMCPClient` | 统一管理多个 MCP 服务器的客户端 |
| `client.get_tools()` | 把 MCP 服务器的工具转成 LangChain 的 `BaseTool`,直接喂给 `create_agent` |
| `client.session("name")` | 显式创建长连接 session(给有状态服务器用) |
| Transports | `stdio`(本地子进程) / `http`(Streamable HTTP) / `sse`(已废弃) |
| `auth` / `headers` | 自定义鉴权(httpx.Auth)、请求头透传 |
| Structured content | 服务器返回 `structuredContent` 时,适配器包装成 `MCPToolArtifact`,挂在 `ToolMessage.artifact` |

### 3.3 标准用法

```python
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain.agents import create_agent

client = MultiServerMCPClient({
    "math":    {"transport": "stdio", "command": "python", "args": ["/path/to/math_server.py"]},
    "weather": {"transport": "http",   "url": "http://localhost:8000/mcp"},
})

tools = await client.get_tools()                        # MCP 工具 → LangChain 工具
agent = create_agent("claude-sonnet-4-6", tools)
```

**默认是无状态的**:每次工具调用都新建一个 `ClientSession`,跑完即清理。要保留状态需要用 `client.session("server_name")` 显式管理 session。

### 3.4 还能反过来用

Agent Server 实现了 MCP,**LangGraph agent 自身**可以以 `/mcp` 端点(Streamable HTTP)被**作为 MCP 工具**暴露出去,被任何兼容 MCP 的客户端调用。详见 `langsmith/server-mcp`。

---

## 4. LangGraph `interrupt` 的作用

来源:`/oss/python/langchain/frontend/human-in-the-loop.mdx`、`/langsmith/add-human-in-the-loop`、`/oss/python/langgraph/interrupts`(本次 MCP 实时检索)

### 4.1 一句话定义

> **interrupt** 是 LangGraph 在图执行过程中插入的**显式暂停点**:图把控制权交还给客户端,带出一段 payload 等待人类决策,然后用 `Command(resume=...)` 继续执行。

它是 LangGraph **持久化层**(checkpointer)之上的能力,不是 LangChain Agent 独有的。

### 4.2 两种使用方式

| 方式 | 适用场景 | API |
|---|---|---|
| **底层原语** `interrupt(payload)` | 自定义 HITL 节点;在图里手动决定"这里需要人工" | `from langgraph.types import interrupt, Command` |
| **上层中间件** `HumanInTheLoopMiddleware(interrupt_on={...})` | 想给 LangChain agent 的 tool call 加审批策略 | `from langchain.agents.middleware import HumanInTheLoopMiddleware` |

底层 `interrupt` 节点示意:

```python
from langgraph.types import interrupt, Command

def human_node(state):
    value = interrupt({"text_to_revise": state["some_text"]})  # 暂停,把 payload 交给客户端
    return {"some_text": value}                                  # resume 后,value = 人类输入
```

### 4.3 三层交互对象(以 v2 stream 为准)

- `result.interrupts` — 中断列表,每个元素带 `value.action_requests` + `value.review_configs`
- `stream.interrupted` / `stream.interrupts` — 流式事件里检测中断
- `Command(resume=...)` — 重新调一次 invoke 就能恢复

### 4.4 前端集成

LangChain React SDK 提供了 `useStream` hook,流程是:

```
agent 暂停 → stream.interrupt 出现 → UI 渲染审批卡 → 用户点 approve/reject/edit
        → stream.submit({decisions:[...]}) → agent 从断点继续
```

---

## 5. Human-in-the-Loop 端到端流程

来源:`/oss/python/langchain/human-in-the-loop.mdx` / `/oss/python/deepagents/human-in-the-loop`(本次 MCP 实时检索)

### 5.1 适用判定

> 当工具调用可能是**敏感/不可逆**(写文件、执行 SQL、删数据、发邮件)时,需要人在执行前审批。

### 5.2 4 种决策类型

| 决策 | 行为 | 典型场景 |
|---|---|---|
| ✅ `approve` | 原样执行 | 邮件草稿没问题,直接发 |
| ✏️ `edit` | 修改参数后再执行 | 把收件人改一下再发 |
| ❌ `reject` | 不执行,把 feedback 写回对话 | 拒绝删文件,告诉模型别再试 |
| 💬 `respond` | 跳过执行,把人类消息当作 tool 结果 | "ask_user" 工具让人类直接回答 |

⚠️ **不要用 `respond` 去拒绝有副作用的 tool** —— 它的消息会被当作"成功的 tool 结果"。

### 5.3 端到端流程(8 步)

```
1. 配中间件
   create_agent(..., middleware=[HumanInTheLoopMiddleware(interrupt_on={...})],
                checkpointer=InMemorySaver())            # 必须配 checkpointer

2. 配 thread_id
   config = {"configurable": {"thread_id": "some_id"}}   # 关联会话线程,中断后能恢复

3. 第一次 invoke
   result = agent.invoke({messages: [...]}, config=config, version="v2")
                                                       # 跑到匹配策略的工具 → 抛 interrupt

4. 读取中断
   result.interrupts                                    # 拿到 action_requests + review_configs

5. 渲染审批 UI
   给人类看:工具名 / 参数 / 允许的决策集合(approve/edit/reject/respond)

6. 收集决策
   decisions = [{"type": "approve"}] 或
               [{"type": "edit", "edited_action": {"name": "...", "args": {...}}}] 或
               [{"type": "reject", "message": "..."}]

7. 恢复执行
   agent.invoke(Command(resume={"decisions": decisions}), config=config, version="v2")
                                                       # 注意 config 必须用同一个 thread_id

8. 图继续 → 工具执行(或跳过) → 模型继续推理
```

### 5.4 配置策略(interrupt_on 三种值)

```python
HumanInTheLoopMiddleware(
    interrupt_on={
        "write_file":  True,                                          # 全部决策都允许
        "execute_sql": {"allowed_decisions": ["approve", "reject"]},  # 不允许 edit
        "read_data":   False,                                         # 安全操作,不打断
    },
    description_prefix="Tool execution pending approval",
)
```

**进阶 · 条件中断**(langchain>=1.3.3):用 `when` 谓词按参数判定是否需要人工,例如"SQL 必须是 SELECT 才放行"、"写文件必须在 `/workspace/` 下"。

### 5.5 配套中间件

`PatchToolCallsMiddleware`(已在 Deep Agents 默认栈里)会在 run 被取消/中断时**自动修复消息历史**,避免无效的 tool_call 留在 messages 里。

---

## 6. 结论

### 6.1 直接结论(回应原命题)

> **LangChain MCP 主要负责获取官方最新的文档规范** —— 这只对了一半。

- ✅ **对的一半**:本次会话挂的就是 **LangChain 官方文档 MCP(L2)**,它的作用确实是把 `docs.langchain.com` 的最新内容实时暴露给模型,确保检索结果与官方版本一致、避免训练数据滞后。
- ❌ **不完整的地方**:`langchain-mcp-adapters`(L1)这个库是给**应用代码**用的 —— 它的作用是让 LangChain/LangGraph/Deep Agents 通过标准 MCP 协议**消费外部 MCP 服务器**(数据库、API、文件系统)暴露的工具,**不是给模型接文档的**。两者都叫"LangChain MCP",但层级不同。

### 6.2 一句话总结(本项目语境下)

- **Agent Teams**:本项目用 `.claude/skills/{arch-audit, doc-review, report-gen}` 三个 skill 组成的多 agent 框架,串并行均可。
- **LangChain MCP**:
  - **本会话用到的 MCP**(L2 · 文档侧)= 给模型挂实时官方文档,避免幻觉/过期。
  - **应用开发用到的 MCP**(L1 · 适配器库)= 给 LangChain agent 装外部 MCP 工具,需要用 `langchain-mcp-adapters`。
- **LangGraph `interrupt`**:图执行里的显式暂停点,通过 checkpointer + thread_id 持久化,再用 `Command(resume=...)` 恢复。
- **Human-in-the-Loop**:在 `create_agent` 上挂 `HumanInTheLoopMiddleware`,用 `interrupt_on` 圈出敏感工具,4 种决策(approve/edit/reject/respond)由人类审批,审批后用 `Command(resume=...)` 续上。

### 6.3 本项目使用建议

| 场景 | 建议 |
|---|---|
| Agent 跑审计/审规格任务需要引用 LangChain 官方文档 | 继续用 L2 文档 MCP(就是当前这套) |
| 后续给 audit agent 接外部工具(读 GitLab 仓库、查 Jira、发飞书通知) | 用 L1 `langchain-mcp-adapters` 写 MultiServerMCPClient |
| 任何"写操作"类工具 | 在 `create_agent` 上挂 `HumanInTheLoopMiddleware`,要求人类审批 |
| 中间件栈要随 agent 一起搬进 LangGraph 子图 | 不用动,HITL 中间件天然随 agent 节点走,见 `/oss/python/langchain/middleware/overview` |

---

## 7. 引用来源(均来自 LangChain 官方文档 MCP 实时检索)

| # | 页面 | 用途 |
|---|---|---|
| 1 | `/oss/python/langchain/mcp.mdx` | `langchain-mcp-adapters` 客户端库 |
| 2 | `/oss/javascript/langchain/mcp.mdx` | `@langchain/mcp-adapters` 客户端库 |
| 3 | `/oss/python/langchain/human-in-the-loop.mdx` | HITL 中间件、4 种决策类型 |
| 4 | `/oss/javascript/langchain/frontend/human-in-the-loop.mdx` | 前端 `useStream` + 审批卡 |
| 5 | `/oss/python/langchain/middleware/overview.mdx` | 中间件嵌入 LangGraph 子图 |
| 6 | `/oss/python/langgraph/interrupts.mdx` | 流式事件里的 `stream.interrupted` |
| 7 | `/langsmith/add-human-in-the-loop.mdx` | 底层 `interrupt()` + LangGraph SDK 恢复 |
| 8 | `/oss/python/deepagents/human-in-the-loop.mdx` | Deep Agents 的 `interrupt_on` 参数 |
| 9 | `/oss/python/deepagents/customization.mdx` | MCP tools + 默认中间件栈 |
| 10 | `/langsmith/server-mcp.mdx` | Agent Server `/mcp` 端点(Streamable HTTP) |
| 11 | `/langsmith/langsmith-remote-mcp.mdx` | LangSmith Remote MCP 平台能力 |
