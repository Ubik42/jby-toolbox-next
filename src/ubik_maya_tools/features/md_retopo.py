"""Manual Marvelous Designer retopology kit: border curves, patch surfaces, wrap and zipper (batch 033).

Source (read only, independently re-implemented): DS_Marvelous_Designer_Retopo_Toolkit_Maya2022.py
1.0.0, Derrick Sesson (MSTools/建模, 1220 lines, PySide2 window and maya.OpenMayaUI; author header only,
no licence text). The automatic grid route of the same task is mesh.md_cloth_retopo (batch 024);
this module covers the manual route the toolkit offers: flat pattern -> border curves -> NURBS
patches -> quads -> wrap onto the 3D garment. Transfer UVs uses the existing uv.transfer.
"""
import colorsys
import math

from ..host.scene import atomic_undo_group, commands, resolve_nodes
from .modeling_common import (ModelingResult, by_uuid, mesh_fn, mesh_transform, require_editable, shapes,
                              transforms, uuid_of)

CURVE_GROUP, SURFACE_GROUP, POLY_GROUP = 'crv_GRP', 'nurbs_GRP', 'poly_GRP'


def _short(node):
    return node.rsplit('|', 1)[-1].rsplit(':', 1)[-1]


def _group(name):
    """createBorderCurves 389-396 行：结果放入顶层 crv_GRP / nurbs_GRP / poly_GRP。"""
    cmds = commands()
    found = [n for n in cmds.ls(name, long=True) or [] if n.count('|') == 1]
    return found[0] if found else cmds.ls(cmds.createNode('transform', name=':' + name), long=True)[0]


def _color(node, index):
    """random_color 1122-1135 行用随机 RGB；这里用黄金角色相，结果可复现。"""
    cmds = commands()
    r, g, b = colorsys.hsv_to_rgb((index * .618034) % 1, .75, 1)
    for shape in cmds.listRelatives(node, shapes=True, fullPath=True) or [node]:
        cmds.setAttr(shape + '.overrideEnabled', 1); cmds.setAttr(shape + '.overrideRGBColors', 1)
        cmds.setAttr(shape + '.overrideColorRGB', r, g, b)


def _spans(curve):
    return commands().getAttr(shapes(curve, 'nurbsCurve')[0] + '.spans')


def _annotate(curve, index=0):
    """create_annotation 1138-1156 行：曲线下挂注释，文字为段数，位置在中心偏移 1。"""
    cmds = commands()
    for old in cmds.listRelatives(curve, allDescendents=True, type='annotationShape', fullPath=True) or []:
        cmds.delete(cmds.listRelatives(old, parent=True, fullPath=True))
    box = cmds.exactWorldBoundingBox(curve)
    center = [(box[i] + box[i + 3]) * .5 for i in range(3)]
    shape = cmds.annotate(curve, text=str(_spans(curve)), point=[v + 1 for v in center])
    transform = cmds.listRelatives(shape, parent=True, fullPath=True)[0]
    transform = cmds.parent(transform, curve)[0]
    cmds.setAttr(cmds.listRelatives(transform, shapes=True, fullPath=True)[0] + '.displayArrow', False)
    _color(transform, index)


def _curves(nodes, minimum=1, message='请选择曲线。'):
    items = transforms(nodes, 'nurbsCurve', message)
    if len(items) < minimum:
        raise ValueError(message)
    require_editable(items)
    return items


def _finish(cmds, result, text):
    result.message = text
    return result


def border_curves(angle=30.0, annotate=True, hide_mesh=True, nodes=None):
    """Split each mesh border into linear curves at corners sharper than the angle.

    createBorderCurves 367-434 行：取模型的边界边，按角度阈值（polySelectConstraint propagate=4）
    把边界分成若干段，每段 polyToCurve 生成一阶曲线并加段数注释，最后隐藏模型。这里直接用
    OpenMaya 读取边界环，在转角大于阈值处断开。
    """
    cmds = commands()
    if isinstance(angle, bool) or not isinstance(angle, (int, float)) or not 0 < angle < 180:
        raise ValueError('角度阈值应在 0 到 180 度之间。')
    meshes = transforms(nodes, 'mesh', '请选择平面版片模型。')
    require_editable(meshes)
    plans = [(mesh, _border_runs(mesh, angle)) for mesh in meshes]
    for mesh, runs in plans:
        if not runs:
            raise ValueError(f'{_short(mesh)} 没有边界边。')
    result = ModelingResult()
    with atomic_undo_group('创建 MD 版片边界曲线', restore_selection=False):
        group = _group(CURVE_GROUP); _group(SURFACE_GROUP); _group(POLY_GROUP)
        for mesh, runs in plans:
            for points in runs:
                curve = cmds.curve(degree=1, point=points, name=_short(mesh) + '_border1')
                cmds.xform(curve, centerPivots=True)
                curve = cmds.ls(cmds.parent(curve, group)[0], long=True)[0]
                _color(curve, len(result.changed))
                if annotate:
                    _annotate(curve, len(result.changed))
                result.changed.append(cmds.ls(curve, long=True)[0])
            if hide_mesh:
                cmds.setAttr(mesh + '.visibility', 0)
            result.details.append((_short(mesh), len(runs)))
        cmds.select(result.changed)
    return _finish(cmds, result, f'已生成 {len(result.changed)} 条边界曲线。')


def _border_runs(mesh, angle):
    """Ordered border loops of a mesh, split where the turning angle exceeds the threshold."""
    from maya.api import OpenMaya as om
    fn = mesh_fn(mesh)
    points = fn.getPoints(om.MSpace.kWorld)
    it = om.MItMeshEdge(fn.dagPath())
    neighbours = {}
    while not it.isDone():
        if it.onBoundary():
            a, b = it.vertexId(0), it.vertexId(1)
            neighbours.setdefault(a, []).append(b); neighbours.setdefault(b, []).append(a)
        it.next()
    runs, seen = [], set()
    for start in sorted(neighbours):
        if start in seen:
            continue
        loop, previous, current = [start], None, start
        seen.add(start)
        while True:
            options = [n for n in neighbours[current] if n != previous and (n not in seen or n == start)]
            if not options or options[0] == start:
                break
            previous, current = current, options[0]
            loop.append(current); seen.add(current)
        p = [om.MVector(points[i]) for i in loop]
        corners = []
        for i in range(len(loop)):
            a, b = p[i] - p[i - 1], p[(i + 1) % len(loop)] - p[i]
            if a.length() > 1e-9 and b.length() > 1e-9 and math.degrees(a.angle(b)) > angle:
                corners.append(i)
        if not corners:
            runs.append([tuple(v) for v in p + [p[0]]])
            continue
        for k, c in enumerate(corners):
            end = corners[(k + 1) % len(corners)]
            idx = list(range(c, end + 1)) if end > c else list(range(c, len(loop))) + list(range(0, end + 1))
            runs.append([tuple(p[i]) for i in idx])
    return runs


def edit_curves(mode='rebuild', spans=4, index=1, reverse=False, nodes=None):
    """Rebuild, even out, merge or split linear retopology curves and refresh their span labels.

    rebuildCurve 492-511 行（按给定段数重建为一阶）、normalizeCurves 469-489 行（按当前段数均分）、
    mergeCurves 437-466 行（attachCurve blend 合并后删除原曲线）、splitCurve 513-612 行（在第 n 个
    控制点断开，可选从末端计数；选择单个 CV 时在该点断开）。
    """
    cmds = commands()
    if mode not in ('rebuild', 'normalize', 'merge', 'split'):
        raise ValueError('操作应为重建、均分、合并或拆分。')
    if mode == 'split' and nodes is None:
        cvs = [c for c in cmds.ls(selection=True, flatten=True, long=True) or [] if '.cv[' in c]
        if len(cvs) > 1:
            raise ValueError('拆分时只能选择一个控制点。')
        if cvs:
            index, reverse = int(cvs[0].rsplit('[', 1)[1][:-1]), False
    curves = _curves(nodes, 2 if mode == 'merge' else 1,
                     '请选择两条或更多曲线。' if mode == 'merge' else '请选择曲线。')
    if mode == 'rebuild' and (isinstance(spans, bool) or not isinstance(spans, int) or spans < 1):
        raise ValueError('段数应为正整数。')
    if mode == 'split':
        for curve in curves:
            shape = shapes(curve, 'nurbsCurve')[0]
            count = _spans(curve) + cmds.getAttr(shape + '.degree') - 1  # spans after the linear rebuild
            if cmds.getAttr(shape + '.form') or isinstance(index, bool) or not isinstance(index, int) or not 0 < index < count:
                raise ValueError(f'{_short(curve)}：拆分位置应在 1 到 {count - 1} 之间，且曲线应为开放曲线。')
    result = ModelingResult()
    with atomic_undo_group('编辑 MD 重新拓扑曲线', restore_selection=False):
        if mode == 'merge':
            parent = cmds.listRelatives(curves[0], parent=True, fullPath=True)
            merged = cmds.attachCurve(curves, name=_short(curves[-1]), constructionHistory=False, replaceOriginal=False,
                                      keepMultipleKnots=True, method=1, blendBias=.5, blendKnotInsertion=False,
                                      parameter=.1)[0]
            merged_id = uuid_of(merged)
            cmds.delete(curves)
            merged = by_uuid(merged_id)
            if parent and cmds.objExists(parent[0]):
                merged = cmds.parent(merged, parent[0])[0]
            merged = by_uuid(merged_id)
            cmds.rebuildCurve(merged, constructionHistory=False, replaceOriginal=True, rebuildType=0, endKnots=1,
                              keepRange=2, keepControlPoints=True, keepEndPoints=True, keepTangents=False, degree=1)
            cmds.xform(merged, centerPivots=True)
            targets = [by_uuid(merged_id)]
        elif mode == 'split':
            targets = []
            for curve in curves:
                count = _spans(curve)
                cmds.rebuildCurve(curve, constructionHistory=False, replaceOriginal=True, rebuildType=0, endKnots=1,
                                  keepRange=2, keepControlPoints=True, keepEndPoints=True, keepTangents=False, degree=1)
                at = count - index if reverse else index
                parent = cmds.listRelatives(curve, parent=True, fullPath=True)
                pieces = cmds.detachCurve(f'{curve}.u[{at}]', constructionHistory=False, replaceOriginal=False)
                pieces = [p if not cmds.listRelatives(p, parent=True) or shapes(p, 'nurbsCurve') else
                          cmds.listRelatives(p, parent=True, fullPath=True)[0] for p in pieces]
                ids = [uuid_of(p) for p in pieces]
                cmds.delete(curve)
                for uid in ids:
                    piece = by_uuid(uid)
                    if parent and cmds.objExists(parent[0]):
                        cmds.parent(piece, parent[0])
                    cmds.xform(by_uuid(uid), centerPivots=True)
                targets += [by_uuid(uid) for uid in ids]
        else:
            targets = curves
            for curve in curves:
                count = spans if mode == 'rebuild' else _spans(curve)
                cmds.rebuildCurve(curve, constructionHistory=False, replaceOriginal=True, rebuildType=0, endKnots=1,
                                  keepRange=2, keepControlPoints=False, keepEndPoints=True, keepTangents=False,
                                  spans=count, degree=1, tolerance=.01)
                _spans(curve)  # read back at once; a later annotation rebuild otherwise sees the old shape
        for i, curve in enumerate(targets):
            _color(curve, i)
            had = cmds.listRelatives(curve, allDescendents=True, type='annotationShape') or mode in ('merge', 'split')
            if had:
                _annotate(curve, i)
            result.changed.append(cmds.ls(curve, long=True)[0])
            result.details.append((_short(curve), _spans(curve)))
        cmds.select(result.changed)
    return _finish(cmds, result, f'已处理 {len(result.changed)} 条曲线：' +
                   '，'.join(f'{n} {s} 段' for n, s in result.details))


def patch_surfaces(spans_u=4, spans_v=4, nodes=None):
    """Make one NURBS patch from 3 curves (birail) or 4 curves (boundary), rebuilt as a linear grid.

    createSurface3 678-692 行（singleProfileBirailSurface，第一条为截面、后两条为轨道）、
    createSurface4 694-708 行（boundary），两者随后 rebuildSurface 为一阶 4x4 段（kcp=1）。原版保留
    原曲线段数（keepControlPoints）；这里在段数为 0 时同样保留控制点，否则按给定段数重建。
    """
    cmds = commands()
    curves = _curves(nodes, 3, '请按顺序选择 3 条（截面 + 两条轨道）或 4 条边界曲线。')
    if len(curves) > 4:
        raise ValueError('请只选择 3 条或 4 条曲线。')
    for value in (spans_u, spans_v):
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError('段数应为零或正整数（零表示保留曲线控制点）。')
    result = ModelingResult()
    with atomic_undo_group('创建 MD 重新拓扑曲面', restore_selection=False):
        if len(curves) == 3:
            surface = cmds.singleProfileBirailSurface(curves, constructionHistory=False, polygon=0,
                                                      transformMode=1, tangentContinuityProfile1=False)[0]
        else:
            surface = cmds.boundary(curves, constructionHistory=False, order=False, endPoint=False,
                                    polygon=0, endPointTolerance=.01)[0]
        keep = not spans_u or not spans_v
        cmds.rebuildSurface(surface, constructionHistory=False, replaceOriginal=True, rebuildType=0, endKnots=1,
                            keepRange=2, keepControlPoints=keep, keepCorners=False, spansU=spans_u or 4,
                            degreeU=1, spansV=spans_v or 4, degreeV=1, tolerance=.01, fitRebuild=0, direction=2)
        surface = cmds.ls(cmds.parent(surface, _group(SURFACE_GROUP))[0], long=True)[0]
        _color(surface, len(cmds.listRelatives(_group(SURFACE_GROUP), children=True) or []))
        result.changed.append(surface)
        cmds.select(result.changed)
    return _finish(cmds, result, f'已生成曲面 {_short(surface)}。')


def edit_surfaces(mode='reverse', index=1, reverse=False, nodes=None):
    """Swap U/V of patches, or split a patch at a U or V isoparm index.

    reverseSurfaceDirection 711-726 行（reverseSurface d=0）；splitSurfaceU/V 729-879 行
    （detachSurface 在第 n 条等参线，可从末端计数，然后两半各自 rebuildSurface 一阶 4x4）。拆分后的
    两半这里保留原有段数，不再统一重建为 4x4。
    """
    cmds = commands()
    if mode not in ('reverse', 'split_u', 'split_v'):
        raise ValueError('操作应为反转方向、按 U 拆分或按 V 拆分。')
    surfaces = transforms(nodes, 'nurbsSurface', '请选择 NURBS 曲面。')
    require_editable(surfaces)
    axis = mode[-1]
    if mode != 'reverse':
        for surface in surfaces:
            top = cmds.getAttr(shapes(surface, 'nurbsSurface')[0] + '.maxValue' + axis.upper())
            if isinstance(index, bool) or not isinstance(index, int) or not 0 < index < top:
                raise ValueError(f'{_short(surface)}：{axis.upper()} 等参线序号应在 1 到 {int(top) - 1} 之间。')
    result = ModelingResult()
    with atomic_undo_group('编辑 MD 重新拓扑曲面', restore_selection=False):
        for surface in surfaces:
            if mode == 'reverse':
                cmds.reverseSurface(surface, direction=3, constructionHistory=False, replaceOriginal=True)
                result.changed.append(surface)
                continue
            shape = shapes(surface, 'nurbsSurface')[0]
            top = cmds.getAttr(shape + '.maxValue' + axis.upper())
            at = top - index if reverse else index
            parent = cmds.listRelatives(surface, parent=True, fullPath=True)
            pieces = cmds.detachSurface(f'{shape}.{axis}[{at}]', constructionHistory=False, replaceOriginal=False)
            pieces = [p if shapes(p, 'nurbsSurface') else cmds.listRelatives(p, parent=True, fullPath=True)[0] for p in pieces]
            ids = [uuid_of(p) for p in pieces]
            cmds.delete(surface)
            for uid in ids:
                if parent and cmds.objExists(parent[0]):
                    cmds.parent(by_uuid(uid), parent[0])
                result.changed.append(by_uuid(uid))
        cmds.select(result.changed)
    return _finish(cmds, result, f'已处理 {len(result.changed)} 个曲面。')


def surfaces_to_mesh(threshold=0.001, hide_source=True, nodes=None):
    """Convert patches to quads (one quad per CV cell), combine with selected meshes and weld seams.

    convertToPoly 881-911 行（nurbsToPoly f=3 pt=1，合并后 polyMergeVertex 0.001，放入 poly_GRP）、
    mergePolyMeshes 914-937 行与 mergeVertices 940-956 行合并为一个入口。
    """
    cmds = commands()
    if isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or not math.isfinite(threshold) or threshold < 0:
        raise ValueError('合并距离应为零或正数。')
    items = transforms(nodes, None, '请选择 NURBS 曲面或多边形模型。')
    surfaces = [n for n in items if shapes(n, 'nurbsSurface')]
    meshes = [n for n in items if shapes(n, 'mesh')]
    if not surfaces and not meshes:
        raise ValueError('请选择 NURBS 曲面或多边形模型。')
    require_editable(surfaces + meshes)
    result = ModelingResult()
    with atomic_undo_group('曲面转多边形并合并', restore_selection=False):
        polys = []
        for surface in surfaces:
            poly = cmds.nurbsToPoly(surface, constructionHistory=False, format=3, polygonType=1,
                                    matchNormalDir=True, name=_short(surface) + '_poly')[0]
            polys.append(uuid_of(poly))
            if hide_source:
                cmds.setAttr(surface + '.visibility', 0)
        nodes_all = [by_uuid(u) for u in polys] + meshes
        if len(nodes_all) > 1:
            mesh = cmds.polyUnite(nodes_all, constructionHistory=False, mergeUVSets=1, centerPivot=True,
                                  name='retopo_mesh#')[0]
        else:
            mesh = nodes_all[0]
        mesh_id = uuid_of(mesh)
        before = cmds.polyEvaluate(mesh, vertex=True)
        cmds.polyMergeVertex(mesh, distance=threshold, alwaysMergeTwoVertices=True, constructionHistory=False)
        mesh = by_uuid(mesh_id)
        if surfaces and not cmds.listRelatives(mesh, parent=True):
            mesh = cmds.parent(mesh, _group(POLY_GROUP))[0]
        mesh = by_uuid(mesh_id)
        result.changed.append(mesh)
        result.details.append(('merged', before - cmds.polyEvaluate(mesh, vertex=True)))
        cmds.select(result.changed)
    return _finish(cmds, result, f'已生成 {_short(mesh)}，合并 {result.details[0][1]} 个重合顶点。')


def wrap_retopo(shaped='', flat='', retopo='', hide_retopo=True, nodes=None):
    """Wrap a flat retopology mesh onto the 3D garment through the flat pattern's UV layout.

    transfer 1014-1082 行：按 3D 模型、2D 版片、2D 重新拓扑模型的顺序选择；先把 2D 版片的 UV 以
    世界空间投到重新拓扑模型，再按拓扑把 2D 版片 UV 写给 3D 模型，然后复制重新拓扑模型并在 UV
    空间从 3D 模型传递位置。这里第二步作用在 3D 模型的临时副本上，不改原模型的 UV。
    """
    cmds = commands()
    if not (shaped and flat and retopo):
        picked = transforms(nodes, 'mesh', '请按顺序选择 3D 布料、2D 版片和 2D 重新拓扑模型。')
        if len(picked) != 3:
            raise ValueError('请按顺序选择 3D 布料、2D 版片和 2D 重新拓扑模型。')
        shaped, flat, retopo = shaped or picked[0], flat or picked[1], retopo or picked[2]
    shaped = mesh_transform(shaped, '3D 布料模型')
    flat = mesh_transform(flat, '2D 版片模型')
    retopo = mesh_transform(retopo, '2D 重新拓扑模型')
    if len({shaped, flat, retopo}) != 3:
        raise ValueError('三个模型不能重复。')
    require_editable([retopo])
    if cmds.polyEvaluate(shaped, vertex=True) != cmds.polyEvaluate(flat, vertex=True) or \
            cmds.polyEvaluate(shaped, face=True) != cmds.polyEvaluate(flat, face=True):
        raise ValueError('3D 布料与 2D 版片的拓扑不一致；请使用同一次 MD 导出的两份模型。')
    if not cmds.polyUVSet(flat, query=True, allUVSets=True):
        raise ValueError('2D 版片没有 UV。')
    result = ModelingResult()
    with atomic_undo_group('MD 重新拓扑包裹到 3D 布料', restore_selection=False):
        uv = lambda n: cmds.polyUVSet(n, query=True, currentUVSet=True)[0]
        source = uv(flat)
        cmds.transferAttributes(flat, retopo, transferPositions=0, transferNormals=0, transferUVs=1,
                                sourceUvSet=source, targetUvSet=uv(retopo), transferColors=0, sampleSpace=0,
                                searchMethod=3, flipUVs=0, colorBorders=1)
        cmds.delete(retopo, constructionHistory=True)
        temp = cmds.duplicate(shaped, name='md_wrap_source')[0]
        temp_id = uuid_of(temp)
        cmds.transferAttributes(flat, temp, transferPositions=0, transferNormals=0, transferUVs=1,
                                sourceUvSet=source, targetUvSet=uv(temp), transferColors=0, sampleSpace=4,
                                searchMethod=3, flipUVs=0, colorBorders=1)
        cmds.delete(by_uuid(temp_id), constructionHistory=True)
        wrapped = cmds.duplicate(retopo, name='new_wrapped_mesh')[0]
        if cmds.listRelatives(wrapped, parent=True):
            wrapped = cmds.parent(wrapped, world=True)[0]
        wrapped_id = uuid_of(wrapped)
        cmds.transferAttributes(by_uuid(temp_id), by_uuid(wrapped_id), transferPositions=1, transferNormals=0,
                                transferUVs=0, transferColors=0, sampleSpace=3, sourceUvSpace=uv(by_uuid(temp_id)),
                                targetUvSpace=uv(by_uuid(wrapped_id)), searchMethod=3)
        cmds.delete(by_uuid(wrapped_id), constructionHistory=True)
        # Positions come back in the source's object space; give the result the 3D garment's transform.
        cmds.xform(by_uuid(wrapped_id), worldSpace=True, matrix=cmds.xform(shaped, query=True, worldSpace=True, matrix=True))
        cmds.delete(by_uuid(temp_id))
        if hide_retopo:
            cmds.setAttr(retopo + '.visibility', 0)
        result.changed.append(by_uuid(wrapped_id))
        cmds.select(result.changed)
    return _finish(cmds, result, f'已生成包裹模型 {_short(result.changed[0])}。')


def _border_edges_at(mesh, vertex):
    cmds = commands()
    edges = cmds.ls(cmds.polyListComponentConversion(f'{mesh}.vtx[{vertex}]', toEdge=True), flatten=True)
    return [e for e in edges if len(cmds.ls(cmds.polyListComponentConversion(e, toFace=True), flatten=True)) == 1]


def zipper_edges(loop=False, max_angle=60.0, nodes=None):
    """Sew a slit closed: merge the far ends of two border edges that share one vertex, then step on.

    en_zipperEdge 1161-1210 行与 zipper 1100-1119 行：选择共享一个顶点的两条边，把各自另一端
    的顶点合并（polyMergeVertex d=10000，合并到中点），在新顶点找两条边界边作为下一对；勾选循环
    时重复，直到找不到下一对。原版循环会一直合并到外轮廓；这里在下一对边的夹角大于
    max_angle（裂口张开过大，通常已到外轮廓）或两条边属于同一个面时停止。
    """
    cmds = commands()
    from maya.api import OpenMaya as om
    edges = cmds.ls(nodes if nodes is not None else cmds.ls(selection=True), flatten=True, long=True) or []
    edges = [e for e in edges if '.e[' in e]
    if len(edges) != 2 or edges[0].split('.')[0] != edges[1].split('.')[0]:
        raise ValueError('请在同一个模型上选择两条共享一个顶点的边界边。')
    mesh = edges[0].split('.')[0]
    if cmds.nodeType(mesh) == 'mesh':
        mesh = cmds.listRelatives(mesh, parent=True, fullPath=True)[0]
    require_editable([mesh])
    if isinstance(max_angle, bool) or not isinstance(max_angle, (int, float)) or not 0 < max_angle <= 180:
        raise ValueError('最大夹角应在 0 到 180 度之间。')
    index = lambda e: int(e.rsplit('[', 1)[1][:-1])
    fn = mesh_fn(mesh)
    pair = [tuple(fn.getEdgeVertices(index(e))) for e in edges]
    shared = set(pair[0]) & set(pair[1])
    if len(shared) != 1:
        raise ValueError('两条边应恰好共享一个顶点。')
    for e in edges:
        if len(cmds.ls(cmds.polyListComponentConversion(e, toFace=True), flatten=True)) != 1:
            raise ValueError('两条边都应是边界边。')
    result = ModelingResult()
    with atomic_undo_group('拉链式缝合边', restore_selection=False):
        steps = 0
        while True:
            fn = mesh_fn(mesh)
            ends = [v for e in pair for v in e if v not in shared]
            faces = [set(cmds.ls(cmds.polyListComponentConversion(f'{mesh}.e[{fn_edge}]', toFace=True), flatten=True))
                     for fn_edge in _edge_ids(fn, pair)]
            a, b = (om.MVector(fn.getPoint(v, om.MSpace.kObject)) for v in ends) if len(ends) == 2 else (None, None)
            corner = om.MVector(fn.getPoint(next(iter(shared)), om.MSpace.kObject))
            if len(ends) != 2 or (faces[0] & faces[1]) or                     (steps and math.degrees((a - corner).angle(b - corner)) > max_angle):
                break
            middle = (a + b) * .5
            cmds.polyMergeVertex([f'{mesh}.vtx[{v}]' for v in ends], distance=1e9, constructionHistory=False)
            fn = mesh_fn(mesh)
            points = fn.getPoints(om.MSpace.kObject)
            merged = min(range(len(points)), key=lambda i: (om.MVector(points[i]) - middle).length())
            steps += 1
            borders = _border_edges_at(mesh, merged)
            if not loop or len(borders) != 2 or steps > len(points):
                break
            pair = [tuple(fn.getEdgeVertices(index(e))) for e in borders]
            shared = {merged}
        result.changed.append(mesh)
        result.details.append(('steps', steps))
        cmds.select(mesh)
    result.message = f'已缝合 {steps} 对顶点。'
    return result


def _edge_ids(fn, pairs):
    """Edge indices for vertex pairs."""
    from maya.api import OpenMaya as om
    found = []
    for a, b in pairs:
        it = om.MItMeshVertex(fn.dagPath()); it.setIndex(a)
        for e in it.getConnectedEdges():
            if set(fn.getEdgeVertices(e)) == {a, b}:
                found.append(e); break
    return found


def relax_interior(iterations=1, nodes=None):
    """Average interior vertices of the selected meshes; border vertices stay in place.

    relaxVertices 987-1011 行：选择全部顶点后收缩一次选择区域（排除边界），执行 n 次
    polyAverageVertex；选择了顶点时只处理所选顶点。
    """
    cmds = commands()
    from maya.api import OpenMaya as om
    if isinstance(iterations, bool) or not isinstance(iterations, int) or not 1 <= iterations <= 100:
        raise ValueError('松弛次数应为 1 到 100 的整数。')
    selected = cmds.ls(selection=True, flatten=True, long=True) if nodes is None else cmds.ls(nodes, flatten=True, long=True)
    vertices = [v for v in selected or [] if '.vtx[' in v]
    targets = []
    if vertices:
        targets = vertices
        require_editable(list({v.split('.')[0] for v in vertices}))
    else:
        for mesh in transforms(nodes, 'mesh', '请选择模型或顶点。'):
            require_editable([mesh])
            it = om.MItMeshVertex(mesh_fn(mesh).dagPath())
            while not it.isDone():
                if not it.onBoundary():
                    targets.append(f'{mesh}.vtx[{it.index()}]')
                it.next()
    if not targets:
        raise ValueError('没有可松弛的内部顶点。')
    result = ModelingResult()
    with atomic_undo_group('松弛内部顶点'):
        cmds.polyAverageVertex(targets, iterations=iterations, constructionHistory=False)
        result.changed = sorted({t.split('.')[0] for t in targets})
        result.details.append(('vertices', len(targets)))
    result.message = f'已松弛 {len(targets)} 个顶点 {iterations} 次。'
    return result
