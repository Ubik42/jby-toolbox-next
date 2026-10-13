import json
import sys
from pathlib import Path
from maya import standalone
standalone.initialize(name='python')
from maya import cmds

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
from ubik_maya_tools.features.space_switch import switch_parent_space,destroy_parent_space

passed=[]
def check(name,condition):
    assert condition,name
    passed.append(name)
def uid(node):return cmds.ls(node,uuid=True)[0]
def byid(identity):return cmds.ls(identity,long=True)[0]
def world(node,time):
    cmds.currentTime(time)
    return cmds.xform(node,query=True,worldSpace=True,matrix=True)
def close(left,right,tolerance=1e-4):return max(abs(a-b) for a,b in zip(left,right))<tolerance
def fresh():
    cmds.file(new=True,force=True)
    cmds.undoInfo(state=True,infinity=True)
    cmds.playbackOptions(animationStartTime=1,animationEndTime=20)
    root=cmds.createNode('transform',name='root')
    cmds.setAttr(root+'.translate',7,2,-3)
    control=cmds.createNode('joint',name='control',parent=root)
    cmds.setAttr(control+'.jointOrient',12,25,-8)
    cmds.setAttr(control+'.rotateAxis',3,7,4)
    cmds.setKeyframe(control+'.translateX',time=1,value=3)
    cmds.setKeyframe(control+'.translateX',time=20,value=6)
    driver=cmds.createNode('transform',name='driver')
    for time,x in ((1,5),(10,15),(20,23)):
        cmds.setKeyframe(driver+'.translateX',time=time,value=x)
    return control,driver,root

control,driver,parent=fresh()
identity=uid(control)
baseline={time:world(control,time) for time in (1,4,5,12,20)}
cmds.currentTime(5)
switch_parent_space(target=driver,nodes=[control])
changed=byid(identity)
result=destroy_parent_space(mode='revert',nodes=[changed])
control=byid(identity)
check('revert-removes-owned-hierarchy',len(result.changed)==1 and control=='|root|control' and not cmds.ls('control_PH'))
cmds.undo()
check('revert-undo-restores-constraint-and-hierarchy',cmds.objExists('control_PH') and cmds.objExists('ubikSpaceParentConstraint'))
cmds.redo()
check('revert-redo-removes-owned-hierarchy',byid(identity)=='|root|control')
check('revert-restores-original-local-animation',all(close(world(control,time),matrix) for time,matrix in baseline.items()))

control,driver,parent=fresh()
identity=uid(control)
cmds.currentTime(5)
switch_parent_space(target=driver,nodes=[control])
control=byid(identity)
cmds.currentTime(9)
sample_times=(1,4,5,6,9,10,12,16,20)
expected={time:world(control,time) for time in sample_times}
cmds.currentTime(9)
result=destroy_parent_space(mode='bake',start=1,end=20,nodes=[control])
control=byid(identity)
check('bake-removes-owned-hierarchy',control=='|root|control' and not cmds.ls('control_PH'))
check('bake-restores-current-time',abs(cmds.currentTime(query=True)-9)<1e-8)
cmds.undo()
check('bake-undo-restores-constraint-and-hierarchy',cmds.objExists('control_PH') and cmds.objExists('ubikSpaceParentConstraint'))
cmds.redo()
check('bake-redo-restores-baked-hierarchy',byid(identity)=='|root|control')
check('bake-preserves-world-samples',all(close(world(control,time),matrix,2e-3) for time,matrix in expected.items()))

control,driver,parent=fresh()
cmds.currentTime(5)
switch_parent_space(target=driver,nodes=[control])
control=cmds.ls('control',long=True)[0]
snap=cmds.listRelatives(control,parent=True,fullPath=True)[0]
child=cmds.createNode('transform',name='externalChild',parent=snap)
before=set(cmds.ls(long=True))
try:destroy_parent_space(mode='revert',nodes=[control])
except ValueError:pass
else:raise AssertionError('extra child must be rejected')
check('extra-child-rejected-without-scene-writes',set(cmds.ls(long=True))==before and cmds.objExists(child))

control,driver,parent=fresh()
cmds.currentTime(5)
switch_parent_space(target=driver,nodes=[control])
control=cmds.ls('control',long=True)[0]
cmds.setAttr(control+'.rotateY',lock=True)
before=set(cmds.ls(long=True))
try:destroy_parent_space(mode='bake',nodes=[control])
except ValueError:pass
else:raise AssertionError('locked control channel must be rejected')
check('locked-channel-rejected-before-bake',set(cmds.ls(long=True))==before and cmds.objExists('control_PH'))

control,driver,parent=fresh()
cmds.currentTime(5)
switch_parent_space(target=driver,nodes=[control])
control=cmds.ls('control',long=True)[0]
before=set(cmds.ls(long=True))
try:destroy_parent_space(mode='bake',start=20,end=1,nodes=[control])
except ValueError:pass
else:raise AssertionError('backwards bake range must be rejected')
check('invalid-bake-range-rejected-before-writes',set(cmds.ls(long=True))==before)

control,driver,parent=fresh()
second=cmds.createNode('transform',name='second')
cmds.currentTime(5)
switch_parent_space(target=driver,nodes=[control,second])
controls=cmds.ls('control','second',long=True)
before={uid(node):node for node in controls}
original_delete=cmds.delete
count=[0]
def failed_delete(*args,**kwargs):
    count[0]+=1
    if count[0]==3:raise RuntimeError('injected deletion failure')
    return original_delete(*args,**kwargs)
cmds.delete=failed_delete
try:
    try:destroy_parent_space(mode='revert',nodes=controls)
    except RuntimeError:pass
    else:raise AssertionError('injected failure should propagate')
finally:cmds.delete=original_delete
check('multi-control-failure-rolls-back-all-hierarchies',all(byid(identity)==path for identity,path in before.items()))

report={'status':'passed','passed':passed,'host':'Maya2025-standalone','legacy_executed':False}
(root/'reports/validation/batch017-space-destroy.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report,ensure_ascii=False))
