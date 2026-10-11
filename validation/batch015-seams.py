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
def ids():return set(cmds.ls(cmds.ls(long=True),uuid=True))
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
from ubik_maya_tools.features.skin_presets import bind_skin_hierarchy,bind_skin_from_source
from ubik_maya_tools.features.skin_seams import set_seam_source,add_seam_targets,remove_seam_targets,clear_seam_targets,inspect_seam_targets,make_seam_skin,_load,TAG

def target(name='seam',divisions=2):
 mesh=cmds.polyPlane(n=name,sx=divisions,sy=divisions,w=4,h=4,ch=False)[0];return mesh,cmds.listRelatives(mesh,s=True,f=True)[0]

def native_bind(root,m,s,source=None,maximum=3,prune=.03,method=0,remove=False):
 before=ids();cmds.undoInfo(openChunk=True,chunkName='nativeBindReference')
 try:
  if source:cluster=cmds.skinCluster(skin_data(source[0],source[1])[3],m,tsb=True,mi=maximum,nw=1,omi=True,sm=method)[0];cmds.copySkinWeights(sourceSkin=source[0],destinationSkin=cluster,noMirror=True,influenceAssociation='name')
  else:cluster=cmds.skinCluster(root,m,mi=maximum,nw=1,omi=True,sm=method)[0]
  cmds.skinPercent(cluster,m,pruneWeights=prune,normalize=True)
  if remove:cmds.skinCluster(cluster,e=True,removeUnusedInfluence=True)
  result=read(cluster,s)
 finally:cmds.undoInfo(closeChunk=True)
 cmds.undo();assert ids()==before;return result

try:
 m,s,k,j=scene();t,ts=target();native=native_bind(j[0],t,ts);before=ids();cmds.select(j[-1],t);result=bind_skin_hierarchy();cluster=result.clusters[cmds.ls(t,long=True)[0]];parity(read(cluster,ts),native);assert cmds.getAttr(cluster+'.maxInfluences')==3 and cmds.getAttr(cluster+'.normalizeWeights')==1;after=read(cluster,ts);cmds.undo();assert ids()==before;cmds.redo();parity(read(cluster,ts),after)
 report['passed'].append('leaf-joint-resolves-complete-root-hierarchy-native-default-bind-prune-parity-undo-redo')
 for method,maximum,prune in ((0,1,0.),(1,4,.05),(2,6,.1)):
  m,s,k,j=scene();t,ts=target();native=native_bind(j[0],t,ts,maximum=maximum,prune=prune,method=method);result=bind_skin_hierarchy(root=j[1],nodes=[t],method=method,max_influences=maximum,prune=prune);cluster=next(iter(result.clusters.values()));parity(read(cluster,ts),native);assert cmds.getAttr(cluster+'.skinningMethod')==method
 report['passed'].append('linear-dual-quaternion-blended-method-three-maximum-prune-presets-native-parity')
 m,s,k,j=scene();t,ts=target();native=native_bind(j[0],t,ts,(k,s),remove=True);old=read(k,s);before=ids();cmds.select(j[0],t,m);result=bind_skin_from_source();cluster=next(iter(result.clusters.values()));parity(read(cluster,ts),native);parity(read(k,s),old);cmds.undo();assert ids()==before;cmds.redo();parity(read(cluster,ts),native)
 report['passed'].append('original-joint-plus-two-mesh-selection-source-native-copy-prune-unused-parity-undo-redo')
 m,s,k,j=scene();t,ts=target('one');u,us=target('two',3);before=ids();result=bind_skin_from_source(source=m,nodes=[t,u],method=2);assert len(result.clusters)==2 and len(result.created)==2;cmds.undo();assert ids()==before;cmds.redo();assert len(cmds.ls(type='skinCluster'))==3
 report['passed'].append('multiple-target-source-bind-complete-single-undo-redo')
 m,s,k,j=scene();t,ts=target();u,us=target('second');before=ids();set_seam_source(m);add_seam_targets([t,u]);assert _load()[-1]==[ts,us];remove_seam_targets([u]);assert _load()[-1]==[ts];cmds.undo();assert _load()[-1]==[ts,us];clear_seam_targets();assert not _load()[-1];cmds.undo();assert len(_load()[-1])==2;clear_seam_targets(clear_source=True);assert not _node(TAG);cmds.undo();assert _load()[-1];cmds.rename(t,'renamedSeam');assert 'renamedSeam' in _load()[-1][0];cmds.rename(m,'renamedBody');inspect_seam_targets()
 report['passed'].append('source-target-list-add-remove-clear-identity-rename-and-record-undo')
 m,s,k,j=scene();t,ts=target();cmds.setAttr(t+'.translateX',.3);cmds.setAttr(t+'.rotateY',20);cmds.setAttr(t+'.scaleZ',1.2);cmds.setAttr(t+'.tx',lock=True);points=[cmds.xform(t+f'.vtx[{v}]',q=True,ws=True,t=True) for v in range(9)];matrix=cmds.xform(t,q=True,ws=True,m=True);set_seam_source(m);add_seam_targets([t]);before=ids();old=read(k,s);result=make_seam_skin();cluster=next(iter(result.clusters.values()));assert not _load()[-1] and cmds.getAttr(t+'.tx',lock=True)
 for v,p in enumerate(points):equal(cmds.xform(t+f'.vtx[{v}]',q=True,ws=True,t=True),p,1e-6)
 assert cmds.xform(t,q=True,m=True)==[1.,0.,0.,0.,0.,1.,0.,0.,0.,0.,1.,0.,0.,0.,0.,1.];parity(read(k,s),old);after=read(cluster,ts);cmds.undo();assert ids()==before and _load()[-1]==[ts];equal(cmds.xform(t,q=True,ws=True,m=True),matrix);cmds.redo();parity(read(cluster,ts),after)
 report['passed'].append('default-seam-reset-freeze-transformed-world-geometry-lock-retention-list-clear-and-undo-redo')
 m,s,k,j=scene();t,ts=target();oldskin=cmds.skinCluster(j,t,tsb=True,nw=0,sm=2,mi=4,omi=False)[0];write_weights(oldskin,ts,[.2]*45,blend_weights=[v/8 for v in range(9)]);old=read(oldskin,ts);morph=cmds.duplicate(t,n='seamMorph')[0];cmds.move(.2,.1,0,morph+'.vtx[0:3]',r=True);blend=cmds.blendShape(morph,t,frontOfChain=True)[0];cmds.setAttr(blend+'.weight[0]',.4);set_seam_source(m);add_seam_targets([t]);before=ids();make_seam_skin(reset_targets=False,clear_targets=False);assert cmds.objExists(blend) and abs(cmds.getAttr(blend+'.weight[0]')-.4)<1e-6;assert cmds.getAttr(oldskin+'.normalizeWeights')==0;assert _load()[-1]==[ts];after=read(oldskin,ts);cmds.undo();parity(read(oldskin,ts),old);assert ids()==before;cmds.redo();parity(read(oldskin,ts),after)
 report['passed'].append('preserve-existing-skin-blendshape-history-normalize-setting-original-dq-weight-undo-redo')
 m,s,k,j=scene();t,ts=target();oldskin=cmds.skinCluster(j,t,tsb=True,nw=0,sm=2,mi=4,omi=False)[0];old=read(oldskin,ts);set_seam_source(m);add_seam_targets([t]);before=ids();make_seam_skin();assert not cmds.objExists(oldskin) or cmds.ls(oldskin,uuid=True)[0] not in before;cmds.undo();assert ids()==before;parity(read(oldskin,ts),old)
 report['passed'].append('default-reset-replaces-target-old-skin-and-restores-exact-original-on-undo')
 m,s,k,j=scene();t,ts=target();set_seam_source(m);add_seam_targets([t]);cmds.file(rename=str(ROOT/'local/seam-record.ma'));cmds.file(save=True,type='mayaAscii',force=True);cmds.file(new=True,force=True);cmds.file(str(ROOT/'local/seam-record.ma'),open=True,force=True);inspect_seam_targets();make_seam_skin(clear_targets=False);assert _load()[-1]
 report['passed'].append('scene-record-save-reopen-and-retain-target-list-option')
 m,s,k,j=scene();t,ts=target();cmds.namespace(add='user');cmds.namespace(setNamespace=':user');set_seam_source(m);add_seam_targets([t]);make_seam_skin();assert cmds.namespaceInfo(currentNamespace=True,absoluteName=True)==':user';cmds.namespace(setNamespace=':')
 report['passed'].append('caller-namespace-preserved-and-owned-skin-record-root-names')
 m,s,k,j=scene();t,ts=target();set_seam_source(m);add_seam_targets([t]);cmds.setAttr(j[1]+'.liw',True);fails(lambda:make_seam_skin(),k,s,j);cmds.setAttr(j[1]+'.liw',False);cmds.lockNode(t,lock=True);fails(lambda:make_seam_skin(),k,s,j);cmds.lockNode(t,lock=False);driver=cmds.createNode('transform',n='driver',skipSelect=True);cmds.connectAttr(driver+'.tx',t+'.tx');fails(lambda:make_seam_skin(),k,s,j);cmds.disconnectAttr(driver+'.tx',t+'.tx');fails(lambda:add_seam_targets([m]),k,s,j);fails(lambda:bind_skin_from_source(source=m,nodes=[m]),k,s,j)
 report['passed'].append('locked-influence-target-node-connected-freeze-channel-and-source-target-overlap-preflight')
 m,s,k,j=scene();t,ts=target();u,us=target('other');shared=cmds.cluster(t+'.vtx[*]',u+'.vtx[*]')[0];set_seam_source(m);add_seam_targets([t]);fails(lambda:make_seam_skin(),k,s,j)
 report['passed'].append('shared-two-mesh-deformer-history-reset-preflight-preserves-other-mesh')
 m,s,k,j=scene();t,ts=target();u,us=target('second');set_seam_source(m);add_seam_targets([t,u]);import ubik_maya_tools.features.skin_seams as feature;original=feature.bind_one;calls=[0]
 def injected(*args,**kwargs):
  result=original(*args,**kwargs);calls[0]+=1
  if calls[0]==2:raise RuntimeError('Injected after second actual seam bind')
  return result
 feature.bind_one=injected
 try:fails(lambda:make_seam_skin(),k,s,j)
 finally:feature.bind_one=original
 assert calls[0]==2 and _load()[-1]==[ts,us];report['passed'].append('second-real-seam-bind-failure-rolls-back-whole-batch-records-and-original-scenes')
 report['status']='passed'
except Exception:report['status']='failed';report['error']=traceback.format_exc()
(ROOT/'reports/validation/batch015-seams.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report));maya.standalone.uninitialize()
