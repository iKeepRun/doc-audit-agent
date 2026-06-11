# Doc Audit Agent — UI 原型 v1.0

> **目的**：基于 `docs/06_系统架构设计/frontend_design_spec-v1.0.md` + `api_spec-v1.0.md` + `frontend_backend_boundary_spec-v1.0.md` + `langchain_hitl_arch-v1.0.md` 4 份规范，产出**可在浏览器直接打开**的 UI 原型。
>
> **关键约束**：
> - 所有 API 调用都是**纯前端 Mock**（`callApi()` 在 app.js §2），不依赖任何后端服务
> - **4 个严格未开发端点**（来自 frontend_arch-spec-v1.0.md §5.2）已显式标 `🔴 未开发` + disabled + tooltip
> - **不**伪造任何未实现功能 —— 点击会触发 MockError
> - **C-1~C-8 8 条硬约束**全部在 M-06 / M-08 / P-08 等关键弹窗中实现

---

## 🚀 如何打开

**方式 1：直接双击**

```bash
# Windows
start artifacts\prototype\index.html

# Mac
open artifacts/prototype/index.html
```

**方式 2：起本地 HTTP server（推荐，避免某些浏览器 file:// 限制）**

```bash
cd artifacts/prototype
python3 -m http.server 8000
# 浏览器访问 http://localhost:8000
```

**方式 3：用 VSCode Live Server 插件**

右键 `index.html` → "Open with Live Server"

---

## 📁 文件结构

```
artifacts/prototype/
├── index.html       # 入口 + 全局壳（AIDisclaimerBar / AppHeader / FooterTrace）
├── styles.css       # 设计系统（5 色 + 8px 栅格 + 5 状态交互）
├── app.js           # 路由 + 12 页面 + 6 弹窗 + Mock API + SSE Mock
└── README.md        # 本文件
```

**总大小**：~75 KB（单 HTML 浏览器独立运行）

---

## 🗺️ 路由导航

| 路径 | 页面 | Teammate 归属 |
|---|---|---|
| `#/` | **P-01** 首页 / Dashboard | T1 |
| `#/upload` | **P-02** 上传页 | T1 |
| `#/upload/progress/12345` | **P-03** 解析进度（单文件） | T1 |
| `#/upload/batch/555/progress` | **P-04** 解析进度（批量） | T1 |
| `#/review/33333/progress` | **P-05** 审核中页（LangSmith 风格状态树） | T2 |
| `#/review/33333/issues` | **P-07** Issue 列表（三栏布局） | T2 |
| `#/review/33333/sign` | **P-08** 终签页（M-09 必勾 2 checkbox） | T3 |
| `#/history` | **P-11** 历史合同 | T1 |
| `#/notifications` | **P-12** 通知中心（5 种类型） | T1 |
| `#/export` | **P-10** 审计导出 | T2 |
| `#/playbook` | **P-09** Playbook 管理（未派发占位） | — |

---

## 🎬 推荐 Demo 路径

按以下顺序点击，2 分钟走完核心流程：

1. **`#/`**（P-01）—— 看 Dashboard 待办 + 跨会话恢复横幅
2. **`#/upload`**（P-02）—— 试拖拽上传，注意 **Word 插件 / 邮件导入 2 个入口已 disabled** + tooltip 标 `🔴 未开发`
3. 点击 **"开始解析"** → 跳 **P-03** 看 4 步 stepper + 实时日志
4. **`#/upload/batch/555/progress`**（P-04）—— 看批量矩阵（含 1 失败行 + 失败原因）
5. **`#/review/33333/issues`**（P-07）—— 三栏布局，点击任意 Issue：
   - 中栏 IssueCard 排序（severity ↓）
   - 右栏 Rule Logic 懒加载 + 推理路径
   - **底部 5 动作按钮** → 试 **Accept**：
     - 弹出 **M-06** 三步弹窗
     - Step 1 必须**先查看 Rule Logic**（C-2 硬约束）才能勾选 checkbox
     - 输入签名 + 勾 2 checkbox → 下一步
     - Step 2 强制 **3 秒计时**（C-3 硬约束）→ 按钮变红可点
     - **C-1**：3 步走完 = **1 次** `POST /risk-items/{id}/review-actions` 调用
6. 回到 P-07 → 试 **Edit** / **Reclassify** / **Comment**：
   - **M-07** Edit：双栏 diff 全量显示
   - **M-08** Reclassify：理由 ≥10 字校验
   - **Comment**：C-6 — 不显示"已生效/决策完成"措辞
7. **`#/review/33333/sign`**（P-08）—— 终签页：
   - 块 2：2 checkbox 必勾 + 文档 hash 校验
   - 块 3：签字方式 + 会签人
   - 块 4：导出格式 + 通知对象
   - **底部 "✓ 终签" 按钮在勾选 2 checkbox 前 disabled**（R-6 红线）
8. **`#/export`**（P-10）—— 看终签后触发的导出任务
9. **`#/notifications`**（P-12）—— 5 种通知类型
10. 点页面右下角 **⚙️ 按钮** → 看 **Mock API 调试面板**（50 个端点调用全记录）

---

## 🔴 严格未开发端点（4 个 + 1 个降级 + 3 个 R 派生）

> 来自 `docs/06_系统架构设计/frontend_arch-spec-v1.0.md` §5

### 🔴 4 个严格未开发（08 完全未列）

| # | 端点 | 在原型中的禁用位置 |
|---|---|---|
| A | `POST /api/v1/auth/sso-callback` | AppHeader "SSO" 按钮 disabled + tooltip |
| B | `POST /api/v1/word-addin/upload` | P-02 "Word 插件" 入口 disabled + `🔴 未开发` 角标 |
| C | `POST /api/v1/security/scan-email` | P-02 "邮件导入" 入口 disabled + `🔴 未开发` 角标 |
| D | `GET /api/v1/reviewers` | P-01 "管理 Playbook" 按钮 disabled（间接） |

### 🟡 1 个降级（08 列了但 schema 缺失）

| E | `GET /api/v1/security/scan-reports/{id}?batch_id=` | 调用抛 `E_DEGRADED` + 降级提示 |

### ❓ 3 个 R 派生（待 08 / 10 阶段补）

| α | `GET /api/v1/documents?batch_id=` | P-04 用 S12-2 兜底 |
| β | `GET /api/v1/reviews?yesterday=true` | C-8 跨会话恢复 |
| γ | `POST /api/v1/reviews/{id}/cancel` | P-05 "取消审核" 按钮 disabled + tooltip |

---

## ✅ C-1~C-8 硬约束落地检查

> 来自 `docs/04_核心交互链路设计/langchain_hitl_arch-v1.0.md` §6

| 约束 | 落地位置 | 验证方法 |
|---|---|---|
| **C-1** Accept 三步 = 1 次 `Command(resume=...)` 调用 | M-06 §m06Confirm: `doReviewAction('accept', ...)` | 打开 Mock 调试面板，看 POST /risk-items/{id}/review-actions 只调用 1 次 |
| **C-2** Step 1 不可跳 | M-06 §m06Step1: 按钮 disabled 直至 checkbox 全勾 | 在 M-06 Step 1 故意不勾 checkbox，看"下一步"按钮是否 disabled |
| **C-3** Step 2 ≥3 秒计时 | M-06 §m06Step2: `setInterval` + `countdown` | 在 M-06 Step 2 看到 ⭕ 倒计时数字 3→2→1 |
| **C-4** Accept payload 必含 signature + disclaimer_ack | M-06 §m06Step1: Step 1 就收 | 在 M-06 Step 2 看 payload 预览（已包含 signature） |
| **C-5** 终签必勾 2 checkbox + 文档 hash 校验 | P-08 §renderSign | 进 P-08 故意不勾 checkbox，看"终签"按钮 disabled |
| **C-6** Comment 不显示"已生效"措辞 | M-Comment §mCommentSubmit | 弹 Comment 提示"Comment 不构成最终决策" |
| **C-7** Reclassify 走独立 endpoint | M-08 §m08Submit: `POST /reclassify` | 打开 Mock 调试面板，看 Reclassify 调的是独立端点，不是 review-actions |
| **C-8** 跨会话恢复由后端持久化 | P-01 §renderHome 横幅 | 进 P-01 看顶部"昨日 3 份合同完成审核"横幅 |

---

## 🛠️ Mock API 调试面板

点击页面右下角 **⚙️ 按钮** 打开调试面板：

- 路由变更时，**所有 Mock API 调用**会记录在这里
- 50 个端点：38 ✅ / 4 🔴 / 1 🟡 / 3 ❓
- 每条记录显示：HTTP method / path / status / payload 摘要
- **点击 4 个 🔴 端点对应的禁用按钮**会看到 MockError 抛错（`E_NOT_IMPLEMENTED`）

---

## 📐 设计系统

来自 `docs/06_系统架构设计/frontend_design_spec-v1.0.md` §7：

- **5 色**：`--color-danger` (红) / `--color-warning` (黄) / `--color-success` (绿) / `--color-info` (蓝) / `--color-disabled` (灰)
- **8px 栅格**：`--sp-1` (4px) ~ `--sp-7` (64px)
- **字体**：Sans (UI) / Mono (hash / trace id)
- **5 状态交互**：default / hover / active / focus / disabled
- **R-6 红线**：顶部固定黄条（永远可见）
- **R-3 AuditTrace**：底部固定深色 footer（永远可见）

---

## 🧪 已知限制

1. **P-09 Playbook 管理** — 未派发，路由跳到占位页
2. **P-05 SSE 模拟** — 5s 心跳真实计时，但 agent_step 事件是模拟的（不是真实 LLM 流）
3. **P-06 失败聚合页** — 在 P-04 用 1 个 inline 提示代替（P-06 路由未在原型注册，但 T1/T2 已对齐 UI 归属）
4. **P-04 行级 SSE** — 当前用静态数据展示，真实原型需要 WebSocket
5. **没有写代码的 5 动作弹窗** — Reject 走 prompt 弹窗（按用户输入 reason 调 S7-4）
6. **OCR 置信度确认 (M-02)** — 弹窗逻辑已实现，触发点未接入 P-02 真实上传流程

---

## 📚 引用规范

- 4 份输入文档（api_spec / frontend_design / boundary / hitl_arch）
- Lead 收口文档 `docs/06_系统架构设计/frontend_arch-spec-v1.0.md`（端点对账 + C 落地表 + 跨 Teammate 缺口）
- 3 份 Teammate 文件 `docs/09_前端实现计划/teammate{1,2,3}_*.md`

---

**版本**：v1.0 · **生成日期**：2026-06-11 · **生成方**：doc-audit-agent 09_前端实现计划 Lead 收口
