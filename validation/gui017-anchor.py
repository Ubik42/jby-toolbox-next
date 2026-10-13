import sys,json,traceback,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from maya import cmds,mel,OpenMayaUI,utils
from maya.api import OpenMaya as om
from ubik_maya_tools.host.qt import QtCore,QtGui,QtWidgets,wrap_instance
from PySide6.QtTest import QTest
window=None;quiet=None;main=None
report=dict(status='running',passed=[],legacy_executed=False,host='Maya2025-GUI')
def choose(tool):window.choose_tool(tool);QTest.qWait(30)
def combo(key,value):w=window.widgets[key][1];w.setCurrentIndex(w.findData(value))
def click():
 report['last_error']=None;assert window.apply.isEnabled();window.apply.click();QTest.qWait(80);assert report['last_error'] is None,report['last_error']
def matrix(n,t):return cmds.getAttr(n+'.worldMatrix[0]',time=t)
def close(a,b):assert max(abs(x-y) for x,y in zip(a,b))<1e-5

def fixture():
 cmds.file(new=True,force=True);utils.processIdleEvents();p=cmds.createNode('transform',name='movingRoot');n=cmds.createNode('transform',name='footControl',parent=p);cmds.setAttr(n+'.translate',2,1,3)
 for t,v in [(0,0),(10,10)]:cmds.setKeyframe(p,at='tx',time=t,value=v);cmds.setKeyframe(p,at='ry',time=t,value=v*4)
 cmds.select(n);cmds.playbackOptions(minTime=0,maxTime=10);return n

def finish(error=None):
 if window:window.close()
 from ubik_maya_tools.host.ikfk_events import stop_service
 stop_service();report['status']='failed' if error else 'passed'
 if error:report['error']=error
 (ROOT/'reports/validation/ui017-anchor.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');cmds.quit(force=True)

def run():
 global window,quiet,main
 try:
  app=QtWidgets.QApplication.instance();screen=next((s for s in app.screens() if s!=app.primaryScreen()),None);area=screen.availableGeometry() if screen else None
  if area:area.setTop(area.top()+area.height()//2)
  report['display_mode']='secondary-lower-half-nonactivating' if area else 'hidden-qt'
  class Quiet(QtCore.QObject):
   def eventFilter(self,obj,event):
    if event.type() in (QtCore.QEvent.Type.Polish,QtCore.QEvent.Type.Show) and isinstance(obj,QtWidgets.QWidget) and obj.isWindow():
     obj.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
     if area:obj.setGeometry(area)
     else:obj.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
    return False
  quiet=Quiet();app.installEventFilter(quiet);main=wrap_instance(OpenMayaUI.MQtUtil.mainWindow());main.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
  if area:main.setGeometry(area)
  else:main.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
  main.show()
  from ubik_maya_tools.ui.window import ToolWindow
  from ubik_maya_tools.ui.forms import FORMS,HELP,SOURCES
  window=ToolWindow();window.show_error=lambda message:report.update(last_error=message);window.show();assert len(window.registry.list_tools())==193
  for t in window.registry.list_tools():choose(t.id);assert callable(window.registry.resolve(t.id)) and all(t.id in d for d in (FORMS,HELP,SOURCES));window.parameters()
  report['passed'].append('all193-tool-forms-help-provenance-and-callable-registration');n=fixture();QtCore.QTimer.singleShot(800,lambda:checks(n))
 except Exception:finish(traceback.format_exc())

def checks(n):
 try:
  choose('animation.anchor_transform');assert not window.widgets['start'][1].isEnabled() and not window.widgets['driver_mode'][1].isEnabled();combo('range_mode','manual');assert window.widgets['start'][1].isEnabled();report['passed'].append('native-range-and-driver-parameter-enable-states');window.widgets['start'][1].setValue(0);window.widgets['end'][1].setValue(5);expected=matrix(n,0);before=matrix(n,5);click();close(matrix(n,5),expected);cmds.undo();close(matrix(n,5),before);report['passed'].append('native-manual-frame-zero-world-anchor-and-undo')
  d=cmds.createNode('transform',name='platform')
  for t,v in [(0,0),(10,50)]:cmds.setKeyframe(d,at='ry',time=t,value=v)
  cmds.select(d);window.source_loaders['driver'].click();assert window.widgets['driver'][1].text() in ('platform','|platform');cmds.select(n);expected=list(om.MMatrix(matrix(n,0))*om.MMatrix(matrix(d,0)).inverse()*om.MMatrix(matrix(d,5)));click();close(matrix(n,5),expected);cmds.undo();report['passed'].append('native-driver-load-button-and-moving-platform-world-result')
  window.widgets['driver'][1].setText('');combo('range_mode','playback');expected=matrix(n,0);click();close(matrix(n,10),expected);assert len(cmds.keyframe(n,at='tx',q=True,timeChange=True))==11;cmds.undo();report['passed'].append('native-playback-range-inclusive-key-count')
  cmds.setAttr(n+'.tx',lock=True);window.widgets['skip_uneditable'][1].setChecked(True);click();assert cmds.getAttr(n+'.tx')==2 and '部分固定' in window.status.text();cmds.undo();cmds.setAttr(n+'.tx',lock=False);window.widgets['skip_uneditable'][1].setChecked(False);report['passed'].append('native-explicit-skip-option-reports-partial-anchor')
  window.hide();main.raise_();slider=mel.eval('$ubikAnchorSlider=$gPlayBackSlider');widget=wrap_instance(OpenMayaUI.MQtUtil.findControl(slider));QTest.qWait(250);report['timeline_widget']=[widget.metaObject().className(),widget.width(),widget.height()]
  a=QtCore.QPoint(int(widget.width()*.25),widget.height()//2);b=QtCore.QPoint(int(widget.width()*.65),widget.height()//2)
  QTest.mousePress(widget,QtCore.Qt.MouseButton.LeftButton,QtCore.Qt.KeyboardModifier.ShiftModifier,a)
  event=QtGui.QMouseEvent(QtCore.QEvent.Type.MouseMove,QtCore.QPointF(b),QtCore.QPointF(widget.mapToGlobal(b)),QtCore.Qt.MouseButton.NoButton,QtCore.Qt.MouseButton.LeftButton,QtCore.Qt.KeyboardModifier.ShiftModifier);QtWidgets.QApplication.sendEvent(widget,event)
  QTest.mouseRelease(widget,QtCore.Qt.MouseButton.LeftButton,QtCore.Qt.KeyboardModifier.ShiftModifier,b);QTest.qWait(150)
  assert cmds.timeControl(slider,q=True,rangeVisible=True);start,boundary=cmds.timeControl(slider,q=True,rangeArray=True);assert boundary-start>=2;report['timeline_range']=[start,boundary]
  expected=matrix(n,start);window.show();combo('range_mode','selected');click();keys=cmds.keyframe(n,at='tx',q=True,timeChange=True);assert min(keys)==start and max(keys)==boundary-1 and boundary not in keys;close(matrix(n,boundary-1),expected);report['passed'].append('native-shift-drag-time-slider-range-and-exclusive-right-edge-anchor')
  assert window.grab().save(str(ROOT/'reports/images/workbench-anchor-transform.png'));report['passed'].append('native-chinese-anchor-form-render');finish()
 except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(2000,run)
