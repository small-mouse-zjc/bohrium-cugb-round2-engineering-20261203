---
name: 09-template-adaptation
description: Adapt a source-grounded academic deck to the actual master, layouts and editable placeholders of a new PPTX template.
---

# 学术 PPT 模板适配


## Native presentation workflow

1. Run `python scripts/materials.py --input /input --out /app/work/inspection`. Extract the real paper, tables, figures and template. Read the organizer's exact audience, duration, count, edit scope and result schema. PDF extraction is only a discovery aid: inspect page images before citing quantitative/chart claims.
2. Run `python scripts/slides.py inspect --input ACTUAL_TEMPLATE.pptx --out /app/work/template.json`. Inspect every slide master/layout, placeholder, slide size, source slide and relevant style. Build a page-level evidence table: slide role, one sourced claim, proof locator, visual, speaker notes and seconds. Keep the scientific narrative from question to method to measured result to limits, adapted to the actual audience and count. Do not invent missing figures; label missing evidence.
3. Build `/app/work/plan.json` using the actual template path and its layout indexes or existing prototype slide numbers. Each page chooses an appropriate layout, fills native placeholder IDs or source shape IDs with succinct source-checked content, and includes `sources`, `notes`, `role`, `claim`, `duration_seconds`. The sample JSON below demonstrates shape only; all contents and layout indices must come from this case:

```json
{"template":"/input/template.pptx","slide_count":1,"total_seconds":60,"slides":[{"layout_index":1,"role":"result","claim":"Source-checked result","duration_seconds":60,"sources":[{"file":"paper.pdf","locator":"page 4, Table 1"}],"slots":[{"placeholder":0,"text":"Source-checked title"},{"placeholder":1,"text":["A concise, sourced finding"]}],"notes":"Explain the condition and limits."}]}
```

4. Run `python scripts/slides.py build --input /app/work/plan.json --out /app/output/presentation.pptx`. The helper preserves source master/layout/theme parts and maps text into native editable shapes. For a local edit, run its `edit` command with a source deck, explicit `slide` and `shape_id` or `shape_name`, `expect` original text, and replacement `text`; inspect the diff record for unintended changes. A second template requires a new plan based on its real layout inventory; switching only backgrounds is invalid.
5. Run `python scripts/render_slides.py --pptx /app/output/presentation.pptx --out /app/output/rendered`. It uses actual Microsoft PowerPoint on Windows or LibreOffice where available; if neither exists, report a partial deliverable instead of producing an unrelated PDF. Open every rendered slide image, check for overlaps, clipped text, legibility, aspect ratios, missing citations and template footer/logo continuity. Reflow the page or choose another actual layout when a slot overflows. Confirm final PDF text and slide count. Retain template hash, slide map, source map, scoped diff and rendered previews.

### Template replacement test
Inventory both original and destination template. Reassign each content role to destination layouts/slots based on fit and semantics. Preserve destination dimensions, theme, fonts, colors, background, logo and footer; do not merely replace a background. Verify source theme/layout parts remain in the final PPTX and compare geometric positions across template variants. Render and inspect all slides, especially if destination aspect ratio changes.


## Runtime and truth boundary

Read `/input/task.md`, `/input/case.json`, its actual `output_contract`, and `/input/environment/resources.yaml` when present. Enumerate the supplied material paths from the input and open every relevant source; a filename or case label is not evidence. Use `/app/work` for inspection and intermediate specs. Save useful partial artifacts early in `/app/output`. Never add a predetermined answer or an organizer case to this Skill.

Keep separate records for (a) exact source observations with file hash and page/row/figure/paragraph locator, (b) interpretation, (c) unresolved ambiguity, and (d) manual changes. A source claim is accepted only after checking it against the actual PDF/table/document. If source pages are scans, visually inspect their rendered page or run OCR and check the relevant lines. If two sources conflict, preserve both with locators and flag the conflict. Do not invent numeric values, entities, relationships, figures, panel labels, citations, template state or benchmark results.

The helper scripts live beside this file in `scripts/`. Use Python 3.10+; drawing uses NetworkX, matplotlib, NumPy, Pillow and PyMuPDF; slides use python-pptx and an actual Office/LibreOffice renderer. Inspect `environment/resources.yaml` for preinstalled versions and install an absent package in the runtime if allowed. The scripts do not replace scientific interpretation. Generate a case-specific specification from the source ledger, then run the relevant helper. Syntax and geometry checks are necessary but do not certify scientific correctness.

## Output and checks

Put `result.json` and final editable artifacts under `/app/output`; retain the input `case_id` and **every field in the actual** `output_contract`. Include `status`, `sources`, `uncertainty`, `change_history`, artifacts with hashes, and checks. Use `python scripts/finalize.py --case /input/case.json --result /app/output/result.json` as one validation step; repair every reported missing field. If a required field cannot be satisfied, record its actual value as null/empty only if the contract allows it, mark `partial`, and explain the reason. Do not call a failed export complete.

Run a manual visual and content review on each PDF/PNG against the editable source. For Office results open or render the actual final PPTX, examine every affected slide, retain the PDF/PNG preview and source version/hash. For SVG, confirm XML editability, text legibility, connectors, labels and source mapping. The final artifact list must point to files that exist in `/app/output`.

## Minimal interface demonstration (synthetic, not an organizer case)

An author-provided CSV `group,value,error` with rows `A,12,1` and `B,18,2`, a spec selecting `group` as x, `value` as y, `error` as supplied uncertainty and `mA` as unit, can be passed to `python scripts/charts.py --spec /app/work/chart.json --data /app/work/example.csv --out /app/output/chart`. The helper writes editable SVG, PDF, PNG and a row-to-glyph ledger. The values in this paragraph illustrate the interface only. Use the real case material for every actual answer.
