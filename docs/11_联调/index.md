# 11 — 联调

## 用途
协调前后端完成集成：联调用例、Mock 数据、问题清单、契约回归、跨端一致性验收。

## 输入（依赖的前置层）
- `09_前端实现计划/` —— 任务排期、API 客户端
- `10_后端实现计划/` —— 任务排期、`.env` 模板
- `08_API规范/` —— 错误码、契约

## 应包含的产物
- 联调测试用例（按核心链路 + 异常分支）
- Mock 数据（前端独立跑通时使用）
- 联调问题清单（bug、字段不一致、错误码缺失、性能）
- 契约回归（OpenAPI diff、破坏性变更记录）
- 跨端一致性验收报告（前端展示 vs 后端真实数据）

## 输出（供下游层消费）
- 联调问题清单 → 回流到 `09_前端实现计划` / `10_后端实现计划`（修复任务）
- 验收报告 → 输入到 `12_发布和部署`（上线准入）

## 输出文件命名建议
- `integration-test-cases-YYYYMMDD.md`
- `mock-data-YYYYMMDD.md`
- `bug-list-YYYYMMDD.md`
- `contract-diff-YYYYMMDD.md`

## 工作流
1. 前端按 OpenAPI 生成类型 + Mock Server，先独立跑通
2. 后端按里程碑提供联调环境（`.env` 由部署平台注入）
3. 按 `integration-test-cases` 逐项验证，记录到 `bug-list`
4. 修复后回归 OpenAPI 契约，确认无破坏性变更
5. 全部 P0/P1 关闭后产出 `contract-diff` 与 `integration-acceptance-YYYYMMDD.md`
