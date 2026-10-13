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
def pose(node,time):
    cmds.currentTime(time)
    return cmds.xform(node,query=True,worldSpace=True,matrix=True)
def close(a,b,tolerance=2e-3):return max(abs(x-y) for x,y in zip(a,b))<tolerance
def fresh():
    cmds.file(new=True,force=True)
    cmds.undoInfo(state=True,infinity=True)
    cmds.playbackOptions(animationStartTime=1,animationEndTime=20)

fresh()
root=cmds.createNode('transform',name='root')
cmds.setAttr(root+'.translate',8,2,-3)
cmds.setAttr(root+'.scale',-1,1.3,.8)
cmds.setKeyframe(root+'.rotateY',time=1,value=0)
cmds.setKeyframe(root+'.rotateY',time=20,value=35)
control=cmds.createNode('joint',name='control',parent=root)
cmds.setAttr(control+'.jointOrient',12,25,-8)
cmds.setAttr(control+'.rotateAxis',3,7,4)
cmds.setAttr(control+'.rotateOrder',4)
cmds.setKeyframe(control+'.translateX',time=1,value=2)
cmds.setKeyframe(control+'.translateX',time=20,value=5)
tool.prepare_space_controls(nodes=[control])
source=ROOT/'local/space-reference-bake-source.ma'
host=ROOT/'local/space-reference-bake-host.ma'
cmds.file(rename=str(source));cmds.file(save=True,type='mayaAscii',force=True)
fresh()
cmds.file(str(source),reference=True,namespace='hero')
control=cmds.ls('hero:control',long=True)[0]
handle,snap=tool._control_nodes(control)
source_curve=cmds.listConnections(control+'.translateX',source=True,destination=False,type='animCurve')[0]
outside={t:pose(control,t) for t in (0,21)}
driver=cmds.createNode('transform',name='driver')
for t,x in ((1,0),(20,15)):cmds.setKeyframe(driver+'.translateX',time=t,value=x)
cmds.currentTime(5)
tool.switch_parent_space(target=driver,nodes=[control])
samples={t:pose(control,t) for t in range(1,21)}
cmds.currentTime(10)
result=tool.destroy_parent_space(mode='bake',start=1,end=20,nodes=[control])
layer=result.details[0]['layer']
check('reference-bake-preserves-prepared-hierarchy',cmds.objExists(handle) and cmds.objExists(snap) and tool._constraint(handle) is None)
check('reference-bake-creates-local-override-layer',cmds.objExists(layer) and cmds.animLayer(layer,query=True,override=True) and not cmds.referenceQuery(layer,isNodeReferenced=True))
check('reference-bake-keeps-source-curve',cmds.objExists(source_curve) and cmds.referenceQuery(source_curve,isNodeReferenced=True))
check('reference-bake-restores-current-time',cmds.currentTime(query=True)==10)
check('reference-bake-cleans-temporary-duplicate',not cmds.ls('ubikSpaceBakeSample*'))
cmds.undo()
check('reference-bake-undo-restores-constraint-and-removes-layer',tool._constraint(handle) is not None and not cmds.objExists(layer))
cmds.redo()
check('reference-bake-redo-restores-layer-and-removes-constraint',tool._constraint(handle) is None and cmds.objExists(layer))
check('reference-bake-preserves-world-samples',all(close(pose(control,t),matrix) for t,matrix in samples.items()))
check('reference-bake-keeps-original-outside-range',all(close(pose(control,t),matrix) for t,matrix in outside.items()))
cmds.file(rename=str(host));cmds.file(save=True,type='mayaAscii',force=True)
fresh()
cmds.file(str(host),open=True,force=True)
control=cmds.ls('hero:control',long=True)[0]
handle,snap=tool._control_nodes(control)
check('reference-bake-survives-save-reopen',cmds.objExists(layer) and tool._constraint(handle) is None and all(close(pose(control,t),matrix) for t,matrix in samples.items()))

report={'status':'passed','passed':passed,'host':'Maya2025-standalone','legacy_executed':False}
(ROOT/'reports/validation/batch017-space-reference-bake.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report,ensure_ascii=False))

