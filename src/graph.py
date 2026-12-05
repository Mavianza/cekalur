"""Validasi, analisis, dan ekspor flowchart."""
from collections import deque
import re
from xml.etree.ElementTree import Element, SubElement, indent, tostring

KINDS = {"start": "Mulai", "step": "Proses", "choice": "Keputusan", "end": "Selesai"}
MAX_NODES, MAX_EDGES = 32, 80
ID = re.compile(r"[ne][1-9][0-9]{0,5}\Z")
INVALID_TEXT = re.compile(r"[\x00-\x1f\x7f-\x9f\ud800-\udfff\ufffe\uffff]")


class Invalid(ValueError):
    """Proyek atau input tidak valid."""


def clean_text(value, length, label, *, optional=False):
    if not isinstance(value, str) or INVALID_TEXT.search(value):
        raise Invalid(f"{label} harus berupa teks satu baris.")
    cleaned = value.strip()
    if len(cleaned) > length or (not optional and not cleaned):
        raise Invalid(f"{label} maksimal {length} karakter dan {'boleh' if optional else 'tidak boleh'} kosong.")
    return cleaned


def valid_id(value, prefix):
    return isinstance(value, str) and ID.fullmatch(value) and value.startswith(prefix)


def valid_project(raw):
    if not isinstance(raw, dict) or type(raw.get("version")) is not int or raw["version"] != 1:
        raise Invalid("Versi proyek harus 1.")
    nodes, edges = raw.get("nodes"), raw.get("edges")
    if not isinstance(nodes, list) or len(nodes) > MAX_NODES or not isinstance(edges, list) or len(edges) > MAX_EDGES:
        raise Invalid("Proyek maksimal 32 simpul dan 80 panah.")
    ids = set()
    name = clean_text(raw.get("name"), 72, "Nama proyek")
    cleaned_nodes = []
    for node in nodes:
        if not isinstance(node, dict) or not valid_id(node.get("id"), "n") or node["id"] in ids:
            raise Invalid("ID simpul harus unik dan berbentuk n diikuti nomor positif.")
        kind = node.get("kind")
        if not isinstance(kind, str) or kind not in KINDS:
            raise Invalid("Jenis simpul tidak dikenal.")
        ids.add(node["id"])
        cleaned_nodes.append(dict(id=node["id"], kind=kind, title=clean_text(node.get("title"), 72, "Judul simpul")))

    links, edge_ids = [], set()
    for edge in edges:
        if not isinstance(edge, dict) or not valid_id(edge.get("id"), "e") or edge["id"] in edge_ids:
            raise Invalid("ID panah harus unik dan berbentuk e diikuti nomor positif.")
        source, target = edge.get("source"), edge.get("target")
        if not isinstance(source, str) or not isinstance(target, str) or source not in ids or target not in ids:
            raise Invalid("Setiap panah harus menunjuk dua simpul yang ada.")
        edge_ids.add(edge["id"])
        links.append(dict(id=edge["id"], source=source, target=target, label=clean_text(edge.get("label"), 36, "Label panah", optional=True)))

    by_id = lambda item: int(item["id"][1:])
    return dict(version=1, name=name, nodes=sorted(cleaned_nodes, key=by_id), edges=sorted(links, key=by_id))


def bfs(adjacency, roots):
    prev = dict.fromkeys(roots)
    distance = {key: 0 for key in roots}
    queue = deque(roots)
    while queue:
        src = queue.popleft()
        for dst in adjacency[src]:
            if dst not in distance:
                distance[dst] = distance[src] + 1
                prev[dst] = src
                queue.append(dst)
    return distance, prev


def path_to(previous, node):
    chain = [node]
    while previous[chain[-1]] is not None:
        chain.append(previous[chain[-1]])
    return chain[::-1]


def components(adjacency, reverse, vertices):
    """Kosaraju dengan ukuran graf dibatasi oleh validasi proyek."""
    def visit(node, graph, seen, output):
        seen.add(node)
        for nxt in graph[node]:
            if nxt in vertices and nxt not in seen:
                visit(nxt, graph, seen, output)
        output.append(node)

    order, seen = [], set()
    for node in adjacency:
        if node in vertices and node not in seen:
            visit(node, adjacency, seen, order)
    seen.clear()
    for node in reversed(order):
        if node not in seen:
            output = []
            visit(node, reverse, seen, output)
            yield sorted(output, key=lambda key: int(key[1:]))


def analyze(project):
    nodes = {node["id"]: node for node in project["nodes"]}
    ids = list(nodes)
    links = project["edges"]
    issues, outgoing = [], {key: [] for key in nodes}
    forward = {key: [] for key in nodes}
    reverse = {key: [] for key in nodes}
    in_count = dict.fromkeys(nodes, 0)

    def add(code, title, detail, ids=(), path=(), severity="error"):
        issues.append(dict(code=code, title=title, detail=detail, nodes=list(ids), path=list(path), severity=severity))

    starts = [key for key, node in nodes.items() if node["kind"] == "start"]
    ends = [key for key, node in nodes.items() if node["kind"] == "end"]
    for edge in links:
        a, b = edge["source"], edge["target"]
        outgoing[a].append(edge)
        in_count[b] += 1
        if a not in ends:
            forward[a].append(b)
            reverse[b].append(a)

    if len(starts) != 1:
        add("start-count", "Tetapkan satu simpul Mulai", "Satu titik masuk diperlukan untuk menelusuri alur.", starts)
    if not ends:
        add("end-count", "Tambahkan simpul Selesai", "Setidaknya satu titik akhir diperlukan.")
    for key, node in nodes.items():
        edges = outgoing[key]
        title = node["title"]
        kind = node["kind"]
        if kind == "start" and in_count[key]:
            add("incoming-start", "Panah kembali ke Mulai", title + " harus menjadi titik masuk.", [key])
        if kind in ("start", "step") and len(edges) != 1:
            add("step-exit", "Periksa panah keluar", title + " memerlukan tepat satu panah keluar.", [key])
        if kind == "end" and edges:
            add("end-exit", "Panah keluar dari Selesai", title + " adalah titik berhenti. Hapus panah keluarnya.", [key])
        if kind == "choice":
            labels = [edge["label"].casefold() for edge in edges]
            if len(edges) < 2 or "" in labels or len(set(labels)) != len(labels):
                add("choice-labels", "Perjelas cabang keputusan",
                    title + " membutuhkan paling sedikit dua panah dengan label berbeda.", [key])

    reachable, previous = bfs(forward, starts if len(starts) == 1 else [])
    can_finish = bfs(reverse, ends)[0]
    trapped = set()
    if len(starts) == 1:
        for key in ids:
            if key not in reachable:
                add("unreachable", "Simpul tidak terjangkau", nodes[key]["title"] + " tidak dapat dicapai dari Mulai.", [key])
        if ends:
            for keys in components(forward, reverse, reachable):
                if len(keys) == 1 and keys[0] not in forward[keys[0]]:
                    continue
                entry = min(keys, key=lambda key: (reachable[key], ids.index(key)))
                route = path_to(previous, entry)
                if any(key in can_finish for key in keys):
                    add("cycle-exit", "Putaran memiliki jalan keluar",
                        "Alur dapat berulang. Pastikan kondisi keluar ditulis dengan jelas.", keys, route, "warning")
                else:
                    trapped.update(keys)
                    add("cycle-trap", "Putaran tanpa jalan keluar",
                        "Dari simpul dalam putaran ini tidak tersedia jalur ke Selesai.", keys, route)
            for key in reachable:
                if key not in can_finish and key not in trapped:
                    add("dead-route", "Jalur buntu", nodes[key]["title"] + " tidak memiliki jalur ke Selesai.",
                        [key], path_to(previous, key))

    issues.sort(key=lambda issue: issue["severity"] != "error")
    return dict(
        issues=issues,
        reached=len(reachable),
        canFinish=sum(key in can_finish for key in reachable),
        levels=reachable,
        startUnique=len(starts) == 1,
    )


def layout(project, report):
    levels = report["levels"]
    columns = {}
    last = max(levels.values(), default=-1)
    separate = last + 1 if levels else 0
    for node in project["nodes"]:
        column = levels.get(node["id"], separate)
        columns.setdefault(column, []).append(node["id"])
    rows = max(map(len, columns.values()), default=1)
    positions = {}
    for column, entries in columns.items():
        for row, key in enumerate(entries):
            positions[key] = dict(x=26 + column * 158, y=66 + 99 * row + 25 * (rows - len(entries)), w=120, h=50)
    width = max(460, 26 + (max(columns, default=0) + 1) * 158)
    height = max(210, 120 + rows * 99)
    return dict(positions=positions, width=width, height=height)


def drawio(project, report):
    positions = layout(project, report)["positions"]
    package = Element("mxfile", {"host": "app.diagrams.net", "compressed": "false"})
    page = SubElement(package, "diagram", {"name": project["name"], "id": "cekalur-page"})
    model = SubElement(page, "mxGraphModel", {"grid": "1", "gridSize": "10", "page": "0", "math": "0", "shadow": "0"})
    root = SubElement(model, "root")
    SubElement(root, "mxCell", {"id": "0"})
    SubElement(root, "mxCell", {"id": "1", "parent": "0"})
    for node in project["nodes"]:
        shape = {"start": "rounded=1;arcSize=45;", "step": "rounded=1;arcSize=10;",
                 "choice": "shape=rhombus;perimeter=rhombusPerimeter;", "end": "rounded=1;arcSize=45;strokeWidth=2;"}[node["kind"]]
        cell = SubElement(root, "mxCell", {
            "id": node["id"], "value": node["title"], "vertex": "1", "parent": "1",
            "style": shape + "html=0;whiteSpace=wrap;fillColor=#E1F0E4;strokeColor=#244B4B;fontColor=#183039;"
        })
        pos = positions[node["id"]]
        SubElement(cell, "mxGeometry", {
            "x": str(pos["x"]), "y": str(pos["y"]), "width": str(pos["w"]), "height": str(pos["h"]), "as": "geometry",
        })
    for edge in project["edges"]:
        cell = SubElement(root, "mxCell", {
            "id": edge["id"], "source": edge["source"], "target": edge["target"], "edge": "1", "parent": "1",
            "value": edge["label"], "style": "edgeStyle=orthogonalEdgeStyle;rounded=1;endArrow=block;html=0;"
        })
        SubElement(cell, "mxGeometry", {"relative": "1", "as": "geometry"})
    indent(package, space="  ")
    return tostring(package, encoding="utf-8", xml_declaration=True) + b"\n"
