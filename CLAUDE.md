# CLAUDE.md — Doc Audit Agent

## 项目概述

文档审计 Agent：按 SDD（规范驱动开发）流程，对文档进行审计、评审、生成报告。

---

## 三大根目录职责边界

| 目录 | 职责 | 不应包含 |
|---|---|---|
| `frontend/` | 前端代码、组件、页面、构建产物 | 后端业务逻辑、数据库迁移、`.env` 真实值 |
| `backend/`  | 后端服务、API、领域模型、数据库 schema | 静态前端资源、UI 组件 |
| `docs/`     | 全部稳定知识（产品 / 架构 / 工程 / 规则 / ADR） | 生成的临时报告、源代码 |

详见 [`docs/00_setup/project_rules.md`](docs/00_setup/project_rules.md) §2。

---

## 核心约束

- **后端配置统一通过 `.env` 管理** — 禁止硬编码密钥 / URL / 端口；提交时只提交 `.env.example`，真实 `.env` 已 `.gitignore`。
- **后端使用 `uv` 管理 Python 虚拟环境与依赖** — `pyproject.toml` 是依赖声明的真相源；`uv.lock` 提交到 git。
- **Agent Team 每个阶段都必须有明确的输出文件** — 路径在 [`docs/00_setup/project_rules.md`](docs/00_setup/project_rules.md) §4 中定义。
- **复杂任务优先 Plan 再实施** — 跨 ≥2 个 docs 分层、≥3 个文件改动、引入新依赖、修改 API 契约 / 数据模型 / 部署方案时，必须先 `EnterPlanMode` 写计划 + `ExitPlanMode` 获批后再执行。
- **写代码前先读规则** — 任何 `frontend/` / `backend/` 的实现前，先读 [`docs/00_setup/project_rules.md`](docs/00_setup/project_rules.md)。

---

## Agent Team

3 个 skill 位于 `.claude/skills/`，按维度并行调度：

| Skill | 角色 | 触发 |
|---|---|---|
| `doc-review` | 评审规格 / 需求 / 产品简 | 评审、审计、校验产品文档 |
| `arch-audit` | 评审架构 / 领域 / API 契约 / 数据模型 | 评审架构类文档 |
| `report-gen` | 生成审计报告 / SDD 规格 / 合规文档 | 需要产出结构化文档时 |

跨多维度任务并行调用 + 合成结果的工作流见 `project_rules.md` §4。

---

## 文档结构

13 个分层目录，详见 [`docs/00_setup/project_rules.md`](docs/00_setup/project_rules.md) §1.2：

`00_setup` → `01_业务调研` → `02_竞品分析` → `03_业务问题建模` → `04_核心交互链路设计` → `05_产品原型规范` → `06_系统架构设计` → `07_数据模型` → `08_API规范` → `09_前端实现计划` → `10_后端实现计划` → `11_联调` → `12_发布和部署`

---

## 详细规则

见 [`docs/00_setup/project_rules.md`](docs/00_setup/project_rules.md)

---

## 本地启动 · 前端

> 当前可用的"前端"产物是 `artifacts/prototype/`（09 阶段产出的单文件 HTML 原型；纯前端 Mock，零依赖、零构建、浏览器即开）。
> 按 [`docs/00_setup/project_rules.md`](docs/00_setup/project_rules.md) §8.2，`frontend/` 目录在 09 阶段完成前保持空（仅含 `.gitkeep`），**不要**把 prototype 移动进 `frontend/`。

### 路径

```
项目根/
├── frontend/                    ← 空（per §8.2）
└── artifacts/
    └── prototype/               ← 前端 UI 原型（唯一可用）
        ├── index.html           ← 入口
        ├── styles.css           ← 设计系统
        ├── app.js               ← 路由 + 12 页面 + 6 弹窗 + Mock API
        └── README.md            ← 使用说明 + 路由 + 50 端点对账
```

### 启动方式

**方式 1 · 直接双击（最快）**

```bash
# Windows
start d:\_project\vibe_coding\doc-audit-agent\artifacts\prototype\index.html

# Mac
open artifacts/prototype/index.html
```

**方式 2 · 起本地 HTTP server（推荐，避免 file:// 限制）**

```bash
cd d:\_project\vibe_coding\doc-audit-agent\artifacts\prototype

# Python 3
python -m http.server 8000
# 浏览器访问 http://localhost:8000
```

**方式 3 · VSCode Live Server 插件**

右键 `artifacts/prototype/index.html` → "Open with Live Server"

### 启动后访问的路径（hash 路由）

| URL hash | 页面 | Teammate 归属 |
|---|---|---|
| `#/` | P-01 首页 / Dashboard | T1 |
| `#/upload` | P-02 上传页 | T1 |
| `#/upload/progress/12345` | P-03 解析进度 | T1 |
| `#/upload/batch/555/progress` | P-04 批量解析 | T1 |
| `#/review/33333/progress` | P-05 审核中页 | T2 |
| `#/review/33333/issues` | P-07 Issue 列表 | T2 |
| `#/review/33333/sign` | P-08 终签页 | T3 |
| `#/history` | P-11 历史合同 | T1 |
| `#/notifications` | P-12 通知中心 | T1 |
| `#/export` | P-10 审计导出 | T2 |
| `#/playbook` | P-09（**未派发** — 占位页） | — |

> 不需要 `npm install` / `pnpm install` / `pip install` — 原型是零依赖纯静态。

---

## 本地启动 · 后端

> 后端 MVP 在 `backend/`，由 4 个 Teammate 落地（10 阶段），使用 `uv` 管理依赖 + `FastAPI` + `LangGraph`。

### 路径

```
项目根/
└── backend/                     ← 后端 MVP
    ├── pyproject.toml           ← 依赖声明（uv 锁定）
    ├── uv.lock                  ← 锁定文件（提交）
    ├── .env.example             ← 模板（AGNES_API_KEY 占位）
    ├── .env                     ← 真实值（gitignore）
    ├── src/doc_audit_agent/     ← 49 个 .py 文件（API + domain + services + workflow）
    └── tests/                   ← 16 个 .py 文件（127 个用例，91% 通过）
```

### 启动方式

```bash
cd d:\_project\vibe_coding\doc-audit-agent\backend

# 1) 装依赖（首次）
uv sync --extra dev

# 2) 启动 dev server
uv run uvicorn doc_audit_agent.main:app --host 127.0.0.1 --port 8000

# 3) 跑测试
uv run pytest tests/ -v

# 4) 灌入种子数据（可选）
uv run python scripts/seed_data.py
```

### 启动后访问的端点

| URL | 用途 |
|---|---|
| `http://localhost:8000/api/v1/health` | 健康检查 |
| `http://localhost:8000/docs` | OpenAPI Swagger UI（50 端点） |
| `http://localhost:8000/redoc` | ReDoc 文档 |

### 环境要求

- Python ≥ 3.11
- `uv` ≥ 0.11（`pip install uv` 或 `winget install astral-sh.uv`）
- `.env` 文件中含 `AGNES_API_KEY=sk-...`（已有真实 key）

> MVP 测试用 SQLite（自动建表），LLM 调用全部 mock。生产切 Postgres + 真实 agnes API。
