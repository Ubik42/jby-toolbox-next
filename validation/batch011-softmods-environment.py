"""Components, transforms, multiple geometry, surface mode and failed writes."""
import sys,json,math,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'));sys.stdout.reconfigure(encoding='utf-8')
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from unittest.mock import patch
from ubik_maya_tools.features.softmods import create_movable_softmod,create_surface_softmods
from ubik_maya_tools.features.deformer_rigs import _role
report={'status':'running','passed':[]}
def near(a,b,tol=1e-4):assert max(abs(x-y) for x,y in zip(a,b))<tol,(a,b)
def points(mesh,kind='vtx'):return [cmds.pointPosition(v,world=True) for v in cmds.ls(mesh+('.cv[*][*]' if kind=='cv' else '.vtx[*]'),flatten=True)]
def same(a,b):
    for p,q in zip(a,b):near(p,q)
def plane():return cmds.polyPlane(width=4,height=4,subdivisionsX=4,subdivisionsY=4)[0]
def reject(action,kwargs,exception=ValueError):
    before=set(cmds.ls(uuid=True));selection=cmds.ls(selection=True,long=True)
    try:action(**kwargs)
    except exception:pass
    else:raise AssertionError('invalid input accepted')
    assert set(cmds.ls(uuid=True))==before;assert cmds.ls(selection=True,long=True)==selection
try:
    for kind,selection in [('object',None),('edge','e[10]'),('face','f[5]'),('vertices',['vtx[11]','vtx[13]'])]:
        cmds.file(new=True,force=True);mesh=plane();p=points(mesh)
        items=[mesh] if selection is None else [mesh+'.'+s for s in (selection if isinstance(selection,list) else [selection])]
        cmds.select(items);before=cmds.ls(selection=True,long=True);result=create_movable_softmod(items=items);same(points(mesh),p);assert cmds.ls(selection=True,long=True)==before
        cmds.setAttr(result.center_controls[0]+'.rotateY',40);cmds.setAttr(result.center_controls[0]+'.scale',2,2,2);same(points(mesh),p)
    report['passed'].append('object-edge-face-multiple-vertex-center-selection-and-center-rotation-scale-cancellation')
    cmds.file(new=True,force=True);mesh=plane();cmds.setAttr(mesh+'.translate',3,2,-1);cmds.setAttr(mesh+'.rotate',15,30,45);cmds.setAttr(mesh+'.scale',2,3,1.5);p=points(mesh)
    result=create_surface_softmods(radius=4,items=[mesh+'.vtx[12]']);control=result.controls[0];node=result.deformers[0];same(points(mesh),p);near(cmds.getAttr(node+'.falloffCenter')[0],p[12])
    cmds.setAttr(mesh+'.translateX',9);rest=points(mesh);near(cmds.getAttr(node+'.falloffCenter')[0],rest[12]);cmds.setAttr(control+'.translateY',1);near(points(mesh)[12],[rest[12][0],rest[12][1]+1,rest[12][2]]);cmds.undo()
    cmds.setAttr(control+'.rotateY',80);near(points(mesh)[12],rest[12]);cmds.undo()
    cmds.setAttr(result.reference_controls[0]+'.scale',2,2,2);same(points(mesh),rest);cmds.undo()
    report['passed'].append('surface-world-space-transformed-model-live-body-transform-pivot-and-reference-scale')
    cmds.file(new=True,force=True);a=plane();b=plane();cmds.setAttr(b+'.translateY',.1);p=points(a);q=points(b)
    result=create_surface_softmods(geometries=[a,b],radius=2,items=[a+'.vtx[12]']);assert len(result.deformers)==1;assert len(cmds.softMod(result.deformers[0],q=True,geometry=True))==2
    same(points(a),p);same(points(b),q);cmds.setAttr(result.controls[0]+'.translateY',1);near(points(a)[12],[0,1,0]);assert points(b)[12][1]>.9;cmds.undo();same(points(a),p);same(points(b),q)
    report['passed'].append('one-native-softMod-controls-multiple-geometry-and-all-target-deformation-undo')
    cmds.file(new=True,force=True);surface=cmds.nurbsPlane(axis=(0,1,0),width=4,lengthRatio=1,patchesU=4,patchesV=4,degree=3)[0];p=points(surface,'cv')
    result=create_surface_softmods(radius=2,items=[surface+'.cv[3][3]']);same(points(surface,'cv'),p);cmds.setAttr(result.controls[0]+'.translateY',1);near(cmds.pointPosition(surface+'.cv[3][3]',world=True),[0,1,0]);cmds.undo();same(points(surface,'cv'),p)
    assert not cmds.cycleCheck(all=True,list=True)
    report['passed'].append('NURBS-surface-reference-normal-projection-softMod-deformation-and-undo')
    cmds.file(new=True,force=True);cmds.namespace(add='hero');cmds.namespace(set='hero');mesh=plane();p=points(mesh)
    result=create_surface_softmods(prefix='hero:soft',items=[mesh+'.vtx[6]',mesh+'.vtx[18]']);assert len(result.controls)==2 and len(result.reference_controls)==1;same(points(mesh),p)
    control=cmds.rename(result.controls[0],':hero:renamedControl');cmds.setAttr(control+'.translateY',1);assert points(mesh)[6][1]>.9;cmds.undo();same(points(mesh),p)
    cmds.namespace(set=':');report['passed'].append('multiple-seeds-namespace-reference-reuse-and-controller-rename')
    cmds.file(new=True,force=True);mesh=plane();other=plane();reject(create_movable_softmod,dict(items=[mesh,other]));reject(create_surface_softmods,dict(geometries=[other,mesh],items=[mesh+'.vtx[12]']));reject(create_movable_softmod,dict(items=[mesh],radius=-1))
    cmds.lockNode(mesh,lock=True);reject(create_surface_softmods,dict(items=[mesh+'.vtx[12]']));cmds.lockNode(mesh,lock=False)
    from ubik_maya_tools.features import softmods
    original=softmods.attach_follicles;calls=[0];cmds.select(mesh+'.vtx[6]',mesh+'.vtx[18]');p=points(mesh)
    def fail_second(*args,**kwargs):
        calls[0]+=1
        if calls[0]==2:raise RuntimeError('injected failure after first softMod')
        return original(*args,**kwargs)
    with patch.object(softmods,'attach_follicles',side_effect=fail_second):reject(create_surface_softmods,dict(radius=2),RuntimeError)
    same(points(mesh),p);report['passed'].append('invalid-input-lock-and-partial-multi-seed-failure-restores-nodes-selection-and-model')
    cmds.file(new=True,force=True);surface=cmds.sphere(radius=3,sections=12,spans=8,constructionHistory=False)[0];p=points(surface,'cv')
    seed=surface+'.cv[3][4]';seed_point=cmds.pointPosition(seed,world=True)
    result=create_surface_softmods(radius=3,items=[seed]);same(points(surface,'cv'),p)
    from ubik_maya_tools.features.softmods import _closest
    shape=cmds.listRelatives(surface,shapes=True,noIntermediate=True,fullPath=True)[0]
    projected,_=_closest(shape,seed_point);near(cmds.getAttr(result.deformers[0]+'.falloffCenter')[0],projected)
    cmds.setAttr(result.controls[0]+'.translateY',.5);assert max(abs(a-b) for a,b in zip(cmds.pointPosition(seed,world=True),seed_point))>.01
    cmds.undo();same(points(surface,'cv'),p)
    report['passed'].append('curved-NURBS-off-surface-CV-reference-projection-rest-deformation-and-undo')
    for action in (create_movable_softmod,create_surface_softmods):
        cmds.file(new=True,force=True);mesh=plane();p=points(mesh);result=action(radius=0,items=[mesh+'.vtx[12]']);same(points(mesh),p)
        cmds.setAttr(result.controls[0]+'.translateY',1);assert all(math.isfinite(value) for position in points(mesh) for value in position)
        cmds.undo();same(points(mesh),p)
    cmds.file(new=True,force=True);mesh=plane();cmds.select(mesh);path=ROOT/'local/maya2025-validation/softmod-reference-input.ma'
    cmds.file(str(path),force=True,type='mayaAscii',exportSelected=True);cmds.file(new=True,force=True);cmds.file(str(path),reference=True,namespace='readonly')
    for action in (create_movable_softmod,create_surface_softmods):reject(action,dict(items=['readonly:'+mesh+'.vtx[12]']))
    report['passed'].append('zero-radius-finite-native-results-undo-and-read-only-reference-input-rejection')
    report['status']='passed'
except Exception:report['status']='failed';report['error']=traceback.format_exc()
(ROOT/'reports/validation/batch011-softmods-environment.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False));maya.standalone.uninitialize()
if report['status']!='passed':raise SystemExit(1)
