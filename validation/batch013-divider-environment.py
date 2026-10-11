import sys,json,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features import blend_divider as d
report={'status':'running','passed':[]}
def scene():
    cmds.file(new=True,force=True);b=cmds.polyPlane(width=4,height=4,subdivisionsX=4,subdivisionsY=4,constructionHistory=False)[0];t=cmds.duplicate(b,name='sculpt')[0]
    for c in d._geometry(t)[2]:cmds.move(0,1,0,t+c,relative=True,objectSpace=True)
    return b,t
def equal(a,b):assert len(a)==len(b) and all(max(abs(x-y) for x,y in zip(p,q))<1e-5 for p,q in zip(a,b))
def rejected(fn,**kw):
    before=set(cmds.ls(uuid=True))
    try:fn(**kw);raise AssertionError('invalid input accepted')
    except ValueError:pass
    assert set(cmds.ls(uuid=True))==before
try:
    for axis in ('X','Z'):
        b,t=scene();r=d.create_division_guides(base=b,target=t,divisions=20,axis=axis);cmds.setAttr(t+'.translate',10,4,2);cmds.setAttr(t+'.rotate',20,30,40);result=d.build_divided_targets(record=r.metadata[0],create_controls=False)
        for w in result.weights:cmds.setAttr(w,1)
        equal(d._geometry(b)[3],d._geometry(t)[3])
    b,t=scene()
    for i,c in enumerate(d._geometry(t)[2]):cmds.move(0,(i%5)*.2,0,t+c,relative=True,objectSpace=True)
    r=d.create_division_guides(base=b,target=t,axis='Y');result=d.build_divided_targets(record=r.metadata[0],create_controls=False)
    for w in result.weights:cmds.setAttr(w,1)
    equal(d._geometry(b)[3],d._geometry(t)[3]);report['passed'].append('three-axes-twenty-divisions-and-guides-follow-target-transforms')
    b,t=scene();cmds.namespace(add='character');b=cmds.rename(b,'character:base');t=cmds.rename(t,'character:sculpt');r=d.create_division_guides(base=b,target=t,prefix='character:division')
    for i,g in enumerate(r.guides):cmds.rename(g,'character:renamedPlane'+str(i))
    result=d.build_divided_targets(record=r.metadata[0],create_controls=False)
    for w in result.weights:cmds.setAttr(w,1)
    equal(d._geometry(b)[3],d._geometry(t)[3]);report['passed'].append('namespace-prefix-and-guide-rename-use-indexed-message-links')
    b,t=scene();node=cmds.blendShape(t,b,name='originalBlend')[0];cmds.setAttr(node+'.weight[0]',1);posed=d._geometry(b)[3]
    r=d.create_division_guides(target=b);result=d.build_divided_targets(record=r.metadata[0],destination=b,blendshape=node,create_controls=False);cmds.setAttr(node+'.weight[0]',0)
    for w in result.weights:cmds.setAttr(w,1)
    equal(d._geometry(b)[3],posed);report['passed'].append('automatic-intermediate-base-on-deformed-mesh-appends-existing-native-deformer')
    b,t=scene();r=d.create_division_guides(base=b,target=t);controls=[cmds.circle(constructionHistory=False)[0] for _ in range(2)]
    for c in controls:cmds.transformLimits(c,translationY=(-1,0),enableTranslationY=(True,True))
    result=d.build_divided_targets(record=r.metadata[0],controllers=controls,create_controls=False,positive_direction=True)
    for c in controls:assert cmds.transformLimits(c,q=True,translationY=True)==[-1,1];cmds.setAttr(c+'.translateY',-.5)
    for w in result.weights:assert abs(cmds.getAttr(w))<1e-6
    for c in controls:cmds.setAttr(c+'.translateY',1)
    equal(d._geometry(b)[3],d._geometry(t)[3]);report['passed'].append('existing-controllers-preserve-negative-range-and-positive-output-clamps-opposite-motion')
    b,t=scene();r=d.create_division_guides(base=b,target=t);first=d.build_divided_targets(record=r.metadata[0]);r=d.create_division_guides(base=b,target=t)
    second=d.build_divided_targets(record=r.metadata[0],blendshape=first.deformers[0],controllers=first.controls,positive_direction=False)
    for c in first.controls:
        assert cmds.transformLimits(c,q=True,translationY=True)==[-1,1]
        curve=cmds.listConnections(c+'.divisionRange',s=True,d=False)[0];assert cmds.xform(curve+'.cv[0]',q=True,objectSpace=True,t=True)==[0,-1,0];assert cmds.xform(curve+'.cv[1]',q=True,objectSpace=True,t=True)==[0,1,0]
        cmds.setAttr(c+'.translateY',-1)
    equal(d._geometry(b)[3],d._geometry(t)[3]);report['passed'].append('reuse-created-sliders-for-negative-target-extends-both-directions-and-visible-range')
    b,t=scene();r=d.create_division_guides(base=b,target=t);other=cmds.polyCube()[0];node=cmds.blendShape(other)[0]
    rejected(d.build_divided_targets,record=r.metadata[0],blendshape=node);rejected(d.build_divided_targets,record=r.metadata[0],controllers=[cmds.circle()[0]])
    cmds.lockNode(b,lock=True);rejected(d.build_divided_targets,record=r.metadata[0]);cmds.lockNode(b,lock=False)
    cmds.lockNode(t,lock=True);rejected(d.create_division_guides,base=b,target=t);cmds.lockNode(t,lock=False)
    equalshape=cmds.duplicate(b)[0];rejected(d.create_division_guides,base=b,target=equalshape);rejected(d.create_division_guides,base=b,target=t,divisions=1)
    rejected(d.create_division_guides,base=b,target=cmds.sphere()[0])
    report['passed'].append('unrelated-destination-deformer-controller-count-lock-no-delta-range-and-closed-surface-rejections')
    report['status']='passed'
except Exception:report['status']='failed';report['error']=traceback.format_exc()
(ROOT/'reports/validation/batch013-divider-environment.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False));maya.standalone.uninitialize()
if report['status']!='passed':raise SystemExit(1)
