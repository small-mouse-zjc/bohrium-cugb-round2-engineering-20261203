"""Draw source-value plots and an auditable glyph ledger."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager

def digest(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def rows(path):
    with open(path,'r',encoding='utf-8-sig',newline='') as stream:
        return list(csv.DictReader(stream))

def check(data,spec):
    if not data:raise ValueError('Empty source table')
    cols=set(data[0]);required={spec['x']}|{s['column'] for s in spec['series']}
    required|={s['error'] for s in spec['series'] if s.get('error')}
    if not required<=cols:raise ValueError('Missing source columns: '+str(required-cols))
    if len({s['name'] for s in spec['series']})!=len(spec['series']):raise ValueError('Duplicate series legend names')
    for row in data:
        for s in spec['series']:
            for col in (s['column'],s.get('error')):
                if col:
                    try:v=float(row[col]);assert math.isfinite(v)
                    except (ValueError,TypeError,AssertionError):raise ValueError('Nonfinite numeric source: '+col)
            if s.get('error') and float(row[s['error']])<0:raise ValueError('Negative error bar')
    if spec.get('kind') not in {'bar','line','scatter','box','heatmap'}:raise ValueError('Unsupported chart kind')
    if not spec.get('unit') or not spec.get('y_label'):raise ValueError('Y unit and label required')

def font_choice(spec):
    preferred=spec.get('font_candidates') or ['Noto Sans CJK SC','Microsoft YaHei','Arial Unicode MS','DejaVu Sans']
    installed={f.name for f in font_manager.fontManager.ttflist}
    chosen=next((f for f in preferred if f in installed),None)
    if not chosen:raise ValueError('No declared font available; add/install a font with required glyph coverage')
    return chosen

def draw(spec_path,data_path,out):
    spec=json.loads(Path(spec_path).read_text(encoding='utf-8-sig'));data=rows(data_path);check(data,spec)
    font=font_choice(spec);plt.rcParams.update({'font.family':font,'svg.fonttype':'none','pdf.fonttype':42,'axes.unicode_minus':False})
    x=[r[spec['x']] for r in data]
    is_numeric=spec.get('x_numeric',spec['kind']=='scatter')
    numeric=[float(r[spec['x']]) for r in data] if is_numeric else list(range(len(data)))
    width=float(spec.get('width_in',max(5.5,min(16,len(x)*.7+3.8))));height=max(3.5,min(9,float(spec.get('height_in',4.5))))
    fig,ax=plt.subplots(figsize=(width,height),layout='constrained'); colors=spec.get('colors') or ['#247d9b','#d57445','#427b62','#7e66a5','#b09138']
    ledger=[];kind=spec['kind'];series=spec['series']
    if kind=='bar':
        barwidth=min(.72,.8/len(series))
        for j,s in enumerate(series):
            vals=[float(r[s['column']]) for r in data];errors=[float(r[s['error']]) for r in data] if s.get('error') else None
            offsets=np.arange(len(data))+(j-(len(series)-1)/2)*barwidth
            ax.bar(offsets,vals,width=barwidth,label=s['name'],color=colors[j%len(colors)],yerr=errors,capsize=3 if errors else 0)
    elif kind in {'line','scatter'}:
        for j,s in enumerate(series):
            vals=[float(r[s['column']]) for r in data];errors=[float(r[s['error']]) for r in data] if s.get('error') else None
            if kind=='line':ax.errorbar(numeric,vals,yerr=errors,label=s['name'],color=colors[j%len(colors)],marker='o',capsize=3 if errors else 0)
            else:ax.scatter(numeric,vals,label=s['name'],color=colors[j%len(colors)],s=40)
    elif kind=='box':
        groups=[[float(r[s['column']]) for r in data] for s in series]
        parts=ax.boxplot(groups,tick_labels=[s['name'] for s in series],patch_artist=True)
        for j,box in enumerate(parts['boxes']):box.set_facecolor(colors[j%len(colors)])
    elif kind=='heatmap':
        matrix=np.array([[float(r[s['column']]) for s in series] for r in data])
        image=ax.imshow(matrix,aspect='auto',cmap=spec.get('cmap','viridis'))
        ax.set_xticks(range(len(series)),[s['name'] for s in series]);ax.set_yticks(range(len(data)),x)
        fig.colorbar(image,ax=ax,label=spec['unit'])
    if kind not in {'box','heatmap'}:
        if kind!='scatter':ax.set_xticks(numeric,x,rotation=spec.get('x_rotation',0))
        ax.legend(loc='best',frameon=False)
    ax.set_xlabel(spec.get('x_label',spec['x']));ax.set_ylabel(spec['y_label']+' ('+spec['unit']+')')
    if spec.get('x_scale'):ax.set_xscale(spec['x_scale'])
    if spec.get('y_scale'):ax.set_yscale(spec['y_scale'])
    if spec.get('caption'):fig.supxlabel(spec['caption'],fontsize=9)
    if spec.get('title'):ax.set_title(spec['title'])
    if spec.get('y_limits'):
        lo,hi=spec['y_limits'];allvals=[float(r[s['column']]) for r in data for s in series]
        if min(allvals)<lo or max(allvals)>hi:raise ValueError('Requested axis range hides source values')
        ax.set_ylim(lo,hi)
    for i,row in enumerate(data,2):
        for s in series:
            ledger.append({'glyph':f'{s["name"]}:{i-2}','source_file':str(Path(data_path).resolve()),'source_sha256':digest(data_path),'csv_row':i,'x_field':spec['x'],'x_value':row[spec['x']],'y_field':s['column'],'y_value':float(row[s['column']]),'error_field':s.get('error'),'error_value':float(row[s['error']]) if s.get('error') else None,'unit':spec['unit']})
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    fig.savefig(out/'figure.svg');fig.savefig(out/'figure.pdf');fig.savefig(out/'figure.png',dpi=int(spec.get('dpi',300)))
    plt.close(fig)
    report={'source_sha256':digest(data_path),'spec_sha256':digest(spec_path),'kind':kind,'font':font,'records':ledger,'outputs':{p.name:{'bytes':p.stat().st_size,'sha256':digest(p)} for p in [out/'figure.svg',out/'figure.pdf',out/'figure.png']},'uncertainty':['Error bars are plotted only from supplied columns; their statistical meaning must be explicitly verified from source materials.'] if any(s.get('error') for s in series) else []}
    (out/'glyph-ledger.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
    print(json.dumps({'kind':kind,'source_rows':len(data),'glyphs':len(ledger),'font':font}))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--spec',required=True);p.add_argument('--data',required=True);p.add_argument('--out',required=True);a=p.parse_args();draw(a.spec,a.data,a.out)
