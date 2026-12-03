"""Ari modeling helpers: stepped edge ring growth, material/object selection, crease and planar hard
edges, faces crossing the symmetry plane.

Sources (read only; Ari, cgjishu.net, no license statement; independent implementations):
AriTools/MST_DATA/scripts/
- AriSelectEdgeRing.mel (87 lines) L14-86: grow the selected edges across quad faces for N steps,
  keep every (jump+1)th ring step, or the others when reversed.
- AriSelectMaterialAndObject.mel (143 lines) L21-142: objects -> their materials, materials -> their
  objects, objects + materials -> assigned objects/faces inside the selection, faces + materials ->
  the selected faces that use those materials.
- AriPolygonCounter.mel (1765 lines) L533-756: crease edges (polyCrease value > 0) and hard edges whose
  face angle is below a threshold ("平ハード", L710-720).
- AriMirror.mel (1163 lines) L576-598 and L722-849: faces whose vertices lie on both sides of the
  object's symmetry plane (scale pivot), and the fix that moves the single vertex on the minority side
  onto the plane, repeated until nothing changes (at most 50 passes).
- AriPolygonCounter.mel L100-109 and L408-488 (batch 035): irregular quads, a corner wider than a
  threshold, a fold across a diagonal (non-planar) or a concave corner.
"""
import math
from collections import defaultdict

from ..host.scene import commands, atomic_undo_group
from .uv_tools import UvResult, _mesh_transforms, _shape, _check_writable, _ranges
from .ari_uv import _fn

AXES = {'X': 0, 'Y': 1, 'Z': 2}


def _grouped(items, mask, token):
    cmds = commands()
    grouped = defaultdict(set)
    for item in cmds.filterExpand(items, selectionMask=mask, expand=True, fullPath=True) or []:
        node, index = item.rsplit(token, 1)
        if cmds.nodeType(node) == 'mesh':
            node = cmds.listRelatives(node, parent=True, fullPath=True)[0]
        grouped[cmds.ls(node, long=True)[0]].add(int(index[:-1]))
    return grouped


def grow_edge_ring(nodes=None, steps=1, skip=0, invert=False):
    """Grow selected edges along their rings for a number of steps (AriSelectEdgeRing L14-86)."""
    cmds = commands()
    if type(steps) is not int or steps < 1 or type(skip) is not int or skip < 0:
        raise ValueError('步数应为不小于 1 的整数，间隔应为不小于 0 的整数。')
    items = cmds.ls(selection=True, long=True) if nodes is None else cmds.ls(nodes, long=True)
    grouped = _grouped(items, 32, '.e[')
    if not grouped:
        raise ValueError('请先选择一条或多条边。')
    from maya.api import OpenMaya as om
    result, components = UvResult(), []
    for transform, edges in grouped.items():
        fn = _fn(_shape(transform))
        it = om.MItMeshPolygon(fn.dagPath())
        face_edges = []
        while not it.isDone():
            face_edges.append(list(it.getEdges()))
            it.next()
        edge_faces = defaultdict(list)
        for face, ids in enumerate(face_edges):
            for edge in ids:
                edge_faces[edge].append(face)
        ring, keep = set(edges), set() if invert else set(edges)
        current = set(edges)
        for step in range(1, steps + 1):
            following = set()
            for edge in current:
                for face in edge_faces[edge]:
                    ids = face_edges[face]
                    if len(ids) != 4:
                        continue  # 原 L52：只穿过四边面。
                    opposite = ids[(ids.index(edge) + 2) % 4]
                    if opposite not in ring:
                        following.add(opposite)
            if not following:
                break
            ring |= following
            if (step % (skip + 1) == 0) != bool(invert):
                keep |= following
            current = following
        components += [f'{transform}.e[{a}:{b}]' for a, b in _ranges(keep)]
        result.changed.append(transform)
        result.details.append({'mesh': transform, 'edges': len(keep)})
    with atomic_undo_group('扩展环形边', restore_selection=False):
        cmds.select(components, replace=True) if components else cmds.select(clear=True)
    result.message = f'已选择 {sum(d["edges"] for d in result.details)} 条边。'
    return result


def _engines_of_materials(materials):
    cmds = commands()
    return list(dict.fromkeys(cmds.listConnections(materials, source=False, destination=True,
                                                   type='shadingEngine') or []))


def select_material_linked(nodes=None):
    """Select materials of objects, objects of materials, or their intersection with the selection."""
    cmds = commands()
    items = cmds.ls(selection=True, long=True) if nodes is None else cmds.ls(nodes, long=True)
    if not items:
        raise ValueError('请选择模型、面或材质。')
    materials = cmds.ls(items, materials=True) or []
    geometry = [i for i in items if i not in materials and cmds.ls(i, objectsOnly=True, dag=True)]
    faces = cmds.filterExpand(geometry, selectionMask=34, expand=True, fullPath=True) or []
    objects = [g for g in geometry if '.' not in g]
    result = UvResult()
    if geometry and not materials:
        # 原 L120-126：从物体或面取材质。
        shapes = (cmds.listRelatives(objects, shapes=True, fullPath=True) or []) if objects else []
        engines = (cmds.listConnections(shapes + objects, type='shadingEngine') or []) if objects else []
        for face in faces:
            engines += [sg for sg in cmds.ls(type='shadingEngine') if cmds.sets(face, isMember=sg)]
        found = list(dict.fromkeys(m for sg in dict.fromkeys(engines)
                                   for m in cmds.ls(cmds.listConnections(sg + '.surfaceShader') or [], materials=True)))
        kind = '材质'
    elif materials and not geometry:
        # 原 L127-129：从材质取指定的物体或面。
        found = cmds.ls(cmds.sets(_engines_of_materials(materials), query=True) or [], long=True)
        kind = '模型或面'
    elif materials:
        members = cmds.ls(cmds.sets(_engines_of_materials(materials), query=True) or [], long=True, flatten=True)
        if faces:
            # 原 L21-38：只保留所选面中使用这些材质的面。
            assigned = set(cmds.filterExpand(cmds.polyListComponentConversion(members, toFace=True) or [],
                                             selectionMask=34, expand=True, fullPath=True) or [])
            found = [f for f in faces if f in assigned]
        else:
            # 原 L40-88：只保留所选物体中指定了这些材质的物体或面。
            owners = set(objects) | set(cmds.listRelatives(objects, shapes=True, fullPath=True) or [])
            found = [m for m in members if m.split('.')[0] in owners]
        kind = '使用这些材质的模型或面'
    else:
        raise ValueError('请选择模型、面或材质。')
    with atomic_undo_group('选择材质与物体', restore_selection=False):
        cmds.select(found, replace=True) if found else cmds.select(clear=True)
    result.changed = list(found)
    result.details = [{'selected': len(found)}]
    result.message = f'已选择 {len(found)} 个{kind}。' if found else f'没有找到{kind}。'
    return result


def select_special_edges(nodes=None, kind='crease', max_angle=1.0):
    """Select crease edges, or hard edges between nearly coplanar faces (AriPolygonCounter)."""
    from maya.api import OpenMaya as om
    cmds = commands()
    if kind not in ('crease', 'planar_hard'):
        raise ValueError('请选择有效的边类型。')
    if not 0 <= max_angle <= 180:
        raise ValueError('角度应在 0–180 之间。')
    meshes = _mesh_transforms(nodes, hierarchy=True)
    if not meshes:
        raise ValueError('请选择多边形模型。')
    result, components = UvResult(), []
    for transform in meshes:
        fn = _fn(_shape(transform))
        if kind == 'crease':
            try:
                ids, values = fn.getCreaseEdges()
            except RuntimeError:  # raised when the mesh has no crease data at all
                ids, values = [], []
            found = sorted(int(e) for e, v in zip(ids, values) if v > 0)
        else:
            found = []
            it = om.MItMeshEdge(fn.dagPath())
            while not it.isDone():
                faces = it.getConnectedFaces()
                if not it.isSmooth and len(faces) == 2:
                    a, b = (fn.getPolygonNormal(f) for f in faces)
                    if math.degrees(a.angle(b)) <= max_angle:
                        found.append(it.index())
                it.next()
        components += [f'{transform}.e[{a}:{b}]' for a, b in _ranges(found)]
        if found:
            result.changed.append(transform)
        result.details.append({'mesh': transform, 'edges': len(found)})
    with atomic_undo_group('选择特殊边', restore_selection=False):
        cmds.select(components, replace=True) if components else cmds.select(clear=True)
    total = sum(d['edges'] for d in result.details)
    name = '折痕边' if kind == 'crease' else '平面上的硬边'
    result.message = f'找到 {total} 条{name}。' if total else f'没有{name}。'
    return result


def _crossing(fn, axis, centre, tolerance, points):
    faces = []
    for face in range(fn.numPolygons):
        side = {1 if points[v][axis] - centre > tolerance else -1 if points[v][axis] - centre < -tolerance else 0
                for v in fn.getPolygonVertices(face)}
        if {1, -1} <= side:
            faces.append(face)
    return faces


def center_crossing_faces(nodes=None, mode='select', axis='X', tolerance=0.001):
    """Select faces crossing the object's symmetry plane, or snap the stray vertex onto the plane."""
    from maya.api import OpenMaya as om
    cmds = commands()
    if mode not in ('select', 'fix') or axis not in AXES or tolerance < 0:
        raise ValueError('请选择有效的方式、轴向和容差。')
    index = AXES[axis]
    meshes = _mesh_transforms(nodes)
    if not meshes:
        raise ValueError('请选择多边形模型。')
    if mode == 'fix':
        for transform in meshes:
            _check_writable(transform)
            _check_writable(_shape(transform))
    result, components = UvResult(), []
    with atomic_undo_group('跨越中心的面', restore_selection=False):
        for transform in meshes:
            shape = _shape(transform)
            fn = _fn(shape)
            # 原 L652-653 / L865：对称中心是物体的缩放轴心（物体空间）。
            centre = cmds.getAttr(transform + '.scalePivot')[0][index]
            points = [[p.x, p.y, p.z] for p in fn.getPoints(om.MSpace.kObject)]
            moved = set()
            for _ in range(50 if mode == 'fix' else 0):
                stray = set()
                for face in _crossing(fn, index, centre, tolerance, points):
                    verts = list(fn.getPolygonVertices(face))
                    plus = [v for v in verts if points[v][index] - centre > tolerance]
                    minus = [v for v in verts if points[v][index] - centre < -tolerance]
                    # 原 L812-829：两侧数量不同且一侧只有一个顶点时，移动这个顶点。
                    if len(plus) != len(minus):
                        stray.update(plus if len(plus) == 1 else minus if len(minus) == 1 else [])
                if not stray:
                    break
                for v in stray:
                    position = list(cmds.xform(f'{shape}.vtx[{v}]', query=True, objectSpace=True, translation=True))
                    position[index] = centre
                    cmds.xform(f'{shape}.vtx[{v}]', objectSpace=True, translation=position)
                    points[v][index] = centre
                moved |= stray
            remaining = _crossing(fn, index, centre, tolerance, points)
            components += [f'{transform}.f[{a}:{b}]' for a, b in _ranges(remaining)]
            components += [f'{transform}.vtx[{a}:{b}]' for a, b in _ranges(moved)]
            if remaining or moved:
                result.changed.append(transform)
            result.details.append({'mesh': transform, 'faces': len(remaining), 'moved_vertices': len(moved)})
        cmds.select(components, replace=True) if components else cmds.select(clear=True)
    faces = sum(d['faces'] for d in result.details)
    moved = sum(d['moved_vertices'] for d in result.details)
    if mode == 'fix':
        result.message = f'已把 {moved} 个顶点移到对称平面，剩余 {faces} 个跨越中心的面。'
    else:
        result.message = f'找到 {faces} 个跨越 {axis} 中心的面。' if faces else f'没有跨越 {axis} 中心的面。'
    return result


def _foot(a1, a2, b):
    """Foot of the perpendicular from b onto line a1-a2 (tyokusenTen, AriPolygonCounter L100-109)."""
    d = a2 - a1
    t = ((b - a1) * d) / (d * d)
    return a1 + d * t


def _quad_flags(p, wide_angle, planar_angle):
    """(wide corner, non-planar, concave) for one quad (AriPolygonCounter GetFace L418-488)."""
    wide = any(math.degrees((p[i - 1] - p[i]).angle(p[(i + 1) % 4] - p[i])) > wide_angle for i in range(4))
    nonplanar = concave = False
    for a, b, c, d in ((1, 3, 0, 2), (0, 2, 1, 3)):
        x, y = p[c] - _foot(p[a], p[b], p[c]), p[d] - _foot(p[a], p[b], p[d])
        if x.length() < 1e-12 or y.length() < 1e-12:
            continue
        fold = math.degrees(x.angle(y))
        # 原 L455-473：沿对角线的两侧夹角在 (阈值, 180-阈值) 之间为不平面；小于 90 度为凹面。
        nonplanar |= planar_angle < fold < 180 - planar_angle
        concave |= fold < 90
    return wide or concave, nonplanar, concave


def select_irregular_quads(nodes=None, kind='wide', wide_angle=160.0, planar_angle=50.0):
    """Select quads with a wide corner, a strong fold (non-planar) or a concave corner (AriPolygonCounter)."""
    from maya.api import OpenMaya as om
    cmds = commands()
    if kind not in ('wide', 'nonplanar', 'concave'):
        raise ValueError('请选择有效的检查内容。')
    if not 0 < wide_angle < 180 or not 0 <= planar_angle < 90:
        raise ValueError('广角阈值应在 0–180 度之间，不平面阈值应在 0–90 度之间。')
    items = cmds.ls(selection=True, long=True) if nodes is None else cmds.ls(nodes, long=True)
    grouped = _grouped(cmds.polyListComponentConversion(items, toFace=True) or [], 34, '.f[')
    if not grouped:
        raise ValueError('请选择多边形模型或面。')
    pick = {'wide': 0, 'nonplanar': 1, 'concave': 2}[kind]
    result, components = UvResult(), []
    for transform, faces in grouped.items():
        fn = _fn(_shape(transform))
        points = fn.getPoints(om.MSpace.kObject)  # 原 L424-427 使用 pointPosition -l。
        found = []
        for face in sorted(faces):
            verts = fn.getPolygonVertices(face)
            if len(verts) == 4 and _quad_flags([om.MVector(points[v]) for v in verts], wide_angle, planar_angle)[pick]:
                found.append(face)
        components += [f'{transform}.f[{a}:{b}]' for a, b in _ranges(found)]
        if found:
            result.changed.append(transform)
        result.details.append({'mesh': transform, 'faces': len(found)})
    with atomic_undo_group('选择异形四边面', restore_selection=False):
        cmds.select(components, replace=True) if components else cmds.select(clear=True)
    total = sum(d['faces'] for d in result.details)
    name = {'wide': '有广角或凹角的四边面', 'nonplanar': '不平面的四边面', 'concave': '凹四边面'}[kind]
    result.message = f'找到 {total} 个{name}。' if total else f'没有{name}。'
    return result
