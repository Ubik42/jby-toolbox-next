"""Onion-skin ghosts drawn as pfxToon outlines of frozen mesh copies.

Source: BH动画残影神器.mel = bhGhost 1.32 by Brian Horgan (graphite9.com), free, "as is",
no license text. Read only and rewritten:
- 356-414 bhGhostFrame: ghost the current frame, every frame of a time-slider range, or the
  key times of the first selected controller inside that range.
- 417-831 bhGhostIt: duplicate each listed mesh, keep only ghostSet faces (446-497), unlock
  transforms, combine, optional polySmooth (602-605), delete history, park under a hidden
  group, connect to a pfxToon node (A or B colour, 637-787) with reference display.
- 293-353 bhBustIt / bhBust1, 833-1057 line width / colour / visibility, 199-243 hide on
  playback layer, 1206-1261 trackers, 1263-1289 add every visible skinned mesh.
Not migrated: bhGhostShelf (shelf button for the mesh list, use pose.to_shelf in selection mode),
bh_multiples (only for the separate bhMultiples tool).
"""
from ..host.scene import commands, resolve_nodes, node_edit_reason, atomic_undo_group
from .attachments import surface_shape
from .procedural_animation import AnimResult

GROUP = 'ubikGhosts'
TOON = {'A': 'ubikGhostToonA', 'B': 'ubikGhostToonB'}
LAYER = 'ubikGhostsHide_L'
TRACKER = '_ghostTrackerGrp'
COLORS = {'black': (0, 0, 0), 'white': (1, 1, 1), 'grey': (.5, .5, .5), 'red': (1, 0, 0),
          'green': (0, 1, 0), 'blue': (0, 0, 1), 'yellow': (1, 1, 0)}


def _frame_name(time):
    return 'ubikGhost_f' + (f'{time:g}'.replace('.', '_').replace('-', 'n'))


def _ghosts():
    cmds = commands()
    if not cmds.objExists('|'+GROUP):
        return {}
    found = {}
    for child in cmds.listRelatives('|'+GROUP, children=True, fullPath=True) or []:
        if cmds.attributeQuery('ghostFrame', node=child, exists=True):
            found[cmds.getAttr(child+'.ghostFrame')] = child
    return found


def _toon(slot, color, width):
    cmds = commands()
    name = TOON[slot]
    if not cmds.objExists('|'+name):
        shape = cmds.createNode('pfxToon', name=name+'Shape', skipSelect=True)
        parent = cmds.listRelatives(shape, parent=True, fullPath=True)[0]
        cmds.rename(parent, name)
        for attr in ('tx', 'ty', 'tz', 'rx', 'ry', 'rz', 'sx', 'sy', 'sz'):
            cmds.setAttr('|'+name+'.'+attr, lock=True, keyable=False, channelBox=False)
        shape = '|'+name+'|'+name+'Shape'
        cmds.setAttr(shape+'.overrideEnabled', 1)
        cmds.setAttr(shape+'.overrideDisplayType', 2)
        for attr, value in (('creaseLines', 0), ('borderLines', 0), ('displayPercent', 100)):
            cmds.setAttr(shape+'.'+attr, value)
        if cmds.objExists(LAYER):
            cmds.editDisplayLayerMembers(LAYER, '|'+name, noRecurse=True)
    shape = '|'+name+'|'+name+'Shape'
    _style(shape, color, width)
    return shape


def _style(shape, color=None, width=None):
    cmds = commands()
    if color:
        cmds.setAttr(shape+'.profileColor', *COLORS[color], type='double3')
    if width is not None:
        cmds.setAttr(shape+'.lineWidth', width)


def _free_index(shape):
    cmds = commands()
    used = cmds.getAttr(shape+'.inputSurface', multiIndices=True) or []
    taken = {i for i in used if cmds.listConnections(f'{shape}.inputSurface[{i}].surface', source=True, destination=False)}
    index = 0
    while index in taken:
        index += 1
    return index


def _source_meshes(source, nodes):
    cmds = commands()
    if source == 'skinned':   # 原文件 1263-1289 行
        parents = []
        for cluster in cmds.ls(type='skinCluster') or []:
            for geometry in cmds.skinCluster(cluster, q=True, geometry=True) or []:
                if cmds.nodeType(geometry) != 'mesh':
                    continue
                parent = cmds.listRelatives(geometry, parent=True, fullPath=True)[0]
                if cmds.getAttr(parent+'.visibility'):
                    parents.append(parent)
        parents = list(dict.fromkeys(parents))
        if not parents:
            raise ValueError('场景中没有可见的蒙皮模型。')
        return [surface_shape(p, ('mesh',)) for p in parents]
    return list(dict.fromkeys(surface_shape(n, ('mesh',)) for n in resolve_nodes(nodes)))


def _copy(shape, face_set):
    """Frozen world-space copy of one mesh, optionally reduced to the faces in face_set."""
    cmds = commands()
    parent = cmds.listRelatives(shape, parent=True, fullPath=True)[0]
    matrix = cmds.xform(parent, q=True, ws=True, matrix=True)
    copy = cmds.ls(cmds.duplicate(parent, returnRootsOnly=True, name='ubikGhostTemp#')[0], long=True)[0]
    for child in cmds.listRelatives(copy, children=True, fullPath=True) or []:
        if cmds.nodeType(child) != 'mesh' or cmds.getAttr(child+'.intermediateObject'):
            cmds.delete(child)
    cmds.lockNode(copy, lock=False)
    for attr in ('tx', 'ty', 'tz', 'rx', 'ry', 'rz', 'sx', 'sy', 'sz', 'visibility', 'offsetParentMatrix'):
        cmds.setAttr(copy+'.'+attr, lock=False)
    cmds.delete(copy, constructionHistory=True)
    if cmds.listRelatives(copy, parent=True):
        copy = cmds.ls(cmds.parent(copy, world=True)[0], long=True)[0]
    cmds.setAttr(copy+'.offsetParentMatrix', *[1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1], type='matrix')
    cmds.xform(copy, ws=True, matrix=matrix)
    cmds.setAttr(copy+'.visibility', True)
    if face_set:   # 原文件 446-497 行：只保留 ghostSet 中属于该模型的面
        members = cmds.ls(cmds.sets(face_set, q=True) or [], flatten=True, long=True)
        keep = {int(m.rsplit('[', 1)[1][:-1]) for m in members
                if '.f[' in m and m.split('.', 1)[0] in (parent, shape)}
        if keep:
            count = cmds.polyEvaluate(copy, face=True)
            drop = [f'{copy}.f[{i}]' for i in range(count) if i not in keep]
            if drop:
                cmds.delete(drop)
    return copy


def create_ghosts(frames='current', start=None, end=None, key_source='', slot='A', color='red', line_width=.1,
                  smooth=False, replace=False, face_set='', source='selection', nodes=None):
    cmds = commands()
    if frames not in ('current', 'range', 'keys') or slot not in TOON or color not in COLORS:
        raise ValueError('帧方式、颜色槽或颜色无效。')
    if not 0 < line_width <= 100:
        raise ValueError('线宽需要大于 0，且不超过 100。')
    if face_set and not (cmds.objExists(face_set) and cmds.nodeType(face_set) == 'objectSet'):
        raise ValueError(f'面集合 {face_set} 不存在。')
    shapes = _source_meshes(source, nodes)
    now = cmds.currentTime(q=True)
    if frames == 'current':
        times = [now]
    else:
        lo = cmds.playbackOptions(q=True, minTime=True) if start is None else start
        hi = cmds.playbackOptions(q=True, maxTime=True) if end is None else end
        if hi < lo:
            raise ValueError('结束帧需要大于或等于开始帧。')
        if frames == 'range':
            times = [float(t) for t in range(int(lo), int(hi)+1)]
        else:
            if not str(key_source or '').strip():
                raise ValueError('关键帧方式需要指定一个带动画的控制器。')
            control = resolve_nodes([key_source])[0]
            times = sorted(set(cmds.keyframe(control, q=True, timeChange=True, time=(lo, hi)) or []))
        if not times:
            raise ValueError('指定范围内没有可生成残影的帧。')
        if len(times) > 500:
            raise ValueError('一次最多生成 500 个残影。')
    group = '|'+GROUP
    for name in [group, '|'+TOON[slot]]:
        if cmds.objExists(name) and node_edit_reason(name):
            raise ValueError(f'{name}：{node_edit_reason(name)}')
    result = AnimResult()
    with atomic_undo_group('创建动画残影'):
        try:
            if replace:
                for item in [group] + ['|'+t for t in TOON.values()]:
                    if cmds.objExists(item):
                        cmds.delete(item)
            toon = _toon(slot, color, line_width)
            if not cmds.objExists(group):
                cmds.createNode('transform', name=GROUP, skipSelect=True)
                cmds.setAttr(group+'.visibility', False)
            existing = _ghosts()
            for time in times:
                cmds.currentTime(time)
                if time in existing:
                    cmds.delete(existing.pop(time))
                copies = [_copy(shape, face_set) for shape in shapes]
                if len(copies) > 1:
                    mesh = cmds.polyUnite(copies, constructionHistory=False, name=_frame_name(time))[0]
                    for leftover in copies:
                        if cmds.objExists(leftover):
                            cmds.delete(leftover)
                else:
                    mesh = cmds.rename(copies[0], _frame_name(time))
                mesh = cmds.ls(mesh, long=True)[0]
                if smooth:
                    cmds.polySmooth(mesh, divisions=1, constructionHistory=False)
                cmds.delete(mesh, constructionHistory=True)
                cmds.addAttr(mesh, longName='ghostFrame', attributeType='double')
                cmds.setAttr(mesh+'.ghostFrame', time)
                mesh = cmds.ls(cmds.parent(mesh, group)[0], long=True)[0]
                mesh_shape = cmds.listRelatives(mesh, shapes=True, fullPath=True)[0]
                index = _free_index(toon)
                cmds.connectAttr(mesh_shape+'.outMesh', f'{toon}.inputSurface[{index}].surface')
                cmds.connectAttr(mesh_shape+'.worldMatrix[0]', f'{toon}.inputSurface[{index}].inputWorldMatrix')
                result.created.append(mesh)
                result.details.append({'frame': time, 'ghost': mesh})
        finally:
            cmds.currentTime(now)
    result.changed = [cmds.listRelatives(s, parent=True, fullPath=True)[0] for s in shapes]
    result.message = f'已生成 {len(times)} 个残影（{slot} 色槽，{color}）。如果视图中看不到线条，请在显示过滤中启用 Strokes。'
    return result


def clear_ghosts(scope='all', remove_trackers=False, nodes=None):
    """原文件 293-353 行：删除全部残影，或只删除当前帧残影。"""
    cmds = commands()
    if scope not in ('all', 'current'):
        raise ValueError('范围需要是 all 或 current。')
    targets = []
    if scope == 'all':
        targets = [n for n in ['|'+GROUP] + ['|'+t for t in TOON.values()] if cmds.objExists(n)]
    else:
        ghost = _ghosts().get(cmds.currentTime(q=True))
        targets = [ghost] if ghost else []
    if remove_trackers:
        targets += [n for n in cmds.ls('*'+TRACKER, '*:*'+TRACKER, long=True, type='transform') or []
                    if cmds.attributeQuery('ubikGhostTracker', node=n, exists=True)]
    if not targets:
        return AnimResult(message='没有需要删除的残影。')
    with atomic_undo_group('删除动画残影'):
        cmds.delete(targets)
    return AnimResult(changed=targets, message=f'已删除 {len(targets)} 个残影节点。')


def ghost_display(visible=True, slot='all', color='keep', line_width=None, hide_on_playback=False, nodes=None):
    """原文件 833-1057 行（线宽、颜色、显示切换）与 199-243 行（播放时隐藏层）。"""
    cmds = commands()
    slots = list(TOON) if slot == 'all' else [slot]
    if any(s not in TOON for s in slots) or (color != 'keep' and color not in COLORS):
        raise ValueError('色槽或颜色无效。')
    if line_width is not None and not 0 < line_width <= 100:
        raise ValueError('线宽需要大于 0，且不超过 100。')
    toons = [f'|{TOON[s]}|{TOON[s]}Shape' for s in slots if cmds.objExists('|'+TOON[s])]
    if not toons:
        raise ValueError('场景中还没有残影。')
    with atomic_undo_group('设置残影显示'):
        for shape in toons:
            cmds.setAttr(shape+'.visibility', bool(visible))
            _style(shape, None if color == 'keep' else color, line_width)
        if hide_on_playback:
            if not cmds.objExists(LAYER):
                cmds.select(clear=True)
                cmds.createDisplayLayer(name=LAYER, empty=True)
                cmds.setAttr(LAYER+'.hideOnPlayback', 1)
            cmds.editDisplayLayerMembers(LAYER, ['|'+TOON[s] for s in TOON if cmds.objExists('|'+TOON[s])], noRecurse=True)
        elif cmds.objExists(LAYER):
            cmds.delete(LAYER)
    return AnimResult(changed=toons, message=f'已更新 {len(toons)} 个残影线条节点的显示。')


def add_ghost_tracker(radius=1., nodes=None):
    """原文件 1206-1253 行：在物体上约束一个低面数球体，供残影显示运动轨迹。"""
    cmds = commands()
    objects = resolve_nodes(nodes)
    if len(objects) != 1:
        raise ValueError('请只选择一个物体。')
    target = objects[0]
    if radius <= 0:
        raise ValueError('半径需要大于 0。')
    leaf = target.rsplit('|', 1)[-1].replace(':', '_')
    with atomic_undo_group('创建残影跟踪球', restore_selection=False):
        group = cmds.createNode('transform', name=leaf+TRACKER, skipSelect=True)
        cmds.addAttr(group, longName='ubikGhostTracker', attributeType='bool')
        cmds.parentConstraint(target, group, maintainOffset=False)
        sphere = cmds.polySphere(name=leaf+'_ghostTracker', radius=radius, subdivisionsAxis=6, subdivisionsHeight=6)[0]
        sphere = cmds.ls(cmds.parent(sphere, group, relative=True)[0], long=True)[0]
        cmds.select(sphere)
    return AnimResult(changed=[target], created=[cmds.ls(group, long=True)[0], sphere],
                      message='已创建跟踪球。可以缩放跟踪球，然后选择它生成残影。')
