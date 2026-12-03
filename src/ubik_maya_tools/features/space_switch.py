"""Undoable parent-space switching for Maya 2025.

Workflow reference: Paolo Dominici, ZV Parent Master 1.3.2 (MIT).
This module is an independent implementation; the legacy package is never loaded.
"""
from dataclasses import dataclass, field

from ..host.scene import commands, resolve_nodes, node_edit_reason, atomic_undo_group

AXES = 'XYZ'
CHANNELS = tuple(kind + axis for kind in ('translate', 'rotate') for axis in AXES)
REST_ATTRS = {attr: 'ubikSpaceRest' + attr[0].upper() + attr[1:] for attr in CHANNELS}
SNAP_REST_CHANNELS = CHANNELS + tuple(
    kind + axis for kind, axes in (
        ('scale', 'XYZ'), ('shear', ('XY', 'XZ', 'YZ')),
        ('rotatePivot', 'XYZ'), ('scalePivot', 'XYZ'),
        ('rotatePivotTranslate', 'XYZ'), ('scalePivotTranslate', 'XYZ'),
    ) for axis in axes
)
SNAP_REST_ATTRS = {attr: 'ubikSpaceSnapRest' + attr[0].upper() + attr[1:]
                   for attr in SNAP_REST_CHANNELS}
RIGID_REST_ATTR = 'ubikSpaceRigidActiveRest'


@dataclass
class SpaceResult:
    changed: list = field(default_factory=list)
    skipped: dict = field(default_factory=dict)
    message: str = ''
    details: list = field(default_factory=list)


def _uuid(node):
    return commands().ls(node, uuid=True)[0]


def _node(uuid):
    found = commands().ls(uuid, long=True) or []
    if len(found) != 1:
        raise ValueError('操作期间节点已删除或身份不唯一。')
    return found[0]


def _world(node):
    return list(commands().xform(node, query=True, worldSpace=True, matrix=True))


def _matches(left, right, tolerance=1e-5):
    return all(abs(a-b) <= tolerance for a,b in zip(left,right))


def _marker(node, name):
    cmds = commands()
    if not cmds.attributeQuery(name, node=node, exists=True):
        cmds.addAttr(node, longName=name, attributeType='bool', defaultValue=True)


def _store_rest(node,attrs=REST_ATTRS):
    cmds = commands()
    for attr, rest_attr in attrs.items():
        if not cmds.attributeQuery(rest_attr, node=node, exists=True):
            cmds.addAttr(node, longName=rest_attr, attributeType='double',
                         defaultValue=cmds.getAttr(node + '.' + attr))


def _control_nodes(control):
    cmds = commands()
    snap = (cmds.listRelatives(control, parent=True, fullPath=True) or [None])[0]
    handle = (cmds.listRelatives(snap, parent=True, fullPath=True) or [None])[0] if snap else None
    if not snap or not handle or not cmds.attributeQuery('ubikSpaceSnap', node=snap, exists=True) or not cmds.attributeQuery('ubikSpaceHandle', node=handle, exists=True):
        return None
    if not cmds.getAttr(snap+'.ubikSpaceSnap') or not cmds.getAttr(handle+'.ubikSpaceHandle'):
        return None
    return handle, snap


def _space_controls(nodes):
    """Resolve controls selected directly or through their marked snap groups."""
    cmds = commands()
    controls = []
    for node in resolve_nodes(nodes):
        if cmds.attributeQuery('ubikSpaceSnap', node=node, exists=True) and cmds.getAttr(node+'.ubikSpaceSnap'):
            children = cmds.listRelatives(node, children=True, fullPath=True) or []
            candidates = [child for child in children if cmds.nodeType(child) in ('transform', 'joint')]
            if len(candidates) == 1:
                pair = _control_nodes(candidates[0])
                if pair and pair[1] == node:
                    node = candidates[0]
        controls.append(node)
    return list(dict.fromkeys(controls))


def _constraint(handle):
    cmds = commands()
    if not cmds.attributeQuery('ubikSpaceConstraint', node=handle, exists=True):
        return None
    connections = cmds.listConnections(handle+'.ubikSpaceConstraint', source=True, destination=False, type='parentConstraint') or []
    return (cmds.ls(connections[0], long=True) or [None])[0] if connections else None


def _preflight_control(control, *, prepare=False):
    cmds = commands()
    if cmds.nodeType(control) not in ('transform','joint') or node_edit_reason(control, allow_referenced=not prepare):
        raise ValueError('控制器需要是未锁定的变换节点或骨骼：'+control)
    if prepare and cmds.referenceQuery(control, isNodeReferenced=True):
        raise ValueError('引用控制器需要先在来源场景创建父级控制组和补偿组：'+control)
    selection = None
    try:
        from maya.api import OpenMaya as om
        selection = om.MSelectionList()
        selection.add(control)
        if selection.getDagPath(0).isInstanced():
            raise ValueError('实例控制器共享动画通道，不能创建独立切换层级：'+control)
    finally:
        del selection


def _available(control, translation, rotation):
    cmds = commands()
    allowed = {}
    for kind, enabled in (('translate',translation),('rotate',rotation)):
        for axis in AXES:
            attr = kind+axis
            allowed[attr] = bool(enabled and not cmds.getAttr(control+'.'+attr, lock=True))
    if not any(allowed.values()):
        raise ValueError('控制器没有可用于空间切换的平移或旋转轴：'+control)
    return allowed


def _create_groups(control, allowed):
    cmds = commands()
    control_id = _uuid(control)
    leaf = control.rsplit('|',1)[-1].rsplit(':',1)[-1]
    snap = cmds.group(control, name=':'+leaf+'_SN')
    snap_id = _uuid(snap)
    handle = cmds.group(snap, name=':'+leaf+'_PH')
    handle_id = _uuid(handle)
    control, snap, handle = _node(control_id), _node(snap_id), _node(handle_id)
    _marker(snap,'ubikSpaceSnap')
    _marker(handle,'ubikSpaceHandle')
    _store_rest(handle)
    _store_rest(snap,SNAP_REST_ATTRS)
    for attr,enabled in allowed.items():
        if not enabled:
            cmds.setAttr(handle+'.'+attr, lock=True)
    return control, handle, snap


def _legacy_plan(control):
    """Identify a local ZV hierarchy by DAG relation, suffix and constraint wiring."""
    cmds=commands()
    if _control_nodes(control):
        return None
    _preflight_control(control)
    snap=(cmds.listRelatives(control,parent=True,fullPath=True) or [None])[0]
    handle=(cmds.listRelatives(snap,parent=True,fullPath=True) or [None])[0] if snap else None
    if not handle or cmds.nodeType(snap)!='transform' or cmds.nodeType(handle)!='transform':
        raise ValueError('控制器没有旧版父级控制组与补偿组：'+control)
    names=[control.rsplit('|',1)[-1],snap.rsplit('|',1)[-1],handle.rsplit('|',1)[-1]]
    namespace=names[0].rsplit(':',1)[0]+':' if ':' in names[0] else ''
    leaf=names[0].rsplit(':',1)[-1]
    bases=[leaf]
    if leaf.endswith('_CTRL'):bases.append(leaf[:-5])
    if not any(names[1]==namespace+base+'_SN' and names[2]==namespace+base+'_PH' for base in bases):
        raise ValueError('旧版父级组名称或命名空间与控制器不匹配：'+control)
    if any(node_edit_reason(node,allow_referenced=True) for node in (snap,handle)):
        raise ValueError('旧版父级组已锁定：'+control)
    if any(cmds.attributeQuery(attr,node=node,exists=True) for node,attr in ((snap,'ubikSpaceSnap'),(handle,'ubikSpaceHandle'),(handle,'ubikSpaceConstraint'))):
        raise ValueError('旧版层级已有部分身份标记，需要先检查场景：'+control)
    if set(cmds.listRelatives(snap,children=True,fullPath=True) or [])!={control}:
        raise ValueError('旧版补偿组含有其他子对象：'+snap)
    children=cmds.listRelatives(handle,children=True,fullPath=True) or []
    constraints=[node for node in children if cmds.nodeType(node)=='parentConstraint']
    if len(constraints)>1 or set(children)-set([snap]+constraints):
        raise ValueError('旧版父级控制组含有不明子对象或多个约束：'+handle)
    constraint=constraints[0] if constraints else None
    if constraint:
        if node_edit_reason(constraint):
            raise ValueError('旧版父子约束不可编辑：'+constraint)
        constraint_leaf=constraint.rsplit('|',1)[-1].rsplit(':',1)[-1]
        expected_names={base+'_PH_PC' for base in bases}
        expected_names.update(namespace.replace(':','_')+base+'_PH_PC' for base in bases if namespace)
        if constraint_leaf not in expected_names:
            raise ValueError('旧版父子约束名称与预期不符：'+constraint)
        driven=[]
        for attr in CHANNELS:
            incoming=cmds.listConnections(handle+'.'+attr,source=True,destination=False,plugs=True) or []
            for plug in incoming:
                source=(cmds.ls(plug.split('.',1)[0],long=True) or [None])[0]
                if source!=constraint:
                    raise ValueError('旧版父级通道存在其他输入连接：'+handle+'.'+attr)
                driven.append(plug)
        if not driven:
            raise ValueError('旧版父子约束没有驱动父级控制组：'+constraint)
        if not _target_data(constraint):
            raise ValueError('旧版父子约束没有目标：'+constraint)
    return (_uuid(control),_uuid(snap),_uuid(handle),_uuid(constraint) if constraint else None)


def adopt_legacy_space_controls(nodes=None):
    """Mark verified local ZV Parent Master hierarchies without rebuilding animation."""
    cmds=commands()
    plans=[]
    result=SpaceResult()
    for control in resolve_nodes(nodes):
        plan=_legacy_plan(control)
        if plan:plans.append(plan)
        else:result.skipped[control]='控制器已经由本工程管理。'
    with atomic_undo_group('接管旧版父级切换层级'):
        for control_id,snap_id,handle_id,constraint_id in plans:
            control,snap,handle=_node(control_id),_node(snap_id),_node(handle_id)
            original=_world(control)
            _marker(snap,'ubikSpaceSnap')
            _marker(handle,'ubikSpaceHandle')
            if not constraint_id:
                _store_rest(handle)
                _store_rest(snap,SNAP_REST_ATTRS)
            if constraint_id:
                constraint=_node(constraint_id)
                cmds.addAttr(handle,longName='ubikSpaceConstraint',attributeType='message')
                cmds.connectAttr(constraint+'.message',handle+'.ubikSpaceConstraint')
            if not _matches(_world(control),original):
                raise RuntimeError('接管旧版层级时控制器姿态改变，修改已撤销：'+control)
            result.changed.append(control)
            result.details.append({'control':control,'handle':handle,'snap':snap,
                                   'constraint':_node(constraint_id) if constraint_id else None})
    result.message=f'已接管 {len(result.changed)} 个旧版父级切换控制器。'
    return result


def prepare_space_controls(translation=True, rotation=True, nodes=None):
    """Insert the two transform groups while preserving local control animation."""
    cmds = commands()
    controls = resolve_nodes(nodes)
    controls.sort(key=lambda node:(node.count('|'),node))
    plans = []
    for control in controls:
        if _control_nodes(control):
            continue
        _preflight_control(control,prepare=True)
        plans.append((_uuid(control),_available(control,translation,rotation),_world(control)))
    result = SpaceResult()
    with atomic_undo_group('准备父级切换控制器'):
        for identity,allowed,world in plans:
            control,handle,snap = _create_groups(_node(identity),allowed)
            if not _matches(_world(control),world):
                raise RuntimeError('创建切换层级后控制器位置发生变化：'+control)
            result.changed.append(control)
            result.details.append({'control':control,'handle':handle,'snap':snap})
    result.message = f'已准备 {len(result.changed)} 个控制器。'
    return result


def _key(plug, time, value):
    cmds = commands()
    existing = cmds.keyframe(plug, query=True, time=(time,time), timeChange=True) or []
    if any(abs(frame-time)<1e-8 for frame in existing):
        cmds.keyframe(plug, edit=True, time=(time,time), valueChange=value)
    else:
        cmds.setKeyframe(plug, time=(time,), value=value)
    cmds.keyTangent(plug, edit=True, time=(time,time), outTangentType='step')


def _rigid_body(control):
    cmds = commands()
    try:
        rigid = cmds.rigidBody(control, query=True, name=True)
    except RuntimeError:
        return None
    if not rigid or not cmds.objExists(rigid) or cmds.nodeType(rigid) != 'rigidBody':
        return None
    return rigid


def _rigid_choices(control, rigid):
    cmds = commands()
    choices = cmds.listConnections(control, source=True, destination=False, type='choice') or []
    return [choice for choice in dict.fromkeys(choices)
            if rigid+'.choice' in (cmds.listConnections(choice+'.selector',source=True,destination=False,plugs=True) or [])]


def _rigid_plan(control, first_attachment):
    cmds = commands()
    rigid = _rigid_body(control)
    if not rigid:
        return None
    if node_edit_reason(rigid):
        raise ValueError('刚体节点不可编辑：'+rigid)
    if cmds.getAttr(rigid+'.active', lock=True):
        raise ValueError('刚体主动状态已锁定：'+rigid)
    choices = _rigid_choices(control, rigid)
    if len(choices) != 6:
        raise ValueError('刚体控制器缺少六个原生选择节点：'+control)
    active_input = cmds.listConnections(rigid+'.active',source=True,destination=False) or []
    if first_attachment and active_input:
        raise ValueError('刚体已有主动状态动画，无法安全记录其原始状态：'+rigid)
    if active_input and any(not cmds.nodeType(node).startswith('animCurve') or node_edit_reason(node) for node in active_input):
        raise ValueError('刚体主动状态输入不可编辑：'+rigid)
    for choice in choices:
        if node_edit_reason(choice):
            raise ValueError('刚体选择节点不可编辑：'+choice)
        passive_input = cmds.listConnections(choice+'.input[1]',source=True,destination=False) or []
        if first_attachment and passive_input:
            raise ValueError('刚体已有被动姿态动画，无法安全接管：'+choice)
        if passive_input and any(cmds.nodeType(node).startswith('animCurve') is False or node_edit_reason(node) for node in passive_input):
            raise ValueError('刚体被动姿态输入不可编辑：'+choice)
    return rigid, choices


def _rigid_attach(control, rigid, choices, start, time, original_world, first_attachment, handle):
    cmds = commands()
    if first_attachment:
        original_state = cmds.getAttr(rigid+'.active')
        cmds.addAttr(handle,longName=RIGID_REST_ATTR,attributeType='bool',defaultValue=original_state)
        if time > start:
            _key(rigid+'.active',start,original_state)
    _key(rigid+'.active',time,0.)
    cmds.dgdirty(rigid+'.active')
    for _ in range(2):
        cmds.xform(control,worldSpace=True,matrix=original_world)
    cmds.setKeyframe(control,attribute=['translate','rotate'],time=time,outTangentType='step')
    for choice in choices:
        cmds.keyTangent(choice+'.input[1]',edit=True,time=(time,time),outTangentType='step')
    cmds.dgdirty(rigid+'.active')
    if cmds.getAttr(rigid+'.active'):
        raise RuntimeError('附着后刚体未进入被动状态：'+rigid)


def _rigid_detach(rigid, time):
    cmds = commands()
    _key(rigid+'.active',time,1.)
    cmds.dgdirty(rigid+'.active')
    if not cmds.getAttr(rigid+'.active'):
        raise RuntimeError('解除后刚体未进入主动状态：'+rigid)


def _rigid_reset(control, handle, rigid, choices):
    cmds = commands()
    original_state = cmds.getAttr(handle+'.'+RIGID_REST_ATTR)
    cmds.cutKey(rigid,attribute='active',clear=True)
    cmds.setAttr(rigid+'.active',original_state)
    for choice in choices:
        sources = cmds.listConnections(choice+'.input[1]',source=True,destination=False) or []
        if sources:
            cmds.delete(sources)
    if cmds.listConnections(rigid+'.active',source=True,destination=False):
        raise RuntimeError('刚体主动状态未能恢复：'+rigid)
    return original_state


def _rigid_solver(rigid):
    cmds = commands()
    solvers = cmds.listConnections(rigid+'.generalForce',source=False,destination=True,type='rigidSolver') or []
    return solvers[0] if len(solvers)==1 else None


def _remove_unused_rigid_solver(solver):
    cmds = commands()
    if not solver or not cmds.objExists(solver) or node_edit_reason(solver):
        return False
    connections=set(cmds.listConnections(solver,source=True,destination=True,plugs=True) or [])
    time_source=set(cmds.listConnections(solver+'.currentTime',source=True,destination=False,plugs=True) or [])
    if connections != time_source:
        return False
    cmds.delete(solver)
    return True


def _target_data(constraint):
    cmds = commands()
    targets = cmds.parentConstraint(constraint, query=True, targetList=True) or []
    aliases = cmds.parentConstraint(constraint, query=True, weightAliasList=True) or []
    if len(targets) != len(aliases):
        raise RuntimeError('父子约束的目标和权重数量不一致。')
    return list(zip(targets,aliases))


def _active(constraint):
    cmds = commands()
    return [target for target,alias in _target_data(constraint) if cmds.getAttr(constraint+'.'+alias) > .5]


def _switch(control, target, start, time):
    cmds = commands()
    control_id = _uuid(control)
    handle,snap = _control_nodes(control)
    if not handle:
        raise ValueError('控制器尚未创建空间切换层级：'+control)
    handle_id,snap_id = _uuid(handle),_uuid(snap)
    original_control,original_snap = _world(control),_world(snap)
    initial_snap_values = {attr:cmds.getAttr(snap+'.'+attr,time=start) for attr in CHANNELS}
    constraint = _constraint(handle)
    first_constraint = constraint is None
    if first_constraint and target is None:
        raise ValueError('控制器还没有可解除的附着目标：'+control)
    if first_constraint:
        rest_translate = cmds.getAttr(handle+'.translate')[0]
        rest_rotate = cmds.getAttr(handle+'.rotate')[0]
        available = [attr for attr in CHANNELS if not cmds.getAttr(handle+'.'+attr, lock=True)]
        skip_t = [axis.lower() for axis in AXES if 'translate'+axis not in available]
        skip_r = [axis.lower() for axis in AXES if 'rotate'+axis not in available]
        if len(skip_t) == len(skip_r) == 3:
            raise ValueError('父级控制组没有可用于约束的通道：'+handle)
        constraint = cmds.parentConstraint(target,handle,maintainOffset=False,
                                           skipTranslate=skip_t,skipRotate=skip_r,
                                           name=':ubikSpaceParentConstraint')[0]
        cmds.setAttr(constraint+'.restTranslate',*rest_translate)
        cmds.setAttr(constraint+'.restRotate',*rest_rotate)
        if not cmds.attributeQuery('ubikSpaceConstraint',node=handle,exists=True):
            cmds.addAttr(handle,longName='ubikSpaceConstraint',attributeType='message')
        cmds.connectAttr(constraint+'.message',handle+'.ubikSpaceConstraint')
    data = _target_data(constraint)
    target_ids = {_uuid(found): alias for found,alias in data}
    if target and _uuid(target) not in target_ids:
        cmds.parentConstraint(target,handle,edit=True,maintainOffset=False,weight=0)
        data = _target_data(constraint)
        target_ids = {_uuid(found): alias for found,alias in data}
    if target and _uuid(target) not in target_ids:
        raise RuntimeError('目标未成功加入父子约束。')
    if first_constraint and time > start:
        for _,alias in data:
            _key(constraint+'.'+alias,start,0.)
        for attr in CHANNELS:
            _key(snap+'.'+attr,start,initial_snap_values[attr])
    if not first_constraint and target:
        alias = target_ids[_uuid(target)]
        times = cmds.keyframe(constraint+'.'+alias,query=True,timeChange=True) or []
        if not times and time > start:
            _key(constraint+'.'+alias,start,0.)
    for found,alias in data:
        value = 1. if target and _uuid(found)==_uuid(target) else 0.
        _key(constraint+'.'+alias,time,value)
    for found,alias in data:
        expected = 1. if target and _uuid(found)==_uuid(target) else 0.
        actual = cmds.getAttr(constraint+'.'+alias)
        if abs(actual-expected)>1e-8:
            raise RuntimeError('切换帧约束权重与目标状态不一致，修改已撤销。')
    # Changing weights moves PH. Compensate with SN while keeping the control's own keys intact.
    snap = _node(snap_id)
    cmds.xform(snap, worldSpace=True, matrix=original_snap)
    for attr in CHANNELS:
        _key(snap+'.'+attr,time,cmds.getAttr(snap+'.'+attr))
    control,handle = _node(control_id),_node(handle_id)
    if not _matches(_world(control),original_control):
        raise RuntimeError('切换后控制器世界姿态未能保持，修改已撤销：'+control)
    return {'control':control,'handle':handle,'snap':snap,'constraint':constraint,
            'target':target or '', 'time':time}


def switch_parent_space(target='', nodes=None, time=None, translation=True, rotation=True):
    """Attach selected controls to a target at the current frame without a pop."""
    cmds = commands()
    controls = resolve_nodes(nodes)
    if target:
        target = resolve_nodes([target])[0]
    else:
        if len(controls) < 2:
            raise ValueError('请选择控制器和最后一个驱动物体，或填写驱动物体。')
        target = controls.pop()
    controls = _space_controls(controls)
    if cmds.nodeType(target) not in ('transform','joint'):
        raise ValueError('驱动物体需要是变换节点或骨骼。')
    if time is None:
        time = cmds.currentTime(query=True)
    elif abs(time-cmds.currentTime(query=True))>1e-8:
        raise ValueError('切换时间需要与Maya当前帧一致。')
    start = cmds.playbackOptions(query=True, animationStartTime=True)
    identities = [_uuid(control) for control in controls if control != target]
    if not identities:
        raise ValueError('选择中没有需要切换的控制器。')
    target_id = _uuid(target)
    plans = []
    for identity in identities:
        control = _node(identity)
        _preflight_control(control)
        if target.startswith(control+'|'):
            raise ValueError('驱动物体位于控制器的子层级中，会形成循环。')
        if _control_nodes(control) is None and cmds.referenceQuery(control,isNodeReferenced=True):
            raise ValueError('引用控制器需要先在来源场景创建切换层级：'+control)
        groups = _control_nodes(control)
        first_attachment = groups is None or _constraint(groups[0]) is None
        rigid_plan = _rigid_plan(control, first_attachment)
        if rigid_plan and not first_attachment and not cmds.attributeQuery(RIGID_REST_ATTR,node=groups[0],exists=True):
            raise ValueError('刚体控制器缺少本工具记录的原始主动状态，不能安全改换目标：'+control)
        plans.append((identity, _available(control,translation,rotation),_world(control),rigid_plan))
    plans.sort(key=lambda item:_node(item[0]).count('|'))
    result = SpaceResult()
    with atomic_undo_group('切换父级空间'):
        for identity,allowed,original,rigid_plan in plans:
            control = _node(identity)
            if not _control_nodes(control):
                _create_groups(control,allowed)
                control = _node(identity)
            handle,_ = _control_nodes(control)
            first_attachment = _constraint(handle) is None
            detail = _switch(control,_node(target_id),start,time)
            if rigid_plan:
                rigid,choices = rigid_plan
                _rigid_attach(_node(identity),rigid,choices,start,time,original,first_attachment,handle)
                detail['rigid_body'] = rigid
                detail['rigid_active'] = False
            if not _matches(_world(_node(identity)),original):
                raise RuntimeError('多对象切换后控制器世界姿态改变，修改已撤销。')
            result.changed.append(detail['control'])
            result.details.append(detail)
    result.message = f'已将 {len(result.changed)} 个控制器附着到 {_node(target_id)}。'
    return result


def detach_parent_space(nodes=None, time=None):
    """Return selected controls to their original parent space at this frame."""
    cmds = commands()
    controls = _space_controls(nodes)
    if time is None:
        time = cmds.currentTime(query=True)
    elif abs(time-cmds.currentTime(query=True))>1e-8:
        raise ValueError('解除时间需要与Maya当前帧一致。')
    identities = [_uuid(control) for control in controls]
    rigid_plans = {}
    for control in controls:
        _preflight_control(control)
        nodes_for_control = _control_nodes(control)
        if not nodes_for_control or not _constraint(nodes_for_control[0]):
            raise ValueError('控制器没有本工具建立的父级约束：'+control)
        rigid_plans[_uuid(control)] = _rigid_plan(control,False)
        if rigid_plans[_uuid(control)] and not cmds.attributeQuery(RIGID_REST_ATTR,node=nodes_for_control[0],exists=True):
            raise ValueError('刚体控制器缺少本工具记录的原始主动状态，不能安全解除：'+control)
    result = SpaceResult()
    with atomic_undo_group('解除父级空间'):
        for identity in identities:
            control = _node(identity)
            handle,_ = _control_nodes(control)
            constraint = _constraint(handle)
            if not _active(constraint):
                result.skipped[control] = '当前帧已是自由状态。'
                continue
            detail = _switch(control,None,0.,time)
            if rigid_plans[identity]:
                rigid,_ = rigid_plans[identity]
                _rigid_detach(rigid,time)
                detail['rigid_body'] = rigid
                detail['rigid_active'] = True
            result.changed.append(detail['control'])
            result.details.append(detail)
    result.message = f'已解除 {len(result.changed)} 个控制器的附着。'
    return result


def inspect_parent_space(nodes=None):
    """Read the active target and step-keyed weight channels."""
    cmds = commands()
    result = SpaceResult()
    for control in _space_controls(nodes):
        nodes_for_control = _control_nodes(control)
        if not nodes_for_control:
            result.skipped[control] = '控制器尚未准备空间切换。'
            continue
        handle,snap = nodes_for_control
        constraint = _constraint(handle)
        targets = []
        if constraint:
            for target,alias in _target_data(constraint):
                plug = constraint+'.'+alias
                targets.append({'target':target,'weight':cmds.getAttr(plug),
                                'key_times':cmds.keyframe(plug,query=True,timeChange=True) or []})
        result.changed.append(control)
        result.details.append({'control':control,'handle':handle,'snap':snap,
                               'constraint':constraint,'active_targets':_active(constraint) if constraint else [],
                               'targets':targets})
    result.message = f'已检查 {len(result.details)} 个控制器。'
    return result


def _switch_times(constraint):
    """Read actual step-key times from every target weight channel."""
    cmds = commands()
    times = set()
    for _,alias in _target_data(constraint):
        times.update(cmds.keyframe(constraint+'.'+alias,query=True,timeChange=True) or [])
    return sorted(times)


def _managed_controls(nodes):
    cmds = commands()
    records = []
    for control in _space_controls(nodes):
        pair = _control_nodes(control)
        if not pair:
            raise ValueError('控制器尚未准备空间切换层级：'+control)
        handle,snap = pair
        constraint = _constraint(handle)
        if not constraint:
            raise ValueError('控制器没有本工具建立的父级约束：'+control)
        records.append((control,snap,constraint))
    return records


def _rigid_key_nodes(control):
    cmds = commands()
    rigid = _rigid_body(control)
    if not rigid:
        return []
    nodes = cmds.listConnections(rigid+'.active',source=True,destination=False,type='animCurve') or []
    for choice in _rigid_choices(control,rigid):
        nodes.extend(cmds.listConnections(choice+'.input[1]',source=True,destination=False,type='animCurve') or [])
    return list(dict.fromkeys(nodes))


def select_space_keys(nodes=None):
    """Select constraint, snap and managed rigid curves for native retiming."""
    cmds = commands()
    records = _managed_controls(nodes)
    targets = list(dict.fromkeys(item for control,snap,constraint in records
                                 for item in (snap,constraint,*_rigid_key_nodes(control))))
    result = SpaceResult()
    with atomic_undo_group('选择父级切换关键帧',restore_selection=False):
        cmds.select(targets,replace=True)
        result.changed.extend(targets)
    result.message = f'已选择 {len(records)} 个控制器的约束、补偿和可用刚体关键帧节点。'
    return result


def navigate_space_key(direction='next',nodes=None):
    """Move to the nearest recorded switch event on selected controls."""
    cmds = commands()
    if direction not in ('next','previous'):
        raise ValueError('跳转方向必须为下一帧或上一帧。')
    records = _managed_controls(nodes)
    current = cmds.currentTime(query=True)
    times = sorted(set(time for _,_,constraint in records for time in _switch_times(constraint)))
    candidates = [time for time in times if time>current+1e-8] if direction=='next' else [time for time in times if time<current-1e-8]
    if not candidates:
        raise ValueError('当前方向没有其他切换关键帧。')
    target = candidates[0] if direction=='next' else candidates[-1]
    with atomic_undo_group('跳转父级切换帧',restore_selection=False):
        cmds.currentTime(target)
    result = SpaceResult(changed=[control for control,_,_ in records],message=f'已跳转到第 {target:g} 帧。')
    result.details.append({'time':target,'direction':direction})
    return result


def inspect_space_intervals(nodes=None,start=None,end=None):
    """Return parent assignments over half-open timeline intervals."""
    cmds = commands()
    if start is None:start=cmds.playbackOptions(query=True,minTime=True)
    if end is None:end=cmds.playbackOptions(query=True,maxTime=True)
    if end<start:raise ValueError('结束帧不能小于开始帧。')
    result=SpaceResult()
    for control,_,constraint in _managed_controls(nodes):
        boundaries=[start]+[time for time in _switch_times(constraint) if start<time<=end]+[end+1.]
        boundaries=sorted(set(boundaries))
        intervals=[]
        for left,right in zip(boundaries,boundaries[1:]):
            if right<=left:continue
            sample=left+min((right-left)*.5,1e-4)
            active=[]
            for target,alias in _target_data(constraint):
                if cmds.getAttr(constraint+'.'+alias,time=sample)>.5:active.append(target)
            intervals.append({'start':left,'end_exclusive':right,'targets':active})
        result.changed.append(control)
        result.details.append({'control':control,'intervals':intervals})
    result.message=f'已读取 {len(result.details)} 个控制器的父级时间区间。'
    return result


def repair_space_snap(range_mode='current',nodes=None):
    """Recalculate snap compensation at moved parent-weight switch keys."""
    cmds=commands()
    if range_mode not in ('current','playback'):
        raise ValueError('修复范围必须为当前帧或播放范围。')
    records=_managed_controls(nodes)
    original_time=cmds.currentTime(query=True)
    lower=cmds.playbackOptions(query=True,minTime=True)
    upper=cmds.playbackOptions(query=True,maxTime=True)
    plans=[]
    for control,snap,constraint in records:
        if node_edit_reason(constraint):
            raise ValueError('约束节点不可编辑：'+constraint)
        for attr in CHANNELS:
            if cmds.getAttr(snap+'.'+attr,lock=True):
                raise ValueError('补偿组通道已锁定：'+snap+'.'+attr)
        times=_switch_times(constraint)
        candidates=[time for time in times if (abs(time-original_time)<1e-8 if range_mode=='current' else lower<=time<=upper)]
        for time in candidates:
            earlier=[value for value in times if value<time-1e-8]
            if not earlier:
                continue
            prior=time-min(1e-4,(time-earlier[-1])*.25)
            weights=[]
            for target,alias in _target_data(constraint):
                plug=constraint+'.'+alias
                previous=cmds.getAttr(plug,time=prior)
                current=cmds.getAttr(plug,time=time)
                weights.append((plug,previous,current))
            if all(abs(previous-current)<1e-8 for _,previous,current in weights):
                continue
            snap_before={attr:cmds.getAttr(snap+'.'+attr,time=prior) for attr in CHANNELS}
            plans.append((_uuid(control),_uuid(snap),_uuid(constraint),time,weights,snap_before))
    if not plans:
        raise ValueError('范围内没有需要修复的父级切换关键帧。')
    plans.sort(key=lambda row:(row[3],_node(row[0]).count('|')))
    result=SpaceResult()
    with atomic_undo_group('修复父级切换帧'):
        try:
            for control_id,snap_id,constraint_id,time,weights,snap_before in plans:
                control,snap,constraint=_node(control_id),_node(snap_id),_node(constraint_id)
                cmds.currentTime(time)
                for plug,previous,_ in weights:_key(plug,time,previous)
                for attr,value in snap_before.items():_key(snap+'.'+attr,time,value)
                expected_control=_world(control)
                desired_snap=_world(snap)
                for plug,_,current in weights:_key(plug,time,current)
                cmds.xform(snap,worldSpace=True,matrix=desired_snap)
                for attr in CHANNELS:_key(snap+'.'+attr,time,cmds.getAttr(snap+'.'+attr))
                if not _matches(_world(control),expected_control):
                    raise RuntimeError('修复后控制器在切换帧仍有跳变，修改已撤销：'+control)
                result.changed.append(control)
                result.details.append({'control':control,'time':time,'target':_active(constraint)})
        finally:
            if abs(cmds.currentTime(query=True)-original_time)>1e-8:
                cmds.currentTime(original_time)
    result.message=f'已修复 {len(result.details)} 个父级切换帧。'
    return result


def _destroy_plan(control, mode):
    cmds = commands()
    _preflight_control(control)
    pair = _control_nodes(control)
    if not pair:
        raise ValueError('控制器没有本工具创建的父级切换层级：'+control)
    handle,snap = pair
    referenced=any(cmds.referenceQuery(node,isNodeReferenced=True) for node in (control,handle,snap))
    rigid_plan = _rigid_plan(control,False)
    if rigid_plan and not cmds.attributeQuery(RIGID_REST_ATTR,node=handle,exists=True):
        raise ValueError('刚体控制器缺少附着前的主动状态记录，不能安全清除刚体关键帧：'+control)
    for node in (handle,snap):
        if node_edit_reason(node,allow_referenced=referenced):
            raise ValueError('父级切换层级不可编辑：'+node)
    constraint = _constraint(handle)
    handle_children=cmds.listRelatives(handle,children=True,fullPath=True) or []
    if set(handle_children)-({snap,constraint} if constraint else {snap}):
        raise ValueError('父级控制组含有其他子对象，请先单独处理：'+handle)
    if set(cmds.listRelatives(snap,children=True,fullPath=True) or []) != {control}:
        raise ValueError('补偿组含有其他子对象，请先单独处理：'+snap)
    if constraint and node_edit_reason(constraint):
        raise ValueError('父级约束不可编辑：'+constraint)
    parent = (cmds.listRelatives(handle,parent=True,fullPath=True) or [None])[0]
    rest=None
    if referenced:
        if not all(cmds.attributeQuery(attr,node=handle,exists=True) for attr in REST_ATTRS.values()):
            raise ValueError('引用父级缺少附着前的原值记录；请在来源场景准备层级后再恢复：'+handle)
        if not all(cmds.attributeQuery(attr,node=snap,exists=True) for attr in SNAP_REST_ATTRS.values()):
            raise ValueError('引用补偿组缺少附着前的原值记录；请在来源场景重新准备层级后再恢复：'+snap)
        rest=({attr:cmds.getAttr(handle+'.'+rest_attr) for attr,rest_attr in REST_ATTRS.items()},
              {attr:cmds.getAttr(snap+'.'+rest_attr) for attr,rest_attr in SNAP_REST_ATTRS.items()})
        for attr in SNAP_REST_CHANNELS:
            if cmds.getAttr(snap+'.'+attr,lock=True):
                raise ValueError('引用补偿组通道已锁定：'+snap+'.'+attr)
            for source in cmds.listConnections(snap+'.'+attr,source=True,destination=False,plugs=True) or []:
                source_node=source.split('.',1)[0]
                if cmds.referenceQuery(source_node,isNodeReferenced=True) or not cmds.nodeType(source_node).startswith('animCurve'):
                    raise ValueError('引用补偿组存在无法清除的原有输入：'+snap+'.'+attr)
    if mode == 'bake':
        for attr in CHANNELS:
            plug = control+'.'+attr
            if cmds.getAttr(plug,lock=True):
                raise ValueError('烘焙需要可写的控制器通道：'+plug)
            sources = cmds.listConnections(plug,source=True,destination=False,plugs=True) or []
            allowed_choices=set(rigid_plan[1]) if rigid_plan else set()
            if not referenced and sources and any(not cmds.nodeType(source.split('.',1)[0]).startswith('animCurve') and source.split('.',1)[0] not in allowed_choices for source in sources):
                raise ValueError('控制器通道由外部节点驱动，无法直接烘焙：'+plug)
    return (_uuid(control),_uuid(handle),_uuid(snap),_uuid(constraint) if constraint else None,
            _uuid(parent) if parent else None,referenced,rest,rigid_plan)


def _restore_referenced_hierarchy(handle,snap,rest):
    cmds=commands()
    cmds.cutKey(snap,attribute=list(CHANNELS),clear=True)
    handle_rest,snap_rest=rest
    for attr,value in snap_rest.items():
        cmds.setAttr(snap+'.'+attr,value)
        if abs(cmds.getAttr(snap+'.'+attr)-value)>1e-6:
            raise RuntimeError('引用补偿组未能恢复原值，修改已撤销：'+snap+'.'+attr)
    for attr,value in handle_rest.items():
        if not cmds.getAttr(handle+'.'+attr,lock=True):
            cmds.setAttr(handle+'.'+attr,value)
        if abs(cmds.getAttr(handle+'.'+attr)-value)>1e-6:
            raise RuntimeError('引用父级未能恢复原值，修改已撤销：'+handle+'.'+attr)


def _bake_referenced_control(control,samples,start,end):
    cmds=commands()
    layer=cmds.animLayer(':ubikSpaceReferenceBake',override=True)
    cmds.setAttr(layer+'.rotationAccumulationMode',0)
    for attr in CHANNELS:
        cmds.animLayer(layer,edit=True,attribute=control+'.'+attr)
    for time,value in ((start-.001,0.),(start,1.),(end,1.),(end+.001,0.)):
        cmds.setKeyframe(layer,attribute='weight',time=time,value=value,inTangentType='step',outTangentType='step')
    for time,matrix in samples:
        cmds.currentTime(time)
        duplicate=cmds.duplicate(control,parentOnly=True,name=':ubikSpaceBakeSample')[0]
        try:
            cmds.xform(duplicate,worldSpace=True,matrix=matrix)
            values={attr:cmds.getAttr(duplicate+'.'+attr) for attr in CHANNELS}
        finally:
            cmds.delete(duplicate)
        for attr,value in values.items():
            cmds.setKeyframe(control,attribute=attr,time=time,value=value,
                             animLayer=layer,noResolve=True)
    for time,matrix in samples:
        cmds.currentTime(time)
        actual=_world(control)
        if not _matches(actual,matrix,2e-3):
            difference=max(abs(a-b) for a,b in zip(actual,matrix))
            raise RuntimeError(f'引用动画层在第 {time:g} 帧与采样世界姿态相差 {difference:.4g}，修改已撤销：{control}')
    return layer


def _prune_constant_bake_curves(control, samples):
    """ZvParentMaster _cleanCurves (lines 145-180): drop keys inside flat holds and flat ends.

    Constant channels keep one key (the original replaced them by a static value,
    which would lose the channel's key for later edits)."""
    cmds = commands()
    removed = 0
    tolerance = 1e-4
    for attr in CHANNELS:
        plug = control + '.' + attr
        times = cmds.keyframe(plug, query=True, timeChange=True) or []
        values = cmds.keyframe(plug, query=True, valueChange=True) or []
        if len(times) < 2 or len(times) != len(values):
            continue
        if max(values) - min(values) <= 1e-8:
            cmds.cutKey(plug, time=(times[1], times[-1]), clear=True)
            removed += len(times) - 1
            continue
        in_angles = cmds.keyTangent(plug, query=True, inAngle=True) or []
        out_angles = cmds.keyTangent(plug, query=True, outAngle=True) or []
        flat = lambda a, b: abs(values[b]-values[a]) < tolerance and abs(in_angles[b]-out_angles[a]) < tolerance
        drop = [times[i] for i in range(1, len(times)-1) if flat(i-1, i) and flat(i, i+1)]
        kept = [i for i in range(len(times)) if times[i] not in drop]
        if len(kept) > 2 and flat(kept[0], kept[1]):
            drop.append(times[kept[0]])
        if len(kept) > 2 and flat(kept[-2], kept[-1]):
            drop.append(times[kept[-1]])
        if drop:
            # Freeze current tangent angles so removing hold keys cannot reshape neighbours.
            cmds.keyTangent(plug, edit=True, inTangentType='fixed', outTangentType='fixed')
        for time in drop:
            cmds.cutKey(plug, time=(time, time), clear=True)
        removed += len(drop)
    if removed:
        for time, matrix in samples:
            cmds.currentTime(time)
            if not _matches(_world(control), matrix, 1e-4):
                raise RuntimeError('精简常数烘焙曲线后世界姿态改变，修改已撤销：'+control)
    return removed


def destroy_parent_space(mode='revert',start=None,end=None,sample=1.,nodes=None):
    """Remove owned space groups; optionally bake the evaluated world animation."""
    cmds = commands()
    if mode not in ('revert','bake'):
        raise ValueError('销毁方式必须为恢复原层级或烘焙动画。')
    if sample <= 0:
        raise ValueError('烘焙采样步长必须大于零。')
    controls = _space_controls(nodes)
    plans = [_destroy_plan(control,mode) for control in controls]
    plans.sort(key=lambda row:_node(row[0]).count('|'),reverse=True)
    if mode == 'bake':
        if start is None:start=cmds.playbackOptions(query=True,animationStartTime=True)
        if end is None:end=cmds.playbackOptions(query=True,animationEndTime=True)
        if end<start:raise ValueError('烘焙结束帧不能小于开始帧。')
        if (end-start)/sample>10000:
            raise ValueError('烘焙范围超过10000个采样间隔，请缩小范围或增大步长。')
    original_time=cmds.currentTime(query=True)
    result=SpaceResult()
    with atomic_undo_group('销毁父级切换约束'):
        try:
            sampled={}
            if mode=='bake':
                frame_times=[]
                frame=start
                while frame<end-1e-8:
                    frame_times.append(frame)
                    frame=start+len(frame_times)*sample
                frame_times.append(end)
                for identity,_,_,_,_,_,_,_ in plans:
                    control=_node(identity)
                    keys=set(frame_times)
                    for attr in CHANNELS:
                        keys.update(time for time in (cmds.keyframe(control+'.'+attr,query=True,timeChange=True) or []) if start<=time<=end)
                    snap=(cmds.listRelatives(control,parent=True,fullPath=True) or [None])[0]
                    for attr in CHANNELS:
                        keys.update(time for time in (cmds.keyframe(snap+'.'+attr,query=True,timeChange=True) or []) if start<=time<=end)
                    handle=(cmds.listRelatives(snap,parent=True,fullPath=True) or [None])[0]
                    constraint=_constraint(handle)
                    if constraint:
                        keys.update(time for time in _switch_times(constraint) if start<=time<=end)
                    rigid=_rigid_body(control)
                    if rigid:
                        keys.update(time for time in (cmds.keyframe(rigid+'.active',query=True,timeChange=True) or []) if start<=time<=end)
                    samples=[]
                    for time in sorted(keys):
                        cmds.currentTime(time)
                        samples.append((time,_world(_node(identity))))
                    sampled[identity]=samples
            for identity,handle_id,snap_id,constraint_id,parent_id,referenced,rest,rigid_plan in plans:
                control,handle=_node(identity),_node(handle_id)
                if constraint_id:cmds.delete(_node(constraint_id))
                if referenced:
                    snap=_node(snap_id)
                    _restore_referenced_hierarchy(handle,snap,rest)
                    layer=_bake_referenced_control(control,sampled[identity],start,end) if mode=='bake' else None
                    result.changed.append(control)
                    result.details.append({'control':control,'mode':mode,'reference_hierarchy_preserved':True,
                                           'handle':handle,'snap':snap,'layer':layer,
                                           'sample_count':len(sampled[identity]) if mode=='bake' else 0})
                    continue
                if mode=='bake' and rigid_plan:
                    solver=_rigid_solver(rigid_plan[0])
                    cmds.delete(rigid_plan[0])
                    for choice in rigid_plan[1]:
                        if cmds.objExists(choice):
                            raise RuntimeError('刚体选择节点未随刚体删除，修改已撤销：'+choice)
                    solver_removed=_remove_unused_rigid_solver(solver)
                if mode=='bake':
                    cmds.cutKey(control,attribute=list(CHANNELS),clear=True)
                if parent_id:
                    cmds.parent(control,_node(parent_id),relative=True)
                else:
                    cmds.parent(control,world=True,relative=True)
                control=_node(identity)
                rigid_state = None
                if rigid_plan and mode=='revert':
                    rigid,choices = rigid_plan
                    rigid_state = _rigid_reset(control,_node(handle_id),rigid,choices)
                cmds.delete(_node(handle_id))
                if mode=='bake':
                    for time,matrix in sampled[identity]:
                        cmds.currentTime(time)
                        cmds.xform(control,worldSpace=True,matrix=matrix)
                        for attr in CHANNELS:
                            cmds.setKeyframe(control+'.'+attr,time=time,value=cmds.getAttr(control+'.'+attr))
                        if not _matches(_world(control),matrix,1e-4):
                            raise RuntimeError('烘焙后的世界姿态与采样结果不一致，修改已撤销：'+control)
                    removed_keys = _prune_constant_bake_curves(control, sampled[identity])
                    result.details.append({'control':control,'mode':mode,'sample_count':len(sampled[identity]),'start':start,'end':end,
                                           'removed_redundant_keys':removed_keys,
                                           'rigid_body_removed':bool(rigid_plan),
                                           'unused_rigid_solver_removed':solver_removed if rigid_plan else False})
                else:
                    detail={'control':control,'mode':mode,'parent':_node(parent_id) if parent_id else ''}
                    if rigid_plan:
                        detail.update(rigid_body=rigid_plan[0],rigid_active_rest=bool(rigid_state))
                    result.details.append(detail)
                result.changed.append(control)
        finally:
            if abs(cmds.currentTime(query=True)-original_time)>1e-8:
                cmds.currentTime(original_time)
    preserved = sum(bool(item.get('reference_hierarchy_preserved')) for item in result.details)
    if preserved:
        action='烘焙到独立动画层' if mode=='bake' else '恢复原动画'
        result.message = f'已将 {len(result.changed)} 个控制器{action}；{preserved} 个引用控制器保留来源文件中的父级切换层级。'
    else:
        result.message=f'已按{("烘焙" if mode=="bake" else "恢复")}方式移除 {len(result.changed)} 个控制器的父级切换层级。'
    return result
