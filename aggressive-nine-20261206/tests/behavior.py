"""Synthetic behavioral verification; never organizer answers or score estimates."""
import copy
import json
import subprocess
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from evidence import read,write,render,audit
from diagram import build as draw,load
from charts import build as plot
from deck import compose,inventory,edit
from pptx import Presentation
from pptx.util import Inches,Pt
from pptx.dml.color import RGBColor


def rejects(fn):
    try:fn()
    except (ValueError,KeyError):return True
    raise AssertionError('Invalid input was silently accepted')


def main(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True);passed=[]
    for count in [4,9,17]:
        nodes=[{'id':f'n{i}','label':('Source-bound component with a long label '+str(i)) if i%2 else ('中文实验组件 '+str(i)),
                'sources':['synthetic.txt lines '+str(i+1)],'compartment':'Preparation' if i<count//2 else 'Analysis',
                'symbol':'reactor' if i%4==0 else None,'ports':{'inlet':[0,.5],'outlet':[1,.5]}} for i in range(count)]
        edges=[{'source':f'n{i}','target':f'n{i+1}','type':'inhibition' if i%3==0 else 'material','sources':['synthetic.txt']}
               for i in range(count-1)]
        edges.append({'source':f'n{count-1}','target':'n0','type':'uncertain','label':'feedback hypothesis','sources':['synthetic.txt uncertainty']})
        spec={'title':'Synthetic graph','nodes':nodes,'edges':edges,'compartments':['Preparation','Analysis'],'candidates':8}
        r=draw(spec,out/f'graph-{count}.svg');assert not r['checks']['node_boxes_overlap'];assert len(r['boxes'])==count
        assert len(r['routes'])==len(edges);assert len(r['candidates'])==8
        render(out/f'graph-{count}.svg',out/f'graph-{count}-render',100)
        passed.append('dynamic_graph_'+str(count))
    invalid=copy.deepcopy(spec);invalid['edges'][0]['target']='absent';rejects(lambda:draw(invalid,out/'bad.svg'));passed.append('invalid_endpoint_rejection')
    invalid=copy.deepcopy(spec);invalid['edges'][0]['type']='transport';rejects(lambda:draw(invalid,out/'bad.svg'));passed.append('transport_semantics_rejection')
    changed=copy.deepcopy(spec);changed['nodes'].append({'id':'new','label':'Newly supplied measurement','sources':['new synthetic line']});changed['edges'].append({'source':'n16','target':'new','type':'data','sources':['new synthetic line']})
    assert len(draw(changed,out/'graph-changed.svg')['boxes'])==18;passed.append('input_changes_whole_graph')
    data=out/'actual.csv';data.write_text('time,A,B,sd\n0,2,4,0.2\n3,5,6,0.3\n11,4,7,0.4\n',encoding='utf-8')
    for kind in ['bar','line','scatter','box','heatmap']:
        cs={'kind':kind,'x':'time','x_numeric':kind in ['line','scatter'],'series':[{'column':'A','name':'A','error':'sd','error_meaning':'supplied SD'},{'column':'B'}],
            'columns':['A','B'],'y_label':'Current (mA)','width_mm':160,'height_mm':90,'missing':'error'}
        plot(cs,data,out/kind)
        report=read(out/kind/'source-map.json');assert len(report['records'])==6;assert (out/kind/'figure.pdf').stat().st_size>1000
        if kind in ['line','scatter']:assert report['records'][2]['x_encoded']==11
        passed.append('source_plot_'+kind)
    scaled={'kind':'bar','x':'time','series':[{'column':'A','transform':{'scale':10}}]}
    plot(scaled,data,out/'scaled');assert read(out/'scaled/source-map.json')['records'][1]['y_encoded']==50;passed.append('explicit_numeric_transform')
    data.write_text('time,A,B,sd\n0,2,4,-1\n');rejects(lambda:plot(cs|{'kind':'bar'},data,out/'bad-error'));passed.append('negative_error_rejection')
    source_templates=[]
    for version in ['A','B']:
        prs=Presentation();prs.slide_width=Inches(13.33 if version=='A' else 10);prs.slide_height=Inches(7.5)
        layout=prs.slide_layouts[1];title=layout.placeholders[0];body=layout.placeholders[1]
        title.left=Inches(.4);title.top=Inches(.35 if version=='A' else 1.0);title.width=Inches(12 if version=='A' else 3.1);title.height=Inches(.8 if version=='A' else 4.8)
        body.left=Inches(.6 if version=='A' else 4);body.top=Inches(1.7 if version=='A' else .8);body.width=Inches(11.7 if version=='A' else 5.5);body.height=Inches(4.8)
        for shape in [title,body]:
            p=shape.text_frame.paragraphs[0];p.font.size=Pt(26 if version=='A' else 22);p.font.name='Arial';p.font.color.rgb=RGBColor.from_string('225577' if version=='A' else '772255')
        sample=prs.slides.add_slide(layout);sample.shapes.title.text='Actual template prototype';sample.placeholders[1].text='Template body'
        template=out/f'template-{version}.pptx';prs.save(template);source_templates.append(template)
        plan={'template':str(template),'slide_count':2,'total_seconds':120,'slides':[
            {'layout_index':1,'claim':'Synthetic source claim','seconds':60,'sources':[{'file':'synthetic.txt','locator':'line 1'}],
             'notes':'Explain why the supplied observation supports this claim and its limitation.',
             'blocks':[{'role':'title','text':'Source-driven native page'},{'type':'text','text':['Evidence statement with the actual condition','A bounded interpretation and a limitation']}]},
            {'prototype_slide':1,'claim':'Synthetic limitation','seconds':60,'sources':[{'file':'synthetic.txt','locator':'line 2'}],
             'notes':'Transition to uncertainty; answer what was not tested.',
             'blocks':[{'role':'title','placeholder':0,'text':'Limits and next evidence'},{'type':'text','placeholder':1,'text':'Synthetic example only; no scientific finding is claimed.'}]}]}
        report=compose(plan,out/f'deck-{version}.pptx');assert not report['template_parts_changed'];assert len(report['page_map'])==2
        dest=inventory(out/f'deck-{version}.pptx');assert 'Explain why' in dest['slides'][0]['notes'];passed.append('native_template_'+version)
    a,b=inventory(out/'deck-A.pptx'),inventory(out/'deck-B.pptx')
    assert a['slides'][0]['shapes'][0]['rect_in']!=b['slides'][0]['shapes'][0]['rect_in'];passed.append('template_switch_changes_geometry')
    target=a['slides'][0]['shapes'][0];report=edit(out/'deck-A.pptx',[{'slide':1,'shape_id':target['id'],'expected':target['text'],'text':'Scoped revised title'}],out/'edited.pptx')
    assert report['unrelated_zip_members_identical'];assert len(report['changed_members'])==1
    assert inventory(out/'edited.pptx')['slides'][0]['shapes'][0]['text']=='Scoped revised title';passed.append('scoped_edit_preserves_unrelated_parts')
    badcase=out/'case.json';badresult=out/'result.json';write(badcase,{'case_id':'s','output_contract':{'required':['actual_field']}});write(badresult,{'case_id':'s','status':'partial','sources':[],'uncertainty':[],'change_history':[]})
    assert not audit(badcase,badresult);passed.append('contract_missing_field_detection')
    report={'synthetic':True,'official_cases':False,'passed':len(passed),'checks':passed}
    write(out/'behavior-report.json',report);print(json.dumps(report))


if __name__=='__main__':main(sys.argv[1])
