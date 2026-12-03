"""Scene repairs rebuilt from the names of encrypted .mst5 tools in the package.

The .mst5 payloads are not decrypted or executed. Each entry implements the behaviour
the tool name states, with standard Maya commands.
"""
import os
from dataclasses import dataclass, field

from ..host.scene import commands, resolve_nodes, atomic_undo_group


@dataclass
class RepairResult:
    changed: list = field(default_factory=list)
    details: list = field(default_factory=list)
    skipped: dict = field(default_factory=dict)
    message: str = ''


def unlock_initial_shading_group():
    """解锁initialShadingGroup节点: restore the default shading groups after scripts locked them."""
    cmds = commands()
    result = RepairResult()
    with atomic_undo_group('解锁默认着色组'):
        for node in ('initialShadingGroup', 'initialParticleSE', 'lambert1'):
            if not cmds.objExists(node):
                continue
            locked = cmds.lockNode(node, query=True, lock=True)[0]
            unlocked_plugs = cmds.lockNode(node, query=True, lockUnpublished=True)[0]
            if locked or unlocked_plugs:
                cmds.lockNode(node, lock=False, lockUnpublished=False)
                result.changed.append(node)
            if node != 'lambert1':
                for plug in ('dagSetMembers', 'dnSetMembers'):
                    if cmds.objExists(node+'.'+plug) and cmds.getAttr(node+'.'+plug, lock=True):
                        cmds.setAttr(node+'.'+plug, lock=False)
                        result.changed.append(node+'.'+plug)
    result.message = f'已解锁 {len(result.changed)} 项默认着色节点或属性。' if result.changed else '默认着色组未被锁定。'
    return result


def select_inward_faces(nodes=None):
    """获取法线朝里的面: faces whose winding disagrees with Maya's conform result."""
    from maya.api import OpenMaya as om
    cmds = commands()
    meshes = []
    for node in resolve_nodes(nodes):
        shapes = [node] if cmds.nodeType(node) == 'mesh' else cmds.listRelatives(
            node, shapes=True, type='mesh', fullPath=True, noIntermediate=True) or []
        meshes.extend(shapes)
    if not meshes:
        raise ValueError('请选择多边形模型。')
    found = []
    details = []
    for mesh in dict.fromkeys(meshes):
        transform = cmds.listRelatives(mesh, parent=True, fullPath=True)[0]
        original = _face_normals(mesh)
        copy = cmds.duplicate(transform, name='ubikInwardProbe')[0]
        try:
            copy_shape = cmds.listRelatives(copy, shapes=True, type='mesh', fullPath=True, noIntermediate=True)[0]
            cmds.polyNormal(copy_shape, normalMode=2, userNormalMode=0, constructionHistory=False)
            conformed = _face_normals(copy_shape)
        finally:
            cmds.delete(copy)
        flipped = [i for i, (a, b) in enumerate(zip(original, conformed)) if a*b < 0]
        found.extend(f'{transform}.f[{i}]' for i in flipped)
        details.append({'mesh': transform, 'inward_faces': len(flipped)})
    cmds.select(found, replace=True) if found else cmds.select(clear=True)
    result = RepairResult(changed=found, details=details)
    result.message = f'找到 {len(found)} 个与相邻面朝向相反的面，已选中。' if found else '没有找到朝向相反的面。'
    return result


def _face_normals(mesh):
    from maya.api import OpenMaya as om
    selection = om.MSelectionList()
    selection.add(mesh)
    fn = om.MFnMesh(selection.getDagPath(0))
    return [fn.getPolygonNormal(i) for i in range(fn.numPolygons)]


def recover_offscreen_windows():
    """找回丢失的窗口: move Maya windows back to the main screen and keep their size."""
    cmds = commands()
    if cmds.about(batch=True):
        raise RuntimeError('此工具需要 Maya 图形界面。')
    result = RepairResult()
    for window in cmds.lsUI(windows=True) or []:
        if window == 'MayaWindow' or not cmds.window(window, query=True, visible=True):
            continue
        top, left = cmds.window(window, query=True, topLeftCorner=True)
        if top < 0 or left < 0 or top > 2000 or left > 4000:
            cmds.window(window, edit=True, topLeftCorner=(100, 100))
            result.changed.append(window)
    result.message = f'已把 {len(result.changed)} 个窗口移回屏幕。'
    return result


def edit_alembic_paths(search='', replace='', nodes=None, apply=False):
    """alembic路径修改器: list or rewrite AlembicNode file paths by text replacement."""
    cmds = commands()
    if nodes:
        targets = [n for n in resolve_nodes(nodes) if cmds.nodeType(n) == 'AlembicNode']
    else:
        targets = cmds.ls(type='AlembicNode', long=True) if 'AlembicNode' in (cmds.allNodeTypes() or []) else []
    if not targets:
        raise ValueError('场景中没有 Alembic 缓存节点。')
    result = RepairResult()
    plans = []
    for node in targets:
        path = cmds.getAttr(node+'.abc_File') or ''
        new = path.replace(search, replace) if search else path
        exists = os.path.isfile(new)
        result.details.append({'node': node, 'path': path, 'new_path': new, 'new_path_exists': exists})
        if new != path:
            plans.append((node, new))
    if apply:
        if not search:
            raise ValueError('请填写要查找的路径文字。')
        with atomic_undo_group('修改 Alembic 路径'):
            for node, new in plans:
                cmds.setAttr(node+'.abc_File', new, type='string')
                result.changed.append(node)
        result.message = f'已修改 {len(result.changed)} 个 Alembic 节点的路径。'
    else:
        result.message = f'共有 {len(targets)} 个 Alembic 节点，{len(plans)} 个会被替换（预览，未修改）。'
    return result
