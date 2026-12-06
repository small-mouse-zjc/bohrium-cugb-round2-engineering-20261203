"""Editable SVG assembly from source-backed semantic graphs."""
from __future__ import annotations

import copy
import math
from pathlib import Path
from lxml import etree as ET

from .common import measure, overlaps, provenance, write_json, xml_id, font_path
from .layout import arrange, port, route

NS = "http://www.w3.org/2000/svg"


def element(parent, tag, **attributes):
    return ET.SubElement(parent, "{"+NS+"}"+tag, {key.replace("_", "-"): str(value) for key,value in attributes.items() if value is not None})


def primitive(parent, item, x, y, width, height):
    """Reusable symbols use normalized coordinates and never encode whole scenes."""
    kind = item["type"]
    allowed = {"line", "rect", "ellipse", "polyline", "polygon", "path"}
    if kind not in allowed:
        raise ValueError(f"Unsupported component primitive {kind}")
    group = element(parent,"g",transform=f"translate({x} {y}) scale({width} {height})")
    attributes = dict(item.get("attributes", {}))
    if any(key.lower().startswith("on") or key in ("href", "xlink:href") for key in attributes):
        raise ValueError("Component primitives must be self-contained")
    attributes.setdefault("fill","none")
    attributes.setdefault("stroke",parent.get('color','#263746'))
    # Normalize stroke too: vector-effect is not implemented by every PDF renderer.
    attributes['stroke-width']=float(attributes.get('stroke-width',1.5))/max(width,height)
    ET.SubElement(group,"{"+NS+"}"+kind,{key:str(value) for key,value in attributes.items()})


def symbol(group, kind, x, y, w, h, custom):
    # Component glyphs are conventions. Instance labels, ports, links and placement come from the plan.
    symbols = {
        "pump": [{"type":"ellipse","attributes":{"cx":0.5,"cy":0.5,"rx":0.35,"ry":0.45}},
                 {"type":"polygon","attributes":{"points":"0.34,0.2 0.74,0.5 0.34,0.8"}}],
        "reactor": [{"type":"rect","attributes":{"x":0.2,"y":0.1,"width":0.6,"height":0.8,"rx":0.15}}],
        "reservoir": [{"type":"path","attributes":{"d":"M .2 .1 V .9 H .8 V .1 M .2 .5 H .8"}}],
        "valve": [{"type":"polygon","attributes":{"points":"0.1,0.15 0.9,0.85 0.9,0.15 0.1,0.85"}}],
        "sensor": [{"type":"ellipse","attributes":{"cx":0.5,"cy":0.5,"rx":0.4,"ry":0.4}},
                   {"type":"line","attributes":{"x1":0.5,"y1":0.5,"x2":0.75,"y2":0.25}}],
        "filter": [{"type":"rect","attributes":{"x":0.1,"y":0.1,"width":0.8,"height":0.8}},
                   {"type":"line","attributes":{"x1":0.2,"y1":0.8,"x2":0.8,"y2":0.2}}],
        "mixer": [{"type":"ellipse","attributes":{"cx":0.5,"cy":0.5,"rx":0.35,"ry":0.45}},
                  {"type":"path","attributes":{"d":"M .25 .25 L .75 .75 M .25 .75 L .75 .25"}}],
        "heat-exchanger": [{"type":"rect","attributes":{"x":0.05,"y":0.05,"width":0.9,"height":0.9}},
                           {"type":"polyline","attributes":{"points":"0.1,0.5 0.3,0.25 0.5,0.75 0.7,0.25 0.9,0.5"}}],
    }
    for item in custom.get(kind, symbols.get(kind, [])):
        primitive(group, item, x, y, w, h)


def graph_svg(spec, target):
    scene = arrange(spec)
    size, boxes = scene["font_size"], scene["nodes"]
    style = dict(spec.get("style", {}))
    if not style.get('font_family'):
        from matplotlib.font_manager import FontProperties
        location=font_path(style.get('font_path'),str(spec))
        style['font_family']='Helvetica' if not any(ord(c)>0x2e80 for c in str(spec)) else (FontProperties(fname=location).get_name() if location else 'sans-serif')
    ink = style.get("stroke", "#263746")
    fill = style.get("fill", "#edf3f8")
    background = style.get("background", "#ffffff")
    nodes = {node["id"]: node for node in spec["nodes"]}
    edges = spec.get("edges", [])
    valid_relations={'flow','activation','inhibition','binding','association','contains','transport','information','uncertain'}
    for edge in edges:
        if edge.get('kind','flow') not in valid_relations:
            raise ValueError('Unknown relation kind; specify its scientific meaning explicitly: '+str(edge.get('kind')))
        for endpoint,port_key in [('source','source_port'),('target','target_port')]:
            if edge.get(port_key) and edge[port_key] not in nodes[edge[endpoint]].get('ports',{}):
                raise ValueError('Unknown named component port: '+str(edge[port_key]))
    if len({edge["id"] for edge in edges}) != len(edges):
        raise ValueError("Edge IDs must be unique")
    root = ET.Element("{"+NS+"}svg", nsmap={None:NS})
    root.set("role","img")
    element(root,"title").text = spec.get("title", "Scientific diagram")
    element(root,"desc").text = spec.get("description", "")
    defs = element(root,"defs")
    arrow = element(defs,"marker",id="arrow",viewBox="0 0 10 10",refX=9,refY=5,markerWidth=8,markerHeight=8,orient="auto-start-reverse")
    element(arrow,"path",d="M 0 0 L 10 5 L 0 10 z",fill=ink)
    bar = element(defs,"marker",id="inhibition",viewBox="0 0 10 10",refX=9,refY=5,markerWidth=8,markerHeight=8,orient="auto")
    element(bar,"path",d="M 9 0 V 10",fill="none",stroke=ink,stroke_width=2)
    element(root,"rect",width="100%",height="100%",fill=background)
    compartment_layer = element(root,"g",id="compartments")
    for name, b in scene["bands"].items():
        group = element(compartment_layer,"g",id=xml_id("compartment-"+name))
        element(group,"rect",x=b["x"],y=b["y"],width=b["width"],height=b["height"],rx=size,fill="none",stroke=style.get("compartment_stroke","#9aa8b4"),stroke_dasharray="6 4")
        element(group,"text",x=b["x"]+size,y=b["y"]+size*1.4,font_size=size,font_family=style.get("font_family","sans-serif"),fill=ink).text = name
    paths, label_boxes = [], []
    edge_layer = element(root,"g",id="connections",fill="none",stroke=ink,stroke_width=style.get("line_width",1.6))
    for position, edge in enumerate(edges):
        source, target_box = boxes[edge["source"]], boxes[edge["target"]]
        top_down = spec.get("direction") == "TB"
        same_rank = source["rank"] == target_box["rank"]
        side_a, side_b = (("bottom","top") if top_down else ("right","left"))
        if same_rank:
            side_a = side_b = "bottom" if top_down else "right"
        if source["rank"] > target_box["rank"]:
            side_a = side_b = "right" if top_down else "bottom"
        port_a = nodes[edge["source"]].get("ports",{}).get(edge.get("source_port"),{})
        port_b = nodes[edge["target"]].get("ports",{}).get(edge.get("target_port"),{})
        side_a, side_b = port_a.get("side",side_a), port_b.get("side",side_b)
        start = port(source,side_a,float(port_a.get("position",0.5)))
        end = port(target_box,side_b,float(port_b.get("position",0.5)))
        obstacles = [(b["x"],b["y"],b["width"],b["height"]) for key,b in boxes.items()]
        if edge["source"] == edge["target"]:
            side_b='top'
            end = port(source,"top",0.6)
        vector={'left':(-1,0),'right':(1,0),'top':(0,-1),'bottom':(0,1)}
        distance=size*(.65+(position%4)*.04)
        sa=(start[0]+vector[side_a][0]*distance,start[1]+vector[side_a][1]*distance)
        sb=(end[0]+vector[side_b][0]*distance,end[1]+vector[side_b][1]*distance)
        points = [start,*route(sa,sb,obstacles,size*.5),end]
        kind = edge.get("kind","flow")
        if kind=='inhibition':
            a,b=points[-2:]
            length=math.dist(a,b)
            if length:
                retreat=min(size*.45,length*.7)
                points[-1]=(b[0]-(b[0]-a[0])/length*retreat,b[1]-(b[1]-a[1])/length*retreat)
        attributes = {"id":xml_id(edge["id"]), "points":" ".join(f"{x:.3f},{y:.3f}" for x,y in points)}
        if kind in ("information","uncertain") or edge.get("uncertainty"):
            attributes["stroke_dasharray"] = "5 4"
        dashed=kind in ('information','uncertain') or edge.get('uncertainty')
        if dashed:
            line=element(edge_layer,'g',id=attributes['id'])
            for a,b in zip(points,points[1:]):
                length=math.dist(a,b)
                if not length: continue
                for offset in range(0,math.ceil(length),9):
                    finish=min(offset+5,length)
                    element(line,'line',x1=a[0]+(b[0]-a[0])*offset/length,y1=a[1]+(b[1]-a[1])*offset/length,
                        x2=a[0]+(b[0]-a[0])*finish/length,y2=a[1]+(b[1]-a[1])*finish/length)
        else:
            line = element(edge_layer,"polyline",**attributes)
        element(line,"title").text = edge.get("label", kind)
        # Explicit vector arrowheads render consistently in SVG/PDF/Office engines.
        def endpoint_mark(a,b,inhibit=False):
            dx,dy=b[0]-a[0],b[1]-a[1]
            length=math.hypot(dx,dy)
            if not length: return
            dx,dy=dx/length,dy/length
            half=size*.3
            if inhibit:
                element(edge_layer,'line',x1=b[0]-dy*half,y1=b[1]+dx*half,x2=b[0]+dy*half,y2=b[1]-dx*half,stroke_width=2.5)
            else:
                points_mark=[b,(b[0]-dx*size*.65-dy*half,b[1]-dy*size*.65+dx*half),(b[0]-dx*size*.65+dy*half,b[1]-dy*size*.65-dx*half)]
                element(edge_layer,'polygon',points=' '.join(f'{x},{y}' for x,y in points_mark),fill=ink,stroke='none')
        if kind not in ('binding','association','contains'): endpoint_mark(points[-2],points[-1],kind=='inhibition')
        if edge.get('bidirectional'): endpoint_mark(points[1],points[0])
        paths.append({"id":edge["id"],"points":points,"source_port":start,"target_port":end,"kind":kind})
        label = edge.get("label", "")
        if label:
            segments = sorted(zip(points,points[1:]), key=lambda pair: math.dist(*pair), reverse=True)
            w, h = measure(label,size*.8)+size, size*1.3
            candidate = None
            for a,b in segments:
                for shift in (0,-h,h,-2*h,2*h,-3*h,3*h):
                    trial = ((a[0]+b[0])/2-w/2,(a[1]+b[1])/2-h/2+shift,w,h)
                    if not any(overlaps(trial, obstacle,2) for obstacle in obstacles + label_boxes + [(v["x"],v["y"],v["width"],v["height"]) for v in (source,target_box)]):
                        candidate = trial
                        break
                if candidate:
                    break
            if candidate is None:
                candidate = (scene["width"]+size, size+position*h*1.5,w,h)
                mid = points[len(points)//2]
                element(edge_layer,"line",x1=mid[0],y1=mid[1],x2=candidate[0],y2=candidate[1]+h/2,stroke_dasharray="2 3",stroke_width=.8)
            label_boxes.append(candidate)
            x,y,w,h = candidate
            g = element(root,"g",id=xml_id(edge["id"]+"-label"))
            element(g,"rect",x=x,y=y,width=w,height=h,fill=background)
            element(g,"text",x=x+w/2,y=y+h*.72,text_anchor="middle",font_size=size*.8,font_family=style.get("font_family","sans-serif"),fill=ink).text = label
    node_layer = element(root,"g",id="components")
    for key, node in nodes.items():
        b = boxes[key]
        group = element(node_layer,"g",id=xml_id(key),color=ink)
        group.set("data-source-id",key)
        element(group,"title").text = str(node.get("label",key))
        element(group,"rect",x=b["x"],y=b["y"],width=b["width"],height=b["height"],rx=size*.5,fill=node.get("fill",fill),stroke=ink,stroke_width=style.get("line_width",1.6))
        if b["icon_height"]:
            symbol(group,node.get("symbol",node.get("kind")),b["x"]+b["width"]*.32,b["y"]+size*.5,b["width"]*.36,b["icon_height"]*.8,spec.get("symbols",{}))
        for number,line in enumerate(b["lines"]):
            element(group,"text",id=xml_id(key+f'-text-{number}'),x=b["x"]+b["width"]/2,y=b["y"]+b["icon_height"]+size*(1.8+number*1.35),text_anchor="middle",font_size=size,font_family=style.get("font_family","sans-serif"),fill=ink).text = line
    width = max([scene["width"]]+[x+w+size for x,y,w,h in label_boxes]+[x+size for p in paths for x,y in p["points"]])
    height = max([scene["height"]]+[y+h+size for x,y,w,h in label_boxes]+[y+size for p in paths for x,y in p["points"]])
    legend_y = height
    legend = list(dict.fromkeys(edge.get("kind","flow") for edge in edges))
    if legend:
        cursor=size*2
        for kind in legend:
            if kind in ('information','uncertain'):
                for offset in range(0,math.ceil(size*2),9):
                    element(root,'line',x1=cursor+offset,y1=legend_y,x2=cursor+min(offset+5,size*2),y2=legend_y,stroke=ink)
            else:
                element(root,'line',x1=cursor,y1=legend_y,x2=cursor+size*2,y2=legend_y,stroke=ink)
            if kind=='inhibition': element(root,'line',x1=cursor+size*2,y1=legend_y-size*.3,x2=cursor+size*2,y2=legend_y+size*.3,stroke=ink,stroke_width=2.5)
            elif kind not in ('binding','association','contains'): element(root,'polygon',points=f'{cursor+size*2},{legend_y} {cursor+size*1.4},{legend_y-size*.3} {cursor+size*1.4},{legend_y+size*.3}',fill=ink)
            element(root,'text',x=cursor+size*2.4,y=legend_y+size*.25,font_size=size*.8,font_family=style['font_family'],fill=ink).text=kind
            cursor+=size*4+measure(kind,size*.8)
        width=max(width,cursor)
        height+=size*2
    minimum_x=min([0]+[x-size for p in paths for x,y in p['points']]+[x-size for x,y,w,h in label_boxes])
    minimum_y=min([0]+[y-size for p in paths for x,y in p['points']]+[y-size for x,y,w,h in label_boxes])
    if spec.get('title'):
        element(root,'text',x=size*2,y=size*1.6,font_size=size*1.15,font_family=style['font_family'],fill=ink).text=spec['title']
        width=max(width,measure(spec['title'],size*1.15)+size*4)
    root.set("viewBox",f"{minimum_x} {minimum_y} {width-minimum_x:.3f} {height-minimum_y:.3f}")
    root.set("width",str(width))
    root.set("height",str(height))
    Path(target).write_bytes(ET.tostring(root,encoding="utf-8",xml_declaration=True))
    scene.update({"width":width,"height":height,"edges":paths,"edge_label_boxes":label_boxes,
                  "sources":provenance(list(nodes.values())+edges)})
    write_json(Path(target).with_suffix(".layout.json"),scene)
    return scene


def edit_svg(source, operations, target):
    parser = ET.XMLParser(resolve_entities=False,no_network=True)
    tree = ET.parse(str(source),parser)
    changes = []
    for operation in operations:
        matches = tree.xpath("//*[@id=$name]",name=operation["id"])
        if len(matches) != 1:
            raise ValueError(f"SVG edit target must identify exactly one element: {operation['id']}")
        item = matches[0]
        before = ET.tostring(item).decode("utf-8")
        if "text" in operation:
            if ET.QName(item).localname not in ("text","tspan","title","desc"):
                raise ValueError("Text edits require a text element ID")
            for child in list(item):
                item.remove(child)
            item.text = str(operation["text"])
        for key,value in operation.get("attributes",{}).items():
            if key.lower().startswith("on") or key in ("href","xlink:href"):
                raise ValueError("External references and event handlers are unsupported")
            item.set(key,str(value))
        changes.append({"id":operation["id"],"before":before,"after":ET.tostring(item).decode("utf-8")})
    tree.write(str(target),encoding="utf-8",xml_declaration=True)
    write_json(Path(target).with_suffix(".changes.json"),changes)
