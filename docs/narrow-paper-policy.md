# 材料库选篇：仅「窄技术论文」

## 什么叫窄技术论文

| 是 | 不是 |
|----|------|
| 单篇、单主题、有明确问题与贡献（如 AdaBoost、Attention、某 RSI/Agent 论文） | 通识清单、行业踩坑合集（如 Domingos 12 条） |
| 可对应一篇 PDF / arXiv / 会议论文 | 教材章节、博客合集、课程讲义 |
| 各轨道 **ml / dl / rl / llm_agent** 只收此类 | **foundations** 自编短文不入库（已取消） |

## 入库硬条件

1. **原文**：`tracks.yaml` 中 `source_url` + 下列之一：**(a)** `reading.en_display: pdf` 与 `en_pdf_url`；**(b)** `reading.en` 指向 `en.md`（Markdown）。
2. **译文**：`cn.md` 为用户可点开读的 **论文级中文**；分级见 [translation-tiers.md](./translation-tiers.md)。
   - **Tier 1**：`hosted_cn` 或 `external_cn`（CCF/可核对译者官方全文）
   - **Tier 2**（经典 ML 等无 Tier 1 时）：`external_cn_community` — 社区 **全文** 外链（含 **CSDN**，译者可溯），站内不托管正文；**自用非商用**可用，商用前见 [translation-tiers.md](./translation-tiers.md)
3. **导读**：`guide.md` 可选，不替代原文/译文；v0.6 阅读器 UI 不展示导读 Tab。
4. 无 Tier 1/2 论文级译文 → **不进库**，记在 [ml-paper-curriculum.yaml](./ml-paper-curriculum.yaml) 等顺序表。

## 轨道（大顺序）

**ml → dl → rl → llm_agent**（见 [curriculum-overview.md](./curriculum-overview.md)）

- **ml**：经典 ML 单篇；顺序见 [ml-paper-curriculum.yaml](./ml-paper-curriculum.yaml)
- **dl**：CNN、ResNet、Transformer 等单篇
- **rl**：DQN、策略梯度等单篇
- **llm_agent**：RAG、Tool-use、RSI 等单篇

**ML 轨**：ml-001 SVM、ml-003 Bagging、ml-004 RF 为 Tier 2；**ml-002 AdaBoost、ml-005 GBM 暂缺译文未入库**。见 `ml-paper-curriculum.yaml`。
