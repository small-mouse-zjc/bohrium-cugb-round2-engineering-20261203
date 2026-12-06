"""Evidence-linked native PPTX construction from an inspected real template."""
import argparse
import copy
import hashlib
import json
import math
import re
import unicodedata
import zipfile
from pathlib import Path
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.shapes import MSO_SHAPE_TYPE, PP_PLACEHOLDER
from pptx.enum.text import MSO_ANCHOR
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Pt
from lxml import etree


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def save(path, value):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding='utf-8')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def box(shape):
    return [int(shape.left), int(shape.top), int(shape.width), int(shape.height)]


def text_style(shape):
    sizes = []; fonts = []
    if shape.has_text_frame:
        for p in shape.text_frame.paragraphs:
            if p.font.size:
                sizes.append(p.font.size.pt)
            if p.font.name:
                fonts.append(p.font.name)
            for run in p.runs:
                if run.font.size:
                    sizes.append(run.font.size.pt)
                if run.font.name:
                    fonts.append(run.font.name)
    return {'font_sizes_pt': sorted(set(sizes)), 'font_names': sorted(set(fonts))}


def describe(shape):
    value = {'id': shape.shape_id, 'name': shape.name, 'box_emu': box(shape), 'text': shape.text if shape.has_text_frame else '', **text_style(shape)}
    if shape.is_placeholder:
        value.update(placeholder_idx=shape.placeholder_format.idx, placeholder_type=str(shape.placeholder_format.type))
    return value


def inspect(args):
    prs = Presentation(args.template)
    themes = []
    with zipfile.ZipFile(args.template) as package:
        for name in package.namelist():
            if re.match(r'ppt/theme/theme\d+\.xml$', name):
                root = etree.fromstring(package.read(name))
                ns = {'a': 'http://schemas.openxmlformats.org/drawingml/2006/main'}
                themes.append({'part': name, 'colors': {etree.QName(n).localname: n[0].get('val', n[0].get('lastClr')) for n in root.findall('.//a:clrScheme/*', ns) if len(n)}, 'fonts': [n.get('typeface') for n in root.findall('.//a:fontScheme//a:latin', ns)]})
    save(args.out, {'template': str(Path(args.template).resolve()), 'sha256': sha(args.template), 'width_emu': prs.slide_width, 'height_emu': prs.slide_height, 'layouts': [{'index': i, 'name': layout.name, 'placeholders': [describe(s) for s in layout.placeholders]} for i, layout in enumerate(prs.slide_layouts)], 'slides': [{'number': i, 'layout': s.slide_layout.name, 'shapes': [describe(sh) for sh in s.shapes]} for i, s in enumerate(prs.slides, 1)], 'themes': themes})
    print(json.dumps({'layouts': len(prs.slide_layouts), 'sample_slides': len(prs.slides), 'width_emu': prs.slide_width, 'height_emu': prs.slide_height}))


def required_fields(contract):
    if isinstance(contract, list):
        return [x if isinstance(x, str) else x.get('name') for x in contract if isinstance(x, (str, dict))]
    if isinstance(contract, dict):
        for key in ('required', 'required_fields', 'fields'):
            if isinstance(contract.get(key), list):
                return required_fields(contract[key])
        if isinstance(contract.get('properties'), dict):
            return list(contract['properties'])
    return []


def normalize(s):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', str(s))).casefold()


def verify(plan, index):
    evidence = {e['id']: e for e in plan['evidence']}
    if len(evidence) != len(plan['evidence']):
        raise ValueError('Evidence identifiers must be unique.')
    if plan.get('source_sha256') and plan['source_sha256'] != index['sha256']:
        raise ValueError('Paper changed after evidence extraction.')
    for item in evidence.values():
        page = int(item['page'])
        if not 1 <= page <= index['page_count']:
            raise ValueError(f'Invalid evidence page: {item["id"]}')
        if not item.get('locator') or not item.get('quote'):
            raise ValueError('Evidence needs an explicit source locator and verbatim supporting text.')
        actual = index['pages'][page - 1]['text']
        if normalize(item['quote']) not in normalize(actual):
            if not item.get('visual_verification') or not index['pages'][page - 1]['needs_ocr']:
                raise ValueError(f'Unsupported evidence quote: {item["id"]}')
    limits = plan.get('constraints', {}); slides = plan['slides']
    if limits.get('exact_slides') is not None and len(slides) != int(limits['exact_slides']):
        raise ValueError('Slide count differs from the case exact requirement.')
    if limits.get('max_slides') is not None and len(slides) > int(limits['max_slides']):
        raise ValueError('Slide count exceeds the case limit.')
    if limits.get('duration_seconds') is not None and abs(sum(s.get('seconds', 0) for s in slides) - limits['duration_seconds']) > 1:
        raise ValueError('Per-slide speaking times must equal the requested duration.')
    for slide in slides:
        if not slide.get('title') or not slide.get('notes'):
            raise ValueError('Every slide needs a title and distinct speaker notes.')
        if slide.get('claim') and not slide.get('evidence'):
            raise ValueError('A slide claim needs evidence.')
        refs = slide.get('evidence', []) + [e for block in slide.get('blocks', []) for e in block.get('evidence', [])]
        if any(e not in evidence for e in refs):
            raise ValueError('Unknown evidence reference.')
        for block in slide.get('blocks', []):
            if block['type'] in ('chart', 'table', 'image') and not block.get('evidence'):
                raise ValueError('Evidence-bearing objects need an explicit reference.')
            if block['type'] == 'chart' and block.get('data_origin') != 'source_values':
                raise ValueError('Charts require exact source values; crop figures when values are unavailable.')
            if block['type'] == 'image' and block.get('kind') not in ('data_figure', 'conceptual_diagram', 'table', 'equation'):
                raise ValueError('Classify evidence images to keep conceptual illustrations distinct from data.')
    return evidence


def clone_slide(prs, source):
    slide = prs.slides.add_slide(source.slide_layout)
    for shape in list(slide.shapes):
        shape._element.getparent().remove(shape._element)
    mapping = {}
    for rel in source.part.rels.values():
        if rel.reltype.endswith(('/slideLayout', '/notesSlide')):
            continue
        mapping[rel.rId] = slide.part.rels.get_or_add_ext_rel(rel.reltype, rel.target_ref) if rel.is_external else slide.part.rels.get_or_add(rel.reltype, rel.target_part)
    for shape in source.shapes:
        element = copy.deepcopy(shape._element)
        for node in element.iter():
            for attr in list(node.attrib):
                if attr.startswith('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}') and node.attrib[attr] in mapping:
                    node.attrib[attr] = mapping[node.attrib[attr]]
        slide.shapes._spTree.insert_element_before(element, 'p:extLst')
    if source._element.cSld.bg is not None:
        slide._element.cSld.insert(0, copy.deepcopy(source._element.cSld.bg))
    return slide


def body_placeholders(slide):
    excluded = {PP_PLACEHOLDER.TITLE, PP_PLACEHOLDER.CENTER_TITLE, PP_PLACEHOLDER.DATE, PP_PLACEHOLDER.FOOTER, PP_PLACEHOLDER.SLIDE_NUMBER}
    return [p for p in slide.placeholders if p.placeholder_format.type not in excluded and p.width > 0 and p.height > 0]


def inherited_style(shape):
    style = {}
    if shape.has_text_frame:
        for p in shape.text_frame.paragraphs:
            for font in [r.font for r in p.runs] + [p.font]:
                if font.size is not None:
                    style.setdefault('size', font.size.pt)
                if font.name:
                    style.setdefault('name', font.name)
                if font.bold is not None:
                    style.setdefault('bold', font.bold)
                try:
                    if font.color.rgb is not None:
                        style.setdefault('color', font.color.rgb)
                except (AttributeError, TypeError):
                    pass
    if shape.is_placeholder:
        part = shape.part
        parent = getattr(part, 'slide', None) or getattr(part, 'slide_layout', None)
        layout = getattr(parent, 'slide_layout', None) or getattr(parent, 'slide_master', None)
        if layout:
            candidates = [p for p in layout.placeholders if p.placeholder_format.type == shape.placeholder_format.type]
            if candidates:
                for key, value in inherited_style(candidates[0]).items():
                    style.setdefault(key, value)
    return style


def inherited_font(shape, default=22):
    return inherited_style(shape).get('size', default)


def units(text):
    return sum(1.0 if unicodedata.east_asian_width(c) in ('W', 'F') else 0.55 for c in text)


def choose_size(lines, rect, preferred, minimum, margin=0):
    w, h = (rect[2] - margin * 2) / 12700, (rect[3] - margin * 2) / 12700
    for size in range(int(preferred), int(minimum) - 1, -1):
        wrapped = sum(max(1, math.ceil(units(line) * size / max(1, w))) for line in lines)
        if wrapped * size * 1.35 <= h:
            return size
    raise ValueError('Content does not fit at the minimum readable font size; shorten, change layout or redistribute within the case page limit.')


def put_text(shape, lines, minimum=18, preferred=None, style_from=None):
    rect = box(shape); preferred = preferred or inherited_font(shape)
    style = inherited_style(style_from if style_from is not None else shape)
    size = choose_size(lines, rect, preferred, minimum, margin=int(Pt(5)))
    tf = shape.text_frame; tf.clear(); tf.word_wrap = True; tf.vertical_anchor = MSO_ANCHOR.TOP
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = line; p.font.size = Pt(size); p.space_after = Pt(size * 0.3)
        if style.get('name'):
            p.font.name = style['name']
        if 'bold' in style:
            p.font.bold = style['bold']
        if 'color' in style:
            p.font.color.rgb = style['color']
    return size


def split_regions(regions, count, gap):
    if count <= len(regions):
        return regions[:count]
    primary = max(regions, key=lambda r: r[2] * r[3])
    x, y, w, h = primary
    cols = 2 if count > 1 and w / h > 1.15 else 1
    rows = math.ceil(count / cols)
    return [[int(x + col * (w + gap) / cols), int(y + row * (h + gap) / rows), int((w - gap * (cols - 1)) / cols), int((h - gap * (rows - 1)) / rows)] for row in range(rows) for col in range(cols)][:count]


def set_cell(cell, text, size):
    cell.text = str(text)
    for p in cell.text_frame.paragraphs:
        p.font.size = Pt(size)


def make_block(slide, block, rect, minimum, prototype=None):
    x, y, w, h = map(int, rect); kind = block['type']
    caption = block.get('caption', '')
    if caption:
        cap_h = max(int(Pt(minimum * 2)), int(h * 0.15))
        cap = slide.shapes.add_textbox(x, y + h - cap_h, w, cap_h)
        put_text(cap, [caption], minimum=minimum, preferred=minimum, style_from=prototype)
        h -= cap_h
    if kind == 'text':
        shape = slide.shapes.add_textbox(x, y, w, h)
        if prototype is not None and prototype.has_text_frame:
            new_body = copy.deepcopy(prototype.text_frame._txBody)
            shape._element.replace(shape.text_frame._txBody, new_body)
        put_text(shape, block['items'], minimum=minimum, preferred=block.get('font_size', inherited_font(prototype, minimum + 4) if prototype is not None else minimum + 4), style_from=prototype)
    elif kind == 'image':
        image = Path(block['path'])
        if not image.is_file():
            raise ValueError(f'Missing actual evidence image: {image.name}')
        from PIL import Image
        with Image.open(image) as im:
            iw, ih = im.size
        scale = min(w / iw, h / ih)
        dw, dh = int(iw * scale), int(ih * scale)
        shape = slide.shapes.add_picture(str(image), x + (w - dw) // 2, y + (h - dh) // 2, dw, dh)
    elif kind == 'table':
        columns = block['columns']; rows = block['rows']
        if any(len(row) != len(columns) for row in rows):
            raise ValueError('Ragged table.')
        shape = slide.shapes.add_table(len(rows) + 1, len(columns), x, y, w, h)
        weights = [max(units(str(v)) for v in [columns[i]] + [r[i] for r in rows]) + 2 for i in range(len(columns))]
        for col, weight in zip(shape.table.columns, weights):
            col.width = int(w * weight / sum(weights))
        for i, row in enumerate([columns] + rows):
            for j, text in enumerate(row):
                cell = shape.table.cell(i, j)
                size = choose_size([str(text)], [0, 0, shape.table.columns[j].width, h // (len(rows) + 1)], minimum + 2, minimum)
                set_cell(cell, text, size)
    elif kind == 'chart':
        chart_types = {'bar': XL_CHART_TYPE.BAR_CLUSTERED, 'column': XL_CHART_TYPE.COLUMN_CLUSTERED, 'line': XL_CHART_TYPE.LINE_MARKERS}
        data = CategoryChartData(); data.categories = block['categories']
        for series in block['series']:
            if len(series['values']) != len(block['categories']):
                raise ValueError('Chart data length mismatch.')
            data.add_series(series['name'], series['values'])
        shape = slide.shapes.add_chart(chart_types[block.get('chart_type', 'column')], x, y, w, h, data).chart
        shape.has_legend = len(block['series']) > 1
        shape.value_axis.has_title = True
        shape.value_axis.axis_title.text_frame.text = block['unit']
        shape.value_axis.tick_labels.font.size = Pt(minimum)
        shape.category_axis.tick_labels.font.size = Pt(minimum)
    else:
        raise ValueError(f'Unsupported editable block type: {kind}')
    return {'type': kind, 'evidence': block.get('evidence', []), 'box_emu': [x, y, w, h], 'caption': caption}


def build(args):
    plan = read(args.plan); index = read(args.paper_index); evidence = verify(plan, index)
    root = Path(args.out); root.mkdir(parents=True, exist_ok=True)
    result = {'case_id': plan['case_id'], 'status': 'partial', 'artifacts': {}, 'sources': [{'path': index['source'], 'sha256': index['sha256']}], 'uncertainty': list(plan.get('uncertainty', [])), 'changes': [], 'validation': {}}
    save(root / 'result.json', result)
    prs = Presentation(args.template); original_slides = list(prs.slides)
    report = []; notes = []; minimum = plan.get('constraints', {}).get('min_body_pt', 18)
    for n, spec in enumerate(plan['slides'], 1):
        if 'template_slide' in spec:
            source = original_slides[int(spec['template_slide']) - 1]
            slide = clone_slide(prs, source)
        else:
            if 'layout' not in spec:
                raise ValueError('Select an inspected real layout or template sample slide for every page.')
            slide = prs.slides.add_slide(prs.slide_layouts[int(spec['layout'])])
        title = slide.shapes.title
        if title is None:
            if 'title_box_emu' not in spec:
                raise ValueError('Template has no title placeholder; use an inspected title box from the actual template.')
            title = slide.shapes.add_textbox(*spec['title_box_emu'])
        title_font = put_text(title, [spec['title']], minimum=minimum, preferred=inherited_font(title, 30))
        regions = [box(p) for p in body_placeholders(slide)]
        prototypes = body_placeholders(slide)
        if spec.get('content_boxes_emu'):
            regions = spec['content_boxes_emu']
        if spec.get('blocks') and not regions:
            raise ValueError('Template has no usable content placeholder; specify inspected safe content regions.')
        keep = set(spec.get('keep_shape_ids', [])); title_id = title.shape_id
        for shape in list(slide.shapes):
            if shape.shape_id == title_id or shape.shape_id in keep:
                continue
            if shape.is_placeholder and shape.placeholder_format.type not in {PP_PLACEHOLDER.FOOTER, PP_PLACEHOLDER.DATE, PP_PLACEHOLDER.SLIDE_NUMBER}:
                shape._element.getparent().remove(shape._element)
            elif shape.shape_id in set(spec.get('replace_shape_ids', [])):
                shape._element.getparent().remove(shape._element)
        boxes = split_regions(regions, len(spec.get('blocks', [])), int(prs.slide_width * 0.025)) if spec.get('blocks') else []
        objects = [make_block(slide, b, rect, minimum, prototypes[min(i, len(prototypes) - 1)] if prototypes else None) for i, (b, rect) in enumerate(zip(spec.get('blocks', []), boxes))]
        refs = list(dict.fromkeys(spec.get('evidence', []) + [e for b in spec.get('blocks', []) for e in b.get('evidence', [])]))
        citations = [f'{ref}: PDF p.{evidence[ref]["page"]}, {evidence[ref]["locator"]}' for ref in refs]
        speaker = spec['notes'] if isinstance(spec['notes'], str) else '\n'.join(f'{key}: {value}' for key, value in spec['notes'].items())
        content = '\n'.join([f'Slide {n}: {spec["title"]}', f'Seconds: {spec.get("seconds", "unspecified")}', speaker, 'SOURCE EVIDENCE:', *citations, *[f'{ref} verbatim: {evidence[ref]["quote"]}' for ref in refs]])
        slide.notes_slide.notes_text_frame.text = content
        notes.append(content)
        report.append({'slide': n, 'id': spec.get('id', str(n)), 'title': spec['title'], 'claim': spec.get('claim'), 'evidence': [evidence[ref] for ref in refs], 'layout': slide.slide_layout.name, 'template_slide': spec.get('template_slide'), 'title_font_pt': title_font, 'seconds': spec.get('seconds'), 'objects': objects})
    # Remove template sample pages after all clones have resolved their relationships.
    for _ in original_slides:
        slide_id = prs.slides._sldIdLst[0]; prs.part.drop_rel(slide_id.rId); prs.slides._sldIdLst.remove(slide_id)
    pptx = root / 'presentation.pptx'; prs.save(pptx)
    save(root / 'page-evidence.json', {'source_sha256': index['sha256'], 'slides': report})
    save(root / 'template-map.json', {'source': str(Path(args.template).resolve()), 'sha256': sha(args.template), 'width_emu': prs.slide_width, 'height_emu': prs.slide_height, 'slides': [{'slide': r['slide'], 'layout': r['layout'], 'template_slide': r['template_slide']} for r in report]})
    (root / 'speaker-notes.md').write_text('\n\n---\n\n'.join(notes), encoding='utf-8')
    original_case = read(args.case) if args.case else {}
    extra = plan.get('contract_result', {})
    result.update(extra)
    result.update(case_id=original_case.get('case_id', plan['case_id']), status='partial')
    result['artifacts'] = {**result.get('artifacts', {}), 'presentation': str(pptx.resolve()), 'page_evidence': str((root / 'page-evidence.json').resolve()), 'speaker_notes': str((root / 'speaker-notes.md').resolve()), 'template_map': str((root / 'template-map.json').resolve())}
    missing = [key for key in required_fields(original_case.get('output_contract')) if key not in result]
    result['validation'] = {'source_quotes': 'verified', 'slide_count': len(report), 'editable_text_and_native_tables_charts': True, 'actual_office_render': 'pending', 'output_contract_missing': missing}
    result['uncertainty'].append('Source text matching validates location, not scientific interpretation. Inspect claims, figure semantics, units, and rendered pages before finalizing.')
    result['changes'].append({'operation': 'paper_to_template_based_pptx', 'source_sha256': index['sha256'], 'template_sha256': sha(args.template)})
    save(root / 'result.json', result)
    print(json.dumps({'status': 'partial_pending_render_review', 'slides': len(report), 'contract_missing': missing}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); commands = parser.add_subparsers(dest='command', required=True)
    ins = commands.add_parser('inspect'); ins.add_argument('--template', required=True); ins.add_argument('--out', required=True); ins.set_defaults(run=inspect)
    bu = commands.add_parser('build'); bu.add_argument('--plan', required=True); bu.add_argument('--paper-index', required=True); bu.add_argument('--template', required=True); bu.add_argument('--case'); bu.add_argument('--out', required=True); bu.set_defaults(run=build)
    args = parser.parse_args(); args.run(args)
