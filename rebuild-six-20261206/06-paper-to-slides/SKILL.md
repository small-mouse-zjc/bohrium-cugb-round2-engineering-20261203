---
name: paper-evidence-to-slides
description: Convert actual papers or research materials into a template-based editable academic presentation with a claim-level evidence map, separate speaker notes, and real Office-rendered previews. Use for paper-to-PPT research talks with source fidelity, time or slide-count constraints.
---

# Paper evidence to an editable talk

Work from the actual source and actual template, using the case's language, audience, duration, slide count and output contract. This is a paper-to-talk transformation: identify the paper's contribution and its supporting evidence, then decide what each slide must establish. Never turn an abstract into a sequence of text-heavy pages.

## Run in the provided environment

Read `/input/case.json`, its `task.md`, all material paths, and `environment/resources.yaml`. Locate this Skill's own directory (normally `/skills/weekly-skill`); set `SKILL` to that directory. Work in `/app/work`; write actual case results in `/app/output`. Use the installed Python, PDF/OCR tools and Office renderer listed by the environment. Scripts need Python 3.10+, `python-pptx` (tested 1.0.2), `lxml`, `Pillow`, and PyMuPDF (tested 1.26.7). Check imports first; use the environment-provided equivalent when installation is unavailable. Never make a missing helper a reason to abandon the actual task; preserve the same evidence and rendering invariants with available tools.

Save a truthful partial `/app/output/result.json` early with the original `case_id`, original required output fields, inputs, sources, uncertainty, and current status. Keep useful artifacts even if a later renderer or model request fails. The scripts are focused helpers; the Agent must read the paper, author the narrative, verify science and inspect outputs.

## 1. Build a paper map before a slide plan

For each actual PDF:

```sh
python "$SKILL/scripts/paper.py" extract --pdf /input/actual-paper.pdf --out /app/work/paper
```

Read `paper-text.md` in full, inspect page previews, and verify column reading order. Review methods, results, discussion and limitations as well as the abstract. The index includes page-addressable text blocks, figure/table caption candidates and embedded assets; candidates are not verified figure identities. Inspect vector figures in rendered pages too. If multiple sources exist, distinguish the main paper's results from background work and supplementary evidence; repeat extraction and retain all source hashes. For non-PDF materials, create equivalent source records with real section, table and row locators rather than inventing PDF pages.

Create a compact contribution ledger: research question; prior limitation; actual method; experimental conditions; strongest result; support; limitations. Record exact numbers, units, comparator, sample size, uncertainty and conditions together. Separate observed results, author interpretation and your own explanation. Do not invent absent effect sizes, significance, author metadata or mechanisms. OCR scanned pages with installed tools, inspect the image against OCR, and keep the verified transcript. Stop source-dependent claims for encrypted/unreadable pages while retaining a partial result.

Create evidence IDs tied to a source hash, PDF page, explicit figure/table/section and a short verbatim quote. For each visual establish whether it is experimental data, a conceptual diagram, a table or an equation. Preserve axes, legends, panel letters and caveats. Crop actual figures when exact numerical data are unavailable; do not digitize guessed values into a native chart.

```sh
python "$SKILL/scripts/paper.py" crop --pdf /input/actual-paper.pdf --page 4 --bbox 45 120 555 420 --label 'Figure 2a' --kind data_figure --out /app/work/figure2a.png
```

These coordinates are an **interface example**, never a default crop. Determine the actual bounding box from the actual page. The helper preserves crop provenance; inspect that labels and units remain legible.

For a complete minimal invocation on explicitly generated synthetic input, run `python "$SKILL/examples/demo.py" --out /app/work/synthetic-demo`. It creates a tiny source PDF, a real PPTX template and a source-linked plan, then writes `output/presentation.pptx`, `page-evidence.json`, `speaker-notes.md`, `template-map.json` and `result.json`. The result deliberately remains partial until the actual Office render command below is run and reviewed. This example is separate from official cases and never supplies an answer to them.

## 2. Design the talk under the case constraints

Choose the page count and time budget from the case. A useful argument proceeds from question/gap to mechanism or method, experiment design, evidence, interpretation and limits; use only the sections needed for this paper and audience. Do not impose a fixed ten-slide sequence. Each scientific slide has a single defensible claim, evidence that supports it, and a role in the argument. Read titles in isolation to check that the contribution follows logically. Keep caveats on the relevant result, not hidden in a final disclaimer.

For each page specify: role, title, claim, evidence IDs, content blocks, exact figure/panel identity, speaking time and distinct notes. Notes explain how to read the evidence, relevant conditions and limitations, a likely question and the transition; they should not simply repeat visible text. Reconcile all per-slide times with the requested total. Cover, references and Q&A consume pages if the case's limit counts them. If exact page count is required, redistribute content rather than silently add pages. Put optional technical detail in notes when allowed.

See [the plan interface](references/plan.md) for the JSON accepted by the native PPTX helper. Scientific interpretation remains the Agent's responsibility; substring matching is only a source-location check.

## 3. Inspect and reuse the actual template

```sh
python "$SKILL/scripts/deck.py" inspect --template /input/actual-template.pptx --out /app/work/template-map.json
```

Render and inspect supplied sample slides. Identify dimensions, master/layout names, placeholder positions/types, explicit and theme fonts, colors, logos, page numbers, citation/footer rules and decorative regions. Select actual layout indexes per slide. If branding lives on sample slides rather than masters, use `template_slide` to clone the real slide and specify precisely which content shapes to replace; preserve logos and static elements. Do not treat changing background as template adaptation. Do not force a standard 16:9 canvas or constant typography onto a supplied template.

Use existing placeholders where possible. The helper derives safe body regions from the chosen layout and preserves master/layout/theme relationships. For a nonstandard template specify inspected `title_box_emu` and `content_boxes_emu`; use regions determined from that template, not generic constants. Multiple large visuals often need a multi-content layout. Long titles should be rewritten without losing scientific qualifiers; reduce information or change an allowed layout before shrinking below the readable minimum. Inspect table cells, notes, legends, footers and multi-panel labels too. If continuing a real starting deck, preserve existing slides/objects and use native editing with the same evidence map rather than invoke a new-deck build that discards them.

```sh
python "$SKILL/scripts/deck.py" build --plan /app/work/plan.json --paper-index /app/work/paper/paper-index.json --template /input/actual-template.pptx --case /input/case.json --out /app/output
```

Native text, editable tables/charts, original figure images and speaker notes are written to `presentation.pptx`; images of source figures remain original images, not falsely described as editable data. The source hashes, page evidence, template mapping and notes are saved separately. For multiple-paper/non-PDF cases extend the helper's index or use native creation with the same verified source records; never misattribute supplementary results to a different source. A helper rejecting crowded content is a signal to revise the plan or layout, not to bypass source validation.

## 4. Export, inspect, repair, deliver

```sh
python "$SKILL/scripts/render.py" --pptx /app/output/presentation.pptx --out /app/output --result /app/output/result.json
```

Use `--soffice` only when the environment gives a nonstandard renderer path. This invokes actual LibreOffice and reopens the resulting PDF; it never makes a PDF imitation of a PPTX. Use the actual required application/version if specified. Inspect every PNG and compare to template pages. Check title wrap, label/font substitution (especially Chinese/Greek/math), missing markers, overflowing tables, stretched images, hidden template text, unintended overlap, and evidence readability. The geometry report helps find off-page text but does not certify the whole layout. Reopen PPTX to verify slide count and native chart/table/text/note editability; verify exact numeric values/units against source, figure/panel references, claim strength and notes. Repair and re-export affected pages.

Finalize `/app/output/result.json` using **all the original output_contract fields and original case_id**. Read field definitions instead of guessing their names or meanings. `contract_result` in the plan can carry case-specific outputs; merge those fields with actual artifact paths. The helper reports missing required keys and keeps status partial until reviewed. Write a page-level evidence table (claim, evidence, source locator, condition/caveat, artifact), editable PPTX, real PDF/PNG, notes, template/font/software versions and change history. Record actual elapsed time when relevant. Mark complete only after science, template and visual checks pass. Report missing inputs, unsupported source content, rendering failures and uncertainty specifically. Do not invent benchmark comparisons; the platform runs its own base/Skill comparison.

## Failure recovery

- Unextractable visual: retain an inspected source crop with provenance and state the limitation.
- Missing exact data: preserve the source figure, its axes/units and caveats; never populate a chart with guessed values.
- Missing font: use a disclosed available substitute only if the case allows it, rerender and inspect; otherwise report partial compliance.
- Inadequate placeholders: choose another actual layout or measured safe regions without covering logos/footer.
- Renderer absent/fails: retain native PPTX and evidence/notes, record `render_unavailable`; never claim render success.
- Page/time conflict: compress or regroup claims and notes while preserving required evidence; explicitly state irreconcilable constraints.
- Platform `JudgeUnavailable`: evaluation service failure is not evidence of a scientific error or a zero score; preserve artifacts and report the real state.

All paths above illustrate the interface. Discover actual filenames and contracts at execution; no formal case answers are bundled.
