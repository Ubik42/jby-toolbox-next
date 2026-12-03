"""Cut a slit (panel line) along a stroke on a mesh: pure function plus a viewport tool (batch 032).

Source (read only, independently reimplemented; Japanese comments, no license):
DMC_DrawSlitEdgeCtx (MST_DATA/scripts/DMC_DrawSlitEdgeCtx.py, 769 lines; launcher
MSTools/建模/边隙绘制插件.py). DrawSlitEdgeCtx (15-19) is a draggerContext that draws a CV curve
(DSlE_B 52-64), projects it onto the mesh from the camera (DSlE_C 66-149), walks the curve
recording where the closest face changes and splits the crossed edges with polySplit
(Split_by_CV 195-363), then opens the new edges with polySplitEdge and pushes the two sides
apart (slitEdgeB 464-610).

slit_edges() takes world points directly and can be validated without a view; slit_draw_tool()
only collects points from the viewport and calls it on release.
"""
import re

from ..host.scene import atomic_undo_group, commands
from .hard_surface import mesh_path
from .modeling_common import ModelingResult, require_editable, transforms

CONTEXT = 'ubikSlitEdgeCtx'
_STATE = {}


def parse_points(text):
    """'x y z; x y z; ...' -> list of 3-tuples."""
    values = [float(v) for v in re.split(r'[\s,;]+', (text or '').strip()) if v]
    if len(values) % 3:
        raise ValueError('坐标数量应为 3 的倍数（x y z; x y z; ...）。')
    return [tuple(values[i:i + 3]) for i in range(0, len(values), 3)]


def crossing_points(node, points, snap=0.02, ends_snap=None, vertex=False, extend_ends=False):
    """Edge crossings [(edge id, fraction)] of a surface stroke, in stroke order.

    The stroke is sampled densely; whenever the closest face changes the shared edge of the two
    faces is crossed (Split_by_CV 250-309). Fractions within `snap` of an end snap to 0 or 1;
    ends_snap applies a wider snap to the first and last crossing (Split_by_CV 283-299: 15 % for
    the first, 10 % for the last); vertex snaps every crossing to the nearer end (Ctrl+Shift,
    snapP 5). extend_ends adds the border edge where a stroke that starts or ends off the mesh
    enters it (DSlE_C 108-127 extrapolates the curve ends that miss the mesh).
    """
    from maya.api import OpenMaya as om
    path = mesh_path(node)
    fn = om.MFnMesh(path)
    poly = om.MItMeshPolygon(path)
    inv = path.inclusiveMatrixInverse()
    edge_length = 0.0
    it = om.MItMeshEdge(path)
    while not it.isDone():
        edge_length += it.length()
        it.next()
    step = max(edge_length / max(fn.numEdges, 1) / 8.0, 1e-4)
    samples = []
    for a, b in zip(points, points[1:]):
        a, b = om.MPoint(a), om.MPoint(b)
        count = max(1, int((b - a).length() / step))
        samples.extend(a + (b - a) * (i / float(count)) for i in range(count))
    samples.append(om.MPoint(points[-1]))
    faces = [fn.getClosestPoint(p, om.MSpace.kWorld)[1] for p in samples]
    local = fn.getPoints(om.MSpace.kObject)
    result = []
    for i in range(1, len(samples)):
        if faces[i] == faces[i - 1]:
            continue
        poly.setIndex(faces[i - 1])
        first = set(poly.getEdges())
        poly.setIndex(faces[i])
        shared = first & set(poly.getEdges())
        if not shared:
            continue
        edge = shared.pop()
        v0, v1 = fn.getEdgeVertices(edge)
        p0, p1 = om.MVector(local[v0]), om.MVector(local[v1])
        mid = om.MVector((samples[i - 1] + om.MVector(samples[i])) * .5 * inv)
        axis = p1 - p0
        t = min(1.0, max(0.0, ((mid - p0) * axis) / (axis * axis)))
        if result and result[-1][0] == edge:
            continue
        result.append((edge, t))
    if extend_ends and result:
        for end, first in ((samples[0], True), (samples[-1], False)):
            edge = _entry_edge(fn, poly, inv, local, end)
            if edge and all(edge[0] != e for e, _ in result):
                result.insert(0 if first else len(result), edge)
    count = len(result)
    for i, (edge, t) in enumerate(result):
        limit = snap
        if ends_snap is not None and i in (0, count - 1):
            limit = ends_snap[0] if i == 0 else ends_snap[1]
        if vertex:
            t = 0.0 if t < .5 else 1.0
        else:
            t = 0.0 if t < limit else 1.0 if t > 1 - limit else t
        result[i] = (edge, t)
    return result


def _entry_edge(fn, poly, inv, local, point):
    """(border edge, fraction) nearest an off-mesh stroke end, or None when the end is on the mesh."""
    from maya.api import OpenMaya as om
    hit, face = fn.getClosestPoint(point, om.MSpace.kWorld)
    if hit.distanceTo(point) < 1e-6:
        return None
    hit = om.MVector(hit * inv)
    poly.setIndex(face)
    best = None
    for edge in poly.getEdges():
        if len(_edge_face_count(fn, edge)) != 1:
            continue
        v0, v1 = fn.getEdgeVertices(edge)
        p0, p1 = om.MVector(local[v0]), om.MVector(local[v1])
        axis = p1 - p0
        t = min(1.0, max(0.0, ((hit - p0) * axis) / (axis * axis)))
        gap = (p0 + axis * t - hit).length() / max(axis.length(), 1e-9)
        if best is None or gap < best[0]:
            best = (gap, edge, t)
    if best is None or best[0] > 1e-3:
        return None
    return best[1], best[2]


def _edge_face_count(fn, edge):
    from maya.api import OpenMaya as om
    it = om.MItMeshEdge(fn.dagPath())
    it.setIndex(edge)
    return it.getConnectedFaces()


SNAP = {'near': (0.02, None, False), 'ends': (0.02, (0.15, 0.10), False), 'vertex': (0.02, None, True),
        'none': (0.0, None, False)}


def slit_edges(points='', gap=0.0, snap='near', mode='slit', extend_ends=True, remove_smaller=False,
               clean_ngons=False, nodes=None):
    """Split a mesh along a stroke of world points and optionally open it as a gap.

    points: 'x y z; x y z; ...' on or near the surface (at least two). gap > 0 splits the new
    edges (polySplitEdge) and moves each side half the gap away from the cut, as slitEdgeB does
    with soft-select moves; gap 0 only inserts the edges.
    snap: 'near' 2 % at every crossing; 'ends' the original default (first 15 %, last 10 %);
    'vertex' every crossing to the nearer vertex (Ctrl+Shift); 'none' no snap (Ctrl).
    mode 'loop' is the Shift variant: insert with edge flow, soft edges, no split (Split_by_CV
    mod 1, polySplit -ief 1 -sma 180). remove_smaller: when the split cuts the mesh in two, delete
    the part with fewer faces (slitEdgeB 577-590). clean_ngons: triangulate and re-quad faces with
    more than four sides along the cut (slitEdgeB 591-609).
    """
    from maya.api import OpenMaya as om
    cmds = commands()
    stroke = parse_points(points) if isinstance(points, str) else [tuple(p) for p in points]
    if len(stroke) < 2:
        raise ValueError('至少需要两个点。')
    if gap < 0:
        raise ValueError('缝隙宽度不能为负。')
    if snap not in SNAP or mode not in ('slit', 'loop'):
        raise ValueError('请选择吸附方式和切割方式。')
    items = transforms(nodes, 'mesh', '请选择要切缝的模型。')
    if len(items) != 1:
        raise ValueError('请只选择一个模型。')
    node = items[0]
    require_editable([node])
    near, ends, vertex = SNAP[snap]
    crossings = crossing_points(node, stroke, snap=near, ends_snap=ends, vertex=vertex, extend_ends=extend_ends)
    if len(crossings) < 2:
        raise ValueError('笔画在模型上没有跨过至少两条边。')
    result = ModelingResult()
    with atomic_undo_group('切缝'):
        before = cmds.polyEvaluate(node, vertex=True)
        snapped = [_edge_end(node, e, t) for e, t in crossings if t in (0.0, 1.0)]
        try:
            if mode == 'loop':
                cmds.polySplit(node, insertpoint=crossings, insertWithEdgeFlow=True, smoothingangle=180,
                               constructionHistory=False)
            else:
                cmds.polySplit(node, insertpoint=crossings, smoothingangle=0, constructionHistory=False)
        except RuntimeError as error:
            raise ValueError(f'无法沿笔画切割（路径需连续经过相邻面）：{error}')
        after = cmds.polyEvaluate(node, vertex=True)
        new_vertices = [f'{node}.vtx[{i}]' for i in range(before, after)]
        path_vertices = new_vertices + [f'{node}.vtx[{i}]' for i in snapped]
        if not path_vertices:
            raise ValueError('切割没有生成新边。')
        cut = cmds.ls(cmds.polyListComponentConversion(path_vertices, toEdge=True, internal=True), flatten=True)
        details = {'mesh': node, 'crossings': len(crossings), 'edges': len(cut)}
        path_points = [om.MVector(*cmds.xform(v, query=True, worldSpace=True, translation=True))
                       for v in path_vertices]
        if mode == 'slit' and (gap > 0 or remove_smaller) and cut:
            shells = cmds.polyEvaluate(node, shell=True)
            cmds.polySplitEdge(cut, operation=1, constructionHistory=False)
            if remove_smaller and cmds.polyEvaluate(node, shell=True) > shells:
                details['removed'] = _remove_smaller(node, path_points)
        if clean_ngons:
            details['cleaned'] = _clean_ngons(node, path_points)
        if mode == 'slit' and gap > 0 and cut and not details.get('removed'):
            details['opened'] = _open_gap(node, path_points, gap)
        result.changed.append(node)
        result.details.append(details)
    result.message = f'已沿笔画切出 {details["edges"]} 条边。'
    return result


def _edge_end(node, edge, t):
    from maya.api import OpenMaya as om
    v0, v1 = om.MFnMesh(mesh_path(node)).getEdgeVertices(edge)
    return v0 if t == 0.0 else v1


def _on_path(point, path_points):
    return any((point - q).length() < 1e-6 for q in path_points)


def _open_gap(node, path_points, gap):
    """Move border vertices on the cut half the gap toward the centre of their faces (slitEdgeB)."""
    from maya.api import OpenMaya as om
    cmds = commands()
    path = mesh_path(node)
    fn = om.MFnMesh(path)
    world = fn.getPoints(om.MSpace.kWorld)
    vit = om.MItMeshVertex(path)
    moves = {}
    for index in range(fn.numVertices):
        p = om.MVector(world[index])
        if not _on_path(p, path_points):
            continue
        vit.setIndex(index)
        if not vit.onBoundary():
            continue
        centre = om.MVector()
        faces = vit.getConnectedFaces()
        for face in faces:
            centre += _face_centre(fn, face)
        centre /= len(faces)
        direction = centre - p
        if direction.length() > 1e-9:
            moves[index] = p + direction.normal() * (gap * .5)
    for index, point in moves.items():
        cmds.xform(f'{node}.vtx[{index}]', worldSpace=True, translation=(point.x, point.y, point.z))
    return len(moves)


def _remove_smaller(node, path_points):
    """Delete the shell with fewer faces among those touching the cut."""
    from maya.api import OpenMaya as om
    cmds = commands()
    path = mesh_path(node)
    fn = om.MFnMesh(path)
    world = fn.getPoints(om.MSpace.kWorld)
    on_cut = {i for i in range(fn.numVertices) if _on_path(om.MVector(world[i]), path_points)}
    it = om.MItMeshPolygon(path)
    neighbours, seeds = {}, []
    while not it.isDone():
        neighbours[it.index()] = list(it.getConnectedFaces())
        if on_cut & set(it.getVertices()):
            seeds.append(it.index())
        it.next()
    shells, seen = [], set()
    for seed in seeds:
        if seed in seen:
            continue
        shell, frontier = {seed}, [seed]
        while frontier:
            frontier = [n for f in frontier for n in neighbours[f] if n not in shell]
            shell.update(frontier)
        seen |= shell
        shells.append(shell)
    if len(shells) < 2:
        return 0
    smaller = min(shells, key=len)
    cmds.delete([f'{node}.f[{f}]' for f in sorted(smaller)])
    return len(smaller)


def _clean_ngons(node, path_points):
    """Triangulate and re-quad faces with more than four vertices that touch the cut."""
    from maya.api import OpenMaya as om
    cmds = commands()
    path = mesh_path(node)
    fn = om.MFnMesh(path)
    world = fn.getPoints(om.MSpace.kWorld)
    on_cut = {i for i in range(fn.numVertices) if _on_path(om.MVector(world[i]), path_points)}
    count = fn.numPolygons
    ids = [f for f in range(count) if len(fn.getPolygonVertices(f)) > 4 and on_cut & set(fn.getPolygonVertices(f))]
    if ids:
        cmds.polyTriangulate([f'{node}.f[{f}]' for f in ids], constructionHistory=False)
        total = om.MFnMesh(mesh_path(node)).numPolygons
        tris = [f'{node}.f[{f}]' for f in ids + list(range(count, total))]
        cmds.polyQuad(tris, angle=30, keepHardEdges=True, constructionHistory=False)
    return len(ids)


def _face_centre(fn, face):
    from maya.api import OpenMaya as om
    ids = fn.getPolygonVertices(face)
    total = om.MVector()
    for i in ids:
        total += om.MVector(fn.getPoint(i, om.MSpace.kWorld))
    return total / len(ids)


def _surface_point(x, y):
    """(hit, ray): closest hit of the view ray with the target mesh (DSlE_C 84-107), or (None, ray)."""
    from maya.api import OpenMaya as om
    from maya.api import OpenMayaUI as omui
    origin, direction = om.MPoint(), om.MVector()
    omui.M3dView.active3dView().viewToWorld(int(x), int(y), origin, direction)
    fn = om.MFnMesh(mesh_path(_STATE['node']))
    hit = fn.closestIntersection(om.MFloatPoint(origin), om.MFloatVector(direction), om.MSpace.kWorld, 1e7, False)
    if hit is None or hit[2] < 0:
        return None, (origin, direction)
    return (hit[0].x, hit[0].y, hit[0].z), (origin, direction)


def _ray_point_near(ray, point):
    """Point of the ray closest to a world point: an off-mesh stroke end at the depth of the mesh."""
    from maya.api import OpenMaya as om
    origin, direction = ray
    direction = direction.normal()
    t = (om.MVector(*point) - om.MVector(origin)) * direction
    p = om.MVector(origin) + direction * t
    return (p.x, p.y, p.z)


def _on_drag(flag):
    cmds = commands()
    x, y, _ = cmds.draggerContext(CONTEXT, query=True, **{flag: True})
    point, ray = _surface_point(x, y)
    if point:
        _STATE['points'].append(point)
        _STATE['trail'] = None
    elif _STATE['points']:
        _STATE['trail'] = ray
    elif _STATE.get('lead') is None:
        _STATE['lead'] = ray


def _on_press():
    _STATE.update(points=[], lead=None, trail=None)
    _on_drag('anchorPoint')


def _on_release():
    """Modifiers as in DSlE_C (150-154): Ctrl+Shift snaps to vertices, Ctrl does not snap,
    Shift inserts an edge loop path without opening it."""
    cmds = commands()
    points = _STATE.get('points', [])
    lead, trail = _STATE.get('lead'), _STATE.get('trail')
    _STATE.update(points=[], lead=None, trail=None)
    if not points:
        return
    if lead:
        points.insert(0, _ray_point_near(lead, points[0]))
    if trail:
        points.append(_ray_point_near(trail, points[-1]))
    if len(points) < 2:
        return
    modifiers = cmds.getModifiers()
    options = dict(gap=_STATE['gap'], snap=_STATE['snap'], mode='slit', remove_smaller=_STATE['remove_smaller'],
                   clean_ngons=_STATE['clean_ngons'])
    if modifiers & 4 and modifiers & 1:
        options['snap'] = 'vertex'
    elif modifiers & 4:
        options['snap'] = 'none'
    elif modifiers & 1:
        options['mode'] = 'loop'
    # One chunk for the cut and the reselection, so one Ctrl+Z removes the whole stroke.
    cmds.undoInfo(openChunk=True, chunkName='切缝')
    try:
        slit_edges(points=points, nodes=[_STATE['node']], **options)
        cmds.select(_STATE['node'])
    except ValueError as error:
        cmds.warning(str(error))
    finally:
        cmds.undoInfo(closeChunk=True)


def slit_draw_tool(gap=0.0, snap='near', remove_smaller=False, clean_ngons=False, nodes=None):
    """Viewport tool: drag a stroke across the selected mesh to cut a slit (DrawSlitEdgeCtx 15-19).

    Each stroke is one undo step (slit_edges). Strokes that start or end off the mesh reach the
    border. Hold Ctrl+Shift on release to snap to vertices, Ctrl for no snap, Shift to insert an
    edge path with edge flow instead of a slit (helpString of DrawSlitEdgeCtx).
    """
    cmds = commands()
    if gap < 0:
        raise ValueError('缝隙宽度不能为负。')
    if snap not in SNAP:
        raise ValueError('请选择吸附方式。')
    items = transforms(nodes, 'mesh', '请选择要切缝的模型。')
    if len(items) != 1:
        raise ValueError('请只选择一个模型。')
    require_editable(items)
    if cmds.about(batch=True):
        raise RuntimeError('切缝绘制工具需要 Maya 图形界面。')
    _STATE.update(node=items[0], gap=gap, snap=snap, remove_smaller=remove_smaller, clean_ngons=clean_ngons,
                  points=[], lead=None, trail=None)
    if cmds.draggerContext(CONTEXT, exists=True):
        cmds.deleteUI(CONTEXT)
    cmds.draggerContext(CONTEXT, pressCommand=_on_press, dragCommand=lambda: _on_drag('dragPoint'),
                        releaseCommand=_on_release, cursor='crossHair', space='screen', name=CONTEXT)
    cmds.setToolTo(CONTEXT)
    return ModelingResult(details=[CONTEXT], message='切缝工具已启用：在模型上拖动画线切缝，按 Q 退出。'
                                                     'Ctrl+Shift 吸附顶点，Ctrl 不吸附，Shift 只插入边。')
