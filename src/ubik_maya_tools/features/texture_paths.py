"""File texture path management and normal map baking from batch 025.

Sources (read only):
- MSTools/建模/File Texture Manager（劲爆羊更新版）.mel, FileTextureManager 4.0.4 by Crow Yeh (YE Feng),
  "All Rights Reserved"; behaviour re-implemented independently: FTM_FileTextureAnalyst 164-256,
  FTM_FCFileRegularName 354-446, FTM_FilterSetup 754-793, FTM_Substitute 972-1023, FTM_Function 1301-1500.
- animate8/渲染/烘焙法线贴图工具.mel (gtNormTextureMake 116-480): option 1 bake and connect, option 2 connect,
  option 3 remove. Baking now uses Maya surfaceSampler (tangent space) instead of convertSolidTx of a camera
  normal network.
"""
import glob
import os
import re
import shutil

from ..host.scene import atomic_undo_group, commands, node_edit_reason, plug_edit_reason, resolve_nodes
from .render_tools import RenderResult

TEXTURE_TYPES = ('file', 'psdFileTex', 'aiImage')
PATH_ATTR = {'file': 'fileTextureName', 'psdFileTex': 'fileTextureName', 'aiImage': 'filename'}
INVENTORIES = {'defaultTextureList1', 'defaultRenderUtilityList1', 'defaultShaderList1'}
TOKEN = re.compile(r'<udim>|<u>|<v>|<f>|<tile>|<uvtile>|u<u>_v<v>|#+', re.I)


def _texture_nodes(nodes=None, scope='selection'):
    cmds = commands()
    types = [t for t in TEXTURE_TYPES if t in (cmds.allNodeTypes() or [])]
    if scope == 'all':
        found = cmds.ls(type=types, long=True) or []
    elif scope == 'selection':
        found = cmds.ls(resolve_nodes(nodes), type=types, long=True) or []
    else:
        raise ValueError('范围只能是 selection 或 all。')
    if not found:
        raise ValueError('没有找到贴图节点（file、psdFileTex 或 aiImage）。')
    return found


def _path_plug(node):
    return node + '.' + PATH_ATTR[commands().nodeType(node)]


def _norm(path):
    return (path or '').replace('\\', '/')


def _existing_files(path):
    """All files on disk behind a path; tile and frame tokens expand by glob."""
    if not path:
        return []
    if TOKEN.search(path):
        return sorted(glob.glob(TOKEN.sub('*', path)))
    return [path] if os.path.isfile(path) else []


def _split_name(short):
    """base, sequence number, extension (FTM_FCFileRegularName 354-446, without the .bot case)."""
    pieces = short.split('.')
    ext = seq = ''
    if len(pieces) > 1 and not pieces[-1].isdigit():
        ext = pieces.pop()
    if len(pieces) > 1 and pieces[-1].isdigit():
        seq = pieces.pop()
    return '.'.join(pieces), seq, ext


def analyse_textures(select_missing=False, nodes=None):
    """Group texture nodes by directory and report missing files (FTM_FileTextureAnalyst 164-256)."""
    cmds = commands()
    textures = _texture_nodes(scope='all')
    groups, missing = {}, []
    for node in textures:
        path = _norm(cmds.getAttr(_path_plug(node)))
        folder = os.path.dirname(path)
        key = '<未指定贴图>' if not path else ('<缺少路径>' if not folder else folder)
        entry = groups.setdefault(key.lower() if os.name == 'nt' else key, {'directory': key, 'nodes': [], 'missing': []})
        entry['nodes'].append(node)
        if not _existing_files(path):
            entry['missing'].append(node)
            missing.append(node)
    result = RenderResult(details=list(groups.values()), changed=missing)
    if select_missing:
        cmds.select(missing, replace=True) if missing else cmds.select(clear=True)
    result.message = f'场景有 {len(textures)} 个贴图节点，指向 {len(groups)} 个目录，其中 {len(missing)} 个文件缺失。'
    return result


def relocate_textures(operation='set', target_directory='', source_directory='', new_folder='', replace_old='',
                      replace_new='', prefix='', suffix='', update_path=True, overwrite=False, scope='selection', nodes=None):
    """Copy, move or re-point texture files (FTM_Function 1301-1500)."""
    cmds = commands()
    if operation not in ('set', 'copy', 'move'):
        raise ValueError('操作只能是 set、copy 或 move。')
    target_directory = _norm(target_directory).rstrip('/')
    if not target_directory:
        raise ValueError('请填写目标目录。')
    if new_folder:
        target_directory += '/' + new_folder.strip('/\\')
    if operation != 'set' and not os.path.isdir(target_directory):
        if new_folder and os.path.isdir(os.path.dirname(target_directory)):
            os.makedirs(target_directory)  # FTM_Function 1319-1337 creates the new folder
        else:
            raise ValueError(f'目标目录不存在：{target_directory}')
    textures = _texture_nodes(nodes, scope)
    result = RenderResult()
    plans = []
    for node in textures:
        plug = _path_plug(node)
        old = _norm(cmds.getAttr(plug))
        short = os.path.basename(old)
        if not short:
            result.skipped[node] = '没有指定贴图文件。'
            continue
        reason = plug_edit_reason(plug) if (operation == 'set' or update_path) else None
        if reason:
            result.skipped[node] = reason
            continue
        name = short.replace(replace_old, replace_new) if replace_old else short
        base, seq, ext = _split_name(name)
        new_short = prefix + base + suffix + ''.join('.' + p for p in (seq, ext) if p)
        source = _norm(source_directory).rstrip('/') + '/' + short if source_directory else old
        plans.append((node, plug, source, target_directory + '/' + new_short, short, new_short))
    for node, plug, source, target, short, new_short in plans if operation != 'set' else []:
        files = _existing_files(source)
        if not files:
            result.skipped[node] = f'源文件不存在：{source}'
            continue
        for path in files:  # tile or frame tokens: keep each file's own token value
            old_name = os.path.basename(path)
            destination = target_directory + '/' + (new_short if old_name == short else old_name.replace(_split_name(short)[0], _split_name(new_short)[0], 1))
            if os.path.exists(destination) and not overwrite:
                result.details.append({'node': node, 'file': path, 'note': '目标已存在，未覆盖'})
                continue
            (shutil.copy2 if operation == 'copy' else shutil.move)(path, destination)
            result.details.append({'node': node, 'file': path, 'to': destination})
    plans = [p for p in plans if p[0] not in result.skipped]
    if operation == 'set' or update_path:
        with atomic_undo_group('更新贴图路径'):
            for node, plug, source, target, short, new_short in plans:
                cmds.setAttr(plug, target, type='string')
                result.changed.append(node)
    lost = [p[0] for p in plans if not _existing_files(p[3])]
    result.message = (f'工具对 {len(plans)} 个贴图节点执行了 {operation}，更新路径 {len(result.changed)} 个，'
                      f'跳过 {len(result.skipped)} 个，新路径缺少文件 {len(lost)} 个。')
    return result


def substitute_texture_root(old_root='', new_root='', scope='selection', nodes=None):
    """Replace the first occurrence of a root string in texture paths (FTM_Substitute 972-1023)."""
    cmds = commands()
    old_root, new_root = _norm(old_root), _norm(new_root)
    if not old_root or not new_root:
        raise ValueError('旧根目录和新根目录都必须填写。')
    pattern = re.compile(re.escape(old_root), re.I if os.name == 'nt' else 0)
    result = RenderResult()
    plans = []
    for node in _texture_nodes(nodes, scope):
        plug = _path_plug(node)
        old = _norm(cmds.getAttr(plug))
        if not pattern.search(old):
            continue
        reason = plug_edit_reason(plug)
        if reason:
            result.skipped[node] = reason
            continue
        plans.append((node, plug, pattern.sub(new_root.replace('\\', '\\\\'), old, count=1)))
    if not plans and not result.skipped:
        raise ValueError(f'没有贴图路径包含：{old_root}')
    with atomic_undo_group('替换贴图根目录'):
        for node, plug, new in plans:
            cmds.setAttr(plug, new, type='string')
            result.changed.append(node)
            result.details.append({'node': node, 'path': new, 'exists': bool(_existing_files(new))})
    lost = sum(not d['exists'] for d in result.details)
    result.message = f'工具更新了 {len(result.changed)} 个贴图路径，其中 {lost} 个新路径缺少文件，跳过 {len(result.skipped)} 个。'
    return result


def set_texture_filter(filter_type=1, scope='selection', nodes=None):
    """Batch filterType on file nodes (FTM_FilterSetup 754-793)."""
    cmds = commands()
    files = [n for n in _texture_nodes(nodes, scope) if cmds.nodeType(n) in ('file', 'psdFileTex')]
    if not files:
        raise ValueError('没有 file 或 psdFileTex 节点。')
    result = RenderResult()
    with atomic_undo_group('设置贴图过滤方式'):
        for node in files:
            reason = plug_edit_reason(node + '.filterType')
            if reason:
                result.skipped[node] = reason
                continue
            cmds.setAttr(node + '.filterType', int(filter_type))
            result.changed.append(node)
    result.message = f'工具设置了 {len(result.changed)} 个贴图的过滤方式，跳过 {len(result.skipped)} 个。'
    return result


# ---------------------------------------------------------------- normal maps

def _mesh_shape(node):
    cmds = commands()
    if cmds.nodeType(node) == 'mesh':
        return node
    shapes = cmds.listRelatives(node, shapes=True, noIntermediate=True, fullPath=True, type='mesh') or []
    if not shapes:
        raise ValueError(f'对象不是多边形模型：{node}')
    return shapes[0]


def _material(shape):
    cmds = commands()
    groups = cmds.listConnections(shape + '.instObjGroups', source=False, destination=True, type='shadingEngine') or []
    shaders = cmds.listConnections(groups[0] + '.surfaceShader', source=True, destination=False) if groups else None
    if not shaders:
        raise ValueError(f'模型没有指定材质：{shape}')
    material = cmds.ls(shaders[0], long=True)[0]
    if not cmds.attributeQuery('normalCamera', node=material, exists=True):
        raise ValueError(f'材质没有 normalCamera 属性：{material}')
    return material


def _connect_normal_network(material, path):
    cmds = commands()
    place = cmds.shadingNode('place2dTexture', asUtility=True)
    texture = cmds.shadingNode('file', asTexture=True, isColorManaged=True)
    for attr in ('coverage', 'translateFrame', 'rotateFrame', 'mirrorU', 'mirrorV', 'stagger', 'wrapU', 'wrapV',
                 'repeatUV', 'offset', 'rotateUV', 'noiseUV', 'vertexUvOne', 'vertexUvTwo', 'vertexUvThree',
                 'vertexCameraOne'):
        cmds.connectAttr(place + '.' + attr, texture + '.' + attr)
    cmds.connectAttr(place + '.outUV', texture + '.uvCoord')
    cmds.connectAttr(place + '.outUvFilterSize', texture + '.uvFilterSize')
    cmds.setAttr(texture + '.fileTextureName', path, type='string')
    cmds.setAttr(texture + '.colorSpace', 'Raw', type='string')
    cmds.setAttr(texture + '.ignoreColorSpaceFileRules', 1)
    bump = cmds.shadingNode('bump2d', asUtility=True)
    cmds.setAttr(bump + '.bumpInterp', 1)  # tangent space normals
    cmds.connectAttr(texture + '.outAlpha', bump + '.bumpValue')
    cmds.connectAttr(bump + '.outNormal', material + '.normalCamera', force=True)
    return texture


def _check_normal_input(material):
    reason = node_edit_reason(material)
    if reason:
        raise ValueError(f'{material}：{reason}')
    if commands().listConnections(material + '.normalCamera', source=True, destination=False):
        raise ValueError(f'材质 {material} 的 normalCamera 已有输入，请先移除法线贴图。')


def connect_normal_map(file_path='', nodes=None):
    """Connect an existing normal map to each selected object's material (option 2, lines 366-428)."""
    cmds = commands()
    if not file_path or not os.path.isfile(file_path):
        raise ValueError('请填写存在的法线贴图文件路径。')
    materials = list(dict.fromkeys(_material(_mesh_shape(n)) for n in resolve_nodes(nodes)))
    for material in materials:
        _check_normal_input(material)
    result = RenderResult()
    with atomic_undo_group('连接法线贴图'):
        for material in materials:
            result.changed.append(_connect_normal_network(material, _norm(file_path)))
    result.message = f'工具为 {len(materials)} 个材质连接了法线贴图。'
    return result


def remove_normal_map(nodes=None):
    """Remove bump2d or legacy vectorProduct normal networks (option 3, lines 432-479)."""
    cmds = commands()
    materials = list(dict.fromkeys(_material(_mesh_shape(n)) for n in resolve_nodes(nodes)))
    doomed = []
    result = RenderResult()
    for material in materials:
        inputs = cmds.listConnections(material + '.normalCamera', source=True, destination=False) or []
        if not inputs or cmds.nodeType(inputs[0]) not in ('bump2d', 'vectorProduct', 'aiNormalMap'):
            result.skipped[material] = '材质没有可识别的法线贴图网络。'
            continue
        # bump/vectorProduct plus upstream file, setRange, place2dTexture used only inside this network
        candidates = [n for n in cmds.listHistory(inputs[0]) or []
                      if cmds.nodeType(n) in ('bump2d', 'vectorProduct', 'aiNormalMap', 'file', 'setRange', 'place2dTexture')]
        allowed = set(candidates) | set(cmds.ls(material)) | INVENTORIES
        chain = [n for n in candidates if n == inputs[0] or
                 set(cmds.listConnections(n, source=False, destination=True) or []) <= allowed]
        bad = [n for n in chain if node_edit_reason(n)]
        if bad:
            result.skipped[material] = '法线网络节点来自引用或已锁定。'
            continue
        doomed += chain
        result.changed.append(material)
    if not doomed:
        raise ValueError('所选对象的材质没有可删除的法线贴图网络。')
    with atomic_undo_group('移除法线贴图'):
        cmds.delete(list(dict.fromkeys(doomed)))
    result.details = doomed
    result.message = f'工具移除了 {len(result.changed)} 个材质的法线贴图网络（{len(doomed)} 个节点）。'
    return result


def bake_normal_map(output_directory='', name='normalBumpTexture', resolution=512, file_format='tif', connect=True, nodes=None):
    """Bake high to low normals with surfaceSampler; the object with more faces is the source (lines 132-178)."""
    cmds = commands()
    objects = resolve_nodes(nodes)
    if len(objects) != 2:
        raise ValueError('请选择两个多边形模型：高模和低模。')
    shapes = [_mesh_shape(o) for o in objects]
    counts = [cmds.polyEvaluate(s, face=True) for s in shapes]
    if counts[0] == counts[1]:
        raise ValueError('两个模型面数相同，无法区分高模和低模。')
    high, low = (shapes[0], shapes[1]) if counts[0] > counts[1] else (shapes[1], shapes[0])
    resolution = int(resolution)
    if not 32 <= resolution <= 8192:
        raise ValueError('贴图尺寸应在 32 到 8192 之间。')
    if file_format not in ('tif', 'png', 'jpg', 'iff', 'tga', 'bmp', 'exr'):
        raise ValueError('不支持的贴图格式。')
    name = re.sub(r'[\\/:*?"<>|]', '_', name or 'normalBumpTexture')
    folder = _norm(output_directory).rstrip('/')
    if not folder:
        root = _norm(cmds.workspace(query=True, rootDirectory=True)).rstrip('/')
        folder = root + '/sourceimages' if os.path.isdir(root + '/sourceimages') else root
    if not os.path.isdir(folder):
        raise ValueError(f'输出目录不存在：{folder}')
    material = _material(low) if connect else None
    if connect:
        _check_normal_input(material)
    cmds.surfaceSampler(target=low, uvSet='map1', searchOffset=0, maxSearchDistance=0, searchCage='', source=high,
                        mapOutput='normal', mapWidth=resolution, mapHeight=resolution, max=1, mapSpace='tangent',
                        mapMaterials=1, shadows=1, filename=folder + '/' + name, fileFormat=file_format,
                        superSampling=0, filterType=0, filterSize=3, overscan=1, searchMethod=0,
                        useGeometryNormals=1, ignoreMirroredFaces=0, flipU=0, flipV=0)
    path = folder + '/' + name + '.' + file_format
    if not os.path.isfile(path):
        raise RuntimeError(f'烘焙没有生成文件：{path}')
    result = RenderResult(details=[{'high': high, 'low': low, 'file': path}])
    if connect:
        with atomic_undo_group('连接烘焙法线贴图'):
            result.changed.append(_connect_normal_network(material, path))
    result.message = f'工具把 {high} 的法线烘焙到 {low}，输出 {path}' + ('，并连接到低模材质。' if connect else '。')
    return result
