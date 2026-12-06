"""Native PPTX template introspection, placeholder composition and scoped edits.
Python-pptx 1.0.2. Scientific interpretation is performed by the calling agent.
"""
import argparse,copy,hashlib,json,math,zipfile
from pathlib import Path
from pptx import Presentation
from pptx.util import Pt,Emu
from pptx.enum.shapes import PP_PLACEHOLDER
from pptx.enum.text import MSO_AUTO_SIZE

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def rect(s):return [int(s.left),int(s.top),int(s.width),int(s.height)]
def style(s):
    result=[]
    if s.has_text_frame:
        for p in s.text_frame.paragraphs:
            result.append({'level':p.level,'space_before':p.space_before,'space_after':p.space_after,'runs':[{'text':r.text,'name':r.font.name,'size':r.font.size,'bold':r.font.bold,'italic':r.font.italic} for r in p.runs]})
    return result
def shape_info(s):
    return {'id':s.shape_id,'name':s.name,'rect':rect(s),'placeholder':s.placeholder_format.idx if s.is_placeholder else None,'placeholder_type':str(s.placeholder_format.type) if s.is_placeholder else None,'text':s.text if s.has_text_frame else None,'style':style(s)}
def inspect_deck(path):
    prs=Presentation(path)
    with zipfile.ZipFile(path) as z:
        hashes={n:hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist() if n.startswith(('ppt/theme/','ppt/slideMasters/','ppt/slideLayouts/')) and n.endswith('.xml')}
    return {'source':str(path),'sha256':sha(path),'width':prs.slide_width,'height':prs.slide_height,
        'layouts':[{'index':i,'name':l.name,'master':l.slide_master.name,'shapes':[shape_info(s) for s in l.shapes]} for i,l in enumerate(prs.slide_layouts)],
        'slides':[{'index':i+1,'layout':s.slide_layout.name,'shapes':[shape_info(x) for x in s.shapes],'notes':s.notes_slide.notes_text_frame.text if s.has_notes_slide else ''} for i,s in enumerate(prs.slides)],'template_part_sha256':hashes}

def fill_text(shape,content,min_pt=16):
    if not shape.has_text_frame:raise ValueError('Chosen shape is not a text slot: '+shape.name)
    tf=shape.text_frame; prototypes=[copy.deepcopy(p._p) for p in tf.paragraphs]
    items=content if isinstance(content,list) else [content]
    tf.clear();tf.word_wrap=True;tf.auto_size=MSO_AUTO_SIZE.NONE
    for i,item in enumerate(items):
        item={'text':item} if isinstance(item,str) else item
        p=tf.paragraphs[0] if i==0 else tf.add_paragraph()
        proto=prototypes[min(i,len(prototypes)-1)]
        # Keep template paragraph properties and first run style, including theme colors.
        pp=proto.find('{http://schemas.openxmlformats.org/drawingml/2006/main}pPr')
        if pp is not None:
            old=p._p.find('{http://schemas.openxmlformats.org/drawingml/2006/main}pPr')
            if old is not None:p._p.remove(old)
            p._p.insert(0,copy.deepcopy(pp))
        r=p.add_run();r.text=str(item['text']);p.level=int(item.get('level',p.level))
        rp=proto.find('.//{http://schemas.openxmlformats.org/drawingml/2006/main}rPr')
        if rp is not None:r._r.insert(0,copy.deepcopy(rp))
        if item.get('size_pt'):r.font.size=Pt(item['size_pt'])
        if item.get('bold') is not None:r.font.bold=bool(item['bold'])
    # Conservative estimate is a warning, never proof of rendered fit.
    sizes=[r.font.size.pt for p in tf.paragraphs for r in p.runs if r.font.size]
    font=max(sizes or [20]); usable=max(1,(shape.width-tf.margin_left-tf.margin_right)/12700)
    lines=sum(max(1,math.ceil(sum(1 if ord(c)>255 else .56 for c in p.text)*font/usable)) for p in tf.paragraphs)
    return {'shape_id':shape.shape_id,'estimated_lines':lines,'height_pt':shape.height/12700,'possible_overflow':lines*font*1.22>(shape.height-tf.margin_top-tf.margin_bottom)/12700,'minimum_font_pt':min(sizes or [font])}

def clone_slide(prs,index):
    src=prs.slides[index];dst=prs.slides.add_slide(src.slide_layout)
    for sh in list(dst.shapes):sh._element.getparent().remove(sh._element)
    rmap={}
    for rel in src.part.rels.values():
        if rel.reltype.endswith(('/slideLayout','/notesSlide')):continue
        rmap[rel.rId]=dst.part.rels.get_or_add_ext_rel(rel.reltype,rel.target_ref) if rel.is_external else dst.part.rels.get_or_add(rel.reltype,rel.target_part)
    for sh in src.shapes:
        el=copy.deepcopy(sh._element)
        for node in el.iter():
            for key,value in list(node.attrib.items()):
                if key.startswith('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}') and value in rmap:node.set(key,rmap[value])
        dst.shapes._spTree.insert_element_before(el,'p:extLst')
    bg=src._element.find('{http://schemas.openxmlformats.org/presentationml/2006/main}cSld/{http://schemas.openxmlformats.org/presentationml/2006/main}bg')
    if bg is not None:dst._element.find('{http://schemas.openxmlformats.org/presentationml/2006/main}cSld').insert(0,copy.deepcopy(bg))
    return dst

def target(slide,item):
    matches=[s for s in slide.shapes if ('placeholder' in item and s.is_placeholder and s.placeholder_format.idx==item['placeholder']) or ('shape_id' in item and s.shape_id==item['shape_id']) or ('shape_name' in item and s.name==item['shape_name'])]
    if len(matches)!=1:raise ValueError('Slot missing or ambiguous: '+str(item))
    return matches[0]

def compose(spec,out):
    template=Path(spec['template']);prs=Presentation(template); original_ids=list(prs.slides._sldIdLst);warnings=[];mapping=[]
    for i,page in enumerate(spec['slides']):
        if 'prototype_slide' in page:slide=clone_slide(prs,int(page['prototype_slide'])-1)
        else:slide=prs.slides.add_slide(prs.slide_layouts[int(page['layout_index'])])
        edits=[]
        for item in page.get('slots',[]):
            sh=target(slide,item)
            if 'text' in item:edits.append(fill_text(sh,item['text']))
            elif 'image' in item:
                # fit preserves aspect ratio and the template's content box.
                from PIL import Image
                iw,ih=Image.open(item['image']).size;scale=min(sh.width/iw,sh.height/ih)
                w,h=int(iw*scale),int(ih*scale)
                slide.shapes.add_picture(item['image'],int(sh.left+(sh.width-w)/2),int(sh.top+(sh.height-h)/2),w,h)
                sh._element.getparent().remove(sh._element)
            else:raise ValueError('Slot needs actual text or image')
        # Slots omitted by the agent are not silently erased from prototypes.
        notes=page.get('notes','')+'\n\nSources:\n'+json.dumps(page.get('sources',[]),ensure_ascii=False)
        slide.notes_slide.notes_text_frame.text=notes
        mapping.append({'slide':i+1,'role':page.get('role'),'claim':page.get('claim'),'sources':page.get('sources',[]),'layout':slide.slide_layout.name,'slots':edits,'duration_seconds':page.get('duration_seconds')})
        warnings.extend({'slide':i+1,**x} for x in edits if x['possible_overflow'])
    for sid in original_ids:
        prs.part.drop_rel(sid.rId);prs.slides._sldIdLst.remove(sid)
    if spec.get('slide_count') and len(prs.slides)!=spec['slide_count']:raise ValueError('Exact slide count violated')
    if spec.get('total_seconds') and abs(sum(float(s.get('duration_seconds',0)) for s in spec['slides'])-spec['total_seconds'])>1:raise ValueError('Timing allocation does not match workorder')
    Path(out).parent.mkdir(parents=True,exist_ok=True);prs.save(out)
    info=inspect_deck(out)
    report={'template':str(template),'template_sha256':sha(template),'output_sha256':sha(out),'slide_map':mapping,'estimated_overflow_warnings':warnings,'rendered':False,'parts':info['template_part_sha256']}
    Path(out).with_suffix('.manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    return report

def edit(spec,out):
    source=Path(spec['source']);before=inspect_deck(source);prs=Presentation(source);changed=[]
    for op in spec['operations']:
        slide=prs.slides[int(op['slide'])-1];sh=target(slide,op)
        if 'expect' in op and sh.text!=op['expect']:raise ValueError('Source text changed; do not guess edit target')
        fill_text(sh,op['text']);changed.append({'slide':op['slide'],'shape_id':sh.shape_id})
    prs.save(out);after=inspect_deck(out)
    allowed={(x['slide'],x['shape_id']) for x in changed};unexpected=[]
    for a,b in zip(before['slides'],after['slides']):
        for sa,sb in zip(a['shapes'],b['shapes']):
            if sa!=sb and (a['index'],sa['id']) not in allowed:unexpected.append([a['index'],sa['id']])
    report={'changed':changed,'unexpected_changes':unexpected,'source_sha256':sha(source),'output_sha256':sha(out),'rendered':False}
    Path(out).with_suffix('.diff.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    if unexpected:raise ValueError('Unexpected changes outside approved edit scope')
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('command',choices=['inspect','build','edit']);p.add_argument('--input',required=True);p.add_argument('--out',required=True);a=p.parse_args()
    obj=inspect_deck(a.input) if a.command=='inspect' else (compose if a.command=='build' else edit)(json.loads(Path(a.input).read_text(encoding='utf-8-sig')),a.out)
    if a.command=='inspect':Path(a.out).write_text(json.dumps(obj,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
    print(json.dumps({'command':a.command,'out':a.out}))
