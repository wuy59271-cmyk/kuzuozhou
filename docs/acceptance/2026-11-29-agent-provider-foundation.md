# Agent Provider 基础验收

## 环境

- 日期：2026-11-29
- 分支：`main`
- 数据库：隔离 MySQL 测试库
- 外部依赖：无真实 Agent、模型或 A2A 服务

## 实际执行

| 检查 | 命令或操作 | 结果 |
|---|---|---|
| Python 编译 | `compileall` | 通过 |
| Provider 单元测试 | `python -m unittest tests.test_agent_providers -v` | `6/6` 通过 |
| API 与权限回归 | `python -m unittest discover -s tests -p "test_*.py" -v` | `8/8` 通过 |
| 迁移一致性 | `alembic check` | 无待生成迁移 |
| 前端检查 | `npm run lint` | 通过，保留 2 条既有警告 |
| 前端构建 | `npm run build` | 通过，保留产物体积提示 |
| 统一质量门禁 | `scripts/quality.ps1` | 通过 |

## 已验证能力

- AgentScope、HTTP、A2A 三个 Provider 可统一注册和发现。
- 重复和未知 Provider 失败关闭。
- Descriptor 暴露稳定类型、配置字段和能力状态。
- Agent CRUD 通过 Registry 选择和校验 Provider。
- `auth_ref` 拒绝非 `secret://` 值。
- 未实现探测时返回“不支持”，不会伪造成功。
- 管理员可读取 Descriptor，成员被拒绝。

## 未完成

- Provider 真实探测。
- AgentScope 运行时装配与模型调用。
- HTTP/A2A 真实请求、取消和生命周期验证。
- 凭据引用解析与安全存储服务。
- Descriptor 驱动的管理页面。

## 结论

Provider 配置基础已达到“自动化测试通过”；真实探测和运行尚未验收。
