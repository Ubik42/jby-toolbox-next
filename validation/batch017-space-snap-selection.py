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

cmds.file(new=True, force=True)
cmds.undoInfo(state=True, infinity=True)
cmds.playbackOptions(animationStartTime=1, animationEndTime=20)
control = cmds.createNode('transform', name='control')
driver = cmds.createNode('transform', name='driver')
tool.prepare_space_controls(nodes=[control])
control = cmds.ls(control, long=True)[0]
handle, snap = tool._control_nodes(control)
cmds.currentTime(5)
tool.switch_parent_space(target=driver, nodes=[snap])
check('snap-selection-attaches-child-control', tool._constraint(handle) is not None)
inspected = tool.inspect_parent_space(nodes=[snap])
check('snap-selection-inspects-child-control', inspected.changed == [control] and inspected.details[0]['snap'] == snap)
cmds.select(snap)
selected = tool.select_space_keys()
selection = cmds.ls(selection=True, long=True) or []
check('snap-selection-selects-constraint-and-snap', snap in selection and tool._constraint(handle) in selection and len(selected.changed) == 2)
cmds.currentTime(4)
tool.navigate_space_key(nodes=[snap])
check('snap-selection-navigates-switch-time', cmds.currentTime(query=True) == 5)
intervals = tool.inspect_space_intervals(nodes=[snap], start=1, end=20)
check('snap-selection-reads-parent-intervals', intervals.changed == [control] and any(row['targets'] for row in intervals.details[0]['intervals']))
cmds.currentTime(10)
tool.detach_parent_space(nodes=[snap])
check('snap-selection-detaches-child-control', tool._active(tool._constraint(handle)) == [])
tool.destroy_parent_space(mode='revert', nodes=[snap])
control = cmds.ls('control', long=True)[0]
check('snap-selection-destroys-local-hierarchy', tool._control_nodes(control) is None)
cmds.undo()
control = cmds.ls('control', long=True)[0]
check('snap-selection-destroy-undo-restores-hierarchy', tool._control_nodes(control) is not None)

report = {'status': 'passed', 'passed': passed, 'host': 'Maya2025-standalone', 'legacy_executed': False}
(ROOT / 'reports/validation/batch017-space-snap-selection.json').write_text(
    json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(json.dumps(report, ensure_ascii=False))
