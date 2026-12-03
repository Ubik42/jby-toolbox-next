"""Joint-chain nHair dynamics: curve shapes on joints, dynamic chain, collider, air field, bake and removal.

Source: MSTools/绑定/骨骼动力学工具.mel (大肥羊牌贴心小工具). Independent re-implementation that builds
the nucleus/hairSystem/follicle network directly instead of calling makeCurvesDynamicHairs.
"""
import math
from dataclasses import dataclass, field

from ..host.scene import OperationResult, atomic_undo_group, commands, node_edit_reason, resolve_nodes

LINKS = ('hairRoot', 'hairTip', 'hairSystem', 'hairFollicle', 'hairOutCurve', 'hairIk', 'hairLocator', 'hairGroup',
         'hairActive', 'hairRootParent')
# 311-392 行：控制球属性与 hairSystem 属性的对应关系。
ATTRS = (('stiffness', .001, 'stiffness'), ('lengthFlex', 0., 'lengthFlex'), ('damping', .05, 'damp'),
         ('drag', 0., 'drag'), ('friction', .5, 'friction'), ('mass', 1., 'mass'), ('gravity', .98, 'gravity'),
         ('strength', 0., 'turbulenceStrength'), ('frequency', .2, 'turbulenceFrequency'),
         ('speed', .2, 'turbulenceSpeed'), ('start_frame', 1., 'startFrame'),
         ('startCurveAttraction', 0., 'startCurveAttract'), ('colliderWidthOffset', 0., 'collideWidthOffset'),
         ('colliderOverSample', 0., 'collideOverSample'))


@dataclass
class HairResult(OperationResult):
    message: str = ''
    details: dict = field(default_factory=dict)


def _long(node):
    return commands().ls(node, long=True)[0]


def _uuid(node):
    return commands().ls(node, uuid=True)[0]


def _path(uuid):
    return commands().ls(uuid, long=True)[0]


def _leaf(node):
    return node.rsplit('|', 1)[-1].rpartition(':')[2]


# ---------------------------------------------------------------- 487-574 行：给骨骼添加曲线形状
def add_joint_curve_shapes(radius=1., offset_group=True, nodes=None):
    cmds = commands()
    if isinstance(radius, bool) or not isinstance(radius, (int, float)) or not math.isfinite(radius) or radius <= 0:
        raise ValueError('圆环半径应为正数。')
    roots = resolve_nodes(nodes)
    if any(cmds.nodeType(n) != 'joint' for n in roots):
        raise ValueError('请选择根骨骼。')
    joints = []
    for root in roots:
        joints += [root] + (cmds.listRelatives(root, allDescendents=True, type='joint', fullPath=True) or [])[::-1]
    joints = [j for j in dict.fromkeys(joints) if cmds.listRelatives(j, children=True, type='joint')]
    if not joints:
        raise ValueError('所选骨骼没有子骨骼；末端骨骼不添加形状。')
    result = HairResult()
    plan = []
    for joint in joints:
        reason = node_edit_reason(joint)
        if not reason and offset_group and any(
                cmds.getAttr(joint + '.' + a, lock=True) or cmds.listConnections(joint + '.' + a, source=True, destination=False)
                for a in ('tx', 'ty', 'tz', 'rx', 'ry', 'rz', 'jox', 'joy', 'joz')):
            reason = '骨骼平移、旋转或骨骼方向已锁定或带有输入。'
        if reason:
            result.skipped[joint] = reason
        else:
            plan.append(_uuid(joint))
    with atomic_undo_group('给骨骼添加曲线形状'):
        for uuid in plan:
            joint = _path(uuid)
            temp = cmds.circle(normal=(1, 0, 0), radius=radius, constructionHistory=False)[0]
            shape = cmds.listRelatives(temp, shapes=True, fullPath=True)[0]
            cmds.parent(shape, joint, shape=True, relative=True)
            cmds.delete(temp)
            cmds.rename(cmds.listRelatives(joint, shapes=True, fullPath=True)[-1], _leaf(joint) + 'Shape#')
            if offset_group:
                # 原版用 t/r 数值复制到组（忽略骨骼方向），这里改为按世界矩阵对齐后清零。
                parent = cmds.listRelatives(joint, parent=True, fullPath=True)
                group = cmds.createNode('transform', name=_leaf(joint) + '_grp', parent=parent[0]) if parent else cmds.createNode('transform', name=_leaf(joint) + '_grp')
                cmds.matchTransform(group, joint, position=True, rotation=True)
                cmds.parent(_path(uuid), group)
                joint = _path(uuid)
                for attr in ('translate', 'rotate', 'jointOrient'):
                    cmds.setAttr(joint + '.' + attr, 0, 0, 0)
            result.changed.append(_path(uuid))
    result.message = f'工具已给 {len(result.changed)} 个骨骼添加圆环形状，跳过 {len(result.skipped)} 个。'
    return result


# ---------------------------------------------------------------- 196-435 行：生成动力学系统
def _chain(root):
    cmds = commands()
    chain = [root]
    while True:
        children = cmds.listRelatives(chain[-1], children=True, type='joint', fullPath=True) or []
        if not children:
            return chain
        if len(children) > 1:
            raise ValueError(f'骨骼链在 {chain[-1]} 处分叉，请选择单链根骨骼。')
        chain.append(children[0])


def _free_index(plug):
    cmds = commands()
    used = cmds.getAttr(plug, multiIndices=True) or []
    return next(i for i in range(len(used) + 1) if i not in used or not cmds.listConnections(f'{plug}[{i}]', source=True, destination=False))


def _nucleus():
    cmds = commands()
    found = cmds.ls(type='nucleus')
    if found:
        return found[0]
    nucleus = cmds.createNode('nucleus', name='nucleus#')
    cmds.connectAttr('time1.outTime', nucleus + '.currentTime')
    return nucleus


def _link(control, attr, node):
    cmds = commands()
    cmds.addAttr(control, longName=attr, attributeType='message')
    if node:
        cmds.connectAttr(node + '.message', control + '.' + attr)


def _linked(control, attr):
    cmds = commands()
    if not cmds.attributeQuery(attr, node=control, exists=True):
        return None
    found = cmds.listConnections(control + '.' + attr, source=True, destination=False, fullNodeName=True) or []
    return _long(found[0]) if found else None


def _controls(nodes):
    cmds = commands()
    controls = resolve_nodes(nodes)
    for control in controls:
        if not _linked(control, 'hairSystem'):
            raise ValueError(f'请选择由本工具生成的动力学控制球：{control}')
    return controls


def create_hair_chain(tip_pin=False, nodes=None):
    cmds = commands()
    roots = resolve_nodes(nodes)
    if len(roots) != 1 or cmds.nodeType(roots[0]) != 'joint':
        raise ValueError('请选择一个根骨骼。')
    chain = _chain(roots[0])
    if len(chain) < 2:
        raise ValueError('骨骼链至少需要两个骨骼。')
    for joint in chain:
        reason = node_edit_reason(joint)
        if reason:
            raise ValueError(f'{joint}：{reason}')
    if cmds.listConnections(chain[0] + '.message', type='ikHandle') or any(cmds.listConnections(j, type='ikEffector') for j in chain):
        raise ValueError('骨骼链已经带有 IK。')
    name = _leaf(chain[0])
    points = [cmds.xform(j, query=True, worldSpace=True, translation=True) for j in chain]
    root_parent = (cmds.listRelatives(chain[0], parent=True, fullPath=True) or [None])[0]
    moving = root_parent if root_parent and _leaf(root_parent) == name + '_grp' else chain[0]
    holder = (cmds.listRelatives(moving, parent=True, fullPath=True) or [None])[0]
    if moving != chain[0] and node_edit_reason(moving):
        raise ValueError(f'{moving}：{node_edit_reason(moving)}')
    ids = [_uuid(j) for j in chain]
    moving_id = _uuid(moving)
    radius = cmds.getAttr(chain[0] + '.radius')
    result = HairResult()
    with atomic_undo_group('生成骨骼动力学系统'):
        nucleus = _nucleus()
        start = _long(cmds.curve(degree=1, point=points, name=name + '_crv'))
        system = _long(cmds.createNode('transform', name='hairsystem_' + name))
        hair = cmds.createNode('hairSystem', name='hairsystem_' + name + 'Shape', parent=system)
        cmds.setAttr(hair + '.clumpWidth', .00001)
        cmds.setAttr(hair + '.hairsPerClump', 1)
        cmds.connectAttr('time1.outTime', hair + '.currentTime')
        slot = _free_index(nucleus + '.inputActive')
        cmds.connectAttr(hair + '.currentState', f'{nucleus}.inputActive[{slot}]')
        cmds.connectAttr(hair + '.startState', f'{nucleus}.inputActiveStart[{slot}]')
        cmds.connectAttr(f'{nucleus}.outputObjects[{slot}]', hair + '.nextState')
        follicle = _long(cmds.createNode('transform', name='follicle_' + name))
        follicle_shape = cmds.createNode('follicle', name='follicle_' + name + 'Shape', parent=follicle)
        for attr, value in (('restPose', 1), ('startDirection', 1), ('degree', 1), ('pointLock', 1)):
            cmds.setAttr(follicle_shape + '.' + attr, value)
        start = _long(cmds.parent(start, follicle)[0])
        start_shape = cmds.listRelatives(start, shapes=True, fullPath=True)[0]
        start_id = _uuid(start)
        cmds.connectAttr(start_shape + '.local', follicle_shape + '.startPosition')
        cmds.connectAttr(start + '.worldMatrix[0]', follicle_shape + '.startPositionMatrix')
        cmds.connectAttr(follicle_shape + '.outHair', hair + '.inputHair[0]')
        cmds.connectAttr(hair + '.outputHair[0]', follicle_shape + '.currentPosition')
        out = _long(cmds.createNode('transform', name='out_crv_' + name))
        out_shape = cmds.createNode('nurbsCurve', name='out_crv_' + name + 'Shape', parent=out)
        cmds.connectAttr(follicle_shape + '.outCurve', out_shape + '.create')
        cmds.setAttr(out + '.inheritsTransform', 0)
        # 229-236 行：根骨骼位置和朝向的定位器，承载毛囊、骨骼链和 hairSystem。
        locator = _long(cmds.spaceLocator(name='LOC_' + name)[0])
        cmds.matchTransform(locator, chain[0], position=True, rotation=True)
        for axis in 'XYZ':
            cmds.setAttr(locator + '.localScale' + axis, radius * 1.5)
        group = _long(cmds.group(empty=True, name='LOC_' + name + '_grp', parent=holder) if holder else cmds.group(empty=True, name='LOC_' + name + '_grp', world=True))
        locator = _long(cmds.parent(locator, group)[0])
        follicle = _long(cmds.parent(follicle, locator)[0])
        system = _long(cmds.parent(system, locator)[0])
        cmds.parent(_path(moving_id), locator)
        out = _long(cmds.parent(out, group)[0])
        chain = [_path(i) for i in ids]
        ik = cmds.ikHandle(startJoint=chain[0], endEffector=chain[-1], solver='ikSplineSolver', createCurve=False,
                           curve=_path(start_id), name='hair_IKH_' + name)[0]
        cmds.connectAttr(out_shape + '.worldSpace[0]', ik + '.inCurve', force=True)
        ik = _long(cmds.parent(ik, locator)[0])
        for node in (follicle, system, ik, out):
            cmds.setAttr(node + '.visibility', 0)
        control = _long(cmds.createNode('transform', name='hairCtrl_' + name, parent=locator))
        cmds.createNode('implicitSphere', name='hairCtrl_' + name + 'Shape', parent=control)
        cmds.parentConstraint(chain[-1], control)
        cmds.setAttr(chain[-1] + '.visibility', 0)
        for attr in ('tx', 'ty', 'tz', 'rx', 'ry', 'rz'):
            cmds.setAttr(control + '.' + attr, lock=True, keyable=False, channelBox=False)
        cmds.addAttr(control, longName='active', attributeType='bool', defaultValue=True)
        cmds.setAttr(control + '.active', channelBox=True)
        cmds.addAttr(control, longName='ctrl_size', attributeType='double', defaultValue=radius * 1.5, keyable=True)
        for attr, value, target in ATTRS:
            cmds.addAttr(control, longName=attr, attributeType='double', defaultValue=value, keyable=attr not in ('start_frame', 'colliderOverSample'))
            if attr in ('start_frame', 'colliderOverSample'):
                cmds.setAttr(control + '.' + attr, channelBox=True)
            cmds.connectAttr(control + '.' + attr, hair + '.' + target, force=True)
        for axis in 'xyz':
            cmds.connectAttr(control + '.ctrl_size', control + '.s' + axis)
            cmds.setAttr(control + '.s' + axis, lock=True, keyable=False, channelBox=False)
        # 377-379 行：active 控制 simulationMethod（0 或 3）与 ikBlend。
        active = cmds.createNode('multDoubleLinear', name='hairActive_' + name)
        cmds.setAttr(active + '.input2', 3)
        cmds.connectAttr(control + '.active', active + '.input1')
        cmds.connectAttr(active + '.output', hair + '.simulationMethod')
        cmds.connectAttr(control + '.active', ik + '.ikBlend')
        if tip_pin:
            # 404-417 行：在末端 CV 建立 Rubber Band 约束，glueStrength 由 tipPin 控制。
            cmds.addAttr(control, longName='tipPin', attributeType='bool', defaultValue=True)
            cmds.setAttr(control + '.tipPin', channelBox=True)
            pin = _long(cmds.createNode('transform', name='tipPin_' + name, parent=locator))
            pin_shape = cmds.createNode('hairConstraint', name='tipPin_' + name + 'Shape', parent=pin)
            cmds.xform(pin, worldSpace=True, translation=points[-1])
            cmds.setAttr(pin_shape + '.constraintMethod', 1)
            cmds.setAttr(pin_shape + '.curveIndices[0]', 0)
            cmds.connectAttr(control + '.tipPin', pin_shape + '.glueStrength')
            cmds.connectAttr(pin_shape + '.outPin[0]', f'{hair}.inputHairPin[{_free_index(hair + ".inputHairPin")}]')
        for attr, node in zip(LINKS, (chain[0], chain[-1], system, follicle, out, ik, locator, group, active, holder)):
            _link(control, attr, node)
        cmds.select(control, replace=True)
    result.changed = [control]
    result.details = {'group': group, 'hair_system': system, 'nucleus': nucleus}
    result.message = f'工具已为 {len(ids)} 个骨骼生成动力学系统，控制球为 {control}。'
    return result


# ---------------------------------------------------------------- 453-468 行：生成碰撞球
def create_hair_collider(nodes=None):
    cmds = commands()
    controls = _controls(nodes)
    if len(controls) != 1:
        raise ValueError('请选择一个动力学控制球。')
    control = controls[0]
    hair = cmds.listRelatives(_linked(control, 'hairSystem'), shapes=True, fullPath=True)[0]
    box = cmds.exactWorldBoundingBox(_linked(control, 'hairFollicle'))
    with atomic_undo_group('生成动力学碰撞球'):
        sphere = _long(cmds.createNode('transform', name='collSphere_' + _leaf(control)))
        shape = cmds.createNode('hairConstraint', name='collSphere_' + _leaf(control) + 'Shape', parent=sphere)
        cmds.xform(sphere, worldSpace=True, translation=[(box[i] + box[i + 3]) / 2 for i in range(3)])
        cmds.setAttr(shape + '.constraintMethod', 6)
        cmds.setAttr(shape + '.curveIndices[0]', 0)
        cmds.connectAttr(shape + '.outPin[0]', f'{hair}.inputHairPin[{_free_index(hair + ".inputHairPin")}]')
        cmds.select(sphere, replace=True)
    return HairResult(changed=[sphere], message=f'工具已为 {control} 生成碰撞球 {sphere}。')


# ---------------------------------------------------------------- 98-190 行：增强版 air 场
def create_air_field(name='air_FY', nodes=None):
    cmds = commands()
    from .joints import name_value
    name_value(name)
    with atomic_undo_group('创建增强版风场'):
        field_node = _long(cmds.air(position=(0, 0, 0), name=name)[0])
        node = field_node.rsplit('|', 1)[-1]

        def heading(attr):
            cmds.addAttr(field_node, longName=attr, attributeType='enum', enumName='-----:')
            cmds.setAttr(field_node + '.' + attr, channelBox=True, lock=True)

        def number(attr, value):
            cmds.addAttr(field_node, longName=attr, attributeType='double', defaultValue=value, keyable=True)
        heading('mag_FY')
        number('magnitude_FY', 4)
        number('random_FY', 0)
        number('frequency_FY', 1)
        lines = [f'{node}.magnitude = {node}.magnitude_FY + {node}.random_FY * noise(time * {node}.frequency_FY);']
        for axis, value in zip('xyz', (0, 1, 0)):
            heading('Dir_FY_' + axis)
            number('direction_FY_' + axis, value)
            number('dir_rand_FY_' + axis, 0)
            number('dir_freq_FY_' + axis, 1)
            lines.append(f'{node}.direction{axis.upper()} = {node}.direction_FY_{axis} + {node}.dir_rand_FY_{axis} * noise(time * {node}.dir_freq_FY_{axis});')
        cmds.expression(string='\n'.join(lines), object=node, alwaysEvaluate=True, unitConversion='all', name=node + '_noise')
        for attr in ('mag', 'dx', 'dy', 'dz'):
            cmds.setAttr(field_node + '.' + attr, lock=True)
        cmds.select(field_node, replace=True)
    return HairResult(changed=[field_node], message=f'工具已创建带噪波的风场 {field_node}。')


# ---------------------------------------------------------------- 440-484 行：建立碰撞或动力场关系
def connect_hair_dynamics(nodes=None):
    """Select control spheres first and a field or collision sphere last."""
    cmds = commands()
    picked = resolve_nodes(nodes)
    if len(picked) < 2:
        raise ValueError('请先选择控制球，最后加选动力场或碰撞球。')
    target = picked[-1]
    controls = _controls(picked[:-1])
    shapes = cmds.listRelatives(target, shapes=True, fullPath=True) or [target]
    pin = next((s for s in shapes if cmds.nodeType(s) == 'hairConstraint'), None)
    is_field = 'field' in (cmds.nodeType(target, inherited=True) or [])
    if not pin and not is_field:
        raise ValueError('最后选择的对象应为动力场或碰撞球。')
    result = HairResult()
    with atomic_undo_group('建立骨骼动力学关系'):
        for control in controls:
            hair = cmds.listRelatives(_linked(control, 'hairSystem'), shapes=True, fullPath=True)[0]
            if pin:
                if pin.rsplit('|', 1)[-1] in [p.split('.')[0] for p in cmds.listConnections(hair + '.inputHairPin', source=True, destination=False, plugs=True) or []]:
                    result.skipped[control] = '碰撞球已经连接。'
                    continue
                cmds.connectAttr(pin + '.outPin[0]', f'{hair}.inputHairPin[{_free_index(hair + ".inputHairPin")}]')
            else:
                cmds.connectDynamic(hair, fields=target)
            result.changed.append(control)
    result.message = f'工具已把 {target} 连接到 {len(result.changed)} 个动力学系统。'
    return result


# ---------------------------------------------------------------- 63-94 行：烘焙
def bake_hair_chains(start=None, end=None, nodes=None):
    cmds = commands()
    controls = _controls(nodes)
    start = cmds.playbackOptions(query=True, minTime=True) if start is None else start
    end = cmds.playbackOptions(query=True, maxTime=True) if end is None else end
    if end < start:
        raise ValueError('结束帧不能小于开始帧。')
    joints = []
    for control in controls:
        root = _linked(control, 'hairRoot')
        joints += _chain(root)
    with atomic_undo_group('烘焙骨骼动力学'):
        cmds.bakeResults(joints, simulation=True, time=(start, end), sampleBy=1,
                         attribute=['tx', 'ty', 'tz', 'rx', 'ry', 'rz'], disableImplicitControl=True)
    return HairResult(changed=joints, message=f'工具已在 {start:g}–{end:g} 帧烘焙 {len(joints)} 个骨骼。删除动力学系统后播放烘焙结果。')


# ---------------------------------------------------------------- 2-61 行：删除动力学系统
def remove_hair_chains(nodes=None):
    cmds = commands()
    controls = _controls(nodes)
    result = HairResult()
    with atomic_undo_group('删除骨骼动力学系统'):
        for control in controls:
            links = {a: _linked(control, a) for a in LINKS}
            root_id = _uuid(links['hairRoot'])
            grp = cmds.listRelatives(links['hairRoot'], parent=True, fullPath=True)[0]
            moving = grp if grp != links['hairLocator'] else links['hairRoot']
            if links['hairRootParent']:
                cmds.parent(moving, links['hairRootParent'])
            else:
                cmds.parent(moving, world=True)
            for joint in _chain(_path(root_id)):
                cmds.setAttr(joint + '.visibility', 1)
            cmds.delete([links[a] for a in ('hairIk', 'hairOutCurve', 'hairActive', 'hairGroup') if links[a] and cmds.objExists(links[a])])
            result.changed.append(_path(root_id))
    result.message = f'工具已删除 {len(controls)} 套动力学系统，骨骼链已移回原父级。'
    return result
