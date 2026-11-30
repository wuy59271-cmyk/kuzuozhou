# 当前里程碑：舟师多轮会话与运行态

## 状态

`自动化测试通过`

## 已完成基础

- FastAPI、MySQL、Redis 和深度健康检查。
- Alembic 迁移管理。
- 多智能体注册表、AgentScope 配置表、外部智能体配置表。
- Supabase 身份下的 `admin` / `member` 两级权限。
- Agent 列表、详情、创建、更新、启停和删除 API。
- Agent Provider 接口、Descriptor、Registry 和三个 Provider 配置适配器。
- Agent CRUD 的 Provider 选择和配置校验已统一经由 Registry。
- MCP 与 Skill 的管理员 CRUD、密钥引用和启停能力。
- 智能体与 MCP、Skill 的幂等挂载、解除挂载和删除级联清理。
- AgentScope 2.0.2 运行时装配和单轮聊天 API。
- DeepSeek 模型配置、超时、错误关闭和模型客户端清理。
- Nacos 2.4.3 单 Data ID 配置、明文凭据、实时热更新和重启项保护。
- 第一条真实 DeepSeek 模型回复，通过 Nacos 热更新获得模型密钥。
- 舟师 SSE 流式聊天接口和阅读页右侧聊天面板。
- 会话、消息和运行记录三张业务表及 Alembic 迁移。
- 按用户、智能体和会话隔离的 AgentScope 运行态缓存与空闲回收。
- 最近 100 条历史消息恢复、刷新后历史读取和会话所有者校验。
- 阅读材料标题、进度和选中文本的上下文注入。
- 前端历史会话切换、新对话和 SSE 会话 ID 续聊。
- 两个 AgentScope 示例智能体。

## 本阶段目标

真实 Supabase 管理员登录、Nacos 热更新、DeepSeek 回复、前端流式聊天和多轮会话已完成。
普通成员账号尚未注册，因此成员权限目前只有自动化测试结果。

## 范围外

- 外部智能体真实生产接入。
- 多租户、复杂 RBAC、逐资源 ACL。
- 自动多 Agent 编排。
- 跨进程运行态共享；当前缓存是单进程内存，多副本部署前需要迁移到 Redis。
- 使用 Mock 冒充真实 Agent 验收。

## 完成门槛

- Registry 对重复、未知和非法 Provider 失败关闭。
- AgentScope Provider 已完成多轮流式运行；HTTP/A2A 运行和真实探测仍待实现。
- 同会话第二轮能看到第一轮用户消息和助手回复，新会话不继承旧历史。
- 其他用户无法读取会话；SSE 首个 `session` 事件包含 `session_id` 和 `run_id`。
- 运行记录能落为 `completed` / `failed`，取消路径落为 `interrupted`。
- Agent、MCP、Skill CRUD 均使用隔离数据库测试。
- 成员无法修改资源，管理员可以挂载和解除能力。
- `/health`、迁移检查、后端测试和前端构建通过。
- 验收记录明确真实环境未完成项。
- 代码按逻辑拆分并形成可审查提交。

## 学习记录（Issue #1）

课级阅读状态仍在 Supabase `user_progress`。测验、知识点、卡点和讲解偏好在业务库，由 FastAPI 读写。每次舟师请求同时注入受体积上限约束的静态主线，以及该用户的学习记录。不存储 `progress_percent` 或 `knowledge_strength`。

## 下一里程碑

将舟师配置的 Skill、MCP 和按篇检索上下文真正装配进 AgentScope 运行时，并用真实
阅读问题完成质量验收。
