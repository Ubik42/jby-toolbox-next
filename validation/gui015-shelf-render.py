import sys,json,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from maya import cmds,OpenMayaUI
from ubik_maya_tools.host.qt import QtCore,QtWidgets,wrap_instance
from ubik_maya_tools.features.workbench_shelf import manage_workbench_shelf,_shelves,_owned,TAG
report=dict(status='running',passed=[],legacy_executed=False);window=None
def ids():return set(cmds.ls(cmds.ls(long=True),uuid=True))
def finish(error=None):
 from ubik_maya_tools.host.ikfk_events import stop_service
 stop_service()
 import ubik_maya_tools.ui.window as ui
 for w in (window,ui._window):
  if w:w.close()
 report['status']='failed' if error else 'passed'
 if error:report['error']=error
 (ROOT/'reports/validation/ui015-shelf-render.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');cmds.quit(force=True)
def run():
 global window
 try:
  import ubik_maya_tools.ui.window as ui
  from ubik_maya_tools.ui.forms import FORMS,HELP,SOURCES
  app=QtWidgets.QApplication.instance();wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide();secondary=next((s for s in app.screens() if s!=app.primaryScreen()),None);area=(secondary or app.primaryScreen()).availableGeometry();window=ui.ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
  if not secondary:window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
  report['display_mode']='secondary-monitor' if secondary else 'hidden-widget-rendering-no-secondary-monitor';window.move(area.x(),area.y()+area.height()//2);window.resize(min(1100,area.width()),min(1000,area.height()//2));window.show()
  assert len(window.registry.list_tools())==174
  for spec in window.registry.list_tools():window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={r[0] for r in FORMS[spec.id]} and spec.id in HELP and spec.id in SOURCES
  report['passed'].append('all174-native-form-parameter-help-source-registration')
  cmds.file(new=True,f=True);obj=cmds.createNode('transform',n='sceneSentinel');cmds.select(obj);before=ids();selection=cmds.ls(sl=True,l=True);undo=cmds.undoInfo(q=True,undoName=True);top,_=_shelves();
  report['startup_owned_entry']=bool(cmds.shelfLayout('ubikValidationShelf',exists=True) and _owned('ubikValidationShelf'))
  if cmds.shelfLayout('ubikValidationShelf',exists=True):cmds.deleteUI('ubikValidationShelf')
  shelf=cmds.shelfLayout('ubikValidationShelf',parent=top);cmds.shelfTabLayout(top,e=True,selectTab='ubikValidationShelf');foreign=cmds.shelfButton(parent=shelf,label='Maya 工具台',command='print(1)',sourceType='python');first=manage_workbench_shelf(save=False).changed[0];assert _owned('ubikValidationShelf')==[first];cmds.shelfButton(parent=shelf,docTag=TAG,label='duplicate');manage_workbench_shelf(save=False);assert _owned('ubikValidationShelf')==[first] and cmds.shelfButton(foreign,exists=True);assert ids()==before and cmds.ls(sl=True,l=True)==selection and cmds.undoInfo(q=True,undoName=True)==undo
  report['passed'].append('current-shelf-install-repeat-update-deduplicate-owned-only-scene-selection-undo-retention')
  result=manage_workbench_shelf(mode='inspect',shelf='ubikValidationShelf');assert result.changed==[first];manage_workbench_shelf(shelf='ubikValidationShelf',save=True);path=Path(cmds.internalVar(userShelfDir=True))/'shelf_ubikValidationShelf.mel';assert path.exists() and TAG.encode('ascii') in path.read_bytes();command=cmds.shelfButton(first,q=True,command=True);assert repr(str(ROOT/'src')) in command and 'skinMagic.py' not in command
  report['passed'].append('explicit-shelf-inspection-native-preference-save-and-current-project-command')
  show_original=ui.ToolWindow.show
  def safe_show(self):
   self.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
   if not secondary:self.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
   self.move(area.x(),area.y()+area.height()//2);self.resize(min(1100,area.width()),min(1000,area.height()//2));show_original(self)
  ui.ToolWindow.show=safe_show
  try:exec(command,{});assert ui._window is not None and len(ui._window.registry.list_tools())==174;exec(command,{});assert ui._window is not None;app.processEvents()
  finally:ui.ToolWindow.show=show_original
  assert ids()==before and cmds.ls(sl=True,l=True)==selection and cmds.undoInfo(q=True,undoName=True)==undo
  report['passed'].append('stored-shelf-python-command-launches-real-workbench-and-repeated-open-without-scene-changes')
  manage_workbench_shelf(mode='remove',shelf='ubikValidationShelf',save=True);assert not _owned('ubikValidationShelf') and cmds.shelfButton(foreign,exists=True);assert TAG.encode('ascii') not in path.read_bytes();manage_workbench_shelf(mode='remove',shelf='ubikValidationShelf',save=False);assert cmds.shelfButton(foreign,exists=True)
  report['passed'].append('owned-removal-persisted-to-preferences-foreign-button-retained-and-repeat-remove')
  for kwargs in (dict(mode='wrong'),dict(shelf='missingShelf')):
   try:manage_workbench_shelf(**kwargs)
   except ValueError:pass
   else:raise AssertionError('Expected error')
  assert not _owned('ubikValidationShelf') and ids()==before
  report['passed'].append('invalid-mode-and-missing-shelf-preflight-with-no-scene-or-foreign-ui-mutation')
  window.choose_tool('workbench.shelf');window.widgets['shelf'][1].setText('ubikValidationShelf');window.widgets['save'][1].setChecked(False);window.apply.click();assert not window.status.text().startswith('工具未完成') and _owned('ubikValidationShelf');window.widgets['mode'][1].setCurrentIndex(1);window.apply.click();assert window.result.topLevelItemCount()>0;window.widgets['mode'][1].setCurrentIndex(2);window.apply.click();assert not _owned('ubikValidationShelf');window.widgets['shelf'][1].setText('missingShelf');window.apply.click();assert window.status.text().startswith('工具未完成');window.widgets['shelf'][1].setText('ubikValidationShelf');app.processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-shelf.png'))
  report['passed'].append('native-workbench-shelf-install-inspect-remove-error-feedback-and-form-render')
  report['preference_file']=str(path);report['command_test']='stored command executed directly; no manual shelf mouse click';finish()
 except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
