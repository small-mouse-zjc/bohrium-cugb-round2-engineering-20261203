"""Create audited local submissions; this script never creates attempts."""
import argparse,hashlib,json,shutil,zipfile
from pathlib import Path
ROOT=Path(__file__).parent
IDS=['challenge-98e5a474','challenge-1bd90d8a','challenge-83d4f050','challenge-9034312d','graphical-abstract-7030fff2','ppt-c7b80f0d','ppt-6ad93034','challenge-20870c35','ppt-710fbc72','ai-github-98fdb6f0']
URL='https://github.com/small-mouse-zjc/bohrium-cugb-round2-engineering-20261203/tree/main/rebuild-all-20261206/'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def guard(src):
    files=[p for p in src.rglob('*') if p.is_file() and not '__pycache__' in p.parts]
    if any(p.is_symlink() for p in src.rglob('*')):raise ValueError('Symlink in submission')
    if any(p.suffix.lower() not in {'.md','.txt','.py','.json','.yaml','.yml','.toml','.csv','.tsv','.sh','.js','.ts','.r'} for p in files):raise ValueError('Unsupported Skill resource extension')
    if len(files)>50:raise ValueError('More than 50 files')
    if any(p.stat().st_size>500000 for p in files):raise ValueError('A text resource exceeds 500 kB')
    if sum(p.stat().st_size for p in files)>2000000:raise ValueError('Skill resources exceed 2 MB')
    for p in files:
        p.read_text(encoding='utf-8')
    return files
def prepare(out,commit):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    ledger={'commit':commit,'attempts':{},'bundles':{},'policy':'One new attempt per challenge this run. Query status before any retry.'}
    for i,challenge in enumerate(IDS[:9],1):
        folder=next(x for x in (ROOT/'skills').iterdir() if x.name.startswith(f'{i:02d}-'))
        dest=out/challenge/'outputs'/'submission'
        if dest.exists():shutil.rmtree(dest)
        shutil.copytree(folder,dest,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
        files=guard(dest)
        ledger['bundles'][challenge]={'folder':folder.name,'files':len(files),'bytes':sum(x.stat().st_size for x in files),'skill_sha256':sha(dest/'SKILL.md'),'github_url':(dest/'GITHUB_URL.txt').read_text(encoding='utf-8').splitlines()[0]}
    challenge=IDS[9];dest=out/challenge/'outputs'/'deliverables';dest.mkdir(parents=True,exist_ok=True)
    share=ROOT/'reading-share';url=URL+'reading-share'
    (dest/'submission.txt').write_text(url+'\n',encoding='utf-8')
    names=['README.md','prompt.txt','ai-output.md','verification.md','source-excerpt.txt','source.json','table1-page.png','section4-page.png','build_evidence.py']
    note=f'''作品链接：{url}\n版本：commit {commit}\n正文入口：README.md\n\n材料索引：论文核查文字 source-excerpt.txt；表 1 与第 4 节页图 table1-page.png、section4-page.png；论文版本与原 PDF 哈希 source.json；真实输入 prompt.txt；本轮 AI 输出 ai-output.md；逐条原文核查 verification.md；证据重建脚本 build_evidence.py。\n来源与贡献：原论文为 Vaswani 等《Attention Is All You Need》，arXiv:1706.03762v7；论文原文与图表归原作者，论文首页注明可在学术或新闻作品中署名使用图表。本人贡献为阅读问题拆分、提示词、AI 问答整理、逐条原文核查与技术说明。只截取必要页，不上传全文。\n'''
    with zipfile.ZipFile(dest/'materials.zip','w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('提交说明.md',note.encode('utf-8'))
        for name in names:z.write(share/name,name)
    with zipfile.ZipFile(dest/'materials.zip') as z:
        assert set(z.namelist())==set(names+['提交说明.md'])
        textbytes=sum(len(z.read(n)) for n in z.namelist() if Path(n).suffix.lower() in {'.txt','.md','.json','.py'})
        assert textbytes<245760
        assert sum(x.file_size for x in z.infolist())<100*1024*1024
    assert (dest/'materials.zip').stat().st_size<50*1024*1024
    ledger['bundles'][challenge]={'materials_sha256':sha(dest/'materials.zip'),'zip_bytes':(dest/'materials.zip').stat().st_size,'text_bytes':textbytes,'files':len(names)+1,'github_url':url}
    (out/'submission-ledger.json').write_text(json.dumps(ledger,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'prepared':len(IDS),'github_commit':commit,'max_skill_files':max(x.get('files',0) for x in ledger['bundles'].values()),'share_text_bytes':textbytes}))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);p.add_argument('--commit',required=True);a=p.parse_args();prepare(a.out,a.commit)
