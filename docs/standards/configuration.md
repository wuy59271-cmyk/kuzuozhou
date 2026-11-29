# 配置管理规范

## 配置来源

支持两种来源：

- `SETTINGS_SOURCE=env`：本地开发、自动化测试和紧急回退。
- `SETTINGS_SOURCE=nacos`：正常开发与部署使用的集中配置。

本地 `.env` 在 Nacos 模式下只保存 Nacos 引导信息：

```text
SETTINGS_SOURCE
NACOS_SERVER_ADDR
NACOS_NAMESPACE
NACOS_DATA_ID
NACOS_GROUP
NACOS_USERNAME
NACOS_PASSWORD
NACOS_TIMEOUT
NACOS_REFRESH_SECONDS
```

`NACOS_AUTH_*` 仅由本地 Docker Compose 创建 Nacos 容器时使用。

## Nacos 文档

- Namespace：`kuzuozhou-dev`
- Group：`DEFAULT_GROUP`
- Data ID：`kuzuozhou-api-runtime`
- 格式：JSON

密码和密钥按当前项目决定以明文保存在 Nacos。Nacos 访问权限因此是平台配置的
安全边界。Nacos 只能运行在私有网络，生产环境必须启用认证并限制账号。

## 启动

```text
读取本地 Nacos 引导变量
  → 下载完整 JSON
  → 拒绝未知字段
  → Pydantic 类型校验
  → 原子替换配置快照
  → FastAPI 启动
```

首次下载失败或配置非法时，应用必须拒绝启动，不能回退到旧密码或默认凭据。

## 热更新

以下字段允许热更新：

- DeepSeek Key、Base URL 和调用超时
- 健康检查超时
- 应用内其他不需要重建连接的业务参数

以下字段要求重启：

- 应用名称和版本
- MySQL 连接
- Redis 连接
- Supabase URL 和秘密密钥

热更新请求包含重启项变更时：

1. 保留当前连接参数。
2. 应用其他允许热更新的字段。
3. 标记 `pending_restart=true`。
4. 重启后使用 Nacos 最新值。

非法推送和 Nacos 刷新失败必须保留上一版可用快照。

## 发布

本地初次迁移：

```powershell
cd D:\Project\kuzuozhou\api
.\.venv\Scripts\python.exe scripts\publish_runtime_settings.py
```

先检查非敏感字段和敏感字段配置状态：

```powershell
.\.venv\Scripts\python.exe scripts\publish_runtime_settings.py --dry-run
```

发布脚本不会打印密码或密钥，并在发布后回读 Nacos 校验。

## 前端

前端不直接访问 Nacos。前端 `.env.local` 只保存 Supabase URL、可发布密钥和公开地址。

## Nacos 认证

本地 Nacos 使用认证模式。首次启动需要在控制台初始化管理员；默认账号密码必须在
使用前修改。
