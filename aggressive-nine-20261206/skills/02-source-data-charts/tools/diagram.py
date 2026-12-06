"""Compile an evidence graph to editable SVG with measured multi-candidate layout."""
import argparse
import heapq
import html
import json
import math
import random
import re
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
import networkx as nx
from PIL import ImageFont
from evidence import read, write, font_path, digest

RELATIONS = {'activation', 'inhibition', 'binding', 'association', 'phosphorylation',
             'ubiquitination', 'recruitment', 'transport', 'material', 'energy',
             'signal', 'data', 'sequence', 'uncertain', 'bidirectional'}
COLORS = {'material': '#137C76', 'energy': '#B56514', 'signal': '#6E4CA5',
          'data': '#416FA7', 'inhibition': '#B23A48', 'uncertain': '#6F7881'}


def wrap(text, font, maxwidth):
    lines = []
    for para in str(text).split('\n'):
        line = ''
        for token in re.findall(r'[A-Za-z0-9_α-ωΑ-Ω.+/−-]+\s*|[^\x00-\x7f]|\s+|.', para):
            if line and font.getlength(line+token) > maxwidth:
                lines.append(line.strip()); line = token.lstrip()
            else: line += token
        lines.append(line.strip())
    return lines or ['']


def load(spec):
    nodes = spec.get('nodes', []); edges = spec.get('edges', [])
    ids = [n['id'] for n in nodes]
    if not ids or len(ids) != len(set(ids)): raise ValueError('Nodes require unique nonempty IDs')
    for n in nodes:
        if not n.get('label') or not n.get('sources'): raise ValueError('Each node needs its actual label and evidence locators')
    for e in edges:
        if e['source'] not in ids or e['target'] not in ids: raise ValueError('Unknown relation endpoint')
        if e.get('type') not in RELATIONS: raise ValueError('Declare a supported relation type, never silently reinterpret it')
        if not e.get('sources'): raise ValueError('Every relation needs evidence')
        if e['type'] == 'transport' and not e.get('label'): raise ValueError('Transport needs cargo/location label')
        for endpoint in ('source', 'target'):
            node = next(n for n in nodes if n['id'] == e[endpoint])
            port = e.get(endpoint+'_port')
            if port and port not in node.get('ports', {}): raise ValueError('Named connection port does not exist: '+port)
    return nodes, edges


def overlap(a, b, pad=0):
    return a[0] < b[0]+b[2]+pad and b[0] < a[0]+a[2]+pad and a[1] < b[1]+b[3]+pad and b[1] < a[1]+a[3]+pad


def segment_hits(a, b, box, pad=10):
    x, y, w, h = box
    x -= pad; y -= pad; w += 2*pad; h += 2*pad
    if a[0] == b[0]: return x < a[0] < x+w and max(min(a[1],b[1]), y) < min(max(a[1],b[1]), y+h)
    if a[1] == b[1]: return y < a[1] < y+h and max(min(a[0],b[0]), x) < min(max(a[0],b[0]), x+w)
    return False


def crossings(a,b,c,d):
    def cross(p,q,r): return (q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0])
    return cross(a,b,c)*cross(a,b,d) < 0 and cross(c,d,a)*cross(c,d,b) < 0


def route(start, end, obstacles):
    """Orthogonal visibility grid, A* with bend cost. Ports sit outside node boundaries."""
    xs = sorted(set([start[0], end[0]] + [v for x,y,w,h in obstacles for v in (x-18,x+w+18)]))
    ys = sorted(set([start[1], end[1]] + [v for x,y,w,h in obstacles for v in (y-18,y+h+18)]))
    si=(xs.index(start[0]),ys.index(start[1])); ti=(xs.index(end[0]),ys.index(end[1]))
    queue=[(0,0,si,0)]; best={(si,0):0}; parent={}; final=None
    while queue:
        _,cost,here,direction=heapq.heappop(queue)
        if cost > best.get((here,direction),math.inf): continue
        if here == ti: final=(here,direction); break
        for dx,dy,nd in [(1,0,1),(-1,0,1),(0,1,2),(0,-1,2)]:
            nxt=(here[0]+dx,here[1]+dy)
            if not (0 <= nxt[0] < len(xs) and 0 <= nxt[1] < len(ys)): continue
            a=(xs[here[0]],ys[here[1]]); b=(xs[nxt[0]],ys[nxt[1]])
            if any(segment_hits(a,b,box,pad=0) for box in obstacles): continue
            nc=cost+abs(a[0]-b[0])+abs(a[1]-b[1])+(26 if direction and direction!=nd else 0)
            key=(nxt,nd)
            if nc < best.get(key,math.inf):
                best[key]=nc;parent[key]=(here,direction)
                heuristic=abs(b[0]-end[0])+abs(b[1]-end[1])
                heapq.heappush(queue,(nc+heuristic,nc,nxt,nd))
    if final is None: raise ValueError('No obstacle-free route; enlarge layout gaps')
    points=[];current=final
    while True:
        here=current[0];points.append((xs[here[0]],ys[here[1]]))
        if current not in parent: break
        current=parent[current]
    points.reverse(); simplified=[]
    for p in points:
        if len(simplified)>=2 and ((simplified[-2][0]==simplified[-1][0]==p[0]) or (simplified[-2][1]==simplified[-1][1]==p[1])): simplified.pop()
        simplified.append(p)
    return simplified


def endpoint(node, box, other, port=None):
    x,y,w,h=box
    if port:
        u,v=node['ports'][port]
        if not (0<=u<=1 and 0<=v<=1): raise ValueError('Port coordinates must be normalized')
        return (x+w*u,y+h*v)
    ox,oy,ow,oh=other; dx=ox+ow/2-x-w/2;dy=oy+oh/2-y-h/2
    if abs(dx)>abs(dy): return (x+w if dx>0 else x,y+h/2)
    return (x+w/2,y+h if dy>0 else y)


def layout(spec, nodes, edges, font):
    g=nx.DiGraph();g.add_nodes_from(n['id'] for n in nodes);g.add_edges_from((e['source'],e['target']) for e in edges)
    # Build a forward skeleton for ranking only. All original feedback edges remain in the drawing.
    skeleton=nx.DiGraph();skeleton.add_nodes_from(g)
    for e in edges:
        a,b=e['source'],e['target']
        if a!=b and not nx.has_path(skeleton,b,a):skeleton.add_edge(a,b)
    ranks={}
    for node in nx.topological_sort(skeleton):ranks[node]=max([ranks[p]+1 for p in skeleton.predecessors(node)]+[0])
    columns=int(spec.get('max_columns',max(2,round(math.sqrt(len(nodes)*1.5)))))
    if max(ranks.values())>=columns:
        ranks={node:rank%columns for node,rank in ranks.items()}
    mapping={n:n for n in g}; dimensions={}; textlines={}
    for n in nodes:
        lines=wrap(n['label'],font,float(spec.get('max_label_width',240)))
        w=max(132,max(font.getlength(s) for s in lines)+42); h=max(64,len(lines)*font.size*1.35+30)
        if n.get('symbol'): h+=64
        dimensions[n['id']]=(w,h);textlines[n['id']]=lines
    groups=spec.get('compartments') or sorted(set(n.get('compartment','') for n in nodes))
    groups=[x['id'] if isinstance(x,dict) else x for x in groups]
    for n in nodes:
        if n.get('compartment','') not in groups: groups.append(n.get('compartment',''))
    byid={n['id']:n for n in nodes}; candidates=[]
    for trial in range(int(spec.get('candidates',24))):
        rng=random.Random(int(spec.get('seed',721))+trial); cells=defaultdict(list)
        for n in nodes: cells[(n.get('compartment',''),ranks[mapping[n['id']]])].append(n['id'])
        maxrank=max(ranks.values()); widths=[max([dimensions[n['id']][0] for n in nodes if ranks[mapping[n['id']]]==r]+[140]) for r in range(maxrank+1)]
        xpos=[64]
        for w in widths[:-1]: xpos.append(xpos[-1]+w+110+trial%3*12)
        boxes={}; regions={};ybase=90
        for group in groups:
            heights=[]
            for rank in range(maxrank+1):
                ids=cells[(group,rank)];rng.shuffle(ids)
                # Candidate order follows neighboring barycentres, with varying ties.
                if trial%3 and rank:
                    ids.sort(key=lambda i: sum(boxes[p][1] for p in g.predecessors(i) if p in boxes)/max(1,sum(p in boxes for p in g.predecessors(i))))
                yy=ybase+40
                for i in ids:
                    w,h=dimensions[i];boxes[i]=(xpos[rank],yy,w,h);yy+=h+60
                heights.append(yy-ybase)
            height=max(heights+[120])+18
            regions[group]=(42,ybase,xpos[-1]+widths[-1]-20,height)
            ybase+=height+38
        routed=[];score=0
        for index,e in enumerate(edges):
            s,t=e['source'],e['target'];start=endpoint(byid[s],boxes[s],boxes[t],e.get('source_port'));end=endpoint(byid[t],boxes[t],boxes[s],e.get('target_port'))
            obstacles=list(boxes.values())
            if s==t:
                x,y,w,h=boxes[s];start=(x+w,y+h*.35);end=(x+w,y+h*.7)
                points=[start,(x+w+40,y+h*.35),(x+w+40,y-35),(x+w+65,y-35),(x+w+65,y+h*.7),end]
            else: points=route(start,end,obstacles)
            score+=sum(math.dist(a,b) for a,b in zip(points,points[1:]))+len(points)*12
            for prev in routed:
                score+=sum(170 for a,b in zip(points,points[1:]) for c,d in zip(prev['points'],prev['points'][1:]) if crossings(a,b,c,d))
            routed.append({'id':e.get('id',f'edge-{index+1}'),'points':points,'edge':e})
        candidates.append({'trial':trial,'score':score,'boxes':boxes,'regions':regions,'routes':routed,'width':xpos[-1]+widths[-1]+90,'height':ybase+100})
    chosen=min(candidates,key=lambda x:x['score'])
    chosen['candidates']=[{'trial':c['trial'],'score':c['score']} for c in candidates]
    chosen['textlines']=textlines
    return chosen


def symbol(kind, x,y,w,h):
    """Reusable apparatus primitives; not complete experimental scenes."""
    cx=x+w/2;cy=y+38; r=23
    if kind in {'vessel','reactor','flask'}:
        return f'<path d="M {cx-8},{cy-29} v18 l-20,32 q-3,6 5,6 h30 q8,0 5,-6 l-20,-32 v-18 Z" fill="#D9EEEB"/>'
    if kind in {'pump','compressor'}: return f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#DBEAF3"/><path d="M {cx-10},{cy-12} l24,12 l-24,12 Z" fill="#416FA7"/>'
    if kind in {'valve'}: return f'<path d="M {cx-25},{cy-16} L{cx+25},{cy+16} V{cy-16} L{cx-25},{cy+16} Z" fill="#F6E8CE"/>'
    if kind in {'sensor','detector'}: return f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#E7DFF1"/><path d="M{cx},{cy} l14,-14 M{cx-14},{cy+12} h28"/>'
    if kind in {'heater'}: return f'<path d="M{cx-26},{cy} l8,-16 l8,32 l8,-32 l8,32 l8,-16" fill="none"/>'
    if kind in {'filter','membrane'}: return f'<rect x="{cx-25}" y="{cy-20}" width="50" height="40" fill="#F0F1E9"/><path d="M{cx-12},{cy-20} v40 M{cx},{cy-20} v40 M{cx+12},{cy-20} v40"/>'
    if kind in {'molecule','protein'}: return f'<ellipse cx="{cx}" cy="{cy}" rx="38" ry="22" fill="#DDEBE4"/>'
    return f'<rect x="{cx-26}" y="{cy-20}" width="52" height="40" rx="8" fill="#E4EAF1"/>'


def build(spec, out):
    nodes,edges=load(spec);labeltext=''.join(n['label'] for n in nodes)
    fp=font_path(labeltext,spec.get('font_path'));font=ImageFont.truetype(fp,int(spec.get('font_size',18)))
    result=layout(spec,nodes,edges,font); esc=lambda x:html.escape(str(x),quote=True)
    family=font.getname()[0];width=result['width'];height=result['height']
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
           '<defs><marker id="arrow" viewBox="0 0 12 12" refX="11" refY="6" markerWidth="10" markerHeight="10" orient="auto-start-reverse"><path d="M1,1 L11,6 L1,11 Z" fill="#314F63"/></marker><marker id="bar" viewBox="0 0 12 16" refX="10" refY="8" markerWidth="8" markerHeight="14" orient="auto"><path d="M10,1 V15" stroke="#B23A48" stroke-width="2"/></marker></defs>',
           f'<rect width="100%" height="100%" fill="white"/><g font-family="{esc(family)}, sans-serif" font-size="{font.size}" fill="#203342">',
           f'<text x="44" y="38" font-size="{font.size+6}" font-weight="bold">{esc(spec.get("title",""))}</text>']
    for group,(x,y,w,h) in result['regions'].items():
        if group: parts.append(f'<g id="compartment-{esc(group)}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="#F7F9FB" stroke="#BBC9D2" stroke-dasharray="6 4"/><text x="{x+12}" y="{y+25}" font-weight="bold">{esc(group)}</text></g>')
    annotations=[];label_boxes=[]
    for route_record in result['routes']:
        e=route_record['edge'];points=route_record['points'];typ=e['type'];color=COLORS.get(typ,'#314F63')
        marker='' if typ in {'binding','association'} else 'bar' if typ=='inhibition' else 'arrow'
        attrs=f' marker-end="url(#{marker})"' if marker else ''
        if typ=='bidirectional': attrs+=' marker-start="url(#arrow)"'
        dash=' stroke-dasharray="6 4"' if typ in {'uncertain','association'} else ''
        coords=' '.join(('M' if i==0 else 'L')+f'{x},{y}' for i,(x,y) in enumerate(points))
        parts.append(f'<g id="{esc(route_record["id"])}" data-source="{esc(e["source"])}" data-target="{esc(e["target"])}" data-relation="{typ}"><title>{esc(json.dumps(e.get("sources"),ensure_ascii=False))}</title><path d="{coords}" fill="none" stroke="{color}" stroke-width="2.2"{attrs}{dash}/></g>')
        # Explicit vector endpoints survive renderers that omit SVG marker elements.
        def endpoint_mark(tip,previous,bar=False):
            dx,dy=tip[0]-previous[0],tip[1]-previous[1];length=math.hypot(dx,dy)
            if not length:return ''
            ux,uy=dx/length,dy/length;px,py=-uy,ux
            if bar:
                return f'<path d="M{tip[0]+px*8},{tip[1]+py*8} L{tip[0]-px*8},{tip[1]-py*8}" stroke="{color}" stroke-width="3"/>'
            bx,by=tip[0]-ux*12,tip[1]-uy*12
            return f'<polygon points="{tip[0]},{tip[1]} {bx+px*5},{by+py*5} {bx-px*5},{by-py*5}" fill="{color}"/>'
        if marker:annotations.append(endpoint_mark(points[-1],points[-2],typ=='inhibition'))
        if typ=='bidirectional':annotations.append(endpoint_mark(points[0],points[1]))
        label=e.get('label') or (typ if typ in {'phosphorylation','ubiquitination','recruitment','transport'} else '')
        if label:
            small=ImageFont.truetype(fp,max(12,font.size-3));lw=small.getlength(label)+12;lh=small.size+10
            segments=sorted(zip(points,points[1:]),key=lambda ab:math.dist(*ab),reverse=True)
            placed=None
            for a,b in segments:
                for offset in (-lh-3,4,-lh*2,lh+8):
                    xx=(a[0]+b[0])/2-lw/2;yy=(a[1]+b[1])/2+offset
                    box=(xx,yy,lw,lh)
                    if xx>=24 and yy>=55 and xx+lw<width-24 and yy+lh<height-80 and not any(overlap(box,node,3) for node in list(result['boxes'].values())+label_boxes): placed=box;break
                if placed:break
            if not placed: raise ValueError('Edge label cannot fit. Increase gaps or abbreviate with a source-accurate legend.')
            label_boxes.append(placed);x,y,w,h=placed
            annotations.append(f'<g id="label-{esc(route_record["id"])}"><rect x="{x}" y="{y}" width="{w}" height="{h}" fill="white"/><text x="{x+w/2}" y="{y+h-7}" text-anchor="middle" font-size="{small.size}" fill="{color}">{esc(label)}</text></g>')
    for n in nodes:
        x,y,w,h=result['boxes'][n['id']];fill=n.get('fill','#E7F0F4')
        shape=f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{3 if n.get("kind")=="process" else 14}" fill="{esc(fill)}" stroke="#587284" stroke-width="1.5"/>'
        parts.append(f'<g id="{esc(n["id"])}" data-kind="{esc(n.get("kind","entity"))}"><title>{esc(json.dumps(n.get("sources"),ensure_ascii=False))}</title>'+shape)
        if n.get('symbol'): parts.append('<g stroke="#314F63" stroke-width="1.8">'+symbol(n['symbol'],x,y,w,h)+'</g>')
        lines=result['textlines'][n['id']];ty=y+(70 if n.get('symbol') else (h-len(lines)*font.size*1.35)/2)+font.size
        for j,line in enumerate(lines): parts.append(f'<text id="{esc(n["id"])}-label-{j+1}" x="{x+w/2}" y="{ty+j*font.size*1.35}" text-anchor="middle">{esc(line)}</text>')
        parts.append('</g>')
    parts.extend(annotations)
    used=sorted(set(e['type'] for e in edges));legend=' · '.join(used)
    parts.append(f'<text x="44" y="{height-50}" font-size="{font.size-3}">Relations: {esc(legend)}</text></g></svg>')
    out=Path(out);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(''.join(parts),encoding='utf-8')
    result['font']={'path':fp,'family':family,'size':font.size}
    result['svg_sha256']=digest(out);result['semantic_graph']=spec
    result['checks']={'node_boxes_overlap':any(overlap(a,b) for i,a in enumerate(result['boxes'].values()) for b in list(result['boxes'].values())[i+1:]),'edge_labels_overlap_nodes':False,'scientific_review':'pending: compare every entity, port, direction and label to source'}
    write(out.with_suffix('.layout.json'),result)
    return result


def patch(source, operations, out):
    tree=ET.parse(source);root=tree.getroot(); ns={'s':'http://www.w3.org/2000/svg'}
    before={e.attrib['id']:ET.tostring(e) for e in root.iter() if e.get('id')}
    changed=[]
    for op in operations:
        elements=[e for e in root.iter() if e.get('id')==op['id']]
        if len(elements)!=1: raise ValueError('Patch target ID not unique')
        target=elements[0]
        if op.get('attribute'):
            key=op['attribute']
            if key not in {'fill','stroke','stroke-width','opacity','x','y','width','height','transform'}:raise ValueError('Unsupported scoped attribute')
            if op.get('expected') is not None and target.get(key)!=str(op['expected']):raise ValueError('Original attribute differs')
            target.set(key,str(op['value']))
        else:
            texts=[target] if target.tag.endswith('text') else target.findall('.//s:text',ns)
            if len(texts)!=1: raise ValueError('Text patch requires a unique text target; provide the actual text element ID')
            if ''.join(texts[0].itertext())!=op['expected']: raise ValueError('Original text differs')
            texts[0].text=op['value']
        changed.append(op['id'])
    # Compare independently identified objects outside edited ancestors/descendants.
    touched=set(changed)
    for e in root.iter():
        if any(c.get('id') in touched for c in e.iter()):touched.add(e.get('id'))
    after={e.attrib['id']:ET.tostring(e) for e in root.iter() if e.get('id')}
    unexpected=[i for i in before if i not in touched and before[i]!=after.get(i)]
    if unexpected:raise ValueError('Unexpected SVG object edits: '+str(unexpected))
    Path(out).parent.mkdir(parents=True,exist_ok=True);tree.write(out,encoding='utf-8',xml_declaration=True)
    write(Path(out).with_suffix('.changes.json'),{'source_sha256':digest(source),'result_sha256':digest(out),'operations':operations,'unexpected_changes':unexpected,'visual_review':'required: re-render for overflow'})


if __name__=='__main__':
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest='cmd',required=True)
    q=sub.add_parser('build');q.add_argument('--spec',required=True);q.add_argument('--out',required=True)
    q=sub.add_parser('patch');q.add_argument('--source',required=True);q.add_argument('--operations',required=True);q.add_argument('--out',required=True)
    a=p.parse_args()
    if a.cmd=='build':
        r=build(read(a.spec),a.out);print(json.dumps({'candidates':len(r['candidates']),'chosen':r['trial'],'score':r['score'],'output':a.out}))
    else:patch(a.source,read(a.operations),a.out)
