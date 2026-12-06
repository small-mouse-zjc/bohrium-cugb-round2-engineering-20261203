"""Extract this actual Codex turn as a redacted native JSONL submission trace."""
import argparse,json,re
from pathlib import Path
TOKEN=re.compile(r'(?i)(?:asp[_-][a-f0-9]{32,}|github_pat_[a-z0-9_]{25,}|ghp_[a-z0-9]{20,})')
PRIVATE_PATH=re.compile(r'(?i)[A-Z]:\\Users\\[^\\]+\\Documents\\Codex\\[^\\]+\\asp-[a-f0-9]{32,}(?:\\[^\s"\']*)?|[A-Z]:/Users/[^/]+/Documents/Codex/[^/]+/asp-[a-f0-9]{32,}(?:/[^\s"\']*)?')
def sanitize(value):
    if isinstance(value,str):return TOKEN.sub('[REDACTED_CREDENTIAL]',PRIVATE_PATH.sub('[REDACTED_WORKSPACE]',value))
    if isinstance(value,list):return [sanitize(x) for x in value]
    if isinstance(value,dict):return {k:sanitize(v) for k,v in value.items() if k not in {'encrypted_content'}}
    return value
def main(source,out,request):
    lines=[json.loads(s) for s in Path(source).read_text(encoding='utf-8').splitlines()]
    starts=[i for i,x in enumerate(lines) if x['type']=='response_item' and x['payload'].get('type')=='message' and x['payload'].get('role')=='user' and request in json.dumps(x['payload'],ensure_ascii=False)]
    if not starts:raise ValueError('This requested turn was not found in the native trace')
    start=starts[-1];header=sanitize(lines[0]);header['payload']['cwd']='[REDACTED_WORKSPACE]'
    selected=[header]+[sanitize(x) for x in lines[start:] if x.get('type') in {'response_item','event_msg','token_usage_record','turn_context'} and not (x.get('type')=='response_item' and x['payload'].get('role')=='user' and x is not lines[start])]
    text='\n'.join(json.dumps(x,ensure_ascii=False) for x in selected)+'\n'
    text=TOKEN.sub('[REDACTED_CREDENTIAL]',PRIVATE_PATH.sub('[REDACTED_WORKSPACE]',text))
    if TOKEN.search(text):raise ValueError('Sensitive token remains')
    Path(out).parent.mkdir(parents=True,exist_ok=True);Path(out).write_text(text,encoding='utf-8')
    print(json.dumps({'events':len(selected),'bytes':len(text.encode('utf-8')),'start_timestamp':lines[start]['timestamp']}))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source',required=True);p.add_argument('--out',required=True);p.add_argument('--request',default='每道题都忘记原有思路');a=p.parse_args();main(a.source,a.out,a.request)
