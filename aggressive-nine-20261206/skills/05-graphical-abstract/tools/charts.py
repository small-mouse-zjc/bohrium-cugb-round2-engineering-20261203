"""Plot source tables with a row-to-artist ledger and reproducible styling."""
import argparse
import csv
import json
import math
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from evidence import read, write, digest, font_path


def table(path, sheet=None):
    path=Path(path)
    if path.suffix.lower() in {'.xlsx','.xlsm'}:
        from openpyxl import load_workbook
        workbook=load_workbook(path,read_only=True,data_only=True)
        ws=workbook[sheet] if sheet else workbook.active
        values=iter(ws.values);columns=[str(v) for v in next(values)]
        return columns,[dict(zip(columns,row)) for row in values],{'sheet':ws.title,'header_row':1}
    if path.suffix.lower()=='.json':
        values=read(path)
        if isinstance(values,dict):values=values['records']
        return list(values[0]),values,{'format':'json_records'}
    with path.open(encoding='utf-8-sig',newline='') as handle:
        reader=csv.DictReader(handle,delimiter='\t' if path.suffix.lower()=='.tsv' else ',')
        return list(reader.fieldnames or []),list(reader),{'format':path.suffix,'header_row':1}


def numeric(raw,transform,missing):
    if raw is None or str(raw).strip().lower() in {'','na','nan','n/a','null'}:
        if missing=='error':raise ValueError('Missing value: declare skip/gap, never impute silently')
        return float('nan')
    v=float(raw)
    if not math.isfinite(v):raise ValueError('Nonfinite source number')
    scale=float(transform.get('scale',1));offset=float(transform.get('offset',0))
    if scale==0:raise ValueError('Zero transform scale')
    v=v*scale+offset
    if transform.get('log10'):
        if v<=0:raise ValueError('log10 requires positive values')
        v=math.log10(v)
    return v


def build(spec,data,out):
    columns,rows,source_meta=table(data,spec.get('sheet'))
    panels=spec.get('panels') or [spec]
    width=float(spec.get('width_mm',180)); height=float(spec.get('height_mm',max(80,68*len(panels))))
    if min(width,height)<=0:raise ValueError('Physical dimensions must be positive')
    text=json.dumps(spec,ensure_ascii=False)+''.join(str(v) for row in rows[:100] for v in row.values())
    fp=font_path(text,spec.get('font_path'));font_manager.fontManager.addfont(fp)
    plt.rcParams.update({'font.family':font_manager.FontProperties(fname=fp).get_name(),
                         'svg.fonttype':'none','pdf.fonttype':42,'font.size':float(spec.get('font_pt',9)),
                         'axes.spines.top':False,'axes.spines.right':False,'axes.linewidth':.7})
    ncols=int(spec.get('panel_columns',1));nrows=math.ceil(len(panels)/ncols)
    fig,axes=plt.subplots(nrows,ncols,figsize=(width/25.4,height/25.4),squeeze=False,layout='constrained')
    ledger=[];warnings=[];palette=spec.get('colors',['#0072B2','#D55E00','#009E73','#CC79A7','#E69F00','#56B4E9'])
    for panel_index,p in enumerate(panels):
        ax=axes.flat[panel_index];kind=p.get('kind','line');xcol=p.get('x');series=p.get('series',[])
        if not series and kind!='heatmap':raise ValueError('Declare actual y series columns')
        needed=[xcol] if xcol else []
        for s in series:
            needed.extend([s['column']]+[s[k] for k in ('error','low','high') if s.get(k)])
        needed.extend(p.get('columns',[]))
        if any(c not in columns for c in needed):raise ValueError('Missing source columns: '+str(set(needed)-set(columns)))
        x_numeric=bool(p.get('x_numeric',False));missing=p.get('missing','error')
        labels=[str(row[xcol]) for row in rows] if xcol else [str(i+1) for i in range(len(rows))]
        xs=np.array([numeric(row[xcol],p.get('x_transform',{}),missing) for row in rows]) if x_numeric else np.arange(len(rows))
        if kind=='bar' and len(labels)!=len(set(labels)) and not p.get('replicates'):
            raise ValueError('Repeated bar categories: choose explicit replicate/aggregation policy; helper never silently averages')
        if kind=='heatmap':
            values=np.array([[numeric(row[c],p.get('transform',{}),missing) for c in p['columns']] for row in rows])
            image=ax.imshow(np.ma.masked_invalid(values),aspect='auto',cmap=p.get('cmap','viridis'),vmin=p.get('vmin'),vmax=p.get('vmax'))
            ax.set_xticks(np.arange(len(p['columns'])),p['columns'],rotation=45,ha='right');ax.set_yticks(np.arange(len(labels)),labels)
            fig.colorbar(image,ax=ax,label=p.get('color_label',''))
            for i,row in enumerate(rows):
                for j,c in enumerate(p['columns']):ledger.append({'panel':panel_index+1,'artist':f'cell-{i}-{j}','source_row':i+2,'column':c,'raw':row[c],'encoded':None if not np.isfinite(values[i,j]) else float(values[i,j])})
        else:
            for j,s in enumerate(series):
                transform=s.get('transform',{});ys=np.array([numeric(row[s['column']],transform,missing) for row in rows]); color=s.get('color',palette[j%len(palette)])
                name=s.get('name',s['column']);error=None
                if s.get('error'):
                    if transform.get('log10'):raise ValueError('Log transform with error needs explicitly transformed low/high endpoints')
                    vals=[numeric(row[s['error']],{},missing) for row in rows]
                    if any(v<0 for v in vals if math.isfinite(v)):raise ValueError('Negative uncertainty')
                    if not s.get('error_meaning'):raise ValueError('Declare SD, SEM, CI or other supplied uncertainty meaning')
                    error=np.array(vals)*abs(float(transform.get('scale',1)))
                if s.get('low') or s.get('high'):
                    if not s.get('low') or not s.get('high'):raise ValueError('Supply both uncertainty bounds')
                    low=np.array([numeric(row[s['low']],transform,missing) for row in rows]);high=np.array([numeric(row[s['high']],transform,missing) for row in rows])
                    error=np.vstack([ys-low,high-ys])
                    if np.any(error<0):raise ValueError('Uncertainty bounds do not bracket actual value')
                ids=[]
                if kind=='bar':
                    barwidth=.8/len(series);xx=xs+(j-(len(series)-1)/2)*barwidth
                    bars=ax.bar(xx,ys,width=barwidth,label=name,color=color,yerr=error,capsize=2)
                    for i,bar in enumerate(bars):bar.set_gid(f'p{panel_index+1}-s{j+1}-r{i+2}');ids.append(bar.get_gid())
                elif kind in {'line','scatter'}:
                    if kind=='line':
                        line,=ax.plot(xs,ys,'o-',label=name,color=color,linewidth=1.2,markersize=3);line.set_gid(f'p{panel_index+1}-series-{j+1}')
                    else:
                        collection=ax.scatter(xs,ys,label=name,c=color,s=float(s.get('size',20)));collection.set_gid(f'p{panel_index+1}-series-{j+1}')
                    if error is not None:ax.errorbar(xs,ys,yerr=error,fmt='none',color=color,capsize=2,linewidth=.8)
                elif kind=='box':
                    finite=ys[np.isfinite(ys)]
                    if not len(finite):raise ValueError('Empty box distribution')
                    ax.boxplot([finite],positions=[j],widths=.55,patch_artist=True,boxprops={'facecolor':color},tick_labels=[name])
                else:raise ValueError('Unsupported chart kind; extend from actual data instead of substituting a different plot')
                for i,row in enumerate(rows):
                    ledger.append({'panel':panel_index+1,'series':name,'artist':ids[i] if ids else f'p{panel_index+1}-series-{j+1}',
                                   'source_row':i+2,'x_column':xcol,'x_raw':row.get(xcol),'x_encoded':float(xs[i]),
                                   'y_column':s['column'],'y_raw':row[s['column']],'y_encoded':None if not np.isfinite(ys[i]) else float(ys[i]),
                                   'transform':transform,'uncertainty_column':s.get('error'),'uncertainty_meaning':s.get('error_meaning')})
            if kind!='box':
                if not x_numeric:ax.set_xticks(xs,labels,rotation=float(p.get('tick_rotation',0)))
                if len(series)>1:ax.legend(frameon=False,loc=p.get('legend_location','best'))
            else:ax.set_xticks(np.arange(len(series)),[s.get('name',s['column']) for s in series])
        ax.set(title=p.get('title',''),xlabel=p.get('x_label',xcol or ''),ylabel=p.get('y_label',''))
        if p.get('y_scale'):ax.set_yscale(p['y_scale'])
        if p.get('x_scale'):ax.set_xscale(p['x_scale'])
        if p.get('x_limits'):ax.set_xlim(p['x_limits'])
        if p.get('y_limits'):ax.set_ylim(p['y_limits'])
        for sig in p.get('annotations',[]):
            if not sig.get('source'):raise ValueError('Annotations/significance require source evidence')
            ax.annotate(sig['text'],xy=sig['xy'],xytext=sig.get('xytext'),textcoords=sig.get('textcoords','data'))
        ax.grid(axis='y',alpha=.16);ax.set_axisbelow(True)
    for ax in list(axes.flat)[len(panels):]:ax.set_visible(False)
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    fig.canvas.draw()
    bbox=fig.bbox;renderer=fig.canvas.get_renderer()
    for t in fig.findobj(matplotlib.text.Text):
        if not t.get_visible() or not t.get_text():continue
        tb=t.get_window_extent(renderer)
        if tb.x0 < bbox.x0-2 or tb.y0 < bbox.y0-2 or tb.x1 > bbox.x1+2 or tb.y1 > bbox.y1+2:warnings.append('Text may clip: '+t.get_text())
    for ext in ('svg','pdf','png'):fig.savefig(out/f'figure.{ext}',dpi=int(spec.get('dpi',300)))
    plt.close(fig)
    write(out/'source-map.json',{'data':str(data),'sha256':digest(data),'source_metadata':source_meta,'records':ledger,
                              'spec':spec,'font_path':fp,'size_mm':[width,height],'color_space':'RGB','warnings':warnings,
                              'review':'Open PNG; verify source values, tick units, errors, legend, all panels. CMYK requires explicit verified conversion if requested.'})
    print(json.dumps({'records':len(ledger),'warnings':warnings,'out':str(out)}))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--spec',required=True);p.add_argument('--data',required=True);p.add_argument('--out',required=True);a=p.parse_args();build(read(a.spec),a.data,a.out)
