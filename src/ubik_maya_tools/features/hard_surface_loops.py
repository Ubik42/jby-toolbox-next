"""Edge-loop shaping, bevel profile, smart connect/remove, combine/detach and pivots (batch 032).

Source (read only, independently reimplemented; no license in the file):
NitroPoly 2.0, Srivignesh (MSTools/建模/NitroPoly 2.0.py, 2041 lines, PyMEL). Only the help
button calls an outside program (os.startfile of the web page, line 2032).
"""
import math

from ..host.scene import atomic_undo_group, commands
from .hard_surface import mesh_path, selection_parts
from .modeling_common import ModelingResult, require_editable, transforms


def _points(node):
    from maya.api import OpenMaya as om
    return om.MFnMesh(mesh_path(node)).getPoints(om.MSpace.kWorld)


def _set_points(node, moves):
    cmds = commands()
    for index, point in moves.items():
        cmds.xform(f'{node}.vtx[{index}]', worldSpace=True, translation=(point.x, point.y, point.z))


def edge_chains(node, edge_ids):
    """Split edges into connected chains: [(ordered vertex ids, closed)] (getEdgeGroup 446-498)."""
    from maya.api import OpenMaya as om
    fn = om.MFnMesh(mesh_path(node))
    links = {}
    for edge in edge_ids:
        a, b = fn.getEdgeVertices(edge)
        links.setdefault(a, []).append(b)
        links.setdefault(b, []).append(a)
    seen, chains = set(), []
    starts = [v for v, n in links.items() if len(n) == 1] + list(links)
    for start in starts:
        if start in seen:
            continue
        chain, previous, current = [start], None, start
        seen.add(start)
        while True:
            nxt = [v for v in links[current] if v != previous and v not in seen]
            if not nxt:
                break
            previous, current = current, nxt[0]
            chain.append(current)
            seen.add(current)
        closed = len(chain) > 2 and chain[0] in links[chain[-1]] and all(len(n) == 2 for n in
                                                                           (links[v] for v in chain))
        chains.append((chain, closed))
    return chains


def _resample(points, closed):
    """Even spacing along the polyline with fixed ends (spaceloop 1801-1857)."""
    loop = points + [points[0]] if closed else points
    lengths = [0.0]
    for a, b in zip(loop, loop[1:]):
        lengths.append(lengths[-1] + (b - a).length())
    total = lengths[-1]
    count = len(points) if closed else len(points) - 1
    result = []
    segment = 0
    for i in range(len(points)):
        target = total * i / count
        while segment < len(loop) - 2 and lengths[segment + 1] < target:
            segment += 1
        span = lengths[segment + 1] - lengths[segment]
        t = 0.0 if span == 0 else (target - lengths[segment]) / span
        result.append(loop[segment] + (loop[segment + 1] - loop[segment]) * t)
    return result


def _circle(points):
    """Best-fit plane circle with even angles, starting at the first vertex (circle 1886-1928)."""
    from maya.api import OpenMaya as om
    count = len(points)
    centre = om.MVector()
    for p in points:
        centre += om.MVector(p)
    centre /= count
    normal = om.MVector()
    for a, b in zip(points, points[1:] + points[:1]):
        normal += (om.MVector(a) - centre) ^ (om.MVector(b) - centre)
    if normal.length() < 1e-9:
        raise ValueError('环形边共线，无法排成圆。')
    normal.normalize()
    radius = sum((om.MVector(p) - centre).length() for p in points) / count
    first = om.MVector(points[0]) - centre
    first = (first - normal * (first * normal)).normal()
    second = normal ^ first
    return [om.MPoint(centre + (first * math.cos(2 * math.pi * i / count) +
                                second * math.sin(2 * math.pi * i / count)) * radius) for i in range(count)]


def shape_edge_loops(mode='space', iterations=1, nodes=None):
    """Space, straighten, circle, relax or flow edge loops; flatten or round face regions.

    space: spaceloop (1801-1857, even spacing via a linear rebuilt curve); straight:
    straightloop (1859-1884, project onto the end-to-end line); circle: circle (1886-1928);
    relax: relaxLoop (2025-2029, polyAverageVertex); flow: centerloop (2020-2023,
    polyEditEdgeFlow); planar: makePlanar (1994-2018, project face vertices onto the average
    face plane); disc: geoPoly (1930-1961, circle the region border and relax the inside).
    """
    from maya.api import OpenMaya as om
    cmds = commands()
    modes = ('space', 'straight', 'circle', 'relax', 'flow', 'planar', 'disc')
    if mode not in modes:
        raise ValueError('请选择边环整形方式。')
    if not 1 <= iterations <= 100:
        raise ValueError('迭代次数应在 1 到 100 之间。')
    parts = selection_parts(nodes)
    face_mode = mode in ('planar', 'disc')
    parts = {n: p for n, p in parts.items() if (p['f'] if face_mode else p['e'])}
    if not parts:
        raise ValueError('请选择面。' if face_mode else '请选择边。')
    require_editable(list(parts))
    result = ModelingResult()
    with atomic_undo_group('边环整形'):
        for node, part in parts.items():
            if mode == 'relax':
                cmds.polyAverageVertex(cmds.polyListComponentConversion([f'{node}.e[{e}]' for e in part['e']],
                                                                        toVertex=True), iterations=iterations,
                                       constructionHistory=False)
            elif mode == 'flow':
                cmds.polyEditEdgeFlow([f'{node}.e[{e}]' for e in part['e']], adjustEdgeFlow=1,
                                      constructionHistory=False)
            elif mode == 'planar':
                path = mesh_path(node)
                fn = om.MFnMesh(path)
                normal = om.MVector()
                for face in part['f']:
                    normal += fn.getPolygonNormal(face, om.MSpace.kWorld)
                if normal.length() < 1e-9:
                    raise ValueError('所选面的平均法线为零。')
                normal.normalize()
                ids = sorted({v for f in part['f'] for v in fn.getPolygonVertices(f)})
                points = _points(node)
                centre = om.MVector()
                for i in ids:
                    centre += om.MVector(points[i])
                centre /= len(ids)
                _set_points(node, {i: points[i] - normal * ((om.MVector(points[i]) - centre) * normal) for i in ids})
            elif mode == 'disc':
                faces = [f'{node}.f[{f}]' for f in part['f']]
                border = cmds.ls(cmds.polyListComponentConversion(faces, toEdge=True, border=True), flatten=True)
                ids = [int(e.rsplit('[', 1)[1][:-1]) for e in border]
                chains = [c for c, closed in edge_chains(node, ids) if closed]
                if not chains:
                    raise ValueError('所选面区域没有闭合边界。')
                points = _points(node)
                outer = set()
                for chain in chains:
                    _set_points(node, dict(zip(chain, _circle([points[i] for i in chain]))))
                    outer.update(chain)
                inner = {int(v.rsplit('[', 1)[1][:-1]) for v in cmds.ls(cmds.polyListComponentConversion(
                    faces, toVertex=True), flatten=True)} - outer
                if inner:
                    cmds.polyAverageVertex([f'{node}.vtx[{i}]' for i in inner], iterations=5 * iterations,
                                           constructionHistory=False)
            else:
                points = _points(node)
                for chain, closed in edge_chains(node, part['e']):
                    current = [points[i] for i in chain]
                    if mode == 'space' and len(chain) >= 3:
                        _set_points(node, dict(zip(chain, _resample(current, closed))))
                    elif mode == 'straight' and not closed and len(chain) >= 3:
                        first, last = om.MVector(current[0]), om.MVector(current[-1])
                        direction = (last - first).normal()
                        _set_points(node, {i: om.MPoint(first + direction * ((om.MVector(p) - first) * direction))
                                           for i, p in zip(chain[1:-1], current[1:-1])})
                    elif mode == 'circle' and closed and len(chain) >= 3:
                        _set_points(node, dict(zip(chain, _circle(current))))
                    else:
                        result.skipped[f'{node}:{chain[0]}'] = '边链不符合该方式（直线需开放边链，圆需闭合环）。'
                        continue
            result.changed.append(node)
    result.message = f'已整形 {len(result.changed)} 个模型的边。'
    return result


def _line_meet(p1, d1, p2, d2):
    """Midpoint of the closest points of two 3D lines (plane intersection in bevelModifier)."""
    w = p1 - p2
    a, b, c, d, e = d1 * d1, d1 * d2, d2 * d2, d1 * w, d2 * w
    denom = a * c - b * b
    if abs(denom) < 1e-12:
        return None
    s, t = (b * e - c * d) / denom, (a * e - b * d) / denom
    return (p1 + d1 * s + p2 + d2 * t) * .5


def adjust_bevel_profile(amount=0.1, nodes=None):
    """Push the inner vertices of bevel profile edge chains away from or towards the corner.

    bevelModifier (1250-1336): for each chain of >= 3 edges the ends stay fixed, the corner is
    where the first and last segments meet, and inner vertices move to
    (1 - k) * corner + k * vertex with k = 1 + amount (positive = rounder, negative = sharper).
    """
    from maya.api import OpenMaya as om
    if not -1 <= amount <= 1:
        raise ValueError('调整量应在 -1 到 1 之间。')
    parts = {n: p for n, p in selection_parts(nodes).items() if p['e']}
    if not parts:
        raise ValueError('请选择倒角剖面上的边（每条边链至少 3 条边）。')
    require_editable(list(parts))
    result = ModelingResult()
    work = []
    for node, part in parts.items():
        points = _points(node)
        moves = {}
        for chain, closed in edge_chains(node, part['e']):
            if closed or len(chain) < 4:
                continue
            ends = [om.MVector(points[chain[0]]), om.MVector(points[chain[-1]])]
            inner = [om.MVector(points[chain[1]]), om.MVector(points[chain[-2]])]
            corner = _line_meet(ends[0], inner[0] - ends[0], ends[1], inner[1] - ends[1])
            if corner is None:
                continue
            k = 1 + amount
            for index in chain[1:-1]:
                moves[index] = om.MPoint(corner * (1 - k) + om.MVector(points[index]) * k)
        if moves:
            work.append((node, moves))
    if not work:
        raise ValueError('没有至少 3 条边且两端不平行的开放边链。')
    with atomic_undo_group('调整倒角剖面'):
        for node, moves in work:
            _set_points(node, moves)
            result.changed.append(node)
    result.message = f'已调整 {sum(len(m) for _, m in work)} 个顶点。'
    return result


def _new_edges(node, before_vertices):
    cmds = commands()
    after = cmds.polyEvaluate(node, vertex=True)
    if after <= before_vertices:
        return []
    return cmds.ls(cmds.polyListComponentConversion(f'{node}.vtx[{before_vertices}:{after - 1}]', toEdge=True,
                                                    internal=True), flatten=True, long=True)


def smart_connect(edge_flow=False, soft=True, nodes=None):
    """Context connect (UniConnector 952-1027, softEdgeConnect 1338-1353, flowConnect 1721-1735).

    vertices: connect them; one inner edge: split it in two; two border edges: append a face;
    a whole border loop: close it; other border edges: bridge; other edges: connect across
    (optionally with edge flow); faces: extrude in place. New inner edges are softened.
    """
    cmds = commands()
    parts = selection_parts(nodes)
    parts = {n: p for n, p in parts.items() if p['vtx'] or p['e'] or p['f']}
    if len(parts) != 1:
        raise ValueError('请在一个模型上选择顶点、边或面。')
    node, part = next(iter(parts.items()))
    require_editable([node])
    result = ModelingResult()
    with atomic_undo_group('智能连接'):
        vertices = cmds.polyEvaluate(node, vertex=True)
        if part['f']:
            faces = [f'{node}.f[{f}]' for f in part['f']]
            cmds.polyExtrudeFacet(faces, keepFacesTogether=True, constructionHistory=False)
            cmds.select(faces)
            action = 'extrude'
        elif part['vtx']:
            if len(part['vtx']) < 2:
                raise ValueError('至少选择两个顶点。')
            edges_before = cmds.polyEvaluate(node, edge=True)
            cmds.polyConnectComponents([f'{node}.vtx[{v}]' for v in part['vtx']], constructionHistory=False)
            created = [f'{node}.e[{i}]' for i in range(edges_before, cmds.polyEvaluate(node, edge=True))]
            if not created:
                raise ValueError('所选顶点不在同一个面上，无法连接。')
            if soft:
                cmds.polySoftEdge(created, angle=180, constructionHistory=False)
            cmds.select(created)
            action = 'connect_vertices'
        else:
            edges = sorted(part['e'])
            names = [f'{node}.e[{e}]' for e in edges]
            borders = [e for e in edges if len(cmds.ls(cmds.polyListComponentConversion(f'{node}.e[{e}]',
                                                                                         toFace=True),
                                                       flatten=True)) == 1]
            if len(edges) == 1 and not borders:
                cmds.polySubdivideEdge(names, divisions=1, constructionHistory=False)
                action = 'split_edge'
            elif len(edges) == 2 and len(borders) == 2:
                cmds.polyAppend(node, appendEdge=edges, constructionHistory=False)
                action = 'append'
            elif borders and len(borders) == len(edges):
                chains = edge_chains(node, edges)
                if len(chains) == 1 and chains[0][1]:
                    cmds.polyCloseBorder(names, constructionHistory=False)
                    action = 'close'
                else:
                    cmds.polyBridgeEdge(names, divisions=0, constructionHistory=False)
                    action = 'bridge'
            else:
                cmds.polyConnectComponents(names, insertWithEdgeFlow=edge_flow, constructionHistory=False)
                created = _new_edges(node, vertices)
                if soft and created:
                    cmds.polySoftEdge(created, angle=180, constructionHistory=False)
                if created:
                    cmds.select(created)
                action = 'connect_edges'
        result.changed.append(node)
        result.details.append({'mesh': node, 'action': action})
    result.message = f'智能连接完成：{action}。'
    return result


def smart_remove(nodes=None):
    """Context remove (UniRemover 1029-1069).

    one vertex: delete it; several: merge to their centre; one edge: collapse; edges forming
    whole loops: delete edges with their vertices, otherwise collapse; faces: merge to centre.
    """
    from maya.api import OpenMaya as om
    cmds = commands()
    parts = {n: p for n, p in selection_parts(nodes).items() if p['vtx'] or p['e'] or p['f']}
    if len(parts) != 1:
        raise ValueError('请在一个模型上选择顶点、边或面。')
    node, part = next(iter(parts.items()))
    require_editable([node])
    result = ModelingResult()
    with atomic_undo_group('智能删除'):
        if part['vtx'] and len(part['vtx']) == 1:
            cmds.polyDelVertex(f'{node}.vtx[{next(iter(part["vtx"]))}]', constructionHistory=False)
            action = 'delete_vertex'
        elif part['vtx'] or part['f']:
            names = ([f'{node}.vtx[{v}]' for v in part['vtx']] if part['vtx'] else
                     cmds.ls(cmds.polyListComponentConversion([f'{node}.f[{f}]' for f in part['f']],
                                                              toVertex=True), flatten=True))
            points = [om.MVector(*cmds.xform(v, query=True, worldSpace=True, translation=True)) for v in names]
            centre = sum(points, om.MVector()) / len(points)
            spread = max((p - centre).length() for p in points)
            cmds.xform(names, worldSpace=True, translation=(centre.x, centre.y, centre.z))
            cmds.polyMergeVertex(names, distance=max(spread, 1e-4) * 1e-3 + 1e-6, constructionHistory=False)
            action = 'merge_center'
        else:
            edges = sorted(part['e'])
            names = [f'{node}.e[{e}]' for e in edges]
            loops = set()
            for e in edges:
                loops.update(int(x) for x in cmds.polySelect(node, edgeLoop=e, noSelection=True) or [])
            if len(edges) > 1 and loops <= set(edges):
                cmds.polyDelEdge(names, cleanVertices=True, constructionHistory=False)
                action = 'delete_edges'
            else:
                cmds.polyCollapseEdge(names, constructionHistory=False)
                action = 'collapse'
        cmds.select(clear=True)
        result.changed.append(node)
        result.details.append({'mesh': node, 'action': action})
    result.message = f'智能删除完成：{action}。'
    return result


def combine_detach(mode='combine', nodes=None):
    """Combine keeping the first object's name, parent and pivot, or detach faces to a new object.

    CombineClean (884-910): polyUnite, rename to the first mesh, restore its rotate pivot and
    parent, delete history. detatchClean (912-950): duplicate, keep only the selected faces on
    the copy and delete them from the original, centre the copy's pivot.
    """
    cmds = commands()
    if mode not in ('combine', 'detach'):
        raise ValueError('请选择合并或分离。')
    result = ModelingResult()
    if mode == 'combine':
        items = transforms(nodes, 'mesh', '请至少选择两个模型。')
        if len(items) < 2:
            raise ValueError('请至少选择两个模型。')
        require_editable(items)
        first = items[0]
        name = first.rsplit('|', 1)[-1]
        parent = cmds.listRelatives(first, parent=True, fullPath=True)
        pivot = cmds.xform(first, query=True, worldSpace=True, rotatePivot=True)
        with atomic_undo_group('干净合并'):
            parent_id = commands().ls(parent[0], uuid=True)[0] if parent else None
            if parent:
                items[0] = cmds.ls(cmds.parent(first, world=True)[0], long=True)[0]
            merged = cmds.polyUnite(items, constructionHistory=False, mergeUVSets=1)[0]
            for leftover in items:
                if cmds.objExists(leftover):
                    cmds.delete(leftover)
            merged = cmds.rename(merged, name)
            if parent_id and cmds.ls(parent_id):
                merged = cmds.parent(merged, cmds.ls(parent_id, long=True)[0])[0]
            merged = cmds.ls(merged, long=True)[0]
            cmds.xform(merged, worldSpace=True, pivots=pivot)
            cmds.delete(merged, constructionHistory=True)
            result.changed.append(merged)
        result.message = f'已合并为 {name}。'
        return result
    parts = {n: p for n, p in selection_parts(nodes).items() if p['f']}
    if len(parts) != 1:
        raise ValueError('请在一个模型上选择要分离的面。')
    node, part = next(iter(parts.items()))
    total = cmds.polyEvaluate(node, face=True)
    if len(part['f']) >= total:
        raise ValueError('不能分离模型的全部面。')
    require_editable([node])
    with atomic_undo_group('分离面为新物体'):
        copy = cmds.ls(cmds.duplicate(node, returnRootsOnly=True)[0], long=True)[0]
        keep = part['f']
        cmds.delete([f'{copy}.f[{f}]' for f in range(total) if f not in keep])
        cmds.delete([f'{node}.f[{f}]' for f in sorted(keep)])
        cmds.xform(copy, centerPivots=True)
        cmds.select(copy)
        result.changed = [node, copy]
    result.message = '已分离为新物体。'
    return result


def quick_pivot(mode='bottom', nodes=None):
    """Pivot helpers (basepivot 1071-1076, worldPivot 1078-1080, UnFreezeTranslate 1082-1100,
    moveToOrigin 1102-1107).

    bottom: pivot to the bbox bottom centre; world: pivot to the world origin; origin: move the
    object so its pivot is at the origin; unfreeze: freeze translate, then give the object a
    translate equal to its pivot position with the pivot at the local origin.
    """
    cmds = commands()
    if mode not in ('bottom', 'world', 'origin', 'unfreeze'):
        raise ValueError('请选择枢轴操作。')
    items = transforms(nodes, None, '请选择物体。')
    require_editable(items)
    result = ModelingResult()
    with atomic_undo_group('快速枢轴'):
        for node in items:
            if mode == 'bottom':
                box = cmds.exactWorldBoundingBox(node, calculateExactly=True)
                cmds.xform(node, worldSpace=True, pivots=((box[0] + box[3]) * .5, box[1], (box[2] + box[5]) * .5))
            elif mode == 'world':
                cmds.xform(node, worldSpace=True, pivots=(0, 0, 0))
            elif mode == 'origin':
                cmds.move(0, 0, 0, node, rotatePivotRelative=True, worldSpace=True, absolute=True)
            else:
                cmds.makeIdentity(node, apply=True, translate=True)
                pivot = cmds.xform(node, query=True, worldSpace=True, rotatePivot=True)
                cmds.move(0, 0, 0, node, rotatePivotRelative=True, worldSpace=True, absolute=True)
                cmds.makeIdentity(node, apply=True, translate=True)
                cmds.xform(node, worldSpace=True, translation=pivot)
            result.changed.append(node)
    result.message = f'已处理 {len(result.changed)} 个物体的枢轴。'
    return result
