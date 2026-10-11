import sys,json,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features import corrective_shapes as c
from ubik_maya_tools.features.target_symmetry import _points
report={'status':'running','passed':[]}
def scene(method=0):
    cmds.file(new=True,force=True);b=cmds.polyPlane(w=4,h=4,sx=4,sy=4,ch=False)[0];cmds.select(clear=True);j=cmds.joint(name='arm_l_joint');skin=cmds.skinCluster(j,b,toSelectedBones=True,skinMethod=method)[0];cmds.setAttr(j+'.rotateZ',45);return b,j,skin
def equal(a,b):assert len(a)==len(b) and max(abs(x-y) for p,q in zip(a,b) for x,y in zip(p,q))<.0001
def sculpt(b,j):
    r=c.create_sculpt_duplicate(mesh=b,driver=j);s=r.targets[0];cmds.move(0,.7,0,s+'.vtx[10]',relative=True,objectSpace=True);return r,s,_points(s,'object')
try:
    b,j,skin=scene();before=set(cmds.ls(uuid=True));r=c.create_sculpt_duplicate(mesh=b,driver=j);assert not cmds.getAttr(b+'.visibility');equal(_points(r.targets[0],'object'),_points(b,'object'));cmds.undo();assert set(cmds.ls(uuid=True))==before and cmds.getAttr(b+'.visibility');cmds.redo();assert cmds.objExists(r.targets[0])
    report['passed'].append('posed-static-sculpt-duplicate-record-original-visibility-full-create-undo-redo')
    cmds.setAttr(j+'.rotateZ',10);c.restore_sculpt_pose(record=r.metadata[0]);assert cmds.getAttr(j+'.rotateZ')==45;cmds.undo();assert cmds.getAttr(j+'.rotateZ')==10;cmds.redo()
    report['passed'].append('recorded-joint-pose-restore-and-native-undo-redo')
    s=r.targets[0];cmds.move(0,.7,0,s+'.vtx[10]',r=True,os=True);expected=_points(s,'object');baseline=_points(b,'object');before=set(cmds.ls(uuid=True));result=c.generate_corrective(record=r.metadata[0]);equal(_points(b,'object'),expected);assert not cmds.objExists(s) and cmds.getAttr(b+'.visibility') and result.max_error<.0001
    history=cmds.listHistory(b,pruneDagObjects=True);node=result.weights[0].split('.')[0];assert history.index(skin)<history.index(node);cmds.undo();assert set(cmds.ls(uuid=True))==before;equal(_points(b,'object'),baseline);assert cmds.objExists(s);cmds.redo();equal(_points(b,'object'),expected)
    report['passed'].append('native-inversion-preskin-blendshape-real-sculpt-reconstruction-complete-generate-undo-redo')
    weight=result.weights[0];cmds.setAttr(j+'.rotateZ',0);assert abs(cmds.getAttr(weight))<1e-6;cmds.setAttr(j+'.rotateZ',22.5);assert abs(cmds.getAttr(weight)-.5)<1e-6;cmds.setAttr(j+'.rotateZ',45);equal(_points(b,'object'),expected)
    c.set_corrective_key(record=result.metadata[0],angle=22.5,value=.8);assert abs(cmds.getAttr(weight)-1)<1e-6;cmds.setAttr(j+'.rotateZ',22.5);assert abs(cmds.getAttr(weight)-.8)<1e-6;cmds.undo();cmds.undo();cmds.setAttr(j+'.rotateZ',22.5);assert abs(cmds.getAttr(weight)-.5)<1e-6
    report['passed'].append('joint-driven-neutral-half-full-correction-and-editable-native-driven-key-with-undo')
    for method in (1,2):
        b,j,skin=scene(method);r,s,expected=sculpt(b,j);result=c.generate_corrective(record=r.metadata[0],keep_targets=True,delete_sculpt=False);equal(_points(b,'object'),expected);assert len(result.targets)==1 and cmds.objExists(s) and not cmds.getAttr(result.targets[0]+'.visibility')
    report['passed'].append('dual-quaternion-and-blended-skin-methods-native-inverse-and-kept-hidden-targets')
    b,j,skin=scene();cmds.setAttr(j+'.rotateZ',-45);r,s,expected=sculpt(b,j);result=c.generate_corrective(record=r.metadata[0]);equal(_points(b,'object'),expected);cmds.setAttr(j+'.rotateZ',-22.5);assert abs(cmds.getAttr(result.weights[0])-.5)<1e-6
    report['passed'].append('negative-angle-auto-dominant-driver-axis-and-half-weight')
    b,j,skin=scene();cmds.select(clear=True);other=cmds.joint(name='arm_r_joint');r,s,expected=sculpt(b,j);result=c.generate_corrective(record=r.metadata[0],mirror=True,keep_targets=True)
    assert len(result.weights)==2 and len(result.targets)==2;equal(_points(b,'object'),expected);cmds.setAttr(j+'.rotateZ',0);cmds.setAttr(other+'.rotateZ',45);assert abs(cmds.getAttr(result.weights[1])-1)<1e-6
    original=_points(result.targets[0],'object');mirrored=_points(result.targets[1],'object');assert abs(original[10][1]-.4949747)<.0001 and abs(mirrored[14][1]-.4949747)<.0001
    report['passed'].append('projected-mirror-target-displacement-and-independent-peer-joint-driven-weight')
    cmds.file(new=True,force=True);b=cmds.polyPlane(w=4,h=4,sx=4,sy=4,ch=False)[0];cmds.select(clear=True);j=cmds.joint(name='arm_l_joint');cmds.select(clear=True);other=cmds.joint(name='arm_r_joint');cmds.setAttr(other+'.jointOrientY',180);skin=cmds.skinCluster(j,other,b,toSelectedBones=True)[0]
    for i,p in enumerate(_points(b,'object')):cmds.skinPercent(skin,b+f'.vtx[{i}]',transformValue=[(j,1 if p[0]<0 else 0),(other,0 if p[0]<0 else 1)])
    cmds.setAttr(j+'.rotateZ',45);r,s,expected=sculpt(b,j);result=c.generate_corrective(record=r.metadata[0],mirror=True)
    equal(_points(b,'object'),expected);cmds.setAttr(j+'.rotateZ',0);cmds.setAttr(other+'.rotateZ',45);point=_points(b,'object')[14];assert max(abs(a-v) for a,v in zip(point,[-expected[10][0],expected[10][1],expected[10][2]]))<.0001
    report['passed'].append('left-right-skinned-joints-with-mirrored-orientation-peer-pose-reconstructs-reflected-sculpt-on-actual-right-model-side')
    b,j,skin=scene();r,s,expected=sculpt(b,j);result=c.generate_corrective(record=r.metadata[0]);node=result.weights[0].split('.')[0]
    r2,s2,expected2=sculpt(b,j);cmds.move(0,.3,0,s2+'.vtx[14]',r=True,os=True);expected2=_points(s2,'object');oldcurve=cmds.listConnections(result.weights[0],s=True,d=False,plugs=True)
    updated=c.generate_corrective(record=r2.metadata[0],blendshape=node,target_index=0);equal(_points(b,'object'),expected2);assert cmds.getAttr(node+'.weight',multiIndices=True)==[0] and cmds.listConnections(updated.weights[0],s=True,d=False,plugs=True)==oldcurve
    report['passed'].append('explicit-existing-target-update-preserves-index-and-driven-input-while-solving-full-new-sculpt')
    path=ROOT/'local/maya2025-validation/corrective-driver.ma';cmds.file(rename=str(path));cmds.file(save=True,type='mayaAscii',force=True);cmds.file(new=True,force=True);cmds.file(str(path),open=True,force=True);j=cmds.rename(j,'renamedJoint');node=cmds.rename(node,'renamedCorrectiveBlend');c.set_corrective_key(record=updated.metadata[0],angle=22.5,value=.7);cmds.setAttr(j+'.rotateZ',22.5);assert abs(cmds.getAttr(node+'.weight[0]')-.7)<1e-6
    report['passed'].append('record-driver-blend-message-links-persist-reopen-and-renames-for-key-editing')
    report['status']='passed'
except Exception:report['status']='failed';report['error']=traceback.format_exc()
(ROOT/'reports/validation/batch013-corrective.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False));maya.standalone.uninitialize()
if report['status']!='passed':raise SystemExit(1)
