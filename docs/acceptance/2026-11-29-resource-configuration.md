# MCP、Skill 与能力挂载验收

## 环境

- 日期：2026-11-29
- 分支：`main`
- 数据库：隔离 MySQL 测试库
- 外部依赖：无真实 MCP Server 或 Skill 运行时

## 实际执行

| 检查 | 命令或操作 | 结果 |
|---|---|---|
| MCP 密钥引用迁移 | `alembic upgrade head` | 通过，存量行回填空 JSON |
| 后端集成测试 | `python -m unittest discover -s tests -p "test_*.py" -v` | `9/9` 通过 |
| Provider 单元测试 | 随集成测试执行 | `6/6` 通过 |
| 前端检查与构建 | `scripts/quality.ps1` | 通过，保留既有警告 |
| 统一质量门禁 | `scripts/quality.ps1` | 通过 |

## 已验证能力

- MCP 与 Skill 的列表、详情、创建、更新、启停和删除。
- 管理端权限和成员 `403` 隔离。
- MCP 唯一标识冲突返回 `409`。
- stdio/HTTP MCP 配置校验。
- MCP 非敏感参数与 `secret://` 引用分离。
- secret 引用不回显；更新省略字段时保留，空对象时清空。
- 明文敏感参数和嵌套敏感配置被拒绝。
- Skill 相对来源路径校验。
- MCP/Skill 幂等挂载和解除挂载。
- 删除已挂载能力时关联关系自动清理。
- 成员读取智能体只获得能力摘要。

## 未完成

- 真实 MCP initialize、tools/list 和工具调用。
- 真实 Skill 文件加载与运行。
- Provider/能力健康探测。
- 凭据解析服务。
- 管理页面和真实 Supabase 登录验收。

## 结论

资源配置能力达到“自动化测试通过”；真实外部能力尚未接入。
