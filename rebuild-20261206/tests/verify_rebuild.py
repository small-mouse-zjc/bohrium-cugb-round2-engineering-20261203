"""Synthetic forward verification: no official case answers or historical files."""
import copy
import importlib.util
import json
import sys
from pathlib import Path

from lxml import etree as E
from PIL import Image, ImageDraw
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1]).resolve()
OUT.mkdir(parents=True, exist_ok=True)


def module(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


bio = module("pathway", "03-biological-pathways/scripts/pathway.py")
deck = module("deck", "07-academic-presentations/scripts/deck.py")
author = module("author", "07-academic-presentations/scripts/author.py")
checks = []


def check(condition, description):
    if not condition:
        raise AssertionError(description)
    checks.append(description)


graph = {"title": "Synthetic compartmental signaling — test only", "compartments": ["extracellular", "membrane", "cytosol", "nucleus"],
         "nodes": [{"id": name, "label": label, "type": kind, "compartment": compartment, "source": "synthetic:entity-table:"+name}
                   for name, label, kind, compartment in [
                       ("L", "Ligand", "protein", "extracellular"), ("R", "Membrane receptor", "protein", "membrane"),
                       ("K", "Kinase complex", "complex", "cytosol"), ("B", "Parallel branch", "protein", "cytosol"),
                       ("T", "Transcription factor", "protein", "nucleus"), ("G", "Target gene", "gene", "nucleus")]],
         "edges": [{"id": f"e{i}", "from": a, "to": b, "type": typ, "source": f"synthetic:relation:{i}", "certainty": "inferred" if i == 6 else "observed"}
                   for i, (a, b, typ) in enumerate([("L", "R", "binding"), ("R", "K", "activation"), ("R", "B", "recruitment"),
                                                   ("K", "T", "phosphorylation"), ("B", "T", "transport"), ("T", "G", "expression"), ("T", "K", "inhibition")])],
         "encoding": {"field": "fold_change", "unit": "fold", "domain": [0, 2], "colors": ["#d1e5f0", "#ffffff", "#fddbc7"], "source": "synthetic:value-table"}}
graph["nodes"][2]["value"] = 1.5
svg, manifest = bio.render(graph)
(OUT / "pathway.svg").write_text(svg, encoding="utf-8")
(OUT / "graph.json").write_text(json.dumps(graph, indent=2), encoding="utf-8")
(OUT / "pathway-manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
root = E.fromstring(svg.encode("utf-8"))
check(len(root.xpath('//*[starts-with(@id,"node-")]')) == len(graph["nodes"]), "All biological entities appear in named SVG layers")
check(len(root.xpath('//*[starts-with(@id,"edge-")]')) == len(graph["edges"]), "All interactions including branches and feedback are retained")
check(len(root.xpath('//*[local-name()="polygon"]')) > 3 and 'stroke-dasharray="6 5"' in svg, "Explicit semantic endpoints and uncertain evidence styles survive marker-limited SVG exporters")
check(manifest["nodes"][2]["fill"] == bio.interpolate(1.5, [0, 2], graph["encoding"]["colors"]), "Displayed numerical color matches declared data mapping")
for edge in manifest['edges']:
    for p1,p2 in zip(edge['route_points'],edge['route_points'][1:]):
        for node in manifest['nodes']:
            if node['id'] in (edge['from'],edge['to']):
                continue
            x,y,w,h=node['bounds']
            hit=(p1[0]==p2[0] and x < p1[0] < x+w and max(min(p1[1],p2[1]),y)<min(max(p1[1],p2[1]),y+h)) or (p1[1]==p2[1] and y < p1[1] < y+h and max(min(p1[0],p2[0]),x)<min(max(p1[0],p2[0]),x+w))
            if hit:
                raise AssertionError('Edge crosses unrelated biological entity')
check(True,'All routed edges avoid unrelated biological entities')
for lane_a, lane_b in zip(graph["compartments"], graph["compartments"][1:]):
    a = [n["bounds"][1] for n in manifest["nodes"] if n["compartment"] == lane_a]
    b = [n["bounds"][1] for n in manifest["nodes"] if n["compartment"] == lane_b]
    check(max(a) < min(b), f"Biological compartment order is respected: {lane_a} -> {lane_b}")
changed = copy.deepcopy(graph)
changed["nodes"][2]["label"] = "A much longer modified kinase complex label requiring dynamic wrapping"
changed_svg, changed_manifest = bio.render(changed)
check(changed_manifest["nodes"][2]["bounds"][3] > manifest["nodes"][2]["bounds"][3], "Changed input expands geometry and wraps the actual label")
check(len(bio.wrap("中文标签需要根据实际内容宽度自动换行而不是写死坐标", 20)) > 1, "CJK wrapping responds to measured character widths")
for bad in ("dangling", "unsourced", "unmapped"):
    broken = copy.deepcopy(graph)
    if bad == "dangling":
        broken["edges"][0]["to"] = "missing"
    elif bad == "unsourced":
        del broken["nodes"][0]["source"]
    else:
        del broken["encoding"]
    try:
        bio.render(broken)
        raise AssertionError("invalid graph accepted")
    except ValueError:
        check(True, "Invalid scientific graph rejected: " + bad)

# Create an independent native source deck with heterogeneous editable objects.
prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
slide = prs.slides.add_slide(prs.slide_layouts[0])
slide.shapes.title.text = "Synthetic research presentation"
slide.placeholders[1].text = "Exact values, native objects and evidence"
slide.notes_slide.notes_text_frame.text = "Synthetic source notes: scope and transition, not an official case answer."
slide = prs.slides.add_slide(prs.slide_layouts[5])
slide.shapes.title.text = "Measured response retains 12.34 ± 0.56 mg/L"
text = slide.shapes.add_textbox(Inches(.6), Inches(1.2), Inches(5), Inches(.8))
text.text_frame.paragraphs[0].text = "Source: synthetic dataset, table 1; n = 24."
run = text.text_frame.paragraphs[0].add_run()
run.text = " Exact qualifier retained."
run.font.bold = True
run.font.size = Pt(18)
data = CategoryChartData()
data.categories = ["Control", "Treatment"]
data.add_series("Response (mg/L)", [12.34, 15.67])
slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(.6), Inches(2.2), Inches(6), Inches(3.6), data)
table = slide.shapes.add_table(3, 2, Inches(7), Inches(2.2), Inches(5.4), Inches(2.3)).table
for row, values in enumerate([["Condition", "Value (mg/L)"], ["Control", "12.34 ± 0.56"], ["Treatment", "15.67 ± 0.89"]]):
    for col, value in enumerate(values):
        table.cell(row, col).text = value
slide.notes_slide.notes_text_frame.text = "Interpret cautiously: synthetic demonstration, no scientific outcome claimed."
slide = prs.slides.add_slide(prs.slide_layouts[5])
slide.shapes.title.text = "Native groups, figures and notes survive adaptation"
image = Image.new("RGB", (1000, 500), "white")
draw = ImageDraw.Draw(image)
draw.line((100, 400, 900, 400), fill="black", width=3)
draw.line((100, 80, 100, 400), fill="black", width=3)
draw.text((130, 90), "SYNTHETIC IMAGE: axis, units and legend retained", fill="black")
draw.line((140, 340, 400, 250, 700, 180, 850, 120), fill="#1d6570", width=8)
image.save(OUT / "source-figure.png")
slide.shapes.add_picture(str(OUT / "source-figure.png"), Inches(.7), Inches(1.6), width=Inches(7.4))
group = slide.shapes.add_group_shape()
for i, label in enumerate(["Input", "Output"]):
    shape = group.shapes.add_textbox(Inches(9.2), Inches(1.7 + i * 1.5), Inches(2.3), Inches(.7))
    shape.text = label
slide.notes_slide.notes_text_frame.text = "Image evidence is a real synthetic image; group remains editable."
source = OUT / "source.pptx"
prs.save(source)


def make_template(name, width, title_left, body_top, color, font):
    template = Presentation()
    template.slide_width, template.slide_height = Inches(width), Inches(7.5)
    for layout in template.slide_layouts:
        for ph in layout.placeholders:
            typ = str(ph.placeholder_format.type)
            if "TITLE" in typ and "SUBTITLE" not in typ:
                ph.left, ph.top, ph.width, ph.height = Inches(title_left), Inches(.3), Inches(width-title_left-.5), Inches(.8 if width > 12 else 1.3)
            elif typ.startswith(("BODY", "OBJECT", "SUBTITLE")):
                ph.left, ph.top, ph.width, ph.height = Inches(.7), Inches(body_top), Inches(width-1.4), Inches(6.5-body_top)
    path = OUT / name
    template.save(path)
    package = deck.load(path)
    theme = deck.xml(package["ppt/theme/theme1.xml"])
    for node in theme.findall(".//a:majorFont/a:latin", deck.NS) + theme.findall(".//a:minorFont/a:latin", deck.NS):
        node.set("typeface", font)
    theme.find(".//a:clrScheme/a:accent1/a:srgbClr", deck.NS).set("val", color)
    package["ppt/theme/theme1.xml"] = deck.serial(theme)
    # Distinct target master background and typography, not a slide-level patch.
    master = deck.xml(package["ppt/slideMasters/slideMaster1.xml"])
    csld = master.find("p:cSld", deck.NS)
    for old_bg in csld.findall("p:bg", deck.NS):
        csld.remove(old_bg)
    bg = E.Element(deck.q("p", "bg"))
    bgpr = E.SubElement(bg, deck.q("p", "bgPr"))
    solid = E.SubElement(bgpr, deck.q("a", "solidFill"))
    E.SubElement(solid, deck.q("a", "srgbClr"), {"val": "F0F7F8" if width > 12 else "F9F4EC"})
    csld.insert(0, bg)
    for node in master.findall("p:txStyles/p:titleStyle/a:lvl1pPr/a:defRPr", deck.NS):
        node.set("sz", "3000" if width > 12 else "2600")
    for node in master.findall("p:txStyles/p:bodyStyle/a:lvl1pPr/a:defRPr", deck.NS):
        node.set("sz", "2000" if width > 12 else "1800")
    package["ppt/slideMasters/slideMaster1.xml"] = deck.serial(master)
    deck.save(package, path)
    return path


template_a = make_template("template-a.pptx", 13.333, .7, 1.5, "176D78", "Aptos")
template_b = make_template("template-b.pptx", 10, 1.1, 2.0, "884D24", "Georgia")
original = deck.load(source)
reports = []
for label, template in (("a", template_a), ("b", template_b)):
    plan = {"slides": [{"slide": i, "layout": "ppt/slideLayouts/slideLayout1.xml" if i == 1 else "ppt/slideLayouts/slideLayout2.xml"} for i in range(1, 4)]}
    (OUT / f"plan-{label}.json").write_text(json.dumps(plan, indent=2), encoding="utf-8")
    output = OUT / f"adapted-{label}.pptx"
    report = deck.adapt(source, template, plan, output)
    reports.append(report)
    after = deck.load(output)
    check(not deck.validate(after), f"All OPC relationships resolve after transfer to template {label}")
    check(deck.inventory(original) == deck.inventory(after), f"Native chart/table/picture/group/note counts preserved in template {label}")
    for part in deck.slides(original):
        old = {deck.identity(s).get("id"): deck.text_of(s) for s in deck.shape_tree(original, part) if deck.identity(s)}
        new = {deck.identity(s).get("id"): deck.text_of(s) for s in deck.shape_tree(after, part) if deck.identity(s)}
        check(all(new.get(i) == value for i, value in old.items()), f"Exact native scientific content retained on {part}, template {label}")
        layout = deck.related(after, part, "slideLayout")
        check(layout.startswith("ppt/template-import"), f"Slide genuinely inherits imported target layout: {part}, {label}")
        check(deck.related(after, layout, "slideMaster").startswith("ppt/template-import"), f"Layout links to actual imported master: {part}, {label}")
    for part in original:
        if part.startswith(("ppt/charts/", "ppt/embeddings/", "ppt/notesSlides/", "ppt/media/")):
            check(original[part] == after[part], f"Dependent native content unchanged: {part}, {label}")
    check(len(Presentation(output).slides) == 3, f"Independent PPTX library reopens all slides for template {label}")
    for part in deck.slides(after):
        for shape in deck.shape_tree(after, part):
            table = shape.find(".//a:tbl", deck.NS)
            if table is not None:
                box = deck.bounds(shape)
                check(abs(sum(int(c.get('w')) for c in table.findall('a:tblGrid/a:gridCol',deck.NS))-box[2]) < 5, f"Native table columns fit actual target container: {label}")
    (OUT / f"report-{label}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (OUT / f"inventory-{label}.json").write_text(json.dumps(deck.inspect(output), indent=2), encoding="utf-8")
check(reports[0]["slides"][1]["content_box"] != reports[1]["slides"][1]["content_box"], "Switching templates changes measured content geometry")
check(reports[0]["slides"][1]["shapes"][0]["size"] != reports[1]["slides"][1]["shapes"][0]["size"], "Switching templates changes actual title typography")

# A local edit must not serialize or alter any unrelated package member.
slide2 = deck.slides(original)[1]
title_id = next(deck.identity(s)["id"] for s in deck.shape_tree(original, slide2) if "Measured response" in deck.text_of(s))
plan = {"operations": [{"slide": 2, "shape_id": title_id, "replace": ["Measured response", "Observed response"], "font_size":2400}]}
patch_output = OUT / "patched.pptx"
patch_report = deck.patch(source, plan, patch_output)
check(patch_report["package_diff"] == {"added": [], "removed": [], "changed": [slide2]}, "Local text edit changes exactly one slide XML, preserving all masters and other pages")
check("12.34 ± 0.56" in deck.text_of(deck.xml(deck.load(patch_output)[slide2])), "Local edit preserves precise scientific values")
(OUT / "patch-report.json").write_text(json.dumps(patch_report, indent=2), encoding="utf-8")
creation_plan = {"slide_count": 2, "slides": [
    {"layout":"ppt/slideLayouts/slideLayout1.xml", "title":"Synthetic source-bound native creation", "sources":["synthetic:study-brief"], "notes":"Explain the synthetic task, evidence scope, and transition to measured data.", "seconds":20,
     "blocks":[{"kind":"text","placeholder":1,"paragraphs":["Synthetic demonstration only",{"runs":[{"text":"Exact "},{"text":"12.34 ± 0.56", "bold":True}]}],"source":"synthetic:brief"}]},
    {"layout":"ppt/slideLayouts/slideLayout2.xml", "title":"Real data binding and source figure insertion", "sources":["synthetic:data-table","synthetic:source-figure"], "notes":"State the units and exact values, then explain that all measurements here are synthetic.", "seconds":40,
     "blocks":[{"kind":"table","bounds":[600000,1500000,4000000,1800000],"values":[["Group","Value"],["A","12.34 ± 0.56"]],"font_size":18,"source":"synthetic:data-table"},
               {"kind":"chart","bounds":[600000,3500000,4000000,2500000],"categories":["A","B"],"series":[{"name":"Value","values":[12.34,15.67]}],"value_axis_title":"Value (mg/L)","source":"synthetic:data-table"},
               {"kind":"image","bounds":[5000000,1600000,6000000,4000000],"path":str(OUT/'source-figure.png'),"source":"synthetic:source-figure"}],
     "citation":"Synthetic dataset and image; not an official answer", "citation_bounds":[600000,6200000,10000000,300000]}]}
created = OUT / 'created.pptx'
creation_report = author.author(template_a, creation_plan, created)
created_pkg = deck.load(created)
check(len(Presentation(created).slides)==2, "Native authoring respects exact requested page count")
check(deck.inventory(created_pkg)['charts']==1 and deck.inventory(created_pkg)['tables']==1 and deck.inventory(created_pkg)['pictures']==1, "New pages contain native chart/table and actual source image")
check(deck.inventory(created_pkg)['notes']==2, "Every newly authored slide has substantive source-linked notes")
check(not deck.validate(created_pkg), "Newly created native deck has no broken package relationships")
check(all(deck.related(created_pkg,p,'slideLayout') in deck.load(template_a) for p in deck.slides(created_pkg)), "Created pages use actual supplied template layout parts")
(OUT / 'creation-plan.json').write_text(json.dumps(creation_plan,indent=2),encoding='utf-8')
(OUT / 'creation-report.json').write_text(json.dumps(creation_report,indent=2),encoding='utf-8')
(OUT / "verification.json").write_text(json.dumps({"kind": "synthetic_forward_verification", "official_cases": False, "passed": len(checks), "checks": checks, "rendering": "separate actual export required"}, indent=2), encoding="utf-8")
print(json.dumps({"passed": len(checks), "output": str(OUT), "official_cases": False}))
