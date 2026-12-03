"""Control rig for Mixamo-named skeletons, plus IK/FK matching (batch 033).

Source (read only, independently re-implemented): Mixamo Maya Auto Control Rig 1.6.0
(MST_DATA/scripts/MayaAutoControlRig, Copyright Mixamo 2012-2015, Dan Babcock; no open licence,
Python 2). No code is copied. Behaviour taken from the reading:
- Character.py 43-161: the Mixamo joint names (Hips, Spine..Spine3, Neck, Head, Left/Right Shoulder, Arm,
  ForeArm, Hand, fingers 1-4, UpLeg, Leg, Foot, ToeBase, Toe_End).
- Character.py 781-1190 makeControls: normal controls on hips/spine/neck/head/shoulders/fingers,
  FK + IK controls on arms and legs.
- CharacterNode.py 1077-1107: ikRPsolver arm/leg handles with a pole-vector control, foot attributes
  (FootRoll, ToeTap, ToeRoll, ball/toe pivots); Character.py 2326/2366 ikSC toe handles; 2403-2509
  FootRoll multiplyDivide into the ankle/ball pivots.
- Character.py 2940-3017: one FK_IK attribute per limb on an options control, a reverse node into the
  FK weights of parentConstraints on the bind joints, and visibility switching of FK/IK controls.
The original's animation-data layer, FBX import/export, batch tools and ZV dynamics are not migrated.
The project's rig.ikfk is not called because it needs chains along local X with zero rotation, while
Mixamo joints point down local Y and carry rotation; its pole_position and _constraint_mix helpers
and the controller_shapes presets are reused.
"""
from dataclasses import dataclass, field
import math
import re

from ..host.scene import OperationResult, atomic_undo_group, commands, node_edit_reason, resolve_nodes
from .controller_shapes import preset
from .ikfk import _constraint_mix, _message, pole_position, role_nodes
from .joints import name_value, positive

SPINE = ('Spine', 'Spine1', 'Spine2', 'Spine3', 'Neck', 'Neck1', 'Head')
FINGERS = tuple(f'Hand{f}{i}' for f in ('Thumb', 'Index', 'Middle', 'Ring', 'Pinky') for i in (1, 2, 3))
ARM = ('Arm', 'ForeArm', 'Hand')
LEG = ('UpLeg', 'Leg', 'Foot', 'ToeBase')
REQUIRED = ('Hips', 'Spine', 'Neck', 'Head') + tuple(s + k for s in ('Left', 'Right')
                                                       for k in ('Shoulder',) + ARM + LEG)
FOOT_ATTRS = ('footRoll', 'toeRoll', 'toeTap', 'toeSide', 'heelPivot', 'ballPivot', 'toePivot')
COLORS = {'Left': 6, 'Right': 13, '': 17}
HIPS = re.compile(r'^(.*mixamorig\d*[:_])Hips$')


@dataclass
class MixamoResult(OperationResult):
    controls: list = field(default_factory=list)
    details: dict = field(default_factory=dict)
    message: str = ''


def _om():
    from maya.api import OpenMaya as om
    return om


def _long(node):
    return commands().ls(node, long=True)[0]


def _leaf(node):
    return node.rsplit('|', 1)[-1]


def _pos(node):
    return _om().MVector(*commands().xform(node, query=True, worldSpace=True, translation=True))


def _world(node):
    return _om().MMatrix(commands().getAttr(node + '.worldMatrix[0]'))


def _frame(x, y, z, origin):
    return [x.x, x.y, x.z, 0, y.x, y.y, y.z, 0, z.x, z.y, z.z, 0, origin.x, origin.y, origin.z, 1]


def _joint_frame(joint):
    """World matrix of a joint without scale (Mixamo FBX often carries a 0.01 parent scale)."""
    om = _om(); m = _world(joint)
    axes = [om.MVector(m[i * 4], m[i * 4 + 1], m[i * 4 + 2]).normal() for i in range(3)]
    return _frame(*axes, _pos(joint))


# ------------------------------------------------------------------ skeleton discovery
def _find_hips(nodes):
    cmds = commands()
    if nodes is None and not cmds.ls(selection=True):
        found = [j for j in cmds.ls(type='joint', long=True) if HIPS.match(_leaf(j))]
        if len(found) != 1:
            raise ValueError('场景中没有或有多个 Mixamo 骨架（mixamorig:Hips）。请选择其中一个骨架的任意关节。')
        return found[0]
    for node in resolve_nodes(nodes):
        path = node
        while path:
            if cmds.nodeType(path) == 'joint' and HIPS.match(_leaf(path)):
                return path
            path = path.rpartition('|')[0]
    raise ValueError('所选节点不属于 Mixamo 骨架：找不到名为 mixamorig:Hips（或 mixamorig_Hips）的上级关节。')


def find_skeleton(nodes=None):
    """Return (prefix, {key: long joint path}) for the Mixamo skeleton around the selection."""
    cmds = commands()
    hips = _find_hips(nodes)
    prefix = HIPS.match(_leaf(hips)).group(1)
    by_leaf = {_leaf(j): j for j in cmds.listRelatives(hips, allDescendents=True, type='joint', fullPath=True) or []}
    by_leaf[_leaf(hips)] = hips
    keys = ('Hips',) + SPINE + tuple(s + k for s in ('Left', 'Right')
                                     for k in ('Shoulder',) + ARM + FINGERS + LEG + ('Toe_End',))
    skeleton = {k: by_leaf[prefix + k] for k in keys if prefix + k in by_leaf}
    missing = [k for k in REQUIRED if k not in skeleton]
    if missing:
        raise ValueError('Mixamo 骨架缺少关节：' + '、'.join(prefix + k for k in missing))
    return prefix, skeleton


# ------------------------------------------------------------------ controls
def _rotate_points(points, axis):
    om = _om(); q = om.MQuaternion(om.MVector(0, 1, 0), axis)
    return [tuple(om.MVector(*p).rotateBy(q)) for p in points]


def _place(node, matrix):
    """Put node at a world matrix through its local matrix.

    xform -worldSpace under a parent replays wrongly on redo, because the parent may not yet be
    at its final place when the redo runs; the local matrix computed now does not depend on it.
    """
    cmds = commands()
    om = _om()
    local = om.MMatrix(matrix)
    parent = cmds.listRelatives(node, parent=True, fullPath=True)
    if parent:
        local = local * om.MMatrix(cmds.getAttr(parent[0] + '.worldInverseMatrix[0]'))
    cmds.xform(node, objectSpace=True, matrix=list(local))


def _control(name, style, size, parent, matrix, color, axis=None):
    """Offset group at matrix, control under it with preset curve shapes (normal +Y, or along axis)."""
    cmds = commands()
    offset = _long(cmds.createNode('transform', name=':' + name + '_OFS', parent=parent))
    _place(offset, matrix)
    control = _long(cmds.createNode('transform', name=':' + name, parent=offset))
    for path in preset(style):
        points = [tuple(v * size for v in p) for p in path]
        if axis is not None:
            points = _rotate_points(points, axis)
        curve = cmds.curve(degree=1, point=points)
        shape = cmds.listRelatives(curve, shapes=True, fullPath=True)[0]
        shape = cmds.parent(shape, control, shape=True, relative=True)[0]
        cmds.rename(shape, _leaf(control) + 'Shape#')
        cmds.delete(curve)
    for shape in cmds.listRelatives(control, shapes=True, fullPath=True):
        cmds.setAttr(shape + '.overrideEnabled', True); cmds.setAttr(shape + '.overrideColor', color)
    return control, offset


def _bone_axis(joint, child):
    """Direction to the child (or away from the parent) in the joint's unscaled frame."""
    om = _om(); frame = om.MMatrix(_joint_frame(joint))
    if child:
        vector = _pos(child) - _pos(joint)
    else:
        parent = commands().listRelatives(joint, parent=True, fullPath=True)
        vector = _pos(joint) - _pos(parent[0]) if parent else om.MVector(0, 1, 0)
    local = om.MVector(om.MPoint(vector) * frame.inverse() - om.MPoint() * frame.inverse())
    return local.normal() if local.length() > 1e-8 else om.MVector(0, 1, 0)


def _lock(node, attrs):
    for attr in attrs:
        commands().setAttr(node + '.' + attr, lock=True, keyable=False, channelBox=False)


def _add(node, name, default=0.0, minimum=None, maximum=None):
    kwargs = {'longName': name, 'attributeType': 'double', 'defaultValue': default, 'keyable': True}
    if minimum is not None: kwargs['minValue'] = minimum
    if maximum is not None: kwargs['maxValue'] = maximum
    commands().addAttr(node, **kwargs)
    return node + '.' + name


def _tag(node, meta, limb=''):
    cmds = commands()
    cmds.addAttr(node, longName='ubikMixamoRig', attributeType='message')
    cmds.connectAttr(meta + '.message', node + '.ubikMixamoRig')
    if limb:
        cmds.addAttr(node, longName='ubikMixamoLimb', dataType='string')
        cmds.setAttr(node + '.ubikMixamoLimb', limb, type='string')


def _check_joints(skeleton):
    cmds = commands()
    for key, joint in skeleton.items():
        reason = node_edit_reason(joint)
        if reason:
            raise ValueError(f'{_leaf(joint)}：{reason}')
    if cmds.attributeQuery('ubikMixamoRig', node=skeleton['Hips'], exists=True):
        raise ValueError('该 Mixamo 骨架已经创建过控制绑定。')
    driven = ['Hips'] + [s + k for s in ('Left', 'Right') for k in ARM + LEG]
    for key, joint in skeleton.items():
        if key.endswith('Toe_End') or key == 'HeadTop_End':
            continue
        attrs = ('translate', 'rotate') if key in driven else ('rotate',)
        for attr in attrs:
            for plug in [joint + '.' + attr] + [joint + '.' + attr + a for a in 'XYZ']:
                if cmds.getAttr(plug, lock=True) or cmds.listConnections(plug, source=True, destination=False):
                    raise ValueError(f'{plug} 已锁定或已有输入连接（例如动画关键帧）。请先删除关键帧或解锁后再创建绑定。')


def _duplicate(chain, parent, label, prefix):
    cmds = commands(); result = []
    for key, joint in chain:
        node = cmds.duplicate(joint, parentOnly=True, name=f'{prefix}_{key}_{label}')[0]
        node = cmds.parent(node, result[-1] if result else parent)[0]
        for attr in cmds.listAttr(node, userDefined=True) or []:
            if not cmds.getAttr(node + '.' + attr, lock=True):
                cmds.deleteAttr(node + '.' + attr)
        result.append(_long(node))
    return result


def _ik_handle(start, end, solver, name, parent):
    cmds = commands()
    handle, effector = cmds.ikHandle(startJoint=start, endEffector=end, solver=solver, name=':' + name)
    handle = cmds.parent(handle, parent)[0]
    cmds.setAttr(handle + '.visibility', False)
    return _long(handle)


def create_mixamo_rig(name='Mixamo', size=1.0, fingers=True, arm_mode='fk', leg_mode='ik', nodes=None):
    """Build Global/Hips/spine/neck/head/shoulder FK controls, IK/FK arms and legs with foot roll."""
    cmds = commands(); om = _om()
    name_value(name); positive(size, '控制器大小比例')
    if arm_mode not in ('fk', 'ik') or leg_mode not in ('fk', 'ik'):
        raise ValueError('手臂和腿的默认模式应为 FK 或 IK。')
    if cmds.objExists(':' + name + '_Rig'):
        raise ValueError(f'已存在名为 {name}_Rig 的绑定组，请更换名称。')
    prefix, sk = find_skeleton(nodes)
    if not fingers:
        sk = {k: v for k, v in sk.items() if 'Hand' not in k or k.endswith('Hand')}
    _check_joints(sk)
    unit = (_pos(sk['Head']) - _pos(sk['Hips'])).length() * .25 * size
    if unit < 1e-6:
        raise ValueError('Hips 与 Head 位置重合，无法估算控制器大小。')
    side = (_pos(sk['LeftUpLeg']) - _pos(sk['RightUpLeg'])).normal()
    up = om.MVector(0, 1, 0)
    forward = (side ^ up).normal()
    if forward.length() < .5:
        raise ValueError('无法从左右大腿位置判断角色朝向。')
    side = (up ^ forward).normal()
    result = MixamoResult()
    with atomic_undo_group('创建 Mixamo 控制绑定'):
        for solver in ('ikRPsolver', 'ikSCsolver'):
            if not cmds.ls(type=solver):
                cmds.createNode(solver, name=':' + solver)
        root = _long(cmds.createNode('transform', name=':' + name + '_Rig'))
        system = _long(cmds.createNode('transform', name=':' + name + '_System', parent=root))
        cmds.setAttr(system + '.visibility', False)
        meta = cmds.createNode('network', name=':' + name + '_MixamoRigData')
        cmds.addAttr(meta, longName='ubikRigType', dataType='string')
        cmds.setAttr(meta + '.ubikRigType', 'mixamo-v1', type='string')
        world = _frame(side, up, forward, om.MVector())
        glob, _ = _control(name + '_Global_CTRL', 'four_arrow_circle', unit * 1.2, root, world, COLORS[''])
        _lock(glob, ['scale' + a for a in 'XYZ'])
        controls = {}  # bind joint -> FK/normal control

        def owner(joint):
            path = joint.rpartition('|')[0]
            while path and path not in controls:
                path = path.rpartition('|')[0]
            return controls.get(path, hips)

        hips, _ = _control(name + '_Hips_CTRL', 'circle', unit * 1.6, glob,
                           _frame(side, up, forward, _pos(sk['Hips'])), COLORS[''])
        _lock(hips, ['scale' + a for a in 'XYZ'])
        cmds.parentConstraint(hips, sk['Hips'], maintainOffset=True, name=':' + name + '_Hips_PC')
        controls[sk['Hips']] = hips
        result.controls += [glob, hips]
        # Spine/neck/head and shoulders: orient-constrained FK controls (Character.py 814-918).
        body = [k for k in SPINE if k in sk] + ['LeftShoulder', 'RightShoulder']
        for i, key in enumerate(body):
            joint = sk[key]
            child = next((sk[k] for k in body[i + 1:] if k in sk and sk[k].startswith(joint + '|')), None)
            if key.endswith('Shoulder'):
                child = sk[key.replace('Shoulder', 'Arm')]
            color = COLORS['Left' if key.startswith('Left') else 'Right' if key.startswith('Right') else '']
            style = 'circle' if key not in ('Head',) else 'sphere'
            ctrl, _ = _control(f'{name}_{key}_CTRL', style, unit * (.6 if 'Shoulder' in key else 1.0),
                               owner(joint), _joint_frame(joint), color, _bone_axis(joint, child))
            _lock(ctrl, [a + x for a in ('translate', 'scale') for x in 'XYZ'])
            cmds.orientConstraint(ctrl, joint, maintainOffset=True, name=f':{name}_{key}_OC')
            controls[joint] = ctrl; result.controls.append(ctrl)
        # Limbs: FK and IK duplicate chains blended onto the bind joints (Character.py 2940-3017).
        for s in ('Left', 'Right'):
            for limb, keys in (('Arm', ARM), ('Leg', LEG)):
                label = s + limb
                chain = [(s + k, sk[s + k]) for k in keys]
                parent_joint = sk[s + 'Shoulder'] if limb == 'Arm' else sk['Hips']
                group = _long(cmds.createNode('transform', name=f':{name}_{label}_System', parent=system))
                cmds.parentConstraint(parent_joint, group, maintainOffset=True)
                fk = _duplicate(chain, group, 'FK', name)
                ik_chain = chain + ([(s + 'Toe_End', sk[s + 'Toe_End'])] if limb == 'Leg' and s + 'Toe_End' in sk else [])
                ik = _duplicate(ik_chain, group, 'IK', name)
                color = COLORS[s]
                fk_controls = []
                parent = controls[parent_joint]
                for i, (key, joint) in enumerate(chain):
                    child = chain[i + 1][1] if i + 1 < len(chain) else None
                    ctrl, offset = _control(f'{name}_{key}_FK_CTRL', 'circle', unit * .5, parent,
                                            _joint_frame(joint), color, _bone_axis(joint, child))
                    _lock(ctrl, [a + x for a in ('translate', 'scale') for x in 'XYZ'])
                    cmds.orientConstraint(ctrl, fk[i], maintainOffset=True)
                    fk_controls.append(ctrl); parent = ctrl
                end = 2  # Hand / Foot
                points = [list(_pos(j)) for _, j in chain[:3]]
                fallback = list(-forward if limb == 'Arm' else forward)
                if limb == 'Arm':
                    ik_ctrl, ik_offset = _control(f'{name}_{s}Hand_IK_CTRL', 'cube', unit * .6, glob,
                                                  _joint_frame(chain[end][1]), color)
                    handle = _ik_handle(ik[0], ik[end], 'ikRPsolver', f'{name}_{label}_IKH', ik_ctrl)
                    cmds.orientConstraint(ik_ctrl, ik[end], maintainOffset=True)
                else:
                    ankle = _pos(chain[2][1]); ball = _pos(chain[3][1])
                    tip = _pos(sk[s + 'Toe_End']) if s + 'Toe_End' in sk else ball + forward * ((ball - ankle) * forward) * .5
                    ground = min(ankle.y, ball.y, tip.y)
                    flat = lambda v: om.MVector(v.x, ground, v.z)
                    ik_ctrl, ik_offset = _control(f'{name}_{s}Foot_IK_CTRL', 'square', unit * .5, glob,
                                                  _frame(side, up, forward, ankle), color)
                    attrs = {a: _add(ik_ctrl, a) for a in FOOT_ATTRS}
                    heel = _long(cmds.createNode('transform', name=f':{name}_{s}Heel_PIV', parent=ik_ctrl))
                    _place(heel, _frame(side, up, forward, flat(ankle)))
                    toe = _long(cmds.createNode('transform', name=f':{name}_{s}ToeTip_PIV', parent=heel))
                    _place(toe, _frame(side, up, forward, flat(tip)))
                    ball_piv = _long(cmds.createNode('transform', name=f':{name}_{s}Ball_PIV', parent=toe))
                    _place(ball_piv, _frame(side, up, forward, ball))
                    tap = _long(cmds.createNode('transform', name=f':{name}_{s}ToeTap_PIV', parent=toe))
                    _place(tap, _frame(side, up, forward, ball))
                    # FootRoll: positive lifts the heel around the ball, negative lifts the toes around the heel.
                    clamp = cmds.createNode('clamp', name=f':{name}_{s}FootRoll_CLP')
                    cmds.setAttr(clamp + '.maxR', 180); cmds.setAttr(clamp + '.minG', -180)
                    cmds.connectAttr(attrs['footRoll'], clamp + '.inputR'); cmds.connectAttr(attrs['footRoll'], clamp + '.inputG')
                    cmds.connectAttr(clamp + '.outputR', ball_piv + '.rotateX'); cmds.connectAttr(clamp + '.outputG', heel + '.rotateX')
                    for plug, target in (('heelPivot', heel + '.rotateY'), ('toeRoll', toe + '.rotateX'),
                                         ('toePivot', toe + '.rotateY'), ('ballPivot', ball_piv + '.rotateY'),
                                         ('toeTap', tap + '.rotateX'), ('toeSide', tap + '.rotateY')):
                        cmds.connectAttr(attrs[plug], target)
                    handle = _ik_handle(ik[0], ik[2], 'ikRPsolver', f'{name}_{label}_IKH', ball_piv)
                    _ik_handle(ik[2], ik[3], 'ikSCsolver', f'{name}_{s}Ball_IKH', ball_piv)
                    if len(ik) > 4:
                        _ik_handle(ik[3], ik[4], 'ikSCsolver', f'{name}_{s}Toe_IKH', tap)
                    else:
                        cmds.orientConstraint(tap, ik[3], maintainOffset=True)
                pole, pole_offset = _control(f'{name}_{label}_Pole_CTRL', 'diamond', unit * .25, glob,
                                             _frame(side, up, forward, om.MVector(*pole_position(points, fallback=fallback))), color)
                _lock(pole, [a + x for a in ('rotate', 'scale') for x in 'XYZ'])
                cmds.poleVectorConstraint(pole, handle)
                _lock(ik_ctrl, ['scale' + a for a in 'XYZ'])
                # Switch control beside the bind end joint.
                end_joint = chain[end][1]
                out = side * (1 if s == 'Left' else -1)
                settings, settings_offset = _control(f'{name}_{label}_Settings_CTRL', 'cross', unit * .15, glob,
                                                     _frame(side, forward, -up, _pos(end_joint) + out * unit * .6), color)
                cmds.parentConstraint(end_joint, settings_offset, maintainOffset=True)
                _lock(settings, [a + x for a in ('translate', 'rotate', 'scale') for x in 'XYZ'])
                switch = _add(settings, 'ikfk', 1.0 if (arm_mode if limb == 'Arm' else leg_mode) == 'ik' else 0.0, 0, 1)
                for i, (key, joint) in enumerate(chain):
                    _constraint_mix(fk[i], ik[i], joint, switch, f':{name}_{key}_Blend')
                reverse = cmds.createNode('reverse', name=f':{name}_{label}_FKVis')
                cmds.connectAttr(switch, reverse + '.inputX')
                cmds.connectAttr(reverse + '.outputX', _long(cmds.listRelatives(fk_controls[0], parent=True, fullPath=True)[0]) + '.visibility')
                for node in (ik_offset, pole_offset):
                    cmds.connectAttr(switch, node + '.visibility')
                _message(meta, label + 'Fk', fk); _message(meta, label + 'Ik', ik[:len(chain)])
                _message(meta, label + 'FkCtrl', fk_controls); _message(meta, label + 'IkCtrl', [ik_ctrl, pole])
                _message(meta, label + 'Settings', [settings])
                for node in fk_controls + [ik_ctrl, pole, settings]:
                    _tag(node, meta, label)
                controls[end_joint] = fk_controls[end]
                result.controls += fk_controls + [ik_ctrl, pole, settings]
            # Fingers follow the bind hand in both modes (Character.py 1098-1190).
            finger_keys = [s + k for k in FINGERS if s + k in sk]
            if finger_keys:
                hand = sk[s + 'Hand']
                group = _long(cmds.createNode('transform', name=f':{name}_{s}Fingers', parent=glob))
                cmds.parentConstraint(hand, group, maintainOffset=False)
                finger_controls = {}
                for key in finger_keys:
                    joint = sk[key]
                    parent = joint.rpartition('|')[0]
                    children = cmds.listRelatives(joint, children=True, type='joint', fullPath=True) or []
                    ctrl, _ = _control(f'{name}_{key}_CTRL', 'circle', unit * .1, finger_controls.get(parent, group),
                                       _joint_frame(joint), COLORS[s], _bone_axis(joint, children[0] if children else None))
                    _lock(ctrl, [a + x for a in ('translate', 'scale') for x in 'XYZ'])
                    cmds.orientConstraint(ctrl, joint, maintainOffset=True)
                    finger_controls[joint] = ctrl; result.controls.append(ctrl)
        _tag(sk['Hips'], meta)
        _message(meta, 'controls', result.controls)
        result.changed = result.controls[:]
        result.details = {'prefix': prefix, 'joints': len(sk), 'controls': len(result.controls), 'meta': _long(meta)}
        cmds.select(glob)
    result.message = f'已为 {prefix}Hips 创建 Mixamo 控制绑定：{len(result.controls)} 个控制器。'
    return result


# ------------------------------------------------------------------ IK/FK matching
def _set_world(node, matrix, translate):
    cmds = commands(); om = _om()
    local = om.MTransformationMatrix(matrix * om.MMatrix(cmds.getAttr(node + '.parentInverseMatrix[0]')))
    euler = local.rotation().reorder(cmds.getAttr(node + '.rotateOrder'))
    values = {'rotate' + a: math.degrees(v) for a, v in zip('XYZ', (euler.x, euler.y, euler.z))}
    if translate:
        values.update({'translate' + a: v for a, v in zip('XYZ', local.translation(om.MSpace.kTransform))})
    for attr, value in values.items():
        cmds.setAttr(node + '.' + attr, value)
    return list(values)


def match_ikfk(target='auto', set_key=False, nodes=None):
    """Snap the inactive chain's controls to the active pose, then flip the limb's ikfk attribute."""
    cmds = commands(); om = _om()
    if target not in ('auto', 'fk', 'ik'):
        raise ValueError('目标应为自动切换、FK 或 IK。')
    limbs = []
    for node in resolve_nodes(nodes):
        if cmds.attributeQuery('ubikMixamoLimb', node=node, exists=True):
            metas = cmds.listConnections(node + '.ubikMixamoRig', source=True, destination=False) or []
            if len(metas) == 1:
                limbs.append((_long(metas[0]), cmds.getAttr(node + '.ubikMixamoLimb')))
    limbs = list(dict.fromkeys(limbs))
    if not limbs:
        raise ValueError('请选择 Mixamo 绑定中手臂或腿的控制器（FK、IK、极向量或切换控制器）。')
    plans = []
    for meta, limb in limbs:
        settings = role_nodes(meta, limb + 'Settings')[0]
        to = target if target != 'auto' else ('fk' if cmds.getAttr(settings + '.ikfk') >= .5 else 'ik')
        fk, ik = role_nodes(meta, limb + 'Fk'), role_nodes(meta, limb + 'Ik')
        fk_controls = role_nodes(meta, limb + 'FkCtrl'); ik_ctrl, pole = role_nodes(meta, limb + 'IkCtrl')
        moved = fk_controls if to == 'fk' else [ik_ctrl, pole]
        for node in moved + [settings]:
            reason = node_edit_reason(node)
            if reason:
                raise ValueError(f'{_leaf(node)}：{reason}')
        if cmds.getAttr(settings + '.ikfk', lock=True):
            raise ValueError(f'{_leaf(settings)}.ikfk 已锁定。')
        plans.append((limb, settings, to, fk, ik, fk_controls, ik_ctrl, pole))
    result = MixamoResult()
    with atomic_undo_group('匹配 Mixamo IK/FK'):
        for limb, settings, to, fk, ik, fk_controls, ik_ctrl, pole in plans:
            keyed = []
            if to == 'fk':
                offsets = [_world(j) * _world(c).inverse() for j, c in zip(fk, fk_controls)]
                for ctrl, offset, joint in zip(fk_controls, offsets, ik):
                    keyed += [(ctrl, a) for a in _set_world(ctrl, offset.inverse() * _world(joint), False)]
            else:
                for attr in FOOT_ATTRS:
                    if cmds.attributeQuery(attr, node=ik_ctrl, exists=True):
                        cmds.setAttr(ik_ctrl + '.' + attr, 0); keyed.append((ik_ctrl, attr))
                relation = _world(ik_ctrl) * _world(ik[2]).inverse()
                keyed += [(ik_ctrl, a) for a in _set_world(ik_ctrl, relation * _world(fk[2]), True)]
                points = [list(_pos(j)) for j in fk[:3]]
                current = (_pos(pole) - _pos(ik[1])).length()
                cmds.xform(pole, worldSpace=True, translation=pole_position(points, distance=current or None))
                keyed += [(pole, 'translate' + a) for a in 'XYZ']
            cmds.setAttr(settings + '.ikfk', 1.0 if to == 'ik' else 0.0); keyed.append((settings, 'ikfk'))
            if set_key:
                for node, attr in keyed:
                    cmds.setKeyframe(node, attribute=attr)
            result.changed.append(settings)
            result.details[limb] = to
    result.message = '已匹配并切换：' + '，'.join(f'{k} → {v.upper()}' for k, v in result.details.items())
    return result
