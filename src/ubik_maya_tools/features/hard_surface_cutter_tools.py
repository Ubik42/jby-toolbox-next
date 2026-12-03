"""Cutter drawing, alignment, panel gap, scrape, combine, retarget and bevel bake (batch 036).

Source (read only, independently reimplemented; no license in the file):
speedCut 1.62, Joe Wu / im3djoe.com (MSTools/建模/speedCut-1.62.py, 5054 lines) and the earlier
speedCut+ 1.0.2 CN (3013 lines). The stack itself lives in hard_surface_cutters (batch 032).

- goPressCutter / onPressCutter / onDragCutter (4392-4788) place an N-sided cylinder cutter on
  the surface hit under the mouse, +Y along the face normal (getFaceAngle 4790-4804); Shift-drag
  rotates, Ctrl-drag scales, Alt snaps to the face centre (getPolyFaceCenter 4870-4891).
- goPressDraw / onPressDrawGrid / snapGridCamera / makeDrawBlock (3260-3661) put a live grid
  plane on the surface (or on the bounding-box side that faces the camera), the user draws a CV
  curve with grid snap, and the closed curve is lofted into a block cutter.
  draw_cutter() is the pure part: world points -> plane frame -> grid snap -> prism cutter.
  cutter_draw_tool() only turns viewport drags into points and calls it on release.
- evenObjLineUp, alignSelCutter, alignLastCutter, alignCutterToBase (2577-2826) -> align_cutters.
- makeGap / removeGap (3678-3715) -> cutter_gap; scrapeCutter (4313-4369) -> scrape_cutter;
  combineSelCutters (2827-2876) -> combine_cutters; reTarget (4806-4868) -> retarget_stack.
- Bevel manager (jwSpeedCutBevelMangerSetup 1644, preCheckBevelByVolumn 1133, cutUpdate 1264,
  bevelPreviewLockFace 1322, addPreBevelEdge 1468, boolPreNonBevel 1504, publishFinal 1109)
  -> bevel_bake: one call instead of the list UI.
"""
import math

from ..host.scene import atomic_undo_group, commands
from .hard_surface_cutters import (OPERATIONS, OP_ATTR, _connect, _cutter_look, _disconnect, _link, _rewire, _set_link,
                                   _shape, _short, stack_base, stack_cutters)
from .modeling_common import ModelingResult, by_uuid, mesh_fn, require_editable, transforms, uuid_of, world_bbox

AXES = {'x': (1, 0, 0), 'y': (0, 1, 0), 'z': (0, 0, 1)}
CONTEXT = 'ubikCutterDrawCtx'
_STATE = {}


# ---------------------------------------------------------------- shared helpers

def _stack_of(items):
    bases = list(dict.fromkeys(b for b in (stack_base(n) for n in items) if b))
    if len(bases) != 1:
        raise ValueError('请选择一个切割栈的基础模型、结果或切割模型（可用“建立切割栈”创建）。')
    return bases[0]


def _base_length(node):
    """Mean bounding-box side (makeDrawBlock / meshBBox: sqrt((dx²+dy²+dz²)/3))."""
    box = world_bbox(node)
    return math.sqrt(sum((box[i + 3] - box[i]) ** 2 for i in range(3)) / 3.0) or 1.0


def _cutter_op(base, cutter):
    return next((op for c, op, _, _ in stack_cutters(base) if c == cutter), None)


def _attach(base, cutter, operation):
    """Parent a new cutter into the stack group, connect it and colour it (cutterType 1888-1920)."""
    cmds = commands()
    cutter_id = uuid_of(cutter)
    group = _link(base, 'hsStackCutters')
    if group and (cmds.listRelatives(cutter, parent=True, fullPath=True) or [None])[0] != group:
        cmds.parent(cutter, group)
    cutter = by_uuid(cutter_id)
    _connect(base, cutter, operation)
    _cutter_look(cutter, operation)
    _rewire(base)
    return by_uuid(cutter_id)


def frame_from_normal(normal):
    """(u, v, n): +Y rotated onto the normal (getFaceAngle 4790-4804 uses MQuaternion(Y, n))."""
    from maya.api import OpenMaya as om
    n = om.MVector(normal).normal()
    rotation = om.MQuaternion(om.MVector(0, 1, 0), n)
    return om.MVector(1, 0, 0).rotateBy(rotation), om.MVector(0, 0, 1).rotateBy(rotation), n


def snap_value(value, spacing):
    return round(value / spacing) * spacing if spacing > 0 else value


def plane_coords(points, origin, frame, spacing=0.0):
    """Project world points onto the plane (origin, u, v) as grid-snapped (a, b) pairs."""
    from maya.api import OpenMaya as om
    u, v, _ = frame
    result = []
    for point in points:
        d = om.MVector(*point) - om.MVector(*origin)
        result.append((snap_value(d * u, spacing), snap_value(d * v, spacing)))
    return result


def profile(shape, coords, sides=6, rotation=0.0, spacing=0.0):
    """2D outline of the cutter on the plane: rectangle from two corners, polygon, or N-gon prism."""
    if shape == 'rectangle':
        (a1, b1), (a2, b2) = coords[0], coords[-1]
        if abs(a2 - a1) < 1e-6 or abs(b2 - b1) < 1e-6:
            raise ValueError('矩形的两个角点在网格吸附后重合或共线。')
        return [(a1, b1), (a2, b1), (a2, b2), (a1, b2)]
    if shape == 'prism':
        (a1, b1), (a2, b2) = coords[0], coords[-1]
        radius = snap_value(math.hypot(a2 - a1, b2 - b1), spacing)
        if radius < 1e-6:
            raise ValueError('棱柱半径为 0（第二个点应离开中心）。')
        start = math.radians(rotation) + math.pi / sides
        return [(a1 + radius * math.cos(start + 2 * math.pi * i / sides),
                 b1 + radius * math.sin(start + 2 * math.pi * i / sides)) for i in range(sides)]
    unique = [c for i, c in enumerate(coords) if i == 0 or c != coords[i - 1]]
    if len(unique) > 1 and unique[0] == unique[-1]:
        unique.pop()
    if len(unique) < 3:
        raise ValueError('多边形至少需要三个不同的点（网格吸附后）。')
    return unique


def _prism(outline, origin, frame, depth, name='hsCutter1'):
    """Closed polygon prism from a plane outline, centred on the plane (makeDrawBlock 3260-3343)."""
    from maya.api import OpenMaya as om
    from .mesh_modeling import _signed_volume
    cmds = commands()
    u, v, n = frame
    o = om.MVector(*origin) - n * (depth * .5)
    ring = [tuple(o + u * a + v * b) for a, b in outline]
    face = cmds.polyCreateFacet(point=ring, constructionHistory=False, name=name)[0]
    shift = n * depth
    cmds.polyExtrudeFacet(face + '.f[0]', translate=(shift.x, shift.y, shift.z), constructionHistory=False)
    if _signed_volume(face) < 0:
        cmds.polyNormal(face, normalMode=0, userNormalMode=0, constructionHistory=False)
    cmds.polySoftEdge(face, angle=30, constructionHistory=False)
    cmds.delete(face, constructionHistory=True)
    cmds.xform(face, centerPivots=True)
    return cmds.ls(face, long=True)[0]


def _surface_normal(node, point):
    from maya.api import OpenMaya as om
    hit, normal = mesh_fn(node).getClosestPointAndNormal(om.MPoint(*point), om.MSpace.kWorld)[:2]
    return (hit.x, hit.y, hit.z), (normal.x, normal.y, normal.z)


# ---------------------------------------------------------------- draw (pure)

def draw_cutter(points='', shape='rectangle', sides=6, rotation=0.0, depth=0.3, grid_divisions=20, normal='surface',
                operation='subtract', nodes=None):
    """Make a prism cutter from points on a grid plane and connect it to the stack.

    points: 'x y z; x y z; ...' world points. rectangle: two corners; prism: centre and a rim
    point (sides, rotation as goPressCutter's 3-6 sided cylinder); polygon: three or more points
    (the CV curve of makeDrawBlock). normal 'surface' takes the plane from the stack result at the
    first point (onPressDrawGrid 3445-3539); 'x'/'y'/'z' use a world axis and centre the grid on
    the bounding box (snapGridCamera 3559-3661). grid_divisions: grid spacing = mean bounding-box
    side / divisions, 0 = no snap. depth (ratio of that side) spans both sides of the plane.
    """
    from .hard_surface_slit import parse_points
    cmds = commands()
    if shape not in ('rectangle', 'prism', 'polygon') or normal not in ('surface', 'x', 'y', 'z'):
        raise ValueError('请选择形状和平面方向。')
    if operation not in dict(OPERATIONS):
        raise ValueError('请选择切割方式。')
    if not 3 <= sides <= 64 or depth <= 0 or grid_divisions < 0:
        raise ValueError('边数应在 3 到 64 之间，深度应大于 0，网格分段不能为负。')
    stroke = parse_points(points) if isinstance(points, str) else [tuple(p) for p in points]
    if len(stroke) < (3 if shape == 'polygon' else 2):
        raise ValueError('矩形和棱柱需要两个点，多边形至少需要三个点。')
    base = _stack_of(transforms(nodes, 'mesh', '请选择切割栈的基础模型、结果或切割模型。'))
    result_node = _link(base, 'hsStackResult')
    length = _base_length(result_node)
    spacing = length / grid_divisions if grid_divisions else 0.0
    if normal == 'surface':
        origin, direction = _surface_normal(result_node, stroke[0])
    else:
        direction = AXES[normal]
        box = world_bbox(result_node)
        centre = [(box[i] + box[i + 3]) * .5 for i in range(3)]
        index = 'xyz'.index(normal)
        origin = list(centre)
        origin[index] = stroke[0][index]
    frame = frame_from_normal(direction)
    outline = profile(shape, plane_coords(stroke, origin, frame, spacing), sides, rotation, spacing)
    result = ModelingResult()
    with atomic_undo_group('绘制切割模型', restore_selection=False):
        cutter = _prism(outline, origin, frame, depth * length)
        cmds.addAttr(cutter, longName='hsCutterAxis', attributeType='double3')
        for axis in 'XYZ':
            cmds.addAttr(cutter, longName='hsCutterAxis' + axis, attributeType='double', parent='hsCutterAxis')
        cmds.setAttr(cutter + '.hsCutterAxis', *frame[2])
        cutter = _attach(base, cutter, operation)
        cmds.select(cutter)
        result.changed.append(cutter)
        result.details.append({'base': base, 'cutter': cutter, 'points': len(outline), 'grid': spacing})
    result.message = f'已绘制切割模型 {_short(cutter)}（{operation}）。'
    return result


# ---------------------------------------------------------------- draw (viewport tool)

def _view_ray(x, y):
    from maya.api import OpenMaya as om
    from maya.api import OpenMayaUI as omui
    origin, direction = om.MPoint(), om.MVector()
    omui.M3dView.active3dView().viewToWorld(int(x), int(y), origin, direction)
    return origin, direction


def _camera_axis():
    """Dominant world axis of the view direction (snapGridCamera chooses front/top/side)."""
    from maya.api import OpenMaya as om
    from maya.api import OpenMayaUI as omui
    path = omui.M3dView.active3dView().getCamera()
    view = om.MFnCamera(path).viewDirection(om.MSpace.kWorld)
    index = max(range(3), key=lambda i: abs(view[i]))
    return 'xyz'[index], view


def _plane_hit(origin, direction, point, normal):
    from maya.api import OpenMaya as om
    n = om.MVector(*normal)
    denominator = direction * n
    if abs(denominator) < 1e-9:
        return None
    t = ((om.MVector(*point) - om.MVector(origin)) * n) / denominator
    hit = om.MVector(origin) + direction * t
    return (hit.x, hit.y, hit.z)


def _tool_press():
    from maya.api import OpenMaya as om
    from .modeling_common import raycast
    cmds = commands()
    x, y, _ = cmds.draggerContext(CONTEXT, query=True, anchorPoint=True)
    origin, direction = _view_ray(x, y)
    result_node = _link(_STATE['base'], 'hsStackResult')
    _STATE['points'] = []
    if _STATE['plane'] == 'camera':
        axis, view = _camera_axis()
        box = world_bbox(result_node)
        index = 'xyz'.index(axis)
        side = box[index] if view[index] > 0 else box[index + 3]
        anchor = [0.0, 0.0, 0.0]
        anchor[index] = side
        normal = AXES[axis]
        hit = _plane_hit(origin, direction, anchor, normal)
        _STATE['normal'] = axis
    else:
        found = raycast(mesh_fn(result_node), (origin.x, origin.y, origin.z), (direction.x, direction.y, direction.z))
        hit = found[0] if found else None
        normal = _surface_normal(result_node, hit)[1] if hit else None
        _STATE['normal'] = 'surface'
    if hit is None:
        _STATE['plane_point'] = None
        return
    _STATE.update(plane_point=hit, plane_normal=normal, points=[hit], press=(x, y))


def _tool_drag():
    cmds = commands()
    if not _STATE.get('plane_point'):
        return
    x, y, _ = cmds.draggerContext(CONTEXT, query=True, dragPoint=True)
    origin, direction = _view_ray(x, y)
    hit = _plane_hit(origin, direction, _STATE['plane_point'], _STATE['plane_normal'])
    if hit:
        _STATE['points'][1:] = [hit]
        modifiers = cmds.getModifiers()
        if modifiers & 1 and _STATE['shape'] == 'prism':
            _STATE['rotation'] = (x - _STATE['press'][0]) / 4.0  # onDragCutter: Shift rotates
        if _STATE['shape'] == 'polygon':
            _STATE.setdefault('trail', []).append(hit)


def _tool_release():
    cmds = commands()
    points = _STATE.get('points') or []
    if _STATE['shape'] == 'polygon':
        points = [points[0]] + _STATE.pop('trail', [])[::4]
    if len(points) < 2:
        return
    try:
        draw_cutter(points=points, shape=_STATE['shape'], sides=_STATE['sides'], rotation=_STATE.get('rotation', 0.0),
                    depth=_STATE['depth'], grid_divisions=_STATE['grid_divisions'], normal=_STATE['normal'],
                    operation=_STATE['operation'], nodes=[_STATE['base']])
    except ValueError as error:
        cmds.warning(str(error))
    _STATE['rotation'] = 0.0


def cutter_draw_tool(shape='rectangle', sides=6, depth=0.3, grid_divisions=20, plane='surface', operation='subtract',
                     nodes=None):
    """Viewport tool: drag on the stack result to draw a grid-snapped cutter (speedCut draw modes).

    Press sets the plane: on the surface under the mouse ('surface', onPressDrawGrid) or on the
    bounding-box side that faces the camera ('camera', snapGridCamera). The drag end is the second
    corner (rectangle) or the rim (prism; Shift-drag rotates as in onDragCutter); polygon uses the
    dragged path. Release calls draw_cutter, one undo step per cutter.
    """
    cmds = commands()
    if shape not in ('rectangle', 'prism', 'polygon') or plane not in ('surface', 'camera'):
        raise ValueError('请选择形状和平面方式。')
    if operation not in dict(OPERATIONS):
        raise ValueError('请选择切割方式。')
    base = _stack_of(transforms(nodes, 'mesh', '请选择切割栈的基础模型、结果或切割模型。'))
    if cmds.about(batch=True):
        raise RuntimeError('切割模型绘制工具需要 Maya 图形界面。')
    _STATE.clear()
    _STATE.update(base=base, shape=shape, sides=sides, depth=depth, grid_divisions=grid_divisions, plane=plane,
                  operation=operation, rotation=0.0)
    if cmds.draggerContext(CONTEXT, exists=True):
        cmds.deleteUI(CONTEXT)
    cmds.draggerContext(CONTEXT, pressCommand=_tool_press, dragCommand=_tool_drag, releaseCommand=_tool_release,
                        cursor='crossHair', space='screen', name=CONTEXT)
    cmds.setToolTo(CONTEXT)
    return ModelingResult(details=[CONTEXT], message='切割模型绘制工具已启用：在结果模型上拖动绘制，按 Q 退出。')


# ---------------------------------------------------------------- align

def _pivot(node):
    return commands().xform(node, query=True, worldSpace=True, rotatePivot=True)


def _move_to(node, target, axes):
    cmds = commands()
    current = _pivot(node)
    delta = [(target[i] - current[i]) if 'xyz'[i] in axes else 0.0 for i in range(3)]
    cmds.move(delta[0], delta[1], delta[2], node, relative=True, worldSpace=True)


def _base_grid(base, divisions):
    """Points on the surface of the base's local bounding box split into divisions (borderAlginBBox 2630-2664)."""
    from maya.api import OpenMaya as om
    cmds = commands()
    shape = _shape(base)
    box = cmds.getAttr(shape + '.boundingBoxMin')[0] + cmds.getAttr(shape + '.boundingBoxMax')[0]
    matrix = om.MMatrix(cmds.getAttr(base + '.worldMatrix[0]'))
    steps = [[box[i] + (box[i + 3] - box[i]) * k / divisions for k in range(divisions + 1)] for i in range(3)]
    points = []
    for i, x in enumerate(steps[0]):
        for j, y in enumerate(steps[1]):
            for k, z in enumerate(steps[2]):
                if i in (0, divisions) or j in (0, divisions) or k in (0, divisions):
                    points.append(om.MPoint(x, y, z) * matrix)
    return points


def align_cutters(mode='to_last_selected', axes='xyz', divisions=2, nodes=None):
    """Align or distribute cutters.

    to_last_selected: alignSelCutter (2728-2749), move the others to the last selected pivot.
    to_newest: alignLastCutter (2751-2779), move to the newest cutter of the stack that is not
    selected. to_base_grid: alignCutterToBase (2781-2825), snap the pivot to the nearest point of
    the base bounding box split into `divisions`. distribute: evenObjLineUp (2577-2628), even
    pivots and interpolated rotations between the two extreme objects along the axis of largest
    spread (the original sorts by screen x or y). axes masks the moved world axes.
    """
    cmds = commands()
    if mode not in ('to_last_selected', 'to_newest', 'to_base_grid', 'distribute'):
        raise ValueError('请选择对齐方式。')
    axes = ''.join(a for a in (axes or '').lower() if a in 'xyz')
    if not axes or divisions < 1:
        raise ValueError('请至少保留一个轴向，分段至少为 1。')
    items = transforms(nodes, None, '请选择切割模型。')
    require_editable(items)
    result = ModelingResult()
    if mode == 'to_last_selected' and len(items) < 2:
        raise ValueError('请至少选择两个物体，最后一个为目标。')
    if mode == 'distribute' and len(items) < 3:
        raise ValueError('均匀分布至少需要三个物体。')
    with atomic_undo_group('对齐切割模型'):
        if mode == 'to_last_selected':
            target = _pivot(items[-1])
            for node in items[:-1]:
                _move_to(node, target, axes)
                result.changed.append(node)
        elif mode == 'to_newest':
            base = _stack_of(items)
            others = [c for c, _, _, _ in stack_cutters(base) if c not in items]
            group = _link(base, 'hsStackCutters')
            order = cmds.listRelatives(group, children=True, fullPath=True) or []
            others.sort(key=lambda c: order.index(c) if c in order else -1)
            if not others:
                raise ValueError('切割栈中没有其他切割模型可作为目标。')
            target = _pivot(others[-1])
            for node in items:
                if stack_base(node) and node != base and node != _link(base, 'hsStackResult'):
                    _move_to(node, target, axes)
                    result.changed.append(node)
        elif mode == 'to_base_grid':
            from maya.api import OpenMaya as om
            base = _stack_of(items)
            grid = _base_grid(base, divisions)
            for node in items:
                if node in (base, _link(base, 'hsStackResult')):
                    continue
                here = om.MPoint(*_pivot(node))
                nearest = min(grid, key=lambda p: p.distanceTo(here))
                _move_to(node, (nearest.x, nearest.y, nearest.z), axes)
                result.changed.append(node)
        else:
            pivots = {n: _pivot(n) for n in items}
            spread = [max(p[i] for p in pivots.values()) - min(p[i] for p in pivots.values()) for i in range(3)]
            index = spread.index(max(spread))
            order = sorted(items, key=lambda n: pivots[n][index])
            first, last = pivots[order[0]], pivots[order[-1]]
            start = cmds.getAttr(order[0] + '.rotate')[0]
            end = cmds.getAttr(order[-1] + '.rotate')[0]
            count = len(order) - 1
            for step, node in enumerate(order[1:-1], 1):
                _move_to(node, [first[i] + (last[i] - first[i]) * step / count for i in range(3)], axes)
                cmds.setAttr(node + '.rotate', *[start[i] + (end[i] - start[i]) * step / count for i in range(3)])
                result.changed.append(node)
    if not result.changed:
        raise ValueError('没有可对齐的切割模型。')
    result.message = f'已对齐 {len(result.changed)} 个物体。'
    return result


# ---------------------------------------------------------------- panel gap, scrape, combine

def _cap_faces(node):
    """Cap faces of a cutter: n-gons, else faces along hsCutterAxis (draw_cutter), else local Y."""
    from maya.api import OpenMaya as om
    cmds = commands()
    fn = mesh_fn(node)
    ngons = [f for f in range(fn.numPolygons) if len(fn.getPolygonVertices(f)) > 4]
    if ngons:
        return ngons
    if cmds.attributeQuery('hsCutterAxis', node=node, exists=True):
        axis = om.MVector(*cmds.getAttr(node + '.hsCutterAxis')[0])
    else:
        axis = om.MVector(0, 1, 0) * om.MMatrix(cmds.getAttr(node + '.worldMatrix[0]'))
    axis.normalize()
    return [f for f in range(fn.numPolygons) if abs(fn.getPolygonNormal(f, om.MSpace.kWorld) * axis) > 0.99]


def cutter_gap(action='add', gap=0.05, cap=True, nodes=None):
    """Turn cutters into thin shells so subtracting them cuts a panel line (makeGap 3691-3715).

    polyExtrudeFacet on all faces (keepFacesTogether) with thickness = gap gives a closed shell
    around the cutter surface. The original drives thickness with an expression that divides by
    scaleX; here hsPanelGap / scaleX goes through a multiplyDivide node. remove = removeGap.
    cap=False is speedCut+ makeSelPanelNoCap (speedCut+1.0.2-CN.py 1952-1993): the cap faces
    (n-gons, or the two faces along the cutter axis) are deleted first, so only the side walls
    cut; remove closes the holes again (removePanel 1995-2017).
    """
    cmds = commands()
    if action not in ('add', 'remove'):
        raise ValueError('请选择添加或移除缝隙。')
    if gap <= 0:
        raise ValueError('缝隙宽度应大于 0。')
    items = transforms(nodes, 'mesh', '请选择切割模型。')
    require_editable(items)
    result = ModelingResult()
    with atomic_undo_group('切割模型面板缝'):
        for node in items:
            old = [n for n in cmds.ls(cmds.listHistory(node) or [], type='polyExtrudeFace') if
                   _short(n).startswith('hsPanelGap')]
            if old:
                cmds.delete(old + cmds.ls(cmds.listConnections(old, source=True, destination=False) or [],
                                          type='multiplyDivide'))
            if action == 'remove':
                if not old:
                    result.skipped[node] = '没有面板缝。'
                    continue
                if cmds.attributeQuery('hsPanelGap', node=node, exists=True):
                    cmds.deleteAttr(node, attribute='hsPanelGap')
                if cmds.polyEvaluate(node, edge=True) and _has_border(node):
                    cmds.polyCloseBorder(node, constructionHistory=False)
                result.changed.append(node)
                continue
            if not cap:
                faces = _cap_faces(node)
                if not faces or len(faces) >= cmds.polyEvaluate(node, face=True):
                    result.skipped[node] = '找不到可去掉的端面。'
                    continue
                cmds.delete([f'{node}.f[{f}]' for f in faces])
            if not cmds.attributeQuery('hsPanelGap', node=node, exists=True):
                cmds.addAttr(node, longName='hsPanelGap', attributeType='double', minValue=0.0001, keyable=True)
            cmds.setAttr(node + '.hsPanelGap', gap)
            extrude = cmds.polyExtrudeFacet(node + '.f[*]', keepFacesTogether=True, smoothingAngle=30,
                                            thickness=gap, constructionHistory=True)[0]
            extrude = cmds.rename(extrude, 'hsPanelGap#')
            divide = cmds.createNode('multiplyDivide', name='hsPanelGapScale#')
            cmds.setAttr(divide + '.operation', 2)
            cmds.connectAttr(node + '.hsPanelGap', divide + '.input1X')
            cmds.connectAttr(node + '.scaleX', divide + '.input2X')
            cmds.connectAttr(divide + '.outputX', extrude + '.thickness', force=True)
            result.changed.append(node)
            result.details.append({'cutter': node, 'extrude': extrude, 'capped': cap})
    if not result.changed:
        raise ValueError('没有可处理的切割模型：' + '；'.join(result.skipped.values()))
    result.message = f'已处理 {len(result.changed)} 个切割模型的面板缝（{action}）。'
    return result


def _has_border(node):
    from maya.api import OpenMaya as om
    it = om.MItMeshEdge(_dag(node))
    while not it.isDone():
        if it.onBoundary():
            return True
        it.next()
    return False


def _offset_shell(node, depth):
    """Static copy of node offset inward by depth: extrude all faces, keep the smaller shell."""
    from .mesh_modeling import _signed_volume
    cmds = commands()
    copy = cmds.duplicate(node, returnRootsOnly=True)[0]
    copy = cmds.parent(copy, world=True)[0] if cmds.listRelatives(copy, parent=True) else copy
    cmds.delete(copy, constructionHistory=True)
    cmds.polyExtrudeFacet(copy + '.f[*]', keepFacesTogether=True, thickness=-depth, constructionHistory=False)
    pieces = cmds.polySeparate(copy, constructionHistory=False) or []
    pieces = [p for p in pieces if cmds.objExists(p) and cmds.listRelatives(p, shapes=True, type='mesh')]
    if len(pieces) != 2:
        cmds.delete(copy)
        raise ValueError('无法从结果模型生成内缩壳（模型可能不是封闭实体）。')
    areas = [cmds.polyEvaluate(p, worldArea=True) for p in pieces]
    inner = pieces[areas.index(min(areas))]
    inner = cmds.parent(inner, world=True)[0]
    cmds.delete(copy)
    if _signed_volume(inner) < 0:
        cmds.polyNormal(inner, normalMode=0, userNormalMode=0, constructionHistory=False)
    return cmds.ls(inner, long=True)[0]


def scrape_cutter(depth=0.05, nodes=None):
    """Replace a cutter with the part of it that lies within `depth` of the result surface.

    scrapeCutter (4313-4369) offsets the boolean result as a skin (extrude all faces, separate,
    keep one shell), intersects the cutter with it and extrudes the piece by skinOffset. Here the
    new subtract cutter is cutter minus the result shrunk by depth, so subtracting it lowers the
    surface under the cutter footprint by depth. The result is static; undo and run again to change it.
    """
    cmds = commands()
    if depth <= 0:
        raise ValueError('刮削深度应大于 0。')
    items = transforms(nodes, 'mesh', '请选择切割栈中的切割模型。')
    base = _stack_of(items)
    cutters = [n for n in items if _cutter_op(base, n)]
    if not cutters:
        raise ValueError('请选择切割栈中的切割模型。')
    require_editable(cutters)
    result = ModelingResult()
    with atomic_undo_group('刮削切割模型', restore_selection=False):
        base_id = uuid_of(base)
        for cutter in cutters:
            cutter_id, name = uuid_of(cutter), _short(cutter)
            base = by_uuid(base_id)
            _disconnect(cutter)
            _rewire(base)
            inner = _offset_shell(_link(base, 'hsStackResult'), depth)
            piece = cmds.duplicate(by_uuid(cutter_id), returnRootsOnly=True)[0]
            scraped = cmds.polyCBoolOp(piece, inner, operation=2, constructionHistory=False, classification=1)[0]
            for leftover in (piece, inner):
                if cmds.objExists(leftover):
                    cmds.delete(leftover)
            if not cmds.polyEvaluate(scraped, face=True):
                cmds.delete(scraped)
                _connect(base, by_uuid(cutter_id), 'subtract')
                _rewire(base)
                raise ValueError(f'{name} 与结果表面没有重叠，无法刮削。')
            cmds.xform(scraped, centerPivots=True)
            scraped = cmds.rename(scraped, name + '_scrape')
            cmds.setAttr(by_uuid(cutter_id) + '.visibility', 0)
            scraped = _attach(by_uuid(base_id), cmds.ls(scraped, long=True)[0], 'subtract')
            result.changed.append(scraped)
            result.details.append({'source': by_uuid(cutter_id), 'scrape': scraped})
        cmds.select(result.changed)
    result.message = f'已生成 {len(result.changed)} 个刮削切割模型，原切割模型已断开并隐藏。'
    return result


def combine_cutters(nodes=None):
    """Union cutters of the same operation into one cutter (combineSelCutters 2827-2876)."""
    cmds = commands()
    items = transforms(nodes, 'mesh', '请选择同一切割栈中两个以上同类切割模型。')
    base = _stack_of(items)
    cutters = [n for n in items if _cutter_op(base, n)]
    operations = {_cutter_op(base, n) for n in cutters}
    if len(cutters) < 2:
        raise ValueError('请选择同一切割栈中两个以上的切割模型。')
    if len(operations) != 1:
        raise ValueError('只能合并同一切割方式的切割模型。')
    operation = operations.pop()
    require_editable(cutters)
    result = ModelingResult()
    with atomic_undo_group('合并切割模型', restore_selection=False):
        base_id = uuid_of(base)
        name = _short(cutters[0])
        ids = [uuid_of(c) for c in cutters]
        for cutter_id in ids:
            _disconnect(by_uuid(cutter_id))
        _rewire(by_uuid(base_id))
        copies = [cmds.duplicate(by_uuid(i), returnRootsOnly=True)[0] for i in ids]
        merged = cmds.polyCBoolOp(*copies, operation=1, constructionHistory=False, classification=1)[0]
        for leftover in copies + [by_uuid(i) for i in ids]:
            if leftover and cmds.objExists(leftover):
                cmds.delete(leftover)
        cmds.xform(merged, centerPivots=True)
        merged = cmds.ls(cmds.rename(merged, name), long=True)[0]
        merged = _attach(by_uuid(base_id), merged, operation)
        cmds.select(merged)
        result.changed.append(merged)
    result.message = f'已合并 {len(cutters)} 个切割模型为 {_short(merged)}。'
    return result


# ---------------------------------------------------------------- retarget

LINKS = ('hsStackResult', 'hsStackCutters', 'hsStackPass', 'hsStackIdentity') + tuple(OP_ATTR.values())


def retarget_stack(nodes=None):
    """Move a cutter stack onto another base mesh (reTarget 4806-4868).

    Select the stack (base, result or a cutter) and the new mesh, which must not be in a stack.
    The links move to the new base, the pass-through and first boolean read its shape, the new
    base is hidden and the old base shown again. The original bakes and restores the cutters.
    """
    cmds = commands()
    items = transforms(nodes, 'mesh', '请选择切割栈和新的基础模型。')
    stacked = [n for n in items if stack_base(n)]
    fresh = [n for n in items if not stack_base(n)]
    if len(fresh) != 1 or not stacked:
        raise ValueError('请选择切割栈（基础模型、结果或切割模型）和一个不属于切割栈的新模型。')
    old = _stack_of(stacked)
    new = fresh[0]
    require_editable([old, new])
    if not cmds.getAttr(new + '.visibility', settable=True):
        raise ValueError('新基础模型的显示属性已锁定或有连接。')
    result = ModelingResult()
    with atomic_undo_group('更换切割栈基础模型', restore_selection=False):
        for name in LINKS:
            linked = _link(old, name)
            if linked:
                _set_link(new, name, linked)
            if cmds.attributeQuery(name, node=old, exists=True):
                cmds.deleteAttr(old, attribute=name)
        shape = _shape(new)
        passthrough = _link(new, 'hsStackPass')
        cmds.connectAttr(shape + '.outMesh', passthrough + '.inputGeometry', force=True)
        cmds.connectAttr(shape + '.worldMatrix[0]', passthrough + '.transform', force=True)
        _rewire(new)
        cmds.setAttr(new + '.visibility', 0)
        if cmds.getAttr(old + '.visibility', settable=True):
            cmds.setAttr(old + '.visibility', 1)
        cmds.select(_link(new, 'hsStackResult'))
        result.changed = [new, old]
    result.message = f'切割栈已改用 {_short(new)} 作为基础模型。'
    return result


# ---------------------------------------------------------------- bevel bake (bevel manager)

def _bbox_volume(node):
    box = world_bbox(node)
    return max(box[3] - box[0], 1e-9) * max(box[4] - box[1], 1e-9) * max(box[5] - box[2], 1e-9)


def _bool_static(mesh, cutter, code):
    cmds = commands()
    piece = cmds.duplicate(cutter, returnRootsOnly=True)[0]
    shape = _shape(piece)
    for attr in ('overrideEnabled', 'intermediateObject'):
        cmds.setAttr(f'{shape}.{attr}', 0)
    out = cmds.polyCBoolOp(mesh, piece, operation=code, constructionHistory=False, classification=1)[0]
    for leftover in (mesh, piece):
        if cmds.objExists(leftover):
            cmds.delete(leftover)
    return cmds.ls(out, long=True)[0]


def _clean_topology(node, tolerance):
    """cutUpdate (1264-1320): retopo flat regions, drop coplanar edges and 2-valence vertices."""
    from maya.api import OpenMaya as om
    cmds = commands()
    cmds.polyTriangulate(node, constructionHistory=False)
    cmds.polyQuad(node, angle=30, keepGroupBorder=False, keepTextureBorders=False, keepHardEdges=True,
                  worldSpace=False, constructionHistory=False)
    cmds.polyMergeVertex(node, distance=tolerance, constructionHistory=False)
    cmds.polySoftEdge(node, angle=0.3, constructionHistory=False)
    fn = mesh_fn(node)
    flat = [f'{node}.e[{i}]' for i in range(fn.numEdges) if fn.isEdgeSmooth(i)]
    if flat:
        cmds.polyDelEdge(flat, cleanVertices=True, constructionHistory=False)
    it = om.MItMeshVertex(_dag(node))
    lonely = []
    while not it.isDone():
        if it.numConnectedEdges() == 2 and not it.onBoundary():
            lonely.append(f'{node}.vtx[{it.index()}]')
        it.next()
    if lonely:
        cmds.polyDelVertex(lonely, constructionHistory=False)
    cmds.polySoftEdge(node, angle=30, constructionHistory=False)
    cmds.polyMergeVertex(node, distance=tolerance, constructionHistory=False)


def _dag(node):
    from maya.api import OpenMaya as om
    selection = om.MSelectionList()
    selection.add(_shape(node))
    return selection.getDagPath(0)


def bevel_bake(offset=0.05, segments=3, mitering='uniform', support=0.0, small_ratio=0.01, nodes=None):
    """Bake the stack, bevel its hard edges, then apply the small cutters (speedCut bevel manager).

    Cutters are split as in preCheckBevelByVolumn (1133-1163): bounding-box volume below
    small_ratio of the base, panel-gap cutters and cutters selected together with the stack go to
    the "after bevel" list. The other cutters are applied statically, the mesh is cleaned like
    cutUpdate (triangulate + quad, drop coplanar edges and 2-valence vertices), optional support
    loops (bevelPreviewLockFace 1322-1357, here a chamfer-off polyBevel3 at `support`), then
    polyBevel3 on hard edges (addPreBevelEdge 1468-1486, offset/segments/mitering kept on the
    node), then the remaining cutters (boolPreNonBevel 1504-1557). The result is a new mesh
    <base>_bevelled at world level; the stack group is hidden (publishFinal 1109-1131).
    """
    from .hard_surface import MITERING, hard_edges
    cmds = commands()
    if offset <= 0 or segments < 1 or mitering not in MITERING or support < 0 or not 0 <= small_ratio < 1:
        raise ValueError('倒角距离应大于 0，段数至少为 1，支撑距离不能为负，小切割体比例在 0 到 1 之间。')
    items = transforms(nodes, 'mesh', '请选择切割栈。')
    base = _stack_of(items)
    result_node = _link(base, 'hsStackResult')
    cutters = stack_cutters(base)
    base_volume = _bbox_volume(result_node)
    after, before = [], []
    order = {name: i for i, (name, _) in enumerate(OPERATIONS)}
    for cutter, operation, _, _ in sorted(cutters, key=lambda c: order[c[1]]):
        small = _bbox_volume(cutter) < base_volume * small_ratio
        gap = commands().attributeQuery('hsPanelGap', node=cutter, exists=True)
        (after if small or gap or cutter in items else before).append((cutter, dict(OPERATIONS)[operation]))
    name = _short(base)
    tolerance = _base_length(result_node) * 1e-4
    result = ModelingResult()
    with atomic_undo_group('切割栈倒角烘焙', restore_selection=False):
        work = cmds.createNode('transform', name=name + '_bevelled')
        shape = cmds.createNode('mesh', name=name + '_bevelledShape', parent=work)
        cmds.connectAttr(_link(base, 'hsStackPass') + '.outputGeometry', shape + '.inMesh')
        engines = cmds.listConnections(_shape(base), type='shadingEngine') or ['initialShadingGroup']
        cmds.sets(shape, edit=True, forceElement=engines[0])
        cmds.delete(work, constructionHistory=True)
        work = cmds.ls(work, long=True)[0]
        for cutter, code in before:
            work = _bool_static(work, cutter, code)
        _clean_topology(work, tolerance)
        if support > 0:
            edges = hard_edges(work)
            if edges:
                cmds.polyBevel3([f'{work}.e[{i}]' for i in edges], offset=support, chamfer=False, segments=1,
                                offsetAsFraction=False, autoFit=True, worldSpace=True, mergeVertices=True,
                                mergeVertexTolerance=tolerance, constructionHistory=False)
        edges = hard_edges(work)
        bevel = None
        if edges:
            bevel = cmds.polyBevel3([f'{work}.e[{i}]' for i in edges], offset=offset, segments=segments,
                                    mitering=MITERING[mitering], chamfer=True, offsetAsFraction=False, autoFit=True,
                                    worldSpace=True, smoothingAngle=30, subdivideNgons=True, mergeVertices=True,
                                    mergeVertexTolerance=tolerance, miteringAngle=180, angleTolerance=180,
                                    constructionHistory=True)[0]
        if after:
            cmds.delete(work, constructionHistory=True)
            bevel = None
            for cutter, code in after:
                work = _bool_static(work, cutter, code)
        work = cmds.ls(cmds.rename(work, name + '_bevelled'), long=True)[0]
        stack_group = cmds.listRelatives(result_node, parent=True, fullPath=True)[0]
        cmds.setAttr(stack_group + '.visibility', 0)
        cmds.select(work)
        result.changed.append(work)
        result.details.append({'before': [c for c, _ in before], 'after': [c for c, _ in after],
                               'hard_edges': len(edges), 'bevel': bevel})
    result.message = (f'已输出倒角模型 {_short(work)}：倒角前 {len(before)} 个切割模型，'
                      f'倒角后 {len(after)} 个。')
    return result
