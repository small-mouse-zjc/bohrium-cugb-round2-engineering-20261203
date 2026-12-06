# Editable graph format

The helper accepts UTF-8 JSON. `nodes` and `edges` must contain unique IDs and a nonempty `source` locator. This schema describes the figure; it does not establish scientific truth. The agent must extract it from supplied sources.

```json
{
  "title": "Synthetic signaling example (not a case answer)",
  "compartments": ["extracellular", "membrane", "cytosol", "nucleus"],
  "nodes": [
    {"id": "ligand", "label": "Ligand", "type": "protein", "compartment": "extracellular", "source": "synthetic:line 1"},
    {"id": "receptor", "label": "Receptor", "type": "protein", "compartment": "membrane", "source": "synthetic:line 1"}
  ],
  "edges": [
    {"id": "binding", "from": "ligand", "to": "receptor", "type": "binding", "source": "synthetic:line 1", "certainty": "observed"}
  ],
  "encoding": {
    "field": "fold_change",
    "unit": "fold",
    "domain": [0, 2],
    "colors": ["#2166ac", "#f7f7f7", "#b2182b"],
    "source": "synthetic:data table"
  }
}
```

Optional node fields: `species`, `aliases`, `state`, `value`, `evidence_status`. Optional edge fields: `label`, `certainty` (`observed`, `reported`, `inferred`, `unknown`), `state_change`. Valid edge types: `activation`, `inhibition`, `binding`, `recruitment`, `phosphorylation`, `ubiquitination`, `modification`, `transport`, `expression`, `association`, `unknown`. An `unknown` edge is visually neutral and must not be described as causal. Numerical node values require a documented encoding domain and a source value.

Use actual source locators, not the synthetic values above. Keep the JSON with the SVG for later edits. Re-run the same command after changing a node label or edge; compare the two manifests and exports to document the edit.
