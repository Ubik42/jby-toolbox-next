"""Native mz controller workflows, with user-local numeric shape data."""
from dataclasses import dataclass, field
import math

from ..host.scene import commands, atomic_undo_group, resolve_nodes, OperationResult
from .controller_library import _transforms, _editable, _curves, _long, _uid, _byid, TRS
from .joints import name_value
from .kk_controllers import _roots, mirror_kk_controllers, color_kk_roots


@dataclass
class MZResult(OperationResult):
    controls: list[str] = field(default_factory=list)
    groups: list[str] = field(default_factory=list)
    geometry_source: str = ''


def _count(value):
    if type(value) is not int or not 0 <= value <= 100:
        raise ValueError('上层组数量应为 0–100 的整数。')
    return value


def _unlock(nodes):
    cmds = commands()
    for node in nodes:
        for attr in TRS:
            if cmds.listConnections(node + '.' + attr, source=True, destination=False):
                raise ValueError('变换通道存在输入连接：' + node + '.' + attr)
    for node in nodes:
        for attr in TRS:
            cmds.setAttr(node + '.' + attr, lock=False, keyable=True)


def create_mz_controller(shape=1, name='mz_control', groups=0, size=1., source_file='', nodes=None):
    """Create all parts of one preset and snap its outer root to average pose."""
    from .mz_geometry_data import read_shapes
    if type(shape) is not int or not 1 <= shape <= 45:
        raise ValueError('mz 预设编号应为 1–45。')
    _count(groups); name_value(name)
    if type(size) not in (int, float) or not math.isfinite(size) or size <= 0:
        raise ValueError('控制器尺寸倍率应为有限正数。')
    shapes, path = read_shapes(source_file or None)
    parts = shapes[shape]
    cmds = commands()
    inputs = cmds.ls(selection=True, long=True, objectsOnly=True) if nodes is None else nodes
    targets = resolve_nodes(inputs) if inputs else []
    for target in targets:
        if cmds.nodeType(target) not in ('transform', 'joint'):
            raise ValueError('定位目标应为变换节点或关节。')
    out = MZResult(geometry_source=path)
    with atomic_undo_group('mz 创建预设控制器'):
        controls = []
        for index, part in enumerate(parts):
            label = name if index == 0 else name + '_' + part.role.removesuffix('Ctrl')
            control = cmds.curve(name=':' + label, degree=part.degree,
                                 point=[tuple(v * size for v in p) for p in part.points], knot=part.knots)
            if index:
                control = cmds.parent(control, _byid(controls[0]), absolute=True)[0]
            controls.append(_uid(control))
        root = _byid(controls[0]); group_ids = []
        for index in range(groups):
            root = _long(cmds.group(root, name=':' + name + f'_grp{index+1}'))
            cmds.xform(root, objectSpace=True, pivots=(0., 0., 0.))
            group_ids.append(_uid(root))
        if targets:
            constraint = cmds.parentConstraint(targets, root, maintainOffset=False)
            cmds.delete(constraint)
        out.controls = [_byid(u) for u in controls]
        out.groups = [_byid(u) for u in group_ids]
        out.changed = out.groups + out.controls
    return out


def make_mz_groups(groups=1, name='mz_group', nodes=None):
    """Wrap each selected object in offset layers, or create empty nested groups."""
    _count(groups); name_value(name)
    if not groups:
        raise ValueError('创建上层组时，组数量应至少为 1。')
    cmds = commands()
    inputs = cmds.ls(selection=True, long=True, objectsOnly=True) if nodes is None else nodes
    targets = _transforms(inputs, TRS + ('shearXY', 'shearXZ', 'shearYZ', 'offsetParentMatrix')) if inputs else []
    identities = [_uid(n) for n in sorted(targets, key=lambda n: n.count('|'), reverse=True)]
    out = MZResult(); group_ids = []
    with atomic_undo_group('mz 创建多层上层组'):
        if not identities:
            root = cmds.createNode('transform', name=':' + name + '_grp1')
            group_ids.append(_uid(root))
            for index in range(1, groups):
                root = cmds.group(root, name=':' + name + f'_grp{index+1}')
                group_ids.append(_uid(root))
        for uid in identities:
            node = _byid(uid)
            parent = cmds.listRelatives(node, parent=True, fullPath=True) or []
            matrix = cmds.xform(node, query=True, worldSpace=True, matrix=True)
            label = node.rsplit('|', 1)[-1]
            outer = cmds.createNode('transform', name=':' + label + '_grp' + str(groups), **({'parent': parent[0]} if parent else {}))
            cmds.xform(outer, worldSpace=True, matrix=matrix)
            group_ids.append(_uid(outer)); inner = outer
            for index in range(groups-1, 0, -1):
                inner = cmds.createNode('transform', name=':' + label + '_grp' + str(index), parent=inner)
                group_ids.append(_uid(inner))
            cmds.parent(node, inner, absolute=True)
        out.controls = [_byid(u) for u in identities]
        out.groups = [_byid(u) for u in group_ids]
        out.changed = out.groups + out.controls
    return out


def unlock_mz_channels(nodes=None):
    targets = _transforms(nodes)
    out = OperationResult()
    with atomic_undo_group('mz 解锁变换通道'):
        _unlock(targets)
        out.changed = targets
    return out


def freeze_mz_controllers(nodes=None):
    targets = _roots(nodes)
    with atomic_undo_group('mz 解锁并冻结控制器'):
        _unlock(targets)
        commands().makeIdentity(targets, apply=True, translate=True, rotate=True, scale=True, normal=0)
    return OperationResult(changed=targets)


def mirror_mz_controllers(plane='YZ', nodes=None):
    targets = _roots(nodes)
    if plane not in ('YZ', 'XZ', 'XY'):
        raise ValueError('镜像平面应为 YZ、XZ 或 XY。')
    with atomic_undo_group('mz 原位镜像并冻结控制器'):
        _unlock(targets)
        out = mirror_kk_controllers(plane=plane, copy=False, nodes=targets)
        commands().makeIdentity(targets, apply=True, translate=True, rotate=True, scale=True, normal=0)
    return out


def combine_mz_shapes(nodes=None):
    cmds = commands(); targets = _transforms(nodes)
    if len(targets) < 2:
        raise ValueError('请按顺序选择至少两个控制器；最后一个控制器接收形状。')
    plans = []
    for index, node in enumerate(targets):
        shapes = _curves(node)
        if len(cmds.listRelatives(node, shapes=True, fullPath=True) or []) != len(shapes):
            raise ValueError('控制器包含其他形状或中间形状：' + node)
        for attr in TRS + ('shearXY', 'shearXZ', 'shearYZ', 'offsetParentMatrix'):
            if cmds.listConnections(node + '.' + attr, source=True, destination=False):
                raise ValueError('控制器变换存在输入连接：' + node)
        if index < len(targets)-1:
            if cmds.listRelatives(node, children=True, type='transform') or cmds.listAttr(node, userDefined=True):
                raise ValueError('来源控制器有子层级或自定义属性，无法删除：' + node)
            if any(cmds.listConnections(n, source=True, destination=True) for n in [node] + shapes):
                raise ValueError('来源控制器有场景连接，无法删除：' + node)
        plans.append([(_uid(s), [cmds.xform(cv, query=True, worldSpace=True, translation=True) for cv in cmds.ls(s + '.cv[*]', flatten=True)]) for s in shapes])
    identities = [_uid(n) for n in targets]; target_id = identities[-1]
    with atomic_undo_group('mz 冻结并合并多个控制器形状'):
        _unlock(targets)
        cmds.makeIdentity(targets, apply=True, translate=True, rotate=True, scale=True, normal=0)
        for uid, shapes in zip(identities[:-1], plans[:-1]):
            for shape_id, points in shapes:
                cmds.parent(_byid(shape_id), _byid(target_id), shape=True, relative=True)
                cvs = cmds.ls(_byid(shape_id) + '.cv[*]', flatten=True)
                for cv, point in zip(cvs, points):
                    cmds.xform(cv, worldSpace=True, translation=point)
            cmds.delete(_byid(uid))
    target = _byid(target_id)
    return MZResult(controls=[target], changed=[target])


def center_mz_pivots(nodes=None):
    targets = _transforms(nodes, tuple(prefix+a for prefix in ('rotatePivot', 'scalePivot', 'rotatePivotTranslate', 'scalePivotTranslate') for a in 'XYZ'))
    with atomic_undo_group('mz 将轴心移到对象中心'):
        commands().xform(targets, centerPivots=True)
    return OperationResult(changed=targets)


def color_mz_controllers(color=15, nodes=None):
    return color_kk_roots(color=color, nodes=nodes)
