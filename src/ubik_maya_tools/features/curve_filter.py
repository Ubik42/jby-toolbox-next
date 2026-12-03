"""Animation curve filters rebuilt from the CurveFilter UI and bytecode names.

Reference: JAY JMS, CurveFilter (Python 2 bytecode only in the package).
Names read statically from CurveFilterFunctions.pyc: twinner, scalekey (scaleKey with
valuePivot), smooth (average of neighbours), simplify_ (cmds.simplify) and butterworth
(filterCurve followed by auto tangents). No bytecode is executed or decompiled; the
algorithms below are independent definitions of those behaviours.
"""
from dataclasses import dataclass, field

from ..host.scene import commands, atomic_undo_group

MODES = ('dampen', 'butterworth', 'smooth', 'twinner', 'simplify')


@dataclass
class FilterResult:
    changed: list = field(default_factory=list)
    details: list = field(default_factory=list)
    skipped: dict = field(default_factory=dict)
    message: str = ''


def _targets(start, end):
    """Return {curve: [key times]} from Graph Editor key selection, else selected objects."""
    cmds = commands()
    curves = cmds.keyframe(query=True, selected=True, name=True) or []
    targets = {}
    if curves:
        for curve in dict.fromkeys(curves):
            times = cmds.keyframe(curve, query=True, selected=True, timeChange=True) or []
            targets[curve] = sorted(set(times))
        return targets, 'selected-keys'
    nodes = cmds.ls(selection=True, long=True, objectsOnly=True) or []
    if not nodes:
        raise ValueError('请在曲线编辑器选择关键帧，或选择带动画的对象。')
    for curve in cmds.keyframe(nodes, query=True, name=True) or []:
        times = cmds.keyframe(curve, query=True, timeChange=True) or []
        if start is not None:
            times = [t for t in times if t >= start-1e-6]
        if end is not None:
            times = [t for t in times if t <= end+1e-6]
        if times:
            targets[curve] = sorted(set(times))
    if not targets:
        raise ValueError('所选对象在指定范围内没有动画关键帧。')
    return targets, 'object-curves'


def _check_curve(curve):
    cmds = commands()
    if cmds.referenceQuery(curve, isNodeReferenced=True):
        raise ValueError('动画曲线来自引用文件：'+curve)
    if cmds.lockNode(curve, query=True, lock=True)[0]:
        raise ValueError('动画曲线已锁定：'+curve)


def _value(curve, time):
    return commands().keyframe(curve, query=True, time=(time, time), valueChange=True)[0]


def _neighbours(curve, time):
    cmds = commands()
    all_times = cmds.keyframe(curve, query=True, timeChange=True) or []
    before = [t for t in all_times if t < time-1e-6]
    after = [t for t in all_times if t > time+1e-6]
    return (before[-1] if before else None), (after[0] if after else None)


def _set(curve, time, value):
    commands().keyframe(curve, edit=True, time=(time, time), valueChange=value, absolute=True)


def filter_curves(mode='smooth', strength=50., start=None, end=None):
    """Apply one filter to selected keys (Graph Editor) or the selected objects' curves.

    strength: 0-100. dampen scales values toward the mean of the affected keys
    (100 = flat); smooth moves each key toward its neighbours' average; twinner places
    each key between its neighbour keys (0 = previous, 100 = next); simplify removes
    keys within a value tolerance of strength percent of the curve range;
    butterworth runs a low-pass filter whose cutoff falls as strength rises.
    """
    cmds = commands()
    if mode not in MODES:
        raise ValueError('过滤方式必须为 '+'、'.join(MODES)+' 之一。')
    if not -1 <= strength <= 100:
        raise ValueError('强度范围为 -1 到 100。')
    targets, scope = _targets(start, end)
    for curve in targets:
        _check_curve(curve)
    ratio = strength/100.
    result = FilterResult()
    with atomic_undo_group('过滤动画曲线'):
        for curve, times in targets.items():
            before = len(cmds.keyframe(curve, query=True, timeChange=True) or [])
            if mode == 'dampen':
                values = [_value(curve, t) for t in times]
                mean = sum(values)/len(values)
                for t, v in zip(times, values):
                    _set(curve, t, mean+(v-mean)*(1.-ratio))
            elif mode in ('smooth', 'twinner'):
                updates = []
                for t in times:
                    previous, following = _neighbours(curve, t)
                    if previous is None or following is None:
                        continue
                    p, n, v = _value(curve, previous), _value(curve, following), _value(curve, t)
                    target = (p+n)/2. if mode == 'smooth' else p+(n-p)*ratio
                    updates.append((t, v+(target-v)*ratio if mode == 'smooth' else target))
                for t, v in updates:
                    _set(curve, t, v)
            elif mode == 'simplify':
                if len(times) < 3:
                    continue
                values = [_value(curve, t) for t in times]
                tolerance = max(max(values)-min(values), 1e-6)*max(ratio, 0.)*.1
                cmds.simplify(curve, time=(times[0], times[-1]), timeTolerance=0.05,
                              valueTolerance=tolerance, floatTolerance=tolerance)
            else:
                if len(times) < 3:
                    continue
                cutoff = max(0.5, 30.*(1.-max(ratio, 0.)))
                cmds.filterCurve(curve, filter='butterworth', startTime=times[0], endTime=times[-1],
                                 cutoffFrequency=cutoff, samplingRate=24., keepKeysOnFrame=True)
                cmds.keyTangent(curve, time=(times[0], times[-1]), inTangentType='auto', outTangentType='auto')
            after = len(cmds.keyframe(curve, query=True, timeChange=True) or [])
            result.changed.append(curve)
            result.details.append({'curve': curve, 'keys_before': before, 'keys_after': after})
    result.message = f'已对 {len(result.changed)} 条动画曲线应用 {mode} 过滤（范围：{scope}）。'
    return result
