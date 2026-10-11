import sys,json,traceback,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features.spring_solver import bake_spring_chain
from ubik_maya_tools.features.spring_environment import create_spring_wind,create_spring_capsules,create_spring_plane
from ubik_maya_tools.core.spring_geometry import capsule_distance,segment_capsule_contact
report=dict(status='running',passed=[],legacy_executed=False,host='Maya2025-standalone')
def ids():return set(cmds.ls(cmds.ls(long=True),uuid=True))
def fixture():
 cmds.file(new=True,f=True);cmds.select(clear=True);j=[]
 for i in range(4):j.append(cmds.joint(name='bone'+str(i),position=(i*3,0,0)))
 for t,v in [(0,0),(1,0),(5,8),(10,-3),(15,0)]:cmds.setKeyframe(j[0],attribute='translateY',time=t,value=v,inTangentType='linear',outTangentType='linear')
 cmds.select(j[0]);cmds.currentTime(3);return cmds.ls(j,long=True)
def sample(node,attr='rotateZ',times=range(1,11)):
 return [cmds.getAttr(node+'.'+attr,time=t) for t in times]
def close(a,b,tol=1e-5):assert len(a)==len(b) and all(abs(x-y)<tol for x,y in zip(a,b)),(a,b)
def rejects(call):
 before=ids();selection=cmds.ls(sl=True,long=True);time=cmds.currentTime(q=True);cmds.flushUndo()
 try:call()
 except (ValueError,RuntimeError):pass
 else:raise AssertionError('Expected rejection')
 assert ids()==before and cmds.ls(sl=True,long=True)==selection and cmds.currentTime(q=True)==time and cmds.undoInfo(q=True,undoQueueEmpty=True)
try:
 j=fixture();before=ids();old=[sample(n) for n in j];r=bake_spring_chain(playback=False,start=1,end=10,collisions=False,wind=False);assert r.changed==j[1:3] and r.samples==10 and cmds.currentTime(q=True)==3 and cmds.ls(sl=True,long=True)==[j[0]];assert all(abs(v)>1e-3 for v in sample(j[1])[1:5]);assert not any('springCalculation' in n or 'ubikSpringCalculation' in n for n in cmds.ls());newids=ids();cmds.undo();assert ids()==before;assert [sample(n) for n in j]==old;cmds.redo();assert ids()==newids
 report['passed'].append('real-two-segment-lag-rotation-native-keyframes-original-time-selection-and-complete-uuid-undo-redo')
 j=fixture();cmds.setAttr(j[1]+'.jointOrientY',20);cmds.setAttr(j[2]+'.jointOrientY',-20);cmds.setAttr(j[1]+'.rotateAxisX',15);cmds.setAttr(j[1]+'.rotateOrder',4)
 for t,v in [(1,5),(5,35),(10,-10)]:cmds.setKeyframe(j[1],at='rotateZ',time=t,value=v)
 matrices=[]
 for t in range(1,11):cmds.currentTime(t);matrices.append(cmds.xform(j[1],q=True,ws=True,m=True))
 cmds.currentTime(3);original=tuple(cmds.getAttr(j[1]+'.jointOrient')[0]);bake_spring_chain(spring=0,twist=0,playback=False,start=1,end=10,collisions=False,wind=False)
 for t,m in zip(range(1,11),matrices):cmds.currentTime(t);close(cmds.xform(j[1],q=True,ws=True,m=True),m)
 assert tuple(cmds.getAttr(j[1]+'.jointOrient')[0])==original
 report['passed'].append('zero-lag-reference-world-matrix-parity-with-joint-orient-rotate-axis-and-nondefault-rotation-order')
 j=fixture();bake_spring_chain(playback=False,start=1,end=10,substeps=4,whole_frames=False,collisions=False,wind=False);times=cmds.keyframe(j[1],attribute='rotateZ',q=True,timeChange=True);assert len([t for t in times if 1<=t<=10])==37 and 1.25 in times;cmds.undo();bake_spring_chain(playback=False,start=1,end=10,substeps=4,whole_frames=True,collisions=False,wind=False);times=cmds.keyframe(j[1],attribute='rotateZ',q=True,timeChange=True);assert [t for t in times if 1<=t<=10]==list(range(1,11))
 report['passed'].append('four-substeps-retained-or-whole-frame-output-with-preserved-start-end')
 j=fixture();bake_spring_chain(playback=False,start=1,end=10,inertia=0,collisions=False,wind=False);plain=sample(j[1]);cmds.undo();bake_spring_chain(playback=False,start=1,end=10,inertia=.8,collisions=False,wind=False);assert any(abs(a-b)>.01 for a,b in zip(plain,sample(j[1])))
 report['passed'].append('inertia-changes-real-bone-response-from-original-animation-input')
 j=fixture();cmds.select(clear=True);w=create_spring_wind(min_force=2,max_force=2,frequency=0).changed[0];cmds.setAttr(w+'.rz',90);cmds.select(j[0]);bake_spring_chain(playback=False,start=1,end=10,wind=False,collisions=False);plain=sample(j[1]);cmds.undo();bake_spring_chain(playback=False,start=1,end=10,wind=True,collisions=False);assert any(abs(a-b)>.01 for a,b in zip(plain,sample(j[1])));assert cmds.objExists(w)
 report['passed'].append('constant-directed-wind-changes-real-spring-output-and-retains-animated-environment')
 j=fixture();old=sample(j[2],'translateX');bake_spring_chain(playback=False,start=1,end=10,stretch=.5,collisions=False,wind=False);assert any(abs(a-b)>.01 for a,b in zip(old,sample(j[2],'translateX')));cmds.undo();assert sample(j[2],'translateX')==old
 report['passed'].append('stretch-writes-real-tip-translations-and-restores-originals-on-undo')
 j=fixture()
 for t,v in [(-5,-30),(0,3),(1,5),(10,8),(11,2),(20,40)]:cmds.setKeyframe(j[1],at='rotateZ',time=t,value=v)
 outside=[-4,-2,.5,10.5,13,18];old=sample(j[1],times=outside);bake_spring_chain(playback=False,start=1,end=10,collisions=False,wind=False);close(sample(j[1],times=outside),old,1e-4)
 report['passed'].append('original-animation-values-outside-bake-range-preserved-with-boundary-guards')
 j=fixture();cmds.lockNode(j[1],lock=True);rejects(lambda:bake_spring_chain(playback=False,start=1,end=10));cmds.lockNode(j[1],lock=False);cmds.setAttr(j[1]+'.rz',lock=True);rejects(lambda:bake_spring_chain(playback=False,start=1,end=10));cmds.setAttr(j[1]+'.rz',lock=False);rejects(lambda:bake_spring_chain(spring=float('nan')));rejects(lambda:bake_spring_chain(substeps=0))
 report['passed'].append('locked-bone-channel-and-invalid-parameter-preflight-no-scene-time-selection-or-undo-mutation')
 j=fixture();cmds.select(clear=True);p=create_spring_plane(width=100,depth=100).changed[0];cmds.setAttr(p+'.ty',1);cmds.select(j[0]);r=bake_spring_chain(playback=False,start=1,end=10,wind=False);assert r.collision_contacts>0
 for t in range(2,11):
  cmds.currentTime(t)
  for base,tip in zip(j[1:3],j[2:4]):
   if cmds.xform(base,q=True,ws=True,t=True)[1]>=1:assert cmds.xform(tip,q=True,ws=True,t=True)[1]>=1-1e-5
 report['passed'].append('finite-plane-contact-integrated-with-real-bone-chain')
 j=fixture();cmds.select(clear=True);c=create_spring_capsules(length=3,radius=1,attach=False).changed[0];cmds.setAttr(c+'.tx',6);cmds.setAttr(c+'.ty',3);cmds.select(j[0]);r=bake_spring_chain(playback=False,start=1,end=10,wind=False);assert r.collision_contacts>0
 for t in range(2,11):
  cmds.currentTime(t)
  for tip in j[2:4]:assert capsule_distance(cmds.xform(tip,q=True,ws=True,t=True),(4.5,3,0),(7.5,3,0),1)>=-1e-5
 report['passed'].append('finite-capsule-sweep-contact-integrated-with-real-bone-chain')
 close(segment_capsule_contact((-3,0,0),(3,0,0),(0,-1,0),(0,1,0),1),(-1,0,0));close(segment_capsule_contact((0,3,0),(0,0,0),(0,-1,0),(0,1,0),1),(0,2,0));assert segment_capsule_contact((-3,0,0),(-2,0,0),(0,-1,0),(0,1,0),1) is None
 report['passed'].append('analytic-cylinder-hemisphere-and-no-contact-finite-sweep-reference-cases')
 j=fixture()
 for t,v in [(1,0),(5,80),(10,20)]:cmds.setKeyframe(j[1],at='rotateX',time=t,value=v)
 bake_spring_chain(spring=0,twist=0,playback=False,start=1,end=10,collisions=False,wind=False);fast=sample(j[1],'rotateX');cmds.undo();bake_spring_chain(spring=0,twist=.9,playback=False,start=1,end=10,collisions=False,wind=False);assert any(abs(a-b)>1 for a,b in zip(fast,sample(j[1],'rotateX')))
 report['passed'].append('independent-twist-response-with-real-axial-rotation-animation')
 j=fixture()
 for t,v in [(1,0),(5,70),(10,-30)]:cmds.setKeyframe(j[1],at='rotateZ',time=t,value=v)
 bake_spring_chain(playback=False,start=1,end=10,collisions=False,wind=False,pose_match=True);matched=sample(j[1]);cmds.undo();bake_spring_chain(playback=False,start=1,end=10,collisions=False,wind=False,pose_match=False);assert any(abs(a-b)>1 for a,b in zip(matched,sample(j[1])))
 report['passed'].append('animated-pose-match-versus-initial-pose-reference-both-use-unchanged-original-input')
 j=fixture();cmds.setKeyframe(j[0],at='translateY',time=10,value=0);bake_spring_chain(playback=False,start=1,end=10,collisions=False,wind=False,cycle=False);first=sample(j[1]);cmds.undo();bake_spring_chain(playback=False,start=1,end=10,collisions=False,wind=False,cycle=True);assert abs(sample(j[1])[0]-first[0])>1e-3 and len(cmds.keyframe(j[1],at='rotateZ',q=True,timeChange=True))==12
 report['passed'].append('loop-second-pass-carries-real-final-state-into-first-frame-without-extra-output-keys')
 j=fixture();cmds.setAttr(j[0]+'.scale',2,2,2);cmds.setAttr(j[2]+'.translate',0,3,0);original=[]
 for t in range(1,11):cmds.currentTime(t);original.append(cmds.xform(j[2],q=True,ws=True,m=True))
 bake_spring_chain(spring=0,twist=0,playback=False,start=1,end=10,collisions=False,wind=False)
 for t,m in zip(range(1,11),original):cmds.currentTime(t);close(cmds.xform(j[2],q=True,ws=True,m=True),m)
 report['passed'].append('non-x-child-axis-and-scaled-parent-with-segment-scale-compensation-reference-parity')
 j=fixture();foreign=cmds.createNode('transform',n='ubikSpringCalculation');cmds.addAttr(foreign,ln='keep',at='double');cmds.setAttr(foreign+'.keep',17);cmds.select(j[0]);before=ids();old=[sample(n) for n in j];real=cmds.setKeyframe;counter=[0]
 def fail(*args,**kwargs):
  counter[0]+=1
  if counter[0]==4:raise RuntimeError('Injected output-write failure')
  return real(*args,**kwargs)
 cmds.setKeyframe=fail
 try:
  try:bake_spring_chain(playback=False,start=1,end=10,collisions=False,wind=False)
  except RuntimeError:pass
  else:raise AssertionError('Expected injected failure')
 finally:cmds.setKeyframe=real
 assert ids()==before and [sample(n) for n in j]==old and cmds.getAttr(foreign+'.keep')==17 and cmds.currentTime(q=True)==3
 report['passed'].append('mid-output-failure-restores-original-keyframes-uuids-time-and-unrelated-similarly-named-node')
 j=fixture();cmds.currentUnit(linear='m',angle='rad');old=[]
 for t in range(1,11):cmds.currentTime(t);old.append(cmds.xform(j[1],q=True,ws=True,m=True))
 bake_spring_chain(spring=0,twist=0,playback=False,start=1,end=10,collisions=False,wind=False)
 for t,m in zip(range(1,11),old):cmds.currentTime(t);close(cmds.xform(j[1],q=True,ws=True,m=True),m)
 cmds.currentUnit(linear='cm',angle='deg');report['passed'].append('meter-and-radian-scene-units-native-reference-matrix-parity')
 j=fixture();cmds.select(clear=True);p=create_spring_plane(width=100,depth=100).changed[0];cmds.setAttr(p+'.ty',1);cmds.select(j[0]);bake_spring_chain(tension=0,playback=False,start=1,end=10,wind=False);plain=sample(j[1]);cmds.undo();bake_spring_chain(tension=1,playback=False,start=1,end=10,wind=False);assert any(abs(a-b)>.01 for a,b in zip(plain,sample(j[1])))
 report['passed'].append('collision-conditioned-tension-changes-actual-upstream-bone-rotation')
 j=fixture();cmds.select(clear=True);c=create_spring_capsules(length=3,radius=1,attach=False).changed[0];cmds.setAttr(c+'.tx',6);cmds.setAttr(c+'.ty',3);cmds.select(j[0]);bake_spring_chain(playback=False,start=1,end=10,wind=False,fast_move=False);plain=sample(j[1]);cmds.undo();bake_spring_chain(playback=False,start=1,end=10,wind=False,fast_move=True);assert any(abs(a-b)>.01 for a,b in zip(plain,sample(j[1])))
 report['passed'].append('fast-contact-history-update-changes-actual-response-to-capsule-sweep')
 j=fixture();cmds.select(clear=True);c=create_spring_capsules(length=3,radius=1,attach=False).changed[0];cmds.setAttr(c+'.scale',2,1,1);cmds.select(j[0]);before=ids();old=[sample(n) for n in j]
 try:bake_spring_chain(playback=False,start=1,end=10,wind=False)
 except ValueError:pass
 else:raise AssertionError('Expected nonuniform collision rejection')
 assert ids()==before and [sample(n) for n in j]==old and cmds.currentTime(q=True)==3
 report['passed'].append('invalid-collision-scale-rolls-back-calculation-with-original-animation-and-uuids')
 j=fixture();cmds.select(j[1]);c=create_spring_capsules().changed[0];cmds.select(j[0]);r=bake_spring_chain(playback=False,start=1,end=10,wind=False);assert r.changed==j[1:3] and cmds.objExists(c)
 report['passed'].append('current-bone-owned-collision-geometry-excluded-from-its-own-segment-feedback')
 j=fixture();cmds.setAttr(j[0]+'.sx',-1);original=[]
 for t in range(1,11):cmds.currentTime(t);original.append(cmds.xform(j[1],q=True,ws=True,m=True))
 bake_spring_chain(spring=0,twist=0,playback=False,start=1,end=10,collisions=False,wind=False)
 for t,m in zip(range(1,11),original):cmds.currentTime(t);close(cmds.xform(j[1],q=True,ws=True,m=True),m)
 report['passed'].append('mirrored-parent-negative-scale-original-world-matrix-parity')
 j=fixture();cmds.select(clear=True);a=cmds.createNode('transform',n='otherRig');cmds.parent(cmds.duplicate(j[0],rr=True)[0],a);cmds.rename(j[1],'sharedBone');j=cmds.ls(['bone0','sharedBone','bone2','bone3'],long=True);root='|bone0';cmds.select(root);before=ids();bake_spring_chain(playback=False,start=1,end=10,collisions=False,wind=False);cmds.undo();assert ids()==before
 report['passed'].append('other-rig-duplicate-leaf-names-do-not-change-full-path-input-or-undo-identity')
 report['status']='passed'
except Exception:report['status']='failed';report['error']=traceback.format_exc()
(ROOT/'reports/validation/batch016-solver.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=True));maya.standalone.uninitialize()
if report['status']!='passed':raise SystemExit(1)
