# Kuzuozhou API (v0.8)

FastAPI 服务提供阅读内容、智能体配置基础设施和健康检查。

## 基础设施

启动本地 MySQL 8.4、Redis 和 Nacos 2.4.3：

```powershell
cd D:\Project\kuzuozhou\api
docker compose up -d
```

通过 Alembic 创建以下 MySQL 表：

- `agents`：平台统一智能体注册表
- `platform_users`：Supabase 用户与平台角色映射
- `agentscope_agent_configs`：本地 AgentScope 的运行配置
- `external_agent_configs`：HTTP / A2A 外部智能体接入配置
- `mcp_server_configs`：stdio / HTTP MCP 服务配置
- `skill_configs`：技能来源、说明及配置
- `agent_mcp_servers`、`agent_skills`：智能体与 MCP、技能的关联表
- `quiz_attempts`、`quiz_answers`：测验答卷和逐题作答
- `learner_concepts`：知识点状态（无行表示尚未覆盖）
- `learner_stuck_points`：卡住的点
- `teaching_preferences`：每位用户当前一份讲解偏好

课级 `started` / `completed` 仍在 Supabase `user_progress`，不在上面的 MySQL 表里。

数据库结构由 Alembic 管理，应用启动时不会自动改表。
表职责和类型约束见 [多智能体注册模型](../docs/agent-registry-schema.md)。

Nacos 保存运行配置：

```text
Namespace: kuzuozhou-dev
Group: DEFAULT_GROUP
Data ID: kuzuozhou-api-runtime
Format: JSON
```

本地 `.env` 只保留 Nacos 引导信息。完整字段和热更新规则见
[配置管理规范](../docs/standards/configuration.md)。

## 安装与启动

```powershell
cd D:\Project\kuzuozhou\api
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe scripts\seed_example_agents.py
.\.venv\Scripts\python.exe scripts\publish_runtime_settings.py
uvicorn main:app --reload --host 127.0.0.1 --port 8080
```

如果数据库是在引入 Alembic 前由 `create_all` 创建的，只需执行一次基线标记：

```powershell
.\.venv\Scripts\alembic.exe stamp head
```

已有 Alembic 管理的数据库不要重复执行 `stamp`。

## 平台用户

用户必须先登记角色才能访问智能体接口。复制 Supabase 用户 UUID 后执行：

```powershell
.\.venv\Scripts\python.exe scripts\set_platform_user.py --user-id <UUID> --role admin
.\.venv\Scripts\python.exe scripts\set_platform_user.py --user-id <UUID> --role member
```

`admin` 可以管理全部资源；`member` 只能查看和运行已启用智能体。未登记用户默认返回 `403`。

## 模型配置

AgentScope 运行时当前使用 DeepSeek。在 `api/.env` 中设置：

```text
DEEPSEEK_API_KEY=...
DEEPSEEK_BASE_URL=https://api.deepseek.com
AGENT_CHAT_TIMEOUT_SECONDS=120
```

密钥只保存在本机被 Git 忽略的环境文件中。

- 健康检查：<http://127.0.0.1:8080/health>
- 智能体列表：`GET /api/v1/agents`
- 智能体聊天：`POST /api/v1/agents/{agent_key}/chat`
- 舟师流式聊天：`POST /api/v1/agents/{agent_key}/chat/stream`
- MCP 配置：`/api/v1/mcp-servers`
- Skill 配置：`/api/v1/skills`
- 目录：<http://127.0.0.1:8080/api/v1/catalog>
- 正文：`GET /api/v1/items/ml-001-svm-1995/reading/cn`

`/health` 只有在 API、MySQL、Redis 全部正常时返回 `200`；任一依赖异常时返回 `503`，并在对应字段中给出错误。

前端开发时默认通过 Vite 代理访问 `/api`（见 `kuzuozhou-web`）。接口字段见 [docs/api-reference.md](../docs/api-reference.md)。
