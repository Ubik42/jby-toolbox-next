import sys,json,traceback,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from maya.api import OpenMaya as om
from ubik_maya_tools.features import anchor_transform as tool
report=dict(status='running',passed=[],legacy_executed=False,host='Maya2025-standalone')
def matrix(n,t):return cmds.getAttr(n+'.worldMatrix[0]',time=t)
def close(a,b):assert len(a)==len(b) and max(abs(x-y) for x,y in zip(a,b))<1e-5,(a,b)
def ids():return set(cmds.ls(cmds.ls(long=True),uuid=True))
def rejected(fn):
 try:fn()
 except (ValueError,RuntimeError):return
 raise AssertionError('expected rejection')
def fixture(joint=False):
 cmds.file(new=True,force=True);cmds.currentUnit(linear='cm',angle='deg',time='film');p=cmds.createNode('joint' if joint else 'transform',name='parent');n=cmds.createNode('joint' if joint else 'transform',name='foot',parent=p);cmds.setAttr(n+'.translate',2,3,4);cmds.setAttr(n+'.rotate',12,35,-23)
 if joint:cmds.connectAttr(p+'.scale',n+'.inverseScale',force=True)
 for at,vs in [('tx',(0,7)),('ry',(0,68)),('sx',(1.2,2)),('sy',(1.3,.8)),('sz',(.9,1.5))]:
  for t,v in zip((0,4),vs):cmds.setKeyframe(p,at=at,time=t,value=v)
 cmds.select(n);return p,cmds.ls(n,long=True)[0]
def apply(nodes=None,**kwargs):return tool.anchor_transforms(nodes=nodes,range_mode='manual',start=0,end=4,**kwargs)
try:
 p,n=fixture();before=[matrix(n,t) for t in range(5)];uid=ids();cmds.currentTime(9);r=apply();assert cmds.currentTime(q=True)==9 and cmds.ls(sl=True,long=True)==[n]
 for t in range(5):close(matrix(n,t),before[0])
 cmds.undo();assert ids()==uid
 for t in range(5):close(matrix(n,t),before[t])
 cmds.redo();close(matrix(n,4),before[0]);report['passed'].append('world-anchor-frame-zero-current-time-selection-and-full-undo-redo')
 for joint in (False,True):
  for order in range(6):
   p,n=fixture(joint);cmds.setAttr(n+'.rotateOrder',order);cmds.setAttr(n+'.rotateAxis',7,3,12)
   if joint:cmds.setAttr(n+'.jointOrient',13,26,9)
   else:
    for a,v in [('rotatePivot',(1,2,-1)),('rotatePivotTranslate',(.2,.4,.6)),('scalePivot',(-.5,1,.4)),('scalePivotTranslate',(.1,-.3,.6))]:cmds.setAttr(n+'.'+a,*v)
   expected=matrix(n,0);apply([n])
   for t in range(5):close(matrix(n,t),expected)
 report['passed'].append('all-six-rotation-orders-pivots-rotate-axis-joint-orientation-and-live-scale-compensation')
 for mode in ('relative','legacy'):
  p,n=fixture();d=cmds.createNode('transform',name='movingPlatform');cmds.setAttr(d+'.translate',5,1,-2)
  for at,vs in [('tx',(5,9)),('rz',(25,85)),('sx',(1,1.5))]:
   for t,v in zip((0,4),vs):cmds.setKeyframe(d,at=at,time=t,value=v)
  anchor=om.MMatrix(matrix(n,0));initial=om.MMatrix(matrix(d,0)).inverse();expected=[list((initial*om.MMatrix(matrix(d,t))*anchor) if mode=='legacy' else (anchor*initial*om.MMatrix(matrix(d,t)))) for t in range(5)];apply([n,d],driver=d,driver_mode=mode)
  for t in range(5):close(matrix(n,t),expected[t])
 report['passed'].append('animated-driver-translation-rotation-scale-relative-mode-and-original-multiplication-mode')
 p,n=fixture();cmds.setAttr(n+'.offsetParentMatrix',*[1,0,0,0,0,1,0,0,0,0,1,0,3,2,-1,1],type='matrix');expected=matrix(n,0);apply([n]);close(matrix(n,4),expected);cmds.undo();cmds.setAttr(n+'.inheritsTransform',False);expected=matrix(n,0);apply([n]);close(matrix(n,4),expected);report['passed'].append('offset-parent-matrix-and-inherits-transform-disabled')
 for joint in (False,True):
  p,n=fixture(joint);expected={p:matrix(p,0),n:matrix(n,0)};apply([n,p])
  for obj,m in expected.items():
   for t in range(5):close(matrix(obj,t),m)
 report['passed'].append('parent-child-batch-topological-compensation-including-selected-joint-parent-scale')
 p,n=fixture();mid=cmds.createNode('transform',name='middle',parent=p);n=cmds.parent(n,mid)[0];n=cmds.ls(n,long=True)[0];expected={p:matrix(p,0),n:matrix(n,0)};apply([n,p]);close(matrix(n,4),expected[n]);report['passed'].append('selected-ancestor-through-unselected-intermediate-transform')
 p,n=fixture();cmds.setAttr(n+'.tx',lock=True);before=matrix(n,4);rejected(lambda:apply([n]));close(matrix(n,4),before);r=apply([n],skip_uneditable=True);assert n+'.translateX' in r.skipped and cmds.getAttr(n+'.tx')==2;report['passed'].append('locked-channel-full-preflight-and-explicit-partial-anchor')
 p,n=fixture();cmds.setAttr(p+'.tx',lock=True);expected=matrix(n,0);r=apply([n,p],skip_uneditable=True);assert '|parent.translateX' in r.skipped;close(matrix(n,4),expected);report['passed'].append('partially-editable-selected-parent-uses-actual-matrix-for-child')
 p,n=fixture();target=cmds.createNode('transform',name='constraintDriver');cmds.pointConstraint(target,n,maintainOffset=True);before=matrix(n,4);rejected(lambda:apply([n]));close(matrix(n,4),before);r=apply([n],skip_uneditable=True);assert len(r.skipped)==3;assert cmds.listConnections(n,type='pointConstraint');report['passed'].append('constraint-input-kept-and-explicit-skip-writes-only-editable-channels')
 p,n=fixture();cmds.currentUnit(linear='m',angle='rad');expected=matrix(n,0);apply([n]);close(matrix(n,4),expected);report['passed'].append('meter-and-radian-channel-conversion')
 p,n=fixture();cmds.setKeyframe(p,at='sx',time=2,value=0);rejected(lambda:apply([n]));report['passed'].append('singular-intermediate-scale-preflight')
 p,n=fixture();cmds.setAttr(n+'.scale',-1,1.3,.7);expected=matrix(n,0);apply([n]);close(matrix(n,4),expected);report['passed'].append('mirrored-negative-scale-world-matrix')
 p,n=fixture();rejected(lambda:apply([n],include_shear=False));report['passed'].append('required-shear-cannot-be-silently-discarded')
 p,n=fixture();child=cmds.createNode('transform',name='badDriver',parent=n);before=matrix(n,4);rejected(lambda:apply([n],driver=child));close(matrix(n,4),before);report['passed'].append('driver-descendant-cycle-preflight')
 p,n=fixture();cmds.setKeyframe(n,at='tx',time=-2,value=1);cmds.setKeyframe(n,at='tx',time=8,value=12);cmds.setKeyframe(n,at='tx',time=2.25,value=100);cmds.keyTangent(n,at='tx',time=(-2,-2),e=True,outTangentType='step');before=cmds.keyframe(n,at='tx',q=True,timeChange=True);tool.anchor_transforms([n] if False else '',nodes=[n],range_mode='manual',start=0,end=4,sample=.5);ts=cmds.keyframe(n,at='tx',q=True,timeChange=True);assert ts==[-2,0,.5,1,1.5,2,2.5,3,3.5,4,8];assert cmds.keyframe(n,at='tx',q=True,time=(-2,-2),valueChange=True)==[1] and cmds.keyframe(n,at='tx',q=True,time=(8,8),valueChange=True)==[12];cmds.undo();assert cmds.keyframe(n,at='tx',q=True,timeChange=True)==before;report['passed'].append('fractional-sampling-removes-stale-interior-subframes-and-preserves-outside-keys')
 p,n=fixture();cmds.playbackOptions(minTime=-2,maxTime=2);tool.anchor_transforms(nodes=[n],range_mode='playback');assert cmds.keyframe(n,at='tx',q=True,timeChange=True)==[-2,-1,0,1,2];report['passed'].append('negative-playback-range-inclusive-end')
 p,n=fixture();uid=ids();before=[matrix(n,t) for t in range(5)];original=cmds.setKeyframe;count=[0]
 def broken(*args,**kwargs):
  count[0]+=1
  if count[0]==15:raise RuntimeError('injected key write failure')
  return original(*args,**kwargs)
 cmds.setKeyframe=broken
 try:rejected(lambda:apply([n]))
 finally:cmds.setKeyframe=original
 assert ids()==uid
 for t in range(5):close(matrix(n,t),before[t])
 report['passed'].append('mid-write-failure-restores-original-curves-node-identities-and-animation')
 p,n=fixture();cmds.file(rename=str(ROOT/'work/anchor-reference.ma'));cmds.file(save=True,type='mayaAscii');cmds.file(new=True,force=True);cmds.file(str(ROOT/'work/anchor-reference.ma'),reference=True,namespace='rig');n='rig:foot';expected=matrix(n,0);apply([n]);close(matrix(n,4),expected);cmds.undo();assert not cmds.listConnections(n+'.tx',s=True,d=False);report['passed'].append('referenced-rig-new-local-animation-and-undo')
 p,n=fixture()
 for t,v in [(-2,0),(0,1),(4,5),(8,9)]:cmds.setKeyframe(n,at='tx',time=t,value=v)
 cmds.keyTangent(n,at='tx',e=True,weightedTangents=True);cmds.keyTangent(n,at='tx',e=True,time=(0,0),lock=False,inTangentType='fixed',inAngle=24,inWeight=1.3);cmds.keyTangent(n,at='tx',e=True,time=(4,4),lock=False,outTangentType='fixed',outAngle=38,outWeight=1.8)
 before={(t,flag):cmds.keyTangent(n,at='tx',q=True,time=(t,t),**{flag:True}) for t,flags in [(0,['inAngle','inWeight']),(4,['outAngle','outWeight'])] for flag in flags};apply([n])
 for (t,flag),v in before.items():close(cmds.keyTangent(n,at='tx',q=True,time=(t,t),**{flag:True}),v)
 report['passed'].append('boundary-fixed-tangent-angles-and-weights-preserved')
 p,n=fixture();other=cmds.createNode('transform',name='otherParent');cmds.parent(n,other,add=True);rejected(lambda:apply(['|parent|foot']));report['passed'].append('instanced-target-path-rejected-before-shared-channel-edits')
 p,n=fixture();cmds.namespace(add='left');cmds.namespace(add='right');a=cmds.rename(n,'left:foot');b=cmds.createNode('transform',name='right:foot',parent=p);cmds.setAttr(b+'.tx',-3);expected=[matrix(a,0),matrix(b,0)];apply([a,b]);close(matrix(a,4),expected[0]);close(matrix(b,4),expected[1]);report['passed'].append('namespaced-targets-with-same-leaf-name')
 p,n=fixture();cmds.setKeyframe(n,at='tx',time=0,value=2);cmds.setKeyframe(n,at='tx',time=4,value=5);curve=cmds.listConnections(n+'.tx',s=True,d=False)[0];other=cmds.createNode('transform',name='sharedConsumer');cmds.connectAttr(curve+'.output',other+'.tx');before=cmds.keyframe(curve,q=True,valueChange=True);rejected(lambda:apply([n]));assert cmds.keyframe(curve,q=True,valueChange=True)==before;report['passed'].append('shared-input-curve-preflight-preserves-unselected-consumer')
 report['status']='passed'
except Exception:report['status']='failed';report['error']=traceback.format_exc()
(ROOT/'reports/validation/batch017-anchor.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=True));maya.standalone.uninitialize()

