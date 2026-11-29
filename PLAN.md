# 苦作舟 × AgentScope 2.0 — 产品与实施计划

> **给 Cursor 用**：在本机用 Cursor 打开文件夹 `D:\Project\kuzuozhou`（或把该目录加入工作区），对话里 `@PLAN.md` 即可引用全文。
> **更新**：2026-10-22 · 个人项目（含 v0 产品与界面共识）

## 待办清单

- [x] Day1 POC：`agent_service` + `web_ui` + Redis + 云 API（DeepSeek）可聊天
- [ ] Day2（可选）：自有 `create_app` + Supabase JWT 替换 `X-User-ID`（Content API 已验 JWT，Agent 线待接）
- [x] v0 骨架：`library/` + `skills/kuzuozhou/` + `vocab/` + `docs/progress-schema.sql`
- [x] v0.7：**Supabase 登录** + `user_progress`（Content API `GET/PUT /api/v1/progress`）；见 [docs/api-reference.md](docs/api-reference.md)
- [ ] **本地推理（个人）**：Ollama + `qwen2.5:3b` 方案见 [docs/local-inference.md](docs/local-inference.md)（**文档已定，安装延后**）
- [x] v0.5 阅读器：**双仓** `kuzuozhou` Content API + `kuzuozhou-web` (:5173)；见 [docs/dev-workflow.md](docs/dev-workflow.md)
- [x] v0.6 原文：**RF/Bagging 页内 PDF**（`en_display`）；去掉导读 Tab；见 [docs/api-reference.md](docs/api-reference.md)
- [ ] **产品设计 Gate**：[docs/product-design-workbook.md](docs/product-design-workbook.md) §1～§9 完成后再 M1 开发
- [x] v0.5+ / 前端 v1：**右栏舟师** 双栏（非 AgentScope 官方 UI）
- [x] v0.8：舟师多轮会话、历史恢复、阅读上下文注入和运行记录
- [ ] v1：日推 Schedule + 设置持久化 + 复习评语运行时
- [ ] **商用前**：复审全部 `translation_tier: 2` 译文（含 CSDN 外链），见 `docs/translation-tiers.md`
- [ ] v2+：RAG 按篇检索、工作/非工作 IDE 布局、域名与部署

---

# 基于 AgentScope 2.0 的产品与技术选型

## 0. 心态与边界

- **目标**：用 AgentScope Agent Service + 最少自研，做出可注册、可订阅、能跑「舟师」的 SaaS。
- **原则**：框架能给的不要重写；差异化在 **阅读材料质量、精读、舟师专业度、上班可读体验**。
- **技术债可接受**：首版 tightly coupled 到 Agent Service；业务稳定后再抽业务适配层。

---

## 1. 产品定位

**苦作舟** — 面向 **工作时间只能阅读** 的程序员：用 **论文/精读材料**（非 B 站式系统视频课）学 ML/DL/LLM，辅以 **计算机英语**；读完或在读时由 **舟师** 基于 **已学进度** 讨论。

- **不做**：自译全文、替代视频讲解、通用 ChatGPT 闲聊。
- **要做**：可托管的合法中文全文（若有）+ **我们写的精读** + 英文原文链接；舟师知道用户读过哪篇。
- **默认**：`words_per_day` = **10**（与复习评语 0～10 条设计一致）。

**AgentScope 官方 `web_ui`**：仅 **开发 POC**（`localhost`）。**产品界面**为自建前端（见 §7）。

---

## 2. 技术选型

| 层 | 选什么 |
|----|--------|
| Agent | AgentScope 2.0 SDK + **`agentscope.app.create_app`（Agent Service）** |
| 会话 | Redis（Storage + MessageBus） |
| 业务库 | **PostgreSQL / Supabase**（**阅读进度、用户设置、订阅**；舟师通过工具查询） |
| 鉴权 | Supabase Auth 或 Clerk |
| 前端 | **苦作舟自建**（左读右聊）；POC 阶段可用官方 `web_ui` |
| 模型 | 云 API 为主（如 DeepSeek）；BYOK；Ollama 可选 |
| 架构 | 单智能体「舟师」+ Skill `苦作舟`；材料在 `library/` |

官方文档：[Agent Service Architecture](https://docs.agentscope.io/en/versions/2.0.5/deploy/agent-service)

---

## 3. 模型算力三策略

| 策略 | 含义 | 建议 |
|------|------|------|
| **A** | 几乎全云端 API | **开发 / MVP 首选** |
| **B** | 云主模型 + 本机小模型（嵌入等） | 上 RAG 后再考虑 |
| **C** | 本地 7B～14B 主模型 | 不适合首版 SaaS；个人 4G 显存见 [docs/local-inference.md](docs/local-inference.md)（推荐 **Qwen2.5-3B**） |

---

## 4. 环境与 POC（已完成 Day1）

**本机跑道**：`D:\Project\agentscope`（示例后端 + 官方 UI）；**产品仓库**：`D:\Project\kuzuozhou`。

**开机顺序**：Docker Desktop → `docker start kuzuozhou-redis` → `python main.py`（8000）→ `pnpm dev`（5173）。浏览器连 `http://localhost:8000` + 用户名。

---

## 5. 内容：材料库（书架模型）

用三个概念组织学习内容（实现上对应目录 + 数据库表）：

| 概念 | 含义 | 例子 |
|------|------|------|
| **Track（轨道）** | 一类主题书架 | **`ml` → `dl` → `rl` → `llm_agent`**（窄技术论文，见 [docs/curriculum-overview.md](docs/curriculum-overview.md)） |
| **Item（材料）** | 一篇可读单元 | 用户主阅读：`en.md`（原文入口）+ `cn.md`（译文正文）；`guide.md` 为导读，见 [docs/content-layout.md](docs/content-layout.md) |
| **Progress（进度）** | 用户是否读过 | `user_id` + `item_id` + `read_at` |

**轨道顺序（学院逻辑简化）** — **每条 Item 均为单篇窄技术论文**（无通识短文、无自编 foundations）：

1. **`ml`** — 学院顺序见 [docs/ml-paper-curriculum.yaml](docs/ml-paper-curriculum.yaml)（SVM → AdaBoost → …）
2. **`dl`** — CNN、ResNet、Attention 等
3. **`rl`** — DQN、策略梯度等
4. **`llm_agent`** — RAG、Tool-use、RSI 等

各轨 `items` 须 **原文 + 论文级中文**；**ML** 已入库 ml-001/003/004（Tier 2）；**AdaBoost、GBM 仍无合格译文**。见 `ml-paper-curriculum.yaml`。

**v0 策略**：先 **建库、用户自选阅读**；固定「日课推哪一篇」放到 v1 Schedule。

### 5.1 译文与版权

- **不自译**；优先收录 **已有中文全文** 且 **许可允许站内托管**（CC、作者授权等）。
- **许可不明或不可转载**：不收录该篇；**不用**教材章冒充「译文」Tab。
- **Item 标记**：`hosted_cn | external_cn | external_cn_community`（须能对应**论文**中文全文或合规外链）；分级见 `docs/translation-tiers.md`。
- **质量**：按来源白名单审核（译者/机构可核对、与 arXiv 版本一致）；每条记录保留 `license`、`source_url`。
- **Tier 2（CSDN 等）**：v0 **自用非商用** 可外链社区全文；**商用 / 对外 SaaS 前**须复审全部 `translation_tier: 2` Item（换 Tier 1、获授权、或下架译文），见 [docs/translation-tiers.md](docs/translation-tiers.md)。

### 5.2 选篇（执行前）

见 [docs/narrow-paper-policy.md](docs/narrow-paper-policy.md) 与 [docs/ml-paper-curriculum.yaml](docs/ml-paper-curriculum.yaml)。

---

## 6. 舟师（智能体）

- **角色**：专业助教；讨论范围限于 **材料库内容 + 用户已标进度** 的相关问题。
- **必须能知道用户学了什么**：查 **业务库 Progress**（v0 起设计，与 Supabase 对齐）；不单靠聊天记忆。
- **引用**：用户在阅读页选中段落 → 右侧舟师收到 **item_id + 引用摘录** 再回答（前端 v1 实现；v0 可在对话中手动说明当前 `item_id`）。
- **进阶**：对单篇 Item 做 RAG（段落检索）+ 引用，提升深问准确度。

**Skill 与仓库目录（规划）**：

```
skills/kuzuozhou/
  SKILL.md
  references/review_quips.yaml

library/
  tracks.yaml              # ml / dl / llm_agent；仅窄技术论文
  {track}/{item-id}/
    en.md cn.md guide.md   # 用户读 en/cn；guide 为导读
```

**用户设置**：`words_per_day`（默认 10）、`review_tone`（gentle | snarky）、`ui_mode`（work | casual，前端阶段）、`notify_time` 等。

---

## 7. 前端与阅读体验（产品目标）

### 7.1 核心布局（v0.5 / 前端 v1）

```
┌─────────────────────────────┬─────────────────────────────┐
│  左：Tab「原文」「译文」       │  右：舟师对话                 │
│  渲染 en.md / cn.md；选中引用  │  结合 item + 引用 + 进度回答   │
│  （导读 guide.md 可选第三 Tab）│                              │
└─────────────────────────────┴─────────────────────────────┘
```

- 用户从 **资料库** 点开 Item；左侧渲染 Markdown/托管正文；右侧调 Agent Service（`localhost:8000` 开发，上线后为 HTTPS API）。
- **不是** AgentScope 官方全屏工作台；官方 UI 仅作 POC。

### 7.2 工作 / 非工作模式（成型后，§ 原 PLAN 摸鱼布局）

- **工作模式**：整体像 IDE；底部等区域学英语 + 中英互敲；其余可假代码占位。
- **非工作模式**：以阅读 + 舟师为主。
- 互练：看英打中 / 看中打英；判题可纯前端规则。

---

## 8. 英语复习评语（昨日词 ≤10）

文案：`references/review_quips.yaml`（自 `references/review_quips.md` 转出）。

| 正确数 | 评语 |
|--------|------|
| 10 | 嗯，M国签证办下来了 |
| 9 | auv，我们的翻译官 |
| … | … |
| 0 | gentle / snarky（见 md） |

---

## 9. 电脑与运行环境

Python 3.11+、Node 18+、Git、Docker Desktop（Redis）。POC 推荐 16GB + SSD。

---

## 10. 分阶段交付

| 阶段 | 内容 |
|------|------|
| **Day1** | Agent Service + Redis + 官方 web_ui + 模型凭证（**已完成**） |
| **v0** | `library/` 骨架 + 窄论文选篇规则；**待首篇**（ml/dl/llm 之一，有 cn）；进度库 schema；舟师 Skill |
| **v0.5** | 自建 **左读右聊** 最小前端（仍 localhost） |
| **v1** | 日推、评语运行时、Supabase 生产级进度与设置 |
| **v2** | 按篇 RAG、arXiv 入库流程自动化 |
| **v3** | SRS、小测、笔记；工作模式 IDE 布局完善 |
| **上线** | 域名、HTTPS、鉴权与订阅 |

---

## 11. 非周末事项

定价围绕苦作舟订阅；材料库持续扩轨；合规与版权审核流程；域名与部署。

---

*（以上摘要为产品与实施主文档；细节以仓库内 `library/`、`skills/` 为准。）*
