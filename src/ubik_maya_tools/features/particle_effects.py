"""Particle effect builders and particle bakes (Animate8 / 老船 tools, independent rewrite).

Sources read (MEL, GBK, no license beyond "仅供学习研究和个人创作使用"); nothing executed:
- 粒子爆炸工具.mel L32-860, 粒子灯光工具.mel L46-197, 粒子轨迹生成曲线动画工具.mel L40-70,
  粒子龙卷风工具.mel L36-188, 物体发射粒子工具.mel L54-93, 粒子替换浮雕工具.mel L59-346,
  粒子替换烘焙工具.mel L68-449.
All builders create Maya 2025 legacy ``particle`` nodes (the node type the originals use);
readers and bakes accept both ``particle`` and ``nParticle`` shapes.
Batch 028: the explosion calls Maya's own solidShatter.mel and fireEffect.mel (both still shipped in
Maya 2025 scripts/others, undoable) and legacy ``rigidBody``; the texture relief gains live control modes.
"""
import random
from dataclasses import dataclass, field

from ..host.scene import atomic_undo_group, commands, node_edit_reason, resolve_nodes


@dataclass
class ParticleResult:
    changed: list = field(default_factory=list)
    details: list = field(default_factory=list)
    message: str = ''


# ---------------------------------------------------------------- shared helpers

def _particle_shape(node):
    cmds = commands()
    if cmds.nodeType(node) in ('particle', 'nParticle'):
        return node
    shapes = cmds.listRelatives(node, shapes=True, fullPath=True, type=('particle', 'nParticle')) or []
    if len(shapes) != 1:
        raise ValueError('请选择一个粒子物体：' + node)
    return shapes[0]


def _selected_particle(nodes):
    shapes = [_particle_shape(n) for n in resolve_nodes(nodes)]
    if len(shapes) != 1:
        raise ValueError('请只选择一个粒子物体。')
    return shapes[0]


def _sample(shape):
    """{particle id: world position} at the current time."""
    cmds = commands()
    if not cmds.getAttr(shape + '.count'):
        return {}
    ids = cmds.getAttr(shape + '.particleId') or []
    points = cmds.getAttr(shape + '.worldPosition') or []
    return {int(i): tuple(p) for i, p in zip(ids, points)}


def _range(start, end):
    cmds = commands()
    start = cmds.playbackOptions(query=True, minTime=True) if start is None else start
    end = cmds.playbackOptions(query=True, maxTime=True) if end is None else end
    if end < start:
        raise ValueError('结束帧应不小于开始帧。')
    return int(round(start)), int(round(end))


def _simulate(shape, start, end):
    """Step the solver frame by frame from its start frame; yield each frame inside [start, end]."""
    cmds = commands()
    first = start
    if cmds.attributeQuery('startFrame', node=shape, exists=True):
        first = min(start, int(cmds.getAttr(shape + '.startFrame')))
    old = cmds.currentTime(query=True)
    try:
        for frame in range(first, end + 1):
            cmds.currentTime(frame, edit=True)
            if frame >= start:
                yield frame
    finally:
        cmds.currentTime(old, edit=True)


def _field(kind, name, **flags):
    cmds = commands()
    cmds.select(clear=True)
    return getattr(cmds, kind)(name=':' + name, **flags)[0]


def _emitter(name, **flags):
    cmds = commands()
    cmds.select(clear=True)
    return cmds.emitter(name=':' + name, **flags)[-1]


def _particle(name):
    cmds = commands()
    cmds.select(clear=True)
    transform, shape = cmds.particle(name=':' + name)
    return transform, cmds.ls(shape, long=True)[0]


def _keys(plug, points, out_tangent='spline'):
    cmds = commands()
    for time, value in points:
        cmds.setKeyframe(plug, time=time, value=value, inTangentType='spline', outTangentType=out_tangent)


def _pp(shape, *names):
    cmds = commands()
    for name, kind in names:
        for suffix in ('', '0'):
            if not cmds.attributeQuery(name + suffix, node=shape, exists=True):
                cmds.addAttr(shape, longName=name + suffix, dataType=kind)


def _cloud_attrs(shape):
    """Render-type 8 (cloud) attributes the originals add with addAttr -is (e.g. L111-113)."""
    cmds = commands()
    cmds.setAttr(shape + '.particleRenderType', 8)
    for name, kind, value in (('betterIllumination', 'bool', 1), ('surfaceShading', 'float', 0),
                              ('threshold', 'float', 0)):
        if not cmds.attributeQuery(name, node=shape, exists=True):
            cmds.addAttr(shape, longName=name, attributeType=kind, defaultValue=value, internalSet=True)


def _ramp_map(shape, attr, entries, name, input_attr='ageNormalized'):
    """arrayMapper + ramp with explicit colour entries [(position, (r, g, b)), ...]."""
    cmds = commands()
    mapper = cmds.arrayMapper(target=shape, destAttr=attr, inputV=input_attr, type='ramp')[0]
    ramp = cmds.listConnections(mapper + '.computeNodeColor', source=True, destination=False)[0]
    for index in cmds.getAttr(ramp + '.colorEntryList', multiIndices=True) or []:
        cmds.removeMultiInstance('%s.colorEntryList[%d]' % (ramp, index), b=True)
    for index, (position, color) in enumerate(entries):
        cmds.setAttr('%s.colorEntryList[%d].position' % (ramp, index), position)
        cmds.setAttr('%s.colorEntryList[%d].color' % (ramp, index), *color, type='double3')
    return [cmds.rename(mapper, ':' + name + '_mapper'), cmds.rename(ramp, ':' + name + '_ramp')]


def _cloud_shader(shape, name, glow=False, blob=None):
    cmds = commands()
    shader = cmds.shadingNode('particleCloud', asShader=True, name=':' + name + 'M')
    group = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=':' + name + 'SG')
    cmds.connectAttr(shader + '.outColor', group + '.volumeShader')
    info = cmds.shadingNode('particleSamplerInfo', asUtility=True, name=':' + name + 'Info')
    cmds.connectAttr(info + '.outColor', shader + '.color')
    cmds.connectAttr(info + '.outTransparency', shader + '.transparency')
    if cmds.attributeQuery('incandescencePP', node=shape, exists=True):
        cmds.connectAttr(info + '.outIncandescence', shader + '.incandescence')
    if glow:
        cmds.connectAttr(info + '.userScalar1PP', shader + '.glowIntensity')
    for attr, value in (blob or {}).items():
        cmds.setAttr(shader + '.' + attr, *value) if isinstance(value, tuple) else cmds.setAttr(shader + '.' + attr, value)
    cmds.sets(cmds.listRelatives(shape, parent=True, fullPath=True)[0], edit=True, forceElement=group)
    return [shader, group, info]


def _check_name(name):
    if not name or not name.replace('_', '').isalnum() or name[0].isdigit():
        raise ValueError('名称只能包含字母、数字和下划线，且不能以数字开头：' + str(name))


# ---------------------------------------------------------------- explosion (粒子爆炸工具)

FIRE = [(0, (2, 2, 3)), (.12, (1, 1.1, 0)), (.2, (1.1, 0, 0)), (.4, (.1, 0, 0)), (1, (0, 0, 0))]       # L156-165
FIRE_INC = [(0, (1.1, 1.1, 1)), (.12, (2, 1.1, .512)), (.2, (1, .507, .2)), (.35, (.1, 0, 0)),
            (.7, (0, 0, 0)), (1, (.24, .12, .1))]                                                    # L208-220
CORE = [(0, (.6, 0, 0)), (.1, (2.1, 2.1, .9)), (.18, (1.1, 0, 0)), (.36, (.1, .1, 0)), (.63, (.1, .1, 0)),
        (.82, (1.9, 1.6, .9)), (1, (.6, 0, 0))]                                                      # L327-340
CORE_OPACITY = [(0, (.5,) * 3), (.1, (1,) * 3), (.59, (.66,) * 3), (1, (0,) * 3)]                       # L349-356
SMOKE_OPACITY = [(0, (0,) * 3), (.12, (.33,) * 3), (.65, (.66,) * 3), (1, (0,) * 3)]                   # L517-524


def _shatter(name, s, shards, seed):
    """solidShatter of a 3x3x3 cube with 5 subdivisions (L604-616). Maya 2025 still ships solidShatter.mel
    (scripts/others); its polyBoolOp cuts are undoable. Returns the shard group and its pieces."""
    from maya import mel
    cmds = commands()
    cube = cmds.polyCube(width=3 * s, height=3 * s, depth=3 * s, subdivisionsX=5, subdivisionsY=5, subdivisionsZ=5,
                         constructionHistory=False, name=':' + name + '_shatterSrc')[0]
    cmds.select(cube)
    group = mel.eval('solidShatter("%s_shards", %d, 1, 1, 0, 0.0, 1.0, %d, 3, "shapes", 0, 0)'
                     % (name, int(shards), int(seed) + 1))
    if not group:
        raise ValueError('solidShatter 碎裂失败。')
    group = cmds.ls(group[0], long=True)[0]
    pieces = cmds.listRelatives(group, children=True, fullPath=True, type='transform') or []
    if len(pieces) < 2:
        raise ValueError('solidShatter 没有生成碎块。')
    return group, pieces


def _fire(name, target, settings):
    """Maya legacy Fire effect (fireEffect.mel, still in Maya 2025) on a surface emitter, then the original
    startFrame / fireLifespan / fireSpeed / fireSpread values (L745-790). Returns the new top-level DAG nodes."""
    from maya import mel
    cmds = commands()
    before = set(cmds.ls(assemblies=True, long=True))
    cmds.select(target)
    shape = mel.eval('fireEffect("%s", "%s", "surface")' % (name, target))
    if not shape:
        raise ValueError('Fire 特效创建失败：' + target)
    for attr, value in settings:
        cmds.setAttr(shape + '.' + attr, value)
    return [n for n in cmds.ls(assemblies=True, long=True) if n not in before]


def particle_explosion(name='explosion', scale=1., debris=True, collide=True, shatter=False, shards=5, fire=False,
                       rigid=False, debris_smoke=False, seed=1, nodes=None):
    """Spark, fire, fireball, smoke and optional debris particle layers keyed for a 0-60 frame blast.

    Selected meshes or NURBS surfaces become collision objects (L36-46, L800-812).
    shatter: solidShatter pieces (one piece becomes the debris instance); rigid: legacy active rigid bodies with
    random impulses on the pieces; fire: legacy Fire effect on the pieces and the debris instance;
    debris_smoke: smoke trail emitted from each debris particle with a per-particle rate (L620-725)."""
    cmds = commands()
    _check_name(name)
    if cmds.objExists(name + '_ctrl'):
        raise ValueError('名称已被使用：' + name)
    if not 0 < scale <= 1000:
        raise ValueError('缩放应大于 0。')
    if shatter and not 2 <= shards <= 50:
        raise ValueError('碎块数量应为 2 到 50。')
    if rigid and not shatter:
        raise ValueError('刚体需要开启碎裂。')
    if fire and not (shatter or debris):
        raise ValueError('Fire 特效需要开启碎裂或碎块粒子。')
    if debris_smoke and not debris:
        raise ValueError('碎块烟尾需要开启碎块粒子。')
    selected = [] if not collide else cmds.ls(selection=True, long=True) if nodes is None else resolve_nodes(nodes) if nodes else []
    colliders = []
    for node in selected or []:
        shapes = cmds.listRelatives(node, shapes=True, fullPath=True, type=('mesh', 'nurbsSurface')) or []
        if not shapes:
            raise ValueError('碰撞物体应为多边形或 NURBS 曲面：' + node)
        reason = node_edit_reason(node, allow_referenced=True)
        if reason:
            raise ValueError(node + '：' + reason)
        colliders.append(node)
    result = ParticleResult()
    s = float(scale)
    with atomic_undo_group('Particle explosion'):
        ctrl = cmds.spaceLocator(name=':' + name + '_ctrl')[0]
        cmds.setAttr(ctrl + '.localScale', 10 * s, 10 * s, 10 * s)
        systems, groups = [], {}

        def layer(key, emitters, fields):
            transform, shape = _particle(name + '_' + key)
            t_uuid, s_uuid = cmds.ls(transform, uuid=True)[0], cmds.ls(shape, uuid=True)[0]
            for emitter in emitters:
                cmds.connectDynamic(transform, emitters=emitter)
            for item in fields:
                cmds.connectDynamic(transform, fields=item)
            group = cmds.group(emitters + [transform] + [f for f in fields if not cmds.listRelatives(f, parent=True)],
                               name=':' + name + '_' + key + '_grp')
            groups[key] = group
            transform, shape = (cmds.ls(u, long=True)[0] for u in (t_uuid, s_uuid))
            systems.append(shape)
            return transform, shape

        # Base sparks: three directional emitters with spread 0.8/0.9/1 (L47-104).
        base_em = [_emitter('%s_base_em%d' % (name, i), type='dir', rate=0, speed=100 * s, speedRandom=100 * s,
                            directionX=0, directionY=1, directionZ=0, spread=sp) for i, sp in enumerate((.8, .9, 1), 1)]
        for em, (peak, top, last) in zip(base_em, ((5, 160, 10), (10, 180, 17), (20, 200, 27))):
            _keys(em + '.rate', ((0, 0), (peak, top), (last, 0)))
        base_fields = [_field('gravity', name + '_base_gravity', magnitude=9.8 * s, dy=-1),
                       _field('turbulence', name + '_base_turbulence', magnitude=5 * s, frequency=1),
                       _field('drag', name + '_base_drag', magnitude=3)]
        base, base_shape = layer('base', base_em, base_fields)
        cmds.setAttr(base_shape + '.lifespanMode', 3)
        cmds.dynExpression(base_shape, runtimeAfterDynamics=True,
                           string='vector $v = velocity;\nif ($v.y < 0.2) lifespanPP = rand(0.001, 0.005);\nelse lifespanPP = 3.5;')
        # Fire trails emitted from the sparks (L106-248).
        cmds.select(clear=True)
        fire_from = cmds.emitter(base, type='omni', rate=24, speed=1.5, speedRandom=.6, name=':' + name + '_fireSource')[-1]
        fire, fire_shape = layer('fire', [], [])
        cmds.connectDynamic(fire, emitters=fire_from)
        _cloud_attrs(fire_shape)
        _pp(fire_shape, ('radiusPP', 'doubleArray'), ('opacityPP', 'doubleArray'), ('rgbPP', 'vectorArray'),
            ('incandescencePP', 'vectorArray'), ('userScalar1PP', 'doubleArray'))
        cmds.setAttr(fire_shape + '.lifespanMode', 3)
        cmds.dynExpression(fire_shape, creation=True, string='radiusPP = %g;\nlifespanPP = rand(0.4, 1.0);' % (.15 * s))
        cmds.dynExpression(fire_shape, runtimeAfterDynamics=True,
                           string='radiusPP = %g * linstep(0, 0.8, age / lifespanPP) + %g;' % (3 * s, .15 * s))
        _ramp_map(fire_shape, 'rgbPP', FIRE, name + '_fire_rgb')
        _ramp_map(fire_shape, 'opacityPP', [(0, (.5,) * 3), (1, (0,) * 3)], name + '_fire_opacity')
        _ramp_map(fire_shape, 'incandescencePP', FIRE_INC, name + '_fire_incand')
        _ramp_map(fire_shape, 'userScalar1PP', [(0, (1,) * 3), (.85, (0,) * 3)], name + '_fire_glow')
        _cloud_shader(fire_shape, name + '_fire', glow=True)
        # Fireball core: omni bursts of 1200 (L250-415).
        core_em = [_emitter('%s_core_em%d' % (name, i), type='omni', rate=0, speed=100 * s, speedRandom=sr * s)
                   for i, sr in enumerate((60, 70, 80), 1)]
        for em, (peak, last) in zip(core_em, ((3, 10), (10, 17), (20, 27))):
            _keys(em + '.rate', ((0, 0), (peak, 1200), (last, 0)), 'step')
        core_fields = [_field('gravity', name + '_core_gravity', magnitude=8 * s, dy=-1),
                       _field('turbulence', name + '_core_turbulence', magnitude=30 * s, frequency=5),
                       _field('drag', name + '_core_drag', magnitude=5)]
        core, core_shape = layer('core', core_em, core_fields)
        cmds.setAttr(core_shape + '.lifespanMode', 3)
        _cloud_attrs(core_shape)
        _pp(core_shape, ('radiusPP', 'doubleArray'), ('opacityPP', 'doubleArray'), ('rgbPP', 'vectorArray'),
            ('incandescencePP', 'vectorArray'), ('userScalar1PP', 'doubleArray'))
        cmds.dynExpression(core_shape, creation=True, string='lifespanPP = rand(1.2, 4.2);\nradiusPP = rand(%g, %g);\n'
                           'mass = rand(0.85, 1.15);' % (3 * s, 5 * s))
        _ramp_map(core_shape, 'rgbPP', CORE, name + '_core_rgb')
        _ramp_map(core_shape, 'opacityPP', CORE_OPACITY, name + '_core_opacity')
        _ramp_map(core_shape, 'incandescencePP', [(0, (.1, .1, 0)), (.175, (1, 1, 0)), (.345, (.59, 0, 0)),
                                                   (.49, (.4, 0, 0)), (1, (0, 0, 0))], name + '_core_incand')
        _ramp_map(core_shape, 'userScalar1PP', [(0, (0,) * 3), (.125, (1,) * 3), (.65, (0,) * 3)], name + '_core_glow')
        _cloud_shader(core_shape, name + '_core', glow=True)
        # Smoke column rising with keyed emitters and an air field (L417-553).
        smoke_em = [_emitter(name + '_smoke_em1', type='omni', rate=0, speed=180 * s, speedRandom=60 * s)] + \
                   [_emitter('%s_smoke_em%d' % (name, i), type='dir', rate=0, speed=100 * s, speedRandom=100 * s,
                             directionX=0, directionY=1, directionZ=0, spread=1) for i in (2, 3)]
        for em, rates, heights in zip(smoke_em, (((0, 0), (3, 120), (10, 24), (45, 90)),
                                                 ((0, 0), (10, 120), (17, 24), (50, 90)),
                                                 ((0, 0), (20, 120), (27, 24), (60, 90))),
                                      (((0, 0), (10, 26), (20, 0)), ((0, 0), (20, 0), (100, 24)),
                                       ((0, 0), (20, 0), (100, 28)))):
            _keys(em + '.rate', rates, 'step')
            _keys(em + '.translateY', [(t, v * s) for t, v in heights], 'step')
        smoke_gravity = _field('gravity', name + '_smoke_gravity', magnitude=0, dy=-1)
        _keys(smoke_gravity + '.magnitude', ((0, 0), (27, -36 * s)))
        smoke_air = _field('air', name + '_smoke_air', magnitude=120 * s, dx=1, dy=.5, dz=.5, speed=.5)
        smoke, smoke_shape = layer('smoke', smoke_em, [smoke_gravity, smoke_air])
        for item in core_fields:
            cmds.connectDynamic(smoke, fields=item)
        cmds.setAttr(smoke_shape + '.lifespanMode', 2)
        cmds.setAttr(smoke_shape + '.lifespan', 4)
        cmds.setAttr(smoke_shape + '.lifespanRandom', 2)
        _cloud_attrs(smoke_shape)
        _pp(smoke_shape, ('radiusPP', 'doubleArray'), ('opacityPP', 'doubleArray'), ('rgbPP', 'vectorArray'),
            ('rgbVPP', 'doubleArray'))
        cmds.dynExpression(smoke_shape, creation=True, string='rgbVPP = rand(0, 1);\nradiusPP = rand(%g, %g);' % (4.5 * s, 8.5 * s))
        _ramp_map(smoke_shape, 'rgbPP', [(0, (.1,) * 3), (1, (0,) * 3)], name + '_smoke_rgb', 'rgbVPP')
        _ramp_map(smoke_shape, 'opacityPP', SMOKE_OPACITY, name + '_smoke_opacity')
        _cloud_shader(smoke_shape, name + '_smoke', blob={'density': .072, 'roundness': .99, 'diffuseCoeff': .6,
                                                          'noise': .8, 'noiseFreq': .7, 'solidCoreSize': .4})
        pieces, shard_group = [], None
        if shatter:
            shard_group, pieces = _shatter(name, s, shards, seed)
        if debris:
            # Debris: spinning shard instances (L561-683).
            debris_em = [_emitter('%s_debris_em%d' % (name, i), type='dir', rate=0, speed=40 * s, speedRandom=30 * s,
                                  directionX=0, directionY=1, directionZ=0, spread=sp) for i, sp in enumerate((.8, .99, .9), 1)]
            for source, target in zip(base_em, debris_em):
                cmds.expression(string='%s.rate = %s.rate / 3;' % (target, source), name=':' + target + '_rateExp')
            debris_gravity = _field('gravity', name + '_debris_gravity', magnitude=6.2 * s, dy=-1)
            piece, debris_shape = layer('debris', debris_em, [debris_gravity])
            cmds.setAttr(debris_shape + '.lifespanMode', 2)
            cmds.setAttr(debris_shape + '.lifespan', 6.2)
            cmds.setAttr(debris_shape + '.lifespanRandom', 2.4)
            cmds.setAttr(debris_shape + '.conserve', .965)
            _pp(debris_shape, ('shardRotation', 'vectorArray'), ('shardScale', 'vectorArray'), ('shardSpin', 'vectorArray'))
            cmds.dynExpression(debris_shape, creation=True, string='shardScale = rand(0.02, 1.0);\n'
                               'shardRotation = rand(<<-180,-180,-180>>, <<180,180,180>>);\nmass = rand(0.8, 4);\n'
                               'shardSpin = rand(<<1,1,1>>, <<12,12,12>>);')
            cmds.dynExpression(debris_shape, runtimeAfterDynamics=True, string='shardRotation += shardSpin;')
            if pieces:     # L618-626: the second shard leaves the shatter group and becomes the instanced piece
                shard = cmds.rename(cmds.parent(pieces.pop(1), world=True)[0], ':' + name + '_shard')
                cmds.makeIdentity(shard, apply=True, translate=True, rotate=True, scale=True)
            else:
                shard = cmds.polyCube(width=3 * s, height=1.5 * s, depth=2 * s, constructionHistory=False,
                                      name=':' + name + '_shard')[0]
                cmds.setAttr(shard + '.visibility', False)
            instancer = cmds.particleInstancer(debris_shape, addObject=True, object=shard, rotation='shardRotation',
                                               scale='shardScale', name=':' + name + '_debris_instancer')
            shard_uuid = cmds.ls(shard, uuid=True)[0]
            cmds.parent(shard, instancer, groups['debris'])
            shard = cmds.ls(shard_uuid, long=True)[0]
            if debris_smoke:
                cmds.select(piece)
                trail_em = cmds.emitter(type='omni', rate=60, speed=.2 * s, speedRandom=.1 * s,
                                        name=':' + name + '_debrisTrail_em')[-1]
                cmds.addPP(trail_em, attribute='rate')          # per-particle rate <emitter>RatePP (L632)
                rate_pp = trail_em.split('|')[-1] + 'RatePP'
                trail, trail_shape = _particle(name + '_debrisTrail')
                cmds.connectDynamic(trail, emitters=trail_em)
                cmds.setAttr(trail_shape + '.lifespanMode', 3)
                _cloud_attrs(trail_shape)
                cmds.setAttr(trail_shape + '.threshold', .5)
                _pp(trail_shape, ('radiusPP', 'doubleArray'), ('opacityPP', 'doubleArray'), ('rgbPP', 'vectorArray'))
                cmds.dynExpression(trail_shape, creation=True, string='radiusPP = rand(%g, %g);\nlifespanPP = rand(0.4, 1.2);'
                                   % (.1 * s, .5 * s))
                cmds.dynExpression(trail_shape, runtimeAfterDynamics=True,
                                   string='radiusPP = %g * linstep(0, 0.72, age / lifespanPP) + %g;' % (1.2 * s, .1 * s))
                _ramp_map(trail_shape, 'rgbPP', [(0, (1.5, 1, .9)), (.12, (.55, .35, 0)), (.28, (.3, .28, .25)),
                                                 (1, (0, 0, 0))], name + '_debrisTrail_rgb')        # L680-690
                _ramp_map(trail_shape, 'opacityPP', [(0, (.65,) * 3), (1, (1,) * 3)], name + '_debrisTrail_opacity')
                _cloud_shader(trail_shape, name + '_debrisTrail', blob={'density': .01, 'diffuseCoeff': .6,
                                                                        'blobMap': (.48, .48, .48),
                                                                        'surfaceColor': (.5, .5, .5)})
                trail_uuid = cmds.ls(trail_shape, uuid=True)[0]
                cmds.parent(trail, groups['debris'])
                rate_lines = ('%s = 80;' % rate_pp, '%s = max(0, %s - 0.8);' % (rate_pp, rate_pp))
            else:
                rate_lines = ('', '')
            runtime = 'shardRotation += shardSpin;\n' + rate_lines[1]
            if colliders:   # L854-879: `event -die 0 -count 0` only exposes the per-particle collision count; an
                # `event` doubleArray attribute gets the same count without the non-undoable event command.
                _pp(debris_shape, ('event', 'doubleArray'))
                runtime = ('shardRotation += shardSpin;\nif (event > 0) {\n    shardSpin = <<0, 0, 0>>;\n'
                           + ('    %s = max(0, %s - 5);\n' % (rate_pp, rate_pp) if debris_smoke else '') + '}\n'
                           + ('else %s = 120;' % rate_pp if debris_smoke else ''))
            if debris_smoke or colliders:
                cmds.dynExpression(debris_shape, runtimeAfterDynamics=True, string=runtime)
            if debris_smoke:
                cmds.dynExpression(debris_shape, creation=True, string='shardScale = rand(0.02, 1.0);\n'
                                   'shardRotation = rand(<<-180,-180,-180>>, <<180,180,180>>);\nmass = rand(0.8, 4);\n'
                                   'shardSpin = rand(<<1,1,1>>, <<12,12,12>>);\n' + rate_lines[0])
        rng = random.Random(seed)
        if shatter:
            cmds.setAttr(shard_group + '.scale', 3, 3, 3)      # L742-744
            cmds.makeIdentity(shard_group, apply=True, translate=True, rotate=True, scale=True)
            piece_uuids = [cmds.ls(p, uuid=True)[0] for p in cmds.listRelatives(shard_group, children=True,
                                                                                    fullPath=True, type='transform')]
            if rigid:      # L765-771: active rigid bodies with random impulse, collisions off
                for index, uuid in enumerate(piece_uuids):
                    piece = cmds.ls(uuid, long=True)[0]
                    body = cmds.rigidBody(piece, active=True, mass=1, damping=1.5, staticFriction=.2,
                                          dynamicFriction=.2, bounciness=.01, initialVelocity=(0, 0, 0),
                                          impulse=(rng.uniform(-.41, .61) * s, 0, rng.uniform(-.21, .41) * s),
                                          impulsePosition=(rng.uniform(-3.5, 1.2) * s, 0, rng.uniform(-2.5, 4.3) * s),
                                          name=':%s_rigidBody%d' % (name, index))
                    cmds.setAttr(body + '.collisions', False)
            groups['shatter'] = shard_group
        if fire:
            flames = []
            settings = (('startFrame', 20), ('fireLifespan', 2.4), ('fireSpeed', 98), ('fireSpread', .24))
            if shatter:
                for index, uuid in enumerate(piece_uuids):
                    flames += _fire('%s_flame%d' % (name, index), cmds.ls(uuid, long=True)[0], settings)
            if debris:     # L773-787: the instanced piece burns with a larger flame
                flames += _fire(name + '_flameDebris', shard, settings + (
                    ('fireSpread', 1), ('flameStartRadius', 3 * s), ('flameEndRadius', s), ('fireLifespan', 3),
                    ('fireSpeed', 90)))
            fire_grp = cmds.group(empty=True, name=':' + name + '_flame_grp')
            if flames:
                cmds.parent(flames, fire_grp)
            groups['flame'] = fire_grp
        for item in colliders:     # L800-812; `event -die 0` is replaced by the `event` per-particle attribute above
            cmds.collision(item, resilience=1, friction=.01)
            for shape in systems:
                cmds.connectDynamic(cmds.listRelatives(shape, parent=True, fullPath=True)[0], collisions=item)
        for shape in systems + ([cmds.ls(trail_uuid, long=True)[0]] if debris and debris_smoke else []):
            cmds.setAttr(shape + '.startFrame', 0)
        uuids = [cmds.ls(cmds.listRelatives(s, parent=True, fullPath=True)[0], uuid=True)[0] for s in systems]
        root = cmds.group(list(groups.values()), name=':' + name + '_grp')
        cmds.parent(root, ctrl)
        result.changed = [cmds.ls(ctrl, long=True)[0]] + [cmds.ls(u, long=True)[0] for u in uuids]
        result.details = ['粒子层：' + ' '.join(groups)] + (['碰撞物体：' + ' '.join(colliders)] if colliders else [])
        if shatter:
            result.details.append('碎块：%d 块%s' % (len(piece_uuids), '，旧版刚体' if rigid else ''))
        if fire:
            result.details.append('Fire 特效：%d 组（第 20 帧开始）' % ((len(piece_uuids) if shatter else 0) + int(debris)))
        result.message = '已创建粒子爆炸 %s（0 帧开始，建议播放范围 0-240）。' % ctrl
    return result


# ---------------------------------------------------------------- particle lights (粒子灯光工具)

def particle_lights(count=100, red_min=.1, red_max=1., green_min=.1, green_max=1., blue_min=.1, blue_max=1.,
                    intensity_min=.5, intensity_max=1.5, intensity_scale=1., hold=False, start=None, end=None,
                    seed=1, nodes=None):
    """One point light per particle id, baked to the particle positions (L46-197).

    The original links lights through runtime expressions and bakes them in a second step; this entry
    simulates the range once and writes translate / visibility keys directly."""
    cmds = commands()
    shape = _selected_particle(nodes)
    if not 1 <= count <= 5000:
        raise ValueError('灯光数量应为 1 到 5000。')
    for low, high in ((red_min, red_max), (green_min, green_max), (blue_min, blue_max), (intensity_min, intensity_max)):
        if low > high or low < 0:
            raise ValueError('颜色和亮度的最小值应不大于最大值，且不小于 0。')
    start, end = _range(start, end)
    samples = {}
    for frame in _simulate(shape, start, end):
        samples[frame] = _sample(shape)
    ids = sorted({i for frame in samples.values() for i in frame})[:int(count)]
    if not ids:
        raise ValueError('指定帧范围内没有粒子。')
    rng = random.Random(seed)
    result = ParticleResult()
    with atomic_undo_group('Particle lights'):
        transform = cmds.listRelatives(shape, parent=True, fullPath=True)[0]
        group = cmds.group(empty=True, name=':' + transform.split('|')[-1] + '_lightGrp')
        for pid in ids:
            cmds.select(clear=True)
            light = cmds.pointLight(rgb=(rng.uniform(red_min, red_max), rng.uniform(green_min, green_max),
                                         rng.uniform(blue_min, blue_max)),
                                    intensity=rng.uniform(intensity_min, intensity_max) * intensity_scale)
            light = cmds.rename(cmds.listRelatives(light, parent=True)[0], '%s_light%d' % (transform.split('|')[-1], pid))
            light = cmds.parent(light, group)[0]
            cmds.addAttr(light, longName='particleId', attributeType='long', defaultValue=pid)
            last = None
            for frame in range(start, end + 1):
                point = samples[frame].get(pid)
                if point:
                    last = point
                    for axis, value in zip('XYZ', point):
                        cmds.setKeyframe(light, attribute='translate' + axis, time=frame, value=value)
                visible = bool(point) or (hold and last is not None)
                cmds.setKeyframe(light, attribute='visibility', time=frame, value=visible, outTangentType='step')
            result.changed.append(cmds.ls(light, long=True)[0])
        result.message = '已创建并烘焙 %d 盏粒子灯光（%d-%d 帧）。' % (len(ids), start, end)
    return result


# ---------------------------------------------------------------- trail curves (粒子轨迹生成曲线)

def particle_trail_curves(start=None, end=None, degree=3, step=1, nodes=None):
    """One NURBS curve per particle id through its positions over the frame range (L40-70)."""
    cmds = commands()
    shape = _selected_particle(nodes)
    if degree not in (1, 3) or step < 1:
        raise ValueError('曲线阶数应为 1 或 3，采样间隔应不小于 1。')
    start, end = _range(start, end)
    paths = {}
    for frame in _simulate(shape, start, end):
        if (frame - start) % int(step) == 0:
            for pid, point in _sample(shape).items():
                paths.setdefault(pid, []).append(point)
    paths = {k: v for k, v in paths.items() if len(v) >= 2}
    if not paths:
        raise ValueError('指定帧范围内没有可生成曲线的粒子轨迹。')
    result = ParticleResult()
    base = cmds.listRelatives(shape, parent=True)[0]
    with atomic_undo_group('Particle trail curves'):
        group = cmds.group(empty=True, name=':' + base + '_trailGrp')
        for pid, points in sorted(paths.items()):
            curve = cmds.curve(degree=degree if len(points) > 3 else 1, point=points, name=':%s_trail%d' % (base, pid))
            result.changed.append(cmds.ls(cmds.parent(curve, group)[0], long=True)[0])
        result.message = '已生成 %d 条粒子轨迹曲线。' % len(result.changed)
    return result


# ---------------------------------------------------------------- tornado (粒子龙卷风工具)

def particle_tornado(name='tornado', controls=5, rate=500, root_radius=.4, top_grow=2.5, spiral=.75, seed=1, nodes=None):
    """Guide curve with cluster controls; particles spiral up the curve with a widening radius (L36-188)."""
    cmds = commands()
    _check_name(name)
    if cmds.objExists(name + '_ctrl'):
        raise ValueError('名称已被使用，请换一个名称：' + name)
    if not 4 <= controls <= 50:
        raise ValueError('控制器数量应为 4 到 50（三阶曲线至少需要 4 个点）。')
    rng = random.Random(seed)
    result = ParticleResult()
    with atomic_undo_group('Particle tornado'):
        points = [(i * rng.uniform(-1, 3.5) * .6, i * 5, i * rng.uniform(1, 3) * .6) for i in range(int(controls))]
        curve = cmds.curve(degree=3, point=points, name=':' + name + '_guide')
        curve_shape = cmds.listRelatives(curve, shapes=True, fullPath=True)[0]
        cmds.setAttr(curve + '.overrideEnabled', 1)
        cmds.setAttr(curve + '.overrideDisplayType', 2)
        ctrl = cmds.circle(normal=(0, 1, 0), radius=controls * .5, constructionHistory=False, name=':' + name + '_ctrl')[0]
        ctrl_grp = cmds.group(ctrl, name=':' + name + '_ctrlGrp')
        for attr, value, low in (('rate', rate, 0), ('rootRadius', root_radius, .1), ('topGrow', top_grow, .1),
                                 ('spiralNumber', spiral, .1)):
            cmds.addAttr(ctrl, longName=attr, attributeType='double', keyable=True, minValue=low, defaultValue=value)
        for i in range(int(controls)):
            handle = cmds.cluster('%s.cv[%d]' % (curve_shape, i), name=':%s_cluster%d' % (name, i))[1]
            cmds.setAttr(handle + '.visibility', False)
            box = cmds.curve(degree=1, name=':%s_point%d_ctrl' % (name, i), point=[
                (.5, .5, .5), (.5, .5, -.5), (.5, -.5, -.5), (.5, -.5, .5), (.5, .5, .5), (-.5, .5, .5), (-.5, .5, -.5),
                (.5, .5, -.5), (.5, -.5, -.5), (-.5, -.5, -.5), (-.5, .5, -.5), (-.5, .5, .5), (-.5, -.5, .5),
                (-.5, -.5, -.5), (-.5, -.5, .5), (.5, -.5, .5)])
            cmds.scale(controls * .25, controls * .25, controls * .25, box)
            cmds.makeIdentity(box, apply=True, scale=True)
            cmds.setAttr(cmds.listRelatives(box, shapes=True, fullPath=True)[0] + '.overrideEnabled', 1)
            cmds.setAttr(cmds.listRelatives(box, shapes=True, fullPath=True)[0] + '.overrideColor', 13)
            offset = cmds.group(box, name=':%s_point%d_ctrlGrp' % (name, i))
            cmds.xform(offset, worldSpace=True, translation=cmds.xform(handle, query=True, worldSpace=True, rotatePivot=True))
            cmds.parent(handle, box)
            cmds.parent(offset, ctrl)
        emitter = _emitter(name + '_spray', type='omni', rate=rate, speed=0)
        dust, dust_shape = _particle(name + '_dust')
        cmds.connectDynamic(dust, emitters=emitter)
        cmds.connectAttr(ctrl + '.rate', emitter + '.rate')
        info = cmds.createNode('pointOnCurveInfo', name=':' + name + '_position')
        cmds.connectAttr(curve_shape + '.worldSpace[0]', info + '.inputCurve')
        cmds.setAttr(dust_shape + '.lifespanMode', 1)
        cmds.setAttr(dust_shape + '.lifespan', 7)
        cmds.setAttr(dust_shape + '.particleRenderType', 0)          # MultiPoint (L115-122)
        for attr, kind, value in (('multiCount', 'long', 35), ('multiRadius', 'float', .3), ('pointSize', 'long', 2)):
            cmds.addAttr(dust_shape, longName=attr, attributeType=kind, defaultValue=value, internalSet=True)
        max_u = cmds.getAttr(curve_shape + '.maxValue')
        expression = (
            'float $age = sin(1.57 * age / lifespan);\n'
            'setAttr %(info)s.parameter ($age * %(max)g);\n'
            'float $p[] = `getAttr %(info)s.position`;\n'
            'float $rad = %(ctrl)s.rootRadius + pow(age / %(ctrl)s.topGrow, 3.6);\n'
            'float $ang = age * 3.1 + (particleId + rand(0.5)) * %(ctrl)s.spiralNumber;\n'
            'position = <<$p[0] + $rad * sin($ang), $p[1], $p[2] + $rad * cos($ang)>>;'
        ) % {'info': info, 'max': max_u, 'ctrl': ctrl}                # L134-176
        cmds.dynExpression(dust_shape, runtimeAfterDynamics=True, string=expression)
        cmds.dynExpression(dust_shape, creation=True, string=expression)
        root = cmds.group([emitter, dust, curve, ctrl_grp], name=':' + name + '_grp')
        result.changed = [cmds.ls(root, long=True)[0], cmds.ls(ctrl, long=True)[0]]
        result.message = '已创建粒子龙卷风 %s，调整 %s 上的属性控制形态。' % (root, ctrl)
    return result


# ---------------------------------------------------------------- emission driven by speed (物体发射粒子工具)

def particle_speed_emission(rate=500, speed=1., random_speed=1., normal_speed=1., threshold=0., create_missing=True,
                            nodes=None):
    """Drive a point emitter's rate and speeds by the moving object's per-frame distance (L54-93)."""
    cmds = commands()
    targets = resolve_nodes(nodes)
    plan = []
    for node in targets:
        if cmds.nodeType(node) != 'transform':
            raise ValueError('请选择带动画的物体：' + node)
        emitters = cmds.listRelatives(node, children=True, fullPath=True, type='pointEmitter') or []
        if not emitters and not create_missing:
            raise ValueError('物体下没有粒子发射器：' + node)
        for item in emitters:
            reason = node_edit_reason(item)
            if reason:
                raise ValueError(item + '：' + reason)
        plan.append((node, emitters[0] if emitters else None))
    result = ParticleResult()
    with atomic_undo_group('Particle speed emission'):
        for node, emitter in plan:
            short = node.split('|')[-1]
            if emitter is None:
                cmds.select(node)
                emitter = cmds.emitter(type='omni', rate=0, name=':' + short + '_emitter')[-1]
                emitter = cmds.ls(emitter, long=True)[0]
                particle = _particle(short + '_particle')[0]
                cmds.connectDynamic(particle, emitters=emitter)
                result.details.append('新建发射器：' + emitter)
            targets = cmds.listConnections(emitter + '.output', destination=True, source=False) or []
            if not targets:
                raise ValueError('发射器没有连接粒子：' + emitter)
            particle = cmds.ls(targets[0], long=True)[0]
            if cmds.nodeType(particle) in ('particle', 'nParticle'):
                particle = cmds.listRelatives(particle, parent=True, fullPath=True)[0]
            for attr, kind, value in (('gtRate', 'long', rate), ('gtSpeed', 'double', speed),
                                      ('gtRandomSpeed', 'double', random_speed),
                                      ('gtNormalSpeed', 'double', normal_speed), ('gtThreshold', 'double', threshold)):
                if not cmds.attributeQuery(attr, node=particle, exists=True):
                    cmds.addAttr(particle, longName=attr, attributeType=kind, keyable=True, defaultValue=value)
                cmds.setAttr(particle + '.' + attr, value)
            em, pa = emitter.split('|')[-1], particle.split('|')[-1]
            expression = (
                'float $a[] = `getAttr -t (frame - 1) %(obj)s.worldMatrix[0]`;\n'
                'float $b[] = `getAttr -t (frame) %(obj)s.worldMatrix[0]`;\n'
                'float $d = sqrt(pow($a[12] - $b[12], 2) + pow($a[13] - $b[13], 2) + pow($a[14] - $b[14], 2));\n'
                'if ($d > %(pa)s.gtThreshold) %(em)s.rate = %(pa)s.gtRate * $d;\n'
                'else %(em)s.rate = 0;\n'
                '%(em)s.speed = %(pa)s.gtSpeed * $d;\n'
                '%(em)s.speedRandom = %(pa)s.gtRandomSpeed * $d;\n'
                '%(em)s.normalSpeed = %(pa)s.gtNormalSpeed * $d;'
            ) % {'obj': short, 'em': em, 'pa': pa}
            cmds.expression(string=expression, alwaysEvaluate=True, name=':' + short + '_speedEmitExp')
            result.changed.append(emitter)
        result.message = '已为 %d 个物体设置速度驱动发射。' % len(result.changed)
    return result


# ---------------------------------------------------------------- texture relief (粒子替换浮雕工具)

def _surface_grid(plane, rows, columns):
    """World points and normals on a rows x columns UV grid of a mesh or NURBS surface."""
    from maya.api import OpenMaya as om
    cmds = commands()
    shape = (cmds.listRelatives(plane, shapes=True, fullPath=True, noIntermediate=True, type=('mesh', 'nurbsSurface')) or [None])[0]
    if not shape:
        raise ValueError('目标平面应为多边形或 NURBS 曲面：' + plane)
    selection = om.MSelectionList()
    selection.add(shape)
    path = selection.getDagPath(0)
    grid = []
    for r in range(rows):
        for c in range(columns):
            u, v = c / max(columns - 1, 1), r / max(rows - 1, 1)
            if cmds.nodeType(shape) == 'mesh':
                fn = om.MFnMesh(path)
                try:
                    points = fn.getPointsAtUV(u, v, om.MSpace.kWorld)[1]
                except RuntimeError:
                    points = []
                if not len(points):
                    continue
                point = om.MPoint(points[0])     # copy: the MPointArray element dies with the array
                normal = fn.getClosestNormal(point, om.MSpace.kWorld)[0]
            else:
                fn = om.MFnNurbsSurface(path)
                (u0, u1), (v0, v1) = fn.knotDomainInU, fn.knotDomainInV
                pu, pv = u0 + u * (u1 - u0), v0 + v * (v1 - v0)
                point = fn.getPointAtParam(pu, pv, om.MSpace.kWorld)
                normal = fn.normal(pu, pv, om.MSpace.kWorld)
            grid.append((u, v, point, normal.normal()))
    if not grid:
        raise ValueError('目标平面没有可用的 UV。')
    return grid


RELIEF_MODES = ('bake', 'live', 'particles', 'both')


def _relief_control(plane, short, grid, height, cut, objects, particles):
    """Control circle with the original live attributes (L133-150): multiH, cut, showObj, showInstance,
    showParticle. It follows the plane with constraints instead of re-parenting the user's plane."""
    cmds = commands()
    box = cmds.exactWorldBoundingBox(plane)
    radius = max(box[3] - box[0], box[5] - box[2], .001) * .65
    con = cmds.circle(normal=(0, 1, 0), radius=radius, constructionHistory=False, name=':' + short + '_reliefCon')[0]
    shape = cmds.listRelatives(con, shapes=True, fullPath=True)[0]
    cmds.setAttr(shape + '.overrideEnabled', True)
    cmds.setAttr(shape + '.overrideColor', 22)
    cmds.xform(con, worldSpace=True, translation=((box[0] + box[3]) / 2, (box[1] + box[4]) / 2, (box[2] + box[5]) / 2))
    cmds.addAttr(con, longName='multiH', attributeType='double', defaultValue=height, keyable=True)
    cmds.addAttr(con, longName='cut', attributeType='bool', defaultValue=cut, keyable=True)
    if objects:
        cmds.addAttr(con, longName='showObj', attributeType='bool', defaultValue=True, keyable=True)
    if particles:
        cmds.addAttr(con, longName='showInstance', attributeType='bool', defaultValue=not objects, keyable=True)
        cmds.addAttr(con, longName='showParticle', attributeType='bool', defaultValue=False, keyable=True)
    con = cmds.ls(con, long=True)[0]
    cmds.parentConstraint(plane, con, maintainOffset=True)
    cmds.scaleConstraint(plane, con, maintainOffset=True)
    return con


def _relief_live_objects(plane, short, instance, grid, texture, con):
    """Instanced objects whose scaleY / visibility are driven live by one expression (L250-290).

    The original wrote one expression per object; one expression samples all UVs with a single
    colorAtPoint call and writes sy = brightness * multiH + 0.1 (0 where cut hides black), v = sy >= 0.01."""
    from maya.api import OpenMaya as om
    cmds = commands()
    group = cmds.group(empty=True, name=':' + short + '_reliefGrp')
    objects = []
    for index, (u, v, point, normal) in enumerate(grid):
        copy = cmds.parent(cmds.instance(instance, name=':%s_relief%d' % (short, index))[0], group)[0]
        rotation = om.MQuaternion(om.MVector(0, 1, 0), om.MVector(normal)).asEulerRotation()
        cmds.xform(copy, worldSpace=True, translation=(point.x, point.y, point.z),
                   rotation=[a * 57.29577951308232 for a in (rotation.x, rotation.y, rotation.z)])
        cmds.addAttr(copy, longName='reliefU', attributeType='double', defaultValue=u)
        cmds.addAttr(copy, longName='reliefV', attributeType='double', defaultValue=v)
        objects.append(copy.split('|')[-1])
    group = cmds.ls(group, long=True)[0]
    con_name = con.split('|')[-1]
    sample = ' '.join('-u %.6g -v %.6g' % (u, v) for u, v, _, _ in grid)
    lines = ['float $f = frame;',
             'float $c[] = `colorAtPoint -o RGB %s %s`;' % (sample, texture),
             'float $h = %s.multiH;' % con_name, 'int $cut = %s.cut;' % con_name, 'float $y;']
    for i, node in enumerate(objects):
        lines.append('$y = $c[%d] * $h + 0.1; if ($cut && $c[%d] <= 0) $y = 0; %s.scaleY = $y; %s.visibility = $y >= 0.01;'
                     % (i * 3, i * 3, node, node))
    cmds.expression(string='\n'.join(lines), alwaysEvaluate=True, name=':' + short + '_reliefExp')
    cmds.connectAttr(con + '.showObj', group + '.visibility')
    cmds.parentConstraint(plane, group, maintainOffset=True)
    cmds.scaleConstraint(plane, group, maintainOffset=True)
    return group


def _relief_particles(plane, short, instance, grid, texture, con):
    """Particle per grid point held on the plane by goalU / goalV (goal weight 1), instanced with a per-particle
    scale from colorAtPoint in creation and runtime expressions (L78-230). Instances keep their Y axis along the
    surface normal (reliefRotation) and scale Y like the object mode."""
    from maya.api import OpenMaya as om
    cmds = commands()
    cmds.select(clear=True)
    transform, shape = cmds.particle(position=[(p.x, p.y, p.z) for _, _, p, _ in grid], name=':' + short + '_reliefParticle')
    shape = cmds.ls(shape, long=True)[0]
    cmds.goal(shape, goal=plane, weight=1, useTransformAsGoal=False)
    rotations = []
    for _, _, _, normal in grid:
        r = om.MQuaternion(om.MVector(0, 1, 0), om.MVector(normal)).asEulerRotation()
        rotations.append(tuple(a * 57.29577951308232 for a in (r.x, r.y, r.z)))
    _pp(shape, ('goalU', 'doubleArray'), ('goalV', 'doubleArray'), ('reliefScale', 'vectorArray'),
        ('reliefRotation', 'vectorArray'))
    # Per-particle values are written to the current state and saved as the initial state; setting the
    # ``...0`` arrays directly is discarded when the solver resets (the original played frames and saved, L227-230).
    for index, (u, v, _, _) in enumerate(grid):
        cmds.particle(shape, edit=True, attribute='goalU', order=index, floatValue=u)
        cmds.particle(shape, edit=True, attribute='goalV', order=index, floatValue=v)
        cmds.particle(shape, edit=True, attribute='reliefRotation', order=index, vectorValue=rotations[index])
        cmds.particle(shape, edit=True, attribute='reliefScale', order=index, vectorValue=(1, .1, 1))
    cmds.saveInitialState(shape)
    con_name = con.split('|')[-1]
    expression = ('float $u = goalU;\nfloat $v = goalV;\n'
                  'float $c[] = `colorAtPoint -o RGB -u $u -v $v %(tex)s`;\n'
                  'if (%(con)s.cut == 0 || $c[0] > 0) reliefScale = <<1, $c[0] * %(con)s.multiH + 0.1, 1>>;\n'
                  'else reliefScale = <<0, 0, 0>>;') % {'tex': texture, 'con': con_name}       # L207-223
    cmds.dynExpression(shape, creation=True, string=expression)
    cmds.dynExpression(shape, runtimeAfterDynamics=True, string=expression)
    instancer = cmds.particleInstancer(shape, addObject=True, object=instance, cycle='None', levelOfDetail='Geometry',
                                       rotationUnits='Degrees', position='worldPosition', rotation='reliefRotation',
                                       scale='reliefScale', name=':' + short + '_reliefInstancer')
    cmds.connectAttr(con + '.showInstance', instancer + '.visibility')
    cmds.connectAttr(con + '.showParticle', transform + '.visibility')
    return [cmds.ls(transform, long=True)[0], cmds.ls(instancer, long=True)[0]]


def particle_texture_relief(plane='', instance='', texture='', rows=30, columns=30, height=1., cut=False,
                            sequence=False, start=None, end=None, mode='bake', nodes=None):
    """Grid of instanced objects on a plane whose Y scale follows texture brightness (L59-346).

    texture: an existing texture node name or an image path.
    mode: bake = scaleY / visibility keys over the frame range (one frame when start equals end);
    live = objects driven by an expression and the control attributes multiH / cut / showObj;
    particles = particle instancer mode with showInstance / showParticle; both = live objects and particles."""
    cmds = commands()
    if mode not in RELIEF_MODES:
        raise ValueError('浮雕模式无效：' + str(mode))
    plane, instance = (resolve_nodes([plane])[0] if plane else None), (resolve_nodes([instance])[0] if instance else None)
    if not plane or not instance:
        raise ValueError('请载入目标平面和替换物体。')
    if not 2 <= rows <= 200 or not 2 <= columns <= 200:
        raise ValueError('行列数应为 2 到 200。')
    if not texture:
        raise ValueError('请指定纹理节点或贴图文件。')
    import os
    is_file = not cmds.objExists(texture)
    if is_file and not os.path.isfile(texture):
        raise ValueError('纹理节点或贴图文件不存在：' + texture)
    if not is_file and not cmds.attributeQuery('outColor', node=texture, exists=True):
        raise ValueError('纹理节点没有 outColor：' + texture)
    start, end = _range(start, end)
    grid = _surface_grid(plane, int(rows), int(columns))
    result = ParticleResult()
    from maya.api import OpenMaya as om
    if mode != 'bake' and cmds.objExists(plane.split('|')[-1] + '_reliefCon'):
        raise ValueError('该平面已有浮雕控制器：' + plane.split('|')[-1] + '_reliefCon')
    with atomic_undo_group('Texture relief'):
        if is_file:     # L93-118: file node with place2dTexture, frame extension for sequences
            node = cmds.shadingNode('file', asTexture=True, name=':' + plane.split('|')[-1] + '_reliefTex')
            place = cmds.shadingNode('place2dTexture', asUtility=True)
            cmds.connectAttr(place + '.outUV', node + '.uv')
            cmds.connectAttr(place + '.outUvFilterSize', node + '.uvFilterSize')
            cmds.setAttr(node + '.fileTextureName', texture, type='string')
            if sequence:
                cmds.setAttr(node + '.useFrameExtension', True)
                cmds.expression(string='%s.frameExtension = frame;' % node, name=':' + node + '_frameExp')
            texture = node
            result.details.append('纹理节点：' + node)
        short = plane.split('|')[-1]
        if mode != 'bake':
            objects, particles = mode in ('live', 'both'), mode in ('particles', 'both')
            con = _relief_control(plane, short, grid, height, cut, objects, particles)
            root = cmds.group(empty=True, name=':' + short + '_reliefRig')
            members = [con]
            if objects:
                members.append(_relief_live_objects(plane, short, instance, grid, texture, con))
            if particles:
                members += _relief_particles(plane, short, instance, grid, texture, con)
            cmds.parent(members, root)
            cmds.setAttr(instance + '.visibility', False)
            result.changed = [cmds.ls(root, long=True)[0]]
            result.message = '已创建实时浮雕（%d 个网格点），在 %s 上调整 multiH / cut 等属性。' % (len(grid), con.split('|')[-1])
            return result
        group = cmds.group(empty=True, name=':' + short + '_reliefGrp')
        objects = []
        for index, (u, v, point, normal) in enumerate(grid):
            copy = cmds.instance(instance, name=':%s_relief%d' % (short, index))[0]
            copy = cmds.parent(copy, group)[0]
            rotation = om.MQuaternion(om.MVector(0, 1, 0), om.MVector(normal)).asEulerRotation()
            cmds.xform(copy, worldSpace=True, translation=(point.x, point.y, point.z),
                       rotation=[a * 57.29577951308232 for a in (rotation.x, rotation.y, rotation.z)])
            cmds.addAttr(copy, longName='reliefU', attributeType='double', defaultValue=u)
            cmds.addAttr(copy, longName='reliefV', attributeType='double', defaultValue=v)
            objects.append(cmds.ls(copy, long=True)[0])
        us, vs = [g[0] for g in grid], [g[1] for g in grid]
        old = cmds.currentTime(query=True)
        try:
            for frame in range(start, end + 1):
                cmds.currentTime(frame, edit=True)
                colors = cmds.colorAtPoint(texture, output='RGB', u=us, v=vs)
                for i, node in enumerate(objects):
                    value = colors[i * 3]
                    hidden = cut and value <= 0
                    scale_y = 0 if hidden else value * height + .1          # L282-287
                    if start == end:
                        cmds.setAttr(node + '.scaleY', scale_y)
                        cmds.setAttr(node + '.visibility', scale_y >= .01)
                    else:
                        cmds.setKeyframe(node, attribute='scaleY', time=frame, value=scale_y)
                        cmds.setKeyframe(node, attribute='visibility', time=frame, value=scale_y >= .01,
                                         outTangentType='step')
        finally:
            cmds.currentTime(old, edit=True)
        cmds.setAttr(instance + '.visibility', False)
        result.changed = [cmds.ls(group, long=True)[0]]
        result.message = '已创建 %d 个浮雕物体（%d-%d 帧）。' % (len(objects), start, end)
    return result


# ---------------------------------------------------------------- bake instancer (粒子替换烘焙工具)

def _instancer_for(node):
    cmds = commands()
    if cmds.nodeType(node) == 'instancer':
        instancer = node
        shape = (cmds.listConnections(instancer + '.inputPoints', source=True, destination=False, shapes=True) or [None])[0]
        if not shape:
            raise ValueError('粒子替换节点没有连接粒子：' + node)
        return instancer, _particle_shape(cmds.ls(shape, long=True)[0])
    shape = _particle_shape(node)
    instancers = cmds.listConnections(shape + '.instanceData', destination=True, source=False, type='instancer') or []
    if len(instancers) != 1:
        raise ValueError('粒子应连接恰好一个粒子替换节点：' + node)
    return cmds.ls(instancers[0], long=True)[0], shape


def particle_bake_instances(mode='timeline', start=None, end=None, nodes=None):
    """Duplicate each instanced object per particle id and key its world transform and visibility (L68-449)."""
    import maya.OpenMaya as om1
    import maya.OpenMayaFX as fx
    cmds = commands()
    targets = resolve_nodes(nodes)
    if len(targets) != 1:
        raise ValueError('请选择一个粒子物体或粒子替换节点。')
    instancer, shape = _instancer_for(targets[0])
    if mode == 'current':
        start = end = int(round(cmds.currentTime(query=True)))
    elif mode == 'timeline':
        start, end = _range(None, None)
    elif mode == 'range':
        start, end = _range(start, end)
    else:
        raise ValueError('烘焙方式无效。')
    selection = om1.MSelectionList()
    selection.add(instancer)
    path = om1.MDagPath()
    selection.getDagPath(0, path)
    frames = {}
    for frame in _simulate(shape, start, end):
        fn = fx.MFnInstancer(path)
        ids = cmds.getAttr(shape + '.particleId') or [] if cmds.getAttr(shape + '.count') else []
        data = {}
        for index, pid in enumerate(ids[:fn.particleCount()]):
            paths, matrix = om1.MDagPathArray(), om1.MMatrix()
            fn.instancesForParticle(index, paths, matrix)
            if paths.length():
                full = paths[0].inclusiveMatrix() * matrix * path.inclusiveMatrix()
                data[int(pid)] = (paths[0].fullPathName(), [full(r, c) for r in range(4) for c in range(4)])
        frames[frame] = data
    if not any(frames.values()):
        raise ValueError('指定帧范围内没有粒子替换实例。')
    result = ParticleResult()
    short = cmds.listRelatives(shape, parent=True)[0]
    with atomic_undo_group('Bake particle instances'):
        group = cmds.group(empty=True, name=':' + short + '_baked')
        copies = {}
        for frame in range(start, end + 1):
            for pid, (source, matrix) in frames[frame].items():
                if pid not in copies:
                    source_transform = source if cmds.nodeType(source) == 'transform' else cmds.listRelatives(source, parent=True, fullPath=True)[0]
                    copy = cmds.duplicate(source_transform, name=':%s_geo%d' % (short, pid))[0]
                    copy = cmds.ls(cmds.parent(copy, group)[0], long=True)[0]
                    cmds.setAttr(copy + '.visibility', True)
                    copies[pid] = copy
                    if frame > start:
                        cmds.setKeyframe(copy, attribute='visibility', time=frame - 1, value=0, outTangentType='step')
                copy = copies[pid]
                cmds.xform(copy, worldSpace=True, matrix=matrix)
                cmds.setKeyframe(copy, attribute=('translate', 'rotate', 'scale'), time=frame)
                cmds.setKeyframe(copy, attribute='visibility', time=frame, value=1, outTangentType='step')
            for pid, copy in copies.items():      # dead particles are hidden instead of frozen in place
                if pid not in frames[frame]:
                    cmds.setKeyframe(copy, attribute='visibility', time=frame, value=0, outTangentType='step')
        result.changed = [cmds.ls(group, long=True)[0]] + list(copies.values())
        result.message = '已烘焙 %d 个粒子替换物体（%d-%d 帧）。' % (len(copies), start, end)
    return result
