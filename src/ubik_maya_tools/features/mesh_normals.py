"""Vertex normal editing and attribute transfer (batch 024).

Source (read only, independently reimplemented): NormalEditTool, Bread (QQ 21788985),
MSTools/建模/法线编辑助手.py, 453 lines, no license text. Writes go through
polyNormalPerVertex / polySoftEdge / polySetToFaceNormal / polyAverageNormal so that each
call is one Maya undo step; the original wrote some normals through MFnMesh (not undoable).
"""
from ..host.scene import atomic_undo_group, commands
from .modeling_common import ModelingResult, mesh_transform, require_editable, shapes

_CLIPBOARD = {}
AXES = {'x': (1, 0, 0), '-x': (-1, 0, 0), 'y': (0, 1, 0), '-y': (0, -1, 0), 'z': (0, 0, 1), '-z': (0, 0, -1)}


def _items(nodes, message='请选择模型或顶点、边、面。'):
    cmds = commands()
    items = cmds.ls(selection=True, long=True) if nodes is None else cmds.ls(nodes, long=True)
    items = [i for i in items if '.' in i or shapes(i, 'mesh') or cmds.nodeType(i) == 'mesh']
    if not items:
        raise ValueError(message)
    owners = list(dict.fromkeys(cmds.ls(items, objectsOnly=True, long=True)))
    require_editable(owners)
    return items, owners


def _convert(items, **kind):
    cmds = commands()
    return cmds.ls(cmds.polyListComponentConversion(items, **kind) or [], flatten=True, long=True)


def _normal(vertex):
    values = commands().polyNormalPerVertex(vertex, query=True, xyz=True)
    n = len(values) // 3
    v = [sum(values[i::3]) / n for i in range(3)]
    length = sum(c * c for c in v) ** .5 or 1.0
    return [c / length for c in v]


def _unit(v):
    length = sum(c * c for c in v) ** .5
    if length < 1e-12:
        raise ValueError('法线方向长度为 0。')
    return [c / length for c in v]


def _mesh_of(component):
    cmds = commands()
    owner = component.split('.', 1)[0]
    return owner if cmds.nodeType(owner) == 'mesh' else shapes(owner, 'mesh')[0]


def normal_state(operation='lock', angle=30.0, distance=0.1, nodes=None):
    """Lock, unlock, soften, harden, face-match, average or spherize vertex normals.

    Original methods: LockNoraml/UnlockNormal (lines 114-118, polyNormalPerVertex fn/ufn),
    SoftEdge/HardEdge (lines 120-126, polySoftEdge 180/0), matchingFace (line 149,
    polySetToFaceNormal), matchingFaceS (lines 151-194, average of the selected faces around
    each vertex), averageNormal (lines 207-210, polyAverageNormal with a distance),
    Dot (lines 333-373, normal = vertex minus mesh centroid). 'angle' uses polySoftEdge with the
    given angle (KTools hard edge editor uses 40).
    """
    cmds = commands()
    operations = ('lock', 'unlock', 'soft', 'hard', 'angle', 'to_face', 'face_average', 'average', 'spherical')
    if operation not in operations:
        raise ValueError('请选择法线操作。')
    if not 0 <= angle <= 180:
        raise ValueError('角度应在 0 到 180 之间。')
    items, owners = _items(nodes)
    result = ModelingResult(changed=owners)
    with atomic_undo_group('编辑法线'):
        if operation in ('lock', 'unlock'):
            verts = _convert(items, toVertex=True)
            cmds.polyNormalPerVertex(verts, **({'freezeNormal': True} if operation == 'lock' else {'unFreezeNormal': True}))
        elif operation in ('soft', 'hard', 'angle'):
            value = {'soft': 180, 'hard': 0}.get(operation, angle)
            edges = items if all('.' not in i for i in items) else _convert(items, toEdge=True)
            cmds.polySoftEdge(edges, angle=value, constructionHistory=False)
        elif operation == 'to_face':
            cmds.polySetToFaceNormal(_convert(items, toFace=True), setUserNormal=True)
        elif operation == 'face_average':
            faces = _convert(items, toFace=True) if any('.f[' in i for i in items) else []
            if not faces:
                raise ValueError('请选择面。')
            face_set = set(faces)
            for vertex in _convert(faces, toVertex=True):
                around = [f for f in _convert(vertex, toFace=True) if f in face_set]
                total = [0.0, 0.0, 0.0]
                for line in cmds.polyInfo(around, faceNormals=True):
                    for i, value in enumerate(line.split()[-3:]):
                        total[i] += float(value)
                cmds.polyNormalPerVertex(vertex, xyz=_unit(total))
        elif operation == 'average':
            if distance <= 0:
                raise ValueError('平均距离应大于 0。')
            cmds.polyAverageNormal(_convert(items, toVertex=True), prenormalize=True, postnormalize=True,
                                   allowZeroNormal=False, distance=distance, replaceNormalXYZ=(1, 0, 0))
        else:
            verts = _convert(items, toVertex=True)
            centres = {}
            for vertex in verts:
                mesh = _mesh_of(vertex)
                if mesh not in centres:
                    points = cmds.xform(mesh + '.vtx[*]', query=True, objectSpace=True, translation=True)
                    count = len(points) // 3
                    centres[mesh] = [sum(points[i::3]) / count for i in range(3)]
                p = cmds.xform(vertex, query=True, objectSpace=True, translation=True)
                cmds.polyNormalPerVertex(vertex, xyz=_unit([p[i] - centres[mesh][i] for i in range(3)]))
    result.message = '法线操作完成。'
    return result


def normal_direction(mode='set', axis='y', amount=0.1, target='', strength=0.5, nodes=None):
    """Set, nudge, scale or aim vertex normals (object space).

    Original up/down/left/right/front/back (lines 212-228) set a fixed axis; addX1..subZ5
    (lines 230-264) lock normals and add +-0.1/0.5 to one component; mulX1..mulZ5
    (lines 267-319) multiply one component by 1.1/1.5; LocatorDot/LocatorDot_2 (lines 375-449)
    blend each normal away from / toward a locator named "Create" by (dotvalue+1)/100.
    Here 'target' names any transform and 'strength' is the blend amount (0-1).
    """
    cmds = commands()
    if mode not in ('set', 'add', 'multiply', 'toward', 'away'):
        raise ValueError('请选择法线方向操作。')
    if axis not in AXES:
        raise ValueError('请选择轴向。')
    if mode in ('toward', 'away'):
        if not target or not cmds.objExists(target):
            raise ValueError('请载入目标物体。')
        if not 0 <= strength <= 1:
            raise ValueError('强度应在 0 到 1 之间。')
    items, owners = _items(nodes)
    verts = _convert(items, toVertex=True)
    index = 'xyz'.index(axis[-1])
    goal = cmds.xform(target, query=True, worldSpace=True, rotatePivot=True) if mode in ('toward', 'away') else None
    result = ModelingResult(changed=owners)
    with atomic_undo_group('调整法线方向'):
        if mode == 'add':
            cmds.polyNormalPerVertex(verts, freezeNormal=True)
        for vertex in verts:
            if mode == 'set':
                cmds.polyNormalPerVertex(vertex, xyz=AXES[axis])
                continue
            normal = _normal(vertex)
            if mode == 'add':
                normal[index] += amount
            elif mode == 'multiply':
                normal[index] *= amount
            else:
                from maya.api import OpenMaya as om
                mesh = _mesh_of(vertex)
                inverse = om.MMatrix(cmds.getAttr(mesh + '.worldInverseMatrix[0]'))
                local_goal = om.MPoint(*goal) * inverse
                p = cmds.xform(vertex, query=True, objectSpace=True, translation=True)
                aim = _unit([local_goal[i] - p[i] for i in range(3)])
                if mode == 'away':
                    aim = [-c for c in aim]
                normal = [normal[i] + (aim[i] - normal[i]) * strength for i in range(3)]
            cmds.polyNormalPerVertex(vertex, xyz=_unit(normal))
    result.message = f'已调整 {len(verts)} 个顶点的法线。'
    return result


def copy_normal(nodes=None):
    """Store the average normal of the selected vertices (copyNormal, lines 197-200)."""
    items, _ = _items(nodes, '请选择要复制法线的顶点。')
    verts = _convert(items, toVertex=True)
    normals = [_normal(v) for v in verts]
    _CLIPBOARD['normal'] = _unit([sum(n[i] for n in normals) for i in range(3)])
    result = ModelingResult(details=[tuple(round(c, 4) for c in _CLIPBOARD['normal'])])
    result.message = '已复制法线：' + ' '.join(f'{c:.3f}' for c in _CLIPBOARD['normal'])
    return result


def paste_normal(nodes=None):
    """Apply the stored normal to the selected vertices (pasteNormal, lines 202-204)."""
    if 'normal' not in _CLIPBOARD:
        raise ValueError('请先复制法线。')
    items, owners = _items(nodes, '请选择要粘贴法线的顶点。')
    verts = _convert(items, toVertex=True)
    with atomic_undo_group('粘贴法线'):
        commands().polyNormalPerVertex(verts, xyz=_CLIPBOARD['normal'])
    return ModelingResult(changed=owners, message=f'已粘贴到 {len(verts)} 个顶点。')


def transfer_attributes(source='', attribute='normals', sample_space='world', keep_history=False, nodes=None):
    """Transfer normals, positions or UVs from a source mesh to the selected meshes.

    Original ModelTransmit / VertexTransfer (lines 128-135): transferAttributes from the first
    selected object to the second with transferNormals=1 or transferPositions=1.
    """
    cmds = commands()
    if attribute not in ('normals', 'positions', 'uvs'):
        raise ValueError('请选择传递内容。')
    spaces = {'world': 0, 'local': 1, 'uv': 3, 'component': 4}
    if sample_space not in spaces:
        raise ValueError('请选择采样空间。')
    if not source:
        raise ValueError('请载入来源模型。')
    source = mesh_transform(source, '来源模型')
    items, owners = _items(nodes, '请选择目标模型。')
    targets = [o if cmds.nodeType(o) != 'mesh' else cmds.listRelatives(o, parent=True, fullPath=True)[0] for o in owners]
    targets = [t for t in dict.fromkeys(targets) if t != source]
    if not targets:
        raise ValueError('请选择来源以外的目标模型。')
    flags = {'transferNormals': int(attribute == 'normals'), 'transferPositions': int(attribute == 'positions'),
             'transferUVs': 2 if attribute == 'uvs' else 0, 'transferColors': 0}
    result = ModelingResult()
    with atomic_undo_group('传递模型属性'):
        for target in targets:
            cmds.transferAttributes(source, target, sampleSpace=spaces[sample_space], searchMethod=3, **flags)
            if not keep_history:
                cmds.delete(target, constructionHistory=True)
            result.changed.append(target)
    result.message = f'已向 {len(result.changed)} 个模型传递属性。'
    return result
