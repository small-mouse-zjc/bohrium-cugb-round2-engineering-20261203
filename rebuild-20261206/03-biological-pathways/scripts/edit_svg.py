#!/usr/bin/env python3
"""Change a specified editable SVG label while preserving other layers."""
import argparse
import hashlib
import json
from pathlib import Path
from lxml import etree as E

parser = argparse.ArgumentParser()
parser.add_argument("source")
parser.add_argument("plan", help='JSON operations [{"id":"node-A","old":"A","new":"B","source":"locator"}]')
parser.add_argument("output")
parser.add_argument("--report", required=True)
args = parser.parse_args()
data = Path(args.source).read_bytes()
root = E.fromstring(data, E.XMLParser(resolve_entities=False, no_network=True))
events = []
for operation in json.loads(Path(args.plan).read_text(encoding="utf-8"))["operations"]:
    if not operation.get("source"):
        raise ValueError("Every edit needs a scientific source locator or explicit user instruction")
    matches = root.xpath('//*[@id=$identifier]', identifier=operation["id"])
    if len(matches) != 1:
        raise ValueError("SVG object ID is missing or ambiguous")
    target = matches[0]
    texts = [element for element in target.iter() if E.QName(element).localname in ("text", "tspan") and operation["old"] in (element.text or "")]
    if len(texts) != 1:
        raise ValueError("Edit is not unique within one text node; inspect the source and address the actual tspan")
    texts[0].text = texts[0].text.replace(operation["old"], operation["new"])
    events.append(operation)
output = E.tostring(root, encoding="utf-8", xml_declaration=True)
Path(args.output).write_bytes(output)
Path(args.report).write_text(json.dumps({"source_sha256": hashlib.sha256(data).hexdigest(), "output_sha256": hashlib.sha256(output).hexdigest(), "changes": events, "rendered": False}, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({"output": args.output, "edits": len(events)}))
