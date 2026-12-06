#!/usr/bin/env python3
"""Build native slides from a source-verified plan and actual template layouts."""
import argparse
import json
from pathlib import Path

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Pt


def layout_for(prs, part):
    for master in prs.slide_masters:
        for layout in master.slide_layouts:
            if str(layout.part.partname).lstrip("/") == part:
                return layout
    raise ValueError(f"Actual template layout not found: {part}")


def shape_box(shape):
    return [shape.left, shape.top, shape.width, shape.height]


def style_run(run, size, major=False):
    run.font.size = Pt(size)
    prop = run._r.get_or_add_rPr()
    for name, suffix in (("latin", "lt"), ("ea", "ea"), ("cs", "cs")):
        old = prop.find("{http://schemas.openxmlformats.org/drawingml/2006/main}"+name)
        if old is not None:
            prop.remove(old)
        element = OxmlElement("a:"+name)
        element.set("typeface", ("+mj-" if major else "+mn-")+suffix)
        prop.append(element)


def fill_text(shape, paragraphs, size=None, major=False):
    frame = shape.text_frame
    frame.clear()
    frame.word_wrap = True
    for i, content in enumerate(paragraphs):
        paragraph = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        if isinstance(content, str):
            content = {"text": content}
        paragraph.level = int(content.get("level", 0))
        runs = content.get("runs", [{"text": content.get("text", "")}])
        for item in runs:
            run = paragraph.add_run()
            run.text = str(item["text"])
            if size:
                style_run(run, size, major)
            if "bold" in item:
                run.font.bold = bool(item["bold"])
            if "italic" in item:
                run.font.italic = bool(item["italic"])
            if "baseline" in item:
                run._r.get_or_add_rPr().set("baseline", str(item["baseline"]))


def author(template, plan, output):
    prs = Presentation(template)
    # Delete sample slides from the output copy, retaining actual masters/layouts.
    for entry in list(prs.slides._sldIdLst):
        prs.part.drop_rel(entry.rId)
        prs.slides._sldIdLst.remove(entry)
    if not plan.get("slides"):
        raise ValueError("Plan has no slides")
    if plan.get("slide_count") is not None and len(plan["slides"]) != int(plan["slide_count"]):
        raise ValueError("Plan does not match required slide_count")
    report = {"slides": [], "rendered": False, "scientific_verification": "Agent must verify plan against actual original sources"}
    for number, spec in enumerate(plan["slides"], 1):
        if not spec.get("sources"):
            raise ValueError(f"Slide {number} lacks source locators")
        layout = layout_for(prs, spec["layout"])
        slide = prs.slides.add_slide(layout)
        title = slide.shapes.title
        if spec.get("title"):
            if title is None:
                if not spec.get("title_bounds"):
                    raise ValueError("Title-less layout requires an explicitly measured title_bounds")
                title = slide.shapes.add_textbox(*map(int, spec["title_bounds"]))
            fill_text(title, [spec["title"]], spec.get("title_size"), True)
        occupied = {title.shape_id} if title is not None else set()
        objects = []
        for block in spec.get("blocks", []):
            if not block.get("source"):
                raise ValueError(f"Every block needs a source locator: slide {number}")
            slot = None
            if "placeholder" in block:
                slot = next((p for p in slide.placeholders if p.placeholder_format.idx == int(block["placeholder"])), None)
                if slot is None:
                    raise ValueError(f"Placeholder {block['placeholder']} is absent from real layout")
            box = block.get("bounds") or (shape_box(slot) if slot is not None else None)
            if not box:
                raise ValueError("Block requires actual measured bounds or a real placeholder index")
            box = [int(v) for v in box]
            if block["kind"] == "text":
                shape = slot if slot is not None and slot.has_text_frame else slide.shapes.add_textbox(*box)
                fill_text(shape, block.get("paragraphs", [block.get("text", "")]), block.get("font_size"))
            elif block["kind"] == "image":
                from PIL import Image
                with Image.open(block["path"]) as im:
                    iw, ih = im.size
                scale = min(box[2] / iw, box[3] / ih)
                width, height = round(iw*scale), round(ih*scale)
                shape = slide.shapes.add_picture(block["path"], box[0]+(box[2]-width)//2, box[1]+(box[3]-height)//2, width, height)
            elif block["kind"] == "table":
                values = block["values"]
                if not values or any(len(row) != len(values[0]) for row in values):
                    raise ValueError("Table requires a nonempty rectangular source value array")
                shape = slide.shapes.add_table(len(values), len(values[0]), *box)
                for i, row in enumerate(values):
                    for j, value in enumerate(row):
                        cell = shape.table.cell(i, j)
                        cell.text = str(value)
                        if block.get("font_size"):
                            for paragraph in cell.text_frame.paragraphs:
                                for run in paragraph.runs:
                                    style_run(run, block["font_size"])
            elif block["kind"] == "chart":
                data = CategoryChartData()
                data.categories = block["categories"]
                for series in block["series"]:
                    if len(series["values"]) != len(block["categories"]):
                        raise ValueError("Chart category/value length mismatch")
                    data.add_series(series["name"], series["values"])
                types = {"bar": XL_CHART_TYPE.BAR_CLUSTERED, "column": XL_CHART_TYPE.COLUMN_CLUSTERED, "line": XL_CHART_TYPE.LINE}
                if block.get("chart_type", "column") not in types:
                    raise ValueError("Use an appropriate native chart API for this chart type; do not substitute a misleading chart")
                shape = slide.shapes.add_chart(types[block.get("chart_type", "column")], *box, data)
                if block.get("value_axis_title"):
                    shape.chart.value_axis.has_title = True
                    shape.chart.value_axis.axis_title.text_frame.text = block["value_axis_title"]
            else:
                raise ValueError(f"Unsupported block kind {block['kind']}; use an appropriate native Office API")
            occupied.add(shape.shape_id)
            if slot is not None and slot.shape_id != shape.shape_id:
                slot._element.getparent().remove(slot._element)
            objects.append({"kind":block["kind"],"shape_id":shape.shape_id,"bounds":shape_box(shape),"source":block["source"]})
        for ph in list(slide.placeholders):
            if ph.shape_id not in occupied and ph.has_text_frame:
                ph.text_frame.clear()
        if spec.get("citation"):
            if not spec.get("citation_bounds"):
                raise ValueError("Visible citation requires measured citation_bounds")
            citation = slide.shapes.add_textbox(*map(int, spec["citation_bounds"]))
            fill_text(citation, [spec["citation"]], spec.get("citation_size", 11))
        notes = spec.get("notes", "")
        if not notes:
            raise ValueError(f"Slide {number} needs substantive speaker notes")
        slide.notes_slide.notes_text_frame.text = notes + "\n\nSources:\n" + "\n".join(str(s) for s in spec["sources"])
        report["slides"].append({"slide":number,"layout":spec["layout"],"claim":spec.get("title"),"sources":spec["sources"],"seconds":spec.get("seconds"),"objects":objects})
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    prs.save(output)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("template")
    parser.add_argument("plan")
    parser.add_argument("output")
    parser.add_argument("--report", required=True)
    args = parser.parse_args()
    plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
    report = author(args.template, plan, args.output)
    Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"output":args.output,"slides":len(report['slides'])}))


if __name__ == "__main__":
    main()
