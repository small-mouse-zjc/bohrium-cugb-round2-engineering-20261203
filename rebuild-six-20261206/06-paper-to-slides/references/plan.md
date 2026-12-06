# Native PPTX plan

The helper takes a human/Agent-authored plan grounded in the actual paper index. It does not infer source content, scientific meaning or slide order from filenames. Layout and sample-slide numbers come from `deck.py inspect`; layout indexes are zero-based and sample slide numbers are one-based.

```json
{
  "case_id": "original-case-id",
  "source_sha256": "actual paper-index sha256",
  "constraints": {"exact_slides": 3, "duration_seconds": 180, "min_body_pt": 18},
  "uncertainty": [],
  "contract_result": {"case_specific_required_field": "actual result in the required type"},
  "evidence": [
    {"id": "E1", "page": 2, "locator": "Results, Figure 1a", "quote": "A short verbatim supporting sentence from the actual page"}
  ],
  "slides": [
    {
      "id": "result-1", "layout": 1, "role": "result",
      "title": "A source-supported result stated with its actual conditions",
      "claim": "The page's specific claim", "seconds": 60, "evidence": ["E1"],
      "blocks": [
        {"type": "image", "path": "/app/work/figure1a.png", "kind": "data_figure", "evidence": ["E1"], "caption": "Figure 1a · exact condition and unit"}
      ],
      "notes": {"reading": "How to read the real visual", "boundary": "Actual limitation", "transition": "Why the next claim follows"}
    }
  ]
}
```

This is an **interface fragment**, not an executable full example: the case ID, evidence quote, hash, source, layout, figure box and page sequence must come from actual materials; the example slide count/time must be replaced and reconciled. For a complete small test, create an explicitly labelled synthetic paper, two template layouts and a three-page plan with real quotes; run extract → inspect → build → render. Such a test is not an official case result.

Every scientific claim requires evidence. `evidence[].page` is the one-based PDF file page (not an inferred journal page). The index and plan must refer to the same source hash. Quotes are matched after Unicode/whitespace normalization. For a scanned page only, `visual_verification` can record actual manual image/OCR verification when the page is flagged `needs_ocr`; this is never permission to invent unreadable text.

Supported blocks:

- `text`: `items`, optional `font_size`; inherits the selected template body text style when present. Use short scientific statements, not full paper paragraphs.
- `image`: actual `path`, `kind` (`data_figure`, `conceptual_diagram`, `table`, `equation`), `evidence`, optional `caption`. Preserves image aspect ratio. Keep crop provenance and confirm all axes, legends and panel letters.
- `table`: `columns`, `rows`, `evidence`, optional `caption`. Generated as an editable PowerPoint table with content-dependent column widths. Split large tables or select key rows without changing units or conditions.
- `chart`: `categories`, `series` (`name`, `values`), `unit`, `chart_type` (`column`, `bar`, `line`), `data_origin: "source_values"`, `evidence`. Generated as a native chart with embedded workbook. Only use exact source values and appropriate axis scale; use original figure images for scatter plots, error bars or other unsupported chart features rather than silently flattening scientific semantics.

Each page must specify either `layout` or `template_slide`. `template_slide` clones the real sample slide with its shape relationships; `replace_shape_ids` removes explicitly identified stale content, and `keep_shape_ids` preserves selected placeholders. Avoid retaining stale source charts/text by accident. Masters, layouts, themes and static objects stay native. `title_box_emu` and `content_boxes_emu` are measured overrides for templates without useful placeholders; one EMU is 1/914400 inch. An optional explicit block layout can be implemented with native tools when the automatic region split is unsuitable, with the same evidence and render review.

The main build helper supports a single indexed PDF. For multi-source cases preserve source IDs and use an extended index or native creation; do not pretend all evidence came from the first PDF. The task is complete only when all actual contract fields are mapped and rendered pages are reviewed. The build helper intentionally leaves `status=partial` and notes pending render/scientific interpretation checks.
