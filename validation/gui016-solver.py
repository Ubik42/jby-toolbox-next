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
def fixture():
 cmds.file(new=True,f=True);cmds.currentUnit(linear='cm',angle='deg');cmds.select(clear=True);j=[]
 for i in range(4):j.append(cmds.joint(n='bone'+str(i),p=(i*3,0,0)))
 for t,v in [(1,0),(3,6),(6,-2)]:cmds.setKeyframe(j[0],at='translateY',time=t,value=v)
 cmds.select(j[0]);cmds.currentTime(2);return cmds.ls(j,long=True)
def finish(error=None):
 if window:window.close()
 from ubik_maya_tools.host.ikfk_events import stop_service
 stop_service();cmds.setToolTo('selectSuperContext');report['status']=ui['status']='failed' if error else 'passed'
 if error:report['error']=ui['error']=error
 for name,data in [('batch016-solver-gui.json',report),('ui016-solver.json',ui)]:(ROOT/'reports/validation'/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
 cmds.quit(force=True)
def run():
 global window
 try:
  app=QtWidgets.QApplication.instance();wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide()
  from ubik_maya_tools.ui.window import ToolWindow
  from ubik_maya_tools.ui.forms import FORMS,HELP,SOURCES
  window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating);window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen);window.show()
  tools=window.registry.list_tools();assert len(tools)==182
  for t in tools:choose(t.id);assert callable(window.registry.resolve(t.id)) and all(t.id in d for d in (FORMS,HELP,SOURCES));window.parameters()
  ui['passed'].append('all182-native-form-parameter-help-source-and-callable-registration')
  j=fixture();choose('spring.bake');window.widgets['playback'][1].setChecked(False);window.widgets['start'][1].setValue(1);window.widgets['end'][1].setValue(6);window.widgets['collisions'][1].setChecked(False);window.widgets['wind'][1].setChecked(False);before=ids();click();assert window.result.topLevelItemCount()==4 and '2 个骨骼' in window.status.text() and abs(cmds.getAttr(j[1]+'.rz',time=3))>.01;after=ids();window.undo();assert ids()==before and not cmds.listConnections(j[1]+'.rz',s=True,d=False);cmds.redo();assert ids()==after and cmds.currentTime(q=True)==2 and cmds.ls(sl=True,long=True)==[j[0]]
  ui['passed'].append('native-bone-spring-execute-result-skipped-root-tip-and-window-undo-redo');report['passed'].append('native-live-bone-animation-original-time-selection-and-full-uuid-undo-redo')
  window.undo();window.widgets['substeps'][1].setValue(2);window.widgets['whole_frames'][1].setChecked(False);window.widgets['inertia'][1].setValue(.2);window.widgets['stretch'][1].setValue(.2);click();times=cmds.keyframe(j[1],at='rz',q=True,timeChange=True);assert 1.5 in times and cmds.listConnections(j[2]+'.tx',s=True,d=False);ui['passed'].append('native-substeps-inertia-stretch-and-subframe-keys-through-form')
  window.undo();cmds.setAttr(j[1]+'.rz',lock=True);before=ids();click();assert ids()==before and '锁定' in window.status.text();cmds.setAttr(j[1]+'.rz',lock=False);ui['passed'].append('native-locked-output-feedback-before-animation-or-node-mutation')
  j=fixture();cmds.currentUnit(linear='m');cmds.select(clear=True);choose('spring.plane');window.widgets['width'][1].setValue(1.);window.widgets['depth'][1].setValue(1.);click();plane=next(n for n in cmds.ls(type='transform') if cmds.attributeQuery('ubikSpringEnvironment',node=n,exists=True));cmds.setAttr(plane+'.ty',.01);cmds.select(j[0]);choose('spring.bake');window.widgets['playback'][1].setChecked(False);window.widgets['start'][1].setValue(1);window.widgets['end'][1].setValue(6);window.widgets['wind'][1].setChecked(False);click();assert '2 个骨骼' in window.status.text()
  for t in range(2,7):
   cmds.currentTime(t)
   for base,tip in zip(j[1:3],j[2:4]):
    if cmds.xform(base,q=True,ws=True,t=True)[1]>=.01:assert cmds.xform(tip,q=True,ws=True,t=True)[1]>=.01-1e-6
  report['passed'].append('native-meter-scene-finite-plane-dimensions-and-final-bone-endpoint-contact');ui['passed'].append('native-plane-environment-and-collision-enabled-solver-through-forms')
  choose('spring.environment');click();item=window.result.topLevelItem(0);assert any(item.child(i).text(0)=='宽度（m）' and item.child(i).text(1)=='1.0' for i in range(item.childCount()));ui['passed'].append('native-distance-units-in-environment-result-tree')
  choose('spring.bake');window.widgets['cycle'][1].setChecked(True);window.widgets['pose_match'][1].setChecked(False);window.widgets['fast_move'][1].setChecked(True);params=window.parameters();assert params['cycle'] and not params['pose_match'] and params['fast_move'];ui['passed'].append('native-cycle-reference-pose-and-fast-contact-parameter-controls')
  app.processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-spring-solver.png'));ui['passed'].append('native-bone-spring-form-help-and-parameter-render');finish()
 except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
