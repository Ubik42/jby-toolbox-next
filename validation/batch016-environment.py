import sys,json,traceback,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features.spring_environment import *
from ubik_maya_tools.features.spring_environment import _id,_record
report=dict(status='running',passed=[],legacy_executed=False,host='Maya2025-standalone')
def ids():return set(cmds.ls(cmds.ls(long=True),uuid=True))
def new():cmds.file(new=True,f=True);cmds.select(clear=True)
def close(a,b):assert len(a)==len(b) and all(abs(x-y)<1e-6 for x,y in zip(a,b)),(a,b)
def rejects(call):
 before=ids();selection=cmds.ls(sl=True,long=True);cmds.flushUndo()
 try:call()
 except (ValueError,RuntimeError):pass
 else:raise AssertionError('Expected preflight rejection')
 assert ids()==before and cmds.ls(sl=True,long=True)==selection and cmds.undoInfo(q=True,undoQueueEmpty=True)
try:
 new();before=ids();r=create_spring_wind();w=r.changed[0];uid=_id(w);assert cmds.getAttr(w+'.minForce')==.5 and cmds.getAttr(w+'.maxForce')==1. and cmds.getAttr(w+'.frequency')==1.;assert _record(w)[0]['kind']=='wind';cmds.undo();assert ids()==before;cmds.redo();assert _id(w)==uid
 report['passed'].append('native-wind-geometry-parameters-owned-uuid-complete-undo-redo')
 new();t=cmds.createNode('transform',name='target');cmds.xform(t,ws=True,t=(3,4,5),ro=(10,30,70));old=cmds.xform(t,q=True,ws=True,m=True);cmds.select(t);w=create_spring_wind().changed[0];close(cmds.xform(w,q=True,ws=True,m=True),old);assert cmds.ls(sl=True)==[t];cmds.setKeyframe(w,at='maxForce',t=1,v=1);cmds.setKeyframe(w,at='maxForce',t=5,v=4);cmds.currentTime(5);assert inspect_spring_environment().details[w]['maxForce']==4
 report['passed'].append('wind-target-world-matrix-selection-preserved-and-real-animated-parameters')
 new();before=ids();c=create_spring_capsules(length=8,radius=2).changed[0];data=inspect_spring_environment().details[c];close(data['endpoints'][0],[-4,0,0]);close(data['endpoints'][1],[4,0,0]);assert data['radius']==2.;cmds.undo();assert ids()==before;cmds.redo();assert len(inspect_spring_environment().details)==1
 report['passed'].append('origin-capsule-native-geometry-length-radius-endpoints-and-all-node-undo-redo')
 cmds.setAttr(c+'.length',12);cmds.setAttr(c+'.radius',3);data=inspect_spring_environment().details[c];close(data['endpoints'][1],[6,0,0]);record,owned=_record(c);spheres=[n for n in owned if cmds.nodeType(n)=='polySphere'];assert all(cmds.getAttr(n+'.radius')==3 for n in spheres)
 cmds.setKeyframe(c,at='length',t=1,v=12);cmds.setKeyframe(c,at='length',t=5,v=20);cmds.currentTime(5);close(inspect_spring_environment().details[c]['endpoints'][1],[10,0,0])
 report['passed'].append('animated-capsule-length-live-endpoint-geometry-and-radius-history-connections')
 new();cmds.namespace(add='a');a=cmds.joint(n='a:bone',p=(2,3,4));b=cmds.joint(n='a:tip',p=(5,7,4));cmds.select(a);old=ids();c=create_spring_capsules(radius=.6).changed[0];ends=inspect_spring_environment().details[c]['endpoints'];close(ends[0],[2,3,4]);close(ends[1],[5,7,4]);assert cmds.listRelatives(c,p=True,f=True)==['|a:bone'];assert cmds.ls(sl=True)==['a:bone'];cmds.undo();assert ids()==old;cmds.redo();cmds.setAttr(a+'.tx',5);data=inspect_spring_environment().details[c];close(data['endpoints'][0],[5,3,4]);close(data['endpoints'][1],[8,7,4]);cmds.rename(c,'renamedCapsule');assert len(inspect_spring_environment().details)==1
 report['passed'].append('arbitrary-axis-bone-endpoints-parent-follow-namespace-rename-selection-and-uuid-undo')
 new();a=cmds.joint(n='base',p=(0,0,0));b=cmds.joint(n='tip',p=(5,0,0));cmds.select(a);c=create_spring_capsules(attach=False).changed[0];assert not cmds.listRelatives(c,p=True);cmds.setAttr(a+'.ty',10);close(inspect_spring_environment().details[c]['endpoints'][0],[0,0,0])
 report['passed'].append('detached-capsule-retains-world-placement-after-original-bone-movement')
 new();a=cmds.joint(n='root',p=(0,0,0));cmds.joint(n='one',p=(1,0,0));cmds.select(a);cmds.joint(n='two',p=(0,1,0));rejects(lambda:create_spring_capsules(nodes=[a]));cmds.delete('two');cmds.lockNode(a,lock=True);rejects(lambda:create_spring_capsules(nodes=[a]));cmds.lockNode(a,lock=False);cmds.setAttr('one.tx',0);rejects(lambda:create_spring_capsules(nodes=[a]))
 report['passed'].append('branched-zero-length-and-locked-parent-preflight-without-scene-or-undo-mutation')
 new();before=ids();p=create_spring_plane(width=7,depth=9).changed[0];data=inspect_spring_environment().details[p];assert data['width']==7 and data['depth']==9;cmds.setAttr(p+'.width',11);record,owned=_record(p);history=next(n for n in owned if cmds.nodeType(n)=='polyPlane');assert cmds.getAttr(history+'.width')==11;cmds.undo();cmds.undo();assert ids()==before;cmds.redo();assert cmds.objExists(p)
 report['passed'].append('finite-plane-dimension-history-front-face-and-native-creation-undo-redo')
 new();create_spring_wind();create_spring_capsules();create_spring_plane();cmds.select(clear=True);before=ids();cmds.file(modified=False);cmds.flushUndo();data=inspect_spring_environment();assert len(data.details)==3 and not cmds.file(q=True,modified=True) and ids()==before and cmds.undoInfo(q=True,undoQueueEmpty=True)
 report['passed'].append('all-environment-readonly-no-dirty-flag-no-undo-entry-and-original-uuids')
 before=ids();remove_spring_environment(all_objects=True);assert not inspect_spring_environment().details;cmds.undo();assert ids()==before and len(inspect_spring_environment().details)==3;cmds.redo();assert not inspect_spring_environment().details
 report['passed'].append('all-owned-wind-capsule-plane-and-history-delete-single-undo-redo')
 new();w=create_spring_wind().changed[0];p=create_spring_plane().changed[0];cmds.select(w);remove_spring_environment();assert not cmds.objExists(w) and cmds.objExists(p);cmds.undo();assert cmds.objExists(w)
 report['passed'].append('selected-only-removal-retains-unselected-environment-object-and-undo')
 new();w=create_spring_wind().changed[0];other=cmds.createNode('transform');cmds.parent(other,w);rejects(lambda:remove_spring_environment(all_objects=True));cmds.parent(other,w=True);driver=cmds.createNode('multiplyDivide');cmds.connectAttr(w+'.maxForce',driver+'.input1X');rejects(lambda:remove_spring_environment(all_objects=True))
 report['passed'].append('foreign-child-and-external-connection-ownership-protection')
 new();w=create_spring_wind().changed[0];data,owned=_record(w);cmds.lockNode(owned[-1],lock=True);rejects(lambda:remove_spring_environment(all_objects=True));cmds.lockNode(owned[-1],lock=False);cmds.delete(owned[-1]);rejects(lambda:remove_spring_environment(all_objects=True))
 report['passed'].append('locked-or-missing-owned-node-rejects-entire-removal-before-edits')
 new();rejects(lambda:create_spring_wind(min_force=4,max_force=2));rejects(lambda:create_spring_wind(frequency=-1));rejects(lambda:create_spring_capsules(radius=0));rejects(lambda:create_spring_plane(width=float('nan')))
 report['passed'].append('invalid-dimensions-force-range-frequency-and-nonfinite-input-preflight')
 new();c=create_spring_capsules().changed[0];data,owned=_record(c);foreign=cmds.createNode('transform');data['owned'].append(_id(foreign));cmds.setAttr(c+'.ubikSpringOwnership',lock=False);cmds.setAttr(c+'.ubikSpringOwnership',json.dumps(data),type='string');rejects(lambda:remove_spring_environment(all_objects=True))
 report['passed'].append('altered-ownership-record-cannot-delete-unowned-foreign-node')
 new();c=create_spring_capsules().changed[0];data,owned=_record(c);sphere=next(n for n in owned if cmds.nodeType(n)=='transform' and n!=c);cmds.parent(sphere,w=True);rejects(lambda:remove_spring_environment(all_objects=True))
 report['passed'].append('internally-owned-geometry-reparented-outside-root-is-retained')
 new();cmds.namespace(add='a');cmds.namespace(add='b');a=cmds.joint(n='a:base',p=(0,0,0));cmds.joint(n='a:tip',p=(2,0,0));cmds.select(clear=True);b=cmds.joint(n='b:base',p=(4,0,0));cmds.joint(n='b:tip',p=(7,0,0));cmds.select([a,b]);before=ids();result=create_spring_capsules();assert len(result.changed)==2 and len(inspect_spring_environment().details)==2;cmds.undo();assert ids()==before;cmds.redo();assert len(inspect_spring_environment().details)==2
 report['passed'].append('multi-chain-namespaced-capsules-single-undo-redo-with-original-scene-uuids')
 new();cmds.currentUnit(linear='m');c=create_spring_capsules(length=8,radius=2).changed[0];data=inspect_spring_environment().details[c];assert data['length']==8 and data['radius']==2 and data['dimension_unit']=='m';close(data['endpoints'][0],[-4,0,0]);close(data['endpoints'][1],[4,0,0]);cmds.select(clear=True);p=create_spring_plane(width=7,depth=9).changed[0];assert cmds.getAttr(p+'.width')==7 and cmds.getAttr(p+'.depth')==9;cmds.currentUnit(linear='cm');assert cmds.getAttr(c+'.length')==800 and cmds.getAttr(p+'.width')==700
 report['passed'].append('meter-dimension-defaults-native-distance-connections-and-later-unit-change')
 new();cmds.currentUnit(linear='m');a=cmds.joint(n='base',p=(1,2,3));cmds.joint(n='tip',p=(4,6,3));cmds.select(a);c=create_spring_capsules(radius=.2).changed[0];d=inspect_spring_environment().details[c];close(d['endpoints'][0],[1,2,3]);close(d['endpoints'][1],[4,6,3]);assert abs(d['length']-5)<1e-6;cmds.currentUnit(linear='cm')
 report['passed'].append('meter-scene-parented-arbitrary-axis-bone-capsule-physical-endpoint-parity')
 new();c=create_spring_capsules(length=8).changed[0];cmds.renameAttr(c+'.length','distanceLength');cmds.addAttr(c,ln='length',at='double',dv=8);cmds.currentUnit(linear='m');d=inspect_spring_environment().details[c];assert d['dimension_unit']=='cm' and d['length']==8;cmds.currentUnit(linear='cm')
 report['passed'].append('earlier-unitless-centimeter-dimension-record-retained-and-labeled')
 report['status']='passed'
except Exception:report['status']='failed';report['error']=traceback.format_exc()
(ROOT/'reports/validation/batch016-environment.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=True));maya.standalone.uninitialize()
if report['status']!='passed':raise SystemExit(1)
