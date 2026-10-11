import sys,json,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from unittest.mock import patch
from ubik_maya_tools.features import target_symmetry as s
report={'status':'running','passed':[]}
def scene():
    cmds.file(new=True,force=True);base=cmds.polyPlane(width=4,height=4,subdivisionsX=4,subdivisionsY=4)[0];target=cmds.duplicate(base,name='target')[0];return base,target
def near(a,b):assert max(abs(x-y) for x,y in zip(a,b))<1e-5,(a,b)
def reject(action,kwargs,exception=ValueError):
    before=set(cmds.ls(uuid=True));selection=cmds.ls(sl=True,long=True)
    try:action(**kwargs)
    except exception:pass
    else:raise AssertionError('invalid input accepted')
    assert set(cmds.ls(uuid=True))==before;assert cmds.ls(sl=True,long=True)==selection
try:
    base,target=scene();cmds.namespace(add='hero');base=cmds.rename(base,':hero:base');target=cmds.rename(target,':hero:target');group=cmds.group(base,name='baseParent');cmds.setAttr(group+'.translate',3,2,1);cmds.setAttr(group+'.rotateY',30)
    cmds.setAttr(target+'.translate',8,3,-4);cmds.setAttr(target+'.rotate',20,30,45);cmds.setAttr(target+'.scale',2,3,1)
    result=s.create_symmetry_map(base=base,space='object',prefix='hero:symmetry');cmds.xform(target+'.vtx[10]',objectSpace=True,translation=(-2,1,0));s.mirror_target(base=base,items=[target+'.vtx[10]']);near(s._points(target,'object')[14],[2,1,0])
    base=cmds.rename(base,':hero:renamedBase');cmds.setAttr(group+'.translateX',10);s.reset_target(base=base,items=[target]);near(s._points(target,'object')[14],[2,0,0])
    report['passed'].append('object-space-transformed-parents-target-scale-namespace-base-rename-and-transform-independent-map')
    for axis in 'XYZ':
        for direction in ('negative_to_positive','positive_to_negative'):
            cmds.file(new=True,force=True);base=cmds.polyCube(width=4,height=4,depth=4)[0];target=cmds.duplicate(base)[0];cmds.setAttr(base+'.translate',4,3,2);cmds.setAttr(target+'.translate',8,7,6)
            result=s.create_symmetry_map(base=base,axis=axis);positive,negative=result.pairs[0];source,destination=(negative,positive) if direction=='negative_to_positive' else (positive,negative);index='XYZ'.index(axis)
            old=s._points(target,'world')[source];changed=list(old);changed[(index+1)%3]+=.7;cmds.xform(target+f'.vtx[{source}]',worldSpace=True,translation=changed)
            s.mirror_target(base=base,direction=direction,items=[target+f'.vtx[{source}]']);expected=changed[:];expected[index]=2*cmds.getAttr(target+'.translate'+axis)-expected[index];near(s._points(target,'world')[destination],expected)
    report['passed'].append('all-three-world-mirror-axes-both-directions-and-separate-model-translation-centers')
    base,target=scene();cmds.move(2,0,0,base+'.vtx[*]',relative=True);cmds.move(2,0,0,target+'.vtx[*]',relative=True)
    result=s.create_symmetry_map(base=base,use_pivot=False);assert len(result.pairs)==10
    cmds.move(0,1,0,target+'.vtx[10]',relative=True);s.mirror_target(base=base,items=[target+'.vtx[10]']);near(s._points(target,'world')[14],[0,1,0])
    report['passed'].append('legacy-bounds-reference-pairing-and-target-world-origin-mirror-mode')
    base,target=scene();cmds.move(.2,0,0,base+'.vtx[14]',relative=True);result=s.create_symmetry_map(base=base);assert len(result.unmatched)==2
    result=s.mirror_target(base=base,items=[target]);assert result.skipped
    pairs,middle,missing=s.pair_points([(1,0,0),(-1,0,0),(-1,0,0)],0,0,.001);assert not pairs and len(missing)==3
    report['passed'].append('partial-asymmetric-reference-skipped-vertices-and-ambiguous-coincident-pair-rejection')
    base,target=scene();s.create_symmetry_map(base=base);cmds.move(.2,0,0,base+'.vtx[0]',relative=True);reject(s.mirror_target,dict(base=base,items=[target]));cmds.undo()
    cmds.polyNormal(target,normalMode=0,userNormalMode=0,constructionHistory=False);reject(s.mirror_target,dict(base=base,items=[target]))
    report['passed'].append('changed-reference-invalidation-and-same-count-different-topology-rejection')
    base,target=scene();s.create_symmetry_map(base=base);shape=s._mesh(target)[0];cmds.setAttr(shape+'.pnts[14].pntx',lock=True);reject(s.mirror_target,dict(base=base,items=[target]));cmds.setAttr(shape+'.pnts[14].pntx',lock=False)
    cmds.select(target);before=s._points(target,'object');original=s._write;calls=[0]
    def fail(*args,**kwargs):
        calls[0]+=1
        if calls[0]==3:raise RuntimeError('injected failure after two vertex writes')
        return original(*args,**kwargs)
    cmds.move(0,1,0,target+'.vtx[10]',relative=True);before=s._points(target,'object')
    with patch.object(s,'_write',side_effect=fail):reject(s.mirror_target,dict(base=base),RuntimeError)
    for a,b in zip(s._points(target,'object'),before):near(a,b)
    reject(s.mirror_target,dict(base=base,items=[base]));reject(s.create_symmetry_map,dict(base=base,tolerance=0))
    report['passed'].append('locked-vertex-axis-invalid-input-base-protection-and-partial-write-restores-real-model-and-selection')
    report['status']='passed'
except Exception:report['status']='failed';report['error']=traceback.format_exc()
(ROOT/'reports/validation/batch013-symmetry-environment.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False));maya.standalone.uninitialize()
if report['status']!='passed':raise SystemExit(1)
