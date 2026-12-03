"""Chain/track loops, gear spin and per-piece bind joints.

Independent implementation after the Animate8 track tool
(animate8/绑定/MAYA链条履带绑定工具.mel, 老船@动画吧, no open licence).
Line numbers in comments refer to that MEL file.
"""
import math

from ..host.scene import commands, resolve_nodes, atomic_undo_group
from .controller_library import _long, _uid, _byid, _editable, _matrix_driver
from .vehicle_rigs import VehicleResult, _leaf, _transform, _axis, _vector, _size, _attr, _no_attr, _point_mult, _curve, AXES


def create_track_curve(nodes=None):
    """Closed degree-3 curve through ordered pieces, rebuilt to one span per piece (MEL 431-454)."""
    cmds = commands()
    pieces = [_transform(n) for n in resolve_nodes(nodes)]
    if len(pieces) < 3:
        raise ValueError('请按顺序选择至少三个链节。')
    points = [cmds.xform(p, q=True, ws=True, rotatePivot=True) for p in pieces]
    count = len(points)
    out = VehicleResult()
    with atomic_undo_group('创建链条闭合曲线'):
        curve = cmds.curve(degree=3, periodic=True, point=points+points[:3], knot=list(range(-2, count+3)),
                           name=':'+_leaf(pieces[0])+'_trackCurve')
        cmds.rebuildCurve(curve, constructionHistory=False, rebuildType=0, keepRange=0, spans=count, degree=3)
        cmds.xform(curve, centerPivots=True)
        out.changed = [_long(curve)]
    out.message = '已创建闭合链条曲线。'
    return out


def _curve_info(shape):
    from maya.api import OpenMaya as om
    selection = om.MSelectionList(); selection.add(shape)
    return om.MFnNurbsCurve(selection.getDagPath(0))


def create_track(curve='', count=0, spacing=0., forward='Z', start_frame=1, nodes=None):
    """Pieces ride a closed curve; travel accumulates from control motion (MEL 108-370)."""
    cmds = commands()
    if not curve:
        raise ValueError('请填写链条曲线。')
    _axis(forward, '前进方向')
    if isinstance(count, bool) or not isinstance(count, int) or not 0 <= count <= 2000:
        raise ValueError('链节数量应为 0 到 2000 的整数，0 表示自动计算。')
    shape = _curve(curve); curve_node = cmds.listRelatives(shape, parent=True, fullPath=True)[0]
    if cmds.getAttr(shape+'.form') == 0:
        raise ValueError('链条曲线应为闭合或周期曲线。')
    _editable(curve_node)
    pieces = [_transform(n) for n in resolve_nodes(nodes)]
    if curve_node in pieces:
        raise ValueError('链节选择中不能包含链条曲线。')
    fn = _curve_info(shape)
    length = fn.length()
    from maya.api import OpenMaya as om
    if len(pieces) == 1:
        # MEL 123-127/251: count = curve length / (piece Z extent + spacing).
        box = cmds.exactWorldBoundingBox(pieces[0], calculateExactly=True)
        step = box[5]-box[2]+spacing
        if not count:
            if step <= 1e-6:
                raise ValueError('无法由链节 Z 方向长度计算数量，请填写数量。')
            count = int(length/step)
        if count < 2:
            raise ValueError('链节数量应至少为 2。')
        offsets = [i/count for i in range(count)]
        mode = 'fill'
    else:
        for p in pieces:
            _editable(p, ('translateX', 'translateY', 'translateZ', 'rotateX', 'rotateY', 'rotateZ'))
        offsets = []
        for p in pieces:
            point = om.MPoint(cmds.xform(p, q=True, ws=True, rotatePivot=True))
            _, param = fn.closestPoint(point, space=om.MSpace.kWorld)
            offsets.append(fn.findLengthFromParam(param)/length)
        mode = 'attach'
    cvs = [fn.cvPosition(i, om.MSpace.kWorld) for i in range(fn.numCVs)]
    extents = [max(c[i] for c in cvs)-min(c[i] for c in cvs) for i in range(3)]
    normal = AXES[min(range(3), key=lambda i: extents[i])]
    center = [(max(c[i] for c in cvs)+min(c[i] for c in cvs))/2 for i in range(3)]
    curve_uid = _uid(curve_node); piece_ids = [_uid(p) for p in pieces]
    name = _leaf(curve_node)
    out = VehicleResult()
    with atomic_undo_group('创建链条履带绑定'):
        rig = cmds.createNode('transform', name=':'+name+'_trackRig'); rig_uid = _uid(rig)
        # MEL 129-132: the control is the loop scaled by 1.2.
        control = cmds.curve(degree=1, point=[[center[i]+(c[i]-center[i])*1.2 for i in range(3)] for c in cvs]+[[center[i]+(cvs[0][i]-center[i])*1.2 for i in range(3)]],
                             name=':'+name+'_trackCtrl')
        control = _long(cmds.parent(control, rig)[0]); control_uid = _uid(control)
        cmds.xform(control, rotatePivot=center, scalePivot=center, worldSpace=True)
        cs = cmds.listRelatives(control, shapes=True, fullPath=True)[0]
        cmds.setAttr(cs+'.overrideEnabled', True); cmds.setAttr(cs+'.overrideColor', 22)
        cmds.parent(_byid(curve_uid), control, absolute=True)
        control = _byid(control_uid)
        _attr(control, 'roll', keyable=True)
        _attr(control, 'autoRoll', 'bool', defaultValue=True, keyable=True)
        _attr(control, 'reverse', 'bool', keyable=True)
        _attr(control, 'rollStartFrame', 'long', defaultValue=int(start_frame), keyable=True)
        _attr(control, 'trackTravel'); cmds.setAttr(control+'.trackTravel', channelBox=True)
        _attr(control, 'trackLength'); cmds.setAttr(control+'.trackLength', channelBox=True)
        for a in 'XYZ':
            _attr(control, 'rollPrev'+a)
        info = cmds.createNode('curveInfo', name=':'+name+'_trackInfo')
        cmds.connectAttr(cmds.listRelatives(_byid(curve_uid), shapes=True, fullPath=True)[0]+'.worldSpace[0]', info+'.inputCurve')
        cmds.connectAttr(info+'.arcLength', control+'.trackLength')
        pivot = cmds.createNode('transform', name=':'+name+'_trackPivot', parent=control)
        cmds.setAttr(pivot+'.translate', *center)
        pos = _point_mult(name+'_trackPosition', None, pivot+'.worldMatrix[0]', point=(0, 0, 0))
        fwd = _point_mult(name+'_trackForward', None, control+'.worldMatrix[0]', True, _vector(forward))
        # MEL 196-242: travel accumulates signed motion along the control's forward axis.
        travel = (f'float $nx={pos}.outputX; float $ny={pos}.outputY; float $nz={pos}.outputZ;\n'
                  f'float $fx={fwd}.outputX; float $fy={fwd}.outputY; float $fz={fwd}.outputZ;\n'
                  'float $fl=mag(<<$fx,$fy,$fz>>);\n'
                  f'if(frame<={control}.rollStartFrame || $fl<1e-8) {control}.trackTravel=0;\n'
                  f'else {{ float $d=(($nx-{control}.rollPrevX)*$fx+($ny-{control}.rollPrevY)*$fy+($nz-{control}.rollPrevZ)*$fz)/$fl;\n'
                  f'float $s=1; if({control}.reverse) $s=-1;\n'
                  f'{control}.trackTravel={control}.trackTravel+$d*$s*{control}.autoRoll; }}\n'
                  f'{control}.rollPrevX=$nx; {control}.rollPrevY=$ny; {control}.rollPrevZ=$nz;')
        cmds.expression(string=travel, name=':'+name+'_trackTravelExpression', alwaysEvaluate=True, unitConversion='all')
        drivers = cmds.createNode('transform', name=':'+name+'_trackDrivers', parent=_byid(rig_uid))
        cmds.setAttr(drivers+'.inheritsTransform', False); drivers_uid = _uid(drivers)
        scale = cmds.createNode('decomposeMatrix', name=':'+name+'_trackScale')
        cmds.connectAttr(control+'.worldMatrix[0]', scale+'.inputMatrix')
        geometry = cmds.listRelatives(_byid(curve_uid), shapes=True, fullPath=True)[0]
        lines = [f'float $b={control}.roll/100.0+{control}.trackTravel/max({control}.trackLength,1e-6);', 'float $v;']
        driver_ids = []
        for i, offset in enumerate(offsets):
            driver = cmds.createNode('transform', name=':'+name+f'_trackDriver_{i+1:03d}', parent=_byid(drivers_uid))
            motion = cmds.createNode('motionPath', name=':'+name+f'_trackPath_{i+1:03d}')
            cmds.connectAttr(geometry+'.worldSpace[0]', motion+'.geometryPath')
            cmds.setAttr(motion+'.fractionMode', True); cmds.setAttr(motion+'.follow', True)
            cmds.setAttr(motion+'.frontAxis', 2); cmds.setAttr(motion+'.upAxis', 0)
            # Up axis = loop normal (axle) in control space; the original used world Y (MEL 280).
            cmds.setAttr(motion+'.worldUpType', 2); cmds.setAttr(motion+'.worldUpVector', *_vector(normal))
            cmds.connectAttr(control+'.worldMatrix[0]', motion+'.worldUpMatrix')
            cmds.connectAttr(driver+'.rotateOrder', motion+'.rotateOrder')
            cmds.connectAttr(motion+'.allCoordinates', driver+'.translate')
            cmds.connectAttr(motion+'.rotate', driver+'.rotate')
            cmds.connectAttr(scale+'.outputScale', driver+'.scale')
            lines.append(f'$v={offset!r}+$b; {motion}.uValue=$v-floor($v);')
            driver_ids.append(_uid(driver))
        cmds.expression(string='\n'.join(lines), name=':'+name+'_trackPathExpression', alwaysEvaluate=True, unitConversion='all')
        moved = []
        for i, uid in enumerate(driver_ids):
            driver = _byid(uid)
            cmds.getAttr(driver+'.worldMatrix[0]')
            if mode == 'fill':
                piece = cmds.duplicate(_byid(piece_ids[0]), returnRootsOnly=True, name=_leaf(_byid(piece_ids[0]))+f'_track_{i+1:03d}')[0]
                piece = cmds.parent(piece, driver)[0]
                cmds.setAttr(piece+'.translate', 0, 0, 0); cmds.setAttr(piece+'.rotate', 0, 0, 0)
            else:
                piece = cmds.parent(_byid(piece_ids[i]), driver, absolute=True)[0]
            moved.append(_long(piece))
        out.changed = [_byid(control_uid)]+moved
        out.details.append({'control': _byid(control_uid), 'mode': mode, 'count': len(offsets), 'normal': normal})
    out.message = f'已创建链条履带绑定（{"复制" if mode == "fill" else "附着"} {len(offsets)} 个链节）。移动控制器时链节沿曲线滚动，roll 属性按百分比偏移。'
    return out


def create_gear_roll(source='', mode='track', axis='X', reverse=False, nodes=None):
    """Gear spin from track travel (MEL 456-521) or from a driver gear (MEL 523-596)."""
    cmds = commands()
    _axis(axis, '转动轴')
    if mode not in ('track', 'gear'):
        raise ValueError('驱动方式无效。')
    if not source:
        raise ValueError('请填写驱动来源。')
    source = resolve_nodes([source])[0]
    if mode == 'track':
        if not cmds.attributeQuery('trackTravel', node=source, exists=True):
            raise ValueError('来源不是本工程创建的链条控制器（缺少 trackTravel 属性）。')
        source_plug = source+'.trackTravel'
    else:
        _transform(source); source_plug = source+'.rotate'+axis
        source_size = _size(source)
        if source_size <= 1e-6:
            raise ValueError('无法从包围盒得到主动齿轮直径。')
    gears = [_transform(n) for n in resolve_nodes(nodes)]
    if source in gears:
        raise ValueError('驱动来源不能同时作为被驱动齿轮。')
    plans = []
    for gear in gears:
        _editable(gear, ('rotate'+axis,))
        _no_attr(gear, 'gearRatio', '齿轮滚动')
        size = _size(gear)
        if size <= 1e-6:
            raise ValueError('无法从包围盒得到齿轮直径：'+gear)
        sign = -1 if reverse else 1
        # Track: angle = travel/(pi*d)*360; meshing gears turn opposite at ratio d0/d.
        ratio = sign*360/(math.pi*size) if mode == 'track' else -sign*source_size/size
        plans.append((_uid(gear), ratio))
    out = VehicleResult()
    with atomic_undo_group('创建齿轮滚动'):
        for uid, ratio in plans:
            gear = _byid(uid)
            cmds.addAttr(gear, longName='gearRatio', attributeType='double', defaultValue=ratio, keyable=True)
            mult = cmds.createNode('multDoubleLinear', name=':'+_leaf(gear)+'_gearRoll')
            cmds.connectAttr(source_plug, mult+'.input1'); cmds.connectAttr(gear+'.gearRatio', mult+'.input2')
            unit = cmds.createNode('unitConversion', name=':'+_leaf(gear)+'_gearAngle')
            cmds.setAttr(unit+'.conversionFactor', math.pi/180)
            cmds.connectAttr(mult+'.output', unit+'.input'); cmds.connectAttr(unit+'.output', gear+'.rotate'+axis)
            out.changed.append(_byid(uid)); out.details.append({'gear': _byid(uid), 'ratio': ratio})
    out.message = f'已为 {len(out.changed)} 个齿轮创建滚动。gearRatio 属性可调整速度和方向。'
    return out


def create_track_joints(nodes=None):
    """One bind joint per piece under a root joint (MEL 598-627)."""
    cmds = commands()
    pieces = [_transform(n) for n in resolve_nodes(nodes)]
    points = [cmds.xform(p, q=True, ws=True, rotatePivot=True) for p in pieces]
    center = [sum(p[i] for p in points)/len(points) for i in range(3)]
    ids = [_uid(p) for p in pieces]
    out = VehicleResult()
    with atomic_undo_group('创建链节绑定骨骼'):
        root = cmds.createNode('joint', name=':'+_leaf(pieces[0])+'_trackRootJoint')
        cmds.setAttr(root+'.translate', *center); root = _long(root); root_uid = _uid(root)
        for uid in ids:
            joint = cmds.createNode('joint', name=':'+_leaf(_byid(uid))+'_bind', parent=_byid(root_uid))
            joint = _long(joint)
            cmds.setAttr(joint+'.segmentScaleCompensate', False)
            _matrix_driver(_byid(uid), joint, _byid(root_uid))
            out.changed.append(joint)
        out.details.append({'root': _byid(root_uid)})
    out.message = f'已创建 {len(out.changed)} 个链节绑定骨骼。骨骼通过矩阵跟随链节，可用于蒙皮。'
    return out
