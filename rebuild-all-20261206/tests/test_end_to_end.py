"""Synthetic robustness checks. Not organizer cases or score estimates."""
import copy,json,subprocess,sys,hashlib,xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'common'))
from pptx import Presentation
from pptx.util import Inches,Pt
from pptx.dml.color import RGBColor
from slides import compose,inspect_deck,edit
from diagram import load,build
from edit_svg import edit as edit_svg
from finalize import validate
def run(script,*args,fail=False):
    p=subprocess.run([sys.executable,str(ROOT/'common'/script),*map(str,args)],text=True,capture_output=True)
    if fail:assert p.returncode!=0
    elif p.returncode:raise AssertionError(p.stdout+p.stderr)
    return p
def main(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True);checks=[]
    def save(name,obj):p=out/name;p.write_text(json.dumps(obj,ensure_ascii=False),encoding='utf-8');return p
    for count in [3,8,16]:
        graph={'title':'Dynamic pathway','nodes':[{'id':f'n{i}','label':('Long source verified pathway component '+str(i)) if i%2 else ('中文实验组件 '+str(i)),'sources':['synthetic note: line '+str(i+1)],'kind':'reactor' if i%3==0 else 'entity'} for i in range(count)],'edges':[{'from':f'n{i}','to':f'n{i+1}','type':'inhibition' if i%2 else 'activation','sources':['synthetic note']} for i in range(count-1)]}
        p=save(f'g{count}.json',graph);run('diagram.py','build','--spec',p,'--out',out/f'g{count}.svg');run('export_svg.py','--svg',out/f'g{count}.svg','--out',out/f'g{count}-export')
        svg=(out/f'g{count}.svg').read_text(encoding='utf-8');assert 'data-type="inhibition"' in svg and 'data-type="activation"' in svg
        assert len(ET.fromstring(svg).findall('.//{http://www.w3.org/2000/svg}g[@data-kind]'))==count
        checks.append(f'dynamic_graph_{count}')
    bad=copy.deepcopy(graph);bad['edges'][0]['to']='missing';p=save('badgraph.json',bad);run('diagram.py','build','--spec',p,'--out',out/'bad.svg',fail=True);checks.append('reject_unknown_endpoint')
    (out/'source.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" width="300" height="100"><text id="a" x="20" y="20">Old</text><g id="untouched"><path d="M 0 0 L 5 5"/></g></svg>',encoding='utf-8')
    edit_svg(out/'source.svg',[{'id':'a','text':'New','expected_text':'Old'}],out/'edited.svg');assert json.loads((out/'edited.diff.json').read_text())['unrelated_subtrees_unchanged'];checks.append('source_preserving_svg_edit')
    (out/'values.csv').write_text('time,A,B,se\n0,2,4,0.2\n2,6,3,0.4\n10,4,8,0.3\n',encoding='utf-8')
    for kind in ['bar','line','scatter','box','heatmap']:
        spec={'kind':kind,'x':'time','x_numeric':kind in ['line','scatter'],'y_label':'Response','unit':'mA','series':[{'name':'A','column':'A','error':'se'},{'name':'B','column':'B'}]}
        run('charts.py','--spec',save(kind+'.json',spec),'--data',out/'values.csv','--out',out/kind)
        ledger=json.loads((out/kind/'glyph-ledger.json').read_text());assert len(ledger['records'])==6;assert (out/kind/'figure.pdf').stat().st_size>1000;checks.append('chart_'+kind)
    (out/'invalid.csv').write_text('time,A,B,se\n0,2,4,-1\n');run('charts.py','--spec',out/'bar.json','--data',out/'invalid.csv','--out',out/'badchart',fail=True);checks.append('reject_negative_error')
    for typ in ['A','B']:
        prs=Presentation();prs.slide_width=Inches(13.333 if typ=='A' else 10);prs.slide_height=Inches(7.5)
        l=prs.slide_layouts[1];title=l.placeholders[0];body=l.placeholders[1]
        if typ=='A':title.left=Inches(.4);title.top=Inches(.3);title.width=Inches(12);title.height=Inches(.8);body.left=Inches(.6);body.top=Inches(1.7);body.width=Inches(11.8);body.height=Inches(4.5)
        else:title.left=Inches(.4);title.top=Inches(1);title.width=Inches(3.1);title.height=Inches(4);body.left=Inches(4.1);body.top=Inches(.7);body.width=Inches(5.4);body.height=Inches(5.8)
        for sh in [title,body]:
            p=sh.text_frame.paragraphs[0];p.font.name='Arial';p.font.size=Pt(26 if typ=='A' else 22);p.font.color.rgb=RGBColor.from_string('174A63' if typ=='A' else '652E65')
        s=prs.slides.add_slide(l);s.shapes.title.text='Prototype '+typ;s.placeholders[1].text='Replace content, retain real theme and layout.';prs.save(out/f'template-{typ}.pptx')
        plan={'template':str(out/f'template-{typ}.pptx'),'slide_count':2,'total_seconds':120,'slides':[{'layout_index':1,'role':'method','claim':'Synthetic source claim','duration_seconds':60,'sources':[{'file':'synthetic.txt','locator':'line 1'}],'slots':[{'placeholder':0,'text':'Input-dependent native layout'},{'placeholder':1,'text':['First actual evidence statement','Second actual evidence statement']}],'notes':'Explain the synthetic example.'},{'prototype_slide':1,'role':'limits','duration_seconds':60,'sources':[],'slots':[{'placeholder':0,'text':'Limits remain visible'},{'placeholder':1,'text':'Synthetic demonstration, not a real paper result.'}],'notes':'Scope and uncertainty.'}]}
        report=compose(plan,out/f'deck-{typ}.pptx');assert len(report['slide_map'])==2
        src=inspect_deck(out/f'template-{typ}.pptx');dst=inspect_deck(out/f'deck-{typ}.pptx');assert all(dst['template_part_sha256'].get(k)==v for k,v in src['template_part_sha256'].items());assert 'Explain the synthetic example.' in dst['slides'][0]['notes'];checks.append('template_'+typ+'_native_parts_and_notes')
    a=inspect_deck(out/'deck-A.pptx');b=inspect_deck(out/'deck-B.pptx');assert a['slides'][0]['shapes'][0]['rect']!=b['slides'][0]['shapes'][0]['rect'];checks.append('switch_template_changes_geometry')
    target=a['slides'][0]['shapes'][0];r=edit({'source':str(out/'deck-A.pptx'),'operations':[{'slide':1,'shape_id':target['id'],'expect':target['text'],'text':'Scoped edit'}]},out/'edited.pptx');assert not r['unexpected_changes'];checks.append('pptx_edit_scope')
    v=validate({'case_id':'s','output_contract':{'required':['scientific_result']}},{'case_id':'s','status':'partial','sources':[],'uncertainty':[],'change_history':[]},out);assert not v['valid'];checks.append('contract_missing_field_detected')
    (out/'test-report.json').write_text(json.dumps({'synthetic':True,'passed':len(checks),'checks':checks,'official_cases':False},indent=2),encoding='utf-8');print(json.dumps({'passed':len(checks),'checks':checks}))
if __name__=='__main__':main(sys.argv[1])
