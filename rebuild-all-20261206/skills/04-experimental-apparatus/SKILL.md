---
name: 04-experimental-apparatus
description: Rebuild experimental apparatus and routes from actual components, ports, material flow and evidence.
---

# 实验装置与技术路线图


## Source-bound drawing workflow

1. Run `python scripts/materials.py --input /input --out /app/work/inspection`; inspect extracted text and previews. Build a claim ledger with exact source locators and file SHA-256. Read the workorder constraints before choosing diagram type.
2. Construct an explicit JSON graph in `/app/work/graph.json`: each node has a stable `id`, literal source-checked `label`, `kind`, and nonempty `sources`; each edge has `from`, `to`, semantic `type` and `sources`. Optional `rank` encodes proven order and `compartment` encodes proven location. Do not infer missing connections to make a prettier graph. If the source has values, preserve units and data-table row mapping; chart values must come from the supplied data.
3. Run `python scripts/diagram.py build --spec /app/work/graph.json --out /app/output/figure.svg`, then `python scripts/export_svg.py --svg /app/output/figure.svg --out /app/output/rendered`. Use `scripts/charts.py` for true source-value plots where numeric evidence is provided. The layout is recalculated from graph topology, labels and source-dependent group size. Keep the JSON spec and source ledger beside the SVG for reuse.
4. If editing an existing source, identify stable object IDs, record the original hash, patch only named elements with `python scripts/edit_svg.py --source INPUT.svg --patch /app/work/patch.json --out /app/output/edited.svg`. If a label grows past its box or a component/edge changes, rebuild the entire graph spec and inspect it; local text replacement alone cannot fix topology. Compare unaffected XML subtrees and re-export.
5. Verify every visible entity and arrow against the source ledger. Inspect final PNG for overlap and legibility; confirm SVG text remains editable and PDF has a real rendered preview. Declare any unresolved source ambiguity.

### Apparatus and route semantics
Before drawing, decompose source material into reusable physical components (source/pump, valve, vessel/reactor, detector and specific equipment), ports, connections, materials, measurement direction, controls and chronological steps. A component icon is only a glyph; topology, labels and units come from the case. Use typed material, signal, data and control edges, with a source locator for each. Ensure physical and information flows are not confused. If input components or relations change, regenerate the entire layout and compare the change ledger. Inspect long labels and connectors so no stage obscures another.


## Runtime and truth boundary

Read `/input/task.md`, `/input/case.json`, its actual `output_contract`, and `/input/environment/resources.yaml` when present. Enumerate the supplied material paths from the input and open every relevant source; a filename or case label is not evidence. Use `/app/work` for inspection and intermediate specs. Save useful partial artifacts early in `/app/output`. Never add a predetermined answer or an organizer case to this Skill.

Keep separate records for (a) exact source observations with file hash and page/row/figure/paragraph locator, (b) interpretation, (c) unresolved ambiguity, and (d) manual changes. A source claim is accepted only after checking it against the actual PDF/table/document. If source pages are scans, visually inspect their rendered page or run OCR and check the relevant lines. If two sources conflict, preserve both with locators and flag the conflict. Do not invent numeric values, entities, relationships, figures, panel labels, citations, template state or benchmark results.

The helper scripts live beside this file in `scripts/`. Use Python 3.10+; drawing uses NetworkX, matplotlib, NumPy, Pillow and PyMuPDF; slides use python-pptx and an actual Office/LibreOffice renderer. Inspect `environment/resources.yaml` for preinstalled versions and install an absent package in the runtime if allowed. The scripts do not replace scientific interpretation. Generate a case-specific specification from the source ledger, then run the relevant helper. Syntax and geometry checks are necessary but do not certify scientific correctness.

## Output and checks

Put `result.json` and final editable artifacts under `/app/output`; retain the input `case_id` and **every field in the actual** `output_contract`. Include `status`, `sources`, `uncertainty`, `change_history`, artifacts with hashes, and checks. Use `python scripts/finalize.py --case /input/case.json --result /app/output/result.json` as one validation step; repair every reported missing field. If a required field cannot be satisfied, record its actual value as null/empty only if the contract allows it, mark `partial`, and explain the reason. Do not call a failed export complete.

Run a manual visual and content review on each PDF/PNG against the editable source. For Office results open or render the actual final PPTX, examine every affected slide, retain the PDF/PNG preview and source version/hash. For SVG, confirm XML editability, text legibility, connectors, labels and source mapping. The final artifact list must point to files that exist in `/app/output`.

## Minimal interface demonstration (synthetic, not an organizer case)

An author-provided CSV `group,value,error` with rows `A,12,1` and `B,18,2`, a spec selecting `group` as x, `value` as y, `error` as supplied uncertainty and `mA` as unit, can be passed to `python scripts/charts.py --spec /app/work/chart.json --data /app/work/example.csv --out /app/output/chart`. The helper writes editable SVG, PDF, PNG and a row-to-glyph ledger. The values in this paragraph illustrate the interface only. Use the real case material for every actual answer.
