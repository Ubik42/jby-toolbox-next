"""Curve proxies for surface/mesh controls and IK-control axis re-orientation.

Sources: animate8/绑定/adv表情曲线控制器绑定工具.mel and animate8/绑定/adv手掌轴向编辑工具.mel (老船 · animate8.com).
Independent re-implementation; the ADV-specific IK/FK switch rebuild (手掌工具 97-117、206-296 行) is not migrated.
"""
from dataclasses import dataclass, field

from ..host.scene import OperationResult, atomic_undo_group, commands, node_edit_reason, resolve_nodes

PROXY = 'tgNew'
CUBE = [(.5, .5, .5), (.5, -.5, .5), (.5, -.5, -.5), (.5, .5, -.5), (.5, .5, .5), (.5, -.5, .5), (-.5, -.5, .5),
        (-.5, .5, .5), (.5, .5, .5), (.5, .5, -.5), (-.5, .5, -.5), (-.5, .5, .5), (-.5, -.5, .5), (-.5, -.5, -.5),
        (-.5, .5, -.5), (.5, .5, -.5), (.5, -.5, -.5), (-.5, -.5, -.5)]


@dataclass
class AdvResult(OperationResult):
    message: str = ''
    details: dict = field(default_factory=dict)


def _long(node):
    return commands().ls(node, long=True)[0]


def _uuid(node):
    return commands().ls(node, uuid=True)[0]


def _path(uuid):
    return commands().ls(uuid, long=True)[0]


def _leaf(node):
    return node.rsplit('|', 1)[-1]


def _settable(node, attrs):
    cmds = commands()
    for attr in attrs:
        plug = node + '.' + attr
        if cmds.getAttr(plug, lock=True) or cmds.listConnections(plug, source=True, destination=False):
            raise ValueError(f'属性已锁定或带有输入：{plug}')


# ---------------------------------------------------------------- 曲线控制器绑定工具 27-114 行
def toggle_curve_proxy(shape='cube', nodes=None):
    """Swap a surface/mesh control for a curve proxy that drives it, or restore the original."""
    cmds = commands()
    from maya.api import OpenMaya as om
    if shape not in ('cube', 'sphere'):
        raise ValueError('形状应为方盒或球形。')
    result = AdvResult()
    plans = []
    for node in resolve_nodes(nodes):
        reason = node_edit_reason(node)
        if reason:
            raise ValueError(f'{node}：{reason}')
        if cmds.attributeQuery(PROXY, node=node, exists=True):
            old = cmds.listConnections(node + '.translate', source=False, destination=True, fullNodeName=True) or []
            if not old:
                raise ValueError(f'找不到曲线控制器驱动的原控制器：{node}')
            plans.append(('restore', _uuid(node), _uuid(old[0])))
            continue
        shapes = [s for s in cmds.listRelatives(node, shapes=True, noIntermediate=True, fullPath=True) or [] if cmds.nodeType(s) in ('mesh', 'nurbsSurface')]
        if not shapes:
            raise ValueError(f'对象需要具有模型或曲面形状：{node}')
        _settable(node, [a + c for a in 'trs' for c in 'xyz'])
        plans.append(('create', _uuid(node), None))
    with atomic_undo_group('切换曲线控制器'):
        for mode, uuid, old in plans:
            node = _path(uuid)
            name = _leaf(node)
            if mode == 'restore':
                old = _path(old)
                cmds.setAttr(old + '.visibility', lock=False)
                cmds.setAttr(old + '.visibility', 1)
                cmds.delete(node)
                result.changed.append(_long(cmds.rename(old, name.rpartition(':')[2])))
                continue
            for attr in ('translate', 'rotate'):
                cmds.setAttr(node + '.' + attr, 0, 0, 0)
            size = cmds.getAttr(node + '.boundingBoxSize')[0][0]
            points = []
            for item in cmds.listRelatives(node, shapes=True, noIntermediate=True, fullPath=True):
                if cmds.nodeType(item) in ('mesh', 'nurbsSurface'):
                    points += cmds.xform(item + ('.vtx[*]' if cmds.nodeType(item) == 'mesh' else '.cv[*][*]'), query=True, worldSpace=True, translation=True)
            xs, ys, zs = points[0::3], points[1::3], points[2::3]
            center = om.MPoint((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (min(zs) + max(zs)) / 2)
            parent = (cmds.listRelatives(node, parent=True, fullPath=True) or [None])[0]
            if parent:
                center = center * om.MMatrix(cmds.getAttr(parent + '.worldInverseMatrix[0]'))
            proxy = _long(cmds.createNode('transform', name=name + 'Con', parent=parent) if parent else cmds.createNode('transform', name=name + 'Con'))
            outlines = []
            if shape == 'cube':
                outlines.append([(x * size * .8, y * size * .8, z * size * .8) for x, y, z in CUBE])
            else:
                for normal in ((0, 0, 1), (1, 0, 0), (0, 1, 0)):
                    temp = cmds.circle(normal=normal, radius=.5 * .9 * size, constructionHistory=False)[0]
                    outlines.append(None)
                    cmds.parent(cmds.listRelatives(temp, shapes=True, fullPath=True)[0], proxy, shape=True, relative=True)
                    cmds.delete(temp)
            for outline in outlines:
                if outline:
                    temp = cmds.curve(degree=1, point=outline)
                    cmds.parent(cmds.listRelatives(temp, shapes=True, fullPath=True)[0], proxy, shape=True, relative=True)
                    cmds.delete(temp)
            for item in cmds.listRelatives(proxy, shapes=True, fullPath=True):
                cmds.move(center.x, center.y, center.z, item + '.cv[*]', relative=True, objectSpace=True)
                cmds.setAttr(item + '.overrideEnabled', True)
                cmds.setAttr(item + '.overrideColor', 22)
            for attr in ('translate', 'rotate', 'scale'):
                cmds.connectAttr(proxy + '.' + attr, node + '.' + attr)
            cmds.setAttr(node + '.visibility', lock=False)
            cmds.setAttr(node + '.visibility', 0)
            cmds.setAttr(node + '.visibility', lock=True)
            cmds.addAttr(proxy, longName=PROXY, attributeType='bool')
            proxy_id = _uuid(proxy)
            short = name.rpartition(':')[2]
            cmds.rename(node, short + 'Old')
            cmds.rename(_path(proxy_id), short)
            result.changed.append(_path(proxy_id))
            result.details[_path(proxy_id)] = _path(uuid)
    result.message = f'工具已切换 {len(plans)} 个控制器。'
    return result


# ---------------------------------------------------------------- 手掌轴向编辑工具 50-205 行
def _rotation(node):
    from maya.api import OpenMaya as om
    matrix = om.MTransformationMatrix(om.MMatrix(commands().getAttr(node + '.worldMatrix[0]')))
    return [om.MAngle(a).asDegrees() for a in matrix.rotation()]


def orient_ik_control(mode='joint', ik_handle='', mirror=False, nodes=None):
    """Insert <控制器>rotOffsetGrp so the IK control axes follow the end joint or world axes."""
    cmds = commands()
    if mode not in ('joint', 'world'):
        raise ValueError('方式应为局部坐标或世界坐标。')
    controls = resolve_nodes(nodes)
    if ik_handle and len(controls) != 1:
        raise ValueError('载入 IK 手柄时只能编辑一个控制器。')
    plans = []
    for control in controls:
        reason = node_edit_reason(control)
        if reason:
            raise ValueError(f'{control}：{reason}')
        children = cmds.listRelatives(control, children=True, type='transform', fullPath=True) or []
        handles = resolve_nodes([ik_handle]) if ik_handle else [c for c in children if cmds.nodeType(c) == 'ikHandle']
        if len(handles) != 1 or cmds.nodeType(handles[0]) != 'ikHandle':
            raise ValueError(f'没有找到 IK 手柄：{control}')
        effector = cmds.listConnections(handles[0] + '.endEffector', source=True, destination=False) or []
        end = cmds.listConnections(effector[0] + '.translateX', source=True, destination=False, type='joint', fullNodeName=True) if effector else []
        if not end:
            raise ValueError(f'IK 手柄没有末端骨骼：{handles[0]}')
        constraints = []
        for item in dict.fromkeys(cmds.listConnections(control, source=False, destination=True, type='constraint') or []):
            kind = cmds.nodeType(item)
            if kind not in ('parentConstraint', 'orientConstraint'):
                continue
            targets = getattr(cmds, kind)(item, query=True, targetList=True) or []
            if len(targets) != 1:
                raise ValueError(f'约束 {item} 有多个目标（ADV IK/FK 切换），本工具不处理。')
            driven = cmds.listConnections(item + '.constraintRotateX', source=False, destination=True, fullNodeName=True) or []
            if driven:
                constraints.append((item, kind, _uuid(driven[0])))
        for child in children:
            if node_edit_reason(child):
                raise ValueError(f'{child}：{node_edit_reason(child)}')
        plans.append((_uuid(control), [_uuid(c) for c in children], _uuid(_long(end[0])), constraints))
    result = AdvResult()
    with atomic_undo_group('编辑 IK 控制器轴向'):
        for control_id, child_ids, end_id, constraints in plans:
            for item, _, _ in constraints:
                cmds.delete(item)
            for uuid in child_ids:
                cmds.parent(_path(uuid), world=True)
            control = _path(control_id)
            name = _leaf(control).rpartition(':')[2] + 'rotOffsetGrp'
            parent = (cmds.listRelatives(control, parent=True, fullPath=True) or [None])[0]
            if parent and _leaf(parent) == name:
                group = parent
            else:
                group = _long(cmds.createNode('transform', name=name, parent=parent) if parent else cmds.createNode('transform', name=name))
                cmds.parent(control, group, relative=True)
            cmds.setAttr(group + '.scale', 1, 1, 1)
            rotation = _rotation(_path(end_id)) if mode == 'joint' else [0, 0, 0]
            cmds.xform(group, worldSpace=True, rotation=rotation)
            if mirror:
                cmds.setAttr(group + '.scale', -1, -1, -1)
            control = _path(control_id)
            for uuid in child_ids:
                cmds.parent(_path(uuid), control)
            for _, kind, driven in constraints:
                getattr(cmds, kind)(control, _path(driven), maintainOffset=True)
            result.changed.append(control)
            result.details[control] = group
    result.message = f'工具已编辑 {len(plans)} 个 IK 控制器的轴向。'
    return result
