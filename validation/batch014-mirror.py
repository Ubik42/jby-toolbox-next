import sys,json,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features.jt_mirror import mirror_jt_rig
from ubik_maya_tools.features.jt_ribbon import create_jt_ribbon
from ubik_maya_tools.features.controller_library import _uid,_byid
report={'status':'running','passed':[]}
def scene():cmds.file(new=True,force=True)
def snapshot():return set(cmds.ls(long=True,uuid=True))
def equal(a,b):assert max(abs(x-y) for x,y in zip(a,b))<1e-4,(a,b)
def pos(n):return cmds.xform(n,q=True,ws=True,t=True)
def reflected(p,plane):p=list(p);p[{'YZ':0,'XZ':1,'XY':2}[plane]]*=-1;return p
def rig(side='l',position=(2,1,3)):
    root=cmds.createNode('transform',name=side+'_face_grp');cmds.xform(root,t=position,ro=(12,23,34))
    control=cmds.circle(name='ac_'+side+'_face',ch=False)[0];control=cmds.parent(control,root,relative=True)[0]
    bone=cmds.createNode('joint',name='jt_'+side+'_face_bind',parent=root)
    md=cmds.createNode('multiplyDivide',name=side+'_gain');cmds.setAttr(md+'.input2X',2);cmds.connectAttr(control+'.translateY',md+'.input1X');cmds.connectAttr(md+'.outputX',bone+'.translateY')
    return root,'|'+root+'|'+control,'|'+root+'|'+bone,md
def fails(fn):
    before=snapshot()
    try:fn()
    except (ValueError,RuntimeError):assert snapshot()==before
    else:raise AssertionError('Expected rejection')
try:
    for plane in ('YZ','XZ','XY'):
        scene();root,ctrl,bone,md=rig();before=snapshot();matrix=cmds.xform(root,q=True,ws=True,matrix=True);r=mirror_jt_rig(nodes=[root],plane=plane)
        equal(pos(r.node_map[bone]),reflected(pos(bone),plane));assert r.node_map[ctrl].endswith('ac_r_face') and r.node_map[md].endswith('r_gain')
        from maya.api import OpenMaya as om
        f=list(om.MMatrix());f[{'YZ':0,'XZ':1,'XY':2}[plane]*5]=-1
        equal(cmds.xform(r.node_map[bone],q=True,ws=True,matrix=True),list(om.MMatrix(cmds.xform(bone,q=True,ws=True,matrix=True))*om.MMatrix(f)))
        assert cmds.listConnections(r.node_map[bone]+'.translateY',s=True,d=False)[0]==r.node_map[md]
        cmds.setAttr(r.node_map[ctrl]+'.translateY',2);assert cmds.getAttr(r.node_map[bone]+'.translateY')==4 and cmds.getAttr(bone+'.translateY')==0
        equal(cmds.xform(root,q=True,ws=True,matrix=True),matrix);cmds.undo();cmds.undo();assert snapshot()==before;cmds.redo();assert cmds.objExists(r.root)
    report['passed'].append('three-world-planes-live-copied-input-graph-side-names-source-pose-complete-undo-redo')
    scene();p=cmds.createNode('transform',name='parent');cmds.xform(p,t=(4,5,6),ro=(15,25,35),s=(2,3,4));root,ctrl,bone,md=rig();root=cmds.parent(root,p)[0];root=cmds.ls(root,long=True)[0];bone=cmds.listRelatives(root,type='joint',fullPath=True)[0]
    r=mirror_jt_rig(nodes=[root]);equal(pos(r.node_map[bone]),reflected(pos(bone),'YZ'))
    report['passed'].append('parented-source-with-nonuniform-scale-offset-preserves-local-channels-world-reflection')
    scene();root,ctrl,bone,md=rig();cmds.setKeyframe(ctrl,attribute='translateY',time=1,value=0);cmds.setKeyframe(ctrl,attribute='translateY',time=10,value=3);cmds.currentTime(5)
    r=mirror_jt_rig(nodes=[root]);cmds.currentTime(10);assert cmds.getAttr(r.node_map[bone]+'.translateY')==6
    ac=cmds.listConnections(r.node_map[ctrl]+'.translateY',s=True,d=False,type='animCurve')[0];cmds.keyframe(ac,e=True,time=(10,10),valueChange=4);assert cmds.getAttr(r.node_map[bone]+'.translateY')==8 and cmds.getAttr(bone+'.translateY')==6
    report['passed'].append('copied-animation-time-evaluation-and-independent-key-edit')
    scene();ribbon=create_jt_ribbon(mode='empty',prefix='l_strap');cmds.setAttr(ribbon.root+'.translateX',5);r=mirror_jt_rig(nodes=[ribbon.root])
    for bone in ribbon.joints:equal(pos(r.node_map[bone]),reflected(pos(bone),'YZ'))
    old=pos(r.node_map[ribbon.joints[3]]);cmds.setAttr(r.node_map[ribbon.controls[1]]+'.translateX',1);assert max(abs(a-b) for a,b in zip(old,pos(r.node_map[ribbon.joints[3]])))>.1
    assert not cmds.cycleCheck(all=True,list=True)
    report['passed'].append('whole-jt-ribbon-copied-native-skin-follicles-independent-control-real-bind-motion')
    scene();parent=cmds.createNode('joint',name='l_skeleton');ribbon=create_jt_ribbon(mode='empty',prefix='l_strap',parent_joint=parent);cmds.setAttr(parent+'.translateX',5);r=mirror_jt_rig(nodes=[parent])
    for bone in ribbon.joints:equal(pos(r.node_map[bone]),reflected(pos(bone),'YZ'))
    old=pos(r.node_map[ribbon.joints[3]]);cmds.setAttr(r.node_map[ribbon.controls[1]]+'.translateX',1);assert max(abs(a-b) for a,b in zip(old,pos(r.node_map[ribbon.joints[3]])))>.1
    assert not cmds.cycleCheck(all=True,list=True)
    report['passed'].append('whole-jt-ribbon-parent-skeleton-matrix-driven-bind-joints-and-independent-control')
    for plane in ('YZ','XZ','XY'):
        scene();ribbon=create_jt_ribbon(mode='empty',prefix='l_strap');cmds.setAttr(ribbon.root+'.translateX',5);mesh=cmds.polyCube(w=.3,h=.4,d=.5,ch=False,name='l_boundMesh')[0];cmds.xform(mesh,ws=True,t=pos(ribbon.joints[3]));mesh=cmds.parent(mesh,ribbon.root,absolute=True)[0];mesh=cmds.ls(mesh,long=True)[0];cmds.skinCluster(ribbon.joints[3],mesh,toSelectedBones=True)
        old=[pos(v) for v in cmds.ls(mesh+'.vtx[*]',flatten=True)];r=mirror_jt_rig(nodes=[ribbon.root],plane=plane);newcvs=cmds.ls(r.node_map[mesh]+'.vtx[*]',flatten=True)
        for p,v in zip(old,newcvs):
            expected=reflected(p,plane);actual=pos(v)
            assert max(abs(a-b) for a,b in zip(actual,expected))<1e-4,(plane,actual,expected,cmds.xform(r.root,q=True,ws=True,matrix=True),cmds.xform(r.node_map[ribbon.joints[3]],q=True,ws=True,matrix=True))
        for control in (ribbon.controls[1],r.node_map[ribbon.controls[1]]):cmds.setAttr(control+'.translateX',1);cmds.setAttr(control+'.rotateX',20)
        for v,w in zip(cmds.ls(mesh+'.vtx[*]',flatten=True),newcvs):equal(pos(w),reflected(pos(v),plane))
    report['passed'].append('whole-ribbon-bind-joint-skinned-mesh-three-plane-full-vertex-reflection-at-rest-and-control-motion')
    scene();root=cmds.createNode('transform',name='l_constraints');control=cmds.circle(ch=False,name='ac_l_control')[0];control=cmds.parent(control,root,relative=True)[0];bone=cmds.createNode('joint',name='jt_l_bind',parent=root);cmds.setAttr(root+'.translateX',3);cmds.parentConstraint(control,bone,mo=True);cmds.scaleConstraint(control,bone,mo=True);control='|'+root+'|'+control;bone='|'+root+'|'+bone
    r=mirror_jt_rig(nodes=[root]);cmds.setAttr(r.node_map[control]+'.translateY',2);equal(pos(r.node_map[bone]),[-3,2,0]);equal(pos(bone),[3,0,0]);cmds.setAttr(r.node_map[control]+'.scale',2,2,2);equal([abs(v) for v in cmds.xform(r.node_map[bone],q=True,ws=True,s=True)],[2,2,2])
    report['passed'].append('copied-parent-and-scale-constraint-real-world-target-motion-source-unchanged')
    scene();cmds.select(clear=True);a=cmds.joint(name='jt_l_start',p=(2,0,0));b=cmds.joint(name='jt_l_middle',p=(4,1,0));c=cmds.joint(name='jt_l_end_bind',p=(6,0,0));handle,effector=cmds.ikHandle(startJoint=a,endEffector=c,solver='ikRPsolver',name='l_ikHandle');root=cmds.group(a,handle,name='l_ikRig');a=cmds.ls(a,long=True)[0];c=cmds.ls(c,long=True)[0];handle=cmds.ls(handle,long=True)[0]
    r=mirror_jt_rig(nodes=[root]);equal(pos(r.node_map[c]),reflected(pos(c),'YZ'));cmds.move(0,1,0,r.node_map[handle],r=True,ws=True);equal(pos(r.node_map[c]),[-6,1,0]);equal(pos(c),[6,0,0])
    report['passed'].append('copied-native-ik-handle-effector-and-solver-independent-mirrored-endpoint')
    # Mirror weights on a separate symmetric mesh. Source side weights remain.
    for plane,direction in [('YZ','positive_to_negative'),('XZ','positive_to_negative'),('XY','positive_to_negative'),('YZ','negative_to_positive')]:
        scene();axis={'YZ':0,'XZ':1,'XY':2}[plane];sign=1 if direction=='positive_to_negative' else -1
        root=cmds.createNode('transform',name=('l' if sign==1 else 'r')+'_face_grp');p=[0.,0.,0.];p[axis]=2*sign;cmds.xform(root,t=p)
        bone=cmds.createNode('joint',name=('jt_l' if sign==1 else 'jt_r')+'_face_bind',parent=root)
        center=cmds.createNode('joint',name='center');mesh=cmds.polyCube(w=4,h=4,d=4,ch=False)[0];cluster=cmds.skinCluster(bone,center,mesh,toSelectedBones=True)[0]
        cvs=cmds.ls(mesh+'.vtx[*]',flatten=True);source_cvs=[v for v in cvs if pos(v)[axis]*sign>0];target_cvs=[v for v in cvs if pos(v)[axis]*sign<0]
        for v in cvs:cmds.skinPercent(cluster,v,transformValue=[(bone,1 if v in source_cvs else 0),(center,0 if v in source_cvs else 1)])
        before=snapshot();weights=[cmds.skinPercent(cluster,v,q=True,value=True) for v in cvs]
        r=mirror_jt_rig(nodes=[root],skin=mesh,plane=plane,direction=direction);assert len(r.joints)==1;mirrored=r.joints[0]
        for v in target_cvs:assert cmds.skinPercent(cluster,v,q=True,transform=mirrored)>.999
        for v in source_cvs:assert cmds.skinPercent(cluster,v,q=True,transform=bone)>.999
        old=[pos(v) for v in target_cvs];cmds.move(0,1,0,mirrored,r=True,ws=True)
        for a,v in zip(old,target_cvs):equal(pos(v),[a[0],a[1]+1,a[2]])
        cmds.undo();cmds.undo();assert snapshot()==before
        for w,v in zip(weights,cvs):equal(cmds.skinPercent(cluster,v,q=True,value=True),w)
    report['passed'].append('three-plane-and-reverse-direction-influence-addition-actual-weight-mirror-source-preserved-real-mesh-deform-full-undo')
    report['status']='passed'
except Exception:report['status']='failed';report['error']=traceback.format_exc()
(ROOT/'reports/validation/batch014-mirror.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False));cmds.quit(force=True)
