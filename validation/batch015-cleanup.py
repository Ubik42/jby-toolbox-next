import sys,json,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import maya.standalone
maya.standalone.initialize(name='python')
from maya import cmds
from ubik_maya_tools.features.skin_lod import add_lod_bones,apply_lod_weights,TAG as LOD
from ubik_maya_tools.features.skin_seams import set_seam_source,add_seam_targets,make_seam_skin,TAG as SEAM
from ubik_maya_tools.features.weight_selection import _node
from ubik_maya_tools.host.skin_weights import skin_data,write_weights
report=dict(status='running',passed=[],legacy_executed=False)
def ids():return set(cmds.ls(cmds.ls(long=True),uuid=True))
def equal(a,b):assert len(a)==len(b) and all(abs(x-y)<1e-8 for x,y in zip(a,b)),(a,b)
def fixture():
 cmds.file(new=True,f=True);cmds.select(clear=True);root=cmds.joint(n='root',p=(-2,0,0));branch=cmds.joint(n='branch',p=(0,0,0));end=cmds.joint(n='end',p=(2,0,0));j=cmds.ls([root,branch,end],long=True);m=cmds.polyPlane(n='body',sx=2,sy=2,ch=False)[0];s=cmds.listRelatives(m,s=True,f=True)[0];k=cmds.skinCluster(j,m,tsb=True,nw=0,sm=2)[0];write_weights(k,s,[.2,.3,.5]*9,blend_weights=[.42]*9);cmds.select(m);return m,s,k,j
def target(name='target'):
 m=cmds.polyPlane(n=name,sx=2,sy=2,ch=False)[0];return m,cmds.listRelatives(m,s=True,f=True)[0]
def read(k,s):
 fn,p,c,j,w=skin_data(k,s);return j,w,list(fn.getBlendWeights(p,c))
def fails(call):
 before=ids()
 try:call()
 except (ValueError,RuntimeError):assert ids()==before;return
 raise AssertionError('Expected failure')
try:
 m,s,k,j=fixture();add_lod_bones(source=m,bones=[j[1]]);before=ids();old=read(k,s);cmds.flushUndo();apply_lod_weights(delete_bones=True);assert not cmds.objExists('branch') and not _node(LOD);equal(read(k,s)[1],[1.]*9);equal(read(k,s)[2],old[2]);cmds.undo();assert ids()==before;equal(read(k,s)[1],old[1]);cmds.redo();assert not cmds.objExists('branch');equal(read(k,s)[1],[1.]*9)
 report['passed'].append('self-lod-delete-whole-branch-record-and-complete-uuid-weight-dq-undo-redo')
 m,s,k,j=fixture();t,ts=target();add_lod_bones(source=m,bones=[j[1]]);unused=cmds.shadingNode('lambert',asShader=True,n='unused');used=cmds.shadingNode('lambert',asShader=True,n='used');sg=cmds.sets(renderable=True,noSurfaceShader=True,empty=True);cmds.connectAttr(used+'.outColor',sg+'.surfaceShader');cmds.sets(t,e=True,forceElement=sg);before=ids();old=read(k,s);cmds.flushUndo();apply_lod_weights(target=t,delete_bones=True,delete_source=True,clean_materials=True);assert not cmds.objExists(m) and not cmds.objExists('branch') and not cmds.objExists(unused) and cmds.objExists(used);tk=cmds.ls(type='skinCluster')[0];equal(read(tk,ts)[1],[1.]*9);cmds.undo();assert ids()==before;equal(read(k,s)[1],old[1]);equal(read(k,s)[2],old[2]);cmds.redo();assert not cmds.objExists(m)
 report['passed'].append('separate-lod-source-branch-unused-material-delete-assigned-preserve-single-undo-redo')
 m,s,k,j=fixture();t,ts=target();add_lod_bones(source=m,bones=[j[1]]);fails(lambda:apply_lod_weights(target=t,delete_bones=True));other,os=target('other');cmds.skinCluster(j,other,tsb=True);fails(lambda:apply_lod_weights(target=t,delete_bones=True,delete_source=True));fails(lambda:apply_lod_weights(delete_source=True))
 report['passed'].append('source-kept-other-skin-consumer-and-self-source-deletion-preflight')
 m,s,k,j=fixture();t,ts=target();add_lod_bones(source=m,bones=[j[1]]);cmds.lockNode(j[-1],lock=True);fails(lambda:apply_lod_weights(delete_bones=True));cmds.lockNode(j[-1],lock=False);child=cmds.createNode('transform',n='child',p=m);fails(lambda:apply_lod_weights(target=t,delete_source=True));cmds.delete(child);cmds.lockNode(m,lock=True);fails(lambda:apply_lod_weights(target=t,delete_source=True))
 report['passed'].append('locked-hierarchy-source-and-source-child-preflight')
 m,s,k,j=fixture();t,ts=target();u,us=target('second');set_seam_source(m);add_seam_targets([t,u]);unused=cmds.shadingNode('lambert',asShader=True,n='unused');before=ids();old=read(k,s);cmds.flushUndo();r=make_seam_skin(delete_source=True,clean_materials=True);assert len(r.changed)==2 and not cmds.objExists(m) and not _node(SEAM) and not cmds.objExists(unused)
 for parent,skin in r.clusters.items():assert len(cmds.skinCluster(skin,q=True,inf=True))==3
 cmds.undo();assert ids()==before;equal(read(k,s)[1],old[1]);equal(read(k,s)[2],old[2]);cmds.redo();assert not cmds.objExists(m)
 report['passed'].append('two-gore-targets-delete-source-material-record-and-full-uuid-undo-redo')
 m,s,k,j=fixture();t,ts=target();set_seam_source(m);add_seam_targets([t]);before=ids();cmds.flushUndo();make_seam_skin(clean_materials=True);assert cmds.objExists(m) and _node(SEAM);cmds.undo();assert ids()==before
 report['passed'].append('gore-default-source-retention-material-only-cleanup-undo')
 import ubik_maya_tools.features.scene_preparation as prep
 original_clean=prep.clean_unused_materials
 def injected(*a,**kw):original_clean(*a,**kw);raise RuntimeError('Injected post-delete cleanup failure')
 for kind in ('lod','gore'):
  m,s,k,j=fixture();t,ts=target();unused=cmds.shadingNode('lambert',asShader=True,n='unused');old=read(k,s)
  if kind=='lod':add_lod_bones(source=m,bones=[j[1]]);call=lambda:apply_lod_weights(target=t,delete_source=True,delete_bones=True,clean_materials=True)
  else:set_seam_source(m);add_seam_targets([t]);call=lambda:make_seam_skin(delete_source=True,clean_materials=True)
  before=ids();cmds.flushUndo();prep.clean_unused_materials=injected
  try:fails(call);equal(read(k,s)[1],old[1]);equal(read(k,s)[2],old[2])
  finally:prep.clean_unused_materials=original_clean
 report['passed'].append('lod-and-gore-failure-after-deletion-restores-all-nodes-weights-and-source-record')
 m,s,k,j=fixture();t,ts=target();set_seam_source(m);add_seam_targets([t]);record=_node(SEAM);cmds.lockNode(record,lock=True);fails(lambda:make_seam_skin(delete_source=True));cmds.lockNode(record,lock=False);instance=cmds.instance(m,n='instance')[0];fails(lambda:make_seam_skin(delete_source=True))
 report['passed'].append('locked-tool-record-and-instanced-source-deletion-preflight')
 m,s,k,j=fixture();add_lod_bones(source=m,bones=[j[1]]);cmds.instance(j[1],n='branchInstance');fails(lambda:apply_lod_weights(delete_bones=True))
 report['passed'].append('explicit-removed-joint-hierarchy-instance-preflight')
 for kind in ('lod','gore'):
  m,s,k,j=fixture();t,ts=target();cmds.setAttr(j[0]+'.rotateZ',23);cmds.setAttr(j[1]+'.rotateY',31)
  if kind=='lod':add_lod_bones(source=m,bones=[j[1]]);call=lambda cleanup:apply_lod_weights(target=t,delete_source=cleanup,delete_bones=cleanup)
  else:set_seam_source(m);add_seam_targets([t]);call=lambda cleanup:make_seam_skin(delete_source=cleanup)
  cmds.flushUndo();call(False);expected=[cmds.xform(t+f'.vtx[{v}]',q=True,ws=True,t=True) for v in range(9)];cmds.undo();before=ids();call(True)
  for v in range(9):equal(cmds.xform(t+f'.vtx[{v}]',q=True,ws=True,t=True),expected[v])
  cmds.undo();assert ids()==before;cmds.redo()
  for v in range(9):equal(cmds.xform(t+f'.vtx[{v}]',q=True,ws=True,t=True),expected[v])
 report['passed'].append('posed-lod-and-gore-actual-world-deformation-equals-retained-source-reference-and-redo')
 report['status']='passed'
except Exception:report.update(status='failed',error=traceback.format_exc())
(ROOT/'reports/validation/batch015-cleanup.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report));maya.standalone.uninitialize()
