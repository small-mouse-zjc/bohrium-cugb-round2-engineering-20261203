"""Execute every packaged skill from its own directory with isolated outputs."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
out=ROOT/'test-runs'/('package-'+time.strftime('%Y%m%d-%H%M%S'))
out.mkdir(parents=True)
results=[]
extra=os.environ.get('SCIENCECRAFT_EXTRA_PYTHONPATH','')
for package in json.loads((ROOT/'skills/index.json').read_text(encoding='utf-8')):
    cid=package['challenge_id'];folder=ROOT/'skills'/cid
    env=dict(os.environ)
    env['PYTHONDONTWRITEBYTECODE']='1'
    env['PYTHONPATH']=str(folder)+(os.pathsep+extra if extra else '')
    start=time.monotonic()
    run=subprocess.run([sys.executable,'-m','sciencecraft','build','examples/example.json','--out',str(out/cid)],
        cwd=folder,env=env,capture_output=True,text=True,encoding='utf-8',timeout=180)
    result={'challenge_id':cid,'exit_code':run.returncode,'status':'passed' if run.returncode==0 else 'failed',
        'seconds':round(time.monotonic()-start,3),'stdout':run.stdout,'stderr':run.stderr}
    print(json.dumps({key:result[key] for key in ('challenge_id','exit_code','status','seconds')},ensure_ascii=False),flush=True)
    results.append(result)
    (out/'report.json').write_text(json.dumps({'synthetic':True,'tests':results},ensure_ascii=False,indent=2),encoding='utf-8')
(ROOT/'test-runs/latest-package-run.json').write_text(json.dumps({'directory':str(out),'passed':sum(r['status']=='passed' for r in results),'failed':sum(r['status']=='failed' for r in results)},indent=2),encoding='utf-8')
raise SystemExit(any(item['exit_code'] for item in results))
