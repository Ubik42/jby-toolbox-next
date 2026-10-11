import sys,json,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features.jt_ribbon import create_jt_ribbon
from ubik_maya_tools.features.controller_library import _uid,_byid
report={'status':'running','passed':[]}
def scene():cmds.file(new=True,force=True)
def pos(n):return cmds.xform(n,q=True,ws=True,t=True)
def equal(a,b):assert max(abs(x-y) for x,y in zip(a,b))<1e-4,(a,b)
def fails(fn):
    before=set(cmds.ls(uuid=True))
    try:fn()
    except (ValueError,RuntimeError):assert set(cmds.ls(uuid=True))==before
    else:raise AssertionError('Expected rejection')
try:
    scene();cmds.namespace(add='a');cmds.namespace(add='b')
    a=cmds.curve(name='a:path',d=1,p=[(0,0,0),(4,0,0)]);b=cmds.curve(name='b:path',d=1,p=[(0,0,0),(0,0,4)])
    # The two transforms have identical short leaves under distinct parents.
    pa=cmds.createNode('transform',name='pa');pb=cmds.createNode('transform',name='pb');a=cmds.parent(a,pa)[0];b=cmds.parent(b,pb)[0];a=cmds.rename(a,'path');b=cmds.rename(b,'path')
    r=create_jt_ribbon(source='|pa|path');equal(pos(r.joints[-1]),[4,0,0]);assert cmds.objExists('|pb|path')
    report['passed'].append('duplicate-short-names-full-dag-path-selects-correct-source')
    scene();surface=cmds.nurbsPlane(w=8,lr=.1,u=8,v=1,ch=False)[0]
    cmds.rebuildSurface(surface,ch=False,keepRange=2,spansU=8,spansV=1,degreeU=3,degreeV=3)
    r=create_jt_ribbon(source=surface,mode='surface');assert sum((a-b)**2 for a,b in zip(pos(r.joints[-1]),pos(r.joints[0])))**.5>7.9
    report['passed'].append('existing-surface-non-unit-knot-domain-normalized-follicle-parameters')
    scene();cmds.curve(name='path',d=1,p=[(0,0,0),(4,0,0)]);cmds.nurbsPlane(name='strip',ch=False)
    path=ROOT/'local/ribbon-reference.ma';cmds.file(rename=str(path));cmds.file(save=True,type='mayaAscii',force=True);scene();cmds.file(str(path),reference=True,namespace='ref')
    r=create_jt_ribbon(source='ref:path');equal(pos(r.joints[-1]),[4,0,0]);assert cmds.objExists('ref:path')
    fails(lambda:create_jt_ribbon(source='ref:path',keep_curve=False));fails(lambda:create_jt_ribbon(source='ref:strip',mode='surface'))
    report['passed'].append('referenced-curve-read-only-clone-referenced-deletion-and-surface-edit-rejected')
    scene();curve=cmds.curve(d=1,p=[(0,0,0),(4,0,0)]);cmds.instance(curve);fails(lambda:create_jt_ribbon(source=curve))
    scene();parent=cmds.createNode('joint',name='parent');before=set(cmds.ls(uuid=True));cmds.select(parent)
    r=create_jt_ribbon(mode='empty',parent_joint=parent);assert cmds.ls(sl=True)==[parent]
    cmds.undo();assert set(cmds.ls(uuid=True))==before and cmds.ls(sl=True)==[parent];cmds.redo();assert cmds.objExists(r.root)
    report['passed'].append('instanced-curve-rejected-empty-mode-ignores-parent-selection-parent-skeleton-complete-undo-redo')
    scene();parent=cmds.createNode('joint',name='parent');r=create_jt_ribbon(mode='empty',parent_joint=parent)
    before=[pos(n) for n in r.joints];cmds.setAttr(parent+'.rotateZ',35);cmds.setAttr(parent+'.scale',1.5,1.5,1.5)
    from maya.api import OpenMaya as om
    m=om.MMatrix(cmds.xform(parent,q=True,ws=True,matrix=True))
    for p,n in zip(before,r.joints):equal(pos(n),list(om.MPoint(p)*m)[:3])
    assert not cmds.cycleCheck(all=True,list=True)
    report['passed'].append('parent-skeleton-rotation-uniform-scale-world-bind-positions-no-cycle')
    report['status']='passed'
except Exception:report['status']='failed';report['error']=traceback.format_exc()
(ROOT/'reports/validation/batch014-ribbon-environment.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False));cmds.quit(force=True)
