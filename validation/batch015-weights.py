import sys,json,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features.skin_editing import *
from ubik_maya_tools.host.skin_weights import skin_data,write_weights
report=dict(status='running',passed=[],source_executed=False)
def equal(a,b):assert len(a)==len(b) and all(abs(x-y)<1e-9 for x,y in zip(a,b)),(a,b)
def scene():
    cmds.file(new=True,force=True);joints=[]
    for i in range(4):
        cmds.select(clear=True);joints.append(cmds.joint(name='bone'+str(i),position=(i,0,0)))
    mesh=cmds.polyPlane(name='mesh',sx=2,sy=2,ch=False)[0];shape=cmds.listRelatives(mesh,shapes=True,fullPath=True)[0]
    skin=cmds.skinCluster(joints,mesh,toSelectedBones=True,normalizeWeights=0,maximumInfluences=4)[0]
    joints=skin_data(skin,shape)[3];values=[.1,.2,.3,.4]*9;write_weights(skin,shape,values)
    cmds.select(mesh+'.vtx[0]');cmds.flushUndo();return mesh,shape,skin,joints
def values(skin,shape):return skin_data(skin,shape)[-1]
def fails(call,skin,shape):
    before=values(skin,shape)
    try:call()
    except (ValueError,RuntimeError):equal(before,values(skin,shape))
    else:raise AssertionError('Expected error')
try:
    m,s,k,j=scene();result=inspect_weights();assert len(result.weights)==1 and list(next(iter(result.weights.values()))['influences'].values())==[.1,.2,.3,.4]
    assert len(inspect_weights(nodes=[m]).weights)==9;assert len(inspect_weights(nodes=[m+'.vtx[0:2]']).weights)==3
    report['passed'].append('read-full-precision-selected-vertices-whole-mesh-and-range-expansion')
    before=values(k,s);set_weight(j[0],.123456789123);after=values(k,s);equal(after,[.123456789123,.2,.3,.4]+before[4:]);cmds.undo();equal(values(k,s),before);cmds.redo();equal(values(k,s),after)
    set_weight(j[0],1.,'subtract');set_weight(j[0],.05,'add');assert abs(values(k,s)[0]-.05)<1e-12;set_weight(j[0],1.,'add');assert values(k,s)[0]==1.;set_weight(j[0],.05,'subtract');assert values(k,s)[0]==.95
    report['passed'].append('raw-set-add-subtract-clamp-zero-start-untouched-vertices-undo-redo')
    m,s,k,j=scene();cmds.setAttr(j[0]+'.liw',True);set_weight(j[1],.4);normalize_weights();equal(values(k,s)[:4],[.1,.9*.4/1.1,.9*.3/1.1,.9*.4/1.1]);assert cmds.getAttr(j[0]+'.liw')
    fails(lambda:set_weight(j[0],.5),k,s);cmds.undo();equal(values(k,s)[:4],[.1,.4,.3,.4]);cmds.undo();equal(values(k,s)[:4],[.1,.2,.3,.4])
    report['passed'].append('locked-influence-retention-proportional-normalize-locked-set-reject-undo')
    m,s,k,j=scene();prune_weights(.21);equal(values(k,s)[:4],[0.,0.,3/7,4/7]);cmds.undo();equal(values(k,s)[:4],[.1,.2,.3,.4]);prune_weights(.2);assert values(k,s)[1]>0
    before=values(k,s);fails(lambda:prune_weights(1.),k,s);equal(values(k,s),before)
    report['passed'].append('prune-below-threshold-exact-threshold-preserved-normalized-result-allzero-reject')
    m,s,k,j=scene();swap_weights(j[0],j[3]);equal(values(k,s)[:4],[.4,.2,.3,.1]);cmds.undo();equal(values(k,s)[:4],[.1,.2,.3,.4]);fails(lambda:swap_weights(j[0],j[0]),k,s)
    report['passed'].append('two-influence-swap-normalization-undo-same-influence-reject')
    m,s,k,j=scene();set_weight(j[0],.123456789123);copy_vertex_weights();clip=_clipboard() if False else cmds.ls('ubikWeightClipboard')[0];assert cmds.nodeType(clip)=='network'
    cmds.select(m+'.vtx[1:3]');paste_vertex_weights();equal(values(k,s)[4:16],[.123456789123,.2,.3,.4]*3);cmds.undo();equal(values(k,s)[4:16],[.1,.2,.3,.4]*3);cmds.redo()
    cmds.select(m+'.vtx[4]');paste_vertex_weights(True);assert abs(sum(values(k,s)[16:20])-1)<1e-12
    report['passed'].append('scene-json-clipboard-full-precision-multiple-targets-raw-normalized-paste-undo-redo')
    target=cmds.polyPlane(name='target',sx=1,sy=1,ch=False)[0];ts=cmds.listRelatives(target,shapes=True,fullPath=True)[0];tk=cmds.skinCluster(list(reversed(j)),target,toSelectedBones=True,normalizeWeights=0)[0]
    cmds.rename(j[0],'renamedBone');cmds.select(target+'.vtx[0]');paste_vertex_weights();tj=skin_data(tk,ts)[3];row=values(tk,ts)[:4];mapping=dict(zip(tj,row));assert abs(mapping['|renamedBone']-.123456789123)<1e-12 and abs(mapping[j[3]]-.4)<1e-12
    cmds.skinCluster(tk,edit=True,removeInfluence=j[2]);fails(lambda:paste_vertex_weights(),tk,ts)
    report['passed'].append('cross-mesh-different-influence-order-renamed-uuid-matching-missing-nonzero-reject')
    m,s,k,j=scene();copy_vertex_weights();cmds.undo();assert not cmds.objExists('ubikWeightClipboard');cmds.redo();assert cmds.objExists('ubikWeightClipboard')
    cmds.select(m+'.vtx[1]');set_weight(j[0],.8);copy_vertex_weights();cmds.undo();cmds.select(m+'.vtx[2]');paste_vertex_weights();equal(values(k,s)[8:12],[.1,.2,.3,.4]);fails(lambda:copy_vertex_weights(nodes=[m]),k,s)
    report['passed'].append('clipboard-creation-replacement-native-undo-redo-single-source-validation')
    m,s,k,j=scene();result=check_influence_count(3,nodes=[m]);assert len(result.skipped)==9 and len(cmds.ls(cmds.sets(result.changed[0],q=True),flatten=True))==9;cmds.undo();assert not cmds.objExists(result.changed[0]);assert not check_influence_count(4,nodes=[m]).changed
    report['passed'].append('exact-positive-influence-count-own-selection-set-and-undo')
    m,s,k,j=scene();cmds.setAttr(k+'.weightList[8].weights[0]',lock=True);set_weight(j[0],.7);assert values(k,s)[0]==.7;cmds.undo();cmds.setAttr(k+'.weightList[0].weights[0]',lock=True);fails(lambda:set_weight(j[0],.7),k,s)
    report['passed'].append('unselected-locked-weight-row-allowed-selected-locked-plug-preflight-reject')
    m,s,k,j=scene();cmds.skinCluster(k,edit=True,removeInfluence=j[1]);remaining=skin_data(k,s)[3];set_weight(remaining[-1],.123);equal(values(k,s)[:3],[.1,.3,.123]);cmds.undo();equal(values(k,s)[:3],[.1,.3,.4])
    report['passed'].append('sparse-logical-influence-indices-physical-api-order-write-and-undo')
    m,s,k,j=scene();cmds.connectAttr(j[0]+'.message',k+'.paintTrans',force=True);before=values(k,s);set_weight(j[0],.77,nodes=[m+'.vtx[2]',m+'.vtx[5]']);cache=cmds.getAttr(k+'.paintWeights');equal(cache,[.77 if i in (2,5) else .1 for i in range(9)]);cmds.undo();equal(values(k,s),before);equal(cmds.getAttr(k+'.paintWeights'),[.1]*9)
    report['passed'].append('partial-component-full-paint-cache-retention-native-undo')
    m,s,k,j=scene();target=cmds.polyPlane(name='target',sx=1,sy=1,ch=False)[0];ts=cmds.listRelatives(target,shapes=True,fullPath=True)[0];tk=cmds.skinCluster(j,target,toSelectedBones=True,normalizeWeights=0)[0];before=values(k,s);tb=values(tk,ts)
    import ubik_maya_tools.features.skin_editing as module
    original=module.write_weights;calls=[0]
    def injected(*args,**kwargs):
        calls[0]+=1
        if calls[0]==2:raise RuntimeError('injected second write failure')
        return original(*args,**kwargs)
    module.write_weights=injected
    try:fails(lambda:set_weight(j[0],.7,nodes=[m+'.vtx[0]',target+'.vtx[0]']),k,s);equal(values(tk,ts),tb)
    finally:module.write_weights=original
    report['passed'].append('two-mesh-second-write-failure-atomic-scene-and-weight-rollback')
    m,s,k,j=scene();cmds.setAttr(k+'.normalizeWeights',2);cmds.setAttr(k+'.maintainMaxInfluences',True);set_weight(j[0],.6);equal(values(k,s)[:4],[.6,.2,.3,.4]);assert cmds.getAttr(k+'.normalizeWeights')==2 and cmds.getAttr(k+'.maintainMaxInfluences')
    for value in (float('nan'),-1,2):fails(lambda:set_weight(j[0],value),k,s)
    fails(lambda:set_weight(j[0],.2,nodes=[m+'.e[0]']),k,s);instance=cmds.instance(m)[0];fails(lambda:set_weight(j[0],.2,nodes=[instance+'.vtx[0]']),k,s)
    report['passed'].append('post-normalize-max-influence-settings-preserved-invalid-value-edge-and-instance-reject')
    m,s,k,j=scene();cmds.setAttr(k+'.normalizeWeights',1);base=cmds.xform(m+'.vtx[0]',q=True,ws=True,t=True);cmds.setAttr(j[0]+'.translateY',10);before=cmds.xform(m+'.vtx[0]',q=True,ws=True,t=True);untouched=cmds.xform(m+'.vtx[1]',q=True,ws=True,t=True)
    set_weight(j[0],.6);after=cmds.xform(m+'.vtx[0]',q=True,ws=True,t=True);assert abs(after[1]-before[1])>1.;equal(cmds.xform(m+'.vtx[1]',q=True,ws=True,t=True),untouched);cmds.undo();equal(cmds.xform(m+'.vtx[0]',q=True,ws=True,t=True),before);cmds.redo();equal(cmds.xform(m+'.vtx[0]',q=True,ws=True,t=True),after)
    report['passed'].append('actual-skinned-mesh-deformation-selected-vertex-only-and-native-undo-redo')
    m,s,k,j=scene();other=cmds.createNode('network');cmds.addAttr(other,ln='weight',at='double');cmds.setAttr(other+'.weight',.1);cmds.connectAttr(other+'.weight',k+'.weightList[0].weights[0]');fails(lambda:set_weight(j[0],.6),k,s);cmds.disconnectAttr(other+'.weight',k+'.weightList[0].weights[0]');cmds.lockNode(k,lock=True);fails(lambda:normalize_weights(),k,s);cmds.lockNode(k,lock=False)
    report['passed'].append('connected-weight-input-and-locked-skin-node-preflight-no-change')
    m,s,k,j=scene();copy_vertex_weights();clip=cmds.ls('ubikWeightClipboard')[0];cmds.setAttr(clip+'.data',lock=True);fails(lambda:copy_vertex_weights(),k,s);cmds.setAttr(clip+'.data',lock=False);cmds.setAttr(j[0]+'.liw',True);cmds.select(m+'.vtx[1]');cmds.skinPercent(k,m+'.vtx[1]',transformValue=[(j[0],.8)],normalize=False);fails(lambda:paste_vertex_weights(),k,s)
    path=ROOT/'local/weight-clipboard.ma';cmds.file(rename=str(path));cmds.file(save=True,type='mayaAscii',force=True);cmds.file(new=True,force=True);cmds.file(str(path),open=True,force=True);assert cmds.objExists(clip) and json.loads(cmds.getAttr(clip+'.data'))['version']==1
    report['passed'].append('locked-clipboard-locked-target-reject-json-clipboard-scene-save-and-reopen')
    import shutil
    reference_path=ROOT/'local/weight-reference.ma';shutil.copyfile(path,reference_path)
    reference=cmds.file(str(reference_path),reference=True,namespace='referenceWeights');referenced=cmds.ls('referenceWeights:mesh',long=True)[0];fails(lambda:normalize_weights(nodes=[referenced+'.vtx[0]']),k,s)
    report['passed'].append('referenced-skinned-mesh-reject-before-write')
    report['status']='passed'
except Exception:report.update(status='failed',error=traceback.format_exc())
(ROOT/'reports/validation/batch015-weights.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report));maya.standalone.uninitialize()

