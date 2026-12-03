"""UV transfer, UV problem checks and the checker preview material.

Sources (read only, independent implementations):
- 不同拓扑传递UV工具.mel L5-11: transferAttributes (UV, sampleSpace 1, closest point) plus
  transferShadingSets from the first to the second selected mesh.
- 多边形uv传递工具.mel (Animate8 老船) L98-379: match targets to loaded UV meshes by vertex count
  (L130-138) or nearest vtx[0] (L219-232), or one source to N targets (L291-378); topology
  sampleSpace 5; deformed targets receive the UV on the intermediate orig shape (L143-160).
- 批量传递UV.mel L2-25: polyTransfer -uv 1 from the last selected object to the others.
- KaiJun_Fan_UV检查工具.py + check_core (KaiJun Fan): overlapping UV faces by edge crossing
  (check_uv_overlapping.py L101-163) and faces crossing UV tiles (check_functions.py L327-367).
- EL_CheckerPattern.py (Erik Lehmann, 2019, no license text) L117-188: surfaceShader + file +
  place2dTexture checker material, assign/unassign/delete and 1K-32K repeat presets.
"""
import math
from dataclasses import dataclass, field

from ..host.scene import commands, resolve_nodes, node_edit_reason, atomic_undo_group

SPACES = {'topology': 5, 'world': 0, 'local': 1}
CHECKER = {'shader': 'ubikUvChecker_MAT', 'texture': 'ubikUvChecker_TEX',
           'place': 'ubikUvChecker_P2D', 'group': 'ubikUvChecker_SG'}


@dataclass
class UvResult:
    changed: list = field(default_factory=list)
    details: list = field(default_factory=list)
    skipped: dict = field(default_factory=dict)
    message: str = ''


def _mesh_transforms(nodes, hierarchy=False):
    """Return transforms that own a non-intermediate mesh; groups expand when hierarchy is set."""
    cmds = commands()
    result = []
    for node in resolve_nodes(nodes):
        if cmds.nodeType(node) == 'mesh':
            node = cmds.listRelatives(node, parent=True, fullPath=True)[0]
        candidates = [node]
        if hierarchy:
            candidates += cmds.listRelatives(node, allDescendents=True, type='transform', fullPath=True) or []
        for item in candidates:
            if _shape(item):
                result.append(item)
    return list(dict.fromkeys(result))


def _shape(transform):
    cmds = commands()
    shapes = cmds.listRelatives(transform, shapes=True, type='mesh', noIntermediate=True, fullPath=True) or []
    return shapes[0] if shapes else None


def _orig_shape(transform):
    """Upstream intermediate mesh under a deformer stack (原 L150-153 的 $targetShape[1])."""
    cmds = commands()
    shape = _shape(transform)
    history = cmds.listHistory(shape) or []
    if not cmds.ls(history, type='geometryFilter'):
        return None
    origs = [n for n in cmds.ls(history, type='mesh', long=True) if cmds.getAttr(n + '.intermediateObject')]
    return origs[-1] if origs else None


def _check_writable(node):
    reason = node_edit_reason(node)
    if reason:
        raise ValueError(f'{node}：{reason}')


def _pairs(sources, targets, match):
    """Return [(source, target)] and {target: reason}."""
    cmds = commands()
    count = {n: cmds.polyEvaluate(n, vertex=True) for n in sources + targets}
    pairs, skipped = [], {}
    for target in targets:
        if match == 'single':
            pairs.append((sources[0], target))
        elif match == 'vertex_count':
            found = [s for s in sources if count[s] == count[target]]
            if len(found) == 1:
                pairs.append((found[0], target))
            else:
                skipped[target] = '没有顶点数相同的 UV 来源。' if not found else '多个 UV 来源的顶点数相同，无法自动对应。'
        else:
            point = cmds.pointPosition(target + '.vtx[0]', world=True)
            nearest = min(sources, key=lambda s: math.dist(point, cmds.pointPosition(s + '.vtx[0]', world=True)))
            pairs.append((nearest, target))
    return pairs, skipped


def transfer_uvs(nodes=None, sources=None, match='single', space='topology', hierarchy=False,
                 shading=False, delete_history=True):
    """Transfer all UV sets from UV source meshes to target meshes."""
    cmds = commands()
    if match not in ('single', 'vertex_count', 'nearest') or space not in SPACES:
        raise ValueError('请选择有效的对应方式和采样空间。')
    selected = _mesh_transforms(nodes, hierarchy)
    if sources:
        sources = _mesh_transforms(sources)
    else:
        # 批量传递UV.mel L13：最后选择的物体是 UV 来源。
        if len(selected) < 2:
            raise ValueError('请至少选择两个多边形物体，最后选择的物体作为 UV 来源。')
        sources = [selected[-1]]
    targets = [n for n in selected if n not in sources]
    if not targets:
        raise ValueError('没有需要接收 UV 的目标模型。')
    if match == 'single' and len(sources) != 1:
        raise ValueError('一对多方式只能指定一个 UV 来源。')
    pairs, skipped = _pairs(sources, targets, match)
    for source, target in list(pairs):
        if space == 'topology' and (cmds.polyEvaluate(source, vertex=True), cmds.polyEvaluate(source, face=True)) != \
                (cmds.polyEvaluate(target, vertex=True), cmds.polyEvaluate(target, face=True)):
            skipped[target] = '拓扑采样要求顶点数和面数相同。'
            pairs.remove((source, target))
            continue
        _check_writable(target)
        _check_writable(_shape(target))
    if not pairs:
        raise ValueError('没有可传递的模型对：' + '；'.join(f'{k.rsplit("|", 1)[-1]} {v}' for k, v in skipped.items()))
    result = UvResult(skipped=skipped)
    with atomic_undo_group('传递 UV'):
        for source, target in pairs:
            orig = _orig_shape(target)
            receiver = orig or _shape(target)
            if orig:
                cmds.setAttr(orig + '.intermediateObject', 0)
            cmds.transferAttributes(_shape(source), receiver, transferPositions=0, transferNormals=0, transferUVs=2,
                                    transferColors=0, sampleSpace=SPACES[space], searchMethod=3, flipUVs=0,
                                    colorBorders=1)
            if orig or delete_history:
                cmds.delete(receiver, constructionHistory=True)
            if orig:
                cmds.setAttr(orig + '.intermediateObject', 1)
            if shading:
                cmds.transferShadingSets(_shape(source), _shape(target), sampleSpace=0 if space == 'world' else 1,
                                         searchMethod=3)
            result.changed.append(target)
            result.details.append({'target': target, 'source': source.rsplit('|', 1)[-1],
                                   'receiver': '底层原始形状' if orig else '当前形状'})
    result.message = f'已传递 {len(result.changed)} 个模型的 UV，跳过 {len(skipped)} 个。'
    return result


def _faces_uv(shape, uv_set):
    from maya.api import OpenMaya as om
    selection = om.MSelectionList()
    selection.add(shape)
    mesh = om.MFnMesh(selection.getDagPath(0))
    uv_set = uv_set or mesh.currentUVSetName()
    if uv_set not in mesh.getUVSetNames():
        raise ValueError(f'{shape} 没有 UV 集 {uv_set}。')
    faces = {}
    for face in range(mesh.numPolygons):
        try:
            faces[face] = [mesh.getPolygonUV(face, i, uv_set) for i in range(mesh.polygonVertexCount(face))]
        except RuntimeError:
            continue  # 没有 UV 的面不参与检查
    return faces


def _cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _segments_cross(p1, p2, q1, q2):
    """Proper crossing only, as check_uv_overlapping.judge_edge (L69-98)."""
    return _cross(p1, p2, q1) * _cross(p1, p2, q2) < 0 and _cross(q1, q2, p1) * _cross(q1, q2, p2) < 0


def _inside(point, polygon):
    inside = False
    for i, a in enumerate(polygon):
        b = polygon[i - 1]
        if (a[1] > point[1]) != (b[1] > point[1]) and point[0] < (b[0] - a[0]) * (point[1] - a[1]) / (b[1] - a[1]) + a[0]:
            inside = not inside
    return inside


def _overlapping(faces):
    boxes = {f: (min(u for u, _ in p), max(u for u, _ in p), min(v for _, v in p), max(v for _, v in p)) for f, p in faces.items()}
    if not boxes:
        return []
    size = max(max(b[1] - b[0], b[3] - b[2]) for b in boxes.values()) or 1.0
    grid = {}
    for face, (u0, u1, v0, v1) in boxes.items():
        for i in range(math.floor(u0 / size), math.floor(u1 / size) + 1):
            for j in range(math.floor(v0 / size), math.floor(v1 / size) + 1):
                grid.setdefault((i, j), []).append(face)
    found, tested = set(), set()
    for cell in grid.values():
        for index, a in enumerate(cell):
            for b in cell[index + 1:]:
                key = (min(a, b), max(a, b))
                if key in tested:
                    continue
                tested.add(key)
                ba, bb = boxes[a], boxes[b]
                if ba[0] >= bb[1] or bb[0] >= ba[1] or ba[2] >= bb[3] or bb[2] >= ba[3]:
                    continue
                pa, pb = faces[a], faces[b]
                hit = any(_segments_cross(pa[i - 1], pa[i], pb[j - 1], pb[j]) for i in range(len(pa)) for j in range(len(pb)))
                if not hit:
                    # 原工具只检测边相交；这里补充完全重叠或包含的面。
                    ca = (sum(u for u, _ in pa) / len(pa), sum(v for _, v in pa) / len(pa))
                    cb = (sum(u for u, _ in pb) / len(pb), sum(v for _, v in pb) / len(pb))
                    hit = _inside(ca, pb) or _inside(cb, pa)
                if hit:
                    found.update(key)
    return sorted(found)


def _crossing_tiles(faces, eps=1e-6):
    result = []
    for face, points in faces.items():
        for axis in (0, 1):
            values = [p[axis] for p in points]
            if math.floor(min(values) + eps) != math.floor(max(values) - eps):
                result.append(face)
                break
    return result


def _ranges(indices):
    indices = sorted(indices)
    ranges, start = [], None
    for i, value in enumerate(indices):
        if start is None:
            start = value
        if i + 1 == len(indices) or indices[i + 1] != value + 1:
            ranges.append((start, value))
            start = None
    return ranges


def select_uv_problem_faces(nodes=None, check='overlap', uv_set=''):
    """Select overlapping UV faces or faces spanning more than one UV tile."""
    cmds = commands()
    if check not in ('overlap', 'cross_tile'):
        raise ValueError('请选择有效的检查方式。')
    meshes = _mesh_transforms(nodes, hierarchy=True)
    if not meshes:
        raise ValueError('请选择多边形模型。')
    result = UvResult()
    components = []
    for transform in meshes:
        shape = _shape(transform)
        faces = _faces_uv(shape, uv_set)
        bad = _overlapping(faces) if check == 'overlap' else _crossing_tiles(faces)
        if bad:
            components += [f'{transform}.f[{a}:{b}]' for a, b in _ranges(bad)]
            result.changed.append(transform)
        result.details.append({'mesh': transform, 'faces': len(bad)})
    with atomic_undo_group('选择 UV 问题面', restore_selection=False):
        cmds.select(components, replace=True) if components else cmds.select(clear=True)
    total = sum(d['faces'] for d in result.details)
    name = 'UV 重叠' if check == 'overlap' else '跨越 UV 象限'
    result.message = f'找到 {total} 个{name}的面。' if total else f'没有{name}的面。'
    return result


def _checker_nodes(texture):
    """Create or rebuild the checker network (原 L117-152)."""
    cmds = commands()
    kind = 'file' if texture else 'checker'
    for key, node_type in (('shader', 'surfaceShader'), ('place', 'place2dTexture'), ('group', 'shadingEngine')):
        name = CHECKER[key]
        if cmds.objExists(name) and cmds.nodeType(name) != node_type:
            raise ValueError(f'场景中已有同名节点且类型不同：{name}')
    if not cmds.objExists(CHECKER['shader']):
        cmds.shadingNode('surfaceShader', asShader=True, name=CHECKER['shader'])
    if not cmds.objExists(CHECKER['group']):
        cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=CHECKER['group'])
        cmds.connectAttr(CHECKER['shader'] + '.outColor', CHECKER['group'] + '.surfaceShader', force=True)
    if not cmds.objExists(CHECKER['place']):
        cmds.shadingNode('place2dTexture', asUtility=True, name=CHECKER['place'])
    if cmds.objExists(CHECKER['texture']) and cmds.nodeType(CHECKER['texture']) != kind:
        cmds.delete(CHECKER['texture'])
    if not cmds.objExists(CHECKER['texture']):
        tex = cmds.shadingNode(kind, asTexture=True, name=CHECKER['texture'])
        cmds.connectAttr(tex + '.outColor', CHECKER['shader'] + '.outColor', force=True)
        cmds.connectAttr(CHECKER['place'] + '.outUV', tex + '.uv', force=True)
        cmds.connectAttr(CHECKER['place'] + '.outUvFilterSize', tex + '.uvFilterSize', force=True)
        if kind == 'file':
            for attr in ('coverage', 'translateFrame', 'rotateFrame', 'mirrorU', 'mirrorV', 'stagger', 'wrapU',
                         'wrapV', 'repeatUV', 'offset', 'rotateUV', 'noiseUV', 'vertexUvOne', 'vertexUvTwo',
                         'vertexUvThree', 'vertexCameraOne'):
                cmds.connectAttr(f"{CHECKER['place']}.{attr}", f'{tex}.{attr}', force=True)
    if kind == 'file':
        cmds.setAttr(CHECKER['texture'] + '.fileTextureName', texture, type='string')


def checker_material(nodes=None, action='assign', repeat=4, texture=''):
    """Assign, unassign or delete the UV checker material; repeat 1/2/4/8/16/32 matches 1K-32K."""
    cmds = commands()
    if action not in ('assign', 'unassign', 'repeat', 'delete'):
        raise ValueError('请选择有效的操作。')
    if type(repeat) is not int or not 1 <= repeat <= 64:
        raise ValueError('重复次数应为 1–64 的整数。')
    texture = (texture or '').strip().replace('\\', '/')
    if texture and not __import__('os').path.isfile(texture):
        raise ValueError('贴图文件不存在：' + texture)
    members = []
    if action in ('assign', 'unassign'):
        members = cmds.ls(nodes if nodes is not None else cmds.ls(selection=True), long=True, flatten=False) or []
        members = [m for m in members if cmds.ls(m, objectsOnly=True, type=('mesh', 'transform'))]
        if not members:
            raise ValueError('请选择模型或面。')
        for node in cmds.ls(members, objectsOnly=True, long=True):
            _check_writable(node)
    elif not cmds.objExists(CHECKER['group']):
        raise ValueError('场景中没有棋盘格材质。')
    result = UvResult()
    with atomic_undo_group('棋盘格材质'):
        if action == 'assign':
            _checker_nodes(texture)
            cmds.sets(members, edit=True, forceElement=CHECKER['group'])
        elif action == 'unassign':
            cmds.sets(members, edit=True, forceElement='initialShadingGroup')
        elif action == 'delete':
            assigned = cmds.sets(CHECKER['group'], query=True) or []
            if assigned:
                cmds.sets(assigned, edit=True, forceElement='initialShadingGroup')
            cmds.delete([n for n in CHECKER.values() if cmds.objExists(n)])
            members = assigned
        if action in ('assign', 'repeat'):
            cmds.setAttr(CHECKER['place'] + '.repeatU', repeat)
            cmds.setAttr(CHECKER['place'] + '.repeatV', repeat)
        result.changed = list(dict.fromkeys(cmds.ls(members, objectsOnly=True, long=True))) if members else [CHECKER['place']]
    result.message = {'assign': f'已指定棋盘格材质，重复 {repeat} 次。', 'unassign': '已恢复为默认材质。',
                      'repeat': f'棋盘格重复次数为 {repeat}。', 'delete': '已删除棋盘格材质。'}[action]
    return result
