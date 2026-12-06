"""Render actual exported PDFs and create all-page contact sheets."""
import json
import sys
from pathlib import Path
import pymupdf as fitz
from PIL import Image, ImageDraw

root = Path(sys.argv[1])
reports = []
for pdf in sorted(root.glob("*.pdf")):
    doc = fitz.open(pdf)
    rows = []
    page_reports = []
    for index, page in enumerate(doc):
        scale = 1080 / page.rect.width
        path = root / f"{pdf.stem}-{index+1:02}.png"
        page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False).save(path)
        image = Image.open(path).convert("RGB")
        row = Image.new("RGB", (1080, image.height+30), "#dddddd")
        row.paste(image, (0,30))
        ImageDraw.Draw(row).text((12,8), f"{pdf.name} / page {index+1}", fill="black")
        rows.append(row)
        page_reports.append({"page": index+1, "text": page.get_text(), "size": list(page.rect), "image_count": len(page.get_images()), "png": str(path)})
    sheet = Image.new("RGB", (1080, sum(row.height for row in rows)), "white")
    top = 0
    for row in rows:
        sheet.paste(row, (0,top))
        top += row.height
    sheet.save(root / f"{pdf.stem}-contact.png")
    reports.append({"pdf": str(pdf), "page_count": len(doc), "pages": page_reports})
(root / "actual-render-report.json").write_text(json.dumps(reports, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({"pdfs":len(reports),"pages":sum(r['page_count'] for r in reports)}))
