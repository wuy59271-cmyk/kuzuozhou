# Agent Adapter 规范

## Provider 类型

首版 Provider：

- `agentscope`：本平台创建并由 AgentScope 运行的智能体。
- `http`：普通 HTTP 业务智能体。
- `a2a`：支持 A2A Agent Card 和标准消息任务的智能体。

当前实现状态：三个 Provider 已完成配置校验、Descriptor 和 Registry；AgentScope
Provider 已支持非流式单轮运行时，HTTP/A2A 仍只支持配置。所有 Provider 的
`supports_probe=false`，真实探测尚未实现。

## 统一接口

Python 实现至少提供：

```python
class AgentProvider(Protocol):
    provider_type: str

    def descriptor(self) -> AgentProviderDescriptor: ...
    def validate_config(self, config: object) -> None: ...
    async def probe(self, config: object) -> ProbeResult: ...
    async def build_runtime(self, agent: Agent): ...
    async def close(self) -> None: ...
```

运行时不支持的能力必须明确声明，例如取消、流式输出或工具调用，不能静默假装支持。

## Registry

- 每种 Provider 使用稳定唯一类型注册。
- 重复类型、空类型、非法 Descriptor 必须在启动时失败。
- 未知 Provider 必须失败关闭，不能回退到其他类型。
- API 和业务服务通过 Registry 获取 Provider，不直接实例化具体 SDK。

## Descriptor

Descriptor 至少包含：

- Provider 类型和展示名称
- 能力集合
- 是否支持真实探测
- 配置字段及类型
- 敏感字段是否必须使用凭据引用

前端按 Descriptor 决定字段和能力显隐，但后端仍须重新校验，不能只依赖按钮隐藏。

## 探测和发布

- 保存草稿不代表 Provider 可用。
- 启用或发布前必须执行真实探测并记录结果。
- 外部 URL 只允许约定的 HTTP/HTTPS，禁止内嵌账号密码。
- 设置连接、读取和总调用超时，限制响应体大小。
- 禁用自动重定向，避免凭据被转发到其他 Host。
- 日志只记录脱敏地址、稳定错误码和耗时。

## 生命周期

Adapter 创建的 HTTP 客户端、Agent、连接池和后台任务必须在缓存淘汰和应用停止时
关闭。取消操作要区分“用户取消”“超时”和“远端失败”。

## 完成门槛

新增 Provider 只有在以下全部完成后才算接入：

1. 强类型配置和 Descriptor 已实现。
2. Registry 注册和重复检测有测试。
3. 探测、超时、错误归一化有测试。
4. 运行时和关闭流程有真实或可复现验证。
5. 权限、凭据脱敏和日志有测试。
6. 计划和验收记录已更新。
