"""Review exports for page count and retained source values; make a contact sheet."""
import json
import sys
from pathlib import Path
import fitz
from PIL import Image, ImageDraw

root = Path(sys.argv[1]); thumbs = []; checks = []
for label in ('wide', 'classic'):
    directory = root / label
    doc = fitz.open(directory / 'presentation.pdf')
    assert len(doc) == 4, 'Office export dropped slides'
    text = '\n'.join(page.get_text() for page in doc)
    assert all(term in text for term in ['12', '18', 'mA', '300 K']), 'Office export lost scientific values'
    report = json.loads((directory / 'render-report.json').read_text(encoding='utf-8'))
    assert not any(p['out_of_page_text_boxes'] for p in report['pages']), 'Off-page text'
    checks.append({'template': label, 'pages': len(doc), 'source_values_present': True, 'off_page_text': False})
    for i in range(1, 5):
        im = Image.open(directory / f'slide-{i:03d}.png').convert('RGB')
        im.thumbnail((720, 520))
        thumb = Image.new('RGB', (760, 570), '#e5e7eb')
        thumb.paste(im, ((760-im.width)//2, 35))
        ImageDraw.Draw(thumb).text((15, 10), f'{label}: slide {i}', fill='black')
        thumbs.append(thumb)
sheet = Image.new('RGB', (1520, 2280), 'white')
for i, im in enumerate(thumbs):
    sheet.paste(im, ((i//4)*760, (i%4)*570))
sheet.save(root / 'contact-sheet.png')
(root / 'actual-render-checks.json').write_text(json.dumps(checks, indent=2), encoding='utf-8')
print(json.dumps({'rendered_slides_verified': 8, 'templates': 2, 'numeric_source_values_preserved': True, 'contact_sheet': 'contact-sheet.png'}))
