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

def close(a,b,tolerance=1e-4):
    return max(abs(x-y) for x,y in zip(a,b)) < tolerance

def fresh():
    cmds.file(new=True, force=True)
    cmds.undoInfo(state=True, infinity=True)
    cmds.playbackOptions(animationStartTime=1, animationEndTime=20)

fresh()
root = cmds.createNode('transform',name='root')
cmds.setAttr(root+'.scale',-1,1.2,.8)
control = cmds.createNode('joint',name='control',parent=root)
cmds.setAttr(control+'.jointOrient',10,25,3)
cmds.setKeyframe(control+'.translateX',time=1,value=2)
cmds.setKeyframe(control+'.translateX',time=20,value=5)
target = cmds.createNode('transform',name='target')
cmds.setKeyframe(target+'.translateX',time=1,value=0)
cmds.setKeyframe(target+'.translateX',time=20,value=10)
baseline = {time:world(control,time) for time in range(1,21)}
cmds.currentTime(10)
result = tool.create_reparent_proxy(mode='relative',nodes=[control,target])
control = cmds.ls('control',long=True)[0]
proxy = result.details[0]['proxy']
check('relative-proxy-parented-to-last-target', (cmds.listRelatives(proxy,parent=True,fullPath=True) or [None])[0] == cmds.ls(target,long=True)[0])
check('relative-proxy-records-target', result.details[0]['target'] == cmds.ls(target,long=True)[0])
cmds.undo()
check('relative-create-undo-restores-source-animation',tool._existing_proxy(control) is None and bool(cmds.keyframe(control+'.translateX',query=True,keyframeCount=True)))
cmds.redo()
check('relative-create-redo-restores-proxy',tool._existing_proxy(control) is not None)
check('relative-proxy-preserves-original-world-animation', all(close(world(control,t),matrix) for t,matrix in baseline.items()))
cmds.currentTime(10)
cmds.setKeyframe(target+'.translateY',time=10,value=4)
edited = {time:world(control,time) for time in range(1,21)}
check('relative-target-edit-moves-controller', abs(edited[10][13]-baseline[10][13]-4)<1e-4)
cmds.currentTime(10)
tool.bake_delete_reparent_proxy(start=1,end=20,nodes=[control])
check('relative-bake-removes-proxy-from-target', not cmds.objExists(proxy) and tool._existing_proxy(control) is None)
check('relative-bake-preserves-edited-world-animation', all(close(world(control,t),matrix) for t,matrix in edited.items()))
scene=ROOT/'local/reparent-relative-baked.ma'
cmds.file(rename=str(scene));cmds.file(save=True,type='mayaAscii',force=True)
fresh();cmds.file(str(scene),open=True,force=True)
control=cmds.ls('control',long=True)[0]
check('relative-bake-survives-save-reopen', all(close(world(control,t),matrix) for t,matrix in edited.items()))

fresh()
control=cmds.createNode('transform',name='cycleControl')
child=cmds.createNode('transform',name='childTarget',parent=control)
try:
    tool.create_reparent_proxy(mode='relative',target=child,nodes=[control])
except ValueError:
    check('relative-descendant-target-rejected-before-writes',not cmds.ls('ubikReparentProxy*'))
else:raise AssertionError('relative descendant target must fail')

fresh()
root=cmds.createNode('transform',name='root')
cmds.setAttr(root+'.scale',-1,1.2,.8)
control=cmds.createNode('joint',name='control',parent=root)
cmds.setAttr(control+'.jointOrient',10,25,3)
cmds.setKeyframe(control+'.translateX',time=1,value=2)
cmds.setKeyframe(control+'.translateX',time=20,value=5)
baseline={time:world(control,time) for time in range(1,21)}
cmds.currentTime(10)
prepared=tool.prepare_manual_reparent_proxy(nodes=[control])
proxy=prepared.details[0]['proxy']
check('manual-prepare-selects-editable-proxy',cmds.ls(selection=True,long=True)==[proxy] and tool._pending_proxy(control)==proxy)
check('manual-prepare-leaves-source-animation',bool(cmds.keyframe(control+'.translateX',query=True,keyframeCount=True)))
cmds.move(3,2,1,proxy,relative=True,worldSpace=True)
cmds.rotate(0,20,0,proxy,relative=True,worldSpace=True)
pivot=world(proxy,10)
cmds.currentTime(10)
completed=tool.complete_manual_reparent_proxy(start=1,end=20,nodes=[proxy])
control=cmds.ls('control',long=True)[0]
check('manual-complete-records-offset-and-identity',completed.details[0]['pivot_time']==10 and tool._existing_proxy(control)[0]==proxy and cmds.attributeQuery(tool.MANUAL_OFFSET_ATTR,node=proxy,exists=True))
cmds.undo()
check('manual-complete-undo-restores-pending-source',tool._pending_proxy(control)==proxy and bool(cmds.keyframe(control+'.translateX',query=True,keyframeCount=True)))
cmds.redo()
check('manual-complete-redo-restores-driven-proxy',tool._existing_proxy(control) is not None)
check('manual-complete-keeps-user-pivot',close(world(proxy,10),pivot))
check('manual-complete-preserves-world-animation',all(close(world(control,t),matrix) for t,matrix in baseline.items()))
cmds.currentTime(10)
cmds.move(1,0,0,proxy,relative=True,worldSpace=True)
cmds.setKeyframe(proxy,attribute='translateX',time=10,value=cmds.getAttr(proxy+'.translateX'))
edited={time:world(control,time) for time in range(1,21)}
check('manual-pivot-edit-drives-controller',not close(edited[10],baseline[10]))
cmds.currentTime(10)
tool.bake_delete_reparent_proxy(start=1,end=20,nodes=[control])
check('manual-bake-preserves-edited-world-animation',all(close(world(control,t),matrix) for t,matrix in edited.items()))

fresh()
control=cmds.createNode('transform',name='cancelControl')
cmds.setKeyframe(control+'.translateY',time=1,value=1)
cmds.setKeyframe(control+'.translateY',time=20,value=4)
proxy=tool.prepare_manual_reparent_proxy(nodes=[control]).details[0]['proxy']
cmds.move(3,0,0,proxy,relative=True,worldSpace=True)
tool.cancel_manual_reparent_proxy(nodes=[proxy])
check('manual-cancel-removes-only-pending-proxy',not cmds.objExists(proxy) and tool._pending_proxy(control) is None)
check('manual-cancel-preserves-source-curves',bool(cmds.keyframe(control+'.translateY',query=True,keyframeCount=True)))
cmds.undo()
check('manual-cancel-undo-restores-pending-proxy',tool._pending_proxy(control) is not None)
cmds.redo()
check('manual-cancel-redo-removes-pending-proxy',tool._pending_proxy(control) is None)

fresh()
control=cmds.createNode('transform',name='keyedManual')
cmds.setKeyframe(control+'.translateX',time=1,value=2)
proxy=tool.prepare_manual_reparent_proxy(nodes=[control]).details[0]['proxy']
cmds.setKeyframe(proxy+'.translateX',time=5,value=3)
try:
    tool.complete_manual_reparent_proxy(nodes=[proxy])
except ValueError:
    check('manual-keyed-pending-proxy-rejected-before-writes',tool._pending_proxy(control)==proxy and bool(cmds.keyframe(control+'.translateX',query=True,keyframeCount=True)))
else:raise AssertionError('keyed pending proxy must be handled before completion')

report={'status':'passed','passed':passed,'host':'Maya2025-standalone','legacy_executed':False}
(ROOT/'reports/validation/batch017-reparent-relative-manual.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report,ensure_ascii=False))
