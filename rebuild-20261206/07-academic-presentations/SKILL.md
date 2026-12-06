---
name: source-native-academic-presentations
description: Generate and revise editable academic PPTX from full supplied research sources, with real template inheritance, faithful figures, slide-level evidence, notes, precise edit scope and rendered quality checks.
---

# Research presentation studio

Read the actual `/input/task.md`, `/input/case.json`, original papers/data/starting deck/target template and `environment/resources.yaml`. Use `/app/work` for analysis and versions; save actual artifacts under `/app/output`. Do not infer a paper's content from its filename, abstract alone, or a wrong domain tag. Read the required `output_contract` before choosing filenames; return its exact fields and case_id in result.json.

## Choose the operation from the user's instruction

- **Create**: read full research sources and build a slide plan, then create native editable slides using the actual template's layouts. See `references/authoring.md`.
- **Edit**: open the actual starting deck. Locate slide IDs and shape IDs before editing. Record a before hash and apply only requested changes. `scripts/deck.py patch` edits a named text node or run-preserving string and retains all other package members. For figure insertion, add the real media and relationship to only the selected slide; use an Office library if needed and verify that serialization did not alter unrelated slides/masters. Never replace the whole deck for a local edit.
- **Adapt**: inspect both source and target, then use the package-preserving `scripts/deck.py adapt` with an explicit slide-to-layout plan. It imports the target master/layout/theme graph and preserves original content relationships, native charts, tables, notes, equations and groups. Read `references/template.md`; inspect every slide afterwards. Do not flatten the deck to screenshots or use a background-only imitation.

## Source-to-slide decisions

1. Extract the complete paper's problem, gap, hypothesis, method, design, key results, limitations and conclusion. Read figure captions, tables, supplementary information when material. Make an evidence ledger: claim ID, exact number/unit/symbol, source file, page/section/figure/table, supported scope, uncertainty. Cross-check repeated numeric values before placing them.
2. Obey fixed audience, duration and exact slide count. Give each page one evidence-supported claim and a narrative role; reserve enough pages for actual results and limitations. Do not force a generic ten-section outline. Save a per-page plan with title, argument, sources, real figure/table, layout, speaker notes and seconds. Ensure total seconds fits the talk. Provide connective explanations, not a succession of disconnected paper extracts.
3. Insert real supplied figures, or crop a real paper page at adequate resolution retaining axes, legend, units and essential caption. Do not invent curves or use empty figure placeholders. Redraw as editable charts only when underlying values are available; retain the data table and exact transformation. Tables and text remain native. Equations keep their original OMML or faithful source representation.
4. Use the template's actual slide layouts and placeholders; fonts/colors/geometry must inherit from its master. Inspect the template before creating content. Keep scientific category colors when necessary and record departures. Notes explain the reasoning, transitions, limits and source locators; visible citations remain readable.
5. Save a complete draft early. Reopen the PPTX, validate slide count/order and read every page's native text. Export real PDF plus all-page PNGs using installed PowerPoint/LibreOffice. Inspect all pages: wrapping, clipping, contrast, font fallback, citations, figure readability, image proportions, stale template text and sequence. Fix problems in the PPTX and re-export. Never label an unrendered preview as verified.

## Delivery and honest recovery

Deliver the editable PPTX, actual PDF/PNGs, slide evidence map, speaker notes, before/after version and package diff for edits, template/layout map, rendering report, uncertainties and result.json with all requested fields. Record what the tools actually checked, not invented scores or comparisons. When a required source, template or exporter is missing, preserve the usable draft and identify the exact limitation; do not fabricate the absent material. Leave time for rendering (900 s/64 requests overall), rather than spending the budget solely on planning.

Python 3.10+ and lxml for namespace-preserving package edits; python-pptx and Pillow for `scripts/author.py`; PyMuPDF for `scripts/export.py`. Install only absent dependencies when permitted. `author.py TEMPLATE PLAN OUTPUT --report REPORT` creates native pages from a source-verified plan. `export.py SOURCE --out DIRECTORY` performs actual conversion and all-page PNGs, recording failures. PDF reading uses actual pdftotext/PyMuPDF; PPTX rendering requires actual LibreOffice/PowerPoint. Commands and a synthetic interface example are in the references. Helpers do not make scientific judgments or guarantee visual quality.
