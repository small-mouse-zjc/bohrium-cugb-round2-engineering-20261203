# Science Evidence Studio: nine independent Skills

This release is a fresh implementation built from the current public challenge statements. It does not include organizer cases, previous answers, hidden grading material or claimed benchmark scores. The goal is to improve actual scientific outputs: source fidelity, readable layouts, native editability, precise changes and usable exports.

The model interprets the scientific sources. The tools execute an explicit source-linked plan and expose measurable failures. Layout search explores multiple seeded candidate orderings; changing a source graph triggers new layout and routes. The final candidate and its objective are recorded, so exploratory variation does not make delivered results irreproducible.

Each numbered folder is self-contained. `SKILL.md` states when to use it. `references/interface.md` documents actual helper interfaces and a synthetic example. Runtime dependencies are Python 3.10+, Pillow, PyMuPDF, networkx, numpy, matplotlib, python-pptx and openpyxl as needed. Read the organizer's resource manifest before installing anything. LibreOffice or Microsoft PowerPoint is needed to render actual PPTX files. Dependencies retain their upstream licenses; original code is MIT licensed.

## Observable engineering properties

- Graph nodes use glyph measurements; components and evidence relations remain independent. Compartments, branches, feedback and named equipment ports are represented in the semantic graph. A* routes avoid unrelated nodes. Candidate scoring penalizes length, bends and crossings. The score is geometric, never a scientific score.
- Chart SVG retains text and artist IDs. The source-map records raw values, column names, row numbers, transforms and uncertainty meaning. Source values are never replaced by decorative estimates. Exports retain actual dimensions and RGB metadata; a requested CMYK conversion must be performed and checked separately.
- PPTX construction starts from the supplied destination template and retains its actual masters/layouts/themes. Layout-slot assignment considers title role, capacity and visual aspect ratios. Titles and prose are measured against real container geometry. Native tables and selected chart types remain editable; supplied figure images retain their original aspect ratio and attribution.
- Scoped PPTX text edits modify named slide XML and preserve every unrelated ZIP member's bytes. SVG edits compare stable object IDs outside changed ancestors. Complex graphic edits still require case-specific reconstruction and actual visual review.
- Source discovery is not source verification. Original PDFs, figures, captions and tables must be opened and interpreted. Generated evidence maps establish traceability but do not certify a scientific conclusion.

## Reproduction

Run `python tests/behavior.py <fresh-output-directory>` with dependencies installed. It checks varied graph sizes and connectivity, data updates, uncertainty rejection, real native template geometry, source-preserving editing and contract fields. A separate real Office render is required to inspect final PPTX pages. Synthetic tests establish engineering behavior; they cannot estimate scores on undisclosed cases.

Known limits: the graph engine supplies a grammar, not a domain ontology. Complex anatomical diagrams, dense chemical structures, arbitrary unsupported native Office objects, novel chart families and publication color conversion require the executing agent to extend/adapt the code from actual case evidence. It should deliver useful artifacts early and disclose any remaining limitation.
