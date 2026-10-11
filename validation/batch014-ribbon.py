import sys, json, traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features.jt_ribbon import create_jt_ribbon
from ubik_maya_tools.features.controller_library import _uid,_byid
report={'status':'running','passed':[]}
def scene():cmds.file(new=True,force=True)
def pos(n):return cmds.xform(n,q=True,ws=True,t=True)
def equal(a,b):assert max(abs(x-y) for x,y in zip(a,b))<1e-4,(a,b)
def fails(fn):
    before=set(cmds.ls(uuid=True))
    try:fn()
    except (ValueError,RuntimeError):assert set(cmds.ls(uuid=True))==before
    else:raise AssertionError('Expected rejection')
try:
    scene();before=set(cmds.ls(uuid=True));r=create_jt_ribbon(mode='empty')
    assert len(r.joints)==6 and len(r.drivers)==3 and len(r.controls)==3
    assert {_uid(n) for n in cmds.skinCluster(r.skin,q=True,influence=True)}=={_uid(n) for n in r.drivers}
    points=[pos(n) for n in r.joints];assert abs(points[-1][0]-points[0][0])>5.9,points
    assert len(cmds.ls(type='follicle'))==6 and not cmds.cycleCheck(all=True,list=True)
    cmds.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo();assert cmds.objExists(r.surface)
    report['passed'].append('empty-ribbon-length-axis-full-skeleton-native-network-complete-undo-redo')
    scene();r=create_jt_ribbon(mode='empty',create_controls=False)
    points=[pos(n) for n in r.joints]
    for n in r.drivers:cmds.move(0,2,0,n,r=True,ws=True)
    for old,n in zip(points,r.joints):equal(pos(n),[old[0],old[1]+2,old[2]])
    cvs=cmds.ls(r.surface+'.cv[*][*]',flatten=True)
    for cv in cvs:assert abs(sum(cmds.skinPercent(r.skin,cv,q=True,value=True))-1)<1e-5
    report['passed'].append('native-driver-skin-deformation-live-follicle-joints-normalized-cv-weights')
    scene();curve=cmds.curve(d=3,p=[(-3,0,0),(-1,0,0),(1,0,0),(3,0,0)]);cmds.xform(curve,t=(2,3,4),ro=(0,0,20),s=(1.2,1.3,1))
    original=[cmds.xform(cv,q=True,ws=True,t=True) for cv in cmds.ls(curve+'.cv[*]',flatten=True)]
    r=create_jt_ribbon(source=curve,mode='curve',width=.8)
    assert original==[cmds.xform(cv,q=True,ws=True,t=True) for cv in cmds.ls(curve+'.cv[*]',flatten=True)]
    equal(pos(r.joints[0]),original[0]);equal(pos(r.joints[-1]),original[-1]);assert r.base_curve
    report['passed'].append('transformed-source-curve-preserved-original-loft-length-axis-world-endpoints')
    scene();curve=cmds.curve(d=3,p=[(-3,0,0),(-1,0,0),(1,0,0),(3,0,0)]);uid=_uid(curve);before=set(cmds.ls(uuid=True));r=create_jt_ribbon(source=curve,keep_curve=False)
    assert not cmds.ls(uid) and not r.base_curve;cmds.undo();assert set(cmds.ls(uuid=True))==before
    report['passed'].append('explicit-curve-removal-and-complete-source-undo')
    scene();surface=cmds.nurbsPlane(w=8,lr=.1,u=8,v=1,ch=False)[0];uid=_uid(surface);cmds.xform(surface,t=(1,2,3),ro=(10,20,30));before=cmds.xform(surface,q=True,ws=True,matrix=True)
    r=create_jt_ribbon(source=surface,mode='surface');assert _uid(r.surface)==uid;equal(cmds.xform(r.surface,q=True,ws=True,matrix=True),before)
    assert len(r.joints)==6 and r.base_curve
    equal(pos(r.base_curve+'.cv[0]'),pos(r.joints[0]))
    equal(pos(cmds.ls(r.base_curve+'.cv[*]',flatten=True)[-1]),pos(r.joints[-1]))
    report['passed'].append('existing-nurbs-surface-uuid-and-world-pose-preserved-native-skin')
    for method in ('parent','point','parent_constraint','orient','connect'):
        scene();r=create_jt_ribbon(mode='empty',control_method=method,control_style='surface_sphere',scale_constraint=True)
        assert all(cmds.nodeType(cmds.listRelatives(n,shapes=True)[0])=='nurbsSurface' for n in r.controls)
        cv=cmds.ls(r.surface+'.cv[*][0]',flatten=True)[4]
        sample=cv if method=='orient' else r.joints[3]
        old=pos(sample);cmds.setAttr(r.controls[1]+('.rotateX' if method=='orient' else '.translateX'),20 if method=='orient' else 1)
        assert max(abs(a-b) for a,b in zip(old,pos(sample)))>.01,(method,old,pos(sample))
        assert not cmds.cycleCheck(all=True,list=True)
    report['passed'].append('five-controller-drive-modes-actual-nurbs-sphere-control-real-skin-motion-no-cycle')
    scene();parent=cmds.createNode('joint',name='skeleton');cmds.xform(parent,t=(3,4,5),ro=(10,20,30),s=(1.2,1.3,1.4));r=create_jt_ribbon(mode='empty',parent_joint=parent)
    assert all(cmds.listRelatives(j,parent=True,fullPath=True)[0]=='|'+parent for j in r.joints), (parent, r.joints)
    points=[pos(j) for j in r.joints];cmds.move(1,2,3,parent,r=True,ws=True)
    for old,j in zip(points,r.joints):equal(pos(j),[old[0]+1,old[1]+2,old[2]+3])
    before=pos(r.joints[3]);cmds.setAttr(r.controls[1]+'.translateX',1);assert max(abs(a-b) for a,b in zip(before,pos(r.joints[3])))>.1
    assert not cmds.cycleCheck(all=True,list=True)
    report['passed'].append('parent-skeleton-nonuniform-initial-scale-direct-bind-children-world-follow-single-parent-motion-controls')
    scene();r=create_jt_ribbon(mode='empty');mesh=cmds.polyCube(w=.3,h=.3,d=.3,ch=False)[0]
    cmds.xform(mesh,ws=True,t=pos(r.joints[3]));cmds.skinCluster(r.joints[3],mesh,toSelectedBones=True)
    old=[pos(cv) for cv in cmds.ls(mesh+'.vtx[*]',flatten=True)]
    cmds.xform(r.root,t=(2,3,4),ro=(12,23,34),s=(2,2,2))
    from maya.api import OpenMaya as om
    matrix=om.MMatrix(cmds.xform(r.root,q=True,ws=True,matrix=True))
    for p,cv in zip(old,cmds.ls(mesh+'.vtx[*]',flatten=True)):equal(pos(cv),list(om.MPoint(p)*matrix)[:3])
    assert not cmds.cycleCheck(all=True,list=True)
    report['passed'].append('bind-joint-drives-real-mesh-global-root-translation-rotation-uniform-scale-without-double-transform')
    for axis in 'XYZ':
        scene();r=create_jt_ribbon(mode='empty',direction=axis,length=10,width=2,create_controls=False)
        box=cmds.exactWorldBoundingBox(r.surface);dimensions=sorted(box[i+3]-box[i] for i in range(3));equal(dimensions,[0,2,10])
    report['passed'].append('three-empty-plane-normal-axes-honor-width-and-length')
    scene();cmds.namespace(add='hero');cmds.namespace(set='hero');r=create_jt_ribbon(mode='empty',prefix='hero:strap');assert r.root.startswith('|hero:') and all(n.rsplit('|',1)[-1].startswith('hero:') for n in r.joints)
    cmds.namespace(set=':');r2=create_jt_ribbon(mode='empty',prefix='hero:strap');assert r2.root!=r.root
    report['passed'].append('namespace-current-namespace-and-existing-rig-name-collisions')
    scene();fails(lambda:create_jt_ribbon(bind_count=1));fails(lambda:create_jt_ribbon(driver_count=1));fails(lambda:create_jt_ribbon(width=0));fails(lambda:create_jt_ribbon(mode='curve',nodes=[]))
    curve=cmds.curve(d=1,p=[(0,0,0),(6,0,0)]);fails(lambda:create_jt_ribbon(source=curve,direction='X'));assert cmds.objExists(curve)
    surface=cmds.nurbsPlane(ch=False)[0];cmds.lockNode(surface,lock=True);fails(lambda:create_jt_ribbon(source=surface,mode='surface'))
    cmds.lockNode(surface,lock=False);cmds.select(clear=True);bone=cmds.joint();cmds.skinCluster(bone,surface);fails(lambda:create_jt_ribbon(source=surface,mode='surface'))
    report['passed'].append('invalid-count-width-missing-source-degenerate-loft-locked-surface-existing-skin-atomic-rejection')
    report['status']='passed'
except Exception:report['status']='failed';report['error']=traceback.format_exc()
(ROOT/'reports/validation/batch014-ribbon.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False));cmds.quit(force=True)
