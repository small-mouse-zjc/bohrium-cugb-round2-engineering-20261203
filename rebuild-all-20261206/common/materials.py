"""Inspect real source files; never infer content from a filename."""
import argparse, hashlib, json, zipfile
from pathlib import Path

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def inspect(root, out):
    root=Path(root).resolve(); out=Path(out); out.mkdir(parents=True,exist_ok=True)
    report=[]
    for p in sorted(root.rglob('*')):
        if not p.is_file() or p.is_symlink() or out.resolve() in p.resolve().parents: continue
        if p.stat().st_size>50*1024*1024:
            report.append({'file':str(p),'relative':p.relative_to(root).as_posix(),'bytes':p.stat().st_size,'error':'Source too large for automatic extraction; inspect it explicitly.'});continue
        item={'file':str(p),'relative':p.relative_to(root).as_posix(),'sha256':sha(p),'bytes':p.stat().st_size}
        try:
            if p.suffix.lower()=='.pdf':
                import pymupdf as fitz
                d=fitz.open(p); pages=[]
                for i,page in enumerate(d):
                    text=page.get_text(sort=True)
                    name=f'{p.stem}-{sha(p)[:8]}-p{i+1:03d}'
                    (out/(name+'.txt')).write_text(text,encoding='utf-8')
                    page.get_pixmap(matrix=fitz.Matrix(1.25,1.25)).save(out/(name+'.png'))
                    pages.append({'page':i+1,'text':name+'.txt','preview':name+'.png','characters':len(text),'needs_ocr':len(text.strip())<40})
                item['pages']=pages
            elif p.suffix.lower()=='.pptx':
                from slides import inspect_deck
                item['presentation']=inspect_deck(p)
            elif p.suffix.lower() in {'.txt','.md','.json','.csv','.tsv','.yaml','.yml'}:
                text=p.read_text(encoding='utf-8-sig');name=f'{p.stem}-{sha(p)[:8]}.txt';(out/name).write_text(text,encoding='utf-8');item['text_file']=name;item['characters']=len(text)
            elif p.suffix.lower()=='.docx':
                from lxml import etree
                with zipfile.ZipFile(p) as z:
                    doc=etree.fromstring(z.read('word/document.xml'))
                    text='\n'.join(doc.xpath('//*[local-name()="t"]/text()'));name=f'{p.stem}-{sha(p)[:8]}.txt';(out/name).write_text(text,encoding='utf-8');item['text_file']=name;item['characters']=len(text)
            elif p.suffix.lower() in {'.xlsx','.xlsm'}:
                import openpyxl
                wb=openpyxl.load_workbook(p,data_only=False,read_only=True)
                item['sheets']={s.title:list(s.values) for s in wb}
            else: item['note']='Binary source: open with its native tool and record its locator.'
        except Exception as e: item['error']=str(e)
        report.append(item)
    (out/'inventory.json').write_text(json.dumps(report,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
    print(json.dumps({'files':len(report),'errors':sum('error' in x for x in report)}))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--input',required=True);p.add_argument('--out',required=True);a=p.parse_args();inspect(a.input,a.out)
