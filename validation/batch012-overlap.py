"""Baked overlap motion, wind, channel scope and native Undo."""
import sys,json,math,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features.overlap import bake_overlap,cleanup_overlap
report={'status':'running','passed':[]}
def chain():
    controls=[]
    for i in range(3):
        node=cmds.circle(name='control'+str(i),normal=(1,0,0),constructionHistory=False)[0]
        if controls:node=cmds.parent(node,controls[-1],relative=True)[0]
        cmds.setAttr(node+'.translateX',0 if i==0 else 3);controls.append(cmds.ls(node,long=True)[0])
    for time,value in [(1,0),(5,40),(10,-25),(15,30),(20,0)]:cmds.setKeyframe(controls[0],attribute='rotateZ',time=(time,),value=value)
    return controls
def values(nodes,start=1,end=20):return [[cmds.getAttr(n+'.rotateZ',time=t) for t in range(start,end+1)] for n in nodes]
def near(a,b,tol=1e-4):assert max(abs(x-y) for x,y in zip(a,b))<tol,(a,b)
try:
    cmds.file(new=True,force=True);controls=chain();old=values(controls);before=set(cmds.ls(uuid=True));cmds.currentTime(7);cmds.select(controls)
    result=bake_overlap(softness=0,start_frame=1,end_frame=20,selection_set=False,nodes=controls)
    assert result.changed==controls;assert cmds.currentTime(q=True)==7;assert cmds.ls(sl=True,long=True)==controls
    for a,b in zip(values(controls),old):near(a,b,1e-3)
    cmds.undo();assert set(cmds.ls(uuid=True))==before
    for a,b in zip(values(controls),old):near(a,b)
    cmds.redo();report['passed'].append('zero-delay-preserves-source-pose-time-selection-and-full-undo-redo')
    cmds.file(new=True,force=True);controls=chain();old=values(controls);cmds.setKeyframe(controls[-1],attribute='rotateZ',time=(-5,),value=12);cmds.setKeyframe(controls[-1],attribute='rotateZ',time=(30,),value=17)
    result=bake_overlap(softness=3,skip_first=True,start_frame=1,end_frame=20,nodes=controls)
    near(values(controls)[0],old[0]);assert max(abs(a-b) for a,b in zip(values(controls)[1],old[1]))>1
    assert abs(cmds.getAttr(controls[-1]+'.rotateZ',time=-5)-12)<1e-5;assert abs(cmds.getAttr(controls[-1]+'.rotateZ',time=30)-17)<1e-5
    assert len(result.selection_sets)==1;assert not cmds.ls('*_debug',type='transform')
    report['passed'].append('nonzero-delay-secondary-motion-first-control-skip-outside-keys-and-clean-output')
    cmds.file(new=True,force=True);controls=chain()
    for t,v in [(1,0),(10,3),(20,0)]:cmds.setKeyframe(controls[0],attribute='translateY',time=(t,),value=v)
    original=[cmds.getAttr(controls[0]+'.translateY',time=t) for t in range(1,21)]
    result=bake_overlap(translate=True,start_frame=1,end_frame=20,nodes=controls,keep_debug=True)
    assert max(abs(cmds.getAttr(controls[0]+'.translateY',time=t)-v) for t,v in zip(range(1,21),original))>.1
    assert len(result.debug_roots)==1;before=values(controls);cleanup_overlap(nodes=result.metadata)
    assert not cmds.objExists(result.metadata[0]);assert not cmds.objExists(result.debug_roots[0])
    for a,b in zip(values(controls),before):near(a,b)
    cmds.undo();assert cmds.objExists(result.debug_roots[0]);report['passed'].append('optional-translation-debug-retention-exact-owned-cleanup-preserves-baked-motion-and-undo')
    cmds.file(new=True,force=True);controls=chain();cmds.cutKey(controls[0],attribute='rotateZ',clear=True);cmds.setAttr(controls[0]+'.rotateZ',0)
    result=bake_overlap(wind=True,seed=12,start_frame=1,end_frame=40,nodes=controls,on_layer=True)
    assert result.layers;assert max(values(controls,1,40)[0])-min(values(controls,1,40)[0])>1
    assert not cmds.cycleCheck(all=True,list=True)
    report['passed'].append('deterministic-wind-actual-static-chain-motion-override-animation-layer-and-no-cycle')
    scene=ROOT/'local/maya2025-validation/overlap.ma';cmds.file(rename=str(scene));cmds.file(save=True,type='mayaAscii',force=True);before=values(controls,1,40);cmds.file(new=True,force=True);cmds.file(str(scene),open=True,force=True)
    for a,b in zip(values(controls,1,40),before):near(a,b)
    report['passed'].append('baked-wind-layer-scene-reopen-preserves-all-sampled-values')
    cmds.file(new=True,force=True);controls=chain();result=bake_overlap(cycle=True,start_frame=1,end_frame=20,nodes=controls)
    for node in controls:
        for attr in ('rotateX','rotateY','rotateZ'):assert abs(cmds.getAttr(node+'.'+attr,time=1)-cmds.getAttr(node+'.'+attr,time=20))<1e-4
    report['passed'].append('cyclic-source-three-cycle-warmup-and-matching-baked-endpoints')
    report['status']='passed'
except Exception:report['status']='failed';report['error']=traceback.format_exc()
(ROOT/'reports/validation/batch012-overlap.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False));maya.standalone.uninitialize()
if report['status']!='passed':raise SystemExit(1)
