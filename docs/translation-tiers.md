# 论文中文译文分级（入库用）

在 [narrow-paper-policy.md](./narrow-paper-policy.md) 的「窄论文」前提下，译文按 **tier** 审核；`tracks.yaml` 的 `translation_tier` 与 `content_mode` 须一致。

## Tier 1（优先，严格）

| 字段 | 值 |
|------|-----|
| `translation_tier` | `1` |
| `content_mode` | `hosted_cn` 或 `external_cn` |
| 来源 | CCF 通讯等 **可核对译者**、期刊/机构发布的 **论文级全文** 中文 PDF 或授权转载 |
| 禁止 | 教材章冒充译文；无译者署名的搬运站全文 |

## Tier 2（放宽：经典 ML 等无 Tier 1 时）

**启用条件**：按 [ml-paper-curriculum.yaml](./ml-paper-curriculum.yaml) 等顺序表，在 CCF / 译者主页检索后 **仍无 Tier 1**，且用户同意放宽（2026-10-19 起 ML 轨启用）。

| 字段 | 值 |
|------|-----|
| `translation_tier` | `2` |
| `content_mode` | `external_cn_community` |
| 要求 | **论文级全文**（非摘要/解读合集）；`cn.md` 标明译者/发布页、**非 CCF 官方**；**站内不托管**未授权全文 |
| 外链白名单（v0 自用） | **CSDN** 等社区站：全文结构完整、**译者可溯** 即可作 `cn.md` 入口；**站内仍不托管**正文 |
| 默认排除 | 无署名搬运、网盘合集、教材章冒充论文译文 |
| 升级 | 出现 Tier 1 译本 → 改 `content_mode` 与 `cn.md`，保留 `item_id` |

### 非商用阶段 vs 商用上线

| 阶段 | 约定 |
|------|------|
| **当前（自用 / 非商用）** | Tier 2 允许链到 CSDN 等社区全文，供个人阅读；产品未对外收费、未作商业分发时按此执行。 |
| **商用 / 对外 SaaS 前** | 须逐条处理所有 `translation_tier: 2` 的 Item（见下「商用前清单」）；**不得**在未获授权情况下将社区译文嵌入产品或批量提供给用户。 |

**商用前清单（每条 Tier 2 Item 至少选一）：**

1. 换为 **Tier 1**（CCF/官方 PDF 或明确授权转载）并更新 `cn.md`；或
2. 取得译者/版权方 **书面或邮件授权** 后改为 `hosted_cn` / 合规 `external_cn`；或
3. **下架译文入口**（仅保留 `en.md` + 说明），直至有合法中文来源；或
4. 产品改为 **仅英文原文** + 舟师基于 `guide.md`（不链未授权全文）。

跟踪：`library/tracks.yaml` 中 `translation_tier: 2` 的 `item_id`；上线前在 PLAN 待办勾选「Tier 2 译文合规复审」。

## Tier 0（不进库）

- 只有英文、只有教材/维基、只有部分章节翻译、只有 Domingos 类通识短文。

## ML 轨 Tier 1 检索结论（2026-10-19）

按学院顺序 SVM → AdaBoost → Bagging → RF → GBM：**未发现** CCF 通讯/刘知远译者页等级的 **窄论文全文** 译本（Domingos 有 Tier 1 但 **非窄论文**，已排除）。
Tier 2 已入库：SVM（CSDN 全文）、Bagging（经管之家全文）、RF（CSDN 论文研读）。**未入库**：AdaBoost 无全文；GBM 仅节选。
