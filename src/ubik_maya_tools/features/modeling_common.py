"""Shared helpers for batch 024 modeling, layout, curve and camera tools."""
from dataclasses import dataclass, field

from ..host.scene import commands, node_edit_reason, resolve_nodes


@dataclass
class ModelingResult:
    changed: list = field(default_factory=list)
    details: list = field(default_factory=list)
    skipped: dict = field(default_factory=dict)
    message: str = ''


def long_name(node):
    return commands().ls(node, long=True)[0]


def by_uuid(uuid):
    found = commands().ls(uuid, long=True) or []
    return found[0] if found else None


def uuid_of(node):
    return commands().ls(node, uuid=True)[0]


def require_editable(nodes):
    """Reject referenced or locked nodes before any scene write."""
    for node in nodes:
        reason = node_edit_reason(node)
        if reason:
            raise ValueError(f'{node}：{reason}')


def transforms(nodes=None, shape_type=None, message='请选择物体。'):
    """Resolve selection to unique transforms; optionally require a shape type."""
    cmds = commands()
    try:
        items = resolve_nodes(nodes)
    except ValueError:
        raise ValueError(message)
    result = []
    for node in items:
        if cmds.objectType(node, isAType='shape'):
            node = cmds.listRelatives(node, parent=True, fullPath=True)[0]
        if cmds.nodeType(node) not in ('transform', 'joint') and not cmds.objectType(node, isAType='transform'):
            continue
        if shape_type and not shapes(node, shape_type):
            continue
        result.append(node)
    result = list(dict.fromkeys(result))
    if not result:
        raise ValueError(message)
    return result


def shapes(node, shape_type):
    return commands().listRelatives(node, shapes=True, noIntermediate=True, fullPath=True, type=shape_type) or []


def mesh_transform(name, label):
    """Return the transform of one mesh given a name; raise a Chinese error."""
    cmds = commands()
    found = cmds.ls(name, long=True) or []
    if len(found) != 1:
        raise ValueError(f'{label}不存在或名字对应多个节点：{name}')
    node = found[0]
    if cmds.nodeType(node) == 'mesh':
        node = cmds.listRelatives(node, parent=True, fullPath=True)[0]
    if not shapes(node, 'mesh'):
        raise ValueError(f'{label}不是多边形模型：{name}')
    return node


def world_bbox(node):
    return commands().exactWorldBoundingBox(node, calculateExactly=True)


def mesh_fn(node):
    from maya.api import OpenMaya as om
    selection = om.MSelectionList()
    selection.add(shapes(node, 'mesh')[0])
    return om.MFnMesh(selection.getDagPath(0))


def raycast(fn, origin, direction, distance=1e7, both=False):
    """Closest world-space hit on an MFnMesh; returns (point, face) or None."""
    from maya.api import OpenMaya as om
    hit = fn.closestIntersection(om.MFloatPoint(*origin), om.MFloatVector(*direction), om.MSpace.kWorld,
                                 distance, both)
    if hit is None or hit[2] < 0:
        return None
    point = hit[0]
    return (point.x, point.y, point.z), hit[2]
