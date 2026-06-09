# AGENTS.md

## Agent 入口阅读顺序

做任何非平凡改动前，按顺序读：

1. [`CLAUDE.md`](CLAUDE.md) — 项目入口与三大目录边界
2. [`docs/00_setup/project_rules.md`](docs/00_setup/project_rules.md) — **权威规则文档（必读）**
3. 相关 `docs/XX_*/index.md` — 任务所在分层的输入 / 输出 / 产物
4. 相关 `specs/active/SPEC-*.md`（如有）
5. 现有实现（`frontend/` 或 `backend/` 中与任务相关的代码）

---

## 核心约束

- 不修改与任务无关的文件
- 不回退用户的修改
- 遵守 `docs/XX_*/index.md` 与 `docs/00_setup/project_rules.md` 中定义的职责边界
- 修改 API 契约 / 数据模型 / 部署方案时，先 `EnterPlanMode` + `ExitPlanMode` 走 Plan 流程
- 行为变更必须配套更新或新增测试
- 生成的报告与审计落 `artifacts/reports/`
- 保持 `CLAUDE.md` 与 `AGENTS.md` 短小；详细规则在 `docs/00_setup/project_rules.md`
- 不在 `CLAUDE.md` / `AGENTS.md` 复制完整规则

---

## Agent Teams

本项目使用 Claude Code skills 作为多 Agent 团队，按维度并行调度：

| Skill | 角色 | 路径 |
|---|---|---|
| `doc-review` | 评审规格 / 需求 / 产品简 | `.claude/skills/doc-review/SKILL.md` |
| `arch-audit` | 评审架构 / 领域 / API / 数据 | `.claude/skills/arch-audit/SKILL.md` |
| `report-gen` | 生成审计报告 / SDD 规格 / 合规文档 | `.claude/skills/report-gen/SKILL.md` |

**工作流：** 任务跨多领域时，并行调用 `doc-review` + `arch-audit` 等独立维度，再由 `report-gen` 合成。每个阶段都必须有明确输出文件，详见 `project_rules.md` §4。

---

## Code 区域

| 区域 | 路径 |
|---|---|
| 权威规则 | `docs/00_setup/project_rules.md` |
| 文档分层（产品 / 架构 / 工程 / 发布） | `docs/XX_*/` |
| 前端代码 | `frontend/` |
| 后端代码 | `backend/` |
| 特性级 SDD 规格 | `specs/active/` |
| 生成产物（报告 / 截图） | `artifacts/reports/` |
| Skills | `.claude/skills/` |
