import sys,json,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features import target_symmetry as s,target_operations as o
report={'status':'running','passed':[]}
def scene():
    cmds.file(new=True,force=True);base=cmds.polyPlane(width=4,height=4,subdivisionsX=4,subdivisionsY=4)[0]
    a=cmds.duplicate(base,name='source')[0];b=cmds.duplicate(base,name='target')[0];s.create_symmetry_map(base=base);return base,a,b
def y(node,i=10):return cmds.pointPosition(node+f'.vtx[{i}]',local=True)[1]
def near(a,b):assert abs(a-b)<1e-5,(a,b)
try:
    base,a,b=scene();cmds.move(0,2,0,a+'.vtx[10]',relative=True);cmds.move(0,3,0,b+'.vtx[10]',relative=True)
    for fn,wanted in [(o.add_target_shape,5),(o.subtract_target_shape,1),(o.copy_target_shape,2)]:
        fn(base=base,source=a,target=b);near(y(b),wanted);near(y(a),2);cmds.undo();near(y(b),3);cmds.redo();near(y(b),wanted);cmds.undo()
    cmds.select(a,b);o.add_target_shape(base=base);near(y(b),5);cmds.undo()
    report['passed'].append('copy-add-subtract-actual-object-points-ordered-selection-native-undo-redo')
    cmds.setAttr(a+'.rotate',20,30,50);cmds.setAttr(b+'.scale',2,3,.5);cmds.setAttr(a+'.translate',10,5,2);o.add_target_shape(base=base,source=a,target=b);near(y(b),5);cmds.undo()
    report['passed'].append('arithmetic-preserves-local-shapes-with-different-rotation-scale-and-layout')
    cmds.select(b+'.vtx[10]');r=o.revert_target(base=base,retention=.5);near(y(b),1.5)
    for value,wanted in [(1.5,4.5),(-.5,-1.5),(0,0),(1,3)]:r=o.revert_target(base=base,retention=value,plan=r.plan);near(y(b),wanted)
    cmds.undo();near(y(b),0);cmds.redo();near(y(b),3)
    report['passed'].append('snapshot-retention-noncompounding-partial-revert-overshoot-and-native-step-undo-redo')
    o.configure_revert_base(base=base,alternate=a);cmds.select(b);s.select_moved_vertices(base=base);assert len(cmds.ls(sl=True,flatten=True))==1
    s.reset_target(base=base,items=[b]);near(y(b),2)
    assert not s.select_moved_vertices(base=base,items=[b]).vertices
    assert len(s.select_moved_vertices(base=base,use_alternate=False,items=[b]).vertices)==1
    cmds.undo();cmds.undo();cmds.undo();near(y(b),3);o.revert_target(base=base,retention=.5,items=[b]);near(y(b),2.5);cmds.undo()
    o.configure_revert_base(base=base,clear=True);s.reset_target(base=base,items=[b]);near(y(b),0);cmds.undo();cmds.undo();s.reset_target(base=base,items=[b]);near(y(b),2);cmds.undo()
    report['passed'].append('alternate-reference-moved-selection-full-partial-revert-clear-and-undo')
    cmds.select(b);o.select_target_side(base=base,side='negative');assert len(cmds.ls(sl=True,flatten=True))==15;cmds.undo();assert cmds.ls(sl=True)==[b]
    o.select_target_side(base=base,side='positive',items=[b]);assert len(cmds.ls(sl=True,flatten=True))==15
    o.select_target_side(base=base,side='all',items=[b]);assert len(cmds.ls(sl=True,flatten=True))==25
    report['passed'].append('reference-side-selection-includes-center-and-preserves-selection-undo')
    base,a,b=scene();cmds.move(0,1,0,a+'.vtx[10]',relative=True);o.add_target_shape(base=base,source=a,target=b);deformer=cmds.blendShape(b,base)[0];cmds.setAttr(deformer+'.weight[0]',1);near(y(base),1)
    report['passed'].append('arithmetic-result-drives-real-native-blendshape-deformation')
    base,a,b=scene();cmds.move(0,3,0,b+'.vtx[10]',relative=True);r=o.revert_target(base=base,retention=.5,items=[b]);cmds.move(0,1,0,b+'.vtx[10]',relative=True)
    try:o.revert_target(base=base,retention=.1,items=[b],plan=r.plan);raise AssertionError('external-edit accepted')
    except ValueError:pass
    near(y(b),2.5);cmds.setAttr(b+'.pnts[10].pnty',lock=True);old=s._points(b,'object')
    try:o.copy_target_shape(base=base,source=a,target=b);raise AssertionError('locked component accepted')
    except ValueError:pass
    assert s._points(b,'object')==old;cmds.setAttr(b+'.pnts[10].pnty',lock=False)
    original=o._write;count=[0]
    def fail(*args):
        count[0]+=1
        if count[0]==3:raise RuntimeError('third-write')
        return original(*args)
    o._write=fail
    try:o.copy_target_shape(base=base,source=a,target=b);raise AssertionError('failure not raised')
    except RuntimeError:pass
    finally:o._write=original
    assert s._points(b,'object')==old
    for fn,kw in [(o.revert_target,dict(retention=float('nan'),items=[b])),(o.copy_target_shape,dict(source=a,target=base)),(o.configure_revert_base,dict(alternate=cmds.polyCube()[0]))]:
        try:fn(base=base,**kw);raise AssertionError('invalid input accepted')
        except ValueError:pass
    report['passed'].append('external-edit-invalidates-snapshot-lock-input-validation-and-midwrite-restores-real-points')
    base,a,b=scene();cmds.move(0,2,0,a+'.vtx[10]',relative=True);o.configure_revert_base(base=base,alternate=a)
    file=ROOT/'local/maya2025-validation/expression-reference.ma';cmds.file(rename=str(file));cmds.file(save=True,type='mayaAscii',force=True);cmds.file(new=True,force=True);cmds.file(str(file),open=True,force=True);a=cmds.rename(a,'renamedReference');o.revert_target(base=base,retention=0,items=[b]);near(y(b),2)
    report['passed'].append('alternate-model-message-link-persists-scene-reopen-and-reference-rename')
    report['status']='passed'
except Exception:report['status']='failed';report['error']=traceback.format_exc()
(ROOT/'reports/validation/batch013-expression.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False));maya.standalone.uninitialize()
if report['status']!='passed':raise SystemExit(1)
