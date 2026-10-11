"""Native evaluation, deformation, ownership, persistence and Undo of springs."""
import sys, json, math, traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'));sys.stdout.reconfigure(encoding='utf-8')
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from maya.api import OpenMaya as om
from ubik_maya_tools.features.spring_curves import create_vertical_spring,create_path_spring,freeze_springs
report={'status':'running','passed':[],'measurements':{}}
def points(curve):return [cmds.pointPosition(cv,world=True) for cv in cmds.ls(curve+'.cv[*]',flatten=True)]
def near(a,b,tol=1e-5):assert max(abs(x-y) for x,y in zip(a,b))<tol,(a,b)
def same(a,b):
    for x,y in zip(a,b):near(x,y)
def pair(result):return result.changed
try:
    cmds.file(new=True,force=True);cmds.currentUnit(time='film');cmds.currentTime(80)
    before=set(cmds.ls(uuid=True));root,curve=pair(create_vertical_spring(samples=80));p=points(curve)
    near(p[0],[0,0,0]);near(p[-1],[math.sin(80/24*5),80/24*.5,math.cos(80/24*5)])
    cmds.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo();same(points(curve),p)
    report['passed'].append('vertical-numeric-endpoint-origin-and-creation-undo-redo')
    for frame in [180,12,80,80,1,199,80]:cmds.currentTime(frame)
    same(points(curve),p);cmds.setAttr(root+'.radius',2);near(points(curve)[-1],[p[-1][0]*2,p[-1][1],p[-1][2]*2]);cmds.undo();same(points(curve),p)
    cmds.setAttr(root+'.growth',4);assert abs(points(curve)[-1][1]-p[-1][1]*4)<1e-5;cmds.undo()
    cmds.setAttr(root+'.speed',2);near(points(curve)[-1],[math.sin(80/24*10),80/24*.5,math.cos(80/24*10)]);cmds.undo()
    report['passed'].append('repeated-and-backward-scrubbing-radius-growth-speed-and-attribute-undo')
    cmds.file(new=True,force=True);cmds.currentTime(200)
    source=cmds.curve(name='path',degree=1,point=[(0,0,0),(10,0,0)]);other=cmds.expression(name='gtSpringCurveExp_user',string='path.visibility=1;')
    before=set(cmds.ls(uuid=True));root,curve=pair(create_path_spring(source,samples=40,speed=1));p=points(curve)
    near(p[0],[0,-math.sin(math.radians(10)),math.cos(math.radians(10))]);near(p[-1],[10,-math.sin(math.radians(2000)),math.cos(math.radians(2000))])
    cmds.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo();same(points(curve),p)
    for frame in [160,1,71,200,10,200]:cmds.currentTime(frame)
    same(points(curve),p)
    cmds.setAttr(source+'.translateZ',7);q=points(curve);same(q,[[x,y,z+7] for x,y,z in p]);cmds.undo()
    cmds.setAttr(source+'.rotateY',90);q=points(curve);assert math.dist(q[-1],p[-1])>10;cmds.undo()
    assert not cmds.cycleCheck(all=True,list=True)
    report['passed'].append('path-native-arc-length-orientation-endpoint-live-transform-and-no-cycles')
    cmds.currentTime(71);p=points(curve);exprs=set(cmds.ls(type='expression'));cmds.flushUndo();freeze_springs([root]);same(points(curve),p)
    assert cmds.objExists(other);assert len(cmds.ls(type='motionPath'))==0;assert not cmds.getAttr(root+'.liveSpring')
    cmds.undo();assert cmds.getAttr(root+'.liveSpring');assert set(cmds.ls(type='expression'))==exprs;same(points(curve),p)
    cmds.redo();cmds.currentTime(200);same(points(curve),p);cmds.setAttr(source+'.translateY',6);same(points(curve),p)
    report['passed'].append('selected-freeze-preserves-CVs-unrelated-expression-and-full-undo-redo')
    cmds.file(new=True,force=True);cmds.currentUnit(time='ntsc');cmds.currentTime(60)
    root,curve=pair(create_vertical_spring(samples=32,name='newSpring'));near(points(curve)[-1],[math.sin(10),1,math.cos(10)])
    path=ROOT/'local'/'spring-live.ma';cmds.file(rename=str(path));cmds.file(save=True,type='mayaAscii');p=points(curve)
    cmds.file(new=True,force=True);cmds.file(str(path),open=True,force=True);same(points(curve),p);cmds.currentTime(120);near(points(curve)[-1],[math.sin(20),2,math.cos(20)])
    report['passed'].append('30fps-time-conversion-and-live-scene-reopen-without-Python-service')
    cmds.currentUnit(time='film');cmds.currentTime(60);near(points(curve)[-1],[math.sin(12.5),1.25,math.cos(12.5)])
    report['passed'].append('changing-scene-frame-rate-updates-seconds-based-vertical-speed')
    cmds.file(new=True,force=True);cmds.currentTime(200)
    source=cmds.curve(degree=3,point=[(0,0,0),(1,2,0),(3,3,1),(6,1,2),(9,0,3)])
    root,curve=pair(create_path_spring(source,radius=.7,samples=40,speed=.4));p=points(curve)
    motion=sorted(cmds.ls(type='motionPath'))
    max_radius_error=max(abs(math.dist(point,cmds.getAttr(m+'.allCoordinates')[0])-.7) for point,m in zip(p,motion))
    assert max_radius_error<1e-5,max_radius_error;report['measurements']['curved_path_radius_error']=max_radius_error
    cmds.xform(source+'.cv[2]',relative=True,worldSpace=True,translation=(0,2,0));q=points(curve);assert max(math.dist(a,b) for a,b in zip(p,q))>.2
    cmds.undo();same(points(curve),p)
    path=ROOT/'local'/'spring-path-live.ma';cmds.file(rename=str(path));cmds.file(save=True,type='mayaAscii');cmds.file(new=True,force=True);cmds.file(str(path),open=True,force=True);same(points(curve),p)
    report['passed'].append('curved-path-constant-radius-live-CV-edit-Undo-and-scene-reopen')
    before=set(cmds.ls(uuid=True))
    for action,kwargs in [(create_vertical_spring,{'samples':2}),(create_vertical_spring,{'end_frame':0}),(create_path_spring,{'source':source,'radius':0}),(freeze_springs,{'nodes':[source]})]:
        try:action(**kwargs)
        except ValueError:pass
        else:raise AssertionError('invalid-input-accepted')
        assert set(cmds.ls(uuid=True))==before
    report['passed'].append('invalid-sampling-frame-range-radius-and-unowned-freeze-without-scene-changes')
    cmds.file(new=True,force=True);cmds.namespace(add='hero');cmds.namespace(set='hero');cmds.currentTime(120)
    source=cmds.curve(name='guide',degree=1,point=[(0,0,0),(5,0,0)]);cmds.setAttr(source+'.scale',2,3,4)
    shape=cmds.listRelatives(source,shapes=True,fullPath=True)[0];cmds.select([source,shape]);selection=cmds.ls(selection=True,long=True)
    result=create_path_spring(samples=16,name='hero:coil',speed=.1);root,curve=result.changed;assert len(result.changed)==2;assert cmds.ls(selection=True,long=True)==selection
    tip=points(curve)[-1];near(tip,[10*119/199,-math.sin(math.radians(120)),math.cos(math.radians(120))])
    root=cmds.rename(root,':hero:renamedSpring');curve=cmds.ls(curve.rsplit('|',1)[-1],long=True)[0];cmds.currentTime(100)
    near(points(curve)[-1],[10*99/199,-math.sin(math.radians(100)),math.cos(math.radians(100))])
    cmds.select(curve);freeze_springs();assert not cmds.getAttr(root+'.liveSpring')
    report['passed'].append('nonuniform-path-scale-namespace-rename-selection-restore-and-shape-transform-deduplication')
    report['status']='passed'
except Exception:report['status']='failed';report['error']=traceback.format_exc()
(ROOT/'reports/validation/batch011-spring.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False));maya.standalone.uninitialize()
if report['status']!='passed':raise SystemExit(1)
