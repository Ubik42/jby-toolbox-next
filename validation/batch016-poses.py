import json,sys,traceback,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features.spring_poses import reset_spring_pose,restore_spring_bind_pose
from ubik_maya_tools.features.pose_clipboard import copy_pose,paste_pose
from ubik_maya_tools.features.animation_capture import bake_animation
report=dict(status='running',passed=[],legacy_executed=False,host='Maya2025-standalone')
def ids():return set(cmds.ls(cmds.ls(long=True),uuid=True))
def fixture():
 cmds.file(new=True,f=True);cmds.currentUnit(linear='cm',angle='deg');cmds.select(clear=True);j=[]
 for i in range(4):j.append(cmds.joint(n='bone'+str(i),p=(i*3,0,0)))
 j=cmds.ls(j,long=True);cmds.select(j[0]);cmds.currentTime(3);return j

def matrix(n):return cmds.xform(n,q=True,ws=True,matrix=True)
def close(a,b):assert max(abs(x-y) for x,y in zip(a,b))<1e-5,(a,b)
def reject(call):
 before=ids();time=cmds.currentTime(q=True);selection=cmds.ls(sl=True,long=True);cmds.flushUndo()
 try:call()
 except (ValueError,RuntimeError):pass
 else:raise AssertionError('Expected rejection')
 assert ids()==before and cmds.currentTime(q=True)==time and cmds.ls(sl=True,long=True)==selection and cmds.undoInfo(q=True,undoQueueEmpty=True)
try:
 j=fixture();cmds.setAttr(j[1]+'.jointOrientY',25);cmds.setAttr(j[1]+'.rotateAxisX',15);cmds.setAttr(j[1]+'.rotateZ',35);before=ids();r=reset_spring_pose(nodes=[j[1]]);assert cmds.getAttr(j[1]+'.rz')==0 and math.isclose(cmds.getAttr(j[1]+'.jointOrientY'),25,abs_tol=1e-8) and math.isclose(cmds.getAttr(j[1]+'.rotateAxisX'),15,abs_tol=1e-8);cmds.undo();assert ids()==before and math.isclose(cmds.getAttr(j[1]+'.rz'),35,abs_tol=1e-8);cmds.redo();report['passed'].append('rotation-zero-preserves-joint-orient-rotate-axis-and-native-undo-redo')
 reset_spring_pose(mode='legacy',nodes=[j[1]]);assert all(cmds.getAttr(j[1]+'.'+a)==[(0.,0.,0.)] for a in ('rotate','jointOrient','rotateAxis'));cmds.undo();assert math.isclose(cmds.getAttr(j[1]+'.jointOrientY'),25,abs_tol=1e-8);report['passed'].append('explicit-original-rotation-joint-orient-and-rotate-axis-reset-with-undo')
 j=fixture();cmds.setAttr(j[1]+'.rz',40);cmds.setAttr(j[2]+'.rz',-60);cmds.setAttr(j[2]+'.jointOrientY',15);cmds.setAttr(j[2]+'.rotateAxisX',12);before=[matrix(n) for n in j];beforeids=ids();r=reset_spring_pose(mode='straight',hierarchy=True,nodes=[j[0]])
 for n in j:close(matrix(n)[12:15],(j.index(n)*3,0,0))
 assert math.isclose(cmds.getAttr(j[2]+'.jointOrientY'),15,abs_tol=1e-8) and math.isclose(cmds.getAttr(j[2]+'.rotateAxisX'),12,abs_tol=1e-8) and len(r.changed)==3;cmds.undo();assert ids()==beforeids
 for n,m in zip(j,before):close(matrix(n),m)
 cmds.redo();report['passed'].append('actual-bone-chain-line-endpoint-parity-with-rotation-offsets-and-complete-uuid-undo-redo')
 j=fixture();mesh=cmds.polyPlane(w=9,h=2,sx=3,sy=1)[0];skin=cmds.skinCluster(j,mesh,tsb=True)[0];pose=cmds.listConnections(skin+'.bindPose',s=True,d=False)[0];original=[matrix(n) for n in j];cmds.setAttr(j[0]+'.ty',4);cmds.setAttr(j[1]+'.rz',35);before=[matrix(n) for n in j];beforeids=ids();cmds.select(j[1]);r=restore_spring_bind_pose(nodes=[j[1]])
 for n,m in zip(j,original):close(matrix(n),m)
 cmds.undo();assert ids()==beforeids
 for n,m in zip(j,before):close(matrix(n),m)
 cmds.redo();report['passed'].append('native-stored-skin-bind-pose-world-matrices-and-full-uuid-undo-redo')
 cmds.setAttr(j[1]+'.rz',25);restore_spring_bind_pose(nodes=[mesh]);close(matrix(j[1]),original[1]);report['passed'].append('bind-pose-discovery-from-selected-skinned-mesh')
 cmds.setKeyframe(j[1],at='rz',time=1,value=10);cmds.setKeyframe(j[1],at='rz',time=6,value=30);cmds.currentTime(3);oldtimes=cmds.keyframe(j[1],at='rz',q=True,timeChange=True);reject(lambda:restore_spring_bind_pose(nodes=[j[1]]));r=restore_spring_bind_pose(key_pose=True,nodes=[j[1]]);close(matrix(j[1]),original[1]);assert 3 in cmds.keyframe(j[1],at='rz',q=True,timeChange=True);cmds.undo();assert cmds.keyframe(j[1],at='rz',q=True,timeChange=True)==oldtimes;report['passed'].append('animated-bind-pose-explicit-key-output-preserves-original-curves-and-undo')
 j=fixture();cmds.setAttr(j[1]+'.rz',lock=True);reject(lambda:reset_spring_pose(mode='legacy',hierarchy=True,nodes=[j[0]]));cmds.setAttr(j[1]+'.rz',lock=False);reject(lambda:restore_spring_bind_pose(nodes=[j[0]]));child=cmds.createNode('joint',parent=j[1]);reject(lambda:reset_spring_pose(mode='straight',hierarchy=True,nodes=[j[0]]));report['passed'].append('locked-channel-missing-pose-and-branch-preflight-with-no-scene-write')
 j=fixture();cmds.setAttr(j[1]+'.rotateZ',15);copy_pose(nodes=j[1:3]);cmds.setAttr(j[1]+'.rotateZ',-20);paste_pose(nodes=j[1:3]);assert math.isclose(cmds.getAttr(j[1]+'.rz'),15,abs_tol=1e-8);cmds.undo();assert cmds.getAttr(j[1]+'.rz')==-20;report['passed'].append('shared-original-local-translation-rotation-copy-paste-and-undo')
 j=fixture();driver=cmds.createNode('transform');con=cmds.orientConstraint(driver,j[1])[0]
 for t,v in [(1,0),(3,25),(6,-10)]:cmds.setKeyframe(driver,at='rz',time=t,value=v)
 r=bake_animation(playback=False,start=1,end=6,nodes=[j[1]]);assert len(cmds.keyframe(j[1],at='rz',q=True,timeChange=True))==6 and cmds.objExists(con);report['passed'].append('shared-native-bake-with-range-and-existing-constraint-retained')

 j=fixture();cmds.setKeyframe(j[1],at='rz',time=1,value=20);cmds.setKeyframe(j[1],at='rz',time=6,value=-15);cmds.currentTime(3);old=cmds.keyframe(j[1],at='rz',q=True,valueChange=True);r=reset_spring_pose(key_pose=True,nodes=[j[1]]);assert abs(cmds.getAttr(j[1]+'.rz'))<1e-9;cmds.undo();assert cmds.keyframe(j[1],at='rz',q=True,valueChange=True)==old;report['passed'].append('rotation-pose-key-option-preserves-other-keyframes-and-undo')
 j=fixture();cmds.setAttr(j[0]+'.rz',35);cmds.setAttr(j[1]+'.rz',40);cmds.setAttr(j[2]+'.rz',-25);cmds.currentUnit(linear='m',angle='rad');r=reset_spring_pose(mode='straight',hierarchy=True,nodes=[j[0]]);points=[matrix(n)[12:15] for n in j];direction=[points[1][i]-points[0][i] for i in range(3)]
 for index,p in enumerate(points):close(p,[points[0][i]+index*direction[i] for i in range(3)])
 report['passed'].append('meter-radian-arbitrary-world-direction-chain-straightening')
 j=fixture();mesh=cmds.polyPlane(w=9,h=2,sx=3,sy=1)[0];skin=cmds.skinCluster(j,mesh,tsb=True)[0];original=[cmds.pointPosition(mesh+'.vtx['+str(i)+']',world=True) for i in range(8)];cmds.setAttr(j[1]+'.rz',35);cmds.setAttr(j[0]+'.ty',2);assert any(math.dist(p,cmds.pointPosition(mesh+'.vtx['+str(i)+']',world=True))>.1 for i,p in enumerate(original));restore_spring_bind_pose(nodes=[mesh])
 for i,p in enumerate(original):close(p,cmds.pointPosition(mesh+'.vtx['+str(i)+']',world=True))
 report['passed'].append('restored-bind-pose-returns-actual-skinned-mesh-vertices-to-bind-shape')
 j=fixture();pose=cmds.dagPose(j,save=True,bindPose=True,name='ownBindPose');original=matrix(j[0]);newparent=cmds.createNode('transform',n='newParent');cmds.setAttr(newparent+'.ty',8);j=cmds.ls(cmds.parent(j[0],newparent,relative=True)[0],dag=True,type='joint',long=True);restore_spring_bind_pose(pose=pose,global_pose=False,nodes=[j[0]]);assert abs(matrix(j[0])[13]-8)<1e-6;restore_spring_bind_pose(pose=pose,global_pose=True,nodes=[j[0]]);close(matrix(j[0]),original);report['passed'].append('explicit-bind-pose-world-versus-local-restoration-after-external-reparent')
 j=fixture();cmds.setAttr(j[1]+'.rz',35);cmds.setAttr(j[2]+'.rz',-30);old=[matrix(n) for n in j];before=ids();from ubik_maya_tools.features import spring_poses as module;write=module._write_values;count=[0]
 def fail_write(*args,**kwargs):
  count[0]+=1
  if count[0]==2:raise RuntimeError('Injected pose write failure')
  return write(*args,**kwargs)
 module._write_values=fail_write
 try:
  try:reset_spring_pose(mode='straight',hierarchy=True,nodes=[j[0]])
  except RuntimeError:pass
  else:raise AssertionError('Expected failure')
 finally:module._write_values=write
 assert ids()==before
 for n,m in zip(j,old):close(matrix(n),m)
 report['passed'].append('injected-mid-straightening-failure-restores-original-bones-and-owned-calculation-nodes')
 j=fixture();pose=cmds.dagPose(j,save=True,bindPose=True,name='ownBindPose');cmds.setKeyframe(j[1],at='rz',time=1,value=20);cmds.setKeyframe(j[1],at='rz',time=6,value=-15);cmds.currentTime(3);old=[matrix(n) for n in j];before=ids();curves=cmds.listConnections(j[1]+'.rz',s=True,d=False,p=True);setkey=cmds.setKeyframe
 def fail_key(*args,**kwargs):raise RuntimeError('Injected bind-pose key failure')
 cmds.setKeyframe=fail_key
 try:
  try:restore_spring_bind_pose(pose=pose,key_pose=True,nodes=[j[1]])
  except RuntimeError:pass
  else:raise AssertionError('Expected failure')
 finally:cmds.setKeyframe=setkey
 assert ids()==before and cmds.listConnections(j[1]+'.rz',s=True,d=False,p=True)==curves
 for n,m in zip(j,old):close(matrix(n),m)
 report['passed'].append('injected-bind-pose-key-failure-restores-disconnected-source-curves-and-transform-state')
 j=fixture();pose=cmds.dagPose(j,save=True,bindPose=True,name='ownBindPose');cmds.file(rename=str(ROOT/'work/pose-reference.ma'));cmds.file(save=True,type='mayaAscii');cmds.file(new=True,f=True);cmds.file(str(ROOT/'work/pose-reference.ma'),reference=True,namespace='refRig');j=cmds.ls('refRig:bone*',type='joint',long=True);j.sort(key=lambda n:n.count('|'));cmds.setAttr(j[1]+'.rz',35);before=ids();restore_spring_bind_pose(nodes=[j[1]]);assert abs(cmds.getAttr(j[1]+'.rz'))<1e-9;cmds.undo();assert ids()==before and math.isclose(cmds.getAttr(j[1]+'.rz'),35,abs_tol=1e-8);reset_spring_pose(mode='legacy',nodes=[j[1]]);assert abs(cmds.getAttr(j[1]+'.rz'))<1e-9;report['passed'].append('real-referenced-skeleton-pose-restoration-reset-and-native-undo-reference-edits')

 j=fixture();cmds.setAttr(j[-1]+'.rz',lock=True);cmds.setAttr(j[1]+'.rz',30);reset_spring_pose(mode='straight',hierarchy=True,nodes=[j[0]]);close(matrix(j[-1])[12:15],(9,0,0));assert cmds.getAttr(j[-1]+'.rz',lock=True);report['passed'].append('unused-locked-tip-rotation-is-preserved-during-chain-straightening')
 j=fixture();pose=cmds.dagPose(j,save=True,bindPose=True,name='ownBindPose');p=cmds.createNode('transform',n='newParent');cmds.setAttr(p+'.ty',8);j=cmds.ls(cmds.parent(j[0],p,relative=True)[0],dag=True,type='joint',long=True);cmds.setAttr(p+'.ty',lock=True);reject(lambda:restore_spring_bind_pose(pose=pose,global_pose=True,nodes=[j[0]]));report['passed'].append('global-bind-pose-preflights-external-ancestors-that-native-restore-may-move')
 report['status']='passed'
except Exception:report.update(status='failed',error=traceback.format_exc())
(ROOT/'reports/validation/batch016-poses.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report));maya.standalone.uninitialize()
