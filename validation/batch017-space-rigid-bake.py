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
def pose(control):return cmds.xform(control,query=True,worldSpace=True,matrix=True)
def close(a,b,tolerance=2e-3):return max(abs(x-y) for x,y in zip(a,b))<tolerance
def fresh():
    cmds.file(new=True,force=True)
    cmds.undoInfo(state=True,infinity=True)
    cmds.playbackOptions(animationStartTime=1,animationEndTime=20)

fresh()
control=cmds.polyCube(name='rigidControl')[0]
other=cmds.polyCube(name='otherRigid')[0]
rb=cmds.rigidBody(control,active=True)
other_rb=cmds.rigidBody(other,active=True)
solver=cmds.listConnections(rb+'.generalForce',source=False,destination=True) or []
driver=cmds.createNode('transform',name='driver')
for t,x in ((1,0),(20,10)):cmds.setKeyframe(driver+'.translateX',time=t,value=x)
cmds.currentTime(5)
tool.switch_parent_space(target=driver,nodes=[control])
control=cmds.ls('rigidControl',long=True)[0]
cmds.currentTime(15)
tool.detach_parent_space(nodes=[control])
check('moving-driver-detach-restores-active-solver',cmds.getAttr(rb+'.active',time=15) is True)
times=(1,4,5,8,10,14,15,17,20)
before={time:(cmds.currentTime(time),pose(control))[1] for time in range(1,21)}
cmds.currentTime(20)
result=tool.destroy_parent_space(mode='bake',start=1,end=20,nodes=[control])
control=cmds.ls('rigidControl',long=True)[0]
check('bake-removes-rigid-and-space-hierarchy',not cmds.objExists(rb) and tool._control_nodes(control) is None and result.details[0]['rigid_body_removed'])
check('bake-preserves-other-rigid-body-and-solver',cmds.objExists(other_rb) and all(cmds.objExists(node) for node in solver))
check('bake-creates-direct-animation-curves',all(cmds.listConnections(control+'.'+attr,source=True,destination=False,type='animCurve') for attr in tool.CHANNELS))
check('bake-preserves-current-frame',cmds.currentTime(query=True)==20)
cmds.undo()
control=cmds.ls('rigidControl',long=True)[0]
check('bake-undo-restores-rigid-hierarchy-and-choice',cmds.objExists(rb) and tool._control_nodes(control) is not None and len(tool._rigid_choices(control,rb))==6)
cmds.redo()
control=cmds.ls('rigidControl',long=True)[0]
check('bake-redo-restores-direct-curve-result',not cmds.objExists(rb) and tool._control_nodes(control) is None and close(pose(control),before[20]))
check('bake-preserves-world-samples',all(close((cmds.currentTime(time),pose(control))[1],matrix) for time,matrix in before.items()))
cmds.currentTime(20)
scene=ROOT/'local/space-rigid-baked.ma'
cmds.file(rename=str(scene));cmds.file(save=True,type='mayaAscii',force=True)
fresh()
cmds.file(str(scene),open=True,force=True)
control=cmds.ls('rigidControl',long=True)[0]
check('baked-rigid-survives-save-reopen',not cmds.objExists(rb) and tool._control_nodes(control) is None and close(pose(control),before[20]))

fresh()
control=cmds.polyCube(name='lockedRigid')[0]
rb=cmds.rigidBody(control,active=True)
driver=cmds.createNode('transform',name='driver')
cmds.currentTime(5)
tool.switch_parent_space(target=driver,nodes=[control])
control=cmds.ls('lockedRigid',long=True)[0]
cmds.setAttr(control+'.rotateY',lock=True)
try:tool.destroy_parent_space(mode='bake',nodes=[control])
except ValueError as exc:check('locked-rigid-bake-rejected-before-writes','可写的控制器通道' in str(exc))
else:raise AssertionError('locked rigid channel must remain untouched')
check('locked-rigid-bake-keeps-source-network',cmds.objExists(rb) and tool._control_nodes(control) is not None)

fresh()
control=cmds.polyCube(name='rollbackRigid')[0]
rb=cmds.rigidBody(control,active=True)
driver=cmds.createNode('transform',name='driver')
cmds.currentTime(5)
tool.switch_parent_space(target=driver,nodes=[control])
control=cmds.ls('rollbackRigid',long=True)[0]
original_set_key=cmds.setKeyframe
def fail_key(*args,**kwargs):raise RuntimeError('injected rigid bake write failure')
cmds.setKeyframe=fail_key
try:
    try:tool.destroy_parent_space(mode='bake',nodes=[control])
    except RuntimeError as exc:check('rigid-bake-write-failure-propagates','injected rigid bake write failure' in str(exc))
    else:raise AssertionError('injected failure must stop rigid bake')
finally:cmds.setKeyframe=original_set_key
control=cmds.ls('rollbackRigid',long=True)[0]
check('rigid-bake-failure-restores-entire-network',cmds.objExists(rb) and tool._control_nodes(control) is not None and len(tool._rigid_choices(control,rb))==6)
solver=tool._rigid_solver(rb)
completed=tool.destroy_parent_space(mode='bake',start=1,end=20,nodes=[control])
check('bake-removes-unshared-empty-rigid-solver',solver is not None and not cmds.objExists(solver) and completed.details[0]['unused_rigid_solver_removed'])

report={'status':'passed','passed':passed,'host':'Maya2025-standalone','legacy_executed':False}
(ROOT/'reports/validation/batch017-space-rigid-bake.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report,ensure_ascii=False))
