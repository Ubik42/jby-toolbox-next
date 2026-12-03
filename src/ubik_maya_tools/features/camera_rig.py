"""Crane camera rig rebuilt from the structure of camRig.ma (神级真实摄像机.py).

The source script (11 lines) only imports MST_DATA's camRig.ma under namespace Cam_0001. The asset is in
the package at resource/scripts/camRig.ma (Maya 2018 ASCII, author field empty, no license). It is not
imported here; the hierarchy below follows its control chain (L171-1006: whole_move -> cam_pan -> cam_up ->
arm_roll_hor -> arm_roll_ver -> arm_roll_zoom -> zoom -> tip_fix), the aim target (L1739-1760),
the lens attributes on control_crv (L181-212, L1765-1769) and the noise shake expression (L1452, L1879-1885).
"""
from dataclasses import dataclass, field

from ..host.scene import atomic_undo_group, commands


@dataclass
class CameraResult:
    changed: list = field(default_factory=list)
    details: list = field(default_factory=list)
    message: str = ''


def _control(name, radius, parent, color, shape='circle', normal=(0, 1, 0)):
    cmds = commands()
    if shape == 'circle':
        node = cmds.circle(normal=normal, radius=radius, constructionHistory=False, name=':' + name)[0]
    else:
        r = radius
        node = cmds.curve(degree=1, name=':' + name, point=[(-r, 0, -r), (r, 0, -r), (r, 0, r), (-r, 0, r), (-r, 0, -r)])
    shape_node = cmds.listRelatives(node, shapes=True, fullPath=True)[0]
    cmds.setAttr(shape_node + '.overrideEnabled', True)
    cmds.setAttr(shape_node + '.overrideColor', color)
    zero = cmds.group(empty=True, name=':' + name + '_zero')
    if parent:
        zero = cmds.parent(zero, parent)[0]
    node = cmds.parent(node, zero)[0]
    return cmds.ls(node, long=True)[0], cmds.ls(zero, long=True)[0]


def _lock(node, attrs):
    cmds = commands()
    for attr in attrs:
        cmds.setAttr(node + '.' + attr, lock=True, keyable=False, channelBox=False)


def crane_camera(name='crane', height=5., arm_length=10., focal_length=35., nodes=None):
    """Create a crane camera: pan, lift, arm swing/tilt/roll, dolly along the arm, aim target and shake."""
    cmds = commands()
    if not name or not name.replace('_', '').isalnum() or name[0].isdigit():
        raise ValueError('名称只能包含字母、数字和下划线，且不能以数字开头。')
    if cmds.objExists(name + '_rig'):
        raise ValueError('名称已被使用：' + name)
    if height < 0 or arm_length <= 0 or not 2.5 <= focal_length <= 3500:
        raise ValueError('高度不能为负，臂长应大于 0，焦距应在 2.5 到 3500 之间。')
    result = CameraResult()
    with atomic_undo_group('Crane camera'):
        rig = cmds.group(empty=True, name=':' + name + '_rig')
        main, _ = _control(name + '_main', arm_length * .6, rig, 17, 'square')
        for attr, value in (('tShake', 0), ('tSpeed', 1), ('rShake', 0), ('rSpeed', 1), ('focalLength', focal_length),
                            ('nearClip', .1), ('farClip', 100000)):
            cmds.addAttr(main, longName=attr, attributeType='double', defaultValue=value, keyable=True,
                         minValue=0)
        cmds.addAttr(main, longName='advancedControls', attributeType='bool', defaultValue=False, keyable=True)
        pan, _ = _control(name + '_pan', arm_length * .4, main, 13)                       # cam_pan: ry
        lift, lift_zero = _control(name + '_lift', arm_length * .2, pan, 14, 'square')    # cam_up: ty
        cmds.setAttr(lift_zero + '.translateY', height)
        swing, _ = _control(name + '_armSwing', arm_length * .15, lift, 6)               # arm_roll_hor: ry
        tilt, _ = _control(name + '_armTilt', arm_length * .15, swing, 6, normal=(1, 0, 0))  # arm_roll_ver: rx
        roll, _ = _control(name + '_armRoll', arm_length * .12, tilt, 6, normal=(0, 0, 1))   # arm_roll_zoom: rz
        dolly, dolly_zero = _control(name + '_dolly', arm_length * .1, roll, 17, normal=(0, 0, 1))  # zoom: tz
        cmds.setAttr(dolly_zero + '.translateZ', arm_length)
        tip, tip_zero = _control(name + '_tip', arm_length * .08, dolly, 22, normal=(0, 0, 1))      # tip_fix
        aim_grp = cmds.group(empty=True, parent=tip, name=':' + name + '_aimGrp')
        shake = cmds.group(empty=True, parent=aim_grp, name=':' + name + '_shake')
        camera, camera_shape = cmds.camera(focalLength=focal_length, name=':' + name + '_camera')
        camera = cmds.ls(cmds.parent(camera, shake, relative=True)[0], long=True)[0]
        camera_shape = cmds.listRelatives(camera, shapes=True, fullPath=True)[0]
        for src, dst in (('focalLength', 'focalLength'), ('nearClip', 'nearClipPlane'), ('farClip', 'farClipPlane')):
            cmds.connectAttr(main + '.' + src, camera_shape + '.' + dst)
        aim, _ = _control(name + '_aim', arm_length * .1, main, 18)
        cmds.xform(cmds.listRelatives(aim, parent=True, fullPath=True)[0], translation=(0, height, arm_length * 2))
        cmds.aimConstraint(aim, aim_grp, aimVector=(0, 0, -1), upVector=(0, 1, 0), worldUpType='objectrotation',
                           worldUpObject=tip, worldUpVector=(0, 1, 0))
        # Shake: smooth noise on translate and rotate of the shake group (camRig cam_shake_expression).
        lines = ['%s.translate%s = %s.tShake * 0.002 * noise(%s.tSpeed * 0.5 * (time + %d));'
                 % (shake, a, main, main, o) for a, o in (('X', 0), ('Y', 3))]
        lines += ['%s.rotate%s = %s.rShake * 0.005 * noise(%s.rSpeed * 0.5 * (time + %d));'
                  % (shake, a, main, main, o) for a, o in (('X', 11), ('Y', 5), ('Z', 1))]
        cmds.expression(string='\n'.join(lines), name=':' + name + '_shakeExp')
        for node in (lift, swing, tilt, roll, tip):          # advanceMode hides the detail controls (L1771-1775)
            cmds.connectAttr(main + '.advancedControls', cmds.listRelatives(node, shapes=True, fullPath=True)[0] + '.visibility')
        _lock(pan, ('tx', 'ty', 'tz', 'rx', 'rz', 'sx', 'sy', 'sz'))
        _lock(lift, ('tx', 'tz', 'rx', 'ry', 'rz', 'sx', 'sy', 'sz'))
        _lock(swing, ('tx', 'ty', 'tz', 'rx', 'rz', 'sx', 'sy', 'sz'))
        _lock(tilt, ('tx', 'ty', 'tz', 'ry', 'rz', 'sx', 'sy', 'sz'))
        _lock(roll, ('tx', 'ty', 'tz', 'rx', 'ry', 'sx', 'sy', 'sz'))
        _lock(dolly, ('tx', 'ty', 'rx', 'ry', 'rz', 'sx', 'sy', 'sz'))
        _lock(tip, ('sx', 'sy', 'sz'))
        result.changed = [cmds.ls(rig, long=True)[0], camera]
        result.details = ['平移 %s.ry；升降 %s.ty；摇臂 %s.ry / %s.rx / %s.rz；推拉 %s.tz；目标 %s'
                          % tuple(n.split('|')[-1] for n in (pan, lift, swing, tilt, roll, dolly, aim))]
        result.message = '已创建摇臂摄像机 %s。' % camera
    return result
