"""Curves extracted from meshes, and curve pivot helpers (batch 024).

Sources (read only, independently reimplemented):
- Curves from tubes v1.0, Anton Jukov (MSTools/特效/从模型上提取曲线.py, 853 lines, no license).
- 曲线的枢轴点归于起点 (MSTools/特效/曲线的枢轴点归于起点.mel, 30 lines).
- 提取多边形的线大法 (MSTools/特效/提取多边形的线大法.mel, 36 lines).
- 一键提取模型交界曲线 (MSTools/特效/一键提取模型交界曲线.mel, 55 lines).
"""
import math

from ..host.scene import atomic_undo_group, commands
from .modeling_common import ModelingResult, by_uuid, require_editable, shapes, transforms, uuid_of


def _short(node):
    return node.rsplit('|', 1)[-1].rsplit(':', 1)[-1]


def _mesh_children(nodes, message):
    """Selected mesh transforms plus meshes below selected groups (MeshInGroup, lines 828-844)."""
    cmds = commands()
    roots = transforms(nodes, message=message)
    result = []
    for root in roots:
        if shapes(root, 'mesh'):
            result.append(root)
        for shape in cmds.listRelatives(root, allDescendents=True, fullPath=True, type='mesh') or []:
            if not cmds.getAttr(shape + '.intermediateObject'):
                result.append(cmds.listRelatives(shape, parent=True, fullPath=True)[0])
    result = list(dict.fromkeys(result))
    if not result:
        raise ValueError(message)
    return result


def _topology(node):
    from maya.api import OpenMaya as om
    selection = om.MSelectionList()
    selection.add(shapes(node, 'mesh')[0])
    fn = om.MFnMesh(selection.getDagPath(0))
    points = [(p.x, p.y, p.z) for p in fn.getPoints(om.MSpace.kWorld)]
    faces = [list(fn.getPolygonVertices(i)) for i in range(fn.numPolygons)]
    return points, faces


def _edges(face):
    return [frozenset((face[i], face[(i + 1) % len(face)])) for i in range(len(face))]


def _shells(faces):
    by_vertex = {}
    for f, verts in enumerate(faces):
        for v in verts:
            by_vertex.setdefault(v, []).append(f)
    seen, shells = set(), []
    for start in range(len(faces)):
        if start in seen:
            continue
        stack, shell = [start], []
        seen.add(start)
        while stack:
            f = stack.pop()
            shell.append(f)
            for v in faces[f]:
                for g in by_vertex[v]:
                    if g not in seen:
                        seen.add(g)
                        stack.append(g)
        shells.append(shell)
    return shells


def _tube_centres(points, faces, shell):
    """Centres of successive edge rings from one open end to the other, or None.

    Follows createCurvesFromTubes (lines 334-490): faces with more than four vertices and faces
    touching an interior pole (more than four edges, star5) are treated as caps and removed;
    the remaining strip must have exactly two border loops; RingByRing (lines 635-645) walks
    from the start loop to the end loop, and CentralPosition (lines 647-655) averages each ring.
    """
    edge_faces = {}
    for f in shell:
        for e in _edges(faces[f]):
            edge_faces.setdefault(e, []).append(f)
    valence = {}
    for e in edge_faces:
        for v in e:
            valence[v] = valence.get(v, 0) + 1
    border_vertices = {v for e, fs in edge_faces.items() if len(fs) == 1 for v in e}
    poles = {v for v, n in valence.items() if n > 4 and v not in border_vertices}
    body = [f for f in shell if len(faces[f]) <= 4 and not poles.intersection(faces[f])]
    if not body:
        return None
    edge_faces = {}
    for f in body:
        for e in _edges(faces[f]):
            edge_faces.setdefault(e, []).append(f)
    border = [e for e, fs in edge_faces.items() if len(fs) == 1]
    loops = []
    remaining = set(border)
    while remaining:
        loop = {remaining.pop()}
        verts = set().union(*loop)
        grown = True
        while grown:
            grown = False
            for e in list(remaining):
                if e & verts:
                    remaining.discard(e)
                    loop.add(e)
                    verts |= e
                    grown = True
        loops.append(verts)
    if len(loops) != 2:
        return None
    start, end = loops
    vertex_faces = {}
    for f in body:
        for v in faces[f]:
            vertex_faces.setdefault(v, set()).add(f)
    rings, current, done = [start], start, set()
    for _ in range(len(body) + 1):
        if current == end:
            break
        step = {f for v in current for f in vertex_faces[v] if f not in done
                and len(current.intersection(faces[f])) >= 2}
        if not step:
            return None
        done |= step
        following = set().union(*(set(faces[f]) for f in step)) - current
        if not following:
            return None
        rings.append(following)
        current = following
    else:
        return None
    if current != end:
        return None
    return [tuple(sum(points[v][i] for v in ring) / len(ring) for i in range(3)) for ring in rings]


def curves_from_tubes(threshold=0.01, reverse=False, wire=False, dropoff=50.0, nodes=None):
    """Create a centre curve for every tube-like shell of the selected meshes.

    threshold removes CVs closer than this to the previous one (lines 497-505); reverse flips
    the curve; the rotate pivot is placed on the first CV (line 507). wire=True adds a wire
    deformer from the curve to the source mesh with the dropoff distance (lines 509-521).
    The original joints mode is covered by joint.from_curve; torus and three-valence caps
    are reported as unsupported topology.
    """
    cmds = commands()
    if threshold < 0 or dropoff <= 0:
        raise ValueError('阈值不能为负数，衰减距离应大于 0。')
    meshes = _mesh_children(nodes, '请选择管状模型或包含模型的组。')
    if wire:
        require_editable(meshes)
    result = ModelingResult()
    with atomic_undo_group('从管状模型提取曲线', restore_selection=False):
        group = cmds.group(empty=True, world=True, name='curvesFromTubes_grp')
        group_id = uuid_of(group)
        for mesh in meshes:
            points, faces = _topology(mesh)
            shells = _shells(faces)
            for number, shell in enumerate(shells, 1):
                centres = _tube_centres(points, faces, shell)
                if not centres:
                    result.skipped[f'{mesh} #{number}'] = '拓扑不是两端开口或极点封口的管状结构。'
                    continue
                kept = [centres[0]]
                for p in centres[1:]:
                    if math.dist(p, kept[-1]) >= threshold:
                        kept.append(p)
                if len(kept) < 2:
                    result.skipped[f'{mesh} #{number}'] = '曲线长度小于阈值。'
                    continue
                if reverse:
                    kept.reverse()
                name = _short(mesh) + (f'_{number}' if len(shells) > 1 else '') + '_crv'
                curve = cmds.curve(point=kept, degree=3 if len(kept) > 3 else 1, name=name)
                cmds.xform(curve, worldSpace=True, pivots=kept[0])
                curve = cmds.parent(curve, by_uuid(group_id))[0]
                curve = cmds.ls(curve, long=True)[0]
                if wire:
                    cmds.wire(mesh, wire=curve, dropoffDistance=(0, dropoff), name=_short(curve) + '_wire')
                result.changed.append(by_uuid(uuid_of(curve)))
        if not result.changed:
            cmds.delete(by_uuid(group_id))
            raise ValueError('没有找到可提取中心线的管状模型。')
        result.details.append(by_uuid(group_id))
        cmds.select(result.changed)
    result.message = f'已创建 {len(result.changed)} 条曲线，跳过 {len(result.skipped)} 个部分。'
    return result


def pivot_to_start(nodes=None):
    """Move the scale and rotate pivots of curves to their first CV (mccv, lines 1-15)."""
    cmds = commands()
    curves = transforms(nodes, 'nurbsCurve', '请选择曲线。')
    require_editable(curves)
    result = ModelingResult()
    with atomic_undo_group('曲线枢轴归于起点'):
        for curve in curves:
            point = cmds.pointPosition(shapes(curve, 'nurbsCurve')[0] + '.cv[0]', world=True)
            cmds.xform(curve, worldSpace=True, pivots=point)
            result.changed.append(curve)
    result.message = f'已处理 {len(result.changed)} 条曲线。'
    return result


def curves_from_edge_loops(nodes=None):
    """Create one curve per edge loop across the ring of each selected edge.

    Original sel_curve_for_hair (lines 1-19): pickWalk the selected edge to its edge ring,
    then for every ring edge select its edge loop and run CreateCurveFromPoly.
    """
    cmds = commands()
    items = cmds.ls(selection=True, long=True, flatten=True) if nodes is None else cmds.ls(nodes, long=True, flatten=True)
    edges = cmds.ls(cmds.filterExpand(items, selectionMask=32, expand=True, fullPath=True) or [], long=True, flatten=True)
    if not edges:
        raise ValueError('请选择模型上的一条或多条边。')
    result = ModelingResult()
    done = set()
    with atomic_undo_group('提取环形边曲线', restore_selection=False):
        for edge in edges:
            owner, index = edge.split('.e[')
            mesh = owner if cmds.nodeType(owner) == 'mesh' else shapes(owner, 'mesh')[0]
            for ring_edge in cmds.polySelect(mesh, edgeRing=int(index[:-1]), noSelection=True) or []:
                loop = tuple(sorted(cmds.polySelect(mesh, edgeLoop=ring_edge, noSelection=True) or []))
                if not loop or (mesh, loop) in done:
                    continue
                done.add((mesh, loop))
                cmds.select([f'{mesh}.e[{i}]' for i in loop], replace=True)
                curve = cmds.polyToCurve(form=2, degree=3, conformToSmoothMeshPreview=False)[0]
                cmds.delete(curve, constructionHistory=True)
                result.changed.append(cmds.ls(curve, long=True)[0])
        cmds.select(result.changed)
    result.message = f'已创建 {len(result.changed)} 条曲线。'
    return result


def mesh_intersection_curves(nodes=None):
    """Curves along the lines where the selected meshes intersect.

    Original get_J_curve (lines 1-37): assignNewPfxToon, keep only intersectionLines, run
    doPaintEffectsToCurve, rename the curves J_curve_<obj>_n, parent them to a new group
    all_curve_<obj> and delete the toon. The curves are made independent of the toon here.
    """
    from maya import mel
    cmds = commands()
    meshes = transforms(nodes, 'mesh', '请选择至少两个相交的多边形模型。')
    if len(meshes) < 2:
        raise ValueError('请选择至少两个相交的多边形模型。')
    base = _short(meshes[0])
    result = ModelingResult()
    with atomic_undo_group('提取模型交界曲线', restore_selection=False):
        before = set(cmds.ls(assemblies=True, long=True))
        cmds.select(meshes, replace=True)
        mel.eval('assignNewPfxToon')
        toon = cmds.ls(type='pfxToon', selection=True, long=True) or cmds.ls(selection=True, dag=True, type='pfxToon', long=True)
        toon = toon[0]
        for attr, value in (('borderLines', 0), ('intersectionLines', 1), ('creaseLines', 0), ('profileLines', 0)):
            cmds.setAttr(toon + '.' + attr, value)
        toon_parent = cmds.listRelatives(toon, parent=True, fullPath=True)[0]
        cmds.select(toon_parent, replace=True)
        mel.eval('doPaintEffectsToCurve(0)')
        curves = cmds.listConnections(toon + '.outMainCurves', source=False, destination=True) or []
        curves = list(dict.fromkeys(cmds.ls(curves, long=True)))
        if not curves:
            raise ValueError('所选模型没有相交线。')
        ids = [uuid_of(c) for c in curves]
        cmds.delete(curves, constructionHistory=True)
        group = cmds.group(empty=True, world=True, name='all_curve_' + base)
        group_id = uuid_of(group)
        for n, curve_id in enumerate(ids, 1):
            curve = cmds.parent(by_uuid(curve_id), by_uuid(group_id))[0]
            cmds.rename(curve, f'J_curve_{base}_{n}')
        new_roots = set(cmds.ls(assemblies=True, long=True)) - before - {by_uuid(group_id)}
        leftovers = [r for r in new_roots if cmds.objExists(r)]
        if cmds.objExists(toon_parent):
            leftovers.append(toon_parent)
        cmds.delete(list(dict.fromkeys(leftovers)))
        result.changed = [by_uuid(i) for i in ids]
        result.details.append(by_uuid(group_id))
        cmds.select(result.details[0])
    result.message = f'已提取 {len(result.changed)} 条交界曲线。'
    return result
