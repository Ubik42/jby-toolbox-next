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
def uid(node):return cmds.ls(node,uuid=True)[0]
def byid(identity):return cmds.ls(identity,long=True)[0]
def pose(node,time):
    cmds.currentTime(time)
    return cmds.xform(node,query=True,worldSpace=True,matrix=True)
def close(a,b):return max(abs(x-y) for x,y in zip(a,b))<1e-5
def fresh():
    cmds.file(new=True,force=True)
    cmds.undoInfo(state=True,infinity=True)
    cmds.playbackOptions(animationStartTime=1,animationEndTime=20)
def legacy(name='control',constrained=True,short_suffix=False):
    root=cmds.createNode('transform',name='root')
    control=cmds.createNode('transform',name=name,parent=root)
    cmds.setKeyframe(control+'.translateX',time=1,value=2)
    cmds.setKeyframe(control+'.translateX',time=20,value=6)
    base=name[:-5] if short_suffix else name
    snap=cmds.group(control,name=base+'_SN')
    handle=cmds.group(snap,name=base+'_PH')
    control=long(name)
    constraint=None
    if constrained:
        driver=cmds.createNode('transform',name='driver')
        cmds.setAttr(driver+'.translateX',10)
        constraint=cmds.parentConstraint(driver,handle,maintainOffset=False,name=base+'_PH_PC')[0]
        cmds.setKeyframe(constraint+'.w0',time=1,value=0)
        cmds.setKeyframe(constraint+'.w0',time=5,value=1)
        cmds.keyTangent(constraint+'.w0',edit=True,outTangentType='step')
        cmds.setKeyframe(snap+'.translateX',time=1,value=0)
        cmds.setKeyframe(snap+'.translateX',time=5,value=-10)
    return control,handle,snap,constraint

fresh()
control,handle,snap,constraint=legacy()
identity=uid(control)
baseline={time:pose(control,time) for time in (1,4,5,10,20)}
cmds.currentTime(5)
result=tool.adopt_legacy_space_controls(nodes=[control])
control=byid(identity)
check('legacy-constrained-hierarchy-adopted',len(result.changed)==1 and tool._control_nodes(control)==(long(handle),long(snap)))
check('legacy-constraint-message-connected',tool._constraint(long(handle))==long(constraint))
cmds.undo()
check('legacy-adoption-undo-removes-only-markers',not cmds.attributeQuery('ubikSpaceHandle',node=handle,exists=True) and cmds.objExists(constraint))
cmds.redo()
check('legacy-adoption-redo-restores-markers',tool._constraint(long(handle))==long(constraint))
check('legacy-poses-and-curves-preserved',all(close(pose(control,time),matrix) for time,matrix in baseline.items()))
cmds.currentTime(10)
second=cmds.createNode('transform',name='secondDriver')
before=pose(control,10)
tool.switch_parent_space(target=second,nodes=[control])
check('adopted-legacy-constraint-can-switch-target',close(pose(control,10),before) and len(tool.inspect_parent_space(nodes=[control]).details[0]['targets'])==2)
cmds.currentTime(12)
tool.detach_parent_space(nodes=[control])
check('adopted-legacy-constraint-can-detach',not tool.inspect_parent_space(nodes=[control]).details[0]['active_targets'])
tool.destroy_parent_space(mode='revert',nodes=[control])
check('adopted-legacy-hierarchy-can-revert',byid(identity)=='|root|control' and not cmds.objExists('control_PH'))

fresh()
control,handle,snap,constraint=legacy(constrained=False)
identity=uid(control)
result=tool.adopt_legacy_space_controls(nodes=[control])
check('prepared-only-legacy-hierarchy-adopted',result.details[0]['constraint'] is None and tool._control_nodes(byid(identity)))
driver=cmds.createNode('transform',name='driver')
cmds.currentTime(5)
tool.switch_parent_space(target=driver,nodes=[byid(identity)])
check('prepared-only-legacy-hierarchy-can-attach',tool._constraint(tool._control_nodes(byid(identity))[0]) is not None)

fresh()
control,handle,snap,constraint=legacy(name='hand_CTRL',short_suffix=True)
tool.adopt_legacy_space_controls(nodes=[control])
check('optional-control-suffix-is-recognized',tool._control_nodes(long(control)) is not None)

fresh()
cmds.namespace(add='hero')
root=cmds.createNode('transform',name='hero:root')
control=cmds.createNode('transform',name='hero:hand_CTRL',parent=root)
snap=cmds.group(control,name='hero:hand_SN')
handle=cmds.group(snap,name='hero:hand_PH')
driver=cmds.createNode('transform',name='hero:driver')
constraint=cmds.parentConstraint(driver,handle,maintainOffset=False,name='hero:hand_PH_PC')[0]
control=long('hero:hand_CTRL')
tool.adopt_legacy_space_controls(nodes=[control])
check('namespaced-legacy-hierarchy-and-constraint-adopted',tool._constraint(tool._control_nodes(control)[0])==long(constraint))

fresh()
cmds.namespace(add='hero')
root=cmds.createNode('transform',name='hero:root')
control=cmds.createNode('transform',name='hero:hand_CTRL',parent=root)
snap=cmds.group(control,name='hero:hand_SN')
handle=cmds.group(snap,name='hero:hand_PH')
driver=cmds.createNode('transform',name='hero:driver')
constraint=cmds.parentConstraint(driver,handle,maintainOffset=False,name='hero_hand_PH_PC')[0]
control=long('hero:hand_CTRL')
tool.adopt_legacy_space_controls(nodes=[control])
check('flattened-namespace-legacy-constraint-adopted',tool._constraint(tool._control_nodes(control)[0])==long(constraint))

fresh()
control,handle,snap,constraint=legacy(constrained=False)
extra=cmds.createNode('transform',name='unrelated',parent=snap)
before=set(cmds.ls(long=True))
try:tool.adopt_legacy_space_controls(nodes=[control])
except ValueError:pass
else:raise AssertionError('extra child should block adoption')
check('extra-child-rejected-before-identity-write',set(cmds.ls(long=True))==before and not cmds.attributeQuery('ubikSpaceSnap',node=snap,exists=True))

fresh()
control,handle,snap,constraint=legacy(constrained=False)
cmds.rename(snap,'wrongGroup')
control=long('control')
try:tool.adopt_legacy_space_controls(nodes=[control])
except ValueError:pass
else:raise AssertionError('wrong group suffix should block adoption')
check('lookalike-name-rejected',not cmds.attributeQuery('ubikSpaceHandle',node=handle,exists=True))

fresh()
control,handle,snap,constraint=legacy()
cmds.rename(constraint,'wrong_PH_PC')
try:tool.adopt_legacy_space_controls(nodes=[control])
except ValueError:pass
else:raise AssertionError('wrong constraint name should block adoption')
check('lookalike-constraint-rejected',not cmds.attributeQuery('ubikSpaceHandle',node=handle,exists=True))

fresh()
control=cmds.createNode('transform',name='handControl')
snap=cmds.group(control,name='handControl_SN')
handle=cmds.group(snap,name='handControl_PH')
reference_path=ROOT/'local/legacy-space-reference-validation.ma'
host_path=ROOT/'local/legacy-space-host-validation.ma'
cmds.file(rename=str(reference_path))
cmds.file(save=True,type='mayaAscii',force=True)
fresh()
cmds.file(str(reference_path),reference=True,namespace='hero')
control=long('hero:handControl')
handle=long('hero:handControl_PH')
driver=cmds.createNode('transform',name='driver')
constraint=cmds.parentConstraint(driver,handle,maintainOffset=False,name='hero:handControl_PH_PC')[0]
before=cmds.xform(control,query=True,worldSpace=True,matrix=True)
tool.adopt_legacy_space_controls(nodes=[control])
check('referenced-prepared-groups-adopted-through-reference-edits',tool._constraint(handle)==long(constraint) and close(cmds.xform(control,query=True,worldSpace=True,matrix=True),before))
cmds.undo()
check('referenced-adoption-undo-removes-reference-edit-markers',not cmds.attributeQuery('ubikSpaceHandle',node=handle,exists=True) and cmds.objExists(constraint))
cmds.redo()
cmds.file(rename=str(host_path))
cmds.file(save=True,type='mayaAscii',force=True)
cmds.file(new=True,force=True)
cmds.file(str(host_path),open=True,force=True)
control=long('hero:handControl')
handle=long('hero:handControl_PH')
check('referenced-adoption-survives-scene-save-reopen',tool._control_nodes(control) is not None and tool._constraint(handle) is not None)
second=cmds.createNode('transform',name='secondDriver')
cmds.setAttr(second+'.translateX',7)
before=pose(control,10)
tool.switch_parent_space(target=second,nodes=[control])
check('referenced-adopted-hierarchy-can-switch-target',close(pose(control,10),before) and len(tool.inspect_parent_space(nodes=[control]).details[0]['targets'])==2)
cmds.currentTime(12)
tool.detach_parent_space(nodes=[control])
check('referenced-adopted-hierarchy-can-detach',not tool.inspect_parent_space(nodes=[control]).details[0]['active_targets'])

report={'status':'passed','passed':passed,'host':'Maya2025-standalone','legacy_executed':False}
(ROOT/'reports/validation/batch017-space-legacy.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report,ensure_ascii=False))
