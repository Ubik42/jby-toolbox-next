"""Bake anchored transforms using sampled matrices and reversible native key edits.

Workflow reference: Robert Joosten, rjAnchorTransform 0.1.0 (GPL-3.0).
The old package is static reference only; no legacy code is imported or executed.
"""
import bisect
import math
from dataclasses import dataclass, field

from ..host.scene import commands, resolve_nodes, node_edit_reason, atomic_undo_group
from ..core.anchor_matrices import solve_channels, compose_channels
from .animation_capture import frame_range
from .spring_controllers import _frames

TRS = [kind+axis for kind in ('translate', 'rotate', 'scale') for axis in 'XYZ']
SHEAR = ['shearXY', 'shearXZ', 'shearYZ']


@dataclass
class AnchorResult:
    changed: list = field(default_factory=list)
    skipped: dict = field(default_factory=dict)
    message: str = ''
    samples: int = 0


def anchor_range(range_mode, start, end, sample):
    cmds = commands()
    if range_mode == 'selected':
        if cmds.about(batch=True):
            raise ValueError('时间轴选区需要 Maya 图形界面。用户可以选择手动范围。')
        from maya import mel
        slider = mel.eval('$ubikAnchorSlider=$gPlayBackSlider')
        if not cmds.timeControl(slider, query=True, rangeVisible=True):
            raise ValueError('请先在时间轴中选中一段时间，或改用手动范围。')
        start, boundary = cmds.timeControl(slider, query=True, rangeArray=True)
        # Native highlighted range has an exclusive right endpoint.
        end = boundary - 1.0
    elif range_mode not in ('manual', 'playback'):
        raise ValueError('时间范围方式无效。')
    start, end = frame_range(range_mode == 'playback', start, end)
    return _frames(start, end, sample)


def _matrix(node, attr, time):
    from maya.api import OpenMaya as om
    if node and attr == 'worldMatrix[0]' and any(abs(v)<1e-12 for v in commands().getAttr(node+'.scale',time=time)[0]):
        raise ValueError('对象在采样时刻包含零缩放：'+node)
    if node and attr == 'worldMatrix[0]':
        selection = om.MSelectionList()
        selection.add(node)
        attr = f'worldMatrix[{selection.getDagPath(0).instanceNumber()}]'
    return om.MMatrix(commands().getAttr(node+'.'+attr, time=time)) if node else om.MMatrix()


def _inverse(matrix):
    if abs(matrix.det4x4()) < 1e-15:
        raise ValueError('对象、父级或驱动物体的矩阵不可逆。请检查零缩放。')
    return matrix.inverse()


def _settings(node, time):
    from maya.api import OpenMaya as om
    cmds = commands()
    joint = cmds.nodeType(node) == 'joint'
    def vector(attr, kind=None):
        values = cmds.getAttr(node+'.'+attr, time=time)[0]
        if kind == 'angle':
            return [om.MAngle(v, om.MAngle.uiUnit()).asRadians() for v in values]
        if kind == 'distance':
            return [om.MDistance(v, om.MDistance.uiUnit()).asCentimeters() for v in values]
        return list(values)
    return dict(rotateOrder=cmds.getAttr(node+'.rotateOrder', time=time),
                rotateAxis=vector('rotateAxis', 'angle'),
                jointOrient=vector('jointOrient', 'angle') if joint else [0.,0.,0.],
                ssc=bool(joint and cmds.getAttr(node+'.segmentScaleCompensate', time=time)),
                inverseScale=vector('inverseScale') if joint else [1.,1.,1.],
                rotatePivot=vector('rotatePivot', 'distance'),
                rotatePivotTranslate=vector('rotatePivotTranslate', 'distance'),
                scalePivot=vector('scalePivot', 'distance'),
                scalePivotTranslate=vector('scalePivotTranslate', 'distance'),
                inheritsTransform=cmds.getAttr(node+'.inheritsTransform', time=time),
                rotation=vector('rotate', 'angle'))


def _channel_reason(plug):
    cmds = commands()
    node, attr = plug.split('.',1)
    compound = cmds.attributeQuery(attr,node=node,listParent=True) or []
    if cmds.getAttr(plug, lock=True) or (compound and cmds.getAttr(node+'.'+compound[0],lock=True)):
        return '通道已锁定。'
    inputs = cmds.listConnections(plug, source=True, destination=False, plugs=True, skipConversionNodes=True) or []
    if not inputs and compound and cmds.connectionInfo(node+'.'+compound[0],isExactDestination=True):
        inputs = cmds.listConnections(node+'.'+compound[0],source=True,destination=False,plugs=True,skipConversionNodes=True) or []
    for source in inputs:
        node = source.split('.', 1)[0]
        if cmds.nodeType(node) not in ('animCurveTA','animCurveTL','animCurveTU','animCurveTT'):
            return '通道带有约束、动画层或其他驱动连接。'
        reason = node_edit_reason(node)
        if reason:
            return reason
        if cmds.getAttr(node+'.ktv',lock=True):
            return '动画曲线的关键帧数据已锁定。'
        outputs = cmds.listConnections(node+'.output',source=False,destination=True,plugs=True,skipConversionNodes=True) or []
        if len(set(outputs)) > 1:
            return '动画曲线同时驱动其他通道，请先拆分为独立曲线。'
    return None


def _boundary_tangent(plug, time, incoming):
    cmds = commands()
    times = cmds.keyframe(plug, query=True, timeChange=True) or []
    if not times:
        return {'type':'linear'}
    index = bisect.bisect_left(times, time) if incoming else bisect.bisect_right(times, time)-1
    index = min(max(index, 0), len(times)-1)
    values = cmds.keyTangent(plug, query=True, time=(times[index],times[index]),
                             **{'inTangentType' if incoming else 'outTangentType': True})
    value = values[0] if values else 'linear'
    result = {'type': 'linear' if incoming and value=='step' else value}
    if value == 'fixed':
        for key,flag in (('angle','inAngle' if incoming else 'outAngle'),('weight','inWeight' if incoming else 'outWeight')):
            result[key] = cmds.keyTangent(plug,query=True,time=(times[index],times[index]),**{flag:True})[0]
    return result


def anchor_transforms(driver='', range_mode='selected', start=1., end=24., sample=1.,
                      driver_mode='relative', skip_uneditable=False, include_shear=True, nodes=None):
    """Keep initial world pose, or initial pose relative to an animated driver."""
    from maya.api import OpenMaya as om
    cmds = commands()
    times = anchor_range(range_mode, start, end, sample)
    if driver_mode not in ('relative', 'legacy'):
        raise ValueError('驱动物体的计算方式无效。')
    driver = resolve_nodes([driver])[0] if driver else None
    objects = [n for n in resolve_nodes(nodes) if n != driver]
    if not objects:
        raise ValueError('选择中需要有驱动物体以外的固定对象。')
    if driver and cmds.nodeType(driver) not in ('transform','joint'):
        raise ValueError('驱动物体需要是变换对象或骨骼。')
    if driver and any(driver.startswith(n+'|') for n in objects):
        raise ValueError('驱动物体位于固定对象的子层级中，会形成相互驱动。')
    objects.sort(key=lambda n: (n.count('|'), n))
    attrs = TRS + (SHEAR if include_shear else [])
    writable, tangents = {}, {}
    result = AnchorResult(samples=len(times))
    for node in objects:
        if cmds.nodeType(node) not in ('transform','joint') or node_edit_reason(node, allow_referenced=True):
            raise ValueError('固定对象需要是未锁定的变换对象或骨骼。')
        selection = om.MSelectionList()
        selection.add(node)
        if selection.getDagPath(0).isInstanced():
            raise ValueError('实例对象具有多个世界位置，用户需要先选择独立对象。')
        writable[node] = []
        for attr in attrs:
            plug = node+'.'+attr
            reason = _channel_reason(plug)
            if reason:
                if not skip_uneditable:
                    raise ValueError(plug+'：'+reason+' 用户可以显式启用跳过不可编辑通道。')
                result.skipped[plug] = reason
                continue
            writable[node].append(attr)
            tangents[plug] = (_boundary_tangent(plug,times[0],True), _boundary_tangent(plug,times[-1],False))
    if not any(writable.values()):
        raise ValueError('所选对象没有可写入的变换通道。')
    # Read the full input animation before the first write; frame zero is explicit.
    initial_driver_inverse = _inverse(_matrix(driver, 'worldMatrix[0]', times[0]))
    anchors = {n: _matrix(n, 'worldMatrix[0]', times[0]) for n in objects}
    parents = {n: (cmds.listRelatives(n, parent=True, fullPath=True) or [None])[0] for n in objects}
    rows = []
    expected_world = []
    previous = {n: _settings(n,times[0])['rotation'] for n in objects}
    for time in times:
        movement = initial_driver_inverse * _matrix(driver, 'worldMatrix[0]', time)
        targets = {n: (movement*anchors[n] if driver_mode == 'legacy' else anchors[n]*movement) for n in objects}
        world = {n:_matrix(n,'worldMatrix[0]',time) for n in objects}
        row = {}
        for node in objects:
            settings = _settings(node,time)
            parent = parents[node]
            parent_world = _matrix(parent,'worldMatrix[0]',time) if settings['inheritsTransform'] else om.MMatrix()
            # Account for selected ancestors before solving a child's local keys.
            chain = parent
            while chain and settings['inheritsTransform']:
                if chain in targets:
                    parent_world = parent_world * _inverse(world[chain]) * targets[chain]
                    break
                if not cmds.getAttr(chain+'.inheritsTransform',time=time):
                    break
                chain = (cmds.listRelatives(chain,parent=True,fullPath=True) or [None])[0]
            if settings['ssc'] and parent in row:
                for index, axis in enumerate('XYZ'):
                    sources = cmds.listConnections(node+'.inverseScale'+axis,source=True,destination=False,plugs=True) or []
                    if not sources:
                        sources = cmds.listConnections(node+'.inverseScale',source=True,destination=False,plugs=True) or []
                    if sources and cmds.ls(sources[0].split('.')[0],long=True)==[parent] and sources[0].split('.')[-1] in ('scale','s','scale'+axis,'s'+axis.lower()):
                        settings['inverseScale'][index] = row[parent]['scale'][index]
            if settings['ssc'] and any(abs(v)<1e-12 for v in settings['inverseScale']):
                raise ValueError('骨骼的缩放补偿包含零值。')
            offset_matrix = _matrix(node,'offsetParentMatrix',time)
            local = targets[node] * _inverse(parent_world) * _inverse(offset_matrix)
            values = solve_channels(local,settings,previous[node])
            previous[node] = values['rotate']
            if not include_shear:
                existing_shear = cmds.getAttr(node+'.shear',time=time)[0]
                if any(abs(a-b)>1e-7 for a,b in zip(values['shear'],existing_shear)):
                    raise ValueError('父级变换需要错切补偿。用户需要启用写入错切：'+node)
            # A partially editable selected parent must contribute its actual,
            # partially fixed matrix to descendants, rather than the ideal pose.
            for kind, channels in (('translate',TRS[:3]),('rotate',TRS[3:6]),('scale',TRS[6:]),('shear',SHEAR)):
                for i,attr in enumerate(channels):
                    if attr in writable[node]:
                        continue
                    value = cmds.getAttr(node+'.'+attr,time=time)
                    if kind == 'translate': value = om.MDistance(value,om.MDistance.uiUnit()).asCentimeters()
                    elif kind == 'rotate': value = om.MAngle(value,om.MAngle.uiUnit()).asRadians()
                    values[kind][i] = value
            targets[node] = compose_channels(values,settings)*offset_matrix*parent_world
            row[node] = values
        rows.append(row)
        expected_world.append(targets)
    with atomic_undo_group('固定脚步或对象动画'):
        for node in objects:
            for attr in writable[node]:
                cmds.cutKey(node+'.'+attr,time=(times[0],times[-1]),clear=True,option='keys')
            for index,(time,row) in enumerate(zip(times,rows)):
                values = row[node]
                flattened = ([om.MDistance(v,om.MDistance.kCentimeters).asUnits(om.MDistance.uiUnit()) for v in values['translate']]
                             +[om.MAngle(v,om.MAngle.kRadians).asUnits(om.MAngle.uiUnit()) for v in values['rotate']]
                             +values['scale']+values['shear'])
                for attr,value in zip(TRS+SHEAR,flattened):
                    if attr not in writable[node]:
                        continue
                    first,last = tangents[node+'.'+attr]
                    cmds.setKeyframe(node,attribute=attr,time=time,value=value,
                                     inTangentType=first['type'] if index==0 and first['type']!='fixed' else 'linear',
                                     outTangentType=last['type'] if index==len(times)-1 and last['type']!='fixed' else 'linear')
            for attr in writable[node]:
                plug = node+'.'+attr
                for time,side,spec in zip((times[0],times[-1]),('in','out'),tangents[plug]):
                    if spec['type'] == 'fixed':
                        cmds.keyTangent(plug,edit=True,time=(time,time),lock=False,weightLock=False)
                        cmds.keyTangent(plug,edit=True,time=(time,time),**{side+'Angle':spec['angle'],side+'Weight':spec['weight']})
            if writable[node]:
                result.changed.append(node)
        for time, targets in zip(times,expected_world):
            for node in objects:
                actual = _matrix(node,'worldMatrix[0]',time)
                if any(not math.isclose(a,b,abs_tol=1e-5,rel_tol=1e-7) for a,b in zip(actual,targets[node])):
                    difference = max(abs(a-b) for a,b in zip(actual,targets[node]))
                    raise RuntimeError(f'固定后的场景矩阵未达到计算结果，本次修改已恢复：{node}，第 {time:g} 帧，差值 {difference:g}')
    result.message = f'工具已在 {len(times)} 个采样时刻固定 {len(result.changed)} 个对象。'
    if result.skipped:
        result.message += f'工具保留了 {len(result.skipped)} 个不可编辑通道；这些对象可能只完成部分固定。'
    return result
