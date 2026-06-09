# 10 — 后端实现计划

## 用途
把系统架构、数据模型、API 契约拆解为后端可执行的任务清单：服务拆分、依赖注入、API 实现顺序、测试策略。**从这一层开始产出 `backend/` 下的代码**。

## 输入（依赖的前置层）
- `06_系统架构设计/` —— 模块划分 + 技术选型
- `07_数据模型/` —— Schema + 迁移
- `08_API规范/` —— OpenAPI / 端点清单

## 应包含的产物
- 技术选型（语言、框架、ORM、依赖注入、消息队列、测试框架）
- 服务 / 模块拆分（按领域边界）
- 依赖注入 / 启动顺序
- API 实现顺序（按依赖图排迭代）
- 目录结构约定
- 任务拆分与排期
- `.env` 变量清单（key、用途、是否敏感、示例值）
- 数据库迁移策略
- 性能 / 可观测性基线（QPS、P99、关键指标）

## 输出（供下游层消费）
- API 实现 → 产出 `backend/src/...` 代码
- `.env.example` 模板（项目根或 `backend/.env.example`）
- 任务排期 → 输入到 `11_联调`（联调顺序）

## 输出文件命名建议
- `backend-stack-YYYYMMDD.md`
- `env-vars-YYYYMMDD.md`
- `sprint-plan-YYYYMMDD.md`

## 开始写代码的边界
本层产出的所有代码**只写入 `backend/`**；严禁改 `frontend/`、`docs/` 下的规范文档。配置管理严格遵循 [`docs/00_setup/project_rules.md`](../00_setup/project_rules.md) 中的 `.env` 与 `uv` 规范。
