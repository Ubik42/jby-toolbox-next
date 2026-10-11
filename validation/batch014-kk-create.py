import sys,json,traceback,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features.kk_controllers import create_kk_controller,_states
from ubik_maya_tools.features.kk_shapes import LABELS
report={'status':'running','passed':[],'source_contour_parity':'exact-data-validated-in-batch014-kk-source-data','procedural_contour_parity':'optional-independent-variant-differs'}
def scene():cmds.file(new=True,force=True)
def ids():return set(cmds.ls(long=True,uuid=True))
def equal(a,b):assert max(abs(x-y) for x,y in zip(a,b))<1e-4,(a,b)
def cv_positions(node):
    return [cmds.xform(cv,q=True,os=True,t=True) for shape in cmds.listRelatives(node,shapes=True,fullPath=True) for cv in cmds.ls(shape+'.cv[*]',flatten=True)]
def fails(fn):
    before=ids()
    try:fn()
    except (ValueError,RuntimeError):assert ids()==before
    else:raise AssertionError('Expected error')
try:
    for number in range(1,29):
        for grouped in (True,False):
            scene();before=ids();r=create_kk_controller(number,upper_group=grouped,nodes=[]);control=r.controls[0];shapes=cmds.listRelatives(control,shapes=True,fullPath=True);assert shapes and len(r.groups)==int(grouped)
            assert all(cmds.nodeType(s)=='nurbsCurve' and cmds.getAttr(s+'.degree')==1 and not cmds.listConnections(s+'.create',s=True,d=False) for s in shapes)
            assert all(math.isfinite(v) for p in cv_positions(control) for v in p);equal(cmds.getAttr(control+'.translate')[0],(0,0,0));equal(cmds.getAttr(control+'.rotate')[0],(0,0,0));equal(cmds.getAttr(control+'.scale')[0],(1,1,1))
            cmds.undo();assert ids()==before;cmds.redo();assert cmds.objExists(control)
    report['passed'].append('all-28-shapes-both-group-modes-native-degree-one-curves-no-history-origin-full-undo-redo')
    scene();a=cmds.createNode('transform',name='first');b=cmds.createNode('transform',name='second');cmds.xform(a,t=(2,4,6),ro=(10,20,30),s=(2,3,4));cmds.xform(b,t=(8,-2,10),ro=(-35,60,75));dest=cmds.createNode('transform',name='expected');constraint=cmds.parentConstraint([a,b],dest);cmds.delete(constraint);expected=cmds.xform(dest,q=True,ws=True,m=True)
    for grouped in (True,False):
        before=ids();cmds.select([a,b]);r=create_kk_controller(shape=14,name='average',upper_group=grouped,color=6,locked_channels='tx sy v');root=r.groups[0] if grouped else r.controls[0]
        equal(cmds.xform(root,q=True,ws=True,m=True),expected);equal(cmds.xform(root,q=True,ws=True,t=True),(5,1,8));assert cmds.ls(sl=True,long=True)==['|first','|second'];assert not cmds.ls(type='parentConstraint');assert cmds.getAttr(root+'.overrideColor')==6
        assert all(cmds.getAttr(root+'.'+a,lock=True) for a in ('translateX','scaleY','visibility'));assert cmds.getAttr(root+'.rotateX',keyable=True)
        if grouped:equal(cmds.getAttr(r.controls[0]+'.translate')[0],(0,0,0));equal(cmds.getAttr(r.controls[0]+'.rotate')[0],(0,0,0));assert not cmds.getAttr(r.controls[0]+'.translateX',lock=True)
        cmds.undo();assert ids()==before
    report['passed'].append('native-multi-target-average-rotation-position-both-group-modes-root-color-locks-zeroed-child-selection-restored')
    scene();cmds.namespace(add='rig');joint=cmds.createNode('joint',name='rig:target');cmds.xform(joint,t=(4,5,6),ro=(17,23,37));cmds.setAttr(joint+'.jointOrient',11,29,41);cmds.setAttr(joint+'.translateX',lock=True);old=cmds.xform(joint,q=True,ws=True,m=True)
    r=create_kk_controller(10,name='rig:hand',nodes=[joint]);equal(cmds.xform(r.groups[0],q=True,ws=True,m=True),old);assert r.controls[0].endswith('rig:hand');equal(cmds.xform(joint,q=True,ws=True,m=True),old);assert cmds.getAttr(joint+'.translateX',lock=True)
    cmds.undo();cmds.lockNode(joint,lock=True);r=create_kk_controller(1,name='locked_target',nodes=[joint]);equal(cmds.xform(r.groups[0],q=True,ws=True,m=True),old)
    report['passed'].append('namespace-joint-orient-locked-attribute-and-node-read-only-target-pose-source-preserved')
    scene();a=create_kk_controller(17,size=1.,name='unit',nodes=[]).controls[0];b=create_kk_controller(17,size=2.5,name='scaled',nodes=[]).controls[0];p=cv_positions(a);q=cv_positions(b);assert len(p)==len(q)
    for x,y in zip(p,q):equal(y,[v*2.5 for v in x])
    r=create_kk_controller(14,name='hemisphere',nodes=[]);bounds=cmds.exactWorldBoundingBox(r.controls[0]);assert abs(bounds[1])<1e-5 and bounds[4]>6.2
    r=create_kk_controller(17,name='dome',nodes=[]);bounds=cmds.exactWorldBoundingBox(r.controls[0]);assert bounds[5]<0 and bounds[2]<-8.
    report['passed'].append('size-cv-scale-large-hemisphere-upper-only-four-arrow-dome-negative-depth')
    scene();a=cmds.createNode('transform',name='target');cmds.xform(a,t=(3,4,5));cmds.file(rename=str(ROOT/'local/kk-create-reference.ma'));cmds.file(save=True,type='mayaAscii');scene();cmds.file(str(ROOT/'local/kk-create-reference.ma'),reference=True,namespace='asset');before=ids();r=create_kk_controller(24,nodes=['|asset:target']);equal(cmds.xform(r.groups[0],q=True,ws=True,t=True),(3,4,5));cmds.undo();assert ids()==before
    report['passed'].append('referenced-transform-read-only-target-creation-and-full-undo')
    scene();original=cmds.curve;counter=[0];before=ids()
    def inject(*args,**kwargs):
        counter[0]+=1
        if counter[0]==2:raise RuntimeError('injected second shape failure')
        return original(*args,**kwargs)
    cmds.curve=inject
    try:fails(lambda:create_kk_controller(1,path_mode='multiple_shapes',geometry='procedural',nodes=[]))
    finally:cmds.curve=original
    assert ids()==before
    report['passed'].append('mid-shape-write-failure-full-rollback-no-temp-transform-or-curve')
    scene();r=create_kk_controller(1,name='repeat',nodes=[]);s=create_kk_controller(2,name='repeat',nodes=[]);assert r.controls[0]!=s.controls[0] and r.groups[0]!=s.groups[0]
    for bad in (0,29,True):fails(lambda:create_kk_controller(bad,nodes=[]))
    fails(lambda:create_kk_controller(size=float('inf'),nodes=[]));fails(lambda:create_kk_controller(locked_channels='invalid',nodes=[]));fails(lambda:create_kk_controller(name='bad name',nodes=[]));fails(lambda:create_kk_controller(color=32,nodes=[]));fails(lambda:create_kk_controller(nodes=['missing']))
    shape=cmds.listRelatives(r.controls[0],shapes=True,fullPath=True)[0];fails(lambda:create_kk_controller(nodes=[shape]))
    report['passed'].append('duplicate-names-unique-roots-invalid-shape-size-color-channel-name-target-no-write')
    report['status']='passed'
except Exception:report.update(status='failed',error=traceback.format_exc())
(ROOT/'reports/validation/batch014-kk-create.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report));maya.standalone.uninitialize()
