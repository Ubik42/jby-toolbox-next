import sys,json,traceback,random
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.host.skin_weights import skin_data,write_weights
from ubik_maya_tools.features.skin_rebinding import hold_rebind_joints,rebind_selected_weights,clear_rebind_joints,TAG
from ubik_maya_tools.features.weight_selection import _node
report=dict(status='running',passed=[],legacy_executed=False)
def equal(a,b,tol=1e-8):assert len(a)==len(b) and all(abs(x-y)<tol for x,y in zip(a,b)),max(abs(x-y) for x,y in zip(a,b)) if a and len(a)==len(b) else (a,b)
def ids():return set(cmds.ls(long=True,uuid=True))
def read(k,s):
 fn,path,comp,j,weights=skin_data(k,s);return j,weights,list(fn.getBlendWeights(path,comp))
def scene(missing=False):
 cmds.file(new=True,force=True);cmds.select(clear=True);root=cmds.joint(n='root',p=(-2,0,0));a=cmds.joint(n='boneA',p=(0,0,0));b=cmds.joint(n='boneB',p=(2,0,0));cmds.select(root);c=cmds.joint(n='boneC',p=(-1,2,0));cmds.select(b);end=cmds.joint(n='end',p=(2,1.5,0));j=cmds.ls([root,a,b,c,end],long=True);m=cmds.polyPlane(n='body',sx=4,sy=4,w=5,h=5,ch=False)[0];s=cmds.listRelatives(m,s=True,f=True)[0];k=cmds.skinCluster(j[:3] if missing else j,m,tsb=True,nw=0,sm=2,mi=4,omi=False)[0];ordered=skin_data(k,s)[3];rng=random.Random(573);weights=[]
 for v in range(25):
  row=[rng.random() for n in ordered];total=sum(row);weights.extend(a/total for a in row)
 write_weights(k,s,weights,blend_weights=[v%7/6 for v in range(25)]);cmds.select(m+'.vtx[6]',m+'.vtx[7]',m+'.vtx[12]');cmds.flushUndo();return m,s,k,j

def native(m,s,k,j,vertices,maximum=4,add=False):
 before=read(k,s);selection=cmds.ls(sl=True,long=True,flatten=True);cmds.undoInfo(openChunk=True,chunkName='referenceRebind')
 try:
  copy=cmds.duplicate(m,n='referenceCopy')[0];shape=cmds.listRelatives(copy,s=True,f=True)[0];source=cmds.skinCluster(j,copy,tsb=True,mi=maximum,nw=1,omi=True)[0];bound,weights,_=read(source,shape);count=len(bound)
  if add:
   for joint in j:
    if joint not in read(k,s)[0]:cmds.skinCluster(k,e=True,addInfluence=joint,weight=0,lockWeights=False)
  for v in vertices:cmds.skinPercent(k,s+f'.vtx[{v}]',transformValue=list(zip(bound,weights[v*count:(v+1)*count])),zeroRemainingInfluences=True)
  result=read(k,s)
 finally:cmds.undoInfo(closeChunk=True)
 cmds.undo();equal(read(k,s)[1],before[1]);cmds.select(selection);return result

def parity(actual,expected):
 ai,aw,ab=actual;ei,ew,eb=expected;count=len(aw)//len(ai)
 for v in range(count):
  try:equal([aw[v*len(ai)+ai.index(j)] for j in ei],ew[v*len(ei):(v+1)*len(ei)])
  except AssertionError:raise AssertionError((v,ai,aw[v*len(ai):(v+1)*len(ai)],ei,ew[v*len(ei):(v+1)*len(ei)]))
 equal(ab,eb)
def stable(k,s,j):return dict(nodes=ids(),weights=read(k,s),time=cmds.currentTime(q=True),selection=cmds.ls(sl=True,long=True,flatten=True),namespace=cmds.namespaceInfo(currentNamespace=True,absoluteName=True),namespaces=set(cmds.namespaceInfo(':',listOnlyNamespaces=True,recurse=True) or []),matrices=[cmds.xform(n,q=True,ws=True,m=True) for n in j],locks=[cmds.getAttr(n+'.liw') if cmds.objExists(n+'.liw') else None for n in j],settings=[cmds.getAttr(k+'.'+a) for a in ('skinningMethod','normalizeWeights','maxInfluences','maintainMaxInfluences')])
def retained(before,k,s,j,allow_nodes=False):
 after=stable(k,s,j)
 for key in before:
  if key=='weights' or (allow_nodes and key=='nodes'):continue
  if allow_nodes and key=='locks':
   assert all(a==b if a is not None else b in (None,False) for a,b in zip(before[key],after[key]));continue
  assert before[key]==after[key],(key,before[key],after[key])
def fails(call,k,s,j):
 before=stable(k,s,j)
 try:call()
 except (ValueError,RuntimeError):parity(read(k,s),before['weights']);retained(before,k,s,j);assert cmds.undoInfo(q=True,state=True)
 else:raise AssertionError('Expected failure')
try:
 m,s,k,j=scene();native_result=native(m,s,k,j,[6,7,12]);before=stable(k,s,j);rebind_selected_weights(joints=j,keep_joints=False);parity(read(k,s),native_result);retained(before,k,s,j);after=read(k,s);cmds.undo();parity(read(k,s),before['weights']);cmds.redo();parity(read(k,s),after);retained(before,k,s,j)
 report['passed'].append('partial-native-auto-bind-and-destination-skinpercent-parity-unselected-blend-settings-pose-undo-redo')
 m,s,k,j=scene();cmds.select(j);hold_rebind_joints();record=_node(TAG);data=cmds.getAttr(record+'.data');cmds.undo();assert not _node(TAG);cmds.redo();assert cmds.getAttr(_node(TAG)+'.data')==data;cmds.select(m+'.vtx[6]');before=read(k,s);rebind_selected_weights();assert _node(TAG);cmds.undo();parity(read(k,s),before);clear_rebind_joints();assert not _node(TAG);cmds.undo();assert _node(TAG)
 report['passed'].append('scene-owned-joint-record-create-undo-redo-default-hold-and-clear-undo')
 m,s,k,j=scene();hold_rebind_joints(j);cmds.select(m+'.vtx[6]');before=read(k,s);rebind_selected_weights(keep_joints=False);assert not _node(TAG);cmds.undo();assert _node(TAG);parity(read(k,s),before);cmds.redo();assert not _node(TAG)
 report['passed'].append('source-clear-record-option-and-weight-write-single-undo-redo')
 for normalize in (0,1,2):
  for maintain in (False,True):
   m,s,k,j=scene();cmds.setAttr(k+'.normalizeWeights',normalize);cmds.setAttr(k+'.maintainMaxInfluences',maintain);cmds.setAttr(k+'.maxInfluences',2);expected=native(m,s,k,j,[6,7,12]);before=stable(k,s,j);rebind_selected_weights(joints=j,keep_joints=False);parity(read(k,s),expected);retained(before,k,s,j)
 report['passed'].append('three-destination-normalize-modes-and-maintain-maximum-influences-native-parity')
 for maximum in (1,2,4,6):
  m,s,k,j=scene();report['current_maximum']=maximum;expected=native(m,s,k,list(reversed(j)),list(range(25)),maximum);cmds.select(m);before=stable(k,s,j);rebind_selected_weights(joints=list(reversed(j)),max_influences=maximum,keep_joints=False);parity(read(k,s),expected);retained(before,k,s,j)
 report['passed'].append('whole-model-reversed-joint-order-four-maximum-influence-presets-native-parity')
 m,s,k,j=scene(missing=True);expected=native(m,s,k,j,[6,7,12],add=True);before=stable(k,s,j);rebind_selected_weights(joints=j,keep_joints=False);parity(read(k,s),expected);retained(before,k,s,j,True);after=read(k,s);cmds.undo();assert read(k,s)[0]==before['weights'][0];parity(read(k,s),before['weights']);assert ids()==before['nodes'];cmds.redo();parity(read(k,s),after)
 report['passed'].append('missing-influence-zero-add-old-row-restoration-and-original-influence-list-undo-redo')
 m,s,k,j=scene();hold_rebind_joints(j);renamed=cmds.rename(j[-1],'renamedEnd');j=cmds.ls(j[:-1]+[renamed],long=True);cmds.select(m+'.vtx[6]');rebind_selected_weights();assert _node(TAG);record_path=ROOT/'local/rebind-record.ma';cmds.file(rename=str(record_path));cmds.file(save=True,type='mayaAscii',force=True);cmds.file(new=True,force=True);cmds.file(str(record_path),open=True,force=True);m=cmds.ls('body',long=True)[0];s=cmds.listRelatives(m,s=True,f=True)[0];cmds.select(m+'.vtx[7]');rebind_selected_weights()
 report['passed'].append('held-joint-uuid-rename-and-scene-save-reopen-reuse')
 m,s,k,j=scene();parent=cmds.createNode('transform',n='rigDriver',skipSelect=True);cmds.parent(j[0],parent);j=cmds.ls(['root','boneA','boneB','boneC','end'],long=True);cmds.setKeyframe(parent,at='rotateZ',t=1,v=0);cmds.setKeyframe(parent,at='rotateZ',t=10,v=35);cmds.currentTime(6);cmds.setAttr(j[1]+'.jointOrientY',22);cmds.setAttr(j[1]+'.scaleX',1.3);mesh_parent=cmds.createNode('transform',n='meshDriver',skipSelect=True);cmds.parent(m,mesh_parent);cmds.setAttr(mesh_parent+'.translateX',.45);cmds.setAttr(mesh_parent+'.rotateY',24);cmds.setAttr(mesh_parent+'.scaleZ',1.2);m=cmds.ls('body',long=True)[0];s=cmds.listRelatives(m,s=True,f=True)[0];cmds.select(m+'.vtx[6]',m+'.vtx[7]',m+'.vtx[12]');expected=native(m,s,k,j,[6,7,12]);before=stable(k,s,j);point=cmds.xform(m+'.vtx[6]',q=True,ws=True,t=True);rebind_selected_weights(joints=j,keep_joints=False);parity(read(k,s),expected);retained(before,k,s,j);changed=cmds.xform(m+'.vtx[6]',q=True,ws=True,t=True);assert any(abs(a-b)>1e-5 for a,b in zip(point,changed));cmds.undo();equal(cmds.xform(m+'.vtx[6]',q=True,ws=True,t=True),point,1e-6);cmds.redo();equal(cmds.xform(m+'.vtx[6]',q=True,ws=True,t=True),changed,1e-6)
 report['passed'].append('animated-controller-joint-orient-nonuniform-scale-moved-mesh-current-pose-native-parity-real-deformation-undo-redo')
 m,s,k,j=scene();target=cmds.duplicate(m,n='morphTarget')[0];cmds.move(.2,.1,-.15,target+'.vtx[0:9]',r=True,os=True);blend=cmds.blendShape(target,m,frontOfChain=True,n='upstreamMorph')[0];cmds.setAttr(blend+'.weight[0]',.6);value=cmds.getAttr(blend+'.weight[0]');cmds.select(m+'.vtx[6]',m+'.vtx[7]',m+'.vtx[12]');expected=native(m,s,k,j,[6,7,12]);before=stable(k,s,j);rebind_selected_weights(joints=j,keep_joints=False);parity(read(k,s),expected);retained(before,k,s,j);assert cmds.getAttr(blend+'.weight[0]')==value
 report['passed'].append('active-upstream-blendshape-current-geometry-binding-native-parity-morph-value-retained')
 m,s,k,j=scene(missing=True);cmds.setAttr(k+'.maxInfluences',1);cmds.setAttr(k+'.maintainMaxInfluences',True);expected=native(m,s,k,j,[6,7,12],add=True);before=stable(k,s,j);rebind_selected_weights(joints=j,keep_joints=False);actual=read(k,s);ei,ew,eb=expected;ai,aw,ab=actual;bi,bw,bb=before['weights']
 for v in range(25):
  desired=ew[v*len(ei):(v+1)*len(ei)] if v in (6,7,12) else [bw[v*len(bi)+bi.index(n)] if n in bi else 0. for n in ei];equal([aw[v*len(ai)+ai.index(n)] for n in ei],desired)
 retained(before,k,s,j,True);cmds.undo();parity(read(k,s),before['weights'])
 report['passed'].append('zero-add-under-maintain-maximum-preserves-preexisting-unselected-overlimit-weight-rows')
 m,s,k,j=scene();cmds.skinCluster(k,e=True,removeInfluence=j[2]);cmds.select(m+'.vtx[6]',m+'.vtx[7]',m+'.vtx[12]');expected=native(m,s,k,j,[6,7,12],add=True);before=stable(k,s,j);rebind_selected_weights(joints=j,keep_joints=False);parity(read(k,s),expected);cmds.undo();parity(read(k,s),before['weights']);cmds.redo();parity(read(k,s),expected)
 report['passed'].append('sparse-logical-index-hole-readded-joint-physical-order-mapping-undo-redo')
 m,s,k,j=scene();cmds.setAttr(j[0]+'.liw',True);fails(lambda:rebind_selected_weights(joints=j,keep_joints=False),k,s,j);cmds.setAttr(j[0]+'.liw',False);cmds.setAttr(k+'.weightList[6].weights[0]',lock=True);fails(lambda:rebind_selected_weights(joints=j,keep_joints=False),k,s,j);cmds.setAttr(k+'.weightList[6].weights[0]',lock=False);cmds.setAttr(k+'.weightList[24].weights[0]',lock=True);before=stable(k,s,j);rebind_selected_weights(joints=j,keep_joints=False);retained(before,k,s,j)
 report['passed'].append('changed-locked-influence-and-selected-plug-reject-unselected-locked-row-allowed')
 m,s,k,j=scene(missing=True);cmds.addAttr(j[-1],ln='lockInfluenceWeights',sn='liw',at='bool',dv=True);fails(lambda:rebind_selected_weights(joints=j,keep_joints=False),k,s,j);cmds.setAttr(j[-1]+'.liw',False);fails(lambda:rebind_selected_weights(joints=j,keep_joints=False,add_missing=False),k,s,j)
 report['passed'].append('missing-joint-existing-lock-and-disabled-add-preflight-no-global-lock-change')
 m,s,k,j=scene();hold_rebind_joints(j);cmds.delete(j[-1]);j=j[:-1];fails(lambda:rebind_selected_weights(),k,s,j);clear_rebind_joints();hold_rebind_joints(j);node=_node(TAG);cmds.setAttr(node+'.data','invalid json',type='string');fails(lambda:rebind_selected_weights(),k,s,j);cmds.setAttr(node+'.data',json.dumps({'version':1,'joints':[{'uuid':j[0]}]}),type='string');fails(lambda:rebind_selected_weights(),k,s,j)
 report['passed'].append('deleted-recorded-joint-malformed-json-and-path-substituted-for-uuid-reject')
 m,s,k,j=scene();hold_rebind_joints(j);node=_node(TAG);cmds.setAttr(node+'.data',lock=True);fails(lambda:rebind_selected_weights(joints=j,keep_joints=False),k,s,j);cmds.setAttr(node+'.data',lock=False);copy=cmds.duplicate(node,n='duplicateRecord')[0];fails(lambda:rebind_selected_weights(joints=j,keep_joints=False),k,s,j)
 report['passed'].append('locked-record-and-duplicate-owned-record-preflight-no-weight-write')
 m,s,k,j=scene();cmds.namespace(add='user');cmds.namespace(setNamespace=':user');before=stable(k,s,j);rebind_selected_weights(joints=j,keep_joints=False);retained(before,k,s,j);cmds.namespace(setNamespace=':')
 report['passed'].append('caller-namespace-and-owned-computation-namespace-cleanup')
 m,s,k,j=scene();original=cmds.skinCluster
 def injected(*args,**kwargs):
  if kwargs.get('name')=='automatic':raise RuntimeError('Injected native initial bind failure')
  return original(*args,**kwargs)
 marker=cmds.createNode('transform',n='undoMarker',skipSelect=True);cmds.file(modified=False);cmds.skinCluster=injected
 try:fails(lambda:rebind_selected_weights(joints=j,keep_joints=False),k,s,j);assert not cmds.file(q=True,modified=True)
 finally:cmds.skinCluster=original
 cmds.undo();assert not cmds.objExists(marker);cmds.redo();assert cmds.objExists(marker)
 report['passed'].append('native-compute-failure-cleanup-unchanged-scene-modified-flag-and-original-undo-history')
 m,s,k,j=scene(missing=True);hold_rebind_joints(j);cmds.select(m+'.vtx[6]',m+'.vtx[7]',m+'.vtx[12]');import ubik_maya_tools.features.skin_editing as editing;original=editing.write_weights
 def injected(*args,**kwargs):original(*args,**kwargs);raise RuntimeError('Injected after real original weights commit')
 editing.write_weights=injected
 try:fails(lambda:rebind_selected_weights(keep_joints=False),k,s,j);assert _node(TAG)
 finally:editing.write_weights=original
 report['passed'].append('after-real-original-commit-failure-rolls-back-added-influences-weights-and-held-record')
 m,s,k,j=scene();hold_rebind_joints(j);cmds.select(m+'.vtx[6]',m+'.vtx[7]',m+'.vtx[12]');original=cmds.delete
 def injected(*args,**kwargs):
  if args and args[0]==_node(TAG):raise RuntimeError('Injected record delete failure')
  return original(*args,**kwargs)
 cmds.delete=injected
 try:fails(lambda:rebind_selected_weights(keep_joints=False),k,s,j)
 finally:cmds.delete=original
 report['passed'].append('record-clear-after-weight-write-failure-atomic-original-weight-rollback')
 m,s,k,j=scene();instance=cmds.instance(m)[0];fails(lambda:rebind_selected_weights(joints=j,nodes=[instance],keep_joints=False),k,s,j);cmds.delete(instance);cmds.lockNode(k,lock=True);fails(lambda:rebind_selected_weights(joints=j,keep_joints=False),k,s,j);cmds.lockNode(k,lock=False);cmds.setAttr(k+'.paintWeights',lock=True);fails(lambda:rebind_selected_weights(joints=j,keep_joints=False),k,s,j)
 report['passed'].append('instance-locked-cluster-and-locked-paint-cache-preflight')
 m,s,k,j=scene();ref_path=ROOT/'local/rebind-reference.ma';cmds.file(rename=str(ref_path));cmds.file(save=True,type='mayaAscii',force=True);cmds.file(new=True,force=True);cmds.file(str(ref_path),reference=True,namespace='ref');m=cmds.ls('ref:body',long=True)[0];s=cmds.listRelatives(m,s=True,f=True)[0];k=cmds.ls('ref:*',type='skinCluster')[0];j=cmds.ls(['ref:root','ref:boneA','ref:boneB','ref:boneC','ref:end'],long=True);fails(lambda:rebind_selected_weights(joints=j,nodes=[m],keep_joints=False),k,s,j)
 report['passed'].append('referenced-model-skin-preflight-no-reference-edit-or-owned-workspace')
 report.pop('current_maximum',None)
 report['status']='passed'
except Exception:report.update(status='failed',error=traceback.format_exc())
(ROOT/'reports/validation/batch015-rebind.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report));maya.standalone.uninitialize()
