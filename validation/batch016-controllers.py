import json,sys,traceback,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features.spring_controllers import *
from ubik_maya_tools.features.spring_solver import bake_spring_chain
report=dict(status='running',passed=[],legacy_executed=False,host='Maya2025-standalone')
def ids():return set(cmds.ls(cmds.ls(long=True),uuid=True))
def fixture(nested=False):
 cmds.file(new=True,f=True);cmds.currentUnit(linear='cm',angle='deg');p=cmds.createNode('transform',n='anchor');controls=[]
 for i in range(3):
  n=cmds.createNode('transform',n='ctrl',parent=controls[-1] if nested and controls else p);n=cmds.ls(n,long=True)[0];cmds.setAttr(n+'.tx',3 if nested and i else i*3);controls.append(n)
 for t,v in [(0,-2),(1,0),(3,4),(6,-1),(9,3)]:cmds.setKeyframe(p,at='ty',time=t,value=v)
 for i,n in enumerate(controls):
  for t,v in [(0,-10),(1,0),(3,15+i*8),(6,-8),(9,18)]:cmds.setKeyframe(n,at='rz',time=t,value=v)
 cmds.select(controls);cmds.currentTime(2);return controls

def world(nodes,t):
 state=cmds.undoInfo(q=True,state=True);cmds.undoInfo(stateWithoutFlush=False)
 try:cmds.currentTime(t);return [cmds.xform(n,q=True,ws=True,matrix=True) for n in nodes]
 finally:cmds.undoInfo(stateWithoutFlush=state)
def close(a,b,tol=1e-5):assert max(abs(x-y) for aa,bb in zip(a,b) for x,y in zip(aa,bb))<tol
try:
 c=fixture();original={t:world(c,t) for t in range(1,7)};cmds.currentTime(2);before=ids();selection=cmds.ls(sl=True,long=True);r=bind_spring_controllers(playback=False,start=1,end=6,nodes=c);after=ids();root=r.changed[0]
 for t in range(1,7):close(world(c,t),original[t])
 assert inspect_spring_controller_bindings(nodes=[c[1]],all_objects=False).details[root]['controllers']==c;cmds.undo();assert ids()==before;cmds.redo();assert ids()==after and cmds.ls(sl=True,long=True)==selection;report['passed'].append('sampled-source-controller-world-transform-parity-and-binding-uuid-undo-redo')
 proxies=inspect_spring_controller_bindings().details[root]['proxies'];bake_spring_chain(playback=False,start=1,end=6,nodes=[proxies[0]],collisions=False,wind=False);assert max(abs(a-b) for a,b in zip(world(c,3)[1],original[3][1]))>.01;report['passed'].append('real-proxy-solver-drives-original-controllers-with-existing-animation-inputs')
 expected={t:world(c,t) for t in range(1,7)};cmds.currentTime(2);before=ids();r=clear_spring_controller_bindings(playback=False,start=1,end=6,nodes=[c[1]]);assert len(r.layers)==1 and not cmds.objExists(root)
 for t in range(1,7):close(world(c,t),expected[t])
 cmds.undo();assert ids()==before and cmds.objExists(root);cmds.redo();report['passed'].append('result-layer-bake-restores-original-inputs-and-preserves-evaluated-motion-undo-redo')
 for t in (0,9):
  cmds.setAttr(r.layers[0]+'.mute',True);a=world(c,t);cmds.setAttr(r.layers[0]+'.mute',False);close(a,world(c,t))
 report['passed'].append('result-layer-weight-restores-original-animation-outside-requested-range')
 c=fixture(True);original={t:world(c,t) for t in range(1,7)};r=bind_spring_controllers(playback=False,start=1,end=6,nodes=c)
 for t in range(1,7):close(world(c,t),original[t])
 clear_spring_controller_bindings(bake=False,nodes=[c[0]])
 for t in range(1,7):close(world(c,t),original[t])
 report['passed'].append('nested-controller-chain-native-parent-compensation-and-original-animation-restoration')
 c=fixture();original={t:world(c,t) for t in (0,1,3,6,9)};r=bind_spring_controllers(playback=False,start=1,end=6,nodes=c);proxies=r.details[r.changed[0]]['proxies'];bake_spring_chain(playback=False,start=1,end=6,nodes=[proxies[0]],collisions=False,wind=False);expected={t:world(c,t) for t in range(1,7)};clear_spring_controller_bindings(on_layer=False,playback=False,start=1,end=6,nodes=[c[0]])
 for t in range(1,7):close(world(c,t),expected[t])
 for t in (0,9):close(world(c,t),original[t])
 report['passed'].append('direct-channel-result-bake-preserves-original-outside-animation')

 c=fixture();layer=cmds.animLayer('existingLayer',override=True)
 for n in c:
  cmds.animLayer(layer,e=True,attribute=n+'.rotateZ')
  for t,v in [(1,5),(3,25),(6,-15)]:cmds.setKeyframe(n,at='rotateZ',animLayer=layer,noResolve=True,time=t,value=v)
 original={t:world(c,t) for t in (0,1,3,6,9)};r=bind_spring_controllers(playback=False,start=1,end=6,nodes=c);proxies=r.details[r.changed[0]]['proxies'];bake_spring_chain(playback=False,start=1,end=6,nodes=[proxies[0]],collisions=False,wind=False);expected={t:world(c,t) for t in range(1,7)};clear_spring_controller_bindings(playback=False,start=1,end=6,nodes=[c[0]])
 for t in range(1,7):close(world(c,t),expected[t])
 for t in (0,9):close(world(c,t),original[t])
 assert cmds.objExists(layer);report['passed'].append('existing-override-animation-layer-preserved-with-new-independent-result-layer')
 c=fixture();target=cmds.createNode('transform',n='originalConstraintTarget');cmds.setAttr(target+'.tx',1);con=cmds.pointConstraint(target,c[0])[0];original={t:world(c,t) for t in (0,1,3,6,9)};r=bind_spring_controllers(playback=False,start=1,end=6,nodes=c)
 for t in (1,3,6):close(world(c,t),original[t])
 clear_spring_controller_bindings(playback=False,start=1,end=6,nodes=[c[0]]);assert cmds.objExists(con)
 for t in (0,9):close(world(c,t),original[t])
 report['passed'].append('original-constraint-connections-retained-and-result-layer-preserves-outside-input')
 c=fixture();cmds.setAttr(c[0]+'.translateX',lock=True);original={t:world(c,t) for t in range(1,7)};r=bind_spring_controllers(translate=False,playback=False,start=1,end=6,nodes=c)
 for t in range(1,7):close(world(c,t),original[t])
 clear_spring_controller_bindings(bake=False,nodes=[c[0]]);assert cmds.getAttr(c[0]+'.tx',lock=True);report['passed'].append('rotation-only-binding-supports-locked-translation-channels')
 c=fixture();cmds.namespace(add='rig');c[1]=cmds.rename(c[1],'rig:ctrl');c=cmds.ls(c,long=True);r=bind_spring_controllers(playback=False,start=1,end=6,nodes=c);proxyuid=cmds.ls(r.details[r.changed[0]]['proxies'][-1],uuid=True)[0];root=cmds.rename(r.changed[0],'renamedBinding');proxy=cmds.rename(cmds.ls(proxyuid,long=True)[0],'rig:renamedProxy');c[1]=cmds.rename(c[1],'rig:renamedController');check=inspect_spring_controller_bindings(all_objects=False,nodes=[proxy]);assert cmds.ls(c[1],long=True)[0] in next(iter(check.details.values()))['controllers'];clear_spring_controller_bindings(bake=False,nodes=[proxy]);assert cmds.objExists(c[1]);report['passed'].append('namespace-and-controller-proxy-root-renaming-resolved-by-uuid')
 def reject(call):
  before=ids();selection=cmds.ls(sl=True,long=True);time=cmds.currentTime(q=True);cmds.flushUndo()
  try:call()
  except (ValueError,RuntimeError):pass
  else:raise AssertionError('Expected rejection')
  assert ids()==before and cmds.ls(sl=True,long=True)==selection and cmds.currentTime(q=True)==time and cmds.undoInfo(q=True,undoQueueEmpty=True)
 c=fixture();cmds.setAttr(c[1]+'.rz',lock=True);reject(lambda:bind_spring_controllers(playback=False,start=1,end=6,nodes=c));cmds.setAttr(c[1]+'.rz',lock=False);reject(lambda:bind_spring_controllers(sample=0,nodes=c));reject(lambda:bind_spring_controllers(nodes=[c[0]]));report['passed'].append('locked-channel-invalid-sampling-and-short-selection-preflight-with-no-scene-write')
 c=fixture();r=bind_spring_controllers(playback=False,start=1,end=6,nodes=c);reject(lambda:bind_spring_controllers(playback=False,start=1,end=6,nodes=c));report['passed'].append('duplicate-binding-rejected-before-connection-replacement')
 proxies=r.details[r.changed[0]]['proxies'];foreign=cmds.createNode('transform',n='foreignChild',parent=proxies[1]);reject(lambda:clear_spring_controller_bindings(bake=False,nodes=[c[0]]));cmds.delete(foreign);report['passed'].append('foreign-child-protection-preserves-controller-binding')
 foreign=cmds.createNode('transform',n='foreignConnection');cmds.connectAttr(proxies[1]+'.rx',foreign+'.rx');reject(lambda:clear_spring_controller_bindings(bake=False,nodes=[c[0]]));cmds.delete(foreign);report['passed'].append('foreign-external-connection-protection-preserves-scene')
 cmds.parent(proxies[-1],world=True);reject(lambda:clear_spring_controller_bindings(bake=False,nodes=[c[0]]));report['passed'].append('moved-owned-node-protection-rejects-identity-valid-but-changed-hierarchy')
 c=fixture();before=ids();original={t:world(c,t) for t in (1,3,6)};cmds.currentTime(2);selection=cmds.ls(sl=True,long=True);connect=cmds.connectAttr
 def failing_connect(a,b,*args,**kwargs):
  if 'springControllerBlend' in a and b.endswith('.rotateZ'):raise RuntimeError('Injected mid-binding failure')
  return connect(a,b,*args,**kwargs)
 cmds.connectAttr=failing_connect
 try:
  try:bind_spring_controllers(playback=False,start=1,end=6,nodes=c)
  except RuntimeError:pass
  else:raise AssertionError('Expected failure')
 finally:cmds.connectAttr=connect
 assert ids()==before and cmds.currentTime(q=True)==2 and cmds.ls(sl=True,long=True)==selection
 for t in (1,3,6):close(world(c,t),original[t])
 report['passed'].append('injected-mid-binding-failure-restores-original-connections-uuids-time-and-selection')
 c=fixture();r=bind_spring_controllers(playback=False,start=1,end=6,nodes=c);before=ids();original={t:world(c,t) for t in (1,3,6)};cmds.currentTime(2);setkey=cmds.setKeyframe
 def failing_key(*args,**kwargs):
  if kwargs.get('animLayer'):raise RuntimeError('Injected result-bake failure')
  return setkey(*args,**kwargs)
 cmds.setKeyframe=failing_key
 try:
  try:clear_spring_controller_bindings(playback=False,start=1,end=6,nodes=[c[0]])
  except RuntimeError:pass
  else:raise AssertionError('Expected failure')
 finally:cmds.setKeyframe=setkey
 assert ids()==before and cmds.currentTime(q=True)==2 and inspect_spring_controller_bindings().changed==r.changed
 for t in (1,3,6):close(world(c,t),original[t])
 report['passed'].append('injected-result-layer-key-failure-restores-full-binding-and-evaluated-animation')
 c=fixture();cmds.currentUnit(linear='m',angle='rad');original={t:world(c,t) for t in (1,1.5,3,6)};r=bind_spring_controllers(playback=False,start=1,end=6,sample=.5,nodes=c)
 for t in (1,1.5,3,6):close(world(c,t),original[t])
 clear_spring_controller_bindings(playback=False,start=1,end=6,sample=.5,nodes=[c[0]])
 for t in (1,1.5,3,6):close(world(c,t),original[t])
 report['passed'].append('meter-radian-and-subframe-reference-and-result-world-matrix-parity')
 c=fixture();cmds.setAttr(c[1]+'.rotateAxisX',18);cmds.setAttr(c[1]+'.rotateOrder',4);cmds.setAttr(c[1]+'.rotatePivot',1,2,0);cmds.setAttr(c[1]+'.scalePivot',.5,0,0);original={t:world(c,t) for t in (1,3,6)};r=bind_spring_controllers(playback=False,start=1,end=6,nodes=c)
 for t in (1,3,6):close(world(c,t),original[t])
 clear_spring_controller_bindings(bake=False,nodes=[c[0]]);report['passed'].append('static-rotate-axis-rotation-order-and-nonzero-pivots-preserved')
 c=fixture();cmds.file(rename=str(ROOT/'work/controller-reference.ma'));cmds.file(save=True,type='mayaAscii');cmds.file(new=True,f=True);cmds.file(str(ROOT/'work/controller-reference.ma'),reference=True,namespace='referenced');c=cmds.ls('referenced:ctrl*',type='transform',long=True);c.sort();original={t:world(c,t) for t in (0,1,3,6,9)};r=bind_spring_controllers(playback=False,start=1,end=6,nodes=c);clear_spring_controller_bindings(playback=False,start=1,end=6,nodes=[c[0]])
 for t in (0,1,3,6,9):close(world(c,t),original[t])
 assert all(cmds.referenceQuery(n,isNodeReferenced=True) for n in c);report['passed'].append('real-referenced-controllers-reference-edits-and-native-result-layer-bake')

 c=fixture(True);cmds.setAttr('anchor.sx',-1);cmds.setAttr(c[1]+'.scale',-1,1.2,.8);cmds.setAttr(c[1]+'.shearXY',.15);original={t:world(c,t) for t in (1,3,6)};r=bind_spring_controllers(playback=False,start=1,end=6,nodes=c)
 for t in (1,3,6):close(world(c,t),original[t])
 clear_spring_controller_bindings(playback=False,start=1,end=6,nodes=[c[0]])
 for t in (1,3,6):close(world(c,t),original[t])
 report['passed'].append('negative-controller-and-parent-scale-nonuniform-scale-and-shear-native-world-parity')
 cmds.file(new=True,f=True);cmds.currentUnit(linear='cm',angle='deg');cmds.select(clear=True);c=[]
 for i in range(3):c.append(cmds.joint(n='jointControl',p=(i*3,0,0)))
 c=cmds.ls(c,long=True);cmds.setAttr(c[1]+'.jointOrientY',20);cmds.setAttr(c[1]+'.rotateAxisX',15);cmds.setAttr(c[2]+'.jointOrientZ',12)
 for t,v in [(1,1),(3,1.5),(6,.8)]:cmds.setKeyframe(c[0],at='scaleX',time=t,value=v);cmds.setKeyframe(c[0],at='rotateZ',time=t,value=v*20)
 original={t:world(c,t) for t in (1,3,6)};r=bind_spring_controllers(playback=False,start=1,end=6,nodes=c)
 for t in (1,3,6):close(world(c,t),original[t])
 clear_spring_controller_bindings(bake=False,nodes=[c[0]]);report['passed'].append('joint-controls-joint-orient-rotate-axis-and-animated-inverse-scale-compensation')
 c=fixture()
 for t,v in [(1,0),(3,20),(6,-8)]:cmds.setKeyframe(c[1],at='rotateAxisX',time=t,value=v);cmds.setKeyframe(c[1],at='rotatePivotY',time=t,value=v*.02)
 cmds.setAttr(c[1]+'.offsetParentMatrix',*[1,0,0,0,0,1,0,0,0,0,1,0,2,1,0,1],type='matrix');original={t:world(c,t) for t in (1,3,6)};r=bind_spring_controllers(playback=False,start=1,end=6,nodes=c)
 for t in (1,3,6):close(world(c,t),original[t])
 clear_spring_controller_bindings(playback=False,start=1,end=6,nodes=[c[0]])
 for t in (1,3,6):close(world(c,t),original[t])
 report['passed'].append('animated-rotate-axis-pivot-and-static-offset-parent-matrix-live-adapter-parity')
 c=fixture();r=bind_spring_controllers(playback=False,start=1,end=6,nodes=c);original={t:world(c,t) for t in (1,3,6)};cmds.file(rename=str(ROOT/'work/spring-controller-binding.ma'));cmds.file(save=True,type='mayaAscii');cmds.file(str(ROOT/'work/spring-controller-binding.ma'),open=True,force=True);assert len(inspect_spring_controller_bindings().changed)==1
 for t in (1,3,6):close(world(c,t),original[t])
 clear_spring_controller_bindings(bake=False,nodes=[c[0]]);report['passed'].append('native-scene-save-reopen-retains-owned-plugin-node-and-binding-identity')

 c=fixture(True);reject(lambda:bind_spring_controllers(playback=False,start=1,end=6,nodes=[c[-1],c[0]]));report['passed'].append('reverse-hierarchy-selection-cycle-rejected-before-owned-node-creation')
 c=fixture();cmds.setAttr(c[1]+'.sx',0);reject(lambda:bind_spring_controllers(playback=False,start=1,end=6,nodes=c));report['passed'].append('singular-controller-matrix-rejection-restores-time-selection-and-scene')
 c=fixture();d=[];other=cmds.createNode('transform',n='otherAnchor')
 for i in range(3):
  n=cmds.createNode('transform',n=c[i].rsplit('|',1)[-1],parent=other);cmds.setAttr(n+'.tx',i*3);d.append(cmds.ls(n,long=True)[0])
 bind_spring_controllers(playback=False,start=1,end=6,nodes=c);bind_spring_controllers(playback=False,start=1,end=6,nodes=d);assert len(inspect_spring_controller_bindings().changed)==2;before=ids();r=clear_spring_controller_bindings(bake=False,all_objects=True);assert len(r.changed)==6 and not cmds.ls(type='ubikSpringControllerChannels');cmds.undo();assert ids()==before and len(inspect_spring_controller_bindings().changed)==2;report['passed'].append('two-bindings-with-duplicate-leaf-names-owned-clear-all-and-uuid-undo')

 c=fixture();cmds.setAttr(c[0]+'.inheritsTransform',False);cmds.setAttr(c[1]+'.inheritsTransform',False);original={t:world(c,t) for t in (1,3,6)};r=bind_spring_controllers(playback=False,start=1,end=6,nodes=c)
 for t in (1,3,6):close(world(c,t),original[t])
 clear_spring_controller_bindings(playback=False,start=1,end=6,nodes=[c[0]])
 for t in (1,3,6):close(world(c,t),original[t])
 report['passed'].append('disabled-transform-inheritance-controller-parent-matrix-and-binding-anchor-parity')
 report['status']='passed'
except Exception:report.update(status='failed',error=traceback.format_exc())
(ROOT/'reports/validation/batch016-controllers.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report));maya.standalone.uninitialize()
