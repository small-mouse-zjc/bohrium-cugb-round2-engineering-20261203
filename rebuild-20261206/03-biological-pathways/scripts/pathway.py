#!/usr/bin/env python3
"""Render an evidence-linked biological graph as editable layered SVG."""
import argparse
import json
import math
import heapq
import re
import unicodedata
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

SVG = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG)


def tag(name):
    return f"{{{SVG}}}{name}"


def child(parent, name, **attrs):
    return ET.SubElement(parent, tag(name), {k.replace("_", "-"): str(v) for k, v in attrs.items()})


def width_units(text):
    return sum(2 if unicodedata.east_asian_width(char) in "WF" else 1 for char in text)


def wrap(text, limit=24):
    words = re.split(r"(\s+)", str(text).strip())
    lines, line = [], ""
    for word in words:
        if width_units(line + word) > limit and line:
            lines.append(line.strip())
            line = word.lstrip()
        else:
            line += word
    if line.strip():
        lines.append(line.strip())
    output = []
    for line in lines or [""]:
        current = ""
        for char in line:
            if width_units(current + char) > limit:
                output.append(current)
                current = char
            else:
                current += char
        output.append(current)
    return output


def color_rgb(value):
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", str(value)):
        raise ValueError(f"Invalid hex color: {value}")
    return tuple(int(value[i:i + 2], 16) for i in (1, 3, 5))


def interpolate(value, domain, colors):
    lo, hi = map(float, domain)
    if not lo < hi or len(colors) < 2:
        raise ValueError("Encoding needs increasing domain and at least two colors")
    t = min(1.0, max(0.0, (float(value) - lo) / (hi - lo))) * (len(colors) - 1)
    index = min(len(colors) - 2, int(t))
    a, b = color_rgb(colors[index]), color_rgb(colors[index + 1])
    fraction = t - index
    return "#" + "".join(f"{round(x + (y - x) * fraction):02x}" for x, y in zip(a, b))


def validate(graph):
    nodes, edges = graph.get("nodes"), graph.get("edges")
    if not isinstance(nodes, list) or not nodes or not isinstance(edges, list):
        raise ValueError("Graph requires nonempty nodes and an edges list")
    ids, edge_ids = set(), set()
    types = {"activation", "inhibition", "binding", "recruitment", "phosphorylation",
             "ubiquitination", "modification", "transport", "expression", "association", "unknown"}
    for node in nodes:
        for field in ("id", "label", "type", "compartment", "source"):
            if not node.get(field):
                raise ValueError(f"Node missing {field}: {node}")
        if node["id"] in ids:
            raise ValueError(f"Duplicate node ID: {node['id']}")
        ids.add(node["id"])
    for edge in edges:
        for field in ("id", "from", "to", "type", "source"):
            if not edge.get(field):
                raise ValueError(f"Edge missing {field}: {edge}")
        if edge["id"] in edge_ids or edge["from"] not in ids or edge["to"] not in ids:
            raise ValueError(f"Invalid edge ID or endpoint: {edge}")
        if edge["type"] not in types:
            raise ValueError(f"Unsupported edge semantics: {edge['type']}")
        edge_ids.add(edge["id"])
    encoding = graph.get("encoding")
    if any("value" in node for node in nodes) and not encoding:
        raise ValueError("Numeric node values need a sourced encoding and legend")
    if encoding:
        for field in ("field", "unit", "domain", "colors", "source"):
            if field not in encoding or not encoding[field]:
                raise ValueError(f"Encoding missing {field}")
        for node in nodes:
            if "value" in node:
                value=float(node['value'])
                if not math.isfinite(value) or not encoding['domain'][0] <= value <= encoding['domain'][1]:
                    raise ValueError('Data value lies outside the declared scale; revise the source-bound domain explicitly')
                interpolate(node["value"], encoding["domain"], encoding["colors"])


def ranks(nodes, edges):
    """Condense cycles first so feedback never forces unbounded rank growth."""
    adj = defaultdict(list)
    for edge in edges:
        adj[edge["from"]].append(edge["to"])
    index, stack, on_stack, indices, low, components = 0, [], set(), {}, {}, []

    def visit(v):
        nonlocal index
        indices[v] = low[v] = index
        index += 1
        stack.append(v)
        on_stack.add(v)
        for w in adj[v]:
            if w not in indices:
                visit(w)
                low[v] = min(low[v], low[w])
            elif w in on_stack:
                low[v] = min(low[v], indices[w])
        if low[v] == indices[v]:
            component = []
            while True:
                w = stack.pop()
                on_stack.remove(w)
                component.append(w)
                if w == v:
                    break
            components.append(component)

    for node in nodes:
        if node["id"] not in indices:
            visit(node["id"])
    owners = {name: i for i, comp in enumerate(components) for name in comp}
    dag = defaultdict(set)
    indegree = [0] * len(components)
    for edge in edges:
        a, b = owners[edge["from"]], owners[edge["to"]]
        if a != b and b not in dag[a]:
            dag[a].add(b)
            indegree[b] += 1
    queue = [i for i, degree in enumerate(indegree) if degree == 0]
    rank = [0] * len(components)
    while queue:
        current = queue.pop(0)
        for nxt in dag[current]:
            rank[nxt] = max(rank[nxt], rank[current] + len(components[current]))
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                queue.append(nxt)
    order = {node['id']: i for i, node in enumerate(nodes)}
    internal = {name: i for comp in components for i, name in enumerate(sorted(comp, key=lambda n: order[n]))}
    return {node["id"]: rank[owners[node["id"]]] + internal[node['id']] for node in nodes}, owners


def endpoint(parent, kind, x, y, dx, dy, color):
    """Explicit geometry survives SVG converters that omit marker definitions."""
    length = math.hypot(dx, dy) or 1
    ux, uy = dx / length, dy / length
    px, py = -uy, ux
    if kind == 'bar':
        child(parent, 'line', x1=x+px*7, y1=y+py*7, x2=x-px*7, y2=y-py*7, stroke=color, stroke_width='3')
    elif kind == 'arrow':
        points = [(x, y), (x-ux*11+px*5, y-uy*11+py*5), (x-ux*11-px*5, y-uy*11-py*5)]
        child(parent, 'polygon', points=' '.join(f'{a:.1f},{b:.1f}' for a,b in points), fill=color)
    elif kind == 'diamond':
        points = [(x, y), (x-ux*6+px*4, y-uy*6+py*4), (x-ux*12, y-uy*12), (x-ux*6-px*4, y-uy*6-py*4)]
        child(parent, 'polygon', points=' '.join(f'{a:.1f},{b:.1f}' for a,b in points), fill='white', stroke=color, stroke_width='2')


def route(start, end, boxes, padding=14):
    """Orthogonal A* on obstacle boundary coordinates, never through a node."""
    rectangles = [(x-padding,y-padding,x+w+padding,y+h+padding) for x,y,w,h in boxes]
    xs = sorted(set([start[0], end[0]] + [v for r in rectangles for v in (r[0],r[2])]))
    ys = sorted(set([start[1], end[1]] + [v for r in rectangles for v in (r[1],r[3])]))
    begin, finish = (xs.index(start[0]), ys.index(start[1])), (xs.index(end[0]), ys.index(end[1]))
    blocked = {(i,j) for i,x in enumerate(xs) for j,y in enumerate(ys) if any(l+0.01 < x < r-0.01 and t+0.01 < y < b-0.01 for l,t,r,b in rectangles)}
    heap = [(0, 0, begin, -1)]
    best, parent = {(begin,-1):0}, {}
    final = None
    while heap:
        _, cost, point, previous = heapq.heappop(heap)
        if cost > best.get((point,previous),float('inf')):
            continue
        if point == finish:
            final = (point,previous)
            break
        i,j = point
        for ni,nj,direction in ((i-1,j,0),(i+1,j,0),(i,j-1,1),(i,j+1,1)):
            if ni < 0 or nj < 0 or ni >= len(xs) or nj >= len(ys) or (ni,nj) in blocked:
                continue
            x1,y1,x2,y2 = xs[i],ys[j],xs[ni],ys[nj]
            if any((direction==0 and t+.01 < y1 < b-.01 and max(min(x1,x2),l+.01)<min(max(x1,x2),r-.01)) or
                   (direction==1 and l+.01 < x1 < r-.01 and max(min(y1,y2),t+.01)<min(max(y1,y2),b-.01)) for l,t,r,b in rectangles):
                continue
            current = cost+abs(x2-x1)+abs(y2-y1)+(18 if previous not in (-1,direction) else 0)
            key = ((ni,nj),direction)
            if current < best.get(key,float('inf')):
                best[key]=current
                parent[key]=(point,previous)
                heuristic=abs(x2-end[0])+abs(y2-end[1])
                heapq.heappush(heap,(current+heuristic,current,(ni,nj),direction))
    if final is None:
        raise ValueError('No collision-free edge route; revise node spacing or layout')
    points=[]
    while final is not None:
        (i,j),_ = final
        points.append((xs[i],ys[j]))
        final=parent.get(final)
    return list(reversed(points))


def layout(graph):
    nodes, edges = graph["nodes"], graph["edges"]
    listed = graph.get("compartments") or []
    compartments = list(dict.fromkeys(listed + [n["compartment"] for n in nodes]))
    rank, owners = ranks(nodes, edges)
    slots = defaultdict(list)
    for node in nodes:
        slots[(node["compartment"], rank[node["id"]])].append(node)
    sizes = {}
    for node in nodes:
        lines = wrap(node["label"])
        sizes[node["id"]] = (max(126, min(272, max(map(width_units, lines)) * 8.4 + 34)),
                             max(54, len(lines) * 22 + (17 if node.get("state") else 0) + 18), lines)
    lane_height = {}
    for lane in compartments:
        lane_height[lane] = max(132, max((sum(sizes[n['id']][1] for n in items) + 18 * (len(items)-1) for (c, _), items in slots.items() if c == lane), default=54) + 58)
    lane_y, cursor = {}, 78
    for lane in compartments:
        lane_y[lane] = cursor
        cursor += lane_height[lane] + 18
    column_width = defaultdict(lambda: 150)
    for node in nodes:
        column_width[rank[node["id"]]] = max(column_width[rank[node["id"]]], sizes[node["id"]][0])
    column_x, x = {}, 44
    for col in range(max(rank.values()) + 1):
        column_x[col] = x
        x += column_width[col] + 116
    positions = {}
    for (lane, col), items in slots.items():
        total = sum(sizes[n["id"]][1] for n in items) + (len(items) - 1) * 18
        y = lane_y[lane] + (lane_height[lane] - total) / 2
        for node in sorted(items, key=lambda item: item["id"]):
            w, h, _ = sizes[node["id"]]
            positions[node["id"]] = (column_x[col], y, w, h)
            y += h + 18
    width = max(x - 72, 540)
    height = cursor + 112 + (65 if graph.get("encoding") else 0)
    return compartments, lane_y, lane_height, positions, sizes, rank, owners, width, height


def render(graph):
    validate(graph)
    lanes, lane_y, lane_height, pos, sizes, rank, owners, width, height = layout(graph)
    root = ET.Element(tag("svg"), {"viewBox": f"0 0 {width:.0f} {height:.0f}", "width": f"{width:.0f}", "height": f"{height:.0f}", "role": "img"})
    child(root, "title").text = graph.get("title", "Biological pathway")
    defs = child(root, "defs")
    for name, path in (("arrow", "M 0 0 L 10 5 L 0 10 z"), ("bar", "M 2 0 L 2 12"), ("diamond", "M 0 5 L 5 0 L 10 5 L 5 10 z")):
        marker = child(defs, "marker", id=name, viewBox="0 0 12 12", refX="9", refY="5", markerWidth="10", markerHeight="10", orient="auto")
        child(marker, "path", d=path, fill="none" if name == "bar" else "#30444b", stroke="#30444b", stroke_width="2")
    child(root, "rect", x="0", y="0", width=width, height=height, fill="#ffffff")
    title = child(root, "text", x="44", y="45", fill="#172e35", font_size="23", font_family="sans-serif", font_weight="bold")
    title.text = graph.get("title", "Biological pathway")
    for lane in lanes:
        group = child(root, "g", id="lane-" + re.sub(r"[^A-Za-z0-9_-]", "-", lane))
        child(group, "rect", x="22", y=f"{lane_y[lane]:.1f}", width=f"{width - 44:.1f}", height=f"{lane_height[lane]:.1f}", rx="8", fill="#f4f7f6", stroke="#c7d5d1")
        child(group, "text", x="34", y=f"{lane_y[lane] + 19:.1f}", font_size="13", fill="#546b6a", font_family="sans-serif").text = lane
    edge_layer = child(root, "g", id="relationships")
    manifest = {"nodes": [], "edges": [], "encoding": graph.get("encoding"), "dimensions": [width, height]}
    styles = {"activation": ("#16724c", "arrow"), "inhibition": ("#9b263b", "bar"), "binding": ("#4b6687", "diamond"),
              "recruitment": ("#436d7c", "arrow"), "phosphorylation": ("#955400", "arrow"),
              "ubiquitination": ("#955400", "arrow"), "modification": ("#955400", "arrow"),
              "transport": ("#17647f", "arrow"), "expression": ("#74518a", "arrow"),
              "association": ("#647077", "diamond"), "unknown": ("#647077", None)}
    incoming, outgoing = defaultdict(list), defaultdict(list)
    for edge in graph['edges']:
        incoming[edge['to']].append(edge['id'])
        outgoing[edge['from']].append(edge['id'])
    for i, edge in enumerate(graph["edges"]):
        a, b = pos[edge["from"]], pos[edge["to"]]
        forward = b[0] >= a[0] + a[2]
        so = (outgoing[edge['from']].index(edge['id'])+1)/(len(outgoing[edge['from']])+1)
        ti = (incoming[edge['to']].index(edge['id'])+1)/(len(incoming[edge['to']])+1)
        if edge['from'] == edge['to']:
            start,end=(a[0]+a[2]*.3,a[1]),(a[0]+a[2]*.7,a[1])
            outside_start,outside_end=(start[0],start[1]-22),(end[0],end[1]-22)
        elif forward:
            start,end=(a[0]+a[2],a[1]+a[3]*so),(b[0],b[1]+b[3]*ti)
            outside_start,outside_end=(start[0]+14,start[1]),(end[0]-14,end[1])
        else:
            start,end=(a[0]+a[2]*so,a[1]),(b[0]+b[2]*ti,b[1])
            outside_start,outside_end=(start[0],start[1]-14),(end[0],end[1]-14)
        points=[start]+route(outside_start,outside_end,list(pos.values()))+[end]
        path='M '+' L '.join(f'{x:.1f} {y:.1f}' for x,y in points)
        color, marker = styles[edge["type"]]
        group = child(edge_layer, "g", id="edge-" + edge["id"])
        child(group, "title").text = f"{edge['type']}: {edge['from']} → {edge['to']} | {edge['source']}"
        attrs = {"d": path, "fill": "none", "stroke": color, "stroke_width": "2.5", "stroke_linejoin": "round"}
        if edge.get("certainty") in ("inferred", "unknown") or edge["type"] == "unknown":
            attrs["stroke_dasharray"] = "6 5"
        child(group, "path", **attrs)
        if marker:
            endpoint(group, marker, end[0],end[1],end[0]-points[-2][0],end[1]-points[-2][1],color)
        if edge.get("label") or edge["type"] in ("phosphorylation", "ubiquitination", "modification"):
            label = edge.get("label", edge["type"])
            segments=[(p1,p2) for p1,p2 in zip(points,points[1:]) if p1[1]==p2[1]]
            p1,p2=max(segments,key=lambda pair:abs(pair[1][0]-pair[0][0])) if segments else (points[1],points[2])
            lx,ly=(p1[0]+p2[0])/2,min(p1[1],p2[1])-5
            child(group, "text", x=f"{lx:.1f}", y=f"{ly:.1f}", font_size="12", text_anchor="middle", fill=color, font_family="sans-serif").text = label
        manifest["edges"].append({**edge, "path": path, "route_points":points})
    node_layer = child(root, "g", id="entities")
    for node in graph["nodes"]:
        x, y, w, h = pos[node["id"]]
        fill = interpolate(node["value"], graph["encoding"]["domain"], graph["encoding"]["colors"]) if "value" in node else "#ffffff"
        rgb=color_rgb(fill)
        ink='#ffffff' if sum(c*w for c,w in zip(rgb,(.2126,.7152,.0722))) < 125 else '#142c32'
        group = child(node_layer, "g", id="node-" + node["id"])
        child(group, "title").text = f"{node['label']} | {node['type']} | {node['source']}"
        shape = "ellipse" if node["type"] in ("cell", "cell_type") else "rect"
        attrs = {"cx": f"{x + w / 2:.1f}", "cy": f"{y + h / 2:.1f}", "rx": f"{w / 2:.1f}", "ry": f"{h / 2:.1f}"} if shape == "ellipse" else {"x": f"{x:.1f}", "y": f"{y:.1f}", "width": f"{w:.1f}", "height": f"{h:.1f}", "rx": "6"}
        child(group, shape, **attrs, fill=fill, stroke="#2b5557", stroke_width="1.5")
        if node['type'] == 'complex':
            child(group, 'rect', x=x+4, y=y+4, width=w-8, height=h-8, rx='4', fill='none', stroke='#2b5557', stroke_width='1')
        if node['type'] == 'gene':
            child(group, 'line', x1=x+10, y1=y+h-11, x2=x+w-10, y2=y+h-11, stroke='#2b5557', stroke_width='2')
        for line_i, line in enumerate(sizes[node["id"]][2]):
            child(group, "text", x=f"{x + w / 2:.1f}", y=f"{y + 24 + line_i * 21:.1f}", text_anchor="middle", fill=ink, font_size="15", font_family="sans-serif", font_weight="600").text = line
        if node.get("state"):
            child(group, "text", x=f"{x + w / 2:.1f}", y=f"{y + h - 9:.1f}", text_anchor="middle", fill=ink, font_size="11", font_family="sans-serif").text = node["state"]
        manifest["nodes"].append({**node, "bounds": [round(v, 1) for v in (x, y, w, h)], "fill": fill, "rank": rank[node["id"]], "cycle_group": owners[node["id"]]})
    legend = child(root, "g", id="legend-semantics")
    y = max(lane_y[lane] + lane_height[lane] for lane in lanes) + 37
    for i, (name, (color, marker)) in enumerate(styles.items()):
        col, row = i % 4, i // 4
        xx, yy = 36 + col * max(170, width / 4), y + row * 23
        child(legend, "line", x1=xx, y1=yy, x2=xx + 28, y2=yy, stroke=color, stroke_width="2")
        if marker:
            endpoint(legend, marker, xx+28, yy, 1, 0, color)
        child(legend, "text", x=xx + 38, y=yy + 4, font_size="11", fill="#30444b", font_family="sans-serif").text = name
    child(legend, 'line', x1=36, y1=y+73, x2=64, y2=y+73, stroke='#647077', stroke_width='2', stroke_dasharray='6 5')
    child(legend, 'text', x=74, y=y+77, font_size='11', fill='#30444b', font_family='sans-serif').text='inferred / uncertain evidence'
    if graph.get("encoding"):
        encoding = graph["encoding"]
        color_legend = child(root, "g", id="legend-data")
        ly = height - 43
        child(color_legend, "text", x="36", y=f"{ly:.1f}", font_size="12", fill="#30444b", font_family="sans-serif").text = f"{encoding['field']} ({encoding['unit']})"
        for step in range(21):
            value = encoding["domain"][0] + (encoding["domain"][1] - encoding["domain"][0]) * step / 20
            child(color_legend, "rect", x=220 + step * 10, y=ly - 12, width="10", height="13", fill=interpolate(value, encoding["domain"], encoding["colors"]))
        for value, xx in zip(encoding["domain"], (220, 420)):
            child(color_legend, "text", x=xx, y=ly + 15, font_size="11", fill="#30444b", font_family="sans-serif").text = str(value)
    return ET.tostring(root, encoding="unicode", xml_declaration=True), manifest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--manifest", required=True)
    args = parser.parse_args()
    graph = json.loads(Path(args.input).read_text(encoding="utf-8"))
    svg, manifest = render(graph)
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output).write_text(svg, encoding="utf-8")
    Path(args.manifest).write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"svg": args.output, "manifest": args.manifest, "nodes": len(graph["nodes"]), "edges": len(graph["edges"]) }))


if __name__ == "__main__":
    main()
