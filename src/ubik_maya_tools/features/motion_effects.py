"""Growth and stylised animation effects (independent rewrites, original code not executed).

- 路径生长动力学动画工具.mel (Animate8 / 老船) L125-420: path object + extrude that grows along each curve,
  live re-randomised timing (grow_edit, L168-280) and the soft body flutter option (L293-420).
- 像素方盒子动画工具.mel (Animate8 / 老船) L30-214: voxel cubes on a mesh, optional follicle attachment.
- pfx成长插件.mel (PFX v1.2.2, Dariusz Lacheta "Destroyer", no license text) L405-880: Paint Effects
  stroke growth timing (startTime / flowSpeed) and a tube brush attached to curves.
"""
import random
from dataclasses import dataclass, field

from ..host.scene import atomic_undo_group, commands, node_edit_reason, resolve_nodes


@dataclass
class MotionResult:
    changed: list = field(default_factory=list)
    details: list = field(default_factory=list)
    message: str = ''


def _editable(nodes):
    cmds = commands()
    for node in nodes:
        reason = node_edit_reason(node)
        if reason:
            raise ValueError(node + '：' + reason)


def _curves(nodes):
    cmds = commands()
    result = []
    for node in resolve_nodes(nodes):
        shapes = cmds.listRelatives(node, shapes=True, fullPath=True, noIntermediate=True, type='nurbsCurve') or []
        if cmds.nodeType(node) == 'nurbsCurve':
            node, shapes = cmds.listRelatives(node, parent=True, fullPath=True)[0], [node]
        if not shapes:
            raise ValueError('请只选择曲线：' + node)
        result.append(node)
    return list(dict.fromkeys(result))


# ---------------------------------------------------------------- path growth

def _flutter(name, root, index, curve, mover, ranges):
    """Flutter (L293-420): the path curve becomes a legacy soft body held by a hidden goal copy; a
    locator follows the growing object and releases each particle it passes (goalPP = part_goalPP),
    after which a turbulence field with per-frame random magnitude / phase / frequency and springs
    between neighbouring points (walk length 2) make the grown part drift."""
    cmds = commands()
    short = root.split('|')[-1]
    goal = cmds.duplicate(curve, name=':%s_goal%d' % (name, index))[0]
    goal = cmds.ls(cmds.parent(goal, '%s|%s_softBodyLocGrp' % (root, name))[0], long=True)[0]
    cmds.soft(curve, convert=True)               # dynCreateSoft 1 0 1 1 0: original becomes soft, copy is the goal
    particle = cmds.listRelatives(curve, children=True, fullPath=True, type='transform')
    particle = [p for p in particle or [] if cmds.listRelatives(p, shapes=True, type='particle')][0]
    cmds.rename(particle, '%s_soft%d' % (name, index))
    shape = cmds.listRelatives(curve, allDescendents=True, fullPath=True, type='particle')[0]
    cmds.goal(shape, goal=goal, weight=1)
    cmds.dynExpression(shape, creation=True, string='goalPP = 1;')
    loc = cmds.spaceLocator(name=':%s_tipLoc%d' % (name, index))[0]
    loc = cmds.ls(cmds.parent(loc, '%s|%s_softBodyLocGrp' % (root, name))[0], long=True)[0]
    cmds.pointConstraint(mover, loc)
    loc_name = loc.split('|')[-1]
    # getAttr (as in the original) instead of a connection: particle -> curve -> motionPath -> locator would
    # otherwise close a DG cycle and freeze the solver.
    cmds.dynExpression(shape, runtimeAfterDynamics=True, string=(
        'float $t[] = `getAttr %(loc)s.worldMatrix[0]`;\n'
        'if (mag(worldPosition - <<$t[12], $t[13], $t[14]>>) < %(root)s.part_releaseDistance)\n'
        '    goalPP = %(root)s.part_goalPP;'
    ) % {'loc': loc_name, 'root': short})                                                      # L343-353
    cmds.select(clear=True)
    field = cmds.turbulence(name=':%s_turbulence%d' % (name, index), magnitude=ranges[0], frequency=ranges[4],
                            attenuation=0)[0]
    cmds.connectDynamic(shape, fields=field)
    field = cmds.ls(cmds.parent(field, '%s|%s_softBodyFieldGrp' % (root, name))[0], long=True)[0]
    cmds.expression(string=(
        '%(f)s.magnitude = rand(%(r)s.field_magnitudeMin, %(r)s.field_magnitudeMax);\n'
        '%(f)s.phaseX = time * rand(%(r)s.field_phaseMin, %(r)s.field_phaseMax);\n'
        '%(f)s.frequency = rand(%(r)s.field_frequenceMin, %(r)s.field_frequenceMax);\n'
        '%(s)s.conserve = %(r)s.part_conserve;'
    ) % {'f': field.split('|')[-1], 'r': short, 's': shape.split('|')[-1]}, name=':%s_flutterExp%d' % (name, index))  # L359-400
    spring = cmds.spring(shape, noDuplicate=False, wireframe=True, walkLength=2, useRestLengthPS=True, stiffness=200,
                         damping=.5, startForceWeight=1, endForceWeight=1, name=':%s_spring%d' % (name, index))[0]
    cmds.parent(spring, '%s|%s_softBodySpringGrp' % (root, name))                            # L402
    cmds.setAttr(goal + '.visibility', False)
    return shape


def path_growth(name='grow', path_object='', profile='', start=10, end=120, start_range=10, end_range=10,
                scale_min=1., scale_max=1., tail=48., seed=1, live_timing=False, flutter=False,
                magnitude_min=3., magnitude_max=5., phase_min=.5, phase_max=1., frequency_min=.5, frequency_max=1.5,
                nodes=None):
    """Per curve: a duplicated object follows the path while an extruded profile grows behind it.

    live_timing: grow_startCenter / grow_startRange / grow_endCenter / grow_endRange / grow_seed on the group
    drive each path's timing through an expression; changing grow_seed re-randomises all curves (the
    original grow_edit expression edited keys on frame 1, L168-280).
    flutter: legacy soft body + goal + turbulence + springs (the 飘动 option, L293-420)."""
    cmds = commands()
    if not name or not name.replace('_', '').isalnum():
        raise ValueError('名称只能包含字母、数字和下划线。')
    curves = _curves(nodes)
    path_object = resolve_nodes([path_object])[0] if path_object else None
    profile = resolve_nodes([profile])[0] if profile else None
    if not path_object or not profile:
        raise ValueError('请载入路径动画物体和生长截面曲线。')
    if not cmds.listRelatives(profile, shapes=True, type='nurbsCurve'):
        raise ValueError('截面应为曲线：' + profile)
    if path_object in curves or profile in curves:
        raise ValueError('路径曲线中不能包含动画物体或截面曲线。')
    if end <= start or scale_min > scale_max or scale_min <= 0 or tail < 1:
        raise ValueError('结束帧应大于开始帧；缩放最小值应大于 0 且不大于最大值；拖尾帧数应不小于 1。')
    ranges = tuple(float(v) for v in (magnitude_min, magnitude_max, phase_min, phase_max, frequency_min, frequency_max))
    if flutter and (any(v < 0 for v in ranges) or ranges[0] > ranges[1] or ranges[2] > ranges[3] or ranges[4] > ranges[5]):
        raise ValueError('扰乱场强度、相位和频率的范围不能为负，且最小值不大于最大值（原工具默认 3-5、0.5-1、0.5-1.5）。')
    _editable(curves)
    rng = random.Random(seed)
    result = MotionResult()
    with atomic_undo_group('Path growth'):
        root = cmds.group(empty=True, name=':%s_grp' % name)
        subs = {k: cmds.group(empty=True, parent=root, name=':%s_%sGrp' % (name, k))
                for k in ('motionObj', 'motionCurve', 'extrude', 'profile')}
        cmds.addAttr(root, longName='tailLength', attributeType='double', minValue=1, defaultValue=tail, keyable=True)
        root_name = root.split('|')[-1]
        if live_timing:     # L168-173
            for attr, value in (('grow_startCenter', start), ('grow_startRange', start_range), ('grow_endCenter', end),
                                ('grow_endRange', end_range), ('grow_seed', seed)):
                cmds.addAttr(root, longName=attr, attributeType='double', defaultValue=value, keyable=True)
        if flutter:         # L294-323
            for key in ('softBodyField', 'softBodySpring', 'softBodyLoc'):
                cmds.group(empty=True, parent=root, name=':%s_%sGrp' % (name, key))
            cmds.setAttr('%s|%s_softBodyLocGrp.visibility' % (root, name), False)
            for attr, value, low, high in (('part_conserve', .98, 0, 1), ('part_goalPP', 0, 0, 1),
                                           ('part_releaseDistance', 1, 0, None),
                                           ('field_magnitudeMin', ranges[0], 0, None),
                                           ('field_magnitudeMax', ranges[1], 0, None),
                                           ('field_phaseMin', ranges[2], 0, None), ('field_phaseMax', ranges[3], 0, None),
                                           ('field_frequenceMin', ranges[4], 0, None),
                                           ('field_frequenceMax', ranges[5], 0, None)):
                flags = {'maxValue': high} if high is not None else {}
                cmds.addAttr(root, longName=attr, attributeType='double', minValue=low, defaultValue=value,
                             keyable=True, **flags)
        for index, curve in enumerate(curves):
            spans = cmds.getAttr(curve + '.spans')
            cmds.rebuildCurve(curve, constructionHistory=False, replaceOriginal=True, rebuildType=0, endKnots=1,
                              keepRange=0, keepControlPoints=False, keepEndPoints=True, spans=max(spans, 4), degree=3)
            curve = cmds.ls(cmds.parent(curve, subs['motionCurve'])[0], long=True)[0]
            s0 = int(rng.uniform(start - start_range, start + start_range))     # L180-181
            s1 = max(int(rng.uniform(end - end_range, end + end_range)), s0 + 1)
            scale = rng.uniform(scale_min, scale_max)
            mover = cmds.duplicate(path_object, returnRootsOnly=True, name=':%s_obj%d' % (name, index))[0]
            mover = cmds.parent(mover, subs['motionObj'])[0]
            cmds.makeIdentity(mover, apply=True, translate=True)
            cmds.setAttr(mover + '.scale', scale, scale, scale)
            # pathAnimation (L213-215) is replaced by an explicit motionPath: the command breaks the undo chunk.
            motion = cmds.createNode('motionPath', name=':%s_motionPath%d' % (name, index))
            cmds.connectAttr(cmds.listRelatives(curve, shapes=True, fullPath=True)[0] + '.worldSpace[0]',
                             motion + '.geometryPath')
            for attr, value in (('fractionMode', True), ('follow', True), ('frontAxis', 0), ('upAxis', 1),
                                ('worldUpType', 3)):
                cmds.setAttr(motion + '.' + attr, value)
            cmds.setAttr(motion + '.worldUpVector', 0, 1, 0)
            cmds.connectAttr(mover + '.rotateOrder', motion + '.rotateOrder')
            cmds.connectAttr(motion + '.allCoordinates', mover + '.translate')
            cmds.connectAttr(motion + '.rotate', mover + '.rotate')
            if live_timing:
                # Per-curve random numbers come from seed(grow_seed + index); smoothstep stands in for the
                # spline keys. Frames are rounded like the original int casts (L271-272).
                cmds.expression(string=(
                    'seed(%(r)s.grow_seed * 1000 + %(i)d);\n'
                    'float $s = floor(%(r)s.grow_startCenter + rand(-1, 1) * %(r)s.grow_startRange);\n'
                    'float $e = floor(%(r)s.grow_endCenter + rand(-1, 1) * %(r)s.grow_endRange);\n'
                    'if ($e <= $s) $e = $s + 1;\n'
                    '%(m)s.uValue = max(0.0001, smoothstep($s, $e, frame));'
                ) % {'r': root_name, 'i': index, 'm': motion}, name=':%s_growTimeExp%d' % (name, index))
            else:
                cmds.setKeyframe(motion, attribute='uValue', time=s0, value=.0001)     # L249-250 nudges the first key
                cmds.setKeyframe(motion, attribute='uValue', time=s1, value=1)
            section = cmds.duplicate(profile, name=':%s_profile%d' % (name, index))[0]
            section = cmds.parent(section, subs['profile'])[0]
            cmds.makeIdentity(section, apply=True, translate=True)
            cmds.setAttr(section + '.scale', scale, scale, scale)
            surface, extrude = cmds.extrude(section, curve, constructionHistory=True, range=True, polygon=0,
                                            extrudeType=2, useComponentPivot=1, fixedPath=True, useProfileNormal=True,
                                            rotation=0, scale=1, reverseSurfaceIfPathReversed=True)
            surface = cmds.parent(cmds.rename(surface, ':%s_surface%d' % (name, index)), subs['extrude'])[0]
            sub = cmds.listConnections(extrude + '.path', source=True, destination=False, type='subCurve')[0]
            sub = cmds.rename(sub, ':%s_subCurve%d' % (name, index))
            cmds.connectAttr(motion + '.uValue', sub + '.maxValue', force=True)
            cmds.expression(string='%s.minValue = `getAttr -t (frame - %s.tailLength) %s.uValue`;'
                            % (sub, root.split('|')[-1], motion), name=':%s_tailExp%d' % (name, index))   # L281-286
            result.changed.append(cmds.ls(surface, long=True)[0])
            if flutter:
                result.details.append('飘动粒子：' + _flutter(name, root, index, curve, cmds.ls(mover, long=True)[0], ranges))
        for item in cmds.ls(cmds.parent(path_object, profile, root), long=True):    # sources stay hidden in the rig
            if cmds.getAttr(item + '.visibility', settable=True):
                cmds.setAttr(item + '.visibility', False)
        result.message = '已为 %d 条曲线创建路径生长动画，拖尾长度由 %s.tailLength 控制。' % (len(curves), root)
    return result


# ---------------------------------------------------------------- pixel boxes

def pixel_boxes(size=.2, solid=False, attach=True, nodes=None):
    """Fill or shell a mesh with cubes on a regular grid; optionally ride the mesh on follicles."""
    from maya.api import OpenMaya as om
    cmds = commands()
    meshes = []
    for node in resolve_nodes(nodes):
        shapes = cmds.listRelatives(node, shapes=True, fullPath=True, noIntermediate=True, type='mesh') or []
        if not shapes:
            raise ValueError('请选择多边形物体：' + node)
        meshes.append((node, shapes[0]))
    if not size > 0:
        raise ValueError('像素尺寸应大于 0。')
    plans = []
    for node, shape in meshes:
        box = cmds.exactWorldBoundingBox(node)
        counts = [int((box[i + 3] - box[i]) / size) + 1 for i in range(3)]
        if counts[0] * counts[1] * counts[2] > 2000000:
            raise ValueError('采样点过多（%d），请增大像素尺寸。' % (counts[0] * counts[1] * counts[2]))
        selection = om.MSelectionList()
        selection.add(shape)
        fn = om.MFnMesh(selection.getDagPath(0))
        if attach and not fn.numUVs():
            raise ValueError('附着模型需要 UV：' + node)
        cells = []
        for i in range(counts[0]):
            for j in range(counts[1]):
                for k in range(counts[2]):
                    point = om.MPoint(box[0] + i * size, box[1] + j * size, box[2] + k * size)
                    closest, normal = fn.getClosestPointAndNormal(point, om.MSpace.kWorld)[:2]
                    offset = point - closest
                    if offset * normal >= 0:                 # outside (L82-87)
                        continue
                    if not solid and offset.length() >= size:
                        continue
                    cells.append((point, normal, closest))
        if not cells:
            raise ValueError('像素尺寸过大，模型内没有方块：' + node)
        plans.append((node, fn, cells))
    result = MotionResult()
    with atomic_undo_group('Pixel boxes'):
        for node, fn, cells in plans:
            short = node.split('|')[-1]
            group = cmds.group(empty=True, name=':%s_pixelGrp' % short)
            follicles = cmds.group(empty=True, name=':%s_pixelFollicleGrp' % short) if attach else None
            shape = fn.fullPathName()
            for index, (point, normal, closest) in enumerate(cells):
                cube = cmds.polyCube(width=size, height=size, depth=size, constructionHistory=False,
                                     name=':%s_pixel%d' % (short, index))[0]
                cmds.move(point.x, point.y, point.z, cube)
                cmds.addAttr(cube, longName='pixelNormalColor', attributeType='double3')   # L93-101 rmanCmyColor
                for axis in 'XYZ':
                    cmds.addAttr(cube, longName='pixelNormalColor' + axis, attributeType='double', parent='pixelNormalColor')
                cmds.setAttr(cube + '.pixelNormalColor', abs(normal.x), abs(normal.y), abs(normal.z), type='double3')
                if attach:     # L150-209: follicle at the closest UV, cube rides along
                    u, v = fn.getUVAtPoint(closest, om.MSpace.kWorld)[:2]
                    follicle_shape = cmds.createNode('follicle', name=':%s_pixelFollicle%dShape' % (short, index))
                    follicle = cmds.listRelatives(follicle_shape, parent=True, fullPath=True)[0]
                    cmds.connectAttr(shape + '.outMesh', follicle_shape + '.inputMesh')
                    cmds.connectAttr(shape + '.worldMatrix[0]', follicle_shape + '.inputWorldMatrix')
                    cmds.connectAttr(follicle_shape + '.outTranslate', follicle + '.translate')
                    cmds.connectAttr(follicle_shape + '.outRotate', follicle + '.rotate')
                    cmds.setAttr(follicle_shape + '.parameterU', u)
                    cmds.setAttr(follicle_shape + '.parameterV', v)
                    follicle = cmds.parent(follicle, follicles)[0]
                    cmds.parent(cube, follicle)
                else:
                    cmds.parent(cube, group)
            if follicles:
                cmds.parent(follicles, group)
            result.changed.append(cmds.ls(group, long=True)[0])
            result.details.append('%s：%d 个方块' % (short, len(cells)))
        result.message = '已生成像素方块：' + '；'.join(result.details)
    return result


# ---------------------------------------------------------------- Paint Effects growth

BRUSH = {'brushType': 0, 'globalScale': .2, 'brushWidth': 1, 'stampDensity': 5, 'softness': 1, 'illuminated': 0,
         'castShadows': 0, 'timeClip': 1, 'strokeTime': 0, 'startTime': 0, 'endTime': 1000, 'flowSpeed': 15,
         'tubeSections': 8, 'realLights': 1}           # attachTubesToCurves preset (L619)


def _strokes(nodes):
    cmds = commands()
    result = []
    for node in resolve_nodes(nodes):
        shapes = [node] if cmds.nodeType(node) == 'stroke' else cmds.listRelatives(
            node, allDescendents=True, fullPath=True, type='stroke') or []
        for shape in shapes:
            brush = cmds.listConnections(shape + '.brush', source=True, destination=False, type='brush') or []
            if not brush:
                raise ValueError('笔触没有连接笔刷：' + shape)
            result.append((shape, cmds.ls(brush[0], long=True)[0]))
    if not result:
        raise ValueError('请选择 Paint Effects 笔触。')
    for shape, brush in result:
        _editable([brush])
    return list(dict.fromkeys(result))


def pfx_tubes(flow_speed=15., brush_width=1., color=(1., 1., 1.), nodes=None):
    """Attach a growth brush (timeClip on) to each selected curve; strokes are grouped in PFX_Tubes."""
    cmds = commands()
    curves = _curves(nodes)
    if flow_speed <= 0 or brush_width <= 0:
        raise ValueError('生长速度和笔刷宽度应大于 0。')
    result = MotionResult()
    with atomic_undo_group('PFX tubes'):
        group = cmds.group(empty=True, name=':PFX_Tubes')
        for curve in curves:
            shape = cmds.listRelatives(curve, shapes=True, fullPath=True, noIntermediate=True)[0]
            short = curve.split('|')[-1]
            brush = cmds.createNode('brush', name=':%s_tubeBrush' % short)
            for attr, value in dict(BRUSH, flowSpeed=flow_speed, brushWidth=brush_width).items():
                cmds.setAttr(brush + '.' + attr, value)
            cmds.setAttr(brush + '.color1', *color, type='double3')
            stroke = cmds.createNode('stroke', name=':%s_strokeShape' % short)
            cmds.connectAttr(shape + '.worldSpace[0]', stroke + '.pathCurve[0].curve')
            cmds.connectAttr(brush + '.outBrush', stroke + '.brush')
            cmds.connectAttr('time1.outTime', brush + '.time')
            cmds.setAttr(stroke + '.displayPercent', 100)
            transform = cmds.rename(cmds.listRelatives(stroke, parent=True)[0], ':%s_stroke' % short)
            cmds.parent(transform, group)
            result.changed.append(cmds.ls(transform, long=True)[0])
        result.message = '已为 %d 条曲线添加生长笔触（%s）。' % (len(curves), group)
    return result


def pfx_timing(operation='start_current', value=1., minimum=0., maximum=1., keyed=False, seed=1, nodes=None):
    """Batch edit the brushes of selected strokes (PFX v1.2.2 controls).

    operation: start_current | offset_to_current | flow_speed | reverse_order | width | random_width |
    random_start | random_offset | random_flow | stamp_density | tube_sections | sample_density |
    screen_width_on | screen_width_off | reverse_curves"""
    from maya import mel
    cmds = commands()
    pairs = [] if operation == 'reverse_curves' else _strokes(nodes)
    curves = _curves(nodes) if operation == 'reverse_curves' else []
    if operation.startswith('random') and minimum > maximum:
        raise ValueError('最小值应不大于最大值。')
    if operation in ('flow_speed', 'width', 'stamp_density', 'tube_sections', 'sample_density') and value <= 0:
        raise ValueError('数值应大于 0。')
    fps = mel.eval('currentTimeUnitToFPS()')
    now = cmds.currentTime(query=True) / fps          # startTime is in seconds (L405-420)
    rng = random.Random(seed)
    brushes = [b for _, b in pairs]
    result = MotionResult()
    with atomic_undo_group('PFX timing'):
        if operation == 'start_current':
            for b in brushes:
                cmds.setAttr(b + '.startTime', now)
        elif operation == 'offset_to_current':               # L494-541: earliest start moves to now
            shift = now - min(cmds.getAttr(b + '.startTime') for b in brushes)
            for b in brushes:
                cmds.setAttr(b + '.startTime', cmds.getAttr(b + '.startTime') + shift)
        elif operation == 'flow_speed':                       # L548-566: keep growth phase while changing speed
            for b in brushes:
                ratio = value / cmds.getAttr(b + '.flowSpeed')
                cmds.setAttr(b + '.startTime', cmds.getAttr(b + '.startTime') / ratio)
                cmds.setAttr(b + '.flowSpeed', value)
        elif operation == 'reverse_order':                    # L573-611
            times = [cmds.getAttr(b + '.startTime') for b in brushes]
            for b, t in zip(brushes, reversed(times)):
                cmds.setAttr(b + '.startTime', t)
        elif operation == 'width':
            for b in brushes:
                cmds.setAttr(b + '.brushWidth', value)
                if keyed:
                    cmds.setKeyframe(b, attribute='brushWidth')
        elif operation in ('random_width', 'random_start', 'random_offset', 'random_flow'):   # L787-875
            attr = {'random_width': 'brushWidth', 'random_flow': 'flowSpeed'}.get(operation, 'startTime')
            for b in brushes:
                number = rng.uniform(minimum, maximum)
                if operation == 'random_offset':
                    number += cmds.getAttr(b + '.startTime')
                cmds.setAttr(b + '.' + attr, number)
        elif operation in ('stamp_density', 'tube_sections'):
            attr = {'stamp_density': 'stampDensity', 'tube_sections': 'tubeSections'}[operation]
            for b in brushes:
                cmds.setAttr(b + '.' + attr, int(value) if attr == 'tubeSections' else value)
        elif operation == 'sample_density':
            for shape, _ in pairs:
                _editable([shape])
                cmds.setAttr(shape + '.sampleDensity', value)
        elif operation in ('screen_width_on', 'screen_width_off'):
            for b in brushes:
                cmds.setAttr(b + '.screenspaceWidth', operation == 'screen_width_on')
                if operation == 'screen_width_on':
                    cmds.setAttr(b + '.minPixelWidth', minimum)
                    cmds.setAttr(b + '.maxPixelWidth', maximum)
        elif operation == 'reverse_curves':                    # L697-707
            _editable(curves)
            for curve in curves:
                cmds.reverseCurve(curve, constructionHistory=False, replaceOriginal=True)
        else:
            raise ValueError('操作无效：' + str(operation))
        result.changed = curves or brushes
        result.message = '已对 %d 个对象执行 %s。' % (len(result.changed), operation)
    return result
