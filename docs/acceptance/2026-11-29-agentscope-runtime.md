# AgentScope 运行时装配验收

## 环境

- 日期：2026-11-29
- AgentScope：`2.0.2`
- 模型供应商：DeepSeek
- 登录身份：真实 Supabase Gmail 管理员

## 实际执行

| 检查 | 命令或操作 | 结果 |
|---|---|---|
| AgentScope 安装 | `pip install -r requirements.txt` | 成功安装 2.0.2 |
| Python 编译 | `compileall` | 通过 |
| Provider 单元测试 | 随后端测试执行 | 通过 |
| 后端集成测试 | `scripts/quality.ps1` | `13/13` 通过 |
| 真实登录 | Supabase 密码登录 | 成功 |
| 聊天接口边界 | `POST /agents/zhou-shi/chat` | 配置 Key 前正确返回 `503` |
| Nacos 模型配置 | Nacos 写入 DeepSeek Key | 运行中服务热更新识别，无需重启 |
| 第一条真实回复 | `POST /agents/zhou-shi/chat` | 成功，耗时 8.24 秒，回复“舟师已连接” |

## 已验证能力

- AgentScope Provider Descriptor 声明 `supports_runtime=true`。
- AgentScope Agent 由数据库配置装配。
- DeepSeek 模型供应商和模型名称校验。
- 模型 API Key 从本地环境变量读取，不进入数据库或响应。
- Runtime 回复转为平台统一 `AgentChatResult`。
- API 允许管理员和成员运行已启用智能体。
- 停用、未知、未授权和不支持运行的 Provider 失败关闭。
- 模型客户端在请求结束后关闭。
- DeepSeek Key 通过 Nacos 热更新后立即用于模型调用。
- 真实回复 ID：`6f4324f5032a474cbadd0ae596c737c7`。

## 未完成

- 尚未实现 SSE 流式输出。
- 尚未实现多轮会话、历史记录、取消和运行台账。
- 尚未用舟师 Skill 和阅读上下文装配运行时。

## 结论

AgentScope 运行时、Nacos 模型配置和第一条真实 DeepSeek 回复均已完成真实验收。
