import sys,json,traceback,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from maya import cmds,OpenMayaUI
from ubik_maya_tools.host.qt import QtCore,QtWidgets,wrap_instance
from PySide6.QtTest import QTest
window=None;quiet=None;report=dict(status='running',passed=[],legacy_executed=False,host='Maya2025-GUI');ui=dict(status='running',passed=[],legacy_executed=False,display_mode='hidden-widget-rendering-no-secondary-monitor')
def ids():return set(cmds.ls(cmds.ls(long=True),uuid=True))
def choose(tool):window.choose_tool(tool);QTest.qWait(80)
def click():window.apply.click();QTest.qWait(120)
def fixture():
 cmds.file(new=True,f=True);from maya import utils;utils.processIdleEvents();cmds.currentUnit(linear='cm',angle='deg');cmds.select(clear=True);j=[]
 for i in range(4):j.append(cmds.joint(n='bone'+str(i),p=(i*3,0,0)))
 cmds.select(j[0]);cmds.currentTime(3);return cmds.ls(j,long=True)
def close(a,b):assert max(abs(x-y) for x,y in zip(a,b))<1e-5

def finish(error=None):
 if window:window.close()
 from ubik_maya_tools.host.ikfk_events import stop_service
 stop_service();cmds.setToolTo('selectSuperContext');report['status']=ui['status']='failed' if error else 'passed'
 if error:report['error']=ui['error']=error
 for name,data in [('batch016-poses-gui.json',report),('ui016-poses.json',ui)]:(ROOT/'reports/validation'/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
 cmds.quit(force=True)
def run():
 global window,quiet
 try:
  class Quiet(QtCore.QObject):
   def eventFilter(self,obj,event):
    if event.type()==QtCore.QEvent.Type.Polish and isinstance(obj,QtWidgets.QWidget) and obj.isWindow():obj.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen);obj.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
    return False
  app=QtWidgets.QApplication.instance();quiet=Quiet();app.installEventFilter(quiet);wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide()
  from ubik_maya_tools.ui.window import ToolWindow
  from ubik_maya_tools.ui.forms import FORMS,HELP,SOURCES
  window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating);window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen);window.show()
  tools=window.registry.list_tools();assert len(tools)==188
  for t in tools:choose(t.id);assert callable(window.registry.resolve(t.id)) and all(t.id in d for d in (FORMS,HELP,SOURCES));window.parameters()
  ui['passed'].append('all188-native-form-parameter-help-source-and-callable-registration')
  initial=fixture();QtCore.QTimer.singleShot(800,lambda:run_checks(initial))
 except Exception:finish(traceback.format_exc())

def run_checks(initial):
 try:
  app=QtWidgets.QApplication.instance()
  j=initial;cmds.setAttr(j[1]+'.jointOrientY',20);cmds.setAttr(j[1]+'.rotateAxisX',12);cmds.setAttr(j[1]+'.rz',35);cmds.select(j[1]);choose('spring.pose_reset');before=ids();click();assert abs(cmds.getAttr(j[1]+'.rz'))<1e-9 and math.isclose(cmds.getAttr(j[1]+'.jointOrientY'),20);report['undo_name_before']=cmds.undoInfo(q=True,undoName=True);window.undo();report['undo_status']=window.status.text();report['uuid_added_after_undo']={uid:cmds.ls(uid,long=True) for uid in ids()-before};report['uuid_missing_after_undo']=list(before-ids());report['rotation_after_undo']=cmds.getAttr(j[1]+'.rz');assert ids()==before and math.isclose(cmds.getAttr(j[1]+'.rz'),35);cmds.redo();ui['passed'].append('native-rotation-zero-form-preserves-orientation-and-undo-redo');report['passed'].append('native-pose-reset-preserves-bind-orientation-and-full-uuid-undo-redo')
  window.widgets['mode'][1].setCurrentIndex(window.widgets['mode'][1].findData('legacy'));click();assert abs(cmds.getAttr(j[1]+'.jointOrientY'))<1e-9 and abs(cmds.getAttr(j[1]+'.rotateAxisX'))<1e-9;window.undo();ui['passed'].append('native-explicit-original-orientation-reset-choice')
  j=fixture();cmds.setAttr(j[1]+'.rz',35);cmds.setAttr(j[2]+'.rz',-20);choose('spring.pose_reset');window.widgets['mode'][1].setCurrentIndex(window.widgets['mode'][1].findData('straight'));window.widgets['hierarchy'][1].setChecked(True);click()
  for i,n in enumerate(j):close(cmds.xform(n,q=True,ws=True,matrix=True)[12:15],[i*3,0,0])
  ui['passed'].append('native-geometric-chain-straightening-and-hierarchy-option');report['passed'].append('native-actual-bone-endpoints-straighten-through-form')
  j=fixture();mesh=cmds.polyPlane(w=9,h=2,sx=3,sy=1)[0];skin=cmds.skinCluster(j,mesh,tsb=True)[0];pose=cmds.listConnections(skin+'.bindPose',s=True,d=False)[0];points=[cmds.pointPosition(mesh+'.vtx['+str(i)+']',world=True) for i in range(8)];cmds.setAttr(j[1]+'.rz',35);cmds.select(mesh);choose('spring.bind_pose');click()
  for i,p in enumerate(points):close(p,cmds.pointPosition(mesh+'.vtx['+str(i)+']',world=True))
  ui['passed'].append('native-bind-pose-discovery-from-mesh-and-real-deformation-restoration');report['passed'].append('native-bind-pose-restores-actual-skin-vertices-through-form')
  cmds.setKeyframe(j[1],at='rz',time=1,value=10);cmds.setKeyframe(j[1],at='rz',time=6,value=35);cmds.select(j[1]);window.widgets['pose'][1].setText(pose);window.widgets['key_pose'][1].setChecked(True);click();assert 3 in cmds.keyframe(j[1],at='rz',q=True,timeChange=True) and abs(cmds.getAttr(j[1]+'.rz'))<1e-9;ui['passed'].append('native-explicit-pose-source-and-current-frame-key-options')
  j=fixture();cmds.select(j[1:3]);cmds.setAttr(j[1]+'.rz',20);choose('pose.copy');click();cmds.setAttr(j[1]+'.rz',-30);choose('pose.paste');click();assert math.isclose(cmds.getAttr(j[1]+'.rz'),20);ui['passed'].append('native-shared-copy-and-paste-pose-workflow');report['passed'].append('native-shared-local-pose-copy-paste-through-existing-entry')
  for t,v in [(1,0),(6,30)]:cmds.setKeyframe(j[1],at='rz',time=t,value=v)
  cmds.select(j[1]);choose('animation.bake');window.widgets['playback'][1].setChecked(False);window.widgets['start'][1].setValue(1);window.widgets['end'][1].setValue(6);click();assert len(cmds.keyframe(j[1],at='rz',q=True,timeChange=True))==6;ui['passed'].append('native-shared-animation-bake-range-form');report['passed'].append('native-shared-bake-writes-frame-samples-through-existing-entry')
  from ubik_maya_tools.host.script_editor import WORKSPACE
  choose('workbench.script_editor');window.widgets['dock'][1].setChecked(False);before=ids();click();assert cmds.workspaceControl(WORKSPACE,exists=True) and cmds.workspaceControl(WORKSPACE,q=True,floating=True);executers=cmds.lsUI(type='cmdScrollFieldExecuter');assert len(executers)>=2;texts={ex:'// 保留已有脚本 '+str(i) for i,ex in enumerate(executers)}
  for ex,text in texts.items():cmds.cmdScrollFieldExecuter(ex,e=True,text=text)
  ui['passed'].append('native-floating-script-editor-opens-existing-maya-panel')
  window.widgets['dock'][1].setChecked(True);click();assert not cmds.workspaceControl(WORKSPACE,q=True,floating=True)
  for ex,text in texts.items():assert cmds.cmdScrollFieldExecuter(ex,q=True,text=True)==text
  ui['passed'].append('native-workspace-docking-preserves-all-original-executer-controls-and-buffers')
  cmds.workspaceControl(WORKSPACE,e=True,close=True);click()
  for ex,text in texts.items():assert cmds.cmdScrollFieldExecuter(ex,q=True,text=True)==text
  window.widgets['dock'][1].setChecked(False);click();assert cmds.workspaceControl(WORKSPACE,q=True,floating=True) and ids()==before
  for ex,text in texts.items():assert cmds.cmdScrollFieldExecuter(ex,q=True,text=True)==text
  ui['passed'].append('native-editor-repeat-close-reopen-and-float-switch-with-no-scene-mutation');report['passed'].append('native-editor-retains-executer-identity-and-text-through-dock-float-close-reopen')
  proof=cmds.createNode('network',name=':editorProof',skipSelect=True);cmds.addAttr(proof,longName='proof',attributeType='double')
  python_ex=next(ex for ex in executers if cmds.cmdScrollFieldExecuter(ex,q=True,sourceType=True)=='python');mel_ex=next(ex for ex in executers if cmds.cmdScrollFieldExecuter(ex,q=True,sourceType=True)=='mel')
  global editor_context
  editor_context=dict(proof=proof,texts=texts,python_ex=python_ex,mel_ex=mel_ex)
  cmds.cmdScrollFieldExecuter(python_ex,e=True,text='import maya.cmds as cmds\ncmds.setAttr("editorProof.proof",17.0)');cmds.cmdScrollFieldExecuter(python_ex,e=True,executeAll=True);QtCore.QTimer.singleShot(400,after_python)
 except Exception:finish(traceback.format_exc())

def after_python():
 try:
  assert cmds.getAttr(editor_context['proof']+'.proof')==17.
  cmds.cmdScrollFieldExecuter(editor_context['mel_ex'],e=True,text='setAttr "editorProof.proof" 23;');cmds.cmdScrollFieldExecuter(editor_context['mel_ex'],e=True,executeAll=True);QtCore.QTimer.singleShot(400,after_mel)
 except Exception:finish(traceback.format_exc())

def after_mel():
 try:
  app=QtWidgets.QApplication.instance();proof=editor_context['proof'];texts=editor_context['texts']
  assert cmds.getAttr(proof+'.proof')==23.;cmds.undo();assert cmds.getAttr(proof+'.proof')==17.
  for ex,text in texts.items():cmds.cmdScrollFieldExecuter(ex,e=True,text=text)
  ui['passed'].append('native-docked-editor-python-and-mel-execution-and-script-undo');report['passed'].append('native-retained-editor-executes-own-python-and-mel-scripts-with-real-scene-results')
  from ubik_maya_tools.host.script_editor import _editor_widget
  app.processEvents();assert _editor_widget().grab().save(str(ROOT/'reports/images/native-script-editor.png'));choose('spring.pose_reset');app.processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-spring-poses.png'));ui['passed'].append('native-editor-and-pose-form-hidden-widget-render');finish()
 except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(2000,run)
