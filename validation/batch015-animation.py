import sys,json,traceback,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features.animation_capture import deformer_sequence,bake_animation
from ubik_maya_tools.features.pose_clipboard import *
report=dict(status='running',passed=[],legacy_executed=False)
def equal(a,b,tol=1e-5):assert len(a)==len(b) and all(abs(x-y)<tol for x,y in zip(a,b)),(a,b)
def ids():return set(cmds.ls(cmds.ls(long=True),uuid=True))
def points(mesh):return cmds.xform(mesh+'.vtx[*]',q=True,ws=True,t=True)
def at(mesh,time):
 before=cmds.currentTime(q=True);state=cmds.undoInfo(q=True,state=True);cmds.undoInfo(stateWithoutFlush=False)
 try:cmds.currentTime(time);return points(mesh)
 finally:cmds.currentTime(before);cmds.undoInfo(stateWithoutFlush=state)
def values(n):return [cmds.getAttr(n+'.'+a) for a in ATTRS]
def fresh():cmds.file(new=True,force=True);cmds.currentUnit(linear='cm',angle='deg');cmds.currentTime(9);cmds.select(clear=True)
def mesh():
 fresh();m=cmds.polyPlane(n='source',sx=2,sy=2,ch=False)[0];target=cmds.duplicate(m,n='sculpt')[0];cmds.move(0,2,0,target+'.vtx[4]',r=True);b=cmds.blendShape(target,m)[0];cmds.delete(target)
 for t,v in [(-2,0.),(-1,.5),(0,1.),(1,.2),(2,.8)]:cmds.setKeyframe(b+'.weight[0]',time=t,value=v,itt='linear',ott='linear');cmds.setKeyframe(m+'.tx',time=t,value=t*.3,itt='linear',ott='linear')
 cmds.currentTime(9);cmds.select(m);cmds.flushUndo();return m,b
def rejected(call):
 before=ids();time=cmds.currentTime(q=True);selected=cmds.ls(sl=True,long=True)
 try:call()
 except (ValueError,RuntimeError):assert ids()==before and cmds.currentTime(q=True)==time and cmds.ls(sl=True,long=True)==selected
 else:raise AssertionError('Expected rejection')
try:
 m,b=mesh();expected={}
 for frame in (-2,-1.5,-1,-.5,0,.5,1,1.5,2):expected[frame]=at(m,frame)
 cmds.currentTime(9);before=ids();result=deformer_sequence(playback=False,start=-2,end=2);base=result.changed[0];assert not cmds.getAttr(m+'.visibility');assert cmds.currentTime(q=True)==9
 for frame,wanted in expected.items():equal(at(base,frame),wanted)
 after=ids();cmds.undo();assert ids()==before and cmds.getAttr(m+'.visibility') and cmds.currentTime(q=True)==9;cmds.redo();assert ids()==after
 for frame,wanted in expected.items():equal(at(base,frame),wanted)
 report['passed'].append('negative-start-world-transform-and-blendshape-native-geometry-integer-subframe-parity-undo-redo')
 m,b=mesh();cmds.playbackOptions(min=-1,max=1);result=deformer_sequence(hide_source=False,repeats=2);base=result.changed[0];assert cmds.getAttr(m+'.visibility')
 for frame in range(-1,8):cmds.currentTime(-1+(frame+1)%3);wanted=points(m);equal(at(base,frame),wanted)
 report['passed'].append('playback-range-negative-start-repeat-period-and-visible-source')
 m,b=mesh();cmds.currentTime(0);wanted=points(m);cmds.currentTime(9);result=deformer_sequence(playback=False,start=0,end=0);cmds.currentTime(-10);equal(points(result.changed[0]),wanted);cmds.currentTime(20);equal(points(result.changed[0]),wanted)
 report['passed'].append('single-zero-frame-constant-sequence')
 m,b=mesh();group=cmds.group(m,n='parent');cmds.setAttr(group+'.rz',25);cmds.setAttr(group+'.sx',1.4);cmds.setAttr(m+'.offsetParentMatrix',*[1,0,0,0,0,1,0,0,0,0,1,0,2,3,4,1],type='matrix');cmds.currentTime(0);wanted=points(m);cmds.currentTime(9);result=deformer_sequence(playback=False,start=0,end=0,nodes=[m]);cmds.currentTime(0);equal(points(result.changed[0]),wanted)
 report['passed'].append('parent-transform-scale-rotation-offset-parent-matrix-world-shape')
 m,b=mesh();other=cmds.duplicate(m,n='other')[0];before=ids();result=deformer_sequence(playback=False,start=-1,end=1,nodes=[m,other]);assert len(result.changed)==2;cmds.undo();assert ids()==before;cmds.redo();assert all(cmds.objExists(x) for x in result.changed)
 report['passed'].append('multiple-mesh-single-undo-complete-node-restoration')
 m,b=mesh();rejected(lambda:deformer_sequence(playback=False,start=2,end=1));rejected(lambda:deformer_sequence(playback=False,start=.5,end=1));cmds.setAttr(m+'.visibility',lock=True);rejected(lambda:deformer_sequence(playback=False,start=0,end=1))
 report['passed'].append('range-fractional-frame-and-locked-source-visibility-preflight')
 m,b=mesh();import ubik_maya_tools.features.animation_capture as capture
 old=capture._topology;calls=[0]
 def changed(shape):
  calls[0]+=1;value=old(shape);return value if calls[0]<3 else (999,(),())
 capture._topology=changed
 try:rejected(lambda:deformer_sequence(playback=False,start=0,end=2))
 finally:capture._topology=old
 assert cmds.getAttr(m+'.visibility');report['passed'].append('topology-change-after-real-target-creation-full-rollback')
 fresh();m=cmds.polyCube(n='dynamicTopology',ch=False)[0];smooth=cmds.polySmooth(m,divisions=0)[0];cmds.setKeyframe(smooth+'.divisions',t=0,v=0,itt='step',ott='step');cmds.setKeyframe(smooth+'.divisions',t=1,v=1,itt='step',ott='step');cmds.currentTime(9);cmds.select(m);rejected(lambda:deformer_sequence(playback=False,start=0,end=1));assert cmds.getAttr(m+'.visibility')
 report['passed'].append('real-animated-poly-smooth-topology-change-full-node-and-visibility-rollback')
 m,b=mesh();other=cmds.duplicate(m,n='second')[0];old=capture._snapshot;calls=[0]
 def failure(shape,name):
  calls[0]+=1
  if calls[0]==4:raise RuntimeError('Injected after first mesh sequence completed')
  return old(shape,name)
 capture._snapshot=failure
 try:rejected(lambda:deformer_sequence(playback=False,start=0,end=1,nodes=[m,other]))
 finally:capture._snapshot=old
 assert cmds.getAttr(m+'.visibility') and cmds.getAttr(other+'.visibility');report['passed'].append('second-mesh-failure-restores-first-mesh-hidden-state-and-entire-batch')
 fresh();n=cmds.createNode('transform',n='control')
 for frame,value in [(0,1),(2,5),(4,-2),(8,9)]:cmds.setKeyframe(n+'.tx',t=frame,v=value,itt='linear',ott='linear')
 cmds.select(n);cmds.currentTime(9);before=ids();oldkeys=cmds.keyframe(n+'.tx',q=True,tc=True);cmds.undoInfo(openChunk=True);cmds.bakeResults(n+'.tx',animation='objects',t=(2,4),sampleBy=.5,disableImplicitControl=False,preserveOutsideKeys=True,sparseAnimCurveBake=False,removeBakedAttributeFromLayer=False,bakeOnOverrideLayer=False,minimizeRotation=True,shape=False,simulation=False);expected=cmds.keyframe(n+'.tx',q=True,vc=True);cmds.undoInfo(closeChunk=True);cmds.undo();bake_animation(playback=False,start=2,end=4,sample=.5,nodes=[n]);equal(cmds.keyframe(n+'.tx',q=True,vc=True),expected);assert cmds.currentTime(q=True)==9 and cmds.keyframe(n+'.tx',q=True,tc=True)[0]==0 and cmds.keyframe(n+'.tx',q=True,tc=True)[-1]==8;cmds.undo();assert ids()==before and cmds.keyframe(n+'.tx',q=True,tc=True)==oldkeys;cmds.redo()
 report['passed'].append('native-animation-bake-half-frame-sampling-outside-keys-and-undo-redo')
 fresh();driver=cmds.createNode('transform',n='driver');n=cmds.createNode('transform',n='control');cmds.parentConstraint(driver,n)
 cmds.setKeyframe(driver+'.ty',t=1,v=0);cmds.setKeyframe(driver+'.ty',t=3,v=6);expected=[]
 for t in (1,2,3):cmds.currentTime(t);expected.append(cmds.getAttr(n+'.ty'))
 cmds.currentTime(9);bake_animation(playback=False,start=1,end=3,simulation=True,nodes=[n])
 for t,v in zip((1,2,3),expected):cmds.currentTime(t);assert abs(cmds.getAttr(n+'.ty')-v)<1e-5
 report['passed'].append('constraint-driven-animation-simulation-bake-native-values')
 fresh();a=cmds.joint(n='joint');cmds.setAttr(a+'.jointOrient',12,23,34);cmds.setAttr(a+'.rotateOrder',4);cmds.setAttr(a+'.rotateAxis',4,5,6);b=cmds.createNode('transform',n='control')
 for n in (a,b):
  for attr,v in zip(ATTRS,(1,2,3,23,45,67)):cmds.setAttr(n+'.'+attr,v)
 copy_pose(nodes=[a]);copy_pose(nodes=[b]);wanted=values(a);renamed=cmds.rename(a,'renamed');cmds.setAttr(renamed+'.tx',20);paste_pose(nodes=[renamed]);equal(values(renamed),wanted);cmds.undo();assert cmds.getAttr(renamed+'.tx')==20;cmds.redo();equal(values(renamed),wanted);assert len(inspect_pose().changed)==2
 report['passed'].append('joint-orient-rotate-axis-rotate-order-local-pose-merge-rename-undo-redo')
 copy_pose(replace=True,nodes=[b]);assert len(inspect_pose().changed)==1;cmds.undo();assert len(inspect_pose().changed)==2;cmds.redo();clear_pose();cmds.undo();assert len(inspect_pose().changed)==1
 report['passed'].append('replace-inspect-clear-record-undo')
 file=ROOT/'local/pose-validation.json';save_pose(str(file),overwrite=True);clear_pose();load_pose(str(file));cmds.currentUnit(linear='m',angle='rad');cmds.setAttr(b+'.tx',5);paste_pose(nodes=[b]);equal(values(b),[.01,.02,.03,*[math.radians(v) for v in (23,45,67)]]);cmds.currentUnit(linear='cm',angle='deg');cmds.file(rename=str(ROOT/'local/pose-validation.ma'));cmds.file(save=True,type='mayaAscii');cmds.file(new=True,f=True);cmds.file(str(ROOT/'local/pose-validation.ma'),open=True,f=True);assert inspect_pose().changed==['|control']
 report['passed'].append('json-and-scene-save-reopen-unit-independent-local-pose')
 fresh();b=cmds.createNode('transform',n='control');load_pose(str(file),matching='path');paste_pose(nodes=[b]);equal(values(b),(1,2,3,23,45,67));cmds.setKeyframe(b+'.tx',t=1,v=30);cmds.currentTime(1);rejected(lambda:paste_pose(nodes=[b]));paste_pose(key_pose=True,nodes=[b]);equal(values(b),(1,2,3,23,45,67));cmds.undo();assert cmds.getAttr(b+'.tx')==30;cmds.redo();cmds.setAttr(b+'.ry',lock=True);rejected(lambda:paste_pose(key_pose=True,nodes=[b]))
 report['passed'].append('cross-scene-full-path-match-keyed-pose-and-connected-locked-channel-preflight')
 file.write_text('{"format":"ubik-maya-pose","version":1,"poses":[{"uuid":"x","path":"|x","values":[true,0,0,0,0,0]}]}',encoding='utf-8');rejected(lambda:load_pose(str(file)));cmds.select(b);cmds.setAttr(b+'.ry',lock=False);cmds.lockNode(b,lock=True);rejected(lambda:bake_animation(playback=False,start=1,end=3));rejected(lambda:bake_animation(playback=False,start=1,end=3,sample=0))
 report['passed'].append('malformed-pose-and-invalid-bake-inputs-retain-scene')
 report['status']='passed'
except Exception:report.update(status='failed',error=traceback.format_exc())
(ROOT/'reports/validation/batch015-animation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report));maya.standalone.uninitialize()
