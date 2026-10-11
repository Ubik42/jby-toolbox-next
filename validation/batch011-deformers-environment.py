"""Topology, UV seams, upstream deformation, multiple targets and rollback."""
import sys,json,math,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'));sys.stdout.reconfigure(encoding='utf-8')
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from unittest.mock import patch
from ubik_maya_tools.features.deformer_rigs import create_bound_clusters,refresh_bound_cluster_weights,reset_bound_cluster_pose,create_curve_cv_controls,create_wire_rig
from ubik_maya_tools.features.deformers import deformer_node
report={'status':'running','passed':[]}
def near(a,b,tol=1e-4):assert max(abs(x-y) for x,y in zip(a,b))<tol,(a,b)
def points(mesh):return [cmds.pointPosition(v,world=True) for v in cmds.ls(mesh+'.vtx[*]',flatten=True)]
def cvs(curve):return [cmds.pointPosition(v,world=True) for v in cmds.ls(curve+'.cv[*]',flatten=True)]
def same(a,b):
    for p,q in zip(a,b):near(p,q)
def plane():return cmds.polyPlane(width=4,height=4,subdivisionsX=4,subdivisionsY=4)[0]
def expect_error(action,kwargs,error=ValueError):
    before=set(cmds.ls(uuid=True));selection=cmds.ls(selection=True,long=True)
    try:action(**kwargs)
    except error:pass
    else:raise AssertionError('invalid input accepted')
    assert set(cmds.ls(uuid=True))==before;assert cmds.ls(selection=True,long=True)==selection
try:
    cmds.file(new=True,force=True);a=plane();b=plane();cmds.setAttr(b+'.translateY',.1);cmds.polyEditUV(b+'.map[*]',uValue=2,vValue=0)
    mesh=cmds.polyUnite(a,b,constructionHistory=False)[0];p=points(mesh);result=create_bound_clusters(radius=2,mouth=True,items=[mesh+'.vtx[12]'])
    control=result.controls[0];cluster=result.deformers[0];cmds.setAttr(control+'.translateY',1);q=points(mesh);near(q[12],[0,1,0]);same(q[25:],p[25:]);cmds.undo()
    cmds.setAttr(control+'.mouthMode',False);refresh_bound_cluster_weights([control]);cmds.setAttr(control+'.translateY',1);assert points(mesh)[37][1]>.9
    report['passed'].append('mouth-topology-excludes-nearby-disconnected-shell-and-mode-refresh')
    cmds.file(new=True,force=True);mesh=cmds.polyCube()[0];p=points(mesh);result=create_bound_clusters(radius=1,items=[mesh+'.vtx[0]']);same(points(mesh),p)
    control=result.controls[0];cmds.setAttr(control+'.translateY',.4);near(points(mesh)[0],[p[0][0],p[0][1]+.4,p[0][2]]);near(cmds.xform(control,q=True,ws=True,t=True),points(mesh)[0])
    report['passed'].append('UV-seam-vertex-uses-valid-surface-anchor-and-follows-deformation')
    cmds.file(new=True,force=True);mesh=plane();pre,handle=cmds.cluster(mesh);result=create_bound_clusters(radius=2,items=[mesh+'.vtx[12]']);control=result.controls[0]
    cmds.setAttr(handle+'.translateZ',2);anchor=points(mesh)[12];near(cmds.xform(control,q=True,ws=True,t=True),anchor);cmds.setAttr(control+'.rotateY',70);near(points(mesh)[12],anchor)
    assert not cmds.cycleCheck(all=True,list=True);cmds.undo();cmds.setAttr(control+'.translateY',1);near(points(mesh)[12],[anchor[0],anchor[1]+1,anchor[2]])
    report['passed'].append('upstream-native-deformer-moves-pivot-and-surface-control-without-cycle')
    cmds.file(new=True,force=True);mesh=plane();before=set(cmds.ls(uuid=True));p=points(mesh)
    result=create_bound_clusters(radius=1,items=[mesh+'.vtx[6]',mesh+'.vtx[18]']);assert len(result.controls)==2
    cmds.setAttr(result.controls[0]+'.translateY',1);cmds.setAttr(result.controls[1]+'.translateY',2);cmds.flushUndo();moved=points(mesh);reset_bound_cluster_pose(mesh=mesh);same(points(mesh),p);cmds.undo();same(points(mesh),moved);cmds.redo()
    assert deformer_node(result.controls[0])==result.deformers[0]
    report['passed'].append('multi-vertex-creation-model-wide-reset-and-controller-paint-resolution')
    cmds.file(new=True,force=True);cmds.namespace(add='hero');cmds.namespace(set='hero');parent=cmds.createNode('transform',name='curveParent');cmds.setAttr(parent+'.translate',4,2,-1);cmds.setAttr(parent+'.rotateY',35);cmds.setAttr(parent+'.scale',2,3,1)
    curve=cmds.curve(degree=1,point=[(0,0,0),(0,2,0),(0,2,0),(3,3,1)],name='guide');curve=cmds.parent(curve,parent,absolute=False)[0];p=cvs(curve)
    result=create_curve_cv_controls(nodes=[curve],prefix='hero:cv');same(cvs(curve),p);control=result.controls[1];old=cmds.xform(control,q=True,ws=True,t=True);cmds.setAttr(control+'.translateZ',1);new=cmds.xform(control,q=True,ws=True,t=True);delta=[b-a for a,b in zip(old,new)]
    near(cvs(curve)[1],[a+b for a,b in zip(p[1],delta)]);near(cvs(curve)[2],p[2]);cmds.undo()
    root=result.groups[0];cmds.setAttr(root+'.translateY',2);same(cvs(curve),[[x,y+2,z] for x,y,z in p]);cmds.undo();same(cvs(curve),p)
    report['passed'].append('vertical-and-duplicate-CVs-transformed-parent-namespace-and-root-translation')
    cmds.namespace(set=':');cmds.file(new=True,force=True);mesh=plane();one=cmds.curve(degree=1,point=[(-2,0,0),(0,0,0),(2,0,0)]);two=cmds.curve(degree=1,point=[(-2,0,1),(0,0,1),(2,0,1)]);before=set(cmds.ls(uuid=True));p=points(mesh)
    result=create_wire_rig(mesh,nodes=[one,two],hide_curves=False);wires=[d for d in result.deformers if cmds.nodeType(d)=='wire'];assert len(wires)==2 and len(result.controls)==6;same(points(mesh),p)
    assert all(cmds.getAttr(c+'.visibility') for c in [one,two]);assert all(cmds.getAttr(w+'.dropoffDistance[0]')==3 for w in wires)
    assert deformer_node(result.controls[1],'wire')==wires[0];cmds.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo();cmds.setAttr(result.controls[1]+'.translateY',1);near(points(mesh)[12],[0,1,0])
    report['passed'].append('multi-path-wire-auto-distance-visible-path-option-and-all-control-paint-resolution')
    cmds.file(new=True,force=True);surface=cmds.nurbsPlane(axis=(0,1,0),width=4,lengthRatio=1,patchesU=4,patchesV=4,degree=3)[0]
    curve=cmds.curve(degree=1,point=[(-2,0,0),(0,0,0),(2,0,0)]);before=set(cmds.ls(uuid=True));center=cmds.pointPosition(surface+'.cv[3][3]',world=True)
    result=create_wire_rig(surface,nodes=[curve],dropoff=8);near(cmds.pointPosition(surface+'.cv[3][3]',world=True),center);cmds.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo()
    for control in result.controls:cmds.setAttr(control+'.translateY',.75)
    near(cmds.pointPosition(surface+'.cv[3][3]',world=True),[center[0],center[1]+.75,center[2]]);assert not cmds.cycleCheck(all=True,list=True)
    report['passed'].append('NURBS-surface-wire-actual-center-deformation-creation-undo-redo-and-no-cycle')
    cmds.file(new=True,force=True);mesh=plane();other=plane();curve=cmds.curve(degree=1,point=[(0,0,0),(2,0,0)])
    expect_error(create_bound_clusters,dict(items=[mesh],radius=1));expect_error(create_bound_clusters,dict(items=[other+'.vtx[12]'],mesh=mesh))
    cmds.lockNode(mesh,lock=True);expect_error(create_bound_clusters,dict(items=[mesh+'.vtx[12]']));cmds.lockNode(mesh,lock=False)
    expect_error(create_wire_rig,dict(mesh=mesh,nodes=[curve],dropoff=-1));cmds.setAttr(curve+'.visibility',lock=True);expect_error(create_wire_rig,dict(mesh=mesh,nodes=[curve]));cmds.setAttr(curve+'.visibility',lock=False)
    from ubik_maya_tools.features import deformer_rigs as rigs
    original=rigs.attach_follicles;calls=[0];cmds.select(mesh+'.vtx[6]',mesh+'.vtx[18]');p=points(mesh)
    def fail_second(*args,**kwargs):
        calls[0]+=1
        if calls[0]==2:raise RuntimeError('injected failure after one completed controller')
        return original(*args,**kwargs)
    with patch.object(rigs,'attach_follicles',side_effect=fail_second):expect_error(create_bound_clusters,dict(radius=2),RuntimeError)
    same(points(mesh),p)
    report['passed'].append('invalid-components-target-lock-distance-visibility-and-partial-batch-rollback')
    shape=cmds.listRelatives(mesh,shapes=True,noIntermediate=True,fullPath=True)[0];cmds.setAttr(shape+'.inMesh',lock=True);expect_error(create_bound_clusters,dict(items=[mesh+'.vtx[12]']));cmds.setAttr(shape+'.inMesh',lock=False)
    save=ROOT/'local'/'deformer-reference.ma';cmds.file(rename=str(save));cmds.file(save=True,type='mayaAscii');cmds.file(new=True,force=True);cmds.file(str(save),reference=True,namespace='asset')
    reference_mesh='asset:'+mesh;reference_curve='asset:'+curve;expect_error(create_bound_clusters,dict(items=[reference_mesh+'.vtx[12]']));expect_error(create_curve_cv_controls,dict(nodes=[reference_curve]))
    editable=plane();expect_error(create_wire_rig,dict(mesh=reference_mesh,nodes=['asset:'+curve]));expect_error(create_wire_rig,dict(mesh=editable,nodes=['asset:'+curve]))
    report['passed'].append('locked-geometry-input-and-real-referenced-mesh-curve-rejections-without-edits')
    report['status']='passed'
except Exception:report['status']='failed';report['error']=traceback.format_exc()
(ROOT/'reports/validation/batch011-deformers-environment.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False));maya.standalone.uninitialize()
if report['status']!='passed':raise SystemExit(1)
