"""Behavioral integration tests using synthetic inputs, never official answers."""
from __future__ import annotations
import copy
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import time
import traceback
import zipfile

from lxml import etree
from pptx import Presentation
from pptx.util import Inches,Pt
from pptx.dml.color import RGBColor

from sciencecraft.common import write_json,read_json,overlaps,digest,xml_id
from sciencecraft.layout import segment_clear
from sciencecraft.slides import build_deck,edit_deck,extract_deck,inspect_template
from sciencecraft.render import office_pdf
from sciencecraft.diagrams import edit_svg

ROOT=Path(__file__).resolve().parents[1]
RUN=ROOT/'test-runs'/time.strftime('%Y%m%d-%H%M%S')
RUN.mkdir(parents=True)
results=[]


def test(name,function):
    started=time.monotonic()
    try:
        detail=function() or {}
        record={'name':name,'status':'passed','seconds':round(time.monotonic()-started,3),'detail':detail}
    except Exception as error:
        record={'name':name,'status':'failed','seconds':round(time.monotonic()-started,3),'error':str(error),'traceback':traceback.format_exc()}
    results.append(record)
    print(json.dumps(record,ensure_ascii=False),flush=True)
    write_json(RUN/'report.json',{'synthetic':True,'tests':results})


def run_plan(name,plan,expect=0,case=None):
    source=RUN/(name+'.json')
    write_json(source,plan)
    command=[sys.executable,'-m','sciencecraft','build',str(source),'--out',str(RUN/name)]
    if case is not None:
        case_path=RUN/(name+'-case.json');write_json(case_path,case)
        command+=['--case',str(case_path)]
    process=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,encoding='utf-8',timeout=240)
    (RUN/(name+'.log')).write_text(process.stdout+process.stderr,encoding='utf-8')
    assert process.returncode==expect,process.stdout+process.stderr
    return read_json(RUN/name/'result.json')


def graph(seed,count,direction='LR'):
    rng=random.Random(seed)
    nodes=[{'id':f'n{i}','label':('Long experimental component label ' if i%4==0 else 'Component ')+str(i),
            'kind':['reactor','pump','sensor','valve','reservoir'][i%5],
            'compartment':['Preparation','Measurement'][i%2],
            'sources':[{'file':'synthetic-fixture','locator':f'node {i}'}]} for i in range(count)]
    edges=[{'id':f'e{i}','source':f'n{i}','target':f'n{i+1}','kind':['flow','inhibition','information'][i%3],
            'label':f'Transfer {i}','sources':[{'file':'synthetic-fixture','locator':f'edge {i}'}]} for i in range(count-1)]
    if count>4: edges.append({'id':'feedback','source':f'n{count-1}','target':'n1','kind':'activation','label':'Feedback'})
    if seed%2: edges.append({'id':'self','source':'n0','target':'n0','kind':'flow','label':'Recycle'})
    return {'title':f'Synthetic apparatus {seed}','direction':direction,'nodes':nodes,'edges':edges,'style':{'font_size':15+seed%3,'max_label_width':190}}


def dynamic_graphs():
    scenes=[]
    for seed,count in enumerate((2,5,9,14)):
        for direction in ('LR','TB'):
            name=f'graph-{seed}-{direction}'
            result=run_plan(name,{'type':'apparatus','name':'figure','dpi':80,'spec':graph(seed,count,direction)})
            scene=read_json(RUN/name/'figure.layout.json')
            assert len(scene['nodes'])==count
            boxes=[(b['x'],b['y'],b['width'],b['height']) for b in scene['nodes'].values()]
            for box in scene['edge_label_boxes']:
                assert all(not overlaps(box,b) for b in boxes),'Label overlaps component'
            for edge in scene['edges']:
                for a,b in zip(edge['points'],edge['points'][1:]):
                    assert segment_clear(a,b,boxes),f'Connection crosses component: {edge["id"]}'
            assert (RUN/name/'figure.png').stat().st_size>1000
            scenes.append((len(scene['nodes']),scene['width'],scene['height']))
    assert len(set(scenes))==8,'Input changes must change layout'
    return {'variants':len(scenes),'sizes':scenes}


def cjk_graph():
    spec=graph(8,4)
    spec['nodes'][0]['label']='可重复使用的多通道流体混合与温度测量组件'
    result=run_plan('graph-chinese',{'type':'diagram','name':'figure','dpi':96,'spec':spec})
    assert 'completed'==result['status']
    return {'render':'graph-chinese/figure.png'}


def invalid_and_contract():
    bad=graph(1,2);bad['edges'][0]['target']='missing'
    result=run_plan('invalid-endpoint',{'type':'diagram','spec':bad},expect=1)
    assert result['status']=='partial' and 'Unknown edge endpoint' in str(result['errors'])
    case={'case_id':'custom-identity-77','output_contract':{'type':'object','required':['case_id','evidence_map'],'properties':{'evidence_map':{'type':'array'}}}}
    result=run_plan('contract-missing',{'type':'diagram','spec':graph(0,2),'dpi':72},expect=1,case=case)
    assert result['case_id']==case['case_id'] and result['output_contract']==case['output_contract']
    result=run_plan('contract-filled',{'type':'diagram','spec':graph(0,2),'dpi':72,'contract_values':{'evidence_map':[]}},case=case)
    assert result['status']=='completed'
    return {'invalid_endpoint':'rejected','missing_contract':'partial','identity':'preserved'}


def data_charts():
    (RUN/'values.csv').write_text('time,a,b,error\n0,1,2,0.1\n1,3,4,0.2\n2,5,6,0.3\n',encoding='utf-8')
    for kind in ('line','scatter','bar','box','heatmap'):
        spec={'data':'values.csv','kind':kind,'mapping':{'x':'time','y':['a','b']},'title':'Synthetic measured values',
              'xlabel':'Time (s)','ylabel':'Signal (a.u.)','dpi':90}
        if kind in ('line','scatter','bar'): spec.update({'mapping':{'x':'time','y':['a','b'],'yerr':'error'},'error_meaning':'supplied SD'})
        result=run_plan('chart-'+kind,{'type':'chart','name':'plot','spec':spec})
        data=read_json(RUN/('chart-'+kind)/'plot.data-map.json')['values']
        assert len(data)==6 and all(v['sha256']==digest(RUN/'values.csv') for v in data)
        assert [v['plotted'] for v in data if v['column']=='a']==[1,3,5]
    spec={'data':'values.csv','kind':'line','mapping':{'x':'time','y':'a'},'scale':2,'offset':1,'dpi':72}
    run_plan('chart-transformed',{'type':'chart','name':'plot','spec':spec})
    values=read_json(RUN/'chart-transformed/plot.data-map.json')['values']
    assert [v['plotted'] for v in values]==[3,7,11]
    (RUN/'missing.csv').write_text('x,y\n0,1\n1,\n2,3\n',encoding='utf-8')
    result=run_plan('chart-missing',{'type':'chart','spec':{'data':'missing.csv','mapping':{'x':'x','y':'y'}}},expect=1)
    assert result['status']=='partial'
    return {'types':5,'source_cells':6,'transform':'verified','missing_values':'rejected without explicit policy'}


def templates():
    for name,width,height,color,font in [('a',12.8,7.2,'005A87','Aptos'),('b',10,7.5,'9B3D1B','Georgia')]:
        deck=Presentation()
        deck.slide_width,deck.slide_height=Inches(width),Inches(height)
        for master in deck.slide_masters:
            for layout in master.slide_layouts:
                for p in layout.placeholders:
                    if p.placeholder_format.type in (1,3):
                        p.left=Inches(.45 if name=='a' else 1.05);p.top=Inches(.3 if name=='a' else .65)
                        p.width=Inches(width-1.5);p.height=Inches(.8)
                    elif p.placeholder_format.type not in (13,15,16):
                        p.left=Inches(.55 if name=='a' else 1.05);p.top=Inches(1.5 if name=='a' else 1.8)
                        p.width=Inches(width-1.65);p.height=Inches(height-2.3)
                    if p.has_text_frame:
                        for para in p.text_frame.paragraphs:
                            para.font.name=font;para.font.size=Pt(27 if name=='a' else 23)
            root=master._element
            for text in root.xpath('.//a:defRPr'): text.set('sz','2700' if name=='a' else '2300')
        template=RUN/f'template-{name}.pptx'
        deck.save(template)
        with zipfile.ZipFile(template) as z: entries={n:z.read(n) for n in z.namelist()}
        theme=etree.fromstring(entries['ppt/theme/theme1.xml'])
        ns={'a':'http://schemas.openxmlformats.org/drawingml/2006/main'}
        theme.xpath('//a:accent1/a:srgbClr',namespaces=ns)[0].set('val',color)
        for element in theme.xpath('//a:majorFont/a:latin|//a:minorFont/a:latin',namespaces=ns):element.set('typeface',font)
        entries['ppt/theme/theme1.xml']=etree.tostring(theme)
        with zipfile.ZipFile(template,'w',zipfile.ZIP_DEFLATED) as z:
            for n,v in entries.items():z.writestr(n,v)
    pages=[{'title':'Synthetic scientific report','seconds':60,'blocks':[{'type':'text','paragraphs':['What was measured','How the comparison was controlled']}],'notes':'Explain the synthetic setup.','sources':[{'file':'synthetic-fixture','section':'purpose'}]},
           {'title':'Observed values','seconds':60,'blocks':[{'type':'chart','kind':'bar','categories':['Control','Treatment'],'series':[{'name':'Signal','values':[2,3]}]}],'notes':'Do not infer significance from the two illustrative values.','sources':[{'file':'synthetic-fixture','table':'1'}]},
           {'title':'Scope and limits','seconds':60,'blocks':[{'type':'table','rows':[['Aspect','Limit'],['Data','Synthetic demonstration'],['Inference','No causal claim']]}],'notes':'Discuss limits and next experiment.','sources':[{'file':'synthetic-fixture','section':'limits'}]}]
    for name in ('a','b'):
        run_plan('slides-'+name,{'type':'slides','name':'deck','spec':{'template':f'template-{name}.pptx','slides':pages,'slide_count':3,'duration_minutes':3}})
    a,b=[Presentation(RUN/f'slides-{name}/deck.pptx') for name in ('a','b')]
    assert len(a.slides)==len(b.slides)==3
    assert all(rect_a.shapes.title.left!=rect_b.shapes.title.left for rect_a,rect_b in zip(a.slides,b.slides))
    for name in ('a','b'):
        with zipfile.ZipFile(RUN/f'template-{name}.pptx') as original,zipfile.ZipFile(RUN/f'slides-{name}/deck.pptx') as output:
            assert original.read('ppt/theme/theme1.xml')==output.read('ppt/theme/theme1.xml'),'Theme not preserved'
        assert (RUN/f'slides-{name}/deck.pdf').is_file()
        assert len(list((RUN/f'slides-{name}/deck-pages').glob('*.png')))==3
    return {'templates':2,'pages_per_template':3,'geometry':'changed on all pages','themes':'inherited','preview':'LibreOffice export' if os.environ.get('SCIENCECRAFT_SOFFICE') else 'system Office renderer'}


def preserving_edits():
    source=RUN/'slides-a/deck.pptx'
    deck=Presentation(source)
    edited=RUN/'deck-edited.pptx'
    edit_deck(source,[{'slide':1,'shape_id':deck.slides[0].shapes.title.shape_id,'text':'Revised scientific report'}],edited)
    with zipfile.ZipFile(source) as a,zipfile.ZipFile(edited) as b:
        for name in ('ppt/slides/slide2.xml','ppt/slides/slide3.xml'):
            assert a.read(name)==b.read(name),'Untouched slide changed'
    svg=RUN/'graph-0-LR/figure.svg'
    edited_svg=RUN/'figure-edited.svg'
    name=xml_id('n0-text-0')
    before=etree.parse(str(svg))
    edit_svg(svg,[{'id':name,'text':'Updated'}],edited_svg)
    after=etree.parse(str(edited_svg))
    for target in ('n1','e0'):
        query='//*[@id=$id]'
        assert etree.tostring(before.xpath(query,id=xml_id(target))[0])==etree.tostring(after.xpath(query,id=xml_id(target))[0])
    extracted=extract_deck(source,RUN/'extracted')
    assert len(extracted['slides'])==3 and extracted['slides'][1]['blocks'][0]['type']=='chart'
    return {'PPT_untouched_slides':'byte-identical XML','SVG_unrelated_entities':'unchanged','source_deck':'extracted'}


def overflow():
    spec={'template':str(RUN/'template-a.pptx'),'slides':[{'title':'Capacity boundary','blocks':[{'type':'text','text':'This is deliberately excessive text. '*800}]}]}
    result=run_plan('slides-overflow',{'type':'slides','spec':spec},expect=1)
    assert 'overflows' in str(result['errors'])
    return {'oversized_text':'rejected, not truncated or shrunk below minimum'}


for name,function in [('dynamic graphs',dynamic_graphs),('Chinese labels',cjk_graph),('invalid inputs and contracts',invalid_and_contract),
                      ('data charts',data_charts),('real template switching',templates),('localized edits',preserving_edits),('text overflow',overflow)]:
    test(name,function)
write_json(ROOT/'test-runs/latest-run.json',{'directory':str(RUN),'passed':sum(r['status']=='passed' for r in results),'failed':sum(r['status']=='failed' for r in results)})
print('Test report: '+str(RUN/'report.json'))
raise SystemExit(any(r['status']=='failed' for r in results))
