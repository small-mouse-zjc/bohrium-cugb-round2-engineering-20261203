"""Source inventory and claim ledger for new case inputs."""
import hashlib
import json
import re
from pathlib import Path

def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()

def inventory(root):
    root = Path(root)
    found = []
    for path in sorted(root.rglob('*')):
        if not path.is_file() or path.is_symlink():
            continue
        found.append({'path': str(path.resolve()), 'relative': str(path.relative_to(root)).replace('\\','/'), 'bytes': path.stat().st_size, 'sha256': digest(path)})
    return found

def verify_claims(claims, files):
    known = {item['relative']: item for item in files}
    for claim in claims:
        if not claim.get('id') or not claim.get('text'):
            raise ValueError('Every claim needs an id and text.')
        for source in claim.get('sources', []):
            filename = source.get('file')
            if filename not in known:
                raise ValueError('Unknown source: ' + str(filename))
            if source.get('sha256') and source['sha256'] != known[filename]['sha256']:
                raise ValueError('Changed source: ' + filename)
            if not source.get('locator'):
                raise ValueError('A source needs a page, row, table, section or timestamp locator.')
            quote = source.get('quote')
            if quote and Path(known[filename]['path']).suffix.lower() in {'.txt','.md','.csv','.tsv','.json'}:
                original = Path(known[filename]['path']).read_text(encoding='utf-8-sig')
                norm = lambda s: re.sub(r'\s+', '', s).casefold()
                if norm(quote) not in norm(original):
                    raise ValueError('Quoted text absent from: '+filename)
    return True

def write_result(path, case, artifacts, claims, sources, status='partial', warnings=()):
    obj = {'case_id': case.get('case_id'), 'status': status, 'artifacts': artifacts, 'claims': claims, 'sources': sources, 'uncertainty': list(warnings), 'change_history': [], 'checks': {}}
    contract = case.get('output_contract') or {}
    required = contract.get('required') or contract.get('required_fields') or []
    if isinstance(required, list):
        names = [x if isinstance(x,str) else x.get('name') for x in required]
        obj['checks']['missing_contract_fields'] = [x for x in names if x and x not in obj]
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf-8')
    return obj
