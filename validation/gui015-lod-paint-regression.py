import sys,json,traceback,random
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from maya import cmds
from ubik_maya_tools.host.skin_weights import skin_data,write_weights
from ubik_maya_tools.features.skin_rebinding import hold_rebind_joints,rebind_selected_weights,clear_rebind_joints,TAG
from ubik_maya_tools.features.weight_selection import _node
report=dict(status='running',passed=[],legacy_executed=False,host='Maya2025-GUI');ui_report=dict(status='running',passed=[],legacy_executed=False);window=None
def equal(a,b,tol=1e-8):assert len(a)==len(b) and all(abs(x-y)<tol for x,y in zip(a,b)),max(abs(x-y) for x,y in zip(a,b)) if a and len(a)==len(b) else (a,b)
def ids():return set(cmds.ls(long=True,uuid=True))
def read(k,s):
 fn,path,comp,j,weights=skin_data(k,s);return j,weights,list(fn.getBlendWeights(path,comp))
def scene(missing=False):
 cmds.setToolTo('selectSuperContext')
 if cmds.artAttrSkinPaintCtx('userSkinPaint',exists=True):cmds.deleteUI('userSkinPaint')
 cmds.file(new=True,force=True);cmds.selectMode(object=True);cmds.select(clear=True);root=cmds.joint(n='root',p=(-2,0,0));a=cmds.joint(n='boneA',p=(0,0,0));b=cmds.joint(n='boneB',p=(2,0,0));cmds.select(root);c=cmds.joint(n='boneC',p=(-1,2,0));cmds.select(b);end=cmds.joint(n='end',p=(2,1.5,0));j=cmds.ls([root,a,b,c,end],long=True);m=cmds.polyPlane(n='body',sx=4,sy=4,w=5,h=5,ch=False)[0];s=cmds.listRelatives(m,s=True,f=True)[0];k=cmds.skinCluster(j[:3] if missing else j,m,tsb=True,nw=0,sm=2,mi=4,omi=False)[0];ordered=skin_data(k,s)[3];rng=random.Random(573);weights=[]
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

from maya import OpenMayaUI
from ubik_maya_tools.host.qt import QtCore,QtWidgets,wrap_instance

def native_lod(m,s,k,j):
 old=read(k,s);cmds.undoInfo(openChunk=True,chunkName='nativeLodReference')
 try:
  cmds.setAttr(k+'.normalizeWeights',1)
  for joint in j:cmds.setAttr(joint+'.liw',True)
  for joint in (j[1],j[2],j[-1]):cmds.setAttr(joint+'.liw',False)
  cmds.select(m);cmds.artAttrSkinPaintCtx('referenceLod',whichTool='skinWeights');cmds.setToolTo('referenceLod');cmds.connectAttr(j[1]+'.message',k+'.paintTrans',force=True);cmds.artAttrSkinPaintCtx('referenceLod',e=True,paintattrselected='skinCluster.'+k+'.paintWeights',influence=j[1],selectedattroper='absolute',value=1.,opacity=1.,clear=True)
  for joint in j:cmds.setAttr(joint+'.liw',False)
  cmds.skinPercent(k,s,normalize=True);result=read(k,s)
 finally:cmds.setToolTo('selectSuperContext');cmds.deleteUI('referenceLod');cmds.undoInfo(closeChunk=True)
 cmds.undo();parity(read(k,s),old);cmds.select(m+'.vtx[6]');return result

def finish(error=None):
 from ubik_maya_tools.host.ikfk_events import stop_service
 stop_service()
 if window:window.close()
 cmds.setToolTo('selectSuperContext')
 report['status']=ui_report['status']='failed' if error else 'passed'
 if error:report['error']=ui_report['error']=error
 for name,data in [('batch015-lod-paint-regression.json',report),('../../work/lod-paint-regression-ui.json',ui_report)]: (ROOT/'reports/validation'/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
 cmds.quit(force=True)

def run():
 global window
 try:
  app=QtWidgets.QApplication.instance();wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide();assert str(ROOT/'src/ubik_maya_tools/host').replace('\\','/') in (cmds.optionVar(q='SafeModeAllowedlistPaths') or [])
  m,s,k,j=scene();native=native_lod(m,s,k,j);add_lod_bones(source=m,bones=[j[2]]);old=read(k,s);apply_lod_weights(remove_unused=False);parity(read(k,s),native);cmds.undo();parity(read(k,s),old);cmds.redo();parity(read(k,s),native)
  report['passed'].append('native-locked-influence-absolute-flood-reference-weight-parity-and-undo-redo')
  m,s,k,j=scene();add_lod_bones(source=m,bones=[j[2]]);cmds.connectAttr(j[2]+'.message',k+'.paintTrans',force=True);write_weights(k,s,read(k,s)[1]);cmds.artAttrSkinPaintCtx('userSkinPaint',whichTool='skinWeights');cmds.setToolTo('userSkinPaint');cmds.artAttrSkinPaintCtx('userSkinPaint',e=True,paintattrselected='skinCluster.'+k+'.paintWeights',influence=j[2],opacity=.27,radius=.63,selectedattroper='additive');cmds.selectMode(component=True);cmds.hilite(m);highlight=sorted(cmds.ls(hilite=True,long=True) or []);old=read(k,s);apply_lod_weights();assert sorted(cmds.ls(hilite=True,long=True) or [])==highlight;assert cmds.currentCtx()=='userSkinPaint';assert cmds.ls(cmds.artAttrSkinPaintCtx('userSkinPaint',q=True,influence=True),long=True)==[j[1]];cmds.undo();parity(read(k,s),old);assert sorted(cmds.ls(hilite=True,long=True) or [])==highlight;assert cmds.ls(cmds.artAttrSkinPaintCtx('userSkinPaint',q=True,influence=True),long=True)==[j[2]];cmds.redo();assert sorted(cmds.ls(hilite=True,long=True) or [])==highlight;assert cmds.ls(cmds.artAttrSkinPaintCtx('userSkinPaint',q=True,influence=True),long=True)==[j[1]]
  report['passed'].append('removed-active-painted-influence-switches-to-receiver-and-original-paint-target-undo-redo')
  finish()
 except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
