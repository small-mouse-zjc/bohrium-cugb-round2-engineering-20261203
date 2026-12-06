# 原文逐条核查

原文：Vaswani et al., *Attention Is All You Need*, arXiv:1706.03762v7，2023-08-02 版本，https://arxiv.org/pdf/1706.03762。下载原文并用 PyMuPDF 提取、查看了 PDF 第 6–7 页。`source-excerpt.txt` 保存表 1 与第 4 节的相关原文，另有第 6 页图像方便核查表格排版。完整 PDF 的 SHA-256 见 `source.json`。

| AI 回答中的陈述 | 原文定位与核查 | 判断 |
|---|---|---|
| 表 1：完整自注意力每层 O(n²d)，循环层 O(nd²) | PDF p.6，Table 1；表头 `Complexity per Layer`。 | 一致。复杂度比较须保持同一表格假设。 |
| 最少顺序操作 O(1) 与 O(n) | PDF p.6，Table 1 的 `Sequential Operations` 列。 | 一致。AI 已澄清这并非实际时间。 |
| 最大路径 O(1) 与 O(n) | PDF p.6，Table 1 的 `Maximum Path Length` 列。 | 一致。用于讨论远距离依赖，而非吞吐量。 |
| 自注意力较快的条件是 n<d | PDF p.6–7，Section 4，句子 `self-attention layers are faster than recurrent layers when the sequence length n is smaller than the representation dimensionality d`。 | 一致。原文限定，不能改写为所有序列长度。 |
| 限制邻域 r 的复杂度/路径 | PDF p.6，Table 1；PDF p.7，Section 4 提到 neighborhood of size r。 | 一致。表内为 O(rnd)、O(n/r)。 |
| “硬件与实现仍影响时延” | 这是我的工程判断；论文提及 optimized matrix multiplication 与当时训练硬件，但没有给出所有设备/任务的一般定理。 | 合理边界判断，**不作为论文直接结论**。 |

**发现**：最初问题把表 1 的三个栏目压缩成一个“性能好”的结论，且丢掉 n<d 条件。更可靠的问法先要求逐列释义，再要求找到正文的适用条件。此处只进行了一次真实问答和原文复核，没有测试多个模型、没有测时，也不声称该提示词普遍更优。

**保留的不确定性**：表格讨论的是抽象层级复杂度，实际现代模型常有缓存、稀疏化、不同注意力实现和硬件限制。本文没有用公开片段证明任何现代实现的绝对性能结论。
