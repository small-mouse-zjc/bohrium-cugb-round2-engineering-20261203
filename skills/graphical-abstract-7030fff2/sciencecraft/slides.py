"""Real OOXML template inheritance, content fitting and localized deck edits."""
from __future__ import annotations
import copy
import io
import json
import math
from pathlib import Path
import re
import zipfile

from lxml import etree
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE, PP_PLACEHOLDER
from pptx.enum.text import MSO_ANCHOR
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches, Pt
from PIL import Image

from .common import source_path, write_json, read_json, wrap, digest
from .layout import arrange

NS={'a':'http://schemas.openxmlformats.org/drawingml/2006/main','p':'http://schemas.openxmlformats.org/presentationml/2006/main'}
TITLE={PP_PLACEHOLDER.TITLE,PP_PLACEHOLDER.CENTER_TITLE}
META={PP_PLACEHOLDER.DATE,PP_PLACEHOLDER.FOOTER,PP_PLACEHOLDER.SLIDE_NUMBER}


def rect(shape):
    return [float(shape.left)/914400,float(shape.top)/914400,float(shape.width)/914400,float(shape.height)/914400]


def inspect_template(source):
    deck=Presentation(source)
    layouts=[]
    for master_id,master in enumerate(deck.slide_masters):
        for layout in master.slide_layouts:
            layouts.append({'master':master_id,'name':layout.name,'part':str(layout.part.partname),
                'placeholders':[{'idx':p.placeholder_format.idx,'type':str(p.placeholder_format.type),'bounds':rect(p)} for p in layout.placeholders]})
    with zipfile.ZipFile(source) as package:
        themes={name:package.read(name).decode('utf-8') for name in package.namelist() if re.fullmatch(r'ppt/theme/theme\d+\.xml',name)}
    return {'file':str(source),'sha256':digest(source),'size':[float(deck.slide_width)/914400,float(deck.slide_height)/914400],
            'layouts':layouts,'themes':themes,'slides':len(deck.slides)}


def _inherited_size(shape, level=0, fallback=24):
    """Read local, layout and master text styles before using a fallback."""
    candidates=[shape]
    try:
        layout=shape.part.slide_layout
        for p in layout.placeholders:
            if shape.is_placeholder and p.placeholder_format.idx==shape.placeholder_format.idx:
                candidates.append(p)
        if shape.is_placeholder:
            for p in layout.slide_master.placeholders:
                if p.placeholder_format.type==shape.placeholder_format.type: candidates.append(p)
    except (AttributeError,KeyError):
        layout=None
    for item in candidates:
        if not item.has_text_frame: continue
        for p in item.text_frame.paragraphs:
            if p.font.size: return p.font.size.pt
            for run in p.runs:
                if run.font.size: return run.font.size.pt
        root=etree.fromstring(etree.tostring(item._element))
        values=root.xpath(f'.//a:lvl{level+1}pPr/a:defRPr/@sz',namespaces=NS)
        if values: return int(values[0])/100
    if layout is not None:
        role='titleStyle' if shape.is_placeholder and shape.placeholder_format.type in TITLE else 'bodyStyle'
        root=etree.fromstring(etree.tostring(layout.slide_master._element))
        values=root.xpath(f'.//p:{role}/a:lvl{level+1}pPr/a:defRPr/@sz',namespaces=NS)
        if values: return int(values[0])/100
    return fallback


def fill_text(shape, paragraphs, minimum=16, requested=None):
    """Fit measured text to the actual template slot; fail rather than truncate."""
    if isinstance(paragraphs,str): paragraphs=[paragraphs]
    paragraphs=[{'text':v} if isinstance(v,str) else v for v in paragraphs]
    frame=shape.text_frame
    width=(shape.width-frame.margin_left-frame.margin_right)/12700
    height=(shape.height-frame.margin_top-frame.margin_bottom)/12700
    base=float(requested or _inherited_size(shape))
    low=min(minimum,base)
    # An optimistic area bound quickly rejects text that cannot possibly fit.
    if sum(len(value['text']) for value in paragraphs)*low*low*.16>width*height:
        raise ValueError(f'Text overflows {shape.name}: content exceeds the measured slot capacity. Shorten or split the slide.')
    fit=None
    for size in [base-i*.5 for i in range(max(1,int((base-low)*2)+1))]:
        heights=[]
        for value in paragraphs:
            indent=max(0,int(value.get('level',0)))*size*.7
            lines=wrap(value['text'],max(size,width-indent),size,value.get('font_path'))
            heights.append(len(lines)*size*1.25+size*.28)
        if sum(heights)<=height:
            fit=size
            break
    if fit is None: raise ValueError(f'Text overflows {shape.name}: {len(paragraphs)} paragraphs in {width:.1f} x {height:.1f} pt. Shorten or split the slide.')
    # Preserve initial paragraph style and inherited master/layout formatting.
    initial=copy.deepcopy(frame.paragraphs[0]._p.pPr)
    frame.clear()
    for i,value in enumerate(paragraphs):
        paragraph=frame.paragraphs[0] if i==0 else frame.add_paragraph()
        if initial is not None:
            old=paragraph._p.pPr
            if old is not None: paragraph._p.remove(old)
            paragraph._p.insert(0,copy.deepcopy(initial))
        paragraph.text=value['text']
        paragraph.level=int(value.get('level',0))
        if fit<base or requested: paragraph.font.size=Pt(fit)
        if value.get('bold') is not None: paragraph.font.bold=bool(value['bold'])
    frame.word_wrap=True
    return {'font_size':fit,'template_font_size':base,'paragraphs':len(paragraphs)}


def _layout(deck, page):
    all_layouts=[layout for master in deck.slide_masters for layout in master.slide_layouts]
    if page.get('layout'):
        found=[l for l in all_layouts if l.name==page['layout']]
        if len(found)!=1: raise ValueError('layout name must match exactly one actual template layout')
        return found[0]
    block_count=len(page.get('blocks',[]))
    def score(layout):
        title=sum(p.placeholder_format.type in TITLE for p in layout.placeholders)
        slots=[p for p in layout.placeholders if p.placeholder_format.type not in TITLE|META]
        area=sum(p.width*p.height for p in slots)
        return 20*title-7*abs(len(slots)-max(1,block_count))+area/(deck.slide_width*deck.slide_height)
    return max(all_layouts,key=score)


def _remove_slides(deck):
    for entry in list(deck.slides._sldIdLst):
        deck.part.drop_rel(entry.rId)
        deck.slides._sldIdLst.remove(entry)


def _grid(rectangle, blocks, gap=.16):
    """Choose a grid based on content aspect ratios and available template space."""
    x,y,w,h=rectangle
    if not blocks: return []
    best=None
    for cols in range(1,len(blocks)+1):
        rows=math.ceil(len(blocks)/cols)
        cw=(w-gap*(cols-1))/cols
        ch=(h-gap*(rows-1))/rows
        if min(cw,ch)<=0: continue
        desired=[b.get('aspect_ratio',1.65 if b.get('type') in ('image','chart','diagram') else 2.8) for b in blocks]
        loss=sum(abs(math.log((cw/ch)/ratio)) for ratio in desired)+(rows*cols-len(blocks))*.5
        if best is None or loss<best[0]: best=(loss,cols,cw,ch)
    if best is None: raise ValueError('Template leaves no usable content region')
    _,cols,cw,ch=best
    return [[x+(i%cols)*(cw+gap),y+(i//cols)*(ch+gap),cw,ch] for i in range(len(blocks))]


def _textbox(slide,bounds,name):
    x,y,w,h=bounds
    shape=slide.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h))
    shape.name=name
    return shape


def _arrow(connector,kind='flow'):
    line=connector._element.spPr.get_or_add_ln()
    end=OxmlElement('a:tailEnd')
    end.set('type','triangle' if kind!='inhibition' else 'none')
    line.append(end)


def native_diagram(slide,spec,bounds):
    scene=arrange(spec)
    x,y,w,h=bounds
    scale=min(w/scene['width'],h/scene['height'])
    shapes={}
    for node in spec['nodes']:
        b=scene['nodes'][node['id']]
        shape=slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE,Inches(x+b['x']*scale),Inches(y+b['y']*scale),Inches(b['width']*scale),Inches(b['height']*scale))
        shape.name='node:'+node['id']
        fill_text(shape,node.get('label',node['id']),minimum=9,requested=max(9,scene['font_size']*scale*72))
        shapes[node['id']]=shape
    for edge in spec.get('edges',[]):
        a,b=shapes[edge['source']],shapes[edge['target']]
        line=slide.shapes.add_connector(MSO_CONNECTOR.ELBOW,a.left+a.width,a.top+a.height//2,b.left,b.top+b.height//2)
        line.name='edge:'+edge['id']
        line.begin_connect(a,3)
        line.end_connect(b,1)
        if edge.get('kind') not in ('binding','association'): _arrow(line,edge.get('kind'))
        if edge.get('kind')=='inhibition':
            slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,b.left,b.top+b.height//2-Pt(5),b.left,b.top+b.height//2+Pt(5))
        if edge.get('label'):
            label=_textbox(slide,[(a.left+a.width+b.left)/2/914400-.4,(a.top+b.top)/2/914400-.18,.8,.35],'edge-label:'+edge['id'])
            fill_text(label,edge['label'],minimum=8,requested=10)


def _block(slide,block,bounds,base,placeholder=None):
    kind=block.get('type','text')
    x,y,w,h=bounds
    if kind=='text':
        shape=placeholder if placeholder is not None and placeholder.has_text_frame else _textbox(slide,bounds,block.get('id','content'))
        return fill_text(shape,block.get('paragraphs',block.get('text','')),minimum=block.get('minimum_font',16),requested=block.get('font_size'))
    if placeholder is not None:
        parent=placeholder._element.getparent()
        parent.remove(placeholder._element)
    if kind=='image':
        image_path=source_path(base,block['path'])
        with Image.open(image_path) as image: iw,ih=image.size
        caption=block.get('caption','')
        caption_h=min(.55,h*.2) if caption else 0
        scale=min(w/iw,(h-caption_h)/ih)
        slide.shapes.add_picture(str(image_path),Inches(x+(w-iw*scale)/2),Inches(y+(h-caption_h-ih*scale)/2),width=Inches(iw*scale),height=Inches(ih*scale))
        if caption: fill_text(_textbox(slide,[x,y+h-caption_h,w,caption_h],'figure-caption'),caption,minimum=10,requested=12)
    elif kind=='table':
        data=block['rows']
        if not data or len({len(row) for row in data})!=1: raise ValueError('Table must be nonempty and rectangular')
        shape=slide.shapes.add_table(len(data),len(data[0]),Inches(x),Inches(y),Inches(w),Inches(h))
        for i,row in enumerate(data):
            for j,value in enumerate(row):
                cell=shape.table.cell(i,j)
                cell.text=str(value)
                # Cells expose dimensions through the table; measure and fail for excess text.
                size=block.get('font_size',min(18,max(10,h*72/len(data)/2)))
                if len(wrap(str(value),w*72/len(row)-12,size))*size*1.2>h*72/len(data)-6:
                    raise ValueError('Table cell overflow; split table or allocate larger region')
                for p in cell.text_frame.paragraphs: p.font.size=Pt(size)
    elif kind=='chart':
        data=CategoryChartData()
        data.categories=block['categories']
        for series in block['series']:
            if len(series['values'])!=len(block['categories']): raise ValueError('Chart series length mismatch')
            data.add_series(series['name'],series['values'])
        chart_type={'bar':XL_CHART_TYPE.COLUMN_CLUSTERED,'line':XL_CHART_TYPE.LINE_MARKERS}.get(block.get('kind'))
        if chart_type is None: raise ValueError('Native chart supports bar and line; use an evidence image for other chart types')
        slide.shapes.add_chart(chart_type,Inches(x),Inches(y),Inches(w),Inches(h),data)
    elif kind=='diagram':
        native_diagram(slide,block['graph'],bounds)
    else: raise ValueError('Unsupported slide block '+kind)
    return {'type':kind,'bounds':bounds}


def build_deck(spec,target,base):
    template=source_path(base,spec['template']) if spec.get('template') else None
    deck=Presentation(template) if template else Presentation()
    template_info=inspect_template(template) if template else {'origin':'python-pptx default theme; user supplied no template'}
    if template: _remove_slides(deck)
    if not template and spec.get('size'):
        deck.slide_width,deck.slide_height=[Inches(v) for v in spec['size']]
    pages=spec['slides']
    if spec.get('slide_count') is not None and len(pages)!=spec['slide_count']:
        raise ValueError('Plan slide count does not match requested count')
    if spec.get('duration_minutes'):
        total=sum(float(page.get('seconds',0)) for page in pages)
        if abs(total-spec['duration_minutes']*60)>max(5,spec['duration_minutes']*3):
            raise ValueError('Slide speaking times must add up to the requested duration')
    report=[]
    for index,page in enumerate(pages):
        layout=_layout(deck,page)
        slide=deck.slides.add_slide(layout)
        title=slide.shapes.title
        title_fit=None
        if title is not None:
            title_fit=fill_text(title,page['title'],minimum=22)
        elif page.get('title'):
            raise ValueError('Selected template layout has no title slot; choose a suitable layout or explicitly amend the template')
        slots=sorted([p for p in slide.placeholders if p.placeholder_format.type not in TITLE|META],key=lambda p:(p.top,p.left))
        blocks=page.get('blocks',[])
        assignments=[]
        if len(slots)>=len(blocks):
            assignments=[(rect(slot),slot) for slot in slots[:len(blocks)]]
        elif slots:
            # Split the largest actual placeholder; preserve its boundaries and all template decoration.
            biggest=max(slots,key=lambda p:p.width*p.height)
            assignments=[(b,None) for b in _grid(rect(biggest),blocks)]
            for slot in slots: slot._element.getparent().remove(slot._element)
        elif blocks:
            sw,sh=deck.slide_width/914400,deck.slide_height/914400
            title_bottom=(title.top+title.height)/914400 if title is not None else 0
            margin=min(sw,sh)*.04
            assignments=[(b,None) for b in _grid([margin,title_bottom+margin,sw-2*margin,sh-title_bottom-3*margin],blocks)]
        block_report=[]
        for block,(bounds,placeholder) in zip(blocks,assignments):
            block_report.append(_block(slide,block,bounds,base,placeholder))
        for slot in slots[len(blocks):]:
            if slot.has_text_frame: slot.text_frame.clear()
        notes=page.get('notes','')
        notes+='\n\nSources: '+json.dumps(page.get('sources',[]),ensure_ascii=False)
        if page.get('uncertainties'): notes+='\nUncertainties: '+json.dumps(page['uncertainties'],ensure_ascii=False)
        if page.get('seconds'): notes+=f"\nSpeaking time: {page['seconds']} seconds"
        slide.notes_slide.notes_text_frame.text=notes
        report.append({'slide':index+1,'layout':layout.name,'layout_part':str(layout.part.partname),'title':title_fit,'blocks':block_report,'sources':page.get('sources',[])})
    deck.save(target)
    write_json(Path(target).with_suffix('.template-map.json'),{'template':template_info,'slides':report,'plan':spec})
    write_json(Path(target).with_suffix('.story.json'),{'audience':spec.get('audience'),'objective':spec.get('objective'),
        'duration_minutes':spec.get('duration_minutes'),'slides':[{'number':i+1,'title':page['title'],
            'claim':page.get('claim'),'seconds':page.get('seconds'),'sources':page.get('sources',[]),
            'uncertainties':page.get('uncertainties',[])} for i,page in enumerate(pages)],'qa':spec.get('qa',[])})
    notes='\n\n'.join(f"## {i+1}. {page['title']}\n\n{page.get('notes','')}\n\nSources: {json.dumps(page.get('sources',[]),ensure_ascii=False)}" for i,page in enumerate(pages))
    Path(target).with_suffix('.speaker-notes.md').write_text(notes+'\n',encoding='utf-8')
    return report


def edit_deck(source,operations,target):
    deck=Presentation(source)
    changes=[]
    for op in operations:
        number=int(op['slide'])
        if number<1 or number>len(deck.slides): raise ValueError('Slide index is 1-based')
        slide=deck.slides[number-1]
        if op.get('kind')=='notes':
            before=slide.notes_slide.notes_text_frame.text
            slide.notes_slide.notes_text_frame.text=op['text']
        else:
            found=[shape for shape in slide.shapes if (op.get('shape_id')==shape.shape_id or op.get('shape_name')==shape.name)]
            if len(found)!=1: raise ValueError('Edit must target exactly one shape by ID or name')
            shape=found[0]
            before=shape.text if shape.has_text_frame else str(shape.shape_type)
            if op.get('kind','text')=='text': fill_text(shape,op['text'],minimum=op.get('minimum_font',16))
            elif op['kind']=='geometry':
                for key,value in zip(('left','top','width','height'),op['bounds']): setattr(shape,key,Inches(value))
            else: raise ValueError('Unsupported local edit kind')
        changes.append({'slide':number,'operation':op,'before':before})
    deck.save(target)
    write_json(Path(target).with_suffix('.changes.json'),{'source':str(source),'source_sha256':digest(source),'changes':changes})


def extract_deck(source,directory):
    """Extract actual content for semantic remapping, explicitly report unsupported shapes."""
    directory=Path(directory)
    directory.mkdir(parents=True,exist_ok=True)
    deck=Presentation(source)
    pages=[]
    for number,slide in enumerate(deck.slides,1):
        title=slide.shapes.title
        blocks,unsupported=[],[]
        for shape in slide.shapes:
            if title is not None and shape.shape_id==title.shape_id: continue
            if shape.is_placeholder and shape.placeholder_format.type in META: continue
            if shape.has_table:
                blocks.append({'type':'table','rows':[[cell.text for cell in row.cells] for row in shape.table.rows]})
            elif shape.has_chart:
                chart=shape.chart
                try:
                    blocks.append({'type':'chart','kind':'line' if 'LINE' in str(chart.chart_type) else 'bar',
                        'categories':[str(c.label) for c in chart.plots[0].categories],
                        'series':[{'name':s.name,'values':list(s.values)} for s in chart.series]})
                except Exception as error: unsupported.append({'shape_id':shape.shape_id,'reason':str(error)})
            elif hasattr(shape,'image'):
                asset=directory/f'slide-{number}-shape-{shape.shape_id}.{shape.image.ext}'
                asset.write_bytes(shape.image.blob)
                blocks.append({'type':'image','path':str(asset.resolve()),'sources':[{'file':str(source),'slide':number,'shape':shape.shape_id}]})
            elif shape.has_text_frame and shape.text.strip():
                blocks.append({'type':'text','paragraphs':[{'text':p.text,'level':p.level} for p in shape.text_frame.paragraphs]})
            elif not shape.is_placeholder:
                unsupported.append({'shape_id':shape.shape_id,'name':shape.name,'type':str(shape.shape_type),'reason':'Inspect and reconstruct meaningful native geometry; do not silently discard'})
        pages.append({'title':title.text if title is not None else '', 'blocks':blocks,
            'notes':slide.notes_slide.notes_text_frame.text if slide.has_notes_slide else '',
            'sources':[{'file':str(source),'slide':number}],'unsupported':unsupported})
    plan={'slides':pages,'source_deck':str(source),'source_sha256':digest(source)}
    write_json(directory/'extracted.json',plan)
    return plan
