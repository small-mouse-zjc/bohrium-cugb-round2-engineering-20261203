"""Use an actual Office renderer and inspectable PDF/PNG exports."""
import argparse
import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
import fitz


def run(args):
    root = Path(args.out).resolve(); root.mkdir(parents=True, exist_ok=True)
    renderer = args.soffice or shutil.which('soffice') or shutil.which('libreoffice')
    if not renderer:
        raise RuntimeError('No Office renderer found. Preserve editable PPTX and report render_unavailable; do not produce a fake preview.')
    # Short temporary paths also avoid Windows Office silent failures on long paths.
    with tempfile.TemporaryDirectory(prefix='paperppt-') as tmp:
        tmp = Path(tmp); source = tmp / 'deck.pptx'; shutil.copy2(args.pptx, source)
        command = [renderer, '-env:UserInstallation=' + (tmp / 'profile').as_uri(), '--headless', '--convert-to', 'pdf', '--outdir', str(tmp), str(source)]
        start = time.monotonic(); process = subprocess.run(command, capture_output=True, text=True, timeout=args.timeout, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        pdf = tmp / 'deck.pdf'
        if process.returncode != 0 or not pdf.is_file() or pdf.stat().st_size == 0:
            raise RuntimeError('Actual Office PDF export failed: ' + process.stdout + process.stderr)
        target = root / 'presentation.pdf'; shutil.copy2(pdf, target)
    doc = fitz.open(target); pages = []
    for i, page in enumerate(doc, 1):
        png = root / f'slide-{i:03d}.png'
        page.get_pixmap(matrix=fitz.Matrix(args.scale, args.scale), alpha=False).save(png)
        outside = [list(fitz.Rect(block[:4])) for block in page.get_text('blocks') if not (page.rect + (-1, -1, 1, 1)).contains(fitz.Rect(block[:4]))]
        pages.append({'page': i, 'png': str(png), 'text': page.get_text(), 'out_of_page_text_boxes': outside})
    report = {'renderer': str(renderer), 'command': command, 'return_code': process.returncode, 'seconds': round(time.monotonic() - start, 2), 'page_count': len(doc), 'pages': pages, 'review': 'pending_visual_review'}
    (root / 'render-report.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    result_path = Path(args.result) if args.result else root / 'result.json'
    if result_path.is_file():
        result = json.loads(result_path.read_text(encoding='utf-8-sig'))
        result.setdefault('artifacts', {}).update(pdf=str(target), previews=[p['png'] for p in pages], render_report=str(root / 'render-report.json'))
        result.setdefault('validation', {})['actual_office_render'] = 'exported_pending_visual_review'
        result_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding='utf-8')
    print(json.dumps({'actual_pdf_pages': len(doc), 'seconds': report['seconds'], 'visual_review': 'pending'}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--pptx', required=True); parser.add_argument('--out', required=True); parser.add_argument('--result'); parser.add_argument('--soffice'); parser.add_argument('--timeout', type=int, default=120); parser.add_argument('--scale', type=float, default=1.2)
    run(parser.parse_args())
