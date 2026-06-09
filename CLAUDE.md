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
