import sys,json,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features import blend_divider as d
report={'status':'running','passed':[]}
def scene(surface=False):
    cmds.file(new=True,force=True);base=(cmds.nurbsPlane(axis=(0,1,0),width=4,lengthRatio=1,patchesU=4,patchesV=2,degree=3,constructionHistory=False) if surface else cmds.polyPlane(width=4,height=4,subdivisionsX=4,subdivisionsY=4,constructionHistory=False))[0]
    target=cmds.duplicate(base,name='sculpt')[0];g=d._geometry(target)
    for c in g[2]:cmds.move(0,1,0,g[0]+c,relative=True,objectSpace=True)
    return base,target
def near(a,b):assert max(abs(x-y) for x,y in zip(a,b))<1e-5,(a,b)
def equal(a,b):
    for p,q in zip(a,b):near(p,q)
try:
    for centers in [[-2,2],[-2,-.3,2],[-2,-1,0,1,2]]:
        for value in [-9,-2,-1.7,-.3,0,.4,1,2,9]:assert abs(sum(d.region_weights(value,centers))-1)<1e-10
    report['passed'].append('smooth-partition-unity-on-centers-transitions-and-outside-end-regions')
    base,target=scene();before=set(cmds.ls(uuid=True));r=d.create_division_guides(base=base,target=target,divisions=3);meta=r.metadata[0];assert len(r.guides)==3;cmds.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo();before=set(cmds.ls(uuid=True));points=d._geometry(target)[3]
    result=d.build_divided_targets(record=meta,create_controls=False,keep_targets=True);assert len(result.targets)==3 and not cmds.objExists(meta)
    for w in result.weights:cmds.setAttr(w,1)
    equal(d._geometry(base)[3],points)
    for w in result.weights:cmds.setAttr(w,0)
    for _ in result.weights:cmds.undo()
    for _ in result.weights:cmds.undo()
    cmds.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo();assert not cmds.objExists(meta)
    report['passed'].append('guides-create-undo-redo-divided-targets-native-blend-all-weights-reconstruct-sculpt-build-undo-redo')
    base,target=scene();r=d.create_division_guides(base=base,target=target,divisions=3);cmds.setAttr(r.guides[1]+'.translateX',.6);result=d.build_divided_targets(record=r.metadata[0],style='slider')
    cmds.setAttr(result.controls[1]+'.translateY',1);actual=d._geometry(base)[3];near(actual[12],[0,d.region_weights(0,[-2,.6,2])[1],0])
    assert cmds.getAttr(result.weights[1])==1 and not result.targets
    for c in result.controls:cmds.setAttr(c+'.translateY',1)
    equal(d._geometry(base)[3],d._geometry(target)[3])
    report['passed'].append('movable-middle-plane-smooth-center-result-and-created-slider-controls-drive-native-model')
    base,target=scene();r=d.create_division_guides(base=base,target=target);result=d.build_divided_targets(record=r.metadata[0],style='circle',positive_direction=False)
    for c,w in zip(result.controls,result.weights):cmds.setAttr(c+'.translateY',-.5);assert abs(cmds.getAttr(w)-.5)<1e-6
    assert not cmds.ls('*_range*',type='transform');near(d._geometry(base)[3][10],[-2,.5,0])
    report['passed'].append('negative-direction-circle-controls-clamp-and-half-native-deformation')
    base,target=scene();existing_target=cmds.duplicate(base,name='existing')[0];node=cmds.blendShape(base,name='existingBlend')[0];cmds.blendShape(node,e=True,target=(base,7,existing_target,1.));cmds.setAttr(node+'.weight[7]',.3)
    controls=[cmds.circle(name='external'+str(i),constructionHistory=False)[0] for i in range(2)];r=d.create_division_guides(base=base,target=target);result=d.build_divided_targets(record=r.metadata[0],blendshape=node,controllers=controls,create_controls=False)
    assert result.weights==[node+'.weight[8]',node+'.weight[9]'];assert abs(cmds.getAttr(node+'.weight[7]')-.3)<1e-6
    for c in controls:cmds.setAttr(c+'.translateY',1)
    equal(d._geometry(base)[3],d._geometry(target)[3]);assert not cmds.ls('*_controls',type='transform')
    report['passed'].append('existing-controller-inputs-existing-deformer-sparse-index-append-preserves-existing-weight-and-model')
    base,target=scene(surface=True);r=d.create_division_guides(base=base,target=target,divisions=3);result=d.build_divided_targets(record=r.metadata[0],create_controls=False)
    for w in result.weights:cmds.setAttr(w,1)
    equal(d._geometry(base)[3],d._geometry(target)[3]);assert len(d._geometry(base)[2])==35
    report['passed'].append('open-nurbs-ribbon-correct-double-cv-indexing-all-partitions-reconstruct-native-surface')
    base,target=scene();cmds.setAttr(base+'.rotate',20,40,30);cmds.setAttr(target+'.translate',12,8,4);cmds.setAttr(target+'.scale',2,.5,3);r=d.create_division_guides(base=base,target=target)
    result=d.build_divided_targets(record=r.metadata[0],create_controls=False)
    for w in result.weights:cmds.setAttr(w,1)
    equal(d._geometry(base)[3],d._geometry(target)[3])
    report['passed'].append('object-space-division-with-different-layout-rotation-and-scale')
    base,target=scene();r=d.create_division_guides(base=base,target=target,divisions=3);meta=r.metadata[0];cmds.setAttr(r.guides[1]+'.translateX',-2)
    before=set(cmds.ls(uuid=True))
    try:d.build_divided_targets(record=meta);raise AssertionError('crossed planes accepted')
    except ValueError:pass
    assert set(cmds.ls(uuid=True))==before;cmds.setAttr(r.guides[1]+'.translateX',0);cmds.delete(r.guides[1]);before=set(cmds.ls(uuid=True))
    try:d.build_divided_targets(record=meta);raise AssertionError('missing plane accepted')
    except ValueError:pass
    assert set(cmds.ls(uuid=True))==before
    report['passed'].append('crossed-or-missing-guide-rejected-before-native-scene-writes')
    base,target=scene();r=d.create_division_guides(base=base,target=target);before=set(cmds.ls(uuid=True));old=d._duplicate;count=[0]
    def fail(*args):
        count[0]+=1
        if count[0]==2:raise RuntimeError('second-target')
        return old(*args)
    d._duplicate=fail
    try:d.build_divided_targets(record=r.metadata[0]);raise AssertionError('failure accepted')
    except RuntimeError:pass
    finally:d._duplicate=old
    assert set(cmds.ls(uuid=True))==before and cmds.objExists(r.metadata[0])
    report['passed'].append('mid-build-failure-restores-all-native-nodes-original-guides-and-input-model')
    path=ROOT/'local/maya2025-validation/division-guides.ma';cmds.file(rename=str(path));cmds.file(save=True,type='mayaAscii',force=True);cmds.file(new=True,force=True);cmds.file(str(path),open=True,force=True);target=cmds.rename(target,'renamedSculpt');result=d.build_divided_targets(record=r.metadata[0],create_controls=False)
    for w in result.weights:cmds.setAttr(w,1)
    equal(d._geometry(base)[3],d._geometry(target)[3])
    report['passed'].append('scene-persistent-guide-model-links-reopen-renamed-target-and-build')
    report['status']='passed'
except Exception:report['status']='failed';report['error']=traceback.format_exc()
(ROOT/'reports/validation/batch013-divider.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False));maya.standalone.uninitialize()
if report['status']!='passed':raise SystemExit(1)
