"""Batch OBJ export and import (batch 024).

Source (read only, independently reimplemented): Multi OBJ Tool v1.1, Paul "MoP" Greveson
(MSTools/建模/批量导入导出OBJ.mel, 620 lines, no license). The file browser list, delete-file
and open-in-Explorer menu items are interface helpers and are not repeated.
"""
import fnmatch
import os

from ..host.scene import atomic_undo_group, commands
from .modeling_common import ModelingResult, transforms


def _plugin():
    cmds = commands()
    if not cmds.pluginInfo('objExport', query=True, loaded=True):
        cmds.loadPlugin('objExport', quiet=True)


def _folder(folder, create=False):
    if not folder or not folder.strip():
        raise ValueError('请填写文件夹路径。')
    folder = os.path.abspath(os.path.expanduser(folder.strip()))
    if not os.path.isdir(folder):
        if not create:
            raise ValueError(f'文件夹不存在：{folder}')
        os.makedirs(folder)
    return folder


def export_obj(folder='', groups=False, point_groups=False, materials=False, smoothing=True, normals=True,
               overwrite=True, nodes=None):
    """Export each selected mesh transform to <folder>/<short name>.obj.

    Original mopMultiObjTool.export (lines 122-157): keep selected transforms with a mesh shape,
    select each one and run file -es -type OBJexport with options groups/ptgroups/materials/
    smoothing/normals (getExportOptions, lines 56-64), then restore the selection.
    """
    cmds = commands()
    folder = _folder(folder, create=True)
    meshes = transforms(nodes, 'mesh', '请选择要导出的多边形模型。')
    options = ';'.join(f'{k}={int(v)}' for k, v in (('groups', groups), ('ptgroups', point_groups),
                                                      ('materials', materials), ('smoothing', smoothing),
                                                      ('normals', normals)))
    names = [m.rsplit('|', 1)[-1].replace(':', '_') for m in meshes]
    duplicates = {n for n in names if names.count(n) > 1}
    if duplicates:
        raise ValueError('有重名模型，导出文件会互相覆盖：' + '、'.join(sorted(duplicates)))
    _plugin()
    selection = cmds.ls(selection=True, long=True) or []
    result = ModelingResult()
    try:
        for mesh, name in zip(meshes, names):
            path = os.path.join(folder, name + '.obj').replace('\\', '/')
            if os.path.exists(path) and not overwrite:
                result.skipped[mesh] = '文件已存在。'
                continue
            cmds.select(mesh, replace=True)
            cmds.file(path, force=True, exportSelected=True, type='OBJexport', options=options, preserveReferences=True)
            result.changed.append(path)
    finally:
        cmds.select(selection, replace=True) if selection else cmds.select(clear=True)
    result.message = f'已导出 {len(result.changed)} 个 OBJ 文件到 {folder}。'
    return result


def import_obj(folder='', pattern='*.obj', multiple_objects=True, namespace=False, nodes=None):
    """Import every OBJ in a folder whose name matches the pattern.

    Original mopMultiObjTool.import (lines 73-118): for each listed file run file -import
    -type OBJ with mo=<multiple objects>; with mo=0 it also passes -ra true and -rpr <file
    base name>; the namespace option uses -ns <file base name> instead. nodes is not used.
    """
    cmds = commands()
    folder = _folder(folder)
    pattern = pattern.strip() or '*.obj'
    files = sorted(f for f in os.listdir(folder)
                   if f.lower().endswith('.obj') and fnmatch.fnmatch(f.lower(), pattern.lower()))
    if not files:
        raise ValueError('文件夹中没有匹配的 OBJ 文件。')
    _plugin()
    result = ModelingResult()
    with atomic_undo_group('批量导入 OBJ', restore_selection=False):
        for name in files:
            path = os.path.join(folder, name).replace('\\', '/')
            prefix = os.path.splitext(name)[0].lower().replace(' ', '_').replace('.', '_')
            flags = {'i': True, 'type': 'OBJ', 'options': f'mo={int(multiple_objects)}', 'preserveReferences': True,
                     'returnNewNodes': True}
            if namespace:
                flags['namespace'] = prefix
            elif not multiple_objects:
                flags.update(renameAll=True, renamingPrefix=prefix)
            new = cmds.file(path, **flags) or []
            result.changed.extend(cmds.ls(new, type='transform', long=True))
            result.details.append(path)
        if result.changed:
            cmds.select(result.changed)
    result.message = f'已导入 {len(result.details)} 个 OBJ 文件。'
    return result
