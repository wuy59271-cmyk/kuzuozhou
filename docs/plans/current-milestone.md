# 当前里程碑：Agent Provider 与资源配置基础

## 状态

`开发中`

## 已完成基础

- FastAPI、MySQL、Redis 和深度健康检查。
- Alembic 迁移管理。
- 多智能体注册表、AgentScope 配置表、外部智能体配置表。
- Supabase 身份下的 `admin` / `member` 两级权限。
- Agent 列表、详情、创建、更新、启停和删除 API。
- 两个 AgentScope 示例智能体。

## 本阶段目标

1. 引入 `AgentProvider` 接口、Descriptor 和 Provider Registry。
2. 实现 AgentScope、HTTP、A2A 三个 Provider 的最小骨架。
3. Agent CRUD 通过 Registry 校验 Provider 和配置。
4. 完成 MCP 与 Skill 的 CRUD。
5. 完成智能体与 MCP、Skill 的挂载和解除挂载。
6. 建立统一质量检查和隔离数据库测试。

## 范围外

- 真实模型对话和 SSE 流式输出。
- 外部智能体真实生产接入。
- 多租户、复杂 RBAC、逐资源 ACL。
- 自动多 Agent 编排。
- 使用 Mock 冒充真实 Agent 验收。

## 完成门槛

- Registry 对重复、未知和非法 Provider 失败关闭。
- 三个 Provider 至少通过 Descriptor 和配置校验测试。
- Agent、MCP、Skill CRUD 均使用隔离数据库测试。
- 成员无法修改资源，管理员可以挂载和解除能力。
- `/health`、迁移检查、后端测试和前端构建通过。
- 验收记录明确真实环境未完成项。
- 代码按逻辑拆分并形成可审查提交。

## 下一里程碑

本里程碑完成并记录验收后，再进入 AgentScope 运行时装配、多轮会话和真实聊天链路。
