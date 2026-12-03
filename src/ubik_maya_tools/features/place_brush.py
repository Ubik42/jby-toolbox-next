"""Interactive click-and-drag placement on ground meshes (batch 027).

Source (read only, independently reimplemented): Place_tool V2.1, 我東
(MSTools/建模/Place_tool.py, 467 lines, no license). crea_run (lines 197-228) creates the
draggerContext 'screenToEnvironment' with press and drag callbacks and makes it the current
tool; selSpot_2d_click/_drag (lines 310-356) turn the mouse position into a world ray with
M3dView.viewToWorld, several rays scattered inside the soft-select radius when soft selection
is on; run_cultivate (lines 230-293) intersects the ray with the ground meshes and duplicates a
random source object at the hit point, then applies the Y offset, random Y rotation, random
scale and normal alignment (lines 295-308, 364-428).

The placement maths is the pure function `placement`; the context callbacks only build rays.
"""
import math
import random

from ..host.scene import atomic_undo_group, commands
from .modeling_common import ModelingResult, by_uuid, mesh_fn, mesh_transform, transforms, uuid_of

CONTEXT = 'ubikPlaceBrushCtx'
_STATE = {}


def placement(point, normal, rng, source_rotation=(0.0, 0.0, 0.0), offset=0.0, rotate_min=0.0, rotate_max=0.0,
              scale_min=1.0, scale_max=1.0, align_normal=False, keep_rotation=False):
    """World position, world rotation (degrees XYZ) and uniform scale factor for one hit.

    Y offset is along world Y (crea_undulate); rotation starts from the source rotation unless
    the object is aligned in absolute mode (outPrint lines 399-406), the object Y axis is turned
    to the normal, and a random yaw about the object's own Y axis is applied first (crea_rotate).
    """
    from maya.api import OpenMaya as om
    rotation = om.MQuaternion()
    if keep_rotation or not align_normal:
        rotation = om.MEulerRotation(*[math.radians(v) for v in source_rotation]).asQuaternion()
    if align_normal:
        n = om.MVector(*normal)
        if n.length() < 1e-9:
            raise ValueError('法线长度为 0。')
        rotation = rotation * om.MQuaternion(om.MVector(0, 1, 0), n.normal())
    if rotate_max > rotate_min or rotate_min:
        yaw = math.radians(rng.uniform(rotate_min, rotate_max))
        rotation = om.MQuaternion(yaw, om.MVector(0, 1, 0)) * rotation
    factor = rng.uniform(scale_min, scale_max) if (scale_min, scale_max) != (1.0, 1.0) else 1.0
    euler = rotation.asEulerRotation()
    return {'position': (point[0], point[1] + offset, point[2]),
            'rotation': tuple(math.degrees(v) for v in (euler.x, euler.y, euler.z)),
            'scale': factor}


def _hit(grounds, origin, direction):
    """Nearest hit of a world ray on the ground meshes: (point, face normal) or None."""
    from maya.api import OpenMaya as om
    best = None
    for name in grounds:
        node = by_uuid(name)
        if not node:
            continue
        fn = mesh_fn(node)
        hit = fn.closestIntersection(om.MFloatPoint(*origin), om.MFloatVector(*direction), om.MSpace.kWorld,
                                     1e7, False)
        if hit is None or hit[2] < 0:
            continue
        if best is None or hit[1] < best[0]:
            normal = fn.getPolygonNormal(hit[2], om.MSpace.kWorld)
            best = (hit[1], (hit[0].x, hit[0].y, hit[0].z), (normal.x, normal.y, normal.z))
    return best and best[1:]


def place_rays(rays, settings):
    """Duplicate a random source at each ray hit; returns the new transforms.

    rays: [(origin, direction)] in world space. settings come from place_brush. Called inside
    one undo chunk per mouse stroke.
    """
    cmds = commands()
    rng = settings['rng']
    created = []
    for origin, direction in rays:
        found = _hit(settings['grounds'], origin, direction)
        if not found:
            continue
        sources = [s for s in (by_uuid(i) for i in settings['sources']) if s]
        if not sources:
            raise ValueError('放置物体已不存在。')
        source = rng.choice(sources)
        point, normal = found
        values = placement(point, normal, rng, cmds.xform(source, query=True, worldSpace=True, rotation=True),
                           **settings['options'])
        dup = cmds.duplicate(source, returnRootsOnly=True)[0]
        dup_id = uuid_of(dup)
        group = by_uuid(settings['group']) if settings.get('group') else None
        if not group:
            group = cmds.group(empty=True, world=True, name='placeBrush_grp')
            settings['group'] = uuid_of(group)
        cmds.parent(by_uuid(dup_id), group)
        dup = by_uuid(dup_id)
        cmds.xform(dup, worldSpace=True, rotation=values['rotation'])
        if values['scale'] != 1.0:
            cmds.scale(values['scale'], values['scale'], values['scale'], dup, relative=True)
        pivot = cmds.xform(dup, query=True, worldSpace=True, rotatePivot=True)
        target = values['position']
        cmds.move(target[0] - pivot[0], target[1] - pivot[1], target[2] - pivot[2], dup, relative=True,
                  worldSpace=True)
        created.append(by_uuid(dup_id))
    return created


def _screen_rays(x, y):
    """Rays through the click and, with soft selection on, `count` random points around it."""
    from maya.api import OpenMaya as om
    from maya.api import OpenMayaUI as omui
    cmds = commands()
    view = omui.M3dView.active3dView()
    points = [(x, y)]
    if cmds.softSelect(query=True, softSelectEnabled=True):
        # 原 L317-327：软选择开启时在 3 倍软选择半径（按屏幕像素）内随机取点。
        radius = cmds.softSelect(query=True, softSelectDistance=True) * 3
        rng = _STATE['settings']['rng']
        points = [(rng.uniform(x - radius, x + radius), rng.uniform(y - radius, y + radius))
                  for _ in range(_STATE['settings']['count'])]
    rays = []
    for px, py in points:
        origin, direction = om.MPoint(), om.MVector()
        view.viewToWorld(int(px), int(py), origin, direction)
        rays.append(((origin.x, origin.y, origin.z), (direction.x, direction.y, direction.z)))
    return rays


def _on_event(kind):
    cmds = commands()
    flag = {'press': 'anchorPoint', 'drag': 'dragPoint'}[kind]
    x, y, _ = cmds.draggerContext(CONTEXT, query=True, **{flag: True})
    try:
        created = place_rays(_screen_rays(x, y), _STATE['settings'])
    except ValueError as error:
        cmds.warning(str(error))
        return
    if created:
        cmds.select(created, replace=True)
    cmds.refresh(currentView=True)


def _on_press():
    commands().undoInfo(openChunk=True, chunkName='视图放置物体')
    _on_event('press')


def _on_release():
    commands().undoInfo(closeChunk=True)


def place_brush(ground='', count=5, offset=0.0, rotate_min=0.0, rotate_max=0.0, scale_min=1.0, scale_max=1.0,
                align_normal=False, keep_rotation=False, nodes=None):
    """Start the viewport placement tool: click or drag on the ground to place copies.

    ground may list several meshes separated by commas (原 L206-216). count is the number of
    copies per mouse event when Maya soft selection is on (原 soft_vle_sbox); without soft
    selection each event places one copy. Each mouse stroke is one undo step.
    """
    cmds = commands()
    names = [n.strip() for n in (ground or '').split(',') if n.strip()]
    if not names:
        raise ValueError('请载入地面模型。')
    if count < 1:
        raise ValueError('数量至少为 1。')
    if rotate_min > rotate_max or scale_min > scale_max:
        raise ValueError('最小值不能大于最大值。')
    if scale_min <= 0:
        raise ValueError('缩放值应大于 0。')
    grounds = [mesh_transform(n, '地面模型') for n in names]
    sources = [n for n in transforms(nodes, message='请选择要放置的物体。') if n not in grounds]
    if not sources:
        raise ValueError('请选择地面以外的放置物体。')
    if cmds.about(batch=True):
        raise RuntimeError('视图放置工具需要 Maya 图形界面。')
    _STATE['settings'] = {
        'grounds': [uuid_of(g) for g in grounds], 'sources': [uuid_of(s) for s in sources], 'count': count,
        'rng': random.Random(), 'group': None,
        'options': {'offset': offset, 'rotate_min': rotate_min, 'rotate_max': rotate_max,
                    'scale_min': scale_min, 'scale_max': scale_max, 'align_normal': align_normal,
                    'keep_rotation': keep_rotation}}
    if cmds.draggerContext(CONTEXT, exists=True):
        cmds.deleteUI(CONTEXT)
    cmds.draggerContext(CONTEXT, pressCommand=_on_press, dragCommand=lambda: _on_event('drag'),
                        releaseCommand=_on_release, cursor='crossHair', name=CONTEXT)
    cmds.setToolTo(CONTEXT)
    return ModelingResult(details=[CONTEXT], message='视图放置工具已启用：在地面上点击或拖动放置物体，按 Q 退出。')
