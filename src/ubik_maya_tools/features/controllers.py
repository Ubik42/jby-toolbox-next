"""Controller geometry replacement without moving the target transform."""
from ..host.scene import OperationResult, commands, node_edit_reason, resolve_nodes, undo_group
from .general import _curve_shapes

DISPLAY_ATTRIBUTES = ('visibility', 'lodVisibility', 'overrideEnabled', 'overrideRGBColors',
                      'overrideColor', 'overrideColorRGB', 'lineWidth')


def replace_controller_shapes(source, nodes=None):
    """Copy curve data and preserve target display inputs and transform wiring."""
    cmds = commands()
    source = resolve_nodes([source])[0]
    source_shapes = _curve_shapes(source)
    if not source_shapes:
        raise ValueError('来源节点应包含可见曲线形状。')
    targets = resolve_nodes(nodes)
    result = OperationResult()
    with undo_group('替换控制器形状'):
        for target in targets:
            if target == source:
                result.skipped[target] = '来源控制器已保留。'
                continue
            old_shapes = _curve_shapes(target)
            reason = node_edit_reason(target)
            if cmds.nodeType(target) not in {'transform', 'joint'}:
                reason = '目标应为控制器的 transform 或 joint。'
            if not old_shapes:
                reason = '目标没有曲线形状。'
            for old in old_shapes:
                reason = reason or node_edit_reason(old)
                if not reason and cmds.listConnections(old, source=False, destination=True, plugs=True):
                    reason = '目标曲线形状具有输出连接，请先处理依赖。'
                if not reason:
                    inputs = cmds.listConnections(old, source=True, destination=False, plugs=True, connections=True) or []
                    for plug in inputs[::2]:
                        if plug.split('.', 1)[-1] not in DISPLAY_ATTRIBUTES:
                            reason = '目标曲线形状具有几何或自定义输入连接。'
                            break
                custom = cmds.listAttr(old, userDefined=True) or []
                if custom and not reason:
                    reason = '目标形状含有自定义属性，请先迁移这些属性。'
            if reason:
                result.skipped[target] = reason
                continue
            temporary = cmds.createNode('transform', name='__ubikCurveCopy')
            try:
                owner = source if cmds.nodeType(source) != 'nurbsCurve' else cmds.listRelatives(source, parent=True, fullPath=True)[0]
                owner_shapes = _curve_shapes(owner)
                duplicate = cmds.duplicate(owner, returnRootsOnly=True)[0]
                try:
                    dup_shapes = _curve_shapes(duplicate)
                    if len(dup_shapes) != len(owner_shapes):
                        raise RuntimeError('来源曲线复制后的 shape 数量发生变化。')
                    cmds.lockNode(duplicate, lock=False)
                    for source_shape in source_shapes:
                        matching = dup_shapes[owner_shapes.index(source_shape)]
                        cmds.lockNode(matching, lock=False)
                        cmds.parent(matching, temporary, shape=True, relative=True)
                finally:
                    cmds.delete(duplicate)
                new_shapes = _curve_shapes(temporary)
                for index, new_shape in enumerate(new_shapes):
                    old = old_shapes[min(index, len(old_shapes)-1)]
                    for attr in DISPLAY_ATTRIBUTES:
                        if not cmds.objExists(old + '.' + attr) or not cmds.objExists(new_shape + '.' + attr):
                            continue
                        cmds.setAttr(new_shape + '.' + attr, lock=False)
                        incoming = cmds.listConnections(old + '.' + attr, source=True, destination=False, plugs=True) or []
                        if incoming:
                            cmds.connectAttr(incoming[0], new_shape + '.' + attr, force=True)
                        else:
                            value = cmds.getAttr(old + '.' + attr)
                            if isinstance(value, list) and isinstance(value[0], tuple):
                                cmds.setAttr(new_shape + '.' + attr, *value[0], type=cmds.getAttr(old + '.' + attr, type=True))
                            else:
                                cmds.setAttr(new_shape + '.' + attr, value)
                cmds.delete(old_shapes)
                leaf = target.rsplit('|', 1)[-1]
                for index, new_shape in enumerate(new_shapes):
                    moved = cmds.parent(new_shape, target, shape=True, relative=True)[0]
                    cmds.rename(moved, ':' + leaf + 'Shape' + (str(index+1) if index else ''))
                result.changed.append(target)
            finally:
                if cmds.objExists(temporary):
                    cmds.delete(temporary)
    return result
