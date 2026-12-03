import json
import sys
from pathlib import Path

from maya import standalone
standalone.initialize(name='python')
from maya import cmds

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from ubik_maya_tools.features import space_switch as tool

passed = []

def check(name, condition):
    assert condition, name
    passed.append(name)

def world(node, time):
    cmds.currentTime(time)
    return cmds.xform(node, query=True, worldSpace=True, matrix=True)

def matches(left, right):
    return max(abs(a-b) for a, b in zip(left, right)) < 1e-4

cmds.file(new=True, force=True)
cmds.undoInfo(state=True, infinity=True)
cmds.playbackOptions(animationStartTime=1, animationEndTime=20)
control = cmds.createNode('transform', name='control')
driver = cmds.createNode('transform', name='driver')
cmds.setKeyframe(driver+'.translateX', time=1, value=0)
cmds.setKeyframe(driver+'.translateX', time=20, value=10)
cmds.currentTime(5)
tool.switch_parent_space(target=driver, nodes=[control])
control = cmds.ls('control', long=True)[0]
samples = {time: world(control, time) for time in range(1, 21)}
cmds.currentTime(10)
result = tool.destroy_parent_space(mode='bake', start=1, end=20, nodes=[control])
control = cmds.ls('control', long=True)[0]
check('curve-cleanup-restores-current-time', cmds.currentTime(query=True) == 10)
check('constant-bake-curves-pruned', result.details[0]['removed_redundant_keys'] > 0)
check('constant-channels-have-one-key', all(len(cmds.keyframe(control+'.'+attr, query=True, timeChange=True) or []) == 1 for attr in ('translateY', 'translateZ', 'rotateX', 'rotateY', 'rotateZ')))
check('moving-channel-keeps-samples', len(cmds.keyframe(control+'.translateX', query=True, timeChange=True) or []) > 1)
cmds.undo()
control = cmds.ls('control', long=True)[0]
check('curve-cleanup-undo-restores-constraint', tool._control_nodes(control) is not None)
cmds.redo()
control = cmds.ls('control', long=True)[0]
check('curve-cleanup-redo-restores-pruned-curves', tool._control_nodes(control) is None and len(cmds.keyframe(control+'.translateY', query=True, timeChange=True) or []) == 1)
check('curve-cleanup-preserves-world-samples', all(matches(world(control, time), matrix) for time, matrix in samples.items()))
scene = ROOT / 'local/space-curve-cleanup.ma'
cmds.file(rename=str(scene))
cmds.file(save=True, type='mayaAscii', force=True)
cmds.file(new=True, force=True)
cmds.file(str(scene), open=True, force=True)
control = cmds.ls('control', long=True)[0]
check('curve-cleanup-survives-save-reopen', len(cmds.keyframe(control+'.translateY', query=True, timeChange=True) or []) == 1 and all(matches(world(control, time), matrix) for time, matrix in samples.items()))

cmds.file(new=True, force=True)
cmds.playbackOptions(animationStartTime=1, animationEndTime=20)
control = cmds.createNode('transform', name='holdControl')
driver = cmds.createNode('transform', name='holdDriver')
for time, value in ((1, 0), (8, 5), (14, 5), (20, 10)):
    cmds.setKeyframe(driver+'.translateX', time=time, value=value)
cmds.keyTangent(driver, inTangentType='linear', outTangentType='linear')
cmds.currentTime(1)
tool.switch_parent_space(target=driver, nodes=[control])
control = cmds.ls('holdControl', long=True)[0]
samples = {time: world(control, time) for time in range(1, 21)}
tool.destroy_parent_space(mode='bake', start=1, end=20, nodes=[control])
control = cmds.ls('holdControl', long=True)[0]
held = [t for t in cmds.keyframe(control+'.translateX', query=True, timeChange=True) if 8 < t < 14]
check('hold-interior-keys-removed', not held)
check('hold-cleanup-preserves-world-samples', all(matches(world(control, time), matrix) for time, matrix in samples.items()))

report = {'status': 'passed', 'passed': passed, 'host': 'Maya2025-standalone', 'legacy_executed': False}
(ROOT / 'reports/validation/batch017-space-curve-cleanup.json').write_text(
    json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(json.dumps(report, ensure_ascii=False))
