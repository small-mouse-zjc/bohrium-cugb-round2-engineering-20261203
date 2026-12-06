"""Inspect real papers and produce page-addressable evidence. No content inference."""
import argparse
import hashlib
import json
import re
from pathlib import Path
import fitz


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def extract(args):
    root = Path(args.out); root.mkdir(parents=True, exist_ok=True)
    doc = fitz.open(args.pdf)
    if doc.needs_pass:
        if not args.password or not doc.authenticate(args.password):
            raise ValueError('Encrypted PDF: provide an authorized password; no source claims extracted.')
    pages = []; assets = []; outline = []
    for number, page in enumerate(doc, 1):
        blocks = []
        for block in page.get_text('dict')['blocks']:
            if block['type'] != 0:
                continue
            lines = [''.join(s['text'] for s in line['spans']) for line in block['lines']]
            text = '\n'.join(lines).strip()
            if not text:
                continue
            rect = [round(float(x), 2) for x in block['bbox']]
            blocks.append({'text': text, 'bbox': rect})
            if re.match(r'^(?:\d+(?:\.\d+)*\s+|Abstract|Introduction|Methods|Results|Discussion|Limitations|Conclusion|摘要|引言|方法|结果|讨论|结论)', text, re.I):
                outline.append({'page': number, 'text': text[:200], 'bbox': rect})
        text = page.get_text(sort=True)
        scans = len(re.sub(r'\s', '', text)) < 40
        preview = root / f'page-{number:03d}.png'
        page.get_pixmap(matrix=fitz.Matrix(1, 1), alpha=False).save(preview)
        captions = [b for b in blocks if re.match(r'^(?:Fig(?:ure)?\.?|Table|图|表)\s*\d+', b['text'], re.I)]
        for j, image in enumerate(page.get_images(full=True), 1):
            item = doc.extract_image(image[0]); target = root / f'page-{number:03d}-image-{j}.{item["ext"]}'
            target.write_bytes(item['image'])
            assets.append({'page': number, 'path': str(target.resolve()), 'sha256': digest(target), 'xref': image[0], 'width': item['width'], 'height': item['height'], 'kind': 'embedded_image_unclassified'})
        pages.append({'page': number, 'width_pt': page.rect.width, 'height_pt': page.rect.height, 'text': text, 'blocks': blocks, 'caption_candidates': captions, 'preview': str(preview.resolve()), 'needs_ocr': scans})
    result = {'source': str(Path(args.pdf).resolve()), 'sha256': digest(args.pdf), 'metadata': doc.metadata, 'page_count': len(doc), 'outline_candidates': outline, 'pages': pages, 'assets': assets, 'status': 'needs_ocr' if any(p['needs_ocr'] for p in pages) else 'extracted', 'warning': 'Caption matches are candidates. Inspect page previews, including vector figures and multi-column reading order.'}
    save(root / 'paper-index.json', result)
    (root / 'paper-text.md').write_text('\n\n'.join(f'## PDF page {p["page"]}\n\n{p["text"]}' for p in pages), encoding='utf-8')
    print(json.dumps({'pages': len(pages), 'assets': len(assets), 'status': result['status']}))


def crop(args):
    doc = fitz.open(args.pdf); page = doc[args.page - 1]
    rect = fitz.Rect(args.bbox)
    if rect.is_empty or not page.rect.contains(rect):
        raise ValueError('Crop box must be positive and within the actual PDF page.')
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    page.get_pixmap(clip=rect, matrix=fitz.Matrix(args.dpi / 72, args.dpi / 72), alpha=False).save(args.out)
    save(str(args.out) + '.source.json', {'source': str(Path(args.pdf).resolve()), 'source_sha256': digest(args.pdf), 'page': args.page, 'bbox_pt': list(rect), 'label': args.label, 'kind': args.kind, 'dpi': args.dpi, 'artifact_sha256': digest(args.out), 'warning': 'Source figure crop; text, axes, legend and caveats must be visually verified.'})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); commands = parser.add_subparsers(dest='command', required=True)
    ex = commands.add_parser('extract'); ex.add_argument('--pdf', required=True); ex.add_argument('--out', required=True); ex.add_argument('--password'); ex.set_defaults(run=extract)
    cr = commands.add_parser('crop'); cr.add_argument('--pdf', required=True); cr.add_argument('--page', type=int, required=True); cr.add_argument('--bbox', nargs=4, type=float, required=True); cr.add_argument('--out', required=True); cr.add_argument('--label', required=True); cr.add_argument('--kind', choices=['data_figure', 'conceptual_diagram', 'table', 'equation'], required=True); cr.add_argument('--dpi', type=int, default=180); cr.set_defaults(run=crop)
    args = parser.parse_args(); args.run(args)
