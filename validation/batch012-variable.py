"""Variable FK/IK actual influence, curve deformation, stretch and Undo."""
import sys,json,math,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features.variable_kinematics import create_variable_fk,create_variable_ik,influence
from ubik_maya_tools.features.deformer_rigs import _role
report={'status':'running','passed':[]}
def path(curved=False):return cmds.curve(degree=3,point=[(0,0,0),(3,2 if curved else 0,0),(6,3 if curved else 0,0),(10,0,0)])
def p(node):return cmds.xform(node,query=True,worldSpace=True,translation=True)
def near(a,b,tol=1e-4):assert max(abs(x-y) for x,y in zip(a,b))<tol,(a,b)
try:
    cmds.file(new=True,force=True);curve=path();cmds.select(curve);before=set(cmds.ls(uuid=True));result=create_variable_fk(segments=8,control_count=2)
    assert len(result.joints[0])==9 and len(result.controls)==2;near(p(result.joints[0][0]),[0,0,0]);near(p(result.joints[0][-1]),[10,0,0])
    nodes=set(cmds.ls(uuid=True));cmds.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo();assert set(cmds.ls(uuid=True))==nodes
    report['passed'].append('FK-rest-full-creation-undo-redo-and-original-selection')
    control=result.controls[0];cmds.setAttr(control+'.position',5);cmds.setAttr(control+'.falloff',4)
    near([cmds.getAttr(control+'.minPos'),cmds.getAttr(control+'.maxPos')],[.1,.9])
    assert abs(p(control)[0]-5)<1e-4,p(control)
    assert len(cmds.skinCluster(_role(result.metadata[0],'referenceSkin')[0],q=True,influence=True))==9
    cmds.setAttr(control+'.rotateZ',20)
    weights=_role(result.metadata[0],'weights')[:9]
    for joint,weight in zip(result.drivers[0],weights):
        param=cmds.getAttr(joint+'.parameter');assert abs(cmds.getAttr(weight+'.outColorR')-influence(param,5,4))<1e-6
    assert p(result.joints[0][-1])[1]>.1
    cmds.undo();near(p(result.joints[0][-1]),[10,0,0]);cmds.setAttr(result.masters[0]+'.length',1.5);assert p(result.joints[0][-1])[0]>12
    report['passed'].append('FK-triangular-live-position-falloff-rotation-actual-chain-bending-length-and-undo')
    cmds.file(new=True,force=True);curve=path(True);result=create_variable_fk(segments=8,control_count=1);assert len(result.controls)==1
    rest=[p(j) for j in result.joints[0]];cmds.setAttr(result.masters[0]+'.translateY',3)
    for old,joint in zip(rest,result.joints[0]):near(p(joint),[old[0],old[1]+3,old[2]])
    cmds.undo();report['passed'].append('curved-FK-single-parametric-control-and-master-translation')
    cmds.file(new=True,force=True);curve=path();before=set(cmds.ls(uuid=True));result=create_variable_ik(segments=8,control_count=2)
    near(p(result.joints[0][-1]),[10,0,0]);assert len(result.curve_controls)==4;rest=[p(j) for j in result.joints[0]]
    control=result.curve_controls[2];cmds.setAttr(control+'.translateY',3);assert max(abs(p(j)[1]-old[1]) for j,old in zip(result.joints[0],rest))>.5
    cmds.undo()
    for old,joint in zip(rest,result.joints[0]):near(p(joint),old)
    cmds.setAttr(result.controls[0]+'.position',5);cmds.setAttr(result.controls[0]+'.falloff',5);cmds.setAttr(result.controls[0]+'.rotateX',45)
    assert any(abs(cmds.xform(j,q=True,ws=True,rotation=True)[0])>5 for j in result.joints[0]);cmds.undo()
    report['passed'].append('IK-rest-per-CV-controls-actual-curve-chain-deformation-local-twist-and-undo')
    cmds.setAttr(result.curve_controls[-1]+'.translateX',5);stretched=p(result.joints[0][-1])[0];assert stretched>14.9
    cmds.setAttr(result.masters[0]+'.stretch',0);assert p(result.joints[0][-1])[0]<11
    cmds.undo();assert p(result.joints[0][-1])[0]>14.9
    report['passed'].append('IK-live-stretch-blend-zero-and-full-extension')
    scene=ROOT/'local/maya2025-validation/variable-ik.ma';cmds.file(rename=str(scene));cmds.file(save=True,type='mayaAscii',force=True);cmds.file(new=True,force=True);cmds.file(str(scene),open=True,force=True)
    meta=next(n for n in cmds.ls(type='network') if cmds.attributeQuery('ubikRigType',node=n,exists=True) and cmds.getAttr(n+'.ubikRigType')=='variable-kinematics-v1')
    assert len(_role(meta,'joints'))==9;control=_role(meta,'curveControls')[1];old=p(_role(meta,'joints')[3]);cmds.setAttr(control+'.translateZ',2);assert abs(p(_role(meta,'joints')[3])[2]-old[2])>.1;cmds.undo()
    assert not cmds.cycleCheck(all=True,list=True)
    report['passed'].append('saved-native-IK-scene-reopen-live-curve-control-and-no-cycle')
    report['status']='passed'
except Exception:report['status']='failed';report['error']=traceback.format_exc()
(ROOT/'reports/validation/batch012-variable.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False));maya.standalone.uninitialize()
if report['status']!='passed':raise SystemExit(1)
