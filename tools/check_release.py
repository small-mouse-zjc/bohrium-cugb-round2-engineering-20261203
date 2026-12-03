"""Verify the exact packaged sources and publish only sanitized test evidence."""
import ast
import importlib.metadata
import json
from pathlib import Path
import re
import shutil
import sys

ROOT=Path(__file__).resolve().parents[1]
index=json.loads((ROOT/'skills/index.json').read_text(encoding='utf-8'))
main_run=json.loads((ROOT/'test-runs/latest-run.json').read_text(encoding='utf-8'))
package_run=json.loads((ROOT/'test-runs/latest-package-run.json').read_text(encoding='utf-8'))
assert main_run['failed']==package_run['failed']==0
main=json.loads((Path(main_run['directory'])/'report.json').read_text(encoding='utf-8'))
packaged=json.loads((Path(package_run['directory'])/'report.json').read_text(encoding='utf-8'))
for topic in index:
    folder=ROOT/'skills'/topic['challenge_id']
    text=(folder/'SKILL.md').read_text(encoding='utf-8')
    assert text.startswith('---\nname: ') and '\ndescription: ' in text
    assert '/input/case.json' in text and '/app/output' in text
    for source in (ROOT/'sciencecraft').glob('*.py'):
        ast.parse(source.read_text(encoding='utf-8'))
        assert source.read_bytes()==(folder/'sciencecraft'/source.name).read_bytes(),str(source)
    files=[p for p in folder.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.suffix!='.pyc']
    assert len(files)<=50
    assert sum(p.stat().st_size for p in files)<=2_000_000
    for file in files:
        body=file.read_text(encoding='utf-8')
        assert file.stat().st_size<=500_000
        assert not re.search(r'(?:asp_|ghp_|github_pat_)[A-Za-z0-9_]{15,}',body),'Credential-like string in '+str(file)
out=ROOT/'validation';out.mkdir(exist_ok=True)
report={'synthetic':True,'official_hidden_cases_tested':False,'tests':main['tests']+[
    {'name':'independent package '+item['challenge_id'],'status':item['status'],'seconds':item['seconds'],'exit_code':item['exit_code']} for item in packaged['tests']]}
(out/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
versions={name:importlib.metadata.version(name) for name in ['python-pptx','Pillow','lxml','matplotlib','PyMuPDF','jsonschema']}
(out/'environment.json').write_text(json.dumps({'python':sys.version.split()[0],'packages':versions,'renderer':'LibreOffice 26.8.3.1'},indent=2)+'\n',encoding='utf-8')
shutil.copyfile(Path(main_run['directory'])/'graph-chinese/figure.png',out/'synthetic-apparatus.png')
for template in ('a','b'):
    for page in (1,2,3):
        shutil.copyfile(Path(main_run['directory'])/f'slides-{template}/deck-pages/page-{page:03d}.png',out/f'template-{template}-page-{page}.png')
print(json.dumps({'release_checks':'passed','independent_packages':len(index),'behavioral_groups':len(main['tests']),
    'smoke_packages':len(packaged['tests']),'package_source_match':True,'credential_scan':'passed','report':'validation/report.json'},ensure_ascii=False))
