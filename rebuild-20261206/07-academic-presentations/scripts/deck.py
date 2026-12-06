#!/usr/bin/env python3
"""Inspect, surgically patch, or migrate a PPTX to real target layouts.

Requires lxml (preserves namespace declarations and compatibility metadata).
Never renders a deck or infers scientific truth.
"""
import argparse
import copy
import hashlib
import json
import posixpath as pp
import re
import zipfile
from pathlib import Path
from lxml import etree as E

NS = {"p": "http://schemas.openxmlformats.org/presentationml/2006/main",
      "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
      "c": "http://schemas.openxmlformats.org/drawingml/2006/chart",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
      "pr": "http://schemas.openxmlformats.org/package/2006/relationships",
      "ct": "http://schemas.openxmlformats.org/package/2006/content-types"}
for key in ("p", "a", "r"):
    E.register_namespace(key, NS[key])


def q(prefix, name):
    return f"{{{NS[prefix]}}}{name}"


def xml(data):
    return E.fromstring(data, E.XMLParser(resolve_entities=False, no_network=True))


def serial(root):
    return E.tostring(root, encoding="utf-8", xml_declaration=True)


def load(path):
    with zipfile.ZipFile(path) as archive:
        if len(archive.namelist()) != len(set(archive.namelist())):
            raise ValueError("Duplicate package member")
        return {n: archive.read(n) for n in archive.namelist()}


def save(package, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in package.items():
            archive.writestr(name, data)


def relpart(part):
    return pp.join(pp.dirname(part), "_rels", pp.basename(part) + ".rels")


def resolve(part, target):
    return pp.normpath(target.lstrip("/") if target.startswith("/") else pp.join(pp.dirname(part), target))


def rels(package, part):
    name = relpart(part)
    return xml(package[name]) if name in package else E.Element(q("pr", "Relationships"))


def related(package, part, suffix):
    for rel in rels(package, part):
        if rel.get("Type", "").endswith("/" + suffix) and rel.get("TargetMode") != "External":
            return resolve(part, rel.get("Target"))
    return None


def slides(package):
    presentation = xml(package["ppt/presentation.xml"])
    links = {r.get("Id"): resolve("ppt/presentation.xml", r.get("Target")) for r in rels(package, "ppt/presentation.xml")}
    return [links[s.get(q("r", "id"))] for s in presentation.findall("p:sldIdLst/p:sldId", NS)]


def slide_size(package):
    size = xml(package["ppt/presentation.xml"]).find("p:sldSz", NS)
    return [int(size.get("cx")), int(size.get("cy"))]


def identity(shape):
    element = shape.find(".//p:cNvPr", NS)
    return {"id": element.get("id"), "name": element.get("name")} if element is not None else {}


def placeholder(shape):
    element = shape.find(".//p:nvPr/p:ph", NS)
    return {"type": element.get("type", "obj"), "idx": element.get("idx", "0")} if element is not None else None


def transform(shape):
    for path in ("p:spPr/a:xfrm", "p:xfrm", "p:grpSpPr/a:xfrm"):
        found = shape.find(path, NS)
        if found is not None:
            return found
    return None


def bounds(shape):
    tr = transform(shape)
    if tr is None:
        return None
    off, ext = tr.find("a:off", NS), tr.find("a:ext", NS)
    if off is None or ext is None:
        return None
    return [int(off.get("x")), int(off.get("y")), int(ext.get("cx")), int(ext.get("cy"))]


def set_bounds(shape, box):
    old = bounds(shape)
    table = shape.find(".//a:tbl", NS)
    if table is not None and old:
        for column in table.findall("a:tblGrid/a:gridCol", NS):
            column.set("w", str(max(1, round(int(column.get("w")) * box[2] / max(1, old[2])))))
        for row in table.findall("a:tr", NS):
            row.set("h", str(max(1, round(int(row.get("h")) * box[3] / max(1, old[3])))))
    tr = transform(shape)
    if tr is None:
        prop = shape.find("p:spPr", NS)
        if prop is None:
            raise ValueError(f"No editable transform for {identity(shape)}")
        tr = E.SubElement(prop, q("a", "xfrm"))
    for name, attrs in (("off", {"x": str(round(box[0])), "y": str(round(box[1]))}),
                        ("ext", {"cx": str(max(1, round(box[2]))), "cy": str(max(1, round(box[3])))})):
        element = tr.find("a:" + name, NS)
        if element is None:
            element = E.SubElement(tr, q("a", name))
        element.attrib.update(attrs)


def shape_tree(package, part):
    return xml(package[part]).find("p:cSld/p:spTree", NS)


def effective_bounds(package, part, shape):
    own = bounds(shape)
    if own:
        return own
    ph = placeholder(shape)
    if not ph:
        return None
    for relation in ("slideLayout", "slideMaster"):
        parent = related(package, part, relation)
        if parent:
            candidates = list(shape_tree(package, parent))
            match = next((s for s in candidates if placeholder(s) and placeholder(s)["idx"] == ph["idx"]), None)
            if match is None:
                match = next((s for s in candidates if placeholder(s) and placeholder(s)["type"] == ph["type"]), None)
            if match is not None:
                return effective_bounds(package, parent, match)
    return None


def text_of(element):
    paragraphs = element.findall(".//a:p", NS)
    return "\n".join("".join(t.text or "" for t in p.findall(".//a:t", NS)) for p in paragraphs)


def describe(package, part):
    root = xml(package[part])
    tree = root.find("p:cSld/p:spTree", NS)
    rows = []
    for shape in list(tree):
        if shape.tag in (q("p", "nvGrpSpPr"), q("p", "grpSpPr")):
            continue
        rows.append({**identity(shape), "kind": shape.tag.split("}")[-1], "placeholder": placeholder(shape),
                     "bounds": effective_bounds(package, part, shape), "text": text_of(shape),
                     "fonts": sorted({r.get("sz") for r in shape.findall(".//a:rPr", NS) if r.get("sz")})})
    notes_part=related(package,part,'notesSlide')
    chart_data=[]
    for relation in rels(package,part):
        if relation.get('Type','').endswith('/chart') and relation.get('TargetMode')!='External':
            chart_part=resolve(part,relation.get('Target'))
            chart=xml(package[chart_part])
            series=[]
            for entry in chart.findall('.//c:ser',NS):
                series.append({'name':[t.text for t in entry.findall('c:tx//c:v',NS)],
                               'categories':[t.text for t in entry.findall('c:cat//c:v',NS)],
                               'values':[t.text for t in entry.findall('c:val//c:v',NS)],
                               'x_values':[t.text for t in entry.findall('c:xVal//c:v',NS)],
                               'y_values':[t.text for t in entry.findall('c:yVal//c:v',NS)]})
            chart_data.append({'part':chart_part,'cached_series':series,'relationships':[dict(r.attrib) for r in rels(package,chart_part)]})
    return {"part": part, "name": root.find("p:cSld", NS).get("name", ""), "shapes": rows,
            "layout": related(package, part, "slideLayout"), "master": related(package, part, "slideMaster"),
            "notes": notes_part, "notes_text":text_of(xml(package[notes_part])) if notes_part else None,
            "charts":chart_data,"relationships":[dict(r.attrib) for r in rels(package,part)]}


def inspect(path):
    package = load(path)
    output = {"file": str(path), "size_emu": slide_size(package), "slides": [describe(package, p) for p in slides(package)],
              "layouts": [], "themes": [], "native_objects": inventory(package)}
    for part in sorted(package):
        if re.fullmatch(r"ppt/slideLayouts/slideLayout\d+\.xml", part):
            output["layouts"].append(describe(package, part))
        if re.fullmatch(r"ppt/theme/theme\d+\.xml", part):
            theme = xml(package[part])
            output["themes"].append({"part": part, "name": theme.get("name"),
                                      "fonts": [{"tag": e.tag.split("}")[-1], **e.attrib} for e in theme.findall(".//a:fontScheme//*", NS)],
                                      "colors": [serial(e).decode("utf-8") for e in theme.findall(".//a:clrScheme/*", NS)]})
    return output


def inventory(package):
    counts = {"slides": 0, "charts": 0, "tables": 0, "pictures": 0, "groups": 0, "equations": 0, "notes": 0}
    for part in slides(package):
        root = xml(package[part])
        counts["slides"] += 1
        counts["tables"] += len(root.findall(".//a:tbl", NS))
        counts["pictures"] += len(root.findall(".//p:pic", NS))
        counts["groups"] += len(root.findall(".//p:grpSp", NS))
        counts["equations"] += sum(1 for e in root.iter() if e.tag.endswith("}oMath"))
        counts["charts"] += sum(1 for e in root.iter() if e.tag.endswith("}chart"))
        counts["notes"] += bool(related(package, part, "notesSlide"))
    return counts


def diff(before, after):
    return {"added": sorted(set(after) - set(before)), "removed": sorted(set(before) - set(after)),
            "changed": sorted(p for p in set(before) & set(after) if before[p] != after[p])}


def patch(source, plan, output):
    package = load(source)
    original = dict(package)
    events = []
    for operation in plan["operations"]:
        part = slides(package)[int(operation["slide"]) - 1]
        root = xml(package[part])
        selected = [s for s in root.find("p:cSld/p:spTree", NS) if identity(s).get("id") == str(operation["shape_id"])]
        if len(selected) != 1:
            raise ValueError(f"Shape not uniquely found: {operation}")
        shape = selected[0]
        before = text_of(shape)
        if "replace" in operation:
            old, new = operation["replace"]
            matches = [t for t in shape.findall(".//a:t", NS) if old in (t.text or "")]
            if len(matches) != 1:
                raise ValueError("Replacement must occur in exactly one run; use paragraph/run index for split text")
            matches[0].text = matches[0].text.replace(old, new)
        else:
            paragraphs = shape.findall(".//a:p", NS)
            paragraph = paragraphs[int(operation.get("paragraph", 0))]
            runs = paragraph.findall("a:r/a:t", NS)
            run = int(operation.get("run", 0))
            if not runs:
                raise ValueError("Selected paragraph has no editable text run")
            runs[run].text = str(operation["text"])
        if operation.get("font_size"):
            style_text(shape, int(operation["font_size"]), role(placeholder(shape)) == 'title')
        if operation.get("bounds"):
            set_bounds(shape, operation["bounds"])
        package[part] = serial(root)
        events.append({"slide": operation["slide"], "shape_id": operation["shape_id"], "before": before, "after": text_of(shape)})
    save(package, output)
    return {"operation": "patch", "events": events, "package_diff": diff(original, package),
            "source_sha256": hashlib.sha256(Path(source).read_bytes()).hexdigest(),
            "output_sha256": hashlib.sha256(Path(output).read_bytes()).hexdigest()}


class Importer:
    def __init__(self, source, destination):
        self.source, self.destination, self.mapping = source, destination, {}
        self.source_ct = xml(source["[Content_Types].xml"])
        self.target_ct = xml(destination["[Content_Types].xml"])

    def import_part(self, part):
        if part in self.mapping:
            return self.mapping[part]
        if part not in self.source:
            raise ValueError(f"Template relationship target missing: {part}")
        target = "ppt/template-import/" + part
        index = 1
        while target in self.destination:
            target = f"ppt/template-import-{index}/" + part
            index += 1
        self.mapping[part] = target
        self.destination[target] = self.source[part]
        for ct in self.source_ct:
            if ct.tag == q("ct", "Override") and ct.get("PartName") == "/" + part:
                E.SubElement(self.target_ct, q("ct", "Override"), {"PartName": "/" + target, "ContentType": ct.get("ContentType")})
        ext = pp.splitext(part)[1].lstrip(".")
        existing = {e.get("Extension") for e in self.target_ct if e.tag == q("ct", "Default")}
        default = next((e for e in self.source_ct if e.tag == q("ct", "Default") and e.get("Extension") == ext), None)
        if default is not None and ext not in existing:
            self.target_ct.append(copy.deepcopy(default))
        original_rels = relpart(part)
        if original_rels in self.source:
            relations = xml(self.source[original_rels])
            for relation in relations:
                if relation.get("TargetMode") != "External":
                    imported = self.import_part(resolve(part, relation.get("Target")))
                    relation.set("Target", pp.relpath(imported, pp.dirname(target)))
            self.destination[relpart(target)] = serial(relations)
        return target

    def finish(self):
        self.destination["[Content_Types].xml"] = serial(self.target_ct)


def layout_geometry(package, layout):
    shapes = []
    for shape in shape_tree(package, layout):
        ph = placeholder(shape)
        if ph:
            shapes.append({"placeholder": ph, "bounds": effective_bounds(package, layout, shape), "element": shape})
    return shapes


def role(ph):
    if not ph:
        return "content"
    return {"title": "title", "ctrTitle": "title", "subTitle": "subtitle", "body": "body", "obj": "body",
            "dt": "footer", "ftr": "footer", "sldNum": "footer"}.get(ph["type"], "body")


def template_size(package, layout, which, default):
    geometry = layout_geometry(package, layout)
    matching = next((s for s in geometry if role(s["placeholder"]) == which), None)
    candidates = []
    if matching:
        candidates.extend(matching["element"].findall(".//a:defRPr", NS))
        candidates.extend(matching["element"].findall(".//a:rPr", NS))
    master = related(package, layout, "slideMaster")
    if master:
        style = "titleStyle" if which == "title" else "bodyStyle"
        candidates.extend(xml(package[master]).findall(f"p:txStyles/p:{style}/a:lvl1pPr/a:defRPr", NS))
    return next((int(e.get("sz")) for e in candidates if e.get("sz")), default)


def style_text(shape, size, title=False):
    """Change typography while retaining runs, equations, emphasis and data colors."""
    for paragraph in shape.findall(".//a:p", NS):
        ppr = paragraph.find("a:pPr", NS)
        if ppr is None:
            ppr = E.Element(q("a", "pPr"))
            paragraph.insert(0, ppr)
        default = ppr.find("a:defRPr", NS)
        if default is None:
            default = E.SubElement(ppr, q("a", "defRPr"))
        default.set("sz", str(size))
        for prop in [default] + paragraph.findall("a:r/a:rPr", NS) + paragraph.findall("a:endParaRPr", NS):
            if prop.get("baseline") in (None, "0"):
                prop.set("sz", str(size))
            for child in list(prop):
                if child.tag in (q("a", "latin"), q("a", "ea"), q("a", "cs")):
                    prop.remove(child)
            for name, suffix in (("latin", "lt"), ("ea", "ea"), ("cs", "cs")):
                E.SubElement(prop, q("a", name), {"typeface": ("+mj-" if title else "+mn-") + suffix})
    body = shape.find("p:txBody/a:bodyPr", NS)
    if body is not None:
        for child in list(body):
            if child.tag in (q("a", "normAutofit"), q("a", "spAutoFit"), q("a", "noAutofit")):
                body.remove(child)
        E.SubElement(body, q("a", "noAutofit"))


def union(boxes):
    x1, y1 = min(b[0] for b in boxes), min(b[1] for b in boxes)
    x2, y2 = max(b[0] + b[2] for b in boxes), max(b[1] + b[3] for b in boxes)
    return [x1, y1, x2 - x1, y2 - y1]


def adapt(source, template, plan, output):
    original, target = load(source), load(template)
    package = dict(original)
    before_counts = inventory(original)
    mapping = plan["slides"]
    parts = slides(original)
    if sorted(int(item["slide"]) for item in mapping) != list(range(1, len(parts) + 1)):
        raise ValueError("Plan must specify every source slide exactly once")
    target_layouts = {p for p in target if re.fullmatch(r"ppt/slideLayouts/slideLayout\d+\.xml", p)}
    importer = Importer(target, package)
    presentation = xml(package["ppt/presentation.xml"])
    size = presentation.find("p:sldSz", NS)
    target_dimensions = slide_size(target)
    size.set("cx", str(target_dimensions[0]))
    size.set("cy", str(target_dimensions[1]))
    presentation_rels = rels(package, "ppt/presentation.xml")
    master_list = presentation.find("p:sldMasterIdLst", NS)
    if master_list is None:
        master_list = E.Element(q("p", "sldMasterIdLst"))
        presentation.insert(0, master_list)
    master_ids = {int(e.get("id")) for e in master_list}
    registered = set()
    events = []
    for item in sorted(mapping, key=lambda s: int(s["slide"])):
        part = parts[int(item["slide"]) - 1]
        layout = item["layout"]
        if layout not in target_layouts:
            raise ValueError(f"Plan refers to a non-template layout: {layout}")
        imported_layout = importer.import_part(layout)
        target_master = related(target, layout, "slideMaster")
        if not target_master:
            raise ValueError(f"Target layout has no actual master: {layout}")
        imported_master = importer.import_part(target_master)
        if imported_master not in registered:
            rid = "rIdTemplate" + str(len(registered) + 1)
            while any(r.get("Id") == rid for r in presentation_rels):
                rid += "x"
            E.SubElement(presentation_rels, q("pr", "Relationship"), {"Id": rid, "Type": NS["r"] + "/slideMaster", "Target": pp.relpath(imported_master, "ppt")})
            mid = max(master_ids | {2147483647}) + 1
            master_ids.add(mid)
            E.SubElement(master_list, q("p", "sldMasterId"), {"id": str(mid), q("r", "id"): rid})
            registered.add(imported_master)
        root = xml(package[part])
        root.set("showMasterSp", "1")
        csld = root.find("p:cSld", NS)
        background = csld.find("p:bg", NS)
        if background is not None:
            csld.remove(background)
        for override in root.findall("p:clrMapOvr", NS):
            root.remove(override)
        override = E.SubElement(root, q("p", "clrMapOvr"))
        E.SubElement(override, q("a", "masterClrMapping"))
        geometry = layout_geometry(target, layout)
        title_boxes = [g for g in geometry if role(g["placeholder"]) == "title" and g["bounds"]]
        content_boxes = [g["bounds"] for g in geometry if role(g["placeholder"]) in ("body", "subtitle") and g["bounds"]]
        content_box = item.get("content_box") or (union(content_boxes) if content_boxes else None)
        if content_box is None:
            raise ValueError(f"Layout {layout} has no measured content box; specify content_box in plan")
        title_size = int(item.get("title_size", template_size(target, layout, "title", 3000)))
        body_size = int(item.get("body_size", template_size(target, layout, "body", 2000)))
        tree = csld.find("p:spTree", NS)
        shapes = [s for s in list(tree) if s.tag not in (q("p", "nvGrpSpPr"), q("p", "grpSpPr"))]
        content = []
        deviations, changed_shapes = [], []
        for shape in shapes:
            ph = placeholder(shape)
            category = role(ph)
            if identity(shape).get("id") in [str(s) for s in item.get("title_shape_ids", [])]:
                category = "title"
            old_box = effective_bounds(original, part, shape)
            if category == "footer":
                tree.remove(shape)
                deviations.append({"shape": identity(shape), "action": "source footer replaced by target footer inheritance", "text": text_of(shape)})
                continue
            if category == "title" and title_boxes:
                selected = title_boxes[0]
                new_box = selected["bounds"]
                element = shape.find(".//p:nvPr/p:ph", NS)
                if element is not None:
                    element.attrib.update(selected["placeholder"])
                set_bounds(shape, new_box)
                style_text(shape, title_size, True)
                changed_shapes.append({"shape": identity(shape), "role": "title", "before": old_box, "after": new_box, "size": title_size})
            elif old_box:
                content.append((shape, old_box))
            else:
                deviations.append({"shape": identity(shape), "action": "unmeasured object retained; inspect rendering"})
        if content:
            extent = union([box for _, box in content])
            scale = min(content_box[2] / max(1, extent[2]), content_box[3] / max(1, extent[3]))
            offset_x = content_box[0] + (content_box[2] - extent[2] * scale) / 2
            offset_y = content_box[1] + (content_box[3] - extent[3] * scale) / 2
            for shape, old_box in content:
                new_box = [offset_x + (old_box[0] - extent[0]) * scale, offset_y + (old_box[1] - extent[1]) * scale,
                           old_box[2] * scale, old_box[3] * scale]
                ph = placeholder(shape)
                if ph:
                    candidates = [g for g in geometry if role(g["placeholder"]) == role(ph) and g["bounds"]]
                    if len(content) == 1 and len(candidates) == 1:
                        new_box = candidates[0]["bounds"]
                    if candidates:
                        element = shape.find(".//p:nvPr/p:ph", NS)
                        element.attrib.update(candidates[0]["placeholder"])
                    else:
                        nv = shape.find(".//p:nvPr", NS)
                        nv.remove(nv.find("p:ph", NS))
                        deviations.append({"shape": identity(shape), "action": "unmatched placeholder converted to native freeform"})
                set_bounds(shape, new_box)
                if text_of(shape):
                    style_text(shape, body_size)
                changed_shapes.append({"shape": identity(shape), "role": "content", "before": old_box, "after": [round(v) for v in new_box], "size": body_size if text_of(shape) else None})
        for adjustment in item.get("shape_overrides", []):
            shape = next((s for s in shapes if identity(s).get("id") == str(adjustment["shape_id"])), None)
            if shape is None:
                raise ValueError(f"Shape override not found: {adjustment}")
            if "bounds" in adjustment:
                set_bounds(shape, adjustment["bounds"])
            if "font_size" in adjustment:
                style_text(shape, int(adjustment["font_size"]), str(adjustment["shape_id"]) in [str(s) for s in item.get("title_shape_ids", [])])
            deviations.append({"shape": identity(shape), "action": "explicit plan override", "decision": adjustment})
        # Inherit target footer text/geometry; master-level decorations remain inherited.
        max_id = max([int(e.get("id")) for e in root.findall(".//p:cNvPr", NS)] + [1])
        for g in geometry:
            if role(g["placeholder"]) == "footer":
                footer = copy.deepcopy(g["element"])
                max_id += 1
                footer.find(".//p:cNvPr", NS).set("id", str(max_id))
                if g["bounds"]:
                    set_bounds(footer, g["bounds"])
                tree.append(footer)
        slide_rels = rels(package, part)
        selected_rel = next((r for r in slide_rels if r.get("Type", "").endswith("/slideLayout")), None)
        if selected_rel is None:
            raise ValueError(f"Source slide missing layout relationship: {part}")
        selected_rel.set("Target", pp.relpath(imported_layout, pp.dirname(part)))
        package[relpart(part)] = serial(slide_rels)
        package[part] = serial(root)
        fit_warnings = []
        for shape in tree:
            box = bounds(shape)
            text = text_of(shape)
            if box and text:
                size_value = max([int(e.get("sz")) for e in shape.findall(".//a:rPr", NS) if e.get("sz")] + [body_size])
                # A conservative estimate only; actual Office rendering remains authoritative.
                point = size_value / 100
                columns = max(1, box[2] / 12700 / (point * 0.55))
                estimate = sum(max(1, sum(2 if ord(c) > 255 else 1 for c in line) / columns) for line in text.splitlines()) * point * 1.22
                if estimate > box[3] / 12700:
                    fit_warnings.append({"shape": identity(shape), "kind": "estimated text overflow", "estimated_height_pt": round(estimate), "box_height_pt": round(box[3] / 12700)})
            if box and (box[0] < 0 or box[1] < 0 or box[0]+box[2] > target_dimensions[0]+10 or box[1]+box[3] > target_dimensions[1]+10):
                fit_warnings.append({"shape": identity(shape), "kind": "outside slide", "bounds": box})
        events.append({"slide": item["slide"], "source_part": part, "target_layout": layout,
                       "imported_layout": imported_layout, "target_master": imported_master,
                       "content_box": content_box, "shapes": changed_shapes, "deviations": deviations, "fit_warnings": fit_warnings})
    package["ppt/presentation.xml"] = serial(presentation)
    package[relpart("ppt/presentation.xml")] = serial(presentation_rels)
    importer.finish()
    after_counts = inventory(package)
    for key in ("slides", "charts", "tables", "pictures", "groups", "equations", "notes"):
        if before_counts[key] != after_counts[key]:
            raise ValueError(f"Native object count changed: {key}: {before_counts[key]} -> {after_counts[key]}")
    broken = validate(package)
    if broken:
        raise ValueError(f"Broken internal relationships: {broken[:5]}")
    save(package, output)
    return {"operation": "adapt", "slides": events, "native_before": before_counts, "native_after": after_counts,
            "package_diff": diff(original, package), "imported_parts": importer.mapping,
            "rendered": False, "warning": "Geometry and native-object preservation are checked; render and review all pages."}


def validate(package):
    errors = []
    for name, data in package.items():
        if not name.endswith(".rels"):
            continue
        if name == "_rels/.rels":
            owner = ""
        else:
            owner = pp.join(pp.dirname(pp.dirname(name)), pp.basename(name)[:-5])
        for relation in xml(data):
            if relation.get("TargetMode") != "External":
                target = resolve(owner, relation.get("Target"))
                if target not in package:
                    errors.append({"owner": owner, "target": target})
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    command = sub.add_parser("inspect")
    command.add_argument("source")
    command.add_argument("--out", required=True)
    command = sub.add_parser("patch")
    command.add_argument("source")
    command.add_argument("plan")
    command.add_argument("output")
    command.add_argument("--report", required=True)
    command = sub.add_parser("adapt")
    command.add_argument("source")
    command.add_argument("template")
    command.add_argument("plan")
    command.add_argument("output")
    command.add_argument("--report", required=True)
    args = parser.parse_args()
    if args.command == "inspect":
        report = inspect(args.source)
        destination = args.out
    else:
        plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
        report = patch(args.source, plan, args.output) if args.command == "patch" else adapt(args.source, args.template, plan, args.output)
        destination = args.report
    Path(destination).parent.mkdir(parents=True, exist_ok=True)
    Path(destination).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"operation": args.command, "report": destination}, ensure_ascii=False))


if __name__ == "__main__":
    main()
