"""Copy textures of selected meshes to names built from a template and the shader slot.

Source: MSTools/杂项/rename_shader_textures.py (小静, v1.09; no licence statement, independent
implementation). Behaviour read from:
- get_selobj_sg / get_sg_sourse_filenode L658-697: shading groups of the selection, upstream file nodes.
- get_filenode_link_shader L751-764: the shader attribute the file feeds, directly or through
  intermediate nodes such as bump2d.
- set_tablewidget_filename L778-787: new name = template items joined by "_", "Attr" replaced by the
  attribute token, original extension kept.
- check_* L842-904 and start_rename L925-957: stop when a token is missing, a new file would overwrite
  an old or existing file, or two new names collide.
- set_filenode / UDIM L812-837, L906-922: copy the file (all UDIM tiles), set ignoreColorSpaceFileRules
  and point fileTextureName at the copy. The original files are kept.
The JSON preset files, version check over the network and blog link are not migrated.
"""
import os
import re
import shutil

from ..host.scene import commands, resolve_nodes, node_edit_reason, atomic_undo_group
from .misc_utilities import ToolResult

DEFAULT_TOKENS = 'baseColor=BaseColor color=BaseColor specularColor=Specular emissionColor=Emission normalCamera=Bump aiMatteColor=Matte'
DEFAULT_SHADERS = 'aiStandardSurface standardSurface lambert phongE blinn aiLayerShader phong layeredShader'


def _file_nodes(nodes):
    cmds = commands()
    groups = set()
    for node in resolve_nodes(nodes):
        shapes = [node] if cmds.objectType(node, isAType='shape') else cmds.listRelatives(node, shapes=True, fullPath=True) or []
        for shape in shapes:
            groups.update(cmds.listConnections(shape, source=False, destination=True, type='shadingEngine') or [])
    if not groups:
        raise ValueError('所选物体没有材质。')
    found, seen = [], set()
    stack = [n for g in sorted(groups) for a in ('surfaceShader', 'volumeShader', 'displacementShader')
             for n in cmds.listConnections(f'{g}.{a}', source=True, destination=False) or []]
    while stack:
        node = stack.pop()
        if node in seen:
            continue
        seen.add(node)
        if cmds.nodeType(node) == 'file':
            found.append(node)
        stack.extend(cmds.listConnections(node, source=True, destination=False, skipConversionNodes=True) or [])
    return sorted(found)


def _linked_attribute(file_node, shaders):
    """First shader input reached downstream from the file node (breadth first)."""
    cmds = commands()
    queue, seen = [file_node], {file_node}
    while queue:
        node = queue.pop(0)
        pairs = cmds.listConnections(node, source=False, destination=True, plugs=True, connections=True,
                                     skipConversionNodes=True) or []
        for _, destination in zip(pairs[::2], pairs[1::2]):
            target, attr = destination.split('.', 1)
            if cmds.nodeType(target) in shaders:
                return target, re.sub(r'\[\d+\]', '', attr.split('.')[0])
            if target not in seen:
                seen.add(target)
                queue.append(target)
    return None, None


def _udim_tiles(path):
    """Files beside path that share its name before the 4-digit tile number (L812-827)."""
    folder, name = os.path.split(path)
    match = re.search(r'([._])(\d{4})(\.[^.]+)$', name)
    if not match:
        return {path: ''}
    stem = name[:match.start()]
    pattern = re.compile(re.escape(stem) + r'([._]\d{4}\.[^.]+)$')
    return {os.path.join(folder, f): pattern.match(f).group(1) for f in os.listdir(folder) if pattern.match(f)}


def rename_textures(template='Project_Char_Part_Attr', target_dir='', tokens=DEFAULT_TOKENS, shader_types=DEFAULT_SHADERS,
                    preview=False, nodes=None):
    """Copy each texture to <template with Attr replaced>.<ext> and repoint the file node."""
    cmds = commands()
    if not re.fullmatch(r'[A-Za-z0-9_\-.]+', template or ''):
        raise ValueError('命名模板只能包含英文字母、数字、下划线、减号和点。')
    if target_dir and not os.path.isdir(target_dir):
        raise ValueError('另存目录不存在。')
    try:
        mapping = dict(item.split('=', 1) for item in tokens.split())
    except ValueError:
        raise ValueError('属性命名需要写成 属性=名称，多个用空格分开。') from None
    shaders = set(shader_types.split())
    plans, new_paths = [], set()
    result = ToolResult()
    for node in _file_nodes(nodes):
        reason = node_edit_reason(node)
        if reason:
            raise ValueError(f'{node}：{reason}')
        old = (cmds.getAttr(node + '.fileTextureName') or '').replace('\\', '/')
        if not os.path.isfile(old) and cmds.getAttr(node + '.uvTilingMode') != 3:
            raise ValueError(f'{node} 的贴图文件不存在：{old}')
        shader, attr = _linked_attribute(node, shaders)
        token = mapping.get(attr)
        if 'Attr' in template and not token:  # L927-929
            raise ValueError(f'{node} 连接到 {shader}.{attr}，没有对应的属性命名。')
        stem = template.replace('Attr', token) if token else template
        folder = target_dir or os.path.dirname(old)
        if cmds.getAttr(node + '.uvTilingMode') == 3:  # UDIM, L913-918
            token_match = re.search(r'([._])<UDIM>(\.[^.]+)$', old)
            probe = old[:token_match.start()] + token_match.group(1) + '1001' + token_match.group(2) if token_match else old
            tiles = {src: suffix for src, suffix in _udim_tiles(probe).items() if os.path.isfile(src)}
            copies = {src: os.path.join(folder, stem + suffix) for src, suffix in tiles.items()}
            if token_match:  # Keep the <UDIM> token in the file node path.
                current = os.path.join(folder, stem + token_match.group(1) + '<UDIM>' + token_match.group(2))
            else:
                current = copies.get(probe, '')
        else:
            copies = {old: os.path.join(folder, stem + os.path.splitext(old)[1])}
            current = copies[old]
        if not copies:
            raise ValueError(f'{node} 没有找到 UDIM 贴图块。')
        for src, dst in copies.items():
            dst = os.path.normpath(dst)
            if os.path.normcase(dst) == os.path.normcase(os.path.normpath(src)) or os.path.exists(dst):
                raise ValueError(f'新文件会覆盖已有文件：{dst}')  # L857-888
            if dst in new_paths:
                raise ValueError(f'多个贴图将得到相同的新名称：{dst}')  # L895-904
            new_paths.add(dst)
        plans.append((node, copies, current.replace('\\', '/')))
        result.details[node] = {'old': old, 'new': current.replace('\\', '/'), 'attribute': f'{shader}.{attr}' if shader else None}
    if not plans:
        raise ValueError('所选物体的材质没有贴图节点。')
    result.changed = [p[0] for p in plans]
    if preview:
        result.message = f'预览：{len(plans)} 个贴图节点将复制为新名称。'
        return result
    for _, copies, _ in plans:
        for src, dst in copies.items():
            shutil.copy2(src, dst)
    with atomic_undo_group('贴图重命名'):
        for node, _, current in plans:
            if cmds.attributeQuery('ignoreColorSpaceFileRules', node=node, exists=True):
                cmds.setAttr(node + '.ignoreColorSpaceFileRules', True)
            cmds.setAttr(node + '.fileTextureName', current, type='string')
    result.message = f'工具已复制 {sum(len(p[1]) for p in plans)} 个贴图文件，并更新 {len(plans)} 个贴图节点。原文件保留。'
    return result
