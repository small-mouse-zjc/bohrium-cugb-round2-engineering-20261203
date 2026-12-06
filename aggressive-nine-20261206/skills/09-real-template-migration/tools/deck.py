"""Native template inspection, content-aware slot assignment and scoped PPTX editing."""
import argparse
import copy
import itertools
import json
import math
import posixpath
import textwrap
import zipfile
from pathlib import Path
from lxml import etree
from PIL import Image, ImageFont
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.enum.shapes import PP_PLACEHOLDER
from pptx.enum.text import MSO_AUTO_SIZE
from pptx.dml.color import RGBColor
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE
from evidence import digest, read, write, font_path


def rectangle(shape):
    return [v/914400 for v in (shape.left,shape.top,shape.width,shape.height)]


def shape_info(shape):
    item={'id':shape.shape_id,'name':shape.name,'kind':str(shape.shape_type),'rect_in':rectangle(shape)}
    if shape.is_placeholder:item.update(placeholder=int(shape.placeholder_format.idx),placeholder_type=str(shape.placeholder_format.type))
    if shape.has_text_frame:
        item['text']=shape.text;item['paragraphs']=[]
        for para in shape.text_frame.paragraphs:
            runs=[]
            for run in para.runs:
                c=run.font.color
                color=str(c.rgb) if c.type and str(c.type).startswith('RGB') else ('theme:'+str(c.theme_color) if c.type and str(c.type).startswith('SCHEME') else None)
                runs.append({'text':run.text,'font':run.font.name,'size_pt':run.font.size.pt if run.font.size else None,'bold':run.font.bold,'color':color})
            item['paragraphs'].append({'level':para.level,'text':para.text,'runs':runs})
    if shape.has_table:item['table']=[[c.text for c in row.cells] for row in shape.table.rows]
    if shape.has_chart:item['chart']={'kind':str(shape.chart.chart_type),'series':[{'name':s.name,'values':list(s.values)} for s in shape.chart.series]}
    if shape.shape_type==6:item['children']=[shape_info(s) for s in shape.shapes]
    if getattr(shape,'image',None) is not None:item['image']={'sha1':shape.image.sha1,'size':shape.image.size}
    return item


def inventory(path):
    prs=Presentation(path)
    themes={}
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():
            if name.startswith(('ppt/theme/','ppt/slideMasters/','ppt/slideLayouts/')):
                import hashlib
                themes[name]=hashlib.sha256(z.read(name)).hexdigest()
    return {'path':str(path),'sha256':digest(path),'size_in':[prs.slide_width/914400,prs.slide_height/914400],
            'layouts':[{'index':i,'name':l.name,'master_name':l.slide_master.name,
                        'placeholders':[shape_info(s) for s in l.placeholders]} for i,l in enumerate(prs.slide_layouts)],
            'slides':[{'number':i+1,'layout_name':s.slide_layout.name,'shapes':[shape_info(sh) for sh in s.shapes],
                       'notes':s.notes_slide.notes_text_frame.text if s.has_notes_slide and s.notes_slide.notes_text_frame else ''} for i,s in enumerate(prs.slides)],
            'template_part_hashes':themes}


def inherited_font(shape, default=24):
    if shape.has_text_frame:
        for p in shape.text_frame.paragraphs:
            for r in p.runs:
                if r.font.size:return float(r.font.size.pt),r.font.name
            if p.font.size:return float(p.font.size.pt),p.font.name
    if shape.is_placeholder:
        try:
            parent=shape.part.slide_layout.placeholders.get(shape.placeholder_format.idx)
            if parent is not None:
                for p in parent.text_frame.paragraphs:
                    for r in p.runs:
                        if r.font.size:return float(r.font.size.pt),r.font.name
                    if p.font.size:return float(p.font.size.pt),p.font.name
        except (AttributeError,KeyError):pass
    return default,None


def fit_text(text, width_in,height_in,start,minimum,font_file):
    """Measure real glyph advances and line wrapping in the actual container."""
    scale=2; width=max(1,width_in*72*scale);height=max(1,height_in*72*scale)
    paragraphs=text if isinstance(text,list) else str(text).split('\n')
    for size in range(int(start),int(minimum)-1,-1):
        font=ImageFont.truetype(font_file,max(1,int(size*scale)));linecount=0
        for para in paragraphs:
            content=para.get('text','') if isinstance(para,dict) else str(para)
            count=1;length=0
            for word in __import__('re').findall(r'[A-Za-z0-9_+./−-]+\s*|[^\x00-\x7f]|\s+|.',content):
                advance=font.getlength(word)
                if advance>width:
                    count+=math.ceil(advance/width)-1;advance=advance%width
                if length and length+advance>width:count+=1;length=0
                length+=advance
            linecount+=count+.22
        if linecount*size*scale*1.22 <= height:return size
    raise ValueError('Text does not fit above minimum readable size. Condense wording or choose another layout; retain citations/conditions.')


def fill_text(shape,block,fp):
    tf=shape.text_frame; orig_size,orig_font=inherited_font(shape,28 if block.get('role')=='title' else 22)
    width=(shape.width-tf.margin_left-tf.margin_right)/914400; height=(shape.height-tf.margin_top-tf.margin_bottom)/914400
    size=fit_text(block['text'],width,height,block.get('font_pt',orig_size),block.get('min_font_pt',min(orig_size,18)),fp)
    template_paragraph=copy.deepcopy(tf.paragraphs[0]._p)
    tf.clear();tf.word_wrap=True;tf.auto_size=MSO_AUTO_SIZE.NONE
    texts=block['text'] if isinstance(block['text'],list) else str(block['text']).split('\n')
    for i,value in enumerate(texts):
        item=value if isinstance(value,dict) else {'text':str(value)}
        p=tf.paragraphs[0] if i==0 else tf.add_paragraph()
        original_ppr=template_paragraph.find('{http://schemas.openxmlformats.org/drawingml/2006/main}pPr')
        if original_ppr is not None:
            existing=p._p.find(original_ppr.tag)
            if existing is not None:p._p.remove(existing)
            p._p.insert(0,copy.deepcopy(original_ppr))
        p.level=int(item.get('level',0))
        run=p.add_run();run.text=item.get('text','')
        original_run=template_paragraph.find('{http://schemas.openxmlformats.org/drawingml/2006/main}r')
        rpr=original_run.find('{http://schemas.openxmlformats.org/drawingml/2006/main}rPr') if original_run is not None else None
        if rpr is not None:
            for existing in list(run._r):
                if existing.tag==rpr.tag:run._r.remove(existing)
            run._r.insert(0,copy.deepcopy(rpr))
        run.font.size=Pt(size)
        if block.get('font_name'):run.font.name=block['font_name']
        elif orig_font:run.font.name=orig_font
    return {'font_pt':size,'shape_id':shape.shape_id,'rect_in':rectangle(shape)}


def block_kind(block):
    return block.get('type','text')


def layout_score(layout,blocks):
    available=[s for s in layout.placeholders if s.placeholder_format.type not in (PP_PLACEHOLDER.DATE,PP_PLACEHOLDER.FOOTER,PP_PLACEHOLDER.SLIDE_NUMBER)]
    if len(available)<len(blocks):return None
    choices=[]
    # Bound combinatorial search; templates seldom need more than 6 content slots.
    if len(blocks)>7:raise ValueError('Split dense page into a hierarchy or declare a source-verified custom region')
    for assignment in itertools.permutations(available,len(blocks)):
        score=0
        for block,slot in zip(blocks,assignment):
            typ=slot.placeholder_format.type;role=block.get('role');kind=block_kind(block)
            title=typ in (PP_PLACEHOLDER.TITLE,PP_PLACEHOLDER.CENTER_TITLE)
            score+=100 if (role=='title')!=title else 0
            w,h=slot.width/914400,slot.height/914400
            if min(w,h)<=0:score+=10000;continue
            if kind=='text':score+=len(str(block.get('text','')))/(w*h)*.2
            else:
                ratio=float(block.get('aspect_ratio',1.5));score+=abs(math.log((w/h)/ratio))*8
                if kind=='image' and typ==PP_PLACEHOLDER.PICTURE:score-=4
                if kind=='chart' and typ==PP_PLACEHOLDER.CHART:score-=4
                if kind=='table' and typ==PP_PLACEHOLDER.TABLE:score-=4
        choices.append((score,assignment))
    return min(choices,key=lambda t:t[0]) if choices else (0,[])


def slot_rect(shape):return shape.left,shape.top,shape.width,shape.height


def insert_content(slide,slot,block,fp):
    kind=block_kind(block)
    if kind=='text':return fill_text(slot,block,fp)
    x,y,w,h=slot_rect(slot)
    # Removing the placeholder is local; master/layout/theme inheritance remains.
    slot._element.getparent().remove(slot._element)
    if kind=='image':
        path=Path(block['path'])
        with Image.open(path) as im:iw,ih=im.size
        factor=min(w/iw,h/ih);nw,nh=int(iw*factor),int(ih*factor)
        shape=slide.shapes.add_picture(str(path),int(x+(w-nw)/2),int(y+(h-nh)/2),nw,nh)
    elif kind=='table':
        values=block['rows'];cols=len(values[0])
        if any(len(r)!=cols for r in values):raise ValueError('Ragged table')
        shape=slide.shapes.add_table(len(values),cols,x,y,w,h)
        for i,row in enumerate(values):
            for j,value in enumerate(row):
                cell=shape.table.cell(i,j);cell.text=str(value)
                for p in cell.text_frame.paragraphs:
                    for run in p.runs:run.font.size=Pt(block.get('font_pt',16))
    elif kind=='chart':
        data=CategoryChartData();data.categories=block['categories']
        for series in block['series']:
            if len(series['values'])!=len(data.categories):raise ValueError('Native chart categories/values differ')
            data.add_series(series['name'],series['values'])
        typ={'bar':XL_CHART_TYPE.COLUMN_CLUSTERED,'line':XL_CHART_TYPE.LINE,'area':XL_CHART_TYPE.AREA}.get(block.get('kind','bar'))
        if typ is None:raise ValueError('Use a case-specific native chart implementation for this chart kind')
        shape=slide.shapes.add_chart(typ,x,y,w,h,data)
    else:raise ValueError('Unknown content type')
    shape.name=block.get('name','Source-linked '+kind)
    return {'shape_id':shape.shape_id,'kind':kind,'rect_in':rectangle(shape),'source':block.get('sources')}


def copy_slide(prs,source):
    slide=prs.slides.add_slide(source.slide_layout)
    for shape in list(slide.shapes):shape._element.getparent().remove(shape._element)
    relmap={}
    for rel in source.part.rels.values():
        if rel.reltype.endswith(('/slideLayout','/notesSlide')):continue
        target=rel.target_ref if rel.is_external else rel.target_part
        relmap[rel.rId]=slide.part.relate_to(target,rel.reltype,is_external=rel.is_external)
    for shape in source.shapes:
        elem=copy.deepcopy(shape._element)
        for e in elem.iter():
            for key,value in list(e.attrib.items()):
                if key.startswith('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}') and value in relmap:e.set(key,relmap[value])
        slide.shapes._spTree.insert_element_before(elem,'p:extLst')
    return slide


def compose(plan,out):
    template=Path(plan['template']);prs=Presentation(template);original=list(prs.slides)
    if not plan.get('slides'):raise ValueError('Page plan is empty')
    if plan.get('slide_count') is not None and len(plan['slides'])!=int(plan['slide_count']):raise ValueError('Exact slide count differs')
    if plan.get('total_seconds') is not None and abs(sum(float(s.get('seconds',0)) for s in plan['slides'])-float(plan['total_seconds']))>.5:raise ValueError('Page timing differs from required duration')
    fp=font_path(json.dumps(plan,ensure_ascii=False),plan.get('font_path'));page_map=[]
    for number,page in enumerate(plan['slides'],1):
        blocks=page.get('blocks',[])
        if 'prototype_slide' in page:
            slide=copy_slide(prs,original[int(page['prototype_slide'])-1]);choice='prototype'
        else:
            if page.get('layout_index') is not None:
                idx=int(page['layout_index']);assignment=layout_score(prs.slide_layouts[idx],blocks)
                if assignment is None:raise ValueError('Explicit template layout has too few slots')
            else:
                candidates=[]
                for i,layout in enumerate(prs.slide_layouts):
                    candidate=layout_score(layout,blocks)
                    if candidate is not None:candidates.append((candidate[0],i,candidate))
                if not candidates:raise ValueError('No destination layout supports blocks. Re-plan actual page content or define template-derived slots.')
                _,idx,assignment=min(candidates,key=lambda x:x[0])
            slide=prs.slides.add_slide(prs.slide_layouts[idx]);choice=idx
        if 'prototype_slide' in page:
            slots=[next((s for s in slide.shapes if s.name==b.get('shape_name')),None) if b.get('shape_name') else next((s for s in slide.placeholders if s.placeholder_format.idx==b.get('placeholder')),None) for b in blocks]
            if any(s is None for s in slots):raise ValueError('Prototype target slot not found')
        else:
            indices=[s.placeholder_format.idx for s in assignment[1]]
            slots=[slide.placeholders[i] for i in indices]
            # Explicit slot assignments take precedence when the workorder fixes them.
            slots=[slide.placeholders[b['placeholder']] if b.get('placeholder') is not None else slot for b,slot in zip(blocks,slots)]
        if len({s.shape_id for s in slots})!=len(slots):raise ValueError('Two blocks assigned to one actual slot')
        info=[]
        for block,slot in zip(blocks,slots):info.append(insert_content(slide,slot,block,fp))
        notes=page.get('notes','')
        if not notes:raise ValueError('Each academic page requires meaningful speaker notes')
        notes+='\n\nEvidence: '+json.dumps(page.get('sources',[]),ensure_ascii=False)+'\nDuration: '+str(page.get('seconds','unspecified'))+' s'
        slide.notes_slide.notes_text_frame.text=notes
        page_map.append({'page':number,'claim':page.get('claim'),'layout':choice,'sources':page.get('sources',[]),'seconds':page.get('seconds'),'blocks':info})
    # Drop template prototype pages only after new pages have been created.
    for slide_id in list(prs.slides._sldIdLst)[:len(original)]:
        prs.part.drop_rel(slide_id.rId);prs.slides._sldIdLst.remove(slide_id)
    out=Path(out);out.parent.mkdir(parents=True,exist_ok=True);prs.save(out)
    before=inventory(template);after=inventory(out)
    changed=[name for name,sha in before['template_part_hashes'].items() if after['template_part_hashes'].get(name)!=sha]
    report={'template':str(template),'template_sha256':digest(template),'output_sha256':digest(out),'page_map':page_map,'template_parts_changed':changed,'font_measurement_path':fp,'visual_review':'pending actual Office render; compare every slide to its source and destination template'}
    write(out.with_suffix('.evidence.json'),report)
    return report


def edit(source,operations,out):
    """Modify targeted text in OOXML directly; preserve every unrelated ZIP member byte."""
    ns={'p':'http://schemas.openxmlformats.org/presentationml/2006/main','a':'http://schemas.openxmlformats.org/drawingml/2006/main'}
    with zipfile.ZipFile(source) as z:contents={n:z.read(n) for n in z.namelist()}
    original=dict(contents);targets=set();records=[]
    presentation=etree.fromstring(contents['ppt/presentation.xml'])
    relationships=etree.fromstring(contents['ppt/_rels/presentation.xml.rels'])
    rel_targets={r.get('Id'):r.get('Target') for r in relationships}
    ordered=[]
    for sid in presentation.findall('p:sldIdLst/p:sldId',ns):
        rid=sid.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')
        target=rel_targets[rid]
        ordered.append(target.lstrip('/') if target.startswith('/') else posixpath.normpath(posixpath.join('ppt',target)))
    for op in operations:
        if not 1<=int(op['slide'])<=len(ordered):raise ValueError('No such logical source slide')
        member=ordered[int(op['slide'])-1]
        if member not in contents:raise ValueError('No such source slide')
        root=etree.fromstring(contents[member]);matches=[]
        for shape in root.findall('.//p:sp',ns):
            props=shape.find('p:nvSpPr/p:cNvPr',ns)
            if props is not None and (str(props.get('id'))==str(op.get('shape_id')) or props.get('name')==op.get('shape_name')):matches.append(shape)
        if len(matches)!=1:raise ValueError('Scoped edit target is missing or ambiguous')
        shape=matches[0];tx=shape.find('p:txBody',ns)
        old='\n'.join(''.join(p.xpath('.//a:t/text()',namespaces=ns)) for p in tx.findall('a:p',ns))
        if old!=op['expected']:raise ValueError('Expected original source text differs')
        ps=tx.findall('a:p',ns);prototype=copy.deepcopy(ps[0]) if ps else etree.Element('{'+ns['a']+'}p')
        for p in ps:tx.remove(p)
        for line in str(op['text']).split('\n'):
            p=copy.deepcopy(prototype)
            for child in list(p):
                if child.tag!='{'+ns['a']+'}pPr':p.remove(child)
            run=etree.SubElement(p,'{'+ns['a']+'}r');style=prototype.find('a:r/a:rPr',ns)
            if style is not None:run.append(copy.deepcopy(style))
            etree.SubElement(run,'{'+ns['a']+'}t').text=line;tx.append(p)
        contents[member]=etree.tostring(root,xml_declaration=True,encoding='UTF-8',standalone=True);targets.add(member);records.append(op)
    unexpected=[n for n in original if n not in targets and original[n]!=contents[n]]
    if unexpected:raise ValueError('Unrelated OOXML changed')
    out=Path(out);out.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for n,data in contents.items():z.writestr(n,data)
    report={'source_sha256':digest(source),'output_sha256':digest(out),'operations':records,'changed_members':sorted(targets),'unrelated_zip_members_identical':not unexpected,'visual_review':'required: text edit may change line wrapping; inspect affected pages'}
    write(out.with_suffix('.changes.json'),report);return report


if __name__=='__main__':
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest='cmd',required=True)
    q=sub.add_parser('inspect');q.add_argument('--input',required=True);q.add_argument('--out',required=True)
    q=sub.add_parser('build');q.add_argument('--plan',required=True);q.add_argument('--out',required=True)
    q=sub.add_parser('edit');q.add_argument('--source',required=True);q.add_argument('--operations',required=True);q.add_argument('--out',required=True)
    a=p.parse_args()
    if a.cmd=='inspect':write(a.out,inventory(a.input))
    elif a.cmd=='build':
        r=compose(read(a.plan),a.out);print(json.dumps({'pages':len(r['page_map']),'template_parts_changed':r['template_parts_changed']}))
    else:print(json.dumps(edit(a.source,read(a.operations),a.out)))
