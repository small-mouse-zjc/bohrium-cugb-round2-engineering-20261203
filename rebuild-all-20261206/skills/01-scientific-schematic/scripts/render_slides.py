"""Render the actual final PPTX through an Office application, then inspect PDF."""
import argparse,base64,json,os,shutil,subprocess,tempfile
from pathlib import Path
import pymupdf as fitz
def render(source,out):
    source=Path(source).resolve();out=Path(out).resolve();out.mkdir(parents=True,exist_ok=True)
    if os.name=='nt':
        command="""$ErrorActionPreference='Stop';$app=$null;$deck=$null
try {
  $app=New-Object -ComObject PowerPoint.Application
  $deck=$app.Presentations.Open($env:SCIENCECRAFT_RENDER_SOURCE,0,0,0)
  $deck.SaveAs((Join-Path $env:SCIENCECRAFT_RENDER_DEST 'presentation.pdf'),32)
} finally {if($deck){$deck.Close()};if($app){$app.Quit()}}
"""
        encoded=base64.b64encode(command.encode('utf-16le')).decode('ascii')
        env=dict(os.environ,SCIENCECRAFT_RENDER_SOURCE=str(source),SCIENCECRAFT_RENDER_DEST=str(out))
        subprocess.run(['powershell','-NoProfile','-NonInteractive','-EncodedCommand',encoded],env=env,check=True,timeout=180)
        pdf=out/'presentation.pdf';renderer='Microsoft PowerPoint'
    else:
        exe=shutil.which('soffice') or shutil.which('libreoffice')
        if not exe:raise RuntimeError('No real Office renderer. Deliver PPTX as partial; do not fabricate a PDF from another layout.')
        with tempfile.TemporaryDirectory() as profile:
            subprocess.run([exe,'-env:UserInstallation='+Path(profile).as_uri(),'--headless','--convert-to','pdf','--outdir',str(out),str(source)],check=True,timeout=180,capture_output=True)
        pdf=out/(source.stem+'.pdf');renderer='LibreOffice'
    doc=fitz.open(pdf);pages=[]
    for i,p in enumerate(doc):
        name=f'slide-{i+1:03d}.png';p.get_pixmap(matrix=fitz.Matrix(1.6,1.6)).save(out/name)
        pages.append({'slide':i+1,'image':name,'text':p.get_text(),'width':p.rect.width,'height':p.rect.height})
    result={'renderer':renderer,'source':str(source),'pdf':str(pdf),'pages':pages,'visual_review':'pending; open every PNG and repair any clipping or overlaps'}
    (out/'render.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({'renderer':renderer,'pages':len(pages)}))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--pptx',required=True);p.add_argument('--out',required=True);a=p.parse_args();render(a.pptx,a.out)
