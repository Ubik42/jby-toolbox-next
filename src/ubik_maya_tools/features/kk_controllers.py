"""Independent KK controller editing and limited-slider workflows.

Source: Karim Kashefy, kk_controllers 1.8, lines 258-488 and 1647-2084.
The module does not import or execute MEL or embed the original coordinate tables.
"""
from dataclasses import dataclass, field
import math

from ..host.scene import commands, atomic_undo_group, OperationResult, resolve_nodes
from .controller_library import _transforms, _editable, _uid, _byid, _long, _curves
from .joints import name_value

CHANNELS = tuple(p + a for p in ('translate', 'rotate', 'scale') for a in 'XYZ') + ('visibility',)
MATRIX_CHANNELS = CHANNELS[:-1] + ('shearXY', 'shearXZ', 'shearYZ')


@dataclass
class KKResult(OperationResult):
    channel_states: dict = field(default_factory=dict)
    controls: list[str] = field(default_factory=list)
    groups: list[str] = field(default_factory=list)
    geometry_source: str = ''


def create_kk_controller(shape=1, name='kk_control', upper_group=True, size=1., color=15,
                         locked_channels='', path_mode='single_trace', geometry='source_data', source_file='', nodes=None):
    """Create numeric source geometry or a procedural preset at the average pose."""
    from .kk_shapes import preset, knots, ENDPOINT_CLOSED
    paths = preset(shape)
    if path_mode not in ('single_trace', 'multiple_shapes'):
        raise ValueError('曲线路径方式应为单条连续曲线或多条形状。')
    source_knots = None
    geometry_source = 'independent-procedural'
    if geometry == 'source_data':
        from .kk_geometry_data import read_shapes
        shapes, geometry_source = read_shapes(source_file or None)
        paths = [shapes[shape].points]
        source_knots = shapes[shape].knots
    elif geometry != 'procedural':
        raise ValueError('几何方式应为本机原始形状数据或独立重建几何。')
    elif path_mode == 'single_trace':
        from .curve_trace import single_trace
        paths = [single_trace(paths, closed=shape in ENDPOINT_CLOSED)]
    name_value(name)
    if isinstance(size, bool) or not isinstance(size, (int, float)) or not math.isfinite(size) or size <= 0:
        raise ValueError('控制器尺寸倍率应为有限正数。')
    if isinstance(color, bool) or not isinstance(color, int) or not 0 <= color <= 31:
        raise ValueError('Maya 颜色索引应为 0–31。')
    locked = _parse_channels(locked_channels)
    cmds = commands()
    inputs = cmds.ls(selection=True, long=True, objectsOnly=True) if nodes is None else nodes
    targets = resolve_nodes(inputs) if inputs else []
    for target in targets:
        if cmds.nodeType(target) not in ('transform', 'joint'):
            raise ValueError('定位目标应为变换节点或关节。')
    out = KKResult(geometry_source=geometry_source)
    with atomic_undo_group('KK 创建预设控制器'):
        control = _long(cmds.createNode('transform', name=':' + name))
        for i, path in enumerate(paths):
            points = [tuple(v * size for v in point) for point in path]
            values = source_knots if source_knots is not None else knots(points, distance=shape >= 17)
            temp = cmds.curve(degree=1, point=points, knot=values)
            curve = cmds.listRelatives(temp, shapes=True, fullPath=True)[0]
            moved = cmds.parent(curve, control, shape=True, relative=True)[0]
            cmds.rename(moved, ':' + control.rsplit('|', 1)[-1] + f'Shape{i+1}')
            cmds.delete(temp)
        root = control
        if upper_group:
            root = _long(cmds.group(control, name=':' + control.rsplit('|', 1)[-1] + '_grp'))
            cmds.xform(root, objectSpace=True, pivots=(0., 0., 0.))
            control = _long(cmds.listRelatives(root, children=True, type='transform', fullPath=True)[0])
            out.groups.append(root)
        if targets:
            temporary = cmds.parentConstraint(targets, root, maintainOffset=False)
            cmds.delete(temporary)
        cmds.setAttr(root + '.overrideEnabled', True)
        cmds.setAttr(root + '.overrideColor', color)
        for a in CHANNELS:
            cmds.setAttr(root + '.' + a, lock=a in locked, keyable=a not in locked, channelBox=False)
        out.controls.append(control)
        out.changed.extend([root, control] if root != control else [control])
        out.channel_states[root] = _states(root)
    return out


def _states(node):
    cmds = commands()
    return {a: {'locked': bool(cmds.getAttr(node + '.' + a, lock=True)),
                'keyable': bool(cmds.getAttr(node + '.' + a, keyable=True)),
                'channel_box': bool(cmds.getAttr(node + '.' + a, channelBox=True))}
            for a in CHANNELS}


def read_kk_channels(nodes=None):
    """Read each object's channel state without changing the scene."""
    out = KKResult()
    for node in resolve_nodes(nodes):
        if commands().nodeType(node) not in ('transform', 'joint'):
            raise ValueError('请选择控制器、控制器组或关节。')
        out.channel_states[node] = _states(node)
        for a, state in out.channel_states[node].items():
            out.changed.append(f'{node}.{a}：锁定={state["locked"]}，可设关键帧={state["keyable"]}，通道栏={state["channel_box"]}')
    return out


def _parse_channels(value):
    if isinstance(value, str):
        value = value.replace(',', ' ').replace('，', ' ').split()
    aliases = {p[0] + a.lower(): p + a for p in ('translate', 'rotate', 'scale') for a in 'XYZ'}
    aliases['v'] = 'visibility'
    result = [aliases.get(a, a) for a in (value or [])]
    if any(a not in CHANNELS for a in result):
        raise ValueError('通道只能填写 tx ty tz rx ry rz sx sy sz v，或对应完整属性名。')
    return tuple(dict.fromkeys(result))


def set_kk_channels(locked_channels='sx sy sz v', nodes=None):
    """Apply all ten checkboxes: selected channels locked/hidden, others editable."""
    locked = _parse_channels(locked_channels)
    cmds = commands()
    objects = _transforms(nodes)
    for node in objects:
        for a in CHANNELS:
            if cmds.listConnections(node + '.' + a, source=True, destination=False):
                raise ValueError('通道存在输入连接：' + node + '.' + a)
    out = KKResult()
    with atomic_undo_group('KK 设置通道锁定'):
        for node in objects:
            for a in CHANNELS:
                cmds.setAttr(node + '.' + a, lock=a in locked, keyable=a not in locked, channelBox=False)
                out.changed.append(node + '.' + a)
            out.channel_states[node] = _states(node)
    return out


def color_kk_roots(color=15, nodes=None):
    """Set override on selected roots, including offset groups, as KK does."""
    if isinstance(color, bool) or not isinstance(color, int) or not 0 <= color <= 31:
        raise ValueError('Maya 颜色索引应为 0–31。')
    cmds = commands()
    objects = _transforms(nodes, ('overrideEnabled', 'overrideColor', 'overrideRGBColors'))
    out = KKResult()
    with atomic_undo_group('KK 设置根节点颜色'):
        for node in objects:
            cmds.setAttr(node + '.overrideRGBColors', False)
            cmds.setAttr(node + '.overrideEnabled', True)
            cmds.setAttr(node + '.overrideColor', color)
            out.changed.append(node)
    return out


def _roots(nodes):
    cmds = commands()
    objects = _transforms(nodes)
    for node in objects:
        if cmds.nodeType(node) != 'transform':
            raise ValueError('此入口用于曲线控制器和控制器组，请选择普通变换节点。')
        if any(node.startswith(other + '|') for other in objects if other != node):
            raise ValueError('选择同时包含父对象和子对象，请只选择控制器根节点。')
        descendants = cmds.listRelatives(node, allDescendents=True, fullPath=True) or []
        curves = [n for n in descendants if cmds.nodeType(n) == 'nurbsCurve' and not cmds.getAttr(n + '.intermediateObject')]
        if not curves:
            raise ValueError('根节点下没有曲线控制器：' + node)
        for child in [node] + descendants:
            _editable(child)
            if cmds.nodeType(child) not in ('transform', 'nurbsCurve'):
                raise ValueError('根节点包含其他类型的节点，请使用对应绑定入口：' + child)
            if cmds.nodeType(child) == 'nurbsCurve':
                _curves(cmds.listRelatives(child, parent=True, fullPath=True)[0])
            else:
                for a in MATRIX_CHANNELS + ('offsetParentMatrix',):
                    if cmds.listConnections(child + '.' + a, source=True, destination=False):
                        raise ValueError('变换存在输入连接：' + child + '.' + a)
    return objects


def _restore(node, states):
    for a, state in states.items():
        commands().setAttr(node + '.' + a, lock=state['locked'], keyable=state['keyable'], channelBox=state['channel_box'])


def freeze_kk_controllers(nodes=None):
    cmds = commands()
    objects = _roots(nodes)
    identities = [_uid(n) for n in objects]
    states = {uid: _states(_byid(uid)) for uid in identities}
    out = KKResult()
    with atomic_undo_group('KK 冻结控制器变换'):
        for uid in identities:
            node = _byid(uid)
            for a in CHANNELS:
                cmds.setAttr(node + '.' + a, lock=False)
            cmds.makeIdentity(node, apply=True, translate=True, rotate=True, scale=True, normal=0)
            _restore(node, states[uid])
            out.changed.append(node)
    return out


def mirror_kk_controllers(plane='YZ', copy=True, suffix='_mirror', nodes=None):
    """Reflect complete curve-control roots in the world-origin plane."""
    if plane not in ('YZ', 'XZ', 'XY'):
        raise ValueError('镜像平面应为 YZ、XZ 或 XY。')
    if copy:
        name_value('control' + suffix)
    from maya.api import OpenMaya as om
    cmds = commands()
    objects = _roots(nodes)
    snapshot = [(_uid(n), cmds.xform(n, query=True, worldSpace=True, matrix=True), _states(n)) for n in objects]
    values = [1., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1.]
    values[{'YZ': 0, 'XZ': 5, 'XY': 10}[plane]] = -1.
    reflection = om.MMatrix(values)
    out = KKResult()
    with atomic_undo_group('KK 镜像控制器'):
        for uid, matrix, state in snapshot:
            source = _byid(uid)
            shear_locks = {a: cmds.getAttr(source + '.' + a, lock=True) for a in MATRIX_CHANNELS if a.startswith('shear')}
            target = _long(cmds.duplicate(source, returnRootsOnly=True, name=':' + source.rsplit('|', 1)[-1] + suffix)[0]) if copy else source
            for a in MATRIX_CHANNELS:
                cmds.setAttr(target + '.' + a, lock=False)
            cmds.xform(target, worldSpace=True, matrix=list(om.MMatrix(matrix) * reflection))
            _restore(target, state)
            for a, locked in shear_locks.items():
                cmds.setAttr(target + '.' + a, lock=locked)
            out.controls.append(target)
            out.changed.append(target)
    return out


def create_kk_slider(name='kk_slider', width=5., height=5., handle_size=1.):
    name_value(name)
    values = (width, height, handle_size)
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in values):
        raise ValueError('宽度、高度和手柄半径应为有限数字。')
    if width < 0 or height < 0 or handle_size <= 0:
        raise ValueError('宽度和高度应大于或等于零，手柄半径应大于零。')
    cmds = commands()
    out = KKResult()
    with atomic_undo_group('KK 创建限制滑块'):
        border = _long(cmds.curve(name=':' + name + '_border', degree=1, point=[(-width, height, 0), (width, height, 0), (width, -height, 0), (-width, -height, 0), (-width, height, 0)]))
        handle = cmds.circle(name=':' + name + '_handle', normal=(0, 0, 1), radius=handle_size, degree=3, sections=8, constructionHistory=False)[0]
        handle = _long(cmds.parent(handle, border, relative=True)[0])
        for node, color in ((border, 6), (handle, 17)):
            cmds.setAttr(node + '.overrideEnabled', True)
            cmds.setAttr(node + '.overrideColor', color)
        for a in CHANNELS:
            locked = a not in ('translateX', 'translateY') or a == 'translateX' and width == 0 or a == 'translateY' and height == 0
            cmds.setAttr(handle + '.' + a, lock=locked, keyable=not locked, channelBox=False)
        cmds.transformLimits(handle, translationX=(-width, width), enableTranslationX=(True, True), translationY=(-height, height), enableTranslationY=(True, True))
        out.groups.append(border)
        out.controls.append(handle)
        out.changed.extend((border, handle))
    return out


def combine_kk_shapes(nodes=None):
    """Transfer first control's static shapes to the second in world coordinates."""
    cmds = commands()
    objects = _roots(nodes)
    if len(objects) != 2:
        raise ValueError('请先选择来源控制器，再选择接收形状的控制器，共两个对象。')
    source, target = objects
    if cmds.listRelatives(source, children=True, type='transform') or cmds.listAttr(source, userDefined=True):
        raise ValueError('来源控制器包含子层级或自定义属性，无法删除。')
    shapes = _curves(source)
    _curves(target)
    for node in [source] + shapes:
        if cmds.listConnections(node, source=True, destination=True):
            raise ValueError('来源控制器存在场景连接，无法删除：' + node)
    snapshots = []
    for shape in shapes:
        points = [cmds.xform(cv, query=True, worldSpace=True, translation=True) for cv in cmds.ls(shape + '.cv[*]', flatten=True)]
        snapshots.append((_uid(shape), points))
    out = KKResult()
    with atomic_undo_group('KK 合并控制器形状'):
        for uid, points in snapshots:
            cmds.parent(_byid(uid), target, shape=True, relative=True)
            shape = _byid(uid)
            for cv, point in zip(cmds.ls(shape + '.cv[*]', flatten=True), points):
                cmds.xform(cv, worldSpace=True, translation=point)
        cmds.delete(source)
        out.changed.append(target)
    return out
