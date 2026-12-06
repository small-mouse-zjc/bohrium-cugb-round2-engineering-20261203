import json,subprocess,sys,tempfile,xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
PY=sys.executable
def call(script,*args):
    p=subprocess.run([PY,str(ROOT/'common'/script),*map(str,args)],capture_output=True,text=True)
    if p.returncode:raise AssertionError(p.stderr+p.stdout)
    return p.stdout
def test(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    graph={'title':'Source checked mechanism','nodes':[{'id':'a','label':'Input material','kind':'source','sources':['lab note p1']},{'id':'b','label':'Treatment','kind':'process','sources':['lab note p1']},{'id':'c','label':'Readout','kind':'measurement','sources':['lab note p2']},{'id':'d','label':'Control','kind':'source','sources':['lab note p2']}], 'edges':[{'from':'a','to':'b','type':'material','sources':['lab note p1']},{'from':'b','to':'c','type':'signal','sources':['lab note p2']},{'from':'d','to':'c','type':'control','sources':['lab note p2']}]}
    spec=out/'graph.json';spec.write_text(json.dumps(graph))
    call('diagram.py','build','--spec',spec,'--out',out/'graph.svg')
    root=ET.parse(out/'graph.svg').getroot();ns={'s':'http://www.w3.org/2000/svg'}
    assert len(root.findall('.//s:g[@data-kind]',ns))==4
    assert len(root.findall('.//s:g[@data-from]',ns))==3
    call('export_svg.py','--svg',out/'graph.svg','--out',out/'export')
    assert Image.open(out/'export/graph.png').width>1000
    graph['nodes'].append({'id':'e','label':'Additional downstream analysis','kind':'result','sources':['lab note p3']});graph['edges'].append({'from':'c','to':'e','type':'data','sources':['lab note p3']});spec.write_text(json.dumps(graph))
    call('diagram.py','build','--spec',spec,'--out',out/'changed.svg')
    assert len(ET.parse(out/'changed.svg').getroot().findall('.//s:g[@data-kind]',ns))==5
    chart={'kind':'bar','x':'group','y_label':'Response','unit':'mA','series':[{'name':'run-1','column':'value','error':'error'}]}
    (out/'data.csv').write_text('group,value,error\nA,12,1\nB,18,2\n')
    (out/'chart.json').write_text(json.dumps(chart))
    call('charts.py','--spec',out/'chart.json','--data',out/'data.csv','--out',out/'chart')
    ledger=json.loads((out/'chart/glyph-ledger.json').read_text())
    assert [r['y_value'] for r in ledger['records']]==[12,18]
    assert 'run-1' in (out/'chart/figure.svg').read_text()
    (out/'data.csv').write_text('group,value,error\nA,12,1\nB,19,2\n')
    call('charts.py','--spec',out/'chart.json','--data',out/'data.csv','--out',out/'chart2')
    assert json.loads((out/'chart2/glyph-ledger.json').read_text())['records'][1]['y_value']==19
    print(json.dumps({'passed':9,'graph_dynamic':True,'chart_source_update':True}))
if __name__=='__main__':test(sys.argv[1])
