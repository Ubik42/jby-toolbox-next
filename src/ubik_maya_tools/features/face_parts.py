"""Facial rig parts that batch 033 left out: lips with mouth shapes, eyelids, cheeks, tongue and teeth (batch 037).

Source (read only, independently re-implemented): 萌芽神级表情插件, MST_DATA/scripts/face (17 Python 2 / pymel
files, no author or licence text). The original finds about 30 fixed guide and rig names
(actions.find_node_by_name, |FaceGroup|... paths). Here every entry takes its guides from the form or the selection
(edge lines, curves, vertices or locators) and builds an independent rig under <prefix>_Rig.

- lip.py 311-606: 24 mouth shapes on a fixed internal polygon, driven by set driven keys (dv 0 -> +-10) from a
  shape panel. Here the shapes act on 12 lip driver points; the panel values and offsets are the module tables
  LIP_SHAPES / LIP_DRIVERS / LIP_PRODUCTS, and the drive range is the driveRange attribute.
- lip.py 112-208 / 231-247: corner controls with falloff, zip, jaw follow.
- eye.py 44-320, 489-505: eyelid surface, lid controls, up/down collision, eye follow.
- jaw.py 45-79, bulge.py 116-128, check.py 78-117: cheek puff / cheek controls with jaw follow and volume.
- jaw.py 82-125: tongue chain. jaw.py 8-27: upper and lower teeth controls.
The preset weight tables (face/weights/*.json) only fit the original's generated planes and are not migrated.
"""
import math

from ..host.scene import atomic_undo_group, commands, resolve_nodes
from .face_rig import FaceRigResult, _free_name, _guide_curves
from .joints import name_value, positive
from .mixamo_rig import _add, _control as _preset_control, _frame, _joint_frame, _lock, _long, _om, _pos


# ------------------------------------------------------------------ original data (lip.py)
LIP_FRACTIONS = (0, 1 / 12, 1 / 4, 1 / 2, 3 / 4, 11 / 12, 1)  # lip.py 51: seven points per lip, right corner first
_Z = [0] * 7


def _both(row):
    return row + row


def _up(row):
    return row + _Z


def _dn(row):
    return _Z + row


def _shape(u=None, v=None, offset=None, roll=None):
    """14 values per channel: upper lip right -> left, then lower lip right -> left."""
    return tuple(list(x) if x else _Z + _Z for x in (u, v, offset, roll))


# lip.py 456-592 (uv_data, offset_rolls): u in quarter mouth widths, v and offset in shape heights, roll in degrees.
LIP_SHAPES = {
    'RtUp': _shape(v=_both([1, .6, .2, 0, 0, 0, 0])), 'RtDn': _shape(v=_both([-1, -.6, -.2, 0, 0, 0, 0])),
    'RtIn': _shape(u=_both([1, .85, .5, 0, 0, 0, 0])), 'RtOt': _shape(u=_both([-1, -.85, -.5, 0, 0, 0, 0])),
    'LfUp': _shape(v=_both([0, 0, 0, 0, .2, .6, 1])), 'LfDn': _shape(v=_both([0, 0, 0, 0, -.2, -.6, -1])),
    'LfOt': _shape(u=_both([0, 0, 0, 0, .5, .85, 1])), 'LfIn': _shape(u=_both([0, 0, 0, 0, -.5, -.85, -1])),
    'MdUp': _shape(v=_both([.5, .6, .9, 1, .9, .6, .5])), 'MdDn': _shape(v=_both([-.5, -.6, -.9, -1, -.9, -.6, -.5])),
    'MdRt': _shape(u=_both([-.5, -.6, -.9, -1, -.9, -.6, -.5])), 'MdLf': _shape(u=_both([.5, .6, .9, 1, .9, .6, .5])),
    'DnLf': _shape(v=_dn([0, -.3, -1, -.5, 0, 0, 0])), 'DnRt': _shape(v=_dn([0, 0, 0, -.5, -1, -.3, 0])),
    'UpLf': _shape(v=_up([0, .3, 1, .5, 0, 0, 0])), 'UpRt': _shape(v=_up([0, 0, 0, .5, 1, .3, 0])),
    'RtUpU': _shape(v=_up([0, 0, .16, .09, 0, 0, 0]), offset=_up([0, 0, .3, .25, 0, 0, 0]), roll=_up([0, 0, -35, -30, 0, 0, 0])),
    'LfUpU': _shape(v=_up([0, 0, 0, .09, .16, 0, 0]), offset=_up([0, 0, 0, .25, .3, 0, 0]), roll=_up([0, 0, 0, -30, -35, 0, 0])),
    'RtDnU': _shape(v=_dn([0, 0, -.16, -.09, 0, 0, 0]), offset=_dn([0, 0, .3, .25, 0, 0, 0]), roll=_dn([0, 0, 35, 30, 0, 0, 0])),
    'LfDnU': _shape(v=_dn([0, 0, 0, -.09, -.16, 0, 0]), offset=_dn([0, 0, 0, .25, .3, 0, 0]), roll=_dn([0, 0, 0, 30, 35, 0, 0])),
    'RtUpE': _shape(v=_up([0, -.02, -.08, -.04, 0, 0, 0]), offset=_up([0, 0, -.2, -.1, 0, 0, 0]), roll=_up([0, 0, 20, 10, 0, 0, 0])),
    'LfUpE': _shape(v=_up([0, 0, 0, -.04, -.08, -.02, 0]), offset=_up([0, 0, 0, -.1, -.2, 0, 0]), roll=_up([0, 0, 0, 10, 20, 0, 0])),
    'RtDnE': _shape(v=_dn([0, .02, .08, .04, 0, 0, 0]), offset=_dn([0, 0, -.2, -.1, 0, 0, 0]), roll=_dn([0, 0, -20, -10, 0, 0, 0])),
    # lip.py 549-552 keeps the original's asymmetric 0.08, 0.08 values.
    'LfDnE': _shape(v=_dn([0, 0, 0, .08, .08, .02, 0]), offset=_dn([0, 0, 0, -.1, -.2, 0, 0]), roll=_dn([0, 0, 0, -10, -20, 0, 0])),
}
# lip.py 363-411: (shape, panel control, attribute, direction). Weight = value / (direction * driveRange), clamped 0..1;
# several drivers of one shape add up before the clamp (set_lip_sdk 299-308).
LIP_DRIVERS = [
    ('LfUp', 'lf', 'ty', 1), ('LfDn', 'lf', 'ty', -1), ('LfOt', 'lf', 'tx', 1), ('LfIn', 'lf', 'tx', -1),
    ('LfUpE', 'lf', 'tx', 1), ('LfDnE', 'lf', 'tx', 1), ('LfUpU', 'lf', 'tx', -1), ('LfDnU', 'lf', 'tx', -1),
    ('RtUp', 'rt', 'ty', 1), ('RtDn', 'rt', 'ty', -1), ('RtOt', 'rt', 'tx', 1), ('RtIn', 'rt', 'tx', -1),
    ('RtUpE', 'rt', 'tx', 1), ('RtDnE', 'rt', 'tx', 1), ('RtUpU', 'rt', 'tx', -1), ('RtDnU', 'rt', 'tx', -1),
    ('LfIn', 'md', 'tz', 1), ('RtIn', 'md', 'tz', 1), ('LfOt', 'md', 'tz', -1), ('RtOt', 'md', 'tz', -1),
    ('LfUpU', 'md', 'tz', 1), ('LfDnU', 'md', 'tz', 1), ('RtUpU', 'md', 'tz', 1), ('RtDnU', 'md', 'tz', 1),
    ('LfUpE', 'md', 'tz', -1), ('LfDnE', 'md', 'tz', -1), ('RtUpE', 'md', 'tz', -1), ('RtDnE', 'md', 'tz', -1),
    ('MdUp', 'md', 'ty', 1), ('MdDn', 'md', 'ty', -1), ('MdLf', 'md', 'tx', 1), ('MdRt', 'md', 'tx', -1),
    ('RtUpU', 'up', 'tz', 1), ('LfUpU', 'up', 'tz', 1), ('RtUpE', 'up', 'tz', -1), ('LfUpE', 'up', 'tz', -1),
    ('RtDnU', 'dn', 'tz', 1), ('LfDnU', 'dn', 'tz', 1), ('RtDnE', 'dn', 'tz', -1), ('LfDnE', 'dn', 'tz', -1),
]
# lip.py 413-420: weight = fade(tx) * ty / driveRange, fade 1 at tx = 0 and 0 at tx = direction * driveRange.
LIP_PRODUCTS = [('UpRt', 'up', -1), ('UpLf', 'up', 1), ('DnRt', 'dn', -1), ('DnLf', 'dn', 1)]
LIP_SHAPE_NAMES = ['LfUp', 'LfDn', 'LfOt', 'LfIn', 'RtUp', 'RtDn', 'RtOt', 'RtIn', 'LfUpU', 'LfDnU', 'RtUpU', 'RtDnU',
                   'LfUpE', 'LfDnE', 'RtUpE', 'RtDnE', 'MdUp', 'MdDn', 'MdLf', 'MdRt', 'UpLf', 'UpRt', 'DnLf', 'DnRt']


# ------------------------------------------------------------------ helpers
def _vec(x=0., y=0., z=0.):
    return _om().MVector(x, y, z)


def _axes():
    return _vec(1, 0, 0), _vec(0, 1, 0), _vec(0, 0, 1)


def _place(node, matrix):
    """Set a world matrix through local channels. `xform -worldSpace -matrix` on a parented node replays wrongly
    on redo (it writes the world values as local ones), plain setAttr replays exactly."""
    cmds = commands(); om = _om()
    parent = cmds.listRelatives(node, parent=True, fullPath=True)
    inverse = om.MMatrix(cmds.getAttr(parent[0] + '.worldInverseMatrix[0]')) if parent else om.MMatrix()
    local = om.MTransformationMatrix(om.MMatrix(matrix) * inverse)
    rotation = local.rotation()
    cmds.setAttr(node + '.translate', *local.translation(om.MSpace.kTransform))
    cmds.setAttr(node + '.rotate', *(math.degrees(a) for a in (rotation.x, rotation.y, rotation.z)))
    cmds.setAttr(node + '.scale', *local.scale(om.MSpace.kTransform))


def _control(name, style, size, parent, matrix, color, axis=None):
    ctrl, offset = _preset_control(name, style, size, parent, matrix, color, axis)
    _place(offset, matrix)
    return ctrl, offset


def _grp(name, parent=None, position=None):
    cmds = commands()
    kwargs = {'name': ':' + name}
    if parent:
        kwargs['parent'] = parent
    node = _long(cmds.createNode('transform', **kwargs))
    if position is not None:
        cmds.xform(node, worldSpace=True, translation=list(position))
    return node


def _util(kind, name, **values):
    cmds = commands()
    node = cmds.createNode(kind, name=':' + name)
    for attr, value in values.items():
        if isinstance(value, (tuple, list)):
            cmds.setAttr(node + '.' + attr, *value)
        else:
            cmds.setAttr(node + '.' + attr, value)
    return node


def _connect(source, target):
    commands().connectAttr(source, target, force=True)


def _int(value, label, low, high):
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ValueError(f'{label}应为 {low} 到 {high} 的整数。')
    return value


def _unit(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError(f'{label}应为 0 到 1 之间的数值。')
    return float(value)


def _optional(value, label):
    if not value:
        return None
    found = commands().ls(value, long=True, type='transform') or []
    if len(found) != 1:
        raise ValueError(f'{label}不存在或名字对应多个节点：{value}')
    return found[0]


def _items(value):
    if value is None:
        return None
    return value.split() if isinstance(value, str) else list(value)


def _selection(nodes):
    cmds = commands()
    items = _items(nodes) if nodes is not None else cmds.ls(selection=True, long=True)
    return cmds.ls(items, flatten=True, long=True) or [] if items else []


def _sample(curve, fractions):
    """World points at arc-length fractions of a curve."""
    om = _om()
    selection = om.MSelectionList(); selection.add(curve)
    fn = om.MFnNurbsCurve(selection.getDagPath(0).extendToShape())
    total = fn.length()
    return [om.MVector(fn.getPointAtParam(fn.findParamFromLength(min(total * f, total * (1 - 1e-9))), om.MSpace.kWorld))
            for f in fractions]


def _closest_param(curve, point):
    om = _om()
    selection = om.MSelectionList(); selection.add(curve)
    fn = om.MFnNurbsCurve(selection.getDagPath(0).extendToShape())
    return fn.closestPoint(om.MPoint(point), space=om.MSpace.kWorld)[1]


def _pair_curves(upper, lower, nodes, what):
    """Upper and lower guide curves (-X to +X): two edge lines / curves, or one closed loop (selection.py 25-77)."""
    cmds = commands()
    upper, lower = _items(upper), _items(lower)
    if upper or lower:
        if not (upper and lower):
            raise ValueError(f'请同时载入上{what}和下{what}的边线或曲线。')
        pieces = [_guide_curves(value, cmds) for value in (upper, lower)]
        if any(len(p) != 1 or p[0][1] for p in pieces):
            cmds.delete([c for p in pieces for c, _ in p])
            raise ValueError(f'上{what}和下{what}应各为一段不闭合的边线或一条曲线。')
        return pieces[0][0][0], pieces[1][0][0]
    pieces = _guide_curves(_selection(nodes) or None, cmds)
    if len(pieces) != 2:
        cmds.delete([c for c, _ in pieces])
        raise ValueError(f'请选择一圈{what}的环形边，或者两条曲线（上、下各一条）；也可以在表单中分别载入上下边线。')
    mean_y = lambda curve: sum(p.y for p in _sample(curve, (.25, .5, .75)))
    return tuple(sorted((c for c, _ in pieces), key=mean_y, reverse=True))


def _guide_point(items, label):
    """Average of components (vertices, edges, faces) or of transforms; returns (point, all points)."""
    cmds = commands()
    items = cmds.ls(items, flatten=True, long=True) or [] if items else []
    if not items:
        raise ValueError(f'{label}为空。')
    components = [i for i in items if '.' in i]
    if components:
        vertices = cmds.ls(cmds.polyListComponentConversion(components, toVertex=True), flatten=True) or []
        points = [_vec(*cmds.pointPosition(v, world=True)) for v in vertices]
    else:
        points = [_pos(n) for n in resolve_nodes(items) if cmds.objectType(n, isAType='transform')]
    if not points:
        raise ValueError(f'{label}应为模型上的点、边、面，或者定位器。')
    return sum(points, _vec()) / len(points), points


def _side(x, eps=1e-4):
    return 'L' if x > eps else 'R' if x < -eps else 'C'


def _ramp(value_plug, maximum_plug, name, minimum_plug=None, outputs=(0., 1.)):
    """remapValue: 0 (or minimum) -> outputs[0], maximum -> outputs[1], clamped like constant-infinity driven keys."""
    node = _util('remapValue', name, outputMin=outputs[0], outputMax=outputs[1])
    _connect(value_plug, node + '.inputValue')
    _connect(maximum_plug, node + '.inputMax')
    if minimum_plug:
        _connect(minimum_plug, node + '.inputMin')
    else:
        commands().setAttr(node + '.inputMin', 0)
    return node + '.outValue'


def _scaled(plug, factor, name):
    node = _util('multDoubleLinear', name, input2=factor)
    _connect(plug, node + '.input1')
    return node + '.output'


def _sum_clamped(plugs, name):
    if len(plugs) == 1:
        return plugs[0]
    total = _util('plusMinusAverage', name + '_Sum')
    for i, plug in enumerate(plugs):
        _connect(plug, f'{total}.input1D[{i}]')
    clamp = _util('clamp', name + '_Clamp', minR=0, maxR=1)
    _connect(total + '.output1D', clamp + '.inputR')
    return clamp + '.outputR'


def _world_point(node, name):
    decompose = _util('decomposeMatrix', name)
    _connect(node + '.worldMatrix[0]', decompose + '.inputMatrix')
    return decompose + '.outputTranslate'


def _live_curve(name, parent, plugs, rest, degree=3):
    cmds = commands()
    curve = _long(cmds.curve(degree=min(degree, len(rest) - 1), point=[tuple(p) for p in rest], name=':' + name))
    curve = _long(cmds.parent(curve, parent)[0])
    cmds.setAttr(curve + '.inheritsTransform', False)
    shape = cmds.listRelatives(curve, shapes=True, fullPath=True)[0]
    for i, plug in enumerate(plugs):
        if plug:
            _connect(plug, f'{shape}.controlPoints[{i}]')
    return curve


def _local_control(name, style, size, parent, translate=(0, 0, 0), scale=(1, 1, 1), color=17, axis=None):
    """Control whose offset is placed in parent space (panel controls live in a scaled panel group)."""
    cmds = commands()
    ctrl, offset = _control(name, style, size, parent, _frame(*_axes(), _vec()), color, axis)
    cmds.setAttr(offset + '.translate', *translate); cmds.setAttr(offset + '.rotate', 0, 0, 0)
    cmds.setAttr(offset + '.scale', *scale)
    return ctrl


def _limit(ctrl, attr, low, high):
    flag = {'tx': 'translationX', 'ty': 'translationY', 'tz': 'translationZ'}[attr]
    commands().transformLimits(ctrl, **{flag: (low, high), 'enable' + flag[0].upper() + flag[1:]: (True, True)})


def _rig_groups(prefix, joints=True):
    root = _grp(prefix + '_Rig')
    controls = _grp(prefix + '_Controls', root)
    system = _grp(prefix + '_System', root)
    commands().setAttr(system + '.visibility', False)
    joint_group = _grp(prefix + '_Joints', root) if joints else None
    return root, controls, system, joint_group


def _joint(name, parent, position, radius):
    cmds = commands()
    joint = _long(cmds.createNode('joint', name=':' + name, parent=parent))
    cmds.xform(joint, worldSpace=True, translation=list(position))
    cmds.setAttr(joint + '.radius', radius)
    return joint


# ------------------------------------------------------------------ lips (lip.py)
def create_lip_rig(upper=None, lower=None, jaw='', upper_jaw='', joint_count=13, drive_range=10.0, shape_height=0.0,
                   size=1.0, prefix='Lip', nodes=None):
    """Lip joints on two driver curves, corner/secondary controls, 24 mouth shapes, zip and jaw follow."""
    cmds = commands()
    name_value(prefix); positive(size, '控制器大小比例'); positive(drive_range, '驱动范围')
    _int(joint_count, '每条嘴唇关节数', 3, 100)
    if isinstance(shape_height, bool) or not isinstance(shape_height, (int, float)) or not 0 <= shape_height < 1e9:
        raise ValueError('嘴型高度应为零（自动）或正数。')
    jaw = _optional(jaw, '下颌跟随节点'); upper_jaw = _optional(upper_jaw, '上颌跟随节点')
    _free_name(prefix + '_Rig')
    X, Y, Z = _axes()
    result = FaceRigResult()
    with atomic_undo_group('创建嘴唇绑定'):
        up_curve, dn_curve = _pair_curves(upper, lower, nodes, '唇')
        lips = {'Up': _sample(up_curve, LIP_FRACTIONS), 'Dn': _sample(dn_curve, LIP_FRACTIONS)}
        fractions = [j / (joint_count - 1) for j in range(joint_count)]
        mesh = {'Up': _sample(up_curve, fractions), 'Dn': _sample(dn_curve, fractions)}
        cmds.delete(up_curve, dn_curve)
        corner = {'R': (lips['Up'][0] + lips['Dn'][0]) * .5, 'L': (lips['Up'][6] + lips['Dn'][6]) * .5}
        width = (corner['L'] - corner['R']).length()
        if width < 1e-4:
            raise ValueError('两个嘴角重合，请检查上下唇边线。')
        height = shape_height or width * .5  # lip.py 434: nose height above the corners; default half the mouth width
        unit_u = width / 4  # lip.py 441-448: one surface span = a quarter of the mouth width
        # 12 driver points: shared corners and five interior points per lip (lip.py 51, 176-181)
        points = {'R': corner['R'], 'L': corner['L']}
        data_index = {'R': (0, 7), 'L': (6, 13)}
        for lip, base in (('Up', 0), ('Dn', 7)):
            for k in range(1, 6):
                points[f'{lip}{k}'] = lips[lip][k]; data_index[f'{lip}{k}'] = (base + k,)
        region = {n: n[:2] if n[:2] in ('Up', 'Dn') else n for n in points}
        center = sum(points.values(), _vec()) / len(points)
        front = max(p.z for p in points.values())
        up_len = width * .1

        root, controls, system, joints = _rig_groups(prefix)
        cmds.setAttr(joints + '.inheritsTransform', False)
        shapes = _grp(prefix + '_Shapes', system)
        for name in LIP_SHAPE_NAMES:
            plug = _add(shapes, name, 0.0, 0.0, 1.0)
            cmds.setAttr(plug, keyable=False, channelBox=True)
        main, main_ofs = _control(prefix + '_Main_CTRL', 'circle', width * .6 * size, controls,
                                  _frame(X, Y, Z, _vec(center.x, center.y, front + width * .25)), 17, Z)
        _lock(main, [a + c for a in ('rotate', 'scale') for c in 'XYZ'])
        result.controls.append(main)

        # Follow groups: upper lip with the upper jaw, lower lip with the jaw, corners blend (lip.py 231-247).
        follow, space = {}, {}
        for reg in ('Up', 'Dn', 'R', 'L'):
            follow[reg] = _grp(f'{prefix}_{reg}_FOL', system, center)
            space[reg] = _grp(f'{prefix}_{reg}_Space', follow[reg])
            _connect(main + '.translate', space[reg] + '.translate')
        if upper_jaw:
            cmds.parentConstraint(upper_jaw, follow['Up'], maintainOffset=True)
        if jaw:
            cmds.parentConstraint(jaw, follow['Dn'], maintainOffset=True)
        if jaw or upper_jaw:
            cmds.parentConstraint([n for n in (upper_jaw, jaw) if n], main_ofs, maintainOffset=True)  # lip.py 272-281

        # Shape panel (lip.py 311-347) under the main control: centre, up, dn (mirrored Y), lf, rt (mirrored X).
        panel = _grp(prefix + '_Panel', main)
        cmds.xform(panel, worldSpace=True, translation=list(_vec(center.x + width * .9, center.y, front + width * .25)))
        cmds.setAttr(panel + '.scale', width / 40 * size, width / 40 * size, width / 40 * size)
        pc = {'md': _local_control(prefix + '_Shape_CTRL', 'square', 2.8, panel, color=14, axis=Z)}
        for key, t, s in (('up', (0, 4, 0), (1, 1, 1)), ('dn', (0, -4, 0), (1, -1, 1)),
                          ('lf', (4, 0, 0), (1, 1, 1)), ('rt', (-4, 0, 0), (-1, 1, 1))):
            pc[key] = _local_control(f'{prefix}_Shape{key.capitalize()}_CTRL', 'circle', 2, pc['md'], t, s, 14, Z)
        for key, ctrl in pc.items():
            _lock(ctrl, [a + c for a in ('rotate', 'scale') for c in 'XYZ'] + (['translateZ'] if key in ('lf', 'rt') else []))
            for attr in ('tx', 'ty', 'tz'):
                if attr == 'tz' and key in ('lf', 'rt'):
                    continue
                _limit(ctrl, attr, 0 if (attr == 'ty' and key in ('up', 'dn')) else -drive_range, drive_range)
            result.controls.append(ctrl)
        range_plug = _add(pc['md'], 'driveRange', drive_range, 1e-3)
        cmds.setAttr(range_plug, keyable=False, channelBox=True)
        negative = _scaled(range_plug, -1, prefix + '_DriveRangeNeg')
        bound = lambda direction: range_plug if direction > 0 else negative
        weights = {name: [] for name in LIP_SHAPE_NAMES}
        for i, (name, key, attr, direction) in enumerate(LIP_DRIVERS):
            weights[name].append(_ramp(f'{pc[key]}.{attr}', bound(direction), f'{prefix}_{name}_{key}_{attr}_Ramp'))
        for name, key, direction in LIP_PRODUCTS:
            fade = _ramp(pc[key] + '.tx', bound(direction), f'{prefix}_{name}_Fade', outputs=(1., 0.))
            product = _util('multDoubleLinear', f'{prefix}_{name}_Product')
            _connect(fade, product + '.input1'); _connect(pc[key] + '.ty', product + '.input2')
            weights[name].append(_ramp(product + '.output', range_plug, f'{prefix}_{name}_Ramp'))
        for name in LIP_SHAPE_NAMES:
            _connect(_sum_clamped(weights[name], f'{prefix}_{name}'), f'{shapes}.{name}')

        # Corner controls (lip.py 174-208): world-axis delta, right side mirrored in X; zip and jawFollow attributes.
        corner_vec = {}
        for side, color in (('R', 13), ('L', 6)):
            zero = _grp(f'{prefix}_{side}_Corner_ZERO', controls, corner[side])
            ctrl, inner = _control(f'{prefix}_{side}_Corner_CTRL', 'sphere', width * .06 * size, zero,
                                   _frame(X, Y, Z, corner[side]), color, Z)
            if side == 'R':
                cmds.setAttr(inner + '.scaleX', -1)
            _lock(ctrl, [a + c for a in ('rotate', 'scale') for c in 'XYZ'])
            _add(ctrl, 'zip', 0.0, 0.0)
            _add(ctrl, 'jawFollow', .5, 0.0, 1.0)
            if side == 'R':
                mirror = _util('multiplyDivide', prefix + '_R_Corner_Mirror', input2=(-1, 1, 1))
                _connect(ctrl + '.translate', mirror + '.input1')
                corner_vec[side] = mirror + '.output'
            else:
                corner_vec[side] = ctrl + '.translate'
            constraint = cmds.parentConstraint(follow['Up'], follow['Dn'], follow[side], maintainOffset=True)[0]
            w_up, w_dn = cmds.parentConstraint(constraint, query=True, weightAliasList=True)
            reverse = _util('reverse', f'{prefix}_{side}_JawFollowReverse')
            _connect(ctrl + '.jawFollow', reverse + '.inputX')
            _connect(reverse + '.outputX', f'{constraint}.{w_up}'); _connect(ctrl + '.jawFollow', f'{constraint}.{w_dn}')
            result.controls.append(ctrl)
            corner[side + '_ctrl'] = (ctrl, zero)

        # Driver points: FOL/Space/BASE (rest) / CTL (controls) / SHP (mouth shapes) / UPV (roll direction).
        world, world_up, rest_up = {}, {}, {}
        channels = (('translateX', 0, unit_u), ('translateY', 1, height), ('translateZ', 2, height), ('rotateX', 3, 1.0))
        for name, point in points.items():
            base = _grp(f'{prefix}_{name}_BASE', space[region[name]], point)
            ctl = _grp(f'{prefix}_{name}_CTL', base)
            shp = _grp(f'{prefix}_{name}_SHP', ctl)
            upv = _grp(f'{prefix}_{name}_UPV', shp)
            cmds.setAttr(upv + '.translateY', up_len)
            if name in ('R', 'L'):
                _connect(corner_vec[name], ctl + '.translate')
                cmds.parentConstraint(base, corner[name + '_ctrl'][1], maintainOffset=True)
            else:
                ctrl, offset = _control(f'{prefix}_{name}_CTRL', 'cube', width * .025 * size, controls,
                                        _frame(X, Y, Z, point), 17, Z)
                _lock(ctrl, [a + c for a in ('rotate', 'scale') for c in 'XYZ'])
                cmds.parentConstraint(base, offset, maintainOffset=True)
                result.controls.append(ctrl)
                total = _util('plusMinusAverage', f'{prefix}_{name}_CTL_Sum')
                _connect(ctrl + '.translate', total + '.input3D[0]')
                k = int(name[2:]); lip = lips[name[:2]]
                if k in (1, 2, 4, 5):  # corner falloff (lip.py 147-171): x/z by position, y 0.6 / 0.2
                    side, c = ('R', 0) if k < 3 else ('L', 6)
                    near = abs(k - c)
                    ratio = []
                    for axis in (0, 2):
                        den = lip[c][axis] - lip[3][axis]
                        r = (lip[k][axis] - lip[3][axis]) / den if abs(den) > 1e-6 else (lip[k].x - lip[3].x) / (lip[c].x - lip[3].x)
                        ratio.append(min(1., max(0., r)))
                    falloff = _util('multiplyDivide', f'{prefix}_{name}_CornerFalloff',
                                    input2=(ratio[0], {1: .6, 2: .2}[near], ratio[1]))
                    _connect(corner_vec[side], falloff + '.input1')
                    _connect(falloff + '.output', total + '.input3D[1]')
                _connect(total + '.output3D', ctl + '.translate')
            for attr, channel, scale in channels:
                values = [(s, sum(LIP_SHAPES[s][channel][i] for i in data_index[name]) / len(data_index[name]) * scale)
                          for s in LIP_SHAPE_NAMES]
                values = [(s, v) for s, v in values if abs(v) > 1e-9]
                if not values:
                    continue
                blend = _util('blendWeighted', f'{prefix}_{name}_{attr}_Shapes')
                for i, (s, v) in enumerate(values):
                    cmds.setAttr(f'{blend}.input[{i}]', v)
                    _connect(f'{shapes}.{s}', f'{blend}.weight[{i}]')
                _connect(blend + '.output', f'{shp}.{attr}')
            world[name] = _world_point(shp, f'{prefix}_{name}_World')
            world_up[name] = _world_point(upv, f'{prefix}_{name}_UpWorld')
            rest_up[name] = point + Y * up_len

        # Driver curves (corner, five interior points, corner) and a roll curve offset along the point's Y.
        order = {lip: ['R'] + [f'{lip}{k}' for k in range(1, 6)] + ['L'] for lip in ('Up', 'Dn')}
        sources = {}
        for lip in ('Up', 'Dn'):
            curve = _live_curve(f'{prefix}_{lip}_CRV', system, [world[n] for n in order[lip]], [points[n] for n in order[lip]])
            roll = _live_curve(f'{prefix}_{lip}Roll_CRV', system, [world_up[n] for n in order[lip]],
                               [rest_up[n] for n in order[lip]])
            for j, target in enumerate(mesh[lip]):
                if lip == 'Dn' and j in (0, joint_count - 1):
                    continue
                label = f'{prefix}{lip}{j + 1:02d}'
                param = _closest_param(curve, target)
                info = _util('pointOnCurveInfo', label + '_POCI', parameter=param)
                roll_info = _util('pointOnCurveInfo', label + '_RollPOCI', parameter=param)
                _connect(curve + '.worldSpace[0]', info + '.inputCurve')
                _connect(roll + '.worldSpace[0]', roll_info + '.inputCurve')
                offset = target - _vec(*cmds.getAttr(info + '.position')[0])  # rest offset to the mesh edge
                plugs = []
                for source, suffix in ((info, 'Pos'), (roll_info, 'Aim')):
                    total = _util('plusMinusAverage', f'{label}_{suffix}')
                    _connect(source + '.position', total + '.input3D[0]')
                    cmds.setAttr(total + '.input3D[1]', *offset)
                    plugs.append(total + '.output3D')
                sources[lip, j] = (label, plugs, info)
        # Zip (lip.py 129-143): joint pair j closes to its midpoint while a corner's zip passes from
        # range * x / (n + 1) to range * (x + 2) / (n + 1), x counted from that corner; both corners add up.
        for j in range(1, joint_count - 1):
            ramps = []
            for side, x in (('R', j), ('L', joint_count - 1 - j)):
                low = _scaled(range_plug, x / (joint_count + 1), f'{prefix}_Zip{j + 1:02d}{side}_Start')
                high = _scaled(range_plug, (x + 2) / (joint_count + 1), f'{prefix}_Zip{j + 1:02d}{side}_End')
                ramps.append(_ramp(corner[side + '_ctrl'][0] + '.zip', high, f'{prefix}_Zip{j + 1:02d}{side}_Ramp',
                                   minimum_plug=low))
            blender = _sum_clamped(ramps, f'{prefix}_Zip{j + 1:02d}')
            for i in range(2):
                pair = [sources['Up', j][1][i], sources['Dn', j][1][i]]
                mid = _util('plusMinusAverage', f'{prefix}_Zip{j + 1:02d}_Mid{i}', operation=3)
                _connect(pair[0], mid + '.input3D[0]'); _connect(pair[1], mid + '.input3D[1]')
                for lip, own in zip(('Up', 'Dn'), pair):
                    blend = _util('blendColors', f'{prefix}{lip}{j + 1:02d}_Zip{i}')
                    _connect(blender, blend + '.blender')
                    _connect(mid + '.output3D', blend + '.color1'); _connect(own, blend + '.color2')
                    sources[lip, j][1][i] = blend + '.output'
        # Joints (lip.py 112-128): Y aimed at the roll curve, X along the curve tangent.
        for (lip, j), (label, plugs, info) in sources.items():
            aim = _grp(label + '_AIM', joints)
            _connect(plugs[1], aim + '.translate')
            joint = _long(cmds.createNode('joint', name=':' + label + '_JNT', parent=joints))
            _connect(plugs[0], joint + '.translate')
            cmds.setAttr(joint + '.radius', width / joint_count * .3)
            constraint = cmds.aimConstraint(aim, joint, aimVector=(0, 1, 0), upVector=(1, 0, 0),
                                            worldUpType='vector')[0]
            _connect(info + '.tangent', constraint + '.worldUpVector')
            result.joints.append(_long(joint))
        result.changed = result.controls[:]
        result.details = {'width': width, 'shape_height': height, 'shapes': len(LIP_SHAPE_NAMES),
                          'drive_range': drive_range, 'joints': len(result.joints)}
        cmds.select(main)
    result.message = (f'已创建嘴唇绑定：{len(result.joints)} 个关节、{len(result.controls)} 个控制器、'
                      f'{len(LIP_SHAPE_NAMES)} 个嘴型（权重在 {prefix}_Shapes 上，驱动范围 {drive_range:g}）。')
    return result


# ------------------------------------------------------------------ eyelids (eye.py)
def _hat(f):
    """Weights of the three lid controls at 1/4, 1/2, 3/4 of the lid (eye.py 129: vs at 0.25, 0.5, 0.75)."""
    if f <= .25:
        return 1., 0., 0.
    if f <= .5:
        a = (.5 - f) / .25; return a, 1 - a, 0.
    if f <= .75:
        a = (.75 - f) / .25; return 0., a, 1 - a
    return 0., 0., 1.


def create_eyelid_rig(upper=None, lower=None, eye='', eye_joint='', joint_count=7, blink_height=.7, size=1.0,
                      prefix='Eyelid', nodes=None):
    """Lid joints turning around the eye centre, three controls per lid, blink and blinkHeight, collision."""
    cmds = commands()
    name_value(prefix); positive(size, '控制器大小比例'); _unit(blink_height, '闭眼线位置')
    _int(joint_count, '每条眼睑关节数', 1, 100)
    eye_node = _optional(eye, '眼球')
    if not eye_node:
        raise ValueError('请载入眼球模型或表示眼球中心的变换节点。')
    eye_joint = _optional(eye_joint, '眼球关节')
    if cmds.listRelatives(eye_node, shapes=True, type='mesh', noIntermediate=True):
        box = cmds.exactWorldBoundingBox(eye_node)
        center = _vec(*[(box[i] + box[i + 3]) * .5 for i in range(3)])
    else:
        center = _pos(eye_node)
    side = _side(center.x)
    base = f'{prefix}_{side}'
    _free_name(base + '_Rig')
    X, Y, Z = _axes()
    result = FaceRigResult()
    with atomic_undo_group('创建眼睑绑定'):
        up_curve, dn_curve = _pair_curves(upper, lower, nodes, '眼睑')
        fractions = [(i + 1) / (joint_count + 1) for i in range(joint_count)]
        lids = {'Up': _sample(up_curve, [0] + fractions + [1]), 'Dn': _sample(dn_curve, [0] + fractions + [1])}
        knots = {'Up': _sample(up_curve, (.25, .5, .75)), 'Dn': _sample(dn_curve, (.25, .5, .75))}
        cmds.delete(up_curve, dn_curve)
        radius = sum((p - center).length() for lid in lids.values() for p in lid[1:-1]) / (2 * joint_count)
        if radius < 1e-5:
            raise ValueError('眼睑边线与眼球中心重合。')
        root, controls, system, joints = _rig_groups(base)
        ctrl, _ = _control(base + '_CTRL', 'circle', radius * .5 * size, controls,
                           _frame(X, Y, Z, center + Z * radius * 2.5), 13 if side == 'R' else 6, Z)
        _lock(ctrl, [a + c for a in ('translate', 'rotate', 'scale') for c in 'XYZ'])
        blink = _add(ctrl, 'blink', 0.0, 0.0, 1.0)
        height = _add(ctrl, 'blinkHeight', blink_height, 0.0, 1.0)
        follow = _add(ctrl, 'eyeFollow', .3, 0.0, 1.0) if eye_joint else None  # eye.py 493: default 0.3
        result.controls.append(ctrl)
        up_term = _util('multDoubleLinear', base + '_UpBlink')
        _connect(blink, up_term + '.input1'); _connect(height, up_term + '.input2')
        rest = _util('reverse', base + '_BlinkHeightReverse')
        _connect(height, rest + '.inputX')
        dn_term = _util('multDoubleLinear', base + '_DnBlink')
        _connect(blink, dn_term + '.input1'); _connect(rest + '.outputX', dn_term + '.input2')
        follow_dn = _scaled(follow, -1, base + '_EyeFollowNeg') if follow else None
        # Three ty controls per lid; labels by distance to the face centre line (eye.py 190-191: Ot, Md, In).
        labels = ('In', 'Md', 'Ot') if side != 'R' else ('Ot', 'Md', 'In')
        lid_ctrls = {}
        for lid in ('Up', 'Dn'):
            lid_ctrls[lid] = []
            for label, point in zip(labels, knots[lid]):
                c, _ = _control(f'{base}_{lid}{label}_CTRL', 'sphere', radius * .08 * size, controls,
                                _frame(X, Y, Z, point + (point - center).normal() * radius * .15), 17, Z)
                _lock(c, ['translateX', 'translateZ'] + [a + x for a in ('rotate', 'scale') for x in 'XYZ'])
                lid_ctrls[lid].append(c); result.controls.append(c)
        degrees = 180 / math.pi / radius  # ty is an arc length on the eye sphere
        outputs = {'Up': [], 'Dn': []}
        for i, f in enumerate(fractions):
            a, b = lids['Up'][i + 1] - center, lids['Dn'][i + 1] - center
            if (a ^ b).length() < 1e-8 * a.length() * b.length():
                raise ValueError('上下眼睑的对应点与眼球中心共线，无法计算闭眼方向。')
            angle = math.degrees(a.angle(b))
            raw = {}
            for lid, p, q, blink_plug, sign in (('Up', a, b, up_term, -1), ('Dn', b, a, dn_term, 1)):
                x = (p ^ q).normal(); z = p.normal(); y = (z ^ x).normal()
                frame = _grp(f'{base}_{lid}{i + 1:02d}_OFS', joints)
                _place(frame, _frame(x, y, z, center))
                rot = _grp(f'{base}_{lid}{i + 1:02d}_ROT', frame)  # rotateX turns the lid point toward the other lid
                joint = _long(cmds.createNode('joint', name=f':{base}_{lid}{i + 1:02d}_JNT', parent=rot))
                cmds.setAttr(joint + '.translate', 0, 0, p.length())
                cmds.setAttr(joint + '.radius', radius * .08)
                result.joints.append(joint)
                outputs[lid].append(_world_point(joint, f'{base}_{lid}{i + 1:02d}_World'))
                blend = _util('blendWeighted', f'{base}_{lid}{i + 1:02d}_Angle')
                _connect(blink_plug + '.output', blend + '.input[0]'); cmds.setAttr(blend + '.weight[0]', angle)
                for j, (c, w) in enumerate(zip(lid_ctrls[lid], _hat(f))):
                    _connect(c + '.translateY', f'{blend}.input[{j + 1}]')
                    cmds.setAttr(f'{blend}.weight[{j + 1}]', sign * w * degrees)
                if eye_joint:  # eye.py 489-503: lids follow the eye's up-down turn
                    _connect(eye_joint + '.rotateX', blend + '.input[4]')
                    _connect(follow if lid == 'Up' else follow_dn, blend + '.weight[4]')
                raw[lid] = (blend + '.output', rot)
            # Collision (eye.py 264-284): when the lids overlap, both give back half of the overlap.
            total = _util('plusMinusAverage', f'{base}_{i + 1:02d}_Overlap')
            _connect(raw['Up'][0], total + '.input1D[0]'); _connect(raw['Dn'][0], total + '.input1D[1]')
            cmds.setAttr(total + '.input1D[2]', -angle)
            clamp = _util('clamp', f'{base}_{i + 1:02d}_OverlapClamp', minR=0, maxR=1e6)
            _connect(total + '.output1D', clamp + '.inputR')
            half = _scaled(clamp + '.outputR', .5, f'{base}_{i + 1:02d}_OverlapHalf')
            for lid in ('Up', 'Dn'):
                final = _util('plusMinusAverage', f'{base}_{lid}{i + 1:02d}_Final', operation=2)
                _connect(raw[lid][0], final + '.input1D[0]'); _connect(half, final + '.input1D[1]')
                _connect(final + '.output1D', raw[lid][1] + '.rotateX')
        curves = []
        for lid in ('Up', 'Dn'):
            curve = _live_curve(f'{base}_{lid}_CRV', root, [None] + outputs[lid] + [None], lids[lid])
            cmds.setAttr(curve + '.overrideEnabled', True); cmds.setAttr(curve + '.overrideDisplayType', 1)
            curves.append(curve)
        result.changed = result.controls[:]
        result.details = {'radius': radius, 'side': side, 'curves': curves, 'joints': len(result.joints)}
        cmds.select(ctrl)
    result.message = f'已创建 {base} 眼睑绑定：{len(result.joints)} 个关节，{len(result.controls)} 个控制器，blink 属性在 {base}_CTRL 上。'
    return result


# ------------------------------------------------------------------ cheeks (jaw.py puffer, check.py, bulge.py)
def _vertex_normal(vertex):
    om = _om()
    selection = om.MSelectionList(); selection.add(vertex)
    path, component = selection.getComponent(0)
    return om.MVector(om.MItMeshVertex(path, component).getNormal(om.MSpace.kWorld)).normal()


def create_cheek_rig(jaw='', upper_jaw='', lip_rig='', mirror=True, follow=.5, volume=.2, size=1.0, prefix='Cheek',
                     nodes=None):
    """One control and joint per guide (vertex or locator), mirrored, with puff, jaw follow and lip-corner follow."""
    cmds = commands()
    name_value(prefix); positive(size, '控制器大小比例'); _unit(follow, '嘴角跟随')
    if isinstance(volume, bool) or not isinstance(volume, (int, float)) or not 0 <= volume <= 10:
        raise ValueError('体积系数应为 0 到 10 之间的数值。')
    jaw = _optional(jaw, '下颌跟随节点'); upper_jaw = _optional(upper_jaw, '上颌跟随节点')
    corners = {}
    if lip_rig:
        name_value(lip_rig)
        for s in 'RL':
            found = cmds.ls(f'{lip_rig}_{s}_CTL', long=True)
            if len(found) != 1:
                raise ValueError(f'找不到 rig.face_lips 生成的 {lip_rig}_{s}_CTL，请检查嘴唇前缀。')
            corners[s] = found[0]
    items = _selection(nodes)
    if not items:
        raise ValueError('请选择脸颊上的顶点，或者表示鼓腮、脸颊位置的定位器。')
    guides = []
    for item in items:
        if '.vtx[' in item:
            guides.append((_vec(*cmds.pointPosition(item, world=True)), _vertex_normal(item)))
        elif '.' in item:
            raise ValueError('脸颊引导请选择顶点（每个顶点一个控制器）或定位器。')
        else:
            node = resolve_nodes([item])[0]
            p = _pos(node)
            guides.append((p, _vec(1 if p.x > 0 else -1 if p.x < 0 else 0, 0, 0 if abs(p.x) > 1e-4 else 1)))
    spread = max(((a[0] - b[0]).length() for a in guides for b in guides), default=0)
    if mirror:
        spread = max([spread] + [abs(p.x) * 2 for p, _ in guides])
    radius = (spread * .08 if spread > 1e-4 else 1.0) * size
    plans, counts = [], {'L': 0, 'R': 0, 'C': 0}
    for p, n in guides:
        for point, normal in ((p, n), (_vec(-p.x, p.y, p.z), _vec(-n.x, n.y, n.z))):
            if (point is not p) and (not mirror or abs(p.x) < 1e-4):
                continue
            if any((point - q).length() < radius * .1 for _, q, _ in plans):
                continue
            s = _side(point.x); counts[s] += 1
            plans.append((f'{s}{counts[s]}', point, normal))
    _free_name(prefix + '_Rig')
    X, Y, Z = _axes()
    result = FaceRigResult()
    with atomic_undo_group('创建脸颊与鼓腮控制'):
        root, controls, system, _ = _rig_groups(prefix, joints=False)
        for label, point, normal in plans:
            name = f'{prefix}_{label}'
            fol = _grp(name + '_FOL', system, point)
            targets = [n for n in (upper_jaw, jaw) if n]
            if targets:  # jaw.py 55: follows the average of the upper jaw and the jaw
                cmds.parentConstraint(targets, fol, maintainOffset=True)
            lip = _grp(name + '_LIP', fol)
            z = normal if normal.length() > 1e-6 else Z
            y = (Y - z * (Y * z)); y = y.normal() if y.length() > 1e-6 else Z
            x = (y ^ z).normal()
            offset = _grp(name + '_OFS', lip)
            _place(offset, _frame(x, y, z, point))
            puff = _grp(name + '_PUFF', offset)
            drv = _grp(name + '_DRV', puff)
            zero = _grp(name + '_ZERO', controls)
            cmds.parentConstraint(offset, zero, maintainOffset=False)
            ctrl, _ = _control(name + '_CTRL', 'sphere', radius, zero, _frame(x, y, z, point),
                               13 if label.startswith('R') else 6 if label.startswith('L') else 17, Z)
            _lock(ctrl, ['scale' + a for a in 'XYZ'])
            _connect(ctrl + '.translate', drv + '.translate'); _connect(ctrl + '.rotate', drv + '.rotate')
            puff_plug = _add(ctrl, 'puff', 0.0, 0.0, 10.0)
            push = _util('blendWeighted', name + '_Push')
            _connect(puff_plug, push + '.input[0]'); cmds.setAttr(push + '.weight[0]', radius * .3)
            corner = corners.get(label[0])
            if corner:  # bulge.py 62-85 / 116-128: follow the mouth corner and push out by its travel
                f_plug = _add(ctrl, 'follow', follow, 0.0, 1.0)
                v_plug = _add(ctrl, 'volume', volume, 0.0, 10.0)
                scale = _util('multiplyDivide', name + '_LipFollow')
                _connect(corner + '.translate', scale + '.input1')
                for a in 'XYZ':
                    _connect(f_plug, scale + '.input2' + a)
                _connect(scale + '.output', lip + '.translate')
                distance = _util('distanceBetween', name + '_LipDistance')
                _connect(corner + '.translate', distance + '.point1')
                _connect(distance + '.distance', push + '.input[1]'); _connect(v_plug, push + '.weight[1]')
            _connect(push + '.output', puff + '.translateZ')
            joint = _joint(name + '_JNT', drv, point, radius * .5)
            cmds.setAttr(joint + '.jointOrient', 0, 0, 0)
            result.controls.append(ctrl); result.joints.append(joint)
        result.changed = result.controls[:]
        result.details = {'guides': [p[0] for p in plans], 'lip_follow': bool(corners)}
        cmds.select(result.controls)
    result.message = f'已创建 {len(plans)} 个脸颊/鼓腮控制器和关节。'
    return result


# ------------------------------------------------------------------ tongue (jaw.py 82-125)
def create_tongue_rig(count=6, jaw='', center=True, size=1.0, prefix='Tongue', nodes=None):
    """FK joint chain from the tongue root to the tip, guided by edge lines, curves or locators in order."""
    cmds = commands()
    name_value(prefix); positive(size, '控制器大小比例'); _int(count, '关节数', 2, 100)
    jaw = _optional(jaw, '下颌跟随节点')
    items = _selection(nodes)
    if not items:
        raise ValueError('请选择舌头中线上的一段边线、一到两条曲线（上下轮廓），或按根部到舌尖的顺序选择定位器。')
    _free_name(prefix + '_Rig')
    fractions = [i / (count - 1) for i in range(count)]
    result = FaceRigResult()
    with atomic_undo_group('创建舌头绑定'):
        curve_items = [i for i in items if '.e[' in i] or [
            i for i in items if '.' not in i and cmds.listRelatives(i, shapes=True, type='nurbsCurve', noIntermediate=True)]
        if curve_items:
            curves = [c for c, _ in _guide_curves(curve_items, cmds)]
            if len(curves) > 2:
                cmds.delete(curves)
                raise ValueError('舌头引导最多两条曲线（上下轮廓）。')
            rows = []
            for curve in curves:  # jaw.py 91-94: both outlines run from the root (back, -Z) to the tip
                row = _sample(curve, fractions)
                rows.append(row[::-1] if row[0].z > row[-1].z else row)
            cmds.delete(curves)
            points = [sum(col, _vec()) / len(col) for col in zip(*rows)]
        else:
            nodes_ = [n for n in resolve_nodes(items) if cmds.objectType(n, isAType='transform')]
            if len(nodes_) < 2:
                raise ValueError('至少需要两个定位器（舌根和舌尖）。')
            temp = cmds.curve(degree=1, point=[tuple(_pos(n)) for n in nodes_])
            points = _sample(temp, fractions); cmds.delete(temp)
        if center:  # jaw.py 95-96: the chain lies on the centre line
            points = [_vec(0, p.y, p.z) for p in points]
        length = sum((points[i + 1] - points[i]).length() for i in range(count - 1))
        if length < 1e-5:
            raise ValueError('舌头引导点重合。')
        root, controls, system, joints = _rig_groups(prefix)
        # jaw.py 103-111: joints along the chain, X to the next joint, Y up (orientJoint xyz / yup); the tip keeps
        # its parent's orientation. Orientation is written to jointOrient directly so that redo rebuilds it as well.
        om = _om(); X, Y, Z = _axes()
        chain, parent, previous = [], joints, om.MMatrix()
        for i, p in enumerate(points):
            if i < count - 1:
                x = (points[i + 1] - p).normal()
                z = x ^ Y if (x ^ Y).length() > 1e-6 else x ^ Z
                z = z.normal(); y = (z ^ x).normal()
            world = om.MMatrix(_frame(x, y, z, p))
            local = om.MTransformationMatrix(world * previous.inverse())
            joint = _long(cmds.createNode('joint', name=f':{prefix}{i + 1:02d}_JNT', parent=parent))
            cmds.setAttr(joint + '.translate', *local.translation(om.MSpace.kTransform))
            cmds.setAttr(joint + '.jointOrient', *[math.degrees(a) for a in local.rotation()][:3])
            cmds.setAttr(joint + '.radius', length / count * .2)
            chain.append(joint); parent, previous = joint, world
        parent = _grp(prefix + '_FOL', controls, points[0])
        if jaw:  # jaw.py 117-120: the root follows the jaw
            cmds.parentConstraint(jaw, parent, maintainOffset=True)
        for i, joint in enumerate(chain):
            ctrl, _ = _control(f'{prefix}{i + 1:02d}_CTRL', 'circle', length / count * .6 * size, parent,
                               _joint_frame(joint), 17, _vec(1, 0, 0))
            _lock(ctrl, ['scale' + a for a in 'XYZ'])
            cmds.parentConstraint(ctrl, joint, maintainOffset=True)
            result.controls.append(ctrl); result.joints.append(joint)
            parent = ctrl
        result.changed = result.controls[:]
        result.details = {'length': length}
        cmds.select(result.controls[0])
    result.message = f'已创建 {count} 节舌头关节和 FK 控制器。'
    return result


# ------------------------------------------------------------------ teeth (jaw.py 8-27)
def create_teeth_rig(upper=None, lower=None, upper_jaw='', jaw='', size=1.0, prefix='Teeth', nodes=None):
    """Upper teeth control following the upper jaw, lower teeth control following the jaw, one joint each."""
    cmds = commands()
    name_value(prefix); positive(size, '控制器大小比例')
    upper_jaw = _optional(upper_jaw, '上颌跟随节点'); jaw = _optional(jaw, '下颌跟随节点')
    upper, lower = _items(upper), _items(lower)
    if not (upper or lower):
        picked = [n for n in resolve_nodes(nodes) if cmds.objectType(n, isAType='transform')]
        if len(picked) != 2:
            raise ValueError('请在表单中载入上牙、下牙引导（点、边、面或定位器），或按顺序选择上牙和下牙两个定位器。')
        upper, lower = [picked[0]], [picked[1]]
    guides = [(label, _guide_point(value, text), follow) for label, value, text, follow in
              (('Up', upper, '上牙引导', upper_jaw), ('Dn', lower, '下牙引导', jaw)) if value]
    extent = max((p - c).length() for _, (c, pts), _ in guides for p in pts)
    gap = (guides[0][1][0] - guides[-1][1][0]).length()
    radius = max(extent * 1.1, gap * .5, 1e-2 if extent or gap else 1.0) * size
    _free_name(prefix + '_Rig')
    X, Y, Z = _axes()
    result = FaceRigResult()
    with atomic_undo_group('创建牙齿控制'):
        root, controls, system, joints = _rig_groups(prefix)
        for label, (point, _), follow in guides:
            zero = _grp(f'{prefix}_{label}_ZERO', controls, point)
            if follow:
                cmds.parentConstraint(follow, zero, maintainOffset=True)
            ctrl, _ = _control(f'{prefix}_{label}_CTRL', 'cube', radius * .3, zero, _frame(X, Y, Z, point), 17)
            for shape in cmds.listRelatives(ctrl, shapes=True, fullPath=True):  # flat box like the tooth shape
                cmds.scale(3, .5, 1.5, shape + '.cv[*]', relative=True, pivot=list(point))
            joint = _joint(f'{prefix}_{label}_JNT', joints, point, radius * .2)
            cmds.parentConstraint(ctrl, joint, maintainOffset=True)
            result.controls.append(ctrl); result.joints.append(joint)
        result.changed = result.controls[:]
        result.details = {label: list(p) for label, (p, _), _ in guides}
        cmds.select(result.controls)
    result.message = f'已创建 {len(guides)} 个牙齿控制器和关节。'
    return result
