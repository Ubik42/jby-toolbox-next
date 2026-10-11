import sys,json,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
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
from maya import OpenMayaUI
from ubik_maya_tools.host.qt import QtCore,QtWidgets,wrap_instance
window=None;ui_report=dict(status='running',passed=[],legacy_executed=False)
def finish(error=None):
 from ubik_maya_tools.host.ikfk_events import stop_service
 stop_service()
 if window:window.close()
 cmds.setToolTo('selectSuperContext');report['status']=ui_report['status']='failed' if error else 'passed'
 if error:report['error']=ui_report['error']=error
 for name,data in [('batch015-cleanup-gui.json',report),('ui015-cleanup.json',ui_report)]: (ROOT/'reports/validation'/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
 cmds.quit(force=True)
def tool(name):window.choose_tool('kk.slider');window.choose_tool(name)
def click():window.apply.click();assert not window.status.text().startswith('工具未完成'),window.status.text()
def run():
 global window
 try:
  from ubik_maya_tools.ui.window import ToolWindow
  from ubik_maya_tools.ui.forms import FORMS,HELP,SOURCES
  app=QtWidgets.QApplication.instance();wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide();secondary=next((s for s in app.screens() if s!=app.primaryScreen()),None);area=(secondary or app.primaryScreen()).availableGeometry();window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
  if not secondary:window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
  ui_report['display_mode']='secondary-monitor' if secondary else 'hidden-widget-rendering-no-secondary-monitor';window.move(area.x(),area.y()+area.height()//2);window.resize(min(1100,area.width()),min(1000,area.height()//2));window.show()
  assert len(window.registry.list_tools())==173
  for spec in window.registry.list_tools():window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={r[0] for r in FORMS[spec.id]} and spec.id in HELP and spec.id in SOURCES
  ui_report['passed'].append('all173-native-form-parameter-help-source-registration')
  m,s,k,j=fixture();add_lod_bones(source=m,bones=[j[1]]);cmds.select(m);cmds.artAttrSkinPaintCtx('cleanupPaint');cmds.artAttrSkinPaintCtx('cleanupPaint',e=True,paintattrselected='skinCluster.'+k+'.weights',influence=j[1]);cmds.setToolTo('cleanupPaint');cmds.artAttrSkinPaintCtx('cleanupPaint',e=True,opacity=.29,radius=.61);before=ids();old=read(k,s);cmds.flushUndo();apply_lod_weights(delete_bones=True);assert cmds.currentCtx()=='cleanupPaint' and not cmds.objExists('branch');cmds.undo();assert ids()==before;equal(read(k,s)[1],old[1]);equal(read(k,s)[2],old[2]);assert cmds.currentCtx()=='cleanupPaint';cmds.redo();assert not cmds.objExists('branch') and cmds.currentCtx()=='cleanupPaint';assert abs(cmds.artAttrSkinPaintCtx('cleanupPaint',q=True,opacity=True)-.29)<1e-6
  report['passed'].append('active-target-paint-self-lod-branch-deletion-full-uuid-weight-dq-undo-redo')
  cmds.setToolTo('selectSuperContext');m,s,k,j=fixture();t,ts=target();set_seam_source(m);add_seam_targets([t]);cmds.select(m);cmds.deleteUI('cleanupPaint');cmds.artAttrSkinPaintCtx('cleanupPaint');cmds.artAttrSkinPaintCtx('cleanupPaint',e=True,paintattrselected='skinCluster.'+k+'.weights',influence=j[0]);cmds.setToolTo('cleanupPaint');app.processEvents();report['source_paint_preflight']=dict(context=cmds.currentCtx(),context_class=cmds.contextInfo(cmds.currentCtx(),c=True),paint_nodes=cmds.artAttrSkinPaintCtx('cleanupPaint',q=True,paintNodeArray=True),source_skin=k);before=ids();old=read(k,s)
  try:make_seam_skin(delete_source=True)
  except ValueError:pass
  else:raise AssertionError('Expected painting source rejection')
  assert ids()==before;equal(read(k,s)[1],old[1]);assert cmds.currentCtx()=='cleanupPaint';cmds.setToolTo('selectSuperContext')
  report['passed'].append('active-source-paint-delete-preflight-retains-context-weight-and-scene')
  m,s,k,j=fixture();t,ts=target();add_lod_bones(source=m,bones=[j[1]]);before=ids();cmds.flushUndo();tool('weight.lod_apply');window.widgets['target'][1].setText(t)
  for key in ('delete_bones','delete_source','clean_materials'):window.widgets[key][1].setChecked(True)
  click();assert not cmds.objExists(m) and not cmds.objExists('branch');window.undo();assert ids()==before;cmds.redo();assert not cmds.objExists(m)
  ui_report['passed'].append('native-lod-three-cleanup-options-source-and-branch-deletion-single-undo-redo')
  m,s,k,j=fixture();t,ts=target();set_seam_source(m);add_seam_targets([t]);before=ids();cmds.flushUndo();tool('skin.seam_make');window.widgets['delete_source'][1].setChecked(True);window.widgets['clean_materials'][1].setChecked(True);click();assert not cmds.objExists(m);window.undo();assert ids()==before;cmds.redo();assert not cmds.objExists(m)
  ui_report['passed'].append('native-gore-source-material-options-complete-undo-redo')
  m,s,k,j=fixture();add_lod_bones(source=m,bones=[j[1]]);tool('weight.lod_apply');window.widgets['delete_source'][1].setChecked(True);window.apply.click();assert window.status.text().startswith('工具未完成') and cmds.objExists(m);window.widgets['delete_source'][1].setChecked(False);app.processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-cleanup.png'))
  ui_report['passed'].append('native-self-source-error-feedback-and-cleanup-form-render')
  finish()
 except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
