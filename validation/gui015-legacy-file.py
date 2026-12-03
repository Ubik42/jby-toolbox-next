import sys,json,traceback,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from maya import cmds,OpenMayaUI
from ubik_maya_tools.host.qt import QtCore,QtWidgets,wrap_instance
from ubik_maya_tools.host.skin_weights import skin_data,write_weights
report=dict(status='running',passed=[],legacy_executed=False);window=None
folder=ROOT/'local/legacy-vertex'
def finish(error=None):
 from ubik_maya_tools.host.ikfk_events import stop_service
 stop_service()
 if window:window.close()
 cmds.setToolTo('selectSuperContext');report['status']='failed' if error else 'passed'
 if error:report['error']=error
 (ROOT/'reports/validation/ui015-legacy-file.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');cmds.quit(force=True)
def tool(name):window.choose_tool('kk.slider');window.choose_tool(name)
def click():window.apply.click();assert not window.status.text().startswith('工具未完成'),window.status.text()
def equal(a,b):assert len(a)==len(b) and all(abs(x-y)<1e-8 for x,y in zip(a,b)),(a,b)
def run():
 global window
 try:
  from ubik_maya_tools.ui.window import ToolWindow
  from ubik_maya_tools.ui.forms import FORMS,HELP,SOURCES
  from ubik_maya_tools.features.weight_files import read_weight_file
  app=QtWidgets.QApplication.instance();wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide();secondary=next((s for s in app.screens() if s!=app.primaryScreen()),None);area=(secondary or app.primaryScreen()).availableGeometry();window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
  if not secondary:window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
  report['display_mode']='secondary-monitor' if secondary else 'hidden-widget-rendering-no-secondary-monitor';window.move(area.x(),area.y()+area.height()//2);window.resize(min(1100,area.width()),min(1000,area.height()//2));window.show()
  assert len(window.registry.list_tools())>=173
  for spec in window.registry.list_tools():window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={r[0] for r in FORMS[spec.id]} and spec.id in HELP and spec.id in SOURCES
  report['passed'].append('all173-native-form-parameter-help-source-registration')
  cmds.file(new=True,f=True);source=folder/'PyMEL.VertexWeight';target=folder/'gui-converted.json';tool('weight.convert_file');opened=QtWidgets.QFileDialog.getOpenFileName;saved=QtWidgets.QFileDialog.getSaveFileName;calls=[]
  QtWidgets.QFileDialog.getOpenFileName=lambda *args:(calls.append(args) or str(source),'');QtWidgets.QFileDialog.getSaveFileName=lambda *args:(str(target),'')
  try:window.source_loaders['path'].click();window.source_loaders['destination'].click();assert '*.VertexWeight' in calls[0][-1]
  finally:QtWidgets.QFileDialog.getOpenFileName=opened;QtWidgets.QFileDialog.getSaveFileName=saved
  window.widgets['overwrite'][1].setChecked(True);click();assert read_weight_file(target)==read_weight_file(source);window.widgets['overwrite'][1].setChecked(False);old=target.read_bytes();window.apply.click();assert window.status.text().startswith('工具未完成') and target.read_bytes()==old
  report['passed'].append('native-file-buttons-legacy-filter-convert-without-scene-and-overwrite-feedback')
  tool('weight.file_info');window.widgets['path'][1].setText(str(source));click();assert window.result.topLevelItemCount()==2 and window.result.topLevelItem(0).childCount()==2
  report['passed'].append('native-legacy-file-model-and-influence-tree-without-selection')
  cmds.namespace(add='rig');j=[]
  for n in ('a','b'):cmds.select(clear=True);j.append(cmds.joint(n='rig:'+n))
  m=cmds.polyPlane(n='target',sx=2,sy=2,ch=False)[0];s=cmds.listRelatives(m,s=True,f=True)[0];k=cmds.skinCluster(list(reversed(j)),m,tsb=True,nw=0,sm=2)[0];write_weights(k,s,[.8,.2]*9,blend_weights=[.42]*9);cmds.select(m+'.vtx[0]');cmds.flushUndo();tool('weight.import');window.widgets['path'][1].setText(str(source));click();equal(skin_data(k,s)[-1][:2],[.77,.23]);equal(skin_data(k,s)[-1][2:],[.8,.2]*8);window.undo();equal(skin_data(k,s)[-1],[.8,.2]*9);cmds.redo();equal(skin_data(k,s)[-1][:2],[.77,.23]);fn,p,c,js,w=skin_data(k,s);equal(list(fn.getBlendWeights(p,c)),[.42]*9)
  bad=folder/'gui-invalid.VertexWeight';bad.write_bytes(b'cos\nsystem\n(Vecho bad\ntR.');before=skin_data(k,s)[-1];window.widgets['path'][1].setText(str(bad));window.apply.click();assert window.status.text().startswith('工具未完成');equal(skin_data(k,s)[-1],before)
  report['passed'].append('native-legacy-import-selected-vertex-dq-undo-redo-and-rejected-file-feedback')
  tool('weight.convert_file');window.widgets['path'][1].setText(str(source));window.widgets['destination'][1].setText(str(target));app.processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-legacy-file.png'));report['passed'].append('native-legacy-conversion-form-render')
  finish()
 except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
