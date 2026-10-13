import sys,json,traceback,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from maya import cmds,OpenMayaUI,utils
from ubik_maya_tools.host.qt import QtCore,QtWidgets,wrap_instance
from PySide6.QtTest import QTest
window=None;quiet=None
report=dict(status='running',passed=[],legacy_executed=False,host='Maya2025-GUI',display_mode='secondary-screen-lower-half-nonactivating-native-ui')
def choose(tool):window.choose_tool(tool);QTest.qWait(30)
def combo(key,value):widget=window.widgets[key][1];widget.setCurrentIndex(widget.findData(value))
def click():
 report['last_error']=None;assert window.apply.isEnabled();report['last_parameters']=window.parameters();window.apply.click();QTest.qWait(80);assert report['last_error'] is None,report['last_error']
def times(node,attr='tx'):return cmds.keyframe(node,at=attr,q=True,timeChange=True)
def finish(error=None):
 if window:window.close()
 from ubik_maya_tools.host.ikfk_events import stop_service
 stop_service();report['status']='failed' if error else 'passed'
 if error:report['error']=error
 (ROOT/'reports/validation/ui017-offsets.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');cmds.quit(force=True)
def run():
 global window,quiet
 try:
  app=QtWidgets.QApplication.instance();screen=next(s for s in app.screens() if s!=app.primaryScreen());area=screen.availableGeometry();area.setTop(area.top()+area.height()//2);report['screen_area']=[area.x(),area.y(),area.width(),area.height()]
  class Quiet(QtCore.QObject):
   def eventFilter(self,obj,event):
    if event.type() in (QtCore.QEvent.Type.Polish,QtCore.QEvent.Type.Show) and isinstance(obj,QtWidgets.QWidget) and obj.isWindow():obj.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating);obj.setGeometry(area)
    return False
  app=QtWidgets.QApplication.instance();quiet=Quiet();app.installEventFilter(quiet);main=wrap_instance(OpenMayaUI.MQtUtil.mainWindow());main.setGeometry(area);main.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating);main.show();cmds.workspaceControl('ChannelBoxLayerEditor',e=True,restore=True)
  from ubik_maya_tools.ui.window import ToolWindow
  from ubik_maya_tools.ui.forms import FORMS,HELP,SOURCES
  window=ToolWindow();window.show_error=lambda message:report.update(last_error=message);window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating);window.setGeometry(area);window.show()
  assert len(window.registry.list_tools())==192
  for t in window.registry.list_tools():
   choose(t.id);assert callable(window.registry.resolve(t.id)) and all(t.id in d for d in (FORMS,HELP,SOURCES));window.parameters()
  report['passed'].append('all192-tool-form-parameter-help-source-and-callable-registration')
  cmds.file(new=True,force=True)
  for name in ('controlA','controlB'):
   n=cmds.createNode('transform',name=name)
   for attr in ('tx','ry'):
    for t,v in ((1,0),(4,3),(8,7)):cmds.setKeyframe(n,at=attr,time=t,value=v)
  cmds.select('controlA','controlB');QtCore.QTimer.singleShot(800,checks)
 except Exception:finish(traceback.format_exc())
def checks():
 try:
  choose('animation.offset_keys');combo('scope','all');combo('mode','stagger');window.widgets['amount'][1].setValue(2);click();assert times('controlA')==[3,6,10] and times('controlB')==[5,8,12];cmds.undo();assert times('controlA')==[1,4,8];report['passed'].append('native-stagger-form-execution-and-scene-undo')
  cmds.select('controlA');QTest.qWait(150);cmds.channelBox('mainChannelBox',e=True,update=True);cmds.channelBox('mainChannelBox',e=True,select=['controlA.tx']);assert cmds.channelBox('mainChannelBox',q=True,selectedMainAttributes=True) in (['tx'],['translateX']),str(cmds.channelBox('mainChannelBox',q=True,mainObjectList=True));combo('mode','uniform');combo('change','value');window.widgets['amount'][1].setValue(3);from ubik_maya_tools.features.keyframe_offsets import _channels;report['channel_diagnostic']=dict(channels=_channels(None),parameters=window.parameters());click();report['channel_diagnostic'].update(tx=cmds.keyframe('controlA',at='tx',q=True,valueChange=True),ry=cmds.keyframe('controlA',at='ry',q=True,valueChange=True),status=window.status.text());assert cmds.keyframe('controlA',at='tx',q=True,valueChange=True)==[3,6,10] and all(math.isclose(a,b,abs_tol=1e-6) for a,b in zip(cmds.keyframe('controlA',at='ry',q=True,valueChange=True),[0,3,7]));cmds.undo();cmds.channelBox('mainChannelBox',e=True,select=[]);report['passed'].append('native-channelbox-selection-filters-value-offset')
  curve=cmds.keyframe('controlA',at='tx',q=True,name=True)[0];cmds.selectKey(curve,time=(4,4));combo('scope','selected');combo('change','time');window.widgets['amount'][1].setValue(1);click();assert times('controlA')==[1,5,8] and times('controlA','ry')==[1,4,8];assert cmds.keyframe(curve,q=True,selected=True,timeChange=True)==[5];cmds.undo();cmds.selectKey(clear=True);report['passed'].append('native-selected-key-range-form-and-active-selection')
  choose('animation.infinity');combo('side','post');combo('mode','cycleRelative');click();assert cmds.getAttr(curve+'.postInfinity')==4 and cmds.getAttr(curve+'.preInfinity')==0;cmds.currentTime(15);assert abs(cmds.getAttr('controlA.tx')-14)<1e-5;cmds.undo();report['passed'].append('native-infinity-form-real-animation-outside-key-range')
  choose('animation.select_time_curves');click();assert len(cmds.ls(sl=True))==4;cmds.undo();report['passed'].append('native-select-all-time-curves-action')
  from ubik_maya_tools.host.graph_editor import LAYOUTS
  choose('workbench.graph_editor');window.hide()
  for layout in LAYOUTS:
   combo('layout',layout);click();report.setdefault('native_layout_panels',{})[layout]=cmds.getPanel(visiblePanels=True)
  report['passed'].append('all-five-native-graph-layouts-open-through-workbench')
  combo('layout','window');combo('infinity','show');click();editors=[e for e in cmds.lsUI(editors=True) if cmds.animCurveEditor(e,exists=True)];assert editors and all(cmds.animCurveEditor(e,q=True,displayInfinities=True) for e in editors);report['graph_before_toggle']={e:cmds.animCurveEditor(e,q=True,displayInfinities=True) for e in editors};combo('infinity','toggle');click();report['graph_after_toggle']={e:cmds.animCurveEditor(e,q=True,displayInfinities=True) for e in editors};assert all(not cmds.animCurveEditor(e,q=True,displayInfinities=True) for e in editors);combo('infinity','hide');click();report['passed'].append('native-graph-infinity-show-toggle-hide')
  choose('animation.offset_keys');window.show();QtWidgets.QApplication.instance().processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-keyframe-offsets.png'));report['passed'].append('native-chinese-offset-form-render');finish()
 except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(2000,run)
