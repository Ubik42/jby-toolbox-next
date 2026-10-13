import json
import sys
from pathlib import Path
from maya import standalone
standalone.initialize(name='python')
from maya import cmds

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from ubik_maya_tools.features import space_switch as tool

passed=[]
def check(name,condition):
    assert condition,name
    passed.append(name)
def long(node):return cmds.ls(node,long=True)[0]
def pose(node,time):
    cmds.currentTime(time)
    return cmds.xform(node,query=True,worldSpace=True,matrix=True)
def close(a,b,tolerance=1e-4):return max(abs(x-y) for x,y in zip(a,b))<tolerance
def fresh():
    cmds.file(new=True,force=True)
    cmds.undoInfo(state=True,infinity=True)
    cmds.playbackOptions(animationStartTime=1,animationEndTime=20)

fresh()
root=cmds.createNode('transform',name='root')
cmds.setAttr(root+'.translateX',8)
control=cmds.createNode('joint',name='control',parent=root)
cmds.setAttr(control+'.jointOrient',12,25,-8)
cmds.setKeyframe(control+'.translateX',time=1,value=2)
cmds.setKeyframe(control+'.translateX',time=20,value=5)
tool.prepare_space_controls(nodes=[control])
source=ROOT/'local/space-prepared-reference-source.ma'
host=ROOT/'local/space-prepared-reference-host.ma'
cmds.file(rename=str(source));cmds.file(save=True,type='mayaAscii',force=True)
fresh()
cmds.file(str(source),reference=True,namespace='hero')
control=long('hero:control')
handle,snap=tool._control_nodes(control)
baseline={time:pose(control,time) for time in (1,4,5,10,20)}
driver=cmds.createNode('transform',name='driver')
for time,x in ((1,0),(20,15)):
    cmds.setKeyframe(driver+'.translateX',time=time,value=x)
cmds.currentTime(5)
tool.switch_parent_space(target=driver,nodes=[control])
check('referenced-attachment-creates-local-constraint',tool._constraint(handle) is not None and cmds.referenceQuery(handle,isNodeReferenced=True))
cmds.currentTime(10)
result=tool.destroy_parent_space(mode='revert',nodes=[control])
check('reference-revert-preserves-prepared-groups',result.details[0]['reference_hierarchy_preserved'] and cmds.objExists(handle) and cmds.objExists(snap) and tool._constraint(handle) is None)
cmds.undo()
check('reference-revert-undo-restores-constraint',tool._constraint(handle) is not None)
cmds.redo()
check('reference-revert-redo-removes-constraint',tool._constraint(handle) is None)
check('reference-revert-restores-source-animation',all(close(pose(control,time),matrix) for time,matrix in baseline.items()))
cmds.file(rename=str(host));cmds.file(save=True,type='mayaAscii',force=True)
cmds.file(new=True,force=True)
cmds.file(str(host),open=True,force=True)
control=long('hero:control')
handle,snap=tool._control_nodes(control)
check('reference-revert-survives-save-reopen',tool._constraint(handle) is None and all(close(pose(control,time),matrix) for time,matrix in baseline.items()))
try:tool.destroy_parent_space(mode='bake',nodes=[control])
except ValueError:pass
else:raise AssertionError('referenced source curves require a separate bake path')
check('reference-bake-rejected-before-writes',tool._control_nodes(control) is not None)

fresh()
old_control=cmds.createNode('transform',name='oldControl')
old_snap=cmds.group(old_control,name='oldControl_SN')
cmds.group(old_snap,name='oldControl_PH')
legacy_source=ROOT/'local/space-legacy-reference-source.ma'
cmds.file(rename=str(legacy_source));cmds.file(save=True,type='mayaAscii',force=True)
fresh()
cmds.file(str(legacy_source),reference=True,namespace='old')
old_control=long('old:oldControl')
old_handle,old_snap=tool._control_nodes(old_control) or (None,None)
assert old_handle is None
tool.adopt_legacy_space_controls(nodes=[old_control])
old_handle,old_snap=tool._control_nodes(old_control)
check('prepared-legacy-reference-records-rest',all(cmds.attributeQuery(attr,node=old_handle,exists=True) for attr in tool.REST_ATTRS.values()))
driver=cmds.createNode('transform',name='legacyDriver')
cmds.setAttr(driver+'.translateX',5)
tool.switch_parent_space(target=driver,nodes=[old_control])
tool.destroy_parent_space(mode='revert',nodes=[old_control])
check('prepared-legacy-reference-reverts',tool._constraint(old_handle) is None and cmds.objExists(old_snap))

fresh()
old_control=cmds.createNode('transform',name='oldControl')
tool.prepare_space_controls(nodes=[old_control])
old_handle,old_snap=tool._control_nodes(old_control)
for rest_attr in tool.REST_ATTRS.values():cmds.deleteAttr(old_handle+'.'+rest_attr)
legacy_constrained=ROOT/'local/space-legacy-constrained-source.ma'
cmds.file(rename=str(legacy_constrained));cmds.file(save=True,type='mayaAscii',force=True)
fresh()
cmds.file(str(legacy_constrained),reference=True,namespace='old')
old_control=long('old:oldControl')
old_handle,old_snap=tool._control_nodes(old_control)
driver=cmds.createNode('transform',name='legacyDriver')
tool.switch_parent_space(target=driver,nodes=[old_control])
old_constraint=tool._constraint(old_handle)
try:tool.destroy_parent_space(mode='revert',nodes=[old_control])
except ValueError as exc:check('referenced-hierarchy-without-rest-rejected', '原值记录' in str(exc))
else:raise AssertionError('reference without recorded rest must retain its source hierarchy')
check('rejected-reference-scene-untouched',cmds.objExists(old_constraint) and tool._constraint(old_handle)==old_constraint)

report={'status':'passed','passed':passed,'host':'Maya2025-standalone','legacy_executed':False}
(ROOT/'reports/validation/batch017-space-reference-destroy.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report,ensure_ascii=False))
