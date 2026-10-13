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


def create_reparent_proxy(mode='animation', start=None, end=None, sample=1., nodes=None, target=None):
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


def create_relative_reparent_proxy(target='', start=None, end=None, sample=1., nodes=None):
    """Treat the explicit target, or the last selected object, as proxy parent."""
    return create_reparent_proxy(mode='relative', target=target, start=start,
                                 end=end, sample=sample, nodes=nodes)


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
    controls = resolve_nodes(nodes)
    plans = []
    for control in controls:
        owned = _existing_proxy(control)
        if not owned:
            raise ValueError('控制器没有本工具创建的动画代理：'+control)
        proxy, matrix_node = owned
        if node_edit_reason(control) or node_edit_reason(proxy) or node_edit_reason(matrix_node):
            raise ValueError('代理网络含有锁定或引用节点：'+control)
        children = cmds.listRelatives(proxy, children=True, fullPath=True) or []
        if any(cmds.nodeType(child) in ('transform', 'joint') for child in children):
            raise ValueError('代理下有其他子对象，请先单独处理：'+proxy)
        for attr in TRANSFORMS:
            if cmds.getAttr(control+'.'+attr, lock=True):
                raise ValueError('烘焙通道已锁定：'+control+'.'+attr)
        plans.append((_uuid(control), _uuid(proxy), _uuid(matrix_node)))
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
            for control_id, _, _ in plans:
                matrices = []
                for time in times:
                    cmds.currentTime(time)
                    matrices.append((time, _world(_node(control_id))))
                sampled[control_id] = matrices
            for control_id, proxy_id, matrix_id in plans:
                control, proxy, matrix_node = _node(control_id), _node(proxy_id), _node(matrix_id)
                rest = cmds.getAttr(proxy+'.'+REST_ATTR)
                cmds.disconnectAttr(matrix_node+'.matrixSum', control+'.offsetParentMatrix')
                cmds.setAttr(control+'.offsetParentMatrix', *rest, type='matrix')
                cmds.delete(matrix_node, proxy)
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
        finally:
            cmds.currentTime(original_time)
    result.message = f'已将 {len(result.changed)} 个控制器的代理动画烘焙回控制器。'
    return result
