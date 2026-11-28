# 导读：Bagging Predictors (1996)

## 技术点

**Bootstrap aggregating**：从同一训练集 \( \mathcal{L} \) 有放回抽样 \(B\) 次，得到 \( \mathcal{L}^{(b)} \)，训练 \( \phi(x,\mathcal{L}^{(b)}) \)，再对预测 **平均**（回归）或 **投票**（分类）。

## 为什么有效

- 关键在 **不稳定** 基学习器：\( \mathcal{L} \) 微小扰动 → \( \phi \) 大变 → 聚合降方差。
- 稳定方法（如 k-NN）bagging 收益小，甚至可能略差。

## 论文结构

1. 引言 — 从多学习集理想聚合到 bootstrap 模仿
2. §2 — 分类树 bagging 实验
3. §3 — 回归树
4. §4 — 理论何时有效/无效
5. §5 — 线性回归子集选择模拟
6. §6 — 结论与附录数据集说明

## 与后文

- **随机森林（ml-004）**：bagging + 节点随机特征。
- **AdaBoost（顺序上篇）**：串行 reweight，与 bagging 的 **并行 bootstrap** 对比读。
