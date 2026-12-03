"""NitroPoly connection, corner, extend, stitch, view-planar and topology selection tools (batch 036).

Source (read only, independently reimplemented; no license in the file):
NitroPoly 2.0, Srivignesh (MSTools/建模/NitroPoly 2.0.py, 2041 lines, PyMEL). Batch 032 moved the
loop shaping and smart connect/remove to hard_surface_loops; this module covers corner45
(1109-1158), edgeExtend (1160-1248), cornerConnect / connectCorner / buildAngle (1355-1517),
cutAndStitch (1519-1635), endConnect (1637-1685), distConnect (1687-1719), vertexToEdge
(1737-1773), connectToVertex (1775-1799), viewPlanar (1963-1992), uvEdge (755-778),
pointTopoint (780-792) and faceBorderSel (794-882).
"""
from ..host.scene import atomic_undo_group, commands
from .hard_surface import mesh_path, selection_parts
from .hard_surface_loops import _points, _set_points
from .modeling_common import ModelingResult, require_editable

_ID = lambda name: int(name.rsplit('[', 1)[1][:-1])  # noqa: E731


def _one_mesh(nodes, kinds, message):
    parts = {n: p for n, p in selection_parts(nodes).items() if any(p[k] for k in kinds)}
    if len(parts) != 1:
        raise ValueError(message)
    node, part = next(iter(parts.items()))
    require_editable([node])
    return node, part


def _fn(node):
    from maya.api import OpenMaya as om
    return om.MFnMesh(mesh_path(node))


def _edge_faces(node):
    from maya.api import OpenMaya as om
    it = om.MItMeshEdge(mesh_path(node))
    result = {}
    while not it.isDone():
        result[it.index()] = list(it.getConnectedFaces())
        it.next()
    return result


def _soften(node, before_edges):
    cmds = commands()
    after = cmds.polyEvaluate(node, edge=True)
    created = [f'{node}.e[{i}]' for i in range(before_edges, after)]
    if created:
        cmds.polySoftEdge(created, angle=180, constructionHistory=False)
    return created


# ---------------------------------------------------------------- corner 45

def corner_45(direction='positive', nodes=None):
    """Tilt faces to 45 degrees about one of their edges (corner45 1109-1153).

    Select one pivot edge and the faces to tilt. Each other vertex p of the faces moves to
    p + normal(mid - p) x normal(edge) * |mid - p| with mid the first edge vertex: a face lying
    flat next to the edge rises (or sinks with 'negative') by its distance from the edge.
    """
    from maya.api import OpenMaya as om
    node, part = _one_mesh(nodes, ('e', 'f'), '请在一个模型上选择一条轴边和要折起的面。')
    if len(part['e']) != 1 or not part['f']:
        raise ValueError('请选择一条轴边和至少一个面。')
    fn = _fn(node)
    pivot = fn.getEdgeVertices(next(iter(part['e'])))
    points = _points(node)
    mp, lp = om.MVector(points[pivot[0]]), om.MVector(points[pivot[1]])
    axis = (lp - mp) if direction == 'positive' else (mp - lp)
    moving = {v for f in part['f'] for v in fn.getPolygonVertices(f)} - set(pivot)
    moves = {}
    for index in moving:
        p = om.MVector(points[index])
        to_mid = mp - p
        if to_mid.length() < 1e-9:
            continue
        moves[index] = om.MPoint(p + (to_mid.normal() ^ axis.normal()) * to_mid.length())
    result = ModelingResult()
    with atomic_undo_group('45 度斜角'):
        _set_points(node, moves)
        commands().select([f'{node}.f[{f}]' for f in part['f']])
        result.changed.append(node)
    result.message = f'已折起 {len(moves)} 个顶点。'
    return result


# ---------------------------------------------------------------- edge extend

def edge_extend(merge_distance=0.01, nodes=None):
    """Fill a border corner with a quad (edgeExtend 1160-1248).

    One border vertex: its two border edges and a fourth point side1 + side2 - vertex make a new
    quad; the new point is welded to an existing vertex within merge_distance. One border edge:
    bridge the two border edges that touch its ends.
    """
    from maya.api import OpenMaya as om
    cmds = commands()
    node, part = _one_mesh(nodes, ('vtx', 'e'), '请在一个模型上选择一个边界顶点或一条边界边。')
    faces = _edge_faces(node)
    fn = _fn(node)
    border = [e for e, f in faces.items() if len(f) == 1]
    result = ModelingResult()
    if part['vtx']:
        if len(part['vtx']) != 1:
            raise ValueError('请只选择一个边界顶点。')
        vertex = next(iter(part['vtx']))
        edges = [e for e in border if vertex in fn.getEdgeVertices(e)]
        if len(edges) != 2:
            raise ValueError('所选顶点不是只连接两条边界边的拐角顶点。')
        sides = [next(v for v in fn.getEdgeVertices(e) if v != vertex) for e in edges]
        points = _points(node)
        fourth = om.MVector(points[sides[0]]) + om.MVector(points[sides[1]]) - om.MVector(points[vertex])
        face = faces[edges[0]][0]
        ring = list(fn.getPolygonVertices(face))
        position = ring.index(vertex)
        # keep the winding of the neighbour face: walk the new quad opposite to it
        forward = ring[(position + 1) % len(ring)] == sides[0]
        order = [sides[0], vertex, sides[1]] if forward else [sides[1], vertex, sides[0]]
        with atomic_undo_group('边界补面'):
            before = cmds.polyEvaluate(node, vertex=True)
            cmds.polyAppendVertex(node, append=[order[0], order[1], order[2], (fourth.x, fourth.y, fourth.z)],
                                  constructionHistory=False)
            new = cmds.polyEvaluate(node, vertex=True) - 1
            if new >= before and merge_distance > 0:
                points = _points(node)
                target = om.MPoint(points[new])
                near = [(points[i].distanceTo(target), i) for i in range(before) if i not in order]
                near = [n for n in near if n[0] <= merge_distance]
                if near:
                    index = min(near)[1]
                    p = points[index]
                    cmds.xform(f'{node}.vtx[{new}]', worldSpace=True, translation=(p.x, p.y, p.z))
                    cmds.polyMergeVertex([f'{node}.vtx[{index}]', f'{node}.vtx[{new}]'], distance=merge_distance,
                                         constructionHistory=False)
            result.changed.append(node)
            result.details.append({'mesh': node, 'action': 'corner_quad'})
        result.message = '已补出拐角四边面。'
        return result
    if len(part['e']) != 1 or next(iter(part['e'])) not in border:
        raise ValueError('请只选择一条边界边。')
    edge = next(iter(part['e']))
    ends = set(fn.getEdgeVertices(edge))
    neighbours = [e for e in border if e != edge and ends & set(fn.getEdgeVertices(e))]
    if len(neighbours) != 2:
        raise ValueError('所选边界边两端没有各连接一条边界边。')
    with atomic_undo_group('边界补面'):
        cmds.polyBridgeEdge([f'{node}.e[{e}]' for e in neighbours], divisions=0, constructionHistory=False)
        result.changed.append(node)
        result.details.append({'mesh': node, 'action': 'bridge'})
    result.message = '已桥接相邻边界边。'
    return result


# ---------------------------------------------------------------- connect variants

def _fix_corners(node, created):
    """Turn triangle + pentagon around each cut-corner edge into three quads (buildAngle 1389-1419)."""
    from maya.api import OpenMaya as om
    cmds = commands()
    fixed = 0
    for name in created:
        fn = _fn(node)
        edge = _ID(name)
        if edge >= fn.numEdges:
            continue
        a, b = fn.getEdgeVertices(edge)
        faces = _edge_faces(node)[edge]
        sizes = {f: len(fn.getPolygonVertices(f)) for f in faces}
        if sorted(sizes.values()) != [3, 5]:
            continue
        pentagon = next(f for f, n in sizes.items() if n == 5)
        ring = list(fn.getPolygonVertices(pentagon))
        near = set()
        for v in (a, b):
            i = ring.index(v)
            near.update((ring[i - 1], ring[(i + 1) % 5], v))
        top = [v for v in ring if v not in near]
        if len(top) != 1:
            continue
        points = _points(node)
        mid = (om.MVector(points[a]) + om.MVector(points[b])) * .5
        target = mid + (om.MVector(points[top[0]]) - mid) / 3.0
        count = cmds.polyEvaluate(node, vertex=True)
        cmds.polySubdivideEdge(f'{node}.e[{edge}]', divisions=1, constructionHistory=False)
        cmds.xform(f'{node}.vtx[{count}]', worldSpace=True, translation=(target.x, target.y, target.z))
        edges = cmds.polyEvaluate(node, edge=True)
        cmds.polyConnectComponents([f'{node}.vtx[{count}]', f'{node}.vtx[{top[0]}]'], constructionHistory=False)
        _soften(node, edges)
        fixed += 1
    return fixed


def _end_connect(node, edge):
    """Split the hexagon next to the edge into three quads around a centre vertex (endConnect 1637-1685)."""
    cmds = commands()
    fn = _fn(node)
    hexes = [f for f in _edge_faces(node)[edge] if len(fn.getPolygonVertices(f)) == 6]
    if len(hexes) != 1:
        raise ValueError('所选边旁边需要恰好一个六边面。')
    ring = list(fn.getPolygonVertices(hexes[0]))
    a, b = fn.getEdgeVertices(edge)
    start = ring.index(a) if ring[(ring.index(a) + 1) % 6] == b else ring.index(b)
    ring = ring[start:] + ring[:start]
    centre = cmds.polyEvaluate(node, vertex=True)
    cmds.polyPoke(f'{node}.f[{hexes[0]}]', constructionHistory=False)
    fn = _fn(node)
    drop = []
    for v in (ring[1], ring[3], ring[5]):
        drop.extend(e for e in range(fn.numEdges) if set(fn.getEdgeVertices(e)) == {centre, v})
    cmds.polyDelEdge([f'{node}.e[{e}]' for e in drop], cleanVertices=False, constructionHistory=False)
    fn = _fn(node)
    spokes = [f'{node}.e[{e}]' for e in range(fn.numEdges) if centre in fn.getEdgeVertices(e)]
    cmds.polySoftEdge(spokes, angle=180, constructionHistory=False)
    return spokes


def special_connect(mode='corner', target=None, nodes=None):
    """NitroPoly connection variants.

    corner: cornerConnect (1481-1517) connect edges or vertices, then rebuild each cut corner as
    quads (buildAngle). end: endConnect (1637-1685) on one edge beside a hexagon. ring: distConnect
    (1687-1719) two edges, connected directly when they share a face, else along the edge ring
    between them. vertex_to_edge: vertexToEdge (1737-1773) split the edge at the vertex's
    projection and connect. to_vertex: connectToVertex (1775-1799) connect every selected vertex to
    the target vertex. New edges are soft.
    """
    from maya.api import OpenMaya as om
    cmds = commands()
    if mode not in ('corner', 'end', 'ring', 'vertex_to_edge', 'to_vertex'):
        raise ValueError('请选择连接方式。')
    node, part = _one_mesh(nodes, ('vtx', 'e'), '请在一个模型上选择顶点或边。')
    result = ModelingResult()
    with atomic_undo_group('连接工具'):
        edges_before = cmds.polyEvaluate(node, edge=True)
        vertices_before = cmds.polyEvaluate(node, vertex=True)
        if mode == 'corner':
            names = [f'{node}.e[{e}]' for e in sorted(part['e'])] or [f'{node}.vtx[{v}]' for v in sorted(part['vtx'])]
            if len(names) < 2:
                raise ValueError('至少选择两条边或两个顶点。')
            cmds.polyConnectComponents(names, constructionHistory=False)
            if part['e']:
                created = cmds.ls(cmds.polyListComponentConversion(
                    f'{node}.vtx[{vertices_before}:{cmds.polyEvaluate(node, vertex=True) - 1}]', toEdge=True,
                    internal=True), flatten=True) if cmds.polyEvaluate(node, vertex=True) > vertices_before else []
                cmds.polySoftEdge(created or names, angle=180, constructionHistory=False)
            else:
                created = _soften(node, edges_before)
            if not created:
                raise ValueError('所选组件无法连接（需在相邻的面上）。')
            details = {'connected': len(created), 'corners': _fix_corners(node, created)}
        elif mode == 'end':
            if len(part['e']) != 1:
                raise ValueError('请只选择一条边。')
            details = {'spokes': len(_end_connect(node, next(iter(part['e']))))}
        elif mode == 'ring':
            if len(part['e']) != 2:
                raise ValueError('请选择两条边。')
            first, second = sorted(part['e'])
            faces = _edge_faces(node)
            if set(faces[first]) & set(faces[second]):
                path = [first, second]
            else:
                path = [int(e) for e in cmds.polySelect(node, edgeRingPath=(first, second), noSelection=True) or []]
                if len(path) < 2:
                    raise ValueError('两条边不在同一面上，也不在同一个边环上。')
            cmds.polyConnectComponents([f'{node}.e[{e}]' for e in path], constructionHistory=False)
            created = cmds.ls(cmds.polyListComponentConversion(
                f'{node}.vtx[{vertices_before}:{cmds.polyEvaluate(node, vertex=True) - 1}]', toEdge=True,
                internal=True), flatten=True)
            cmds.polySoftEdge(created, angle=180, constructionHistory=False)
            details = {'ring': len(path)}
        elif mode == 'vertex_to_edge':
            if len(part['vtx']) != 1 or len(part['e']) != 1:
                raise ValueError('请选择一个顶点和一条边。')
            vertex, edge = next(iter(part['vtx'])), next(iter(part['e']))
            fn = _fn(node)
            v0, v1 = fn.getEdgeVertices(edge)
            points = _points(node)
            p0, p1, p = (om.MVector(points[i]) for i in (v0, v1, vertex))
            axis = p1 - p0
            t = ((p - p0) * axis) / (axis * axis)
            if not 1e-4 < t < 1 - 1e-4:
                raise ValueError('顶点在边上的投影不在边的两端之间。')
            cmds.polySplit(node, insertpoint=[(edge, t)], constructionHistory=False)
            new = cmds.polyEvaluate(node, vertex=True) - 1
            cmds.polyConnectComponents([f'{node}.vtx[{vertex}]', f'{node}.vtx[{new}]'], constructionHistory=False)
            created = _soften(node, edges_before)
            if len(created) < 2:
                raise ValueError('顶点与边不在同一个面上，无法连接。')
            details = {'ratio': t}
        else:
            targets = [t for t in (target or []) if '.vtx[' in t]
            if len(targets) != 1:
                raise ValueError('请在“目标顶点”中载入一个顶点。')
            goal = _ID(cmds.ls(targets, flatten=True)[0])
            sources = sorted(part['vtx'] - {goal})
            if not sources:
                raise ValueError('请选择要连接到目标顶点的顶点。')
            for v in sources:
                cmds.polyConnectComponents([f'{node}.vtx[{goal}]', f'{node}.vtx[{v}]'], constructionHistory=False)
            created = _soften(node, edges_before)
            if not created:
                raise ValueError('所选顶点与目标顶点不在同一个面上。')
            details = {'connected': len(created)}
        result.changed.append(node)
        result.details.append(dict(details, mesh=node, mode=mode))
    result.message = f'连接完成（{mode}）。'
    return result


# ---------------------------------------------------------------- cut and stitch

def cut_and_stitch(source_edges=None, threshold=0.1, weld=True, nodes=None):
    """Split the selected (sparse) edges where the vertices of a dense edge chain project onto
    them, move the new vertices onto those vertices and weld (cutAndStitch 1519-1635).

    source_edges: the dense edge chain (the original "Load Edge Loop"). Vertices farther than
    threshold from an edge line are ignored. weld merges on the same mesh only.
    """
    from maya.api import OpenMaya as om
    from .hard_surface_loops import edge_chains
    cmds = commands()
    dense = selection_parts(source_edges or [])
    dense = {n: p for n, p in dense.items() if p['e']}
    if len(dense) != 1:
        raise ValueError('请在“原始边环”中载入一条边链。')
    high, high_part = next(iter(dense.items()))
    low, part = _one_mesh(nodes, ('e',), '请在一个模型上选择要缝合的边。')
    if threshold <= 0:
        raise ValueError('阈值应大于 0。')
    high_points = _points(high)
    chain = [v for c, _ in edge_chains(high, high_part['e']) for v in c]
    targets = [om.MVector(high_points[v]) for v in chain]
    fn = _fn(low)
    low_points = _points(low)
    plan = []
    for edge in sorted(part['e']):
        v0, v1 = fn.getEdgeVertices(edge)
        p0, p1 = om.MVector(low_points[v0]), om.MVector(low_points[v1])
        axis = p1 - p0
        length = axis.length()
        hits = []
        for target in targets:
            t = ((target - p0) * axis) / (length * length)
            if not 0 <= t <= 1 or (p0 + axis * t - target).length() > threshold:
                continue
            hits.append((t, target))
        if hits:
            plan.append((edge, v0, v1, sorted(hits, key=lambda h: h[0])))
    if not plan:
        raise ValueError('原始边链的顶点没有落在所选边附近（可调大阈值）。')
    result = ModelingResult()
    with atomic_undo_group('切割缝合'):
        before = cmds.polyEvaluate(low, vertex=True)
        moved = []
        for edge, v0, v1, hits in plan:
            inner = []
            for t, target in hits:
                if t < 1e-3:
                    moved.append((v0, target))
                elif t > 1 - 1e-3:
                    moved.append((v1, target))
                else:
                    inner.append((t, target))
            if inner:
                # subdivide evenly, then pair the new vertices with the targets in order along the edge
                count = cmds.polyEvaluate(low, vertex=True)
                cmds.polySubdivideEdge(f'{low}.e[{edge}]', divisions=len(inner), constructionHistory=False)
                points = _points(low)
                p0 = om.MVector(low_points[v0])
                axis = om.MVector(low_points[v1]) - p0
                created = sorted(range(count, cmds.polyEvaluate(low, vertex=True)),
                                 key=lambda i: (om.MVector(points[i]) - p0) * axis)
                moved.extend((index, target) for index, (_, target) in zip(created, inner))
        for index, target in moved:
            cmds.xform(f'{low}.vtx[{index}]', worldSpace=True, translation=(target.x, target.y, target.z))
        details = {'mesh': low, 'new_vertices': cmds.polyEvaluate(low, vertex=True) - before}
        if weld and high == low:
            ids = sorted({i for i, _ in moved} | set(chain))
            cmds.polyMergeVertex([f'{low}.vtx[{i}]' for i in ids], distance=threshold * 1e-2,
                                 constructionHistory=False)
            details['welded'] = True
        result.changed.append(low)
        result.details.append(details)
    result.message = f'已缝合 {len(moved)} 个顶点。'
    return result


# ---------------------------------------------------------------- view planar

def flatten_to_view(direction='camera', camera='', nodes=None):
    """Flatten the selected components onto the plane through their centre that faces the view
    (viewPlanar 1963-1992). direction 'camera' uses the camera's view axis (the active view, or
    the named camera, persp without a view); 'x'/'y'/'z' use a world axis.
    """
    from maya.api import OpenMaya as om
    cmds = commands()
    if direction not in ('camera', 'x', 'y', 'z'):
        raise ValueError('请选择压平方向。')
    parts = {n: p for n, p in selection_parts(nodes).items() if p['vtx'] or p['e'] or p['f']}
    if not parts:
        raise ValueError('请选择顶点、边或面。')
    require_editable(list(parts))
    if direction == 'camera':
        if not camera:
            camera = 'persp'
            if not cmds.about(batch=True):
                from maya.api import OpenMayaUI as omui
                camera = omui.M3dView.active3dView().getCamera().fullPathName()
        found = cmds.ls(camera, long=True)
        if not found:
            raise ValueError(f'摄像机不存在：{camera}')
        selection = om.MSelectionList()
        selection.add(found[0])
        path = selection.getDagPath(0)
        path.extendToShape()
        normal = om.MFnCamera(path).viewDirection(om.MSpace.kWorld)
    else:
        normal = om.MVector(*{'x': (1, 0, 0), 'y': (0, 1, 0), 'z': (0, 0, 1)}[direction])
    normal.normalize()
    result = ModelingResult()
    with atomic_undo_group('沿视图压平'):
        for node, part in parts.items():
            names = [f'{node}.{k}[{i}]' for k in ('vtx', 'e', 'f') for i in part[k]]
            ids = sorted({_ID(v) for v in cmds.ls(cmds.polyListComponentConversion(names, toVertex=True),
                                                 flatten=True)})
            if len(ids) < 2:
                continue
            points = _points(node)
            centre = sum((om.MVector(points[i]) for i in ids), om.MVector()) / len(ids)
            _set_points(node, {i: points[i] - normal * ((om.MVector(points[i]) - centre) * normal) for i in ids})
            result.changed.append(node)
            result.details.append({'mesh': node, 'vertices': len(ids)})
    if not result.changed:
        raise ValueError('至少需要两个顶点。')
    result.message = f'已压平 {sum(d["vertices"] for d in result.details)} 个顶点。'
    return result


# ---------------------------------------------------------------- topology selection

def _uv_border_edges(node):
    from maya.api import OpenMaya as om
    path = mesh_path(node)
    fn = om.MFnMesh(path)
    face_uv = {}
    it = om.MItMeshPolygon(path)
    has_uv = fn.numUVs() > 0
    while not it.isDone():
        for k, v in enumerate(it.getVertices()):
            face_uv[(it.index(), v)] = it.getUVIndex(k) if has_uv and it.hasUVs() else -1
        it.next()
    result = []
    for edge, faces in _edge_faces(node).items():
        if len(faces) != 2:
            result.append(edge)
            continue
        a, b = fn.getEdgeVertices(edge)
        if any(face_uv.get((faces[0], v)) != face_uv.get((faces[1], v)) for v in (a, b)):
            result.append(edge)
    return result


def _face_neighbours(node):
    from maya.api import OpenMaya as om
    it = om.MItMeshPolygon(mesh_path(node))
    result = {}
    while not it.isDone():
        result[it.index()] = list(it.getConnectedFaces())
        it.next()
    return result


def _distances(neighbours, start):
    distance, frontier = {start: 0}, [start]
    while frontier:
        nxt = []
        for face in frontier:
            for other in neighbours[face]:
                if other not in distance:
                    distance[other] = distance[face] + 1
                    nxt.append(other)
        frontier = nxt
    return distance


def topology_select(mode='uv_border', nodes=None):
    """Selection helpers: uv_border (uvEdge 755-778, UV seam and border edges of the objects);
    shortest_path (pointTopoint 780-792, edge path between two vertices); face_rect
    (faceBorderSel 794-882, the faces of the rectangle spanned by two corner faces of a quad grid:
    every face that lies on a shortest face path between them).
    """
    cmds = commands()
    if mode not in ('uv_border', 'shortest_path', 'face_rect'):
        raise ValueError('请选择选择方式。')
    parts = selection_parts(nodes)
    if not parts:
        raise ValueError('请选择模型或其组件。')
    result = ModelingResult()
    selected = []
    if mode == 'uv_border':
        for node in parts:
            selected.extend(f'{node}.e[{e}]' for e in _uv_border_edges(node))
    else:
        key = 'vtx' if mode == 'shortest_path' else 'f'
        node, part = next(((n, p) for n, p in parts.items() if len(p[key]) == 2), (None, None))
        if not node:
            raise ValueError('请在一个模型上选择两个顶点。' if key == 'vtx' else '请在一个模型上选择两个面。')
        first, second = sorted(part[key])
        if mode == 'shortest_path':
            cmds.select(clear=True)
            path = cmds.polySelect(node, shortestEdgePath=(first, second)) or []
            selected = [f'{node}.e[{e}]' for e in path]
        else:
            neighbours = _face_neighbours(node)
            d1, d2 = _distances(neighbours, first), _distances(neighbours, second)
            if second not in d1:
                raise ValueError('两个面不在同一个连续表面上。')
            total = d1[second]
            selected = [f'{node}.f[{f}]' for f in d1 if f in d2 and d1[f] + d2[f] == total]
    if not selected:
        raise ValueError('没有找到符合条件的组件。')
    cmds.select(selected)
    result.changed = list(parts)
    result.details = selected
    result.message = f'已选择 {len(selected)} 个组件。'
    return result
