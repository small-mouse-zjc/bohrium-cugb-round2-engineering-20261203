# Source-bound scientific artifacts — fresh three-topic rebuild

This independent implementation covers challenge 3 (biological pathways), 7 (academic slide generation/editing), and 9 (PPTX template adaptation). These folders are self-contained submission skills and do not import the repository's previous implementation.

| Topic | Entry point | Main mechanism |
|---|---|---|
| 3 | [Biological pathways](03-biological-pathways/SKILL.md) | Source-resolved interaction graph, compartment constraints, cyclic topology, obstacle-aware routing, explicit semantic endpoints, reproducible data legend, layered source-preserving SVG edits |
| 7 | [Academic presentations](07-academic-presentations/SKILL.md) | Full-source claim/evidence plan, actual template native creation, scoped package text edits, faithful source figures, native charts/tables, notes and real export |
| 9 | [Template adaptation](09-template-adaptation/SKILL.md) | OPC graph import of actual target master/layout/theme dependencies, native object preservation, measured typography/geometry, complete deck audit |

All scientific conclusions come from actual input materials at execution time. The helpers provide deterministic file operations; they do not infer scientific facts, replace visual review, or guarantee a competition score. No official test outputs or prepared hidden answers are included.

## Dependencies

Python 3.10+. `pathway.py` uses the standard library; source-preserving SVG and PPTX package operations use lxml. Native slide creation uses python-pptx and Pillow. Actual SVG/PDF conversion and PDF previews use PyMuPDF. PPTX-to-PDF requires an installed Office/LibreOffice exporter. If permitted, install absent Python dependencies with `python -m pip install lxml python-pptx Pillow PyMuPDF`. No author-specific files or network model service are required.

## Forward verification

`python tests/verify_rebuild.py NEW_OUTPUT_DIRECTORY` creates fresh synthetic fixtures and checks semantic graph validation/routing, two different real template graphs, native chart/table/image/group/notes preservation, exact scientific text/data, source dependency bytes, local edit scope, actual new native slide authoring and package integrity. It does not run official hidden cases. Export the generated decks with actual LibreOffice, then `python tests/render_review.py NEW_OUTPUT_DIRECTORY/rendered` creates all-page images and contact sheets for visual review.

The submitted skills contain only UTF-8 text. Synthetic test generators remain outside the submitted topic folders. Actual development checks and limits are documented in [VALIDATION.md](VALIDATION.md). Runtime users must still verify every page/diagram against their supplied material.

## Known boundaries

Automatic geometry preserves content but cannot decide every narrative/design issue. Dense scientific pages, unmatched placeholders, multiple columns, complex charts, missing sources/fonts and export failures need explicit agent decisions and reports. The tools preserve unsupported native objects rather than rasterizing or silently dropping them. Local source edits require actual object IDs and source locators. A failed scientific or visual check must be repaired or reported as partial.
