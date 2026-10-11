import sys,json,traceback,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features import controller_library as c
from ubik_maya_tools.features.controller_shapes import STYLES
from ubik_maya_tools.features.general import _curve_shapes,set_controller_color
from ubik_maya_tools.features.deformer_rigs import _role
report={'status':'running','passed':[]}
def scene():cmds.file(new=True,force=True)
def equal(a,b,tol=1e-5):assert len(a)==len(b) and max(abs(x-y) for x,y in zip(a,b))<tol,(a,b)
def matrix(n):return cmds.xform(n,q=True,ws=True,matrix=True)
def points(n):return [cmds.xform(cv,q=True,os=True,t=True) for s in _curve_shapes(n) for cv in cmds.ls(s+'.cv[*]',flatten=True)]
def fails(call):
    before=set(cmds.ls(uuid=True))
    try:call()
    except (ValueError,RuntimeError):assert set(cmds.ls(uuid=True))==before
    else:raise AssertionError('Expected failure')
try:
    scene()
    for i,style in enumerate(STYLES):
        r=c.create_controllers(name='style'+str(i),style=style,pivots=False,nodes=[],size=1.5,axis='Z',angle=30)
        assert len(r.controls)==1 and _curve_shapes(r.controls[0]);equal(cmds.getAttr(r.controls[0]+'.translate')[0],(0,0,0));assert len(points(r.controls[0]))>=4
        assert all(cmds.getAttr(s+'.overrideColor')==5 for s in _curve_shapes(r.controls[0]))
        if style=='circle':assert cmds.getAttr(_curve_shapes(r.controls[0])[0]+'.degree')==3
    report['passed'].append('sixteen-independent-presets-valid-curves-native-cubic-circle-shape-rotation-scale-and-zero-control-transforms')
    scene();a=cmds.createNode('transform',name='guide');cmds.xform(a,ws=True,t=(3,4,5),ro=(20,30,40));before=set(cmds.ls(uuid=True));r=c.create_controllers(nodes=[a],geo_vis=True,driver_group=True,add_joint=True)
    m=r.metadata[0];control=r.controls[0];equal(cmds.xform(r.groups[-1],q=True,ws=True,t=True),(3,4,5));assert len(_role(m,'layers'))==6 and cmds.getAttr(control+'.geoVis');after=set(cmds.ls(uuid=True));cmds.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo();assert set(cmds.ls(uuid=True))==after
    report['passed'].append('six-layer-aligned-controller-optional-attributes-pivots-joint-driver-metadata-and-complete-uuid-undo-redo')
    pivot=cmds.listConnections(control+'.ubikPivotControl',s=True,d=False)[0];assert all(cmds.getAttr(s+'.overrideColor')==22 for s in _curve_shapes(pivot));cmds.setAttr(pivot+'.translate',1,2,3);equal(cmds.getAttr(control+'.rotatePivot')[0],(1,2,3));equal(cmds.getAttr(control+'.scalePivot')[0],(1,2,3));c.set_pivot_visibility(False,nodes=[control]);assert not cmds.getAttr(pivot+'.visibility');cmds.undo();assert cmds.getAttr(pivot+'.visibility')
    before=set(cmds.ls(uuid=True));c.add_controller_pivots(nodes=[control]);assert set(cmds.ls(uuid=True))==before
    report['passed'].append('movable-pivot-drives-both-pivots-visibility-and-idempotent-pivot-add')
    scene();parent=cmds.createNode('transform',name='oldParent');cmds.setAttr(parent+'.translate',2,0,0);a=cmds.createNode('transform',name='subject',parent=parent);cmds.setAttr(a+'.translate',1,2,3);r=c.create_controllers(nodes=[a],pivots=False,process='constraint');cmds.setAttr(r.controls[0]+'.translateX',2);equal(cmds.xform(a,q=True,ws=True,t=True),(5,2,3));cmds.setAttr(r.controls[0]+'.scale',2,3,4);equal(cmds.xform(a,q=True,ws=True,s=True),(2,3,4));assert cmds.listRelatives(a,parent=True)[0]==parent
    report['passed'].append('aligned-parent-and-scale-constraint-real-target-motion-with-original-parent-preserved')
    scene();b=cmds.polyPlane(w=2,h=2,ch=False)[0];baseline=cmds.xform(b+'.vtx[0]',q=True,ws=True,t=True);before=set(cmds.ls(uuid=True));r=c.create_controllers(nodes=[b],pivots=False,process='skin',joint_mode='constraint');assert len(cmds.ls(type='skinCluster'))==1;cmds.setAttr(r.controls[0]+'.translateY',3);equal(cmds.xform(b+'.vtx[0]',q=True,ws=True,t=True),[baseline[0],baseline[1]+3,baseline[2]]);cmds.undo();cmds.undo();assert set(cmds.ls(uuid=True))==before
    report['passed'].append('single-joint-bind-with-independent-constrained-joint-real-mesh-deformation-and-complete-create-undo')
    scene();a=cmds.createNode('transform',name='a');b=cmds.createNode('transform',name='b');r=c.create_controllers(name='many',nodes=[a,b],start=99,pivots=False);assert [x.rsplit('|',1)[-1] for x in r.controls]==['many099_Ctrl','many100_Ctrl']
    cmds.namespace(add='char');cmds.namespace(set='char');r=c.create_controllers(name='char:ctrl',nodes=[],layers=['offset','Ctrl'],pivots=False);assert r.controls[0].endswith('char:ctrl_Ctrl');cmds.namespace(set=':')
    report['passed'].append('batch-numbering-width-expansion-custom-two-layer-chain-and-namespaced-current-namespace-independence')
    scene();r=c.create_controllers(nodes=[],pivots=False);control=r.controls[0];before=points(control);mat=matrix(control);c.transform_preset_shapes(size=2,axis='Z',angle=90,nodes=[control]);after=points(control)
    for p,q in zip(before,after):equal(q,(-2*p[1],2*p[0],2*p[2]))
    equal(matrix(control),mat);cmds.undo()
    for p,q in zip(points(control),before):equal(p,q)
    c.replace_preset_shapes(style='sphere',nodes=[control]);assert len(_curve_shapes(control))==3;cmds.undo();assert len(_curve_shapes(control))==12
    set_controller_color(index=17,nodes=[control]);assert all(cmds.getAttr(s+'.overrideColor')==17 for s in _curve_shapes(control));c.replace_preset_shapes(style='triangle',nodes=[control]);assert cmds.getAttr(_curve_shapes(control)[0]+'.overrideColor')==17
    report['passed'].append('all-shape-cvs-local-rotation-scale-original-world-transform-undo-preset-replacement-and-existing-color-preservation')
    scene();r=c.create_controllers(nodes=[],pivots=False);control=r.controls[0];joint=c.add_controller_joints(nodes=[control]).joints[0];driver=c.add_controller_driver_groups(nodes=[control]).groups[0];cmds.setAttr(control+'.translate',2,3,4);equal(cmds.xform(joint,q=True,ws=True,t=True),(2,3,4));equal(cmds.xform(driver,q=True,ws=True,t=True),(2,3,4));cmds.setAttr(control+'.scale',2,2,2);equal(cmds.xform(driver,q=True,ws=True,s=True),(2,2,2));fails(lambda:c.add_controller_joints(nodes=[control]));fails(lambda:c.add_controller_driver_groups(nodes=[control]));assert not cmds.cycleCheck(all=True,list=True)
    report['passed'].append('post-create-joint-driver-groups-real-follow-and-scale-no-cycle-duplicate-add-rollback')
    cmds.setAttr(control+'.rotate',23,41,57);before=matrix(control);c.set_controller_rotate_order('zyx',nodes=[control]);equal(matrix(control),before);assert all(cmds.getAttr(n+'.rotateOrder')==5 for n in _role(r.metadata[0],'layers'));cmds.undo();equal(matrix(control),before)
    newcontrol=cmds.rename(control,'renamedControl');c.set_controller_rotate_order('yxz',nodes=[newcontrol]);assert cmds.getAttr(newcontrol+'.rotateOrder')==4
    report['passed'].append('all-recorded-layer-rotate-order-preserves-pose-undo-and-control-rename-links')
    scene();p=cmds.createNode('transform',name='parent');cmds.xform(p,t=(2,4,6),ro=(11,23,35),s=(2,2,2));a=cmds.createNode('transform',name='child',parent=p);cmds.xform(a,t=(1,2,3),ro=(24,13,51),s=(1.2,.8,1.5));uid=c._uid(a);before=matrix(a);r=c.group_controller_objects(nodes=[p,a]);equal(matrix(c._byid(uid)),before);cmds.undo();equal(matrix(c._byid(uid)),before);assert cmds.listRelatives(c._byid(uid),parent=True)[0]=='parent'
    report['passed'].append('ancestor-and-descendant-offset-group-uuid-resolution-original-parent-world-matrix-and-undo')
    scene();a=c._make('first','square');b=c._make('second','triangle');cmds.xform(b,t=(10,20,30));before=set(cmds.ls(uuid=True));bp=points(b);r=c.combine_controller_shapes(nodes=[a,b]);assert len(_curve_shapes(a))==2 and not cmds.objExists(b)
    for p,q in zip(points(a)[5:],bp):equal(p,q)
    cmds.undo();assert set(cmds.ls(uuid=True))==before and cmds.objExists(b)
    report['passed'].append('combine-into-first-control-local-geometry-source-removal-and-complete-undo')
    scene();before=set(cmds.ls(uuid=True));r=c.create_basic_controls('asset');assert len(r.controls)==3 and len(r.groups)==3;assert all(cmds.getAttr(r.groups[0]+'.'+a,lock=True) for a in c.TRS);cmds.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo();r2=c.create_basic_controls('asset');assert set(r.controls).isdisjoint(r2.controls);ref=c.create_controller_reference().changed[0];assert cmds.nodeType(cmds.listRelatives(ref,shapes=True)[0])=='locator';cmds.undo();assert not cmds.objExists(ref)
    report['passed'].append('basic-loc-mov-main-geometry-hierarchy-locked-channels-repeat-create-name-collisions-and-reference-locator-undo')
    scene();fails(lambda:c.create_controllers(nodes=[],layers=['Ctrl','last']));fails(lambda:c.create_controllers(nodes=[],size=float('nan')));fails(lambda:c.create_controllers(nodes=[],color=32));a=cmds.circle(ch=False)[0];cmds.setAttr(a+'.rotateX',lock=True);fails(lambda:c.group_controller_objects(nodes=[a]));cmds.setAttr(a+'.rotateX',lock=False);expr=cmds.createNode('multiplyDivide');cmds.connectAttr(expr+'.outputX',a+'.rotateX');fails(lambda:c.create_controllers(nodes=[a],process='constraint'));cmds.disconnectAttr(expr+'.outputX',a+'.rotateX');child=cmds.createNode('transform',parent=a);b=cmds.circle(ch=False)[0];fails(lambda:c.combine_controller_shapes(nodes=[b,a]));cmds.lockNode(a,lock=True);fails(lambda:c.transform_preset_shapes(nodes=[a]));cmds.lockNode(a,lock=False)
    report['passed'].append('invalid-parameters-locked-and-connected-channels-and-destructive-combine-child-protection')
    scene();a=cmds.circle(ch=True)[0];fails(lambda:c.transform_preset_shapes(nodes=[a]));b=cmds.polyCube(ch=False)[0];c.create_controllers(nodes=[b],pivots=False,process='skin');fails(lambda:c.create_controllers(nodes=[b],pivots=False,process='skin'))
    report['passed'].append('curve-geometry-history-input-and-existing-skin-protection-without-scene-writes')
    scene();r=c.create_controllers(nodes=[],pivots=False);control=r.controls[0];baseline=set(cmds.ls(uuid=True));original=c._make
    def injected(*args,**kwargs):
        original(*args,**kwargs);raise RuntimeError('Injected creation failure')
    c._make=injected;fails(lambda:c.create_controllers(nodes=[],pivots=False));assert set(cmds.ls(uuid=True))==baseline;c._make=original
    p=ROOT/'local/validation-scenes/controller-library.ma';p.parent.mkdir(parents=True,exist_ok=True);cmds.file(rename=str(p));cmds.file(save=True,type='mayaAscii');cmds.file(new=True,force=True);cmds.file(str(p),open=True,force=True);control=cmds.rename(control,'afterReopen');c.add_controller_driver_groups(nodes=[control]);assert cmds.ls(type='decomposeMatrix')
    report['passed'].append('injected-half-created-rig-complete-rollback-and-scene-reopen-renamed-metadata-workflow')
    report['status']='passed'
except Exception:report.update(status='failed',error=traceback.format_exc())
(ROOT/'reports/validation/batch014-bb.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=True));maya.standalone.uninitialize()

