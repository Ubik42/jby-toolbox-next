"""Freeze only the spring generator while preserving live downstream controls."""
import sys,json,traceback,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'));sys.stdout.reconfigure(encoding='utf-8')
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features.spring_curves import create_vertical_spring,create_path_spring,freeze_springs
from ubik_maya_tools.features.deformer_rigs import create_curve_cv_controls,create_wire_rig
report={'status':'running','passed':[]}
def points(curve):return [cmds.pointPosition(cv,world=True) for cv in cmds.ls(curve+'.cv[*]',flatten=True)]
def same(a,b):assert max(math.dist(p,q) for p,q in zip(a,b))<1e-4,(a[-1],b[-1])
try:
    for path_mode,wire_mode in [(False,False),(True,False),(True,True)]:
        cmds.file(new=True,force=True);cmds.currentTime(120)
        if path_mode:
            source=cmds.curve(degree=1,point=[(0,0,0),(10,0,0)]);result=create_path_spring(source,samples=16,speed=.1)
        else:result=create_vertical_spring(samples=16,speed=.1)
        root,curve=result.changed
        mesh=cmds.polyPlane(width=8,height=4,subdivisionsX=8,subdivisionsY=4)[0] if wire_mode else None
        controls=create_wire_rig(mesh,nodes=[curve],dropoff=2,hide_curves=False).controls if wire_mode else create_curve_cv_controls(nodes=[curve]).controls
        cmds.setAttr(controls[5]+'.translateZ',.5);before=points(curve);count=len(cmds.ls(type='cluster'))
        mesh_points=lambda:[cmds.pointPosition(v,world=True) for v in cmds.ls(mesh+'.vtx[*]',flatten=True)]
        original_mesh=mesh_points() if mesh else None
        cmds.flushUndo();freeze_springs([root]);same(points(curve),before)
        if mesh:same(mesh_points(),original_mesh)
        assert len(cmds.ls(type='cluster'))==count;cmds.undo();same(points(curve),before);cmds.redo();cmds.currentTime(180);same(points(curve),before)
        if mesh:same(mesh_points(),original_mesh)
        cmds.setAttr(controls[5]+'.translateZ',1);after=points(curve);assert math.dist(before[5],after[5])>.49
        for i in range(len(before)):
            if i!=5:same([before[i]],[after[i]])
        if mesh:
            before_mesh=[cmds.pointPosition(v,world=True) for v in cmds.ls(mesh+'.vtx[*]',flatten=True)];cmds.flushUndo()
            cmds.setAttr(controls[5]+'.translateZ',2);after_mesh=[cmds.pointPosition(v,world=True) for v in cmds.ls(mesh+'.vtx[*]',flatten=True)]
            assert max(math.dist(a,b) for a,b in zip(before_mesh,after_mesh))>.01;cmds.undo();same(before_mesh,[cmds.pointPosition(v,world=True) for v in cmds.ls(mesh+'.vtx[*]',flatten=True)])
        report['passed'].append(('path' if path_mode else 'vertical')+('-wire-model' if wire_mode else '')+'-spring-CV-controls-freeze-output-preservation-and-undo')
    report['status']='passed'
except Exception:report['status']='failed';report['error']=traceback.format_exc()
(ROOT/'reports/validation/batch011-spring-deformer-workflow.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False));maya.standalone.uninitialize()
if report['status']!='passed':raise SystemExit(1)
