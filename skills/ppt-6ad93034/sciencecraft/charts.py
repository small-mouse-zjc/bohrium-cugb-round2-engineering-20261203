"""Data-backed plots, explicit transforms, and cell-level provenance."""
from __future__ import annotations
import csv
from pathlib import Path
import math

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
import numpy as np

from .common import read_json, write_json, source_path, finite, font_path, digest


def rows_from(spec, base):
    source = source_path(base, spec['data'])
    if source.suffix.lower() == '.json':
        value = read_json(source)
        rows = value[spec['records_key']] if spec.get('records_key') else value
    else:
        with source.open(encoding='utf-8-sig',newline='') as stream:
            rows = list(csv.DictReader(stream,delimiter=spec.get('delimiter','\t' if source.suffix=='.tsv' else ',')))
    if not isinstance(rows,list) or not rows or not all(isinstance(row,dict) for row in rows):
        raise ValueError('Data must contain a nonempty list of records')
    return source, rows


def render_chart(spec, target, base):
    target = Path(target)
    panels = spec.get('panels') or [spec]
    columns = int(spec.get('columns', min(2,len(panels))))
    if columns < 1:
        raise ValueError('columns must be positive')
    row_count = math.ceil(len(panels)/columns)
    style = spec.get('style',{})
    font = font_path(style.get('font_path'), str(spec))
    family = FontProperties(fname=font).get_name() if font else 'DejaVu Sans'
    rc = {'svg.fonttype':'none','pdf.fonttype':42,'font.family':family,
          'font.size':style.get('font_size',11),'axes.spines.top':False,'axes.spines.right':False}
    rc.update(style.get('rc',{}))
    provenance, warnings = [], []
    with plt.rc_context(rc):
        fig,axes=plt.subplots(row_count,columns,squeeze=False,
            figsize=spec.get('figsize',[6*columns,4.2*row_count]),layout='constrained')
        for index,panel in enumerate(panels):
            axis=axes.flat[index]
            merged={**spec,**panel}
            source,rows=rows_from(merged,base)
            kind=merged.get('kind','line')
            mapping=merged['mapping']
            x_key,y_keys=mapping['x'],mapping.get('y')
            y_keys=[y_keys] if isinstance(y_keys,str) else y_keys
            if not y_keys:
                raise ValueError('mapping.y must identify actual data columns')
            required=[x_key,*y_keys]
            group_key=mapping.get('group')
            if group_key: required.append(group_key)
            for key in required:
                if any(key not in row for row in rows): raise ValueError('Missing data column '+key)
            grouped={}
            for row_number,row in enumerate(rows, start=2):
                grouped.setdefault(str(row[group_key]) if group_key else '',[]).append((row_number,row))
            global_categories=list(dict.fromkeys(str(row[x_key]) for row in rows))
            if kind=='heatmap':
                scale=finite(merged.get('scale',1),'scale')
                offset=finite(merged.get('offset',0),'offset')
                matrix=np.array([[finite(row[col],col)*scale+offset for col in y_keys] for row in rows])
                image=axis.imshow(matrix,aspect='auto',cmap=merged.get('cmap','viridis'))
                axis.set_xticks(range(len(y_keys)),y_keys,rotation=merged.get('rotation',30),ha='right')
                axis.set_yticks(range(len(rows)),[str(row[x_key]) for row in rows])
                fig.colorbar(image,ax=axis,label=merged.get('colorbar_label',''))
                for r,row in enumerate(rows,2):
                    for col in y_keys: provenance.append({'panel':index,'file':str(source),'sha256':digest(source),'row':r,'column':col,'raw':row[col],'plotted':finite(row[col],col)*scale+offset,'scale':scale,'offset':offset})
            else:
                series_count=len(grouped)*len(y_keys)
                series_index=0
                for group,items in grouped.items():
                    for y_key in y_keys:
                        xs,ys,errs=[],[],[]
                        error_key=mapping.get('yerr')
                        if isinstance(error_key,dict): error_key=error_key.get(y_key)
                        if error_key and not merged.get('error_meaning'):
                            raise ValueError('Specify error_meaning (SD, SEM, CI, or supplied interval)')
                        for row_number,row in items:
                            raw=row[y_key]
                            if raw in (None,'','NA','NaN','nan'):
                                if merged.get('missing','error')=='drop':
                                    warnings.append(f'Dropped missing cell {source.name}:{row_number}:{y_key}')
                                    continue
                                if merged.get('missing')=='gap' and kind=='line': value=float('nan')
                                else: raise ValueError(f'Missing data at row {row_number}, {y_key}; choose an explicit missing policy')
                            else: value=finite(raw,y_key)
                            scale=finite(merged.get('scale',1),'scale')
                            offset=finite(merged.get('offset',0),'offset')
                            plotted=value*scale+offset
                            xs.append(str(row[x_key]) if merged.get('categorical') or kind in ('bar','box') else finite(row[x_key],x_key))
                            ys.append(plotted)
                            if error_key:
                                raw_error=finite(row[error_key],error_key)
                                if raw_error<0: raise ValueError('Error magnitudes must be nonnegative')
                                error=raw_error*abs(scale)
                                errs.append(error)
                            provenance.append({'panel':index,'file':str(source),'sha256':digest(source),'row':row_number,'column':y_key,
                                'x_column':x_key,'x_raw':row[x_key],'raw':raw,'plotted':plotted if math.isfinite(plotted) else None,
                                'scale':scale,'offset':offset,'error_column':error_key,'error_meaning':merged.get('error_meaning')})
                        label=' / '.join(v for v in (group,y_key) if v)
                        if merged.get('yscale')=='log' and any(math.isfinite(v) and v<=0 for v in ys):
                            raise ValueError('Log y axis requires strictly positive source-transformed values')
                        color=merged.get('colors',{}).get(label)
                        if kind=='line':
                            axis.errorbar(xs,ys,yerr=errs or None,label=label,marker=merged.get('marker','o'),color=color)
                        elif kind=='scatter':
                            axis.scatter(xs,ys,label=label,color=color,alpha=merged.get('alpha',.8))
                            if errs: axis.errorbar(xs,ys,yerr=errs,fmt='none',ecolor=color)
                        elif kind=='bar':
                            if len(set(xs))!=len(xs): raise ValueError('Repeated bar categories require an explicit aggregation plan; do not silently average')
                            categories=list(dict.fromkeys(str(row[x_key]) for row in rows))
                            width=.8/series_count
                            positions=[categories.index(v)-.4+width*(series_index+.5) for v in xs]
                            axis.bar(positions,ys,width,yerr=errs or None,label=label,color=color)
                            axis.set_xticks(range(len(categories)),categories)
                        elif kind=='box':
                            categories=[cat for cat in global_categories if cat in xs]
                            values=[[y for x,y in zip(xs,ys) if x==cat] for cat in categories]
                            width=.75/series_count
                            positions=[global_categories.index(cat)-.375+width*(series_index+.5) for cat in categories]
                            artist=axis.boxplot(values,positions=positions,widths=width*.85,patch_artist=True)
                            for box in artist['boxes']:
                                if color: box.set_facecolor(color)
                            if artist['boxes']: artist['boxes'][0].set_label(label)
                            axis.set_xticks(np.arange(len(global_categories)),global_categories)
                        else: raise ValueError('Unsupported chart kind '+kind)
                        series_index+=1
            axis.set(title=merged.get('title',''),xlabel=merged.get('xlabel',x_key),ylabel=merged.get('ylabel',''))
            for name in ('xscale','yscale','xlim','ylim'):
                if name in merged: getattr(axis,'set_'+name)(merged[name])
            if kind!='heatmap' and merged.get('legend',True): axis.legend(frameon=False)
            axis.tick_params(axis='x',labelrotation=merged.get('rotation',0))
            axis.grid(merged.get('grid',True),alpha=.2)
        for axis in list(axes.flat)[len(panels):]: axis.remove()
        if len(panels)>1 and spec.get('title'): fig.suptitle(spec['title'])
        outputs=[]
        for suffix in ('.svg','.pdf','.png'):
            dest=target.with_suffix(suffix)
            fig.savefig(dest,dpi=spec.get('dpi',300))
            outputs.append(str(dest))
        plt.close(fig)
    sidecar=target.with_suffix('.data-map.json')
    write_json(sidecar,{'values':provenance,'warnings':warnings,'plan':spec})
    return outputs+[str(sidecar)]
