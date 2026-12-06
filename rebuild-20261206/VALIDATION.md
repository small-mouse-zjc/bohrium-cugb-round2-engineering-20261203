# Development validation (2026-12-06)

These are fresh synthetic forward checks, not official competition cases or predicted scores.

- 68 assertions passed after repairs: biological entity/relationship completeness, compartment order, distinct inhibition and uncertain-evidence styles, exact numerical color encoding, dynamic long/CJK labels, rejection of unsupported source graphs, edge avoidance of unrelated nodes; real target layout/master links; chart/table/picture/group/notes preservation; source chart workbook/media/notes bytes; native table internal geometry; precise scientific text; independent python-pptx reopen; scoped single-slide edit; and native two-page creation with editable chart/table and actual image.
- Two actual target templates differ in page ratio, placeholder geometry, master typography, theme fonts, accent color and background. Both complete three-page outputs were exported with LibreOffice 26.8.3.1. A two-page newly authored deck and a scoped-edit deck were also actually exported.
- The layered SVG was actually converted to PDF and PNG with PyMuPDF. Initial visual review exposed SVG marker loss; endpoints were changed to explicit geometry. Review also exposed table internal widths exceeding the target container; both column widths and row heights now track resized containers. Feedback edges were moved to obstacle-aware routes rather than crossing unrelated nodes.
- All exported pages were converted to PNG for inspection. Actual conversion is distinct from scientific/visual correctness. The synthetic source deck intentionally includes long titles; local edits support explicit typography/bounds corrections while preserving other package parts.
- The three SKILL.md entry points passed the skill frontmatter validator. Publication and submission packaging are separately checked before any new attempt is created.

Limitations: scientific decisions are made by the runtime agent from original sources; synthetic tests cannot prove performance on unseen organizer cases. Missing exporters/fonts/resources must be reported. No baseline score, quality gain, or official score is fabricated.
