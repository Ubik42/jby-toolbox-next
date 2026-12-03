import sys,json,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from maya import cmds
from ubik_maya_tools.host.qt import QtCore,QtWidgets
from ubik_maya_tools.features.scene_preparation import *
from ubik_maya_tools.host.skin_weights import skin_data
report=dict(status='running',passed=[],legacy_executed=False,host='Maya2025-GUI');ui_report=dict(status='running',passed=[],legacy_executed=False);window=None
def ids():return set(cmds.ls(cmds.ls(long=True),uuid=True))
def equal(a,b):assert len(a)==len(b) and all(abs(x-y)<1e-6 for x,y in zip(a,b)),(a,b)
def points(n):return cmds.xform(n+'.vtx[*]',q=True,ws=True,t=True)
def fresh():cmds.setToolTo('selectSuperContext');cmds.file(new=True,f=True);cmds.selectMode(object=True);cmds.select(clear=True)
def skinned():
 fresh();a=cmds.joint(n='root',p=(-1,0,0));b=cmds.joint(n='end',p=(1,0,0));m,h=cmds.polyPlane(n='mesh',sx=3,sy=3);k=cmds.skinCluster([a,b],m,tsb=True)[0];s=cmds.listRelatives(m,s=True,ni=True,f=True)[0];cmds.setAttr(b+'.rz',20);cmds.select(m);cmds.flushUndo();return m,s,k,h
def finish(error=None):
 from ubik_maya_tools.host.ikfk_events import stop_service
 stop_service()
 if window:window.close()
 cmds.setToolTo('selectSuperContext');report['status']=ui_report['status']='failed' if error else 'passed'
 if error:report['error']=ui_report['error']=error
 for name,data in [('batch015-preparation-gui.json',report),('ui015-preparation.json',ui_report)]: (ROOT/'reports/validation'/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
 cmds.quit(force=True)
def run():
 global window
 try:
  app=QtWidgets.QApplication.instance()
  for widget in app.topLevelWidgets():
   if widget.objectName()=='MayaWindow':widget.hide()
  m,s,k,h=skinned();before=ids();wanted=points(m);weights=skin_data(k,s)[4];prepare_meshes();equal(points(m),wanted);equal(skin_data(k,s)[4],weights);assert cmds.objExists(k) and not cmds.objExists(h);cmds.undo();assert ids()==before;cmds.redo();equal(points(m),wanted);equal(skin_data(k,s)[4],weights)
  report['passed'].append('native-gui-skin-non-deformer-history-real-world-geometry-weight-and-uuid-undo-redo')
  fresh();u=cmds.createNode('unknown',n='missing');n=cmds.createNode('network',n='keep');cmds.addAttr(n,ln='source',at='message');cmds.connectAttr(u+'.message',n+'.source');cmds.lockNode(u,lock=True);before=ids();remove_unknown_nodes();assert not cmds.objExists(u) and cmds.objExists(n);cmds.undo();assert ids()==before and cmds.lockNode(u,q=True,lock=True)==[True] and cmds.isConnected(u+'.message',n+'.source');cmds.redo();assert cmds.objExists(n)
  report['passed'].append('native-gui-unknown-connected-network-retention-and-original-uuid-lock-connection-undo-redo')
  from ubik_maya_tools.ui.window import ToolWindow
  from ubik_maya_tools.ui.forms import FORMS,HELP,SOURCES
  secondary=next((sc for sc in app.screens() if sc!=app.primaryScreen()),None);area=(secondary or app.primaryScreen()).availableGeometry();window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
  if not secondary:window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
  ui_report['display_mode']='secondary-monitor' if secondary else 'hidden-widget-rendering-no-secondary-monitor';window.move(area.x(),area.y()+area.height()//2);window.resize(min(1100,area.width()),min(1000,area.height()//2));window.show();assert len(window.registry.list_tools())>=172
  for spec in window.registry.list_tools():window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={row[0] for row in FORMS[spec.id]} and spec.id in HELP and spec.id in SOURCES
  ui_report['passed'].append('all172-native-form-parameter-help-source-registration')
  def tool(name):window.choose_tool('kk.slider');window.choose_tool(name)
  def apply():window.apply.click();assert not window.status.text().startswith('工具未完成'),window.status.text()
  fresh();j=cmds.joint(n='joint',p=(1,2,3));cmds.addAttr(j,ln='custom',at='double');cmds.setAttr(j+'.custom',2.4);cmds.select(j);tool('joint.scale_positions');window.widgets['factor'][1].setValue(-2);apply();equal(cmds.getAttr(j+'.translate')[0],(-2,-4,-6));window.undo();equal(cmds.getAttr(j+'.translate')[0],(1,2,3));cmds.redo();tool('joint.inspect_custom');apply();assert window.result.topLevelItemCount()==1;tool('joint.clear_custom');apply();assert not cmds.objExists(j+'.custom');window.undo();assert cmds.getAttr(j+'.custom')==2.4;cmds.redo();assert not cmds.objExists(j+'.custom')
  ui_report['passed'].append('native-joint-position-factor-custom-attribute-inspection-deletion-and-undo-controls')
  fresh();u=cmds.createNode('unknown',n='missing');tool('scene.inspect_unknown');apply();assert window.result.topLevelItemCount()==1;tool('scene.remove_unknown');apply();assert not cmds.objExists(u);window.undo();assert cmds.objExists(u);cmds.redo();assert not cmds.objExists(u)
  ui_report['passed'].append('native-scene-unknown-node-inspection-deletion-result-and-undo')
  m,s,k,h=skinned();tool('mesh.inspect_preparation');apply();assert window.result.topLevelItemCount()==1;tool('mesh.prepare');apply();assert cmds.objExists(k) and not cmds.objExists(h);window.undo();assert cmds.objExists(h);window.widgets['remove_deformers'][1].setChecked(True);apply();assert not cmds.objExists(k);window.undo();assert cmds.objExists(k);cmds.redo();assert not cmds.objExists(k)
  ui_report['passed'].append('native-mesh-inspection-preserve-and-remove-history-controls-result-and-undo-redo')
  fresh();material=cmds.shadingNode('lambert',asShader=True,n='unused');tool('scene.clean_unused_materials');apply();assert not cmds.objExists(material);window.undo();assert cmds.objExists(material);cmds.redo();assert not cmds.objExists(material);tool('joint.scale_positions');window.apply.click();assert window.status.text().startswith('工具未完成');tool('mesh.prepare');window.widgets['remove_deformers'][1].setChecked(True);app.processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-scene-preparation.png'))
  ui_report['passed'].append('native-unused-material-cleanup-result-undo-invalid-selection-feedback-and-render')
  finish()
 except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
