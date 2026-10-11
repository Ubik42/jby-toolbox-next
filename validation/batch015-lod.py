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
from ubik_maya_tools.features.skin_lod import add_lod_bones,set_lod_receiver,remove_lod_bones,clear_lod_bones,inspect_lod_bones,save_lod_bones,load_lod_bones,apply_lod_weights,_load,TAG

def expected(old,mapping):
 joints,weights,blend=old;survivors=[j for j in joints if not any(j==r or j.startswith(r+'|') for r in mapping)];survivors+=list(dict.fromkeys(v for v in mapping.values() if v not in survivors));values=[]
 for v in range(len(weights)//len(joints)):
  row={j:0. for j in survivors}
  for j,value in zip(joints,weights[v*len(joints):(v+1)*len(joints)]):
   roots=[r for r in mapping if j==r or j.startswith(r+'|')];receiver=mapping[max(roots,key=len)] if roots else j;row[receiver]+=value
  total=sum(row.values());values.extend(row[j]/total for j in survivors)
 return survivors,values,blend

try:
 m,s,k,j=scene();before=ids();add_lod_bones(source=m,bones=[j[2]]);assert _load()[-1]=={j[2]:j[1]};cmds.undo();assert ids()==before;cmds.redo();assert _load()[-1]=={j[2]:j[1]};set_lod_receiver(j[3],bones=[j[2]]);assert _load()[-1][j[2]]==j[3];cmds.undo();assert _load()[-1][j[2]]==j[1];add_lod_bones(bones=[j[-1]]);assert _load()[-1][j[-1]]==j[1];remove_lod_bones(bones=[j[-1]]);assert len(_load()[-1])==1;cmds.undo();assert len(_load()[-1])==2;clear_lod_bones();assert not _node(TAG);cmds.undo();assert len(_load()[-1])==2
 report['passed'].append('default-outside-parent-map-add-custom-receiver-remove-clear-native-undo-redo')
 m,s,k,j=scene();add_lod_bones(source=m,bones=[j[2]]);old=read(k,s);mapping=_load()[-1];before=stable(k,s,j);apply_lod_weights();desired=expected(old,mapping);parity(read(k,s),desired);retained(before,k,s,j);assert cmds.objExists(j[2]) and cmds.objExists(j[-1]);inspect_lod_bones();after=read(k,s);cmds.undo();parity(read(k,s),old);cmds.redo();parity(read(k,s),after)
 report['passed'].append('whole-model-descendant-weight-sum-normalize-zero-influence-removal-settings-blend-and-undo-redo')
 m,s,k,j=scene();add_lod_bones(source=m,bones=[j[1],j[2]]);set_lod_receiver(j[3],bones=[j[2]]);old=read(k,s);desired=expected(old,_load()[-1]);apply_lod_weights();parity(read(k,s),desired);assert j[3] in read(k,s)[0];cmds.undo();parity(read(k,s),old)
 report['passed'].append('nested-root-custom-child-receiver-takes-precedence-avoids-double-transfer')
 for mode in (0,1,2):
  m,s,k,j=scene();cmds.setAttr(k+'.normalizeWeights',mode);cmds.setAttr(k+'.maintainMaxInfluences',True);cmds.setAttr(k+'.maxInfluences',2);add_lod_bones(source=m,bones=[j[2]]);old=read(k,s);desired=expected(old,_load()[-1]);apply_lod_weights(remove_unused=False);actual=read(k,s);ai,aw,ab=actual;di,dw,db=desired
  for v in range(25):
   for joint in ai:equal([aw[v*len(ai)+ai.index(joint)]],[dw[v*len(di)+di.index(joint)] if joint in di else 0.])
  assert cmds.getAttr(k+'.normalizeWeights')==mode and cmds.getAttr(k+'.maxInfluences')==2;cmds.undo();parity(read(k,s),old)
 report['passed'].append('three-normalize-settings-maintain-maximum-retained-and-optional-zero-influences-retained')
 m,s,k,j=scene();add_lod_bones(source=m,bones=[j[2]]);cmds.select(clear=True);receiver=cmds.joint(n='newReceiver',p=(0,3,0));set_lod_receiver(receiver,bones=[j[2]]);old=read(k,s);before=ids();desired=expected(old,_load()[-1]);apply_lod_weights();parity(read(k,s),desired);cmds.undo();parity(read(k,s),old);assert ids()==before;cmds.redo();parity(read(k,s),desired)
 report['passed'].append('missing-receiver-zero-add-before-transfer-original-influence-list-undo-redo')
 m,s,k,j=scene();add_lod_bones(source=m,bones=[j[2]]);cmds.setAttr(j[1]+'.rotateZ',25);cmds.setAttr(j[2]+'.rotateY',35);cmds.currentTime(6);old=read(k,s);before=stable(k,s,j);point=cmds.xform(m+'.vtx[6]',q=True,ws=True,t=True);apply_lod_weights();retained(before,k,s,j);newpoint=cmds.xform(m+'.vtx[6]',q=True,ws=True,t=True);assert any(abs(a-b)>1e-5 for a,b in zip(point,newpoint));cmds.undo();equal(cmds.xform(m+'.vtx[6]',q=True,ws=True,t=True),point,1e-6);cmds.redo();equal(cmds.xform(m+'.vtx[6]',q=True,ws=True,t=True),newpoint,1e-6)
 report['passed'].append('posed-joint-current-time-matrices-preserved-real-remapped-deformation-undo-redo')
 m,s,k,j=scene();add_lod_bones(source=m,bones=[j[2]]);target=cmds.polyPlane(n='low',w=5,h=5,sx=2,sy=2,ch=False)[0];target_shape=cmds.listRelatives(target,s=True,f=True)[0];old=read(k,s);before=ids();apply_lod_weights(target=target);new_skin=cmds.ls(type='skinCluster');new_skin=next(n for n in new_skin if n!=k);assert len(read(new_skin,target_shape)[1])//len(read(new_skin,target_shape)[0])==9 and j[2] not in read(new_skin,target_shape)[0] and j[-1] not in read(new_skin,target_shape)[0];parity(read(k,s),old);after=read(new_skin,target_shape);cmds.undo();assert ids()==before;cmds.redo();parity(read(new_skin,target_shape),after)
 report['passed'].append('different-topology-unskinned-target-native-copy-prune-new-skin-source-preserved-undo-redo')
 m,s,k,j=scene();add_lod_bones(source=m,bones=[j[2]]);file=ROOT/'local/lod-map.json';save_lod_bones(str(file),overwrite=True);data=json.loads(file.read_text(encoding='utf-8'));assert data['format']=='ubik_maya_lod_bones';file.write_bytes(b'\xef\xbb\xbf'+file.read_bytes());clear_lod_bones();load_lod_bones(str(file));assert _load()[-1]=={j[2]:j[1]};cmds.rename(j[2],'renamedBoneB');assert 'renamedBoneB' in next(iter(_load()[-1]));save_lod_bones(str(file),overwrite=True);cmds.file(rename=str(ROOT/'local/lod-record.ma'));cmds.file(save=True,type='mayaAscii',force=True);cmds.file(new=True,force=True);cmds.file(str(ROOT/'local/lod-record.ma'),open=True,force=True);inspect_lod_bones()
 report['passed'].append('utf8-json-mapping-file-identity-rename-and-scene-record-save-reopen')
 import pickle
 from ubik_maya_tools.core.bone_list import read_legacy_bone_list
 for protocol in range(6):assert read_legacy_bone_list(pickle.dumps({'root|bone':'receiver'},protocol=protocol))=={'root|bone':'receiver'}
 m,s,k,j=scene();legacy=ROOT/'local/legacy-lod.BoneList';legacy.write_bytes(pickle.dumps({j[2]:j[1]},protocol=0));load_lod_bones(str(legacy),source=m);assert _load()[-1]=={j[2]:j[1]}
 for bad in (b"cos\nsystem\n(S'echo should_not_execute'\ntR.",pickle.dumps(['a']),b'(d.',pickle.dumps({'a':'b'})+b'trailing'):
  try:read_legacy_bone_list(bad)
  except ValueError:pass
  else:raise AssertionError('Unsafe or invalid dictionary accepted')
 report['passed'].append('legacy-pure-name-dictionary-protocols-zero-through-five-and-executable-pickle-rejected-without-loading')
 m,s,k,j=scene();add_lod_bones(source=m,bones=[j[2]]);fails(lambda:set_lod_receiver(j[-1],bones=[j[2]]),k,s,j);cmds.setAttr(j[1]+'.liw',True);fails(lambda:apply_lod_weights(),k,s,j);cmds.setAttr(j[1]+'.liw',False);cmds.setAttr(k+'.weightList[6].weights[0]',lock=True);fails(lambda:apply_lod_weights(),k,s,j);cmds.setAttr(k+'.weightList[6].weights[0]',lock=False);cmds.lockNode(k,lock=True);fails(lambda:apply_lod_weights(),k,s,j);cmds.lockNode(k,lock=False)
 report['passed'].append('receiver-in-removed-hierarchy-locked-joint-weight-plug-and-skin-preflight')
 m,s,k,j=scene();add_lod_bones(source=m,bones=[j[2]]);import ubik_maya_tools.features.skin_lod as feature;original=feature.write_weights
 def injected(*args,**kwargs):original(*args,**kwargs);raise RuntimeError('Injected after real weight commit')
 feature.write_weights=injected
 try:fails(lambda:apply_lod_weights(),k,s,j)
 finally:feature.write_weights=original
 report['passed'].append('after-real-original-weight-commit-failure-atomic-weight-and-influence-rollback')
 m,s,k,j=scene();values=[v*1.5 for v in read(k,s)[1]];write_weights(k,s,values);cmds.setAttr(k+'.maxInfluences',1);cmds.setAttr(k+'.maintainMaxInfluences',True);add_lod_bones(source=m,bones=[j[2]]);cmds.select(clear=True);receiver=cmds.joint(n='newReceiver',p=(0,3,0));set_lod_receiver(receiver,bones=[j[2]]);old=read(k,s);desired=expected(old,_load()[-1]);apply_lod_weights();parity(read(k,s),desired);cmds.undo();parity(read(k,s),old)
 report['passed'].append('raw-nonnormalized-source-missing-receiver-maximum-one-zero-add-preserves-original-mass-before-remap')
 m,s,k,j=scene();add_lod_bones(source=m,bones=[j[2]]);target=cmds.polyPlane(n='existingLow',w=5,h=5,sx=2,sy=2,ch=False)[0];tshape=cmds.listRelatives(target,s=True,f=True)[0];tskin=cmds.skinCluster(j,target,tsb=True,mi=4,nw=0,sm=2,omi=False)[0];morph=cmds.duplicate(target,n='lowMorph')[0];cmds.move(.15,.1,0,morph+'.vtx[0:3]',r=True);blend=cmds.blendShape(morph,target,frontOfChain=True)[0];cmds.setAttr(blend+'.weight[0]',.4);old_target=read(tskin,tshape);old_source=read(k,s);before=ids();apply_lod_weights(target=target);assert cmds.objExists(blend) and abs(cmds.getAttr(blend+'.weight[0]')-.4)<1e-6;assert j[2] not in read(tskin,tshape)[0];parity(read(k,s),old_source);cmds.undo();parity(read(tskin,tshape),old_target);assert ids()==before
 report['passed'].append('existing-skinned-target-upstream-blendshape-history-preserved-source-unchanged-and-undo')
 m,s,k,j=scene();add_lod_bones(source=m,bones=[j[2]]);old_remove=cmds.skinCluster
 def injected_remove(*args,**kwargs):
  result=old_remove(*args,**kwargs)
  if kwargs.get('removeInfluence'):raise RuntimeError('Injected after actual native influence removal')
  return result
 cmds.skinCluster=injected_remove
 try:fails(lambda:apply_lod_weights(),k,s,j)
 finally:cmds.skinCluster=old_remove
 report['passed'].append('after-real-native-influence-removal-failure-atomic-original-weight-blend-and-influence-rollback')
 m,s,k,j=scene();add_lod_bones(source=m,bones=[j[2]]);record=_node(TAG);cmds.setAttr(record+'.data',lock=True);fails(lambda:apply_lod_weights(),k,s,j);cmds.setAttr(record+'.data',lock=False);file=ROOT/'local/lod-sentinel.json';file.write_text('sentinel',encoding='utf-8');fails(lambda:save_lod_bones(str(file)),k,s,j);assert file.read_text(encoding='utf-8')=='sentinel';cmds.setAttr(k+'.paintWeights',lock=True);fails(lambda:apply_lod_weights(),k,s,j);cmds.setAttr(k+'.paintWeights',lock=False)
 report['passed'].append('locked-owned-record-existing-file-no-overwrite-and-locked-paint-cache-preflight')
 report['status']='passed'
except Exception:report['status']='failed';report['error']=traceback.format_exc()
(ROOT/'reports/validation/batch015-lod.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report));maya.standalone.uninitialize()
