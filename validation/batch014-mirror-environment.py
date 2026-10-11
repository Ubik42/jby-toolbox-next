import sys,json,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features.jt_mirror import mirror_jt_rig
from ubik_maya_tools.features.controller_library import _uid,_byid
from ubik_maya_tools.features.jt_controllers import create_curve_joint_controls
report={'status':'running','passed':[]}
def scene():cmds.file(new=True,force=True)
def snapshot():return set(cmds.ls(long=True,uuid=True))
def pos(n):return cmds.xform(n,q=True,ws=True,t=True)
def equal(a,b):assert max(abs(x-y) for x,y in zip(a,b))<1e-4,(a,b)
def fails(fn):
    before=snapshot()
    try:fn()
    except (ValueError,RuntimeError):assert snapshot()==before
    else:raise AssertionError('Expected rejection')
try:
    scene();roots=[cmds.createNode('transform',name=n) for n in ('l_a','l_b')];source=cmds.createNode('transform',name='l_driver');md=cmds.createNode('multiplyDivide',name='l_sharedGain');cmds.connectAttr(source+'.translateX',md+'.input1X');cmds.setAttr(md+'.input2X',2)
    for root in roots:cmds.connectAttr(md+'.outputX',root+'.translateX')
    r=mirror_jt_rig(nodes=roots);assert len(r.roots)==2;cmds.setAttr(r.node_map['|l_driver']+'.translateX',3)
    for old in roots:equal(pos(r.node_map['|'+old]),[-6,0,0]);assert pos(old)==[0,0,0]
    assert cmds.listConnections(r.roots[0]+'.translateX',s=True,d=False)==cmds.listConnections(r.roots[1]+'.translateX',s=True,d=False)
    report['passed'].append('multiple-selected-roots-shared-copied-utility-and-external-input-dag-independent-motion')
    scene();external=cmds.createNode('transform',name='external');driver=cmds.createNode('transform',name='l_driver',parent=external);unused=cmds.createNode('transform',name='unusedSibling',parent=external);root=cmds.createNode('transform',name='l_rig');cmds.connectAttr(driver+'.translateY',root+'.translateY')
    r=mirror_jt_rig(nodes=[root]);assert '|external|l_driver' in r.node_map;cmds.setAttr(r.node_map['|external|l_driver']+'.translateY',4);equal(pos(r.roots[0]),[0,4,0])
    report['passed'].append('upstream-dag-parent-chain-with-unselected-sibling-correspondence')
    scene();root=cmds.createNode('transform',name='l_body');bone=cmds.createNode('joint',name='jt_l_body_bind',parent=root);mesh=cmds.polyCube(w=1,h=1,d=1,ch=False,name='l_mesh')[0];mesh=cmds.parent(mesh,root,relative=True)[0];cluster=cmds.skinCluster(bone,mesh,toSelectedBones=True)[0];cmds.setAttr(root+'.translateX',3)
    r=mirror_jt_rig(nodes=[root]);newmesh=r.node_map['|l_body|l_mesh'];old=[pos(v) for v in cmds.ls('|l_body|l_mesh.vtx[*]',flatten=True)];newcvs=cmds.ls(newmesh+'.vtx[*]',flatten=True)
    for p,v in zip(old,newcvs):equal(pos(v),[-p[0],p[1],p[2]])
    newbone=r.node_map['|l_body|jt_l_body_bind'];cmds.setAttr(newbone+'.translateY',1)
    for p,v in zip(old,newcvs):equal(pos(v),[-p[0],p[1]+1,p[2]])
    assert not cmds.cycleCheck(all=True,list=True)
    report['passed'].append('copied-standard-skin-history-normalized-global-reflection-no-double-transform-real-mesh-motion')
    scene();curve=cmds.curve(d=1,p=[(2,0,0),(4,0,0),(4,0,4)],name='l_path');j=create_curve_joint_controls(curve=curve,prefix='jt_l_path');r=mirror_jt_rig(nodes=j.groups)
    for bone in j.joints:equal(pos(r.node_map[bone]),[-pos(bone)[0],pos(bone)[1],pos(bone)[2]])
    newcurve=r.node_map['|l_path'];cmds.xform(newcurve+'.cv[2]',os=True,t=(4,0,8));assert pos(r.node_map[j.joints[1]])[2]>pos(j.joints[1])[2],(pos(r.node_map[j.joints[1]]),pos(j.joints[1]),newcurve)
    report['passed'].append('world-motion-path-input-curve-clone-follow-positions-and-independent-cv-edit')
    for plane,axis in [('YZ',0),('XZ',1),('XY',2)]:
        scene();curve=cmds.curve(d=1,p=[(2,0,0),(4,0,0),(4,0,4)],name='l_path');j=create_curve_joint_controls(curve=curve,prefix='jt_l_path');mesh=cmds.polyCube(w=.2,h=.3,d=.4,ch=False,name='l_boundMesh')[0];cmds.xform(mesh,ws=True,t=pos(j.joints[1]));mesh=cmds.parent(mesh,j.groups[1],absolute=True)[0];mesh=cmds.ls(mesh,long=True)[0];cmds.skinCluster(j.joints[1],mesh,toSelectedBones=True);old=[pos(v) for v in cmds.ls(mesh+'.vtx[*]',flatten=True)]
        r=mirror_jt_rig(nodes=j.groups,plane=plane)
        for p,v in zip(old,cmds.ls(r.node_map[mesh]+'.vtx[*]',flatten=True)):
            expected=p[:];expected[axis]*=-1;equal(pos(v),expected)
    report['passed'].append('world-motion-path-skeleton-skinned-mesh-three-plane-full-vertex-reflection')
    scene();root=cmds.createNode('transform',name='ac_L_face');child=cmds.createNode('transform',name='clavicle',parent=root);r=mirror_jt_rig(nodes=[root]);assert r.roots[0].endswith('ac_R_face') and r.node_map['|ac_L_face|clavicle'].endswith('clavicle')
    scene();cmds.namespace(add='hero');cmds.namespace(set='hero');root=cmds.createNode('transform',name='hero:left_eye');cmds.xform(root,t=(2,3,4));r=mirror_jt_rig(nodes=[root],search='left',replacement='right',prefix='hero:mirror');assert r.roots[0].endswith('hero:right_eye');equal(pos(r.roots[0]),[-2,3,4]);cmds.namespace(set=':')
    report['passed'].append('whole-side-token-uppercase-safe-names-custom-replacement-current-namespace')
    scene();root=cmds.createNode('transform',name='l_face');cmds.xform(root,t=(2,0,0));path=ROOT/'local/mirror-reference.ma';cmds.file(rename=str(path));cmds.file(save=True,type='mayaAscii',force=True);scene();cmds.file(str(path),reference=True,namespace='ref');r=mirror_jt_rig(nodes=['ref:l_face']);assert cmds.referenceQuery('ref:l_face',isNodeReferenced=True) and not cmds.referenceQuery(r.roots[0],isNodeReferenced=True);equal(pos(r.roots[0]),[-2,0,0])
    report['passed'].append('referenced-source-read-only-native-local-copy')
    scene();root=cmds.createNode('transform',name='l_face');cmds.setAttr(root+'.translateX',2);cmds.setAttr(root+'.translateX',lock=True);cmds.lockNode(root,lock=True);r=mirror_jt_rig(nodes=[root]);equal(pos(r.roots[0]),[-2,0,0]);assert cmds.getAttr(r.roots[0]+'.translateX',lock=True) and cmds.lockNode(root,q=True,lock=True)[0]
    report['passed'].append('locked-source-node-and-channel-preserved-with-owned-copy-parent-offset')
    scene();root=cmds.createNode('transform',name='l_root');child=cmds.createNode('joint',name='jt_l_bind',parent=root);r=mirror_jt_rig(nodes=[root,child],bind_joints='|l_root|jt_l_bind');assert len(r.roots)==1 and len(r.joints)==1
    scene();root=cmds.createNode('transform',name='l_root');cmds.instance(root);fails(lambda:mirror_jt_rig(nodes=[root]));scene();fails(lambda:mirror_jt_rig(nodes=[]));fails(lambda:mirror_jt_rig(nodes=['persp'],plane='bad'))
    scene();root=cmds.createNode('transform',name='l_root');missing=cmds.createNode('joint',name='elsewhere');fails(lambda:mirror_jt_rig(nodes=[root],bind_joints=missing));assert cmds.objExists(root)
    report['passed'].append('ancestor-selection-deduplication-explicit-bind-joints-instances-empty-invalid-plane-missing-bind-atomic-rollback')
    scene();root=cmds.createNode('transform',name='l_root');bone=cmds.createNode('joint',name='jt_l_bind',parent=root);mesh=cmds.polyCube(ch=False)[0];skin=cmds.skinCluster(bone,mesh,toSelectedBones=True)[0];cmds.setAttr(bone+'.lockInfluenceWeights',True);fails(lambda:mirror_jt_rig(nodes=[root],skin=mesh));cmds.setAttr(bone+'.lockInfluenceWeights',False);cmds.lockNode(skin,lock=True);fails(lambda:mirror_jt_rig(nodes=[root],skin=mesh))
    report['passed'].append('locked-influence-weights-and-locked-skin-rejected-before-scene-write')
    report['status']='passed'
except Exception:report['status']='failed';report['error']=traceback.format_exc()
(ROOT/'reports/validation/batch014-mirror-environment.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False));cmds.quit(force=True)
