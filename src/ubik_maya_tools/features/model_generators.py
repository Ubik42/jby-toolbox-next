"""Curve-driven model generators (batch 031): braid, spiral, cable, hair cards, curve array.

Sources (read only, independently reimplemented, no open licence in any of them):
- braid 1.0, Alexandre Jum (MST_DATA/scripts/JUM/braid.py, 249 lines). __braid (169-218) samples
  a lattice-deformed figure-eight 16 times per loop at three phases 1/3 apart while the eight
  rides the path (__next 76-95); the radius goes from one value to the other (180-211);
  __makeMesh (103-153) extrudes a circle along each strand and converts it to polygons.
- spiral 1.0, Alexandre Jum (MST_DATA/scripts/JUM/spiral.py, 134 lines). __espiral (84-106):
  a degree-1 circle with `smooth` sections rides the path, one CV per step is recorded;
  inverse order (90-93) flips the handedness.
- Wire tools 0.2, Piotr Makal (MST_DATA/plug-ins/wire.py + wiresrc, 2513 lines): node
  wireMeshCreator with polygon/star/line profiles, pattern of sub-profiles, scale, rotate,
  twist and interpolation (wireMeshCreatorNode.py 641-731, 734-973). Maya 2025 ships the same
  design as the native sweepMeshCreator node (sweep plug-in); this module drives that node.
- hairStripsGen 1.0, Abhishek Karmakar (MST_DATA/plug-ins/hairStripsGen.py, 23 lines; logic only
  in hairStripsGenSource.pyc, not decompiled). Behaviour inferred from the command name, the
  plug-in wrapper and the string constants (scalp mesh + closestPointOnMesh, a profile curve,
  nonLinear bend 'curvature', extrude 'rotation'/'scale', nurbsTessellate uNumber/vNumber).
- TreadCreator 0.1.2, Haavard Dalen (MSTools/建模/TreadCreator.mel, 1893 lines). MakeTreadsMain
  (971-1660) duplicates or instances up to ten meshes in a pattern (1181-1202), groups each copy,
  attaches the group to the curve with a motionPath (1323-1407), adds rotate/twist/scale offsets,
  per-copy increments and random values, and keeps twist/scale controls on the curve
  (1246-1290, 1410-1420). Batch 034 adds bank (1271-1276, 1323-1325, 1525-1529), FollowGround with
  FollowNormal (1565-1610), translate offsets and per-axis random rotation / translation
  (1457-1500, 1612-1657) and the DisplayType / LevelOfDetail controls (1284-1290, 1686-1691).
"""
import math
import random

from ..host.scene import atomic_undo_group, commands, resolve_nodes
from .modeling_common import ModelingResult, by_uuid, mesh_fn, mesh_transform, shapes, uuid_of

PROFILE_TYPES = {'round': 0, 'flat': 2, 'rect': 1, 'star': 0}


# --------------------------------------------------------------------------- helpers
def _long(name):
    return commands().ls(name, long=True)[0]


def _make(node_type, name, parent=None):
    cmds = commands()
    kwargs = {'name': name}
    if parent:
        kwargs['parent'] = parent
    return by_uuid(uuid_of(cmds.createNode(node_type, **kwargs)))


def _reparent(node, parent):
    uuid = uuid_of(node)
    commands().parent(node, parent, relative=True)
    return by_uuid(uuid)


def _curve_transforms(nodes, curve='', label='请选择 NURBS 曲线。'):
    """Path curves from the loaded name, else from the selection (transforms with nurbsCurve)."""
    cmds = commands()
    names = [curve] if curve else resolve_nodes(nodes)
    result = []
    for name in names:
        found = cmds.ls(name, long=True) or []
        if len(found) != 1:
            raise ValueError(f'曲线不存在或名字对应多个节点：{name}')
        node = found[0]
        if cmds.nodeType(node) == 'nurbsCurve':
            node = cmds.listRelatives(node, parent=True, fullPath=True)[0]
        if shapes(node, 'nurbsCurve'):
            result.append(node)
        elif curve:
            raise ValueError(f'不是 NURBS 曲线：{name}')
    if not result:
        raise ValueError(label)
    return list(dict.fromkeys(result))


def _curve_fn(curve):
    from maya.api import OpenMaya as om
    selection = om.MSelectionList()
    selection.add(shapes(curve, 'nurbsCurve')[0])
    return om.MFnNurbsCurve(selection.getDagPath(0))


def _samples(fn, fractions):
    """World point and unit tangent at fractions of the arc length."""
    from maya.api import OpenMaya as om
    length = fn.length()
    if length < 1e-9:
        raise ValueError('曲线长度为 0。')
    out = []
    for f in fractions:
        param = fn.findParamFromLength(min(max(f, 0.0), 1.0) * length * 0.999999)
        point = fn.getPointAtParam(param, om.MSpace.kWorld)
        out.append((om.MVector(point), fn.tangent(param, om.MSpace.kWorld).normal()))
    return out


def _frames(samples):
    """Parallel-transport frames (point, tangent, normal, binormal); no flips at vertical tangents.

    The original tools aim the profile with angleBetween from +Y to the tangent (braid.py 80-95),
    which spins at random where the path turns; transport keeps the cross-section steady.
    """
    from maya.api import OpenMaya as om
    first = samples[0][1]
    up = om.MVector(0, 1, 0) if abs(first.y) < 0.99 else om.MVector(0, 0, 1)
    normal = (up - first * (up * first)).normal()
    frames, previous = [], first
    for point, tangent in samples:
        normal = normal.rotateBy(om.MQuaternion(previous, tangent))
        normal = (normal - tangent * (normal * tangent)).normal()
        frames.append((point, tangent, normal, tangent ^ normal))
        previous = tangent
    return frames


def _load_sweep():
    cmds = commands()
    if not cmds.pluginInfo('sweep', query=True, loaded=True):
        cmds.loadPlugin('sweep', quiet=True)


def _shade(mesh):
    commands().sets(mesh, edit=True, forceElement='initialShadingGroup')


def _sweep(curve, name, parent, attrs):
    """Native sweepMeshCreator on a curve; the mesh ignores parent transforms (world-space input)."""
    cmds = commands()
    node = _make('sweepMeshCreator', name + '_sweep')
    transform = _make('transform', name, parent)
    cmds.setAttr(transform + '.inheritsTransform', False)
    mesh = _make('mesh', name + 'Shape', transform)
    cmds.connectAttr(shapes(curve, 'nurbsCurve')[0] + '.worldSpace[0]', node + '.inCurveArray[0]')
    cmds.connectAttr(node + '.outMeshArray[0]', mesh + '.inMesh')
    for attr, value in attrs.items():
        cmds.setAttr(node + '.' + attr, value)
    _shade(mesh)
    return transform, node


def _check_positive(**values):
    for label, value in values.items():
        if value <= 0:
            raise ValueError(f'{label}必须大于 0。')


def _strand_curve(points, name, parent):
    cmds = commands()
    curve = cmds.curve(point=[tuple(p) for p in points], degree=3, name=name)
    return _reparent(_long(curve), parent)


# --------------------------------------------------------------------------- braid
def create_braid(curve='', loops=10.0, samples=16, radius_a=1.0, radius_b=1.0, offset=0.0, random_amount=0.0,
                 reverse=False, tube_radius=0.0, tube_sides=8, seed=0, nodes=None):
    """Three braided strand curves along each path curve; optional tubes (braid.py 49-218)."""
    cmds = commands()
    _check_positive(**{'循环数': loops, '半径 A': radius_a, '半径 B': radius_b})
    if samples < 4:
        raise ValueError('每圈采样数至少为 4。')
    if not 0 <= random_amount < 1:
        raise ValueError('随机量应在 0 到 1 之间。')
    paths = _curve_transforms(nodes, curve)
    if tube_radius > 0:
        _load_sweep()
    rng = random.Random(seed)
    out = ModelingResult()
    with atomic_undo_group('创建编织线'):
        for path in paths:
            steps = max(4, int(round(samples * loops)))
            fractions = [i / steps for i in range(steps + 1)]
            if reverse:   # braid.py 193-195 reverses the path curve in place; here only sampling turns
                fractions = [1 - f for f in fractions]
            frames = _frames(_samples(_curve_fn(path), fractions))
            leaf = path.split('|')[-1]
            group = _make('transform', leaf + '_braid_grp')
            strands = [[], [], []]
            for i, (point, _tangent, normal, binormal) in enumerate(frames):
                radius = radius_a + (radius_b - radius_a) * i / steps
                for k in range(3):   # three phases 1/3 apart (braid.py 204-206)
                    angle = 2 * math.pi * (i / samples + k / 3.0 + offset / 360.0)
                    x = radius * math.sin(angle) * rng.uniform(1 - random_amount, 1)
                    y = radius * 0.5 * math.sin(2 * angle) * rng.uniform(1 - random_amount, 1)
                    strands[k].append(point + normal * x + binormal * y)
            for k, points in enumerate(strands):
                strand = _strand_curve(points, f'{leaf}_braid{k + 1}_crv', group)
                out.details.append(strand)
                if tube_radius > 0:
                    tube, _ = _sweep(strand, f'{leaf}_braid{k + 1}_geo', group,
                                     {'sweepProfileType': 0, 'profilePolySides': tube_sides,
                                      'scaleProfileX': tube_radius, 'taper': radius_b / radius_a,
                                      'capsEnable': True, 'createUVs': 1})
                    cmds.setAttr(strand + '.visibility', False)
                    out.details.append(tube)
            out.changed.append(group)
    out.message = f'已为 {len(paths)} 条曲线创建编织线' + ('和模型。' if tube_radius > 0 else '。')
    return out


# --------------------------------------------------------------------------- spiral
def create_spiral(curve='', loops=10.0, sides=8, radius=1.0, offset=0.0, random_amount=0.0, reverse=False,
                  tube_radius=0.0, tube_sides=8, seed=0, nodes=None):
    """Helix curve wound around each path curve (spiral.py 48-106); optional tube."""
    cmds = commands()
    _check_positive(**{'循环数': loops, '半径': radius})
    if sides < 3:
        raise ValueError('每圈点数至少为 3。')
    if not 0 <= random_amount < 1:
        raise ValueError('随机量应在 0 到 1 之间。')
    paths = _curve_transforms(nodes, curve)
    if tube_radius > 0:
        _load_sweep()
    rng = random.Random(seed)
    direction = -1 if reverse else 1
    out = ModelingResult()
    with atomic_undo_group('创建螺旋线'):
        for path in paths:
            steps = max(4, int(round(sides * loops)))
            frames = _frames(_samples(_curve_fn(path), [i / steps for i in range(steps + 1)]))
            points = []
            for i, (point, _tangent, normal, binormal) in enumerate(frames):
                angle = direction * 2 * math.pi * i / sides + math.radians(offset)
                x = radius * math.cos(angle) * rng.uniform(1 - random_amount, 1)
                y = radius * math.sin(angle) * rng.uniform(1 - random_amount, 1)
                points.append(point + normal * x + binormal * y)
            leaf = path.split('|')[-1]
            group = _make('transform', leaf + '_spiral_grp')
            helix = _strand_curve(points, leaf + '_spiral_crv', group)
            out.details.append(helix)
            if tube_radius > 0:
                tube, _ = _sweep(helix, leaf + '_spiral_geo', group,
                                 {'sweepProfileType': 0, 'profilePolySides': tube_sides,
                                  'scaleProfileX': tube_radius, 'capsEnable': True, 'createUVs': 1})
                cmds.setAttr(helix + '.visibility', False)
                out.details.append(tube)
            out.changed.append(group)
    out.message = f'已为 {len(paths)} 条曲线创建螺旋线。'
    return out


# --------------------------------------------------------------------------- cable
def _sag_curves(transforms, sag, points, group):
    """One curve per consecutive pair of objects, dropping `sag` units along -Y at mid-span."""
    from maya.api import OpenMaya as om
    cmds = commands()
    curves = []
    ends = [om.MVector(*cmds.xform(t, query=True, worldSpace=True, rotatePivot=True)) for t in transforms]
    for index, (a, b) in enumerate(zip(ends, ends[1:])):
        if (b - a).length() < 1e-9:
            raise ValueError('两个端点位置相同，无法生成线缆。')
        pts = []
        for i in range(points + 1):
            t = i / points
            p = a + (b - a) * t
            pts.append((p.x, p.y - sag * 4 * t * (1 - t), p.z))
        curve = cmds.curve(editPoint=pts, degree=3, name=f'cable{index + 1}_crv')
        curves.append(_reparent(_long(curve), group))
    return curves


def create_cable(profile='round', radius=0.2, sides=8, strands=1, strand_scale=0.5, twist=0.0, taper=1.0,
                 segments=0, sag=0.0, sag_points=12, nodes=None):
    """Cable meshes on selected curves, or sagging cables between selected objects.

    Wire tools (wireMeshCreatorNode.py 641-731) becomes one native sweepMeshCreator per curve:
    profile, radius, sides, pattern (several strands), twist and taper stay editable on the node.
    """
    cmds = commands()
    if profile not in PROFILE_TYPES:
        raise ValueError(f'未知截面：{profile}')
    _check_positive(**{'半径': radius})
    if sides < 3 or strands < 1 or sag_points < 2:
        raise ValueError('边数至少为 3，股数至少为 1，下垂采样至少为 2。')
    items = resolve_nodes(nodes)
    curves, anchors = [], []
    for node in items:
        if cmds.nodeType(node) == 'nurbsCurve':
            node = cmds.listRelatives(node, parent=True, fullPath=True)[0]
        if shapes(node, 'nurbsCurve'):
            curves.append(node)
        elif cmds.objectType(node, isAType='transform'):
            anchors.append(node)
    if not curves and len(anchors) < 2:
        raise ValueError('请选择曲线，或按顺序选择至少两个物体作为线缆端点。')
    _load_sweep()
    attrs = {'sweepProfileType': PROFILE_TYPES[profile], 'profilePolySides': sides,
             'profilePolyType': 1 if profile == 'star' else 0, 'scaleProfileX': radius, 'twist': twist,
             'taper': taper, 'capsEnable': profile != 'flat', 'createUVs': 1}
    if strands > 1:
        attrs.update({'patternEnable': True, 'patternDistribution': 0, 'patternNumberOfElements': strands,
                      'patternScaleElementsX': strand_scale})
    if segments > 0:
        attrs.update({'interpolationMode': 1, 'interpolationSteps': segments})
    out = ModelingResult()
    with atomic_undo_group('创建线缆'):
        group = _make('transform', 'cable_grp')
        if not curves:
            curves = _sag_curves(anchors, sag, sag_points, group)
            out.details.extend(curves)
        for curve in curves:
            mesh, _ = _sweep(curve, curve.split('|')[-1].replace('_crv', '') + '_cable', group, attrs)
            out.details.append(mesh)
        out.changed.append(group)
    out.message = f'已创建 {len(curves)} 条线缆；截面、半径、股数等可在 sweepMeshCreator 节点上继续修改。'
    return out


# --------------------------------------------------------------------------- hair cards
def create_hair_cards(scalp='', width=1.0, taper=0.2, width_segments=2, length_segments=10, curvature=0.0,
                      twist=0.0, flip=False, nodes=None):
    """One polygon card per curve: arched profile at the root, extrude along the curve, tessellate.

    Inferred from hairStripsGenSource.pyc constants: the card faces the scalp normal at the root
    (closestPointOnMesh), 'curvature' bends the profile, extrude 'scale' is the tip taper and
    'rotation' the twist; nurbsTessellate uNumber/vNumber set the segments and give 0-1 UVs.
    """
    from maya.api import OpenMaya as om
    cmds = commands()
    _check_positive(**{'宽度': width})
    if width_segments < 1 or length_segments < 1 or taper < 0:
        raise ValueError('分段数至少为 1，尖端缩放不能为负。')
    items = resolve_nodes(nodes)
    curves = [n for n in _curve_transforms(items, label='请选择毛发曲线。')]
    if not scalp:   # hairStrips: select hair curves and one scalp mesh
        meshes = [n for n in items if cmds.objectType(n, isAType='transform') and shapes(n, 'mesh')]
        scalp = meshes[0] if len(meshes) == 1 else ''
    scalp_fn = None
    if scalp:
        scalp_fn = mesh_fn(mesh_transform(scalp, '头皮模型'))
    out = ModelingResult()
    with atomic_undo_group('曲线生成毛发面片'):
        group = _make('transform', 'hairCards_grp')
        source = _make('transform', 'hairCards_src', group)
        cmds.setAttr(source + '.visibility', False)
        for curve in curves:
            frame = _frames(_samples(_curve_fn(curve), [0.0, 0.01]))[0]
            root, tangent, normal = frame[0], frame[1], frame[2]
            if scalp_fn:
                normal = om.MVector(scalp_fn.getClosestPointAndNormal(om.MPoint(root), om.MSpace.kWorld)[1])
                normal = (normal - tangent * (normal * tangent))
                if normal.length() < 1e-6:
                    normal = frame[2]
                normal.normalize()
            side = (tangent ^ normal).normal() * (width / 2.0)
            if flip:
                side = -side
            bulge = normal * (curvature * width / 2.0)   # quadratic arc: its middle stays on the root
            profile = cmds.curve(degree=2, point=[tuple(root - side - bulge), tuple(root + bulge),
                                                  tuple(root + side - bulge)],
                                 name=curve.split('|')[-1] + '_cardProfile')
            profile = _reparent(_long(profile), source)
            cmds.xform(profile, worldSpace=True, pivots=tuple(root))
            surface, extrude = cmds.extrude(profile, curve, constructionHistory=True, range=False, polygon=0,
                                            extrudeType=2, useComponentPivot=1, fixedPath=True,
                                            useProfileNormal=True, rotation=twist, scale=taper,
                                            reverseSurfaceIfPathReversed=True)
            surface = _reparent(_long(surface), source)
            card, tess = cmds.nurbsToPoly(surface, constructionHistory=True, format=2, polygonType=1,
                                          uType=2, uNumber=width_segments + 1, vType=2,
                                          vNumber=length_segments + 1, matchNormalDir=True,
                                          name=curve.split('|')[-1] + '_card')
            card = _reparent(_long(card), group)
            _shade(shapes(card, 'mesh')[0])
            out.details.append(card)
        out.changed.append(group)
    out.message = (f'已为 {len(curves)} 条曲线生成毛发面片。宽度与弯曲写在 hairCards_src 下的截面曲线上，'
                   '尖端缩放与扭转在 extrude 节点，分段在 nurbsTessellate 节点。')
    return out


# --------------------------------------------------------------------------- curve array
AXIS_INDEX = {'X': 0, 'Y': 1, 'Z': 2}


def _pick(index, count, change_after, rng, order):
    """Source index for copy `index` (0-based); TreadCreator.mel 1181-1202."""
    if count == 1:
        return 0
    if order == 'random':
        return rng.randrange(count)
    cycle = (count - 1) + change_after
    j = index % cycle
    return 0 if j < change_after else j - change_after + 1


DISPLAY_TYPES = {'normal': 0, 'template': 1, 'reference': 2}
LEVELS_OF_DETAIL = {'full': 0, 'bounding_box': 1}


def _enum_control(node, name, labels, value, target):
    """Enum attribute on `node` driving drawing override `target` (TreadCreator.mel 1284-1285, 1687-1691)."""
    cmds = commands()
    cmds.addAttr(node, longName=name, attributeType='enum', enumName=':'.join(labels), keyable=True)
    cmds.setAttr(node + '.' + name, value)
    cmds.connectAttr(node + '.' + name, node + '.' + target)


def _follow_ground(item, ground_shape, up_axis, front_axis, follow_normal, name):
    """Child of `item` that slides along the up axis onto the ground (TreadCreator.mel 1565-1610).

    The original puts a locator under the path group, geometry-constrains it to the ground, limits
    its two other local axes to 0 (transformLimits 1585-1586) and recalibrates by scrubbing 60 frames
    (1711-1719). Here closestPointOnMesh gives the same closest-point result without the iteration:
    the hit point is brought into the item's space and only its up-axis component is used.
    FollowNormal (1589-1600) is a normalConstraint that keeps the front axis along the path.
    """
    cmds = commands()
    follow = _make('transform', name + '_ground', item)
    position = _make('decomposeMatrix', name + '_groundPos')
    closest = _make('closestPointOnMesh', name + '_groundHit')
    local = _make('pointMatrixMult', name + '_groundLocal')
    cmds.connectAttr(item + '.worldMatrix[0]', position + '.inputMatrix')
    cmds.connectAttr(ground_shape + '.worldMesh[0]', closest + '.inMesh')
    cmds.connectAttr(ground_shape + '.worldMatrix[0]', closest + '.inputMatrix')
    cmds.connectAttr(position + '.outputTranslate', closest + '.inPosition')
    cmds.connectAttr(closest + '.position', local + '.inPoint')
    cmds.connectAttr(item + '.worldInverseMatrix[0]', local + '.inMatrix')
    axis = 'XYZ'[AXIS_INDEX[up_axis]]
    cmds.connectAttr(local + '.output' + axis, follow + '.translate' + axis)
    if follow_normal:
        vectors = {'X': (1, 0, 0), 'Y': (0, 1, 0), 'Z': (0, 0, 1)}
        cmds.normalConstraint(ground_shape, follow, aimVector=vectors[up_axis], upVector=vectors[front_axis],
                              worldUpType='objectrotation', worldUpObject=item, worldUpVector=vectors[front_axis])
    return follow


def array_on_curve(curve='', count=0, spacing=0.0, front_axis='X', up_axis='Y', inverse_front=False,
                   inverse_up=False, order='sequence', change_after=1, rotate_x=0.0, rotate_y=0.0, rotate_z=0.0,
                   twist=0.0, twist_step=0.0, scale=1.0, scale_step=0.0, random_position=0.0, random_twist=0.0,
                   random_scale=0.0, seed=0, instance=True, nodes=None, translate_x=0.0, translate_y=0.0,
                   translate_z=0.0, random_rotate_x=0.0, random_rotate_y=0.0, random_rotate_z=0.0,
                   random_translate_x=0.0, random_translate_y=0.0, random_translate_z=0.0, bank=False,
                   bank_scale=1.0, bank_limit=90.0, ground='', follow_normal=False, display_type='normal',
                   level_of_detail='full'):
    """Copies of the selected meshes riding the curve on motion paths (TreadCreator MakeTreadsMain)."""
    cmds = commands()
    if front_axis not in AXIS_INDEX or up_axis not in AXIS_INDEX or front_axis == up_axis:
        raise ValueError('前方轴和上方轴必须是 X、Y、Z 中两个不同的轴。')
    if order not in ('sequence', 'random'):
        raise ValueError(f'未知排列方式：{order}')
    if change_after < 1 or count < 0 or scale <= 0 or not 0 <= random_position <= 100 or random_scale < 0:
        raise ValueError('数量不能为负，缩放必须大于 0，重复次数至少为 1，随机位置在 0–100 之间。')
    if display_type not in DISPLAY_TYPES or level_of_detail not in LEVELS_OF_DETAIL:
        raise ValueError(f'未知显示类型或细节级别：{display_type} / {level_of_detail}')
    random_rotate = (random_rotate_x, random_rotate_y, random_rotate_z)
    random_translate = (random_translate_x, random_translate_y, random_translate_z)
    if min(random_rotate + random_translate) < 0 or bank_limit < 0:
        raise ValueError('逐轴随机量和倾斜限制不能为负。')
    ground_node = mesh_transform(ground, '地面模型') if ground else None
    items = resolve_nodes(nodes)
    path = _curve_transforms(items, curve, '请载入或选择路径曲线。')[-1]
    pieces = [n for n in items if n not in (path, ground_node) and cmds.objectType(n, isAType='transform')
              and not shapes(n, 'nurbsCurve')]
    ground_shape = shapes(ground_node, 'mesh')[0] if ground_node else None
    if not pieces:
        raise ValueError('请选择要沿曲线阵列的模型（可多选，按选择顺序排列）。')
    fn = _curve_fn(path)
    if count == 0:   # CalculateAmount: arc length / piece length (TreadCreator.mel 1150-1160)
        box = cmds.xform(pieces[0], query=True, boundingBox=True, objectSpace=True)
        axis = AXIS_INDEX[front_axis]
        size = (box[axis + 3] - box[axis]) * cmds.getAttr(pieces[0] + '.scale')[0][axis] * scale + spacing
        if size <= 1e-6:
            raise ValueError('模型沿前方轴的长度加间距必须大于 0。')
        count = max(1, int(fn.length() // size))
    from maya.api import OpenMaya as om
    closed = fn.form != om.MFnNurbsCurve.kOpen
    rng = random.Random(seed)
    shape = shapes(path, 'nurbsCurve')[0]
    leaf = path.split('|')[-1]
    out = ModelingResult()
    with atomic_undo_group('沿曲线阵列模型'):
        group = _make('transform', leaf + '_array_grp')
        cmds.addAttr(group, longName='twist', attributeType='double', keyable=True, defaultValue=twist)
        cmds.addAttr(group, longName='pieceScale', attributeType='double', keyable=True, defaultValue=1.0)
        if bank:   # TreadCreator.mel 1271-1276: bank values live on the controller, motion paths follow
            cmds.addAttr(group, longName='bankScale', attributeType='double', keyable=True, defaultValue=bank_scale)
            cmds.addAttr(group, longName='bankLimit', attributeType='double', keyable=True, defaultValue=bank_limit)
        cmds.setAttr(group + '.overrideEnabled', True)
        _enum_control(group, 'displayType', ('Normal', 'Template', 'Reference'), DISPLAY_TYPES[display_type],
                      'overrideDisplayType')
        _enum_control(group, 'levelOfDetail', ('Full', 'BoundingBox'), LEVELS_OF_DETAIL[level_of_detail],
                      'overrideLevelOfDetail')
        for i in range(count):
            u = i / count if closed else (i / (count - 1) if count > 1 else 0.0)
            if random_position:   # TreadCreator.mel 1402-1406
                u = rng.random() * random_position / 100.0 + u * (1 - random_position / 100.0)
            piece = pieces[_pick(i, len(pieces), change_after, rng, order)]
            item = _make('transform', f'{leaf}_{i + 1}', group)
            cmds.setAttr(item + '.inheritsTransform', False)
            holder = _follow_ground(item, ground_shape, up_axis, front_axis, follow_normal,
                                    f'{leaf}_{i + 1}') if ground_shape else item
            copy = (cmds.instance(piece) if instance else cmds.duplicate(piece, returnRootsOnly=True))[0]
            copy = _reparent(_long(copy), holder)
            copy = by_uuid(uuid_of(cmds.rename(copy, f'{leaf}_{i + 1}_GEO')))
            # Offsets and per-axis random rotation/translation on the copy (TreadCreator.mel 1457-1500, 1636-1657).
            jitter_r = [rng.uniform(-a, a) if a else 0.0 for a in random_rotate]
            jitter_t = [rng.uniform(-a, a) if a else 0.0 for a in random_translate]
            cmds.setAttr(copy + '.translate', translate_x + jitter_t[0], translate_y + jitter_t[1],
                         translate_z + jitter_t[2])
            base_rotate = cmds.getAttr(copy + '.rotate')[0]
            cmds.setAttr(copy + '.rotate', base_rotate[0] + rotate_x + jitter_r[0],
                         base_rotate[1] + rotate_y + jitter_r[1], base_rotate[2] + rotate_z + jitter_r[2])
            factor = scale * (1 + scale_step * i) * (1 + rng.uniform(-random_scale, random_scale))
            base_scale = [v * factor for v in cmds.getAttr(copy + '.scale')[0]]
            multiply = _make('multiplyDivide', f'{leaf}_{i + 1}_scale')
            cmds.setAttr(multiply + '.input1', *base_scale)
            for axis in 'XYZ':
                cmds.connectAttr(group + '.pieceScale', multiply + '.input2' + axis)
            cmds.connectAttr(multiply + '.output', copy + '.scale')
            motion = _make('motionPath', f'{leaf}_{i + 1}_motionPath')
            cmds.connectAttr(shape + '.worldSpace[0]', motion + '.geometryPath')
            cmds.connectAttr(path + '.worldMatrix[0]', motion + '.worldUpMatrix')
            for attr, value in (('fractionMode', True), ('follow', True), ('frontAxis', AXIS_INDEX[front_axis]),
                                ('upAxis', AXIS_INDEX[up_axis]), ('worldUpType', 2), ('inverseFront', inverse_front),
                                ('inverseUp', inverse_up), ('uValue', u)):
                cmds.setAttr(motion + '.' + attr, value)
            if bank:   # pathAnimation -bank -bs -bt (1323-1325), driven by the controller (1525-1529)
                cmds.setAttr(motion + '.bank', True)
                cmds.connectAttr(group + '.bankScale', motion + '.bankScale')
                cmds.connectAttr(group + '.bankLimit', motion + '.bankLimit')
            add = _make('addDoubleLinear', f'{leaf}_{i + 1}_twist')
            cmds.connectAttr(group + '.twist', add + '.input1')
            cmds.setAttr(add + '.input2', twist_step * i + rng.uniform(-random_twist, random_twist))
            cmds.connectAttr(add + '.output', motion + '.frontTwist')
            cmds.connectAttr(motion + '.allCoordinates', item + '.translate')
            cmds.connectAttr(motion + '.rotate', item + '.rotate')
            cmds.connectAttr(motion + '.rotateOrder', item + '.rotateOrder')
            out.details.append(item)
        out.changed.append(group)
    extra = ('、bankScale、bankLimit' if bank else '') + '、displayType、levelOfDetail'
    out.message = (f'已沿 {leaf} 阵列 {count} 个模型；组上的 twist、pieceScale{extra} 属性控制整体扭转、缩放'
                   f'{"、倾斜" if bank else ""}和显示方式，编辑曲线后模型跟随'
                   f'{"，副本沿上方轴贴合地面" if ground_shape else ""}。')
    return out
