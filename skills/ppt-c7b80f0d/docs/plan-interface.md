# Plan interface

Use this interface after reading the actual task, case JSON, resources and evidence. This is a rendering interface, not a substitute for scientific reading.

## Common envelope

```json
{"jobs":[{"name":"figure","type":"diagram","dpi":300,"spec":{"nodes":[],"edges":[]}}],
 "sources":[{"file":"/input/material.pdf","page":4,"figure":"2b"}],
 "uncertainties":[],"changes":[],"contract_values":{}}
```

`jobs` runs multiple deliverables in one output directory. Supported job types are `diagram`, `apparatus`, `pathway`, `graphical-abstract`, `chart`, `slides`, `edit-svg`, `edit-slides`. `name` is a basename, with no extension. Each `spec` can instead come from `spec_file`. All relative material paths resolve against the main plan's directory. Use absolute paths if a separate spec is located elsewhere. `contract_values` supplies the actual original output contract's task-specific fields; it does not supply the engine's status, errors or case identity. Fill each original field with genuine results. The engine preserves `case_id` and the original `output_contract`, checks named required fields and JSON schemas when present, and reports omissions. Do not interpret an unknown contract shape as permission to omit its fields: inspect it and finish `result.json` explicitly.

Diagram/export jobs accept `width_mm` and `height_mm` plus `dpi`. One dimension preserves the source aspect ratio; two define a target page with proportional fitting. The real PDF page dimensions and raster DPI are recorded in `.export.json`. This does not automatically guarantee requested minimum printed label size: inspect at the specified physical scale. Unknown relation names and undefined named ports are rejected instead of silently becoming generic arrows or default connections.

## Diagram specification

Each node: unique nonempty string `id`, source-backed `label`, optional `kind`, `compartment`, `fill`, `symbol`, `width`, `sources`, `uncertainty`, and `ports`. Each port is named and has `side` (`left`, `right`, `top`, `bottom`) plus `position` in [0,1]. Node width is a label wrapping constraint, not a fixed scene position.

Each edge: unique string `id`, existing `source` and `target` IDs, `kind`, optional `label`, `source_port`, `target_port`, `bidirectional`, `sources`, `uncertainty`. Kinds include `flow`, `activation`, `inhibition`, `binding`, `association`, `transport`, `information`, `uncertain`. `contains` is not a causal arrow; use `compartment` for spatial enclosure and inspect nested containment separately.

`direction` is LR or TB. `style` can specify font family/path/size, label wrapping width, padding, node/rank gap, stroke/fill/background/line width. Defaults are overridable conventions. Choose them from the actual journal/task requirements. Do not provide a complete hardcoded scene. `symbols` maps custom component type to normalized `line`, `rect`, `ellipse`, `polyline`, `polygon` or `path` primitives, e.g. `{"type":"ellipse","attributes":{"cx":0.5,"cy":0.5,"rx":0.4,"ry":0.4}}`. A symbol is reusable across any number of components. Scientific labels and topology belong to instances.

The `.layout.json` sidecar gives node bounds, routed edge coordinates, label bounds and source mapping. SVG groups and text runs have stable IDs encoded by `sciencecraft.common.xml_id`. For a topology or long-label change, change the source plan and regenerate; for a truly local original SVG edit, inspect element IDs and use `edit-svg` with `source` and `operations:[{"id":"actual-id","text":"replacement"}]` or permitted SVG `attributes`. Check the real edited SVG's bounding boxes and preview before accepting it. Unsupported scientific artwork can be assembled with native vector tools using the same evidence and verification rules; the included layout engine is not a reason to reduce a scientific mechanism to generic boxes.

## Chart specification

`data` names an actual CSV, TSV or JSON record file. JSON can specify `records_key`. `mapping` supplies `x`, `y` (one column or a list), optional `group` and `yerr` (column or y-column map). Supported `kind`: line, scatter, bar, box, heatmap. Always specify units in `xlabel`, `ylabel` and `colorbar_label`. `error_meaning` is mandatory with `yerr`. `missing` defaults to error; choose `drop` or line `gap` only when justified. `scale` and `offset` apply explicitly to y, with the scale applied to errors. Do not encode unverified derived quantities as raw data. Other fields include title, colors by series label, marker, grid, legend, figsize, dpi, rotation, xscale/yscale/xlim/ylim. `panels` is a list of panel specifications; `columns` controls panel arrangement.

`.data-map.json` records file SHA256, row, column, raw/plotted values, transforms and error definitions. For edits rerun the modified chart plan against the same source data and supply `changes` in the envelope. Do not replace the original numeric chart by redrawing its pixels or estimating values from appearance when source values are available.

## Presentation specification

`template` is the actual target PPTX. Omit only if no template was supplied. `slides` is an ordered list. `slide_count` must match the requested total, including cover. `duration_minutes` requires per-slide `seconds` summing to the requested duration.

Each slide has `title`, `blocks`, `notes`, `sources`, optional `uncertainties`, `seconds`, and exact template `layout` name. Inspect the template to choose layout names if the automatic match is inappropriate. The renderer selects actual master/layout objects and preserves template theme inheritance. A layout without a required title slot is reported, not silently replaced by an unrelated design.

Blocks:

- `text`: `text` or `paragraphs` containing strings or `{text,level,bold}`. Optional `minimum_font`, `font_size` only when justified by task/template.
- `image`: actual `path`, optional `caption` and `aspect_ratio`. Whole image is fitted, never stretched. Crop a real paper figure to an evidence asset before using it, and record page/figure/bounds.
- `table`: rectangular `rows`, optional font size. Tables remain native editable objects.
- `chart`: `kind` bar/line, `categories`, `series:[{name,values}]`. Values must come from verified source data and be mapped in sources. Charts retain their editable workbook.
- `diagram`: `graph` using the diagram spec, converted into native connected shapes. Keep small; inspect labels. For dense graphs use an editable SVG attachment and its real rendered image in the deck, explicitly disclosing that image's editing source.

`edit-slides` uses `source` (actual starting deck) and `operations:[{slide:1,shape_id:2,kind:"text",text:"..."}]`. Slide numbering is 1-based. `shape_name` can replace shape_id if unique. Operations also support `kind:"geometry",bounds:[x,y,w,h]` in inches and `kind:"notes"`. No other slide is regenerated. Inspect before choosing IDs.

Template adaptation: inspect/extract the actual old deck and new template; retain all required text, data, figures, notes and sources in a reviewed new plan with the new `template`. Read every `unsupported` shape record and preserve or explicitly reconstruct scientifically meaningful geometry. Never say the whole deck is adapted when unreviewed content is missing. Verify the target template theme bytes, layout relationships, placeholder geometry and all rendered pages, not only the cover.

## Evidence and final checks

Open the actual PDF/PNG output. Check arrow direction/type, units, source-to-element correspondence, legends, labels, font glyphs, clipping, figure legibility and page order. Machine validation does not certify any of these scientific judgments. File formats must match their content. Use a true Office renderer (LibreOffice on Linux; PowerPoint on Windows when permitted) for PPTX previews. `SCIENCECRAFT_SOFFICE` can name an installed isolated converter. If rendering fails, retain the editable artifact and report the limitation; do not fabricate a preview or success.
