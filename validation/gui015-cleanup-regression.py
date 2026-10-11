import sys,json,traceback,random
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from maya import cmds
from ubik_maya_tools.host.skin_weights import skin_data,write_weights
from ubik_maya_tools.features.skin_rebinding import hold_rebind_joints,rebind_selected_weights,clear_rebind_joints,TAG
from ubik_maya_tools.features.weight_selection import _node
report=dict(status='running',passed=[],legacy_executed=False,host='Maya2025-GUI');ui_report=dict(status='running',passed=[],legacy_executed=False);window=None
def equal(a,b,tol=1e-8):assert len(a)==len(b) and all(abs(x-y)<tol for x,y in zip(a,b)),max(abs(x-y) for x,y in zip(a,b)) if a and len(a)==len(b) else (a,b)
def ids():return set(cmds.ls(cmds.ls(long=True),uuid=True))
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

from maya import OpenMayaUI
from ubik_maya_tools.host.qt import QtCore,QtWidgets,wrap_instance

def finish(error=None):
 from ubik_maya_tools.host.ikfk_events import stop_service
 stop_service()
 if window:window.close()
 cmds.setToolTo('selectSuperContext')
 report['status']=ui_report['status']='failed' if error else 'passed'
 if error:report['error']=ui_report['error']=error
 for name,data in [('batch015-cleanup-regression-gui.json',report),('ui015-cleanup-regression.json',ui_report)]: (ROOT/'reports/validation'/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
 cmds.quit(force=True)

def run():
 global window
 try:
  app=QtWidgets.QApplication.instance();wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide();assert str(ROOT/'src/ubik_maya_tools/host').replace('\\','/') in (cmds.optionVar(q='SafeModeAllowedlistPaths') or [])
  m,s,k,j=scene();t,ts=target();native=native_bind(j[0],t,ts,(k,s),remove=True);set_seam_source(m);add_seam_targets([t]);before=ids();result=make_seam_skin(reset_targets=False);newskin=next(iter(result.clusters.values()));parity(read(newskin,ts),native);cmds.undo();assert ids()==before;cmds.redo();parity(read(newskin,ts),native)
  report['passed'].append('native-gui-seam-source-bind-copy-prune-unused-parity-and-undo-redo')
  for reset in (False,True):
   m,s,k,j=scene();t,ts=target();oldskin=cmds.skinCluster(j,t,tsb=True,nw=0,sm=2,mi=4,omi=False)[0];cmds.select(t+'.vtx[3]');set_seam_source(m);add_seam_targets([t]);cmds.connectAttr(j[0]+'.message',oldskin+'.paintTrans',force=True);write_weights(oldskin,ts,read(oldskin,ts)[1]);cmds.artAttrSkinPaintCtx('userSkinPaint',whichTool='skinWeights');cmds.setToolTo('userSkinPaint');cmds.artAttrSkinPaintCtx('userSkinPaint',e=True,paintattrselected='skinCluster.'+oldskin+'.paintWeights',influence=j[0],opacity=.27,radius=.63,selectedattroper='additive');cmds.selectMode(component=True);cmds.hilite(t);highlight=sorted(cmds.ls(hilite=True,long=True) or []);report['paint_before']={flag:cmds.artAttrSkinPaintCtx('userSkinPaint',q=True,**{flag:True}) for flag in ('paintNodeArray','influence')};old=read(oldskin,ts);result=make_seam_skin(reset_targets=reset);newskin=next(iter(result.clusters.values()));assert cmds.currentCtx()=='userSkinPaint';assert newskin in cmds.artAttrSkinPaintCtx('userSkinPaint',q=True,paintNodeArray=True).split();assert sorted(cmds.ls(hilite=True,long=True) or [])==highlight;after=read(newskin,ts);cmds.undo();parity(read(oldskin,ts),old);assert oldskin in cmds.artAttrSkinPaintCtx('userSkinPaint',q=True,paintNodeArray=True).split();assert sorted(cmds.ls(hilite=True,long=True) or [])==highlight;cmds.redo();parity(read(newskin,ts),after);assert newskin in cmds.artAttrSkinPaintCtx('userSkinPaint',q=True,paintNodeArray=True).split();assert abs(cmds.artAttrSkinPaintCtx('userSkinPaint',q=True,opacity=True)-.27)<1e-6 and abs(cmds.artAttrSkinPaintCtx('userSkinPaint',q=True,radius=True)-.63)<1e-6
  report['passed'].append('existing-user-paint-target-context-and-component-highlight-retained-for-history-preserve-and-skin-replacement-undo-redo')
  from ubik_maya_tools.ui.window import ToolWindow
  from ubik_maya_tools.ui.forms import FORMS,HELP,SOURCES
  secondary=next((sc for sc in app.screens() if sc!=app.primaryScreen()),None);area=(secondary or app.primaryScreen()).availableGeometry();window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
  if not secondary:window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
  ui_report['display_mode']='secondary-monitor' if secondary else 'hidden-widget-rendering-no-secondary-monitor';window.move(area.x(),area.y()+area.height()//2);window.resize(min(1100,area.width()),min(1000,area.height()//2));window.show();assert len(window.registry.list_tools())==173
  for spec in window.registry.list_tools():window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={row[0] for row in FORMS[spec.id]} and spec.id in HELP and spec.id in SOURCES
  ui_report['passed'].append('all173-native-form-parameter-help-source-registration')
  def tool(name):window.choose_tool('kk.slider');window.choose_tool(name)
  def apply():window.apply.click();assert not window.status.text().startswith('工具未完成'),window.status.text()
  m,s,k,j=scene();t,ts=target();tool('skin.bind_hierarchy');cmds.select(j[-1]);window.source_loaders['root'].click();window.widgets['max_influences'][1].setValue(4);window.widgets['method'][1].setCurrentIndex(2);cmds.select(t);before=ids();apply();newskin=cmds.ls(type='skinCluster')[-1];assert cmds.getAttr(newskin+'.skinningMethod')==2;window.undo();assert ids()==before;cmds.redo();assert len(cmds.ls(type='skinCluster'))==2
  ui_report['passed'].append('native-hierarchy-root-loader-method-and-maximum-controls-undo-redo')
  m,s,k,j=scene();t,ts=target();tool('skin.bind_source');cmds.select(m);window.source_loaders['source'].click();cmds.select(t);apply();assert len(cmds.ls(type='skinCluster'))==2;window.undo();assert len(cmds.ls(type='skinCluster'))==1;cmds.redo();assert len(cmds.ls(type='skinCluster'))==2
  ui_report['passed'].append('native-source-bind-copy-preset-button-loader-and-undo-redo')
  m,s,k,j=scene();t,ts=target();u,us=target('second');tool('skin.seam_source');cmds.select(m);window.source_loaders['source'].click();apply();tool('skin.seam_add');cmds.select(t,u);window.source_loaders['targets'].click();apply();assert _load()[-1]==[ts,us];tool('skin.seam_remove');cmds.select(u);apply();assert _load()[-1]==[ts];tool('skin.seam_inspect');apply();assert window.result.topLevelItemCount()==1;tool('skin.seam_clear');apply();assert not _load()[-1];window.undo();assert _load()[-1]==[ts];window.widgets['clear_source'][1].setChecked(True);apply();assert not _node(TAG);window.undo();assert _load()[-1]==[ts]
  ui_report['passed'].append('native-seam-source-target-list-add-remove-inspect-clear-source-option-and-record-undo')
  tool('skin.seam_make');window.widgets['reset_targets'][1].setChecked(False);window.widgets['clear_targets'][1].setChecked(False);before=ids();apply();assert _load()[-1]==[ts];window.undo();assert ids()==before;cmds.redo();assert len(cmds.ls(type='skinCluster'))==2;clear_seam_targets(clear_source=True);window.apply.click();assert window.status.text().startswith('工具未完成');set_seam_source(m);add_seam_targets([u]);tool('skin.seam_make');apply();assert not _load()[-1];window.resize(640,min(750,area.height()//2));app.processEvents();window.resize(min(1100,area.width()),min(1000,area.height()//2));app.processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-seams-cleanup-regression.png'))
  ui_report['passed'].append('native-seam-reset-and-clear-controls-batch-undo-default-execution-feedback-render')
  finish()
 except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
