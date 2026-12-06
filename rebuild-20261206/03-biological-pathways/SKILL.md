---
name: evidence-bound-biological-pathways
description: Build or edit biological mechanism and pathway figures from supplied research sources with traceable entities, interactions, compartments, legends, editable SVG and verified exports.
---

# Biological pathway workbench

Use this skill for the supplied biological mechanism/pathway case. Read `/input/task.md`, `/input/case.json`, every relevant original file, and `/input/environment/resources.yaml` if present. Names or domain tags in metadata are not evidence. The primary paper, figure, table and actual data are authoritative. Work in `/app/work`; deliver in `/app/output`.

## First pass: evidence before drawing

1. Inspect the complete task and list the required outputs and every field in `output_contract`. Preserve the exact `case_id` and all contract fields in `/app/output/result.json`. Add sources, uncertainties and changes; do not substitute a simplified schema for the required one.
2. Read original PDFs directly (for example `pdftotext -layout` plus page images for figures) and inspect supplied data files with an appropriate parser. For every visual claim, write an evidence ledger with file, page/section/figure/row, quoted observation, interpretation, and certainty. Do not promote a proposed mechanism into an observed fact.
3. Inventory entities with stable IDs, exact display name, type (gene, protein, complex, cell, compartment, etc.), species, aliases, state and location. Separate gene from protein and modification state; distinguish a family from a named member. Confirm ambiguous identity from the source or flag it.
4. Inventory directed interactions individually: source, target, type, sign, condition, state before/after, evidence locator and confidence. Distinguish activation, inhibition, binding, recruitment, modification, transport and expression. A dashed edge indicates uncertain or inferred evidence only when the legend says so. Do not invent direction where the source leaves it open.
5. Record every quantitative encoding with source value, unit, transformation, domain and legend ticks. If actual numeric data are unavailable, use qualitative labels without a numeric color scale. Check that all figure labels and legend values agree with the material.

Use `scripts/pathway.py` as a deterministic geometry and validation helper after the scientific graph is resolved. Its JSON interface is documented in `references/schema.md`. The JSON graph is the canonical editable source; the SVG retains named `node-*`, `edge-*`, `lane-*` and `legend-*` layers. The renderer places nodes by topology within biologically ordered compartments and creates explicit semantic endpoints. It does not infer biology from text. For an existing editable source, inspect and revise its data/geometry, preserve unaffected groups, and document changes; do not recreate a visually similar but scientifically different figure.

For a local label correction on a supplied SVG, `python scripts/edit_svg.py SOURCE.svg edits.json revised.svg --report changes.json` targets one named layer and retains the original structure. Its JSON interface is in `--help`; it requires lxml. Verify the new text fits, adjust only the affected geometry if necessary, and re-export. Preserve the original for comparison. For source figures with complex geometry, prefer this source-preserving route over regenerating a generic graph. The graph helper uses only the Python standard library; it is a starting geometry engine, not a restriction on custom scientific illustrations.

## Completion gate

- Compare the node and edge checklist against the rendered SVG, including branches, convergence, loops, receptor/membrane and nuclear placement. Inspect label overlap and line crossings at final size. A failed scientific check requires correcting the graph, not merely moving shapes.
- Open the actual SVG. Export a real PDF and PNG using available converters (`cairosvg`, Inkscape, `rsvg-convert`, or LibreOffice) and inspect both. Do not claim an export succeeded based on file extension alone. Record tool, dimensions, fonts and conversion warnings. If no converter exists, deliver the honest editable SVG and state the missing export.
- `python /skills/weekly-skill/scripts/export.py figure.svg --out /app/output/previews` uses actual PyMuPDF conversion and creates a PDF and all-page PNGs with a report. Explicit arrow geometry in the helper survives converters with incomplete SVG marker support. Inspect actual endpoints and fonts; successful conversion alone is insufficient.
- Deliver graph JSON, layered SVG, required PDF/PNG, element-to-source ledger, legend and encoding manifest, export report, and the exact requested `result.json`. Save a partial result early if time is tight, then improve it. Mark unsupported statements and failed exports explicitly.

Example only: `python /skills/weekly-skill/scripts/pathway.py --input /app/work/graph.json --output /app/output/figure.svg --manifest /app/output/figure-manifest.json`. The example graph structure in `references/schema.md` is synthetic and is not a formal case answer.
