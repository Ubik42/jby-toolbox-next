import sys,json,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from maya import cmds
from ubik_maya_tools.host.qt import QtCore,QtWidgets
from ubik_maya_tools.features.animation_capture import deformer_sequence,bake_animation
from ubik_maya_tools.features.pose_clipboard import copy_pose,paste_pose,inspect_pose,clear_pose
report=dict(status='running',passed=[],legacy_executed=False,host='Maya2025-GUI');ui_report=dict(status='running',passed=[],legacy_executed=False);window=None
def equal(a,b):assert len(a)==len(b) and all(abs(x-y)<1e-5 for x,y in zip(a,b)),(a,b)
def ids():return set(cmds.ls(uuid=True))
def points(n):return cmds.xform(n+'.vtx[*]',q=True,ws=True,t=True)
def mesh():
 cmds.setToolTo('selectSuperContext');cmds.file(new=True,f=True);cmds.selectMode(object=True);m=cmds.polyPlane(n='source',sx=2,sy=2,ch=False)[0];t=cmds.duplicate(m,n='target')[0];cmds.move(0,2,0,t+'.vtx[4]',r=True);b=cmds.blendShape(t,m)[0];cmds.delete(t)
 for frame,value in [(1,0),(2,.5),(3,1)]:cmds.setKeyframe(b+'.weight[0]',t=frame,v=value,itt='linear',ott='linear')
 cmds.currentTime(2);wanted=points(m);cmds.currentTime(8);cmds.select(m);cmds.flushUndo();return m,wanted
def control():
 cmds.setToolTo('selectSuperContext');cmds.file(new=True,f=True);n=cmds.createNode('transform',n='control');cmds.setAttr(n+'.tx',3);cmds.setAttr(n+'.ry',40);cmds.select(n);return n
def finish(error=None):
 if window:window.close()
 from ubik_maya_tools.host.ikfk_events import stop_service
 stop_service();cmds.setToolTo('selectSuperContext');report['status']=ui_report['status']='failed' if error else 'passed'
 if error:report['error']=ui_report['error']=error
 for name,data in [('batch015-animation-gui.json',report),('ui015-animation.json',ui_report)]: (ROOT/'reports/validation'/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
 cmds.quit(force=True)
def run():
 global window
 try:
  app=QtWidgets.QApplication.instance()
  for widget in app.topLevelWidgets():
   if widget.objectName()=='MayaWindow':widget.hide()
  m,wanted=mesh();before=ids();base=deformer_sequence(playback=False,start=1,end=3).changed[0];state=cmds.undoInfo(q=True,state=True);cmds.undoInfo(stateWithoutFlush=False);cmds.currentTime(2);equal(points(base),wanted);cmds.currentTime(8);cmds.undoInfo(stateWithoutFlush=state);cmds.undo();assert ids()==before and cmds.getAttr(m+'.visibility');cmds.redo();assert cmds.objExists(base)
  report['passed'].append('native-gui-sampled-mesh-deformation-world-shape-and-complete-undo-redo')
  n=control();copy_pose();cmds.setAttr(n+'.tx',30);cmds.setKeyframe(n+'.ry',t=1,v=80);cmds.currentTime(1);paste_pose(key_pose=True);assert cmds.getAttr(n+'.tx')==3 and cmds.getAttr(n+'.ry')==40;cmds.undo();assert cmds.getAttr(n+'.tx')==30 and cmds.getAttr(n+'.ry')==80;cmds.redo();assert cmds.getAttr(n+'.ry')==40
  report['passed'].append('native-gui-keyed-local-pose-value-refresh-and-undo-redo')
  from ubik_maya_tools.ui.window import ToolWindow
  from ubik_maya_tools.ui.forms import FORMS,HELP,SOURCES
  secondary=next((sc for sc in app.screens() if sc!=app.primaryScreen()),None);area=(secondary or app.primaryScreen()).availableGeometry();window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
  if not secondary:window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
  ui_report['display_mode']='secondary-monitor' if secondary else 'hidden-widget-rendering-no-secondary-monitor';window.move(area.x(),area.y()+area.height()//2);window.resize(min(1100,area.width()),min(1000,area.height()//2));window.show();assert len(window.registry.list_tools())>=164
  for spec in window.registry.list_tools():window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={row[0] for row in FORMS[spec.id]} and spec.id in HELP and spec.id in SOURCES
  ui_report['passed'].append('all164-native-form-parameter-help-source-registration')
  def tool(name):window.choose_tool('kk.slider');window.choose_tool(name)
  def apply():window.apply.click();assert not window.status.text().startswith('工具未完成'),window.status.text()
  m,wanted=mesh();tool('animation.deformer_sequence');window.widgets['playback'][1].setChecked(False);window.widgets['start'][1].setValue(1);window.widgets['end'][1].setValue(3);window.widgets['hide_source'][1].setChecked(False);window.widgets['repeats'][1].setValue(1);before=ids();apply();assert cmds.getAttr(m+'.visibility') and len(cmds.ls(type='blendShape'))==2;window.undo();assert ids()==before;cmds.redo();assert len(cmds.ls(type='blendShape'))==2
  ui_report['passed'].append('native-sequence-range-hide-repeat-controls-result-and-undo-redo')
  n=control();cmds.setKeyframe(n+'.tx',t=1,v=0);cmds.setKeyframe(n+'.tx',t=3,v=6);tool('animation.bake');window.widgets['playback'][1].setChecked(False);window.widgets['start'][1].setValue(1);window.widgets['end'][1].setValue(3);window.widgets['sample'][1].setValue(.5);window.widgets['simulation'][1].setChecked(True);apply();assert len(cmds.keyframe(n+'.tx',q=True,tc=True))==5;window.undo();assert len(cmds.keyframe(n+'.tx',q=True,tc=True))==2;cmds.redo();assert len(cmds.keyframe(n+'.tx',q=True,tc=True))==5
  ui_report['passed'].append('native-bake-range-sample-simulation-button-result-undo-redo')
  n=control();tool('pose.copy');window.widgets['replace'][1].setChecked(True);apply();cmds.setAttr(n+'.tx',20);tool('pose.paste');apply();assert cmds.getAttr(n+'.tx')==3;window.undo();assert cmds.getAttr(n+'.tx')==20;cmds.redo();tool('pose.inspect');apply();assert window.result.topLevelItemCount()==1;tool('pose.clear');apply();window.undo();assert inspect_pose().changed==['|control']
  ui_report['passed'].append('native-pose-copy-replace-paste-inspect-clear-results-and-record-undo')
  file=ROOT/'local/gui-pose.json';tool('pose.save');window.widgets['path'][1].setText(str(file));window.widgets['overwrite'][1].setChecked(True);apply();clear_pose();tool('pose.load');window.widgets['path'][1].setText(str(file));window.widgets['matching'][1].setCurrentIndex(1);apply();assert inspect_pose().changed==['|control'];window.undo();window.apply.click();assert not window.status.text().startswith('工具未完成');tool('pose.paste');window.widgets['key_pose'][1].setChecked(True);apply();assert cmds.keyframe(n+'.tx',q=True,kc=True)==1;clear_pose();window.apply.click();assert window.status.text().startswith('工具未完成');copy_pose(nodes=[n]);tool('animation.deformer_sequence');window.widgets['playback'][1].setChecked(False);window.widgets['start'][1].setValue(1);window.widgets['end'][1].setValue(3);app.processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-animation-capture.png'))
  ui_report['passed'].append('native-pose-file-path-overwrite-matching-key-option-feedback-and-render')
  finish()
 except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
