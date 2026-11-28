# 苦作舟项目开发入口

## 项目目标

苦作舟同时是可持续使用的阅读学习产品和自主实现的多智能体平台。通过学习
`agent_platform` 与 `company-ai-workbench` 的架构和工程方法，逐步实现自己的
AgentScope、HTTP/A2A、MCP、Skill、会话和权限能力。

## 开始任务前

1. 先阅读 [文档导航](docs/README.md)。
2. 再阅读 [当前里程碑](docs/plans/current-milestone.md)。
3. 只加载与任务相关的 [稳定规范](docs/standards/README.md)。
4. 检查 Git 工作树，区分已有改动和本次任务改动。

用户最新明确要求优先于历史计划；冲突时先报告，不自行选择旧方案。

## 工作区边界

- `D:\Project\kuzuozhou` 是主仓库，包含内容、文档、后端和技能资源。
- `D:\Project\kuzuozhou-web` 是独立前端 Git 仓库。
- `D:\Project\agent_platform`、`D:\Project\company-ai-workbench` 和
  `D:\Project\agentscope` 是只读参考，不提交、不覆盖、不复制其业务标识。
- 参考实现的术语、成熟度和公司专属约束不能直接当成苦作舟的实现事实。

## 技术基线

- 前端：React、TypeScript、Vite。
- 后端：FastAPI、SQLAlchemy 2、Alembic、MySQL、Redis。
- 智能体：内部使用 AgentScope，外部通过 HTTP/A2A Adapter 接入。
- MCP 是工具协议，Skill 是能力包，不能把二者建模为智能体类型。

## 完成状态

每项能力只能使用以下状态：

- `未开始`
- `开发中`
- `代码已实现`
- `自动化测试通过`
- `真实环境验收通过`

读取文档、建表、引入依赖或 Mock 成功不能标记为完整能力。安全、权限、数据隔离、
迁移失败和核心链路不可用属于交付阻断。

## 强制约束

- 数据库结构变更必须通过 Alembic；禁止用 `create_all` 修改已有数据库。
- 所有写接口必须在服务端校验身份、角色和资源边界，不信任前端传入的身份字段。
- 密码、Token、API Key 和外部凭据只能保存安全引用或加密密文，不进入响应和日志。
- 新增智能体类型必须通过 Provider Adapter 和 Registry，不扩散类型判断分支。
- 修复缺陷、变更契约、权限或数据模型时，同步更新规范、计划和验收记录。
- 测试只能针对隔离测试数据库；测试代码必须拒绝删除非测试库的数据。

## Git 与交付

- 提交信息、推送说明和操作总结使用简体中文。
- 一个提交只包含一个可回滚的完整逻辑，按文件精确暂存，禁止默认 `git add -A`。
- 普通推送已获长期授权；强推、改写历史或删除远程分支仍需用户明确确认。
- 代码验证完成且提交逻辑完整时，明确提示“推送即可”并报告分支、提交和验证结果。
- 提交前执行 [质量检查脚本](scripts/quality.ps1)；无法执行的检查必须如实说明。
