import sys,json,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from maya import cmds,OpenMayaUI
from ubik_maya_tools.host.qt import QtCore,QtWidgets,wrap_instance
from ubik_maya_tools.features.spring_environment import inspect_spring_environment
from PySide6.QtTest import QTest
window=None;report=dict(status='running',passed=[],legacy_executed=False,host='Maya2025-GUI');ui=dict(status='running',passed=[],legacy_executed=False,display_mode='hidden-widget-rendering-no-secondary-monitor')
def ids():return set(cmds.ls(cmds.ls(long=True),uuid=True))
def choose(tool):window.choose_tool(tool);QTest.qWait(100)
def click():window.apply.click();QTest.qWait(120)
def finish(error=None):
 if window:window.close()
 from ubik_maya_tools.host.ikfk_events import stop_service
 stop_service();cmds.setToolTo('selectSuperContext');report['status']=ui['status']='failed' if error else 'passed'
 if error:report['error']=ui['error']=error
 for name,data in [('batch016-environment-gui.json',report),('ui016-environment.json',ui)]: (ROOT/'reports/validation'/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
 cmds.quit(force=True)
def run():
 global window
 try:
  app=QtWidgets.QApplication.instance();wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide();cmds.file(new=True,f=True);cmds.select(clear=True)
  from ubik_maya_tools.ui.window import ToolWindow
  from ubik_maya_tools.ui.forms import FORMS,HELP,SOURCES
  window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating);window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen);window.show()
  tools=window.registry.list_tools();assert len(tools)==181
  for t in tools:
   choose(t.id);assert callable(window.registry.resolve(t.id));assert window.parameters() is not None and all(t.id in d for d in (FORMS,HELP,SOURCES))
  ui['passed'].append('all181-native-forms-parameter-help-source-and-callable-registration')
  cmds.select(clear=True);choose('spring.wind');window.widgets['min_force'][1].setValue(.2);window.widgets['max_force'][1].setValue(2.);window.widgets['frequency'][1].setValue(.7);click();assert window.result.topLevelItemCount()==1;w=next(iter(inspect_spring_environment().details));assert cmds.getAttr(w+'.maxForce')==2.
  ui['passed'].append('native-wind-create-fields-results-and-channel-parameters')
  cmds.select(clear=True);choose('spring.capsules');window.widgets['length'][1].setValue(12.);window.widgets['radius'][1].setValue(2.);before=ids();click();c=next(n for n,d in inspect_spring_environment().details.items() if d['kind']=='capsule');assert inspect_spring_environment().details[c]['endpoints']==[[-6.,0.,0.],[6.,0.,0.]];window.undo();assert ids()==before;cmds.redo();assert cmds.objExists(c)
  ui['passed'].append('native-capsule-length-radius-creation-button-and-window-undo')
  report['passed'].append('real-gui-capsule-native-mesh-endpoints-and-full-uuid-undo-redo')
  cmds.select(clear=True);choose('spring.plane');window.widgets['width'][1].setValue(8.);window.widgets['depth'][1].setValue(20.);click();p=next(n for n,d in inspect_spring_environment().details.items() if d['kind']=='plane');assert cmds.getAttr(p+'.depth')==20.;ui['passed'].append('native-finite-plane-dimension-fields-and-real-history')
  choose('spring.environment');cmds.flushUndo();cmds.file(modified=False);before=ids();click();assert window.result.topLevelItemCount()==3;items=[window.result.topLevelItem(i) for i in range(3)];assert all(i.childCount()>2 for i in items);assert any(i.child(j).text(0)=='端点世界位置' for i in items for j in range(i.childCount()));assert ids()==before and not cmds.file(q=True,modified=True) and cmds.undoInfo(q=True,undoQueueEmpty=True)
  ui['passed'].append('native-readonly-environment-tree-chinese-values-and-capsule-world-endpoints')
  choose('spring.environment_remove');window.widgets['all_objects'][1].setChecked(True);before=ids();click();assert not inspect_spring_environment().details;window.undo();assert ids()==before and len(inspect_spring_environment().details)==3;cmds.redo();assert not inspect_spring_environment().details
  ui['passed'].append('native-remove-all-field-entire-scene-ownership-single-undo-redo');report['passed'].append('real-gui-remove-all-environment-history-full-uuid-restoration')
  choose('spring.wind');window.widgets['min_force'][1].setValue(3.);window.widgets['max_force'][1].setValue(1.);before=ids();click();assert ids()==before and '最小风力' in window.status.text();ui['passed'].append('native-invalid-wind-range-feedback-without-partial-scene-output')
  window.widgets['min_force'][1].setValue(.5);click();choose('spring.environment');click();app.processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-spring-environment.png'));ui['passed'].append('native-environment-parameter-and-result-tree-render')
  finish()
 except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
