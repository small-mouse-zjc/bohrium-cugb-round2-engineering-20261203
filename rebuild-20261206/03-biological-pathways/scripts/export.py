#!/usr/bin/env python3
"""Actual document conversion and all-page previews; never synthesizes a preview."""
import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
import pymupdf as fitz

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("source")
parser.add_argument("--out", required=True)
parser.add_argument("--office", help="Actual LibreOffice/soffice executable; auto-detected if omitted")
parser.add_argument("--width", type=int, default=1600)
args = parser.parse_args()
source, output = Path(args.source).resolve(), Path(args.out).resolve()
output.mkdir(parents=True, exist_ok=True)
report = {"source": str(source), "status": "started", "pages": []}
report_path = output / (source.stem+"-export.json")
try:
    pdf = output / (source.stem+".pdf")
    if source.suffix.lower() == ".pptx":
        executable = args.office or shutil.which("libreoffice") or shutil.which("soffice")
        if not executable:
            raise RuntimeError("No actual Office exporter found; editable source retained")
        report["office_version"] = subprocess.run([executable,"--version"], capture_output=True, text=True, timeout=25).stdout.strip()
        if pdf.exists():
            pdf.unlink()
        with tempfile.TemporaryDirectory(prefix='scientific-office-') as profile:
            command = [executable, "-env:UserInstallation="+Path(profile).as_uri(), "--headless", "--convert-to", "pdf", "--outdir", str(output), str(source)]
            process = subprocess.run(command, capture_output=True, text=True, timeout=160)
        report.update({"command":command,"returncode":process.returncode,"stdout":process.stdout,"stderr":process.stderr})
        if process.returncode or not pdf.exists():
            raise RuntimeError("Office export failed; see actual stdout/stderr")
    elif source.suffix.lower() == ".svg":
        svg_doc = fitz.open(source)
        pdf.write_bytes(svg_doc.convert_to_pdf())
        report["converter"] = "PyMuPDF actual SVG interpreter; inspect endpoint/font fidelity"
    elif source.suffix.lower() == ".pdf":
        pdf = source
    else:
        raise ValueError("Unsupported source; expected PPTX, SVG or actual PDF")
    document = fitz.open(pdf)
    if not len(document):
        raise RuntimeError("Exported PDF is empty")
    for index, page in enumerate(document):
        preview = output / f"{source.stem}-{index+1:03}.png"
        scale = args.width / page.rect.width
        page.get_pixmap(matrix=fitz.Matrix(scale,scale), alpha=False).save(preview)
        report["pages"].append({"page":index+1,"png":str(preview),"text":page.get_text(),"pdf_size_pt":list(page.rect)})
    report.update({"status":"rendered_needs_visual_review","pdf":str(pdf),"page_count":len(document),"pymupdf_version":fitz.VersionBind})
except Exception as error:
    report.update({"status":"failed","error":str(error)})
    raise
finally:
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({"report":str(report_path),"status":report['status'],"pages":len(report['pages'])}))
