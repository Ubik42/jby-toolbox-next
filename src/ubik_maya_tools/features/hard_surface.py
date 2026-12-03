"""Hard-surface bevel, crease, subdivision, live mirror, UV and curve tools (batch 032).

Sources (read only, independently reimplemented; the headers say "don't modify, don't
distribute", so no code is copied):
- CreasePlus MEL, Baidhir Hidair 2017 (MST_DATA/scripts/CreasePlus.mel 1143 lines,
  CreasePlus_Extension1.mel 451 lines; launcher MSTools/建模/creasePlus.mel).
- CreasePlus 2.8 Python (MST_DATA/scripts/CreasePlus/CreasePlusCore.py 2125 lines,
  CreasePlusBase.py 492, CreasePlusNodes.py 507; launcher MSTools/建模/creasePlus_2.8.py).
- speedCut 1.62 / speedCut+ 1.0.2, Joe Wu (QBoxBevel, QBoxSmooth, boolSymmetry), see
  hard_surface_cutters for the boolean stack itself.
"""
import re

from ..host.scene import atomic_undo_group, commands
from .modeling_common import ModelingResult, require_editable, shapes, transforms, world_bbox

AXIS_INDEX = {'x': 0, 'y': 1, 'z': 2}
BOOL_OPS = {'union': 1, 'difference': 2, 'intersection': 3}
MITERING = {'auto': 0, 'uniform': 1, 'patch': 2, 'radial': 3, 'none': 4}
CREASE_PRESETS = {'light': 2.0, 'medium': 3.0, 'heavy': 4.0}
BEVEL_ATTRS = ('hOffset', 'hDivisions', 'hMitering')
_COMPONENT = re.compile(r'^(.*)\.(e|f|vtx|cv)\[(\d+)\]$')


# ---------------------------------------------------------------- selection helpers

def selection_parts(nodes=None, shape_type='mesh'):
    """Group objects and components by transform: {transform: {'object', 'e', 'f', 'vtx', 'cv'}}."""
    cmds = commands()
    if nodes is None:
        items = cmds.ls(selection=True, long=True, flatten=True) or []
    else:
        items = cmds.ls(nodes, long=True, flatten=True) or []
    parts = {}
    for item in items:
        match = _COMPONENT.match(item)
        owner = match.group(1) if match else item
        if cmds.objectType(owner, isAType='shape'):
            owner = cmds.listRelatives(owner, parent=True, fullPath=True)[0]
        if not shapes(owner, shape_type):
            continue
        entry = parts.setdefault(owner, {'object': False, 'e': set(), 'f': set(), 'vtx': set(), 'cv': set()})
        if match:
            entry[match.group(2)].add(int(match.group(3)))
        else:
            entry['object'] = True
    return parts


def mesh_path(node):
    from maya.api import OpenMaya as om
    selection = om.MSelectionList()
    selection.add(shapes(node, 'mesh')[0])
    return selection.getDagPath(0)


def hard_edges(node, faces=None):
    """Hard, non-border edge ids; with faces, only edges of those faces (CreasePlusBase 116-136, 239-258)."""
    from maya.api import OpenMaya as om
    path = mesh_path(node)
    fn = om.MFnMesh(path)
    it = om.MItMeshEdge(path)
    allowed = None
    if faces:
        allowed = set()
        poly = om.MItMeshPolygon(path)
        for face in faces:
            poly.setIndex(face)
            allowed.update(poly.getEdges())
    result = []
    while not it.isDone():
        index = it.index()
        if (allowed is None or index in allowed) and not it.onBoundary() and not fn.isEdgeSmooth(index):
            result.append(index)
        it.next()
    return result


def target_edges(node, part):
    """Edges for bevel/crease: selected edges, hard edges of selected faces, or all hard edges."""
    if part['e']:
        return sorted(part['e'])
    if part['f']:
        return hard_edges(node, part['f'])
    return hard_edges(node)


def _edge_names(node, ids):
    return [f'{node}.e[{i}]' for i in ids]


def _add_attr(node, name, **kwargs):
    cmds = commands()
    if cmds.attributeQuery(name, node=node, exists=True):
        cmds.deleteAttr(node, attribute=name)
    cmds.addAttr(node, longName=name, keyable=True, **kwargs)
    return f'{node}.{name}'


# ---------------------------------------------------------------- bevel

def hard_bevel(offset=0.15, segments=1, mitering='auto', chamfer=True, live_attributes=True, nodes=None):
    """Bevel the hard edges with polyBevel3 and expose the settings on the transform.

    CreasePlus cpHbevel (CreasePlus.mel 415-526) and creasePlusHBevel / cPdoPolyBevel
    (CreasePlusCore.py 248-282, 904-988): objects use all hard edges, faces the hard edges
    of those faces, edges themselves; polyBevel3 -af 1 -oaf 0 -sg 1 -sn 1 -sa 180 -c 1 with
    hOffset/hDivisions/hMitering on the transform driving offset/segments/mitering.
    chamfer=False is spPhysicalCrease (Extension1 372-448, -c 0). speedCut QBoxBevel
    (speedCut-1.62.py 4185-4282) bevels a cutter box the same way.
    """
    cmds = commands()
    if offset < 0 or segments < 1:
        raise ValueError('偏移不能为负，段数至少为 1。')
    if mitering not in MITERING:
        raise ValueError('请选择斜接方式。')
    parts = selection_parts(nodes)
    if not parts:
        raise ValueError('请选择模型，或模型上的面、边。')
    require_editable(list(parts))
    work = [(node, target_edges(node, part)) for node, part in parts.items()]
    work = [(node, edges) for node, edges in work if edges]
    if not work:
        raise ValueError('所选内容没有可倒角的硬边。')
    result = ModelingResult()
    with atomic_undo_group('硬边倒角'):
        for node, edges in work:
            bevel = cmds.polyBevel3(_edge_names(node, edges), offsetAsFraction=False, autoFit=True, chamfer=chamfer,
                                    segments=segments, offset=offset, worldSpace=True, smoothingAngle=180,
                                    subdivideNgons=True, mitering=MITERING[mitering], miterAlong=0,
                                    angleTolerance=180, mergeVertices=True, mergeVertexTolerance=1e-4,
                                    constructionHistory=True)[0]
            bevel = cmds.rename(bevel, 'hsBevel#')
            if live_attributes:
                plug = _add_attr(node, 'hOffset', attributeType='double', minValue=0, defaultValue=offset)
                cmds.setAttr(plug, offset)
                cmds.connectAttr(plug, bevel + '.offset', force=True)
                plug = _add_attr(node, 'hDivisions', attributeType='long', minValue=1, defaultValue=segments)
                cmds.setAttr(plug, segments)
                cmds.connectAttr(plug, bevel + '.segments', force=True)
                plug = _add_attr(node, 'hMitering', attributeType='enum',
                                 enumName='Auto=0:Uniform=1:Patch=2:Radial=3:None=4')
                cmds.setAttr(plug, MITERING[mitering])
                cmds.connectAttr(plug, bevel + '.mitering', force=True)
            result.changed.append(node)
            result.details.append({'mesh': node, 'bevel': bevel, 'edges': len(edges)})
    result.message = f'已倒角 {len(result.changed)} 个模型的硬边。'
    return result


def copy_bevel_settings(nodes=None):
    """Copy hOffset/hDivisions/hMitering from the first object to the others.

    cpTransferBevel (CreasePlus.mel 857-891) and creasePlusTransferHBevel (Core 2095-2118).
    """
    cmds = commands()
    items = transforms(nodes, 'mesh', '请先选择源模型，再选择目标模型。')
    if len(items) < 2:
        raise ValueError('请先选择源模型，再选择目标模型。')
    source = items[0]
    present = [a for a in BEVEL_ATTRS if cmds.attributeQuery(a, node=source, exists=True)]
    if not present:
        raise ValueError('第一个模型没有硬边倒角属性（hOffset）。')
    result = ModelingResult()
    with atomic_undo_group('复制倒角设置'):
        for target in items[1:]:
            names = [a for a in present if cmds.attributeQuery(a, node=target, exists=True)]
            if not names:
                result.skipped[target] = '没有硬边倒角属性。'
                continue
            for name in names:
                cmds.setAttr(f'{target}.{name}', cmds.getAttr(f'{source}.{name}'))
            result.changed.append(target)
    result.message = f'已复制到 {len(result.changed)} 个模型。'
    return result


# ---------------------------------------------------------------- crease and subdivision

def _max_crease(node):
    values = commands().polyCrease(node + '.e[*]', query=True, value=True) or [0.0]
    return max(values)


def _set_smooth_level(node):
    """smoothLevel = int(max crease) + 1 (CreasePlusCore cPsetCreaseSmoothLevel 1871-1894)."""
    cmds = commands()
    level = max(1, int(_max_crease(node)) + 1)
    shape = shapes(node, 'mesh')[0]
    cmds.setAttr(shape + '.osdSmoothTriangles', 1)
    cmds.setAttr(shape + '.smoothLevel', level)
    cmds.setAttr(shape + '.displaySmoothMesh', 2)
    return level


def crease_edges(action='set', preset='medium', value=3.0, nodes=None):
    """Set, clear, raise or lower subdivision crease on hard edges.

    spCreasePreset (Extension1 196-272) / creasePlusCreasePreset (Core 1964-2043): presets
    2.0, 3.3 (3.0 in 2.8), 4.0, objects reset all creases first; spNoCrease (78-106) removes
    creases; spLevel 3/4 (310-363) lowers/raises edge weights by 1. Afterwards smoothLevel is
    max crease + 1 with smooth-mesh preview on.
    """
    cmds = commands()
    if action not in ('set', 'clear', 'raise', 'lower'):
        raise ValueError('请选择折痕操作。')
    if preset not in CREASE_PRESETS and preset != 'custom':
        raise ValueError('请选择折痕强度。')
    weight = value if preset == 'custom' else CREASE_PRESETS[preset]
    if weight < 0:
        raise ValueError('折痕值不能为负。')
    parts = selection_parts(nodes)
    if not parts:
        raise ValueError('请选择模型，或模型上的面、边。')
    require_editable(list(parts))
    result = ModelingResult()
    with atomic_undo_group('设置边折痕'):
        for node, part in parts.items():
            components = bool(part['e'] or part['f'])
            if action == 'clear' and not components:
                cmds.polyCrease(node, operation=2)
                edges = []
            else:
                edges = target_edges(node, part)
                if not edges:
                    result.skipped[node] = '没有可设置折痕的硬边。'
                    continue
                names = _edge_names(node, edges)
                if action == 'set':
                    if not components:
                        cmds.polyCrease(node, operation=2)
                    cmds.polyCrease(names, value=weight)
                elif action == 'clear':
                    cmds.polyCrease(names, operation=1)
                else:
                    step = 1.0 if action == 'raise' else -1.0
                    current = cmds.polyCrease(names, query=True, value=True)
                    for name, old in zip(names, current):
                        cmds.polyCrease(name, value=max(0.0, max(old, 0.0) + step))
            level = _set_smooth_level(node)
            result.changed.append(node)
            result.details.append({'mesh': node, 'edges': len(edges), 'smoothLevel': level})
    if not result.changed:
        raise ValueError('所选模型没有可设置折痕的硬边。')
    result.message = f'已处理 {len(result.changed)} 个模型的折痕。'
    return result


def subd_smooth(mode='crease', base_divisions=2, divisions=1, nodes=None):
    """Apply editable polySmooth for a creased or a smoothing-group model.

    'crease': creasePlusSubDpreset (Core 1833-1852) / spSmoothOs (Extension1 109-148) smooth
    with divisions = max crease + 1. 'smoothing_groups': creasePlusSmoothGroupsSubD (Core
    1803-1831) / smoothSg (Extension1 150-194) crease hard edges 5, smooth base_divisions, clear
    creases, smooth again. Divisions are exposed as hsBaseDivisions/hsSmoothDivisions on the
    transform. speedCut QBoxSmooth (4141-4183) smooths a cutter.
    """
    cmds = commands()
    if mode not in ('crease', 'smoothing_groups'):
        raise ValueError('请选择细分方式。')
    if not 0 <= base_divisions <= 5 or not 0 <= divisions <= 5:
        raise ValueError('细分级别应在 0 到 5 之间。')
    items = transforms(nodes, 'mesh', '请选择模型。')
    require_editable(items)
    result = ModelingResult()
    with atomic_undo_group('细分平滑'):
        for node in items:
            if mode == 'crease':
                level = max(1, min(5, int(_max_crease(node)) + 1))
                smooth = cmds.polySmooth(node, divisions=level)[0]
                plug = _add_attr(node, 'hsSmoothDivisions', attributeType='short', minValue=0, maxValue=5,
                                 defaultValue=level)
                cmds.setAttr(plug, level)
                cmds.connectAttr(plug, smooth + '.divisions', force=True)
                result.details.append({'mesh': node, 'smooth': [smooth], 'divisions': level})
            else:
                edges = hard_edges(node)
                cmds.polyCrease(node, operation=2)
                if edges:
                    cmds.polyCrease(_edge_names(node, edges), value=5.0)
                first = cmds.polySmooth(node, divisions=base_divisions)[0]
                cmds.polyCrease(node, operation=2)
                second = cmds.polySmooth(node, divisions=divisions)[0]
                for name, node_plug, amount in (('hsBaseDivisions', first, base_divisions),
                                                ('hsSmoothDivisions', second, divisions)):
                    plug = _add_attr(node, name, attributeType='short', minValue=0, maxValue=5, defaultValue=amount)
                    cmds.setAttr(plug, amount)
                    cmds.connectAttr(plug, node_plug + '.divisions', force=True)
                result.details.append({'mesh': node, 'smooth': [first, second], 'hard_edges': len(edges)})
            result.changed.append(node)
    result.message = f'已细分 {len(result.changed)} 个模型。'
    return result


# ---------------------------------------------------------------- live mirror

def live_mirror(axis='x', direction='positive', center='object', cut=True, merge_distance=0.001, action='add',
                nodes=None):
    """Editable polyMirrorFace with mAxis/mirrorSide/mPosition on the transform, or remove it.

    cpMirror (CreasePlus.mel 528-596) / creasePlusMirror (Core 446-475): polyMirrorFace then
    merge, attributes driving axis, axisDirection and mirrorPosition. speedCut boolSymmetry
    (speedCut-1.62.py 2359-2515) mirrors the boolean result with -cutMesh 1 -mergeMode 1 around
    the base centre and removes the node when pressed again (action='remove').
    center: 'object' = bounding box centre, 'pivot' = object pivot, 'world' = world origin.
    """
    cmds = commands()
    if axis not in AXIS_INDEX or direction not in ('positive', 'negative'):
        raise ValueError('请选择镜像轴和保留方向。')
    if center not in ('object', 'pivot', 'world') or action not in ('add', 'remove'):
        raise ValueError('请选择镜像中心和操作。')
    if merge_distance < 0:
        raise ValueError('合并距离不能为负。')
    items = transforms(nodes, 'mesh', '请选择模型。')
    require_editable(items)
    result = ModelingResult()
    with atomic_undo_group('实时镜像'):
        for node in items:
            if action == 'remove':
                mirrors = [m for m in cmds.ls(cmds.listHistory(node) or [], type='polyMirror')
                           if m.startswith('hsMirror')]
                if not mirrors:
                    result.skipped[node] = '没有本工具创建的镜像节点。'
                    continue
                cmds.delete(mirrors)
                for name in ('mAxis', 'mirrorSide', 'mPosition'):
                    if cmds.attributeQuery(name, node=node, exists=True):
                        cmds.deleteAttr(node, attribute=name)
                result.changed.append(node)
                continue
            mirror_axis = {'object': 0, 'pivot': 1, 'world': 2}[center]
            node_name = cmds.polyMirrorFace(node, axis=AXIS_INDEX[axis],
                                            axisDirection=1 if direction == 'positive' else 0,
                                            mirrorAxis=mirror_axis, cutMesh=cut, mergeMode=1 if cut else 0,
                                            mergeThresholdType=1, mergeThreshold=merge_distance,
                                            constructionHistory=True)[0]
            node_name = cmds.rename(node_name, 'hsMirror#')
            plug = _add_attr(node, 'mAxis', attributeType='enum', enumName='X=0:Y=1:Z=2')
            cmds.setAttr(plug, AXIS_INDEX[axis])
            cmds.connectAttr(plug, node_name + '.axis', force=True)
            plug = _add_attr(node, 'mirrorSide', attributeType='enum', enumName='+=1:-=0')
            cmds.setAttr(plug, 1 if direction == 'positive' else 0)
            cmds.connectAttr(plug, node_name + '.axisDirection', force=True)
            plug = _add_attr(node, 'mPosition', attributeType='double',
                             defaultValue=cmds.getAttr(node_name + '.mirrorPosition'))
            cmds.setAttr(plug, cmds.getAttr(node_name + '.mirrorPosition'))
            cmds.connectAttr(plug, node_name + '.mirrorPosition', force=True)
            result.changed.append(node)
            result.details.append({'mesh': node, 'mirror': node_name})
    if not result.changed:
        raise ValueError('没有可处理的模型：' + '；'.join(result.skipped.values()))
    result.message = f'已处理 {len(result.changed)} 个模型的实时镜像。'
    return result


# ---------------------------------------------------------------- boolean operation switch

def boolean_operation(operation='difference', nodes=None):
    """Switch the operation of the nearest live polyCBoolOp in each selected result.

    cpAttrSwitch / BoolOp enum (CreasePlus.mel 205-303, 349-350) and creasePlusBoolOpCont
    (Core 486-534) cycle union/difference/intersection on a live boolean; here the operation is
    chosen directly. Works with mesh.boolean (live) results.
    """
    cmds = commands()
    if operation not in BOOL_OPS:
        raise ValueError('请选择布尔运算方式。')
    items = transforms(nodes, 'mesh', '请选择保留历史的布尔结果模型。')
    found = []
    for node in items:
        bools = cmds.ls(cmds.listHistory(node) or [], type='polyCBoolOp')
        if bools:
            found.append((node, bools[0]))
    if not found:
        raise ValueError('所选模型没有布尔历史。')
    for _, bool_node in found:
        require_editable([bool_node])
    result = ModelingResult()
    with atomic_undo_group('切换布尔运算'):
        for node, bool_node in found:
            cmds.setAttr(bool_node + '.operation', BOOL_OPS[operation])
            result.changed.append(node)
            result.details.append(bool_node)
    result.message = f'已切换 {len(found)} 个布尔节点。'
    return result


# ---------------------------------------------------------------- UV from hard edges

def hard_edge_uv(iterations=10, nodes=None):
    """Planar project, cut UVs along hard edges and unfold.

    cpmakeUV (CreasePlus.mel 782-825) / creasePlusMakeUv (Core 1700-1741): polyProjection
    planar, polyMapCut on hard edges, u3dUnfold -ite 10 -p 1 -bi 1 -tf 1 -ms 1024 -rs 0. The
    projection uses the best plane instead of the current camera so it also runs without a view.
    """
    cmds = commands()
    if not 1 <= iterations <= 100:
        raise ValueError('展开迭代次数应在 1 到 100 之间。')
    items = transforms(nodes, 'mesh', '请选择模型。')
    require_editable(items)
    missing = [n for n in items if not hard_edges(n)]
    if missing:
        raise ValueError('模型没有硬边，无法按硬边切开 UV：' + '，'.join(missing))
    if not cmds.pluginInfo('Unfold3D', query=True, loaded=True):
        cmds.loadPlugin('Unfold3D', quiet=True)
    result = ModelingResult()
    with atomic_undo_group('按硬边生成 UV'):
        for node in items:
            cmds.polyProjection(node + '.f[*]', type='planar', mapDirection='b', insertBeforeDeformers=True,
                                constructionHistory=True)
            cmds.polyMapCut(_edge_names(node, hard_edges(node)), constructionHistory=True)
            cmds.u3dUnfold(node, iterations=iterations, pack=1, borderintersection=1, triangleflip=1,
                           mapsize=1024, roomspace=0)
            result.changed.append(node)
            result.details.append({'mesh': node, 'shells': cmds.polyEvaluate(node, uvShell=True)})
    result.message = f'已为 {len(result.changed)} 个模型生成 UV。'
    return result


# ---------------------------------------------------------------- curve tools

def _curve_shape(node):
    return shapes(node, 'nurbsCurve')[0]


def _curve_points(node, samples_per_span=4):
    from maya.api import OpenMaya as om
    selection = om.MSelectionList()
    selection.add(_curve_shape(node))
    fn = om.MFnNurbsCurve(selection.getDagPath(0))
    if fn.degree == 1:
        points = list(fn.cvPositions(om.MSpace.kWorld))
        if fn.form != om.MFnNurbsCurve.kOpen and len(points) > 1 and points[0].isEquivalent(points[-1]):
            points = points[:-1]
        return points, fn.form != om.MFnNurbsCurve.kOpen
    start, end = fn.knotDomain
    count = max(4, fn.numSpans * samples_per_span)
    closed = fn.form != om.MFnNurbsCurve.kOpen
    steps = count if closed else count + 1
    points = [fn.getPointAtParam(start + (end - start) * i / count, om.MSpace.kWorld) for i in range(steps)]
    return points, closed


def curve_edit(mode='close', nodes=None):
    """Curve helpers from CreasePlus.

    close: cpCloseCurve (CreasePlus.mel 985-1010) / creasePlusCloseCurve (Core 1229-1271);
    attach: cpAttachCurve (964-974); double_cvs: creasePlusCurveDoubleCvs (Core 1285-1320,
    rebuild with twice the spans, same degree); linear_double: cpCurveMultiply (1012-1027,
    linear rebuild with 2 x CV count spans); intersect: cpCurveBool / creasePlusCurveIntersect
    (976-983, Core 1273-1283, cut curves at their intersections); to_polygon: CpCurveToPoly
    node (CreasePlusNodes.py 270-377), done here once as a static face.
    """
    cmds = commands()
    modes = ('close', 'attach', 'double_cvs', 'linear_double', 'intersect', 'to_polygon')
    if mode not in modes:
        raise ValueError('请选择曲线操作。')
    items = transforms(nodes, 'nurbsCurve', '请选择 NURBS 曲线。')
    require_editable(items)
    if mode in ('attach', 'intersect') and len(items) < 2:
        raise ValueError('请至少选择两条曲线。')
    result = ModelingResult()
    with atomic_undo_group('曲线编辑'):
        if mode == 'attach':
            merged = cmds.attachCurve(items, constructionHistory=False, replaceOriginal=True, keepMultipleKnots=True,
                                      method=0, blendBias=0.5, blendKnotInsertion=False, parameter=0.1)
            result.changed.append(cmds.ls(merged[0], long=True)[0])
            cmds.delete([n for n in items[1:] if cmds.objExists(n)])
        elif mode == 'intersect':
            params = {n: set() for n in items}
            for i, first in enumerate(items):
                for second in items[i + 1:]:
                    values = cmds.curveIntersect(first, second, useDirection=False) or ''
                    values = [float(v) for v in values.split()]
                    params[first].update(round(v, 6) for v in values[0::2])
                    params[second].update(round(v, 6) for v in values[1::2])
            for node, values in params.items():
                shape = _curve_shape(node)
                low, high = cmds.getAttr(shape + '.minValue'), cmds.getAttr(shape + '.maxValue')
                values = sorted(v for v in values if low + 1e-6 < v < high - 1e-6)
                if not values:
                    result.changed.append(node)
                    continue
                pieces = cmds.detachCurve([f'{node}.u[{v}]' for v in values], constructionHistory=False,
                                          replaceOriginal=False)
                cmds.delete(node)
                result.changed.extend(cmds.ls(pieces, long=True))
            if len(result.changed) == len(items):
                raise ValueError('所选曲线没有交点。')
        elif mode == 'to_polygon':
            for node in items:
                points, closed = _curve_points(node)
                if not closed or len(points) < 3:
                    result.skipped[node] = '曲线未闭合或点数不足。'
                    continue
                face = cmds.polyCreateFacet(point=[(p.x, p.y, p.z) for p in points], constructionHistory=False,
                                            name=node.rsplit('|', 1)[-1] + '_poly')[0]
                cmds.sets(face, edit=True, forceElement='initialShadingGroup')
                cmds.xform(face, centerPivots=True)
                result.changed.append(cmds.ls(face, long=True)[0])
        else:
            for node in items:
                shape = _curve_shape(node)
                degree, form, spans = (cmds.getAttr(shape + '.' + a) for a in ('degree', 'form', 'spans'))
                if mode == 'close':
                    if form != 0:
                        result.skipped[node] = '曲线已闭合。'
                        continue
                    cmds.closeCurve(node, constructionHistory=False, preserveShape=0 if degree == 3 else 1,
                                    replaceOriginal=True, blendBias=0.5, blendKnotInsertion=degree == 3,
                                    parameter=0.1)
                elif mode == 'double_cvs':
                    cmds.rebuildCurve(node, constructionHistory=False, replaceOriginal=True, rebuildType=0,
                                      endKnots=1, keepRange=2, keepControlPoints=False, keepEndPoints=True,
                                      keepTangents=False, spans=spans * 2, degree=degree, tolerance=0.01)
                else:
                    count = len(cmds.ls(shape + '.cv[*]', flatten=True))
                    cmds.rebuildCurve(node, constructionHistory=False, replaceOriginal=True, rebuildType=0,
                                      endKnots=1, keepRange=1, keepControlPoints=False, keepEndPoints=True,
                                      keepTangents=True, spans=count * 2, degree=1, tolerance=0.01)
                result.changed.append(node)
    if not result.changed:
        raise ValueError('没有可处理的曲线：' + '；'.join(result.skipped.values()))
    result.message = f'已处理 {len(result.changed)} 条曲线。'
    return result


def bevel_points(points, corners, offset, segments, fraction=False, closed=False):
    """Replace each corner point with a quadratic Bezier arc (CpCurveBevel.compute, Nodes 146-268).

    Anchors sit `offset` along each neighbour direction (or that fraction of the neighbour
    distance); the arc (1-t)^2 A + 2t(1-t) M + t^2 C has `segments` spans.
    """
    from maya.api import OpenMaya as om
    count = len(points)
    result = []
    for index, point in enumerate(points):
        middle = om.MVector(point)
        if index not in corners or (not closed and index in (0, count - 1)):
            result.append(middle)
            continue
        left = om.MVector(points[(index - 1) % count]) - middle
        right = om.MVector(points[(index + 1) % count]) - middle
        if fraction:
            a, c = middle + left * offset, middle + right * offset
        else:
            a = middle + left.normal() * min(offset, left.length())
            c = middle + right.normal() * min(offset, right.length())
        for step in range(segments + 1):
            t = step / float(segments)
            result.append(a * (1 - t) ** 2 + middle * (2 * t * (1 - t)) + c * t ** 2)
    return result


def curve_bevel(offset=0.2, segments=4, fraction=False, nodes=None):
    """Round the selected CVs of a linear curve (cpCurveCham MEL 827-855, CpCurveBevel node).

    The CreasePlus node keeps the bevel live; this rebuilds the curve once as a linear curve.
    With no CVs selected all inner corners are rounded.
    """
    from maya.api import OpenMaya as om
    cmds = commands()
    if offset <= 0 or segments < 1:
        raise ValueError('倒角距离应大于 0，段数至少为 1。')
    if fraction and offset > 0.5:
        raise ValueError('按比例时距离不应超过 0.5。')
    parts = selection_parts(nodes, 'nurbsCurve')
    if not parts:
        raise ValueError('请选择线性曲线或其上的控制点。')
    require_editable(list(parts))
    result = ModelingResult()
    with atomic_undo_group('曲线拐角倒角'):
        for node, part in parts.items():
            shape = _curve_shape(node)
            if cmds.getAttr(shape + '.degree') != 1:
                result.skipped[node] = '只处理一次（线性）曲线。'
                continue
            selection = om.MSelectionList()
            selection.add(shape)
            fn = om.MFnNurbsCurve(selection.getDagPath(0))
            closed = fn.form != om.MFnNurbsCurve.kOpen
            points = list(fn.cvPositions(om.MSpace.kObject))
            if closed and points[0].isEquivalent(points[-1]):
                points = points[:-1]
            corners = set(part['cv']) if part['cv'] else set(range(len(points)))
            new = bevel_points(points, corners, offset, segments, fraction, closed)
            if closed:
                new.append(new[0])
            created = cmds.curve(degree=1, point=[(p.x, p.y, p.z) for p in new])
            new_shape = cmds.listRelatives(created, shapes=True, fullPath=True)[0]
            cmds.connectAttr(new_shape + '.worldSpace[0]', shape + '.create', force=True)
            cmds.delete(shape, constructionHistory=True)
            cmds.delete(created)
            result.changed.append(node)
            result.details.append({'curve': node, 'cvs': len(new)})
    if not result.changed:
        raise ValueError('没有可处理的曲线：' + '；'.join(result.skipped.values()))
    result.message = f'已倒角 {len(result.changed)} 条曲线。'
    return result


def _extrude_curve_solid(curve, axis, box):
    """Closed polygon prism from a planar curve across the bbox (creasePlusCurveSlice, Core 1552-1688)."""
    cmds = commands()
    points, closed = _curve_points(curve)
    if not closed or len(points) < 3:
        raise ValueError('切片曲线必须闭合。')
    index = AXIS_INDEX[axis]
    depth = (box[index + 3] - box[index]) * 1.2 + 1e-3
    start = (box[index] + box[index + 3]) * .5 - depth * .5
    ring = []
    for point in points:
        p = [point.x, point.y, point.z]
        p[index] = start
        ring.append(tuple(p))
    face = cmds.polyCreateFacet(point=ring, constructionHistory=False)[0]
    shift = [0.0, 0.0, 0.0]
    shift[index] = depth
    cmds.polyExtrudeFacet(face + '.f[0]', translate=shift, constructionHistory=False)
    from .mesh_modeling import _signed_volume
    if _signed_volume(face) < 0:
        cmds.polyNormal(face, normalMode=0, userNormalMode=0, constructionHistory=False)
    cmds.delete(face, constructionHistory=True)
    return cmds.ls(face, long=True)[0]


def curve_slice(axis='y', soft_angle=40.0, nodes=None):
    """Slice meshes with a closed curve extruded along a world axis into outside/inside pieces.

    creasePlusCurveSlice (Core 1552-1688) / cpMeshSlicer (MEL 626-682) extrude the curve along
    the camera-dominant axis through the mesh, then panel bool (difference + intersection,
    cpPanelBool 598-624). The axis is a parameter here; the split reuses mesh.boolean_split.
    """
    from .mesh_modeling import split_boolean
    cmds = commands()
    if axis not in AXIS_INDEX:
        raise ValueError('请选择挤出轴向。')
    items = transforms(nodes, None, '请选择要切片的模型和一条闭合曲线。')
    curves = [n for n in items if shapes(n, 'nurbsCurve')]
    meshes = [n for n in items if shapes(n, 'mesh')]
    if len(curves) != 1 or not meshes:
        raise ValueError('请选择要切片的模型和一条闭合曲线。')
    require_editable(meshes)
    result = ModelingResult()
    with atomic_undo_group('曲线切片'):
        for mesh in meshes:
            solid = _extrude_curve_solid(curves[0], axis, world_bbox(mesh))
            pieces = split_boolean(keep_cutters=False, soft_angle=soft_angle, nodes=[mesh, solid])
            result.changed.extend(pieces.changed)
    result.message = f'已切出 {len(result.changed)} 个部分。'
    return result



# ---------------------------------------------------------------- batch 036: live hard bevel, history bake, attrs

LIVE_LINK = 'hsHbLiveResult'


def _live_pair(node):
    """(cage, result) when node is either side of a live hard bevel, else None."""
    cmds = commands()
    if cmds.attributeQuery(LIVE_LINK, node=node, exists=True):
        found = cmds.listConnections(f'{node}.{LIVE_LINK}', source=True, destination=False) or []
        if found:
            return node, cmds.ls(found[0], long=True)[0]
    for plug in cmds.listConnections(node + '.message', plugs=True, source=False, destination=True) or []:
        owner, attr = plug.split('.', 1)
        if attr == LIVE_LINK:
            return cmds.ls(owner, long=True)[0], node
    return None


def hard_bevel_live(action='create', offset=0.15, segments=1, mitering='auto', chamfer=True, nodes=None):
    """Hard-edge bevel that follows later edits of the source mesh (the cage).

    creasePlusHBevelLive (CreasePlusCore.py 1059-1194) keeps the original shape as a cage and
    feeds it through polyBevel3; the plugin node CpHeIds (CreasePlusNodes.py 379-465) recomputes
    the hard-edge id list whenever the vertex/face/normal count changes. Maya 2025 polyBevel3 has
    filterHardEdges: with inputComponents 'e[*]' the node itself bevels only the current hard
    edges, so topology and hard/soft edits on the cage update the result without a plugin.
    The result follows the cage through cage.worldMatrix -> result.offsetParentMatrix (the
    original connects translate/rotate/scale). bake = creasePlusBakeHBL (Core 856-900): delete the
    bevel history, drop the cage and leave the result in its place; remove deletes the result.
    """
    cmds = commands()
    if action not in ('create', 'bake', 'remove'):
        raise ValueError('请选择操作。')
    if offset < 0 or segments < 1 or mitering not in MITERING:
        raise ValueError('偏移不能为负，段数至少为 1，并选择斜接方式。')
    items = transforms(nodes, 'mesh', '请选择模型。')
    result = ModelingResult()
    if action != 'create':
        pairs = list(dict.fromkeys(p for p in (_live_pair(n) for n in items) if p))
        if not pairs:
            raise ValueError('所选模型不是实时硬边倒角的源模型或结果。')
        require_editable([n for p in pairs for n in p])
        with atomic_undo_group('实时硬边倒角', restore_selection=False):
            for cage, live in pairs:
                if action == 'remove':
                    shape = shapes(cage, 'mesh')[0]
                    cmds.delete(live)
                    cmds.setAttr(shape + '.overrideShading', 1)
                    cmds.setAttr(shape + '.overrideEnabled', 0)
                    for name in (LIVE_LINK,) + BEVEL_ATTRS:
                        if cmds.attributeQuery(name, node=cage, exists=True):
                            cmds.deleteAttr(cage, attribute=name)
                    result.changed.append(cage)
                    continue
                name = cage.rsplit('|', 1)[-1]
                parent = cmds.listRelatives(cage, parent=True, fullPath=True)
                matrix = cmds.xform(live, query=True, worldSpace=True, matrix=True)
                cmds.disconnectAttr(cage + '.worldMatrix[0]', live + '.offsetParentMatrix')
                cmds.setAttr(live + '.offsetParentMatrix', [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1],
                             type='matrix')
                cmds.xform(live, worldSpace=True, matrix=matrix)
                cmds.delete(live, constructionHistory=True)
                live_id = commands().ls(live, uuid=True)[0]
                cmds.delete(cage)
                live = cmds.ls(live_id, long=True)[0]
                if parent and cmds.objExists(parent[0]):
                    live = cmds.parent(live, parent[0])[0]
                live = cmds.ls(cmds.rename(live, name), long=True)[0]
                result.changed.append(live)
            cmds.select(result.changed)
        result.message = f'已处理 {len(result.changed)} 个实时硬边倒角（{action}）。'
        return result
    for node in items:
        if _live_pair(node):
            raise ValueError(f'{node} 已经是实时硬边倒角的一部分。')
    require_editable(items)
    with atomic_undo_group('实时硬边倒角', restore_selection=False):
        for cage in items:
            shape = shapes(cage, 'mesh')[0]
            name = cage.rsplit('|', 1)[-1].rsplit(':', 1)[-1]
            live = cmds.createNode('transform', name=name + '_hbLive')
            live_shape = cmds.createNode('mesh', name=name + '_hbLiveShape', parent=live)
            bevel = cmds.createNode('polyBevel3', name='hsLiveBevel#')
            for attr, value in (('offsetAsFraction', 0), ('autoFit', 1), ('chamfer', chamfer), ('segments', segments),
                                ('offset', offset), ('worldSpace', 1), ('smoothingAngle', 180),
                                ('subdivideNgons', 1), ('mitering', MITERING[mitering]), ('angleTolerance', 180),
                                ('mergeVertices', 1), ('mergeVertexTolerance', 1e-4), ('filterHardEdges', 1)):
                cmds.setAttr(f'{bevel}.{attr}', value)
            cmds.setAttr(bevel + '.inputComponents', 1, 'e[*]', type='componentList')
            cmds.connectAttr(shape + '.outMesh', bevel + '.inputPolymesh')
            cmds.connectAttr(shape + '.worldMatrix[0]', bevel + '.inputMatrix')
            cmds.connectAttr(bevel + '.output', live_shape + '.inMesh')
            cmds.connectAttr(cage + '.worldMatrix[0]', live + '.offsetParentMatrix')
            engines = cmds.listConnections(shape, type='shadingEngine') or ['initialShadingGroup']
            cmds.sets(live_shape, edit=True, forceElement=engines[0])
            for attr, value in (('overrideEnabled', 1), ('overrideShading', 0), ('overrideColor', 5)):
                cmds.setAttr(f'{shape}.{attr}', value)
            if not cmds.attributeQuery(LIVE_LINK, node=cage, exists=True):
                cmds.addAttr(cage, longName=LIVE_LINK, attributeType='message')
            cmds.connectAttr(live + '.message', f'{cage}.{LIVE_LINK}', force=True)
            plug = _add_attr(cage, 'hOffset', attributeType='double', minValue=0, defaultValue=offset)
            cmds.setAttr(plug, offset)
            cmds.connectAttr(plug, bevel + '.offset', force=True)
            plug = _add_attr(cage, 'hDivisions', attributeType='long', minValue=1, defaultValue=segments)
            cmds.setAttr(plug, segments)
            cmds.connectAttr(plug, bevel + '.segments', force=True)
            plug = _add_attr(cage, 'hMitering', attributeType='enum', enumName='Auto=0:Uniform=1:Patch=2:Radial=3:None=4')
            cmds.setAttr(plug, MITERING[mitering])
            cmds.connectAttr(plug, bevel + '.mitering', force=True)
            result.changed.append(cage)
            result.details.append({'cage': cage, 'result': cmds.ls(live, long=True)[0], 'bevel': bevel})
        cmds.select(result.changed)
    result.message = f'已为 {len(result.changed)} 个模型建立实时硬边倒角；编辑源模型（线框显示）即可更新结果。'
    return result


def bake_history_node(node='', nodes=None):
    """Freeze everything up to a history node into an intermediate mesh; later history stays live.

    cpNodBaker (CreasePlus.mel 156-202): take the plug the node feeds, insert a new mesh shape
    between node and that plug, delete the new shape's history and make it intermediate. Used to
    bake a boolean (or any operation) without losing the nodes added after it.
    """
    cmds = commands()
    if node:
        names = node.split() if isinstance(node, str) else list(node)
    else:
        names = cmds.ls(selection=True) if nodes is None else (cmds.ls(nodes) if nodes else [])
        names = [n for n in names or [] if not cmds.ls(n, dag=True)]
    found = cmds.ls(names) or []
    if not found:
        raise ValueError('请填写或选择一个历史节点（例如 polyCBoolOp、polyBevel3）。')
    work = []
    for history in found:
        pairs = cmds.listConnections(history, source=False, destination=True, plugs=True, connections=True) or []
        link = next(((s, d) for s, d in zip(pairs[0::2], pairs[1::2]) if cmds.getAttr(s, type=True) == 'mesh'), None)
        if not link:
            raise ValueError(f'{history} 没有直接连接到下游的模型数据，请直接删除历史。')
        shape = next((n for n in cmds.ls(cmds.listHistory(history, future=True) or [], long=True)
                      if cmds.nodeType(n) == 'mesh' and not cmds.getAttr(n + '.intermediateObject')), None)
        if not shape:
            raise ValueError(f'{history} 的下游没有可见的多边形形状。')
        owner = cmds.listRelatives(shape, parent=True, fullPath=True)[0]
        require_editable([owner, history])
        work.append((history, link, owner, shape))
    result = ModelingResult()
    with atomic_undo_group('烘焙历史节点'):
        for history, (source, target), owner, shape in work:
            baked = cmds.createNode('mesh', name=shape.rsplit('|', 1)[-1] + 'Baked#', parent=owner)
            cmds.disconnectAttr(source, target)
            cmds.connectAttr(source, baked + '.inMesh')
            cmds.connectAttr(baked + '.outMesh', target)
            cmds.delete(baked, constructionHistory=True)
            cmds.setAttr(baked + '.intermediateObject', 1)
            result.changed.append(owner)
            result.details.append({'node': history, 'baked': cmds.ls(baked, long=True)[0]})
    result.message = f'已烘焙 {len(result.changed)} 个历史节点及其上游，之后的历史保留。'
    return result


def clear_custom_attributes(nodes=None):
    """Delete all user-defined attributes on the selected objects (cpCleanAttrs, CreasePlus.mel 893-905).

    Components resolve to their objects. Locked attributes are skipped and reported.
    """
    cmds = commands()
    items = cmds.ls(selection=True, long=True) if nodes is None else (cmds.ls(nodes, long=True) if nodes else [])
    owners = []
    for item in cmds.ls(items or [], objectsOnly=True, long=True) or []:
        if cmds.objectType(item, isAType='shape'):
            item = cmds.listRelatives(item, parent=True, fullPath=True)[0]
        owners.append(item)
    owners = list(dict.fromkeys(owners))
    if not owners:
        raise ValueError('请选择物体或其组件。')
    require_editable(owners)
    result = ModelingResult()
    with atomic_undo_group('清理自定义属性'):
        for owner in owners:
            removed = []
            for attr in cmds.listAttr(owner, userDefined=True) or []:
                if '.' in attr or not cmds.attributeQuery(attr, node=owner, exists=True):
                    continue
                if cmds.attributeQuery(attr, node=owner, listParent=True):
                    continue
                if cmds.getAttr(f'{owner}.{attr}', lock=True):
                    result.skipped[f'{owner}.{attr}'] = '属性已锁定。'
                    continue
                cmds.deleteAttr(owner, attribute=attr)
                removed.append(attr)
            if removed:
                result.changed.append(owner)
                result.details.append({'node': owner, 'removed': removed})
    result.message = f'已清理 {len(result.changed)} 个物体的自定义属性。'
    return result
