# 多智能体注册模型

## 设计目标

统一登记本平台创建的 AgentScope 智能体和未来接入的 HTTP/A2A 外部智能体，同时避免把模型、端点和协议塞进同一张表。

## 表职责

| 表 | 职责 |
|---|---|
| `agents` | 智能体身份、类型、能力、启停、版本和通用元数据 |
| `agentscope_agent_configs` | AgentScope 智能体的模型、提示词和运行参数 |
| `external_agent_configs` | HTTP/A2A 智能体的协议、端点、Agent Card 和凭证引用 |
| `mcp_server_configs` | 可被智能体挂载的 MCP 服务 |
| `skill_configs` | 可被智能体挂载的技能 |
| `agent_mcp_servers` | 智能体与 MCP 的关联 |
| `agent_skills` | 智能体与 Skill 的关联 |

## 智能体类型

`agents.agent_type` 当前约定：

- `agentscope`：由本平台 AgentScope 运行时装配和执行。
- `http`：通过通用 HTTP 适配器调用。
- `a2a`：通过 A2A Agent Card 和客户端协议调用。

首阶段不设置数据库枚举约束，便于协议演进；创建和更新接口必须校验类型。

## 配置约束

数据库无法用单表约束保证“按类型只能存在一种配置”，因此资源 API 必须执行：

- `agentscope`：必须且只能有 `agentscope_agent_configs`。
- `http` / `a2a`：必须且只能有 `external_agent_configs`。
- 删除智能体时，对应运行配置级联删除。
- MCP 和 Skill 可以分别挂载到不同类型智能体。

## 外部智能体安全

- `auth_ref` 只保存密钥管理系统的引用，不保存明文令牌。
- `endpoint` 和 `agent_card_url` 由管理员配置并校验。
- 外部智能体返回内容按不可信数据处理。
- 访问权限、公开范围和审批流程待沟通后实现。

## 权限边界

第一版采用独立的 `platform_users` 角色表，见
[权限模型](./standards/permissions.md)。智能体表暂不加入
`owner_id` 或 `scope`；当前平台资源由管理员统一管理，普通成员只能查看和运行。
