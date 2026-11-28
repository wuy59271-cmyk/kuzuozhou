# agent_platform（只读参考仓）

| 项 | 说明 |
|----|------|
| 远程 | `https://gitlab.boshiyun.com.cn/algorithm/agent_platform.git` |
| 本地路径 | `D:\Project\agent_platform` |
| **约束** | **禁止向该 GitLab 仓库提交、推送任何代码**；仅拉取阅读与对照实现 |

## 本地只读措施

- 克隆后已对 `origin` 设置 **`pushUrl = no_push`**，误执行 `git push` 会失败。
- 请勿在 `agent_platform` 目录内 `git commit`；若需做实验，请复制到别的目录或 fork 到个人远程。

## 更新代码（允许）

```powershell
cd D:\Project\agent_platform
git pull origin main
```

## Cursor 工作区

在 [kuzuozhou.code-workspace](../kuzuozhou.code-workspace) 中已添加文件夹 **agent_platform (read-only)**。重新 **打开工作区** 后左侧可见。
