# 12 — 发布和部署

## 用途
定义产品上线与运维的全流程：环境分层、CI/CD、灰度策略、回滚预案、监控告警、值班、应急响应。

## 输入（依赖的前置层）
- `06_系统架构设计/` —— 部署拓扑
- `10_后端实现计划/` —— `.env` 清单、迁移策略
- `11_联调/` —— 验收报告

## 应包含的产物
- 环境分层（dev / staging / pre-prod / prod）及其差异
- CI 流水线（lint、test、build、scan）
- CD 流水线（发布方式：蓝绿 / 灰度 / 金丝雀）
- 配置与密钥管理（`.env` 注入方式、密钥系统对接）
- 数据库迁移与回滚（与 `10_后端实现计划` 协同）
- 监控 / 告警 / 日志（指标、阈值、值班）
- 发布 Runbook（按服务的检查清单）
- 应急响应预案（故障分类、止血动作、升级路径）
- 容量规划与成本

## 输出（供下游层消费）
- 部署 Runbook → 实际运维使用
- 监控配置 → 接入监控系统

## 输出文件命名建议
- `environments-YYYYMMDD.md`
- `cicd-YYYYMMDD.md`
- `runbook-<service>-YYYYMMDD.md`
- `incident-response-YYYYMMDD.md`

## 与 `docs/00_setup/project_rules.md` 的关系
本层必须遵守 `project_rules.md` 中关于 `.env`、`uv`、Plan 优先的约束；任何与项目级规则冲突的部署方案，需先回到 `00_setup` 更新规则再落地。
