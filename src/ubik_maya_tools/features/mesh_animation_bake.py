"""Mesh deformation baking: one in-between blendShape target, or keyed vertex tweaks.

Sources (Animate8 MEL, read only):
- 物体动画烘培工具.mel 39-121 (gtBakeGeoProc): base copy at the start frame, end-frame target
  with weight 1, every frame between added as an in-between target, weight keyed 0 -> 1 linear.
  The second button (gtBakeClothProc, 124-247) builds one target per frame keyed 0/1/0; that
  is the existing animation.deformer_sequence tool.
- 模型顶点烘焙关键帧工具.mel 27-73: duplicate the mesh and key every vertex at every frame.
"""
from ..host.scene import commands, resolve_nodes, node_edit_reason, atomic_undo_group
from .animation_capture import frame_range, _snapshot, _topology
from .attachments import surface_shape
from .procedural_animation import AnimResult


def _meshes(nodes):
    cmds = commands()
    shapes = list(dict.fromkeys(surface_shape(n, ('mesh',)) for n in resolve_nodes(nodes)))
    parents = [cmds.listRelatives(s, parent=True, fullPath=True)[0] for s in shapes]
    return shapes, parents


def bake_inbetween_shape(playback=True, start=1, end=24, hide_source=True, nodes=None):
    """原文件 55-115 行：中间帧权重 = (帧 - 开始) / 范围，保留三位小数；超过 999 帧时按步长取样。"""
    cmds = commands()
    start, end = map(int, frame_range(playback, start, end, integer=True))
    if end - start < 1:
        raise ValueError('中间帧烘焙至少需要两帧。')
    shapes, parents = _meshes(nodes)
    if hide_source:
        for parent in parents:
            if node_edit_reason(parent) or not cmds.getAttr(parent+'.visibility', settable=True):
                raise ValueError(f'{parent} 的显示属性无法修改。可以关闭“隐藏来源”。')
    span = end - start
    step = int(span/999) + 1   # 原文件 58 行
    before = cmds.currentTime(q=True)
    result = AnimResult()
    with atomic_undo_group('中间帧混合变形烘焙'):
        try:
            for shape, parent in zip(shapes, parents):
                name = parent.rsplit('|', 1)[-1].replace(':', '_')
                cmds.currentTime(start)
                topology = _topology(shape)
                base = _snapshot(shape, name+'_baked')
                cmds.currentTime(end)
                target = _snapshot(shape, name+'_bakeEnd')
                blend = cmds.blendShape(target, base, name=':'+name+'_bakeBlend', origin='local')[0]
                cmds.delete(target)
                cmds.aliasAttr('bake', blend+'.weight[0]')
                weights = set()
                for frame in range(start+1, end, step):
                    weight = int((frame-start)/span*1000)/1000.
                    if not 0 < weight < 1 or weight in weights:
                        continue
                    cmds.currentTime(frame)
                    if _topology(shape) != topology:
                        raise ValueError(f'{parent} 在第 {frame} 帧改变了拓扑，无法烘焙。')
                    temp = _snapshot(shape, name+'_bakeTemp')
                    cmds.blendShape(blend, edit=True, inBetween=True, target=(base, 0, temp, weight))
                    cmds.delete(temp)
                    weights.add(weight)
                for time, value in ((start, 0.), (end, 1.)):
                    cmds.setKeyframe(blend, attribute='weight[0]', time=time, value=value,
                                     inTangentType='linear', outTangentType='linear')
                if hide_source:
                    cmds.setAttr(parent+'.visibility', False)
                result.created += [base, blend]
                result.changed.append(parent)
                result.details.append({'source': parent, 'baked': base, 'inbetweens': len(weights)})
        finally:
            cmds.currentTime(before)
    result.message = f'已烘焙 {len(shapes)} 个模型，每个模型使用一个带中间帧的混合变形目标。'
    return result


def bake_vertex_keys(playback=True, start=1, end=24, nodes=None):
    """原文件 51-72 行：复制模型，每帧把来源顶点的世界位置写到副本并设置关键帧。

    The copy keeps zero transforms; offsets are stored in pnts (vertex tweaks) and keyed in one
    setKeyframe call per frame instead of one xform call per vertex.
    """
    from maya.api import OpenMaya as om
    cmds = commands()
    start, end = map(int, frame_range(playback, start, end, integer=True))
    shapes, parents = _meshes(nodes)
    before = cmds.currentTime(q=True)
    result = AnimResult()

    def points(path, space):
        selection = om.MSelectionList()
        selection.add(path)
        return om.MFnMesh(selection.getDagPath(0)).getPoints(space)

    with atomic_undo_group('烘焙模型顶点关键帧'):
        try:
            for shape, parent in zip(shapes, parents):
                name = parent.rsplit('|', 1)[-1].replace(':', '_')
                cmds.currentTime(start)
                topology = _topology(shape)
                copy = _snapshot(shape, name+'_bakedMesh')
                copy_shape = cmds.listRelatives(copy, shapes=True, fullPath=True, noIntermediate=True)[0]
                count = topology[0]
                cmds.setAttr(f'{copy_shape}.pnts[0:{count-1}]', *([0.]*(3*count)))
                base = points(copy_shape, om.MSpace.kObject)
                plugs = [f'pnts[{i}].pnt{a}' for i in range(count) for a in 'xyz']
                for frame in range(start, end+1):
                    cmds.currentTime(frame)
                    if _topology(shape) != topology:
                        raise ValueError(f'{parent} 在第 {frame} 帧改变了拓扑，无法烘焙。')
                    world = points(shape, om.MSpace.kWorld)
                    flat = [c for w, b in zip(world, base) for c in (w.x-b.x, w.y-b.y, w.z-b.z)]
                    cmds.setAttr(f'{copy_shape}.pnts[0:{count-1}]', *flat)
                    cmds.setKeyframe(copy_shape, attribute=plugs, time=frame)
                result.created.append(copy)
                result.changed.append(parent)
                result.details.append({'source': parent, 'baked': copy, 'vertices': count, 'frames': end-start+1})
        finally:
            cmds.currentTime(before)
    result.message = f'已为 {len(shapes)} 个模型烘焙顶点关键帧（{start}–{end} 帧）。'
    return result
