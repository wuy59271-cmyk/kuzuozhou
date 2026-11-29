# 稳定规范索引

以下文件定义苦作舟的长期工程边界。仓库没有单独规范时，以根 `AGENTS.md` 和用户
最新明确要求为准。

| 规范 | 作用 |
|---|---|
| [系统架构](./architecture.md) | 平台分层、职责和依赖方向 |
| [配置管理](./configuration.md) | Env/Nacos 来源、热更新、重启项和明文密钥边界 |
| [Agent Adapter](./agent-adapter.md) | 多智能体 Provider、Descriptor、探测和生命周期 |
| [权限模型](./permissions.md) | Supabase 身份、管理员和成员权限 |
| [测试与验收](./testing-and-acceptance.md) | 测试层级、能力状态和完成门槛 |
| [Git 与交付](./git-and-delivery.md) | 提交、推送、验证和交付边界 |

修改规范时必须说明原因、影响范围、迁移方式和验收证据。
