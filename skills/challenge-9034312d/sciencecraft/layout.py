"""SCC-aware layered layout and obstacle-aware orthogonal routing."""
from __future__ import annotations
from collections import defaultdict
import heapq
import math

from .common import measure, overlaps, wrap


def components(ids, adjacency):
    index, low, stack, active, result = {}, {}, [], set(), []
    def visit(node):
        index[node] = low[node] = len(index)
        stack.append(node)
        active.add(node)
        for target in adjacency[node]:
            if target not in index:
                visit(target)
                low[node] = min(low[node], low[target])
            elif target in active:
                low[node] = min(low[node], index[target])
        if low[node] == index[node]:
            group = []
            while stack:
                member = stack.pop()
                active.remove(member)
                group.append(member)
                if member == node:
                    break
            result.append(sorted(group))
    for node in ids:
        if node not in index:
            visit(node)
    return result


def arrange(spec):
    nodes, edges = spec["nodes"], spec.get("edges", [])
    style = spec.get("style", {})
    size = float(style.get("font_size", 16))
    padding = float(style.get("padding", size))
    gap = float(style.get("node_gap", size * 2))
    rank_gap = float(style.get("rank_gap", size * 5))
    ids = [node["id"] for node in nodes]
    if not ids or any(not isinstance(key,str) or not key for key in ids):
        raise ValueError("Provide nonempty string node IDs")
    if len(set(ids)) != len(ids):
        raise ValueError("Node IDs must be unique")
    adjacency = {key: [] for key in ids}
    incoming = {key: [] for key in ids}
    for edge in edges:
        if edge["source"] not in adjacency or edge["target"] not in adjacency:
            raise ValueError(f"Unknown edge endpoint in {edge['id']}")
        adjacency[edge["source"]].append(edge["target"])
        incoming[edge["target"]].append(edge["source"])
    groups = components(ids, adjacency)
    membership = {key: i for i, group in enumerate(groups) for key in group}
    ranks = {i: 0 for i in range(len(groups))}
    for _ in groups:
        changed = False
        for edge in edges:
            a, b = membership[edge["source"]], membership[edge["target"]]
            if a != b and ranks[b] <= ranks[a]:
                ranks[b] = ranks[a] + 1
                changed = True
        if not changed:
            break
    layers = defaultdict(list)
    sizes = {}
    for node in nodes:
        label = str(node.get("label", node["id"]))
        requested = node.get("width", style.get("max_label_width", size * 14))
        lines = wrap(label, max(size * 4, requested - 2 * padding), size, style.get("font_path"))
        width = max(size * 5, max(measure(line, size, style.get("font_path")) for line in lines) + 2 * padding)
        icon_height = size * 2.5 if node.get("kind") in ("pump", "reactor", "sensor", "reservoir", "valve", "filter", "heat-exchanger", "mixer") or node.get("symbol") else 0
        height = len(lines) * size * 1.35 + 2 * padding + icon_height
        sizes[node["id"]] = {"width": width, "height": height, "lines": lines, "icon_height": icon_height}
        layers[ranks[membership[node["id"]]]].append(node["id"])
    for _ in range(4):
        for rank in sorted(layers):
            positions = {key: order for layer in layers.values() for order, key in enumerate(layer)}
            layers[rank].sort(key=lambda key: sum(positions[p] for p in incoming[key]) / len(incoming[key]) if incoming[key] else positions[key])
    node_lookup = {node["id"]: node for node in nodes}
    compartment_order = list(dict.fromkeys(node.get("compartment", "") for node in nodes))
    band_height = {}
    for compartment in compartment_order:
        band_height[compartment] = max((sum(sizes[key]["height"] + gap for key in layer if node_lookup[key].get("compartment", "") == compartment) for layer in layers.values()), default=gap) + size * 2
    band_top, top = {}, padding * 3 + size * 2
    for compartment in compartment_order:
        band_top[compartment] = top
        top += band_height[compartment] + gap
    boxes = {}
    left = padding * 3
    for rank in sorted(layers):
        width = max(sizes[key]["width"] for key in layers[rank])
        cursors = {name: band_top[name] + size * 2 for name in compartment_order}
        for key in layers[rank]:
            compartment = node_lookup[key].get("compartment", "")
            box = sizes[key]
            boxes[key] = {**box, "x": left + (width - box["width"]) / 2, "y": cursors[compartment], "rank": rank}
            cursors[compartment] += box["height"] + gap
        left += width + rank_gap
    width = max(left - rank_gap + padding * 3, size * 16)
    height = max(top + padding, size * 8)
    bands = {name: {"x": padding, "y": band_top[name], "width": width - 2 * padding,
                   "height": band_height[name]} for name in compartment_order if name}
    if spec.get("direction") == "TB":
        # Compartments become disjoint vertical bands; text remains upright.
        band_width = {name:max((sum(sizes[key]['width']+gap for key in layer if node_lookup[key].get('compartment','')==name) for layer in layers.values()),default=gap)+padding*2 for name in compartment_order}
        band_left, cursor = {},padding
        for name in compartment_order:
            band_left[name]=cursor
            cursor+=band_width[name]+gap
        cursor_y = padding * 3 + size * 2
        for rank in sorted(layers):
            cursors={name:band_left[name]+padding for name in compartment_order}
            for key in layers[rank]:
                name=node_lookup[key].get('compartment','')
                boxes[key]["x"], boxes[key]["y"] = cursors[name], cursor_y
                cursors[name] += boxes[key]["width"] + gap
            cursor_y += max(boxes[key]["height"] for key in layers[rank]) + rank_gap
        width = cursor+padding
        height = cursor_y
        bands={name:{'x':band_left[name],'y':padding*2,'width':band_width[name],'height':height-padding*3} for name in compartment_order if name}
    return {"nodes": boxes, "width": width, "height": height, "font_size": size,
            "bands": bands,
            "feedback_components": [group for group in groups if len(group) > 1]}


def port(box, side, fraction=0.5):
    if not 0<=fraction<=1: raise ValueError('Port position must be between zero and one')
    x, y, w, h = box["x"], box["y"], box["width"], box["height"]
    return {"left": (x, y + fraction*h), "right": (x+w, y+fraction*h),
            "top": (x+fraction*w, y), "bottom": (x+fraction*w, y+h)}[side]


def segment_clear(a, b, obstacles):
    for x, y, w, h in obstacles:
        if a[0] == b[0] and x < a[0] < x+w and max(min(a[1], b[1]), y) < min(max(a[1], b[1]), y+h):
            return False
        if a[1] == b[1] and y < a[1] < y+h and max(min(a[0], b[0]), x) < min(max(a[0], b[0]), x+w):
            return False
    return True


def route(start, finish, obstacles, clearance=10):
    inflated = [(x-clearance, y-clearance, w+2*clearance, h+2*clearance) for x,y,w,h in obstacles]
    xs = sorted({start[0], finish[0], *(v for x,y,w,h in inflated for v in (x, x+w))})
    ys = sorted({start[1], finish[1], *(v for x,y,w,h in inflated for v in (y, y+h))})
    if not xs or not ys:
        return [start, finish]
    xs = [xs[0]-clearance*2] + xs + [xs[-1]+clearance*2]
    ys = [ys[0]-clearance*2] + ys + [ys[-1]+clearance*2]
    source, target = (xs.index(start[0]), ys.index(start[1])), (xs.index(finish[0]), ys.index(finish[1]))
    queue = [(0, source, -1)]
    cost, previous = {(source, -1): 0}, {}
    goal = None
    while queue:
        value, current, direction = heapq.heappop(queue)
        state = (current, direction)
        if value != cost[state]:
            continue
        if current == target:
            goal = state
            break
        for dx, dy, axis in ((1,0,0),(-1,0,0),(0,1,1),(0,-1,1)):
            nxt = current[0]+dx, current[1]+dy
            if not (0 <= nxt[0] < len(xs) and 0 <= nxt[1] < len(ys)):
                continue
            a, b = (xs[current[0]],ys[current[1]]), (xs[nxt[0]],ys[nxt[1]])
            if not segment_clear(a, b, inflated):
                continue
            score = value + abs(a[0]-b[0])+abs(a[1]-b[1]) + (clearance*2 if direction not in (-1,axis) else 0)
            successor = (nxt,axis)
            if score < cost.get(successor, math.inf):
                cost[successor], previous[successor] = score, state
                heapq.heappush(queue,(score,nxt,axis))
    if goal is None:
        raise ValueError("No obstacle-free route could be found")
    points = []
    while goal:
        point = goal[0]
        points.append((xs[point[0]],ys[point[1]]))
        goal = previous.get(goal)
    points.reverse()
    reduced = points[:1]
    for i in range(1,len(points)-1):
        a,b,c = points[i-1:i+2]
        if not (a[0] == b[0] == c[0] or a[1] == b[1] == c[1]):
            reduced.append(b)
    return reduced + points[-1:]
