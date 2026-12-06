"""Constraint based, source-addressable SVG drawing for scientific graphs."""
import argparse
import collections
import json
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from html import escape
import networkx as nx

def text_size(value):
    return sum(1.0 if ord(c) > 255 else 0.57 for c in str(value))

def load(path):
    data=json.loads(Path(path).read_text(encoding='utf-8-sig'))
    nodes=data.get('nodes',[]); edges=data.get('edges',[])
    ids=[n.get('id') for n in nodes]
    if not nodes or len(ids)!=len(set(ids)) or any(not x for x in ids):
        raise ValueError('Node ids must be nonempty and unique.')
    known=set(ids)
    for n in nodes:
        if not n.get('label') or not n.get('sources'):
            raise ValueError('Node needs a label and evidence sources: '+str(n.get('id')))
    allowed={'flow','activation','inhibition','binding','modification','containment','association','material','signal','data','control','dependency','feedback'}
    for e in edges:
        if e.get('from') not in known or e.get('to') not in known or e.get('type') not in allowed or not e.get('sources'):
            raise ValueError('Edge endpoint/type/evidence invalid: '+str(e))
        if e['from']==e['to'] and e['type']!='feedback':
            raise ValueError('Self-loop must be explicit feedback.')
    return data

def layers(data):
    nodes=data['nodes']; edges=data.get('edges',[])
    order={n['id']:i for i,n in enumerate(nodes)}
    graph=nx.DiGraph(); graph.add_nodes_from(order)
    graph.add_edges_from((e['from'],e['to']) for e in edges if e['type']!='containment')
    components=list(nx.strongly_connected_components(graph)); comp={node:i for i,part in enumerate(components) for node in part}
    dag=nx.DiGraph(); dag.add_nodes_from(range(len(components)))
    dag.add_edges_from((comp[a],comp[b]) for a,b in graph.edges if comp[a]!=comp[b])
    depth={c:0 for c in dag}
    for c in nx.topological_sort(dag):
        for nxt in dag.successors(c): depth[nxt]=max(depth[nxt],depth[c]+1)
    groups=collections.defaultdict(list)
    byid={n['id']:n for n in nodes}
    for node in order: groups[int(byid[node].get('rank',depth[comp[node]]))].append(node)
    # Barycentric passes limit line crossings without freezing positions.
    for level in sorted(groups)[1:]:
        above={node:i for prior in sorted(groups) if prior<level for i,node in enumerate(groups[prior])}
        groups[level].sort(key=lambda n:(sum(above.get(p,order[p]) for p in graph.predecessors(n))/max(1,len(list(graph.predecessors(n)))),order[n]))
    return groups,graph

def layout(data):
    nodes=data['nodes']; byid={n['id']:n for n in nodes}
    groups,graph=layers(data)
    unit=float(data.get('font_px',17)); minw=max(154,unit*7.8)
    dimensions={}
    for n in nodes:
        equipment=n.get('kind') in {'pump','source','vessel','reactor','reservoir','detector','measurement','valve'}
        w=max(minw,min(560,text_size(n['label'])*unit*.76+44+(42 if equipment else 0)))
        usable=max(1,(w-30-(42 if equipment else 0))/(unit*.75))
        line_count=len(wrap_label(n['label'],usable))
        dimensions[n['id']]=(w,max(64,unit*(line_count*1.2+1.4)))
    colgap=max(115,unit*6); rowgap=max(48,unit*2.3)
    columns={}; cursor=42
    for layer,members in sorted(groups.items()):
        w=max(dimensions[n][0] for n in members)
        columns[layer]=(cursor,w)
        cursor+=w+colgap
    # Reserve a channel per feedback edge, and enough rows for the legend.
    reserve=90+20*len({e['type'] for e in data.get('edges',[])})
    height=max((sum(dimensions[n][1] for n in members)+rowgap*(len(members)-1) for members in groups.values()),default=0)+reserve
    positions={}
    for layer,members in sorted(groups.items()):
        total=sum(dimensions[n][1] for n in members)+rowgap*(len(members)-1)
        y=50+(height-reserve-total)/2
        for n in members:
            w,h=dimensions[n]; x=columns[layer][0]+(columns[layer][1]-w)/2
            positions[n]=(x,y,w,h); y+=h+rowgap
    return positions,(cursor-colgap+42,height),graph

def color_map(data):
    palette=data.get('palette') or {'flow':'#416b91','activation':'#207960','inhibition':'#b54747','binding':'#8858a0','modification':'#b57429','material':'#36729a','signal':'#8352a5','data':'#16806b','control':'#b17724','dependency':'#557095','feedback':'#7a61a0','association':'#7f8793','containment':'#707070'}
    return palette

def route(a,b,occupied,same_layer=False,channel=0):
    ax,ay,aw,ah=a; bx,by,bw,bh=b
    start=(ax+aw,ay+ah/2); end=(bx,by+bh/2)
    if start[0]<end[0]-22 and not same_layer:
        candidates=[(start[0]+end[0])/2+k*16 for k in range(-6,7)]
        def penalty(mid):
            segments=[(start[0],start[1],mid,start[1]),(mid,start[1],mid,end[1]),(mid,end[1],end[0],end[1])]
            total=0
            for key,rect in occupied.items():
                if rect==a or rect==b: continue
                x,y,w,h=rect
                for x1,y1,x2,y2 in segments:
                    if min(x1,x2)<x+w+8 and max(x1,x2)>x-8 and min(y1,y2)<y+h+8 and max(y1,y2)>y-8: total+=1
            return total
        mid=min(candidates,key=lambda v:(penalty(v),abs(v-(start[0]+end[0])/2)))
        return f'M {start[0]:.1f} {start[1]:.1f} H {mid:.1f} V {end[1]:.1f} H {end[0]:.1f}'
    # Feedback and cyclic edges use an outer channel, clear of all nodes.
    via=max(y+h for x,y,w,h in occupied.values())+24+channel*14
    return f'M {ax+aw/2:.1f} {ay+ah:.1f} V {via:.1f} H {bx+bw/2:.1f} V {by+bh:.1f}'

def wrap_label(label,maxunits):
    lines=[];current=''
    for word in re.findall(r'[\u2e80-\uffff]|[^\s\u2e80-\uffff]+|\s+',label):
        if current and text_size(current+word)>maxunits:lines.append(current.strip());current=word
        else:current+=word
    if current.strip():lines.append(current.strip())
    return lines

def component(kind,x,y,w,h,color):
    # Reusable normalized equipment glyphs; every instance retains its own label,
    # sources and connection semantics. No apparatus topology is baked in.
    cx=x+30;cy=y+h/2
    outer=f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="11" fill="{color}" stroke="#637d96" stroke-width="1.5"/>'
    if kind in {'pump','source'}:
        return outer+f'<circle cx="{cx}" cy="{cy}" r="14" fill="white" stroke="#637d96"/><path d="M {cx-6} {cy+7} L {cx+7} {cy} L {cx-6} {cy-7} Z" fill="#637d96"/>'
    if kind in {'vessel','reactor','reservoir'}:
        return outer+f'<path d="M {cx-12} {cy-13} V {cy+10} Q {cx-12} {cy+14} {cx-7} {cy+14} H {cx+7} Q {cx+12} {cy+14} {cx+12} {cy+10} V {cy-13}" fill="white" stroke="#637d96" stroke-width="1.5"/><path d="M {cx-10} {cy+3} H {cx+10}" stroke="#78a7b7"/>'
    if kind in {'detector','measurement'}:
        return outer+f'<rect x="{cx-15}" y="{cy-13}" width="30" height="26" rx="3" fill="white" stroke="#637d96"/><path d="M {cx-12} {cy+3} l 6 -5 l 5 6 l 6 -9 l 6 4" fill="none" stroke="#16806b"/>'
    if kind=='valve':
        return outer+f'<path d="M {cx-13} {cy-11} L {cx+13} {cy+11} V {cy-11} L {cx-13} {cy+11} Z" fill="white" stroke="#637d96"/>'
    return outer

def build(data):
    pos,(width,height),graph=layout(data); palette=color_map(data)
    unit=int(data.get('font_px',17)); title=data.get('title','')
    extra=52 if title else 0; width=max(width,480,text_size(title)*22*.8+90); height+=extra
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.0f}" height="{height:.0f}" viewBox="0 0 {width:.0f} {height:.0f}" role="img" aria-label="{escape(title)}">',
           '<defs>'+''.join(f'<marker id="arrow-{k}" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto"><path d="M 0 0 L 10 4 L 0 8 z" fill="{c}"/></marker><marker id="bar-{k}" markerWidth="8" markerHeight="12" refX="4" refY="6" orient="auto"><path d="M 4 0 V 12" stroke="{c}" stroke-width="2"/></marker>' for k,c in palette.items())+'</defs>',
           '<rect width="100%" height="100%" fill="white"/>']
    if title: parts.append(f'<text x="38" y="35" font-family="sans-serif" font-size="22" font-weight="700" fill="#1d2b39">{escape(title)}</text>')
    shift=extra
    # Compartments and phase bands are inferred from node membership, not fixed coordinates.
    compartments=collections.defaultdict(list)
    for n in data['nodes']:
        if n.get('compartment'): compartments[n['compartment']].append(n['id'])
    for label,ids in compartments.items():
        if len(ids)<2: continue
        bounds=[pos[i] for i in ids]
        x=min(r[0] for r in bounds)-18;y=min(r[1] for r in bounds)-20+shift
        right=max(r[0]+r[2] for r in bounds)+18;bottom=max(r[1]+r[3] for r in bounds)+20+shift
        parts.append(f'<g data-compartment="{escape(label)}"><rect x="{x:.1f}" y="{y:.1f}" width="{right-x:.1f}" height="{bottom-y:.1f}" rx="18" fill="#eef5fb" fill-opacity="0.5" stroke="#bbcbdb" stroke-dasharray="6 5"/><text x="{x+10:.1f}" y="{y+17:.1f}" font-size="12" fill="#49647d">{escape(label)}</text></g>')
    for i,e in enumerate(data.get('edges',[])):
        kind=e['type']; color=palette.get(kind,'#596678'); a=pos[e['from']]; b=pos[e['to']]
        aa=(a[0],a[1]+shift,a[2],a[3]);bb=(b[0],b[1]+shift,b[2],b[3])
        occupied={n:(r[0],r[1]+shift,r[2],r[3]) for n,r in pos.items()}
        d=route(aa,bb,occupied,same_layer=abs(a[0]-b[0])<40,channel=i)
        backwards=not (aa[0]+aa[2]<bb[0]-22 and abs(a[0]-b[0])>=40)
        ex,ey=(bb[0]+bb[2]/2,bb[1]+bb[3]) if backwards else (bb[0],bb[1]+bb[3]/2)
        if kind=='inhibition':
            endpoint=f'<path d="M {ex-10:.1f} {ey-2:.1f} H {ex+10:.1f}" stroke="{color}" stroke-width="3"/>' if backwards else f'<path d="M {ex-2:.1f} {ey-10:.1f} V {ey+10:.1f}" stroke="{color}" stroke-width="3"/>'
        elif kind in {'association','binding','containment'}:endpoint=''
        else:
            tip=f'{ex:.1f},{ey:.1f} {ex-7:.1f},{ey+10:.1f} {ex+7:.1f},{ey+10:.1f}' if backwards else f'{ex:.1f},{ey:.1f} {ex-10:.1f},{ey-7:.1f} {ex-10:.1f},{ey+7:.1f}'
            endpoint=f'<polygon points="{tip}" fill="{color}"/>'
        dash='stroke-dasharray="7 5"' if kind in {'association','feedback'} else ''
        parts.append(f'<g id="edge-{i}" data-from="{escape(e["from"])}" data-to="{escape(e["to"])}" data-type="{kind}" data-sources="{escape(json.dumps(e["sources"],ensure_ascii=False))}"><path d="{d}" fill="none" stroke="{color}" stroke-width="2.3" {dash}/>{endpoint}</g>')
        if e.get('label'):
            tx=(aa[0]+aa[2]+bb[0])/2;ty=(aa[1]+aa[3]/2+bb[1]+bb[3]/2)/2-9
            parts.append(f'<text x="{tx}" y="{ty}" text-anchor="middle" font-size="12" fill="{color}" stroke="white" stroke-width="4" paint-order="stroke">{escape(e["label"])}</text>')
    for n in data['nodes']:
        x,y,w,h=pos[n['id']];y+=shift;kind=n.get('kind','entity')
        fill={'process':'#e8f5f1','measurement':'#fff3de','equipment':'#e9f0fa','molecule':'#f0ebfa','source':'#edf4fa','result':'#e5f5ec'}.get(kind,'#f3f6f9')
        equipment=kind in {'pump','source','vessel','reactor','reservoir','detector','measurement','valve'}
        label=n['label']; maxunits=max(1,(w-30-(42 if equipment else 0))/(unit*.75));lines=wrap_label(label,maxunits)
        parts.append(f'<g id="node-{escape(n["id"])}" data-kind="{escape(kind)}" data-sources="{escape(json.dumps(n["sources"],ensure_ascii=False))}">'+component(kind,x,y,w,h,fill))
        baseline=y+h/2-(len(lines)-1)*unit*.55
        for j,line in enumerate(lines):parts.append(f'<text x="{x+(w+(42 if equipment else 0))/2:.1f}" y="{baseline+j*unit*1.1:.1f}" text-anchor="middle" font-size="{unit}" font-family="sans-serif" fill="#182b3b">{escape(line)}</text>')
        parts.append('</g>')
    legends=[]
    for e in data.get('edges',[]):
        if e['type'] not in legends:legends.append(e['type'])
    if legends:
        parts.append('<g id="legend">')
        x=30;y=height-18-20*(len(legends)-1)
        for key in legends:
            col=palette.get(key,'#596678')
            symbol=f'<path d="M {x+19} {y-12} V {y+2}" stroke="{col}" stroke-width="2"/>' if key=='inhibition' else ('' if key in {'binding','association','containment'} else f'<polygon points="{x+23},{y-5} {x+14},{y-10} {x+14},{y}" fill="{col}"/>')
            parts.append(f'<line x1="{x}" y1="{y-5}" x2="{x+20}" y2="{y-5}" stroke="{col}" stroke-width="2"/>{symbol}<text x="{x+30}" y="{y}" font-size="12" font-family="sans-serif">{escape(key)}</text>')
            y+=20
        parts.append('</g>')
    parts.append('</svg>')
    return ''.join(parts),{'width':width,'height':height,'nodes':pos,'edges':len(data.get('edges',[])),'groups':{k:v for k,v in layers(data)[0].items()}}

def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest='cmd',required=True)
    b=sub.add_parser('build');b.add_argument('--spec',required=True);b.add_argument('--out',required=True)
    e=sub.add_parser('edit');e.add_argument('--svg',required=True);e.add_argument('--node',required=True);e.add_argument('--label',required=True);e.add_argument('--out',required=True)
    a=p.parse_args()
    if a.cmd=='build':
        data=load(a.spec);svg,report=build(data);out=Path(a.out);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(svg,encoding='utf-8');out.with_suffix('.layout.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({'svg':str(out),'nodes':len(data['nodes']),'edges':len(data.get('edges',[]))}))
    else:
        tree=ET.parse(a.svg);ns={'s':'http://www.w3.org/2000/svg'};group=tree.find(f'.//s:g[@id="node-{a.node}"]',ns)
        if group is None:raise ValueError('Node absent; preserve source and refuse guessed edit')
        labels=group.findall('s:text',ns)
        if not labels:raise ValueError('No editable label')
        rect=group.find('s:rect',ns)
        if text_size(a.label)*float(labels[0].get('font-size'))*.75>float(rect.get('width'))-22:raise ValueError('New label needs relayout; regenerate full graph from spec')
        labels[0].text=a.label
        for excess in labels[1:]:group.remove(excess)
        tree.write(a.out,encoding='unicode',xml_declaration=True)
        print(json.dumps({'edited_node':a.node,'out':a.out,'other_node_groups':len(tree.findall('.//s:g',ns))-1}))
if __name__=='__main__':main()
