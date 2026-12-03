import sys,json,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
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
from maya import OpenMayaUI
from ubik_maya_tools.host.qt import QtCore,QtWidgets,wrap_instance
window=None;ui_report=dict(status='running',passed=[],legacy_executed=False)
def finish(error=None):
 from ubik_maya_tools.host.ikfk_events import stop_service
 stop_service()
 if window:window.close()
 cmds.setToolTo('selectSuperContext');report['status']=ui_report['status']='failed' if error else 'passed'
 if error:report['error']=ui_report['error']=error
 for name,data in [('batch015-inspection-gui.json',report),('ui015-inspection.json',ui_report)]: (ROOT/'reports/validation'/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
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
  assert len(window.registry.list_tools())>=176
  for spec in window.registry.list_tools():window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={r[0] for r in FORMS[spec.id]} and spec.id in HELP and spec.id in SOURCES
  ui_report['passed'].append('all176-native-form-parameter-help-source-registration')
  m,s,k,j=fixture();cmds.namespace(add='inspect');cmds.rename(j[0],'inspect:boneA');j=read(k,s)[0];cmds.select(m);cmds.connectAttr(j[2]+'.message',k+'.paintTrans',force=True);write_weights(k,s,read(k,s)[1]);cmds.artAttrSkinPaintCtx('inspectionPaint',whichTool='skinWeights');cmds.setToolTo('inspectionPaint');cmds.artAttrSkinPaintCtx('inspectionPaint',e=True,paintattrselected='skinCluster.'+k+'.paintWeights',influence=j[2],opacity=.32,radius=.81);app.processEvents();old=read(k,s);before=ids();cmds.flushUndo()
  def paint_state():return dict(context=cmds.currentCtx(),klass=cmds.contextInfo('inspectionPaint',c=True),nodes=cmds.artAttrSkinPaintCtx('inspectionPaint',q=True,paintNodeArray=True),target=cmds.ls(cmds.listConnections(k+'.paintTrans',s=True,d=False) or [],long=True),weights=cmds.getAttr(k+'.paintWeights'))
  report['paint_before']=paint_state();clean_unused_influences(nodes=[m]);report['paint_after']=paint_state();report['undo_name']=cmds.undoInfo(q=True,undoName=True)
  assert read(k,s)[0]==j[:2] and cmds.currentCtx()=='inspectionPaint'
  assert report['paint_after']['target']==[j[0]],report['paint_after']
  equal(cmds.getAttr(k+'.paintWeights'),[.21]*9)
  cmds.undo();report['paint_undo']=paint_state();report['undo_influences']=read(k,s)[0];report['undo_uuid_diff']=[sorted(ids()-before),sorted(before-ids())];assert ids()==before and read(k,s)[0]==j,(report['undo_influences'],report['undo_uuid_diff'])
  assert report['paint_undo']['target']==[j[2]],report['paint_undo']
  equal(read(k,s)[1],old[1]);cmds.redo();report['paint_redo']=paint_state();assert read(k,s)[0]==j[:2] and cmds.currentCtx()=='inspectionPaint';assert abs(cmds.artAttrSkinPaintCtx('inspectionPaint',q=True,opacity=True)-.32)<1e-6
  assert cmds.ls(cmds.artAttrSkinPaintCtx('inspectionPaint',q=True,influence=True),long=True)==[j[0]]
  from maya import OpenMaya as maya_om
  maya_om.MGlobal.executeCommand('setToolTo "selectSuperContext"',False,False);cmds.undo();assert read(k,s)[0]==j and cmds.currentCtx()=='selectSuperContext';cmds.redo();assert read(k,s)[0]==j[:2] and cmds.currentCtx()=='selectSuperContext'
  report['passed'].append('native-active-zero-influence-paint-cache-surviving-target-context-uuid-weight-dq-undo-redo')
  cmds.setToolTo('selectSuperContext');m,s,k,j=fixture();cmds.select(m+'.vtx[0]');tool('weight.inspect');click();assert window.result.topLevelItem(0).childCount()==4;window.widgets['positive_only'][1].setChecked(True);click();assert window.result.topLevelItem(0).childCount()==2;window.widgets['positive_only'][1].setChecked(False);window.widgets['influences'][1].setText(j[2]);window.widgets['name_filter'][1].setText('BONE2');click();assert window.result.topLevelItem(0).childCount()==1 and window.result.topLevelItem(0).child(0).text(0)=='bone2'
  ui_report['passed'].append('native-registered-zero-influence-positive-explicit-name-filter-controls-and-weight-tree')
  tool('weight.clean_unused');before=ids();old=read(k,s);cmds.flushUndo();click();assert read(k,s)[0]==j[:2] and window.result.topLevelItemCount()==2;window.undo();assert ids()==before and read(k,s)[0]==j;equal(read(k,s)[1],old[1]);cmds.redo();assert read(k,s)[0]==j[:2]
  ui_report['passed'].append('native-whole-mesh-zero-cleanup-button-complete-undo-redo')
  tool('mesh.vertex_display');cmds.select(m);oldsize=cmds.polyOptions(s,q=True,sizeVertex=True);cmds.flushUndo();window.widgets['size'][1].setValue(8.5);window.widgets['visible'][1].setChecked(True);click();assert cmds.polyOptions(s,q=True,sizeVertex=True)==[8.5];window.undo();assert cmds.polyOptions(s,q=True,sizeVertex=True)==oldsize;cmds.redo();assert cmds.polyOptions(s,q=True,sizeVertex=True)==[8.5];app.processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-inspection.png'))
  ui_report['passed'].append('native-vertex-display-size-visibility-controls-undo-redo-and-form-render')
  finish()
 except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
