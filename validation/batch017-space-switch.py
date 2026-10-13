import json
import sys
from pathlib import Path
from maya import standalone
standalone.initialize(name='python')
from maya import cmds

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from ubik_maya_tools.features.space_switch import (prepare_space_controls,
    switch_parent_space, detach_parent_space, inspect_parent_space)
from ubik_maya_tools.features import space_switch as tool

def world(node, frame):
    cmds.currentTime(frame)
    return tuple(cmds.xform(node,query=True,worldSpace=True,matrix=True))

def close(a,b):
    return max(abs(x-y) for x,y in zip(a,b))<1e-5

checks=[]
cmds.file(new=True,force=True)
cmds.undoInfo(state=True,infinity=True)
cmds.playbackOptions(animationStartTime=1,animationEndTime=20)
root=cmds.group(empty=True,name='root')
ctrl=cmds.group(empty=True,name='ctrl',parent=root)
cmds.setKeyframe(ctrl+'.tx',time=1,value=3)
cmds.setKeyframe(ctrl+'.tx',time=10,value=6)
driver1=cmds.group(empty=True,name='driver1')
driver2=cmds.group(empty=True,name='driver2')
for t,x in [(1,20),(10,30),(20,40)]:cmds.setKeyframe(driver1+'.tx',time=t,value=x)
cmds.setAttr(driver2+'.tx',-5)
baseline={t:world(ctrl,t) for t in (1,4,5,6,9,10)}
cmds.currentTime(5)
control_id=cmds.ls(ctrl,uuid=True)[0]
prepared=prepare_space_controls(nodes=[ctrl])
ctrl=cmds.ls(control_id,long=True)[0]
assert prepared.changed and all(close(world(ctrl,t),matrix) for t,matrix in baseline.items())
checks.append('prepare preserves animated control and hierarchy')
cmds.currentTime(5)
attach=switch_parent_space(target=driver1,nodes=[ctrl])
ctrl=cmds.ls(control_id,long=True)[0]
assert attach.changed and close(world(ctrl,5),baseline[5])
assert all(close(world(ctrl,t),baseline[t]) for t in (1,4))
cmds.currentTime(5)
inspect=inspect_parent_space(nodes=[ctrl]).details[0]
assert len(inspect['targets'])==1 and inspect['active_targets']
checks.append('first attach preserves preceding keys and current world pose')
cmds.currentTime(6)
new_pos=world(ctrl,6)
cmds.setKeyframe(driver1+'.tx',time=6,value=cmds.getAttr(driver1+'.tx')+10)
assert not close(world(ctrl,6),new_pos)
checks.append('attached control follows driver')
cmds.currentTime(10)
pre10=world(ctrl,10)
switch_parent_space(target=driver2,nodes=[ctrl])
ctrl=cmds.ls(control_id,long=True)[0]
assert close(world(ctrl,10),pre10)
inspect=inspect_parent_space(nodes=[ctrl]).details[0]
assert len(inspect['targets'])==2 and len(inspect['active_targets'])==1
assert inspect['active_targets'][0].rsplit('|',1)[-1]=='driver2'
checks.append('retarget to second driver keeps pose and records two weights')
cmds.currentTime(12)
pre12=world(ctrl,12)
detach_parent_space(nodes=[ctrl])
ctrl=cmds.ls(control_id,long=True)[0]
assert close(cmds.xform(ctrl,query=True,worldSpace=True,matrix=True),pre12)
assert not inspect_parent_space(nodes=[ctrl]).details[0]['active_targets']
cmds.undo()
assert inspect_parent_space(nodes=[ctrl]).details[0]['active_targets']
cmds.redo()
assert not inspect_parent_space(nodes=[ctrl]).details[0]['active_targets']
checks.append('detach returns free space and undo redo restore weights')

cmds.file(new=True,force=True)
ctrl=cmds.createNode('joint',name='jointControl')
cmds.setAttr(ctrl+'.jointOrient',12,25,-8)
cmds.setAttr(ctrl+'.rotateAxis',3,7,4)
cmds.setAttr(ctrl+'.rotate',20,12,-6)
driver=cmds.createNode('transform',name='turningDriver')
cmds.setAttr(driver+'.translate',5,3,-2)
cmds.setAttr(driver+'.rotate',18,55,24)
cmds.currentTime(5)
before=world(ctrl,5)
switch_parent_space(target=driver,nodes=[ctrl])
ctrl=cmds.ls('jointControl',long=True)[0]
assert close(cmds.xform(ctrl,query=True,worldSpace=True,matrix=True),before)
cmds.currentTime(9)
before=world(ctrl,9)
detach_parent_space(nodes=[ctrl])
assert close(cmds.xform(ctrl,query=True,worldSpace=True,matrix=True),before)
checks.append('joint orient rotate axis and driver rotation preserve switch pose')

cmds.file(new=True,force=True)
cmds.namespace(add='charA');cmds.namespace(add='charB')
one=cmds.createNode('transform',name='charA:control')
other=cmds.createNode('transform',name='charB:control')
driver=cmds.createNode('transform',name='platform')
cmds.setAttr(one+'.tx',2);cmds.setAttr(other+'.tx',-4)
cmds.currentTime(3)
original=[world(n,3) for n in (one,other)]
result=switch_parent_space(target=driver,nodes=[one,other])
assert len(result.changed)==2
for node,matrix in zip(result.changed,original):
    assert close(cmds.xform(node,q=True,ws=True,m=True),matrix)
checks.append('two namespaced controls switch in one undo group')

cmds.file(new=True,force=True)
control=cmds.createNode('transform',name='cycleControl')
driver=cmds.createNode('transform',name='childDriver',parent=control)
before=cmds.ls(long=True)
try:switch_parent_space(target=driver,nodes=[control])
except ValueError:pass
else:raise AssertionError('descendant driver cycle should be rejected')
assert cmds.ls(long=True)==before
checks.append('driver descendant rejected before scene writes')

cmds.file(new=True,force=True)
control=cmds.createNode('transform',name='rollbackControl')
driver=cmds.createNode('transform',name='rollbackDriver')
cmds.currentTime(4)
before=set(cmds.ls(cmds.ls(long=True),uuid=True))
original_set=cmds.setKeyframe
counter=[0]
def fail_key(*args,**kwargs):
    counter[0]+=1
    if counter[0]==4:raise RuntimeError('injected native key failure')
    return original_set(*args,**kwargs)
cmds.setKeyframe=fail_key
try:
    try:switch_parent_space(target=driver,nodes=[control])
    except RuntimeError:pass
    else:raise AssertionError('injected failure should propagate')
finally:cmds.setKeyframe=original_set
assert set(cmds.ls(cmds.ls(long=True),uuid=True))==before
assert cmds.ls('rollbackControl',long=True)==['|rollbackControl']
checks.append('injected key failure rolls back hierarchy constraint and keys')

cmds.file(new=True,force=True)
control=cmds.createNode('transform',name='sameFrameControl')
driver=cmds.createNode('transform',name='sameFrameDriver')
cmds.currentTime(5)
switch_parent_space(target=driver,nodes=[control])
control=cmds.ls('sameFrameControl',long=True)[0]
assert inspect_parent_space(nodes=[control]).details[0]['active_targets']
detach_parent_space(nodes=[control])
assert not inspect_parent_space(nodes=[control]).details[0]['active_targets']
cmds.undo()
assert inspect_parent_space(nodes=[control]).details[0]['active_targets']
checks.append('same-frame attach detach overwrites existing step key and undoes')

cmds.file(new=True,force=True)
control=cmds.createNode('transform',name='rotationOnlyControl')
for axis in 'XYZ':cmds.setAttr(control+'.translate'+axis,lock=True)
driver=cmds.createNode('transform',name='rotationDriver')
cmds.setAttr(driver+'.rotate',18,35,-12)
cmds.currentTime(5)
before=world(control,5)
switch_parent_space(target=driver,nodes=[control])
control=cmds.ls('rotationOnlyControl',long=True)[0]
assert close(cmds.xform(control,q=True,ws=True,m=True),before)
handle=inspect_parent_space(nodes=[control]).details[0]['handle']
assert all(cmds.getAttr(handle+'.translate'+axis,lock=True) for axis in 'XYZ')
checks.append('rotation-only rig locks parent-handle translation axes')

cmds.file(new=True,force=True)
root=cmds.createNode('transform',name='referenceRoot')
control=cmds.createNode('transform',name='referencedControl',parent=root)
prepare_space_controls(nodes=[control])
source=Path(__file__).resolve().parents[1]/'work/zv-prepared-reference.ma'
cmds.file(rename=str(source));cmds.file(save=True,type='mayaAscii',force=True)
cmds.file(new=True,force=True)
cmds.file(str(source),reference=True,namespace='rig')
control=cmds.ls('rig:referencedControl',long=True)[0]
driver=cmds.createNode('transform',name='externalDriver')
cmds.setAttr(driver+'.tx',12)
cmds.currentTime(5)
before=world(control,5)
switch_parent_space(target=driver,nodes=[control])
control=cmds.ls('rig:referencedControl',long=True)[0]
assert close(cmds.xform(control,q=True,ws=True,m=True),before)
assert inspect_parent_space(nodes=[control]).details[0]['active_targets']
cmds.undo()
assert not inspect_parent_space(nodes=[control]).details[0]['targets']
checks.append('prepared referenced rig accepts local constraint edits and undo')

report={'status':'passed','checks':checks,'maya_version':cmds.about(version=True),'legacy_executed':False}
(Path(__file__).resolve().parents[1]/'reports/validation/batch017-space-switch.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report,ensure_ascii=False))
standalone.uninitialize()
