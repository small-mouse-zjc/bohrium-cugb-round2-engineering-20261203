"""Source discovery, font selection, actual rendering and contract checks."""
import argparse
import base64
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def font_path(text='', preferred=None):
    from PIL import ImageFont
    candidates = ([preferred] if preferred else []) + [
        '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
        '/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc',
        '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc',
        'C:/Windows/Fonts/msyh.ttc', 'C:/Windows/Fonts/simhei.ttf',
        '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 'C:/Windows/Fonts/arial.ttf']
    if shutil.which('fc-match'):
        r = subprocess.run(['fc-match', '-f', '%{file}', 'sans:lang=' + ('zh' if any(ord(c) > 255 for c in text) else 'en')], capture_output=True, text=True)
        if r.returncode == 0 and r.stdout: candidates.insert(1, r.stdout)
    for p in candidates:
        if p and Path(p).is_file():
            try:
                ImageFont.truetype(str(p), 16)
                return str(p)
            except OSError: pass
    raise RuntimeError('No usable font. Inspect environment/resources.yaml and install a font covering the actual labels.')


def inspect(root, out):
    """Discovery only. Original pages remain authoritative."""
    import pymupdf
    root, out = Path(root), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    inventory = []
    files = [root] if root.is_file() else sorted(p for p in root.rglob('*') if p.is_file())
    for number, p in enumerate(files):
        item = {'path': str(p), 'sha256': digest(p), 'bytes': p.stat().st_size}
        dest = out / f'{number:03d}-{p.stem}'
        try:
            if p.suffix.lower() == '.pdf':
                dest.mkdir(exist_ok=True)
                doc = pymupdf.open(p)
                pages = []
                for i, page in enumerate(doc):
                    text = page.get_text(sort=True)
                    name = f'page-{i+1:03d}.txt'
                    (dest / name).write_text(text, encoding='utf-8')
                    pages.append({'page': i+1, 'text': str(dest / name), 'text_chars': len(text),
                                  'size_pt': list(page.rect), 'scan_possible': len(text.strip()) < 40,
                                  'image_count': len(page.get_images()), 'drawing_count': len(page.get_drawings())})
                item.update(pages=pages, metadata=doc.metadata)
                doc.close()
            elif p.suffix.lower() in {'.xlsx', '.xlsm'}:
                from openpyxl import load_workbook
                wb = load_workbook(p, read_only=True, data_only=False)
                item['sheets'] = [{'name': s.title, 'rows': s.max_row, 'columns': s.max_column,
                                   'preview': list(s.values)[:8]} for s in wb]
            elif p.suffix.lower() == '.pptx':
                from deck import inventory as slide_inventory
                item['presentation'] = slide_inventory(p)
            elif p.suffix.lower() in {'.txt', '.md', '.csv', '.tsv', '.json', '.yaml', '.yml'}:
                item['preview'] = p.read_text(encoding='utf-8-sig')[:24000]
            else:
                item['note'] = 'Binary source: inspect with its actual reader; not interpreted by discovery.'
        except Exception as exc:
            item['inspection_error'] = str(exc)
        inventory.append(item)
    write(out / 'inventory.json', inventory)
    print(json.dumps({'sources': len(inventory), 'inventory': str(out / 'inventory.json')}))


def page_image(source, page, out, clip=None, dpi=160):
    import pymupdf
    doc = pymupdf.open(source)
    target = Path(out); target.parent.mkdir(parents=True, exist_ok=True)
    p = doc[int(page)-1]
    rect = pymupdf.Rect(clip) if clip else p.rect
    p.get_pixmap(matrix=pymupdf.Matrix(dpi/72, dpi/72), clip=rect).save(target)
    write(target.with_suffix('.source.json'), {'source': str(source), 'sha256': digest(source),
          'page': int(page), 'clip_pt': list(rect), 'dpi': dpi})


def render(source, out, dpi=180):
    import pymupdf
    source, out = Path(source).resolve(), Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if source.suffix.lower() == '.pptx':
        if os.name == 'nt':
            command = """$ErrorActionPreference='Stop';$ProgressPreference='SilentlyContinue';$a=$null;$d=$null
try {$a=New-Object -ComObject PowerPoint.Application;$d=$a.Presentations.Open($env:RENDER_INPUT,0,0,0);$d.SaveAs($env:RENDER_PDF,32)} finally {if($d){$d.Close()};if($a){$a.Quit()}}
"""
            pdf = out / 'presentation.pdf'
            subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-EncodedCommand', base64.b64encode(command.encode('utf-16le')).decode()],
                           env=dict(os.environ, RENDER_INPUT=str(source), RENDER_PDF=str(pdf)), check=True, timeout=150, capture_output=True)
            renderer = 'Microsoft PowerPoint'
        else:
            office = shutil.which('libreoffice') or shutil.which('soffice')
            if not office: raise RuntimeError('No Office renderer; keep PPTX and mark export partial. Use the organizer renderer if available.')
            with tempfile.TemporaryDirectory() as profile:
                r = subprocess.run([office, '-env:UserInstallation='+Path(profile).as_uri(), '--headless', '--convert-to', 'pdf', '--outdir', str(out), str(source)], capture_output=True, timeout=150)
                if r.returncode: raise RuntimeError('Office export failed: '+r.stderr.decode(errors='replace')[-2000:])
            pdf = out / (source.stem+'.pdf'); renderer = 'LibreOffice'
    elif source.suffix.lower() == '.svg':
        # MuPDF interprets actual SVG; selectable text is preserved in the SVG source.
        pdf = out / (source.stem+'.pdf')
        svg = pymupdf.open(source); converted = svg.convert_to_pdf(); svg.close(); pdf.write_bytes(converted)
        renderer = 'MuPDF SVG'
    elif source.suffix.lower() == '.pdf':
        pdf = source; renderer = 'MuPDF'
    else: raise ValueError('Render accepts PPTX, SVG or PDF')
    document = pymupdf.open(pdf); pages = []
    for i, page in enumerate(document):
        png = out / f'page-{i+1:03d}.png'
        page.get_pixmap(matrix=pymupdf.Matrix(dpi/72, dpi/72)).save(png)
        pages.append({'number': i+1, 'png': str(png), 'text': page.get_text(), 'rect_pt': list(page.rect)})
    write(out / 'render.json', {'renderer': renderer, 'input': str(source), 'input_sha256': digest(source),
                               'pdf': str(pdf), 'pdf_sha256': digest(pdf), 'dpi': dpi, 'pages': pages,
                               'visual_review': 'pending: open actual page images; inspect clipping, fonts and source consistency'})
    print(json.dumps({'renderer': renderer, 'pages': len(pages), 'pdf': str(pdf)}))


def audit(case_file, result_file):
    case, result = read(case_file), read(result_file)
    errors = []
    if result.get('case_id') != case.get('case_id'): errors.append('case_id differs')
    contract = case.get('output_contract', {})
    if isinstance(contract, dict):
        required = contract.get('required', [])
        if not required and 'properties' not in contract:
            required = [k for k in contract if k not in {'description', 'notes', 'artifacts', 'optional'}]
        for field in required:
            if field not in result: errors.append('Missing original contract field: '+field)
    for field in ('status', 'sources', 'uncertainty', 'change_history'):
        if field not in result: errors.append('Missing evidence/status field: '+field)
    artifacts = result.get('artifacts', [])
    if isinstance(artifacts, dict): artifacts = list(artifacts.values())
    for a in artifacts:
        path = a.get('path') if isinstance(a, dict) else a
        if not path: continue
        p = Path(path)
        if not p.is_absolute(): p = Path(result_file).parent / p
        if not p.is_file(): errors.append('Missing artifact: '+str(p))
        elif isinstance(a, dict) and a.get('sha256') and digest(p) != a['sha256']: errors.append('Artifact hash mismatch: '+str(p))
    report = {'valid_structural_subset': not errors, 'errors': errors,
              'limit': 'Does not certify scientific correctness or every JSON schema feature. Read the original output_contract.'}
    write(Path(result_file).with_name('contract-audit.json'), report)
    print(json.dumps(report)); return not errors


if __name__ == '__main__':
    p = argparse.ArgumentParser(); sub = p.add_subparsers(dest='cmd', required=True)
    q = sub.add_parser('inspect'); q.add_argument('--input', required=True); q.add_argument('--out', required=True)
    q = sub.add_parser('page'); q.add_argument('--input', required=True); q.add_argument('--page', type=int, required=True); q.add_argument('--clip', type=float, nargs=4); q.add_argument('--out', required=True)
    q = sub.add_parser('render'); q.add_argument('--input', required=True); q.add_argument('--out', required=True); q.add_argument('--dpi', type=int, default=180)
    q = sub.add_parser('audit'); q.add_argument('--case', required=True); q.add_argument('--result', required=True)
    a = p.parse_args()
    if a.cmd == 'inspect': inspect(a.input, a.out)
    elif a.cmd == 'page': page_image(a.input, a.page, a.out, a.clip)
    elif a.cmd == 'render': render(a.input, a.out, a.dpi)
    elif not audit(a.case, a.result): raise SystemExit(1)
