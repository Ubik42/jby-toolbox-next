import sys,json,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features.skin_inspection import clean_unused_influences,set_vertex_display
from ubik_maya_tools.host.skin_weights import skin_data,write_weights
report=dict(status='running',passed=[],legacy_executed=False)
def ids():return set(cmds.ls(cmds.ls(long=True),uuid=True))
def equal(a,b):assert len(a)==len(b) and all(abs(x-y)<1e-8 for x,y in zip(a,b)),(a,b)
def fixture():
 cmds.file(new=True,f=True);j=[]
 for i in range(4):cmds.select(clear=True);j.append(cmds.joint(n='bone'+str(i),p=(i,0,0)))
 m=cmds.polyPlane(n='body',sx=2,sy=2,ch=False)[0];s=cmds.listRelatives(m,s=True,f=True)[0];k=cmds.skinCluster(j,m,tsb=True,nw=0,sm=2,omi=False)[0];write_weights(k,s,[.21,.34,0.,0.]*9,blend_weights=[.42]*9);cmds.select(m+'.vtx[0]');cmds.flushUndo();return m,s,k,cmds.ls(j,long=True)
def read(k,s):
 fn,p,c,j,w=skin_data(k,s);return j,w,list(fn.getBlendWeights(p,c)),[fn.indexForInfluenceObject(x) for x in fn.influenceObjects()]
def fail(call):
 before=ids()
 try:call()
 except (ValueError,RuntimeError):assert ids()==before;return
 raise AssertionError('Expected error')
try:
 m,s,k,j=fixture();old=read(k,s);before=ids();result=clean_unused_influences();assert len(result.changed)==2;new=read(k,s);assert new[0]==j[:2];equal(new[1],[.21,.34]*9);equal(new[2],old[2]);assert all(cmds.objExists(x) for x in j) and ids()==before;cmds.undo();assert read(k,s)[0]==old[0] and read(k,s)[3]==old[3];equal(read(k,s)[1],old[1]);equal(read(k,s)[2],old[2]);cmds.redo();equal(read(k,s)[1],new[1]);assert read(k,s)[0]==new[0]
 report['passed'].append('whole-mesh-zero-removal-raw-mass-physical-logical-indices-skeleton-dq-uuid-undo-redo')
 m,s,k,j=fixture();data=[.21,.34,0.,0.]*9;data[-1]=.1;write_weights(k,s,data,blend_weights=[.42]*9);cmds.setAttr(j[2]+'.liw',True);before=read(k,s);cmds.flushUndo();r=clean_unused_influences(nodes=[m+'.vtx[0]']);assert not r.changed and j[2] in r.skipped and read(k,s)[0]==before[0];equal(read(k,s)[1],before[1])
 report['passed'].append('selected-vertex-reads-all-vertices-and-retains-locked-zero-plus-elsewhere-nonzero')
 m,s,k,j=fixture();write_weights(k,s,[0.]*36,blend_weights=[.42]*9);cmds.flushUndo();r=clean_unused_influences();assert len(r.changed)==3 and len(read(k,s)[0])==1;equal(read(k,s)[1],[0.]*9);cmds.undo();assert len(read(k,s)[0])==4
 report['passed'].append('all-zero-model-retains-one-influence-and-complete-undo')
 m,s,k,j=fixture();cmds.setAttr(j[0]+'.rotateZ',28);cmds.setAttr(j[1]+'.translateY',1.5);points=[cmds.xform(m+f'.vtx[{i}]',q=True,ws=True,t=True) for i in range(9)];cmds.flushUndo();clean_unused_influences()
 for i in range(9):equal(cmds.xform(m+f'.vtx[{i}]',q=True,ws=True,t=True),points[i])
 cmds.undo();cmds.redo()
 for i in range(9):equal(cmds.xform(m+f'.vtx[{i}]',q=True,ws=True,t=True),points[i])
 report['passed'].append('posed-raw-weight-and-blended-skin-world-deformation-preserved')
 import ubik_maya_tools.features.skin_inspection as feature
 m,s,k,j=fixture();t=cmds.polyPlane(n='second',sx=2,sy=2,ch=False)[0];ts=cmds.listRelatives(t,s=True,f=True)[0];tk=cmds.skinCluster(j,t,tsb=True,nw=0,sm=2)[0];write_weights(tk,ts,[.21,.34,0.,0.]*9,blend_weights=[.63]*9);a,b=read(k,s),read(tk,ts);before=ids();cmds.flushUndo();old=feature.write_weights;calls=[0]
 def injected(*args,**kwargs):
  calls[0]+=1
  if calls[0]==3:raise RuntimeError('Injected second target failure')
  return old(*args,**kwargs)
 feature.write_weights=injected
 try:fail(lambda:clean_unused_influences(nodes=[m,t]));equal(read(k,s)[1],a[1]);equal(read(tk,ts)[1],b[1]);equal(read(k,s)[2],a[2]);assert read(k,s)[0]==a[0] and ids()==before
 finally:feature.write_weights=old
 report['passed'].append('second-model-failure-restores-influence-layout-weights-dq-and-all-node-identities')
 m,s,k,j=fixture();cmds.setAttr(k+'.paintWeights',lock=True);old=read(k,s);fail(lambda:clean_unused_influences());equal(read(k,s)[1],old[1]);cmds.setAttr(k+'.paintWeights',lock=False);cmds.setAttr(k+'.weightList[0].weights[0]',lock=True);fail(lambda:clean_unused_influences());cmds.setAttr(k+'.weightList[0].weights[0]',lock=False);cmds.instance(m,n='instance');fail(lambda:clean_unused_influences(nodes=[m]))
 report['passed'].append('paint-cache-weight-plug-and-explicit-shape-instance-preflight')
 m,s,k,j=fixture();old=read(k,s);oldsize=cmds.polyOptions(s,q=True,sizeVertex=True);oldvisible=cmds.polyOptions(s,q=True,displayVertex=True);before=ids();cmds.flushUndo();set_vertex_display(size=7.5,visible=True);assert cmds.polyOptions(s,q=True,sizeVertex=True)==[7.5] and cmds.polyOptions(s,q=True,displayVertex=True)==[True];equal(read(k,s)[1],old[1]);assert ids()==before;cmds.undo();assert cmds.polyOptions(s,q=True,sizeVertex=True)==oldsize and cmds.polyOptions(s,q=True,displayVertex=True)==oldvisible;cmds.redo();assert cmds.polyOptions(s,q=True,sizeVertex=True)==[7.5]
 report['passed'].append('native-polyOptions-selected-model-display-size-visibility-weights-and-undo-redo')
 m,s,k,j=fixture();fail(lambda:set_vertex_display(size=float('nan')));fail(lambda:set_vertex_display(size=-1));cmds.lockNode(m,lock=True);fail(lambda:set_vertex_display());cmds.lockNode(m,lock=False);bare=cmds.polyPlane(ch=False)[0];set_vertex_display(size=4,visible=False,nodes=[bare]);assert cmds.polyOptions(bare,q=True,sizeVertex=True)==[4.] and cmds.polyOptions(bare,q=True,displayVertex=True)==[False]
 report['passed'].append('invalid-size-locked-model-preflight-and-unskinned-mesh-display-support')
 from ubik_maya_tools.features.skin_editing import inspect_weights
 m,s,k,j=fixture();before=read(k,s);all_rows=inspect_weights();assert len(next(iter(all_rows.weights.values()))['influences'])==4;subset=inspect_weights(positive_only=True);row=next(iter(subset.weights.values()));assert len(row['influences'])==2 and abs(row['total']-.55)<1e-9;subset=inspect_weights(influences=[j[2]],name_filter='BONE2');assert list(next(iter(subset.weights.values()))['influences'])==[j[2]];fail(lambda:inspect_weights(influences=[m]));equal(read(k,s)[1],before[1]);assert read(k,s)[0]==before[0]
 report['passed'].append('registered-zero-influence-display-positive-and-explicit-name-filters-retain-complete-totals-and-scene')
 report['status']='passed'
except Exception:report.update(status='failed',error=traceback.format_exc())
(ROOT/'reports/validation/batch015-inspection.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report));maya.standalone.uninitialize()
