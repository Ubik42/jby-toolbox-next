import sys,json,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features import jt_controllers as j
from ubik_maya_tools.features.deformer_rigs import _role
from ubik_maya_tools.features.controller_library import _uid,_byid
report={'status':'running','passed':[]}
def scene():cmds.file(new=True,force=True)
def equal(a,b):assert max(abs(x-y) for x,y in zip(a,b))<1e-5,(a,b)
def fails(call):
    before=set(cmds.ls(uuid=True))
    try:call()
    except (RuntimeError,ValueError):assert set(cmds.ls(uuid=True))==before
    else:raise AssertionError('Expected failure')
try:
    scene();cmds.namespace(add='char');cmds.namespace(set='char');target=cmds.createNode('transform',name='bone_arm_drv');cmds.setAttr(target+'.translate',2,3,4);r=j.create_jt_controls(nodes=[target],joint_fix='bone_',control_fix='anim_',locator_fix='marker_',method='connect');assert r.controls[0].endswith('char:anim_arm');equal(cmds.xform(r.controls[0],q=True,ws=True,t=True),(2,3,4));bones=j.create_joints_under_controls(nodes=r.controls,joint_fix='bind_',locator_fix='loc_');assert 'char:bind_' in bones.joints[0];cmds.namespace(set=':');ctrl=cmds.rename(r.controls[0],'char:renamed');cmds.setAttr(ctrl+'.translateX',5);assert cmds.getAttr(target+'.translateX')==5
    report['passed'].append('custom-naming-namespaced-host-current-namespace-world-pose-and-renamed-local-driver')
    scene();a=cmds.createNode('transform',name='source');b=cmds.createNode('transform',name='target');old=cmds.createNode('transform',name='oldDriver');cmds.connectAttr(old+'.translateX',b+'.translateX');fails(lambda:j.connect_controller_channels(source=a,channels=['translateX'],nodes=[b]));j.connect_controller_channels(source=a,channels=['translateX'],replace=True,nodes=[b]);assert cmds.isConnected(a+'.translateX',b+'.translateX');cmds.undo();assert cmds.isConnected(old+'.translateX',b+'.translateX');cmds.setAttr(b+'.translateY',lock=True);fails(lambda:j.connect_controller_channels(source=a,channels=['translateX','translateY'],replace=True,nodes=[b]));assert cmds.isConnected(old+'.translateX',b+'.translateX');cmds.setAttr(b+'.translateY',lock=False)
    mesh=cmds.polyPlane(ch=False)[0];cmds.select(clear=True);bone=cmds.joint();skin=cmds.skinCluster(bone,mesh,toSelectedBones=True)[0];blend=cmds.blendShape(mesh,frontOfChain=True)[0];target=cmds.duplicate(mesh)[0];cmds.blendShape(blend,e=True,target=(mesh,0,target,1));j.split_controller_connection(a+'.translateX',blend+'.weight[0]',direction='negative');cmds.setAttr(a+'.translateX',-.7);assert abs(cmds.getAttr(blend+'.weight[0]')-.7)<1e-5;cmds.undo();cmds.undo();assert not cmds.listConnections(blend+'.weight[0]',s=True,d=False)
    report['passed'].append('replace-input-full-undo-all-channel-preflight-and-array-target-negative-driver')
    scene();mesh=cmds.polyPlane(w=4,h=4,sx=4,sy=4,ch=False)[0];cmds.xform(mesh,t=(2,3,4),ro=(0,0,20));ctrl=cmds.circle(ch=False)[0];cmds.xform(ctrl,t=(2,3,4),ro=(12,23,34));uid=_uid(ctrl);r=j.follow_skin_compensated(surface=mesh,nodes=[ctrl]);ctrl=_byid(uid);initial_rotation=cmds.xform(ctrl,q=True,ws=True,ro=True);fails(lambda:j.follow_skin_compensated(surface=mesh,nodes=[ctrl]));cmds.setAttr(mesh+'.rotateZ',55);equal(cmds.xform(ctrl,q=True,ws=True,ro=True),initial_rotation);cmds.setAttr(ctrl+'.translate',4,5,6);equal(cmds.xform(ctrl,q=True,ws=True,t=True),(2,3,4))
    report['passed'].append('position-only-follow-keeps-orientation-nonzero-initial-translation-compensation-and-duplicate-protection')
    scene();mesh=cmds.polyPlane(ch=False)[0];ctrl=cmds.circle(ch=False)[0];cmds.select(clear=True);bone=cmds.joint();cmds.parentConstraint(ctrl,bone);cmds.skinCluster(bone,mesh,toSelectedBones=True);fails(lambda:j.follow_skin_compensated(surface=mesh,nodes=[ctrl]));assert not any('compensate' in n for n in cmds.ls(type='transform'))
    scene();target=cmds.createNode('transform',name='target');before=cmds.xform(target,q=True,ws=True,matrix=True);original=j._locator
    def injected(*args,**kwargs):original(*args,**kwargs);raise RuntimeError('Injected locator failure')
    j._locator=injected;fails(lambda:j.create_jt_controls(nodes=[target]));equal(cmds.xform(target,q=True,ws=True,matrix=True),before);j._locator=original
    report['passed'].append('world-constraint-to-skin-feedback-cycle-complete-rollback-and-injected-controller-creation-failure')
    scene();a=cmds.circle(ch=False)[0];b=cmds.sphere(ch=False)[0];r=j.start_controller_edit(nodes=[a,b]);fails(lambda:j.start_controller_edit(nodes=[a]));cmds.rename(b,'renamedSphere');j.step_controller_edit(record=r.metadata[0]);assert cmds.getAttr(r.metadata[0]+'.currentIndex')==1
    p=ROOT/'local/validation-scenes/jt-edit.ma';p.parent.mkdir(parents=True,exist_ok=True);cmds.file(rename=str(p));cmds.file(save=True,type='mayaAscii');scene();cmds.file(str(p),open=True,force=True);j.step_controller_edit(record=r.metadata[0]);assert cmds.getAttr(r.metadata[0]+'.currentIndex')==0;j.finish_controller_edit(record=r.metadata[0])
    scene();a=cmds.circle(ch=False)[0];p=ROOT/'local/validation-scenes/jt-reference.ma';cmds.select(a);cmds.file(str(p),exportSelected=True,force=True,type='mayaAscii');scene();cmds.file(str(p),reference=True,namespace='ref');fails(lambda:j.create_jt_controls(nodes=['ref:'+a]));fails(lambda:j.start_controller_edit(nodes=['ref:'+a]));fails(lambda:j.set_jt_shape_color(nodes=['ref:'+a]))
    report['passed'].append('edit-record-duplicate-protection-rename-and-reopen-component-navigation-and-referenced-control-preflight')
    scene();mesh=cmds.polyPlane(w=4,h=4,sx=4,sy=4,ch=False)[0];ctrl=cmds.circle(ch=False)[0];bones=j.create_joints_under_controls(nodes=[ctrl]);cmds.skinCluster(bones.joints,mesh,toSelectedBones=True);cmds.setKeyframe(ctrl,attribute='translateY',t=1,v=1);cmds.setKeyframe(ctrl,attribute='translateY',t=10,v=3);cmds.currentTime(1);uid=_uid(ctrl);r=j.follow_skin_compensated(surface=mesh,nodes=[ctrl]);ctrl=_byid(uid);cmds.currentTime(10);equal(cmds.xform(ctrl,q=True,ws=True,t=True),(0,3,0));equal(cmds.xform(mesh+'.vtx[12]',q=True,ws=True,t=True),(0,3,0))
    scene();target=cmds.createNode('transform',name='target');driver=cmds.createNode('transform',name='driver');cmds.connectAttr(driver+'.rotateZ',target+'.rotateZ');cmds.setAttr(target+'.scaleX',lock=True);r=j.create_jt_controls(nodes=[target],method='point');assert cmds.isConnected(driver+'.rotateZ',target+'.rotateZ') and cmds.getAttr(target+'.scaleX',lock=True);cmds.setAttr(r.controls[0]+'.translateX',2);equal(cmds.xform(target,q=True,ws=True,t=True),(2,0,0))
    report['passed'].append('already-animated-local-control-compensation-and-selective-point-constraint-retains-rotation-driver-and-scale-lock')
    report['status']='passed'
except Exception:report.update(status='failed',error=traceback.format_exc())
(ROOT/'reports/validation/batch014-jt-environment.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=True));maya.standalone.uninitialize()
