import json
import sys
from pathlib import Path

from maya import standalone
standalone.initialize(name='python')
from maya import cmds

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from ubik_maya_tools.features import curve_filter as tool

passed = []


def check(name, condition):
    assert condition, name
    passed.append(name)


def scene():
    cmds.file(new=True, force=True)
    cmds.undoInfo(state=True, infinity=True)
    node = cmds.createNode('transform', name='ball')
    for time, value in ((1, 0), (5, 10), (10, 2), (15, 12), (20, 0)):
        cmds.setKeyframe(node+'.translateY', time=time, value=value)
    for time in range(1, 21):
        cmds.setKeyframe(node+'.translateX', time=time, value=(time % 3)*.01+time)
    cmds.select(node)
    return node


def values(plug):
    return cmds.keyframe(plug, query=True, valueChange=True)


node = scene()
original = values(node+'.translateY')
tool.filter_curves(mode='dampen', strength=100)
check('dampen-100-flattens-to-mean', max(values(node+'.translateY'))-min(values(node+'.translateY')) < 1e-6)
cmds.undo()
check('dampen-undo-restores', values(node+'.translateY') == original)

cmds.selectKey(clear=True)
cmds.selectKey(node+'.translateY', time=(10, 10), add=True)
tool.filter_curves(mode='twinner', strength=50)
check('twinner-selected-key-between-neighbours', abs(values(node+'.translateY')[2]-11) < 1e-6)
check('twinner-other-keys-untouched', values(node+'.translateY')[1] == 10)
cmds.undo()

cmds.selectKey(clear=True)
tool.filter_curves(mode='smooth', strength=100)
check('smooth-moves-key-to-neighbour-average', abs(values(node+'.translateY')[1]-1) < 1e-6)
cmds.undo()

before = len(values(node+'.translateX'))
tool.filter_curves(mode='simplify', strength=100)
check('simplify-removes-keys', len(values(node+'.translateX')) < before)
cmds.undo()
check('simplify-undo-restores-keys', len(values(node+'.translateX')) == before)

tool.filter_curves(mode='butterworth', strength=80)
check('butterworth-runs-and-keeps-curves', len(values(node+'.translateY')) >= 2)

cmds.selectKey(node, clear=True)
cmds.select(clear=True)
try:
    tool.filter_curves(mode='smooth')
except ValueError:
    check('empty-selection-rejected', True)

(ROOT/'reports/validation/batch017-curve-filter.json').write_text(
    json.dumps({'maya': cmds.about(version=True), 'passed': passed}, ensure_ascii=False, indent=1), encoding='utf-8')
print('PASSED', len(passed))
standalone.uninitialize()
