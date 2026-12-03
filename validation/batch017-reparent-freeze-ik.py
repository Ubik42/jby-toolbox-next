import json
import sys
from pathlib import Path

from maya import standalone
standalone.initialize(name='python')
from maya import cmds

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from ubik_maya_tools.features import reparent_proxy as tool

passed = []


def check(name, condition):
    assert condition, name
    passed.append(name)


def world(node, time):
    cmds.currentTime(time)
    return cmds.xform(node, query=True, worldSpace=True, matrix=True)


def close(a, b, tolerance=1e-3):
    return max(abs(x-y) for x, y in zip(a, b)) < tolerance


def fresh():
    cmds.file(new=True, force=True)
    cmds.undoInfo(state=True, infinity=True)
    cmds.playbackOptions(animationStartTime=1, animationEndTime=20)


# Freeze main: first control stays at the current pose, followers keep world motion.
fresh()
main = cmds.circle(name='main')[0]
follower = cmds.circle(name='follower')[0]
follower = cmds.parent(follower, main)[0]
for time, value in ((1, 0), (20, 10)):
    cmds.setKeyframe(main+'.translateX', time=time, value=value)
    cmds.setKeyframe(main+'.rotateY', time=time, value=value*3)
    cmds.setKeyframe(follower+'.translateY', time=time, value=value/2)
follower = cmds.ls(follower, long=True)[0]
baseline = {t: world(follower, t) for t in range(1, 21)}
cmds.currentTime(5)
main_pose = world(main, 5)
tool.freeze_main_control(nodes=[main, follower])
cmds.undo()
check('freeze-undo-restores-main-animation', cmds.getAttr(main+'.translateX', time=1) != cmds.getAttr(main+'.translateX', time=20))
cmds.redo()
check('freeze-main-static', all(close(world(main, t), main_pose) for t in (1, 10, 20)))
check('freeze-follower-world-kept', all(close(world(follower, t), m) for t, m in baseline.items()))
try:
    tool.freeze_main_control(nodes=[main])
except ValueError:
    check('freeze-needs-two-controls', True)

# Locator size follows the control shape.
fresh()
big = cmds.circle(name='big', radius=10)[0]
cmds.setKeyframe(big+'.translateX', time=1, value=0)
cmds.setKeyframe(big+'.translateX', time=20, value=5)
result = tool.create_reparent_proxy(nodes=[big])
shape = cmds.listRelatives(result.details[0]['proxy'], shapes=True, fullPath=True)[0]
check('locator-size-from-bbox', cmds.getAttr(shape+'.localScaleX') > 5)

# Three-control IK proxy on an FK arm.
fresh()
cmds.select(clear=True)
j0 = cmds.joint(position=(0, 10, 0), name='upper')
j1 = cmds.joint(position=(4, 10, -1), name='middle')
j2 = cmds.joint(position=(8, 10, 0), name='end')
cmds.joint(j0, edit=True, orientJoint='xyz', secondaryAxisOrient='yup', children=True, zeroScaleOrient=True)
for time, a, b in ((1, 0, -20), (10, 30, -60), (20, -10, -30)):
    cmds.setKeyframe(j0+'.rotateZ', time=time, value=a)
    cmds.setKeyframe(j1+'.rotateY', time=time, value=b)
    cmds.setKeyframe(j2+'.rotateX', time=time, value=a)
arm = [cmds.ls(n, long=True)[0] for n in (j0, j1, j2)]
base = {i: {t: world(arm[i], t) for t in range(1, 21)} for i in range(3)}
cmds.currentTime(1)
result = tool.create_ik_reparent_proxy(nodes=arm)
cmds.undo()
check('ik-undo-removes-rig', not cmds.ls('ubikReparentIKRig*') and bool(cmds.keyframe('upper', query=True, keyframeCount=True)))
cmds.redo()
arm = [cmds.ls(n, long=True)[0] for n in ('upper', 'middle', 'end')]
check('ik-end-matches', all(close(world(arm[2], t), m) for t, m in base[2].items()))
check('ik-middle-position-matches', all(close(world(arm[1], t)[12:15], m[12:15]) for t, m in base[1].items()))
end_locator = result.details[0]['end_locator']
cmds.setKeyframe(end_locator+'.translateY', time=10, value=cmds.getAttr(end_locator+'.translateY', time=10)+1)
moved = world(arm[2], 10)
check('ik-end-edit-drives-arm', abs(moved[13]-base[2][10][13]-1) < 1e-3)
cmds.currentTime(10)
edited = {i: {t: world(arm[i], t) for t in range(1, 21)} for i in range(3)}
tool.bake_delete_reparent_proxy(start=1, end=20, nodes=[arm[2]])
check('ik-bake-removes-rig', not cmds.ls('ubikReparentIKRig*') and not cmds.ls(type='ikHandle'))
check('ik-bake-keeps-edited-motion', all(close(world(arm[i], t), edited[i][t]) for i in range(3) for t in range(1, 21)))

fresh()
cmds.select(clear=True)
straight = [cmds.joint(position=(x, 0, 0), name='s%d' % x) for x in (0, 4, 8)]
try:
    tool.create_ik_reparent_proxy(start=1, end=2, nodes=[cmds.ls(n, long=True)[0] for n in straight])
except ValueError:
    check('ik-collinear-rejected-before-writes', not cmds.ls('ubikReparentIK*'))

report = ROOT/'reports/validation/batch017-reparent-freeze-ik.json'
report.write_text(json.dumps({'maya': cmds.about(version=True), 'passed': passed}, ensure_ascii=False, indent=1), encoding='utf-8')
print('PASSED', len(passed))
standalone.uninitialize()
