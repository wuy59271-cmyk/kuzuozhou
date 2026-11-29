# 当前里程碑：Agent Provider 与资源配置基础

## 状态

`代码已实现`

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
- 两个 AgentScope 示例智能体。

## 本阶段目标

配置基础、真实 Supabase 管理员登录和运行时自动化测试已完成。真实模型回复仍需配置
`DEEPSEEK_API_KEY` 后验收。

## 范围外

- SSE 流式输出和多轮会话。
- 外部智能体真实生产接入。
- 多租户、复杂 RBAC、逐资源 ACL。
- 自动多 Agent 编排。
- 使用 Mock 冒充真实 Agent 验收。

## 完成门槛

- Registry 对重复、未知和非法 Provider 失败关闭。
- AgentScope Provider 已完成非流式单轮运行；HTTP/A2A 运行和真实探测仍待实现。
- Agent、MCP、Skill CRUD 均使用隔离数据库测试。
- 成员无法修改资源，管理员可以挂载和解除能力。
- `/health`、迁移检查、后端测试和前端构建通过。
- 验收记录明确真实环境未完成项。
- 代码按逻辑拆分并形成可审查提交。

## 下一里程碑

配置真实模型密钥并完成首条回复后，再进入 SSE 流式输出、多轮会话和运行记录。
