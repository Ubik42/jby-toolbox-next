"""Crane camera rig rebuilt from the structure of camRig.ma (神级真实摄像机.py).

The source script (11 lines) only imports MST_DATA's camRig.ma under namespace Cam_0001. The asset is in
the package at resource/scripts/camRig.ma (Maya 2018 ASCII, author field empty, no license). It is not
imported here; the hierarchy below follows its control chain (L171-1006: whole_move -> cam_pan -> cam_up ->
arm_roll_hor -> arm_roll_ver -> arm_roll_zoom -> zoom -> tip_fix), the aim target (L1739-1760),
the lens attributes on control_crv (L181-212, L1765-1769) and the noise shake expression (L1452, L1879-1885).
Batch 028 adds the bendable dolly track (bend deformer on a NURBS strip + pointOnSurfaceInfo, L1135-1172,
L1374-1378, L1453-1574, L1972-2041) and the display joint chain (L1036-1135, L1904-1945).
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


def _track(name, main, pan_zero, length, arc):
    """Bendable dolly track (camRig.ma L1135-1172, L1374-1378, L1453-1574, L1972-2041).

    A NURBS strip of unit length is bent by a bend deformer (curvature = trackArc degrees; 180 closes a full
    circle) inside a group scaled by trackLength. pointOnSurfaceInfo at u = trackPosition / trackLength + 0.5
    drives a pin; an aimConstraint fed with the surface normal and tangent orients the pin (same trick as the
    original pan_circle_aim) and the pan zero group is parent-constrained to the pin."""
    cmds = commands()
    for attr, value, low, high in (('trackPosition', 0., None, None), ('trackLength', length, .001, None),
                                   ('trackArc', arc, -180., 180.)):
        flags = {'minValue': low} if low is not None else {}
        if high is not None:
            flags['maxValue'] = high
        cmds.addAttr(main, longName=attr, attributeType='double', defaultValue=value, keyable=True, **flags)
    group = cmds.group(empty=True, parent=main, name=':' + name + '_track')
    for axis in 'XYZ':
        cmds.connectAttr(main + '.trackLength', group + '.scale' + axis)
    strip = cmds.nurbsPlane(axis=(0, 1, 0), width=1, lengthRatio=.02, patchesU=48, patchesV=1, degree=3,
                            constructionHistory=False, name=':' + name + '_trackSurface')[0]
    strip = cmds.parent(strip, group, relative=True)[0]
    bend, handle = cmds.nonLinear(strip, type='bend', lowBound=-1, highBound=1, curvature=0,
                                  name=':' + name + '_trackBend')
    handle = cmds.parent(handle, group, relative=True)[0]
    cmds.setAttr(handle + '.rotate', 0, 90, 90)        # handle Y along the strip, bending towards -Z
    cmds.setAttr(handle + '.scale', .5, .5, .5)
    cmds.setAttr(handle + '.visibility', False)
    to_rad = cmds.createNode('unitConversion', name=':' + name + '_trackArcRad')
    cmds.setAttr(to_rad + '.conversionFactor', 0.017453292519943295)
    cmds.connectAttr(main + '.trackArc', to_rad + '.input')
    cmds.connectAttr(to_rad + '.output', bend + '.curvature')
    shape = cmds.listRelatives(strip, shapes=True, fullPath=True, noIntermediate=True)[0]
    info = cmds.createNode('pointOnSurfaceInfo', name=':' + name + '_trackPoint')
    cmds.connectAttr(shape + '.local', info + '.inputSurface')
    cmds.setAttr(info + '.turnOnPercentage', True)
    cmds.setAttr(info + '.parameterV', .5)
    ratio = cmds.createNode('multiplyDivide', name=':' + name + '_trackRatio')
    cmds.setAttr(ratio + '.operation', 2)
    cmds.connectAttr(main + '.trackPosition', ratio + '.input1X')
    cmds.connectAttr(main + '.trackLength', ratio + '.input2X')
    offset = cmds.createNode('addDoubleLinear', name=':' + name + '_trackU')
    cmds.setAttr(offset + '.input2', .5)
    cmds.connectAttr(ratio + '.outputX', offset + '.input1')
    clamp = cmds.createNode('clamp', name=':' + name + '_trackClamp')
    cmds.setAttr(clamp + '.maxR', 1)
    cmds.connectAttr(offset + '.output', clamp + '.inputR')
    cmds.connectAttr(clamp + '.outputR', info + '.parameterU')
    pin = cmds.group(empty=True, parent=group, name=':' + name + '_trackPin')
    cmds.connectAttr(info + '.position', pin + '.translate')
    aim = cmds.createNode('aimConstraint', parent=pin, name=':' + name + '_trackAim')
    cmds.setAttr(aim + '.aimVector', 0, 1, 0)
    cmds.setAttr(aim + '.upVector', 1, 0, 0)
    cmds.setAttr(aim + '.worldUpType', 3)              # vector
    cmds.connectAttr(info + '.normalizedNormal', aim + '.target[0].targetTranslate')
    cmds.connectAttr(info + '.normalizedTangentU', aim + '.worldUpVector')
    cmds.connectAttr(aim + '.constraintRotate', pin + '.rotate')
    constraint = cmds.parentConstraint(pin, pan_zero, name=':' + name + '_trackConstraint')[0]
    cmds.setAttr(constraint + '.interpType', 2)
    # The pin carries the trackLength scale; the parent constraint passes only translate / rotate to the rig.
    return cmds.ls(group, long=True)[0], shape


def _arm_joints(name, rig, pan, lift, roll, tip, radius):
    """Display joint chain root -> arm -> tip (camRig.ma L1036-1135, L1904-1945): root follows the pan,
    the arm sits at the lift height and takes the arm roll orientation, the tip follows the camera head."""
    cmds = commands()
    cmds.select(clear=True)
    uuids = [cmds.ls(cmds.joint(name=':%s_jnt%s' % (name, part), radius=radius), uuid=True)[0]
             for part in ('Root', 'Arm', 'Tip')]
    cmds.parent(cmds.ls(uuids[0])[0], rig)
    root, arm, end = (cmds.ls(u, long=True)[0] for u in uuids)
    cmds.parentConstraint(pan, root, name=':' + name + '_jntRoot_parentConstraint')
    cmds.pointConstraint(lift, arm, name=':' + name + '_jntArm_pointConstraint')
    cmds.orientConstraint(roll, arm, name=':' + name + '_jntArm_orientConstraint')
    cmds.parentConstraint(tip, end, name=':' + name + '_jntTip_parentConstraint')
    return root


def crane_camera(name='crane', height=5., arm_length=10., focal_length=35., track=False, track_length=20.,
                 track_arc=0., joints=False, nodes=None):
    """Create a crane camera: pan, lift, arm swing/tilt/roll, dolly along the arm, aim target and shake.

    track: dolly track that can bend into a circle (main.trackPosition / trackLength / trackArc).
    joints: display joint chain following pan, arm and head; main.jointDisplay sets normal/template/reference."""
    cmds = commands()
    if not name or not name.replace('_', '').isalnum() or name[0].isdigit():
        raise ValueError('名称只能包含字母、数字和下划线，且不能以数字开头。')
    if cmds.objExists(name + '_rig'):
        raise ValueError('名称已被使用：' + name)
    if height < 0 or arm_length <= 0 or not 2.5 <= focal_length <= 3500:
        raise ValueError('高度不能为负，臂长应大于 0，焦距应在 2.5 到 3500 之间。')
    if track and (track_length <= 0 or not -180 <= track_arc <= 180):
        raise ValueError('轨道长度应大于 0，弯曲角度应在 -180 到 180 之间。')
    result = CameraResult()
    with atomic_undo_group('Crane camera'):
        rig = cmds.group(empty=True, name=':' + name + '_rig')
        main, _ = _control(name + '_main', arm_length * .6, rig, 17, 'square')
        for attr, value in (('tShake', 0), ('tSpeed', 1), ('rShake', 0), ('rSpeed', 1), ('focalLength', focal_length),
                            ('nearClip', .1), ('farClip', 100000)):
            cmds.addAttr(main, longName=attr, attributeType='double', defaultValue=value, keyable=True,
                         minValue=0)
        cmds.addAttr(main, longName='advancedControls', attributeType='bool', defaultValue=False, keyable=True)
        pan, pan_zero = _control(name + '_pan', arm_length * .4, main, 13)                # cam_pan: ry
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
        display = []
        if track or joints:     # control_crv.jointDisplay: normal / template / reference (camRig.ma L189, L1910, L1971)
            cmds.addAttr(main, longName='jointDisplay', attributeType='enum', enumName='normal:template:reference',
                         defaultValue=2, keyable=True)
        if track:
            _, strip = _track(name, main, pan_zero, float(track_length), float(track_arc))
            display.append(strip)
        if joints:
            display.append(_arm_joints(name, rig, pan, lift, roll, tip, arm_length * .05))
        for node in display:
            cmds.setAttr(node + '.overrideEnabled', True)
            cmds.connectAttr(main + '.jointDisplay', node + '.overrideDisplayType')
        result.changed = [cmds.ls(rig, long=True)[0], camera]
        result.details = ['平移 %s.ry；升降 %s.ty；摇臂 %s.ry / %s.rx / %s.rz；推拉 %s.tz；目标 %s'
                          % tuple(n.split('|')[-1] for n in (pan, lift, swing, tilt, roll, dolly, aim))]
        if track:
            result.details.append('轨道：%s.trackPosition 沿轨道移动，trackLength 轨道长度，trackArc 弯曲角度（180 为整圆）'
                                  % main.split('|')[-1])
        result.message = '已创建摇臂摄像机 %s。' % camera
    return result
