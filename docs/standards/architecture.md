# 系统架构规范

## 目标结构

```text
React 前端
  → FastAPI API
  → 身份与权限
  → Agent Provider Registry
  → AgentScope / HTTP / A2A Adapter
  → 模型、MCP、Skill 和业务上下文
```

MySQL 保存配置、版本、权限和运行台账；Redis 保存会话、缓存和并发协调数据。

## 后端职责

- API 层：协议解析、输入输出结构和 HTTP 状态，不写业务编排。
- 应用服务层：权限、事务、资源校验和跨组件流程。
- Provider 层：按智能体类型完成配置校验、探测、运行装配和关闭。
- 数据层：SQLAlchemy 模型、查询和 Alembic 迁移。
- 集成层：AgentScope、HTTP、A2A、MCP 和外部服务的协议适配。

新增能力优先形成一条可追踪的纵向调用链，不为减少文件数量建立万能 Controller、
万能 Service 或接收任意 `dict` 的运行时入口。

## 多智能体边界

- 平台统一登记智能体身份，不把模型、提示词和外部端点全部堆进注册表。
- `agents` 保存公共身份；运行配置由类型专用表保存。
- Provider Registry 负责根据类型选择 Adapter，业务调用不直接依赖具体 SDK。
- MCP 和 Skill 是智能体可挂载能力，不是智能体类型。
- 外部智能体返回的内容按不可信数据处理。

## 配置和数据

- 数据库结构以 Alembic 为唯一变更入口。
- 密钥只保存 `secret://...` 引用或应用加密后的密文。
- 前端只能提交服务端声明过的字段，不能提交原始运行配置 JSON。
- 公开响应不返回提示词、内部端点、凭证引用和诊断细节。
- 运行时状态不替代持久化配置；草稿、启用和发布状态必须区分。

## 依赖方向

- 前端不能直接调用外部 Agent、MCP 或数据库。
- API 和应用服务不能直接依赖 AgentScope、A2A 或 MCP SDK 类型。
- Adapter 内部可以依赖协议 SDK，但必须向上返回平台统一模型和错误。
- 下游组件不能反向依赖具体页面或 Controller。
