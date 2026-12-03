"""Batch 028: explosion shatter / Fire / rigid bodies, live texture relief, path growth flutter and live
timing, crane camera track and joint display."""
import json
import math
import sys
from pathlib import Path

from maya import standalone
standalone.initialize(name='python')
from maya import cmds

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from ubik_maya_tools.features import particle_effects as pe, motion_effects as me, camera_rig

passed = []


def check(name, condition):
    assert condition, name
    passed.append(name)


def rejects(label, func, *args, **kwargs):
    try:
        func(*args, **kwargs)
    except ValueError:
        passed.append(label)
        return
    raise AssertionError(label)


def play(*frames):
    cmds.undoInfo(stateWithoutFlush=False)
    for f in frames:
        cmds.currentTime(f)
    cmds.undoInfo(stateWithoutFlush=True)


def new():
    cmds.file(new=True, force=True)
    cmds.undoInfo(state=True, infinity=True)
    cmds.playbackOptions(minTime=0, maxTime=60)


# ---------------------------------------------------------------- explosion: shatter, rigid bodies, Fire, events
new()
ground = cmds.polyPlane(width=200, height=200, name='ground')[0]
cmds.move(0, -2, 0, ground)
cmds.select(ground)
res = pe.particle_explosion(name='boom', shatter=True, shards=4, rigid=True, fire=True, debris_smoke=True)
pieces = cmds.listRelatives('boom_shards1', children=True, type='transform') if cmds.objExists('boom_shards1') else []
check('explosion-shatter-pieces', len(pieces) >= 2 and cmds.ls('boom_shard', type='transform')
      and cmds.listRelatives('boom_shard', shapes=True, type='mesh'))
check('explosion-rigid-bodies', len(cmds.ls('boom_rigidBody*', type='rigidBody')) == len(pieces))
check('explosion-fire', cmds.objExists('boom_flameDebris') and cmds.objExists('boom_flame0')
      and cmds.getAttr('boom_flame0Shape.startFrame') == 20 and cmds.objExists('boom_flame_grp'))
check('explosion-event-attr', cmds.attributeQuery('event', node='boom_debrisShape', exists=True)
      and 'event > 0' in cmds.dynExpression('boom_debrisShape', query=True, runtimeAfterDynamics=True, string=True))
check('explosion-debris-smoke', cmds.attributeQuery('boom_debrisTrail_emRatePP', node='boom_debrisShape', exists=True))
start = cmds.xform(pieces[0], query=True, worldSpace=True, rotatePivot=True)
play(*range(0, 30))
moved = cmds.xform(pieces[0], query=True, worldSpace=True, rotatePivot=True)
check('explosion-rigid-moves', max(abs(a - b) for a, b in zip(start, moved)) > 1e-3)
check('explosion-fire-emits', cmds.getAttr('boom_flame0Shape.count') > 0)
play(0)
cmds.undo()
check('explosion-undo', not cmds.objExists('boom_ctrl') and not cmds.ls(type='rigidBody')
      and not cmds.objExists('boom_flame0'))
rejects('explosion-rigid-needs-shatter', pe.particle_explosion, name='boom', rigid=True, nodes=[])
rejects('explosion-shards-range', pe.particle_explosion, name='boom', shatter=True, shards=1, nodes=[])

# ---------------------------------------------------------------- texture relief: live objects and particles
new()
plane = cmds.polyPlane(width=10, height=10, name='reliefPlane')[0]
block = cmds.polyCube(name='block', width=.3, height=1, depth=.3)[0]
ramp = cmds.shadingNode('ramp', asTexture=True)
cmds.setAttr(ramp + '.colorEntryList[0].color', 0, 0, 0, type='double3')
cmds.setAttr(ramp + '.colorEntryList[1].color', 1, 1, 1, type='double3')
cmds.setAttr(ramp + '.colorEntryList[1].position', 1)
res = pe.particle_texture_relief(plane=plane, instance=block, texture=ramp, rows=4, columns=3, height=2, mode='both')
con = 'reliefPlane_reliefCon'
objs = [o for o in cmds.listRelatives('reliefPlane_reliefGrp', children=True, fullPath=True) if cmds.nodeType(o) == 'transform']
heights = sorted(cmds.getAttr(o + '.scaleY') for o in objs)
check('relief-live-heights', len(objs) == 12 and abs(heights[-1] - 2.1) < .05 and heights[0] < .2)
cmds.setAttr(con + '.multiH', 4)
check('relief-live-multiH', abs(max(cmds.getAttr(o + '.scaleY') for o in objs) - 4.1) < .05)
cmds.setAttr(con + '.cut', True)
check('relief-live-cut', any(not cmds.getAttr(o + '.visibility') for o in objs))
cmds.setAttr(con + '.cut', False)
instancer = cmds.ls('reliefPlane_reliefInstancer', type='instancer')
check('relief-particle-instancer', instancer and cmds.listConnections(instancer[0] + '.visibility', plugs=True)
      == [con + '.showInstance'] and cmds.getAttr('reliefPlane_reliefParticleShape.count') == 12)
play(1, 2, 3)
scales = cmds.getAttr('reliefPlane_reliefParticleShape.reliefScale')
check('relief-particle-scale', max(s[1] for s in scales) > 3.5 and min(s[1] for s in scales) < .5)
cmds.move(0, 3, 0, plane, relative=True)
play(4)
check('relief-follows-plane', abs(min(p[1] for p in cmds.getAttr('reliefPlane_reliefParticleShape.worldPosition')) - 3) < .05
      and abs(cmds.getAttr(objs[0] + '.worldMatrix[0]')[13] - 3) < .05)
play(1)
for _ in range(5):
    cmds.undo()
check('relief-live-undo', not cmds.objExists('reliefPlane_reliefRig') and cmds.getAttr(block + '.visibility'))
rejects('relief-bad-mode', pe.particle_texture_relief, plane=plane, instance=block, texture=ramp, mode='nope')

# ---------------------------------------------------------------- path growth: flutter and live timing
new()
c1 = cmds.curve(point=[(0, 0, 0), (0, 3, 0), (2, 6, 0), (4, 8, 0), (6, 9, 0), (8, 9, 1)], name='vine1')
mover = cmds.polySphere(radius=.3, name='bud')[0]
section = cmds.circle(normal=(0, 1, 0), radius=.2, name='section')[0]
res = me.path_growth(name='ivy', path_object=mover, profile=section, start=5, end=20, start_range=3, end_range=3,
                     live_timing=True, flutter=True, magnitude_min=20, magnitude_max=30, nodes=[c1])
check('growth-live-attrs', cmds.objExists('ivy_growTimeExp0') and cmds.attributeQuery('grow_seed', node='ivy_grp', exists=True)
      and not cmds.keyframe('ivy_motionPath0', query=True, keyframeCount=True))
check('growth-flutter-nodes', cmds.ls('ivy_soft0*', type='particle') and cmds.ls('ivy_spring0', type='transform')
      and cmds.ls('ivy_turbulence0', type='turbulenceField'))


def finish_frame():
    particle = cmds.ls('ivy_soft0*', type='particle')[0]
    for f in range(0, 41):
        play(f)
        cmds.getAttr(particle + '.position')        # the solver must be pulled every frame, as a viewport would
        if cmds.getAttr('ivy_motionPath0.uValue') > .999:
            return f
    return None


cmds.setAttr('ivy_grp.part_releaseDistance', 3)
done = finish_frame()
check('growth-live-timing', done is not None and 17 <= done <= 23)
cmds.setAttr('ivy_grp.grow_endCenter', 35)
cmds.setAttr('ivy_grp.grow_endRange', 0)
check('growth-live-retime', finish_frame() == 35)
shape = cmds.ls('ivy_soft0*', type='particle')[0]
goal_pp = cmds.getAttr(shape + '.goalPP')
check('growth-flutter-released', goal_pp and min(goal_pp) == 0)
cv = cmds.pointPosition('vine1.cv[3]', world=True)
goal_cv = cmds.pointPosition('ivy_goal0.cv[3]', world=True)
check('growth-flutter-drifts', max(abs(a - b) for a, b in zip(cv, goal_cv)) > 1e-3)
play(0)
for _ in range(4):
    cmds.undo()
check('growth-flutter-undo', not cmds.objExists('ivy_grp') and not cmds.ls(type='particle') and not cmds.ls(type='spring'))
rejects('growth-flutter-range', me.path_growth, path_object=mover, profile=section, flutter=True,
        magnitude_min=5, magnitude_max=3, nodes=[c1])

# ---------------------------------------------------------------- crane camera: track and joints
new()
res = camera_rig.crane_camera(name='crane', height=4, arm_length=8, track=True, track_length=20, track_arc=0,
                              joints=True)
pan_zero = 'crane_pan_zero'
cmds.setAttr('crane_main.trackPosition', 5)
check('crane-track-straight', abs(cmds.xform(pan_zero, query=True, worldSpace=True, translation=True)[0] - 5) < 1e-3)
cmds.setAttr('crane_main.trackArc', 180)
cmds.setAttr('crane_main.trackPosition', 10)
end = cmds.xform(pan_zero, query=True, worldSpace=True, translation=True)
radius = 20 / (2 * math.pi)
check('crane-track-circle-closes', abs(end[0]) < 1e-2 and abs(end[2] + 2 * radius) < 1e-2)
cmds.setAttr('crane_main.trackPosition', 5)
quarter = cmds.xform(pan_zero, query=True, worldSpace=True, translation=True)
yaw = cmds.xform(pan_zero, query=True, worldSpace=True, rotation=True)
check('crane-track-quarter', abs(quarter[0] - radius) < 1e-2 and abs(quarter[2] + radius) < 1e-2
      and abs(abs(yaw[1]) - 90) < .5)
joints = cmds.ls('crane_jnt*', type='joint')
tip = cmds.xform('crane_jntTip', query=True, worldSpace=True, translation=True)
head = cmds.xform('crane_tip', query=True, worldSpace=True, translation=True)
check('crane-joints-follow', len(joints) == 3 and max(abs(a - b) for a, b in zip(tip, head)) < 1e-3
      and cmds.listConnections('crane_jntRoot.overrideDisplayType', plugs=True) == ['crane_main.jointDisplay'])
for _ in range(5):
    cmds.undo()
check('crane-track-undo', not cmds.objExists('crane_rig') and not cmds.ls(type='pointOnSurfaceInfo'))
rejects('crane-track-length', camera_rig.crane_camera, name='crane2', track=True, track_length=0)

(ROOT/'reports/validation/batch028-effects-gaps.json').write_text(
    json.dumps({'maya': cmds.about(version=True), 'passed': passed}, ensure_ascii=False, indent=1), encoding='utf-8')
print('PASSED', len(passed))
standalone.uninitialize()
