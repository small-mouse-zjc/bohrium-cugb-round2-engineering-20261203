---
name: 09-real-template-migration
description: Migrate an actual academic deck into a different native template using destination masters, layouts, placeholders, fonts, colors and full-deck fit checks.
---

# 学术 PPT 模板与格式适配


## Deliver a native academic presentation

Read the actual audience, presentation purpose, time, page count, template and edit/adaptation scope before extracting content. Inspect the source paper's decisive figures/tables and relevant captions. Build a page table with role, a defensible assertion title, evidence locator, actual visual, spoken explanation, transition, limitation and seconds. The source paper's logic determines the narrative; its paragraph order is not the slide order.

Render and inspect the real destination template and any starting deck. Use `deck.py inspect` to identify actual masters/layouts, placeholder IDs, geometry, styles and native shapes. Build on that supplied template so master/layout/theme relationships survive. Choose layouts by content role and fit; use a source prototype when the actual template encodes decorative composition. Changing templates requires a new assignment of every slide's content to destination slots, not background substitution. Derive typography, colors and spacing from the actual template; reserve headers, logos and footers.

Use actual source figure crops only after verifying full-page caption context; preserve axes, units, panel labels and attribution. Use native editable text, tables and charts for generated content. Do not replace a whole deck with slide screenshots. `deck.py build` measures text, selects compatible slots, preserves aspect ratios and writes notes/evidence. Dense content needs shorter wording or another real layout; do not hide overflow with tiny type. A complex native object unsupported by the helper needs a scoped custom implementation.

For local edits, start from the actual existing deck. Inventory slide and shape IDs; confirm exact original text. `deck.py edit` modifies targeted OOXML and keeps unrelated ZIP members byte-identical. For nontext edits preserve unchanged objects, media and relationships explicitly. A requested local revision should not silently rebuild the entire presentation or modify its master.

Speaker notes should explain why the evidence supports the claim, clarify conditions/limits, provide transition and anticipate a relevant question; they must not merely repeat visible bullets. Match total time and exact page count. Build all required pages before polishing the cover. Render the actual final PPTX with Office/LibreOffice, open every page PNG and verify final PDF text/count. Repair affected pages and re-render; disclose unavailable rendering as partial. Deliver PPTX, actual PDF/PNG, page-level evidence map, notes/script, source/template hashes, scoped edit/adaptation record and the original-schema result.

### Real template migration priorities
Inspect source and destination independently, including aspect ratio, all layout families, placeholder IDs, theme fonts/colors, prototype compositions, logos/footers and minimum readable type. Build a complete source-object-to-destination-slot map for every page. Reassign each page according to its actual content role and aspect ratios. Preserve semantic content, references and notes; allow reflow and proportional visual placement inside destination regions. If a wide source figure cannot fit a narrow destination column, choose another actual layout or recompose its editable groups without distorting the figure. Verify destination theme/master/layout relationships in the final package and confirm that geometry and typography really changed. Check the whole deck, including middle/final pages; source backgrounds must not survive accidentally as full-slide images. Document every deliberate content compression or structural change.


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
