# 第六题：论文转学术 PPT 独立修订

本目录独立实现论文到学术汇报的证据链、实际模板映射、可编辑 PPTX 和真实 Office 导出；不导入旧项目实现。提交入口在 [06-paper-to-slides/SKILL.md](06-paper-to-slides/SKILL.md)。

主要资源：逐页 PDF 索引/原图裁切及来源记录；经过原文定位验证的页级计划；实际母版/版式/占位符驱动的原生 PPTX；图表、表格、讲稿与页级证据映射；实际 LibreOffice PDF/PNG 导出。

技术自测见 `tests/verify_six.py` 和 `tests/render_review.py`，使用全新合成论文和两种实际 PPTX 模板。它们验证可复用接口和可检查产物，不代表平台隐藏案例成绩。测试二进制输入、渲染和结果不放入参赛 Skill。

原提交由平台返回 `JudgeUnavailable`，属于评测服务未完成评分；该错误本身不证明原作品代码运行失败。此版本提供独立可运行改进并重新提交，正式分数以平台后续返回为准。
