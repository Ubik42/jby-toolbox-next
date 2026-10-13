import json,sys,traceback,math,random
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features import keyframe_offsets as tool
report=dict(status='running',passed=[],legacy_executed=False,host='Maya2025-standalone')
def fixture():
 cmds.file(new=True,force=True);cmds.currentUnit(time='film',angle='deg',linear='cm');objects=[]
 for name in ('c','a','b'):
  n=cmds.createNode('transform',name=name);objects.append(n)
  for at in ('tx','ry'):
   for t,v in ((1,0),(4,3),(8,7)):cmds.setKeyframe(n,attribute=at,time=t,value=v)
 cmds.select(objects);return objects
def times(n,at='tx'):return cmds.keyframe(n,attribute=at,query=True,timeChange=True)
def values(n,at='tx'):return cmds.keyframe(n,attribute=at,query=True,valueChange=True)
def check(values_,expected):assert len(values_)==len(expected) and all(math.isclose(a,b,abs_tol=1e-6) for a,b in zip(values_,expected)),(values_,expected)
def rejected(fn):
 try:fn()
 except (ValueError,RuntimeError):return
 raise AssertionError('expected rejection')
try:
 ns=fixture();sel=cmds.ls(sl=True,long=True);cmds.currentTime(3);tool.offset_keyframes(amount=-2.5,scope='all');check(times(ns[0]),[-1.5,1.5,5.5]);assert cmds.currentTime(q=True)==3 and cmds.ls(sl=True,long=True)==sel;cmds.undo();check(times(ns[0]),[1,4,8]);cmds.redo();check(times(ns[1]),[-1.5,1.5,5.5]);report['passed'].append('fractional-negative-time-all-channels-undo-redo-selection-time')
 for order in ('selection','reverse','name','name_reverse','random'):
  ns=fixture();expected=ns[:]
  if order=='reverse':expected.reverse()
  elif order in ('name','name_reverse'):expected.sort(reverse=order=='name_reverse')
  elif order=='random':random.Random(23).shuffle(expected)
  tool.offset_keyframes(amount=2,mode='stagger',order=order,scope='all',seed=23)
  for i,n in enumerate(expected,1):check(times(n),[1+2*i,4+2*i,8+2*i]);check(times(n,'ry'),times(n))
 report['passed'].append('five-object-orders-and-first-stagger-increment-with-multiple-channels')
 ns=fixture();tool.offset_keyframes(amount=2,change='value',attributes=['tx'],scope='all');check(values(ns[0]),[2,5,9]);check(values(ns[0],'ry'),[0,3,7]);cmds.undo();check(values(ns[0]),[0,3,7]);report['passed'].append('value-offset-and-explicit-channel-filter')
 ns=fixture();curve=cmds.keyframe(ns[0],at='tx',q=True,name=True)[0];cmds.select(clear=True);cmds.selectKey(curve,time=(4,4));tool.offset_keyframes(amount=1);check(cmds.keyframe(curve,q=True,timeChange=True),[1,5,8]);cmds.undo();check(cmds.keyframe(curve,q=True,timeChange=True),[1,4,8]);report['passed'].append('graph-selected-key-precedence-with-empty-object-selection')
 ns=fixture();curve=cmds.keyframe(ns[0],at='tx',q=True,name=True)[0];cmds.selectKey(curve,time=(1,1));cmds.selectKey(curve,add=True,time=(8,8));tool.offset_keyframes(amount=10,scope='selected');check(times(ns[0]),[4,11,18]);check(values(ns[0]),[3,0,7]);cmds.undo();check(values(ns[0]),[0,3,7]);report['passed'].append('disjoint-selected-keys-cross-unselected-key-with-values-preserved')
 ns=fixture();cmds.selectKey(ns[0],at='tx',time=(1,1));before=times(ns[0]);rejected(lambda:tool.offset_keyframes(amount=3));check(times(ns[0]),before);report['passed'].append('selected-key-collision-preflight-no-writes')
 for change in ('time','value'):
  ns=fixture();first=tool.offset_keyframes(amount=-4,mode='random',change=change,scope='all',seed=32).offsets;cmds.undo();second=tool.offset_keyframes(amount=-4,mode='random',change=change,scope='all',seed=32).offsets;assert first==second and all(-5<v<=0 for v in first.values())
 report['passed'].append('seeded-negative-random-time-and-value-repeatability')
 ns=fixture();cmds.setAttr(ns[1]+'.tx',lock=True);rejected(lambda:tool.offset_keyframes(scope='all'));check(times(ns[0]),[1,4,8]);cmds.setAttr(ns[1]+'.tx',lock=False);curve=cmds.keyframe(ns[1],at='tx',q=True,name=True)[0];cmds.lockNode(curve,lock=True);rejected(lambda:tool.offset_keyframes(scope='all'));check(times(ns[0]),[1,4,8]);report['passed'].append('locked-target-and-curve-reject-whole-operation')
 ns=fixture();shared=cmds.keyframe(ns[0],at='tx',q=True,name=True)[0];cmds.connectAttr(shared+'.output',ns[1]+'.tx',force=True);rejected(lambda:tool.offset_keyframes(ns[:2],mode='stagger',attributes=['tx'],scope='all'));tool.offset_keyframes(ns[:2],attributes=['tx'],scope='all');check(times(ns[0]),[2,5,9]);check(times(ns[1]),[2,5,9]);report['passed'].append('shared-curves-deduplicated-and-conflicting-stagger-rejected')
 ns=fixture();curve=cmds.keyframe(ns[0],at='tx',q=True,name=True)[0];cmds.keyTangent(curve,edit=True,weightedTangents=True);cmds.keyTangent(curve,index=(1,1),edit=True,inTangentType='fixed',outTangentType='fixed',inAngle=20,outAngle=30);cmds.keyframe(curve,index=(1,1),edit=True,breakdown=True);snapshot=cmds.keyTangent(curve,q=True,inAngle=True);tool.offset_keyframes([curve],amount=2,scope='all');check(cmds.keyTangent(curve,q=True,inAngle=True),snapshot);assert cmds.keyframe(curve,q=True,breakdown=True)==[6.];report['passed'].append('weighted-tangents-and-breakdown-metadata-preserved')
 ns=fixture();curve=cmds.keyframe(ns[0],at='tx',q=True,name=True)[0]
 for mode,number in tool.INFINITY.items():
  tool.set_curve_infinity([curve],side='pre',mode=mode);assert cmds.getAttr(curve+'.preInfinity')==number and cmds.getAttr(curve+'.postInfinity')==0;cmds.undo();assert cmds.getAttr(curve+'.preInfinity')==0
 tool.set_curve_infinity([curve],side='both',mode='cycleRelative');cmds.currentTime(15);assert math.isclose(cmds.getAttr(ns[0]+'.tx'),14,abs_tol=1e-5);report['passed'].append('all-five-infinity-modes-side-isolation-undo-and-real-outside-range-value')
 ns=fixture();sdk=cmds.createNode('animCurveUU');cmds.setKeyframe(sdk,float=0,value=0);cmds.setKeyframe(sdk,float=1,value=2);cmds.select(ns);tool.select_time_curves();assert sdk not in cmds.ls(sl=True) and len(cmds.ls(sl=True))==6;cmds.undo();assert cmds.ls(sl=True)==ns;tool.offset_keyframes([sdk],change='value',amount=2,scope='all');check(cmds.keyframe(sdk,q=True,valueChange=True),[2,4]);rejected(lambda:tool.offset_keyframes([sdk],scope='all'));report['passed'].append('select-only-time-curves-selection-undo-and-driven-key-value-edit')
 ns=fixture();cmds.currentUnit(angle='rad',linear='m',time='ntsc');tool.offset_keyframes([ns[0]],amount=.5,change='value',attributes=['ry'],scope='all');check(values(ns[0],'ry'),[.5,math.radians(3)+.5,math.radians(7)+.5]);report['passed'].append('radian-scene-value-offset-native-unit-conversion')
 ns=fixture();cmds.select(ns[0]);basecurve=cmds.keyframe(ns[0],at='tx',q=True,name=True)[0];layer=cmds.animLayer('extra',addSelectedObjects=True);cmds.setKeyframe(ns[0],at='tx',animLayer=layer,time=4,value=10);curves=[basecurve]+(cmds.animLayer(layer,q=True,animCurves=True) or []);assert len(curves)==2;before={c:cmds.keyframe(c,q=True,timeChange=True) for c in curves};r=tool.offset_keyframes([ns[0]],scope='all',attributes=['tx'],amount=3)
 for c,ts in before.items():check(cmds.keyframe(c,q=True,timeChange=True),[t+3 for t in ts])
 assert len(r.changed)==len(before);cmds.undo();report['passed'].append('animation-layer-curves-found-and-shifted-with-base-layer')
 ns=fixture();orig=cmds.keyframe;writes=[0]
 def injected(*args,**kwargs):
  if kwargs.get('edit') and ('timeChange' in kwargs or 'valueChange' in kwargs):
   writes[0]+=1
   if writes[0]==2:raise RuntimeError('injected write failure')
  return orig(*args,**kwargs)
 cmds.keyframe=injected
 try:rejected(lambda:tool.offset_keyframes(scope='all'))
 finally:cmds.keyframe=orig
 for n in ns:check(times(n),[1,4,8])
 report['passed'].append('injected-mid-batch-write-failure-atomic-undo')
 ns=fixture();cmds.file(rename=str(ROOT/'work/offset-reference.ma'));cmds.file(save=True,type='mayaAscii');cmds.file(new=True,force=True);cmds.file(str(ROOT/'work/offset-reference.ma'),reference=True,namespace='ref');rejected(lambda:tool.offset_keyframes(['ref:c'],scope='all'));check(times('ref:c'),[1,4,8]);report['passed'].append('referenced-source-curves-explicit-rejection-with-no-scene-edits')
 ns=fixture();curve=cmds.keyframe(ns[0],at='tx',q=True,name=True)[0];cmds.keyframe(curve,e=True,index=(1,1),breakdown=True);cmds.selectKey(curve,time=(1,1));tool.offset_keyframes(amount=1);check(times(ns[0]),[2,4+4/7,8]);check(cmds.keyframe(curve,q=True,selected=True,timeChange=True),[2]);cmds.undo();check(times(ns[0]),[1,4,8]);report['passed'].append('native-breakdown-ratio-adjustment-and-active-key-selection-retained')
 ns=fixture();cmds.selectKey(ns[0],at='tx',time=(1,1));tool.offset_keyframes([ns[1]],scope='all',amount=2);check(times(ns[1]),[3,6,10]);check(times(ns[0]),[1,4,8]);report['passed'].append('explicit-all-scope-ignores-other-selected-keys')
 ns=fixture();cmds.setAttr(ns[0]+'.ry',lock=True);rejected(lambda:tool.offset_keyframes([ns[0]],scope='all'));check(times(ns[0]),[1,4,8]);cmds.setAttr(ns[0]+'.ry',lock=False);cmds.select(ns[0]);layer=cmds.animLayer('lockedLayer',addSelectedObjects=True);cmds.setKeyframe(ns[0],at='tx',animLayer=layer,time=4,value=10);cmds.setAttr(layer+'.lock',True);rejected(lambda:tool.offset_keyframes([ns[0]],scope='all'));check(times(ns[1]),[1,4,8]);report['passed'].append('locked-angle-destination-through-conversion-and-locked-animation-layer')
 report['status']='passed'
except Exception:report['status']='failed';report['error']=traceback.format_exc()
(ROOT/'reports/validation/batch017-offsets.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=True));maya.standalone.uninitialize()


