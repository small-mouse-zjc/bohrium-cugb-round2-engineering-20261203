# Executable helper interfaces

Tools are relative to this Skill directory, normally `/skills/weekly-skill`. Work files belong in `/app/work`; deliver the actual editable artifacts, exports, evidence and original-schema `result.json` in `/app/output`.

Set `S=/skills/weekly-skill` in a Linux shell, then use `python "$S/tools/evidence.py" ...`. All file paths in JSON are real filesystem paths. Python source is readable and may be adapted to the actual workorder; do not force an unsupported case into the wrong helper.

## Source discovery and page inspection

`python tools/evidence.py inspect --input /input --out /app/work/discovery` enumerates hashes and extracts PDF text by page. `inventory.json` reports PPTX geometry, table previews and possible scan pages. This is a locator, not an answer layer. Large PDFs do not require rendering every page: locate relevant captions/results, then render the relevant pages and verify them.

`python tools/evidence.py page --input PAPER.pdf --page 3 --out /app/work/page-3.png` renders the actual page. Optional `--clip x0 y0 x1 y1` uses PDF points and saves crop provenance. Check a full page before cropping so conditions, legends and panel boundaries remain understood. Do not call a paper crop a reconstructed editable diagram.

## Evidence graph → SVG

`python tools/diagram.py build --spec /app/work/graph.json --out /app/output/figure.svg`

Synthetic interface example (not a formal case):

```json
{
  "title": "Source-bound synthetic workflow",
  "seed": 721,
  "candidates": 24,
  "nodes": [
    {"id":"sample","label":"Sample input","kind":"material","sources":["synthetic lab note, line 1"],"compartment":"Preparation"},
    {"id":"reactor","label":"Treatment vessel","symbol":"reactor","kind":"component","sources":["synthetic lab note, line 2"],"compartment":"Treatment","ports":{"inlet":[0,0.5],"outlet":[1,0.5]}}
  ],
  "edges":[{"id":"feed","source":"sample","target":"reactor","target_port":"inlet","type":"material","label":"sample feed","sources":["synthetic lab note, line 3"]}],
  "compartments":["Preparation","Treatment"]
}
```

Expected illustrative output: editable `figure.svg` and `figure.layout.json` with candidate objectives, chosen coordinates, routes, font, source graph and hashes. This example makes no scientific claim.

Node fields: unique `id`, actual `label`, nonempty `sources`; optional `kind`, `compartment`, `fill`, normalized `ports` (named `[u,v]` within 0–1) and `symbol`. Reusable symbols: `reactor`, `vessel`, `flask`, `pump`, `compressor`, `valve`, `sensor`, `detector`, `heater`, `filter`, `membrane`, `molecule`, `protein`. Add source-appropriate primitives if these do not represent the component faithfully. Symbol conventions are reusable; an entire experiment is never a fixed template.

Relations: `activation`, `inhibition`, `binding`, `association`, `phosphorylation`, `ubiquitination`, `recruitment`, `transport`, `material`, `energy`, `signal`, `data`, `sequence`, `uncertain`, `bidirectional`. Use actual `source`/`target`, evidence, optional endpoint port names and an accurate `label`. Transport requires its cargo/location label. Binding has no causal arrow. Inhibition ends in a bar. Uncertain evidence is dashed. A biological process with several participants may need a process node rather than an invented pairwise cause. Supply the actual compartment order explicitly when biological locations or physical stages determine it.

Layout labels are measured; graph topology drives layers and component placement. Candidate choice is deterministic for its recorded seed; `candidates` and `max_label_width` adjust exploration. The helper must reject rather than silently drop unsupported endpoints or ambiguous relations. Check the actual PNG after export: label placement and visual grammar still need scientific judgment.

Scoped SVG patch:

`python tools/diagram.py patch --source ORIGINAL.svg --operations patch.json --out /app/output/edited.svg`

Operations are a JSON list. Text: `{"id":"actual-text-id","expected":"Old actual label","value":"New source-checked label"}`. Style: `{"id":"actual-id","attribute":"fill","expected":"#ffffff","value":"#e7f0f4"}`. Text targets must be unique text elements. A grouped label with multiple lines should be edited by explicit XML/text nodes, retaining untouched geometry. Re-render for overflow; a topology change needs graph reconstruction, not text patching.

## Source table → publication plot

`python tools/charts.py --spec chart.json --data actual.csv --out /app/output/chart`

CSV/TSV, JSON record tables and XLSX are accepted. Example synthetic spec:

```json
{"kind":"line","x":"time","x_numeric":true,"x_label":"Time (s)","y_label":"Current (mA)","series":[{"column":"current","name":"Observed current","error":"sd","error_meaning":"supplied SD"}],"width_mm":180,"height_mm":90,"dpi":300,"missing":"gap"}
```

The actual CSV must contain `time,current,sd`; example rows `0,2,0.2` and `4,3,0.3` illustrate the interface only. Exports are SVG/PDF/PNG and a source-map with raw and encoded values. Never carry these example values into a task.

Kinds: `bar`, `line`, `scatter`, `box`, `heatmap`. Top-level `panels` holds independent panel specs; `panel_columns` controls arrangement. Box input is raw observations, not arbitrary precomputed quartiles. Heatmap `columns` names actual numeric columns, with `x` supplying row labels. Numerical x positions are used only when `x_numeric=true`; actual unequal sampling intervals must remain unequal. `transform` or series-specific transform accepts explicit `scale`, `offset`, `log10`. Error distances scale with the absolute scale; a nonlinear transformed interval needs actual `low` and `high` columns. Declare `error_meaning`. Missing values default to error, with explicit `gap`/`skip` producing missing marks rather than imputation. Negative errors and invalid bounds fail. Repeated bar categories require a deliberate replicate/aggregation decision; compute and document any aggregation separately from source data.

Style comes from the case: physical dimensions, font size, colors, axis labels, limits and `x_scale`/`y_scale`. `annotations` need source evidence and actual coordinates. No significance testing is invented. `source-map.json` reports clipping candidates; visual review must also inspect collisions inside the figure. SVG text stays selectable, PDF embeds TrueType fonts where available, PNG uses requested DPI. RGB is explicit; convert and verify CMYK only if required.

## Native template → PPTX

`python tools/deck.py inspect --input TEMPLATE.pptx --out /app/work/template.json`

Inspect layout names, all placeholder IDs/types/rectangles, theme-part hashes, native starting slides, actual text and notes. Open actual template/source previews before planning.

`python tools/deck.py build --plan /app/work/pages.json --out /app/output/presentation.pptx`

Plan schema:

```json
{"template":"/app/work/actual-template.pptx","slide_count":1,"total_seconds":60,"slides":[{"claim":"Synthetic sourced claim","seconds":60,"sources":[{"file":"synthetic.txt","locator":"line 1"}],"notes":"Explain why the observation supports the claim, its conditions and one limitation.","blocks":[{"role":"title","text":"Synthetic demonstration"},{"type":"text","text":["One evidence statement","One explicit limitation"]}]}]}
```

The synthetic plan requires the actual selected template. It illustrates expected native PPTX plus `.evidence.json`, not a scientific answer. `layout_index` selects a real inspected layout; omit it to search role/capacity/aspect costs. A block may specify actual `placeholder` ID. Do not guess IDs from their display order. `prototype_slide` clones an actual template slide when decorative composition is needed; targets then use actual `shape_name` or `placeholder`. The template's original prototype pages are removed after producing the actual requested pages. Masters, layouts and themes are retained and hash-compared.

Blocks: `text` (paragraph list may contain `{text,level}`), `image` (`path`, `sources`, optional `aspect_ratio`), `table` (`rows`, optional `font_pt`), `chart` (`kind`: bar/line/area, `categories`, `series:[{name,values}]`). Source images keep their aspect ratio; do not crop axes or captions. Charts/tables remain native where supported. Real source figure crops are acceptable when allowed, but core new mechanisms and labels still need editable objects if the workorder requires them. An arbitrary chart/object type requires a case-specific native implementation rather than a silent replacement.

Text inherits actual template style where present, is measured in its container and may specify `font_pt`, `min_font_pt`, `font_name`. An overflow raises a useful error: condense prose, change role assignment or redistribute content according to the actual count constraint. Do not lower the readability floor to hide overload. Speaker notes and source locations are written into each page.

Scoped text edits:

`python tools/deck.py edit --source ORIGINAL.pptx --operations edits.json --out /app/output/edited.pptx`

Operation: `{"slide":2,"shape_id":4,"expected":"Actual original text","text":"Source-supported revised text"}`. A unique `shape_name` can replace `shape_id`. Every unrelated OOXML ZIP member remains byte-identical. For chart/media/group edits, inspect relationships and make an explicit scoped case-specific modification; preserve unaffected slide objects and compare bytes/geometry. Changed text must still be rendered to detect overflow. Image-only slides do not count as fully editable rebuilt slides.

## Actual render and result validation

`python tools/evidence.py render --input FINAL.pptx --out /app/output/rendered --dpi 180`

The actual PPTX is exported by Microsoft PowerPoint on Windows or LibreOffice on Linux. SVG uses MuPDF; PDF is rasterized directly. `render.json` lists actual page text, PNGs and hashes. Open the resulting images using the available image viewer; fix defects and re-render affected outputs. Do not create an unrelated PDF and call it a PPTX export.

`python tools/evidence.py audit --case /input/case.json --result /app/output/result.json`

This checks a structural subset: exact `case_id`, original required top-level fields, status/source/uncertainty/change records and referenced file hashes. The case's complete `output_contract` remains authoritative; use a JSON Schema validator or targeted checks for nested types and constraints. A valid audit does not certify scientific correctness. Keep useful binary artifacts even if one metadata check still needs repair.
