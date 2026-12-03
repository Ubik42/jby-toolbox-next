"""Small scene utilities from the MSTools/animate8 杂项 folders (batch 022).

Each entry checks its inputs first and writes the scene inside one atomic Undo group.
Source line numbers refer to the original files listed in docs/batches/022-misc-utilities.md.
"""
import math
import os
import random
import re
from dataclasses import dataclass, field

from ..host.scene import OperationResult, commands, resolve_nodes, node_edit_reason, atomic_undo_group


@dataclass
class ToolResult(OperationResult):
    message: str = ''
    details: dict = field(default_factory=dict)


def _long(name):
    return commands().ls(name, long=True)[0]


def _by_uuid(uuid):
    return commands().ls(uuid, long=True)[0]


def _uuid(node):
    return commands().ls(node, uuid=True)[0]


def _reject(nodes):
    for node in nodes:
        reason = node_edit_reason(node)
        if reason:
            raise ValueError(f'{node}：{reason}')


def _plug_free(plug):
    cmds = commands()
    return cmds.getAttr(plug, settable=True) and not cmds.listConnections(plug, source=True, destination=False)


def _short_base(node):
    return node.rsplit('|', 1)[-1].rpartition(':')[2]


# ---------------------------------------------------------------- 将物体锁定在曲线上
CUBE = ((.5, .5, .5), (.5, .5, -.5), (-.5, .5, -.5), (-.5, .5, .5), (.5, .5, .5), (.5, -.5, .5), (.5, -.5, -.5),
        (.5, .5, -.5), (-.5, .5, -.5), (-.5, -.5, -.5), (.5, -.5, -.5), (.5, -.5, .5), (-.5, -.5, .5),
        (-.5, -.5, -.5), (-.5, .5, -.5), (-.5, .5, .5), (-.5, -.5, .5))  # Curve_locked_createCON_pro L231


def _curve_shape(curve):
    cmds = commands()
    if not curve:
        raise ValueError('请先载入曲线。')
    node = resolve_nodes([curve])[0]
    if cmds.nodeType(node) == 'nurbsCurve':
        return node
    shapes = cmds.listRelatives(node, shapes=True, noIntermediate=True, fullPath=True, type='nurbsCurve') or []
    if not shapes:
        raise ValueError('载入的对象不是曲线。')
    return shapes[0]


def _curve_parameters(count):
    # Curve_locked_parameter_pro L293-315: one object at the middle, two at thirds, else ends included.
    if count == 1:
        return [.5]
    if count == 2:
        return [.3333, .6666]
    return [i / (count - 1) for i in range(count)]


def lock_to_curve(curve='', target='joints', count=5, prefix='', create_controls=False, constraint='point',
                  control_size=1., joint_radius=1., control_offset='0 0 0', group_objects=False, nodes=None):
    """Drive joints, selected objects or cube controls along a curve by length percentage."""
    cmds = commands()
    shape = _curve_shape(curve)
    curve_node = cmds.listRelatives(shape, parent=True, fullPath=True)[0]
    if target not in ('joints', 'objects', 'controls'):
        raise ValueError('锁定对象应为骨骼、所选物体或只创建控制器。')
    if constraint not in ('point', 'parent'):
        raise ValueError('约束方式应为点约束或父子约束。')
    if target == 'controls':
        create_controls = True  # L35-45: the third option exists only with controllers.
    try:
        offset = [float(v) for v in str(control_offset).split()]
    except ValueError:
        offset = []
    if len(offset) != 3:
        raise ValueError('控制器偏移需要三个数值，例如 0 1 0。')
    if control_size <= 0 or joint_radius <= 0:
        raise ValueError('控制器大小与骨骼大小需要大于 0。')
    prefix = prefix or _short_base(curve_node)
    if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', prefix):
        raise ValueError('名称前缀只能包含英文字母、数字和下划线。')
    if not prefix.endswith('_'):
        prefix += '_'  # L163-164
    objects = []
    if target == 'objects':
        objects = [n for n in resolve_nodes(nodes) if n != curve_node]
        if not objects:
            raise ValueError('请选择要锁定到曲线上的物体。')
        _reject(objects)
        for node in objects:
            if not cmds.objectType(node, isAType='transform'):
                raise ValueError(f'{node} 不是变换节点。')
            if not group_objects and not _plug_free(node + '.translate'):
                raise ValueError(f'{node} 的位移已锁定或有输入连接。可开启“为物体创建组”。')
            if create_controls and not all(_plug_free(f'{node}.{a}') for a in ('tx', 'ty', 'tz', 'rx', 'ry', 'rz')):
                raise ValueError(f'{node} 的位移或旋转已锁定，无法添加约束。')
        count = len(objects)
    elif not isinstance(count, int) or not 1 <= count <= 1000:
        raise ValueError('创建数量应为 1 到 1000 的整数。')
    result = ToolResult()
    with atomic_undo_group('将物体锁定在曲线上'):
        ids = []
        if target == 'objects':
            ids = [_uuid(n) for n in objects]
            if group_objects:
                ids = [_uuid(_transfer_to_group(_by_uuid(i))) for i in ids]  # L250-278
            cmds.group([_by_uuid(i) for i in ids], name=prefix + 'AllCustomObjGrp#', world=True)
        elif target == 'joints':
            for _ in range(count):
                cmds.select(clear=True)
                ids.append(_uuid(cmds.joint(position=(0, 0, 0), radius=joint_radius, name=prefix + 'joint#')))
            group = cmds.group([_by_uuid(i) for i in ids], name=prefix + 'AllJointGrp#', world=True)
            cmds.xform(group, worldSpace=True, pivots=(0, 0, 0))
        driven = ids
        if create_controls:
            controls, groups = [], []
            for _ in range(count):
                control = cmds.curve(degree=1, point=CUBE, name=prefix + 'con#')
                cmds.setAttr(control + '.translate', *offset)
                cmds.setAttr(control + '.scale', control_size, control_size, control_size)
                cmds.xform(control, worldSpace=True, pivots=(0, 0, 0))
                cmds.makeIdentity(control, apply=True, translate=True, rotate=True, scale=True)
                controls.append(_uuid(control))
                groups.append(_uuid(cmds.group(control, name=control.rsplit('|', 1)[-1] + '_grp#', world=True)))
                cmds.xform(_by_uuid(groups[-1]), worldSpace=True, pivots=(0, 0, 0))
            cmds.group([_by_uuid(i) for i in groups], name=prefix + 'AllConGrp#', world=True)
            for control, item in zip(controls, ids):  # L203-219: no offset, control drives object.
                if constraint == 'point':
                    cmds.pointConstraint(_by_uuid(control), _by_uuid(item), maintainOffset=False)
                else:
                    cmds.parentConstraint(_by_uuid(control), _by_uuid(item), maintainOffset=False)
            driven = groups
        infos = []
        for parameter, item in zip(_curve_parameters(count), driven):  # L317-332
            info = cmds.createNode('pointOnCurveInfo', name=prefix + 'Info#')
            cmds.setAttr(info + '.turnOnPercentage', True)
            cmds.setAttr(info + '.parameter', parameter)
            cmds.connectAttr(shape + '.worldSpace[0]', info + '.inputCurve')
            cmds.connectAttr(info + '.position', _by_uuid(item) + '.translate', force=True)
            infos.append(info)
        result.changed = [_by_uuid(i) for i in driven]
        result.details = {node: info for node, info in zip(result.changed, infos)}
    result.message = f'工具已把 {len(result.changed)} 个对象按曲线长度比例锁定到 {curve_node.rsplit("|", 1)[-1]}。'
    return result


def _transfer_to_group(node):
    """Move translate and rotate from the object to a new parent group (L250-278)."""
    cmds = commands()
    base = re.sub(r'\d+$', '', _short_base(node))
    name = base + '#' if node.endswith('_grp') else base + '_grp#'
    uuid = _uuid(node)
    parent = cmds.listRelatives(node, parent=True, fullPath=True)
    group = _long(cmds.group(empty=True, name=name, parent=parent[0]) if parent else cmds.group(empty=True, name=name, world=True))
    group_uuid = _uuid(group)
    cmds.parent(node, group, relative=True)
    node = _by_uuid(uuid)
    translate, rotate = cmds.getAttr(node + '.translate')[0], cmds.getAttr(node + '.rotate')[0]
    cmds.setAttr(node + '.translate', 0, 0, 0)
    cmds.setAttr(node + '.rotate', 0, 0, 0)
    pivot = cmds.xform(node, query=True, worldSpace=True, rotatePivot=True)
    group = _by_uuid(group_uuid)
    cmds.xform(group, worldSpace=True, pivots=pivot)
    cmds.setAttr(group + '.translate', *translate)
    cmds.setAttr(group + '.rotate', *rotate)
    return group


# ---------------------------------------------------------------- 石头生成工具
def _ball(rng, radii):
    while True:
        v = [rng.uniform(-1, 1) for _ in range(3)]
        if sum(c * c for c in v) <= 1:
            return [c * r for c, r in zip(v, radii)]


def _column(name, sides, rings, radius, rng=None, base_jitter=0.):
    """Polygon column whose vertex rings follow `rings` = [(scale, y), ...]."""
    cmds = commands()
    node = _long(cmds.polyCylinder(radius=1, height=1, subdivisionsX=sides, subdivisionsY=len(rings) - 1,
                                   subdivisionsCaps=0, axis=(0, 1, 0), constructionHistory=False, name=name)[0])
    flat = cmds.xform(node + '.vtx[*]', query=True, objectSpace=True, translation=True)
    for index in range(len(flat) // 3):
        x, y, z = flat[index * 3:index * 3 + 3]
        ring = min(len(rings) - 1, max(0, round((y + .5) * (len(rings) - 1))))
        scale, height = rings[ring]
        r = radius * scale
        if ring == 0 and base_jitter and index < 5:  # crystalGen L262-269: first base vertices.
            d = rng.uniform(-base_jitter, base_jitter / 2)
            x, z = x + d / max(r, 1e-6), z + d / max(r, 1e-6)
        cmds.xform(f'{node}.vtx[{index}]', objectSpace=True, translation=(x * r, height, z * r))
    return node


def _jitter(node, rng, radii):
    cmds = commands()
    flat = cmds.xform(node + '.vtx[*]', query=True, objectSpace=True, translation=True)
    for index in range(len(flat) // 3):
        d = _ball(rng, radii)  # sphrand(<<n,n,n>>) in the softbody expressions L138/L160/L419
        p = flat[index * 3:index * 3 + 3]
        cmds.xform(f'{node}.vtx[{index}]', objectSpace=True, translation=[a + b for a, b in zip(p, d)])


def _smooth(node, divisions, continuity):
    cmds = commands()
    cmds.polySmooth(node, divisions=divisions, continuity=continuity, constructionHistory=True)
    cmds.delete(node, constructionHistory=True)


def create_rocks(rock_type='boulder', count=5, radius=10., height=2, shear=0., noise=.5, global_scale=1.,
                 scale_min=.5, scale_max=1., high_res=False, seed=None, nodes=None):
    """Generate boulder, quartz or stalagmite meshes under a new group at the origin."""
    cmds = commands()
    if rock_type not in ('boulder', 'quartz', 'stalagmite'):
        raise ValueError('石头类型应为圆石、石英或石笋。')
    if not isinstance(count, int) or not 1 <= count <= 200 or (rock_type == 'stalagmite' and count < 2):
        raise ValueError('数量应为 1 到 200 的整数；石笋至少需要 2 个。')
    if not isinstance(height, int) or not 1 <= height <= 20:
        raise ValueError('高度比例应为 1 到 20 的整数。')
    if global_scale <= 0 or scale_min <= 0 or scale_max < scale_min or radius < 0 or noise < 0:
        raise ValueError('缩放需要大于 0，最大缩放不小于最小缩放，分布半径与噪波不能为负。')
    rng = random.Random(None if seed is None else int(seed))
    result = ToolResult()
    with atomic_undo_group('生成石头'):
        if rock_type == 'boulder':
            group = _long(cmds.createNode('transform', name='boulderGroup1'))
            for _ in range(count):  # bolderGen L94-214
                sides, r = rng.randint(4, 10), rng.uniform(1.5, 3)
                segments = max(1, height // 2)
                rings = [(1., 0.)] + [(1 + rng.uniform(-.25, .25), height * (i + 1) / segments) for i in range(segments)]
                rock = _column('boulder1', sides, rings, r)
                cmds.polyTriangulate(rock, constructionHistory=False)
                _jitter(rock, rng, (noise,) * 3)
                if high_res:  # L150-171
                    _smooth(rock, 2, .8)
                    _jitter(rock, rng, (.1, .1, .1))
                    _smooth(rock, 1, .5)
                else:
                    _smooth(rock, 1, 1.)
                s = rng.uniform(scale_min, scale_max)
                cmds.setAttr(rock + '.scale', s, s, s)
                cmds.setAttr(rock + '.shearXY', shear)
                cmds.setAttr(rock + '.translate', rng.uniform(-radius, radius), 0, rng.uniform(-radius, radius))
                cmds.setAttr(rock + '.rotateY', rng.uniform(0, 360))
                cmds.parent(rock, group)
        elif rock_type == 'quartz':
            group = _long(cmds.createNode('transform', name='quartzGroup1'))
            for _ in range(count):  # crystalGen L245-310
                r = rng.uniform(.4, 1.2)
                body = rng.uniform(scale_min, scale_max * 8)
                tip = body + rng.uniform(.4, .8)
                rock = _column('quartz1', 6, [(1., 0.), (1., body), (.01, tip)], r, rng, .4)
                flat = cmds.xform(rock + '.vtx[*]', query=True, objectSpace=True, translation=True)
                for index in range(len(flat) // 3):
                    if abs(flat[index * 3 + 1] - body) < 1e-6:  # L290-295: lift the shoulder ring.
                        cmds.move(0, rng.uniform(-.3, .3), 0, f'{rock}.vtx[{index}]', relative=True, objectSpace=True)
                cmds.setAttr(rock + '.rotateX', rng.uniform(-85, 85))
                cmds.setAttr(rock + '.rotateZ', rng.uniform(-85, 85))
                cmds.parent(rock, group)
        else:
            parts = []
            for _ in range(count):  # stalagGen L338-391
                h, y = rng.uniform(1, 3), 0.
                rings, scale = [(1., 0.)], 1.
                for step, factor in ((h, .7), (1.5, .7), (1.5, .7), (1.5, .7), (.9, .4)):
                    y, scale = y + step, scale * factor
                    rings.append((scale, y))
                part = _column('stalagmitePart1', rng.randint(8, 12), rings, rng.uniform(1, 2))
                cmds.setAttr(part + '.scaleY', rng.uniform(1, 3))
                cmds.setAttr(part + '.translate', rng.uniform(-radius / 6, radius / 6), -1, rng.uniform(-radius / 6, radius / 6))
                parts.append(part)
            # The original unions parts with polyBoolOp (L395-410); polyUnite keeps the shells and is stable.
            rock = _long(cmds.polyUnite(parts, constructionHistory=False, name='stalagmite1')[0])
            _jitter(rock, rng, (.2, .1, .2))
            _smooth(rock, 1, 1.)
            cmds.setAttr(rock + '.scale', scale_max, scale_min, scale_max)  # L438
            cmds.makeIdentity(rock, apply=True, translate=True, rotate=True, scale=True)
            group = _long(cmds.group(rock, name='stalagmiteGroup1', world=True))
        cmds.setAttr(group + '.scale', global_scale, global_scale, global_scale)
        cmds.makeIdentity(group, apply=True, translate=True, rotate=True, scale=True)  # L218-221
        result.changed = cmds.listRelatives(group, children=True, fullPath=True, type='transform') or []
        result.details = {'group': group}
    result.message = f'工具已在 {group.rsplit("|", 1)[-1]} 下生成 {len(result.changed)} 个石头模型。'
    return result


# ---------------------------------------------------------------- 输出模型序列工具
FORMATS = {'ma': ('mayaAscii', None), 'mb': ('mayaBinary', None), 'obj': ('OBJexport', 'objExport'),
           'fbx': ('FBX export', 'fbxmaya'), 'dae': ('DAE_FBX export', 'fbxmaya')}  # L60-65


def export_sequence(directory='', base_name='model', file_format='obj', start=1, end=10, overwrite=False, nodes=None):
    """Export each selected object once per frame as <base><order>.<frame>.<ext> (L49-80)."""
    cmds = commands()
    if file_format not in FORMATS:
        raise ValueError('输出格式应为 obj、ma、mb、fbx 或 dae。')
    if not directory or not os.path.isdir(directory):
        raise ValueError('输出目录不存在。')
    if not re.fullmatch(r'[^\\/:*?"<>|]+', base_name or ''):
        raise ValueError('文件名称不能为空，也不能包含路径字符。')
    if not isinstance(start, int) or not isinstance(end, int) or end < start:
        raise ValueError('结束帧需要不小于开始帧。')
    targets = resolve_nodes(nodes)
    file_type, plugin = FORMATS[file_format]
    if plugin and not cmds.pluginInfo(plugin, query=True, loaded=True):
        cmds.loadPlugin(plugin, quiet=True)
    jobs = [(node, frame, os.path.join(directory, f'{base_name}{index}.{frame}.{file_format}'))
            for index, node in enumerate(targets) for frame in range(start, end + 1)]
    existing = [path for _, _, path in jobs if os.path.exists(path)]
    if existing and not overwrite:
        raise ValueError(f'{len(existing)} 个输出文件已存在，例如 {existing[0]}。开启覆盖后再执行。')
    time = cmds.currentTime(query=True)
    result = ToolResult()
    with atomic_undo_group('输出模型序列'):
        try:
            for node, frame, path in jobs:
                cmds.currentTime(frame, edit=True)
                cmds.select(node, replace=True)
                cmds.file(path, force=True, options='groups=1;ptgroups=1;materials=1;smoothing=1;normals=1',
                          type=file_type, preserveReferences=True, exportSelected=True)
                result.details.setdefault(node, []).append(path)
        finally:
            cmds.currentTime(time, edit=True)
    result.changed = targets
    result.message = f'工具已输出 {len(jobs)} 个文件到 {directory}。'
    return result


# ---------------------------------------------------------------- 属性移动工具
def _top_user_attributes(node):
    cmds = commands()
    return [a for a in cmds.listAttr(node, userDefined=True) or []
            if '.' not in a and not cmds.attributeQuery(a, node=node, listParent=True)]


def move_user_attributes(direction='up', attributes=None, nodes=None):
    """Move user-defined attributes one place up or down in the Channel Box order."""
    cmds = commands()
    if direction not in ('up', 'down'):
        raise ValueError('移动方向应为上移或下移。')
    if not attributes:
        attributes = (cmds.channelBox('mainChannelBox', query=True, selectedMainAttributes=True) or []) \
            if cmds.channelBox('mainChannelBox', exists=True) else []
    if not attributes:
        raise ValueError('请在通道盒选择属性，或填写属性名。')
    targets = resolve_nodes(nodes)
    _reject(targets)
    plans = {}
    for node in targets:
        order = _top_user_attributes(node)
        chosen = [a for a in order if a in attributes or cmds.attributeQuery(a, node=node, shortName=True) in attributes]
        if not chosen:
            continue
        desired = list(order)
        steps = chosen if direction == 'up' else list(reversed(chosen))
        for attr in steps:
            i = desired.index(attr)
            j = i - 1 if direction == 'up' else i + 1
            if 0 <= j < len(desired) and desired[j] not in chosen:
                desired[i], desired[j] = desired[j], desired[i]
        first = next((k for k, (a, b) in enumerate(zip(order, desired)) if a != b), None)
        if first is None:
            continue
        moved = desired[first:]
        for attr in moved:
            if cmds.getAttr(f'{node}.{attr}', lock=True):
                raise ValueError(f'{node}.{attr} 已锁定，无法调整顺序。')
        plans[_uuid(node)] = moved
    if not plans:
        raise ValueError('所选属性已在端点，或不是用户自定义属性。')
    result = ToolResult()
    with atomic_undo_group('移动自定义属性'):
        for uuid, moved in plans.items():
            node = _by_uuid(uuid)
            for attr in moved:
                # gtMoveUpDnAttrsProc L53-70: deleteAttr then undo re-creates the attribute at the end
                # with its value, keys and connections. Maya does not record the order in Undo.
                cmds.deleteAttr(f'{node}.{attr}')
                cmds.undo()
            result.changed.append(node)
            result.details[node] = _top_user_attributes(node)
    result.message = f'工具已调整 {len(result.changed)} 个物体的属性顺序。撤销不会恢复顺序，请反向再执行一次。'
    return result


# ---------------------------------------------------------------- 随机摆放物体工具
def randomize_transforms(channel='translate', axes='xyz', minimum=0., maximum=1., uniform=False, seed=None, nodes=None):
    """Set random values on selected transform channels (gtRand/gtRandR/gtRandS L95-186)."""
    cmds = commands()
    if channel not in ('translate', 'rotate', 'scale'):
        raise ValueError('通道应为位移、旋转或缩放。')
    axes = axes.lower()
    if not axes or set(axes) - set('xyz'):
        raise ValueError('轴向只能填写 x、y、z 的组合。')
    if maximum < minimum:
        raise ValueError('最大值不能小于最小值。')
    targets = resolve_nodes(nodes)
    _reject(targets)
    plugs = [f'{n}.{channel}{a.upper()}' for n in targets for a in dict.fromkeys(axes)]
    for plug in plugs:
        if not cmds.objExists(plug) or not _plug_free(plug):
            raise ValueError(f'{plug} 不存在、已锁定或有输入连接。')
    rng = random.Random(None if seed is None else int(seed))
    result = ToolResult(changed=targets)
    with atomic_undo_group('随机摆放物体'):
        for node in targets:
            shared = rng.uniform(minimum, maximum)
            for a in dict.fromkeys(axes):
                value = shared if uniform else rng.uniform(minimum, maximum)
                cmds.setAttr(f'{node}.{channel}{a.upper()}', value)
                result.details.setdefault(node, {})[channel + a.upper()] = value
    result.message = f'工具已为 {len(targets)} 个物体设置随机{ {"translate": "位移", "rotate": "旋转", "scale": "缩放"}[channel] }。'
    return result


# ---------------------------------------------------------------- 随机选择
def random_select(mode='percent', value=50., seed=None, nodes=None):
    """Keep a random subset of the selected objects or components (sel_Bfb/sel_num L6-23)."""
    cmds = commands()
    items = cmds.ls(nodes if nodes is not None else cmds.ls(selection=True), flatten=True, long=True) or []
    if not items:
        raise ValueError('请先选择物体或点、线、面。')
    if mode == 'percent':
        if not 0 < value <= 100:
            raise ValueError('百分比应在 0 到 100 之间。')
        number = int(value * len(items) / 100)
    elif mode == 'count':
        number = int(value)
    else:
        raise ValueError('方式应为百分比或个数。')
    if number < 1 or number >= len(items):  # L10-12: the subset must be smaller than the selection.
        raise ValueError(f'随机个数为 {number}，需要在 1 到 {len(items) - 1} 之间。')
    chosen = random.Random(None if seed is None else int(seed)).sample(items, number)
    with atomic_undo_group('随机选择', restore_selection=False):
        cmds.select(chosen, replace=True)
    return ToolResult(changed=chosen, message=f'工具已从 {len(items)} 项中随机选择 {number} 项。')


# ---------------------------------------------------------------- 通道盒属性编辑工具
CHANNEL_STATES = {'keyable': (True, False), 'keyable_locked': (True, True), 'hidden': (False, False),
                  'hidden_locked': (False, True)}


def set_channel_flags(translate='keyable', rotate='keyable', scale='keyable', visibility='keyable', hierarchy=False, nodes=None):
    """Set keyable and lock state of TRS and visibility channels (gtAttrConAct L60-111)."""
    cmds = commands()
    groups = {'translate': ('tx', 'ty', 'tz'), 'rotate': ('rx', 'ry', 'rz'), 'scale': ('sx', 'sy', 'sz'), 'visibility': ('v',)}
    states = {'translate': translate, 'rotate': rotate, 'scale': scale, 'visibility': visibility}
    for state in states.values():
        if state != 'skip' and state not in CHANNEL_STATES:
            raise ValueError('通道状态应为不修改、可设关键帧、可设关键帧并锁定、隐藏或隐藏并锁定。')
    if all(s == 'skip' for s in states.values()):
        raise ValueError('请至少选择一组需要修改的通道。')
    result = ToolResult()
    targets = []
    for node in resolve_nodes(nodes, descendants=hierarchy):
        if cmds.nodeType(node) not in ('joint', 'transform', 'ikHandle'):  # L91
            continue
        reason = node_edit_reason(node)
        if reason:
            result.skipped[node] = reason
        else:
            targets.append(node)
    if not targets:
        raise ValueError('没有可修改的变换、骨骼或 IK 手柄。')
    with atomic_undo_group('设置通道盒属性状态'):
        for node in targets:
            for group, state in states.items():
                if state == 'skip':
                    continue
                keyable, locked = CHANNEL_STATES[state]
                for attr in groups[group]:
                    cmds.setAttr(f'{node}.{attr}', keyable=keyable, lock=locked)
            result.changed.append(node)
    result.message = f'工具已修改 {len(result.changed)} 个节点的通道状态，跳过 {len(result.skipped)} 个引用或锁定节点。'
    return result


# ---------------------------------------------------------------- 显示物体工具
def toggle_visibility(shapes=False, lock=True, nodes=None):
    """Invert visibility on objects or their shapes, then optionally lock it (gtVisbleAndLockProc L43-77)."""
    cmds = commands()
    targets = resolve_nodes(nodes)
    if shapes:
        targets = [s for n in targets for s in cmds.listRelatives(n, shapes=True, fullPath=True) or []]
        if not targets:
            raise ValueError('所选物体没有形节点。')
    _reject(targets)
    for node in targets:
        if cmds.listConnections(node + '.visibility', source=True, destination=False):
            raise ValueError(f'{node}.visibility 有输入连接。')
    result = ToolResult()
    with atomic_undo_group('切换物体显示'):
        for node in targets:
            cmds.setAttr(node + '.visibility', lock=False)
            value = not cmds.getAttr(node + '.visibility')
            cmds.setAttr(node + '.visibility', value, lock=lock)
            result.changed.append(node)
            result.details[node] = value
    shown = sum(result.details.values())
    result.message = f'工具已显示 {shown} 个、隐藏 {len(targets) - shown} 个对象' + ('，并锁定显示属性。' if lock else '。')
    return result


# ---------------------------------------------------------------- 修复模型过远出错
def _mesh_shape(node):
    cmds = commands()
    shapes = cmds.listRelatives(node, shapes=True, noIntermediate=True, fullPath=True, type='mesh') or []
    if len(shapes) != 1:
        raise ValueError(f'{node} 需要有一个模型形节点。')
    return shapes[0]


def _clean_duplicate(node):
    cmds = commands()
    for child in cmds.listRelatives(node, children=True, fullPath=True) or []:
        if cmds.objectType(child, isAType='transform') or cmds.getAttr(child + '.intermediateObject'):
            cmds.delete(child)


def fix_far_smooth(nodes=None):
    """Make a near-origin wrapped copy of far-away meshes so smoothing stays precise (smooth_fix L2-60)."""
    cmds = commands()
    sources = resolve_nodes(nodes)
    for node in sources:  # referenced animation caches are the common case; edits become reference edits
        reason = node_edit_reason(node, allow_referenced=True)
        if reason:
            raise ValueError(f'{node}：{reason}')
        _mesh_shape(node)
        if not cmds.getAttr(node + '.visibility', settable=True):
            raise ValueError(f'{node}.visibility 已锁定或有输入连接。')
    result = ToolResult()
    with atomic_undo_group('修复模型过远出错'):
        for node in sources:
            shape = _mesh_shape(node)
            for smooth in cmds.listConnections(shape + '.inMesh', source=True, destination=False, type='polySmoothFace') or []:
                cmds.setAttr(smooth + '.divisions', 0)  # L9-16
            pivot = cmds.pointPosition(node + '.vtx[0]', world=True)  # L38
            short = _short_base(node)
            copy = _long(cmds.duplicate(node, name=short + '_fix')[0])  # L19
            _clean_duplicate(copy)
            for attr in ('tx', 'ty', 'tz', 'rx', 'ry', 'rz', 'sx', 'sy', 'sz'):
                cmds.setAttr(f'{copy}.{attr}', lock=False)  # L21-29
            cmds.move(-pivot[0], -pivot[1], -pivot[2], copy + '.vtx[*]', relative=True, worldSpace=True)  # L40-43
            cmds.move(pivot[0], pivot[1], pivot[2], copy, relative=True, worldSpace=True)  # L48
            base = _long(cmds.duplicate(node, name=short + '_fixBase')[0])
            _clean_duplicate(base)
            cmds.setAttr(base + '.visibility', False)
            cmds.setAttr(node + '.visibility', False)  # L32
            wrap = _wrap(copy, shape, base)  # CreateWrap L55: copy follows the original.
            result.changed.append(copy)
            result.details[copy] = {'source': node, 'wrap': wrap, 'base': base, 'offset': pivot}
    result.message = f'工具已为 {len(result.changed)} 个模型创建靠近原点的包裹副本，请对 *_fix 模型执行平滑。'
    return result


def _wrap(driven, driver_shape, base):
    cmds = commands()
    wrap = cmds.deformer(driven, type='wrap')[0]
    cmds.setAttr(wrap + '.weightThreshold', 0)
    cmds.setAttr(wrap + '.maxDistance', 1)
    cmds.setAttr(wrap + '.exclusiveBind', 1)
    cmds.setAttr(wrap + '.autoWeightThreshold', 1)
    cmds.setAttr(wrap + '.falloffMode', 0)
    for attr, kind, value in (('dropoff', 'double', 4), ('smoothness', 'double', 0), ('inflType', 'short', 2)):
        cmds.addAttr(base, longName=attr, attributeType=kind, defaultValue=value)
        cmds.connectAttr(f'{base}.{attr}', f'{wrap}.{attr}[0]')
    cmds.connectAttr(driver_shape + '.worldMesh[0]', wrap + '.driverPoints[0]')
    cmds.connectAttr(_mesh_shape(base) + '.worldMesh[0]', wrap + '.basePoints[0]')
    cmds.connectAttr(driven + '.worldMatrix[0]', wrap + '.geomMatrix', force=True)
    return wrap


# ---------------------------------------------------------------- 查找模型相同的面
def select_duplicate_faces(decimals=4, nodes=None):
    """Select faces whose centre repeats an earlier face of the same mesh (查找模型相同的面.py L10-23)."""
    from maya.api import OpenMaya as om
    cmds = commands()
    if not isinstance(decimals, int) or not 0 <= decimals <= 8:
        raise ValueError('小数位数应为 0 到 8 的整数。')
    meshes = [_mesh_shape(n) if cmds.nodeType(n) != 'mesh' else n for n in resolve_nodes(nodes)]
    faces = []
    result = ToolResult()
    for shape in dict.fromkeys(meshes):
        selection = om.MSelectionList()
        selection.add(shape)
        iterator = om.MItMeshPolygon(selection.getDagPath(0))
        seen, found = set(), []
        while not iterator.isDone():
            c = iterator.center()
            key = (round(c.x, decimals), round(c.y, decimals), round(c.z, decimals))
            if key in seen:
                found.append(iterator.index())
            seen.add(key)
            iterator.next()
        transform = cmds.listRelatives(shape, parent=True, fullPath=True)[0]
        faces += [f'{transform}.f[{i}]' for i in found]
        result.details[transform] = found
    with atomic_undo_group('查找相同的面', restore_selection=False):
        cmds.select(faces, replace=True) if faces else cmds.select(clear=True)
    result.changed = faces
    result.message = f'工具找到并选择了 {len(faces)} 个与其他面中心重合的面。'
    return result


# ---------------------------------------------------------------- 快速打开工程目录
def open_project_folder(folder='', open_folder=True, nodes=None):
    """List the current project's folders and open one in the file browser (快速打开工程目录.mel L1-64)."""
    cmds = commands()
    root = cmds.workspace(query=True, fullName=True)
    path = os.path.normpath(os.path.join(root, folder)) if folder else os.path.normpath(root)
    if not os.path.isdir(path):
        raise ValueError(f'目录不存在：{path}')
    subfolders = sorted(d for d in os.listdir(root) if os.path.isdir(os.path.join(root, d)))
    if open_folder:
        os.startfile(path)  # The original calls system("load <folder>").
    return ToolResult(changed=[path], details={'root': root, 'folders': subfolders},
                      message=(f'已打开 {path}。' if open_folder else f'工程目录 {root} 下有 {len(subfolders)} 个子目录。'))
