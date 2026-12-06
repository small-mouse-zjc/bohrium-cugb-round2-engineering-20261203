"""Synthetic end-to-end checks; no official task inputs or expected answers."""
import copy
import importlib.util
import json
import subprocess
import sys
import zipfile
from pathlib import Path
import fitz
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt

REBUILD = Path(__file__).resolve().parents[1]
SKILL = REBUILD / '06-paper-to-slides'
ROOT = Path(sys.argv[1]).resolve(); ROOT.mkdir(parents=True, exist_ok=True)
assertions = []


def check(value, message):
    if not value:
        raise AssertionError(message)
    assertions.append(message)


def save(name, value):
    path = ROOT / name
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding='utf-8')
    return path


def command(script, *args):
    process = subprocess.run([sys.executable, str(SKILL / 'scripts' / script), *map(str, args)], capture_output=True, text=True)
    if process.returncode:
        raise RuntimeError(process.stdout + process.stderr)
    return process.stdout


paper = ROOT / 'synthetic-paper.pdf'
doc = fitz.open()
texts = [
    'SYNTHETIC METHOD STUDY\n1 Introduction\nThe study asks whether catalyst loading changes response under fixed temperature.\nThis synthetic example is not a formal challenge case.',
    '2 Methods and Results\nFigure 1: Response at 300 K.\nAt 300 K, loading A gives 12 mA and loading B gives 18 mA.\nBoth conditions use n=4 independent specimens.\nThe figure is experimental data in this synthetic example.',
    '3 Discussion and Limitations\nThe response difference is observed only at 300 K.\nGeneralization to other temperatures was not tested.\nTable 1: A 12 mA; B 18 mA; n=4 per group.'
]
for n, text in enumerate(texts, 1):
    page = doc.new_page(width=600, height=700)
    page.insert_textbox(fitz.Rect(35, 35, 565, 210), text, fontsize=15)
    if n == 2:
        page.draw_line((80, 500), (520, 500)); page.draw_line((80, 500), (80, 260))
        page.draw_rect(fitz.Rect(160, 380, 240, 500), fill=(0.15, 0.35, 0.6))
        page.draw_rect(fitz.Rect(340, 320, 420, 500), fill=(0.15, 0.35, 0.6))
        page.insert_text((155, 530), 'A: 12 mA', fontsize=16)
        page.insert_text((335, 530), 'B: 18 mA', fontsize=16)
        page.insert_text((100, 245), 'Figure 1 - response at 300 K', fontsize=16)
doc.save(paper); doc.close()
command('paper.py', 'extract', '--pdf', paper, '--out', ROOT / 'paper')
index_path = ROOT / 'paper/paper-index.json'; index = json.loads(index_path.read_text(encoding='utf-8'))
check(index['page_count'] == 3, 'Full synthetic paper extracted')
check('Generalization' in index['pages'][2]['text'], 'Discussion beyond abstract retained')
check(all(Path(p['preview']).is_file() for p in index['pages']), 'Actual PDF previews generated')
crop = ROOT / 'figure1.png'
command('paper.py', 'crop', '--pdf', paper, '--page', 2, '--bbox', 60, 220, 550, 555, '--label', 'Figure 1', '--kind', 'data_figure', '--out', crop)
check(crop.is_file() and Path(str(crop) + '.source.json').is_file(), 'Actual vector figure crop and provenance generated')

evidence = [
    {'id': 'E1', 'page': 1, 'locator': 'Introduction', 'quote': 'The study asks whether catalyst loading changes response under fixed temperature.'},
    {'id': 'E2', 'page': 2, 'locator': 'Results, Figure 1', 'quote': 'At 300 K, loading A gives 12 mA and loading B gives 18 mA.'},
    {'id': 'E3', 'page': 3, 'locator': 'Discussion and Limitations', 'quote': 'Generalization to other temperatures was not tested.'}
]
case = save('case.json', {'case_id': 'synthetic-six-only', 'output_contract': {'required': ['case_id', 'artifacts', 'evidence_mapping', 'render_record']}})
base_plan = {
    'case_id': 'synthetic-six-only', 'source_sha256': index['sha256'],
    'constraints': {'exact_slides': 4, 'duration_seconds': 240, 'min_body_pt': 17},
    'contract_result': {'evidence_mapping': 'page-evidence.json', 'render_record': 'render-report.json'},
    'evidence': evidence, 'slides': [
        {'id': 'question', 'layout': 1, 'title': 'Does loading change response at fixed temperature?', 'claim': 'The study examines loading under controlled temperature.', 'evidence': ['E1'], 'seconds': 40, 'blocks': [{'type': 'text', 'items': ['Question: catalyst loading and response', 'Condition: fixed temperature'], 'evidence': ['E1']}], 'notes': {'context': 'Distinguish the manipulated loading from the fixed condition.', 'transition': 'Then inspect the primary result.'}},
        {'id': 'figure', 'layout': 1, 'title': 'B gives 18 mA and A gives 12 mA at 300 K', 'claim': 'The observed difference applies to 300 K.', 'evidence': ['E2'], 'seconds': 80, 'blocks': [{'type': 'image', 'path': str(crop), 'kind': 'data_figure', 'caption': 'Figure 1 - 300 K; n=4 per group', 'evidence': ['E2']}], 'notes': {'reading': 'Identify each bar and preserve the mA unit.', 'boundary': 'No inference about other temperatures.', 'transition': 'Compare the exact values.'}},
        {'id': 'numbers', 'layout': 1, 'title': 'The exact values remain editable with their units', 'claim': 'The recorded values are 12 mA and 18 mA.', 'evidence': ['E2'], 'seconds': 60, 'blocks': [{'type': 'table', 'columns': ['Loading', 'Response (mA)'], 'rows': [['A', 12], ['B', 18]], 'evidence': ['E2']}, {'type': 'chart', 'categories': ['A', 'B'], 'series': [{'name': 'Response at 300 K', 'values': [12, 18]}], 'unit': 'mA', 'chart_type': 'column', 'data_origin': 'source_values', 'evidence': ['E2']}], 'notes': {'question': 'The native chart uses the same source values as the table.', 'boundary': 'The chart contains no invented uncertainty bars.'}},
        {'id': 'limits', 'template_slide': 1, 'title': 'Temperature generalization remains untested', 'claim': 'The paper does not test other temperatures.', 'evidence': ['E3'], 'seconds': 60, 'blocks': [{'type': 'text', 'items': ['Observed scope: 300 K', 'Other temperatures were not tested'], 'evidence': ['E3']}], 'notes': {'boundary': 'This is an explicit limitation, not a negative result at other temperatures.', 'transition': 'Return to the original question with its stated scope.'}}
    ]}

for label, width, color, font in [('wide', 13.333, '153A63', 'Arial'), ('classic', 10, '7D2828', 'Georgia')]:
    prs = Presentation(); prs.slide_width = Inches(width); prs.slide_height = Inches(7.5)
    layout = prs.slide_layouts[1]
    title = layout.placeholders[0]; title.left = Inches(0.65); title.top = Inches(0.35); title.width = Inches(width - 1.3); title.height = Inches(0.95)
    body = layout.placeholders[1]; body.left = Inches(0.65); body.top = Inches(1.6); body.width = Inches(width - 1.3); body.height = Inches(5.1)
    for shape, size in [(title, 29), (body, 23)]:
        shape.text = 'TEMPLATE SAMPLE CONTENT'
        for paragraph in shape.text_frame.paragraphs:
            paragraph.font.size = Pt(size)
            paragraph.font.name = font
            paragraph.font.color.rgb = RGBColor.from_string(color)
    sample = prs.slides.add_slide(layout); sample.shapes.title.text = 'STALE TEMPLATE TITLE'
    logo = sample.shapes.add_textbox(Inches(width - 2), Inches(7), Inches(1.6), Inches(0.3)); logo.text = f'LAB-{label}'
    template = ROOT / f'template-{label}.pptx'; prs.save(template)
    command('deck.py', 'inspect', '--template', template, '--out', ROOT / f'template-{label}.json')
    plan = copy.deepcopy(base_plan)
    if label == 'classic':
        plan['slides'][0]['title'] = 'Loading and response at fixed temperature'
    plan_path = save(f'plan-{label}.json', plan)
    out = ROOT / label
    command('deck.py', 'build', '--plan', plan_path, '--paper-index', index_path, '--template', template, '--case', case, '--out', out)
    result = json.loads((out / 'result.json').read_text(encoding='utf-8')); built = Presentation(out / 'presentation.pptx')
    check(len(built.slides) == 4, f'{label}: exact slide count')
    check(built.slide_width == Inches(width), f'{label}: actual template width preserved')
    check(built.slide_height == Inches(7.5), f'{label}: actual template height preserved')
    check(result['case_id'] == 'synthetic-six-only', f'{label}: original case identifier retained')
    check(not result['validation']['output_contract_missing'], f'{label}: original required contract fields present')
    check(result['status'] == 'partial', f'{label}: no false completion before render review')
    check(all(s.notes_slide.notes_text_frame.text for s in built.slides), f'{label}: every slide has actual speaker notes')
    check('verbatim:' in built.slides[1].notes_slide.notes_text_frame.text, f'{label}: evidence retained in native notes')
    tables = [s.table for sl in built.slides for s in sl.shapes if s.has_table]
    charts = [s.chart for sl in built.slides for s in sl.shapes if s.has_chart]
    check(len(tables) == 1 and tables[0].cell(1, 1).text == '12', f'{label}: editable source-valued table')
    check(len(charts) == 1 and list(charts[0].series[0].values) == [12, 18], f'{label}: native chart with exact source values')
    check(any(s.text == f'LAB-{label}' for s in built.slides[-1].shapes if s.has_text_frame), f'{label}: sample-slide branding preserved')
    check(all('STALE TEMPLATE TITLE' not in s.text for sl in built.slides for s in sl.shapes if s.has_text_frame), f'{label}: stale title replaced')
    title_p = built.slides[0].shapes.title.text_frame.paragraphs[0]
    check(title_p.font.name == font and str(title_p.font.color.rgb) == color, f'{label}: actual layout font and text color inherited')
    body_p = [s for s in built.slides[0].shapes if s.has_text_frame and 'Question:' in s.text][0].text_frame.paragraphs[0]
    check(body_p.font.name == font and str(body_p.font.color.rgb) == color, f'{label}: body template style preserved in native text')
    with zipfile.ZipFile(out / 'presentation.pptx') as package:
        check(any('embeddings/' in name for name in package.namelist()), f'{label}: chart workbook embedded')
        check(any('slideMasters/' in name for name in package.namelist()), f'{label}: native master parts present')

spec = importlib.util.spec_from_file_location('sixdeck', SKILL / 'scripts/deck.py'); module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
mutations = [
    ('wrong source hash', lambda p: p.update(source_sha256='incorrect')),
    ('fabricated quote', lambda p: p['evidence'][0].update(quote='A conclusion that is absent from the actual source')),
    ('invalid page', lambda p: p['evidence'][0].update(page=99)),
    ('wrong slide count', lambda p: p['constraints'].update(exact_slides=5)),
    ('wrong total time', lambda p: p['constraints'].update(duration_seconds=300)),
    ('unknown evidence', lambda p: p['slides'][0].update(evidence=['ABSENT'])),
    ('unattributed claim', lambda p: p['slides'][0].update(evidence=[])),
    ('guessed data', lambda p: p['slides'][2]['blocks'][1].update(data_origin='guessed')),
    ('unclassified image', lambda p: p['slides'][1]['blocks'][0].update(kind='unknown'))
]
for label, mutate in mutations:
    plan = copy.deepcopy(base_plan); mutate(plan)
    try:
        module.verify(plan, index)
    except ValueError:
        check(True, f'Rejects {label}')
    else:
        raise AssertionError(f'Accepted {label}')
try:
    module.choose_size(['Unacceptably long text ' * 100], [0, 0, int(Inches(1)), int(Inches(0.2))], 24, 18)
except ValueError:
    check(True, 'Rejects unreadable overcrowding instead of shrinking indefinitely')
save('test-report.json', {'kind': 'synthetic_self_test_not_official', 'passed': len(assertions), 'assertions': assertions})
print(json.dumps({'passed': len(assertions), 'kind': 'synthetic_self_test_not_official'}))
