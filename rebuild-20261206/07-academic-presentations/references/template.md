# Real template migration

## Commands and plan

```sh
python /skills/weekly-skill/scripts/deck.py inspect /input/source.pptx --out /app/work/source-inventory.json
python /skills/weekly-skill/scripts/deck.py inspect /input/template.pptx --out /app/work/template-inventory.json
python /skills/weekly-skill/scripts/deck.py adapt /input/source.pptx /input/template.pptx /app/work/plan.json /app/output/talk.pptx --report /app/output/transfer.json
```

Requires Python 3.10+ and lxml (`python -m pip install lxml` only if absent and installation is permitted). No personal files. Use the real paths discovered in the case. Do not assume the synthetic names or layout below exist.

Synthetic plan, for interface illustration only:

```json
{"slides": [{"slide": 1, "layout": "ppt/slideLayouts/slideLayout1.xml", "title_shape_ids": ["2"], "content_box": [900000, 1800000, 9000000, 4000000], "body_size": 2000, "shape_overrides": [{"shape_id": "4", "bounds": [900000, 1800000, 4500000, 3000000], "font_size": 2000, "reason": "Synthetic illustration"}]}]}
```

Units: geometry in EMU (914400 per inch); font sizes in hundredths of a point. The plan must include every slide exactly once. Layout parts come from the inspected real template. Omit content_box when actual target content placeholders supply it. For blank/title-only layouts, explicitly measure the intended area from the target design and document the deviation. `title_shape_ids` identifies freeform source titles. `shape_overrides` resolves exceptional figures/tables without rebuilding them.

The adapter preserves original slide XML content objects and all original content dependencies. It imports target layout/master/theme dependencies recursively and changes actual slideLayout relationships, registers imported masters in presentation.xml, uses target page dimensions and placeholder roles, removes source slide background/color-map overrides, and moves native objects using a common aspect-preserving transform. It updates text typography from actual target layout/master measurements. Scientific plot/category colors remain explicit. Source footer placeholders are replaced with target footer rules and recorded. Normal source notes remain byte-identical.

## Decisions the helper cannot make

- A pair of columns may need each source object assigned to a different target slot. Use explicit per-shape overrides based on actual content; automatic common scaling preserves the source arrangement but cannot design every layout.
- A logo baked into a source page is not distinguishable from a scientific image by file type. Inspect all images and remove/replace only confirmed obsolete branding. Never delete a source figure merely because it looks decorative.
- Target tables/charts may need local font/line styles, category colors may be scientifically meaningful, and old footer content may include a required citation. Review these explicitly. Preserve captions and citations in an appropriate target area.
- The helper estimates text capacity and reports warnings; it does not hide text or shrink it automatically. Repair crowded pages using concise permitted editing, alternative layouts, or per-shape placement. Preserve exact scientific values. Fixed slide counts constrain splitting; explain unavoidable conflicts.
- Rendered PowerPoint is authoritative. XML/object counts do not detect lost contrast, overwritten sources, small figure labels, long formulas or font fallback.

## Local editing and versions

```sh
python /skills/weekly-skill/scripts/deck.py patch /input/starting.pptx /app/work/edits.json /app/output/revised.pptx --report /app/output/changes.json
```

Synthetic edit schema: `{"operations":[{"slide":2,"shape_id":"5","replace":["old label","new label"]}]}`. A replacement must match exactly one text run. For deliberate run-level edits use `paragraph`, `run`, `text`; preserve surrounding rich formatting. Inspect first. Multi-run full paragraphs need explicit reconstruction retaining run formatting; do not silently delete later runs. The report lists changed members. For a local text edit, only selected slide XML should change; untouched slides, masters, media, charts and notes must be byte-identical. Keep original, revised, plan and report so rollback is a file-copy operation.

After inspecting the rendered changed page, optional `font_size` (hundredths of points) and `bounds` (EMU) on an edit operation can repair the edited shape's wrapping without changing other slides or masters. Do not apply global formatting to satisfy a local request. Confirm template dates/footer text are current and intentional; explicitly correct stale sample text when the actual task permits it rather than inheriting an old sample date blindly.

## Actual export

Use installed software, for example `libreoffice -env:UserInstallation=file:///app/work/lo-profile --headless --convert-to pdf --outdir /app/output /app/output/talk.pptx`, then render every PDF page with PyMuPDF or pdftoppm. Check actual return code, PDF page count, per-page extracted text and images, visible comparison against the PPTX. Re-export after edits. Include tool/version and warnings. Missing exporter means a partial result, not a fabricated PDF.
