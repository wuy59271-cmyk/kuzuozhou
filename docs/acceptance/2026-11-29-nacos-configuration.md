# Nacos 配置中心与热更新验收

## 环境

- 日期：2026-11-29
- Nacos：`2.4.3`
- Namespace：`kuzuozhou-dev`
- Data ID：`kuzuozhou-api-runtime`
- 存储格式：明文 JSON

## 实际执行

| 检查 | 命令或操作 | 结果 |
|---|---|---|
| Nacos 容器 | `docker compose up -d` | 启动成功，readiness 通过 |
| 管理员初始化 | Nacos 管理接口 | 成功 |
| Namespace 创建 | Nacos 管理接口 | `kuzuozhou-dev` 创建成功 |
| 配置发布 | `publish_runtime_settings.py` | 发布并回读校验成功 |
| 后端启动 | `SETTINGS_SOURCE=nacos` | `/health` 返回 `200` |
| 真实登录 | Supabase Gmail 管理员 | 成功 |
| 热更新 | Nacos 修改聊天超时 120→125 | 运行中服务即时变为 125，无需重启 |
| 热更新恢复 | Nacos 恢复 120 | 运行中服务即时恢复 120 |
| 自动化测试 | `scripts/quality.ps1` | `19/19` 通过 |

## 已验证能力

- 后端从单个 Nacos JSON Data ID 加载配置。
- 未知字段和非法 JSON 被拒绝。
- Nacos 不可用或刷新失败时保留上一版配置。
- 配置快照以原子方式替换。
- DeepSeek 模型参数和聊天超时支持热更新。
- MySQL、Redis、Supabase 和应用版本变更保留当前值并标记重启。
- 本地 `.env` 已不再保存 Supabase 秘密密钥。
- 管理员可读取不含秘密值的配置状态。

## 未完成

- DeepSeek API Key 尚未配置。
- Nacos 账号仍使用本地初始密码，正式使用前必须修改。
- 生产环境 TLS、独立账号和备份尚未配置。

## 结论

Nacos 配置读取、发布和热更新达到“真实环境验收通过”；启动项变更仍需重启，
符合当前配置边界。
