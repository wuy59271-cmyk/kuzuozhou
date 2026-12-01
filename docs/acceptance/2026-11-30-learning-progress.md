# 学习记录与两层上下文验收

## 环境

- 日期：2026-11-30
- 分支：`cursor/learning-progress-persistence-8208`
- 数据库：MySQL `kuzuozhou_quality_test`（隔离测试，名称以 `_test` 结尾）
- 迁移：`f65160b549fa`
- 配置：`SETTINGS_SOURCE=env`，`KUZUOZHOU_TEST_DATABASE=1`
- 外部依赖：未调用真实 Supabase 或 DeepSeek

## 实际执行

| 检查 | 命令或操作 | 结果 |
|---|---|---|
| Python 编译 | `python -m compileall -q api` | 通过 |
| Alembic 模型差异 | `alembic check` | 无待生成迁移 |
| 隔离库迁移 | `alembic upgrade head` | 通过，含 `f65160b549fa` |
| 后端测试 | `python -m unittest discover -s tests -p test_*.py -v` | `36/36` 通过 |
| 前端 lint / 构建 | 未执行 | 本期不改 kuzuozhou-web |
| `scripts/quality.ps1` | 未执行 | 当前环境没有 Windows PowerShell 和前端仓库 |

## 已验证

- 未登录访问测验、知识点、卡点、偏好、课文摘要和阅读进度均返回 401。
- 用户只能读取自己的答卷、知识点和卡点；他人的答卷和卡点返回 404。
- 测验提交保存题目标识、作答、对错、服务端计算的答对题数和提交时间，并能列出该课历史答卷。
- 模拟提交失败返回 503 且 `code` 为 `quiz_not_persisted`，失败的答卷和同批知识点都不会留下。
- 知识点状态可从已覆盖改为需复习；`not_covered` 删除记录。没有 `progress_percent` 或 `knowledge_strength` 列。
- 卡点可记录并解决。讲解偏好第二次写入替换第一次，每位用户只有一行。
- `prepare_chat` 同时注入第一层主线和该用户的第二层记录。作答全文和论文正文不进入提示。另一名用户看不到这些记录。
- 第一层超过 3500 字符时保留主线全文，只截断材料节选，第二层原文仍在。
- 用户消息仍按原文入库。标记读完接口在替身存储下仍返回 completed。
- 静态主线文件在写入学习记录后内容不变。

## 未完成

- 真实 Supabase 上执行 `user_progress.created_at` 补列。
- 真实登录、真实 DeepSeek 回复和浏览器交卷。
- kuzuozhou-web 调用这些接口并展示失败状态与课文摘要。
- 舟师运行时没有自动写偏好的工具；学习者和舟师确认后的偏好都走 `PUT /api/v1/learning/preferences`。

## 补测：阅读进度查询失败

`prepare_chat` 原先把 `list_progress` 的异常收成空状态，提示写成「尚无进度记录」。现已分开：

- 查询成功且没有该课记录：`阅读状态：尚无进度记录`
- 查询失败（包括缺少 `created_at` 这类错误）：`阅读状态：读取失败，本次不能判断阅读进度`
- `GET /api/v1/progress` 在同一错误下仍返回 502

命令与上表相同，结果为 `37/37` 通过。其中 `test_progress_lookup_failure_is_not_reported_as_empty` 同时覆盖失败、空列表和已读完。

## 补测：换课仍认出老学员

第二层不再只看当前课。打开另一课时，仍注入该用户已有知识点和最近测验，并写明不要当成新学员。已有 `item_id` 的知识点不会被另一课的写入改走。

同一命令再跑为 `38/38` 通过。新增 `test_other_lesson_records_stay_in_layer2`。

## 结论

`自动化测试通过`
