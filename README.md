# 苦作舟 — 程序员日课

垂直产品：**程序员日课**（AI/CS 学籍 + 计算机专业应用英语）。技术栈规划见 **[PLAN.md](./PLAN.md)**。

## 在 Cursor 里怎么用

1. **文件 → 打开文件夹** → 选择 `D:\Project\kuzuozhou`（或 **文件 → 将文件夹添加到工作区**）。
2. 新对话里输入 `@PLAN.md`，让 AI 按产品与技术计划回答。
3. 实施前读取 [AGENTS.md](./AGENTS.md) 和 [文档导航](./docs/README.md)；项目规则已在 `.cursor/rules/` 中配置。

## 目录

| 路径 | 说明 |
|------|------|
| [AGENTS.md](./AGENTS.md) | Codex / AI 开发入口和长期约束 |
| [docs/README.md](./docs/README.md) | 规范、计划、验收和产品文档导航 |
| [PLAN.md](./PLAN.md) | 完整产品与 AgentScope 计划 |
| [docs/plans/agent-platform-roadmap.md](./docs/plans/agent-platform-roadmap.md) | 多智能体平台开发流程与阶段路线 |
| [library/tracks.yaml](./library/tracks.yaml) | 材料库轨道与 Item 索引 |
| [docs/curriculum-overview.md](./docs/curriculum-overview.md) | 轨道大顺序 ml→dl→rl→llm_agent |
| [docs/ml-paper-curriculum.yaml](./docs/ml-paper-curriculum.yaml) | ML 论文顺序 + 中文核验状态 |
| [docs/narrow-paper-policy.md](./docs/narrow-paper-policy.md) | 仅窄技术论文 + 论文级中文 |
| [api/README.md](./api/README.md) | Content API（后端 :8080） |
| [docs/dev-workflow.md](./docs/dev-workflow.md) | 前后端联调说明 |
| [docs/api-reference.md](./docs/api-reference.md) | Content API 接口说明 |
| [scripts/quality.ps1](./scripts/quality.ps1) | 后端、数据库、前端和 Git 的统一质量检查 |
| [docs/ml-cn-sources.md](./docs/ml-cn-sources.md) | ML 轨中文译文来源与缺口 |
| `D:\Project\kuzuozhou-web` | **独立 Git 仓**：阅读器前端 (:5173) |
| [kuzuozhou.code-workspace](./kuzuozhou.code-workspace) | **推荐**：Cursor 左侧同时打开 backend + frontend |
| `D:\Project\kuzuozhou-dev.code-workspace` | 同上（从 `D:\Project` 打开） |
| `D:\Project\agent_platform` | **只读**参考仓（见 [docs/vendor-agent_platform.md](./docs/vendor-agent_platform.md)）；已列入 `kuzuozhou.code-workspace` |
| 添加 `D:\Project\agentscope` | 需 AgentScope 舟师 POC 时：工作区「添加文件夹」 |
| [skills/kuzuozhou/SKILL.md](./skills/kuzuozhou/SKILL.md) | 舟师 Skill |
| [vocab/core_cs_en.json](./vocab/core_cs_en.json) | 计算机英语词表（v0 示例） |
| [docs/progress-schema.sql](./docs/progress-schema.sql) | 阅读进度 / 用户设置表草案 |
| [docs/product-design-workbook.md](./docs/product-design-workbook.md) | **开发前**产品设计工作手册（引导填写） |
| [docs/local-inference.md](./docs/local-inference.md) | 本机 Ollama + Qwen2.5-3B 选型（安装延后） |
| [docs/supabase-console.md](./docs/supabase-console.md) | Supabase URL / Key 配置 |
| [references/review_quips.md](./references/review_quips.md) | 英语复习评语（源稿；运行时见 `skills/kuzuozhou/references/review_quips.yaml`） |
