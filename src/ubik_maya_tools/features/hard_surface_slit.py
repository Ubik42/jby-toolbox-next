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


def crossing_points(node, points, snap=0.02):
    """Edge crossings [(edge id, fraction)] of a surface stroke, in stroke order.

    The stroke is sampled densely; whenever the closest face changes the shared edge of the two
    faces is crossed (Split_by_CV 250-309). Fractions within `snap` of an end snap to 0 or 1.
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
        t = 0.0 if t < snap else 1.0 if t > 1 - snap else t
        if result and result[-1][0] == edge:
            continue
        result.append((edge, t))
    return result


def slit_edges(points='', gap=0.0, nodes=None):
    """Split a mesh along a stroke of world points and optionally open it as a gap.

    points: 'x y z; x y z; ...' on or near the surface (at least two). gap > 0 splits the new
    edges (polySplitEdge) and moves each side half the gap away from the cut, as slitEdgeB does
    with soft-select moves; gap 0 only inserts the edges.
    """
    from maya.api import OpenMaya as om
    cmds = commands()
    stroke = parse_points(points) if isinstance(points, str) else [tuple(p) for p in points]
    if len(stroke) < 2:
        raise ValueError('至少需要两个点。')
    if gap < 0:
        raise ValueError('缝隙宽度不能为负。')
    items = transforms(nodes, 'mesh', '请选择要切缝的模型。')
    if len(items) != 1:
        raise ValueError('请只选择一个模型。')
    node = items[0]
    require_editable([node])
    crossings = crossing_points(node, stroke)
    if len(crossings) < 2:
        raise ValueError('笔画在模型上没有跨过至少两条边。')
    result = ModelingResult()
    with atomic_undo_group('切缝'):
        before = cmds.polyEvaluate(node, vertex=True)
        try:
            cmds.polySplit(node, insertpoint=crossings, smoothingangle=0, constructionHistory=False)
        except RuntimeError as error:
            raise ValueError(f'无法沿笔画切割（路径需连续经过相邻面）：{error}')
        after = cmds.polyEvaluate(node, vertex=True)
        new_vertices = [f'{node}.vtx[{i}]' for i in range(before, after)]
        if not new_vertices:
            raise ValueError('切割没有生成新边。')
        cut = cmds.ls(cmds.polyListComponentConversion(new_vertices, toEdge=True, internal=True), flatten=True)
        details = {'mesh': node, 'crossings': len(crossings), 'edges': len(cut)}
        if gap > 0 and cut:
            path_points = [om.MVector(*cmds.xform(v, query=True, worldSpace=True, translation=True))
                           for v in new_vertices]
            cmds.polySplitEdge(cut, operation=1, constructionHistory=False)
            path = mesh_path(node)
            fn = om.MFnMesh(path)
            world = fn.getPoints(om.MSpace.kWorld)
            vit = om.MItMeshVertex(path)
            moves = {}
            for index in range(fn.numVertices):
                p = om.MVector(world[index])
                if not any((p - q).length() < 1e-6 for q in path_points):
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
            details['opened'] = len(moves)
        result.changed.append(node)
        result.details.append(details)
    result.message = f'已沿笔画切出 {details["edges"]} 条边。'
    return result


def _face_centre(fn, face):
    from maya.api import OpenMaya as om
    ids = fn.getPolygonVertices(face)
    total = om.MVector()
    for i in ids:
        total += om.MVector(fn.getPoint(i, om.MSpace.kWorld))
    return total / len(ids)


def _surface_point(x, y):
    """Closest hit of the view ray with the target mesh (DSlE_C 84-107 projects from the camera)."""
    from maya.api import OpenMaya as om
    from maya.api import OpenMayaUI as omui
    origin, direction = om.MPoint(), om.MVector()
    omui.M3dView.active3dView().viewToWorld(int(x), int(y), origin, direction)
    fn = om.MFnMesh(mesh_path(_STATE['node']))
    hit = fn.closestIntersection(om.MFloatPoint(origin), om.MFloatVector(direction), om.MSpace.kWorld, 1e7, False)
    if hit is None or hit[2] < 0:
        return None
    return (hit[0].x, hit[0].y, hit[0].z)


def _on_drag(flag):
    cmds = commands()
    x, y, _ = cmds.draggerContext(CONTEXT, query=True, **{flag: True})
    point = _surface_point(x, y)
    if point:
        _STATE['points'].append(point)


def _on_press():
    _STATE['points'] = []
    _on_drag('anchorPoint')


def _on_release():
    cmds = commands()
    points = _STATE.get('points', [])
    _STATE['points'] = []
    if len(points) < 2:
        return
    try:
        slit_edges(points=points, gap=_STATE['gap'], nodes=[_STATE['node']])
    except ValueError as error:
        cmds.warning(str(error))
    cmds.select(_STATE['node'])


def slit_draw_tool(gap=0.0, nodes=None):
    """Viewport tool: drag a stroke across the selected mesh to cut a slit (DrawSlitEdgeCtx 15-19).

    Each stroke is one undo step (slit_edges). The Ctrl/Shift/Alt snapping variants of the
    original are not kept; ends snap to vertices within 2 % of an edge.
    """
    cmds = commands()
    if gap < 0:
        raise ValueError('缝隙宽度不能为负。')
    items = transforms(nodes, 'mesh', '请选择要切缝的模型。')
    if len(items) != 1:
        raise ValueError('请只选择一个模型。')
    require_editable(items)
    if cmds.about(batch=True):
        raise RuntimeError('切缝绘制工具需要 Maya 图形界面。')
    _STATE.update(node=items[0], gap=gap, points=[])
    if cmds.draggerContext(CONTEXT, exists=True):
        cmds.deleteUI(CONTEXT)
    cmds.draggerContext(CONTEXT, pressCommand=_on_press, dragCommand=lambda: _on_drag('dragPoint'),
                        releaseCommand=_on_release, cursor='crossHair', space='screen', name=CONTEXT)
    cmds.setToolTo(CONTEXT)
    return ModelingResult(details=[CONTEXT], message='切缝工具已启用：在模型上拖动画线切缝，按 Q 退出。')
