---
name: 03-biological-mechanism
description: Build editable biological mechanisms from original evidence, distinguishing regulation, binding, transport, modification, compartments and feedback.
---

# 生物机制图与通路图


## Build a scientific figure

Start with a semantic representation, not coordinates: exact scientific entities, type/location, directed relations, evidence strength, data encodings, grouping and requested edits. Decide the figure grammar from actual input: containment is a boundary, association is a link, flow is directional, inhibition is a bar, uncertainty is explicit. Use `diagram.py` for evidence graphs and reusable equipment components, `charts.py` for actual source tables, or a case-specific SVG implementation when spatial anatomy/structure cannot be represented faithfully as boxes. No decorative approximation should replace required scientific structure.

Create a case-specific graph/spec in `/app/work`. Explore candidate geometry only after its semantics are checked. `diagram.py` measures actual label glyphs and explores 24 seeded layouts with obstacle-aware routing. Compare the top candidate's actual render; adjust source-faithful abbreviations, compartment order or canvas shape when necessary. Preserve semantic IDs and the selected candidate/seed. An input change must regenerate nodes, routes, labels and legend from the changed spec. Reusable symbol primitives describe components, never a whole prewritten experiment.

For an edit workorder, inspect the real original SVG/source and stable object IDs first. Apply only requested changes and record expected original values. Preserve untouched XML/geometry and compare before/after. If topology must change, rebuild the affected graph while retaining unchanged semantic objects; disclose structural differences. Do not submit only a full redraw when a local edit was requested.

Deliver named editable SVG groups and selectable text, the real PDF/PNG exports at requested size/DPI, source map, graph/spec or plotting script, checks and change records. A source image may be evidence or a permitted visual crop, but is not a fully editable newly built mechanism. Verify units, legend meaning and source-to-glyph mapping at final physical size. If CMYK/EPS/font embedding is requested, perform and inspect an actual conversion, never change a filename extension.

### Biological mechanism priorities
Resolve actual organism, gene versus protein, isoform, complex membership and synonym identity from supplied evidence. A label match alone cannot establish equivalence. Preserve modification state and perturbation conditions. Draw binding/association without implying activation; phosphorylation/ubiquitination require their actual target and outcome. Transport must identify cargo and actual source/destination compartments. A complex, reaction or enzyme-mediated conversion may require an explicit process node with multiple participants. Negative findings, indirect evidence and proposed mechanisms stay visibly distinct. Order extracellular, membrane, cytosol and nuclear regions only when the actual experiment contains them. Feedback remains a feedback edge, not reversed to make a DAG. Add a compact actual relation legend and audit every arrow against the original source, including control experiments and limitations.


## Execute the actual case

Resolve this Skill directory from the loaded `SKILL.md` (normally `/skills/weekly-skill`); helper paths are relative to it, not to your working directory. Read `/input/task.md`, `/input/case.json` including **the complete original output_contract**, and `environment/resources.yaml`. The actual input may be a different scientific domain than a short case label suggests. Enumerate and open the actual materials; preserve the case ID and every required result field. Write final artifacts and `result.json` to `/app/output`.

Use [the executable interface](references/interface.md) for the helper relevant to the workorder. Source discovery, diagram/chart execution, native PPTX construction, scoped edits, actual rendering and result auditing are supplied. Dependencies are Python 3.10+, Pillow/PyMuPDF and, by mode, networkx, numpy/matplotlib, python-pptx/openpyxl. Inspect the organizer's resources before installing missing packages. Prefer an already-working host tool over spending the run rebuilding an environment. If a helper does not support a real case feature, adapt its readable source or use a better available tool, retaining the source/output contracts.

### Spend the run on the deliverable

Within the actual budget (normally 900 seconds / 64 requests), use the first ~15% to inspect source and constraints, the next ~45% to build a complete editable first version, ~25% to render and fix substantive scientific/visual defects, and the rest to validate and deliver. These are planning guidelines, not a reason to stop earlier. Save usable artifacts and an honest partial `result.json` early. Avoid repeatedly inspecting the same files or perfecting a plan while no artifact exists. A small case needs fewer steps. When a tool fails, make one targeted repair then use the available alternative; retain existing good outputs.

### Evidence must drive content

Create `/app/work/evidence.json`: each actual claim/entity/relation/data series has a source file hash plus page, figure, table, section, row or object locator. Record observed facts, interpretations, source conflicts and unresolved questions distinctly. Read the original pages/captions for material scientific assertions; extracted text is a discovery aid, not proof. Copy scientific names, numbers, signs, units, conditions and uncertainty accurately. A measured result, literature claim, schematic inference and hypothetical extension have different evidence strength. Do not invent missing values or causal direction.

### Complete and repair

Render actual final SVG/PPTX to PDF/PNG and open the actual images. Fix incorrect entities, reversed arrows, clipped labels, overwritten template parts, distorted figures, unreadable type and missing units/citations. Perform two conceptually different reviews: source-to-artifact completeness (what important evidence was omitted?) and artifact-to-source validity (what visible content has no source?). Re-render after repairs. Record actual checks, software, versions, source/template hashes, decisions and changes; do not manufacture visual-review success or comparison scores.

Write the original required schema rather than substituting the helper's own report. In `result.json`, preserve `case_id`, primary result, actual artifact paths/hashes, evidence locators, status, sources, uncertainty and change history according to the input contract. Run `tools/evidence.py audit` and any case-specific schema check; fix missing fields without fabricating their values. Report limitations precisely and still deliver every usable editable/export artifact. Final text should identify the real files and what was checked, not merely promise them.
