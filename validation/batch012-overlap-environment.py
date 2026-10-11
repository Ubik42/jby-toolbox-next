import sys,json,traceback,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from unittest.mock import patch
from ubik_maya_tools.features import overlap
report={'status':'running','passed':[]}
def chain(prefix='control'):
    out=[]
    for i in range(3):
        node=cmds.circle(name=prefix+str(i),normal=(1,0,0),constructionHistory=False)[0]
        if out:node=cmds.parent(node,out[-1],relative=True)[0]
        cmds.setAttr(node+'.translateX',0 if i==0 else 3);out.append(cmds.ls(node,long=True)[0])
    for time,value in [(-5,12),(1,0),(5,40),(10,-25),(15,30),(20,0),(30,17)]:cmds.setKeyframe(out[0],attribute='rotateZ',time=(time,),value=value)
    return out
def reject(kwargs,exception=ValueError):
    before=set(cmds.ls(uuid=True));selection=cmds.ls(sl=True,long=True);time=cmds.currentTime(q=True)
    try:overlap.bake_overlap(**kwargs)
    except exception:pass
    else:raise AssertionError('invalid accepted')
    assert set(cmds.ls(uuid=True))==before;assert cmds.ls(sl=True,long=True)==selection;assert cmds.currentTime(q=True)==time
try:
    cmds.file(new=True,force=True);controls=chain();driver=cmds.spaceLocator()[0];cmds.setKeyframe(driver,attribute='rotateZ',time=(1,),value=0);cmds.setKeyframe(driver,attribute='rotateZ',time=(20,),value=30)
    constraint=cmds.orientConstraint(driver,controls[1],maintainOffset=True)[0];before_curve=cmds.listConnections(driver+'.rotateZ',type='animCurve')[0];keys=cmds.keyframe(before_curve,q=True,valueChange=True)
    result=overlap.bake_overlap(nodes=controls,start_frame=1,end_frame=20,skip_first=True)
    assert cmds.objExists(constraint) and cmds.keyframe(before_curve,q=True,valueChange=True)==keys,(cmds.objExists(constraint),cmds.keyframe(before_curve,q=True,valueChange=True),keys);assert result.layers
    assert abs(cmds.getAttr(controls[0]+'.rotateZ',time=-5)-12)<1e-5;assert abs(cmds.getAttr(controls[0]+'.rotateZ',time=30)-17)<1e-5
    assert max(abs(cmds.getAttr(controls[1]+'.rotateZ',time=t)-cmds.getAttr(driver+'.rotateZ',time=t)) for t in range(1,21))>1
    report['passed'].append('existing-rig-constraint-and-driver-animation-preserved-automatic-override-layer-real-motion')
    cmds.file(new=True,force=True);controls=chain();cmds.select(controls);layer=cmds.animLayer('originalLayer',addSelectedObjects=True);cmds.setAttr(layer+'.mute',True);cmds.setAttr(layer+'.selected',True)
    before=set(cmds.ls(uuid=True));outside_times=(-5,0,20.25,23,30);original=[cmds.getAttr(controls[0]+'.rotateZ',time=t) for t in outside_times];result=overlap.bake_overlap(nodes=controls,start_frame=1,end_frame=20,on_layer=True)
    assert cmds.getAttr(layer+'.mute') and cmds.getAttr(layer+'.selected');assert result.layers
    assert [cmds.getAttr(controls[0]+'.rotateZ',time=t) for t in outside_times]==original
    cmds.undo();assert set(cmds.ls(uuid=True))==before
    report['passed'].append('existing-animation-layer-settings-outside-range-original-motion-and-full-undo')
    cmds.file(new=True,force=True);controls=chain();cmds.namespace(add='hero');controls=[cmds.rename(n,':hero:'+n.rsplit('|',1)[-1]) for n in reversed(controls)]
    controls=cmds.ls(':hero:control0',dag=True,type='transform',long=True);controls=sorted(controls,key=lambda n:n.count('|'))
    cmds.setAttr(controls[-1]+'.rotateX',lock=True);cmds.setAttr(controls[-1]+'.rotateZ',lock=True);locked=cmds.getAttr(controls[-1]+'.rotateZ',time=10)
    result=overlap.bake_overlap(nodes=[controls[0]],hierarchy=True,start_frame=1,end_frame=20,prefix='hero:overlap')
    assert len(result.changed)==3 and cmds.getAttr(controls[-1]+'.rotateZ',time=10)==locked
    report['passed'].append('hierarchy-expansion-namespace-and-individual-locked-axis-preservation')
    cmds.file(new=True,force=True);controls=chain();extra=cmds.circle(name='branch',constructionHistory=False)[0];extra=cmds.parent(extra,controls[0],relative=True)[0];cmds.setAttr(extra+'.translate',3,0,3)
    result=overlap.bake_overlap(nodes=[controls[0]],hierarchy=True,start_frame=1,end_frame=20,skip_first=True)
    assert len(result.changed)==3
    report['passed'].append('branched-control-hierarchy-shared-root-and-all-leaf-chains')
    cmds.file(new=True,force=True);controls=chain();cmds.select(controls);cmds.currentTime(8);reject(dict(nodes=[controls[0]]));reject(dict(nodes=controls,amplitude=0));reject(dict(nodes=controls,start_frame=4,end_frame=4));reject(dict(nodes=controls,softness=-1))
    original=overlap._bake;calls=[0]
    def fail(*args,**kwargs):
        calls[0]+=1
        if calls[0]==3:raise RuntimeError('injected partial animation bake failure')
        return original(*args,**kwargs)
    with patch.object(overlap,'_bake',side_effect=fail):reject(dict(nodes=controls,start_frame=1,end_frame=20),RuntimeError)
    report['passed'].append('invalid-options-and-mid-bake-failure-restores-node-UUIDs-time-selection')
    cmds.file(new=True,force=True);controls=chain();cmds.cutKey(controls[0],clear=True)
    for time,value in [(101,0),(106,40),(111,-20),(116,30),(120,0)]:cmds.setKeyframe(controls[0],attribute='rotateZ',time=(time,),value=value)
    before=[cmds.getAttr(n+'.rotateZ',time=t) for n in controls for t in range(101,121)]
    result=overlap.bake_overlap(nodes=controls,start_frame=101,end_frame=120,cycle=True,on_layer=True,wind=True,seed=19)
    first=[cmds.getAttr(n+'.rotateZ',time=t) for n in controls for t in range(101,121)]
    assert max(abs(a-b) for a,b in zip(first,before))>1
    for n in controls:assert abs(cmds.getAttr(n+'.rotateZ',time=101)-cmds.getAttr(n+'.rotateZ',time=120))<1e-4
    cmds.undo();overlap.bake_overlap(nodes=controls,start_frame=101,end_frame=120,cycle=True,on_layer=True,wind=True,seed=19)
    assert max(abs(a-cmds.getAttr(n+'.rotateZ',time=t)) for a,(n,t) in zip(first,[(n,t) for n in controls for t in range(101,121)]))<1e-5
    report['passed'].append('non-default-frame-range-cyclic-wind-layer-endpoints-and-repeatable-seed-values')
    cmds.file(new=True,force=True);controls=chain()
    outside=[-4.,-2.,0.,20.25,21.,23.,27.,29.]
    before={n:[cmds.getAttr(n+'.rotateZ',time=t) for t in outside] for n in controls}
    overlap.bake_overlap(nodes=controls,start_frame=1,end_frame=20)
    for n in controls:assert max(abs(a-cmds.getAttr(n+'.rotateZ',time=t)) for a,t in zip(before[n],outside))<1e-4,(n,before[n],[cmds.getAttr(n+'.rotateZ',time=t) for t in outside])
    report['passed'].append('base-animation-outside-frame-and-subframe-curve-values-preserved')
    report['status']='passed'
except Exception:report['status']='failed';report['error']=traceback.format_exc()
(ROOT/'reports/validation/batch012-overlap-environment.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False));maya.standalone.uninitialize()
if report['status']!='passed':raise SystemExit(1)
