"""Boolean, cutting, pivot, mirror, edge selection and MD cloth tools (batch 024).

Sources (read only, independently reimplemented):
- KTools v1.00, Klaudio Ladavac (MSTools/建模/KTools_v1.00.mel, 1129 lines; header asks not to share
  or modify, so no code is copied).
- 实体多边形剪切工具, 老船@动画吧 (animate8/建模/maya多边形切割工具.mel, 201 lines).
- 劲爆羊牌快速处理MD布料模型2.0 (MSTools/建模/一键处理MD布料.mel, 162 lines).
"""
import math

from ..host.scene import atomic_undo_group, commands
from .modeling_common import (ModelingResult, by_uuid, mesh_fn, mesh_transform, require_editable, shapes,
                              transforms, uuid_of, world_bbox)

BOOL_OPS = {'union': 1, 'difference': 2, 'intersection': 3}
AXIS_INDEX = {'x': 0, 'y': 1, 'z': 2}


def _short(node):
    return node.rsplit('|', 1)[-1].rsplit(':', 1)[-1]


def _mesh_nodes(nodes, minimum, message):
    items = transforms(nodes, 'mesh', message)
    if len(items) < minimum:
        raise ValueError(message)
    require_editable(items)
    return items


def _finish(node, soft_angle):
    """Soft/hard edges by angle and delete history (KTools Difference_D lines 26-36)."""
    cmds = commands()
    if soft_angle is not None and soft_angle >= 0:
        cmds.polySoftEdge(node, angle=soft_angle, constructionHistory=False)
    cmds.delete(node, constructionHistory=True)


def _bool(main, cutters, operation, history=False):
    cmds = commands()
    result = cmds.polyCBoolOp(main, *cutters, operation=operation, constructionHistory=history,
                              preserveColor=True, classification=1)
    return cmds.ls(result[0], long=True)[0]


def _is_open(node):
    from maya.api import OpenMaya as om
    it = om.MItMeshEdge(_dag(node))
    while not it.isDone():
        if it.onBoundary():
            return True
        it.next()
    return False


def _dag(node):
    from maya.api import OpenMaya as om
    selection = om.MSelectionList()
    selection.add(shapes(node, 'mesh')[0])
    return selection.getDagPath(0)


def _signed_volume(node):
    from maya.api import OpenMaya as om
    fn = mesh_fn(node)
    points = fn.getPoints(om.MSpace.kWorld)
    _, vertices = fn.getTriangles()
    total = 0.0
    for i in range(0, len(vertices), 3):
        a, b, c = (om.MVector(points[vertices[i + k]]) for k in range(3))
        total += a * (b ^ c)
    return total / 6.0


def _slab(plane, thickness, direction=None):
    """Turn an open cutting surface into a closed solid on its normal side.

    The MD cloth tool (lines 129-132) extrudes the flat pattern by translateZ 30 before the
    boolean; here the faces are extruded, the open border closed and normals made outward.
    """
    cmds = commands()
    dup = cmds.duplicate(plane, returnRootsOnly=True)[0]
    dup = cmds.parent(dup, world=True)[0] if cmds.listRelatives(dup, parent=True) else dup
    dup = cmds.ls(dup, long=True)[0]
    faces = dup + '.f[*]'
    if direction is None:
        cmds.polyExtrudeFacet(faces, keepFacesTogether=True, localTranslateZ=thickness, constructionHistory=False)
    else:
        cmds.polyExtrudeFacet(faces, keepFacesTogether=True, translate=[v * thickness for v in direction],
                              constructionHistory=False)
    cmds.polyCloseBorder(dup, constructionHistory=False)
    if _signed_volume(dup) < 0:
        cmds.polyNormal(dup, normalMode=0, userNormalMode=0, constructionHistory=False)
    cmds.delete(dup, constructionHistory=True)
    return dup


def boolean(operation='difference', soft_angle=45.0, live=False, nodes=None):
    """Boolean the first selected mesh with the others.

    KTools Difference_D (lines 26-36): polyCBoolOp difference, polySoftEdge 45, delete history.
    KTools DifBox (lines 47-83): keep history, make the cutter shapes visible again as bounding
    boxes (overrideLevelOfDetail 1) and group them, so the cut stays editable. live=True does
    the same; mesh.boolean_bake ends the live state (ClearBox).
    """
    cmds = commands()
    if operation not in BOOL_OPS:
        raise ValueError('请选择布尔运算方式。')
    items = _mesh_nodes(nodes, 2, '请先选择主体模型，再选择一个或多个切割模型。')
    main, cutters = items[0], items[1:]
    name = _short(main) + '_bool'
    result = ModelingResult()
    with atomic_undo_group('多边形布尔'):
        cutter_ids = [uuid_of(n) for n in cutters]
        node = _bool(main, cutters, BOOL_OPS[operation], history=live)
        node = cmds.rename(node, name)
        node_id = uuid_of(node)
        if live:
            cutters = [by_uuid(i) for i in cutter_ids if by_uuid(i)]
            for cutter in cutters:
                for shape in cmds.listRelatives(cutter, shapes=True, fullPath=True, type='mesh') or []:
                    cmds.setAttr(shape + '.intermediateObject', 0)
                    cmds.setAttr(shape + '.overrideEnabled', 1)
                    cmds.setAttr(shape + '.overrideLevelOfDetail', 1)
            if cutters:
                group = cmds.group(cutters, world=True, name=name + '_cutters')
                cmds.xform(group, centerPivots=True)
                result.details.append(cmds.ls(group, long=True)[0])
            if soft_angle is not None and soft_angle >= 0:
                cmds.polySoftEdge(by_uuid(node_id), angle=soft_angle)
        else:
            _finish(node, soft_angle)
        result.changed.append(by_uuid(node_id))
    result.message = f'布尔运算完成：{_short(result.changed[0])}。'
    return result


def bake_boolean(nodes=None):
    """Delete the history of a live boolean and remove its cutters (KTools ClearBox, lines 128-158)."""
    cmds = commands()
    items = _mesh_nodes(nodes, 1, '请选择布尔结果模型。')
    result = ModelingResult()
    with atomic_undo_group('烘焙布尔结果'):
        for node in items:
            history = cmds.listHistory(node) or []
            bools = cmds.ls(history, type='polyCBoolOp')
            if not bools:
                result.skipped[node] = '模型没有布尔历史。'
                continue
            inputs = cmds.listConnections(bools[0] + '.inputPoly', source=True, destination=False, shapes=True) or []
            owners = [cmds.listRelatives(s, parent=True, fullPath=True)[0] for s in cmds.ls(inputs, long=True)]
            owner_ids = [uuid_of(o) for o in dict.fromkeys(owners)]
            node_id = uuid_of(node)
            cmds.delete(node, constructionHistory=True)
            for owner in filter(None, (by_uuid(i) for i in owner_ids)):
                if owner == by_uuid(node_id):
                    continue
                group = cmds.listRelatives(owner, parent=True, fullPath=True)
                cmds.delete(owner)
                if group and cmds.objExists(group[0]) and not cmds.listRelatives(group[0], children=True):
                    cmds.delete(group[0])
            result.changed.append(by_uuid(node_id))
    result.message = f'已烘焙 {len(result.changed)} 个布尔结果。'
    return result


def create_cut_plane(divisions=25, axis='y', nodes=None):
    """Create a subdivided cutting plane over each selected mesh.

    Original createPlane (lines 129-199): plane size = 1.5 x the largest bounding box side,
    divisions from the field (default 25), axis Y, placed at the object's rotate pivot, history
    deleted and transforms frozen. The divisions let the plane be sculpted into a crack.
    """
    cmds = commands()
    if divisions < 1:
        raise ValueError('段数至少为 1。')
    if axis not in AXIS_INDEX:
        raise ValueError('请选择平面法线轴。')
    items = transforms(nodes, 'mesh', '请选择实体多边形模型。')
    normal = [0, 0, 0]
    normal[AXIS_INDEX[axis]] = 1
    result = ModelingResult()
    with atomic_undo_group('创建切割平面', restore_selection=False):
        for node in items:
            box = world_bbox(node)
            size = max(box[3] - box[0], box[4] - box[1], box[5] - box[2]) * 1.5
            plane = cmds.polyPlane(width=size, height=size, subdivisionsX=divisions, subdivisionsY=divisions,
                                   axis=normal, createUVs=1, constructionHistory=False,
                                   name=_short(node) + '_cutPlane')[0]
            pivot = cmds.xform(node, query=True, worldSpace=True, rotatePivot=True)
            cmds.xform(plane, worldSpace=True, translation=pivot)
            cmds.makeIdentity(plane, apply=True, translate=True, rotate=True, scale=True)
            result.changed.append(cmds.ls(plane, long=True)[0])
        cmds.select(result.changed)
    result.message = f'已创建 {len(result.changed)} 个切割平面。'
    return result


def split_boolean(keep_cutters=False, soft_angle=40.0, nodes=None):
    """Split the first selected mesh into the parts outside and inside the cutters.

    KTools BooleanDIF_INT (lines 172-197) and Quick Slicer (lines 1049-1127) produce the
    difference and the intersection pieces; the plane cutter tool crackMeCode (lines 75-124)
    cuts a solid with a (sculpted) plane into two solid pieces and centres their pivots.
    Open cutters (planes) are thickened on their normal side before the boolean.
    """
    cmds = commands()
    items = _mesh_nodes(nodes, 2, '请先选择主体模型，再选择切割模型或切割平面。')
    main, cutters = items[0], items[1:]
    box = world_bbox(main)
    thickness = max(1e-3, math.dist(box[:3], box[3:]) * 2)
    name = _short(main)
    result = ModelingResult()
    with atomic_undo_group('布尔切分模型'):
        main_id = uuid_of(main)
        cutter_ids = [uuid_of(c) for c in cutters]
        solids = [_slab(c, thickness) if _is_open(c) else None for c in cutters]
        solid_ids = [uuid_of(s) if s else None for s in solids]
        pieces = []
        for operation, suffix in ((2, '_outside'), (3, '_inside')):
            work = [cmds.duplicate(by_uuid(main_id), returnRootsOnly=True)[0]]
            for cutter_id, solid_id in zip(cutter_ids, solid_ids):
                work.append(cmds.duplicate(by_uuid(solid_id or cutter_id), returnRootsOnly=True)[0])
            work = [cmds.ls(n, long=True)[0] for n in work]
            piece = _bool(work[0], work[1:], operation)
            piece = cmds.rename(piece, name + suffix)
            _finish(piece, soft_angle)
            cmds.xform(piece, centerPivots=True)
            pieces.append(uuid_of(piece))
        cmds.delete([by_uuid(i) for i in solid_ids if i])
        cmds.delete(by_uuid(main_id))
        if not keep_cutters:
            cmds.delete([by_uuid(i) for i in cutter_ids])
        result.changed = [by_uuid(i) for i in pieces]
    empty = [p for p in result.changed if not cmds.polyEvaluate(p, face=True)]
    result.message = f'已切分为 {len(result.changed)} 个部分。' + ('其中有空结果，请检查切割物体的位置。' if empty else '')
    return result


def bake_pivot(nodes=None):
    """Keep the shape, set translate to the bbox centre and keep the world rotation.

    KTools BakePivot (lines 397-442): delete history, centre pivot, read world position and
    rotation, move the object to the origin with zero rotation, freeze translate and rotate,
    then restore translate and rotate. Renaming to polyMesh# is not repeated.
    """
    cmds = commands()
    items = _mesh_nodes(nodes, 1, '请选择模型。')
    result = ModelingResult()
    with atomic_undo_group('烘焙枢轴'):
        for node in items:
            cmds.delete(node, constructionHistory=True)
            cmds.xform(node, centerPivots=True)
            position = cmds.xform(node, query=True, worldSpace=True, rotatePivot=True)
            rotation = cmds.xform(node, query=True, worldSpace=True, rotation=True)
            cmds.xform(node, worldSpace=True, rotation=(0, 0, 0))
            cmds.move(0, 0, 0, node, absolute=True, worldSpace=True, rotatePivotRelative=True)
            cmds.makeIdentity(node, apply=True, translate=True, rotate=True, scale=False, preserveNormals=True)
            cmds.xform(node, worldSpace=True, rotation=rotation)
            cmds.move(*position, node, absolute=True, worldSpace=True, rotatePivotRelative=True)
            result.changed.append(node)
    result.message = f'已烘焙 {len(result.changed)} 个模型的枢轴。'
    return result


def _reflect(node, axis, pivot):
    """World matrix reflected across the plane through pivot normal to axis."""
    from maya.api import OpenMaya as om
    cmds = commands()
    matrix = om.MMatrix(cmds.xform(node, query=True, worldSpace=True, matrix=True))
    scale = [1.0, 1.0, 1.0]
    scale[AXIS_INDEX[axis]] = -1.0
    mirror = om.MTransformationMatrix()
    mirror.setScale(scale, om.MSpace.kTransform)
    to_origin = om.MTransformationMatrix()
    to_origin.setTranslation(om.MVector(*pivot) * -1, om.MSpace.kTransform)
    back = om.MTransformationMatrix()
    back.setTranslation(om.MVector(*pivot), om.MSpace.kTransform)
    return list(matrix * to_origin.asMatrix() * mirror.asMatrix() * back.asMatrix())


def flip_mirror(mode='flip_world', axis='x', pivot='center', nodes=None):
    """Flip in place or mirror as a copy or instance along a world axis.

    KTools buttonCmdX/Y/Z (lines 502-615): 'Flip - World' freezes, centres the pivot, sets
    scale -1 and freezes again; 'Mirror - as Copy' groups the selection with a centred pivot,
    duplicates and scales the group by -1, then freezes rotate and scale. L_FlipX/Y/Z
    (lines 617-663) negate the local scale and freeze scale. InstanceX/Y/Z (lines 665-714)
    mirror an instance. pivot 'center' uses the selection bbox centre, 'world' the origin.
    """
    cmds = commands()
    if mode not in ('flip_world', 'flip_local', 'mirror_copy', 'mirror_instance'):
        raise ValueError('请选择翻转或镜像方式。')
    if axis not in AXIS_INDEX or pivot not in ('center', 'world'):
        raise ValueError('请选择轴向和镜像中心。')
    items = _mesh_nodes(nodes, 1, '请选择模型。')
    if pivot == 'world':
        centre = (0.0, 0.0, 0.0)
    else:
        box = cmds.exactWorldBoundingBox(items, calculateExactly=True)
        centre = [(box[i] + box[i + 3]) * .5 for i in range(3)]
    result = ModelingResult()
    with atomic_undo_group('翻转与镜像'):
        for node in items:
            if mode == 'flip_world':
                cmds.delete(node, constructionHistory=True)
                cmds.makeIdentity(node, apply=True, translate=True, rotate=True, scale=True, preserveNormals=True)
                cmds.xform(node, centerPivots=True)
                own = cmds.xform(node, query=True, worldSpace=True, rotatePivot=True)
                cmds.xform(node, worldSpace=True, matrix=_reflect(node, axis, own))
                cmds.makeIdentity(node, apply=True, translate=True, rotate=True, scale=True, preserveNormals=True)
                result.changed.append(node)
            elif mode == 'flip_local':
                cmds.delete(node, constructionHistory=True)
                cmds.xform(node, centerPivots=True)
                plug = node + '.scale' + axis.upper()
                cmds.setAttr(plug, -cmds.getAttr(plug))
                cmds.makeIdentity(node, apply=True, translate=False, rotate=False, scale=True, preserveNormals=True)
                result.changed.append(node)
            else:
                if mode == 'mirror_copy':
                    new = cmds.duplicate(node, returnRootsOnly=True)[0]
                else:
                    new = cmds.instance(node)[0]
                new = cmds.ls(new, long=True)[0]
                cmds.xform(new, worldSpace=True, matrix=_reflect(node, axis, centre))
                if mode == 'mirror_copy':
                    cmds.delete(new, constructionHistory=True)
                    cmds.makeIdentity(new, apply=True, translate=False, rotate=True, scale=True, preserveNormals=True)
                    cmds.xform(new, centerPivots=True)
                result.changed.append(new)
    result.message = f'已处理 {len(result.changed)} 个模型。'
    return result


def select_edges(mode='hard', max_angle=0.0, nodes=None):
    """Select hard edges, or nearly flat edges, inside the selected faces/edges or meshes.

    KTools HardEdges (lines 268-294) converts faces/edges to edges and keeps hard ones with
    polySelectConstraint -sm 1; DisolveEdges (lines 316-354) keeps edges whose adjacent faces
    differ by 0-N degrees (-a on -ab 0 N). The persistent marquee constraint modes are not kept.
    """
    from maya.api import OpenMaya as om
    cmds = commands()
    if mode not in ('hard', 'soft', 'flat'):
        raise ValueError('请选择边的类型。')
    if not 0 <= max_angle <= 180:
        raise ValueError('角度应在 0 到 180 之间。')
    items = cmds.ls(selection=True, long=True) if nodes is None else cmds.ls(nodes, long=True)
    if not items:
        raise ValueError('请选择模型、面或边。')
    components = cmds.polyListComponentConversion(items, toEdge=True) or []
    edges = cmds.ls(components, flatten=True, long=True)
    if not edges:
        raise ValueError('所选内容不包含多边形边。')
    chosen = []
    cache = {}
    for edge in edges:
        owner, index = edge.split('.e[')
        index = int(index[:-1])
        if owner not in cache:
            mesh = owner if cmds.nodeType(owner) == 'mesh' else shapes(owner, 'mesh')[0]
            selection = om.MSelectionList()
            selection.add(mesh)
            path = selection.getDagPath(0)
            cache[owner] = (om.MFnMesh(path), om.MItMeshEdge(path))
        fn, it = cache[owner]
        if mode in ('hard', 'soft'):
            if fn.isEdgeSmooth(index) == (mode == 'soft'):
                chosen.append(edge)
            continue
        it.setIndex(index)
        faces = it.getConnectedFaces()
        if len(faces) != 2:
            continue
        a, b = (fn.getPolygonNormal(f, om.MSpace.kWorld) for f in faces)
        if math.degrees(a.angle(b)) <= max_angle + 1e-6:
            chosen.append(edge)
    cmds.select(chosen, replace=True) if chosen else cmds.select(clear=True)
    result = ModelingResult(changed=chosen)
    result.message = f'已选择 {len(chosen)} 条边。'
    return result


def _border_angle_vertices(node, threshold):
    """Winged border vertices whose two edges are within threshold of a straight line."""
    from maya.api import OpenMaya as om
    path = _dag(node)
    it = om.MItMeshVertex(path)
    fn = om.MFnMesh(path)
    result = []
    while not it.isDone():
        if it.onBoundary() and it.numConnectedEdges() == 2:
            p = it.position(om.MSpace.kWorld)
            a, b = (fn.getPoint(v, om.MSpace.kWorld) for v in it.getConnectedVertices())
            if math.degrees((a - p).angle(b - p)) >= threshold:
                result.append(it.index())
        it.next()
    return result


def md_cloth_retopo(shaped='', flat='', cell_size=1.0, straight_angle=160.0, keep_history=False, nodes=None):
    """Rebuild a Marvelous Designer garment as an even quad grid wrapped onto the shaped mesh.

    Original 一键处理MD布料.mel: make_top_mesh (lines 66-107) creates a grid plane in XY over
    the flat pattern (1.2 x the pattern height, about one quad per unit); start_trans_mod
    (lines 125-160) extrudes a copy of the flat pattern along Z, intersects it with the grid,
    deletes border vertices whose neighbours are nearly straight (angle >= 160), transfers UVs
    from the flat pattern in world space, then transfers positions from the shaped garment in
    UV space. Here the grid covers both pattern width and height. Without loaded fields the
    selection gives the shaped mesh first and the flat pattern second.
    """
    cmds = commands()
    if not shaped or not flat:
        picked = transforms(nodes, 'mesh', '请载入成型布料模型和平面版片模型。')
        if len(picked) != 2:
            raise ValueError('请载入成型布料模型和平面版片模型，或按顺序选择这两个模型。')
        shaped, flat = shaped or picked[0], flat or picked[1]
    if cell_size <= 0:
        raise ValueError('网格尺寸应大于 0。')
    shaped = mesh_transform(shaped, '成型布料模型')
    flat = mesh_transform(flat, '平面版片模型')
    if shaped == flat:
        raise ValueError('成型模型和平面版片不能是同一个模型。')
    for node in (shaped, flat):
        if not cmds.polyUVSet(node, query=True, allUVSets=True):
            raise ValueError(f'{_short(node)} 没有 UV。')
    box = world_bbox(flat)
    width, height = box[3] - box[0], box[4] - box[1]
    if width <= 0 or height <= 0:
        raise ValueError('平面版片应位于 XY 平面内。')
    size_x, size_y = width * 1.2, height * 1.2
    depth = max(width, height)
    result = ModelingResult()
    with atomic_undo_group('MD 布料重新拓扑', restore_selection=False):
        grid = cmds.polyPlane(width=size_x, height=size_y, subdivisionsX=max(1, int(size_x / cell_size)),
                              subdivisionsY=max(1, int(size_y / cell_size)), axis=(0, 0, 1), createUVs=2,
                              constructionHistory=False)[0]
        cmds.xform(grid, worldSpace=True, translation=((box[0] + box[3]) * .5, (box[1] + box[4]) * .5,
                                                        box[5] + depth * .5))
        cmds.makeIdentity(grid, apply=True, translate=True)
        slab = _slab(flat, depth + (box[5] - box[2]), direction=(0, 0, 1))
        node = cmds.polyCBoolOp(grid, slab, operation=3, constructionHistory=False, classification=2)[0]
        node = cmds.rename(node, _short(shaped) + '_retopo')
        node_id = uuid_of(node)
        if not cmds.polyEvaluate(node, face=True):
            raise ValueError('网格与平面版片没有交集；请确认版片平放在 XY 平面。')
        straight = _border_angle_vertices(node, straight_angle)
        if straight:
            cmds.polyDelVertex([f'{node}.vtx[{i}]' for i in straight], constructionHistory=False)
        source_uv = cmds.polyUVSet(flat, query=True, currentUVSet=True)[0]
        target_uv = cmds.polyUVSet(by_uuid(node_id), query=True, currentUVSet=True)[0]
        cmds.transferAttributes(flat, by_uuid(node_id), transferPositions=0, transferNormals=0, transferUVs=2,
                                transferColors=0, sampleSpace=0, sourceUvSpace=source_uv,
                                targetUvSpace=target_uv, searchMethod=3)
        cmds.delete(by_uuid(node_id), constructionHistory=True)
        shaped_uv = cmds.polyUVSet(shaped, query=True, currentUVSet=True)[0]
        cmds.transferAttributes(shaped, by_uuid(node_id), transferPositions=1, transferNormals=0, transferUVs=0,
                                transferColors=0, sampleSpace=3, sourceUvSpace=shaped_uv,
                                targetUvSpace=target_uv, searchMethod=3)
        if not keep_history:
            cmds.delete(by_uuid(node_id), constructionHistory=True)
        # transferAttributes copies object-space positions; give the result the shaped mesh's transform.
        cmds.xform(by_uuid(node_id), worldSpace=True, matrix=cmds.xform(shaped, query=True, worldSpace=True, matrix=True))
        node = by_uuid(node_id)
        result.changed.append(node)
        result.details.append(('faces', cmds.polyEvaluate(node, face=True)))
        cmds.select(result.changed)
    result.message = f'已生成重新拓扑布料：{_short(result.changed[0])}，共 {result.details[0][1]} 个面。'
    return result
