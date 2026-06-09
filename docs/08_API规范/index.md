# 08 — API 规范

## 用途
定义 backend 对 frontend（以及第三方）暴露的接口契约：协议、路径、请求/响应、错误码、版本、鉴权。是前后端联调的"合同"。

## 输入（依赖的前置层）
- `04_核心交互链路设计/` —— 时序图 + 异常分支
- `06_系统架构设计/` —— 模块归属
- `07_数据模型/` —— 实体字段

## 应包含的产物
- API 协议（REST / GraphQL / gRPC / WebSocket）
- OpenAPI / Schema 描述文件
- 端点清单（Endpoint Catalog）：路径、方法、用途、归属模块
- 请求 / 响应示例（含边界值）
- 错误码与错误响应结构
- 鉴权与权限（认证方式、Scope 划分）
- 版本与兼容策略（URL 版本 / Header 版本 / 字段废弃流程）
- 限流 / 分页 / 排序 / 过滤的统一约定

## 输出（供下游层消费）
- OpenAPI → 输入到 `09_前端实现计划`（类型生成、Mock Server）、`10_后端实现计划`（实现骨架）
- 错误码 → 输入到 `11_联调`（异常用例）

## 输出文件命名建议
- `openapi-YYYYMMDD.yaml`（机器可读）
- `api-catalog-YYYYMMDD.md`（人读索引）
- `error-codes-YYYYMMDD.md`
