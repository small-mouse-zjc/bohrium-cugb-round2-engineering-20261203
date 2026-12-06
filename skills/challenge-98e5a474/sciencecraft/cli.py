"""ScienceCraft entrypoint: inspect real inputs, build editable artifacts, audit contracts."""
from __future__ import annotations
import argparse
import copy
import json
from pathlib import Path
import sys
import time
import traceback
import zipfile

import fitz
import jsonschema

from .common import read_json, write_json, source_path, digest, overlaps


def inspect(source,target):
    source=Path(source)
    if source.suffix.lower() in ('.pptx','.potx'):
        from .slides import inspect_template,extract_deck
        result=inspect_template(source)
        result['content']=extract_deck(source,Path(target).parent/(source.stem+'-assets'))
    elif source.suffix.lower()=='.pdf':
        with fitz.open(source) as document:
            result={'source':str(source),'sha256':digest(source),'pages':[]}
            for number,page in enumerate(document,1):
                result['pages'].append({'page':number,'text':page.get_text(),'size':[page.rect.width,page.rect.height],
                                       'image_count':len(page.get_images())})
    elif source.suffix.lower()=='.svg':
        from lxml import etree
        root=etree.parse(str(source),etree.XMLParser(resolve_entities=False,no_network=True))
        result={'source':str(source),'sha256':digest(source),'elements':[{'id':v.get('id'),'tag':etree.QName(v).localname,
            'text':''.join(v.itertext())[:1000],'attributes':dict(v.attrib)} for v in root.iter() if isinstance(v.tag,str) and v.get('id')]}
    else:
        result={'source':str(source),'sha256':digest(source),'text':source.read_text(encoding='utf-8-sig')}
    write_json(target,result)
    return result


def contract_required(contract):
    if isinstance(contract,list): return [v for v in contract if isinstance(v,str)]
    if not isinstance(contract,dict): return []
    if isinstance(contract.get('required'),list): return contract['required']
    if isinstance(contract.get('required_fields'),list): return contract['required_fields']
    if isinstance(contract.get('fields'),dict): return list(contract['fields'])
    return []


def audit_result(case,result):
    errors=[]
    if result.get('case_id')!=case.get('case_id'): errors.append('case_id differs from input')
    contract=case.get('output_contract',{})
    for key in contract_required(contract):
        if key not in result or result[key] is None: errors.append('Missing original contract field '+str(key))
    schema=contract.get('schema') if isinstance(contract,dict) else None
    if not schema and isinstance(contract,dict) and contract.get('type')=='object' and contract.get('properties'): schema=contract
    if schema:
        errors += [error.message for error in jsonschema.Draft202012Validator(schema).iter_errors(result)]
    return errors


def validate_artifacts(directory):
    directory=Path(directory)
    errors=[]
    checks=[]
    for file in directory.rglob('*'):
        if not file.is_file(): continue
        if file.suffix=='.pptx':
            from pptx import Presentation
            with zipfile.ZipFile(file) as package:
                bad=package.testzip()
                if bad: errors.append(f'{file.name}: corrupt member {bad}')
            deck=Presentation(file)
            for i,slide in enumerate(deck.slides,1):
                for shape in slide.shapes:
                    if shape.left<0 or shape.top<0 or shape.left+shape.width>deck.slide_width+12700 or shape.top+shape.height>deck.slide_height+12700:
                        errors.append(f'{file.name} slide {i}: shape {shape.name} outside page')
            checks.append({'path':file.name,'slides':len(deck.slides),'editable':True})
        elif file.suffix=='.pdf':
            with fitz.open(file) as document:
                if len(document)==0: errors.append(file.name+': empty PDF')
                checks.append({'path':file.name,'pages':len(document)})
        elif file.name.endswith('.layout.json'):
            scene=read_json(file)
            boxes=list(scene['nodes'].items())
            for i,(key,a) in enumerate(boxes):
                for other,b in boxes[i+1:]:
                    if overlaps((a['x'],a['y'],a['width'],a['height']),(b['x'],b['y'],b['width'],b['height'])):
                        errors.append(f'{file.name}: nodes {key}/{other} overlap')
            labels=scene.get('edge_label_boxes',[])
            for i,box in enumerate(labels):
                for other in labels[i+1:]:
                    if overlaps(box,other): errors.append(file.name+': edge labels overlap')
    return {'errors':errors,'checks':checks,'status':'passed' if not errors else 'failed'}


def build(plan_file,out,case_file=None):
    from .render import svg_exports,office_pdf,tiff_export
    started=time.monotonic()
    plan=read_json(plan_file)
    case=read_json(case_file) if case_file else {'case_id':plan.get('case_id','example'),'output_contract':{}}
    base=Path(plan_file).resolve().parent
    out=Path(out).resolve()
    out.mkdir(parents=True,exist_ok=True)
    jobs=plan.get('jobs') or [plan]
    # Preserve a prior usable run. Use a fresh output directory for another case/version.
    if (out/'result.json').exists(): raise ValueError('Output already contains a run; use a fresh version directory')
    result={'case_id':case.get('case_id'),'output_contract':copy.deepcopy(case.get('output_contract',{})),
        'status':'partial','artifacts':[],'sources':plan.get('sources',[]),'uncertainties':plan.get('uncertainties',[]),
        'changes':plan.get('changes',[]),'errors':[]}
    write_json(out/'result.json',result)
    for index,job in enumerate(jobs):
        name=job.get('name',f'artifact-{index+1}')
        if Path(name).name!=name or name in ('.','..'): raise ValueError('Artifact name must be a basename')
        kind=job['type']
        spec=read_json(source_path(base,job['spec_file'])) if job.get('spec_file') else job.get('spec',job)
        try:
            if kind in ('diagram','graphical-abstract','apparatus','pathway'):
                from .diagrams import graph_svg
                source=out/(name+'.svg')
                graph_svg(spec,source)
                svg_exports(source,job.get('dpi',200),job.get('width_mm'),job.get('height_mm'))
                if job.get('tiff'): tiff_export(source.with_suffix('.png'),source.with_suffix('.tiff'),job.get('dpi',300))
            elif kind=='chart':
                from .charts import render_chart
                render_chart(spec,out/name,base)
            elif kind=='slides':
                from .slides import build_deck
                source=out/(name+'.pptx')
                build_deck(spec,source,base)
                office_pdf(source,out)
            elif kind=='edit-svg':
                from .diagrams import edit_svg
                source=out/(name+'.svg')
                edit_svg(source_path(base,spec['source']),spec['operations'],source)
                svg_exports(source,job.get('dpi',200),job.get('width_mm'),job.get('height_mm'))
            elif kind=='edit-slides':
                from .slides import edit_deck
                source=out/(name+'.pptx')
                edit_deck(source_path(base,spec['source']),spec['operations'],source)
                office_pdf(source,out)
            else: raise ValueError('Unsupported job type '+kind)
        except Exception as error:
            result['errors'].append({'job':name,'type':type(error).__name__,'message':str(error)})
        result['artifacts']=[{'path':str(p.relative_to(out)),'sha256':digest(p),'bytes':p.stat().st_size} for p in out.rglob('*') if p.is_file() and p.name!='result.json']
        write_json(out/'result.json',result)
    audit=validate_artifacts(out)
    result['errors']+=audit['errors']
    write_json(out/'validation.json',audit)
    reserved={'case_id','output_contract','status','errors','artifacts','elapsed_seconds'}
    result.update({key:value for key,value in plan.get('contract_values',{}).items() if key not in reserved})
    result['case_id']=case.get('case_id')
    result['output_contract']=copy.deepcopy(case.get('output_contract',{}))
    result['status']='partial' if result['errors'] else 'completed'
    result['errors']+=audit_result(case,result)
    if result['errors']: result['status']='partial'
    result['elapsed_seconds']=round(time.monotonic()-started,3)
    write_json(out/'plan.json',plan)
    result['artifacts']=[{'path':str(p.relative_to(out)),'sha256':digest(p),'bytes':p.stat().st_size} for p in out.rglob('*') if p.is_file() and p.name!='result.json']
    write_json(out/'result.json',result)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest='command',required=True)
    scan=commands.add_parser('inspect'); scan.add_argument('source'); scan.add_argument('--out',required=True)
    run=commands.add_parser('build'); run.add_argument('plan'); run.add_argument('--out',required=True); run.add_argument('--case')
    check=commands.add_parser('validate'); check.add_argument('directory'); check.add_argument('--case')
    args=parser.parse_args()
    if args.command=='inspect':
        inspect(args.source,args.out)
        print(json.dumps({'status':'inspected','output':args.out}))
        return 0
    if args.command=='build':
        result=build(args.plan,args.out,args.case)
        print(json.dumps({'case_id':result['case_id'],'status':result['status'],'errors':result['errors'],'artifacts':len(result['artifacts'])},ensure_ascii=False))
        return int(result['status']!='completed')
    result=validate_artifacts(args.directory)
    if args.case: result['errors']+=audit_result(read_json(args.case),read_json(Path(args.directory)/'result.json'))
    print(json.dumps(result,ensure_ascii=False))
    return int(bool(result['errors']))


if __name__=='__main__':
    raise SystemExit(main())
