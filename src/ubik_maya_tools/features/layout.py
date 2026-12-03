"""Object placement and layout tools (batch 024).

Sources (read only, independently reimplemented):
- 落地插件 / Snap To Ground Tool, Ryan Nolan (MSTools/建模/落地插件.py, 92 lines, obfuscated).
- Arrange_tool V1.2, 我東 (MSTools/建模/Arrange_tool.py, 386 lines).
- EL Distribute v1.0, Copyright (c) 2019 Erik Lehmann (MST_DATA/scripts/EL_Distribute.py, 285 lines).
- Place_tool V2.1, 我東 (MSTools/建模/Place_tool.py, 467 lines).
- KTools v1.00 move X/Y/Z to zero, Klaudio Ladavac (MSTools/建模/KTools_v1.00.mel, lines 382-391).
"""
import math
import random

from ..host.scene import atomic_undo_group, commands
from .modeling_common import (ModelingResult, mesh_fn, mesh_transform, raycast, require_editable,
                              transforms, uuid_of, by_uuid, world_bbox)

AXES = {'x': 0, 'y': 1, 'z': 2}
PLANES = {'xy': (0, 1, 2), 'xz': (0, 2, 1), 'zy': (2, 1, 0)}  # width, height, depth axis


def _center(box):
    return [(box[i] + box[i + 3]) * .5 for i in range(3)]


def _move_world(node, delta):
    if any(abs(v) > 1e-12 for v in delta):
        commands().move(delta[0], delta[1], delta[2], node, relative=True, worldSpace=True)


def snap_to_ground(ground='', mode='pivot', nodes=None):
    """Cast a ray straight down from each object and move it onto the ground mesh.

    Original 落地插件.py lines 31-39: ray from the object's translate along (0,-1,0) through
    MFnMesh.closestIntersection, then translateY = hit Y; objects below the ground are ignored.
    mode 'pivot' uses the world rotate pivot, 'bottom' uses the bounding box bottom centre.
    """
    cmds = commands()
    if not ground:
        raise ValueError('请载入地面模型。')
    if mode not in ('pivot', 'bottom'):
        raise ValueError('请选择落地基准。')
    ground = mesh_transform(ground, '地面模型')
    targets = [n for n in transforms(nodes, message='请选择要落地的物体。') if n != ground]
    if not targets:
        raise ValueError('请选择地面以外的物体。')
    require_editable(targets)
    fn = mesh_fn(ground)
    result = ModelingResult()
    with atomic_undo_group('物体落地'):
        for node in targets:
            if mode == 'pivot':
                origin = cmds.xform(node, query=True, worldSpace=True, rotatePivot=True)
            else:
                box = world_bbox(node)
                origin = [(box[0] + box[3]) * .5, box[1], (box[2] + box[5]) * .5]
            hit = raycast(fn, origin, (0, -1, 0))
            if not hit:
                result.skipped[node] = '物体下方没有地面。'
                continue
            _move_world(node, (0, hit[0][1] - origin[1], 0))
            result.changed.append(node)
            result.details.append((node, round(hit[0][1], 4)))
    result.message = f'已落地 {len(result.changed)} 个物体，跳过 {len(result.skipped)} 个。'
    return result


def arrange_grid(columns=4, spacing_x=0.0, spacing_y=0.0, plane='xy', order='area', nodes=None):
    """Lay objects out in rows by bounding box, edge to edge, centred on the world origin.

    Original Arrange_tool.py: get_sort_lis (lines 286-326) sorts by bbox area ascending;
    crea_run (lines 134-284) puts the first column's centre at 0, steps each next object by
    half widths plus the horizontal gap, and stacks rows by half heights of the tallest object
    plus the vertical gap (crea_sort, lines 328-343). Depth axis centres go to 0.
    """
    if plane not in PLANES:
        raise ValueError('请选择排布平面。')
    if order not in ('area', 'selection'):
        raise ValueError('请选择排序方式。')
    if columns < 1:
        raise ValueError('每行个数至少为 1。')
    targets = transforms(nodes, message='请选择要排布的物体。')
    require_editable(targets)
    w, h, d = PLANES[plane]
    boxes = {n: world_bbox(n) for n in targets}
    size = {n: [boxes[n][i + 3] - boxes[n][i] for i in range(3)] for n in targets}
    if order == 'area':
        targets = sorted(targets, key=lambda n: size[n][w] * size[n][h])
    columns = min(columns, len(targets))
    rows = [targets[i:i + columns] for i in range(0, len(targets), columns)]
    result = ModelingResult()
    with atomic_undo_group('排布物体'):
        row_center = 0.0
        for r, row in enumerate(rows):
            tallest = max(size[n][h] for n in row)
            if r:
                row_center += previous / 2 + tallest / 2 + spacing_y
            previous = tallest
            cursor = None
            for node in row:
                half = size[node][w] / 2
                cursor = 0.0 if cursor is None else cursor + half + spacing_x
                target = [0.0, 0.0, 0.0]
                target[w], target[h], target[d] = cursor, row_center, 0.0
                current = _center(boxes[node])
                _move_world(node, [target[i] - current[i] for i in range(3)])
                cursor += half
                result.changed.append(node)
    result.message = f'已排布 {len(result.changed)} 个物体，共 {len(rows)} 行。'
    return result


def distribute_along_axis(axis='x', direction='plus', spacing=0.0, nodes=None):
    """Place objects one after another along an axis by their bounding boxes.

    Original EL_Distribute.py elDistributeMethod (lines 144-204) moves stacked objects in
    selection order by the running sum of bbox lengths plus spacing; the first object stays.
    This version places each bbox relative to the first object's bbox centre, so the result
    does not depend on the objects starting at the same place.
    """
    if axis not in AXES:
        raise ValueError('请选择分布轴。')
    if direction not in ('plus', 'minus'):
        raise ValueError('请选择分布方向。')
    if spacing < 0:
        raise ValueError('间距不能为负数。')
    targets = transforms(nodes, message='请按顺序选择至少两个物体。')
    if len(targets) < 2:
        raise ValueError('请按顺序选择至少两个物体。')
    require_editable(targets)
    a = AXES[axis]
    sign = 1 if direction == 'plus' else -1
    boxes = [world_bbox(n) for n in targets]
    result = ModelingResult()
    with atomic_undo_group('沿轴分布物体'):
        edge = _center(boxes[0])[a] + sign * (boxes[0][a + 3] - boxes[0][a]) / 2
        for node, box in zip(targets[1:], boxes[1:]):
            length = box[a + 3] - box[a]
            target = edge + sign * (spacing + length / 2)
            delta = [0.0, 0.0, 0.0]
            delta[a] = target - _center(box)[a]
            _move_world(node, delta)
            edge = target + sign * length / 2
            result.changed.append(node)
    result.message = f'已沿 {axis.upper()} 轴分布 {len(result.changed)} 个物体。'
    return result


def _surface_samples(fn, count, rng):
    """Uniform random points on mesh triangles (world space) with the hit face normal."""
    from maya.api import OpenMaya as om
    counts, vertices = fn.getTriangles()
    points = fn.getPoints(om.MSpace.kWorld)
    tris, areas = [], []
    face = 0
    cursor = 0
    for face, n in enumerate(counts):
        for _ in range(n):
            a, b, c = (points[vertices[cursor + k]] for k in range(3))
            area = ((b - a) ^ (c - a)).length() * .5
            if area > 1e-12:
                tris.append((face, a, b, c))
                areas.append(area)
            cursor += 3
    if not tris:
        raise ValueError('地面模型没有有效的面。')
    picks = rng.choices(range(len(tris)), weights=areas, k=count)
    samples = []
    for index in picks:
        face, a, b, c = tris[index]
        u, v = rng.random(), rng.random()
        if u + v > 1:
            u, v = 1 - u, 1 - v
        p = a + (b - a) * u + (c - a) * v
        normal = fn.getPolygonNormal(face, om.MSpace.kWorld)
        samples.append(((p.x, p.y, p.z), normal))
    return samples


def scatter_on_surface(ground='', count=20, seed=0, offset=0.0, rotate_min=0.0, rotate_max=0.0,
                       scale_min=1.0, scale_max=1.0, align_normal=False, keep_rotation=False, nodes=None):
    """Duplicate the selected objects at random points on a ground mesh.

    Original Place_tool.py run_cultivate (lines 230-293): a viewport click or drag casts rays
    (several within the soft-select radius) onto the ground, duplicates a random source object
    at each hit, then optionally adds a Y offset (crea_undulate), a random object-space Y
    rotation (crea_rotate), a random uniform scale (crea_scale), and aligns Y to the hit face
    normal (outPrint/getY_vector, lines 364-428; relative mode adds the source rotation).
    The interactive brush is replaced by area-weighted random samples over the whole mesh.
    """
    from maya.api import OpenMaya as om
    cmds = commands()
    if not ground:
        raise ValueError('请载入地面模型。')
    if count < 1:
        raise ValueError('数量至少为 1。')
    if rotate_min > rotate_max or scale_min > scale_max:
        raise ValueError('最小值不能大于最大值。')
    if scale_min <= 0:
        raise ValueError('缩放值应大于 0。')
    ground = mesh_transform(ground, '地面模型')
    sources = [n for n in transforms(nodes, message='请选择要放置的物体。') if n != ground]
    if not sources:
        raise ValueError('请选择地面以外的放置物体。')
    rng = random.Random(seed)
    samples = _surface_samples(mesh_fn(ground), count, rng)
    result = ModelingResult()
    with atomic_undo_group('表面散布物体', restore_selection=False):
        group = cmds.group(empty=True, world=True, name=ground.rsplit('|', 1)[-1] + '_scatter_grp')
        group_id = uuid_of(group)
        for point, normal in samples:
            source = rng.choice(sources)
            dup = cmds.duplicate(source, returnRootsOnly=True)[0]
            dup = cmds.parent(dup, by_uuid(group_id))[0]
            dup_id = uuid_of(dup)
            dup = by_uuid(dup_id)
            rotation = om.MQuaternion()
            if keep_rotation or not align_normal:
                euler = [math.radians(v) for v in cmds.xform(source, query=True, worldSpace=True, rotation=True)]
                rotation = om.MEulerRotation(*euler).asQuaternion()
            if align_normal:
                rotation = rotation * om.MQuaternion(om.MVector(0, 1, 0), om.MVector(normal))
            euler = rotation.asEulerRotation()
            cmds.xform(dup, worldSpace=True, rotation=[math.degrees(v) for v in (euler.x, euler.y, euler.z)])
            pivot = cmds.xform(dup, query=True, worldSpace=True, rotatePivot=True)
            _move_world(dup, [point[0] - pivot[0], point[1] + offset - pivot[1], point[2] - pivot[2]])
            if rotate_max > rotate_min or rotate_min:
                cmds.rotate(0, rng.uniform(rotate_min, rotate_max), 0, dup, relative=True, objectSpace=True)
            if scale_max != 1.0 or scale_min != 1.0:
                factor = rng.uniform(scale_min, scale_max)
                cmds.scale(factor, factor, factor, dup, relative=True)
            result.changed.append(by_uuid(dup_id))
        result.details.append(by_uuid(group_id))
        cmds.select(result.changed)
    result.message = f'已在 {ground.rsplit("|", 1)[-1]} 上放置 {len(result.changed)} 个物体。'
    return result


def zero_axis(axis='x', nodes=None):
    """Move objects or components to world 0 on one axis (KTools move1/2/3, lines 389-391)."""
    cmds = commands()
    if axis not in AXES:
        raise ValueError('请选择轴向。')
    items = cmds.ls(selection=True, long=True) if nodes is None else cmds.ls(nodes, long=True)
    if not items:
        raise ValueError('请选择物体或组件。')
    owners = list(dict.fromkeys(cmds.ls(items, objectsOnly=True, long=True)))
    require_editable(owners)
    result = ModelingResult()
    with atomic_undo_group('归零到世界轴'):
        cmds.move(0, items, absolute=True, worldSpace=True, **{axis: True})
        result.changed.extend(owners)
    result.message = f'已把所选内容的世界 {axis.upper()} 坐标设为 0。'
    return result
