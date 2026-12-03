import sys,json,traceback,random
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from maya import cmds
from ubik_maya_tools.host.qt import QtCore,QtWidgets
from ubik_maya_tools.features.rename import rename_nodes
from ubik_maya_tools.features.skinning import copy_skin_weights
from ubik_maya_tools.host.skin_weights import skin_data,write_weights
report=dict(status='running',passed=[],legacy_executed=False,host='Maya2025-GUI');ui_report=dict(status='running',passed=[],legacy_executed=False);window=None
def ids():return set(cmds.ls(cmds.ls(long=True),uuid=True))
def equal(a,b):assert len(a)==len(b) and all(abs(x-y)<1e-8 for x,y in zip(a,b)),(a,b)
def read(k,s):
 fn,p,c,j,w=skin_data(k,s);return j,w,list(fn.getBlendWeights(p,c))
def parity(a,b):
 aj,aw,ab=a;bj,bw,bb=b
 for v in range(len(aw)//len(aj)):equal([aw[v*len(aj)+aj.index(j)] for j in bj],bw[v*len(bj):(v+1)*len(bj)])
 equal(ab,bb)
def fresh():
 cmds.setToolTo('selectSuperContext')
 if cmds.artAttrSkinPaintCtx('userSkinPaint',exists=True):cmds.deleteUI('userSkinPaint')
 cmds.file(new=True,f=True);cmds.selectMode(object=True);cmds.select(clear=True)
def fixture():
 fresh();a=cmds.joint(n='root',p=(-2,0,0));b=cmds.joint(n='tip',p=(2,0,0));j=cmds.ls([a,b],long=True);m=cmds.polyPlane(n='source',w=4,h=4,sx=2,sy=2,ch=False)[0];t=cmds.duplicate(m,n='target')[0];s=cmds.listRelatives(m,s=True,f=True)[0];ts=cmds.listRelatives(t,s=True,f=True)[0];k=cmds.skinCluster(j,m,tsb=True,nw=0,sm=2,omi=False)[0];tk=cmds.skinCluster(list(reversed(j)),t,tsb=True,nw=0,sm=2,omi=False)[0]
 for skin,shape,seed in ((k,s,17),(tk,ts,88)):
  rng=random.Random(seed);data=[]
  for v in range(9):x=rng.random();data.extend((x,1-x))
  write_weights(skin,shape,data,blend_weights=[rng.random() for v in range(9)])
 cmds.select(t+'.vtx[2]');cmds.flushUndo();return m,s,k,t,ts,tk,j
def finish(error=None):
 from ubik_maya_tools.host.ikfk_events import stop_service
 stop_service()
 if window:window.close()
 cmds.setToolTo('selectSuperContext');report['status']=ui_report['status']='failed' if error else 'passed'
 if error:report['error']=ui_report['error']=error
 for name,data in [('batch015-interaction-regression-gui.json',report),('ui015-interaction-regression.json',ui_report)]: (ROOT/'reports/validation'/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
 cmds.quit(force=True)
def run():
 global window
 try:
  app=QtWidgets.QApplication.instance()
  for widget in app.topLevelWidgets():
   if widget.objectName()=='MayaWindow':widget.hide()
  m,s,k,t,ts,tk,j=fixture();old=read(tk,ts);cmds.connectAttr(j[0]+'.message',tk+'.paintTrans',f=True);write_weights(tk,ts,old[1]);cmds.artAttrSkinPaintCtx('userSkinPaint',whichTool='skinWeights');cmds.setToolTo('userSkinPaint');cmds.artAttrSkinPaintCtx('userSkinPaint',e=True,paintattrselected='skinCluster.'+tk+'.paintWeights',influence=j[0],opacity=.31,radius=.72);cmds.selectMode(component=True);cmds.hilite(t);highlight=cmds.ls(hilite=True,long=True);selection=cmds.ls(sl=True,long=True);before=ids();copy_skin_weights(source=m,nodes=[t],association='legacy');after=read(tk,ts);assert cmds.currentCtx()=='userSkinPaint' and cmds.ls(hilite=True,long=True)==highlight and cmds.ls(sl=True,long=True)==selection and ids()==before;cmds.undo();parity(read(tk,ts),old);assert cmds.ls(hilite=True,long=True)==highlight and tk in cmds.artAttrSkinPaintCtx('userSkinPaint',q=True,paintNodeArray=True).split();cmds.redo();parity(read(tk,ts),after);assert abs(cmds.artAttrSkinPaintCtx('userSkinPaint',q=True,opacity=True)-.31)<1e-6 and abs(cmds.artAttrSkinPaintCtx('userSkinPaint',q=True,radius=True)-.72)<1e-6
  report['passed'].append('native-gui-copy-existing-user-paint-context-selection-highlight-original-dq-and-uuid-undo-redo')
  fresh();a=cmds.createNode('transform',n='original');b=cmds.createNode('transform',n='child',p=a);before=ids();rename_nodes(nodes=[a],scope='hierarchy',mode='template',text='bone_#',lettering=True,letter_start='D');assert cmds.objExists('|bone_D|bone_E') and ids()==before;cmds.undo();assert cmds.objExists('|original|child');cmds.redo();assert cmds.objExists('|bone_D|bone_E')
  report['passed'].append('native-gui-hierarchy-template-letter-start-and-original-uuid-undo-redo')
  from ubik_maya_tools.ui.window import ToolWindow
  from ubik_maya_tools.ui.forms import FORMS,HELP,SOURCES
  secondary=next((sc for sc in app.screens() if sc!=app.primaryScreen()),None);area=(secondary or app.primaryScreen()).availableGeometry();window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
  if not secondary:window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
  ui_report['display_mode']='secondary-monitor' if secondary else 'hidden-widget-rendering-no-secondary-monitor';window.move(area.x(),area.y()+area.height()//2);window.resize(min(1100,area.width()),min(1000,area.height()//2));window.show();assert len(window.registry.list_tools())>=176
  for spec in window.registry.list_tools():window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={row[0] for row in FORMS[spec.id]} and spec.id in HELP and spec.id in SOURCES
  ui_report['passed'].append('all176-native-form-parameter-help-source-registration')
  def tool(name):window.choose_tool('kk.slider');window.choose_tool(name)
  def choice(name,value):window.widgets[name][1].setCurrentIndex(window.widgets[name][1].findData(value))
  def preview():window.preview.click();assert not window.status.text().startswith('工具未完成'),window.status.text()
  def apply():window.apply.click();assert not window.status.text().startswith('工具未完成'),window.status.text()
  fresh();objects=[cmds.createNode('transform',n='item'+str(i)) for i in range(3)];cmds.select(objects);tool('name.rename');choice('mode','template');window.widgets['text'][1].setText('joint_#_Ctrl');window.widgets['start'][1].setValue(3);window.widgets['step'][1].setValue(4);assert window.widgets['padding'][1].isHidden();preview();assert window.result.topLevelItem(1).text(1)=='joint_7_Ctrl';apply();assert cmds.objExists('joint_11_Ctrl');window.undo();assert all(cmds.objExists(n) for n in objects);cmds.redo();assert cmds.objExists('joint_11_Ctrl')
  ui_report['passed'].append('native-template-start-step-relevant-field-visibility-preview-apply-and-undo')
  cmds.undo();cmds.select(objects);tool('name.rename');choice('mode','template');window.widgets['text'][1].setText('finger_#');window.widgets['lettering'][1].setChecked(True);window.widgets['letter_start'][1].setText('y');window.widgets['uppercase'][1].setChecked(False);assert window.widgets['step'][1].isHidden() and not window.widgets['letter_start'][1].isHidden();preview();assert window.result.topLevelItem(2).text(1)=='finger_aa';apply();assert cmds.objExists('finger_aa');window.undo();cmds.select(objects);tool('name.rename');choice('mode','insert');window.widgets['text'][1].setText('_Ctrl_');window.widgets['insert_at'][1].setValue(4);window.widgets['search'][1].setText('ITEM');window.widgets['replacement'][1].setText('body');window.widgets['case_sensitive'][1].setChecked(False);preview();assert window.result.topLevelItem(0).text(1)=='body_Ctrl_0';apply();assert cmds.objExists('body_Ctrl_0');window.undo()
  ui_report['passed'].append('native-letter-start-case-insert-search-before-add-controls-preview-and-undo')
  cmds.select(objects);tool('name.rename');choice('mode','replace');window.widgets['text'][1].setText(r'item(\d)');window.widgets['replacement'][1].setText(r'body\1');window.widgets['regex'][1].setChecked(True);preview();apply();assert cmds.objExists('body2');window.undo();window.widgets['text'][1].setText('[');window.preview.click();assert window.status.text().startswith('工具未完成');fresh();m,s,k,t,ts,tk,j=fixture();tool('skin.copy');cmds.select(m);window.source_loaders['source'].click();choice('association','legacy');cmds.select(t);old=read(tk,ts);apply();window.undo();parity(read(tk,ts),old);cmds.redo();assert cmds.objExists(tk)
  ui_report['passed'].append('native-regex-preview-error-feedback-and-source-copy-legacy-association-original-dq-undo')
  fresh();objects=[cmds.createNode('transform',n='item'+str(i)) for i in range(3)];cmds.select(objects);tool('name.rename');choice('mode','template');window.widgets['text'][1].setText('control_#');window.widgets['lettering'][1].setChecked(True);window.widgets['letter_start'][1].setText('D');preview();app.processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-interaction-regression.png'))
  ui_report['passed'].append('native-relevant-form-layout-template-preview-render')
  finish()
 except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
