"""Explicit curve edits derived from Carlos Rico Adega's Offset Keyframes workflow.

The legacy MEL is read only. All mutations use native undoable Maya commands.
"""
import math
import random
from dataclasses import dataclass, field

from ..host.scene import commands, resolve_nodes, node_edit_reason, atomic_undo_group

TIME_CURVES = ('animCurveTA', 'animCurveTL', 'animCurveTT', 'animCurveTU')
INFINITY = {'constant': 0, 'linear': 1, 'cycle': 3, 'cycleRelative': 4, 'oscillate': 5}


@dataclass
class CurveResult:
    changed: list = field(default_factory=list)
    skipped: dict = field(default_factory=dict)
    message: str = ''
    offsets: dict = field(default_factory=dict)


def _channels(attributes):
    cmds = commands()
    if isinstance(attributes, str):
        attributes = attributes.split()
    if attributes is not None:
        return list(dict.fromkeys(attributes))
    if not cmds.about(batch=True) and cmds.channelBox('mainChannelBox', exists=True):
        for flag in ('selectedMainAttributes', 'selectedShapeAttributes', 'selectedHistoryAttributes'):
            values = cmds.channelBox('mainChannelBox', query=True, **{flag: True})
            if values:
                return values
    return []


def _upstream_curves(target, seen=None):
    cmds = commands()
    seen = set() if seen is None else seen
    if target in seen:
        return []
    seen.add(target)
    curves = []
    for source in cmds.listConnections(target, source=True, destination=False, plugs=True, skipConversionNodes=True) or []:
        node, attr = source.split('.', 1)
        kind = cmds.nodeType(node)
        if kind.startswith('animCurve'):
            curves.append(node)
        elif kind.startswith('animBlendNode') or kind == 'pairBlend':
            inputs = ('inputA', 'inputB') if kind.startswith('animBlendNode') else (('inRotate1', 'inRotate2') if 'Rotate' in attr else ('inTranslate1', 'inTranslate2'))
            for base in inputs:
                if not cmds.objExists(node + '.' + base):
                    continue
                children = cmds.attributeQuery(base, node=node, listChildren=True) or []
                channel = children['XYZ'.index(attr[-1])] if children and attr[-1] in 'XYZ' else base
                curves.extend(_upstream_curves(node + '.' + channel, seen))
    return curves


def _groups(nodes, attributes, scope):
    cmds = commands()
    if scope not in ('auto', 'all', 'selected'):
        raise ValueError('关键帧范围必须为自动、全部或选中关键帧。')
    selected = list(dict.fromkeys(cmds.keyframe(query=True, selected=True, name=True) or []))
    if scope == 'selected' and not selected:
        raise ValueError('请先在曲线编辑器中选择关键帧。')
    # Explicit all ignores global key selection; auto retains the source precedence.
    if scope != 'all' and selected:
        return [(curve, [curve]) for curve in selected], True
    attrs = _channels(attributes)
    groups = []
    for node in resolve_nodes(nodes):
        if cmds.nodeType(node).startswith('animCurve'):
            curves = [node]
        else:
            args = dict(query=True, name=True, shape=True)
            if attrs:
                args['attribute'] = attrs
            curves = cmds.keyframe(node, **args) or []
            targets = [node + '.' + attr for attr in attrs if cmds.objExists(node + '.' + attr)] if attrs else [node] + (cmds.listRelatives(node, shapes=True, fullPath=True) or [])
            # keyframe -q -name omits locked destination channels in Maya 2025.
            for target in targets:
                curves.extend(_upstream_curves(target))
        groups.append((node, list(dict.fromkeys(curves))))
    if not any(curves for _, curves in groups):
        raise ValueError('所选对象和通道没有可编辑的动画曲线。')
    return groups, False


def _editable(curve, infinity_side=None):
    cmds = commands()
    reason = node_edit_reason(curve)
    if reason:
        raise ValueError(curve + '：' + reason)
    for attr in (('preInfinity', 'postInfinity') if infinity_side == 'both' else (infinity_side + 'Infinity',)) if infinity_side else ('ktv',):
        if cmds.getAttr(curve + '.' + attr, lock=True):
            raise ValueError(curve + '：动画曲线属性已锁定。')
    # Referenced controllers may have local animation. Respect their channel locks.
    for layer in cmds.ls(type='animLayer') or []:
        if cmds.getAttr(layer + '.lock') and curve in (cmds.animLayer(layer, query=True, animCurves=True) or []):
            raise ValueError(layer + '：曲线所属动画层已锁定。')
    for plug in cmds.listConnections(curve + '.output', source=False, destination=True, plugs=True, skipConversionNodes=True) or []:
        if cmds.getAttr(plug, lock=True):
            raise ValueError(plug + '：动画目标属性已锁定。')


def offset_keyframes(nodes=None, amount=1.0, change='time', mode='uniform', order='selection',
                     scope='auto', attributes=None, seed=0):
    """Offset full curves or selected keys; one stagger increment per ordered object."""
    cmds = commands()
    amount = float(amount)
    if not math.isfinite(amount):
        raise ValueError('偏移量必须是有限数值。')
    if change not in ('time', 'value') or mode not in ('uniform', 'stagger', 'random'):
        raise ValueError('偏移类型或分配方式无效。')
    if order not in ('selection', 'reverse', 'name', 'name_reverse', 'random'):
        raise ValueError('对象排序方式无效。')
    groups, selected = _groups(nodes, attributes, scope)
    rng = random.Random(int(seed))
    if order in ('name', 'name_reverse'):
        groups.sort(key=lambda pair: pair[0], reverse=order == 'name_reverse')
    elif order == 'reverse':
        groups.reverse()
    elif order == 'random':
        rng.shuffle(groups)
    plan = {}
    result = CurveResult()
    for number, (owner, curves) in enumerate(groups, 1):
        if mode == 'stagger':
            offset = amount * number
        elif mode == 'random':
            # Source draws [0, amount + sign); time edits truncate to whole frames.
            offset = rng.random() * (amount + (1 if amount > 0 else -1 if amount < 0 else 0))
            if change == 'time':
                offset = math.trunc(offset)
        else:
            offset = amount
        if not curves:
            result.skipped[owner] = '对象没有动画曲线；对象仍占用递增顺序。'
        for curve in curves:
            if curve in plan:
                if plan[curve]['offset'] != offset:
                    raise ValueError('多个对象共享同一曲线，但要求不同偏移量：' + curve)
                continue
            _editable(curve)
            if change == 'time' and cmds.nodeType(curve) not in TIME_CURVES:
                raise ValueError('驱动关键帧使用数值输入，不能按时间偏移：' + curve)
            indices = cmds.keyframe(curve, query=True, indexValue=True, selected=selected) or []
            times = cmds.keyframe(curve, query=True, timeChange=True) if cmds.nodeType(curve) in TIME_CURVES else cmds.keyframe(curve, query=True, floatChange=True)
            values = cmds.keyframe(curve, query=True, valueChange=True) or []
            if not indices or offset == 0:
                continue
            expected = list(times if change == 'time' else values)
            for index in indices:
                expected[index] += offset
            breakdown_times = cmds.keyframe(curve, query=True, breakdown=True) or []
            adjustable = {i for i,t in enumerate(times) if t in breakdown_times and i not in indices} if change == 'time' else set()
            if change == 'time':
                target = sorted(t for i,t in enumerate(expected) if i not in adjustable)
                if any(abs(a-b) < 1e-7 for a, b in zip(target, target[1:])):
                    raise ValueError('偏移后的关键帧与已有关键帧重合：' + curve)
            plan[curve] = dict(offset=offset, indices=indices, times=times, values=values, expected=expected, adjustable=adjustable)
    with atomic_undo_group('偏移动画关键帧', restore_selection=False):
        for curve, item in plan.items():
            args = dict(edit=True, relative=True, option='over', adjustBreakdown=True,
                        index=[(i, i) for i in item['indices']])
            args['timeChange' if change == 'time' else 'valueChange'] = item['offset']
            cmds.keyframe(curve, **args)
            actual = cmds.keyframe(curve, query=True, **{'timeChange' if change == 'time' else 'valueChange': True}) or []
            expected = sorted(item['expected']) if change == 'time' else item['expected']
            matches = len(actual) == len(expected)
            if item['adjustable']:
                actual_values = cmds.keyframe(curve, query=True, valueChange=True)
                for i,t in enumerate(item['expected']):
                    if i not in item['adjustable']:
                        matches = matches and any(math.isclose(a,t,abs_tol=1e-6) and math.isclose(v,item['values'][i],abs_tol=1e-6) for a,v in zip(actual,actual_values))
            else:
                matches = matches and all(math.isclose(a,b,abs_tol=1e-6,rel_tol=1e-8) for a,b in zip(actual,expected))
            if not matches:
                raise RuntimeError('Maya 未完成要求的关键帧偏移，工具已恢复本次修改：' + curve)
            result.changed.append(curve)
            result.offsets[curve] = item['offset']
    result.message = f'工具已偏移 {len(result.changed)} 条曲线。随机种子为 {seed}。'
    return result


def set_curve_infinity(nodes=None, side='both', mode='cycle', attributes=None, scope='all'):
    cmds = commands()
    if side not in ('pre', 'post', 'both') or mode not in INFINITY:
        raise ValueError('曲线延伸方向或方式无效。')
    groups, _ = _groups(nodes, attributes, scope)
    curves = list(dict.fromkeys(c for _, values in groups for c in values))
    attrs = ['preInfinity', 'postInfinity'] if side == 'both' else [side + 'Infinity']
    for curve in curves:
        _editable(curve, side)
        for attr in attrs:
            if not cmds.getAttr(curve + '.' + attr, settable=True):
                raise ValueError('曲线延伸属性无法修改：' + curve + '.' + attr)
    with atomic_undo_group('设置动画曲线延伸'):
        for curve in curves:
            for attr in attrs:
                cmds.setAttr(curve + '.' + attr, INFINITY[mode])
    return CurveResult(changed=curves, message=f'工具已设置 {len(curves)} 条曲线的延伸方式。')


def select_time_curves(nodes=None):
    cmds = commands()
    curves = sorted(cmds.ls(type=list(TIME_CURVES)) or [])
    with atomic_undo_group('选择全部时间动画曲线', restore_selection=False):
        cmds.select(curves, replace=True) if curves else cmds.select(clear=True)
    return CurveResult(changed=curves, message=f'工具已选择 {len(curves)} 条时间动画曲线。')


