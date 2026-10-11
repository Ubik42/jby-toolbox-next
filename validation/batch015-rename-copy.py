import sys,json,traceback,random
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features.rename import preview_rename,apply_rename,rename_nodes
from ubik_maya_tools.features.skinning import copy_skin_weights
from ubik_maya_tools.host.skin_weights import skin_data,write_weights
report=dict(status='running',passed=[],legacy_executed=False)
def fresh():cmds.file(new=True,f=True);cmds.select(clear=True);cmds.currentTime(9)
def ids():return set(cmds.ls(cmds.ls(long=True),uuid=True))
def equal(a,b):assert len(a)==len(b) and all(abs(x-y)<1e-8 for x,y in zip(a,b)),(a,b)
def fail(call):
 before=ids();names=set(cmds.ls(long=True));selection=cmds.ls(sl=True,long=True)
 try:call()
 except (ValueError,RuntimeError):assert ids()==before and set(cmds.ls(long=True))==names and cmds.ls(sl=True,long=True)==selection
 else:raise AssertionError('Expected failure')
def objects():
 fresh();cmds.namespace(add='character');return [cmds.createNode('transform',n='character:item'+str(i)) for i in range(3)]
def read(k,s):
 fn,p,c,j,w=skin_data(k,s);return j,w,list(fn.getBlendWeights(p,c))
def parity(a,b):
 aj,aw,ab=a;bj,bw,bb=b;count=len(aw)//len(aj)
 for v in range(count):equal([aw[v*len(aj)+aj.index(j)] for j in bj],bw[v*len(bj):(v+1)*len(bj)])
 equal(ab,bb)
def fixture():
 fresh();a=cmds.joint(n='root',p=(-2,0,0));b=cmds.joint(n='tip',p=(2,0,0));j=cmds.ls([a,b],long=True);m=cmds.polyPlane(n='source',w=4,h=4,sx=2,sy=2,ch=False)[0];t=cmds.duplicate(m,n='target')[0];s=cmds.listRelatives(m,s=True,f=True)[0];ts=cmds.listRelatives(t,s=True,f=True)[0];k=cmds.skinCluster(j,m,tsb=True,nw=0,sm=2,omi=False)[0];tk=cmds.skinCluster(list(reversed(j)),t,tsb=True,nw=0,sm=2,omi=False)[0]
 for skin,shape,seed in ((k,s,17),(tk,ts,88)):
  fn,p,c,ordered,w=skin_data(skin,shape);rng=random.Random(seed);data=[]
  for v in range(9):x=rng.random();data.extend((x,1-x))
  write_weights(skin,shape,data,blend_weights=[rng.random() for v in range(9)])
 cmds.select(t+'.vtx[2]');cmds.flushUndo();return m,s,k,t,ts,tk,j
try:
 nodes=objects();before=ids();plan=preview_rename(nodes=nodes,mode='template',text='joint_#_Ctrl',start=3,step=4);assert [i.requested for i in plan.items]==['character:joint_3_Ctrl','character:joint_7_Ctrl','character:joint_11_Ctrl'];result=apply_rename(plan);assert ids()==before and all(cmds.objExists(n) for n in result.changed);cmds.undo();assert all(cmds.objExists(n) for n in nodes);cmds.redo();assert all(cmds.objExists(n) for n in result.changed)
 report['passed'].append('source-hash-template-numeric-start-step-namespace-preview-apply-and-uuid-undo-redo')
 nodes=objects();plan=preview_rename(nodes=nodes,mode='number',text='control',start=7,step=-2,padding=3);assert [i.requested for i in plan.items]==['character:control_007','character:control_005','character:control_003'];apply_rename(plan);cmds.undo();plan=preview_rename(nodes=nodes,mode='template',text='finger_#',lettering=True,letter_start='y',uppercase=False);assert [i.requested for i in plan.items]==['character:finger_y','character:finger_z','character:finger_aa'];apply_rename(plan);cmds.undo();plan=preview_rename(nodes=nodes,mode='template',text='finger_#',lettering=True,letter_start='D');assert [i.requested for i in plan.items]==['character:finger_D','character:finger_E','character:finger_F']
 report['passed'].append('descending-padded-numbering-explicit-upper-lower-letter-start-and-z-overflow')
 nodes=objects();plan=preview_rename(nodes=nodes,mode='insert',text='_Ctrl_',insert_at=4);assert plan.items[0].requested=='character:item_Ctrl_0';plan=preview_rename(nodes=nodes,mode='prefix',text='new_',search='ITEM',replacement='body',case_sensitive=False);assert plan.items[0].requested=='character:new_body0';plan=preview_rename(nodes=nodes,mode='suffix',text='_Ctrl',search=r'item(\d)',replacement=r'part\1',regex=True);assert plan.items[1].requested=='character:part1_Ctrl'
 report['passed'].append('source-insert-after-character-and-search-before-prefix-suffix-regex-replacement')
 nodes=objects();plan=preview_rename(nodes=nodes,mode='replace',text='ITEM',replacement='body',case_sensitive=False);assert plan.items[2].requested=='character:body2';apply_rename(plan);cmds.undo();plan=preview_rename(nodes=nodes,mode='replace',text=r'item(\d)',replacement=r'body\1',regex=True);assert plan.items[2].requested=='character:body2'
 report['passed'].append('case-insensitive-literal-and-explicit-regex-source-replacement-parity')
 fresh();root=cmds.createNode('transform',n='root');child=cmds.createNode('transform',n='child',p=root);end=cmds.createNode('transform',n='end',p=child);plan=preview_rename(nodes=[root],scope='hierarchy',mode='template',text='chain_#');assert [i.original for i in plan.items]==['|root','|root|child','|root|child|end'];before=ids();apply_rename(plan);assert cmds.objExists('|chain_1|chain_2|chain_3') and ids()==before;cmds.undo();assert cmds.objExists('|root|child|end');cmds.redo();assert cmds.objExists('|chain_1|chain_2|chain_3')
 report['passed'].append('source-parent-first-hierarchy-order-and-stable-child-path-undo-redo')
 nodes=objects();fail(lambda:rename_nodes(nodes=nodes,mode='template',text='bad_##'));fail(lambda:rename_nodes(nodes=nodes,mode='template',text='literal'));fail(lambda:rename_nodes(nodes=nodes,mode='template',text='joint_#',step=0));fail(lambda:rename_nodes(nodes=nodes,mode='replace',text='[',regex=True));fail(lambda:rename_nodes(nodes=nodes,lettering=True,letter_start='AA'));plan=preview_rename(nodes=nodes,mode='prefix',text='x_');cmds.rename(nodes[0],'changed');fail(lambda:apply_rename(plan))
 report['passed'].append('invalid-template-duplicate-name-regex-letter-and-stale-preview-preflight')
 nodes=objects();plan=preview_rename(nodes=nodes,mode='template',text='control_#');old=cmds.rename;calls=[0]
 def fault(*args,**kwargs):
  calls[0]+=1
  if calls[0]==5:raise RuntimeError('Injected during final names')
  return old(*args,**kwargs)
 cmds.rename=fault
 try:fail(lambda:apply_rename(plan))
 finally:cmds.rename=old
 assert not cmds.ls('*__ubikRename*');report['passed'].append('failure-after-temporary-and-final-renames-restores-all-original-names-and-uuid')
 for association in ('name','legacy','closestJoint','oneToOne','label'):
  m,s,k,t,ts,tk,j=fixture();old=read(tk,ts);match=['name','closestJoint','oneToOne'] if association=='legacy' else [association] if association=='closestJoint' else [association,'closestJoint'];cmds.undoInfo(openChunk=True);cmds.copySkinWeights(sourceSkin=k,destinationSkin=tk,noMirror=True,surfaceAssociation='closestPoint',influenceAssociation=match,normalize=True);wanted=read(tk,ts);cmds.undoInfo(closeChunk=True);cmds.undo();write_weights(tk,ts,old[1],blend_weights=old[2]);before=ids();selection=cmds.ls(sl=True,long=True);copy_skin_weights(source=m,nodes=[t],association=association);parity(read(tk,ts),wanted);assert ids()==before and cmds.ls(sl=True,long=True)==selection;cmds.undo();parity(read(tk,ts),old);cmds.redo();parity(read(tk,ts),wanted)
 report['passed'].append('all-five-influence-associations-native-weight-dq-parity-original-dq-undo-redo')
 for surface in ('closestPoint','closestComponent','rayCast'):
  m,s,k,t,ts,tk,j=fixture();old=read(tk,ts);cmds.undoInfo(openChunk=True);cmds.copySkinWeights(sourceSkin=k,destinationSkin=tk,noMirror=True,surfaceAssociation=surface,influenceAssociation=['name','closestJoint'],normalize=True);wanted=read(tk,ts);cmds.undoInfo(closeChunk=True);cmds.undo();write_weights(tk,ts,old[1],blend_weights=old[2]);copy_skin_weights(source=m,nodes=[t],surface=surface);parity(read(tk,ts),wanted);cmds.undo();parity(read(tk,ts),old)
 report['passed'].append('all-three-surface-associations-native-parity-and-original-dq-undo')
 m,s,k,t,ts,tk,j=fixture();other=cmds.polyPlane(n='newMesh',sx=3,sy=3,w=4,h=4,ch=False)[0];group=cmds.group(t,other,n='targets');t=cmds.ls('target',long=True)[0];ts=cmds.listRelatives(t,s=True,ni=True,f=True)[0];old=read(tk,ts);before=ids();result=copy_skin_weights(source=m,nodes=[group]);assert len(result.changed)==2 and len(result.created)==1;new=next(c for c in result.clusters.values() if c!=tk);assert cmds.getAttr(new+'.skinningMethod')==2;cmds.undo();assert ids()==before;parity(read(tk,ts),old);cmds.redo();assert cmds.objExists(new)
 report['passed'].append('target-hierarchy-existing-and-different-topology-new-skin-single-uuid-undo-redo')
 m,s,k,t,ts,tk,j=fixture();cmds.setAttr(j[1]+'.rz',40);old=read(tk,ts);cmds.undoInfo(openChunk=True);cmds.copySkinWeights(sourceSkin=k,destinationSkin=tk,noMirror=True,surfaceAssociation='closestPoint',influenceAssociation=['name','closestJoint'],normalize=True);wanted=cmds.xform(t+'.vtx[*]',q=True,ws=True,t=True);cmds.undoInfo(closeChunk=True);cmds.undo();write_weights(tk,ts,old[1],blend_weights=old[2]);copy_skin_weights(source=m,nodes=[t]);equal(cmds.xform(t+'.vtx[*]',q=True,ws=True,t=True),wanted)
 report['passed'].append('copied-weight-and-dq-current-pose-actual-world-deformation-parity')
 m,s,k,t,ts,tk,j=fixture();cmds.setAttr(tk+'.blendWeights[2]',lock=True);old=read(tk,ts);fail(lambda:copy_skin_weights(source=m,nodes=[t]));parity(read(tk,ts),old);cmds.setAttr(tk+'.blendWeights[2]',lock=False);cmds.setAttr(tk+'.paintWeights',lock=True);fail(lambda:copy_skin_weights(source=m,nodes=[t]))
 report['passed'].append('locked-dq-and-paint-cache-preflight-retains-original-weights')
 m,s,k,t,ts,tk,j=fixture();other=cmds.polyPlane(n='second',sx=2,sy=2,ch=False)[0];secondskin=cmds.skinCluster(j,other,tsb=True)[0];old=read(tk,ts);before=ids();original=cmds.copySkinWeights;calls=[0]
 def faulty(*args,**kwargs):
  calls[0]+=1
  if calls[0]==2:raise RuntimeError('Injected second native copy failure')
  return original(*args,**kwargs)
 cmds.copySkinWeights=faulty
 try:fail(lambda:copy_skin_weights(source=m,nodes=[t,other]))
 finally:cmds.copySkinWeights=original
 assert ids()==before;parity(read(tk,ts),old);report['passed'].append('second-real-native-copy-failure-restores-first-target-weight-dq-and-all-nodes')
 m,s,k,t,ts,tk,j=fixture();cmds.namespace(add='caller');cmds.namespace(set='caller');copy_skin_weights(source=m,nodes=[t],association='legacy');assert cmds.namespaceInfo(currentNamespace=True,absoluteName=True)==':caller';cmds.namespace(set=':');fail(lambda:copy_skin_weights(source=m,nodes=[t],association='invalid'))
 report['passed'].append('caller-namespace-and-invalid-association-retention')
 from ubik_maya_tools.features.skin_editing import copy_vertex_weights,paste_vertex_weights
 from ubik_maya_tools.features.weight_selection import hold_weight_sources,copy_nearest_weights,_points
 m,s,k,t,ts,tk,j=fixture();source=read(k,s);old=read(tk,ts);vertices=[2,5];cmds.undoInfo(openChunk=True);cmds.skinPercent(tk,[ts+f'.vtx[{v}]' for v in vertices],transformValue=list(zip(source[0],source[1][4:6])),zeroRemainingInfluences=True,normalize=False);wanted=read(tk,ts);cmds.undoInfo(closeChunk=True);cmds.undo();copy_vertex_weights(nodes=[s+'.vtx[2]']);before=ids();paste_vertex_weights(nodes=[ts+f'.vtx[{v}]' for v in vertices]);parity(read(tk,ts),wanted);cmds.undo();assert ids()==before;parity(read(tk,ts),old);cmds.redo();parity(read(tk,ts),wanted)
 report['passed'].append('source-native-skinPercent-vertex-clipboard-selected-only-parity-and-original-dq-retention-uuid-undo-redo')
 m,s,k,t,ts,tk,j=fixture();sources=[0,4,8];vertices=[3,5];cached=_points(s,'object');hold_weight_sources(nodes=[s+f'.vtx[{v}]' for v in sources]);source=read(k,s);data=list(source[1]);data[8:10]=[.2,.8];write_weights(k,s,data);old=read(tk,ts);targetpoints=_points(ts,'object');cmds.undoInfo(openChunk=True)
 for vertex in vertices:
  nearest=min(sources,key=lambda v:((cached[v]-targetpoints[vertex]).length(),sources.index(v)));cmds.skinPercent(tk,ts+f'.vtx[{vertex}]',transformValue=list(zip(source[0],data[nearest*2:nearest*2+2])),normalize=False,zeroRemainingInfluences=True)
 wanted=read(tk,ts);cmds.undoInfo(closeChunk=True);cmds.undo();before=ids();copy_nearest_weights(nodes=[ts+f'.vtx[{v}]' for v in vertices],keep_sources=True);parity(read(tk,ts),wanted);cmds.undo();assert ids()==before;parity(read(tk,ts),old);cmds.redo();parity(read(tk,ts),wanted)
 report['passed'].append('source-brute-force-cached-object-space-nearest-live-weights-selected-only-and-uuid-undo-redo')
 fresh();m=cmds.polyCube(n='original',ch=False)[0];cmds.instance(m,n='instance');shape=cmds.listRelatives(m,s=True,f=True)[0];fail(lambda:rename_nodes(nodes=[shape],mode='prefix',text='x_'));cmds.lockNode(m,lock=True);fail(lambda:rename_nodes(nodes=[m],mode='prefix',text='x_'))
 report['passed'].append('explicit-full-path-instanced-shape-and-locked-transform-preflight')
 report['status']='passed'
except Exception:report.update(status='failed',error=traceback.format_exc())
(ROOT/'reports/validation/batch015-rename-copy.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report));maya.standalone.uninitialize()
