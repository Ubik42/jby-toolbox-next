"""Real softMod deformation and independent center/reference controls."""
import sys,json,math,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'));sys.stdout.reconfigure(encoding='utf-8')
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features.softmods import create_movable_softmod,create_surface_softmods
report={'status':'running','passed':[]}
def near(a,b,tol=1e-4):assert max(abs(x-y) for x,y in zip(a,b))<tol,(a,b)
def points(mesh):return [cmds.pointPosition(v,world=True) for v in cmds.ls(mesh+'.vtx[*]',flatten=True)]
def same(a,b):
    for p,q in zip(a,b):near(p,q)
def plane():return cmds.polyPlane(width=4,height=4,subdivisionsX=4,subdivisionsY=4)[0]
try:
    cmds.file(new=True,force=True);mesh=plane();p=points(mesh);before=set(cmds.ls(uuid=True));result=create_movable_softmod(radius=2,items=[mesh+'.vtx[12]']);control=result.controls[0];center=result.center_controls[0];node=result.deformers[0]
    same(points(mesh),p);near(cmds.getAttr(node+'.falloffCenter')[0],p[12]);cmds.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo();same(points(mesh),p)
    cmds.setAttr(control+'.translateZ',1);near(points(mesh)[12],[0,1,0]);cmds.undo();same(points(mesh),p)
    cmds.setAttr(center+'.translateX',1);same(points(mesh),p);near(cmds.getAttr(node+'.falloffCenter')[0],[1,0,0]);cmds.setAttr(control+'.translateZ',1);near(points(mesh)[13],[1,1,0]);cmds.undo();cmds.undo()
    cmds.setAttr(control+'.radius',3);cmds.setAttr(control+'.scaleValue',2);assert cmds.getAttr(node+'.falloffRadius')==6
    report['passed'].append('movable-center-rest-creation-undo-deformation-independent-center-and-radius-product')
    cmds.file(new=True,force=True);mesh=plane();cmds.setAttr(mesh+'.translate',3,2,1);cmds.setAttr(mesh+'.rotate',15,30,45);cmds.setAttr(mesh+'.scale',2,3,1.5);p=points(mesh)
    result=create_movable_softmod(radius=2,items=[mesh+'.vtx[12]']);same(points(mesh),p);control=result.controls[0];cmds.setAttr(control+'.translateZ',1);q=points(mesh);assert abs(math.dist(q[12],p[12])-1)<1e-4
    cmds.undo();cmds.setAttr(mesh+'.translateX',9);rest=points(mesh);cmds.setAttr(result.center_controls[0]+'.translateX',1);same(points(mesh),rest)
    report['passed'].append('movable-world-space-normal-rotated-scaled-model-and-center-move-without-deformation')
    cmds.file(new=True,force=True);mesh=plane();p=points(mesh);before=set(cmds.ls(uuid=True));result=create_surface_softmods(radius=2,items=[mesh+'.vtx[12]']);control=result.controls[0];center=result.center_controls[0];node=result.deformers[0]
    same(points(mesh),p);assert cmds.getAttr(node+'.falloffMode')==1;assert not cmds.cycleCheck(all=True,list=True),cmds.cycleCheck(all=True,list=True)
    near(cmds.getAttr(node+'.falloffCenter')[0],p[12]);cmds.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo();same(points(mesh),p)
    cmds.setAttr(control+'.translateY',1);near(points(mesh)[12],[0,1,0]);near(cmds.xform(control,q=True,ws=True,t=True),points(mesh)[12]);cmds.undo()
    cmds.setAttr(control+'.centerPivX',2);near(cmds.getAttr(node+'.falloffCenter')[0],[0,0,0]);same(points(mesh),p);cmds.undo()
    cmds.setAttr(center+'.translateY',1);near(cmds.getAttr(node+'.falloffCenter')[0],[-1,0,0]);same(points(mesh),p);cmds.undo()
    cmds.setAttr(control+'.showCenterPivLoc',True);assert cmds.getAttr(center+'.visibility');cmds.undo()
    report['passed'].append('surface-rest-mode-deformation-control-follow-projected-center-visibility-and-undo')
    master=result.reference_controls[0];cmds.setAttr(master+'.translateX',1);near(cmds.getAttr(node+'.falloffCenter')[0],[1,0,0]);same(points(mesh),p);cmds.undo()
    again=create_surface_softmods(items=[mesh+'.vtx[6]']);assert again.reference_controls==result.reference_controls;assert len([n for n in cmds.ls(type='network') if cmds.attributeQuery('ubikRigType',node=n,exists=True) and cmds.getAttr(n+'.ubikRigType')=='softmod-reference-v1'])==1
    report['passed'].append('reference-master-moves-projection-without-model-deformation-and-reuses-snapshot')
    save=ROOT/'local'/'softmod-surface.ma';cmds.file(rename=str(save));cmds.file(save=True,type='mayaAscii');rest=points(mesh);cmds.file(new=True,force=True);cmds.file(str(save),open=True,force=True);same(points(mesh),rest);cmds.setAttr(control+'.translateY',1);near(points(mesh)[12],[0,1,0]);cmds.undo()
    report['passed'].append('surface-reference-scene-reopen-and-live-controller-undo')
    report['status']='passed'
except Exception:report['status']='failed';report['error']=traceback.format_exc()
(ROOT/'reports/validation/batch011-softmods.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False));maya.standalone.uninitialize()
if report['status']!='passed':raise SystemExit(1)
