"""Actual mesh/curve deformation, surface following, weights and native Undo."""
import sys,json,math,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'));sys.stdout.reconfigure(encoding='utf-8')
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features.deformer_rigs import create_bound_clusters,refresh_bound_cluster_weights,reset_bound_cluster_pose,create_curve_cv_controls,create_wire_rig
report={'status':'running','passed':[],'measurements':{}}
def near(a,b,tol=1e-4):assert max(abs(x-y) for x,y in zip(a,b))<tol,(a,b)
def meshpoints(mesh):return [cmds.pointPosition(v,world=True) for v in cmds.ls(mesh+'.vtx[*]',flatten=True)]
def cvpoints(curve):return [cmds.pointPosition(v,world=True) for v in cmds.ls(curve+'.cv[*]',flatten=True)]
def same(a,b):
    for x,y in zip(a,b):near(x,y)
def plane():return cmds.polyPlane(width=4,height=4,subdivisionsX=4,subdivisionsY=4,name='body')[0]
try:
    cmds.file(new=True,force=True);mesh=plane();p=meshpoints(mesh);cmds.select(mesh+'.vtx[12]');selected=cmds.ls(selection=True,long=True);before=set(cmds.ls(uuid=True))
    result=create_bound_clusters(radius=2.0);control=result.controls[0];cluster=result.deformers[0]
    assert cmds.ls(selection=True,long=True)==selected;same(meshpoints(mesh),p);assert not cmds.cycleCheck(all=True,list=True),cmds.cycleCheck(all=True,list=True)
    weights=cmds.percent(cluster,mesh+'.vtx[*]',q=True,value=True)
    expected=[]
    for point in p:
        t=max(0,min(1,(math.dist(point,p[12])-.4)/1.6));expected.append(1-t*t*(3-2*t))
    near(weights,expected);cmds.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo();same(meshpoints(mesh),p)
    report['passed'].append('cluster-creation-rest-pose-smooth-weights-no-cycle-selection-and-undo-redo')
    cmds.setAttr(control+'.translateY',2);q=meshpoints(mesh)
    same(q,[[x,y+2*w,z] for (x,y,z),w in zip(p,weights)]);near(cmds.xform(control,q=True,ws=True,t=True),q[12])
    cmds.undo();same(meshpoints(mesh),p)
    cmds.setAttr(control+'.rotateY',90);q=meshpoints(mesh);angle=math.pi*.5*weights[13];near(q[13],[math.cos(angle),0,-math.sin(angle)]);near(cmds.xform(control,q=True,ws=True,t=True),q[12]);cmds.undo()
    cmds.setAttr(control+'.scale',2,2,2);q=meshpoints(mesh);near(q[13],[1+weights[13],0,0]);cmds.undo();same(meshpoints(mesh),p)
    report['passed'].append('actual-cluster-translation-rotation-scale-and-countertranslated-surface-control')
    cmds.setAttr(control+'.clusterRadius',1.0);old=list(weights);cmds.flushUndo();refresh_bound_cluster_weights([control]);new=cmds.percent(cluster,mesh+'.vtx[*]',q=True,value=True)
    assert new[12]==1 and new[13]==0 and new!=old;cmds.undo();near(cmds.percent(cluster,mesh+'.vtx[*]',q=True,value=True),old);cmds.redo()
    cmds.setAttr(control+'.translateY',2);cmds.setAttr(control+'.rotateZ',20);cmds.flushUndo();pose=meshpoints(mesh);reset_bound_cluster_pose(mesh=mesh);same(meshpoints(mesh),p);cmds.undo();same(meshpoints(mesh),pose);cmds.redo()
    report['passed'].append('radius-refresh-per-controller-and-model-wide-bind-pose-reset-with-undo')
    cmds.file(new=True,force=True);mesh=plane();cmds.setAttr(mesh+'.translate',3,2,1);cmds.setAttr(mesh+'.rotate',10,20,30);cmds.setAttr(mesh+'.scale',2,1.5,3);p=meshpoints(mesh)
    result=create_bound_clusters(radius=4,items=[mesh+'.vtx[12]']);control=result.controls[0];same(meshpoints(mesh),p)
    cmds.setAttr(control+'.translateY',1.2);near(meshpoints(mesh)[12],[p[12][0],p[12][1]+1.2,p[12][2]]);cmds.undo()
    cmds.setAttr(mesh+'.translateX',9);pivot=meshpoints(mesh)[12];near(cmds.xform(control,q=True,ws=True,t=True),pivot)
    cmds.setAttr(control+'.rotateY',90);near(meshpoints(mesh)[12],pivot);cmds.undo()
    save=ROOT/'local'/'cluster-bound-live.ma';cmds.file(rename=str(save));cmds.file(save=True,type='mayaAscii');rest=meshpoints(mesh);cmds.file(new=True,force=True);cmds.file(str(save),open=True,force=True);same(meshpoints(mesh),rest)
    assert not cmds.cycleCheck(all=True,list=True);cmds.setAttr(control+'.translateY',1);near(meshpoints(mesh)[12],[pivot[0],pivot[1]+1,pivot[2]])
    report['passed'].append('transformed-mesh-upstream-transform-pivot-follow-and-scene-reopen')
    cmds.file(new=True,force=True);curve=cmds.curve(degree=3,point=[(0,0,0),(2,0,0),(4,1,0),(6,1,0),(8,0,0)],name='guide');p=cvpoints(curve);before=set(cmds.ls(uuid=True))
    result=create_curve_cv_controls(nodes=[curve]);assert len(result.controls)==5 and len(result.deformers)==5;same(cvpoints(curve),p)
    cmds.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo();control=result.controls[2];cmds.setAttr(control+'.translateZ',2);q=cvpoints(curve)
    assert math.dist(p[2],q[2])>1.9
    for i in [0,1,3,4]:near(p[i],q[i])
    cmds.undo();same(cvpoints(curve),p);assert not cmds.cycleCheck(all=True,list=True)
    report['passed'].append('per-CV-controls-only-move-owned-point-creation-and-channel-undo')
    cmds.file(new=True,force=True);mesh=plane();curve=cmds.curve(degree=1,point=[(-2,0,0),(0,0,0),(2,0,0)],name='wireGuide');p=meshpoints(mesh);before=set(cmds.ls(uuid=True))
    result=create_wire_rig(mesh,nodes=[curve],dropoff=10);wire=[d for d in result.deformers if cmds.nodeType(d)=='wire'][0];controls=result.controls
    same(meshpoints(mesh),p);assert cmds.getAttr(wire+'.dropoffDistance[0]')==10;assert not cmds.getAttr(curve+'.visibility')
    cmds.undo();assert set(cmds.ls(uuid=True))==before;assert cmds.getAttr(curve+'.visibility');cmds.redo()
    for control in controls:cmds.setAttr(control+'.translateY',1)
    q=meshpoints(mesh);near(q[12],[0,1,0]);assert all(b[1]>=a[1] for a,b in zip(p,q));assert not cmds.cycleCheck(all=True,list=True)
    for control in controls:cmds.setAttr(control+'.translateY',0)
    same(meshpoints(mesh),p);cmds.setAttr(controls[0]+'.distance',.5);cmds.setAttr(controls[1]+'.translateY',1);q=meshpoints(mesh);near(q[12],[0,1,0]);near(q[7],p[7])
    report['passed'].append('wire-real-model-deformation-distance-falloff-hidden-curves-creation-undo-redo')
    save=ROOT/'local'/'wire-controlled.ma';cmds.file(rename=str(save));cmds.file(save=True,type='mayaAscii');cmds.file(new=True,force=True);cmds.file(str(save),open=True,force=True);same(meshpoints(mesh),q)
    cmds.setAttr(controls[1]+'.translateY',2);near(meshpoints(mesh)[12],[0,2,0]);cmds.undo();same(meshpoints(mesh),q)
    report['passed'].append('wire-scene-reopen-controller-edit-and-undo')
    report['status']='passed'
except Exception:report['status']='failed';report['error']=traceback.format_exc()
(ROOT/'reports/validation/batch011-deformers.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False));maya.standalone.uninitialize()
if report['status']!='passed':raise SystemExit(1)
