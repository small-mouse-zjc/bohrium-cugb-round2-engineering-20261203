# Official scope checked on 2026-12-03

The current CUGB second-round configuration on `https://play.bohrium.com` lists these nine topics. The earlier first-round count of ten was not reused. Statements were downloaded fresh from the public challenge endpoints; no prior local solutions or completion records were consulted.

| Challenge | Topic |
|---|---|
| challenge-98e5a474 | 科研示意图生成与编辑 |
| challenge-1bd90d8a | 科研数据图表生成与编辑 |
| challenge-83d4f050 | 生物机制图与通路图 |
| challenge-9034312d | 实验装置与技术路线图 |
| graphical-abstract-7030fff2 | Graphical Abstract（图形摘要） |
| ppt-c7b80f0d | 论文转学术 PPT |
| ppt-6ad93034 | 学术 PPT 生成与编辑 |
| challenge-20870c35 | 学术汇报内容组织 |
| ppt-710fbc72 | 学术 PPT 模板与格式适配 |

Each statement requests a reusable Skill, not prewritten answers to the three original cases. Runtime facts come from `/input/case.json`, the actual task and source materials. The evaluator installs the submitted skill at `/skills/weekly-skill`. Final runtime artifacts belong to `/app/output` and must include the actual case identity, original output contract fields, evidence, uncertainty and editable sources with real previews.

The statement limits each skill to 50 UTF-8 text files, 500 KB per file and 2 MB total. Runtime binaries are separate. All packages are substantially below these limits. GitHub links point directly to each topic directory. Submission status and any eventual score are supplied by the platform; local synthetic tests make no claim about hidden-case results.
