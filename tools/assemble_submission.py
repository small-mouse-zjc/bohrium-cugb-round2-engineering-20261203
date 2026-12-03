"""Assemble platform ARM bundles with real forward execution evidence.

This is packaging, not benchmark scoring. It never reads agent history or fabricates
model usage/cost. Call after fresh local tests and public repository publication.
"""
from __future__ import annotations
import argparse
import datetime as dt
import json
from pathlib import Path
import re
import shutil
import zipfile

import jsonschema

from sciencecraft.common import read_json,write_json,digest


def redact(value):
    return re.sub(r'(?:asp_|ghp_|github_pat_)[A-Za-z0-9_]+','[REDACTED]',str(value))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--execution',required=True)
    parser.add_argument('--specs',required=True)
    parser.add_argument('--report',required=True)
    parser.add_argument('--out',required=True)
    args=parser.parse_args()
    root=Path(__file__).resolve().parents[1]
    destination=Path(args.out).resolve();destination.mkdir(parents=True,exist_ok=True)
    report=read_json(args.report)
    if not report['tests'] or any(item['status']!='passed' for item in report['tests']):
        raise ValueError('All release tests must pass before packaging')
    events=[json.loads(line) for line in Path(args.execution).read_text(encoding='utf-8').splitlines() if line.strip()]
    steps=[];calls=set();runlog=[]
    for event in events:
        if not event.get('tool_call_id'):
            # Early records predate per-command IDs. Preserve their actual content
            # without guessing pairings for overlapping processes.
            body=redact(json.dumps(event,ensure_ascii=False))
            steps.append({'step_type':'observation','title':'Actual forward execution record (legacy unpaired format)','body':body,'timestamp':event['timestamp']})
            runlog.append(body)
            continue
        if event['type']=='tool_call':
            call_id=event['tool_call_id'];calls.add(call_id)
            command=redact(event['command'])
            steps.append({'step_type':'tool_call','tool_call_id':call_id,'tool_name':'subprocess','tool_args':{'command':command},'timestamp':event['timestamp']})
            runlog.append(command)
        elif event['type']=='tool_result':
            call_id=event['tool_call_id']
            if call_id not in calls: raise ValueError('Unpaired actual execution event')
            calls.remove(call_id)
            output=redact(event.get('output',''))
            steps.append({'step_type':'tool_result','tool_call_id':call_id,'tool_output':output,'timestamp':event['timestamp']})
            runlog.append(output)
    if not steps or calls: raise ValueError('Execution evidence is incomplete')
    start=dt.datetime.fromisoformat(steps[0]['timestamp'].replace('Z','+00:00'))
    manifest_schema=read_json(Path(args.specs)/'schemas-arm-manifest-v1.json')
    trace_schema=read_json(Path(args.specs)/'schemas-trace-step-v1.json')
    index=read_json(root/'skills/index.json')
    packages=[]
    for topic in index:
        challenge=topic['challenge_id'];bundle=destination/challenge
        if bundle.exists(): raise ValueError('Use a fresh release directory')
        shutil.copytree(root/'skills'/challenge,bundle,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
        write_json(bundle/'results/validation.json',json.loads(redact(json.dumps(report,ensure_ascii=False))))
        (bundle/'results/run.log').write_text('\n'.join(runlog),encoding='utf-8')
        (bundle/'run.py').write_text('from sciencecraft.cli import main\nraise SystemExit(main())\n',encoding='utf-8')
        (bundle/'README.md').write_text(f"# {topic['title']}\n\nRead SKILL.md. Run `python run.py build plan.json --case /input/case.json --out /app/output`.\n\nThe validation report is a synthetic engineering test, not a hidden-case answer or competition score. The trace contains only commands captured forward during this fresh implementation. Model usage/cost is unavailable and is not invented.\n",encoding='utf-8')
        shutil.copyfile(root/'Dockerfile',bundle/'Dockerfile')
        write_json(bundle/'characterization.json',{'failure_modes':[
            {'mode':'Scientific interpretation requires native agent source review','impact':'Structural validation cannot certify a scientific claim','evidence_artifact':'SKILL.md'},
            {'mode':'Complex grouped artwork and uncommon Office objects require explicit native reconstruction','impact':'The extractor reports unsupported objects; do not discard them','evidence_artifact':'docs/plan-interface.md'},
            {'mode':'No official hidden cases were available locally','impact':'Synthetic test success is not an official score or baseline gain','evidence_artifact':'results/validation.json'}]})
        now=dt.datetime.now(dt.timezone.utc)
        trace=list(steps)+[{'step_type':'artifact','artifact_id':'skill','artifact_path':'SKILL.md','timestamp':now.isoformat(),'title':'Packaged the freshly authored source-grounded topic skill'}]
        for i,step in enumerate(trace,1):
            step['step_order']=i;jsonschema.validate(step,trace_schema)
        (bundle/'trace').mkdir()
        (bundle/'trace/trace.jsonl').write_text(''.join(json.dumps(s,ensure_ascii=False)+'\n' for s in trace),encoding='utf-8')
        manifest={'arm_version':'1.1','paper':{'title':topic['title'],'challenge_id':challenge},'entrypoint':'run.py',
            'environment':{'dependencies':'requirements.txt','gpu_required':False,'python_version':'3.12'},
            'execution':{'log_path':'results/run.log','exit_code':0,'ran_at':start.isoformat(),'wall_time_s':(now-start).total_seconds(),
                'artifacts':[{'id':'skill','path':'SKILL.md','type':'data','format':'txt','checksum_sha256':digest(bundle/'SKILL.md')},
                             {'id':'validation','path':'results/validation.json','type':'data','format':'json'}]},
            'expected_outputs':[{'name':'reusable_topic_skill','type':'data','produced_by':['skill']}],
            'characterization':{'path':'characterization.json'},'trace':'trace/trace.jsonl',
            'provenance':{'created_by':'agent','platform':'Codex','toolchain':'ScienceCraft 1.0.0'}}
        jsonschema.validate(manifest,manifest_schema)
        write_json(bundle/'arm_manifest.json',manifest)
        files=[f for f in bundle.rglob('*') if f.is_file()]
        assert len(files)<=50 and sum(f.stat().st_size for f in files)<=2_000_000
        for file in files:
            assert file.stat().st_size<=500_000
            text=file.read_text(encoding='utf-8')
            if re.search(r'(?:asp_|ghp_|github_pat_)[A-Za-z0-9_]{15,}',text): raise ValueError('Credential-like content blocked')
        archive=destination/(challenge+'.zip')
        with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as output:
            for file in files: output.write(file,file.relative_to(bundle))
        packages.append({'challenge_id':challenge,'archive':archive.name,'sha256':digest(archive),'files':len(files),'github':topic['github']})
    write_json(destination/'release.json',{'packages':packages,'count':len(packages),'built_at':dt.datetime.now(dt.timezone.utc).isoformat()})
    print(json.dumps({'packages':len(packages),'out':str(destination)},ensure_ascii=False))


if __name__=='__main__':main()
