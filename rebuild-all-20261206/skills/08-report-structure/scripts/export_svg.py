"""Render an editable SVG without replacing its source representation."""
import argparse
import json
from pathlib import Path
import fitz

def main():
    p=argparse.ArgumentParser();p.add_argument('--svg',required=True);p.add_argument('--out',required=True);p.add_argument('--dpi',type=int,default=300);a=p.parse_args()
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    src=Path(a.svg);pdf=out/(src.stem+'.pdf');png=out/(src.stem+'.png')
    svg=fitz.open(src)
    pdf.write_bytes(svg.convert_to_pdf())
    doc=fitz.open(pdf)
    doc[0].get_pixmap(matrix=fitz.Matrix(a.dpi/72,a.dpi/72),alpha=False).save(png)
    if len(doc)!=1 or not doc[0].get_text().strip():raise ValueError('Rendered PDF missing text; inspect font and renderer')
    report={'svg':str(src.resolve()),'pdf':str(pdf.resolve()),'png':str(png.resolve()),'pages':len(doc),'text_present':True,'dpi':a.dpi}
    (out/'export-check.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report))
if __name__=='__main__':main()
