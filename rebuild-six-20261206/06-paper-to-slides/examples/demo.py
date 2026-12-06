"""Generate an explicitly synthetic input and run the public minimal interface."""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
import fitz
from pptx import Presentation

parser = argparse.ArgumentParser(); parser.add_argument('--out', required=True)
args = parser.parse_args(); root = Path(args.out).resolve(); root.mkdir(parents=True, exist_ok=True)
skill = Path(__file__).resolve().parents[1]
pdf = root / 'synthetic-demo.pdf'
doc = fitz.open(); page = doc.new_page()
quote = 'This synthetic study measured 12 mA at 300 K; other temperatures were not tested.'
page.insert_textbox(fitz.Rect(40, 40, 550, 220), 'SYNTHETIC INTERFACE EXAMPLE\n' + quote, fontsize=15)
doc.save(pdf); doc.close()
template = root / 'synthetic-template.pptx'; Presentation().save(template)
plan = {
    'case_id': 'synthetic-interface-demo',
    'source_sha256': hashlib.sha256(pdf.read_bytes()).hexdigest(),
    'constraints': {'exact_slides': 1, 'duration_seconds': 60, 'min_body_pt': 18},
    'evidence': [{'id': 'E1', 'page': 1, 'locator': 'Synthetic demonstration paragraph', 'quote': quote}],
    'slides': [{'id': 'scope', 'layout': 1, 'title': 'The synthetic measurement applies to 300 K', 'claim': quote, 'evidence': ['E1'], 'seconds': 60,
                'blocks': [{'type': 'text', 'items': ['Synthetic measurement: 12 mA at 300 K', 'Other temperatures were not tested'], 'evidence': ['E1']}],
                'notes': {'reading': 'Explain that 300 K is an experimental condition, not a conclusion about all temperatures.', 'boundary': 'This is synthetic input created only to demonstrate the interface.'}}]
}
plan_path = root / 'plan.json'; plan_path.write_text(json.dumps(plan), encoding='utf-8')
for script, arguments in [
    ('paper.py', ['extract', '--pdf', pdf, '--out', root / 'paper']),
    ('deck.py', ['inspect', '--template', template, '--out', root / 'template-map.json']),
    ('deck.py', ['build', '--plan', plan_path, '--paper-index', root / 'paper/paper-index.json', '--template', template, '--out', root / 'output'])
]:
    subprocess.run([sys.executable, str(skill / 'scripts' / script), *map(str, arguments)], check=True)
print(json.dumps({'kind': 'synthetic_interface_example_not_official', 'presentation': str(root / 'output/presentation.pptx'), 'result': str(root / 'output/result.json'), 'status': 'partial_pending_actual_office_render_and_visual_review'}))
