"""Paired left/right controllers: copy pose or curves with per-axis flips, mirror curve shapes.

Source: 镜像角色动画曲线工具.mel (Animate8, 1393 lines), read only.
- 148-171 / 173-235: pairs are stored as a connection between long attributes
  gtAnimCuvreMirrorConnetAttr (output -> input). The same attribute is used here so pairs made
  by the old tool still work.
- 237-494: select outputs / inputs / unpaired objects.
- 496-1268: copy pose (TpyeRange 1) or animation curves (TpyeRange 2) to the partner and
  negate chosen channels. Branch 3 (driven keys, 520-1023) has no button in the window
  (line 82 defines two radio buttons only) and is not migrated.
- 1271-1391: replace the partner shapes with point-mirrored copies (scale -1 on all axes).
"""
from ..host.scene import commands, resolve_nodes, node_edit_reason, plug_edit_reason, atomic_undo_group
from .procedural_animation import AnimResult, TIME_CURVES

ATTR = 'gtAnimCuvreMirrorConnetAttr'
CHANNELS = {'translate': ('tx', 'ty', 'tz'), 'rotate': ('rx', 'ry', 'rz'), 'scale': ('sx', 'sy', 'sz')}


def _transforms(nodes):
    cmds = commands()
    objects = resolve_nodes(nodes)
    for node in objects:
        if cmds.nodeType(node) not in ('transform', 'joint'):
            raise ValueError(f'{node} 不是变换节点。')
    return objects


def _ensure_attr(node):
    cmds = commands()
    if not cmds.attributeQuery(ATTR, node=node, exists=True):
        cmds.addAttr(node, longName=ATTR, attributeType='long')
    for source in cmds.listConnections(node+'.'+ATTR, source=True, destination=False, plugs=True) or []:
        cmds.disconnectAttr(source, node+'.'+ATTR)


def _partner(node):
    cmds = commands()
    if not cmds.attributeQuery(ATTR, node=node, exists=True):
        return None
    found = cmds.listConnections(node+'.'+ATTR, source=True, destination=True) or []
    found = list(dict.fromkeys(cmds.ls(found, long=True)))
    if len(found) > 1:
        raise ValueError(f'{node} 配对了多个物体，请重新配对。')
    return found[0] if found else None


def pair_mirror_objects(mode='name', search='_l', replace='_r', nodes=None):
    """Store output -> input pairs by name substitution or from exactly two selected objects."""
    cmds = commands()
    objects = _transforms(nodes)
    pairs, result = [], AnimResult()
    if mode == 'two':
        if len(objects) != 2:
            raise ValueError('手动配对需要正好选择两个物体：先选输出，再选输入。')
        pairs = [tuple(objects)]
    elif mode == 'name':
        if not search or search == replace:
            raise ValueError('查找字符不能为空，且不能与替换字符相同。')
        for node in objects:
            leaf = node.rsplit('|', 1)[-1]
            if search not in leaf:
                result.skipped[node] = f'名称不含“{search}”。'
                continue
            candidates = cmds.ls(node.replace(search, replace), long=True) or cmds.ls(leaf.replace(search, replace, 1), long=True) or []
            if len(candidates) != 1:
                result.skipped[node] = '没有找到唯一的对称物体。' if not candidates else '对称名称对应多个物体。'
                continue
            pairs.append((node, candidates[0]))
    else:
        raise ValueError('配对方式需要是 name 或 two。')
    if not pairs:
        raise ValueError('没有建立任何配对：' + '；'.join(f'{k.rsplit("|", 1)[-1]} {v}' for k, v in list(result.skipped.items())[:3]))
    for out, into in pairs:
        if out == into:
            raise ValueError('输出物体和输入物体是同一个物体。')
        for node in (out, into):
            reason = node_edit_reason(node)
            if reason:
                raise ValueError(f'{node}：{reason}')
    with atomic_undo_group('配对镜像物体'):
        for out, into in pairs:
            _ensure_attr(out)
            _ensure_attr(into)
            for target in cmds.listConnections(out+'.'+ATTR, source=False, destination=True, plugs=True) or []:
                cmds.disconnectAttr(out+'.'+ATTR, target)
            cmds.connectAttr(out+'.'+ATTR, into+'.'+ATTR, force=True)
            result.changed.append(out)
            result.details.append({'output': out, 'input': into})
    result.message = f'已建立 {len(pairs)} 组镜像配对，{len(result.skipped)} 个物体未匹配。'
    return result


def select_mirror_objects(role='outputs', nodes=None):
    """原文件 237-494 行：选择输出、输入或所选物体中未配对的物体。"""
    cmds = commands()
    if role not in ('outputs', 'inputs', 'unpaired'):
        raise ValueError('选择类型需要是 outputs、inputs 或 unpaired。')
    if role == 'unpaired':
        pool = _transforms(nodes)
        found = [n for n in pool if not _partner(n)]
    else:
        pool = [n for n in cmds.ls(type='transform', long=True) if cmds.attributeQuery(ATTR, node=n, exists=True)]
        out = role == 'outputs'
        found = [n for n in pool if cmds.listConnections(n+'.'+ATTR, source=not out, destination=out)]
    with atomic_undo_group('选择镜像配对物体', restore_selection=False):
        cmds.select(found, replace=True) if found else cmds.select(clear=True)
    return AnimResult(changed=found, details=[{'role': role, 'count': len(found)}],
                      message=f'已选择 {len(found)} 个物体。')


def _time_curve(plug):
    cmds = commands()
    inputs = cmds.listConnections(plug, source=True, destination=False, skipConversionNodes=True) or []
    if inputs and cmds.nodeType(inputs[0]) in TIME_CURVES and not cmds.listConnections(inputs[0]+'.input', source=True, destination=False):
        return inputs[0]
    return None


def mirror_copy(mode='pose', translate=True, rotate=True, scale=False, flip=('tx',), key=False, nodes=None):
    """Copy the selected side to its partner; negate the channels listed in flip (原 552-1268 行)."""
    cmds = commands()
    if mode not in ('pose', 'curves'):
        raise ValueError('拷贝方式需要是 pose 或 curves。')
    flip = set(flip or ())
    if flip - set(CHANNELS['translate'] + CHANNELS['rotate']):
        raise ValueError('反向通道只能是 tx ty tz rx ry rz。')
    attrs = [a for c, on in (('translate', translate), ('rotate', rotate), ('scale', scale)) if on for a in CHANNELS[c]]
    if not attrs:
        raise ValueError('至少选择一种通道。')
    objects = _transforms(nodes)
    result, plans = AnimResult(), []
    selected = set(objects)
    for node in objects:
        partner = _partner(node)
        if not partner:
            result.skipped[node] = '没有配对物体。'
            continue
        if partner in selected:
            raise ValueError(f'{node} 和配对物体 {partner} 同时被选择。请只选择一侧。')
        reason = node_edit_reason(partner)
        if reason:
            raise ValueError(f'配对物体 {partner}：{reason}')
        for attr in attrs:
            source, target = node+'.'+attr, partner+'.'+attr
            if cmds.getAttr(source, lock=True) or cmds.getAttr(target, lock=True):
                result.skipped[target] = '属性已锁定。'
                continue
            sign = -1. if attr in flip else 1.
            old = _time_curve(target)
            others = cmds.listConnections(target, source=True, destination=False)
            if mode == 'pose':
                if others and not (key and old):
                    result.skipped[target] = '属性已有输入连接。' if not old else '属性有动画，需要启用设置关键帧。'
                    continue
                plans.append((target, cmds.getAttr(source)*sign, old))
            else:
                curve = _time_curve(source)
                if not curve:
                    continue
                if others and not old:
                    result.skipped[target] = '属性已被非关键帧节点控制。'
                    continue
                if old and node_edit_reason(old):
                    raise ValueError(f'{old}：{node_edit_reason(old)}')
                plans.append((target, (curve, sign), old))
    if not plans:
        raise ValueError('没有可以拷贝的通道：' + '；'.join(f'{k.rsplit("|", 1)[-1]} {v}' for k, v in list(result.skipped.items())[:3]))
    with atomic_undo_group('镜像拷贝姿态或动画'):
        for target, value, old in plans:
            if mode == 'pose':
                if key:
                    cmds.setKeyframe(target, value=value)
                else:
                    cmds.setAttr(target, value)
            else:
                curve, sign = value
                if old:
                    cmds.delete(old)
                node, attr = target.rsplit('.', 1)
                copy = cmds.duplicate(curve, name=node.rsplit('|', 1)[-1].split(':')[-1]+'_'+attr)[0]
                cmds.connectAttr(copy+'.output', target, force=True)
                if sign < 0:
                    cmds.scaleKey(copy, valueScale=-1, valuePivot=0)
            result.changed.append(target)
    result.details = [{'mode': mode, 'channels': len(plans), 'flip': sorted(flip)}]
    result.message = f'已向配对物体拷贝 {len(plans)} 个通道（{"当前姿态" if mode == "pose" else "动画曲线"}）。'
    return result


def mirror_controller_shape(color=-1, nodes=None):
    """原文件 1271-1391 行：用配对物体的曲线形状替换所选控制器形状，局部坐标取反。"""
    cmds = commands()
    if not -1 <= color <= 31:
        raise ValueError('颜色索引范围为 -1 到 31（-1 表示保持）。')
    objects = _transforms(nodes)
    plans, result = [], AnimResult()
    for node in objects:
        partner = _partner(node)
        if not partner:
            result.skipped[node] = '没有配对物体。'
            continue
        source = [s for s in cmds.listRelatives(partner, shapes=True, fullPath=True, type='nurbsCurve') or []
                  if not cmds.getAttr(s+'.intermediateObject')]
        if not source:
            result.skipped[node] = '配对物体没有曲线形状。'
            continue
        for item in [node] + (cmds.listRelatives(node, shapes=True, fullPath=True) or []):
            reason = node_edit_reason(item)
            if reason:
                raise ValueError(f'{item}：{reason}')
        plans.append((cmds.ls(node, uuid=True)[0], partner))
    if not plans:
        raise ValueError('所选控制器都没有带曲线形状的配对物体。')
    with atomic_undo_group('镜像控制器形状'):
        for uuid, partner in plans:
            node = cmds.ls(uuid, long=True)[0]
            old = [s for s in cmds.listRelatives(node, shapes=True, fullPath=True, type='nurbsCurve') or []
                   if not cmds.getAttr(s+'.intermediateObject')]
            names = [s.rsplit('|', 1)[-1] for s in old]
            visibility = [(cmds.listConnections(s+'.visibility', source=True, destination=False, plugs=True) or [None])[0] for s in old]
            temp = cmds.duplicate(partner, returnRootsOnly=True)[0]
            temp = cmds.ls(temp, long=True)[0]
            for child in cmds.listRelatives(temp, children=True, fullPath=True) or []:
                if cmds.nodeType(child) != 'nurbsCurve' or cmds.getAttr(child+'.intermediateObject'):
                    cmds.delete(child)
            if old:
                cmds.delete(old)
            shapes = cmds.parent(cmds.listRelatives(temp, shapes=True, fullPath=True), node, relative=True, shape=True)
            cmds.delete(temp)
            node = cmds.ls(uuid, long=True)[0]
            shapes = [s for s in cmds.listRelatives(node, shapes=True, fullPath=True, type='nurbsCurve') or []]
            for index, shape in enumerate(shapes):
                count = len(cmds.ls(shape+'.cv[*]', flatten=True))
                points = [cmds.xform(f'{shape}.cv[{i}]', q=True, objectSpace=True, translation=True) for i in range(count)]
                for i, p in enumerate(points):
                    cmds.xform(f'{shape}.cv[{i}]', objectSpace=True, translation=(-p[0], -p[1], -p[2]))
                if index < len(names):
                    shape = cmds.rename(shape, names[index])
                    if visibility[index]:
                        cmds.connectAttr(visibility[index], shape+'.visibility', force=True)
                if color >= 0:
                    cmds.setAttr(shape+'.overrideEnabled', 1)
                    cmds.setAttr(shape+'.overrideColor', int(color))
            result.changed.append(node)
            result.details.append({'control': node, 'source': partner, 'shapes': len(shapes)})
    result.message = f'已镜像 {len(result.changed)} 个控制器形状。'
    return result
