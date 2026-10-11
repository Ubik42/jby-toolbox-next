import sys,json,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features import corrective_shapes as c
from ubik_maya_tools.features.target_symmetry import _points
report={'status':'running','passed':[]}
def scene(method=0,transform=False):
    cmds.file(new=True,force=True);b=cmds.polyPlane(w=4,h=4,sx=4,sy=4,ch=False)[0]
    if transform:cmds.setAttr(b+'.translate',10,4,2);cmds.setAttr(b+'.rotate',15,25,30);cmds.setAttr(b+'.scale',2,.7,1.5)
    cmds.select(clear=True);j=cmds.joint(name='arm_l_joint');cmds.select(clear=True);k=cmds.joint(name='arm_r_joint',position=(1,0,0));skin=cmds.skinCluster(j,k,b,toSelectedBones=True,skinMethod=method)[0]
    for i in range(25):cmds.skinPercent(skin,b+f'.vtx[{i}]',transformValue=[(j,.2+(i%5)*.15),(k,.8-(i%5)*.15)])
    if method==2:
        for i in range(25):cmds.setAttr(skin+f'.blendWeights[{i}]',(i%5)/4)
    cmds.setAttr(j+'.rotate',35,20,50);cmds.setAttr(k+'.rotate',-20,10,-15);return b,j,k,skin
def equal(a,b):assert len(a)==len(b) and max(abs(x-y) for p,q in zip(a,b) for x,y in zip(p,q))<.0001
def rejected(fn,**kw):
    before=set(cmds.ls(uuid=True))
    try:fn(**kw);raise AssertionError('invalid input accepted')
    except (ValueError,RuntimeError):pass
    assert set(cmds.ls(uuid=True))==before
try:
    for method in (0,1,2):
        b,j,k,skin=scene(method);cmds.setAttr(j+'.scale',.7,1.3,2);beforeweights=[cmds.skinPercent(skin,b+f'.vtx[{i}]',q=True,value=True) for i in range(25)];beforepose=[cmds.getAttr(n+'.rotate') for n in (j,k)]
        r=c.create_sculpt_duplicate(mesh=b,driver=j);s=r.targets[0];cmds.move(.3,.5,-.2,s+'.vtx[11]',r=True,os=True);expected=_points(s,'object');result=c.generate_corrective(record=r.metadata[0]);equal(_points(b,'object'),expected)
        assert beforeweights==[cmds.skinPercent(skin,b+f'.vtx[{i}]',q=True,value=True) for i in range(25)] and beforepose==[cmds.getAttr(n+'.rotate') for n in (j,k)]
    report['passed'].append('mixed-influences-lbs-dq-blended-weighted-skin-joint-scale-actual-sculpt-result-preserves-original-weights-and-pose')
    b,j,k,skin=scene(transform=True);cmds.namespace(add='character');b=cmds.rename(b,'character:body');j=cmds.rename(j,'character:joint');r=c.create_sculpt_duplicate(mesh=b,driver=j,prefix='character:corrective');s=r.targets[0];cmds.move(0,.4,0,s+'.vtx[10]',r=True,os=True);expected=_points(s,'object');cmds.setAttr(s+'.translate',-20,8,5);cmds.setAttr(s+'.rotate',80,20,10);result=c.generate_corrective(record=r.metadata[0]);equal(_points(b,'object'),expected)
    report['passed'].append('namespace-model-parent-transform-nonuniform-scale-and-independent-sculpt-layout-alignment')
    b,j,k,skin=scene();control=cmds.circle(name='FK',ch=False)[0];cmds.connectAttr(control+'.rotate',j+'.rotate',force=True);cmds.setAttr(control+'.rotate',35,20,50);r=c.create_sculpt_duplicate(mesh=b,driver=j,controller=control);cmds.setAttr(control+'.rotateZ',10);c.restore_sculpt_pose(record=r.metadata[0]);assert cmds.getAttr(control+'.rotateZ')==50;cmds.undo();assert cmds.getAttr(control+'.rotateZ')==10;cmds.redo()
    report['passed'].append('connected-joint-restores-editable-fk-controller-instead-of-modifying-driven-joint')
    b,j,k,skin=scene();r=c.create_sculpt_duplicate(mesh=b,driver=j);s=r.targets[0];cmds.move(0,.5,0,s+'.vtx[10]',r=True,os=True);cmds.setAttr(j+'.rotateZ',30);rejected(c.generate_corrective,record=r.metadata[0]);cmds.setAttr(j+'.rotateZ',50)
    old=c._native_inversion
    def bad():
        def inverse(base,sculpt):return cmds.duplicate(sculpt)[0]
        return inverse
    c._native_inversion=bad;before=_points(b,'object');rejected(c.generate_corrective,record=r.metadata[0]);c._native_inversion=old;equal(_points(b,'object'),before);assert cmds.objExists(s)
    report['passed'].append('changed-pose-rejection-and-failed-result-audit-restores-user-mesh-all-nodes-and-sculpt')
    b,j,k,skin=scene();r=c.create_sculpt_duplicate(mesh=b,driver=j);s=r.targets[0];cmds.move(0,.5,0,s+'.vtx[10]',r=True,os=True);post=cmds.blendShape(b,name='postSkin')[0];rejected(c.generate_corrective,record=r.metadata[0],blendshape=post);cmds.delete(post);cmds.lockNode(b,lock=True);rejected(c.generate_corrective,record=r.metadata[0]);cmds.lockNode(b,lock=False);rejected(c.generate_corrective,record=r.metadata[0],mirror=True,mirror_joint=j);rejected(c.generate_corrective,record=r.metadata[0],driver_axis='X',neutral_angle=35)
    result=c.generate_corrective(record=r.metadata[0]);rejected(c.set_corrective_weight,record=result.metadata[0],value=.5);rejected(c.set_corrective_key,record=result.metadata[0],side='mirror');weight=result.weights[0];source=cmds.listConnections(weight,s=True,d=False,plugs=True)[0];cmds.disconnectAttr(source,weight);c.set_corrective_weight(record=result.metadata[0],value=.3);assert abs(cmds.getAttr(weight)-.3)<1e-5;cmds.undo();assert abs(cmds.getAttr(weight)-1)<1e-5
    report['passed'].append('postskin-node-lock-same-mirror-driver-neutral-angle-invalid-side-and-connected-weight-protection-with-manual-weight-undo')
    report['status']='passed'
except Exception:report['status']='failed';report['error']=traceback.format_exc()
(ROOT/'reports/validation/batch013-corrective-environment.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False));maya.standalone.uninitialize()
if report['status']!='passed':raise SystemExit(1)
