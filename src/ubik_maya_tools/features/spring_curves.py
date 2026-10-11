"""Deterministic, scene-persistent springs made with native Maya nodes.

Expressions assign numeric values only. They never append CVs or run commands
during evaluation. A fixed sampling grid resamples the currently grown interval.
"""
import math

from ..host.scene import OperationResult, atomic_undo_group, commands, resolve_nodes, node_edit_reason
from .joints import name_value, positive


def _curve_shape(node):
    cmds = commands()
    node = resolve_nodes([node])[0]
    shapes = [node] if cmds.nodeType(node) == 'nurbsCurve' else cmds.listRelatives(node, shapes=True, noIntermediate=True, fullPath=True) or []
    shapes = [s for s in shapes if cmds.nodeType(s) == 'nurbsCurve']
    if len(shapes) != 1:
        raise ValueError('路径应包含恰好一条 NURBS 曲线。')
    from maya.api import OpenMaya as om
    selection = om.MSelectionList(); selection.add(shapes[0])
    path = selection.getDagPath(0)
    if len(om.MDagPath.getAllPathsTo(path.node())) != 1:
        raise ValueError('路径曲线具有多个实例，请使用独立曲线。')
    if om.MFnNurbsCurve(path).length() < 1e-6:
        raise ValueError('路径曲线的长度应大于零。')
    return shapes[0]


def _settings(radius, speed, growth, samples, start_frame, end_frame, name):
    positive(radius, '弹簧半径'); positive(speed, '旋转速度'); positive(growth, '增长速度'); name_value(name)
    if isinstance(samples, bool) or not isinstance(samples, int) or not 8 <= samples <= 1000:
        raise ValueError('曲线采样数应为 8 到 1000 之间的整数。')
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in (start_frame, end_frame)) or end_frame <= start_frame:
        raise ValueError('结束帧应大于开始帧，两个帧数都应为有限数值。')


def _role(meta, role, node):
    cmds = commands(); cmds.addAttr(meta, longName=role, attributeType='message')
    cmds.connectAttr(node+'.message', meta+'.'+role)


def _make(radius, speed, growth, samples, start_frame, end_frame, name, source=None):
    cmds = commands()
    root = cmds.spaceLocator(name=':'+name+'_control')[0]
    for attr, value, minimum in [('radius', radius, .001), ('speed', speed, .001), ('growth', growth, .001), ('startFrame', start_frame, None), ('endFrame', end_frame, None)]:
        kwargs = dict(longName=attr, attributeType='double', defaultValue=value, keyable=True)
        if minimum is not None: kwargs['minValue'] = minimum
        cmds.addAttr(root, **kwargs)
    cmds.addAttr(root, longName='liveSpring', attributeType='bool', defaultValue=True)
    cmds.setAttr(root+'.liveSpring', channelBox=True, lock=True)
    curve = cmds.curve(name=':'+name+'_curve', degree=1, point=[(0, i*.001, 0) for i in range(samples)])
    curve = cmds.parent(curve, root)[0]
    if source: cmds.setAttr(curve+'.inheritsTransform', False)
    shape = cmds.listRelatives(curve, shapes=True, fullPath=True)[0]
    meta = cmds.createNode('network', name=':'+name+'_springData')
    cmds.addAttr(meta, longName='ubikRigType', dataType='string'); cmds.setAttr(meta+'.ubikRigType', 'spring-curve-v1', type='string')
    for role, node in [('controller', root), ('curve', curve)]:
        _role(meta, role, node)
        cmds.addAttr(node, longName='ubikSpring', attributeType='message'); cmds.connectAttr(meta+'.message', node+'.ubikSpring')
    if source: _role(meta, 'source', source)
    cmds.addAttr(meta, longName='nodes', attributeType='message', multi=True)
    return root, curve, shape, meta


def create_vertical_spring(radius=1.0, speed=1.0, growth=1.0, samples=200, start_frame=1.0, end_frame=200.0, name='spring'):
    """Grow a vertical helix from the origin, evaluated directly at each frame."""
    _settings(radius, speed, growth, samples, start_frame, end_frame, name)
    cmds = commands()
    from maya.api import OpenMaya as om
    seconds = om.MTime(1, om.MTime.uiUnit()).asUnits(om.MTime.kSeconds)
    with atomic_undo_group('创建竖直弹簧曲线'):
        root, curve, shape, meta = _make(radius, speed, growth, samples, start_frame, end_frame, name)
        # Absolute seconds retain the legacy sin(time*5*speed) phase. The first
        # CV stays at the origin, as in the original curve creation operation.
        lines = [f'float $s={root}.startFrame;', f'float $e=max($s+0.001,{root}.endFrame);', 'float $f=clamp($s,$e,frame);',
                 f'float $seconds = (frame == 0) ? {seconds:.17g} : (time / frame);']
        for i in range(1, samples):
            t = f'($s+($f-$s)*{i/(samples-1):.17g})*$seconds'
            lines.extend([f'{shape}.controlPoints[{i}].xValue=sin(({t})*5*{root}.speed)*{root}.radius;',
                          f'{shape}.controlPoints[{i}].yValue=({t})*0.5*{root}.growth;',
                          f'{shape}.controlPoints[{i}].zValue=cos(({t})*5*{root}.speed)*{root}.radius;'])
        cmds.setAttr(shape+'.controlPoints[0]', 0, 0, 0)
        expression = cmds.expression(name=':'+name+'_expression', string='\n'.join(lines), alwaysEvaluate=True, unitConversion='none')
        _role(meta, 'expression', expression)
    return OperationResult(changed=cmds.ls([root, curve], long=True))


def create_path_spring(source='', radius=1.0, speed=3.0, samples=200, start_frame=1.0, end_frame=200.0, name='pathSpring'):
    """Follow the path by arc length and rotate a radius around its local X axis."""
    _settings(radius, speed, 1.0, samples, start_frame, end_frame, name)
    cmds = commands()
    sources = [_curve_shape(source)] if source else list(dict.fromkeys(_curve_shape(n) for n in resolve_nodes()))
    result = OperationResult()
    with atomic_undo_group('创建沿路径弹簧曲线'):
        for source_shape in sources:
            root, curve, shape, meta = _make(radius, speed, 1.0, samples, start_frame, end_frame, name, source_shape)
            cmds.setAttr(root+'.growth', keyable=False, channelBox=False)
            lines = [f'float $s={root}.startFrame;', f'float $e=max($s+0.001,{root}.endFrame);', 'float $f=clamp($s,$e,frame);', 'float $p=($f-$s)/($e-$s);']
            for i in range(samples):
                ratio = i/(samples-1)
                path = cmds.createNode('motionPath', name=':'+name+f'_path_{i:03d}')
                cmds.setAttr(path+'.fractionMode', True); cmds.setAttr(path+'.follow', True)
                cmds.setAttr(path+'.frontAxis', 0); cmds.setAttr(path+'.upAxis', 1)
                cmds.setAttr(path+'.worldUpType', 3); cmds.setAttr(path+'.worldUpVector', 0, 1, 0)
                cmds.connectAttr(source_shape+'.worldSpace[0]', path+'.geometryPath')
                compose = cmds.createNode('composeMatrix', name=':'+name+f'_frame_{i:03d}')
                cmds.connectAttr(path+'.rotate', compose+'.inputRotate')
                cmds.connectAttr(path+'.allCoordinates', compose+'.inputTranslate')
                point = cmds.createNode('vectorProduct', name=':'+name+f'_point_{i:03d}')
                cmds.setAttr(point+'.operation', 4); cmds.connectAttr(compose+'.outputMatrix', point+'.matrix')
                cmds.connectAttr(point+'.output', shape+f'.controlPoints[{i}]')
                # 10 degrees per frame reproduces the source's rotating group.
                angle = f'($s+($f-$s)*{ratio:.17g})*10*{root}.speed*0.017453292519943295'
                lines.extend([f'{path}.uValue=$p*{ratio:.17g};',
                              f'{point}.input1Y=-sin({angle})*{root}.radius;',
                              f'{point}.input1Z=cos({angle})*{root}.radius;'])
                for offset, node in enumerate((path, compose, point)):
                    index = i*3+offset
                    cmds.connectAttr(node+'.message', meta+f'.nodes[{index}]')
            expression = cmds.expression(name=':'+name+'_expression', string='\n'.join(lines), alwaysEvaluate=True, unitConversion='none')
            _role(meta, 'expression', expression)
            result.changed.extend(cmds.ls([root, curve], long=True))
    return result


def _metadata(node):
    cmds = commands()
    if cmds.nodeType(node) == 'nurbsCurve': node = cmds.listRelatives(node, parent=True, fullPath=True)[0]
    if cmds.nodeType(node) == 'network': metas = [node]
    elif cmds.attributeQuery('ubikSpring', node=node, exists=True): metas = cmds.listConnections(node+'.ubikSpring', source=True, destination=False) or []
    else: metas = []
    if len(metas) != 1 or not cmds.attributeQuery('ubikRigType', node=metas[0], exists=True) or cmds.getAttr(metas[0]+'.ubikRigType') != 'spring-curve-v1':
        raise ValueError('请选择本工程生成的弹簧曲线或其控制器。')
    if node_edit_reason(metas[0]): raise ValueError('弹簧来自引用文件或已锁定，请先使用可编辑场景。')
    return metas[0]


def freeze_springs(nodes=None):
    """Retain current CVs; delete only the selected spring's owned drivers."""
    cmds = commands(); metas = list(dict.fromkeys(_metadata(n) for n in resolve_nodes(nodes)))
    plans = []
    for meta in metas:
        root = cmds.listConnections(meta+'.controller', source=True, destination=False)[0]
        curve = cmds.listConnections(meta+'.curve', source=True, destination=False)[0]
        if node_edit_reason(root) or node_edit_reason(curve): raise ValueError('弹簧控制器或曲线已锁定。')
        if not cmds.getAttr(root+'.liveSpring'): raise ValueError('所选弹簧已经固定。')
        owned = (cmds.listConnections(meta+'.expression', source=True, destination=False) or []) + (cmds.listConnections(meta+'.nodes', source=True, destination=False) or [])
        # Adding deformers transfers CV driver connections to an intermediate
        # original shape. Resolve that actual generator, preserving downstream
        # deformers instead of writing final positions as additional tweaks.
        generated = []
        parent = cmds.ls(curve, long=True)[0]
        for driver in owned:
            for candidate in cmds.listConnections(driver, source=False, destination=True, type='nurbsCurve', shapes=True) or []:
                candidate = cmds.ls(candidate, long=True)[0]
                if (cmds.listRelatives(candidate, parent=True, fullPath=True) or []) == [parent]: generated.append(candidate)
        generated = list(dict.fromkeys(generated))
        if len(generated) != 1: raise ValueError('弹簧生成节点的连接不完整或不唯一，请检查该弹簧的驱动节点。')
        shape = generated[0]
        cvs = cmds.ls(shape+'.cv[*]', flatten=True) or []
        points = [cmds.pointPosition(cv, local=True) for cv in cvs]
        plans.append((root, curve, shape, points, owned))
    with atomic_undo_group('固定当前弹簧曲线'):
        for root, curve, shape, points, owned in plans:
            cmds.delete(list(dict.fromkeys(owned)))
            for i, point in enumerate(points): cmds.setAttr(shape+f'.controlPoints[{i}]', *point)
            cmds.setAttr(root+'.liveSpring', lock=False); cmds.setAttr(root+'.liveSpring', False); cmds.setAttr(root+'.liveSpring', lock=True)
    return OperationResult(changed=cmds.ls([p[1] for p in plans], long=True))
