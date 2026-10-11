import sys,json,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from maya import cmds,OpenMayaUI
from ubik_maya_tools.host.qt import QtCore,QtWidgets,wrap_instance
from PySide6.QtTest import QTest
window=None;report=dict(status='running',passed=[],legacy_executed=False,host='Maya2025-GUI');ui=dict(status='running',passed=[],legacy_executed=False,display_mode='hidden-widget-rendering-no-secondary-monitor')
def ids():return set(cmds.ls(cmds.ls(long=True),uuid=True))
def choose(tool):window.choose_tool(tool);QTest.qWait(100)
def click():window.apply.click();QTest.qWait(180)
def customrange():window.widgets['playback'][1].setChecked(False);window.widgets['start'][1].setValue(1);window.widgets['end'][1].setValue(6)
def fixture():
 cmds.file(new=True,f=True);cmds.currentUnit(linear='cm',angle='deg');p=cmds.createNode('transform',n='anchor');c=[]
 for i in range(3):
  n=cmds.createNode('transform',n='ctrl',parent=p);cmds.setAttr(n+'.tx',i*3);c.append(cmds.ls(n,long=True)[0])
 for t,v in [(1,0),(3,4),(6,-1)]:cmds.setKeyframe(p,at='ty',time=t,value=v)
 cmds.select(c);cmds.currentTime(2);return c

def world(c,t):
 state=cmds.undoInfo(q=True,state=True);cmds.undoInfo(stateWithoutFlush=False)
 try:cmds.currentTime(t);return [cmds.xform(n,q=True,ws=True,matrix=True) for n in c]
 finally:cmds.undoInfo(stateWithoutFlush=state)
def close(a,b):assert max(abs(x-y) for aa,bb in zip(a,b) for x,y in zip(aa,bb))<1e-5

def finish(error=None):
 if window:window.close()
 from ubik_maya_tools.host.ikfk_events import stop_service
 stop_service();cmds.setToolTo('selectSuperContext');report['status']=ui['status']='failed' if error else 'passed'
 if error:report['error']=ui['error']=error
 for name,data in [('batch016-controllers-gui.json',report),('ui016-controllers.json',ui)]:(ROOT/'reports/validation'/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
 cmds.quit(force=True)
def run():
 global window
 try:
  app=QtWidgets.QApplication.instance();wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide()
  from ubik_maya_tools.ui.window import ToolWindow
  from ubik_maya_tools.ui.forms import FORMS,HELP,SOURCES
  window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating);window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen);window.show()
  tools=window.registry.list_tools();assert len(tools)==185
  for t in tools:choose(t.id);assert callable(window.registry.resolve(t.id)) and all(t.id in d for d in (FORMS,HELP,SOURCES));window.parameters()
  ui['passed'].append('all185-native-form-parameter-help-source-and-callable-registration')
  c=fixture();cmds.evaluationManager(mode='parallel');before=ids();choose('spring.controller_bind');customrange();click();assert '3 个控制器' in window.status.text() and window.result.topLevelItem(0).childCount()==3;after=ids();window.undo();assert ids()==before;cmds.redo();assert ids()==after;ui['passed'].append('native-controller-binding-form-owned-result-tree-and-uuid-undo-redo');report['passed'].append('native-parallel-evaluation-binding-plugin-and-full-uuid-undo-redo')
  window.spring_proxy_select.click();QTest.qWait(180);assert window.current_tool_id=='spring.bake' and cmds.nodeType(cmds.ls(sl=True)[0])=='joint';customrange();window.widgets['collisions'][1].setChecked(False);window.widgets['wind'][1].setChecked(False);click();assert '2 个骨骼' in window.status.text();expected={t:world(c,t) for t in range(1,7)};assert abs(cmds.getAttr(c[1]+'.rz',time=3))>.01;ui['passed'].append('native-select-proxy-open-solver-and-execute-whole-controller-workflow');report['passed'].append('native-real-proxy-spring-animation-drives-controller-channel-in-parallel-mode')
  choose('spring.controller_inspect');click();assert window.result.topLevelItemCount()==1 and window.result.topLevelItem(0).childCount()==3;ui['passed'].append('native-binding-inspection-controller-proxy-and-reference-range-details')
  cmds.select(c[0]);choose('spring.controller_clear');customrange();click();assert '独立动画层' in window.status.text() and not cmds.ls(type='ubikSpringControllerChannels')
  for t in range(1,7):close(world(c,t),expected[t])
  after=ids();window.undo();assert cmds.ls(type='ubikSpringControllerChannels');cmds.redo();assert ids()==after;ui['passed'].append('native-result-layer-bake-and-clear-through-form-with-undo-redo');report['passed'].append('native-controller-result-layer-world-matrix-parity-and-binding-cleanup')
  c=fixture();choose('spring.controller_bind');customrange();click();cmds.select(c[0]);choose('spring.controller_clear');window.widgets['bake'][1].setChecked(False);click();assert '恢复控制器原动画连接' in window.status.text() and not cmds.ls(type='ubikSpringControllerChannels');ui['passed'].append('native-restore-original-animation-without-baking-option');report['passed'].append('native-restore-only-clears-owned-adapters-and-restores-original-inputs')
  c=fixture();cmds.setAttr(c[1]+'.rz',lock=True);choose('spring.controller_bind');customrange();before=ids();click();assert ids()==before and '锁定' in window.status.text();ui['passed'].append('native-locked-controller-feedback-before-binding-writes')
  cmds.setAttr(c[1]+'.rz',lock=False);window.widgets['translate'][1].setChecked(False);window.widgets['sample'][1].setValue(.5);click();assert '3 个控制器' in window.status.text();ui['passed'].append('native-rotation-only-and-subframe-reference-parameters')
  app.processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-spring-controllers.png'));ui['passed'].append('native-controller-binding-result-and-parameter-render');finish()
 except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
