"""Mesh component selection and small modeling operations.

Sources (read only):
- 找三角面大法.mel L4-22 (faces with fewer than four vertices), 找边缘线大法.mel L4-15
  (polySelectConstraint border edges) and SelectBadGeo.py (Erik Lehmann, MIT License,
  Copyright (c) 2017 Erik Lehmann) L82-212: triangles, quads, N-gons, concave, lamina, holed and
  non-manifold components. Re-implemented with OpenMaya iterators instead of the global
  polySelectConstraint state.
- 隔行选线大法.mel L13-33 (every other edge across the ring, then contiguous loops) and
  EL_NthEdge.py (Erik Lehmann, 2019) L85-95 (polySelectEdgesEveryN loop/ring/border).
- 反向smooth模型.py L8-27: delete every other edge loop to undo one smooth level.
- arcEdgeLoop.py (Joe Wu, im3djoe.com, 2020) L47-127: three-point circular arc for an open edge
  loop, even or proportional spacing; L105-127 Bezier control curve + wire deformer, L39-45 Done.
- 线生成poly大法.mel L2-49: circle profile extruded along curves/edges and tessellated, with
  radius and angle attributes driving the profile.
- 贴图自动刷新开关.mel L1-13: renderThumbnailUpdate toggle.
"""
import math
from dataclasses import dataclass, field

from ..host.scene import commands, resolve_nodes, node_edit_reason, atomic_undo_group
from .uv_tools import _mesh_transforms, _shape, _ranges

KINDS = {'triangles': '三角面', 'quads': '四边面', 'ngons': '多边面', 'concave': '凹面', 'holed': '带洞面',
         'lamina': '重叠面（Lamina）', 'nonmanifold': '非流形', 'border': '边界边'}


@dataclass
class MeshResult:
    changed: list = field(default_factory=list)
    details: list = field(default_factory=list)
    skipped: dict = field(default_factory=dict)
    message: str = ''


def _dag(shape):
    from maya.api import OpenMaya as om
    selection = om.MSelectionList()
    selection.add(shape)
    return selection.getDagPath(0)


def _find(transform, kind):
    """Return {'f'|'e'|'vtx': [indices]} for one mesh."""
    from maya.api import OpenMaya as om
    cmds = commands()
    shape = _shape(transform)
    if kind in ('triangles', 'quads', 'ngons', 'concave', 'holed', 'lamina'):
        faces, seen = [], {}
        it = om.MItMeshPolygon(_dag(shape))
        while not it.isDone():
            count = it.polygonVertexCount()
            index = it.index()
            if kind == 'triangles' and count < 4 or kind == 'quads' and count == 4 or kind == 'ngons' and count > 4 \
                    or kind == 'concave' and not it.isConvex() or kind == 'holed' and it.isHoled():
                faces.append(index)
            elif kind == 'lamina':
                key = frozenset(it.getVertices())
                if key in seen:
                    faces += [seen[key], index]
                seen.setdefault(key, index)
            it.next()
        return {'f': sorted(set(faces))}
    if kind == 'border':
        edges = []
        it = om.MItMeshEdge(_dag(shape))
        while not it.isDone():
            if it.onBoundary():
                edges.append(it.index())
            it.next()
        return {'e': edges}
    # nonmanifold：边连接两个以上的面；顶点使用 Maya 自身判断（SelectBadGeo L200）。
    edges = []
    it = om.MItMeshEdge(_dag(shape))
    while not it.isDone():
        if it.numConnectedFaces() > 2:
            edges.append(it.index())
        it.next()
    vertices = [int(v.rsplit('[', 1)[1][:-1]) for v in cmds.ls(cmds.polyInfo(shape, nonManifoldVertices=True) or [], flatten=True)]
    return {'e': edges, 'vtx': sorted(set(vertices))}


def select_mesh_components(nodes=None, kind='triangles'):
    """Select faces or edges of the given type on the selected meshes and group hierarchies."""
    cmds = commands()
    if kind not in KINDS:
        raise ValueError('请选择有效的检查类型。')
    meshes = _mesh_transforms(nodes, hierarchy=True)
    if not meshes:
        raise ValueError('请选择多边形模型。')
    result, components = MeshResult(), []
    for transform in meshes:
        found = _find(transform, kind)
        count = 0
        for prefix, indices in found.items():
            components += [f'{transform}.{prefix}[{a}:{b}]' for a, b in _ranges(indices)]
            count += len(indices)
        if count:
            result.changed.append(transform)
        result.details.append({'mesh': transform, 'count': count})
    with atomic_undo_group('选择模型组件', restore_selection=False):
        cmds.select(components, replace=True) if components else cmds.select(clear=True)
    total = sum(d['count'] for d in result.details)
    result.message = f'找到 {total} 个{KINDS[kind]}组件。' if total else f'没有{KINDS[kind]}。'
    return result


def _selected_edges():
    cmds = commands()
    edges = cmds.filterExpand(cmds.ls(selection=True, long=True), selectionMask=32, expand=True, fullPath=True) or []
    grouped = {}
    for edge in edges:
        node, index = edge.rsplit('.e[', 1)
        grouped.setdefault(node, []).append(int(index[:-1]))
    return grouped


def select_every_nth_edge(mode='loop', step=2, nodes=None):
    """Select every Nth edge along a loop, ring or border, or every Nth full loop across a ring."""
    cmds = commands()
    if mode not in ('loop', 'ring', 'border', 'ring_loops'):
        raise ValueError('请选择有效的选择方式。')
    if type(step) is not int or not 1 <= step <= 999:
        raise ValueError('间隔应为 1–999 的整数。')
    grouped = _selected_edges()
    if not grouped:
        raise ValueError('请先选择一条或多条边。')
    flag = {'loop': 'edgeLoop', 'ring': 'edgeRing', 'border': 'edgeBorder', 'ring_loops': 'edgeRing'}[mode]
    components, result = [], MeshResult()
    for node, indices in grouped.items():
        edges = cmds.polySelect(node, noSelection=True, everyN=step, **{flag: indices}) or []
        if mode == 'ring_loops':
            # 隔行选线 L21-31：环形方向隔 N 取一条，再扩展为整条循环边。
            edges = cmds.polySelect(node, noSelection=True, edgeLoop=edges) or []
        components += [f'{node}.e[{a}:{b}]' for a, b in _ranges(set(edges))]
        result.changed.append(cmds.listRelatives(node, parent=True, fullPath=True)[0] if cmds.nodeType(node) == 'mesh' else node)
        result.details.append({'mesh': node, 'edges': len(set(edges))})
    with atomic_undo_group('间隔选择边', restore_selection=False):
        cmds.select(components, replace=True)
    result.message = f'已选择 {sum(d["edges"] for d in result.details)} 条边。'
    return result


def _unsmooth_edges(transform, flip):
    """Edges between edge-points and face-points of a mesh subdivided once (原 L11-25 的拓扑推导)."""
    from maya.api import OpenMaya as om
    mesh = om.MFnMesh(_dag(_shape(transform)))
    faces = [list(mesh.getPolygonVertices(f)) for f in range(mesh.numPolygons)]
    if any(len(f) != 4 for f in faces):
        raise ValueError(f'{transform} 含有非四边面，不是一次细分得到的拓扑。')
    neighbours = {}
    for face in faces:
        for i in range(4):
            neighbours.setdefault(face[i], set()).update((face[i - 1], face[(i + 1) % 4]))

    def two_colour(adjacency, seed):
        colour = {seed: 0}
        stack = [seed]
        while stack:
            v = stack.pop()
            for n in adjacency.get(v, ()):
                if n not in colour:
                    colour[n] = 1 - colour[v]
                    stack.append(n)
                elif colour[n] == colour[v]:
                    return None
        return colour

    colour = two_colour(neighbours, 0)
    if colour is None or len(colour) != mesh.numVertices:
        raise ValueError(f'{transform} 的顶点无法分成原始点和边点，请确认模型是单个连续的细分网格。')
    corner = {v for v, c in colour.items() if c == 0}  # 原始点与面中心点；边点为另一组
    diagonal = {}
    for face in faces:
        a, b = (face[0], face[2]) if face[0] in corner else (face[1], face[3])
        diagonal.setdefault(a, set()).add(b)
        diagonal.setdefault(b, set()).add(a)
    split = two_colour(diagonal, 0)
    if split is None or len(split) != len(corner):
        raise ValueError(f'{transform} 无法区分原始点和面中心点。')
    centres = {v for v, c in split.items() if c == (0 if flip else 1)}
    edges = []
    it = om.MItMeshEdge(_dag(_shape(transform)))
    while not it.isDone():
        if it.vertexId(0) in centres or it.vertexId(1) in centres:
            edges.append(it.index())
        it.next()
    return edges, len(corner) - len(centres)


def unsmooth_mesh(nodes=None, flip=False):
    """Remove one level of smooth subdivision by deleting the face-centre edge loops."""
    cmds = commands()
    meshes = _mesh_transforms(nodes)
    if not meshes:
        raise ValueError('请选择多边形模型。')
    plans = []
    for transform in meshes:
        for node in (transform, _shape(transform)):
            if node_edit_reason(node):
                raise ValueError(f'{node}：{node_edit_reason(node)}')
        plans.append((transform, *_unsmooth_edges(transform, flip)))
    result = MeshResult()
    with atomic_undo_group('反向平滑'):
        for transform, edges, expected in plans:
            cmds.polyDelEdge([f'{transform}.e[{a}:{b}]' for a, b in _ranges(edges)], cleanVertices=True)
            count = cmds.polyEvaluate(transform, vertex=True)
            if count != expected:
                raise RuntimeError(f'{transform} 反向平滑后顶点数为 {count}，预期 {expected}；已撤销。可尝试勾选“交换原始点”。')
            result.changed.append(transform)
            result.details.append({'mesh': transform, 'vertices': count, 'faces': cmds.polyEvaluate(transform, face=True)})
    result.message = f'已反向平滑 {len(result.changed)} 个模型。'
    return result


def _ordered_chain(node, edges):
    cmds = commands()
    links = {}
    for edge in edges:
        a, b = (int(x) for x in cmds.polyInfo(f'{node}.e[{edge}]', edgeToVertex=True)[0].split(':')[1].split()[:2])
        links.setdefault(a, []).append(b)
        links.setdefault(b, []).append(a)
    ends = [v for v, n in links.items() if len(n) == 1]
    if len(ends) != 2 or any(len(n) > 2 for n in links.values()):
        raise ValueError('请选择一段连续、不闭合的边。')
    chain = [ends[0]]
    while len(chain) < len(links):
        chain.append(next(n for n in links[chain[-1]] if n not in chain[-2:-1]))
    return chain


def _arc_points(p1, p2, p3, fractions):
    """Points on the circle through p1, p2, p3 from p1 to p3 at angle fractions."""
    sub = lambda a, b: [a[i] - b[i] for i in range(3)]
    dot = lambda a, b: sum(a[i] * b[i] for i in range(3))
    cross = lambda a, b: [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
    a, b = sub(p1, p3), sub(p2, p3)
    axb = cross(a, b)
    denominator = 2 * dot(axb, axb)
    if denominator < 1e-12:
        return [[p1[i] + (p3[i] - p1[i]) * t for i in range(3)] for t in fractions]  # 三点共线时排成直线
    centre = [p3[i] + cross([dot(a, a) * b[k] - dot(b, b) * a[k] for k in range(3)], axb)[i] / denominator for i in range(3)]
    u = sub(p1, centre)
    radius = math.sqrt(dot(u, u))
    u = [x / radius for x in u]
    normal = [x / math.sqrt(dot(axb, axb)) for x in axb]

    def angle(p, w):
        d = sub(p, centre)
        return math.atan2(dot(d, w), dot(d, u)) % (2 * math.pi)

    w = cross(normal, u)
    if angle(p2, w) > angle(p3, w):
        w = [-x for x in w]  # 让圆弧从起点经过中点到达终点
    total = angle(p3, w)
    return [[centre[i] + radius * (math.cos(total * t) * u[i] + math.sin(total * t) * w[i]) for i in range(3)] for t in fractions]


def _arc_chain():
    """The single open edge chain of the selection: (transform, edge indices, ordered vertices)."""
    cmds = commands()
    grouped = _selected_edges()
    if len(grouped) != 1:
        raise ValueError('请在一个模型上选择一段连续的边。')
    node, edges = next(iter(grouped.items()))
    transform = cmds.listRelatives(node, parent=True, fullPath=True)[0] if cmds.nodeType(node) == 'mesh' else node
    for item in (transform, _shape(transform)):
        if node_edit_reason(item):
            raise ValueError(f'{item}：{node_edit_reason(item)}')
    chain = _ordered_chain(transform, edges)
    if len(chain) < 3:
        raise ValueError('至少需要两条边。')
    return transform, edges, chain


def _arc_move(transform, chain, even):
    cmds = commands()
    points = [cmds.pointPosition(f'{transform}.vtx[{v}]', world=True) for v in chain]
    lengths = [math.dist(points[i], points[i + 1]) for i in range(len(points) - 1)]
    total = sum(lengths)
    if even:
        fractions = [i / (len(points) - 1) for i in range(len(points))]
    else:
        fractions, run = [0.0], 0.0
        for length in lengths:
            run += length
            fractions.append(run / total)
    targets = _arc_points(points[0], points[len(points) // 2], points[-1], fractions)
    for vertex, target in zip(chain[1:-1], targets[1:-1]):
        cmds.move(*target, f'{transform}.vtx[{vertex}]', absolute=True, worldSpace=True)


def arc_edge_loop(even=True, nodes=None):
    """Move an open edge chain onto the arc through its two ends and middle vertex."""
    transform, _, chain = _arc_chain()
    with atomic_undo_group('排列为圆弧'):
        _arc_move(transform, chain, even)
    return MeshResult(changed=[transform], details=[{'mesh': transform, 'vertices': len(chain)}],
                      message=f'已将 {len(chain)} 个顶点排列到圆弧上。')


ARC_WIRE_ATTR = 'ubikArcWire'


def arc_edge_wire(control_points=3, dropoff=1.0, arc=True, even=True, nodes=None):
    """Bezier control curve on an open edge chain driving the mesh through a wire deformer.

    arcEdgeLoop.py L105-127: after the arc step, polyToCurve on the edges, rebuildCurve with
    (control points - 1) spans, nurbsCurveToBezier, wire deformer on the mesh (crossing effect 0,
    local influence 0, dropoff distance from the DropOff slider), then the inner Bezier anchors
    are selected for moving. arc=False skips the arc step (L56-104). The dropoff can be changed
    later on the wire node's dropoffDistance[0]. Finish with arc_edge_wire_finish.
    """
    cmds = commands()
    if type(control_points) is not int or not 2 <= control_points <= 5:
        raise ValueError('控制点数应为 2–5。')
    if not dropoff > 0:
        raise ValueError('衰减距离应大于 0。')
    transform, edges, chain = _arc_chain()
    if cmds.ls(cmds.listHistory(transform, pruneDagObjects=True) or [], type='wire'):
        for wire in cmds.ls(cmds.listHistory(transform, pruneDagObjects=True), type='wire'):
            if cmds.attributeQuery(ARC_WIRE_ATTR, node=wire, exists=True):
                raise ValueError('该模型已有圆弧控制曲线；请先执行“完成圆弧控制曲线”。')
    name = transform.rsplit('|', 1)[-1]
    with atomic_undo_group('圆弧控制曲线', restore_selection=False):
        if arc:
            _arc_move(transform, chain, even)
        cmds.select([f'{transform}.e[{i}]' for i in edges], replace=True)
        curve = cmds.polyToCurve(form=0, degree=3, conformToSmoothMeshPreview=False)[0]
        curve = cmds.ls(curve, long=True)[0]
        cmds.delete(curve, constructionHistory=True)
        # polyToCurve 的方向与顶点链无关；统一成从链起点出发。
        start = cmds.pointPosition(curve + '.cv[0]', world=True)
        if math.dist(start, cmds.pointPosition(f'{transform}.vtx[{chain[-1]}]', world=True)) < \
                math.dist(start, cmds.pointPosition(f'{transform}.vtx[{chain[0]}]', world=True)):
            cmds.reverseCurve(curve, constructionHistory=False, replaceOriginal=True)
        cmds.rebuildCurve(curve, constructionHistory=False, replaceOriginal=True, rebuildType=0, endKnots=1,
                          keepRange=0, keepControlPoints=False, keepEndPoints=True, keepTangents=False,
                          spans=control_points - 1, degree=3, tolerance=0.01)
        uuid = cmds.ls(curve, uuid=True)[0]
        cmds.select(curve, replace=True)
        cmds.nurbsCurveToBezier()
        curve = cmds.ls(uuid, long=True)[0]
        cmds.delete(curve, constructionHistory=True)
        curve = cmds.rename(curve, name + '_arcCurve')
        curve = cmds.ls(uuid, long=True)[0]
        wire = cmds.wire(transform, groupWithBase=False, envelope=1, crossingEffect=0, localInfluence=0,
                         dropoffDistance=(0, dropoff), wire=curve, name=name + '_arcWire')[0]
        cmds.addAttr(wire, longName=ARC_WIRE_ATTR, attributeType='bool', defaultValue=True)
        cmds.addAttr(curve, longName=ARC_WIRE_ATTR, attributeType='bool', defaultValue=True)
        shape = cmds.listRelatives(curve, shapes=True, fullPath=True)[0]
        count = cmds.getAttr(shape + '.spans') + cmds.getAttr(shape + '.degree')
        anchors = [f'{curve}.cv[{i}]' for i in range(3, count - 1, 3)] or [f'{curve}.cv[1]', f'{curve}.cv[2]']
        cmds.select(anchors, replace=True)
    return MeshResult(changed=[transform, curve], details=[{'mesh': transform, 'curve': curve, 'wire': wire}],
                      message=f'已创建圆弧控制曲线 {curve.rsplit("|", 1)[-1]}；移动所选控制点调整边，完成后执行“完成圆弧控制曲线”。')


def arc_edge_wire_finish(nodes=None):
    """Bake the wire result and delete the control curve (arcEdgeLoop.py arcDone, L39-45).

    The original deletes the construction history of the deformed mesh and the arcCurve*
    nodes. Select the control curve or the mesh; with nothing selected every arc wire in the
    scene is finished. Like the original, all history of the mesh is deleted.
    """
    cmds = commands()
    wires = [w for w in cmds.ls(type='wire', long=True) if cmds.attributeQuery(ARC_WIRE_ATTR, node=w, exists=True)]
    picked = cmds.ls(selection=True, long=True, objectsOnly=True) if nodes is None else cmds.ls(nodes, long=True, objectsOnly=True)
    if picked:
        related = set()
        for node in picked:
            if cmds.nodeType(node) in ('mesh', 'nurbsCurve', 'bezierCurve'):
                node = cmds.listRelatives(node, parent=True, fullPath=True)[0]
            related |= set(cmds.listHistory(node, pruneDagObjects=True) or [])
            for shape in cmds.listRelatives(node, shapes=True, fullPath=True) or []:
                related |= set(cmds.listConnections(shape, source=False, destination=True, type='wire') or [])
        wires = [w for w in wires if w in related]
    if not wires:
        raise ValueError('没有找到圆弧控制曲线；请选择控制曲线或被控制的模型。')
    result = MeshResult()
    with atomic_undo_group('完成圆弧控制曲线', restore_selection=False):
        meshes, curves = [], []
        for wire in wires:
            geometry = cmds.deformer(wire, query=True, geometry=True) or []
            meshes += [cmds.listRelatives(g, parent=True, fullPath=True)[0] for g in cmds.ls(geometry, long=True)]
            curves += cmds.listConnections(wire + '.deformedWire', source=True, destination=False) or []
            curves += cmds.listConnections(wire + '.baseWire', source=True, destination=False) or []
        curve_ids = [cmds.ls(c, uuid=True)[0] for c in dict.fromkeys(cmds.ls(curves, long=True))]
        meshes = list(dict.fromkeys(meshes))
        cmds.delete(meshes, constructionHistory=True)
        leftovers = [p for p in (cmds.ls(i, long=True) for i in curve_ids) if p]
        if leftovers:
            cmds.delete([p[0] for p in leftovers])
        cmds.select(meshes, replace=True)
        result.changed = meshes
    result.message = f'已完成 {len(wires)} 条圆弧控制曲线，删除了 {len(meshes)} 个模型的历史。'
    return result


def curve_to_tube(nodes=None, radius=0.1, sections=8):
    """Create polygon tubes along selected curves or a mesh edge selection."""
    cmds = commands()
    if not radius > 0 or type(sections) is not int or not 3 <= sections <= 64:
        raise ValueError('半径应大于 0，截面段数为 3–64。')
    edges = _selected_edges() if nodes is None else {}
    curves = []
    if not edges:
        for node in resolve_nodes(nodes):
            shapes = [node] if cmds.nodeType(node) == 'nurbsCurve' else cmds.listRelatives(node, shapes=True, type='nurbsCurve', noIntermediate=True, fullPath=True) or []
            if not shapes:
                raise ValueError(f'{node} 不是曲线；请选择曲线或模型的边。')
            curves.append(cmds.listRelatives(shapes[0], parent=True, fullPath=True)[0])
    result = MeshResult()
    with atomic_undo_group('曲线生成管道'):
        for node, indices in edges.items():
            # 原 L7：边先转成一次线性曲线。
            curve = cmds.polyToCurve(cmds.ls([f'{node}.e[{i}]' for i in indices], long=True), form=2, degree=1, constructionHistory=False)[0]
            curves.append(cmds.ls(curve, long=True)[0])
        for curve in curves:
            name = curve.rsplit('|', 1)[-1]
            circle = cmds.circle(center=(0, 0, 0), normal=(0, 1, 0), radius=1, degree=3, sections=sections,
                                 constructionHistory=True, name=name + '_profile')[0]
            surface = cmds.extrude(circle, curve, constructionHistory=True, range=False, polygon=0, extrudeType=2,
                                   useComponentPivot=1, fixedPath=1, useProfileNormal=1, rotation=0, scale=1,
                                   reverseSurfaceIfPathReversed=1, name=name + '_tubeSurface')[0]
            # 原 L22 为整面 U5/V2 条等参线，折角处过粗；这里改为每个曲面段一条，其余参数同原工具。
            poly = cmds.nurbsToPoly(surface, matchNormalDir=1, constructionHistory=True, format=2, polygonType=1,
                                    polygonCount=200, chordHeightRatio=0.9, fractionalTolerance=0.01,
                                    minEdgeLength=0.001, delta=0.1, uType=3, uNumber=1, vType=3, vNumber=1,
                                    useChordHeight=0, useChordHeightRatio=0, chordHeight=0.2, edgeSwap=0,
                                    matchRenderTessellation=0, useSurfaceShader=1,
                                    name=name + '_tube')[0]
            uuid = cmds.ls(poly, uuid=True)[0]
            cmds.setAttr(surface + '.visibility', 0)
            cmds.setAttr(circle + '.visibility', 0)
            # 原 L29-44：半径与截面角度属性驱动截面圆。
            cmds.addAttr(poly, longName='tubeRadius', attributeType='double', minValue=0, defaultValue=radius, keyable=True)
            cmds.addAttr(poly, longName='profileAngle', attributeType='double', defaultValue=0, keyable=True)
            for axis in 'XYZ':
                cmds.connectAttr(poly + '.tubeRadius', circle + '.scale' + axis)
            cmds.connectAttr(poly + '.profileAngle', circle + '.rotateY')
            path = cmds.ls(uuid, long=True)[0]
            result.changed.append(path)
            result.details.append({'tube': path, 'curve': curve.rsplit('|', 1)[-1]})
        cmds.select(result.changed, replace=True)
    result.message = f'已生成 {len(result.changed)} 个管道模型；在模型上调整 tubeRadius 与 profileAngle。'
    return result


def texture_thumbnail_update(mode='toggle', nodes=None):
    """Toggle or set automatic texture thumbnail refresh (renderThumbnailUpdate)."""
    cmds = commands()
    if mode not in ('toggle', 'on', 'off'):
        raise ValueError('请选择切换、开启或关闭。')
    current = bool(cmds.renderThumbnailUpdate(query=True))
    state = (not current) if mode == 'toggle' else mode == 'on'
    cmds.renderThumbnailUpdate(state)
    return MeshResult(details=[{'setting': '贴图自动刷新', 'state': '开启' if state else '关闭'}],
                      message='贴图自动刷新已开启。' if state else '贴图自动刷新已关闭。')
