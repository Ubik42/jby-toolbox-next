import sys,json,traceback,random
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features.weight_files import *
from ubik_maya_tools.features.weight_selection import *
from ubik_maya_tools.features.skin_editing import set_weight
from ubik_maya_tools.host.skin_weights import skin_data,write_weights
report=dict(status='running',passed=[],legacy_executed=False)
folder=ROOT/'local/weight-files';folder.mkdir(exist_ok=True)
def equal(a,b):assert len(a)==len(b) and all(abs(x-y)<1e-9 for x,y in zip(a,b)),(a,b)
def scene(sx=2):
    cmds.file(new=True,force=True);j=[]
    for i in range(4):cmds.select(clear=True);j.append(cmds.joint(name='bone'+str(i),position=(i,0,0)))
    m=cmds.polyPlane(name='mesh',sx=sx,sy=sx,ch=False)[0];s=cmds.listRelatives(m,shapes=True,fullPath=True)[0];k=cmds.skinCluster(j,m,toSelectedBones=True,normalizeWeights=0)[0];j=skin_data(k,s)[3];write_weights(k,s,[.123456789123,.2,.3,.4]*((sx+1)**2));cmds.select(m+'.vtx[0]');cmds.flushUndo();return m,s,k,j
def values(k,s):return skin_data(k,s)[-1]
def fails(call,k,s):
    before=values(k,s)
    try:call()
    except (ValueError,RuntimeError,FileNotFoundError,FileExistsError,json.JSONDecodeError):equal(before,values(k,s))
    else:raise AssertionError('Expected error')
def selected():return set(cmds.ls(selection=True,long=True,flatten=True) or [])
try:
    rng=random.Random(719);points=[tuple(rng.uniform(-5,5) for _ in range(3)) for i in range(300)];search=NearestPoints(points)
    for i in range(100):
        p=tuple(rng.uniform(-5,5) for _ in range(3));expected=min(range(len(points)),key=lambda i:(sum((a-b)**2 for a,b in zip(p,points[i])),i));assert search.nearest(p)[0]==expected
    assert NearestPoints([(-1,0,0),(1,0,0),(-1,0,0)]).nearest((0,0,0))[0]==0
    report['passed'].append('balanced-nearest-search-bruteforce300-points100-queries-stable-ties')
    m,s,k,j=scene();p=folder/'精确顶点权重.json';export_weights(str(p),True,nodes=[m+'.vtx[0:2]']);data=read_weight_file(p);assert len(data['meshes'][0]['rows'])==3 and data['meshes'][0]['rows'][0]['weights'][0]==.123456789123;assert len(inspect_weight_file(p).weights)==3;before=p.read_bytes();fails(lambda:export_weights(p),k,s);assert p.read_bytes()==before and not list(folder.glob('.ubik_weights_*.tmp'))
    report['passed'].append('utf8-json-partial-vertex-export-full-precision-file-inspection-no-overwrite-no-temp-leak')
    set_weight(j[0],.8,nodes=[m]);old=values(k,s);result=import_weights(p,nodes=[m]);equal(values(k,s)[:12],[.123456789123,.2,.3,.4]*3);equal(values(k,s)[12:],old[12:]);assert len(result.changed)==3 and len(result.skipped)==6;cmds.undo();equal(values(k,s),old);cmds.redo();equal(values(k,s)[:12],[.123456789123,.2,.3,.4]*3)
    report['passed'].append('vertex-index-import-partial-file-missing-row-skip-untouched-vertices-undo-redo')
    target=cmds.polyPlane(name='target',sx=1,sy=1,ch=False)[0];ts=cmds.listRelatives(target,shapes=True,fullPath=True)[0];tk=cmds.skinCluster(list(reversed(j)),target,toSelectedBones=True,normalizeWeights=0)[0];cmds.rename(j[0],'renamedBone');import_weights(p,nodes=[target+'.vtx[0]']);tj=skin_data(tk,ts)[3];assert abs(dict(zip(tj,values(tk,ts)[:4]))['|renamedBone']-.123456789123)<1e-12
    report['passed'].append('different-mesh-influence-order-and-renamed-uuid-file-import')
    m,s,k,j=scene();p=folder/'多模型.json';export_weights(p,True,nodes=[m]);target=cmds.polyPlane(name='target',sx=1,sy=1,ch=False)[0];tk=cmds.skinCluster(j,target,toSelectedBones=True,normalizeWeights=0)[0];export_weights(p,True,nodes=[m,target]);assert len(read_weight_file(p)['meshes'])==2;assert len(inspect_weight_file(p).weights)==13;result=import_weights(p,mesh_index=1,nodes=[m]);assert len(result.changed)==4 and len(result.skipped)==5;fails(lambda:import_weights(p,mesh_index=2,nodes=[m]),k,s)
    report['passed'].append('multi-mesh-file-record-index-selection-and-out-of-range-preflight')
    m,s,k,j=scene();p=folder/'namespace.json';export_weights(p,True,nodes=[m+'.vtx[0]']);data=read_weight_file(p)
    for e in data['meshes'][0]['influences']:e['uuid']='external-'+e['uuid'];e['path']='|old:root|old:'+e['path'].rsplit('|',1)[-1]
    p.write_text(json.dumps(data),encoding='utf-8');fails(lambda:import_weights(p,nodes=[m]),k,s);result=import_weights(p,matching='name',nodes=[m+'.vtx[1]']);assert not result.changed
    import_weights(p,matching='name',normalized=True,nodes=[m+'.vtx[0]']);assert abs(sum(values(k,s)[:4])-1)<1e-12
    report['passed'].append('cross-scene-full-path-and-unique-leaf-name-matching-normalize-option')
    m,s,k,j=scene();p=folder/'invalid.json';export_weights(p,True,nodes=[m+'.vtx[0]']);valid=read_weight_file(p)
    for invalid in ('duplicate','nan','negative','columns','version'):
        data=json.loads(json.dumps(valid))
        if invalid=='duplicate':data['meshes'][0]['rows'].append(data['meshes'][0]['rows'][0])
        elif invalid=='nan':data['meshes'][0]['rows'][0]['weights'][0]=float('nan')
        elif invalid=='negative':data['meshes'][0]['rows'][0]['weights'][0]=-.1
        elif invalid=='columns':data['meshes'][0]['rows'][0]['weights'].pop()
        else:data['version']=2
        p.write_text(json.dumps(data),encoding='utf-8');fails(lambda:import_weights(p,nodes=[m]),k,s)
    p.write_bytes(b'\x80\x02pickle-is-not-json');before=values(k,s)
    try:import_weights(p,nodes=[m])
    except (UnicodeError,ValueError):equal(values(k,s),before)
    else:raise AssertionError('Legacy pickle must not execute')
    report['passed'].append('duplicate-row-invalid-number-negative-column-version-and-pickle-rejected-before-write')
    m,s,k,j=scene();p=folder/'locked.json';export_weights(p,True,nodes=[m+'.vtx[0]']);set_weight(j[0],.8);cmds.setAttr(j[0]+'.liw',True);fails(lambda:import_weights(p),k,s)
    report['passed'].append('file-import-locked-influence-preflight-preserves-all-weights')
    m,s,k,j=scene();cmds.select(m+'.vtx[0]',m+'.vtx[8]');hold_weight_sources();node=cmds.ls('ubikHeldWeightSources')[0];cmds.undo();assert not cmds.objExists(node);cmds.redo();assert cmds.objExists(node);clear_weight_sources();assert not cmds.objExists(node);cmds.undo();assert cmds.objExists(node)
    report['passed'].append('held-source-create-clear-native-undo-redo')
    set_weight(j[0],.9,nodes=[m+'.vtx[8]']);target=cmds.polyPlane(name='target',sx=2,sy=2,ch=False)[0];ts=cmds.listRelatives(target,shapes=True,fullPath=True)[0];tk=cmds.skinCluster(j,target,toSelectedBones=True,normalizeWeights=0)[0];old=values(tk,ts);copy_nearest_weights(nodes=[target+'.vtx[8]']);equal(values(tk,ts)[32:36],[.9,.2,.3,.4]);equal(values(tk,ts)[:32],old[:32]);cmds.undo();equal(values(tk,ts),old)
    cmds.xform(m,t=(100,0,0));copy_nearest_weights(nodes=[target+'.vtx[8]']);equal(values(tk,ts)[32:36],[.9,.2,.3,.4])
    report['passed'].append('nearest-copy-frozen-source-object-position-live-source-weight-partial-target-and-undo')
    result=copy_nearest_weights(max_distance=.00001,nodes=[target+'.vtx[4]']);assert len(result.skipped)==1 and not result.changed;cmds.rename(m,'renamedSource');copy_nearest_weights(nodes=[target+'.vtx[8]']);cmds.delete('renamedSource');fails(lambda:copy_nearest_weights(nodes=[target+'.vtx[0]']),tk,ts)
    report['passed'].append('nearest-distance-limit-source-rename-uuid-and-source-deletion-preflight')
    m,s,k,j=scene();hold_weight_sources();path=folder/'sources.ma';cmds.file(rename=str(path));cmds.file(save=True,type='mayaAscii',force=True);cmds.file(new=True,force=True);cmds.file(str(path),open=True,force=True);cmds.select(m+'.vtx[1]');copy_nearest_weights();equal(values(k,s)[4:8],[.123456789123,.2,.3,.4])
    report['passed'].append('held-source-scene-save-and-reopen-live-copy')
    m,s,k,j=scene(6);cmds.select(m+'.vtx[24]');before=selected();select_weight_vertices('grow');grown=selected();assert len(grown)>1;cmds.undo();assert selected()==before;cmds.redo();assert selected()==grown;select_weight_vertices('shrink');assert selected()==before
    report['passed'].append('native-grow-shrink-selection-and-undo-redo')
    cmds.select(m+'.vtx[24]');select_weight_vertices('wave');first=selected();assert first and not first&before;select_weight_vertices('wave');second=selected();assert second and not second&(first|before);cmds.undo();assert selected()==first;cmds.redo();assert selected()==second;select_weight_vertices('reset_wave');assert not cmds.objExists('ubikWeightWave');cmds.undo();assert cmds.objExists('ubikWeightWave')
    report['passed'].append('wave-outward-rings-no-revisit-scene-history-reset-and-undo-redo')
    cmds.select(m+'.vtx[0]');select_weight_vertices('element');assert len(selected())==49
    m,s,k,j=scene(1);cmds.select(m+'.vtx[0:3]');select_weight_vertices('ring');assert len(selected())==4
    report['passed'].append('complete-connected-element-and-native-contained-contiguous-edge-vertex-selection')
    m,s,k,j=scene();write_weights(k,s,[.5,.5,0.,0.]*9);cmds.select(m+'.vtx[0]');before=selected();select_skin_influences(True);assert selected()==set(j[:2]);cmds.undo();assert selected()==before;select_skin_influences(False);assert selected()==set(j)
    report['passed'].append('registered-and-selected-positive-influence-selection-native-undo')
    m,s,k,j=scene();cmds.xform(m,t=(10,0,0));hold_weight_sources(space='world',nodes=[m+'.vtx[0]',m+'.vtx[8]']);set_weight(j[0],.9,nodes=[m+'.vtx[8]']);target=cmds.polyPlane(name='target',sx=2,sy=2,ch=False)[0];ts=cmds.listRelatives(target,shapes=True,fullPath=True)[0];tk=cmds.skinCluster(j,target,toSelectedBones=True,normalizeWeights=0)[0];cmds.xform(target,t=(10,0,0));old=values(tk,ts);copy_nearest_weights(keep_sources=False,nodes=[target+'.vtx[8]']);equal(values(tk,ts)[32:36],[.9,.2,.3,.4]);assert not cmds.objExists('ubikHeldWeightSources');cmds.undo();equal(values(tk,ts),old);assert cmds.objExists('ubikHeldWeightSources');cmds.redo();assert not cmds.objExists('ubikHeldWeightSources')
    report['passed'].append('world-space-transformed-source-target-and-clear-after-copy-single-undo-redo')
    m,s,k,j=scene();p=folder/'failure.json';export_weights(p,True,nodes=[m+'.vtx[0]']);set_weight(j[0],.8);target=cmds.polyPlane(name='target',sx=1,sy=1,ch=False)[0];ts=cmds.listRelatives(target,shapes=True,fullPath=True)[0];tk=cmds.skinCluster(j,target,toSelectedBones=True,normalizeWeights=0)[0];old=values(tk,ts)
    import ubik_maya_tools.features.skin_editing as editing
    original=editing.write_weights;calls=[0]
    def injected(*args,**kwargs):
        calls[0]+=1
        if calls[0]==2:raise RuntimeError('Injected second mesh write failure')
        return original(*args,**kwargs)
    editing.write_weights=injected
    try:fails(lambda:import_weights(p,nodes=[m+'.vtx[0]',target+'.vtx[0]']),k,s);equal(values(tk,ts),old)
    finally:editing.write_weights=original
    report['passed'].append('file-two-mesh-second-write-failure-atomic-rollback')
    m,s,k,j=scene();hold_weight_sources();target=cmds.polyPlane(name='target',sx=1,sy=1,ch=False)[0];ts=cmds.listRelatives(target,shapes=True,fullPath=True)[0];tk=cmds.skinCluster(j,target,toSelectedBones=True,normalizeWeights=0)[0];old=values(tk,ts);cmds.setAttr(j[0]+'.liw',True);fails(lambda:copy_nearest_weights(keep_sources=False,nodes=[target+'.vtx[0]']),tk,ts);assert cmds.objExists('ubikHeldWeightSources')
    report['passed'].append('nearest-locked-target-reject-preserves-source-record-and-weights')
    report['status']='passed'
except Exception:report.update(status='failed',error=traceback.format_exc())
(ROOT/'reports/validation/batch015-files.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report));maya.standalone.uninitialize()
