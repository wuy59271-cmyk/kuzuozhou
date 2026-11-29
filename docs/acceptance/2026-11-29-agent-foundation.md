# 智能体基础设施与 CRUD 验收

## 范围

- FastAPI、MySQL、Redis 和 `/health`
- Alembic 初始迁移和智能体注册表拆分
- `platform_users` 身份角色
- Agent CRUD 与成员只读边界
- 两个 AgentScope 示例智能体

## 实际执行

- MySQL 8.4 与 Redis 7.4 容器健康。
- `alembic upgrade head`、降级和再次升级通过。
- `alembic check` 无待生成迁移。
- `/health` 返回 `200`，MySQL 和 Redis 均为 `ok`。
- Agent CRUD 与权限的隔离数据库集成测试 `2/2` 通过。
- 重复执行示例智能体种子脚本不会创建重复记录。
- Python 编译和 `pip check` 通过。
- 前端 `oxlint` 通过，但存在 2 条 React Fast Refresh / Effect 警告。
- 前端生产构建通过，产物约 598 kB，并提示可继续做代码分包优化。
- 统一质量脚本 `scripts/quality.ps1` 执行通过，测试数据库已自动清理。

## 未完成或未验证

- 新 Gmail 管理员账号已通过真实 Supabase 登录验证，健康检查、智能体、Provider
  和 MCP 管理接口均返回 `200`。
- 第二个用户尚未在 Supabase 注册，普通成员权限尚未登记和验收。
- 旧 163 账号的 `platform_users` 平台授权已删除；Supabase Auth 登录账号本身仍保留。
- 未使用浏览器验证管理页面，因为 Agent 管理前端尚未实现。
- AgentScope 运行时、真实模型对话、MCP 和 A2A 尚未接入。
- 前端 Agent 管理界面未开始。

## 结论

代码已实现，自动化测试通过。不得标记为真实环境完整验收。
