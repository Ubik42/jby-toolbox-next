"""Procedural animation helpers from batch 020 (Animate8 MEL tools, tweenMachine, camera shaker).

Sources (read only, see docs/batches/020-animation-tools.md):
- 时间包裹工具.mel 41-77: animCurveTT driving the input of animCurveTL/TA/TU.
- 随机表达式动画工具.mel 12-343: noise() expressions with control attributes on the first object.
- 位移/缩放延迟表达式工具.mel 57-136 / 56-126: delayed getAttr -t expressions on per-follower groups.
- tweenMachine.py 102-192 (Justin S Barrett, no license text in file): key between neighbours.
- 摄像机抖动工具.mel 108-303 (Rob Skiena, all rights reserved): three-level shake rig.
All behaviour is rewritten for this project; no original code is copied.
"""
from dataclasses import dataclass, field
import random

from ..host.scene import commands, resolve_nodes, node_edit_reason, plug_edit_reason, atomic_undo_group

TIME_CURVES = ('animCurveTL', 'animCurveTA', 'animCurveTU')
AXES = 'xyz'


@dataclass
class AnimResult:
    changed: list = field(default_factory=list)
    created: list = field(default_factory=list)
    details: list = field(default_factory=list)
    skipped: dict = field(default_factory=dict)
    message: str = ''


def _short(node):
    """Shortest unique name, for expression text."""
    return commands().ls(node)[0]


def _uuid_path(uuid):
    return commands().ls(uuid, long=True)[0]


def _axes(text):
    axes = ''.join(dict.fromkeys(str(text or '').lower()))
    if not axes or any(a not in AXES for a in axes):
        raise ValueError('轴向需要是 x、y、z 的组合，例如 xyz 或 y。')
    return axes


def _add_double(node, name, default=0., keyable=True, **limits):
    cmds = commands()
    if not cmds.attributeQuery(name, node=node, exists=True):
        cmds.addAttr(node, longName=name, attributeType='double', defaultValue=default, keyable=keyable, **limits)
        if not keyable:
            cmds.setAttr(node+'.'+name, channelBox=True)


def _add_bool(node, name, default=True):
    cmds = commands()
    if not cmds.attributeQuery(name, node=node, exists=True):
        cmds.addAttr(node, longName=name, attributeType='bool', defaultValue=default, keyable=True)


# ---------------------------------------------------------------- time warp
def time_warp(scope='selected', start=None, end=None, nodes=None):
    """时间包裹工具.mel 43-74: one linear animCurveTT drives the input of every time curve."""
    cmds = commands()
    if scope not in ('selected', 'all'):
        raise ValueError('范围需要是 selected 或 all。')
    start = cmds.playbackOptions(q=True, minTime=True) if start is None else start
    end = cmds.playbackOptions(q=True, maxTime=True) if end is None else end
    if end <= start:
        raise ValueError('结束帧需要大于开始帧。')
    if scope == 'all':
        curves = cmds.ls(type=list(TIME_CURVES)) or []
    else:
        curves = []
        for node in resolve_nodes(nodes):
            curves += cmds.listConnections(node, source=True, destination=False, type='animCurve') or []
        curves = [c for c in dict.fromkeys(curves) if cmds.nodeType(c) in TIME_CURVES]
    if not curves:
        raise ValueError('没有找到可包裹的时间动画曲线。')
    for curve in curves:
        reason = node_edit_reason(curve, allow_referenced=True)
        if reason:
            raise ValueError(f'{curve}：{reason}')
        if cmds.listConnections(curve+'.input', source=True, destination=False):
            raise ValueError(f'{curve} 的时间输入已有连接（可能已被包裹或是驱动关键帧）。')
    result = AnimResult()
    with atomic_undo_group('时间包裹动画', restore_selection=False):
        warp = cmds.createNode('animCurveTT', name='timeWarp#')
        for t in (start, end):
            cmds.setKeyframe(warp, time=t, value=t, inTangentType='linear', outTangentType='linear')
        # 原版 0-100 区间外为常量，这里设为线性延伸，避免区间外动画停住。
        cmds.setInfinity(warp, preInfinite='linear', postInfinite='linear')
        locator = cmds.spaceLocator(name='timeWarpLoc#')[0]
        cmds.addAttr(locator, longName='warpedTime', attributeType='time', keyable=True)
        cmds.connectAttr(warp+'.output', locator+'.warpedTime')
        for curve in curves:
            cmds.connectAttr(warp+'.output', curve+'.input')
        cmds.select(warp)
        result.created = [warp, cmds.ls(locator, long=True)[0]]
        result.changed = curves
    result.details = [{'warp_curve': warp, 'curves': len(curves), 'range': (start, end)}]
    result.message = f'已用 {warp} 包裹 {len(curves)} 条动画曲线。在曲线编辑器中编辑 {warp} 的关键帧来拉伸或压缩时间。'
    return result


# ---------------------------------------------------------- noise expression
_NOISE_ATTRS = {'translate': ('trsFrequcy', 'trsAmplitude'), 'rotate': ('rotFrequcy', 'rotAmplitude'),
                'scale': ('sclFrequcy', 'sclAmplitude')}


def noise_expression(translate=True, rotate=False, scale=False, axes='xyz', minimum=0., maximum=.5, seed=0, nodes=None):
    """随机表达式动画工具.mel 26-341: per channel noise(time*freq*rF)*amp*rA, control attrs on first object.

    The original attribute names (trsFrequcy etc.) are kept so old scenes share the controls.
    """
    cmds = commands()
    channels = [c for c, on in (('translate', translate), ('rotate', rotate), ('scale', scale)) if on]
    if not channels:
        raise ValueError('至少选择一种通道：移动、旋转或缩放。')
    if minimum > maximum:
        raise ValueError('最小随机值不能大于最大随机值。')
    axes = _axes(axes)
    objects = resolve_nodes(nodes)
    for node in objects:
        if cmds.nodeType(node) not in ('transform', 'joint'):
            raise ValueError(f'{node} 不是变换节点。')
    control = objects[0]
    reason = node_edit_reason(control)
    if reason:
        raise ValueError(f'控制对象 {control}：{reason}')
    rng = random.Random(seed)
    result = AnimResult()
    plugs = []
    for node in objects:
        for channel in channels:
            for axis in axes:
                plug = node+'.'+channel[0]+axis
                reason = plug_edit_reason(plug) or (node_edit_reason(node) if node != control else None)
                if reason or cmds.listConnections(plug, source=True, destination=False):
                    result.skipped[plug] = reason or '属性已被其他节点控制。'
                else:
                    plugs.append((node, channel, plug))
    if not plugs:
        raise ValueError('所有目标属性都已锁定或已有输入连接。')
    with atomic_undo_group('创建随机表达式动画'):
        for channel in channels:
            frequency, amplitude = _NOISE_ATTRS[channel]
            _add_double(control, frequency, 1.)
            _add_double(control, amplitude, 1.)
            if channel == 'scale':
                _add_double(control, 'scl', 1.)
        c = _short(control)
        for index, (node, channel, plug) in enumerate(plugs):
            frequency, amplitude = _NOISE_ATTRS[channel]
            rf, ra = rng.uniform(minimum, maximum), rng.uniform(minimum, maximum)
            value = f'noise(time*{c}.{frequency}*{rf:.6f})*{c}.{amplitude}*{ra:.6f}'
            if channel == 'scale':   # 原文件 162-166 行：(noise*amp*rA + amp) * scl
                value = f'({value}+{c}.{amplitude})*{c}.scl'
            target = _short(node)+'.'+plug.rsplit('.', 1)[1]
            name = cmds.expression(string=f'{target} = {value};', alwaysEvaluate=True, unitConversion='all',
                                   name=c.rsplit('|', 1)[-1]+'_noise'+plug.rsplit('.', 1)[1]+'#')
            result.created.append(name)
            result.changed.append(plug)
    result.details = [{'control': control, 'expressions': len(result.created)}]
    result.message = f'已创建 {len(result.created)} 个随机表达式。在 {control} 上调节频率和振幅属性。'
    return result


# ---------------------------------------------------------- delay expression
_DELAY = {
    'translate': dict(attr='translate', short='t', delay='trsDelay', extra='extraTrs', switch='delayExpressionTrsOn',
                      suffix='TrsGrp', delay_default=0.),
    'scale': dict(attr='scale', short='s', delay='sclDelay', extra='extraScl', switch='sclDelayExpressionOn',
                  suffix='SclGrp', delay_default=1.),
}


def delay_expression(channel='translate', axes='x', minimum=1., maximum=1., seed=0, nodes=None):
    """位移/缩放延迟表达式工具: followers copy the driver channel from (time - delay*i) frames.

    Translate also uses the quadratic bias term delay*(i + i*i*bias) (位移延迟 98-104 行).
    Each follower gets a new parent group whose pivot sits on the follower (89-90 / 84-87 行);
    a condition node turns all expressions off through nodeState (81-83, 134 行).
    """
    cmds = commands()
    if channel not in _DELAY:
        raise ValueError('通道需要是 translate 或 scale。')
    if minimum > maximum:
        raise ValueError('最小随机值不能大于最大随机值。')
    spec = _DELAY[channel]
    axes = _axes(axes)
    objects = resolve_nodes(nodes)
    if len(objects) < 2:
        raise ValueError('请先选择驱动物体，再按顺序选择跟随物体（至少两个）。')
    for node in objects:
        if cmds.nodeType(node) not in ('transform', 'joint'):
            raise ValueError(f'{node} 不是变换节点。')
        reason = node_edit_reason(node)
        if reason:
            raise ValueError(f'{node}：{reason}')
    driver, followers = objects[0], objects[1:]
    if any(driver.startswith(f+'|') for f in followers):
        raise ValueError('驱动物体不能位于跟随物体的层级下面。')
    rng = random.Random(seed)
    ids = [cmds.ls(f, uuid=True)[0] for f in followers]
    result = AnimResult()
    with atomic_undo_group('创建延迟表达式动画'):
        _add_double(driver, spec['delay'], spec['delay_default'])
        if channel == 'translate':
            _add_double(driver, 'trsDelay_bias', -.005, keyable=False, minValue=-.05, maxValue=.05)
        _add_double(driver, spec['extra'], 0.)
        _add_bool(driver, spec['switch'])
        d = _short(driver)
        leaf = driver.rsplit('|', 1)[-1].replace(':', '_')
        condition = cmds.createNode('condition', name=leaf+'_'+channel+'DelaySwitch#', skipSelect=True)
        cmds.connectAttr(driver+'.'+spec['switch'], condition+'.firstTerm')
        cmds.setAttr(condition+'.secondTerm', 1)
        result.created.append(condition)
        for index, uuid in enumerate(ids, 1):
            follower = _uuid_path(uuid)
            pivot = cmds.xform(follower, q=True, ws=True, rotatePivot=True)
            group = cmds.group(follower, name=follower.rsplit('|', 1)[-1].split(':')[-1]+spec['suffix'])
            group = cmds.ls(group, long=True)[0]
            cmds.xform(group, ws=True, pivots=pivot)
            noise = rng.uniform(minimum, maximum)
            if channel == 'translate':
                offset = f'{d}.{spec["delay"]}*({index}+{index*index}*{d}.trsDelay_bias)'
            else:
                offset = f'{d}.{spec["delay"]}*{index}'
            g = _short(group)
            lines = [f'float $v[] = `getAttr -t (frame-{offset}) "{d}.{spec["attr"]}"`;']
            for axis in axes:
                i = AXES.index(axis)
                lines.append(f'{g}.{spec["short"]}{axis} = $v[{i}]*(1+{d}.{spec["extra"]}*{index})*{noise:.6f};')
            expression = cmds.expression(string='\n'.join(lines), alwaysEvaluate=True, unitConversion='all',
                                         name=leaf+'_delay_'+spec['short']+str(index))
            cmds.connectAttr(condition+'.outColorR', expression+'.nodeState', force=True)
            result.created += [group, expression]
            result.changed.append(_uuid_path(uuid))
    result.details = [{'driver': driver, 'followers': len(followers), 'channel': channel, 'axes': axes}]
    result.message = f'已为 {len(followers)} 个跟随物体创建{ {"translate": "位移", "scale": "缩放"}[channel] }延迟表达式。在 {driver} 上调节延迟属性。'
    return result


# ------------------------------------------------------------------- tween
def _channel_box_attributes():
    cmds = commands()
    if cmds.about(batch=True):
        return []
    return cmds.channelBox('mainChannelBox', q=True, selectedMainAttributes=True) or []


def tween_key(ratio=50., time=None, attributes=None, special_tick=False, nodes=None):
    """tweenMachine.py 102-192: key at the current time = previous + (next - previous) * ratio.

    Tangents follow the neighbour keys (149-170): in = previous out, out = next in; a fixed tangent
    on either side falls back to the global default; a stepped next key keeps step.
    """
    cmds = commands()
    if not -100. <= ratio <= 200.:
        raise ValueError('比例范围为 -100 到 200（0 = 前一关键帧，100 = 后一关键帧）。')
    bias = ratio/100.
    time = cmds.currentTime(q=True) if time is None else time
    objects = resolve_nodes(nodes)
    attributes = attributes or _channel_box_attributes()
    curves = []
    if attributes:
        for node in objects:
            for attr in attributes:
                if cmds.objExists(node+'.'+attr):
                    curves += cmds.keyframe(node+'.'+attr, q=True, name=True) or []
    else:
        curves = cmds.keyframe(objects, q=True, name=True) or []
    curves = [c for c in dict.fromkeys(curves) if cmds.nodeType(c).startswith('animCurveT')]
    if not curves:
        raise ValueError('所选对象没有时间动画曲线。')
    result = AnimResult()
    plans = []
    for curve in curves:
        reason = node_edit_reason(curve)
        if reason:
            result.skipped[curve] = reason
            continue
        times = cmds.keyframe(curve, q=True, timeChange=True) or []
        before = [t for t in times if t < time-1e-6]
        after = [t for t in times if t > time+1e-6]
        if not before or not after:
            result.skipped[curve] = '当前时间前后需要各有一个关键帧。'
            continue
        prev, nxt = before[-1], after[0]
        in_prev = cmds.keyTangent(curve, time=(prev, prev), q=True, inTangentType=True)[0]
        out_prev = cmds.keyTangent(curve, time=(prev, prev), q=True, outTangentType=True)[0]
        in_next = cmds.keyTangent(curve, time=(nxt, nxt), q=True, inTangentType=True)[0]
        out_next = cmds.keyTangent(curve, time=(nxt, nxt), q=True, outTangentType=True)[0]
        in_new, out_new = out_prev, in_next
        if 'fixed' in (in_prev, out_prev, in_next, out_next):
            in_new = cmds.keyTangent(q=True, g=True, inTangentType=True)[0]
            out_new = cmds.keyTangent(q=True, g=True, outTangentType=True)[0]
        elif out_next == 'step':
            out_new = 'step'
        if in_new in ('step', 'stepnext'):   # step 只能作为出切线（原文件 180 行）
            in_new = None
        v0 = cmds.keyframe(curve, time=(prev, prev), q=True, valueChange=True)[0]
        v1 = cmds.keyframe(curve, time=(nxt, nxt), q=True, valueChange=True)[0]
        plans.append((curve, v0+(v1-v0)*bias, in_new, out_new))
    if not plans:
        raise ValueError('没有可以插入中间帧的动画曲线：' + '；'.join(f'{k} {v}' for k, v in list(result.skipped.items())[:3]))
    with atomic_undo_group('按比例生成中间帧'):
        for curve, value, in_new, out_new in plans:
            cmds.setKeyframe(curve, time=time, value=value, outTangentType=out_new)
            if in_new:
                cmds.keyTangent(curve, time=(time, time), inTangentType=in_new)
            if special_tick:
                cmds.keyframe(curve, edit=True, time=(time, time), tickDrawSpecial=True)
            result.changed.append(curve)
            result.details.append({'curve': curve, 'time': time, 'value': value})
        cmds.currentTime(time)
    result.message = f'已在第 {time:g} 帧为 {len(plans)} 条曲线插入 {ratio:g}% 中间帧。'
    return result


# ------------------------------------------------------------- camera shake
_SHAKE_ATTRS = ('magnitude', 'seedRot', 'frequencyRot', 'amplitudeRot', 'seedTrans',
                'frequencyTransX', 'frequencyTransY', 'amplitudeTransX', 'amplitudeTransY')
_CAMERA_CHANNELS = ('tx', 'ty', 'tz', 'rx', 'ry', 'rz')


def camera_shake(camera='', connection='parent', animation='transfer', magnitude=1., frequency_rot=1.,
                 amplitude_rot=1., frequency_trans=1., amplitude_trans=1., seed=0, nodes=None):
    """摄像机抖动工具.mel 108-303: control > top > mid > low hierarchy; noise drives mid.

    Rig layout and channel set follow the original (129-150, 269-297). Names carry the camera
    name so several cameras can be rigged; the noise expression is an independent formula.
    """
    cmds = commands()
    if connection not in ('parent', 'constrain') or animation not in ('transfer', 'delete'):
        raise ValueError('连接方式需要是 parent/constrain，动画处理需要是 transfer/delete。')
    cam = resolve_nodes([camera] if str(camera or '').strip() else nodes)[0]
    shapes = cmds.listRelatives(cam, shapes=True, type='camera', fullPath=True) or []
    if cmds.nodeType(cam) == 'camera':
        shapes, cam = [cam], cmds.listRelatives(cam, parent=True, fullPath=True)[0]
    if not shapes:
        raise ValueError('请选择一个摄像机。')
    if cmds.getAttr(shapes[0]+'.orthographic'):
        raise ValueError('正交摄像机不能添加抖动。')
    reason = node_edit_reason(cam)
    if reason:
        raise ValueError(f'摄像机 {cam}：{reason}')
    curves = {}
    for attr in _CAMERA_CHANNELS:
        plug = cam+'.'+attr
        if cmds.getAttr(plug, lock=True):
            raise ValueError(f'{plug} 已锁定。')
        inputs = cmds.listConnections(plug, source=True, destination=False) or []
        if inputs:
            if cmds.nodeType(inputs[0]) not in TIME_CURVES or cmds.listConnections(inputs[0]+'.input', source=True, destination=False):
                raise ValueError(f'{plug} 已被非关键帧节点控制（例如约束或表达式）。')
            curves[attr] = inputs[0]
    uuid = cmds.ls(cam, uuid=True)[0]
    leaf = cam.rsplit('|', 1)[-1].replace(':', '_')
    result = AnimResult()
    with atomic_undo_group('创建摄像机抖动', restore_selection=False):
        con = cmds.spaceLocator(name=leaf+'_shakeCON')[0]
        top = cmds.spaceLocator(name=leaf+'_shakeTop')[0]
        mid = cmds.spaceLocator(name=leaf+'_shakeMid')[0]
        low = cmds.spaceLocator(name=leaf+'_shakeLow')[0]
        parent = cmds.listRelatives(cam, parent=True, fullPath=True)
        if parent:
            con = cmds.parent(con, parent[0], relative=True)[0]
        con = cmds.ls(con, long=True)[0]
        cmds.setAttr(con+'.rotateOrder', cmds.getAttr(cam+'.rotateOrder'))
        cmds.matchTransform(con, cam, position=True, rotation=True)
        top = cmds.parent(top, con, relative=True)[0]
        mid = cmds.parent(mid, top, relative=True)[0]
        low = cmds.parent(low, mid, relative=True)[0]
        top, mid, low = (cmds.ls(n, long=True)[0] for n in (top, mid, low))
        for node, attrs in ((top, 'sxsysz'), (mid, 'sxsysztz'), (low, 'sxsysz')):  # 原文件 137-146 行
            for i in range(0, len(attrs), 2):
                cmds.setAttr(node+'.'+attrs[i:i+2], lock=True, keyable=False, channelBox=False)
        for attr, curve in curves.items():
            cmds.disconnectAttr(curve+'.output', cam+'.'+attr)
            if animation == 'transfer':
                cmds.connectAttr(curve+'.output', con+'.'+attr)
            else:
                cmds.delete(curve)
        cam = _uuid_path(uuid)
        if connection == 'parent':
            cam = cmds.parent(cam, low)[0]
            cam = _uuid_path(uuid)
            for attr in _CAMERA_CHANNELS:
                cmds.setAttr(cam+'.'+attr, 0)
        else:
            cmds.parentConstraint(low, cam, maintainOffset=True)
        cmds.addAttr(con, longName='CameraShake', attributeType='enum', enumName='========:')
        cmds.setAttr(con+'.CameraShake', edit=True, keyable=True, lock=True)
        defaults = dict(magnitude=magnitude, seedRot=seed, frequencyRot=frequency_rot, amplitudeRot=amplitude_rot,
                        seedTrans=seed+17, frequencyTransX=frequency_trans, frequencyTransY=frequency_trans,
                        amplitudeTransX=amplitude_trans, amplitudeTransY=amplitude_trans)
        for name in _SHAKE_ATTRS:
            limit = 99999 if name.startswith('seed') else 500
            cmds.addAttr(con, longName=name, attributeType='double', minValue=-limit, maxValue=limit,
                         defaultValue=defaults[name], keyable=True)
        c, m = _short(con), _short(mid)
        text = '\n'.join([
            f'float $k = {c}.magnitude*0.05;',
            f'float $r = frame*{c}.frequencyRot*0.1+{c}.seedRot;',
            f'float $s = {c}.seedTrans;',
            f'{m}.rotateX = noise($r)*{c}.amplitudeRot*$k;',
            f'{m}.rotateY = noise($r+101.3)*{c}.amplitudeRot*$k;',
            f'{m}.rotateZ = noise($r+211.7)*{c}.amplitudeRot*$k;',
            f'{m}.translateX = noise(frame*{c}.frequencyTransX*0.1+$s+307.1)*{c}.amplitudeTransX*$k;',
            f'{m}.translateY = noise(frame*{c}.frequencyTransY*0.1+$s+401.9)*{c}.amplitudeTransY*$k;'])
        expression = cmds.expression(string=text, object=con, alwaysEvaluate=True, unitConversion='all',
                                     name=leaf+'_shakeExpr')
        cmds.select(con)
        result.created = [con, top, mid, low, expression]
        result.changed = [_uuid_path(uuid)]
    result.details = [{'camera': result.changed[0], 'control': con, 'connection': connection, 'animation': animation}]
    result.message = f'已为摄像机创建抖动绑定。在 {con} 上调节 magnitude、频率和振幅；magnitude 为 0 时关闭抖动。'
    return result
