# Round 2 scientific skills, rebuilt from source

This directory contains nine independent, source-driven Skills for the organizer's scientific drawing and academic presentation workorders, plus one literature-reading technical share. Each `skills/<number>-.../` is a standalone submission root with `SKILL.md`, the scripts needed at runtime, and `GITHUB_URL.txt`. No formal case answer is stored here; the evaluator provides the actual `/input/case.json`, source materials and PPTX template at execution time.

The helpers inspect real PDF pages, tables and templates before constructing source-linked figures or native editable slides. Drawing topology and labels come from a case-specific graph, not fixed example data. Presentation planning uses actual master layouts and placeholders; switching templates requires a new layout assignment. For local edits, scope checks compare the source and output. Final SVG/PPTX files must be rendered and visually reviewed before an agent marks a case complete.

`reading-share/` is the tenth entry: a real, single-paper reading practice on Table 1 and Section 4 of *Attention Is All You Need* (arXiv:1706.03762v7). It preserves the question, this run's AI answer, original page evidence, and claim-by-claim verification. It does not claim that the Bohrium literature-reading product was used.

## Reproduce local checks

Python 3.10+ packages: `networkx`, `numpy`, `matplotlib`, `Pillow`, `PyMuPDF`, `python-pptx`, `PyYAML`. Microsoft PowerPoint COM on Windows or LibreOffice on Linux is needed for authentic slide rendering. Exact local versions may differ; scripts inspect available runtime resources during evaluator execution.

```text
python build_skills.py
python tests/test_drawing.py <temporary-output-dir>
python tests/test_end_to_end.py <temporary-output-dir>
```

The tests use synthetic input and are not organizer cases or score estimates. They check dynamic graph changes, chart source updates, five chart types, invalid input rejection, native template switching, slide notes, edit scope and result contract validation. `prepare_submission.py` creates local output folders and a ledger; it never sends a contest submission.
