"""Re-bake file textures from one UV set to another with polyWarpImage (batch 024).

Source (read only, independently reimplemented): mayaWarpImg 0.0.4, MineClever
(MSTools/建模/mayaWarpImg_03.py, 659 lines, Python 2 + PyMEL, no license).
"""
import os

from ..host.scene import atomic_undo_group, commands
from .modeling_common import ModelingResult, require_editable, shapes, transforms

FORMATS = ('png', 'tif', 'jpg', 'tga', 'iff', 'exr')


def _short(node):
    return node.rsplit('|', 1)[-1].rsplit(':', 1)[-1]


def _file_nodes(mesh):
    """File nodes upstream of the surface shaders assigned to the mesh.

    The original __get_fileSource (lines 440-490) only accepted lambert/phong/phongE/blinn and
    collected file nodes connected directly or through bump2d; any shader is accepted here.
    """
    cmds = commands()
    result = []
    for shape in shapes(mesh, 'mesh'):
        for engine in dict.fromkeys(cmds.listConnections(shape, type='shadingEngine') or []):
            shader = cmds.listConnections(engine + '.surfaceShader', source=True, destination=False) or []
            if shader:
                result += cmds.ls(cmds.listHistory(shader[0]) or [], type='file')
    return list(dict.fromkeys(result))


def _require_sets(mesh, *names):
    available = commands().polyUVSet(mesh, query=True, allUVSets=True) or []
    missing = [n for n in names if n not in available]
    if missing:
        raise ValueError(f'{_short(mesh)} 没有 UV 集：' + '、'.join(missing))


def warp_textures(folder='', base_uv='map1', work_uv='uv2', file_format='png', x_resolution=2048,
                  y_resolution=2048, tiled=True, overwrite=True, alpha=True, nodes=None):
    """Write each texture of the selected meshes re-laid from the base UV set onto the work UV set.

    Original mayaWarpImg.warpImg (lines 495-548) and __doWarp (lines 419-438): for every
    selected object with both UV sets, copy them to temporary sets, collect the shader file
    textures and run polyWarpImage -b -ff -t -xr -yr -o -na -iuv -ouv, writing
    <object>_<file>_warp.<format> to the output folder (default: project images).
    """
    cmds = commands()
    if file_format not in FORMATS:
        raise ValueError('请选择输出格式。')
    if base_uv == work_uv:
        raise ValueError('基础 UV 与工作 UV 不能相同。')
    if x_resolution < 1 or y_resolution < 1:
        raise ValueError('分辨率至少为 1。')
    if not folder or not folder.strip():
        folder = os.path.join(cmds.workspace(query=True, rootDirectory=True), 'images')
    folder = os.path.abspath(folder.strip())
    meshes = transforms(nodes, 'mesh', '请选择带贴图的多边形模型。')
    jobs = []
    for mesh in meshes:
        _require_sets(mesh, base_uv, work_uv)
        files = _file_nodes(mesh)
        if not files:
            raise ValueError(f'{_short(mesh)} 的材质没有 file 贴图节点。')
        for node in files:
            source = cmds.getAttr(node + '.fileTextureName')
            if not source or not os.path.isfile(source):
                raise ValueError(f'{node} 的贴图文件不存在：{source}')
            jobs.append((mesh, node, source))
    os.makedirs(folder, exist_ok=True)
    result = ModelingResult()
    for mesh, node, source in jobs:
        target = os.path.join(folder, f'{_short(mesh)}_{_short(node)}_warp.{file_format}').replace('\\', '/')
        if os.path.exists(target) and not overwrite:
            result.skipped[target] = '文件已存在。'
            continue
        cmds.polyWarpImage(mesh, bilinear=True, fileFormat=file_format, tiled=tiled, xResolution=x_resolution,
                           yResolution=y_resolution, overwrite=overwrite, noAlpha=not alpha, inputName=source,
                           outputName=target, inputUvSetName=base_uv, outputUvSetName=work_uv,
                           background=(0, 0, 0))
        result.changed.append(target)
    result.message = f'已输出 {len(result.changed)} 张贴图到 {folder}。'
    return result


def uv_sets(operation='set_current', uv_set='map1', target_set='', nodes=None):
    """Set the current UV set, or copy one UV set into another, on the selected meshes.

    Original mayaWarp_UV_Prefix.prefixUV (lines 596-620) sets the current UV set on every
    selected object that has it; copyUV (lines 622-656) copies the work UV set into the base set.
    """
    cmds = commands()
    if operation not in ('set_current', 'copy'):
        raise ValueError('请选择 UV 集操作。')
    if not uv_set:
        raise ValueError('请填写 UV 集名称。')
    if operation == 'copy' and (not target_set or target_set == uv_set):
        raise ValueError('请填写与来源不同的目标 UV 集。')
    meshes = transforms(nodes, 'mesh', '请选择多边形模型。')
    require_editable(meshes)
    for mesh in meshes:
        _require_sets(mesh, uv_set)
    result = ModelingResult()
    with atomic_undo_group('编辑 UV 集'):
        for mesh in meshes:
            if operation == 'set_current':
                cmds.polyUVSet(mesh, currentUVSet=True, uvSet=uv_set)
            else:
                existing = cmds.polyUVSet(mesh, query=True, allUVSets=True) or []
                if target_set not in existing:
                    cmds.polyUVSet(mesh, create=True, uvSet=target_set)
                cmds.polyUVSet(mesh, copy=True, uvSet=uv_set, newUVSet=target_set)
            result.changed.append(mesh)
    result.message = f'已处理 {len(result.changed)} 个模型的 UV 集。'
    return result
