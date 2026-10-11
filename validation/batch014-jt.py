import sys,json,traceback,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features import jt_controllers as j
from ubik_maya_tools.features.deformer_rigs import _role
from ubik_maya_tools.features.controller_library import _long,_uid,_byid
report={'status':'running','passed':[]}
def scene():cmds.file(new=True,force=True)
def equal(a,b,tol=1e-5):assert len(a)==len(b) and max(abs(x-y) for x,y in zip(a,b))<tol,(a,b)
def matrix(n):return cmds.xform(n,q=True,ws=True,matrix=True)
def fails(call):
    before=set(cmds.ls(uuid=True))
    try:call()
    except (ValueError,RuntimeError):assert set(cmds.ls(uuid=True))==before
    else:raise AssertionError('Expected failure')
try:
    for style in ('circle','surface_sphere'):
        scene();cmds.select(clear=True);target=cmds.joint(name='jt_arm_bind',position=(3,4,5));cmds.setAttr(target+'.jointOrient',12,23,34);before=matrix(target);uuid=_uid(target);baseline=set(cmds.ls(uuid=True));r=j.create_jt_controls(style=style,nodes=[target]);assert r.controls[0].endswith('ac_arm');equal(matrix(_byid(uuid)),before);shape=cmds.listRelatives(r.controls[0],shapes=True)[0];assert cmds.nodeType(shape)==('nurbsCurve' if style=='circle' else 'nurbsSurface');cmds.undo();assert set(cmds.ls(uuid=True))==baseline;equal(matrix(_byid(uuid)),before);cmds.redo();assert cmds.objExists(r.controls[0])
    report['passed'].append('circle-and-actual-nurbs-sphere-parent-rigs-joint-orient-target-pose-uuid-complete-undo-redo')
    for method in ('point','orient','parent_constraint'):
        scene();p=cmds.createNode('transform',name='p');target=cmds.createNode('transform',name='jt_target',parent=p);cmds.xform(target,t=(1,2,3),ro=(11,22,33));before=matrix(target);r=j.create_jt_controls(method=method,scale_constraint=True,nodes=[target]);equal(matrix(target),before);assert cmds.listRelatives(target,parent=True)[0]==p
        ctrl=r.controls[0];cmds.setAttr(ctrl+'.translateX',2);cmds.setAttr(ctrl+'.rotateZ',15);cmds.setAttr(ctrl+'.scale',2,2,2);equal(cmds.xform(target,q=True,ws=True,s=True),(2,2,2))
        if method!='orient':equal(cmds.xform(target,q=True,ws=True,t=True),[before[12+i]+2*before[i] for i in range(3)])
        if method!='point':assert any(abs(a-b)>1 for a,b in zip(cmds.xform(target,q=True,ws=True,ro=True),(11,22,33)))
    report['passed'].append('point-orient-parent-constraint-modes-with-scale-original-parent-and-real-target-motion')
    scene();p=cmds.createNode('transform',name='p');cmds.xform(p,t=(5,6,7),ro=(17,28,39),s=(2,3,4));target=cmds.createNode('joint',name='jt_joint_drv',parent=p);cmds.setAttr(target+'.jointOrient',14,25,36);cmds.setAttr(target+'.rotateOrder',5);cmds.xform(target,t=(1,2,3),ro=(12,23,34),s=(1.2,.8,1.3));before=matrix(target);r=j.create_jt_controls(method='connect',nodes=[target]);equal(matrix(target),before);equal(matrix(r.controls[0]),before);cmds.setAttr(r.controls[0]+'.translateX',4);assert cmds.getAttr(target+'.translateX')==4
    report['passed'].append('local-channel-create-preserves-nonzero-initial-values-world-control-pose-joint-orient-and-parent-scale')
    scene();target=cmds.createNode('transform',name='jt_group');cmds.xform(target,t=(1,2,3),ro=(12,23,34));before=matrix(target);uid=_uid(target);r=j.create_jt_controls(group_only=True,nodes=[target]);equal(matrix(_byid(uid)),before);shape=cmds.listRelatives(r.controls[0],shapes=True)[0];assert cmds.getAttr(shape+'.visibility') and cmds.nodeType(shape)=='locator'
    report['passed'].append('locator-only-grouping-visible-locator-original-world-pose')
    scene();ctrl=cmds.circle(ch=False,name='ac_face')[0];cmds.xform(ctrl,t=(2,3,4),ro=(10,20,30),s=(1.2,.8,1.3));before=matrix(ctrl);r=j.create_joints_under_controls(nodes=[ctrl]);equal(matrix(r.joints[0]),before);cmds.setAttr(ctrl+'.translateY',8);assert cmds.getAttr(_role(r.metadata[0],'locator')[0]+'.translateY')==8
    report['passed'].append('independent-local-channel-joint-initial-pose-and-real-translation-connection')
    scene();a=cmds.createNode('transform',name='source');b=cmds.createNode('transform',name='target');d=cmds.createNode('transform',name='third');j.connect_controller_channels(channels=['translateX','rotateZ','visibility'],nodes=[a,b,d]);cmds.setAttr(a+'.translateX',2);cmds.setAttr(a+'.rotateZ',35);cmds.setAttr(a+'.visibility',False);assert cmds.getAttr(b+'.translateX')==2 and cmds.getAttr(d+'.rotateZ')==35 and not cmds.getAttr(b+'.visibility');j.connect_controller_channels(source=a,channels=['translateX'],nodes=[b]);cmds.undo();fails(lambda:j.connect_controller_channels(source=b,channels=['translateX'],nodes=[a]));assert cmds.isConnected(a+'.translateX',b+'.translateX')
    report['passed'].append('multi-target-selected-axis-and-visibility-direct-connections-idempotence-and-cycle-rollback')
    scene();a=cmds.createNode('transform',name='source');b=cmds.createNode('transform',name='target');cmds.addAttr(b,longName='positive',attributeType='double');cmds.addAttr(b,longName='negative',attributeType='double');before=set(cmds.ls(uuid=True));r=j.split_controller_connection(a+'.translateX',b+'.positive',factor=2,limit=5);j.split_controller_connection(a+'.translateX',b+'.negative',factor=2,direction='negative',limit=5)
    for value,positive,negative in ((-4,0,5),(-1,0,2),(0,0,0),(1,2,0),(4,5,0)):
        cmds.setAttr(a+'.translateX',value);assert abs(cmds.getAttr(b+'.positive')-positive)<1e-5 and abs(cmds.getAttr(b+'.negative')-negative)<1e-5
    report['passed'].append('positive-negative-factor-before-clamp-threshold-and-directional-real-output')
    scene();a=cmds.createNode('transform',name='source');b=cmds.createNode('transform',name='target');j.split_controller_connection(a+'.rotateZ',b+'.rotateZ',factor=2);cmds.setAttr(a+'.rotateZ',30);assert abs(cmds.getAttr(b+'.rotateZ')-60)<1e-4;cmds.addAttr(b,longName='degrees',attributeType='double');j.split_controller_connection(a+'.rotateZ',b+'.degrees');assert abs(cmds.getAttr(b+'.degrees')-30)<1e-5;cmds.currentUnit(angle='rad');cmds.addAttr(b,longName='radians',attributeType='double');j.split_controller_connection(a+'.rotateZ',b+'.radians');assert abs(cmds.getAttr(b+'.radians')-math.pi/6)<1e-5;cmds.currentUnit(angle='deg')
    report['passed'].append('native-angle-unit-conversion-angle-to-angle-and-current-unit-at-connection-degrees-or-radians')
    scene();curve=cmds.curve(d=1,p=[(0,0,0),(1,0,0),(1,0,3)]);before=set(cmds.ls(uuid=True));r=j.create_curve_joint_controls(curve=curve,count=3);equal(cmds.xform(r.joints[1],q=True,ws=True,t=True),(1,0,1));assert cmds.getAttr(r.network[1]+'.fractionMode');cmds.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo();cmds.xform(curve+'.cv[2]',os=True,t=(1,0,7));equal(cmds.xform(r.joints[1],q=True,ws=True,t=True),(1,0,3));r1=j.create_curve_joint_controls(curve=curve,count=1);equal(cmds.xform(r1.joints[0],q=True,ws=True,t=True),(1,0,3))
    report['passed'].append('arc-length-motion-path-joints-dynamic-curve-edit-midpoint-one-joint-and-full-undo-redo')
    scene();mesh=cmds.polyPlane(w=4,h=4,sx=4,sy=4,ch=False)[0];ctrl=cmds.circle(ch=False,name='ac_face')[0];bones=j.create_joints_under_controls(nodes=[ctrl]);skin=cmds.skinCluster(bones.joints,mesh,toSelectedBones=True)[0];uid=_uid(ctrl);before=set(cmds.ls(uuid=True));r=j.follow_skin_compensated(surface=mesh,nodes=[ctrl]);ctrl=_byid(uid);cmds.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo();ctrl=_byid(uid)
    cmds.setAttr(ctrl+'.translateY',1);equal(cmds.xform(mesh+'.vtx[12]',q=True,ws=True,t=True),(0,1,0));equal(cmds.xform(ctrl,q=True,ws=True,t=True),(0,1,0));assert not cmds.cycleCheck(all=True,list=True)
    cmds.setKeyframe(ctrl,attribute='translateY',t=1,v=0);cmds.setKeyframe(ctrl,attribute='translateY',t=10,v=3);cmds.currentTime(10);equal(cmds.xform(ctrl,q=True,ws=True,t=True),(0,3,0));equal(cmds.xform(mesh+'.vtx[12]',q=True,ws=True,t=True),(0,3,0))
    report['passed'].append('real-local-channel-skinned-mesh-follow-cancels-double-translation-without-cycle-native-animation-and-full-undo-redo')
    scene();mesh=cmds.polyPlane(w=4,h=4,sx=4,sy=4,ch=False)[0];cmds.xform(mesh,t=(3,4,5),ro=(0,0,20),s=(2,2,2));parent=cmds.createNode('transform',name='parent');cmds.xform(parent,t=(1,2,3),ro=(15,25,35));ctrl=cmds.circle(ch=False)[0];ctrl=cmds.parent(ctrl,parent)[0];cmds.xform(ctrl,ws=True,t=(3,4,5));uid=_uid(ctrl);before=matrix(ctrl);r=j.follow_skin_compensated(surface=mesh,nodes=[ctrl],orientation=True);ctrl=_byid(uid);equal(matrix(ctrl),before);cmds.setAttr(mesh+'.translateY',6);equal(cmds.xform(ctrl,q=True,ws=True,t=True),(3,6,5));cmds.setAttr(mesh+'.rotateZ',45);assert matrix(ctrl)!=before
    report['passed'].append('transformed-world-uv-sampling-nonzero-control-local-translation-parent-pose-and-oriented-surface-follow')
    scene();a=cmds.circle(ch=False)[0];b=cmds.sphere(ch=False)[0];j.set_jt_shape_color(index=14,nodes=[a,b]);assert all(cmds.getAttr(s+'.overrideColor')==14 for n in (a,b) for s in cmds.listRelatives(n,shapes=True));r=j.start_controller_edit(nodes=[a,b]);assert cmds.ls(sl=True,flatten=True) and '.cv[' in cmds.ls(sl=True,flatten=True)[0];j.step_controller_edit(record=r.metadata[0]);assert cmds.getAttr(r.metadata[0]+'.currentIndex')==1;j.step_controller_edit(record=r.metadata[0],direction='previous');assert cmds.getAttr(r.metadata[0]+'.currentIndex')==0;j.finish_controller_edit(record=r.metadata[0]);assert not cmds.objExists(r.metadata[0]) and len(cmds.ls(sl=True,objectsOnly=True))==2;cmds.undo();assert cmds.objExists(r.metadata[0]);j.finish_controller_edit(record=r.metadata[0])
    report['passed'].append('curve-and-surface-color-scene-persistent-component-edit-start-next-previous-finish-and-record-undo')
    scene();ctrl=cmds.circle(ch=False)[0];mesh=cmds.polyPlane(ch=False)[0];cmds.select(clear=True);bone=cmds.joint();bone=cmds.parent(bone,ctrl)[0];cmds.skinCluster(bone,mesh,toSelectedBones=True);fails(lambda:j.follow_skin_compensated(surface=mesh,nodes=[ctrl]));cmds.setAttr(ctrl+'.translateX',lock=True);fails(lambda:j.create_jt_controls(nodes=[ctrl]));fails(lambda:j.split_controller_connection(ctrl+'.translateX',ctrl+'.translateX'));fails(lambda:j.create_curve_joint_controls(curve=mesh));fails(lambda:j.create_curve_joint_controls(count=0,nodes=[ctrl]));
    report['passed'].append('descendant-skin-cycle-lock-self-connection-invalid-curve-and-count-preflight-without-writes')
    report['status']='passed'
except Exception:report.update(status='failed',error=traceback.format_exc())
(ROOT/'reports/validation/batch014-jt.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=True));maya.standalone.uninitialize()
