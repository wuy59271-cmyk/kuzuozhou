# 材料 Item：用户阅读什么

## v0.7 产品取向

- **只展示中文可读材料**（无「原文」Tab，不收集英文正文）。
- 每篇 Item 在 `tracks.yaml` 配置 **`reading.cn`** → `cn.md`（摘要、出处、外链或将来 PDF）。
- `source_url`（DOI）仅作索引，界面不读英文。

## cn.md 里常见内容

| 类型 | 含义 |
|------|------|
| Tier 2 外链 | 社区全文或研读（CSDN、经管之家等），见 [ml-cn-sources.md](./ml-cn-sources.md) |
| 将来 `cn_display: pdf` | 页内中文 PDF（需稳定 `cn_pdf_url`，API 已支持） |
| 将来 `hosted_cn` | 全文写在 `cn.md` 或站内 PDF |

`guide.md` 可保留供舟师，阅读器不展示。

## 舟师

以当前中文材料 + `item_id` + 用户摘录为讨论范围。
