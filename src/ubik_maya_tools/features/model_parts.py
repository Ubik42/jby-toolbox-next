"""Normal-aligned placement on mesh components and parametric hardware parts (batch 031).

Sources (read only, independently reimplemented, no open licence):
- Rapid Screws v1.3 (Chinese edition), Joe Wu / im3djoe.com (MSTools/建模/rapidScrews1.3汉化版.py,
  970 lines). onPressPlace (334-436) drops a library mesh under a wrapper aligned to the hit face
  (getFaceAngle 820-836); the inner node keeps rotateY (rotation slider + random 0..N, 223-245),
  translateY (depth, 215-221) and uniform scale (scale +- random, 187-213). onDragPlace (440-720)
  fills `between` copies on the straight line between press and release and snaps them back to
  the surface. Import modes: copy / instance / GPU cache (line 54).
- 3DG NUT (MSTools/建模/3DCG各种机械零件.mel, 2103 lines), Jayant Bhatt, "Free for Educational and
  Personal Purpose Not for Commercial" (line 2). Each of the 84 Nut/Bolt/Pipe procs (189-2100)
  imports one FBX from icons/3DG_Nut/Mesh, snaps it to the first selected face with
  pointOnPolyConstraint, scales it by the number of selected faces and freezes it.
The FBX and Alembic libraries are not copied; `create_part` builds comparable parts from native
primitives with live construction history instead.
"""
import math
import random
import re

from ..host.scene import atomic_undo_group, commands
from .model_generators import _long, _make, _reparent
from .modeling_common import ModelingResult, by_uuid, mesh_transform, uuid_of

COMPONENT = re.compile(r'\.(vtx|f|e)\[\d+\]$')


def _components(nodes):
    cmds = commands()
    if nodes is not None and not nodes:
        return []
    items = cmds.ls(selection=True, flatten=True, long=True) if nodes is None else cmds.ls(nodes, flatten=True, long=True)
    return [c for c in items or [] if COMPONENT.search(c)]


def _component_frames(components):
    """World position, unit normal and owning MFnMesh of each vertex / face / edge component."""
    from maya.api import OpenMaya as om
    world = om.MSpace.kWorld
    out = []
    for comp in components:
        selection = om.MSelectionList()
        selection.add(comp)
        dag, obj = selection.getComponent(0)
        fn = om.MFnMesh(dag)
        if obj.apiType() == om.MFn.kMeshVertComponent:
            for index in om.MFnSingleIndexedComponent(obj).getElements():
                out.append((om.MVector(fn.getPoint(index, world)), fn.getVertexNormal(index, True, world), fn))
        elif obj.apiType() == om.MFn.kMeshPolygonComponent:
            it = om.MItMeshPolygon(dag, obj)
            while not it.isDone():
                out.append((om.MVector(it.center(world)), it.getNormal(world), fn))
                it.next()
        else:
            it = om.MItMeshEdge(dag, obj)
            while not it.isDone():
                normal = om.MVector()
                for face in it.getConnectedFaces():
                    normal += fn.getPolygonNormal(face, world)
                out.append((om.MVector(it.center(world)), normal, fn))
                it.next()
    return [(p, n.normal(), fn) for p, n, fn in out if n.length() > 1e-9]


def placements(components, between=0):
    """(position, normal) for each component plus `between` surface-snapped copies per pair.

    rapidScrews onDragPlace (440-720) spaces the in-between copies evenly on the line from the
    first to the second point and casts them back onto the mesh; here the closest surface point
    and its normal are used.
    """
    from maya.api import OpenMaya as om
    frames = _component_frames(components)
    if not frames:
        raise ValueError('请选择模型上的点、边或面。')
    result = [(frames[0][0], frames[0][1])]
    for (a, na, fn), (b, nb, _fn) in zip(frames, frames[1:]):
        for k in range(1, between + 1):
            point = a + (b - a) * (k / (between + 1.0))
            hit, normal, _face = fn.getClosestPointAndNormal(om.MPoint(point), om.MSpace.kWorld)
            result.append((om.MVector(hit), om.MVector(normal).normal()))
        result.append((b, nb))
    return result


def _align(node, position, normal):
    """Move the wrapper to the point and turn its +Y to the normal (getFaceAngle 820-836)."""
    from maya.api import OpenMaya as om
    cmds = commands()
    euler = om.MQuaternion(om.MVector(0, 1, 0), normal).asEulerRotation()
    cmds.xform(node, worldSpace=True, translation=tuple(position),
               rotation=tuple(math.degrees(v) for v in (euler.x, euler.y, euler.z)))


def _inner(node, rotate, depth, scale):
    cmds = commands()
    cmds.setAttr(node + '.translate', 0, depth, 0)
    cmds.setAttr(node + '.rotate', 0, rotate, 0)
    cmds.setAttr(node + '.scale', scale, scale, scale)


def place_on_components(source='', rotate=0.0, random_rotate=0.0, scale=1.0, random_scale=0.0, depth=0.0,
                        between=0, mode='copy', seed=0, nodes=None):
    """Copies of `source` on selected components, +Y along the surface normal (rapidScrews)."""
    cmds = commands()
    if not source:
        raise ValueError('请先载入要放置的模型。')
    source = mesh_transform(source, '放置模型')
    if mode not in ('copy', 'instance'):
        raise ValueError(f'未知放置方式：{mode}')
    if scale <= 0 or random_scale < 0 or random_rotate < 0 or between < 0:
        raise ValueError('缩放必须大于 0，随机量和中间数量不能为负。')
    spots = placements(_components(nodes), between)
    rng = random.Random(seed)
    leaf = source.split('|')[-1]
    out = ModelingResult()
    with atomic_undo_group('沿法线放置模型'):
        group = _make('transform', leaf + '_placed_grp')
        for index, (position, normal) in enumerate(spots):
            wrapper = _make('transform', f'{leaf}_place{index + 1}', group)
            _align(wrapper, position, normal)
            copy = (cmds.instance(source) if mode == 'instance' else cmds.duplicate(source, returnRootsOnly=True))[0]
            copy = _reparent(_long(copy), wrapper)
            factor = scale + (rng.uniform(-random_scale, random_scale) if random_scale else 0.0)
            spin = rotate + (rng.uniform(0, random_rotate) if random_rotate else 0.0)
            _inner(copy, spin, depth, max(factor, 1e-4))
            out.details.append(wrapper)
        out.changed.append(group)
    out.message = f'已放置 {len(spots)} 个 {leaf}；每个副本的父物体对齐法线，副本本身的 rotateY、translateY、scale 对应旋转、深度和缩放。'
    return out


# --------------------------------------------------------------------------- parts
PART_KINDS = ('hex_nut', 'square_nut', 'washer', 'hex_bolt', 'pan_screw', 'socket_screw', 'pipe', 'flange')


def _primitive(kind, name, parent, y=0.0, **flags):
    cmds = commands()
    node = getattr(cmds, kind)(name=name, constructionHistory=True, **flags)[0]
    node = _reparent(_long(node), parent)
    cmds.setAttr(node + '.translateY', y)
    return node


def _boolean(a, b, operation, parent, name):
    """Live polyCBoolOp; the emptied input transforms stay hidden under `parent` (they drive it)."""
    cmds = commands()
    result = cmds.polyCBoolOp(a, b, operation=operation, constructionHistory=True, name=name)[0]
    for node in (a, b):
        if cmds.objExists(node):
            cmds.setAttr(node + '.visibility', False)
    result = _reparent(_long(result), parent)
    cmds.setAttr(result + '.inheritsTransform', False)
    return result


def _recess(head, kind, size, top, parent, segments):
    cmds = commands()
    depth = size * 0.3
    if kind == 'none':
        return head
    if kind == 'hex':
        cutters = [_primitive('polyCylinder', 'recess', parent, top, radius=size * 0.4, height=depth * 2,
                              subdivisionsAxis=6)]
    else:
        cutters = [_primitive('polyCube', 'recess', parent, top, width=size * 2.2, height=depth * 2,
                              depth=size * 0.2)]
        if kind == 'cross':
            cutters.append(_primitive('polyCube', 'recess', parent, top, width=size * 0.2, height=depth * 2,
                                      depth=size * 2.2))
    for cutter in cutters:
        head = _boolean(head, cutter, 2, parent, 'head')
    return head


def _build_part(kind, size, length, recess, segments, parent):
    """Part in local space: sits on y = 0 with +Y up; screws and bolts point their shaft to -Y."""
    s = size
    if kind in ('hex_nut', 'square_nut'):
        h = 0.8 * s
        body = _primitive('polyCylinder', 'nut', parent, h / 2, radius=s, height=h,
                          subdivisionsAxis=6 if kind == 'hex_nut' else 4)
        hole = _primitive('polyCylinder', 'hole', parent, h / 2, radius=0.55 * s, height=h * 2,
                          subdivisionsAxis=segments)
        return _boolean(body, hole, 2, parent, kind)
    if kind == 'washer':
        return _primitive('polyPipe', kind, parent, 0.075 * s, radius=s, height=0.15 * s, thickness=0.45 * s,
                          subdivisionsAxis=segments)
    if kind == 'pipe':
        return _primitive('polyPipe', kind, parent, length / 2, radius=s, height=length, thickness=0.2 * s,
                          subdivisionsAxis=segments)
    if kind == 'flange':
        pipe = _primitive('polyPipe', 'pipe', parent, length / 2, radius=s, height=length, thickness=0.2 * s,
                          subdivisionsAxis=segments)
        ring = _primitive('polyPipe', 'ring', parent, 0.15 * s, radius=1.8 * s, height=0.3 * s, thickness=0.9 * s,
                          subdivisionsAxis=segments)
        return _boolean(pipe, ring, 1, parent, kind)
    shaft = _primitive('polyCylinder', 'shaft', parent, -length / 2, radius=0.5 * s, height=length,
                       subdivisionsAxis=segments)
    if kind == 'hex_bolt':
        head = _primitive('polyCylinder', 'head', parent, 0.3 * s, radius=s, height=0.6 * s, subdivisionsAxis=6)
        top = 0.6 * s
    elif kind == 'socket_screw':
        head = _primitive('polyCylinder', 'head', parent, 0.4 * s, radius=0.8 * s, height=0.8 * s,
                          subdivisionsAxis=segments)
        top = 0.8 * s
    else:
        head = _primitive('polyCylinder', 'head', parent, 0.25 * s, radius=s, height=0.5 * s,
                          subdivisionsAxis=segments, roundCap=True, subdivisionsCaps=2)
        top = 0.5 * s
    if kind != 'hex_bolt':
        head = _recess(head, recess, s if kind == 'pan_screw' else 0.8 * s, top, parent, segments)
    return _boolean(head, shaft, 1, parent, kind)


def create_part(kind='hex_nut', size=1.0, length=3.0, recess='cross', segments=24, depth=0.0, nodes=None):
    """Parametric nut / bolt / screw / washer / pipe; one per selected component, else at the origin."""
    cmds = commands()
    if kind not in PART_KINDS:
        raise ValueError(f'未知零件类型：{kind}')
    if recess not in ('none', 'slot', 'cross', 'hex'):
        raise ValueError(f'未知槽型：{recess}')
    if size <= 0 or length <= 0 or segments < 3:
        raise ValueError('尺寸和长度必须大于 0，圆周分段至少为 3。')
    components = _components(nodes)
    from maya.api import OpenMaya as om
    spots = placements(components) if components else [(om.MVector(), om.MVector(0, 1, 0))]
    out = ModelingResult()
    with atomic_undo_group('创建机械零件'):
        group = _make('transform', kind + '_grp')
        for index, (position, normal) in enumerate(spots):
            wrapper = _make('transform', f'{kind}{index + 1}', group)
            inner = _make('transform', f'{kind}{index + 1}_offset', wrapper)
            cmds.setAttr(inner + '.translateY', depth)
            result = _build_part(kind, size, length, recess, segments, inner)
            for mesh in cmds.listRelatives(result, shapes=True, fullPath=True) or []:
                cmds.sets(mesh, edit=True, forceElement='initialShadingGroup')
            _align(wrapper, position, normal)
            out.details.append(by_uuid(uuid_of(result)))
        out.changed.append(group)
    out.message = (f'已创建 {len(spots)} 个零件。尺寸可在隐藏的输入物体（polyCylinder / polyPipe / polyCube）'
                   '历史节点上继续修改，布尔结果自动更新。')
    return out
