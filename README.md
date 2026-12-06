# ScienceCraft — Bohrium CUGB round 2

Release 1.1 (2026-12-06) adds corrected numerical transforms/category mapping, explicit relation/port validation and physical export sizes. See [the revision record](docs/revision-20261206.md), including the correction from platform-only upload to the official Harbor submission route. Previous platform bundle readiness did not establish worker receipt.

A fresh implementation of nine scientific figure and academic presentation skills. No previous competition answers, completed runs or legacy project files were used. Official hidden cases are not included. The examples and local tests are synthetic and do not establish a competition score or an improvement over the baseline agent.

The scientific agent reads the actual source files and builds an evidence-linked semantic plan. ScienceCraft executes that plan: measured graph layout, reusable apparatus symbols and ports, explicit relation marks, source-value charts, real PowerPoint master/layout inheritance, source-preserving local edits, actual artifact rendering, and contract checks. Scientific interpretation remains the agent's responsibility; passing structural checks is not a claim of scientific validity.

## Run

Python 3.10+ is supported. Install `python -m pip install -r requirements.txt` in an isolated environment. On Linux install LibreOffice and suitable fonts (for example `libreoffice-impress`, `fonts-dejavu-core`, `fonts-noto-cjk`). No credentials or paid generation APIs are needed at case runtime.

```bash
python -m sciencecraft inspect actual-paper.pdf --out /app/work/paper-index.json
python -m sciencecraft inspect actual-template.pptx --out /app/work/template-index.json
python -m sciencecraft build /app/work/plan.json --case /input/case.json --out /app/output
python -m sciencecraft validate /app/output --case /input/case.json
```

When installed at `/skills/weekly-skill`, use `PYTHONPATH=/skills/weekly-skill python -m sciencecraft ...`. Read [the plan interface](docs/plan-interface.md), then the topic's `SKILL.md` in [skills](skills). The nine folders are independently executable copies of the required text resources. `tools/package_skills.py` creates them from the maintained implementation.

Artifacts include editable SVG or PPTX, actual PDF/PNG previews, a semantic plan, source and template maps, version/edit records and `result.json`. A failed render leaves the actual editable artifact available and reports `partial`. Existing output directories with a previous result are rejected; use a new version directory to prevent stale success.

## Design and limits

- Node labels determine box dimensions. Strongly connected components preserve feedback loops; layered ordering and compartment bands determine layout. Orthogonal routes avoid node interiors. Symbols encode component conventions, never a whole experimental scene. New component types can provide normalized vector primitives and named ports.
- Biological relationships distinguish activation, inhibition, association, uncertain evidence and bidirectionality. A transport edge must name both source and destination compartments in the evidence plan. The model must not turn correlation into causal regulation.
- Charts read actual CSV/TSV/JSON cells. Explicit transforms, missing-value choices and error meanings are recorded. The library never silently aggregates repeated bar categories, imputes data or invents significance.
- A supplied PPTX is loaded as the base package; slides inherit its masters, layouts, placeholder geometry, theme fonts and colors. Template selection considers actual content slots. The content region can be partitioned based on block aspect ratios. Text is measured and rejected if it cannot fit above its minimum readable size. Images retain their aspect ratio; tables and supported charts stay editable.
- Deck extraction reports unsupported native shapes rather than silently discarding them. Complex grouped diagrams, equations, uncommon chart kinds or embedded objects require the agent to inspect the source and preserve or reconstruct them explicitly. Native PPT graph routing is intended for small graphs; use a scientifically checked editable SVG alongside the deck for dense graphs.
- Source traces identify evidence, not proof: the agent must check that each claim, entity, unit, direction and numerical value actually agrees with the cited source. Uncertain statements stay uncertain.
- Fonts and Office renderers may differ across hosts. Inspect the real exports on the host used for delivery. RGB exports are the default; a request for CMYK, EPS, exact physical size or particular font embedding requires explicit conversion and verification, not a renamed file.

## Test and reproduce

```bash
python tests/run_suite.py
```

The suite runs public entrypoints against varied graph sizes and orientations, long Chinese labels, feedback/self loops, invalid endpoints, data transforms, missing data, exact input contracts, two geometrically different themes, real Office rendering, local edits, and overflow. It writes timestamped reports under `test-runs/`; these files are excluded from Git. A sanitized report of the actual release tests is published under `validation/`.

The release passed seven behavioral groups and all nine independent package invocations. See [the actual report](validation/report.json) and [tested dependency versions](validation/environment.json). The template comparison previews show native theme and geometry changes across all three pages: [template A](validation/template-a-page-2.png), [template B](validation/template-b-page-2.png). The [synthetic apparatus preview](validation/synthetic-apparatus.png) includes source-driven components, inhibition and information flow. These examples demonstrate engineering behavior and are not official case results.

MIT license applies to this original code. Third-party dependencies retain their own licenses. Source materials and templates supplied at runtime remain subject to their original licenses.
