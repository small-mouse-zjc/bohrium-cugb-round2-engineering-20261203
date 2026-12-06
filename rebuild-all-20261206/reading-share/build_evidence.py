"""Recreate the exact source excerpt and page image from the downloaded v7 PDF."""
import argparse,hashlib,json
from pathlib import Path
import pymupdf as fitz
ROOT=Path(__file__).parent
parser=argparse.ArgumentParser();parser.add_argument('--pdf',required=True);args=parser.parse_args();pdf=Path(args.pdf)
if not pdf.is_file():raise SystemExit('Download the v7 arXiv PDF and pass its local path with --pdf')
d=fitz.open(pdf)
d[5].get_pixmap(matrix=fitz.Matrix(1.7,1.7)).save(ROOT/'table1-page.png')
d[6].get_pixmap(matrix=fitz.Matrix(1.7,1.7)).save(ROOT/'section4-page.png')
def clip(page,upper,lower):
    lines=page.get_text('dict',sort=True)['blocks'];chosen=[]
    for block in lines:
        if block.get('type')!=0:continue
        for line in block['lines']:
            txt=''.join(span['text'] for span in line['spans'])
            if upper<=line['bbox'][1]<=lower:chosen.append((line['bbox'][1],line['bbox'][0],txt))
    return '\n'.join(s for _,_,s in sorted(chosen))
p6=d[5];p7=d[6]
text6=clip(p6,65,p6.rect.height-30)
text7=clip(p7,40,330)
excerpt='Vaswani et al., Attention Is All You Need, arXiv:1706.03762v7\nSource: https://arxiv.org/pdf/1706.03762\n\n[PDF page 6: Table 1 and Section 4]\n'+text6+'\n\n[PDF page 7: continuation of Section 4]\n'+text7
(ROOT/'source-excerpt.txt').write_text(excerpt,encoding='utf-8')
d[5].get_pixmap(matrix=fitz.Matrix(1.7,1.7)).save(ROOT/'table1-page.png')
(ROOT/'source.json').write_text(json.dumps({'title':'Attention Is All You Need','authors':'Ashish Vaswani et al.','source_url':'https://arxiv.org/pdf/1706.03762','version':'arXiv:1706.03762v7','pdf_sha256':hashlib.sha256(pdf.read_bytes()).hexdigest(),'pdf_pages':len(d),'used_pages':[6,7],'extractor':'PyMuPDF','excerpt_sha256':hashlib.sha256((ROOT/'source-excerpt.txt').read_bytes()).hexdigest()},indent=2),encoding='utf-8')
print(json.dumps({'excerpt_bytes':len(excerpt.encode('utf-8')),'pages':len(d)}))
if __name__=='__main__':pass
