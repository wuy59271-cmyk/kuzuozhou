# ML 轨：中文译文从哪里来

苦作舟 **不收集、不展示英文原文**（无原文 Tab；`tracks.yaml` 仅配置 `reading.cn`）。
入库条件是能找到 **论文级中文**（Tier 1 优先，否则合格 Tier 2 社区全文/研读）。详见 [translation-tiers.md](./translation-tiers.md)。

## 已入库（3 篇）

| item_id | 论文 | 中文形态 | 链接 / 说明 |
|---------|------|----------|-------------|
| ml-001-svm-1995 | Cortes & Vapnik, SVM 1995 | Tier 2 **社区全文** | [CSDN 杨万里译](https://blog.csdn.net/Yang_Wanli/article/details/123664821)（见 `cn.md`） |
| ml-003-bagging-1996 | Breiman, Bagging 1996 | Tier 2 **社区全文 PDF** | [经管之家 AcaData 译](https://bbs.pinggu.org/thread-10562221-1-1.html)（帖内附件，见 `cn.md`） |
| ml-004-rf-2001 | Breiman, Random Forests 2001 | Tier 2 **论文研读长文** | [CSDN 研读](https://blog.csdn.net/weixin_44750583/article/details/99431770)（覆盖主要章节，非官方逐句译本） |

站内当前：`cn.md` = 摘要 + 合规说明 + **外链**；下一步可把 **中文 PDF 固定 URL** 写入 `reading.cn_display: pdf` + `cn_pdf_url`（需你本地或合规托管 PDF 后配置）。

## 课程顺序里尚未入库（缺合格全文）

| 顺序 | 论文 | 现状 |
|------|------|------|
| ml-002 | Freund & Schapire, AdaBoost (JCSS 1997) | **未找到** Tier 1/2 论文级中文全文 → 不建 Item |
| ml-005 | Friedman, GBM (Ann. Statist. 2001) | 仅有节选/博客，**无全文** → 不建 Item |

检索记录见 [ml-paper-curriculum.yaml](./ml-paper-curriculum.yaml)。

## 怎么继续「找译文」

1. **Tier 1**：CCF 通讯、译者主页、期刊授权中文 PDF → 升级 `translation_tier: 1`。
2. **Tier 2**：CSDN / 经管之家等，译者可溯、结构像论文（非纯科普）→ 写入 `cn.md` 并链出。
3. **站内直读**：拿到稳定 **中文 PDF** 后，在 `tracks.yaml` 增加（与英文 PDF 对称，API 待扩展）：
   ```yaml
   reading:
     cn: library/ml/.../cn.md   # 仍放摘要与出处
     cn_display: pdf
     cn_pdf_url: https://...    # 你可托管的 PDF 地址
   ```

## 与英文的关系

`source_url`（DOI）仅作**出处索引**，产品界面不展示英文正文。舟师讨论以用户正在读的中文材料 + `item_id` 为准。
