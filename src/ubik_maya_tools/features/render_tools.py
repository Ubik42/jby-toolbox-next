"""Render helpers from batch 025: test renders, Arnold AOVs and masks, proxies, render attributes.

Sources (read only, no legacy code executed):
- animate8/渲染/测试渲染工具.mel (gtautoLights 10-34, gtsmartMaterial 37-67, gtsmartNoMaterial 69-100)
- animate8/渲染/批量替换材质类型MEL程序小工具.mel (gtMaterialRemap 191-271)
- MSTools/渲染/AOV管理工具.py (refresh_aov 172-247, set_aov_state 277-291, set_overrides_aov 292-399, delete_aov 463-475)
- MSTools/渲染/AOVsArnoldMasker.mel (Evchin Ivan 2014, create_aov 31-113, delete_aov 116-144)
- MSTools/渲染/Arnold_ID.mel (Create_ID 117-238, Remove_objectID 242-260, Create_Aov 286-348, Clear_node 351-368)
- MSTools/渲染/ArnoldMasks.mel (CreateMasks 48-72, SetMaskAttr 85-99, Arnold*Mask 177-244)
- MST_DATA/scripts/attrManager.py (VK Attribute Manager 1.5.5, attribute tables 16-169, command 484-592,
  convertSelectionToShapes 595-613)
- MSTools/渲染/AR代理修改.mel (bl 183-190, ass.dso 168-176)
- MSTools/渲染|动画/HyperScene场景管理工具.py (change_ass_display 1910-1922, set_gpucache_renderset 1982-2016,
  change_gpu_attr 2051-2063, set_ass_renderset 2065-2083, analysis_of_the_scene 3653-3876)
"""
from dataclasses import dataclass, field
import os
import re

from ..host.scene import atomic_undo_group, commands, node_edit_reason, plug_edit_reason, resolve_nodes


@dataclass
class RenderResult:
    changed: list = field(default_factory=list)
    details: list = field(default_factory=list)
    skipped: dict = field(default_factory=dict)
    message: str = ''


# ---------------------------------------------------------------- shared helpers

def _words(text):
    return [w for w in re.split(r'[\s,;，；]+', text or '') if w]


def _safe_name(text):
    return re.sub(r'[^0-9A-Za-z_]', '_', text.split('|')[-1].split(':')[-1])


def require_arnold():
    """Load the host Arnold plug-in (mtoa) and make sure render options exist."""
    cmds = commands()
    if not cmds.pluginInfo('mtoa', query=True, loaded=True):
        try:
            cmds.loadPlugin('mtoa', quiet=True)
        except RuntimeError:
            raise ValueError('需要 Arnold（mtoa）插件，但当前 Maya 无法加载它。')
    if not cmds.objExists('defaultArnoldRenderOptions'):
        import mtoa.core
        mtoa.core.createOptions()


def _add_aov(name, aov_type='rgb'):
    import mtoa.aovs as aovs
    return aovs.AOVInterface().addAOV(name, aovType=aov_type).node


def _aov_nodes_by_name():
    cmds = commands()
    return {cmds.getAttr(n + '.name'): n for n in cmds.ls(type='aiAOV', long=True) or []}


def _shapes(nodes, types=None, attribute=None, descendants=True):
    """Shapes under nodes (attrManager.convertSelectionToShapes 595-613)."""
    cmds = commands()
    found = []
    for node in nodes:
        items = [node]
        if descendants and cmds.objectType(node, isAType='transform'):
            items += cmds.listRelatives(node, allDescendents=True, fullPath=True) or []
        for item in items:
            if cmds.objectType(item, isAType='transform'):
                continue
            if types and cmds.nodeType(item) not in types:
                continue
            if attribute and not cmds.attributeQuery(attribute, node=item, exists=True):
                continue
            if cmds.getAttr(item + '.intermediateObject') if cmds.attributeQuery('intermediateObject', node=item, exists=True) else False:
                continue
            found.append(item)
    return list(dict.fromkeys(found))


def _render_now(mode):
    cmds = commands()
    from maya import mel
    mel.eval('renderIntoNewWindow render' if mode == 'window' else 'renderWindowRenderRegion renderView')


def _check_render_mode(mode):
    if mode not in ('none', 'window', 'region'):
        raise ValueError('渲染方式只能是 none、window 或 region。')
    if mode != 'none' and commands().about(batch=True):
        raise ValueError('批处理模式没有渲染窗口，请把渲染方式设为“不渲染”。')


def _set_checked(result, plug, value):
    reason = plug_edit_reason(plug)
    if reason:
        result.skipped[plug] = reason
        return False
    cmds = commands()
    if isinstance(value, (list, tuple)):
        cmds.setAttr(plug, *value)
    elif isinstance(value, str):
        cmds.setAttr(plug, value, type='string')
    else:
        cmds.setAttr(plug, value)
    return True


# ---------------------------------------------------------------- test render (测试渲染工具)

def solo_lights(mode='solo', render='none', nodes=None):
    """mode=solo: only selected lights stay visible (gtautoLights 10-34); show_all: all lights visible."""
    cmds = commands()
    _check_render_mode(render)
    lights = list(dict.fromkeys(cmds.listRelatives(cmds.ls(lights=True, long=True) or [], parent=True, fullPath=True) or []))
    if not lights:
        raise ValueError('场景中没有灯光。')
    keep = set()
    if mode == 'solo':
        for node in resolve_nodes(nodes):
            if node in lights:
                keep.add(node)
            elif cmds.objectType(node, isAType='light'):
                keep.add(cmds.listRelatives(node, parent=True, fullPath=True)[0])
        if not keep:
            raise ValueError('请选择至少一个灯光。')
    elif mode != 'show_all':
        raise ValueError('模式只能是 solo 或 show_all。')
    result = RenderResult()
    targets = {light: (1 if mode == 'show_all' or light in keep else 0) for light in lights}
    previous = {light: cmds.getAttr(light + '.visibility') for light in lights}
    with atomic_undo_group('只显示所选灯光'):
        for light, value in targets.items():
            if previous[light] != value and _set_checked(result, light + '.visibility', value):
                result.changed.append(light)
        if render != 'none':
            _render_now(render)
            for light in result.changed:  # original 28-30 restores after the render
                cmds.setAttr(light + '.visibility', previous[light])
    state = '渲染后已恢复' if render != 'none' else '已保留'
    result.message = f'工具修改了 {len(result.changed)} 个灯光的显示状态（{state}），跳过 {len(result.skipped)} 个。'
    return result


TEXTURE_ATTRS = ('color', 'transparency', 'ambientColor', 'incandescence', 'diffuse', 'normalCamera', 'translucence',
                 'baseColor', 'base', 'specularColor', 'specularRoughness', 'metalness', 'opacity', 'emissionColor')


def switch_texture_connections(enabled=False, render='none', nodes=None):
    """Toggle shadingConnection of material inputs (gtsmartMaterial 37-67; attribute list 38-41)."""
    cmds = commands()
    _check_render_mode(render)
    materials = cmds.ls(nodes, materials=True, long=True) if nodes else cmds.ls(materials=True, long=True)
    result = RenderResult()
    plugs = []
    for material in materials or []:
        for attr in TEXTURE_ATTRS:
            if not cmds.attributeQuery(attr, node=material, exists=True):
                continue
            plug = material + '.' + attr
            if not cmds.listConnections(plug, source=True, destination=False):
                continue
            reason = node_edit_reason(material, allow_locked=True)
            if reason:
                result.skipped[plug] = reason
                continue
            plugs.append(plug)
    if not plugs:
        raise ValueError('没有找到带贴图输入的可编辑材质属性。')
    with atomic_undo_group('切换材质贴图连接'):
        for plug in plugs:
            cmds.shadingConnection(plug, edit=True, connectionState=bool(enabled))
        if render != 'none':
            _render_now(render)
            for plug in plugs:  # original 57-66 turns every connection back on
                cmds.shadingConnection(plug, edit=True, connectionState=True)
    result.changed = plugs
    result.message = f'工具{"打开" if enabled else "关闭"}了 {len(plugs)} 个材质贴图连接' + ('，渲染后已全部恢复。' if render != 'none' else '。')
    return result


# ---------------------------------------------------------------- material replace (批量替换材质类型)

REPLACE_ATTRS = (('color', 'outColor'), ('transparency', 'outColor'), ('ambientColor', 'outColor'),
                 ('incandescence', 'outColor'), ('normalCamera', None))
ALIASES = {'color': ('baseColor',), 'incandescence': ('emissionColor',)}


def replace_material_type(template, delete_old=False, nodes=None):
    """Duplicate template per selected material, carry main inputs, take over its shading groups (191-271)."""
    cmds = commands()
    found = cmds.ls(template, materials=True, long=True) if template else []
    if len(found) != 1:
        raise ValueError('请填写一个存在的模板材质名称。')
    template = found[0]
    olds = [n for n in resolve_nodes(nodes) if n in set(cmds.ls(materials=True, long=True))]
    if not olds:
        raise ValueError('请选择要替换的材质节点。')
    if template in olds:
        raise ValueError('模板材质不能同时作为被替换材质。')
    result = RenderResult()
    jobs = []
    for old in olds:
        groups = cmds.listConnections(old + '.outColor', source=False, destination=True, type='shadingEngine') or []
        bad = [g for g in groups if node_edit_reason(g)] + ([old] if delete_old and node_edit_reason(old) else [])
        if bad:
            result.skipped[old] = '材质或着色组来自引用或已锁定。'
            continue
        jobs.append((old, groups))
    with atomic_undo_group('批量替换材质类型'):
        for old, groups in jobs:
            new = cmds.duplicate(template, name=_safe_name(old) + '_' + cmds.nodeType(template))[0]
            moved = []
            for attr, out in REPLACE_ATTRS:
                if not cmds.attributeQuery(attr, node=old, exists=True):
                    continue
                target = next((a for a in (attr,) + ALIASES.get(attr, ()) if cmds.attributeQuery(a, node=new, exists=True)), None)
                if not target:
                    continue
                source = cmds.listConnections(old + '.' + attr, source=True, destination=False, plugs=True) or []
                if source:
                    cmds.connectAttr(source[0], new + '.' + target, force=True)
                    moved.append(target)
                elif out and cmds.getAttr(new + '.' + target, type=True) == cmds.getAttr(old + '.' + attr, type=True):
                    cmds.setAttr(new + '.' + target, *cmds.getAttr(old + '.' + attr)[0])
                    moved.append(target)
            for group in groups:
                cmds.connectAttr(new + '.outColor', group + '.surfaceShader', force=True)
            if delete_old:
                cmds.delete(old)
            result.changed.append(new)
            result.details.append({'old': old, 'new': new, 'groups': groups, 'attributes': moved})
    result.message = f'工具替换了 {len(result.changed)} 个材质，跳过 {len(result.skipped)} 个。'
    return result


# ---------------------------------------------------------------- AOV management (AOV管理工具)

def list_aovs(nodes=None):
    cmds = commands()
    require_arnold()
    result = RenderResult()
    for name, node in sorted(_aov_nodes_by_name().items()):
        result.details.append({'name': name, 'node': node, 'enabled': bool(cmds.getAttr(node + '.enabled'))})
    on = sum(d['enabled'] for d in result.details)
    result.message = f'场景中有 {len(result.details)} 个 Arnold AOV，其中 {on} 个已启用。'
    return result


def _layer_collections(layer):
    import maya.app.renderSetup.model.typeIDs as typeIDs
    names = {c.name(): c for c in layer.getCollections()}
    out = {}
    for state in (True, False):
        name = layer.name() + ('_Aov_overrides_On' if state else '_Aov_overrides_Off')
        collection = names.get(name)
        if collection is None:  # original 328-345
            collection = layer.createCollection(name)
            collection.getSelector().setFilterType(8)
            collection.getSelector().setCustomFilterValue('aiAOV')
        if not collection.getOverrides():
            override = collection.createOverride(('enable_on' if state else 'enable_off') + '_' + _safe_name(layer.name()), typeIDs.absOverride)
            override.finalize(commands().ls(type='aiAOV')[0] + '.enabled')
            override.setAttrValue(state)
        out[state] = collection
    return out


def edit_aovs(action='enable', names='', layer_override=False, nodes=None):
    """action: create / enable / disable / delete / select. layer_override uses Render Setup collections."""
    cmds = commands()
    require_arnold()
    if action not in ('create', 'enable', 'disable', 'delete', 'select'):
        raise ValueError('操作只能是 create、enable、disable、delete 或 select。')
    by_name = _aov_nodes_by_name()
    wanted = _words(names)
    result = RenderResult()
    if action == 'create':
        if not wanted:
            raise ValueError('请填写要创建的 AOV 名称。')
        with atomic_undo_group('创建 Arnold AOV'):
            for name in wanted:
                if name in by_name:
                    result.skipped[name] = 'AOV 已存在。'
                else:
                    result.changed.append(_add_aov(name))
        result.message = f'工具创建了 {len(result.changed)} 个 AOV。'
        return result
    if wanted:
        missing = [n for n in wanted if n not in by_name]
        if missing:
            raise ValueError('找不到这些 AOV：' + '、'.join(missing))
        targets = [by_name[n] for n in wanted]
    else:
        selected = cmds.ls(nodes if nodes is not None else cmds.ls(selection=True), type='aiAOV', long=True) or []
        targets = selected
    if not targets:
        raise ValueError('请填写 AOV 名称或选择 aiAOV 节点。')
    if action == 'select':
        cmds.select(targets, replace=True)
        result.changed = targets
        result.message = f'工具选择了 {len(targets)} 个 AOV 节点。'
        return result
    for node in targets:
        reason = node_edit_reason(node)
        if reason:
            result.skipped[node] = reason
    targets = [t for t in targets if t not in result.skipped]
    layer = None
    if layer_override and action != 'delete':
        import maya.app.renderSetup.model.renderSetup as renderSetup
        layer = renderSetup.instance().getVisibleRenderLayer()
        if layer.name() == 'defaultRenderLayer':
            raise ValueError('Render Setup 不能在 defaultRenderLayer 上设置层覆盖，请先切换到其他渲染层。')
    with atomic_undo_group('编辑 Arnold AOV', restore_selection=action != 'delete'):
        if action == 'delete':
            cmds.delete(targets)
        elif layer is not None:
            state = action == 'enable'
            collections = _layer_collections(layer)
            for node in targets:  # original 368-398: move the AOV into the On or Off collection
                short = node.split('|')[-1]
                collections[not state].getSelector().staticSelection.remove([short])
                collections[state].getSelector().staticSelection.add([short])
        else:
            for node in targets:
                cmds.setAttr(node + '.enabled', action == 'enable')
    result.changed = targets
    where = f'（渲染层 {layer.name()} 覆盖）' if layer is not None else ''
    result.message = f'工具对 {len(targets)} 个 AOV 执行了 {action}{where}，跳过 {len(result.skipped)} 个。'
    return result


# ---------------------------------------------------------------- set masks (AOVsArnoldMasker)

def set_mask_aovs(action='create', nodes=None):
    """One RGB mask AOV per selected objectSet (create_aov 31-113, delete_aov 116-144)."""
    cmds = commands()
    require_arnold()
    sets = resolve_nodes(nodes)
    bad = [s for s in sets if cmds.nodeType(s) != 'objectSet']
    if bad:
        raise ValueError('请只选择对象集合（objectSet）：' + '、'.join(bad))
    result = RenderResult()
    by_name = _aov_nodes_by_name()
    if action == 'create':
        plans = []
        for s in sets:
            name = _safe_name(s)
            if cmds.objExists(name + '_Utility') or name in by_name:
                raise ValueError(f'集合 {s} 的遮罩已经存在。')
            members = cmds.sets(s, query=True) or []
            kinds = [k for k in ('mesh', 'pfxHair', 'shaveHair') if k in (cmds.allNodeTypes() or [])]
            shapes = cmds.ls(cmds.ls(members, dag=True, long=True), type=kinds, long=True, noIntermediate=True) or []
            if not shapes:
                raise ValueError(f'集合 {s} 中没有模型。')
            plans.append((name, shapes))
        with atomic_undo_group('从集合创建遮罩 AOV'):
            for name, shapes in plans:
                utility = cmds.shadingNode('aiUtility', asShader=True, name=name + '_Utility')
                cmds.setAttr(utility + '.shadeMode', 2)
                data = cmds.shadingNode('aiUserDataColor', asUtility=True, name=name + '_DataColor')
                cmds.setAttr(data + '.default', 1, 1, 1, type='double3')
                switch = cmds.shadingNode('tripleShadingSwitch', asUtility=True, name=name + '_TripleSwitch')
                cmds.setAttr(switch + '.default', 0, 0, 0, type='double3')
                cmds.connectAttr(switch + '.output', utility + '.color', force=True)
                for index, shape in enumerate(shapes):
                    cmds.connectAttr(shape + '.instObjGroups[0]', f'{switch}.input[{index}].inShape', force=True)
                    cmds.connectAttr(data + '.outColor', f'{switch}.input[{index}].inTriple', force=True)
                aov = _add_aov(name)
                cmds.connectAttr(utility + '.outColor', aov + '.defaultValue', force=True)
                result.changed.append(aov)
                result.details.append({'aov': name, 'shapes': shapes})
        result.message = f'工具创建了 {len(result.changed)} 个集合遮罩 AOV。'
    elif action == 'delete':
        doomed = []
        for s in sets:
            name = _safe_name(s)
            group = [n for n in (name + '_Utility', name + '_DataColor', name + '_TripleSwitch', by_name.get(name)) if n and cmds.objExists(n)]
            if not group:
                result.skipped[s] = '没有找到此集合的遮罩节点，可能已改名。'
            doomed += group
        if not doomed:
            raise ValueError('所选集合没有遮罩节点。')
        with atomic_undo_group('删除集合遮罩 AOV'):
            cmds.delete(doomed)
        result.changed = doomed
        result.message = f'工具删除了 {len(doomed)} 个遮罩节点。'
    else:
        raise ValueError('操作只能是 create 或 delete。')
    return result


# ---------------------------------------------------------------- ID masks (Arnold_ID, ArnoldMasks object masks)

ID_ATTR = re.compile(r'^mtoa_constant_ID(\d+)_(\d+)$')
ID_NAME = re.compile(r'^ID(\d+)_(\d+)$')


def _id_group(number):
    start = (number - 1) // 3 * 3 + 1  # Create_ID 128-139
    return start, start + 2, (number - 1) % 3


def id_masks(action='assign', id_number=1, start_id=1, max_id=3, nodes=None):
    """assign / remove ID user data on shapes, create_aov / clear the matching AOVs."""
    cmds = commands()
    result = RenderResult()
    if action in ('assign', 'remove'):
        shapes = []
        for node in resolve_nodes(nodes):
            if cmds.objectType(node, isAType='transform'):
                shapes += cmds.listRelatives(node, shapes=True, noIntermediate=True, fullPath=True) or []
            elif cmds.objectType(node, isAType='shape'):
                shapes.append(node)
        shapes = list(dict.fromkeys(shapes))
        if not shapes:
            raise ValueError('所选对象没有形状节点。')
        for shape in shapes:
            reason = node_edit_reason(shape)
            if reason:
                result.skipped[shape] = reason
        shapes = [s for s in shapes if s not in result.skipped]
        if action == 'assign':
            if int(id_number) < 1:
                raise ValueError('ID 编号应不小于 1。')
            first, last, channel = _id_group(int(id_number))
            attr = f'mtoa_constant_ID{first}_{last}'
            value = [0.0, 0.0, 0.0]
            value[channel] = 1.0
            with atomic_undo_group('指定 Arnold ID'):
                for shape in shapes:
                    if not cmds.attributeQuery(attr, node=shape, exists=True):
                        cmds.addAttr(shape, longName=attr, attributeType='double3')
                        for axis in 'XYZ':
                            cmds.addAttr(shape, longName=attr + axis, attributeType='double', parent=attr)
                    cmds.setAttr(shape + '.' + attr, *value, type='double3')
                    for axis in ('',) + tuple('XYZ'):
                        cmds.setAttr(shape + '.' + attr + axis, keyable=True)
                    result.changed.append(shape)
            result.message = f'工具把 ID{id_number}（{attr} 的第 {channel + 1} 通道）指定给 {len(shapes)} 个形状。'
        else:
            with atomic_undo_group('移除 Arnold ID'):
                for shape in shapes:
                    for attr in cmds.listAttr(shape, userDefined=True) or []:
                        if ID_ATTR.match(attr) and cmds.attributeQuery(attr, node=shape, exists=True):
                            cmds.deleteAttr(shape + '.' + attr)
                            result.changed.append(shape + '.' + attr)
            result.message = f'工具删除了 {len(result.changed)} 个 ID 属性。'
        return result
    require_arnold()
    by_name = _aov_nodes_by_name()
    if action == 'create_aov':
        start_id, max_id = int(start_id), int(max_id)
        if start_id < 1 or max_id < start_id:
            raise ValueError('起始 ID 应不小于 1，且最大 ID 不小于起始 ID。')
        with atomic_undo_group('创建 ID AOV'):
            first = _id_group(start_id)[0]
            while first <= max_id:  # Create_Aov 311-340, one RGB AOV per group of three IDs
                name = f'ID{first}_{first + 2}'
                if name in by_name:
                    result.skipped[name] = 'AOV 已存在。'
                else:
                    data = cmds.shadingNode('aiUserDataColor', asUtility=True, name='aiUserDataColor_' + name)
                    cmds.setAttr(data + '.attribute', name, type='string')
                    aov = _add_aov(name)
                    cmds.connectAttr(data + '.outColor', aov + '.defaultValue', force=True)
                    result.changed.append(aov)
                first += 3
        result.message = f'工具创建了 {len(result.changed)} 个 ID AOV，跳过 {len(result.skipped)} 个已有 AOV。'
    elif action == 'clear':
        doomed = [n for name, n in by_name.items() if ID_NAME.match(name)]
        doomed += [n for n in cmds.ls(type='aiUserDataColor', long=True) or [] if ID_NAME.match(cmds.getAttr(n + '.attribute') or '')]
        doomed = [n for n in doomed if not node_edit_reason(n)]
        if not doomed:
            raise ValueError('场景中没有可删除的 ID AOV 节点。')
        with atomic_undo_group('清理 ID AOV'):
            cmds.delete(doomed)
        result.changed = doomed
        result.message = f'工具删除了 {len(doomed)} 个 ID AOV 节点。'
    else:
        raise ValueError('操作只能是 assign、remove、create_aov 或 clear。')
    return result


# ---------------------------------------------------------------- shader masks (ArnoldMasks 177-244)

CHANNELS = {'red': (1, 0, 0), 'green': (0, 1, 0), 'blue': (0, 0, 1)}


def shader_masks(channel='red', nodes=None):
    """Insert aiWriteColor before material colour and write a one-channel mask AOV per material."""
    cmds = commands()
    require_arnold()
    if channel not in CHANNELS:
        raise ValueError('通道只能是 red、green 或 blue。')
    materials = [n for n in resolve_nodes(nodes) if n in set(cmds.ls(materials=True, long=True))]
    if not materials:
        raise ValueError('请先选择材质。')
    result = RenderResult()
    plans = []
    for material in materials:
        attr = next((a for a in ('color', 'baseColor') if cmds.attributeQuery(a, node=material, exists=True)), None)
        if not attr:
            result.skipped[material] = '材质没有 color 或 baseColor 属性。'
            continue
        source = cmds.listConnections(material + '.' + attr, source=True, destination=False, plugs=True) or []
        if source and cmds.nodeType(source[0].split('.')[0]) == 'aiWriteColor':
            result.skipped[material] = '材质已经插入遮罩节点。'
            continue
        reason = node_edit_reason(material)
        if reason:
            result.skipped[material] = reason
            continue
        plans.append((material, attr, source))
    by_name = _aov_nodes_by_name()
    with atomic_undo_group('创建材质遮罩'):
        for material, attr, source in plans:
            name = _safe_name(material)
            mask = cmds.shadingNode('aiWriteColor', asUtility=True, name=name + '_Mask')
            if source:
                cmds.connectAttr(source[0], mask + '.beauty', force=True)
            else:
                cmds.setAttr(mask + '.beauty', *cmds.getAttr(material + '.' + attr)[0], type='double3')
            cmds.connectAttr(mask + '.outColor', material + '.' + attr, force=True)
            cmds.setAttr(mask + '.input', *CHANNELS[channel], type='double3')
            aov_name = name + '_mask'
            if aov_name not in by_name:
                by_name[aov_name] = _add_aov(aov_name)
            cmds.setAttr(mask + '.aovName', aov_name, type='string')
            result.changed.append(mask)
    result.message = f'工具为 {len(result.changed)} 个材质创建了{channel}通道遮罩，跳过 {len(result.skipped)} 个。'
    return result


# ---------------------------------------------------------------- render attributes (attrManager)

def _parse_value(plug, value):
    cmds = commands()
    kind = cmds.getAttr(plug, type=True)
    node, attr = plug.split('.', 1)
    if kind in ('string',):
        return value
    if kind == 'enum':
        names = cmds.attributeQuery(attr, node=node, listEnum=True)[0].split(':')
        labels = [n.split('=')[0] for n in names]
        if value in labels:
            return labels.index(value)
        return int(float(value))
    parts = [float(v) for v in _words(value)]
    if kind in ('float3', 'double3'):
        if len(parts) != 3:
            raise ValueError('三元属性需要三个数值。')
        return parts
    if len(parts) != 1:
        raise ValueError('请填写一个数值。')
    return int(parts[0]) if kind in ('bool', 'long', 'short', 'byte') else parts[0]


def render_shape_attributes(attribute='primaryVisibility', value='1', action='set', nodes=None):
    """Batch set / select by value / show in channel box for render shapes under the selection."""
    cmds = commands()
    if action not in ('set', 'select_value', 'select_min', 'select_max', 'show', 'hide'):
        raise ValueError('操作只能是 set、select_value、select_min、select_max、show 或 hide。')
    attribute = (attribute or '').strip()
    if not attribute:
        raise ValueError('请填写属性名。')
    shapes = _shapes(resolve_nodes(nodes), attribute='primaryVisibility')
    if not shapes:
        raise ValueError('所选对象下没有可渲染形状。')
    with_attr = [s for s in shapes if cmds.attributeQuery(attribute, node=s, exists=True)]
    result = RenderResult(skipped={s: '形状没有此属性。' for s in shapes if s not in with_attr})
    if not with_attr:
        raise ValueError(f'所选形状都没有属性 {attribute}。')
    if action == 'set':
        values = {s: _parse_value(s + '.' + attribute, value) for s in with_attr}
        with atomic_undo_group('批量设置渲染属性'):
            for shape in with_attr:
                if _set_checked(result, shape + '.' + attribute, values[shape]):
                    result.changed.append(shape)
        result.message = f'工具为 {len(result.changed)} 个形状设置了 {attribute}，跳过 {len(result.skipped)} 个。'
    elif action in ('show', 'hide'):
        state = action == 'show'
        with atomic_undo_group('切换渲染属性通道盒显示'):
            for shape in with_attr:
                plugs = [shape + '.' + attribute]
                plugs += [shape + '.' + c for c in cmds.attributeQuery(attribute, node=shape, listChildren=True) or []]
                for plug in plugs:
                    cmds.setAttr(plug, keyable=state, channelBox=state)
                result.changed.append(shape)
        result.message = f'工具在 {len(result.changed)} 个形状上{"显示" if state else "隐藏"}了 {attribute}。'
    else:
        current = {s: cmds.getAttr(s + '.' + attribute) for s in with_attr}
        if action == 'select_value':
            wanted = _parse_value(with_attr[0] + '.' + attribute, value)
            picked = [s for s, v in current.items() if v == wanted or (isinstance(v, list) and list(v[0]) == wanted)]
        else:
            numbers = {s: v for s, v in current.items() if isinstance(v, (int, float))}
            if not numbers:
                raise ValueError('最小值和最大值选择只适用于数值属性。')
            edge = (min if action == 'select_min' else max)(numbers.values())
            picked = [s for s, v in numbers.items() if v == edge]
        cmds.select(picked, replace=True) if picked else cmds.select(clear=True)
        result.changed = picked
        result.message = f'工具按 {attribute} 选择了 {len(picked)} 个形状。'
    return result


# ---------------------------------------------------------------- proxies (AR代理修改, HyperScene)

def _proxy_targets(nodes, scope, types):
    cmds = commands()
    if scope == 'all':
        found = cmds.ls(type=list(types), long=True) or []
    elif scope == 'selection':
        found = _shapes(resolve_nodes(nodes), types=set(types))
    else:
        raise ValueError('范围只能是 selection 或 all。')
    if not found:
        raise ValueError('没有找到 ' + '、'.join(types) + ' 节点。')
    return found


def edit_standins(mode=-1, draw_override=-1, path='', scope='selection', nodes=None):
    """aiStandIn viewport mode / draw override / .ass path (AR代理修改 168-190, HyperScene 1910-1922)."""
    cmds = commands()
    require_arnold()
    mode, draw_override = int(mode), int(draw_override)
    if mode < 0 and draw_override < 0 and not path:
        raise ValueError('请至少设置一项：显示模式、绘制覆盖或代理文件路径。')
    standins = _proxy_targets(nodes, scope, ('aiStandIn',))
    result = RenderResult()
    with atomic_undo_group('修改 Arnold 代理'):
        for node in standins:
            done = True
            if mode >= 0:
                done &= _set_checked(result, node + '.mode', mode)
            if draw_override >= 0:
                done &= _set_checked(result, node + '.standInDrawOverride', draw_override)
            if path:
                done &= _set_checked(result, node + '.dso', path.replace('\\', '/'))
            if done:
                result.changed.append(node)
    warning = '' if not path or os.path.exists(path) else '，但代理文件不存在'
    result.message = f'工具修改了 {len(result.changed)} 个 aiStandIn{warning}。'
    return result


GPU_RENDER = (('castsShadows', 1), ('receiveShadows', 1), ('motionBlur', 1), ('primaryVisibility', 1),
              ('smoothShading', 1), ('visibleInReflections', 0), ('visibleInRefractions', 0), ('doubleSided', 1),
              ('geometryAntialiasingOverride', 0), ('aiVisibleInDiffuseReflection', 1), ('aiVisibleInSpecularReflection', 1),
              ('aiVisibleInDiffuseTransmission', 1), ('aiVisibleInSpecularTransmission', 1), ('aiVisibleInVolume', 1),
              ('aiSelfShadows', 1))
STANDIN_RENDER = ('castsShadows', 'motionBlur', 'primaryVisibility', 'aiVisibleInDiffuseReflection',
                  'aiVisibleInSpecularReflection', 'aiVisibleInDiffuseTransmission', 'aiVisibleInSpecularTransmission',
                  'aiVisibleInVolume')


def proxy_render_flags(action='render_off', target='both', scope='selection', nodes=None):
    """Render on/off presets for gpuCache and aiStandIn shapes, or gpuCache visibility (HyperScene 1982-2083)."""
    cmds = commands()
    types = {'both': ('gpuCache', 'aiStandIn'), 'gpu': ('gpuCache',), 'standin': ('aiStandIn',)}.get(target)
    if not types:
        raise ValueError('对象类型只能是 both、gpu 或 standin。')
    if action not in ('render_on', 'render_off', 'show', 'hide'):
        raise ValueError('操作只能是 render_on、render_off、show 或 hide。')
    types = tuple(t for t in types if t in (cmds.allNodeTypes() or []))
    if not types:
        raise ValueError('当前 Maya 没有加载 gpuCache 或 Arnold 插件。')
    proxies = _proxy_targets(nodes, scope, types)
    result = RenderResult()
    on = action == 'render_on'
    with atomic_undo_group('设置代理渲染属性'):
        for node in proxies:
            if action in ('show', 'hide'):
                plugs = {node + '.visibility': int(action == 'show')}
            elif cmds.nodeType(node) == 'gpuCache':
                plugs = {node + '.' + a: (v if on else 0) for a, v in GPU_RENDER}
            else:
                plugs = {node + '.' + a: int(on) for a in STANDIN_RENDER}
            ok = [_set_checked(result, p, v) for p, v in plugs.items() if cmds.objExists(p)]
            if ok and all(ok):
                result.changed.append(node)
    result.message = f'工具对 {len(result.changed)} 个代理执行了 {action}，{len(result.skipped)} 个属性无法修改。'
    return result


def proxy_statistics(nodes=None):
    """Scene counts for proxies, instancers and meshes (analysis_of_the_scene 3653-3876, without the unt split)."""
    cmds = commands()
    types = set(cmds.allNodeTypes() or [])
    gpu = cmds.ls(type='gpuCache', long=True) or [] if 'gpuCache' in types else []
    standins = cmds.ls(type='aiStandIn', long=True) or [] if 'aiStandIn' in types else []
    paths = {}
    for node in standins:
        paths.setdefault(cmds.getAttr(node + '.dso') or '', []).append(node)
    reuse = [len(v) for k, v in paths.items() if k]
    meshes = cmds.ls(type='mesh', long=True, noIntermediate=True) or []
    faces = sum(cmds.polyEvaluate(m, face=True) or 0 for m in meshes)
    instancers = cmds.ls(type='instancer', long=True) or []
    handles = [t for t in cmds.ls(type='transform', long=True) or [] if cmds.getAttr(t + '.displayHandle')]
    rows = [('Transform 节点', len(cmds.ls(type='transform') or [])), ('gpuCache 形状', len(gpu)),
            ('gpuCache 文件', len({cmds.getAttr(g + '.cacheFileName') for g in gpu})), ('aiStandIn 形状', len(standins)),
            ('aiStandIn 外部文件', len(reuse)), ('aiStandIn 平均复用', round(sum(reuse) / len(reuse), 2) if reuse else 0),
            ('aiStandIn 最大复用', max(reuse) if reuse else 0), ('mesh 形状', len(meshes)), ('mesh 总面数', faces),
            ('instancer 节点', len(instancers)), ('显示手柄的 Transform', len(handles))]
    result = RenderResult(details=[{'item': k, 'value': v} for k, v in rows])
    result.message = '；'.join(f'{k} {v}' for k, v in rows)
    return result
