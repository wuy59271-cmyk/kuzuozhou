# Kuzuozhou API 接口说明（v0.8）

维护约定：**新增或变更接口时先更新本文**，再改 `api/main.py` 与 `kuzuozhou-web/src/api.ts`。

## 总则

| 项 | 说明 |
|----|------|
| 开发 Base（直连后端） | `http://127.0.0.1:8081`（本机 8080 常被占用时用 8081；与 `kuzuozhou-web/vite.config.ts` proxy 一致） |
| 开发 Base（经 Vite） | `http://localhost:5173`，路径写 `/api/...`、`/health` |
| 鉴权 | 进度接口需 `Authorization: Bearer <Supabase access_token>` |
| 方法 | **GET** / **POST** / **PUT** / **PATCH** / **DELETE** |
| 错误 | FastAPI 默认 JSON：`{"detail": "..."}` |

## 服务

| 服务 | 端口 | 仓库 |
|------|------|------|
| Content API | 8081（默认文档） | `kuzuozhou/api` |

---

## GET `/health`

**作用**：深度健康检查，同时验证 API、MySQL、Redis。

**入参**：无。

**成功响应**（200）：

| 字段 | 类型 | 说明 |
|------|------|------|
| `status` | string | 固定 `"ok"` |
| `service.status` | string | API 状态，固定 `"ok"` |
| `service.name` | string | 服务名 |
| `service.version` | string | 服务版本 |
| `mysql.status` | string | `"ok"` |
| `mysql.latency_ms` | number? | MySQL 检查耗时 |
| `redis.status` | string | `"ok"` |
| `redis.latency_ms` | number? | Redis 检查耗时 |
| `checked_at` | string | ISO 时间 |

**依赖异常响应**（503）：结构与成功响应一致，顶层 `status` 为 `"degraded"`，异常依赖的 `status` 为 `"error"`，并包含 `error` 字段。

---

## GET `/api/v1/system/config-status`

仅管理员可访问，用于确认当前配置来源和热更新状态，不返回秘密值。

| 字段 | 说明 |
|---|---|
| `settings_source` | `env` 或 `nacos` |
| `nacos_enabled` | 是否由 Nacos 管理 |
| `nacos_namespace` | Nacos namespace |
| `nacos_data_id` | 配置 Data ID |
| `pending_restart` | 是否存在等待重启的配置变化 |
| `app_version` | 当前运行版本 |
| `agent_chat_timeout_seconds` | 当前聊天超时 |
| `agent_runtime_idle_ttl_seconds` | 会话运行态空闲回收时间 |
| `agent_runtime_sweep_interval_seconds` | 运行态缓存扫描间隔 |
| `deepseek_base_url` | 当前模型 Base URL |
| `deepseek_key_configured` | 模型 Key 是否已配置 |

---

## 智能体注册 API

所有接口均需 `Authorization: Bearer <Supabase access_token>`，且用户必须先登记到
`platform_users`。`admin` 可以管理全部智能体；`member` 只能查看启用智能体，响应中不包含
系统提示词、外部地址和凭证引用。

| 方法与路径 | 权限 | 作用 |
|---|---|---|
| `GET /api/v1/agents` | admin / member | 查询智能体列表 |
| `GET /api/v1/agents/providers` | admin | 查询 Provider Descriptor |
| `GET /api/v1/agents/{agent_key}` | admin / member | 查询智能体详情 |
| `POST /api/v1/agents` | admin | 创建智能体 |
| `PUT /api/v1/agents/{agent_key}` | admin | 完整更新智能体及运行配置 |
| `PATCH /api/v1/agents/{agent_key}/enabled` | admin | 启用或停用 |
| `DELETE /api/v1/agents/{agent_key}` | admin | 删除智能体及运行配置 |

`GET /api/v1/agents?include_disabled=true` 仅管理员可用。

Provider Descriptor 返回稳定 Provider 类型、展示名称、声明能力、配置字段和
`supports_probe` / `supports_runtime`。当前三个 Provider 仅支持配置管理，真实探测与
运行时装配尚未实现，不能依据 Descriptor 宣称已可调用。

**能力挂载**

| 方法与路径 | 权限 | 作用 |
|---|---|---|
| `PUT /api/v1/agents/{agent_key}/mcp-servers/{mcp_key}` | admin | 挂载 MCP，重复调用保持幂等 |
| `DELETE /api/v1/agents/{agent_key}/mcp-servers/{mcp_key}` | admin | 解除 MCP 挂载 |
| `PUT /api/v1/agents/{agent_key}/skills/{skill_key}` | admin | 挂载 Skill，重复调用保持幂等 |
| `DELETE /api/v1/agents/{agent_key}/skills/{skill_key}` | admin | 解除 Skill 挂载 |

只能挂载启用状态的 MCP 或 Skill。成员读取智能体时只返回已挂载能力的名称和摘要。

### POST `/api/v1/agents/{agent_key}/chat`

管理员或普通成员都可以运行已启用智能体。

**请求体**

| 字段 | 类型 | 说明 |
|---|---|---|
| `message` | string | 1～20000 字符的用户消息 |
| `session_id` | string? | 继续已有会话；省略时创建新会话 |
| `reading_context` | object? | 当前阅读材料与选中文本 |
| `reading_context.item_id` | string? | 目录中的材料 ID；不存在时返回 422 |
| `reading_context.selected_text` | string? | 用户选中文本，最多 5000 字符 |

**成功响应**（200）

| 字段 | 类型 | 说明 |
|---|---|---|
| `session_id` | string | 持久化会话 ID |
| `run_id` | string | 本次运行记录 ID |
| `agent_key` | string | 运行的智能体 |
| `reply_id` | string? | AgentScope 回复 ID |
| `text` | string | 完整模型回复 |

**常见错误**

- `401`：未登录
- `403`：用户未登记
- `404`：智能体不存在
- `409`：智能体停用，或当前 Provider 不支持运行
- `422`：运行配置与模型供应商无效
- `502`：模型调用失败
- `503`：缺少模型密钥

同一用户在同一智能体下传入相同 `session_id` 即可继续多轮对话。服务会恢复
最近 100 条用户/助手消息；进程内运行态按“用户 + 智能体 + 会话”缓存，空闲
达到 `agent_runtime_idle_ttl_seconds` 后回收。跨进程或缓存失效时会从 MySQL
历史重建 AgentScope 上下文。

请求中的 `reading_context` 会作为内部提示注入模型，包含材料标题、阅读进度和
选中的文本；用户原始消息仍按原文持久化，不保存内部提示。

阅读进度查到 `completed` 时写「已读完」，`started` 时写「阅读中」，查询成功但没有该课记录时写「尚无进度记录」。查询失败（包括 Supabase 尚未补上 `user_progress.created_at`）时写「读取失败，本次不能判断阅读进度」，不会写成没有记录。`GET /api/v1/progress` 在这类失败时仍返回 502。

同一次提示还会带上两层分开的上下文，见下文「舟师两层上下文」：

- 第一层是受体积上限约束的静态教学主线，可选地附上当前材料导读节选。
- 第二层是该用户已保存的讲解偏好、知识点、未解决卡点和最近一次测验摘要。
- 作答全文不进入提示。对话历史仍作为消息列表补充，不写进教材文件。

### POST `/api/v1/agents/{agent_key}/chat/stream`

使用 Server-Sent Events 返回流式文本。管理员和成员均可运行已启用智能体。

事件类型：

| `event` | 数据 | 说明 |
|---|---|---|
| `session` | `session_id`, `run_id` | 首个事件；前端据此继续同一会话 |
| `start` | `reply_id`, `name` | 开始回复 |
| `text_delta` | `reply_id`, `delta` | 增量文本 |
| `done` | `reply_id`, `finished_reason` | 回复结束 |
| `error` | `message` | 流开始后的模型错误 |

响应头包含 `Cache-Control: no-cache` 和 `X-Accel-Buffering: no`。成功结束后，
服务端保存助手消息并把运行记录标记为 `completed`；模型或数据库异常标记为
`failed`；客户端主动断开时标记为 `interrupted`。

### 会话 API

| 方法与路径 | 权限 | 作用 |
|---|---|---|
| `GET /api/v1/agent-sessions?agent_key={agent_key}` | 会话所有者 | 最近 50 个会话 |
| `GET /api/v1/agent-sessions/{session_id}/messages` | 会话所有者 | 会话详情与全部消息 |

会话按 `user_id` 隔离。用户只能读取自己的会话；不存在的会话和他人会话统一返回
404，避免泄露会话是否存在。会话列表按更新时间倒序，消息按创建顺序返回。

---

## MCP 配置 API

所有 MCP 配置接口仅管理员可用。

| 方法与路径 | 作用 |
|---|---|
| `GET /api/v1/mcp-servers` | MCP 列表 |
| `GET /api/v1/mcp-servers/{mcp_key}` | MCP 详情 |
| `POST /api/v1/mcp-servers` | 创建 MCP |
| `PUT /api/v1/mcp-servers/{mcp_key}` | 完整更新 MCP |
| `PATCH /api/v1/mcp-servers/{mcp_key}/enabled` | 启用或停用 |
| `DELETE /api/v1/mcp-servers/{mcp_key}` | 删除 MCP 及智能体关联 |

支持 `stdio` 和 `http` 传输。`stdio` 必须提供 `command`，`http` 必须提供 `url`。
`environment` 和 `headers` 只允许非敏感参数；Token、密码和密钥使用
`secret_environment` / `secret_headers` 保存 `secret://...` 引用。

管理响应只返回 `secret_environment_keys` 和 `secret_header_keys`，不回显引用值。
更新时省略 secret 字段会保留原引用；明确提交空对象会清空。

---

## Skill 配置 API

所有 Skill 配置接口仅管理员可用。

| 方法与路径 | 作用 |
|---|---|
| `GET /api/v1/skills` | Skill 列表 |
| `GET /api/v1/skills/{skill_key}` | Skill 详情 |
| `POST /api/v1/skills` | 创建 Skill |
| `PUT /api/v1/skills/{skill_key}` | 完整更新 Skill |
| `PATCH /api/v1/skills/{skill_key}/enabled` | 启用或停用 |
| `DELETE /api/v1/skills/{skill_key}` | 删除 Skill 及智能体关联 |

`source_path` 必须是仓库内相对路径，拒绝绝对路径、盘符和 `..` 越界。

**创建或更新请求**

| 字段 | 说明 |
|---|---|
| `agent_key` | 小写字母/数字开头，可含 `._-`，全局唯一 |
| `display_name` | 展示名称 |
| `description` | 可选说明 |
| `agent_type` | `agentscope`、`http`、`a2a` |
| `capabilities` | 能力标签数组 |
| `metadata` | 扩展元数据 |
| `is_enabled` | 是否启用 |
| `agentscope_config` | `agentscope` 类型必填 |
| `external_config` | `http` / `a2a` 类型必填 |

`http` 类型必须提供 `external_config.endpoint`；`a2a` 类型必须提供
`external_config.agent_card_url`。外部配置中的 `auth_ref` 只保存密钥引用。

**常见错误**：401 未认证；403 未登记、角色不足或查看停用智能体；409 标识重复；422 配置类型不匹配。

---

## GET `/api/v1/catalog`

**作用**：返回完整材料目录（`library/tracks.yaml` 解析结果）。

**入参**：无。

**成功响应**（200）：与 YAML 结构一致，根字段 `tracks: Track[]`。

**Track**

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | string | 轨道 id，如 `ml` |
| `title` | string | 轨道标题 |
| `description` | string? | 说明 |
| `items` | Item[] | 该轨论文列表 |

**Item**

| 字段 | 类型 | 说明 |
|------|------|------|
| `item_id` | string | 唯一 id |
| `title` | string | 论文标题 |
| `source_url` | string? | DOI 等 |
| `translation_tier` | number? | 1 或 2 |
| `content_mode` | string? | 如 `external_cn_community` |
| `reading` | object? | 见下 |

**reading**

| 字段 | 类型 | 说明 |
|------|------|------|
| `en` | string? | 仓库内 `en.md` 相对路径（Markdown 原文） |
| `en_display` | `"pdf"` \| `"markdown"`? | `pdf` 时原文 Tab 用页内 PDF |
| `en_pdf_url` | string? | 官方/镜像 PDF URL（`en_display: pdf` 时必填） |
| `cn` | string? | `cn.md` 路径 |
| `guide` | string? | `guide.md`（API 仍可读；v0.6 前端不展示） |

---

## GET `/api/v1/items/{item_id}/reading/{tab}`

**作用**：取单篇阅读内容。

**路径参数**

| 参数 | 说明 |
|------|------|
| `item_id` | 如 `ml-004-rf-2001` |
| `tab` | `en` \| `cn` \| `guide` |

**成功响应**（200）

| 字段 | 类型 | 说明 |
|------|------|------|
| `item_id` | string | 同路径 |
| `tab` | string | 同路径 |
| `format` | `"markdown"` \| `"pdf"`? | 缺省视为 `markdown` |
| `pdf_url` | string? | `format` 为 `pdf` 时存在 |
| `markdown` | string | Markdown 正文；PDF 模式下常为 `""` |

**行为**

- `tab=en` 且 Item 配置 `reading.en_display: pdf`：返回 `format: pdf` + `en_pdf_url`，**不**读取 `reading.en` 文件。
- 否则：读取 `reading.{tab}` 指向的文件，返回 `format: markdown` + 全文。

**常见错误**

| 状态 | 含义 |
|------|------|
| 404 | 未知 `item_id`、无该 tab、缺 `en_pdf_url`、或文件不存在 |
| 400 | 路径越界 |

**示例**

- `GET /api/v1/items/ml-004-rf-2001/reading/en` → PDF
- `GET /api/v1/items/ml-001-svm-1995/reading/en` → Markdown（`en.md`）
- `GET /api/v1/items/ml-004-rf-2001/reading/cn` → `cn.md`

---

## GET `/api/v1/progress`

**作用**：当前登录用户在 Supabase `user_progress` 表中的记录列表。

**请求头**：`Authorization: Bearer <access_token>`（Supabase 登录后 `session.access_token`）。

**成功响应**（200）

| 字段 | 类型 | 说明 |
|------|------|------|
| `items` | ProgressRow[] | 可能为空数组 |

**ProgressRow**

| 字段 | 类型 | 说明 |
|------|------|------|
| `user_id` | string | UUID |
| `item_id` | string | 材料 id |
| `status` | `"started"` \| `"completed"` | 阅读状态 |
| `read_at` | string? | ISO 时间（读完时） |
| `created_at` | string? | 创建时间。已有 Supabase 表需先执行 `docs/progress-schema.sql` 中的 `created_at` 补列 |
| `updated_at` | string? | 更新时间 |

**常见错误**：401 未带或无效 token；502 Supabase 配置或 PostgREST 错误。

---

## PUT `/api/v1/progress/{item_id}`

**作用**：写入或更新某篇材料的进度（服务端用 service role 按 `user_id` upsert）。

**路径参数**：`item_id` 须存在于目录。

**请求体**（JSON）

| 字段 | 类型 | 说明 |
|------|------|------|
| `status` | `"started"` \| `"completed"` | 必填 |

**成功响应**（200）：单条 **ProgressRow**（同上）。

**常见错误**：401；404 未知 `item_id`；502 数据库错误。

**后端环境变量**（`api/.env`，勿提交）：`SUPABASE_URL`、`SUPABASE_SERVICE_ROLE_KEY`。
如果本机 DNS 将 Supabase 解析到代理伪地址，可通过
`SUPABASE_CONNECT_IP` 指定后端固定连接 IP；TLS 仍按原域名校验。

**前端环境变量**（`kuzuozhou-web/.env.local`）：`VITE_SUPABASE_URL`、`VITE_SUPABASE_ANON_KEY`。

---

## 舟师两层上下文

DeepSeek 无状态。`prepare_chat` 每次都重新组装提示，两层分开，不把学习记录写进
`library/core-spine.md` 或论文正文。

| 层 | 内容 | 体积 |
|---|---|---|
| 第一层 | `library/core-spine.md` 的 Python→强化学习主线；若当前材料有导读，再附 `guide.md` 节选 | 整段最多 3500 字符。主线全文保留。超限只裁剪节选 |
| 第二层 | 当前用户的讲解偏好、知识点、未解决卡点、最近一次测验的得分和错题标识 | 独立组装，不因第一层超限而删除 |

没有学习记录时，第二层仍出现，并说明当前没有已保存记录。已有记录时，提示要求按记录继续，不把学习者当成新学员。

## 学习记录 API

身份继续用 Supabase Auth：`Authorization: Bearer <access_token>`。`user_id` 只从令牌解析，请求体不能传 `user_id`。未登录返回 401。资源不属于当前用户时返回 404。

课级 `started` / `completed` 仍用上面的 `GET/PUT /api/v1/progress`（Supabase `user_progress`）。不存储 `progress_percent`、`knowledge_strength` 或 1–5 分。进度摘要由知识点状态和测验结果计算。

测验、知识点、卡点和讲解偏好在业务库 MySQL，由 FastAPI 读写。

### 测验

`POST /api/v1/learning/quiz-attempts` 提交即保存，不需要另外的保存按钮。

请求体：

| 字段 | 说明 |
|---|---|
| `item_id` | 课或材料编号 |
| `quiz_id` | 该课测验标识 |
| `answers` | 至少一题。每题含 `question_id`、`answer`、`is_correct` |
| `concepts` | 可选。批改后要更新的知识点；`item_id` 省略时沿用本次答卷的课 |

`score` 由服务端按答对题数计算，客户端不能提交。同一答卷的 `question_id` 不能重复。

成功为 **201**，正文含 `persisted: true`、`attempt_id`、`score`、`question_count`、`submitted_at`、`created_at`、`updated_at` 和每题作答。只有 201 且 `persisted` 为 true 时，界面才能显示已提交。

保存失败为 **503**：

```json
{"detail": {"code": "quiz_not_persisted", "message": "测验提交没有保存成功，请重试。本次不应显示为已提交。"}}
```

此时答卷和同一次请求里的知识点更新都不会留下。校验失败为 422，同样视为未提交。

`GET /api/v1/learning/quiz-attempts?item_id={item_id}&quiz_id={quiz_id}` 返回当前用户该课最近 50 次答卷，含作答。`quiz_id` 可省略。

`GET /api/v1/learning/quiz-attempts/{attempt_id}` 读取一份答卷。他人或不存在统一 404。

### 知识点

`PUT /api/v1/learning/concepts`

```json
{"concepts": [{"concept_id": "py-01-variables", "item_id": "py-01", "status": "covered"}]}
```

`status` 为 `covered`、`needs_review` 或 `not_covered`。`not_covered` 会删除记录；没有记录就表示尚未覆盖。同一 `concept_id` 再次写入会替换状态，并保留原来的 `created_at`。已经记下的 `item_id` 不会被另一次写入改到别的课；`concept_id` 才是跨课的稳定标识。

舟师的第二层按该用户的全部记录判断是不是新学员。当前课的知识点和测验排在前面；其他课的知识点和最近一次测验仍会注入，不会因为打开新课就写成没有记录。

`GET /api/v1/learning/concepts?item_id={item_id}` 只返回已有记录。省略 `item_id` 时返回该用户全部知识点。

### 卡点

`POST /api/v1/learning/stuck-points` 新建一条 `open` 记录。正文含 `summary`（1–200 字），`item_id` 和 `concept_id` 可空。

`PUT /api/v1/learning/stuck-points/{stuck_id}` 将 `status` 改为 `open` 或 `resolved`。改为 `resolved` 时写入 `resolved_at`。他人的卡点返回 404。

`GET /api/v1/learning/stuck-points?item_id=&status=` 列出当前用户的卡点。下次舟师请求会注入仍为 `open` 的卡点摘要。

### 讲解偏好

每位用户只有一份当前记录。`PUT /api/v1/learning/preferences` 替换整份，旧值不会留在库里。

| 字段 | 取值 |
|---|---|
| `explanation_style` | `examples_first`、`intuition_then_formula`、`formula_first` |
| `verbosity` | `short`、`normal`、`detailed` |
| `note` | 可空，最多 500 字。学习者和舟师都通过这个接口更新 |

`GET /api/v1/learning/preferences` 返回 `{"preference": null}` 或当前记录。

### 课文摘要

`GET /api/v1/learning/lessons/{item_id}/summary` 给界面看某一课，不是完整仪表盘。

| 字段 | 说明 |
|---|---|
| `quizzed` | 该用户该课是否至少交过一次 |
| `attempt_count` | 答卷次数 |
| `latest_score` | 最近一次答对题数；未测过为 null |
| `latest_question_count` | 最近一次题目数 |
| `latest_quiz_id` / `latest_submitted_at` | 最近一次测验 |
| `covered_count` / `needs_review_count` | 该课知识点数量 |
| `concepts` | 最多 20 条 `concept_id`、`status`、`updated_at` |

响应里没有 `progress_percent`。阅读完成状态仍看 `/api/v1/progress`。
