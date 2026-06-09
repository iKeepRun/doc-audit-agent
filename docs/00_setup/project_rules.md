# 项目规则（Project Rules）

> 权威规则文档。根 `CLAUDE.md` 指向这里；任何与本文档冲突的做法以本文档为准。
> 维护原则：规则变更需先在本文件留痕，再改对应实现；不允许"代码里偷偷绕过规则"。

---

## 1. 项目结构

### 1.1 根目录布局

```text
doc-audit-agent/
├── CLAUDE.md                  # 入口：项目概述 + 三大目录边界 + 核心约束
├── AGENTS.md                  # Agent 入口阅读顺序
├── .env.example               # 环境变量模板（提交；不包含真实值）
├── .gitignore
├── .claude/
│   ├── settings.local.json
│   └── skills/                # Agent Team skills（doc-review / arch-audit / report-gen）
│
├── frontend/                  # 前端代码（09_前端实现计划 起产出）
├── backend/                   # 后端代码（10_后端实现计划 起产出）
│
├── docs/                      # 全部稳定知识（见 1.2）
│
├── specs/                     # （可选）特性级 SDD 规格，按 active / backlog / completed 管理
└── artifacts/                 # （可选）生成产物：reports / audits / screenshots
```

### 1.2 `docs/` 13 个分层目录

| # | 目录 | 一句话用途 |
|---|---|---|
| 00 | `00_setup/` | 项目规则、初始化文档、工具链说明（**本文件所在层**） |
| 01 | `01_业务调研/` | 业务背景、用户画像、市场与痛点 |
| 02 | `02_竞品分析/` | 竞品矩阵、差异化、借鉴/避坑 |
| 03 | `03_业务问题建模/` | 领域概念、业务流程、业务规则 |
| 04 | `04_核心交互链路设计/` | 用户旅程、状态机、异常分支、线框 |
| 05 | `05_产品原型规范/` | 视觉规范、组件库、页面模板、交互模式 |
| 06 | `06_系统架构设计/` | 架构图、技术选型、模块边界、NFR、ADR |
| 07 | `07_数据模型/` | ER 图、Schema、索引、约束、迁移 |
| 08 | `08_API规范/` | 协议、OpenAPI、错误码、鉴权、版本 |
| 09 | `09_前端实现计划/` | 前端任务拆分、路由表、组件树、排期 |
| 10 | `10_后端实现计划/` | 后端任务拆分、服务边界、排期、`.env` 清单 |
| 11 | `11_联调/` | 联调用例、Mock、问题清单、契约回归 |
| 12 | `12_发布和部署/` | 环境、CI/CD、Runbook、监控、应急 |

每层的输入/输出/产物详见各层 `index.md`。

---

## 2. 三大根目录职责边界

| 目录 | 职责 | 允许的产物 | 禁止的产物 |
|---|---|---|---|
| `frontend/` | 用户界面 | 组件、页面、状态管理、路由、构建产物、测试、Storybook | 后端业务逻辑、数据库迁移、`.env` 真实值 |
| `backend/` | 服务端 | API、领域模型、ORM/Schema、迁移、worker、`.env.example` 模板 | 静态前端资源、UI 组件、文档正文 |
| `docs/` | 稳定知识 | 产品/架构/工程文档、规范、ADR、模板 | 临时草稿、生成的报告（用 `artifacts/`）、源代码 |

**跨层访问规则：**
- `frontend/` 只能通过 `08_API规范` 暴露的接口与 `backend/` 交互；禁止直接访问数据库或第三方密钥。
- `backend/` 是 API 契约的唯一所有者；frontend 提需求时改 `08_API规范` → 后端实现更新。
- `docs/` 任何规范的变更要走对应分层（不允许在代码里偷偷改规范）。

---

## 3. 后端规范

### 3.1 `.env` 配置管理

| 做什么 | 不做什么 |
|---|---|
| 所有环境相关配置走环境变量（数据库 URL、API Key、第三方端点、开关） | 在代码里硬编码密钥、URL、端口、账号 |
| 提供 `.env.example` 模板，列出所有 key + 示例占位（**不含真实值**） | 提交真实的 `.env`（已 `.gitignore`） |
| 本地 `.env` 通过启动脚本加载（`uv run python ...` 前 `set -a; source .env; set +a` 或框架自带机制） | 把 `.env` 内容复制到 README / 文档 / 注释 |
| 生产/预发环境的真实值由部署平台注入（K8s Secret、Vault、CI Variable…） | 在前端代码里读 `.env`（会暴露给浏览器） |
| 密钥轮换流程记录在 `12_发布和部署/` | 把临时测试用的密钥写进 git 历史 |

**首次落地时机：** `10_后端实现计划` 启动时即生成 `backend/.env.example` 并固化在文档里。

### 3.2 `uv` 虚拟环境与依赖管理

| 做什么 | 不做什么 |
|---|---|
| 使用 `uv` 管理 Python 虚拟环境与依赖（`uv` 已是 Python 生态最快的 resolver 之一） | 用 `pip` + `venv` 混搭、或者把 `requirements.txt` 当成唯一真相源 |
| 依赖声明写在 `pyproject.toml`（`[project.dependencies]` / `[project.optional-dependencies]`） | 把依赖散落在多个 `requirements*.txt` |
| 锁定文件 `uv.lock` 提交到 git，保证可复现 | `.gitignore` 掉 `uv.lock` |
| 常用命令：`uv venv` / `uv sync` / `uv add <pkg>` / `uv run <cmd>` | 手动激活 venv 后再 `pip install`（绕开锁文件） |
| CI / 生产环境用 `uv sync --frozen` 确保严格按锁文件安装 | 在生产环境 `uv add`（会修改锁文件） |

**首次落地时机：** 与 `3.1` 同步。

### 3.3 后端目录结构（建议）

```text
backend/
├── .env.example
├── pyproject.toml             # 依赖声明 + 项目元数据
├── uv.lock                    # 锁定文件（提交）
├── README.md                  # 本地启动、迁移、跑测试的命令
├── src/
│   └── <package>/
│       ├── main.py            # 入口
│       ├── api/               # 路由 / handler
│       ├── domain/            # 领域模型、service
│       ├── infra/             # DB、cache、消息队列
│       └── config.py          # 读 .env 的 settings
├── migrations/                # 数据库迁移
├── tests/
│   ├── unit/
│   ├── integration/
│   └── e2e/
└── scripts/                   # 一次性运维脚本
```

---

## 4. Agent Team 阶段输出矩阵

> 每个 skill 阶段**必须**有明确输出文件，禁止"输出在对话里、没落盘"。

| Skill | 触发条件 | 输入（来自） | 输出文件 | 输出路径 |
|---|---|---|---|---|
| `doc-review` | 评审规格 / 需求 / 产品简 | `01_业务调研/` + `03_业务问题建模/` + `04_核心交互链路设计/` | 评审报告（缺口、验收风险、范围） | `artifacts/reports/doc-review-YYYYMMDD.md` |
| `arch-audit` | 评审架构 / 领域 / API | `06_系统架构设计/` + `07_数据模型/` + `08_API规范/` | 架构审计报告（边界、依赖、设计缺口） | `artifacts/reports/arch-audit-YYYYMMDD.md` |
| `report-gen` | 生成审计 / SDD / 合规文档 | 任意 `docs/XX_*/index.md` 或 active spec | 报告或 SDD 规格 | `artifacts/reports/...` 或 `specs/active/SPEC-YYYYMMDD-name.md` |

**并行编排模式：** 当一个任务跨多维度（如同时评审产品 + 架构），并行调用 `doc-review` 与 `arch-audit`，再由 `report-gen` 合成一份总报告。

**产物完整度门槛：** 报告里必须包含 ID 列表 + 严重度（P0/P1/P2）+ 修复建议；不允许"概述式"无具体 ID 的报告。

---

## 5. Plan 优先原则

### 5.1 触发条件

出现以下任意一条，**必须**先 `EnterPlanMode` 写计划 + `ExitPlanMode` 等用户批准，再实施：

- 跨 ≥ 2 个 `docs/` 分层
- 涉及 ≥ 3 个文件的非平凡改动
- 引入新依赖（`pyproject.toml` / `package.json` 变更）
- 修改 `08_API规范`（破坏性变更）
- 修改 `07_数据模型`（含迁移）
- 修改 `12_发布和部署`（影响线上）

### 5.2 流程

1. **进入计划** — `EnterPlanMode`（进入只读模式）
2. **探索与设计** — 读相关 `docs/`、现有代码、参考实现
3. **写入计划** — 写到 plans 目录下的 plan 文件
4. **请求批准** — `ExitPlanMode`（不要用 AskUserQuestion 询问"计划是否 OK"）
5. **实施** — 批准后按计划执行
6. **收尾** — 验证 + 落盘输出

### 5.3 计划文件应包含

- **Context** —— 这次改动为什么做、解决什么问题
- **变更清单** —— 新建 / 修改 / 删除的文件
- **关键文件** —— 需要重点关注路径（含行号）
- **复用** —— 项目内已有的函数 / 工具 / 模板
- **验证方式** —— 如何端到端验证

---

## 6. SDD 文档分层工作流

```text
01_业务调研 ─┐
             ├─→ 02_竞品分析 ─┐
             │                ├─→ 03_业务问题建模 ─┐
             │                │                    ├─→ 04_核心交互链路设计 ─┐
             │                │                    │                         ├─→ 05_产品原型规范 ─┐
             │                │                    │                         │                      │
             │                │                    │                         │                      ▼
             │                │                    │                         │                  06_系统架构设计
             │                │                    │                         │                      │
             │                │                    │                         │                      ├─→ 07_数据模型
             │                │                    │                         │                      ├─→ 08_API规范
             │                │                    │                         │                      │
             │                │                    │                         │                      ├─→ 09_前端实现计划 ─┐
             │                │                    │                         │                      │                  ├─→ 11_联调
             │                │                    │                         │                      └─→ 10_后端实现计划 ─┘
             │                │                    │                         │                                              │
             │                │                    │                         │                                              ▼
             │                │                    │                         │                                         12_发布和部署
```

任何"逆向"修改（如下游实现推动上游规范变更）需要回写对应 `docs/XX_*/index.md` 与具体文档，并在 `99-decisions/`（如启用）留 ADR。

---

## 7. 命名与不可混合规则（吸收自旧 `workspace-convention.md`）

### 7.1 固定命名

| 路径 | 命名规则 | 说明 |
|---|---|---|
| `docs/00_setup/index.md` | 固定 | 00_setup 目录索引 |
| `docs/00_setup/project_rules.md` | 固定 | 本文件，权威规则 |
| `docs/00_setup/agnet_teams_langchain_mcp_setup.md` | 固定 | 历史归档，保留 |
| `docs/XX_*/index.md` | 固定 | 各层索引，**所有 docs/ 子目录必须有** |
| `docs/XX_*/<类型>-YYYYMMDD-<主题>.md` | 日期+主题 | 层内具体文档 |
| `specs/active/SPEC-YYYYMMDD-name.md` | 日期+特性 | 活跃 SDD 规格 |
| `artifacts/reports/<skill>-YYYYMMDD.md` | 技能+日期 | Agent 报告产物 |

### 7.2 文件职责边界

| 区域 | 责任 | 不应包含 |
|---|---|---|
| `CLAUDE.md` | 项目入口、核心约束 | 详细规则、SDD 流程图 |
| `AGENTS.md` | Agent 入口阅读顺序 | 项目历史、详细规范 |
| `docs/00_setup/project_rules.md` | **权威规则** | 临时草稿、未决议题 |
| `docs/XX_*/` | 当前层的所有稳定知识 | 临时草稿、其他层的内容 |
| `frontend/` | 前端代码 | 后端逻辑、`.env` 真实值、文档正文 |
| `backend/` | 后端代码 | 前端资源、文档正文 |
| `artifacts/` | 生成的报告、截图 | 源代码、长期知识 |
| `specs/` | 特性级 SDD 规格 | 全局架构规则、永久产品概览 |

### 7.3 不可混合规则

| 规则 | 说明 |
|---|---|
| 不在 `CLAUDE.md` / `AGENTS.md` 写完整规则 | 它们只是入口，详细规则放 `docs/00_setup/project_rules.md` |
| 不在 `docs/` 放临时草稿 | 草稿放 `specs/backlog/` |
| 不在 `artifacts/` 放源代码 | `artifacts/` 仅做输出 |
| 不提交真实 `.env` | 只提交 `.env.example` |
| 不绕过 `docs/XX_*/` 改规范 | 改规范必须回到对应 docs 分层并更新 `index.md` |
| 不让 `frontend/` 直接访问数据库或第三方密钥 | 全部走 `08_API规范` |
| 不混用 `pip` + `uv` | 后端统一用 `uv` |
| 不省略 Agent Team 阶段的输出文件 | 见第 4 节输出矩阵 |

---

## 8. 无代码阶段约束（本阶段与未来阶段）

### 8.1 当前阶段（项目初始化）

- ✅ 允许：建目录、写 `index.md`、写 `project_rules.md`、改 `CLAUDE.md` / `AGENTS.md`、改 `.claude/skills/*/SKILL.md`
- ❌ 禁止：写 `frontend/` 下任何代码、写 `backend/` 下任何代码（`backend/.gitkeep` 例外）、新增第三方依赖

### 8.2 后续阶段

- `09_前端实现计划` 完成前：`frontend/` 保持空
- `10_后端实现计划` 完成前：`backend/` 保持空
- 任何代码改动必须先在 `docs/XX_*/` 对应层留痕（特别是 `09` / `10` 的实现计划文档）
- 修改 `08_API规范` 必须先走 Plan（见第 5 节）

---

## 9. 变更记录

| 日期 | 变更 | 来源 |
|---|---|---|
| 2026-06-09 | 初版：建立 13 层中文目录结构、Agent Team 输出矩阵、Plan 优先、后端 `.env` + `uv` 规范 | 用户初始化需求；合并自旧 `docs/00-project/workspace-convention.md` 关键内容 |
