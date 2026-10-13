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
def pose(node):return cmds.xform(node,query=True,worldSpace=True,matrix=True)
def close(a,b):return max(abs(x-y) for x,y in zip(a,b))<1e-4
def fresh():
    cmds.file(new=True,force=True)
    cmds.undoInfo(state=True,infinity=True)
    cmds.playbackOptions(animationStartTime=1,animationEndTime=20)

fresh()
control=cmds.polyCube(name='rigidControl')[0]
driver=cmds.createNode('transform',name='driver')
rb=cmds.rigidBody(control,active=True)
cmds.currentTime(5)
before=pose(control)
result=tool.switch_parent_space(target=driver,nodes=[control])
control=result.changed[0]
check('attach-makes-rigid-passive',cmds.getAttr(rb+'.active') is False)
check('attach-preserves-current-world-pose',close(pose(control),before))
choices=tool._rigid_choices(control,rb)
check('passive-choice-curves-have-step-keys',len(choices)==6 and all(cmds.keyframe(c+'.input[1]',query=True,timeChange=True)==[5.] and cmds.keyTangent(c+'.input[1]',query=True,outTangentType=True)==['step'] for c in choices))
cmds.undo()
check('attach-undo-restores-active-and-no-space-hierarchy',cmds.getAttr(rb+'.active') is True and tool._control_nodes(cmds.ls('rigidControl',long=True)[0]) is None)
cmds.redo()
control=cmds.ls('rigidControl',long=True)[0]
check('attach-redo-restores-passive-and-space-hierarchy',cmds.getAttr(rb+'.active') is False and tool._control_nodes(control) is not None)
check('rigid-remains-active-before-attach',cmds.getAttr(rb+'.active',time=1) is True)
second_driver=cmds.createNode('transform',name='secondDriver')
cmds.setAttr(second_driver+'.translateX',3)
cmds.currentTime(8)
before=pose(control)
retarget=tool.switch_parent_space(target=second_driver,nodes=[control])
control=retarget.changed[0]
check('retarget-keeps-rigid-passive-and-world-pose',cmds.getAttr(rb+'.active',time=8) is False and close(pose(control),before))
check('retarget-keys-passive-choice-curves',all(cmds.keyframe(c+'.input[1]',query=True,timeChange=True)==[5.,8.] for c in choices))
selected=tool.select_space_keys(nodes=[control])
check('key-selection-includes-rigid-state-and-six-passive-curves',len(selected.changed)==9 and set(selected.changed)==set(cmds.ls(selection=True,long=True)))
cmds.currentTime(10)
before=pose(control)
detail=tool.detach_parent_space(nodes=[control])
check('detach-makes-rigid-active',cmds.getAttr(rb+'.active') is True and detail.details[0]['rigid_active'])
check('detach-preserves-world-pose',close(pose(control),before))
cmds.undo()
check('detach-undo-restores-passive',cmds.getAttr(rb+'.active') is False)
cmds.redo()
check('detach-redo-restores-active',cmds.getAttr(rb+'.active') is True)
check('rigid-stays-passive-before-detach',cmds.getAttr(rb+'.active',time=5) is False)
destroy=tool.destroy_parent_space(mode='revert',nodes=[control])
control=cmds.ls('rigidControl',long=True)[0]
check('revert-clears-rigid-state-keys',cmds.keyframe(rb+'.active',query=True,timeChange=True) is None and cmds.getAttr(rb+'.active') is True)
check('revert-clears-passive-choice-curves',all(not cmds.listConnections(c+'.input[1]',source=True,destination=False) for c in choices))
check('revert-removes-space-hierarchy',tool._control_nodes(control) is None and destroy.details[0]['rigid_active_rest'] is True)
cmds.undo()
control=cmds.ls('rigidControl',long=True)[0]
check('revert-undo-restores-rigid-and-hierarchy',tool._control_nodes(control) is not None and cmds.keyframe(rb+'.active',query=True,timeChange=True)==[1.,5.,8.,10.])
cmds.redo()
control=cmds.ls('rigidControl',long=True)[0]
check('revert-redo-clears-rigid-keys',tool._control_nodes(control) is None and not cmds.keyframe(rb+'.active',query=True,timeChange=True))
scene=ROOT/'local/space-rigid-reverted.ma'
cmds.file(rename=str(scene));cmds.file(save=True,type='mayaAscii',force=True)
fresh()
cmds.file(str(scene),open=True,force=True)
rb=cmds.ls('rigidBody1')[0]
control=cmds.ls('rigidControl',long=True)[0]
check('reverted-rigid-survives-save-reopen',tool._control_nodes(control) is None and cmds.getAttr(rb+'.active') is True and not cmds.keyframe(rb+'.active',query=True,timeChange=True))

fresh()
control=cmds.polyCube(name='keyedRigid')[0]
driver=cmds.createNode('transform',name='driver')
rb=cmds.rigidBody(control,active=True)
cmds.setKeyframe(rb+'.active',time=1,value=1)
cmds.currentTime(5)
try:tool.switch_parent_space(target=driver,nodes=[control])
except ValueError as exc:check('preexisting-active-animation-rejected', '已有主动状态动画' in str(exc))
else:raise AssertionError('preexisting rigid animation must remain untouched')
check('rejected-rigid-scene-untouched',tool._control_nodes(cmds.ls(control,long=True)[0]) is None and cmds.keyframe(rb+'.active',query=True,timeChange=True)==[1.])

fresh()
control=cmds.polyCube(name='passiveRigid')[0]
driver=cmds.createNode('transform',name='driver')
rb=cmds.rigidBody(control,active=True)
cmds.setAttr(rb+'.active',False)
cmds.setKeyframe(control,attribute=['translate','rotate'],time=1)
cmds.setAttr(rb+'.active',True)
cmds.currentTime(5)
try:tool.switch_parent_space(target=driver,nodes=[control])
except ValueError as exc:check('preexisting-passive-animation-rejected', '已有被动姿态动画' in str(exc))
else:raise AssertionError('preexisting passive rigid animation must remain untouched')
check('rejected-passive-scene-untouched',tool._control_nodes(cmds.ls(control,long=True)[0]) is None)

fresh()
control=cmds.polyCube(name='bakeRigid')[0]
driver=cmds.createNode('transform',name='driver')
rb=cmds.rigidBody(control,active=True)
cmds.currentTime(5)
tool.switch_parent_space(target=driver,nodes=[control])
control=cmds.ls('bakeRigid',long=True)[0]
try:tool.destroy_parent_space(mode='bake',nodes=[control])
except ValueError as exc:check('rigid-bake-rejected-before-writes', '独立的刚体曲线流程' in str(exc))
else:raise AssertionError('rigid bake requires a separate curve path')
check('rejected-rigid-bake-preserves-attachment',tool._constraint(tool._control_nodes(control)[0]) is not None and cmds.getAttr(rb+'.active') is False)
handle,_=tool._control_nodes(control)
cmds.deleteAttr(handle+'.'+tool.RIGID_REST_ATTR)
second_driver=cmds.createNode('transform',name='secondDriver')
try:tool.switch_parent_space(target=second_driver,nodes=[control])
except ValueError as exc:check('missing-rigid-rest-refuses-retarget', '原始主动状态' in str(exc))
else:raise AssertionError('retarget requires original rigid state')
try:tool.detach_parent_space(nodes=[control])
except ValueError as exc:check('missing-rigid-rest-refuses-detach', '原始主动状态' in str(exc))
else:raise AssertionError('detach requires original rigid state')
check('missing-rigid-rest-leaves-attachment-untouched',tool._constraint(handle) is not None and cmds.getAttr(rb+'.active') is False)

fresh()
control=cmds.polyCube(name='initiallyPassive')[0]
driver=cmds.createNode('transform',name='driver')
rb=cmds.rigidBody(control,active=False)
cmds.setAttr(rb+'.active',False)
cmds.currentTime(5)
tool.switch_parent_space(target=driver,nodes=[control])
control=cmds.ls('initiallyPassive',long=True)[0]
tool.destroy_parent_space(mode='revert',nodes=[control])
check('revert-restores-original-passive-state',cmds.getAttr(rb+'.active') is False and not cmds.keyframe(rb+'.active',query=True,timeChange=True))

report={'status':'passed','passed':passed,'host':'Maya2025-standalone','legacy_executed':False}
(ROOT/'reports/validation/batch017-space-rigid.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report,ensure_ascii=False))
