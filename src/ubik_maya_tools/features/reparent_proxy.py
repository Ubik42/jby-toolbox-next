"""Independently rebuilt reParent animation proxies for Maya 2025.

Workflow reference: Dmitrii Kolpakov, reParent Pro 1.5.1 (2020).
The old MEL and licensed upstream product are never loaded by this module.
"""
from dataclasses import dataclass, field

from ..host.scene import commands, resolve_nodes, node_edit_reason, atomic_undo_group

TRANSFORMS = tuple(kind + axis for kind, axes in (
    ('translate', 'XYZ'), ('rotate', 'XYZ'), ('scale', 'XYZ'),
    ('shear', ('XY', 'XZ', 'YZ')),
) for axis in axes)
ANIMATED = TRANSFORMS[:6]
SOURCE_ATTR = 'ubikReparentSource'
PROXY_ATTR = 'ubikReparentProxy'
MATRIX_ATTR = 'ubikReparentMatrix'
REST_ATTR = 'ubikReparentRestOffset'
PENDING_ATTR = 'ubikReparentManualPending'
MANUAL_OFFSET_ATTR = 'ubikReparentManualOffset'


@dataclass
class ReparentResult:
    changed: list = field(default_factory=list)
    details: list = field(default_factory=list)
    skipped: dict = field(default_factory=dict)
    message: str = ''


def _uuid(node):
    return commands().ls(node, uuid=True)[0]


def _node(identity):
    found = commands().ls(identity, long=True) or []
    if len(found) != 1:
        raise ValueError('代理操作期间节点已删除或身份不唯一。')
    return found[0]


def _world(node):
    return list(commands().xform(node, query=True, worldSpace=True, matrix=True))


def _matches(left, right, tolerance=1e-4):
    return max(abs(a-b) for a, b in zip(left, right)) <= tolerance


def _times(start, end, sample):
    if sample <= 0 or end < start or (end-start)/sample > 10000:
        raise ValueError('采样范围或步长无效；最多允许10000个采样间隔。')
    times = []
    time = start
    while time < end-1e-8:
        times.append(time)
        time = start+len(times)*sample
    times.append(end)
    return times


def _existing_proxy(control):
    cmds = commands()
    if not cmds.attributeQuery(PROXY_ATTR, node=control, exists=True):
        return None
    proxies = cmds.listConnections(control+'.'+PROXY_ATTR, source=True, destination=False) or []
    if len(proxies) != 1:
        raise ValueError('控制器的代理身份连接不完整：'+control)
    proxy = (cmds.ls(proxies[0], long=True) or [None])[0]
    if not proxy or not cmds.attributeQuery(SOURCE_ATTR, node=proxy, exists=True):
        raise ValueError('控制器的代理来源记录不完整：'+control)
    if not cmds.isConnected(control+'.message', proxy+'.'+SOURCE_ATTR):
        raise ValueError('代理来源与控制器不一致：'+control)
    if not cmds.attributeQuery(MATRIX_ATTR, node=proxy, exists=True) or not cmds.attributeQuery(REST_ATTR, node=proxy, exists=True):
        raise ValueError('代理缺少矩阵或恢复记录：'+proxy)
    matrices = cmds.listConnections(proxy+'.'+MATRIX_ATTR, source=True, destination=False, type='multMatrix') or []
    if len(matrices) != 1 or not cmds.isConnected(matrices[0]+'.matrixSum', control+'.offsetParentMatrix'):
        raise ValueError('代理矩阵连接与控制器不一致：'+control)
    return proxy, matrices[0]


def _pending_proxy(control):
    cmds = commands()
    if not cmds.attributeQuery(PENDING_ATTR, node=control, exists=True):
        return None
    proxies = cmds.listConnections(control+'.'+PENDING_ATTR, source=True, destination=False) or []
    if len(proxies) != 1:
        raise ValueError('手动代理身份连接不完整：'+control)
    proxy = (cmds.ls(proxies[0], long=True) or [None])[0]
    if not proxy or not cmds.attributeQuery(SOURCE_ATTR, node=proxy, exists=True) or not cmds.isConnected(control+'.message', proxy+'.'+SOURCE_ATTR):
        raise ValueError('手动代理来源与控制器不一致：'+control)
    return proxy


def _check_control(control, allow_pending=False):
    cmds = commands()
    if cmds.nodeType(control) not in ('transform', 'joint') or node_edit_reason(control):
        raise ValueError('代理需要本地、未锁定的变换节点或骨骼：'+control)
    from maya.api import OpenMaya as om
    selection = om.MSelectionList()
    selection.add(control)
    if selection.getDagPath(0).isInstanced():
        raise ValueError('实例控制器不能创建独立动画代理：'+control)
    if _existing_proxy(control):
        raise ValueError('控制器已有本工具代理：'+control)
    if _pending_proxy(control) and not allow_pending:
        raise ValueError('控制器已有待完成的手动代理：'+control)
    opm = control+'.offsetParentMatrix'
    if cmds.getAttr(opm, lock=True) or cmds.listConnections(opm, source=True, destination=False):
        raise ValueError('控制器偏移矩阵已锁定或有输入：'+opm)
    for attr in TRANSFORMS:
        plug = control+'.'+attr
        if cmds.getAttr(plug, lock=True):
            raise ValueError('控制器动画通道已锁定：'+plug)
        for source in cmds.listConnections(plug, source=True, destination=False, plugs=True) or []:
            if not cmds.nodeType(source.split('.', 1)[0]).startswith('animCurve'):
                raise ValueError('控制器动画通道由其他节点驱动：'+plug)


def _sample_matrix_keys(node, samples):
    cmds = commands()
    for time, matrix in samples:
        cmds.currentTime(time)
        cmds.xform(node, worldSpace=True, matrix=matrix)
        for attr in TRANSFORMS:
            cmds.setKeyframe(node, attribute=attr, time=time, value=cmds.getAttr(node+'.'+attr))


def _locator_size(control):
    """Source lines 1261-1361: joint length to child or parent, else shape bounding box."""
    from maya.api import OpenMaya as om
    cmds = commands()
    shapes = cmds.listRelatives(control, shapes=True, fullPath=True, noIntermediate=True) or []
    if shapes:
        box = cmds.exactWorldBoundingBox(*shapes)
        size = (box[3]-box[0]+box[4]-box[1]+box[5]-box[2])/3.
    elif cmds.nodeType(control) == 'joint':
        neighbours = (cmds.listRelatives(control, children=True, type='joint', fullPath=True) or [])
        neighbours += (cmds.listRelatives(control, parent=True, fullPath=True) or [])
        size = 0.
        if neighbours:
            here = om.MVector(cmds.xform(control, query=True, worldSpace=True, translation=True))
            there = om.MVector(cmds.xform(neighbours[0], query=True, worldSpace=True, translation=True))
            size = (there-here).length()*2.
    else:
        size = 0.
    return size if size > 1e-6 else 1.


def _size_locator(locator, size):
    shapes = commands().listRelatives(locator, shapes=True, fullPath=True) or []
    for shape in shapes:
        commands().setAttr(shape+'.localScale', size, size, size)


def _attach_proxy(control, proxy, offset):
    from maya.api import OpenMaya as om
    cmds = commands()
    for attr in (SOURCE_ATTR, MATRIX_ATTR):
        if not cmds.attributeQuery(attr, node=proxy, exists=True):
            cmds.addAttr(proxy, longName=attr, attributeType='message')
    if not cmds.attributeQuery(REST_ATTR, node=proxy, exists=True):
        cmds.addAttr(proxy, longName=REST_ATTR, dataType='matrix')
    cmds.setAttr(proxy+'.'+REST_ATTR, *cmds.getAttr(control+'.offsetParentMatrix'), type='matrix')
    if not cmds.isConnected(control+'.message', proxy+'.'+SOURCE_ATTR):
        cmds.connectAttr(control+'.message', proxy+'.'+SOURCE_ATTR)
    cmds.addAttr(control, longName=PROXY_ATTR, attributeType='message')
    cmds.connectAttr(proxy+'.message', control+'.'+PROXY_ATTR)
    cmds.cutKey(control, attribute=list(TRANSFORMS), clear=True)
    for attr in TRANSFORMS:
        cmds.setAttr(control+'.'+attr, 1. if attr.startswith('scale') else 0.)
    static_inverse = om.MMatrix(cmds.getAttr(control+'.matrix')).inverse()
    matrix_node = cmds.createNode('multMatrix', name=':ubikReparentMatrix')
    cmds.setAttr(matrix_node+'.matrixIn[0]', *list(static_inverse*offset), type='matrix')
    cmds.connectAttr(proxy+'.worldMatrix[0]', matrix_node+'.matrixIn[1]')
    parent = (cmds.listRelatives(control, parent=True, fullPath=True) or [None])[0]
    if parent:
        cmds.connectAttr(parent+'.worldInverseMatrix[0]', matrix_node+'.matrixIn[2]')
    cmds.connectAttr(matrix_node+'.matrixSum', control+'.offsetParentMatrix')
    cmds.connectAttr(matrix_node+'.message', proxy+'.'+MATRIX_ATTR)
    if cmds.attributeQuery(PENDING_ATTR, node=control, exists=True):
        cmds.deleteAttr(control+'.'+PENDING_ATTR)
    return matrix_node


def create_reparent_proxy(mode='animation', start=None, end=None, sample=1., nodes=None, target=None,
                          locator_scale=1.):
    """Transfer world animation to editable proxies, or pin the current pose."""
    from maya.api import OpenMaya as om
    cmds = commands()
    if mode not in ('animation', 'pin', 'relative'):
        raise ValueError('代理方式必须为转移动画、固定当前姿态或相对目标。')
    controls = resolve_nodes(nodes)
    if mode == 'relative':
        if not target:
            if len(controls) < 2:
                raise ValueError('相对代理需要控制器和最后一个目标对象。')
            target = controls.pop()
        else:
            target = resolve_nodes([target])[0]
        if cmds.nodeType(target) not in ('transform', 'joint'):
            raise ValueError('相对代理的目标必须是变换节点或骨骼。')
        for control in controls:
            if target == control or target.startswith(control+'|'):
                raise ValueError('相对目标位于控制器子层级中，会形成循环：'+target)
    elif target:
        raise ValueError('只有相对模式可以指定目标对象。')
    identities = [_uuid(control) for control in controls]
    for control in controls:
        _check_control(control)
    if start is None:
        start = cmds.playbackOptions(query=True, animationStartTime=True)
    if end is None:
        end = cmds.playbackOptions(query=True, animationEndTime=True)
    times = _times(start, end, sample) if mode != 'pin' else [cmds.currentTime(query=True)]
    original_time = cmds.currentTime(query=True)
    result = ReparentResult()
    with atomic_undo_group('创建动画代理'):
        try:
            sampled = {}
            for identity in identities:
                control = _node(identity)
                matrices = []
                for time in times:
                    cmds.currentTime(time)
                    matrices.append((time, _world(control)))
                sampled[identity] = matrices
            for identity in identities:
                control = _node(identity)
                proxy = cmds.spaceLocator(name=':ubikReparentProxy')[0]
                _size_locator(proxy, _locator_size(control)*locator_scale)
                proxy_id = _uuid(proxy)
                if mode == 'relative':
                    cmds.currentTime(times[0])
                    cmds.parent(proxy, target, absolute=True)
                    proxy = _node(proxy_id)
                if mode != 'pin':
                    _sample_matrix_keys(proxy, sampled[identity])
                else:
                    cmds.xform(proxy, worldSpace=True, matrix=sampled[identity][0][1])
                cmds.currentTime(times[0])
                _attach_proxy(control, proxy, om.MMatrix())
                for time, matrix in sampled[identity]:
                    cmds.currentTime(time)
                    if not _matches(_world(control), matrix):
                        raise RuntimeError('创建代理后控制器世界姿态发生变化，修改已撤销：'+control)
                proxy = _node(proxy_id)
                result.changed.append(control)
                result.details.append({'control':control, 'proxy':proxy, 'mode':mode,
                                       'start':start if mode != 'pin' else None,
                                       'end':end if mode != 'pin' else None,
                                       'target':target if mode == 'relative' else None,
                                       'pinned_time':original_time if mode == 'pin' else None,
                                       'sample_count':len(sampled[identity])})
        finally:
            cmds.currentTime(original_time)
    action = '固定当前世界姿态' if mode == 'pin' else ('创建相对目标代理' if mode == 'relative' else '创建可编辑动画代理')
    result.message = f'已为 {len(result.changed)} 个控制器{action}。'
    return result


def create_relative_reparent_proxy(target='', start=None, end=None, sample=1., nodes=None, locator_scale=1.):
    """Treat the explicit target, or the last selected object, as proxy parent."""
    return create_reparent_proxy(mode='relative', target=target, start=start,
                                 end=end, sample=sample, nodes=nodes, locator_scale=locator_scale)


def _depth_sorted(nodes):
    return sorted(nodes, key=lambda node: node.count('|'))


def freeze_main_control(start=None, end=None, sample=1., nodes=None):
    """Source lines 744-925: keep the first control static, bake the others to their world motion."""
    cmds = commands()
    controls = resolve_nodes(nodes)
    if len(controls) < 2:
        raise ValueError('固定主控需要先选主控制器，再选至少一个跟随控制器。')
    for control in controls:
        _check_control(control)
    if start is None:
        start = cmds.playbackOptions(query=True, animationStartTime=True)
    if end is None:
        end = cmds.playbackOptions(query=True, animationEndTime=True)
    times = _times(start, end, sample)
    original_time = cmds.currentTime(query=True)
    main_id = _uuid(controls[0])
    follower_ids = [_uuid(control) for control in _depth_sorted(controls[1:])]
    result = ReparentResult()
    with atomic_undo_group('固定主控并烘焙跟随控制器'):
        try:
            sampled = {}
            for identity in follower_ids:
                samples = []
                for time in times:
                    cmds.currentTime(time)
                    samples.append((time, _world(_node(identity))))
                sampled[identity] = samples
            cmds.currentTime(original_time)
            main = _node(main_id)
            pose = {attr: cmds.getAttr(main+'.'+attr) for attr in ANIMATED}
            cmds.cutKey(main, attribute=list(ANIMATED), clear=True)
            for attr, value in pose.items():
                cmds.setAttr(main+'.'+attr, value)
            for identity in follower_ids:
                control = _node(identity)
                cmds.cutKey(control, attribute=list(TRANSFORMS), clear=True)
                _sample_matrix_keys(control, sampled[identity])
            for identity in follower_ids:
                control = _node(identity)
                for time, matrix in sampled[identity]:
                    cmds.currentTime(time)
                    if not _matches(_world(control), matrix):
                        raise RuntimeError('跟随控制器烘焙后世界动画不一致，修改已撤销：'+control)
                result.changed.append(control)
                result.details.append({'control': control, 'sample_count': len(times)})
            result.changed.insert(0, main)
            result.details.insert(0, {'control': main, 'frozen_at': original_time})
        finally:
            cmds.currentTime(original_time)
    result.message = f'已固定主控制器，并按世界动画烘焙 {len(follower_ids)} 个跟随控制器。'
    return result


IK_RIG_ATTR = 'ubikReparentIKRig'


def _pole_position(p0, p1, p2):
    """Source lines 1016-1028, with explicit errors for degenerate chains."""
    len1, len2 = (p1-p0).length(), (p2-p1).length()
    if len1 < 1e-6 or len2 < 1e-6:
        raise ValueError('三控制器 IK 的骨段长度为零。')
    middle = p0+(p2-p0)/(1.+len2/len1)
    direction = p1-middle
    if direction.length() < 1e-4*(len1+len2):
        raise ValueError('三个控制器位于同一直线，无法确定极向量方向。')
    return middle+direction.normal()*(len1+len2)


def _ik_rig(proxy):
    cmds = commands()
    if not cmds.attributeQuery(IK_RIG_ATTR, node=proxy, exists=True):
        return None
    rigs = cmds.listConnections(proxy+'.'+IK_RIG_ATTR, source=True, destination=False) or []
    return (cmds.ls(rigs[0], long=True) or [None])[0] if len(rigs) == 1 else None


def _ik_members(rig):
    cmds = commands()
    members = []
    for proxy in cmds.listConnections(rig+'.message', source=False, destination=True, plugs=True) or []:
        node, attr = proxy.split('.', 1)
        if attr != IK_RIG_ATTR:
            continue
        for control in cmds.listConnections(node+'.'+SOURCE_ATTR, source=True, destination=False) or []:
            members.append(cmds.ls(control, long=True)[0])
    return list(dict.fromkeys(members))


def create_ik_reparent_proxy(start=None, end=None, sample=1., nodes=None, follow_parent=False, locator_scale=1.):
    """Source lines 932-1258: drive three FK controls from a temporary IK chain.

    Select upper, middle and end control in order. The end locator and pole locator
    carry the sampled motion; the controls follow the chain through matrix proxies.
    Twist of the upper and middle control around the chain plane is not preserved,
    the same as the original orient-constraint setup.
    """
    from maya.api import OpenMaya as om
    cmds = commands()
    controls = resolve_nodes(nodes)
    if len(controls) != 3:
        raise ValueError('IK 代理需要按顺序选择上段、中段和末端三个控制器。')
    for control in controls:
        _check_control(control)
    if start is None:
        start = cmds.playbackOptions(query=True, animationStartTime=True)
    if end is None:
        end = cmds.playbackOptions(query=True, animationEndTime=True)
    times = _times(start, end, sample)
    original_time = cmds.currentTime(query=True)
    identities = [_uuid(control) for control in controls]
    result = ReparentResult()
    with atomic_undo_group('创建三控制器 IK 代理'):
        try:
            sampled = [[] for _ in controls]
            for time in times:
                cmds.currentTime(time)
                for index, identity in enumerate(identities):
                    sampled[index].append((time, _world(_node(identity))))
            position = lambda matrix: om.MVector(matrix[12], matrix[13], matrix[14])
            poles = []
            for (time, m0), (_, m1), (_, m2) in zip(*sampled):
                pole = _pole_position(position(m0), position(m1), position(m2))
                poles.append((time, [1., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1., 0., pole.x, pole.y, pole.z, 1.]))
            rig = cmds.createNode('transform', name=':ubikReparentIKRig')
            rig_id = _uuid(rig)
            parent = (cmds.listRelatives(controls[0], parent=True, fullPath=True) or [None])[0]
            if follow_parent and parent:
                cmds.connectAttr(parent+'.worldMatrix[0]', rig+'.offsetParentMatrix')
            made = {}
            for key, name in (('root', 'ubikReparentIKRoot'), ('end', 'ubikReparentIKEnd'), ('pole', 'ubikReparentIKPole')):
                locator = cmds.spaceLocator(name=':'+name)[0]
                locator = cmds.parent(locator, _node(rig_id), relative=True)[0]
                made[key] = _uuid(locator)
            _sample_matrix_keys(_node(made['root']), sampled[0])
            _sample_matrix_keys(_node(made['end']), sampled[2])
            _sample_matrix_keys(_node(made['pole']), poles)
            cmds.currentTime(times[0])
            cmds.select(clear=True)
            joint_ids = []
            for i in range(3):
                cmds.joint(position=list(position(sampled[i][0][1])), name=':ubikReparentIKJoint')
                joint_ids.append(_uuid(cmds.ls(selection=True, long=True)[0]))
            cmds.joint(_node(joint_ids[0]), edit=True, orientJoint='xyz', secondaryAxisOrient='yup',
                       children=True, zeroScaleOrient=True)
            cmds.setAttr(_node(joint_ids[2])+'.jointOrient', 0, 0, 0)
            cmds.parent(_node(joint_ids[0]), _node(made['root']), absolute=True)
            cmds.joint(_node(joint_ids[0]), edit=True, setPreferredAngles=True, children=True)
            handle = cmds.ikHandle(startJoint=_node(joint_ids[0]), endEffector=_node(joint_ids[2]),
                                   solver='ikRPsolver', name=':ubikReparentIKHandle')[0]
            handle = cmds.parent(handle, _node(made['end']), absolute=True)[0]
            cmds.poleVectorConstraint(_node(made['pole']), handle, name=':ubikReparentIKPoleConstraint')
            cmds.setAttr(handle+'.visibility', 0)
            cmds.setAttr(_node(made['root'])+'.visibility', 0)
            for identity in joint_ids:
                cmds.setAttr(_node(identity)+'.drawStyle', 2)
            upper = (position(sampled[1][0][1])-position(sampled[0][0][1])).length()
            _size_locator(_node(made['end']), upper/2.*locator_scale)
            _size_locator(_node(made['pole']), upper/4.*locator_scale)
            for key, color in (('end', 17), ('pole', 13)):
                for shape in cmds.listRelatives(_node(made[key]), shapes=True, fullPath=True) or []:
                    cmds.setAttr(shape+'.overrideEnabled', 1)
                    cmds.setAttr(shape+'.overrideColor', color)
            drivers = [joint_ids[0], joint_ids[1], made['end']]
            offsets = [om.MMatrix(sampled[i][0][1])*om.MMatrix(_world(_node(drivers[i]))).inverse() for i in range(3)]
            for index in range(3):
                driver = _node(drivers[index])
                cmds.addAttr(driver, longName=IK_RIG_ATTR, attributeType='message')
                cmds.connectAttr(_node(rig_id)+'.message', driver+'.'+IK_RIG_ATTR)
                _attach_proxy(_node(identities[index]), driver, offsets[index])
            scale = max(upper, 1e-3)
            deviation = 0.
            for index, identity in enumerate(identities):
                control = _node(identity)
                for time, matrix in sampled[index]:
                    cmds.currentTime(time)
                    now = _world(control)
                    if (position(now)-position(matrix)).length() > 1e-3*scale:
                        raise RuntimeError('IK 代理无法复现控制器位置（骨段长度可能有动画），修改已撤销：'+control)
                    if index == 2 and not _matches(now, matrix):
                        raise RuntimeError('IK 代理末端姿态不一致，修改已撤销：'+control)
                    deviation = max(deviation, max(abs(a-b) for a, b in zip(now[:12], matrix[:12])))
            result.changed = [_node(identity) for identity in identities]
            result.details.append({'rig': _node(rig_id), 'end_locator': _node(made['end']),
                                   'pole_locator': _node(made['pole']), 'sample_count': len(times),
                                   'max_rotation_matrix_deviation': round(deviation, 6),
                                   'follow_parent': bool(follow_parent and parent)})
            cmds.select(_node(made['end']), replace=True)
        finally:
            cmds.currentTime(original_time)
    result.message = '已创建三控制器 IK 代理；编辑末端和极向量定位器后，用“烘焙并移除动画代理”写回。'
    if result.details[0]['max_rotation_matrix_deviation'] > 1e-3:
        result.message += ' 上段或中段控制器原有的扭转无法由 IK 平面复现，已按 IK 平面对齐。'
    return result


def _manual_controls(nodes):
    cmds = commands()
    controls = []
    for item in resolve_nodes(nodes):
        if cmds.attributeQuery(SOURCE_ATTR, node=item, exists=True):
            sources = cmds.listConnections(item+'.'+SOURCE_ATTR, source=True, destination=False, type='transform') or []
            if not sources:
                sources = cmds.listConnections(item+'.'+SOURCE_ATTR, source=True, destination=False, type='joint') or []
            if len(sources) != 1:
                raise ValueError('待完成代理缺少唯一来源控制器：'+item)
            control = (cmds.ls(sources[0], long=True) or [None])[0]
            if not control or _pending_proxy(control) != item:
                raise ValueError('待完成代理与来源控制器不匹配：'+item)
        else:
            control = item
        controls.append(control)
    return list(dict.fromkeys(controls))


def prepare_manual_reparent_proxy(nodes=None):
    """Create editable pivot locators without touching source animation."""
    cmds = commands()
    controls = resolve_nodes(nodes)
    for control in controls:
        _check_control(control)
    result = ReparentResult()
    with atomic_undo_group('准备手动枢轴代理', restore_selection=False):
        proxies = []
        for control in controls:
            proxy = cmds.spaceLocator(name=':ubikReparentManualProxy')[0]
            _size_locator(proxy, _locator_size(control))
            cmds.xform(proxy, worldSpace=True, matrix=_world(control))
            cmds.addAttr(proxy, longName=SOURCE_ATTR, attributeType='message')
            cmds.addAttr(control, longName=PENDING_ATTR, attributeType='message')
            cmds.connectAttr(control+'.message', proxy+'.'+SOURCE_ATTR)
            cmds.connectAttr(proxy+'.message', control+'.'+PENDING_ATTR)
            proxy = (cmds.ls(proxy, long=True) or [proxy])[0]
            proxies.append(proxy)
            result.changed.append(control)
            result.details.append({'control':control, 'proxy':proxy, 'status':'waiting-for-pivot'})
        cmds.select(proxies, replace=True)
    result.message = f'已为 {len(result.changed)} 个控制器创建待调整的手动枢轴代理。'
    return result


def complete_manual_reparent_proxy(start=None, end=None, sample=1., nodes=None):
    """Transfer animation while retaining each user-positioned proxy pivot."""
    from maya.api import OpenMaya as om
    cmds = commands()
    controls = _manual_controls(nodes)
    plans = []
    for control in controls:
        proxy = _pending_proxy(control)
        if not proxy:
            raise ValueError('控制器没有待完成的手动代理：'+control)
        _check_control(control, allow_pending=True)
        if node_edit_reason(proxy) or cmds.keyframe(proxy, query=True, keyframeCount=True):
            raise ValueError('手动代理需要未锁定且尚无动画关键帧：'+proxy)
        children = cmds.listRelatives(proxy, children=True, fullPath=True) or []
        if any(cmds.nodeType(child) in ('transform', 'joint') for child in children):
            raise ValueError('手动代理下有其他子对象：'+proxy)
        plans.append((_uuid(control),_uuid(proxy)))
    if start is None:
        start = cmds.playbackOptions(query=True, animationStartTime=True)
    if end is None:
        end = cmds.playbackOptions(query=True, animationEndTime=True)
    times = _times(start,end,sample)
    original_time = cmds.currentTime(query=True)
    result = ReparentResult()
    with atomic_undo_group('完成手动枢轴代理'):
        try:
            sampled = {}
            offsets = {}
            for control_id,proxy_id in plans:
                control,proxy = _node(control_id),_node(proxy_id)
                offsets[control_id] = om.MMatrix(_world(control))*om.MMatrix(_world(proxy)).inverse()
                samples = []
                for time in times:
                    cmds.currentTime(time)
                    samples.append((time,_world(control)))
                sampled[control_id] = samples
            for control_id,proxy_id in plans:
                control,proxy = _node(control_id),_node(proxy_id)
                offset = offsets[control_id]
                proxy_samples = [(time,list(offset.inverse()*om.MMatrix(matrix))) for time,matrix in sampled[control_id]]
                _sample_matrix_keys(proxy,proxy_samples)
                cmds.addAttr(proxy,longName=MANUAL_OFFSET_ATTR,dataType='matrix')
                cmds.setAttr(proxy+'.'+MANUAL_OFFSET_ATTR,*list(offset),type='matrix')
                cmds.currentTime(times[0])
                _attach_proxy(control,proxy,offset)
                for time,matrix in sampled[control_id]:
                    cmds.currentTime(time)
                    if not _matches(_world(control),matrix):
                        raise RuntimeError('完成手动代理后控制器世界姿态改变，修改已撤销：'+control)
                result.changed.append(control)
                result.details.append({'control':control,'proxy':proxy,'mode':'manual',
                                       'pivot_time':original_time,'start':start,'end':end,
                                       'sample_count':len(sampled[control_id])})
        finally:
            cmds.currentTime(original_time)
    result.message = f'已按手动枢轴完成 {len(result.changed)} 个控制器的代理。'
    return result


def cancel_manual_reparent_proxy(nodes=None):
    """Remove only pending manual proxies and leave source animation untouched."""
    cmds = commands()
    controls = _manual_controls(nodes)
    plans = []
    for control in controls:
        proxy = _pending_proxy(control)
        if not proxy:
            raise ValueError('控制器没有待取消的手动代理：'+control)
        if node_edit_reason(control) or node_edit_reason(proxy):
            raise ValueError('手动代理或控制器已锁定：'+control)
        children = cmds.listRelatives(proxy, children=True, fullPath=True) or []
        if any(cmds.nodeType(child) in ('transform', 'joint') for child in children):
            raise ValueError('手动代理下有其他子对象，请先单独处理：'+proxy)
        plans.append((_uuid(control),_uuid(proxy)))
    result = ReparentResult()
    with atomic_undo_group('取消手动枢轴代理', restore_selection=False):
        for control_id,proxy_id in plans:
            control,proxy = _node(control_id),_node(proxy_id)
            cmds.delete(proxy)
            cmds.deleteAttr(control+'.'+PENDING_ATTR)
            result.changed.append(control)
        cmds.select([_node(identity) for identity,_ in plans],replace=True)
    result.message = f'已取消 {len(result.changed)} 个待完成的手动代理。'
    return result


def inspect_reparent_proxy(nodes=None):
    cmds = commands()
    result = ReparentResult()
    for control in resolve_nodes(nodes):
        owned = _existing_proxy(control)
        if not owned:
            raise ValueError('控制器没有本工具创建的动画代理：'+control)
        proxy, matrix_node = owned
        result.changed.append(control)
        result.details.append({'control':control, 'proxy':proxy, 'matrix_node':matrix_node,
                               'key_times':sorted(set(cmds.keyframe(proxy, query=True, timeChange=True) or []))})
    result.message = f'已检查 {len(result.changed)} 个动画代理。'
    return result


def bake_delete_reparent_proxy(start=None, end=None, sample=1., nodes=None):
    """Bake proxy world motion back to controls and remove only owned nodes."""
    cmds = commands()
    controls = list(resolve_nodes(nodes))
    rigs = {}
    for control in list(controls):
        owned = _existing_proxy(control)
        rig = owned and _ik_rig(owned[0])
        if rig:
            rigs[_uuid(rig)] = rig
            controls.extend(member for member in _ik_members(rig) if member not in controls)
    plans = []
    for control in _depth_sorted(controls):
        owned = _existing_proxy(control)
        if not owned:
            raise ValueError('控制器没有本工具创建的动画代理：'+control)
        proxy, matrix_node = owned
        in_rig = _ik_rig(proxy) is not None
        if node_edit_reason(control) or node_edit_reason(proxy) or node_edit_reason(matrix_node):
            raise ValueError('代理网络含有锁定或引用节点：'+control)
        children = cmds.listRelatives(proxy, children=True, fullPath=True) or []
        if not in_rig and any(cmds.nodeType(child) in ('transform', 'joint') for child in children):
            raise ValueError('代理下有其他子对象，请先单独处理：'+proxy)
        for attr in TRANSFORMS:
            if cmds.getAttr(control+'.'+attr, lock=True):
                raise ValueError('烘焙通道已锁定：'+control+'.'+attr)
        plans.append((_uuid(control), _uuid(proxy), _uuid(matrix_node), in_rig))
    if start is None:
        start = cmds.playbackOptions(query=True, animationStartTime=True)
    if end is None:
        end = cmds.playbackOptions(query=True, animationEndTime=True)
    times = _times(start, end, sample)
    original_time = cmds.currentTime(query=True)
    result = ReparentResult()
    with atomic_undo_group('烘焙并移除动画代理'):
        try:
            sampled = {}
            for control_id, _, _, _ in plans:
                matrices = []
                for time in times:
                    cmds.currentTime(time)
                    matrices.append((time, _world(_node(control_id))))
                sampled[control_id] = matrices
            for control_id, proxy_id, matrix_id, in_rig in plans:
                control, proxy, matrix_node = _node(control_id), _node(proxy_id), _node(matrix_id)
                rest = cmds.getAttr(proxy+'.'+REST_ATTR)
                cmds.disconnectAttr(matrix_node+'.matrixSum', control+'.offsetParentMatrix')
                cmds.setAttr(control+'.offsetParentMatrix', *rest, type='matrix')
                cmds.delete(matrix_node) if in_rig else cmds.delete(matrix_node, proxy)
                cmds.deleteAttr(control+'.'+PROXY_ATTR)
                cmds.cutKey(control, attribute=list(TRANSFORMS), clear=True)
                _sample_matrix_keys(control, sampled[control_id])
                for time, matrix in sampled[control_id]:
                    cmds.currentTime(time)
                    if not _matches(_world(control), matrix):
                        raise RuntimeError('移除代理后世界动画与采样结果不一致，修改已撤销：'+control)
                result.changed.append(control)
                result.details.append({'control':control, 'sample_count':len(sampled[control_id]),
                                       'start':start, 'end':end})
            for rig_id in rigs:
                cmds.delete(_node(rig_id))
        finally:
            cmds.currentTime(original_time)
    result.message = f'已将 {len(result.changed)} 个控制器的代理动画烘焙回控制器。'
    return result
