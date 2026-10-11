"""Configure and match a separate native rig with custom control offsets."""
import json,sys,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features.ikfk_match import configure_ikfk_matching,switch_ikfk
report={'status':'failed','passed':[]}
try:
    cmds.file(new=True,force=True); cmds.select(clear=True)
    bind=[cmds.joint(name='externalBind'+str(i),position=p) for i,p in enumerate([(0,0,0),(3,1,0),(6,0,0)])]
    cmds.joint(bind[0],edit=True,orientJoint='xyz',secondaryAxisOrient='yup',children=True,zeroScaleOrient=True)
    def duplicate_chain(prefix):
        root=cmds.duplicate(bind[0],renameChildren=True)[0]
        chain=[root]; chain.append(cmds.listRelatives(root,children=True,type='joint',fullPath=True)[0])
        chain.append(cmds.listRelatives(chain[-1],children=True,type='joint',fullPath=True)[0])
        ids=[cmds.ls(j,uuid=True)[0] for j in chain]
        for i,uid in enumerate(ids): cmds.rename(cmds.ls(uid,long=True)[0],prefix+str(i))
        return [cmds.ls(uid,long=True)[0] for uid in ids]
    fk=duplicate_chain('externalFK'); ik=duplicate_chain('externalIK')
    controls=[]; previous=None
    for i,joint in enumerate(fk):
        c=cmds.circle(name='externalFKControl'+str(i),normal=(1,0,0),constructionHistory=False)[0]
        uid=cmds.ls(c,uuid=True)[0]; group=cmds.group(c,name=c+'Group')
        cmds.delete(cmds.parentConstraint(joint,group))
        if previous: cmds.parent(group,previous,absolute=True)
        c=cmds.ls(uid,long=True)[0]; cmds.parentConstraint(c,joint,maintainOffset=True)
        cmds.addAttr(c,longName='length',attributeType='double',defaultValue=5,keyable=True)
        controls.append(uid); previous=c
    controls=[cmds.ls(uid,long=True)[0] for uid in controls]
    ik_control=cmds.circle(name='externalIKControl',constructionHistory=False)[0]
    cmds.xform(ik_control,worldSpace=True,translation=(6,0,0),rotation=(0,0,25))
    pole=cmds.circle(name='externalPole',constructionHistory=False)[0]; cmds.xform(pole,worldSpace=True,translation=(3,4,0))
    handle=cmds.ikHandle(startJoint=ik[0],endEffector=ik[-1],solver='ikRPsolver')[0]
    cmds.parentConstraint(ik_control,handle,maintainOffset=True); cmds.orientConstraint(ik_control,ik[-1],maintainOffset=True)
    cmds.poleVectorConstraint(pole,handle)
    switch=cmds.circle(name='externalSwitch',constructionHistory=False)[0]
    cmds.addAttr(switch,longName='blend',attributeType='double',minValue=0,maxValue=10,keyable=True)
    ratio=cmds.createNode('multDoubleLinear'); cmds.setAttr(ratio+'.input2',.1); cmds.connectAttr(switch+'.blend',ratio+'.input1')
    inverse=cmds.createNode('reverse'); cmds.connectAttr(ratio+'.output',inverse+'.inputX')
    for a,b,c in zip(fk,ik,bind):
        constraint=cmds.parentConstraint(a,b,c,maintainOffset=False)[0]; cmds.setAttr(constraint+'.interpType',2)
        weights=cmds.parentConstraint(constraint,q=True,weightAliasList=True)
        cmds.connectAttr(inverse+'.outputX',constraint+'.'+weights[0]); cmds.connectAttr(ratio+'.output',constraint+'.'+weights[1])
    configure_ikfk_matching(controller=switch,ik_control=ik_control,pole_control=pole,fk_controls=controls,joints=bind,attribute='blend')
    report['passed'].append('separate-rig-custom-role-configuration')
    cmds.setAttr(ik_control+'.translateY',.5); cmds.setAttr(switch+'.blend',10); cmds.setAttr(switch+'.ikfkSwitch',0)
    before=[cmds.xform(j,q=True,ws=True,matrix=True) for j in bind]
    def error():
        return max(abs(a-b) for j,matrix in zip(bind,before) for a,b in zip(cmds.xform(j,q=True,ws=True,matrix=True),matrix))
    switch_ikfk(switch,'fk',key=True); assert error()<1e-4
    assert all(cmds.getAttr(c+'.length')==5 for c in controls)
    report['passed'].append('IK-to-FK-retains-pose-and-unrelated-length-attributes')
    cmds.undo(); assert cmds.getAttr(switch+'.blend')==10; assert error()<1e-4
    cmds.redo(); assert cmds.getAttr(switch+'.blend')==0; assert error()<1e-4
    report['passed'].append('external-keyed-match-undo-redo')
    switch_ikfk(switch,'ik'); assert error()<1e-4
    report.update(status='passed',matrix_error=error())
    report['passed'].append('FK-to-IK-retains-offset-control-pose')
except Exception: report['error']=traceback.format_exc()
finally:
    (ROOT/'reports/validation/batch009-external.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))
    maya.standalone.uninitialize()
