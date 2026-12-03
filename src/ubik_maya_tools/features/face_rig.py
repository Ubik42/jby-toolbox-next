"""Generic facial rig parts: jaw, curve-driven joint strips and eye aim (batch 033).

Source (read only, independently re-implemented): 萌芽神级表情插件 (MSTools/绑定/萌芽神级表情插件.py
imports MST_DATA/scripts/face: 17 Python 2 / pymel files, about 3600 lines, no author or licence
text). Its build is a guided joint face rig: the user marks edge loops (brow, lids, lips, nose) and
vertices (jaw, eyes, cheeks) as Selection* guides (selection.py), then build.py 13-34 runs jaw, lip,
nose, bulge, eye, cheek and brow builders. The generic parts are re-implemented here:
- jaw.py 128-179: jaw control whose translate X/Y turn the jaw (tx/len -> ry, -ty/len -> rx), with an
  upper-jaw group that follows only upward and a half yaw;
- selection.py 25-77 + lip.py/brow.py: an edge loop becomes a guide curve (closed loops split into
  upper and lower halves at the outer corners) with controls and joints riding on it;
- eye.py 409-489: eye joints aimed at per-eye targets under one shared aim control.
Lips with the 24 mouth shapes, eyelids, cheeks, tongue and teeth are in face_parts.py (batch 037). The preset
weight tables in face/weights/*.json fit only the original's generated planes and are not migrated
(see docs/batches/033-mixamo-retopo.md and 037-face-rig-gaps.md).
"""
from dataclasses import dataclass, field
import math

from ..host.scene import OperationResult, atomic_undo_group, commands, node_edit_reason, resolve_nodes
from .deformer_rigs import create_curve_cv_controls
from .joints import name_value, positive
from .mixamo_rig import _control, _frame, _lock, _long, _om, _pos


@dataclass
class FaceRigResult(OperationResult):
    controls: list = field(default_factory=list)
    joints: list = field(default_factory=list)
    details: dict = field(default_factory=dict)
    message: str = ''


def _free_name(name):
    if commands().objExists(':' + name):
        raise ValueError(f'已存在名为 {name} 的节点，请更换前缀。')


def _pick_transforms(nodes, count, message):
    cmds = commands()
    items = [n for n in resolve_nodes(nodes) if cmds.objectType(n, isAType='transform')]
    if len(items) != count:
        raise ValueError(message)
    return items


def _scaled(plug, factor, name):
    cmds = commands()
    node = cmds.createNode('multDoubleLinear', name=':' + name)
    cmds.connectAttr(plug, node + '.input1'); cmds.setAttr(node + '.input2', factor)
    return node + '.output'


def create_jaw_rig(pivot='', tip='', size=1.0, prefix='Jaw', nodes=None):
    """Select the jaw pivot then the chin point (locators or joints)."""
    cmds = commands(); om = _om()
    name_value(prefix); positive(size, '控制器大小比例')
    if not (pivot and tip):
        picked = _pick_transforms(nodes, 2, '请按顺序选择下颌转轴点和下巴点（定位器或关节）。')
        pivot, tip = pivot or picked[0], tip or picked[1]
    pivot, tip = (_pick_transforms([n], 1, f'节点不存在：{n}')[0] for n in (pivot, tip))
    _free_name(prefix + '_Rig')
    start, end = _pos(pivot), _pos(tip)
    length = (end - start).length()
    direction = om.MVector(0, end.y - start.y, end.z - start.z)
    if length < 1e-6 or direction.length() < 1e-6:
        raise ValueError('下巴点应位于转轴点的前方或下方，不能与转轴重合。')
    z = direction.normal(); x = om.MVector(1, 0, 0); y = (z ^ x).normal()
    factor = 180 / math.pi / length
    result = FaceRigResult()
    with atomic_undo_group('创建下颌绑定'):
        root = _long(cmds.createNode('transform', name=':' + prefix + '_Rig'))
        offset = _long(cmds.createNode('transform', name=':' + prefix + '_Offset', parent=root))
        cmds.xform(offset, worldSpace=True, matrix=_frame(x, y, z, start))
        # Translate axes follow the offset (X side, Y up, Z toward the chin); the square faces forward.
        ctrl, _ = _control(prefix + '_CTRL', 'square', length * .2 * size, root, _frame(x, y, z, end), 17, om.MVector(0, 0, 1))
        _lock(ctrl, ['rotateX', 'rotateY'] + ['scale' + a for a in 'XYZ'])
        parent = _long(cmds.createNode('transform', name=':' + prefix + '_Parent', parent=offset))
        cmds.setAttr(parent + '.rotateOrder', 2)
        cmds.connectAttr(_scaled(ctrl + '.translateX', factor, prefix + '_Yaw'), parent + '.rotateY')
        cmds.connectAttr(_scaled(ctrl + '.translateY', -factor, prefix + '_Open'), parent + '.rotateX')
        cmds.connectAttr(ctrl + '.rotateZ', parent + '.rotateZ'); cmds.connectAttr(ctrl + '.translateZ', parent + '.translateZ')
        upper = _long(cmds.createNode('transform', name=':' + prefix + 'Up_Parent', parent=offset))
        cmds.setAttr(upper + '.rotateOrder', 2)
        cmds.connectAttr(parent + '.rotateX', upper + '.rotateX')
        cmds.transformLimits(upper, rotationX=(-45, 0), enableRotationX=(False, True))
        cmds.connectAttr(_scaled(ctrl + '.translateX', factor * .5, prefix + 'Up_Yaw'), upper + '.rotateY')
        joints = _long(cmds.createNode('transform', name=':' + prefix + '_Joints', parent=root))
        for driver, label in ((parent, prefix + '_JNT'), (upper, prefix + 'Up_JNT')):
            joint = _long(cmds.createNode('joint', name=':' + label, parent=joints))
            cmds.xform(joint, worldSpace=True, translation=list(start))
            cmds.setAttr(joint + '.radius', length * .05)
            cmds.parentConstraint(driver, joint, maintainOffset=True)
            result.joints.append(_long(joint))
        result.controls.append(ctrl)
        result.changed = [ctrl]
        result.details = {'length': length}
        cmds.select(ctrl)
    result.message = f'已创建下颌控制器 {prefix}_CTRL 与 2 个关节。'
    return result


def _guide_curves(nodes, cmds):
    """Edges -> linear curve; a closed loop is split into upper and lower halves (selection.py 46-68)."""
    om = _om()
    items = cmds.ls(nodes if nodes is not None else cmds.ls(selection=True), flatten=True, long=True) or []
    edges = [i for i in items if '.e[' in i]
    if edges:
        meshes = {e.split('.')[0] for e in edges}
        if len(meshes) != 1:
            raise ValueError('请只在一个模型上选择边。')
        cmds.select(edges, replace=True)
        curve = cmds.polyToCurve(form=2, degree=1, constructionHistory=False)[0]
        curves = [_long(curve)]
    else:
        sources = [n for n in resolve_nodes(nodes)
                   if cmds.listRelatives(n, shapes=True, type='nurbsCurve', noIntermediate=True)]
        if not sources:
            raise ValueError('请选择模型上的一段边线或一个环形边，或者选择曲线。')
        curves = [_long(cmds.duplicate(n)[0]) for n in sources]
    result = []
    for curve in curves:
        shape = cmds.listRelatives(curve, shapes=True, fullPath=True)[0]
        if cmds.getAttr(shape + '.form') == 0:
            result.append((curve, ''))
            continue
        cvs = [om.MVector(*cmds.pointPosition(c, world=True)) for c in cmds.ls(shape + '.cv[*]', flatten=True)]
        count = cmds.getAttr(shape + '.spans')
        cvs = cvs[:count]
        low = min(range(count), key=lambda i: cvs[i].x); high = max(range(count), key=lambda i: cvs[i].x)
        if low == high:
            raise ValueError('环形边的左右端点重合，无法分为上下两段。')
        # selection.py 46-68: walk the loop from the leftmost to the rightmost point and back. Building the halves
        # from the point list also works when the loop's seam is not at either end (detachCurve gave three pieces).
        loop = cvs[low:] + cvs[:low]
        split = (high - low) % count
        halves = [loop[:split + 1], loop[split:] + loop[:1]]
        cmds.delete(curve)
        pieces = [_long(cmds.curve(degree=1, point=[tuple(p) for p in half])) for half in halves]
        mid = lambda p: sum(cmds.pointPosition(c, world=True)[1] for c in cmds.ls(p + '.cv[*]', flatten=True)) / len(cmds.ls(p + '.cv[*]', flatten=True))
        pieces.sort(key=mid, reverse=True)
        result += list(zip(pieces, ('Up', 'Dn')))
    for curve, _ in result:
        shape = cmds.listRelatives(curve, shapes=True, fullPath=True)[0]
        first = cmds.pointPosition(shape + '.cv[0]', world=True)[0]
        last = cmds.pointPosition(shape + '.cv[%d]' % (len(cmds.ls(shape + '.cv[*]', flatten=True)) - 1), world=True)[0]
        if first > last:  # selection.py 70-73: curves run from -X to +X
            cmds.reverseCurve(curve, constructionHistory=False, replaceOriginal=True)
    return result


def create_curve_joints(joint_count=7, control_count=5, size=1.0, prefix='lip', nodes=None):
    """Turn an edge line (or closed loop) into control curves with joints sliding along them."""
    cmds = commands()
    name_value(prefix); positive(size, '控制器大小比例')
    for value, label, low in ((joint_count, '关节数量', 2), (control_count, '控制器数量', 2)):
        if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= 200:
            raise ValueError(f'{label}应为 {low} 到 200 的整数。')
    _free_name(prefix + '_FaceCurves')
    result = FaceRigResult()
    with atomic_undo_group('创建面部曲线关节'):
        guides = _guide_curves(nodes, cmds)
        root = _long(cmds.createNode('transform', name=':' + prefix + '_FaceCurves'))
        degree = min(3, control_count - 1)
        for curve, side in guides:
            label = prefix + side
            cmds.rebuildCurve(curve, constructionHistory=False, replaceOriginal=True, rebuildType=0, endKnots=1,
                              keepRange=0, keepControlPoints=False, keepEndPoints=True, spans=control_count - degree,
                              degree=degree)
            curve = _long(cmds.rename(curve, label + '_CRV'))
            curve = _long(cmds.parent(curve, root)[0])
            rig = create_curve_cv_controls(control_size=size, prefix=label, nodes=[curve])
            control_ids = cmds.ls(rig.controls, uuid=True)
            for group in rig.groups:
                if cmds.objExists(group) and not group.startswith(root):
                    cmds.parent(group, root)
            curve = _long(cmds.ls(label + '_CRV', long=True)[0])
            shape = cmds.listRelatives(curve, shapes=True, noIntermediate=True, fullPath=True)[0]
            joints = _long(cmds.createNode('transform', name=':' + label + '_Joints', parent=root))
            length = cmds.arclen(curve)
            for i in range(joint_count):
                info = cmds.createNode('pointOnCurveInfo', name=f':{label}{i + 1:02d}_POCI')
                cmds.connectAttr(shape + '.worldSpace[0]', info + '.inputCurve')
                cmds.setAttr(info + '.turnOnPercentage', True)
                cmds.setAttr(info + '.parameter', i / (joint_count - 1))
                joint = cmds.createNode('joint', name=f':{label}{i + 1:02d}_JNT', parent=joints)
                cmds.connectAttr(info + '.position', joint + '.translate')
                cmds.setAttr(joint + '.radius', length / joint_count * .25)
                result.joints.append(_long(joint))
            result.controls += [cmds.ls(u, long=True)[0] for u in control_ids]
            result.details[label] = {'controls': len(rig.controls), 'joints': joint_count}
        cmds.setAttr(root + '.inheritsTransform', False)
        result.changed = result.controls[:]
        cmds.select(result.controls)
    result.message = f'已创建 {len(guides)} 条面部曲线：{len(result.controls)} 个控制器，{len(result.joints)} 个关节。'
    return result


def create_eye_aim(distance=5.0, size=1.0, prefix='Eye', constrain=True, nodes=None):
    """Select eyeballs (meshes or transforms). Joints at their centres aim at controls in front (+Z)."""
    cmds = commands(); om = _om()
    name_value(prefix); positive(size, '控制器大小比例'); positive(distance, '瞄准距离')
    eyes = [n for n in resolve_nodes(nodes) if cmds.objectType(n, isAType='transform')]
    if not eyes:
        raise ValueError('请选择眼球模型或表示眼球中心的变换节点。')
    _free_name(prefix + '_Rig')
    plans = []
    for eye in eyes:
        if cmds.listRelatives(eye, shapes=True, type='mesh', noIntermediate=True):
            box = cmds.exactWorldBoundingBox(eye)
            center = om.MVector(*[(box[i] + box[i + 3]) * .5 for i in range(3)])
            radius = max(box[3] - box[0], box[4] - box[1], box[5] - box[2]) * .5
        else:
            center, radius = _pos(eye), 1.0
        if constrain:
            reason = node_edit_reason(eye)
            for plug in [eye + '.' + a + x for a in ('translate', 'rotate') for x in 'XYZ']:
                if cmds.getAttr(plug, lock=True) or cmds.listConnections(plug, source=True, destination=False):
                    reason = reason or f'{plug} 已锁定或已有输入连接。'
            if reason:
                raise ValueError(f'{eye.rsplit("|", 1)[-1]}：{reason}（可关闭“约束眼球”选项）')
        side = 'L' if center.x > 1e-4 else 'R' if center.x < -1e-4 else 'C'
        plans.append((eye, center, radius, side))
    sides = [p[3] for p in plans]
    plans = [(e, c, r, s if sides.count(s) == 1 else f'{s}{i + 1}') for i, (e, c, r, s) in enumerate(plans)]
    x, y, z = om.MVector(1, 0, 0), om.MVector(0, 1, 0), om.MVector(0, 0, 1)
    reach = max(p[2] for p in plans) * 2 * distance
    middle = sum((p[1] for p in plans), om.MVector()) / len(plans)
    width = max(p[1].x for p in plans) - min(p[1].x for p in plans) + max(p[2] for p in plans) * 2
    result = FaceRigResult()
    with atomic_undo_group('创建眼球瞄准绑定'):
        root = _long(cmds.createNode('transform', name=':' + prefix + '_Rig'))
        joints = _long(cmds.createNode('transform', name=':' + prefix + '_Joints', parent=root))
        master, _ = _control(prefix + '_Aim_CTRL', 'square', 1, root, _frame(x, y, z, middle + z * reach), 17, z)
        for cv in cmds.ls(master + '.cv[*]', flatten=True):
            p = cmds.xform(cv, query=True, objectSpace=True, translation=True)
            cmds.xform(cv, objectSpace=True, translation=(p[0] * width * .6 * size, p[1] * max(q[2] for q in plans) * 1.5 * size, p[2]))
        _lock(master, ['scale' + a for a in 'XYZ'])
        result.controls.append(master)
        for eye, center, radius, side in plans:
            ctrl, _ = _control(f'{prefix}_{side}_Aim_CTRL', 'circle', radius * .5 * size, master,
                               _frame(x, y, z, center + z * reach), 13 if side.startswith('R') else 6, z)
            _lock(ctrl, [a + c for a in ('rotate', 'scale') for c in 'XYZ'])
            joint = _long(cmds.createNode('joint', name=f':{prefix}_{side}_JNT', parent=joints))
            cmds.xform(joint, worldSpace=True, translation=list(center))
            cmds.setAttr(joint + '.radius', radius * .5)
            cmds.aimConstraint(ctrl, joint, maintainOffset=False, aimVector=(0, 0, 1), upVector=(0, 1, 0),
                               worldUpType='vector', worldUpVector=(0, 1, 0))
            if constrain:
                cmds.parentConstraint(joint, eye, maintainOffset=True)
            result.controls.append(ctrl); result.joints.append(joint)
        result.changed = result.controls[:]
        cmds.select(master)
    result.message = f'已创建 {len(plans)} 个眼球关节和瞄准控制器。'
    return result
