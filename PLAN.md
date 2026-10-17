# 苦作舟 × AgentScope 2.0 — 产品与周末实施计划

> **给 Cursor 用**：在本机用 Cursor 打开文件夹 `D:\Project\kuzuozhou`（或把该目录加入工作区），对话里 `@PLAN.md` 即可引用全文。  
> **更新**：2026-10-17 · 个人项目

## 待办清单（从计划同步）

- [ ] MVP = 垂直产品「苦作舟」；周末先 Agent Service 通，再贴 Skill
- [ ] 周末 Day1：`examples/agent_service` + `web_ui` + Redis + 云 API
- [ ] 周末 Day2：`create_app` + Supabase/Clerk 替换 `X-User-ID`（可选）
- [ ] 苦作舟 v0：SKILL + syllabus + 词库；手动「今日学习」+ `words_per_day`
- [ ] 苦作舟 v1：Schedule 日推；paper（可选）→ 课点 → 英语
- [ ] 前端：桌面端；工作/非工作模式；IDE 摸鱼布局 + 中英互敲
- [ ] 复习 + 评语（见 `references/review_quips.md`）

---

# 基于 AgentScope 2.0 的产品与技术选型

## 0. 心态与边界

- **目标**：用 AgentScope Agent Service + 最少自研，做出可注册、可订阅、能跑「舟师」的 SaaS。
- **原则**：**框架能给的不要重写**；差异化在 **场景、内容（syllabus/词库）、体验、定价**。
- **技术债可接受**：首版 tightly coupled 到 Agent Service；业务稳定后再抽业务适配层。

---

## 1. 产品定位

**苦作舟** — 垂直助手：程序员日课（AI/CS 学籍 + 计算机专业应用英语）。首版只做本产品，不做通用 Agent 工作台。

---

## 2. 技术选型

| 层 | 选什么 |
|----|--------|
| Agent | AgentScope 2.0 SDK + **`agentscope.app.create_app`（Agent Service）** |
| 会话 | Redis（Storage + MessageBus） |
| 业务库 | PostgreSQL / Supabase（进度、订阅、设置） |
| 鉴权 | Supabase Auth 或 Clerk |
| 前端 | 先 fork `examples/web_ui`；后期苦作舟定制 UI（§10.8） |
| 模型 | **策略 A：云 API 为主**；支持 BYOK；本地 Ollama 可选（见 §3） |
| 架构 | **单智能体「舟师」** + Skill `苦作舟`；Agent Service = 轻量 harness |

官方文档：[Agent Service Architecture](https://docs.agentscope.io/en/versions/2.0.5/deploy/agent-service)

---

## 3. 模型算力三策略

| 策略 | 含义 | 建议 |
|------|------|------|
| **A** | 几乎全云端 API | **开发 / MVP 首选** |
| **B** | 云主模型 + 本机小模型（嵌入等） | 上 RAG 后再考虑 |
| **C** | 本地 7B～14B 主模型 | 不适合首版 SaaS；Ollama 可本地练手 |

---

## 4. 周末 48 小时

**Day 1**：clone agentscope → Redis → `examples/agent_service` + `web_ui` → 云 API 流式 + 一次工具调用。

**Day 2**（可选）：自有 `create_app` + JWT 用户 id；不做苦作舟内容与定制前端。

**本周末 POC 范围外**：自研 runner、苦作舟词库、IDE 摸鱼 UI（留到 v0+）。

---

## 5. 本机配置（摘要）

- 云 API POC：**8～16GB** 即可。
- Docker + Redis + 前端：**16GB** 更稳。
- 详见下文 §9（完整三档表保留）。

---

## 6. 垂直产品：「苦作舟」

**用户**：刚入行 / 想系统提升的 **程序员**。  
**仅电脑端**登录使用。

**日课顺序（成型后）**：

1. （v2+）相关 paper 链接 + 讲解  
2. 学籍当日课点（syllabus，从 ML 起；RSI 等在 LLM/Agent 段）  
3. 英语 **`words_per_day`** 个（用户可调）  
4. （v3+）小测  

**Skill 目录（规划）**：

```
skills/kuzuozhou/
  SKILL.md
  syllabus.yaml
  vocab/core_cs_en.json
  vocab/tracks.yaml
  references/day_XXX_topic.md
  references/review_quips.yaml
```

**用户设置**：`words_per_day`、`ui_mode`（work | casual）、`typing_drill_mode`、`review_tone`（gentle | snarky）、`notify_time` 等。

---

## 7. 前端（§10.8 摘要）

- **无** 日/夜模式 → 仅 **工作模式** / **非工作模式**。
- **工作模式**：整体像 IDE；**小区域**（如底部 Terminal 式）学英语 + 中英互敲；其余假代码占位。
- **非工作模式**：正常阅读 + 舟师聊天。
- 互练：**看英打中 / 看中打英**；判题可纯前端规则。

---

## 8. 英语复习评语（昨日词 ≤10，按正确数 0～10）

文案文件：`references/review_quips.yaml`（本目录已附）。

| 正确数 | 评语 |
|--------|------|
| 10 | 嗯，M国签证办下来了 |
| 9 | auv，我们的翻译官 |
| 8 | 你要考研嘛 |
| 7 | 人才，必须涨薪 |
| 6 | 丫够燥的 |
| 5 | 虽然错了5个英文，但是对了10个中文 |
| 4 | 行.学了就行 |
| 3 | 呦.三七分，还是个潮人 |
| 2 | 你学不学 |
| 1 | 糊弄鬼呐，你 |
| 0 | gentle：「没关系，我换个问法：一加一等于几？」；snarky 可先「汝，非人」再缓和句 |

---

## 9. 电脑与运行环境（完整）

### 9.1 三档配置（Windows）

| 档位 | 硬件 | 能跑什么 |
|------|------|----------|
| 最低 | 8GB、无独显 | 云 API + Redis + 前端 + LocalWorkspace |
| 推荐 | 16GB、SSD 50GB+ | + Docker（Redis / 可选沙箱） |
| 本地模型 | 32GB、独显更佳 | Ollama 7B～14B |

### 9.2 软件

Python 3.11+、Node 18+、Git、可选 Docker Desktop。

---

## 10. 分阶段交付（苦作舟）

| 阶段 | 内容 |
|------|------|
| v0 | 手动今日课；syllabus 7～14 天 + 100 词；`words_per_day` |
| v1 | Schedule + 设置持久化 + 复习评语 |
| v2 | arXiv paper 块 |
| v3 | SRS、structured 小测、笔记 |

---

## 11. 非周末事项

定价围绕苦作舟订阅；syllabus 14 天 + 词库 100～200；合规与域名。

---

*（以上摘要 + 仓库内 yaml 为准；详稿以本节维护。）*
