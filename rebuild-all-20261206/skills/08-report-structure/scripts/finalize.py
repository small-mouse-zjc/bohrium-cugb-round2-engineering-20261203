"""Validate an agent-authored result against the actual input contract."""
import argparse,hashlib,json
from pathlib import Path
def required_fields(contract):
    if isinstance(contract,list):return [x if isinstance(x,str) else x.get('name') for x in contract]
    if not isinstance(contract,dict):return []
    req=contract.get('required',contract.get('required_fields',[]))
    if isinstance(req,dict):return list(req)
    if req:return [x if isinstance(x,str) else x.get('name') for x in req]
    # Some workorders express a contract as a field -> description mapping.
    if 'properties' not in contract:return [k for k in contract if k not in {'description','type','additionalProperties'}]
    return []
def validate(case,result,root):
    errors=[];warnings=[]
    if result.get('case_id')!=case.get('case_id'):errors.append('case_id does not match input')
    for k in required_fields(case.get('output_contract',{})):
        if k and k not in result:errors.append('Missing output_contract field: '+k)
    for k in ['status','sources','uncertainty','change_history']:
        if k not in result:errors.append('Missing evidence field: '+k)
    for item in result.get('artifacts',[]):
        name=item if isinstance(item,str) else item.get('path')
        if not name:errors.append('Artifact lacks path');continue
        p=Path(name);p=p if p.is_absolute() else Path(root)/p
        if not p.is_file() or p.stat().st_size==0:errors.append('Artifact absent or empty: '+name)
        elif isinstance(item,dict) and item.get('sha256') and hashlib.sha256(p.read_bytes()).hexdigest()!=item['sha256']:errors.append('Artifact hash mismatch: '+name)
    if result.get('status')=='complete' and result.get('uncertainty'):warnings.append('Check whether uncertainties conflict with complete status')
    return {'valid':not errors,'errors':errors,'warnings':warnings}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--case',required=True);p.add_argument('--result',required=True);a=p.parse_args();case=json.loads(Path(a.case).read_text(encoding='utf-8-sig'));r=json.loads(Path(a.result).read_text(encoding='utf-8-sig'));v=validate(case,r,Path(a.result).parent);print(json.dumps(v,ensure_ascii=False));raise SystemExit(0 if v['valid'] else 1)
