"""Vehicle wheel, path, steering, ground and body rigs.

Independent implementation after the Animate8 vehicle tool
(animate8/绑定/汽车载具工具.mel, 老船@动画吧, no open licence). The original
builds one fixed-name template; this module configures user hierarchies step
by step. Line numbers in comments refer to that MEL file.
"""
import math
from dataclasses import dataclass, field

from ..host.scene import commands, resolve_nodes, atomic_undo_group
from .controller_library import _long, _uid, _byid, _editable
from .joints import name_value, positive

AXES = 'XYZ'


@dataclass
class VehicleResult:
    changed: list = field(default_factory=list)
    details: list = field(default_factory=list)
    skipped: dict = field(default_factory=dict)
    message: str = ''


def _leaf(node):
    return node.rsplit('|', 1)[-1].rsplit(':', 1)[-1]


def _parent(node):
    return (commands().listRelatives(node, parent=True, fullPath=True) or [''])[0]


def _transform(node):
    if commands().nodeType(node) not in ('transform', 'joint'):
        raise ValueError('请选择变换节点或关节：' + node)
    return node


def _axis(value, label='轴向'):
    if value not in AXES:
        raise ValueError(label + '应为 X、Y 或 Z。')
    return value


def _vector(axis):
    return [1. if a == axis else 0. for a in AXES]


def _size(node):
    box = commands().exactWorldBoundingBox(node, calculateExactly=True)
    return max(box[3]-box[0], box[4]-box[1], box[5]-box[2])


def _free(node, attrs):
    _editable(node, attrs)


def _attr(node, name, kind='double', **flags):
    commands().addAttr(node, longName=name, attributeType=kind, **flags)
    return node+'.'+name


def _no_attr(node, name, label):
    if commands().attributeQuery(name, node=node, exists=True):
        raise ValueError(node+' 已配置'+label+'。')


def _circle(name, radius, normal=(0, 1, 0), color=17):
    cmds = commands()
    node = cmds.circle(name=':'+name, normal=normal, radius=radius, constructionHistory=False)[0]
    shape = cmds.listRelatives(node, shapes=True, fullPath=True)[0]
    cmds.setAttr(shape+'.overrideEnabled', True)
    cmds.setAttr(shape+'.overrideColor', color)
    return _long(node)


def _point_mult(name, point_plug, matrix_plug, vector=False, point=None):
    cmds = commands()
    node = cmds.createNode('pointMatrixMult', name=':'+name)
    if point_plug:
        cmds.connectAttr(point_plug, node+'.inPoint')
    else:
        cmds.setAttr(node+'.inPoint', *point)
    cmds.connectAttr(matrix_plug, node+'.inMatrix')
    cmds.setAttr(node+'.vectorMultiply', vector)
    return node


def _curve(node):
    cmds = commands()
    node = resolve_nodes([node])[0]
    shapes = [node] if cmds.nodeType(node) == 'nurbsCurve' else [
        s for s in cmds.listRelatives(node, shapes=True, noIntermediate=True, fullPath=True) or []
        if cmds.nodeType(s) == 'nurbsCurve']
    if len(shapes) != 1:
        raise ValueError('路径应为一条 NURBS 曲线。')
    return shapes[0]


def create_wheel_roll(diameter=0., axis='X', forward='Z', start_frame=1, reverse=False, nodes=None):
    """Distance-driven wheel spin (MEL 320-393): rotation += travel/(pi*d)*360."""
    cmds = commands()
    _axis(axis, '转动轴'); _axis(forward, '前进方向')
    if axis == forward:
        raise ValueError('转动轴与前进方向不能相同。')
    if diameter:
        positive(diameter, '车轮直径')
    wheels = [_transform(n) for n in resolve_nodes(nodes)]
    plans = []
    for wheel in wheels:
        _free(wheel, ('rotate'+axis,))
        _no_attr(wheel, 'rollDiameter', '车轮自动滚动')
        size = diameter or _size(wheel)
        if size <= 1e-6:
            raise ValueError('无法从包围盒得到车轮直径，请填写直径：'+wheel)
        plans.append((_uid(wheel), size))
    # The sign keeps the bottom contact moving backward: up = forward x axis.
    sign = -1 if reverse else 1
    out = VehicleResult()
    with atomic_undo_group('创建车轮自动滚动'):
        for uid, size in plans:
            wheel = _byid(uid); name = _leaf(wheel); rot = wheel+'.rotate'+axis
            _attr(wheel, 'rollDiameter', minValue=.001, defaultValue=size, keyable=True)
            _attr(wheel, 'autoRoll', 'bool', defaultValue=True, keyable=True)
            _attr(wheel, 'rollStartFrame', 'long', defaultValue=int(start_frame), keyable=True)
            _attr(wheel, 'rollRest', defaultValue=cmds.getAttr(rot))
            for a in 'XYZ':
                _attr(wheel, 'rollPrev'+a)
            pos = _point_mult(name+'_rollPosition', wheel+'.translate', wheel+'.parentMatrix[0]')
            fwd = _point_mult(name+'_rollForward', None, wheel+'.parentMatrix[0]', True, _vector(forward))
            text = (f'float $nx={pos}.outputX; float $ny={pos}.outputY; float $nz={pos}.outputZ;\n'
                    f'float $fx={fwd}.outputX; float $fy={fwd}.outputY; float $fz={fwd}.outputZ;\n'
                    'float $fl=mag(<<$fx,$fy,$fz>>);\n'
                    f'if(frame<={wheel}.rollStartFrame || $fl<1e-8) {rot}={wheel}.rollRest;\n'
                    f'else {{ float $d=(($nx-{wheel}.rollPrevX)*$fx+($ny-{wheel}.rollPrevY)*$fy+($nz-{wheel}.rollPrevZ)*$fz)/$fl;\n'
                    f'{rot}={rot}+$d/(3.14159265359*{wheel}.rollDiameter)*360*{wheel}.autoRoll*{sign}; }}\n'
                    f'{wheel}.rollPrevX=$nx; {wheel}.rollPrevY=$ny; {wheel}.rollPrevZ=$nz;')
            expr = cmds.expression(string=text, name=':'+name+'_rollExpression', alwaysEvaluate=True, unitConversion='all')
            out.changed.append(_byid(uid))
            out.details.append({'wheel': _byid(uid), 'diameter': size, 'expression': expr})
    out.message = f'已为 {len(out.changed)} 个车轮创建自动滚动。'
    return out


def create_path_drive(name='vehicle', length=36., nodes=None):
    """Master control, path curve and motion path for one vehicle root (MEL 164-252)."""
    cmds = commands()
    name_value(name); positive(length, '路径长度')
    roots = [_transform(n) for n in resolve_nodes(nodes)]
    if len(roots) != 1:
        raise ValueError('请选择一个载具根节点。')
    root = roots[0]; _free(root, ())
    if _parent(root):
        _free(_parent(root), ())
    root_uid = _uid(root)
    start = cmds.xform(root, q=True, ws=True, rotatePivot=True)
    size = max(_size(root), 1.)
    t0 = cmds.playbackOptions(q=True, minTime=True); t1 = cmds.playbackOptions(q=True, maxTime=True)
    out = VehicleResult()
    with atomic_undo_group('创建载具路径动画'):
        rig = cmds.createNode('transform', name=':'+name+'_pathRig')
        master_group = cmds.createNode('transform', name=':'+name+'_pathMasterGrp', parent=rig)
        cmds.setAttr(master_group+'.translate', *start)
        master = cmds.parent(_circle(name+'_pathMaster', size*.8, color=13), master_group, relative=True)[0]
        master = _long(master); master_uid = _uid(master)
        # MEL 190-209: a straight degree-3 path along +Z, rebuilt to ten spans.
        curve = cmds.curve(degree=3, point=[(0, 0, length*i/9.) for i in range(10)], name=':'+name+'_pathCurve')
        cmds.rebuildCurve(curve, constructionHistory=False, rebuildType=0, keepRange=0, spans=10, degree=3)
        curve = _long(cmds.parent(curve, master, relative=True)[0]); curve_uid = _uid(curve)
        shape = cmds.listRelatives(curve, shapes=True, fullPath=True)[0]
        cmds.setAttr(shape+'.overrideEnabled', True); cmds.setAttr(shape+'.overrideColor', 12)
        mover = _long(cmds.createNode('transform', name=':'+name+'_pathMover', parent=rig)); mover_uid = _uid(mover)
        cmds.scaleConstraint(_byid(master_uid), mover)
        # MEL 212-215: motion path along the curve, keyed over the playback range.
        motion = cmds.createNode('motionPath', name=':'+name+'_pathMotion')
        cmds.connectAttr(shape+'.worldSpace[0]', motion+'.geometryPath')
        cmds.setAttr(motion+'.follow', True); cmds.setAttr(motion+'.frontAxis', 2); cmds.setAttr(motion+'.upAxis', 1)
        cmds.setAttr(motion+'.worldUpType', 2); cmds.setAttr(motion+'.worldUpVector', 0, 1, 0)
        cmds.connectAttr(_byid(master_uid)+'.worldMatrix[0]', motion+'.worldUpMatrix')
        cmds.connectAttr(mover+'.rotateOrder', motion+'.rotateOrder')
        cmds.connectAttr(motion+'.allCoordinates', mover+'.translate')
        cmds.connectAttr(motion+'.rotate', mover+'.rotate')
        low, high = cmds.getAttr(shape+'.minMaxValue')[0]
        cmds.setKeyframe(motion, attribute='uValue', time=t0, value=low)
        cmds.setKeyframe(motion, attribute='uValue', time=t1, value=high)
        # MEL 219-230: arc length at the motion parameter gives the travelled distance.
        dim_parent = cmds.createNode('transform', name=':'+name+'_pathDistance', parent=rig)
        cmds.setAttr(dim_parent+'.visibility', False)
        dim = cmds.createNode('arcLengthDimension', name=':'+name+'_pathDistanceShape', parent=dim_parent)
        cmds.connectAttr(cmds.listRelatives(_byid(curve_uid), shapes=True, fullPath=True)[0]+'.worldSpace[0]', dim+'.nurbsGeometry')
        cmds.connectAttr(motion+'.uValue', dim+'.uParamValue')
        master = _byid(master_uid)
        cmds.addAttr(master, longName='travelDistance', attributeType='double')
        cmds.setAttr(master+'.travelDistance', channelBox=True)
        cmds.connectAttr(dim+'.arcLength', master+'.travelDistance')
        cmds.getAttr(mover+'.worldMatrix[0]')
        cmds.parent(_byid(root_uid), _byid(mover_uid), absolute=True)
        out.changed = [_byid(u) for u in (root_uid, master_uid, curve_uid, mover_uid)]
        out.details.append({'master': out.changed[1], 'curve': out.changed[2], 'mover': out.changed[3], 'motionPath': motion})
    out.message = '已创建路径主控制器、路径曲线和路径动画。用户可以编辑路径曲线的 CV 修改行驶路线。'
    return out


def create_front_steer(path='', nodes=None):
    """Front-wheel steering by tangent constraint, blended with a steer control (MEL 880-964)."""
    cmds = commands()
    if not path:
        raise ValueError('请填写路径曲线。')
    shape = _curve(path); curve = cmds.listRelatives(shape, parent=True, fullPath=True)[0]
    wheels = [_transform(n) for n in resolve_nodes(nodes)]
    if len(wheels) < 2:
        raise ValueError('请选择至少两个前轮。')
    parents = [_parent(w) for w in wheels]
    if not all(parents) or len(set(parents)) != len(parents):
        raise ValueError('每个前轮都应有各自的父组，工具转动父组。')
    for p in parents:
        _free(p, ('rotateX', 'rotateY', 'rotateZ'))
    if any(curve == p or curve.startswith(p+'|') for p in parents):
        raise ValueError('路径曲线不能位于前轮父组内部。')
    points = [cmds.xform(w, q=True, ws=True, rotatePivot=True) for w in wheels]
    center = [sum(p[i] for p in points)/len(points) for i in range(3)]
    spread = max(math.dist(points[0], p) for p in points[1:]) or 1.
    holder = _parent(parents[0])
    parent_ids = [_uid(p) for p in parents]
    out = VehicleResult()
    with atomic_undo_group('创建前轮转向'):
        group = cmds.createNode('transform', name=':'+_leaf(wheels[0])+'_steerGrp')
        cmds.setAttr(group+'.translate', center[0], center[1]+spread*.5, center[2])
        if holder:
            group = cmds.parent(group, holder, absolute=True)[0]
        group = _long(group)
        steer = _long(cmds.parent(_circle(_leaf(wheels[0])+'_steer', spread*.25, color=13), group, relative=True)[0])
        steer_uid = _uid(steer)
        # MEL 892/913: a straight helper line gives the manual steering tangent.
        fix = cmds.curve(degree=1, point=[(0, 0, -spread*.5), (0, 0, spread*.5)], name=':'+_leaf(wheels[0])+'_steerLine')
        fix = _long(cmds.parent(fix, steer, relative=True)[0]); cmds.setAttr(fix+'.visibility', False)
        steer = _byid(steer_uid)
        for a in ('translateX', 'translateY', 'translateZ', 'rotateX', 'rotateZ', 'scaleX', 'scaleY', 'scaleZ', 'visibility'):
            cmds.setAttr(steer+'.'+a, lock=True, keyable=False, channelBox=False)
        cmds.addAttr(steer, longName='autoSteer', attributeType='double', minValue=0, maxValue=10, defaultValue=10, keyable=True)
        auto = cmds.createNode('multDoubleLinear', name=':'+_leaf(steer)+'_autoWeight')
        cmds.connectAttr(steer+'.autoSteer', auto+'.input1'); cmds.setAttr(auto+'.input2', .1)
        manual = cmds.createNode('reverse', name=':'+_leaf(steer)+'_manualWeight')
        cmds.connectAttr(auto+'.output', manual+'.inputX')
        world_z = cmds.xform(steer, q=True, ws=True, matrix=True)[8:11]
        for uid in parent_ids:
            target = _byid(uid)
            inverse = cmds.getAttr(target+'.worldInverseMatrix[0]')
            aim = [sum(world_z[j]*inverse[j*4+i] for j in range(3)) for i in range(3)]
            up = [inverse[4+i] for i in range(3)]
            constraint = cmds.tangentConstraint(fix, curve, target, aimVector=aim, upVector=up,
                                                worldUpType='objectrotation', worldUpVector=(0, 1, 0), worldUpObject=group)[0]
            aliases = cmds.tangentConstraint(constraint, q=True, weightAliasList=True)
            cmds.connectAttr(manual+'.outputX', constraint+'.'+aliases[0])
            cmds.connectAttr(auto+'.output', constraint+'.'+aliases[1])
            out.changed.append(_byid(uid))
        out.changed.append(_byid(steer_uid))
        out.details.append({'steer': _byid(steer_uid), 'path': curve})
    out.message = '已创建前轮转向。autoSteer 为 10 时车轮沿路径切线转向，为 0 时由转向控制器的 Y 旋转控制。'
    return out


def create_ground_contact(ground='', nodes=None):
    """Wheel height follows the closest ground point, weighted by groundStick (MEL 784-877)."""
    cmds = commands()
    if not ground:
        raise ValueError('请填写地面模型或曲面。')
    ground = resolve_nodes([ground])[0]
    shapes = [ground] if cmds.nodeType(ground) in ('mesh', 'nurbsSurface') else [
        s for s in cmds.listRelatives(ground, shapes=True, noIntermediate=True, fullPath=True) or []
        if cmds.nodeType(s) in ('mesh', 'nurbsSurface')]
    if len(shapes) != 1:
        raise ValueError('地面应包含一个多边形模型或 NURBS 曲面。')
    ground_shape = shapes[0]
    wheels = [_transform(n) for n in resolve_nodes(nodes)]
    plans = []
    for wheel in wheels:
        parent = _parent(wheel)
        if not parent:
            raise ValueError('车轮应位于载具层级下：'+wheel)
        _free(wheel, ()); _free(parent, ())
        _no_attr(wheel, 'groundStick', '地面附着')
        if ground.startswith(wheel+'|'):
            raise ValueError('地面不能位于车轮内部。')
        matrix = cmds.getAttr(parent+'.worldMatrix[0]')
        axes = [[matrix[i*4+j] for j in range(3)] for i in range(3)]
        up = max(range(3), key=lambda i: abs(axes[i][1])/max(math.sqrt(sum(v*v for v in axes[i])), 1e-9))
        plans.append((_uid(wheel), _uid(parent), AXES[up]))
    out = VehicleResult()
    with atomic_undo_group('创建车轮地面附着'):
        for uid, parent_uid, up in plans:
            wheel = _byid(uid); parent = _byid(parent_uid); name = _leaf(wheel)
            # An identity group keeps every wheel channel untouched.
            offset = cmds.createNode('transform', name=':'+name+'_groundOffset', parent=parent)
            offset_uid = _uid(offset)
            wheel = _long(cmds.parent(wheel, offset, relative=True)[0])
            cmds.addAttr(wheel, longName='groundStick', attributeType='double', minValue=0, maxValue=10, defaultValue=10, keyable=True)
            rest = _point_mult(name+'_groundRest', wheel+'.translate', _byid(parent_uid)+'.worldMatrix[0]')
            if cmds.nodeType(ground_shape) == 'mesh':
                closest = cmds.createNode('closestPointOnMesh', name=':'+name+'_groundClosest')
                cmds.connectAttr(ground_shape+'.outMesh', closest+'.inMesh')
                cmds.connectAttr(ground_shape+'.worldMatrix[0]', closest+'.inputMatrix')
                cmds.connectAttr(rest+'.output', closest+'.inPosition'); hit = closest+'.result.position'
            else:
                closest = cmds.createNode('closestPointOnSurface', name=':'+name+'_groundClosest')
                cmds.connectAttr(ground_shape+'.worldSpace[0]', closest+'.inputSurface')
                cmds.connectAttr(rest+'.output', closest+'.inPosition'); hit = closest+'.position'
            local = _point_mult(name+'_groundLocal', hit, _byid(parent_uid)+'.worldInverseMatrix[0]')
            base = cmds.getAttr(local+'.output')[0]
            delta = cmds.createNode('plusMinusAverage', name=':'+name+'_groundDelta')
            cmds.setAttr(delta+'.operation', 2)
            cmds.connectAttr(local+'.output', delta+'.input3D[0]')
            cmds.setAttr(delta+'.input3D[1]', *base)
            weight = cmds.createNode('multDoubleLinear', name=':'+name+'_groundWeight')
            cmds.connectAttr(delta+'.output3D'+up.lower(), weight+'.input1')
            scale = cmds.createNode('multDoubleLinear', name=':'+name+'_groundStickScale')
            cmds.connectAttr(wheel+'.groundStick', scale+'.input1'); cmds.setAttr(scale+'.input2', .1)
            cmds.connectAttr(scale+'.output', weight+'.input2')
            cmds.connectAttr(weight+'.output', _byid(offset_uid)+'.translate'+up)
            out.changed.append(_byid(uid))
            out.details.append({'wheel': _byid(uid), 'offset': _byid(offset_uid), 'up_axis': up})
    out.message = f'已为 {len(out.changed)} 个车轮创建地面附着。groundStick 为 0 时关闭附着。'
    return out


def create_body_follow(body='', nodes=None):
    """Body height, pitch and roll follow wheel positions (MEL 554-740)."""
    cmds = commands()
    if not body:
        raise ValueError('请填写车身节点。')
    body = _transform(resolve_nodes([body])[0]); _free(body, ())
    wheels = [_transform(n) for n in resolve_nodes(nodes)]
    if len(wheels) < 3 or body in wheels:
        raise ValueError('请选择至少三个车轮，车身不能在选择中。')
    if any(w.startswith(body+'|') or body.startswith(w+'|') for w in wheels):
        raise ValueError('车轮不能位于车身层级内，车身也不能位于车轮内部。')
    holder = _parent(body)
    if holder:
        _free(holder, ())
    inverse = cmds.getAttr(body+'.worldInverseMatrix[0]')
    local = []
    for w in wheels:
        p = cmds.xform(w, q=True, ws=True, rotatePivot=True)
        local.append([sum(p[j]*inverse[j*4+i] for j in range(3))+inverse[12+i] for i in range(3)])
    middle = [sum(p[i] for p in local)/len(local) for i in range(3)]
    front = [w for w, p in zip(wheels, local) if p[2] > middle[2]+1e-6]
    left = [w for w, p in zip(wheels, local) if p[0] > middle[0]+1e-6]
    if not front or len(front) == len(wheels) or not left or len(left) == len(wheels):
        raise ValueError('车轮应分布在车身局部 Z 的前后两侧和 X 的左右两侧。')
    body_uid = _uid(body); wheel_ids = [_uid(w) for w in wheels]
    front_ids = [_uid(w) for w in front]; left_ids = [_uid(w) for w in left]
    out = VehicleResult()
    with atomic_undo_group('创建车身跟随车轮'):
        name = _leaf(body)
        helpers = cmds.createNode('transform', name=':'+name+'_followHelpers')
        cmds.setAttr(helpers+'.visibility', False); helpers = _long(helpers); helpers_uid = _uid(helpers)
        targets = {}
        for role, ids in (('center', wheel_ids), ('front', front_ids), ('left', left_ids)):
            node = cmds.createNode('transform', name=':'+name+'_follow'+role.title(), parent=_byid(helpers_uid))
            cmds.pointConstraint(*[_byid(u) for u in ids], node)
            targets[role] = _uid(node)
        follow = cmds.createNode('transform', name=':'+name+'_follow', parent=holder) if holder else cmds.createNode('transform', name=':'+name+'_follow')
        follow_uid = _uid(follow)
        cmds.parent(_byid(body_uid), follow, relative=True)
        follow = _byid(follow_uid)
        positions = {k: cmds.xform(_byid(u), q=True, ws=True, translation=True) for k, u in targets.items()}
        parent_inverse = cmds.getAttr(follow+'.parentInverseMatrix[0]')
        def to_local(p, w=1.):
            return [sum(p[j]*parent_inverse[j*4+i] for j in range(3))+w*parent_inverse[12+i] for i in range(3)]
        pivot = to_local(positions['center'])
        cmds.xform(follow, rotatePivot=pivot, scalePivot=pivot, objectSpace=True)
        aim = to_local([a-b for a, b in zip(positions['front'], positions['center'])], 0.)
        up = to_local([a-b for a, b in zip(positions['left'], positions['center'])], 0.)
        cmds.pointConstraint(_byid(targets['center']), follow, maintainOffset=True)
        cmds.aimConstraint(_byid(targets['front']), follow, aimVector=aim, upVector=up,
                           worldUpType='object', worldUpObject=_byid(targets['left']))
        out.changed = [_byid(follow_uid), _byid(body_uid), _byid(helpers_uid)]
        out.details.append({'follow': _byid(follow_uid), 'front': len(front_ids), 'left': len(left_ids)})
    out.message = '已创建车身跟随组。车身随车轮平均高度移动，并按前后和左右车轮高度差俯仰与侧倾。'
    return out
