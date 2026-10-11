"""Explicit general operations, independently implemented with Maya commands."""
import math
import re

from ..host.scene import (OperationResult, commands, node_edit_reason,
                          plug_edit_reason, resolve_nodes, undo_group)


def _curve_shapes(node):
    cmds = commands()
    if cmds.nodeType(node) == 'nurbsCurve':
        return [] if cmds.getAttr(node + '.intermediateObject') else [node]
    return cmds.listRelatives(node, shapes=True, noIntermediate=True,
                              type='nurbsCurve', fullPath=True) or []


def set_controller_color(index=6, nodes=None):
    """Set index display color on joints and non-intermediate curve shapes."""
    if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index <= 31:
        raise ValueError('颜色索引应为 0 到 31 的整数。')
    cmds = commands()
    targets = resolve_nodes(nodes)
    result = OperationResult()
    with undo_group('设置控制器颜色'):
        for node in targets:
            shapes = [node] if cmds.nodeType(node) == 'joint' else _curve_shapes(node)
            if not shapes:
                result.skipped[node] = '节点没有曲线形状，也不是关节。'
            for shape in shapes:
                plugs = [shape + '.' + attr for attr in
                         ('overrideEnabled', 'overrideRGBColors', 'overrideColor')]
                reason = next((r for p in plugs if (r := plug_edit_reason(p))), None)
                if reason:
                    result.skipped[shape] = reason
                    continue
                cmds.setAttr(plugs[0], True)
                cmds.setAttr(plugs[1], False)
                cmds.setAttr(plugs[2], index)
                result.changed.append(shape)
    return result


def select_child_controllers(nodes=None):
    """Select unique curve transforms beneath roots, including roots themselves."""
    cmds = commands()
    targets = resolve_nodes(nodes, descendants=True)
    selected = []
    for node in targets:
        if _curve_shapes(node):
            parent = (cmds.listRelatives(node, parent=True, fullPath=True) or [node])[0]
            selected.append(parent if cmds.nodeType(node) == 'nurbsCurve' else node)
    selected = list(dict.fromkeys(selected))
    cmds.select(selected, replace=True) if selected else cmds.select(clear=True)
    return OperationResult(changed=selected)


def reset_attributes(nodes=None, attributes=None):
    """Restore selected/default keyable numeric values; report unwritable plugs."""
    cmds = commands()
    targets = resolve_nodes(nodes)
    if isinstance(attributes, str):
        attributes = [attributes]
    allowed = {'double', 'float', 'long', 'short', 'byte', 'bool', 'enum',
               'doubleAngle', 'doubleLinear', 'double2', 'double3', 'float2', 'float3'}
    result = OperationResult()
    with undo_group('恢复属性默认值'):
        for node in targets:
            attrs = attributes if attributes is not None else (cmds.listAttr(node, keyable=True) or [])
            for attr in dict.fromkeys(attrs):
                plug = node + '.' + attr
                reason = plug_edit_reason(plug)
                if reason:
                    result.skipped[plug] = reason
                    continue
                value_type = cmds.getAttr(plug, type=True)
                if value_type not in allowed:
                    result.skipped[plug] = '当前工具只处理数值属性。'
                    continue
                defaults = cmds.attributeQuery(attr, node=node, listDefault=True)
                if not defaults:
                    result.skipped[plug] = '属性没有可读取的默认值。'
                    continue
                if value_type in {'double2', 'double3', 'float2', 'float3'}:
                    cmds.setAttr(plug, *defaults, type=value_type)
                else:
                    cmds.setAttr(plug, defaults[0])
                result.changed.append(plug)
    return result


def scale_controller_shapes(factor=1.0, nodes=None):
    """Scale curve CVs around the curve's local origin; leave transforms intact."""
    if isinstance(factor, bool) or not isinstance(factor, (int, float)) or not math.isfinite(factor) or factor <= 0:
        raise ValueError('缩放比例应为大于 0 的有限数值。')
    cmds = commands()
    shapes = list(dict.fromkeys(s for node in resolve_nodes(nodes) for s in _curve_shapes(node)))
    result = OperationResult()
    with undo_group('缩放控制器形状'):
        for shape in shapes:
            reason = node_edit_reason(shape)
            if not reason and cmds.listConnections(shape + '.create', source=True, destination=False):
                reason = '曲线具有生成历史，请先处理历史。'
            if not reason and cmds.listConnections(shape + '.controlPoints', source=True, destination=False):
                reason = '曲线控制点存在输入连接。'
            if reason:
                result.skipped[shape] = reason
                continue
            components = cmds.ls(shape + '.cv[*]', flatten=True) or []
            if not components:
                result.skipped[shape] = '曲线没有可编辑控制点。'
                continue
            if any(cmds.getAttr(cv, lock=True) for cv in components):
                result.skipped[shape] = '曲线控制点已锁定。'
                continue
            cmds.scale(factor, factor, factor, components, relative=True, objectSpace=True, pivot=(0, 0, 0))
            result.changed.append(shape)
    return result


def set_node_locked(locked=False, nodes=None, descendants=False):
    if not isinstance(locked, bool):
        raise ValueError('节点锁定状态应为布尔值。')
    cmds = commands()
    targets = resolve_nodes(nodes, descendants=descendants)
    result = OperationResult()
    with undo_group('设置节点锁定'):
        for node in targets:
            reason = node_edit_reason(node, allow_locked=True)
            if reason:
                result.skipped[node] = reason
                continue
            cmds.lockNode(node, lock=locked)
            result.changed.append(node)
    return result


def set_joint_display(style=0, nodes=None, descendants=False):
    if isinstance(style, bool) or style not in (0, 1, 2):
        raise ValueError('关节显示模式应为 0、1 或 2。')
    cmds = commands()
    targets = resolve_nodes(nodes, descendants=descendants)
    result = OperationResult()
    with undo_group('设置关节显示'):
        for node in targets:
            if cmds.nodeType(node) != 'joint':
                result.skipped[node] = '节点不是关节。'
                continue
            reason = plug_edit_reason(node + '.drawStyle')
            if reason:
                result.skipped[node] = reason
                continue
            cmds.setAttr(node + '.drawStyle', style)
            result.changed.append(node)
    return result


def add_numeric_attributes(names, nodes=None, kind='double', default=0, minimum=None, maximum=None):
    """Add explicit numeric attributes; existing attributes are preserved."""
    if isinstance(names, str):
        names = names.split()
    names = list(dict.fromkeys(names))
    if not names or any(not isinstance(n, str) or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', n) for n in names):
        raise ValueError('属性名应使用字母、数字和下划线，并以字母或下划线开头。')
    if kind not in {'long', 'double', 'bool'}:
        raise ValueError('属性类型应为 long、double 或 bool。')
    if any(not isinstance(v, (int, float)) or not math.isfinite(v) for v in (default, minimum, maximum) if v is not None):
        raise ValueError('默认值与范围应为有限数值。')
    if kind == 'long' and any(v != int(v) for v in (default, minimum, maximum) if v is not None):
        raise ValueError('整数属性的默认值与范围应为整数。')
    if kind == 'bool' and (default not in (0, 1) or minimum is not None or maximum is not None):
        raise ValueError('布尔属性的默认值应为 0 或 1，并且无需数值范围。')
    if minimum is not None and maximum is not None and minimum > maximum:
        raise ValueError('最小值应小于或等于最大值。')
    if (minimum is not None and default < minimum) or (maximum is not None and default > maximum):
        raise ValueError('默认值应位于指定范围内。')
    cmds = commands()
    result = OperationResult()
    targets = resolve_nodes(nodes)
    with undo_group('添加数值属性'):
        for node in targets:
            reason = node_edit_reason(node)
            for name in names:
                plug = node + '.' + name
                skip = reason or ('属性已经存在。' if cmds.objExists(plug) else None)
                if skip:
                    result.skipped[plug] = skip
                    continue
                kwargs = {'longName': name, 'attributeType': kind, 'defaultValue': default, 'keyable': True}
                if minimum is not None:
                    kwargs['minValue'] = minimum
                if maximum is not None:
                    kwargs['maxValue'] = maximum
                cmds.addAttr(node, **kwargs)
                result.changed.append(plug)
    return result


def connect_attributes(source, target_attribute, nodes=None, replace=False):
    """Connect one numeric source to targets; preserve existing input by default."""
    cmds = commands()
    if '.' not in source or not cmds.objExists(source):
        raise ValueError('请提供有效的来源属性，例如 control.translateX。')
    source_node, source_attr = source.split('.', 1)
    source_node = resolve_nodes([source_node])[0]
    source = source_node + '.' + source_attr
    source_type = cmds.getAttr(source, type=True)
    allowed = {'double', 'float', 'long', 'short', 'byte', 'bool', 'enum', 'doubleAngle', 'doubleLinear'}
    if source_type not in allowed:
        raise ValueError('当前工具只连接单个数值属性。')
    targets = resolve_nodes(nodes)
    result = OperationResult()
    with undo_group('连接数值属性'):
        for node in targets:
            target = node + '.' + target_attribute
            reason = node_edit_reason(node)
            if not reason and not cmds.objExists(target):
                reason = '目标属性不存在。'
            if not reason and cmds.getAttr(target, lock=True):
                reason = '目标属性已锁定。'
            if not reason and cmds.getAttr(target, type=True) not in allowed:
                reason = '目标属性不是单个数值属性。'
            if not reason and node == source_node:
                reason = '来源和目标属于同一个节点。'
            if not reason and cmds.isConnected(source, target):
                reason = '属性已经连接。'
            if not reason and cmds.listConnections(target, source=True, destination=False, plugs=True) and not replace:
                reason = '目标属性存在输入连接。'
            if reason:
                result.skipped[target] = reason
                continue
            # Reject an upstream target, which would create a dependency cycle.
            upstream = cmds.ls(cmds.listHistory(source_node, allConnections=True) or [], long=True) or []
            if node in upstream:
                result.skipped[target] = '目标位于来源的上游，连接可能产生循环。'
                continue
            cmds.connectAttr(source, target, force=replace)
            result.changed.append(target)
    return result
