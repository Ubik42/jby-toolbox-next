import sys,json,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features import target_symmetry as s
report={'status':'running','passed':[]}
def scene():
    cmds.file(new=True,force=True);base=cmds.polyPlane(width=4,height=4,subdivisionsX=4,subdivisionsY=4)[0];target=cmds.duplicate(base,name='target')[0];return base,target
def point(node,i):return cmds.pointPosition(node+f'.vtx[{i}]',world=True)
def near(a,b):assert max(abs(x-y) for x,y in zip(a,b))<1e-5,(a,b)
try:
    base,target=scene();before=set(cmds.ls(uuid=True));result=s.create_symmetry_map(base=base);assert len(result.pairs)==10 and not result.unmatched
    cmds.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo();cmds.select(target+'.vtx[10]');s.select_mirrored_vertices(base=base);assert cmds.ls(sl=True,flatten=True)==[target+'.vtx[14]'];cmds.undo();assert cmds.ls(sl=True,flatten=True)==[target+'.vtx[10]']
    report['passed'].append('reference-map-all-pairs-native-create-undo-redo-and-mirrored-vertex-selection-undo')
    cmds.move(0,1,0,target+'.vtx[10]',relative=True);cmds.select(target);s.mirror_target(base=base);near(point(target,14),[2,1,0]);near(point(target,10),[-2,1,0]);cmds.undo();near(point(target,14),[2,0,0])
    cmds.move(0,2,0,target+'.vtx[14]',relative=True);s.flip_target(base=base,items=[target]);near(point(target,10),[-2,2,0]);near(point(target,14),[2,1,0]);cmds.undo()
    report['passed'].append('directional-target-mirror-full-flip-pre-operation-snapshot-and-real-point-undo')
    cmds.select(target);result=s.select_moved_vertices(base=base);assert set(cmds.ls(sl=True,flatten=True))=={target+'.vtx[10]',target+'.vtx[14]'}
    s.reset_target(base=base,items=[target+'.vtx[10]']);near(point(target,10),[-2,0,0]);near(point(target,14),[2,2,0]);cmds.undo();near(point(target,10),[-2,1,0])
    s.reset_target(base=base,items=[target]);assert s._points(target,'object')==s._points(base,'object')
    report['passed'].append('object-space-moved-vertex-selection-partial-and-full-reset-with-undo')
    cmds.move(.3,.5,0,target+'.vtx[12]',relative=True);s.mirror_target(base=base,items=[target+'.vtx[12]']);near(point(target,12),[0,.5,0]);cmds.undo();s.flip_target(base=base,items=[target+'.vtx[12]']);near(point(target,12),[-.3,.5,0]);cmds.undo()
    result=s.check_target_symmetry(items=[target]);assert any(v.endswith('.vtx[12]') for v in result.unmatched)
    report['passed'].append('center-plane-mirror-and-flip-and-asymmetric-point-inspection')
    base,target=scene();cmds.move(0,1,0,target+'.vtx[10]',relative=True);s.create_symmetry_map(base=base);s.mirror_target(base=base,items=[target]);deformer=cmds.blendShape(target,base)[0];cmds.setAttr(deformer+'.weight[0]',1)
    near(point(base,14),[2,1,0]);near(point(base,10),[-2,1,0])
    report['passed'].append('mirrored-target-drives-real-native-blendShape-both-model-sides')
    base,target=scene();s.create_symmetry_map(base=base);scene_path=ROOT/'local/maya2025-validation/target-symmetry.ma';cmds.file(rename=str(scene_path));cmds.file(save=True,type='mayaAscii',force=True);cmds.file(new=True,force=True);cmds.file(str(scene_path),open=True,force=True)
    target=cmds.rename(target,'renamedTarget');cmds.move(0,1,0,target+'.vtx[10]',relative=True);s.mirror_target(base=base,items=[target]);near(point(target,14),[2,1,0])
    report['passed'].append('scene-persistent-reference-map-reopen-renamed-target-and-live-mirror')
    report['status']='passed'
except Exception:report['status']='failed';report['error']=traceback.format_exc()
(ROOT/'reports/validation/batch013-symmetry.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False));maya.standalone.uninitialize()
if report['status']!='passed':raise SystemExit(1)
