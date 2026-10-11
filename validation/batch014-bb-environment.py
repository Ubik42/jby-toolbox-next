import sys,json,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features import controller_library as c
from ubik_maya_tools.features.general import _curve_shapes
from ubik_maya_tools.features.deformer_rigs import _role
report={'status':'running','passed':[]}
def scene():cmds.file(new=True,force=True)
def equal(a,b):assert max(abs(x-y) for x,y in zip(a,b))<1e-5,(a,b)
def matrix(n):return cmds.xform(n,q=True,ws=True,matrix=True)
def fails(call):
    before=set(cmds.ls(uuid=True))
    try:call()
    except (RuntimeError,ValueError):assert set(cmds.ls(uuid=True))==before
    else:raise AssertionError('Expected failure')
try:
    scene();r=c.create_controllers(nodes=[],pivots=False,add_joint=True,joint_mode='constraint',driver_group=True);control=r.controls[0];root=r.groups[-1];last=_role(r.metadata[0],'last')[0];driver=_role(r.metadata[0],'driverGroup')[0];cmds.xform(root,t=(2,3,4),ro=(25,35,45),s=(2,3,4));cmds.setAttr(control+'.translate',1,2,3);cmds.setAttr(control+'.scale',1.2,.8,1.4)
    for n in (r.joints[0],driver):
        equal(cmds.xform(n,q=True,ws=True,t=True),cmds.xform(last,q=True,ws=True,t=True));equal(cmds.xform(n,q=True,ws=True,s=True),cmds.xform(last,q=True,ws=True,s=True))
    cmds.setAttr(control+'.rotate',18,29,43)
    for n in (r.joints[0],driver):equal(matrix(n),matrix(last))
    report['passed'].append('constrained-world-joint-and-sibling-driver-group-follow-transformed-nonuniform-scaled-root')
    scene();a=c._make('pivotTest','square');cmds.xform(a,t=(3,4,5),ro=(13,27,41),s=(1.2,.8,1.4));cmds.xform(a,os=True,pivots=(.3,.5,.7));before=matrix(a);rp=cmds.getAttr(a+'.rotatePivot')[0];sp=cmds.getAttr(a+'.scalePivot')[0];r=c.add_controller_pivots(nodes=[a]);equal(matrix(a),before);equal(cmds.getAttr(r.controls[0]+'.translate')[0],rp);cmds.setAttr(r.controls[0]+'.translateX',rp[0]+2);equal(cmds.getAttr(a+'.scalePivot')[0],(sp[0]+2,sp[1],sp[2]));cmds.undo();cmds.undo();equal(matrix(a),before)
    driver=cmds.createNode('multiplyDivide');cmds.connectAttr(driver+'.outputX',a+'.rotatePivotX');fails(lambda:c.add_controller_pivots(nodes=[a]));
    report['passed'].append('existing-nonzero-distinct-pivots-preserve-posed-control-matrix-and-relative-offset-connected-pivot-protection')
    scene();a=c._make('display','square');s=_curve_shapes(a)[0];d=cmds.createNode('transform',name='driver');cmds.addAttr(d,longName='shapeVis',attributeType='bool',defaultValue=True);cmds.connectAttr(d+'.shapeVis',s+'.visibility');cmds.connectAttr(d+'.translateX',a+'.translateX');before=matrix(a);c.replace_preset_shapes(style='sphere',nodes=[a]);equal(matrix(a),before);assert len(_curve_shapes(a))==3
    for shape in _curve_shapes(a):assert cmds.isConnected(d+'.shapeVis',shape+'.visibility')
    cmds.setAttr(d+'.shapeVis',False);assert all(not cmds.getAttr(shape+'.visibility') for shape in _curve_shapes(a));cmds.setAttr(d+'.translateX',7);assert cmds.getAttr(a+'.translateX')==7
    s=_curve_shapes(a)[0];cmds.addAttr(s,longName='custom',attributeType='double');before=set(cmds.ls(uuid=True));fails(lambda:c.replace_preset_shapes(style='triangle',nodes=[a]));assert set(cmds.ls(uuid=True))==before
    report['passed'].append('replacement-retains-connected-shape-display-control-channel-driver-and-protects-custom-shape-data')
    scene();a=c._make('instance','square');other=cmds.instance(a)[0];fails(lambda:c.transform_preset_shapes(nodes=[a]));fails(lambda:c.add_controller_pivots(nodes=[a]));cmds.delete(other)
    p=ROOT/'local/validation-scenes/controller-reference.ma';p.parent.mkdir(parents=True,exist_ok=True);cmds.select(a);cmds.file(str(p),exportSelected=True,type='mayaAscii',force=True);scene();cmds.file(str(p),reference=True,namespace='ref');fails(lambda:c.create_controllers(nodes=['ref:instance'],process='constraint'));fails(lambda:c.add_controller_pivots(nodes=['ref:instance']));fails(lambda:c.replace_preset_shapes(nodes=['ref:instance']))
    report['passed'].append('instanced-geometry-and-referenced-transform-pivot-replacement-and-driven-target-preflight')
    scene();cmds.namespace(add='ns');cmds.namespace(set='ns');r=c.create_basic_controls('ns:asset');r2=c.create_controllers(name='ns:asset',nodes=[],pivots=True,add_joint=True,driver_group=True);assert all('ns:' in n for n in r.controls+r2.controls+r2.joints);cmds.namespace(set=':');ctrl=cmds.rename(r2.controls[0],'ns:renamed');last=_role(r2.metadata[0],'last')[0];cmds.setAttr(ctrl+'.translateX',4);equal(cmds.xform(_role(r2.metadata[0],'joint')[0],q=True,ws=True,t=True),(4,0,0));before=set(cmds.ls(uuid=True));fails(lambda:c.add_controller_driver_groups(nodes=[ctrl]));assert set(cmds.ls(uuid=True))==before
    report['passed'].append('namespaced-basic-hierarchy-rig-pivots-joints-driver-and-post-rename-message-resolution')
    report['status']='passed'
except Exception:report.update(status='failed',error=traceback.format_exc())
(ROOT/'reports/validation/batch014-bb-environment.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=True));maya.standalone.uninitialize()
