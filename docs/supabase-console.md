# Supabase 控制台：Project URL 在哪

你的项目 **Project URL**（本机已写入 `.env`）：

```text
https://airqvmtghtfsyrsmayam.supabase.co
```

与 **数据 API** 页里的地址同源：去掉末尾 `/rest/v1/` 即可。

## 以后自己找

1. 打开 [Supabase Dashboard](https://supabase.com/dashboard) → 选中项目 **kuzuozhou**
2. 左下 **齿轮 → Project Settings（项目设置）**
3. 左侧 **API**（不是 Integrations → Data API）
4. **Project URL** 一栏 → 复制 `https://xxxxx.supabase.co`

**API Keys** 在同一页或 **API → API Keys**：

| 用途 | 名称 |
|------|------|
| 前端 `kuzuozhou-web/.env.local` | Publishable / anon |
| 后端 `kuzuozhou/api/.env` | Secret / service_role |

## 本机文件

| 文件 | 说明 |
|------|------|
| `kuzuozhou-web/.env.local` | 前端，勿提交 Git |
| `kuzuozhou/api/.env` | 后端，勿提交 Git |
| `*.env.example` | 仅占位符，可提交 |

密钥曾出现在聊天里时，请在控制台 **Rotate** 后更新两个 `.env`。
