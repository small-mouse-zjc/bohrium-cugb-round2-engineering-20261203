# From full research to editable pages

Read the complete actual sources, including methods, results, limitations and figures. A concise presentation still needs a complete reasoning chain: why this problem, what was changed or tested, what evidence supports it, and where the claim stops. Preserve exact qualifiers: correlation is not causation, an ablation is not a clinical outcome, and a schematic does not establish quantitative performance.

Prepare a slide ledger with slide number, narrative role, claim, evidence locator, exact quantities, figure/crop/data reference, uncertainty, notes, duration, chosen actual layout, native elements and inspection status. Do not call this an official gold answer. It is an auditable production plan. Count pages and seconds before writing slides. Notes should explain methods, evidence and transitions rather than repeat bullet text.

## Native creation with an actual template

The ready helper takes a source-verified semantic plan:

```sh
python /skills/weekly-skill/scripts/author.py /input/template.pptx /app/work/slide-plan.json /app/output/talk.pptx --report /app/output/authoring.json
```

Plan fields: optional `slide_count`; `slides` array with actual `layout` part, `title`, `sources` locators, substantive `notes`, `seconds`, and `blocks`. Each block needs `kind`, scientific `source`, and either a real `placeholder` index or `bounds` measured in EMU. Text blocks accept `paragraphs` (strings or objects with text/level/runs); runs preserve bold/italic/baseline. Image blocks use actual `path` and are fitted without distortion. Table blocks use a rectangular `values` array. Chart blocks require actual `categories`, `series` of names/values, `chart_type` (column/bar/line) and optional `value_axis_title`; never reconstruct measurements from a screenshot. Explicit font sizes use points and are optional, so template hierarchy can inherit. Visible `citation` needs measured `citation_bounds`, optional `citation_size`. Preserve the exact original output contract separately in result.json.

The helper removes confirmed template sample slides from an output copy, retains actual masters/layouts, adds native text/tables/charts/images and notes. It is intended for creation; use `deck.py patch` for local edits and `deck.py adapt` for preservation of an existing rich deck. Complex equations or unsupported chart types require the appropriate native API rather than a misleading substitution.

`python-pptx` can load the supplied template and add slides from its genuine layouts. Inspect all masters and layouts rather than assuming the default 11-layout theme. Remove only confirmed sample slides from the output copy; keep their master/layout parts. Match title/body/figure roles by placeholder type and measured geometry. Filling `.text` may reset character styles; prefer modifying the placeholder paragraphs/runs and inherited defaults. Keep native text, editable tables and charts. Use a real figure/image when exact chart data are unavailable. A chart screenshot remains an image, not an editable chart; report that limitation accurately.

Synthetic API illustration (not a case answer):

```python
from pptx import Presentation
from pptx.util import Inches
prs = Presentation(actual_template_path)
# Choose these based on the actual inventory and visual inspection.
layout = prs.slide_masters[chosen_master].slide_layouts[chosen_layout]
slide = prs.slides.add_slide(layout)
slide.shapes.title.text = verified_claim_title
for ph in slide.placeholders:
    print(ph.placeholder_format.idx, ph.placeholder_format.type, ph.left, ph.top, ph.width, ph.height)
# Fill the actual content placeholders; do not hardcode idx=1 for every template.
prs.save(actual_output_path)
```

For image placement, measure the real container and fit proportionally: `scale=min(box_width/image_width, box_height/image_height)`; center within the box. Cropping is permitted only when it preserves all relevant axes/legends/units and is explicitly recorded. Use source page rendering at sufficient resolution when extracting vector images is unreliable. Retain the original caption and source locator in visible citation/notes. No generated pseudo-data or empty placeholders.

Preserve units, uncertainty intervals, signs, decimal precision, conditions and sample sizes. If converting units or rounding is requested, record the transformation and retain original values in evidence. For a visual relationship diagram, use actual source relationships and distinct interaction semantics.

## Verification

- Reopen with an independent reader. Count pages and inspect all native text, tables, chart workbook links, image references and notes. Check references agree with exact slide content.
- Export with actual Office/LibreOffice and inspect all pages at presentation size. Pay special attention to dense tables, multi-panel figures, Chinese/Greek text, superscripts/subscripts and long equations.
- Compare slide text/data against the ledger, confirm audience/time/count, and keep the output, sources, layout map and real checks. Do not assert scientific correctness solely from successful file creation.

`python scripts/export.py /app/output/talk.pptx --out /app/output/previews` invokes actual LibreOffice and renders every PDF page with PyMuPDF. `--office` can specify a discovered executable. It deletes only its own stale target PDF before conversion and records actual tool output. Review the produced PNGs and correct the PPTX. A render report remains `rendered_needs_visual_review` until the agent actually inspects them.
