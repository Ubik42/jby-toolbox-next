"""Rig-preparation cleanup: geo group, rebuilt mesh shapes, scene leftovers, names and mesh symmetry edits.

Sources: MSTools/绑定/绑定前模型清理工具.mel (AdvancedSkeleton modelCleaner),
animate8/绑定/模型检查绑定工具.mel, MSTools/绑定/批量改名工具1.mel / 2.mel,
MSTools/绑定/删除场景中音频文件.mel.
"""
import math
import re
import uuid as uuid_module
from dataclasses import dataclass, field

from ..host.scene import OperationResult, atomic_undo_group, commands, node_edit_reason, resolve_nodes
from .joints import name_value


@dataclass
class CleanupResult(OperationResult):
    message: str = ''
    details: dict = field(default_factory=dict)


AXES = ('X', 'Y', 'Z')


def _uuid(node):
    return commands().ls(node, uuid=True)[0]


def _path(uuid):
    return commands().ls(uuid, long=True)[0]


def _leaf(node):
    return node.rsplit('|', 1)[-1]


def _axis(axis):
    if axis not in AXES:
        raise ValueError('轴向应为 X、Y 或 Z。')
    return AXES.index(axis)


def _tolerance(value, label='容差'):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ValueError(label + '应为非负有限数值。')
    return float(value)


def _scope_transforms(scope, nodes, hierarchy=True):
    cmds = commands()
    if scope == 'scene':
        return cmds.ls(type='transform', long=True) or []
    if scope not in ('selected', 'hierarchy'):
        raise ValueError('范围应为当前选择、子层级或整个场景。')
    roots = [n for n in resolve_nodes(nodes) if cmds.objectType(n, isAType='transform')]
    if not roots:
        raise ValueError('请选择变换节点。')
    found = list(roots)
    if hierarchy and scope == 'hierarchy':
        for root in roots:
            found.extend(cmds.listRelatives(root, allDescendents=True, type='transform', fullPath=True) or [])
    return list(dict.fromkeys(found))


# ---------------------------------------------------------------- geo group (清理工具 26-41 行)
def create_geo_group(name='geo', nodes=None):
    """Create a top-level group and move top-level mesh transforms and empty groups into it."""
    cmds = commands()
    name_value(name)
    top = '|' + name
    if cmds.objExists(top) and cmds.nodeType(top) != 'transform':
        raise ValueError(f'顶层节点 {name} 已存在且不是组。')
    if cmds.objExists(top) and node_edit_reason(top):
        raise ValueError(f'顶层组 {name} 来自引用或已锁定。')
    result = CleanupResult()
    moving = []
    for node in cmds.ls(assemblies=True, long=True) or []:
        if node == top or cmds.nodeType(node) != 'transform':
            continue
        shapes = cmds.listRelatives(node, shapes=True, fullPath=True) or []
        if shapes and cmds.nodeType(shapes[0]) != 'mesh':
            continue
        reason = node_edit_reason(node)
        if reason:
            result.skipped[node] = reason
        else:
            moving.append(_uuid(node))
    with atomic_undo_group('创建 geo 组'):
        if not cmds.objExists(top):
            top = cmds.ls(cmds.createNode('transform', name=name), long=True)[0]
        if moving:
            cmds.parent([_path(u) for u in moving], top)
        cmds.select(top, replace=True)
    result.changed = [_path(u) for u in moving]
    result.details['group'] = top
    result.message = f'工具已把 {len(moving)} 个顶层模型或空组放入 {top}。'
    return result


# ---------------------------------------------------------------- scene leftovers (清理工具 101-116、212-215 行；检查工具 694-727 行)
def _unused_reference_nodes():
    cmds = commands()
    unused = []
    for node in cmds.ls(type='reference') or []:
        if node == 'sharedReferenceNode' or cmds.referenceQuery(node, isNodeReferenced=True):
            continue
        try:
            cmds.referenceQuery(node, filename=True)
        except RuntimeError:
            unused.append(node)
    return unused


def clean_scene_leftovers(image_planes=True, intermediate=True, place3d=True, references=True, nodes=None):
    """Delete image planes, unused intermediate meshes and stale reference nodes; unparent place3dTexture."""
    cmds = commands()
    result = CleanupResult()
    planes, meshes, places, refs = [], [], [], []
    if image_planes:
        for shape in cmds.ls(type='imagePlane', long=True) or []:
            parent = (cmds.listRelatives(shape, parent=True, fullPath=True) or [None])[0]
            target = parent if parent and len(cmds.listRelatives(parent, children=True) or []) == 1 else shape
            reason = node_edit_reason(target)
            if reason:
                result.skipped[target] = reason
            else:
                planes.append(target)
    if intermediate:
        for shape in cmds.ls(intermediateObjects=True, type='mesh', long=True) or []:
            if cmds.listConnections(shape, source=False, destination=True, type='geometryFilter') or \
                    cmds.listConnections(shape + '.worldMesh', source=False, destination=True) or \
                    cmds.listConnections(shape + '.outMesh', source=False, destination=True):
                result.skipped[shape] = '中间模型仍被变形器或其他节点使用。'
            elif node_edit_reason(shape):
                result.skipped[shape] = node_edit_reason(shape)
            else:
                meshes.append(shape)
    if place3d:
        for node in cmds.ls(type='place3dTexture', long=True) or []:
            if node.count('|') > 1:
                reason = node_edit_reason(node)
                if reason:
                    result.skipped[node] = reason
                else:
                    places.append(_uuid(node))
    if references:
        refs = _unused_reference_nodes()
    with atomic_undo_group('清理绑定前场景残留'):
        for node in planes + meshes:
            if cmds.objExists(node):
                cmds.delete(node)
        for uuid in places:
            cmds.parent(_path(uuid), world=True)
        for node in refs:
            cmds.lockNode(node, lock=False)
            cmds.delete(node)
    result.changed = planes + meshes + [_path(u) for u in places] + refs
    result.details = dict(image_planes=planes, intermediate_meshes=meshes, place3d=len(places), reference_nodes=refs)
    result.message = (f'工具删除 {len(planes)} 个图像平面、{len(meshes)} 个中间模型、{len(refs)} 个无效引用节点，'
                      f'并把 {len(places)} 个三维贴图坐标移到世界层级。')
    return result


def delete_audio(nodes=None):
    """删除场景中音频文件.mel 7-15 行：删除全部 audio 节点。"""
    cmds = commands()
    audio = cmds.ls(type='audio') or []
    if not audio:
        raise ValueError('场景中没有音频节点。')
    result = CleanupResult()
    for node in audio:
        reason = node_edit_reason(node)
        if reason:
            result.skipped[node] = reason
        else:
            result.changed.append(node)
    with atomic_undo_group('删除场景音频'):
        if result.changed:
            cmds.delete(result.changed)
    result.message = f'工具已删除 {len(result.changed)} 个音频节点，跳过 {len(result.skipped)} 个。'
    return result


# ---------------------------------------------------------------- mesh rebuild (清理工具 135-151、212-412 行，OBJ 往返的场景内等价)
def _mesh_transforms(nodes):
    cmds = commands()
    from maya.api import OpenMaya as om
    result = CleanupResult()
    found = []
    for node in resolve_nodes(nodes, descendants=True):
        if cmds.nodeType(node) != 'transform':
            continue
        shapes = cmds.listRelatives(node, shapes=True, noIntermediate=True, fullPath=True) or []
        if len(shapes) != 1 or cmds.nodeType(shapes[0]) != 'mesh':
            continue
        selection = om.MSelectionList()
        selection.add(shapes[0])
        reason = node_edit_reason(node) or node_edit_reason(shapes[0])
        if len(om.MDagPath.getAllPathsTo(selection.getDependNode(0))) > 1:
            reason = '模型具有多个实例路径。'
        if reason:
            result.skipped[node] = reason
        else:
            found.append(node)
    if not found:
        raise ValueError('所选对象及子层级中没有可整理的模型。')
    return found, result


def _assignments(shape, transform):
    cmds = commands()
    records = []
    for engine in dict.fromkeys(cmds.listConnections(shape, type='shadingEngine') or []):
        for member in cmds.ls(cmds.sets(engine, query=True) or [], long=True):
            node, dot, component = member.partition('.')
            if node in (shape, transform):
                records.append((engine, component if dot else ''))
    return records


def _user_attributes(shape):
    cmds = commands()
    values = []
    for attr in cmds.listAttr(shape, userDefined=True, scalar=True) or []:
        plug = shape + '.' + attr
        kind = cmds.getAttr(plug, type=True)
        if kind in ('double', 'float', 'long', 'short', 'bool', 'byte', 'doubleLinear', 'doubleAngle', 'string'):
            values.append((attr, 'double' if kind == 'float' else kind, cmds.getAttr(plug), cmds.getAttr(plug, keyable=True)))
    return values


def rebuild_meshes(freeze=True, nodes=None):
    """Replace each mesh shape with a fresh shape carrying the same geometry and material assignment."""
    cmds = commands()
    transforms, result = _mesh_transforms(nodes)
    plans = []
    for node in transforms:
        shape = cmds.listRelatives(node, shapes=True, noIntermediate=True, fullPath=True)[0]
        settings = {a: cmds.getAttr(shape + '.' + a) for a in ('doubleSided', 'displaySmoothMesh', 'smoothLevel')}
        plans.append((_uuid(node), _leaf(shape), _assignments(shape, node), _user_attributes(shape), settings))
    with atomic_undo_group('重建绑定前模型'):
        for uuid, shape_name, assignments, attrs, settings in plans:
            node = _path(uuid)
            cmds.delete(node, constructionHistory=True)
            for orphan in cmds.listRelatives(node, shapes=True, fullPath=True) or []:
                if cmds.getAttr(orphan + '.intermediateObject'):
                    cmds.delete(orphan)
            if freeze:
                trs = [node + '.' + a + c for a in 'trs' for c in 'xyz']
                if any(cmds.getAttr(p, lock=True) or cmds.listConnections(p, source=True, destination=False) for p in trs):
                    result.details[node] = '变换通道已锁定或带有输入，工具保留变换。'
                else:
                    cmds.makeIdentity(node, apply=True, translate=True, rotate=True, scale=True, normal=0)
            old = cmds.listRelatives(node, shapes=True, noIntermediate=True, fullPath=True)[0]
            new = cmds.createNode('mesh', parent=node, name='ubikRebuildShape#')
            new = cmds.ls(new, long=True)[0]
            cmds.connectAttr(old + '.outMesh', new + '.inMesh')
            cmds.polyEvaluate(new, vertex=True)
            cmds.disconnectAttr(old + '.outMesh', new + '.inMesh')
            for engine, component in assignments or [('initialShadingGroup', '')]:
                cmds.sets(new + ('.' + component if component else ''), edit=True, forceElement=engine)
            for attr, value in settings.items():
                cmds.setAttr(new + '.' + attr, value)
            for attr in ('visibleInReflections', 'visibleInRefractions'):
                cmds.setAttr(new + '.' + attr, True)
            for attr, kind, value, keyable in attrs:
                if kind == 'string':
                    cmds.addAttr(new, longName=attr, dataType='string')
                    cmds.setAttr(new + '.' + attr, value or '', type='string')
                else:
                    cmds.addAttr(new, longName=attr, attributeType=kind, keyable=keyable)
                    cmds.setAttr(new + '.' + attr, value)
            new_uuid = _uuid(new)
            cmds.delete(old)
            cmds.rename(_path(new_uuid), shape_name)
            result.changed.append(_path(uuid))
    result.message = f'工具已重建 {len(result.changed)} 个模型形状，跳过 {len(result.skipped)} 个对象。'
    if result.details:
        result.message += f'{len(result.details)} 个变换没有冻结。'
    return result


# ---------------------------------------------------------------- names (检查工具 633-691、729-769 行；改名工具1 161-188 行)
def make_unique_names(scope='selected', nodes=None):
    """Rename transforms whose short name appears more than once; the shallowest one keeps its name."""
    cmds = commands()
    if scope not in ('selected', 'scene'):
        raise ValueError('范围应为当前选择及子层级或整个场景。')
    candidates = _scope_transforms('scene' if scope == 'scene' else 'hierarchy', nodes)
    groups = {}
    for node in cmds.ls(type='transform', long=True) or []:
        groups.setdefault(_leaf(node), []).append(node)
    result = CleanupResult()
    plan = []
    for name, members in groups.items():
        if len(members) < 2:
            continue
        members.sort(key=lambda n: (n.count('|'), n))
        for node in members[1:]:
            if node not in candidates:
                continue
            reason = node_edit_reason(node)
            if reason:
                result.skipped[node] = reason
            else:
                plan.append((_uuid(node), name))
    taken = set(groups)
    with atomic_undo_group('修正重名节点'):
        for uuid, name in plan:
            namespace, sep, base = name.rpartition(':')
            match = re.fullmatch(r'(.*?)(\d*)', base)
            stem, number = match.group(1) or base, int(match.group(2) or 0)
            number += 1
            while (namespace + sep + stem + str(number)) in taken:
                number += 1
            new = namespace + sep + stem + str(number)
            taken.add(new)
            cmds.rename(_path(uuid), ':' + new, ignoreShape=True)
            result.changed.append(_path(uuid))
    result.message = f'工具已重命名 {len(result.changed)} 个重名节点，跳过 {len(result.skipped)} 个。'
    return result


def rename_shapes(scope='selected', nodes=None):
    """Rename shapes to <transform>Shape, or Shape1..n when a transform has several shapes."""
    cmds = commands()
    result = CleanupResult()
    plan = []
    for node in _scope_transforms(scope, nodes):
        shapes = cmds.listRelatives(node, shapes=True, noIntermediate=True, fullPath=True) or []
        base = _leaf(node).rpartition(':')[2]
        for index, shape in enumerate(shapes):
            reason = node_edit_reason(shape)
            if reason:
                result.skipped[shape] = reason
                continue
            namespace = _leaf(shape).rpartition(':')[0]
            wanted = (namespace + ':' if namespace else '') + base + 'Shape' + (str(index + 1) if len(shapes) > 1 else '')
            if _leaf(shape) != wanted:
                plan.append((_uuid(shape), wanted))
    with atomic_undo_group('按变换重命名形状'):
        for uuid, _ in plan:
            path = _path(uuid)
            namespace = _leaf(path).rpartition(':')[0]
            cmds.rename(path, (':' + namespace + ':' if namespace else ':') + '__ubikShape_' + uuid_module.uuid4().hex)
        for uuid, wanted in plan:
            cmds.rename(_path(uuid), ':' + wanted)
            result.changed.append(_path(uuid))
    result.message = f'工具已重命名 {len(result.changed)} 个形状节点。'
    return result


def strip_namespaces(scope='selected', nodes=None):
    """Move transforms with a namespace prefix to the root namespace, keeping the last name token."""
    cmds = commands()
    result = CleanupResult()
    plan = []
    for node in _scope_transforms('scene' if scope == 'scene' else 'hierarchy', nodes):
        leaf = _leaf(node)
        if ':' not in leaf:
            continue
        reason = node_edit_reason(node)
        if reason:
            result.skipped[node] = reason
        else:
            plan.append((_uuid(node), leaf.rpartition(':')[2]))
    with atomic_undo_group('删除节点命名空间前缀'):
        for uuid, base in plan:
            cmds.rename(_path(uuid), ':' + base, ignoreShape=True)
            result.changed.append(_path(uuid))
    result.message = f'工具已移除 {len(result.changed)} 个节点的命名空间前缀，跳过 {len(result.skipped)} 个引用或锁定节点。'
    return result


# ---------------------------------------------------------------- mesh symmetry edits (检查工具 185-397 行)
def _fn_mesh(node):
    cmds = commands()
    from maya.api import OpenMaya as om
    shapes = [node] if cmds.nodeType(node) == 'mesh' else cmds.listRelatives(node, shapes=True, noIntermediate=True, fullPath=True, type='mesh') or []
    if len(shapes) != 1:
        raise ValueError(f'对象需要具有一个模型形状：{node}')
    selection = om.MSelectionList()
    selection.add(shapes[0])
    return shapes[0], om.MFnMesh(selection.getDagPath(0))


def _vertex_selection(nodes):
    """Return {shape: set(indices) or None}; None means the whole mesh."""
    cmds = commands()
    items = cmds.ls(selection=True, long=True, flatten=True) if nodes is None else cmds.ls(nodes, long=True, flatten=True)
    if not items:
        raise ValueError('请选择模型或模型顶点。')
    found = {}
    for item in items:
        node, dot, component = item.partition('.')
        shape = _fn_mesh(node)[0]
        if not dot:
            found[shape] = None
            continue
        match = re.fullmatch(r'vtx\[(\d+)\]', component)
        if not match:
            raise ValueError('组件选择应为模型顶点。')
        if found.get(shape, set()) is not None:
            found.setdefault(shape, set()).add(int(match.group(1)))
    return found


def _writable(shape):
    cmds = commands()
    reason = node_edit_reason(shape) or node_edit_reason(cmds.listRelatives(shape, parent=True, fullPath=True)[0])
    if reason:
        raise ValueError(f'模型无法修改：{shape}；{reason}')


def _world_points(shape):
    from maya.api import OpenMaya as om
    return [(p.x, p.y, p.z) for p in _fn_mesh(shape)[1].getPoints(om.MSpace.kWorld)]


def edit_center_vertices(mode='select', axis='X', tolerance=.001, nodes=None):
    """Select middle vertices (|axis| < tolerance) or snap them to the mirror plane in world space."""
    cmds = commands()
    index = _axis(axis)
    tolerance = _tolerance(tolerance)
    if mode not in ('select', 'snap'):
        raise ValueError('方式应为选择或修正。')
    targets = _vertex_selection(nodes)
    result = CleanupResult()
    vertices = {}
    for shape, chosen in targets.items():
        points = _world_points(shape)
        if chosen is None:
            chosen = [i for i, p in enumerate(points) if abs(p[index]) < tolerance]
        vertices[shape] = sorted(chosen)
        if mode == 'snap':
            _writable(shape)
    if mode == 'select':
        with atomic_undo_group('选择中心顶点', restore_selection=False):
            items = [f'{s}.vtx[{i}]' for s, ids in vertices.items() for i in ids]
            cmds.select(items, replace=True) if items else cmds.select(clear=True)
        result.changed = items
        result.message = f'工具选择了 {len(items)} 个中心顶点。'
        return result
    with atomic_undo_group('修正中心顶点'):
        for shape, ids in vertices.items():
            points = _world_points(shape)
            for i in ids:
                point = list(points[i])
                point[index] = 0.
                cmds.xform(f'{shape}.vtx[{i}]', worldSpace=True, translation=point)
                result.changed.append(f'{shape}.vtx[{i}]')
    result.message = f'工具已把 {len(result.changed)} 个顶点的 {axis} 坐标设为 0。'
    return result


def _ranges(indices):
    indices = sorted(indices)
    spans = []
    for i in indices:
        if spans and i == spans[-1][1] + 1:
            spans[-1][1] = i
        else:
            spans.append([i, i])
    return spans


def delete_mesh_half(side='positive', axis='X', tolerance=.001, nodes=None):
    """Delete faces touching vertices on one side of the object-space mirror plane."""
    cmds = commands()
    index = _axis(axis)
    tolerance = _tolerance(tolerance)
    if side not in ('positive', 'negative'):
        raise ValueError('删除侧应为正方向或负方向。')
    plans = []
    for node in resolve_nodes(nodes):
        shape, fn = _fn_mesh(node)
        _writable(shape)
        points = fn.getPoints()
        outside = {i for i, p in enumerate(points) if (p[index] > tolerance if side == 'positive' else p[index] < -tolerance)}
        faces = [f for f in range(fn.numPolygons) if outside.intersection(fn.getPolygonVertices(f))]
        if len(faces) == fn.numPolygons:
            raise ValueError(f'模型全部面都在删除侧：{node}')
        if faces:
            plans.append((shape, faces))
    result = CleanupResult()
    with atomic_undo_group('删除模型一侧'):
        for shape, faces in plans:
            cmds.delete([f'{shape}.f[{a}:{b}]' for a, b in _ranges(faces)])
            result.changed.append(shape)
            result.details[shape] = len(faces)
    result.message = f'工具已从 {len(plans)} 个模型删除 {sum(result.details.values())} 个面。'
    return result


def mirror_combine_meshes(axis='X', merge_distance=.01, nodes=None):
    """Duplicate each mesh mirrored across its local plane, combine and merge the seam (检查工具 325-359 行)."""
    cmds = commands()
    index = _axis(axis)
    merge_distance = _tolerance(merge_distance, '合并距离')
    plans = []
    for node in resolve_nodes(nodes):
        shape = _fn_mesh(node)[0]
        transform = cmds.listRelatives(shape, parent=True, fullPath=True)[0]
        _writable(shape)
        if any(v < 0 for v in cmds.getAttr(transform + '.scale')[0]):
            raise ValueError(f'对象缩放不能为负数：{transform}')
        if cmds.listRelatives(transform, children=True, type='transform'):
            raise ValueError(f'对象带有子物体，请先移出子物体：{transform}')
        plans.append(_uuid(transform))
    result = CleanupResult()
    with atomic_undo_group('镜像合并模型'):
        for uuid in plans:
            node = _path(uuid)
            name = _leaf(node)
            parent = (cmds.listRelatives(node, parent=True, fullPath=True) or [None])[0]
            duplicate = cmds.duplicate(node, returnRootsOnly=True)[0]
            duplicate = cmds.ls(duplicate, long=True)[0]
            for attr in ('scalePivot', 'rotatePivot'):
                cmds.setAttr(duplicate + '.' + attr + axis, 0)
            scale = list(cmds.getAttr(duplicate + '.scale')[0])
            scale[index] *= -1
            cmds.setAttr(duplicate + '.scale', *scale)
            # A negative scale reverses winding; freeze it and flip normals back before combining.
            cmds.makeIdentity(duplicate, apply=True, translate=True, rotate=True, scale=True, normal=0)
            cmds.polyNormal(duplicate, normalMode=0, userNormalMode=0, constructionHistory=False)
            combined = cmds.polyUnite(duplicate, node, constructionHistory=False, mergeUVSets=1)[0]
            cmds.polyMergeVertex(combined, distance=merge_distance, alwaysMergeTwoVertices=True, constructionHistory=False)
            if parent:
                combined = cmds.parent(combined, parent)[0]
            combined = cmds.rename(combined, name)
            result.changed.append(cmds.ls(combined, long=True)[0])
    result.message = f'工具已镜像合并 {len(result.changed)} 个模型。'
    return result


def mirror_mesh_shape(direction='positive_to_negative', axis='X', tolerance=.0001, nodes=None):
    """Copy mirrored world positions from one side to the nearest opposite vertices."""
    cmds = commands()
    from ..core.nearest import NearestPoints
    index = _axis(axis)
    tolerance = _tolerance(tolerance)
    if direction not in ('positive_to_negative', 'negative_to_positive'):
        raise ValueError('方向应为正到负或负到正。')
    sign = 1 if direction == 'positive_to_negative' else -1
    plans = []
    for shape, chosen in _vertex_selection(nodes).items():
        _writable(shape)
        points = _world_points(shape)
        source_side = [i for i, p in enumerate(points) if p[index] * sign > tolerance]
        target_side = [i for i, p in enumerate(points) if p[index] * sign < -tolerance]
        if chosen is None:
            if len(source_side) != len(target_side):
                raise ValueError(f'模型左右顶点数量不一致，请手动检查：{shape}')
            sources = source_side
        else:
            sources = [i for i in source_side if i in chosen]
            picked = [i for i in target_side if i in chosen]
            target_side = picked or target_side
        if not sources or not target_side:
            raise ValueError(f'来源侧或目标侧没有顶点：{shape}')
        tree = NearestPoints([points[i] for i in target_side])
        writes = {}
        for i in sources:
            mirrored = list(points[i])
            mirrored[index] *= -1
            writes[target_side[tree.nearest(mirrored)[0]]] = mirrored
        plans.append((shape, writes))
    result = CleanupResult()
    with atomic_undo_group('镜像模型形态'):
        for shape, writes in plans:
            for i, point in writes.items():
                cmds.xform(f'{shape}.vtx[{i}]', worldSpace=True, translation=point)
            result.changed.append(shape)
            result.details[shape] = len(writes)
    result.message = f'工具已镜像 {sum(result.details.values())} 个顶点位置。'
    return result
