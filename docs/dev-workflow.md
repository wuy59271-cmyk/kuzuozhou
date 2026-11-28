# 前后端联调说明（零基础向）

## 两个仓库各是什么

| 仓库 | 路径 | 角色 |
|------|------|------|
| **kuzuozhou** | `D:\Project\kuzuozhou` | **后端**：磁盘上的 `library/` + 用 Python **读文件** 并通过 HTTP 返回 |
| **kuzuozhou-web** | `D:\Project\kuzuozhou-web` | **前端**：浏览器里跑的页面，用 **fetch** 向后端要 JSON 和 Markdown |

前端仓库里**没有**论文正文；改论文只改后端仓的 `library/`，刷新页面即可（经 API 重新读取）。

## 连接方式（开发环境）

```
浏览器  http://localhost:5173  （前端 Vite）
    │
    │  fetch("/api/v1/catalog")   ← 浏览器以为请求的是 5173
    ▼
Vite 开发服务器（代理 proxy）
    │  转发到 http://127.0.0.1:8080/api/v1/catalog
    ▼
FastAPI（kuzuozhou/api） 读 tracks.yaml 和 .md 文件
```

- **5173**：你只打开这个地址看 UI。
- **8080**：后端 API，一般不用在浏览器里直接逛；用下面「自检」里的链接或 curl 测。

代理配置在 `kuzuozhou-web/vite.config.ts` 的 `server.proxy`。

## 每天怎么启动（联调）

**终端 1 — 后端**

```powershell
cd D:\Project\kuzuozhou\api
.\.venv\Scripts\activate   # 若已创建 venv
pip install -r requirements.txt
uvicorn main:app --reload --host 127.0.0.1 --port 8080
```

**终端 2 — 前端**

```powershell
cd D:\Project\kuzuozhou-web
npm run dev
```

浏览器打开：<http://localhost:5173>

**Cursor 左侧同时看前后端**（任选其一）：

- **文件 → 打开工作区** → `D:\Project\kuzuozhou\kuzuozhou.code-workspace`（从后端仓打开，含 `../kuzuozhou-web`）
- 或 → `D:\Project\kuzuozhou-dev.code-workspace`（从 `D:\Project` 打开）

左侧应出现 **backend (kuzuozhou)** 与 **frontend (kuzuozhou-web)** 两个根目录。舟师 POC 需要时再 **添加文件夹** → `D:\Project\agentscope`。

## 怎么确认「连上了」

1. 后端单独测：<http://127.0.0.1:8080/health> 应返回 `{"status":"ok"}`。
2. 目录：<http://127.0.0.1:8080/api/v1/catalog> 应看到 JSON（含 ml 轨 3 条 item）。
3. 前端：左侧能列出三篇论文；点 SVM，**译文** Tab 有表格和 CSDN 链接。
4. 若左侧报红字错误：多半是 **8080 没起** 或代理未生效（先起后端再起 `npm run dev`）。

**Windows 端口占用**：若 uvicorn 报 `WinError 10048`（8080 已被占用），在 PowerShell 执行 `netstat -ano | findstr :8080` 找到占用进程的 PID，在任务管理器结束该进程，或临时把 `vite.config.ts` 的 proxy `target` 与 uvicorn 的 `--port` 改成同一空闲端口（如 8081）。

浏览器 **F12 → Network**：点一篇材料，应看到对 `/api/v1/items/.../reading/cn` 的请求，状态 **200**。

## 改内容 vs 改界面

| 你想改… | 改哪里 | 要不要重启 |
|---------|--------|------------|
| 论文、`cn.md`、tracks.yaml | `kuzuozhou/library/` | 后端 `--reload` 会热重载；刷新浏览器 |
| 书架样式、Tab 逻辑 | `kuzuozhou-web/src/` | 前端 HMR 自动刷新 |
| 新增 API 字段 | `kuzuozhou/api/main.py` + 前端 `api.ts` / 组件 | 重启 uvicorn（或 reload） |

## 和舟师（:8000）的关系

v0.5 **未接** Agent Service。日后右栏聊天会再连 `agentscope`（:8000），与 Content API（:8080）是**另一条线**：一个管**读材料**，一个管**对话**。
