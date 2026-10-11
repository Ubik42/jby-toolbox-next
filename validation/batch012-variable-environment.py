import sys,json,traceback,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from unittest.mock import patch
from ubik_maya_tools.features import variable_kinematics as vk
from ubik_maya_tools.features.deformer_rigs import _role
report={'status':'running','passed':[]}
def path():return cmds.curve(degree=3,point=[(0,0,0),(3,0,0),(6,0,0),(10,0,0)])
def p(node):return cmds.xform(node,q=True,ws=True,t=True)
def near(a,b,tol=2e-4):assert max(abs(x-y) for x,y in zip(a,b))<tol,(a,b)
def reject(action,kwargs,kind=ValueError):
    before=set(cmds.ls(uuid=True));selection=cmds.ls(sl=True,long=True)
    try:action(**kwargs)
    except kind:pass
    else:raise AssertionError('invalid input accepted')
    assert set(cmds.ls(uuid=True))==before;assert cmds.ls(sl=True,long=True)==selection
try:
    for action in (vk.create_variable_fk,vk.create_variable_ik):
        cmds.file(new=True,force=True);curve=path();cmds.setAttr(curve+'.translate',3,2,-4);cmds.setAttr(curve+'.rotate',20,30,40);cmds.setAttr(curve+'.scale',2,1.5,3)
        shape=cmds.listRelatives(curve,shapes=True,fullPath=True)[0];a=cmds.pointPosition(curve+'.cv[0]',world=True);b=cmds.pointPosition(curve+'.cv[3]',world=True)
        result=action(segments=8,control_count=2,nodes=[curve]);near(p(result.joints[0][0]),a);near(p(result.joints[0][-1]),b)
        rest=[p(j) for j in result.joints[0]];master=result.masters[0];cmds.setAttr(master+'.scale',2,2,2)
        for old,joint in zip(rest,result.joints[0]):near(p(joint),[a[i]+2*(old[i]-a[i]) for i in range(3)])
        cmds.undo();cmds.setAttr(master+'.rotateY',40);assert math.dist(p(result.joints[0][-1]),rest[-1])>1;cmds.undo()
        assert cmds.pointPosition(curve+'.cv[3]',world=True)==b
    report['passed'].append('both-modes-transformed-source-rest-master-uniform-scale-rotation-and-source-preservation')
    cmds.file(new=True,force=True);curve=path();result=vk.create_variable_fk(segments=8,control_count=3,nodes=[curve]);mesh=cmds.polyPlane(width=10,height=2,subdivisionsX=8,subdivisionsY=2)[0];cmds.setAttr(mesh+'.translateX',5)
    skin=cmds.skinCluster(result.joints[0],mesh,toSelectedBones=True,maximumInfluences=2)[0];before=cmds.pointPosition(mesh+'.vtx[13]',world=True)
    control=result.controls[1];cmds.setAttr(control+'.falloff',5);cmds.setAttr(control+'.rotateZ',30);assert math.dist(cmds.pointPosition(mesh+'.vtx[13]',world=True),before)>.1;cmds.undo();near(cmds.pointPosition(mesh+'.vtx[13]',world=True),before)
    report['passed'].append('generated-output-joints-skin-real-mesh-deformation-and-rotation-undo')
    cmds.file(new=True,force=True);cmds.namespace(add='hero');cmds.namespace(set='hero');a=path();b=path();cmds.setAttr(b+'.translateY',4);cmds.select(a,b)
    result=vk.create_variable_ik(segments=4,control_count=1,prefix='hero:variable');assert len(result.metadata)==2 and len(result.joints)==2;assert cmds.ls(sl=True,long=True)==cmds.ls([a,b],long=True)
    control=cmds.rename(result.curve_controls[-1],':hero:renamed');cmds.setAttr(control+'.translateY',2);assert p(result.joints[1][-1])[1]>5.9
    cmds.namespace(set=':');report['passed'].append('multiple-sources-single-control-namespace-selection-restore-and-renamed-live-control')
    cmds.file(new=True,force=True);curve=path();reject(vk.create_variable_fk,dict(segments=2,nodes=[curve]));reject(vk.create_variable_ik,dict(control_count=0,nodes=[curve]));cmds.lockNode(curve,lock=True);reject(vk.create_variable_fk,dict(nodes=[curve]));cmds.lockNode(curve,lock=False)
    cmds.select(curve);original=vk._weight;calls=[0]
    def fail(*args,**kwargs):
        calls[0]+=1
        if calls[0]==4:raise RuntimeError('injected partial rig failure')
        return original(*args,**kwargs)
    with patch.object(vk,'_weight',side_effect=fail):reject(vk.create_variable_ik,dict(segments=4),RuntimeError)
    report['passed'].append('invalid-count-lock-and-partial-native-rig-failure-restores-all-nodes-selection')
    report['status']='passed'
except Exception:
    report['status']='failed';report['error']=traceback.format_exc()
    if 'result' in locals() and all(cmds.objExists(j) for j in result.joints[0]):report['diagnostic']={'action':action.__name__,'rest':rest,'output':[p(j) for j in result.joints[0]],'drivers':[p(j) for j in result.drivers[0]],'master':cmds.xform(master,q=True,ws=True,matrix=True)}
(ROOT/'reports/validation/batch012-variable-environment.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False));maya.standalone.uninitialize()
if report['status']!='passed':raise SystemExit(1)
