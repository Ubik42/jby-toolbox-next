import sys,json,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from maya import cmds,OpenMayaUI
from ubik_maya_tools.host.qt import QtCore,QtWidgets,wrap_instance
from PySide6.QtTest import QTest
from ubik_maya_tools.host.skin_weights import skin_data,write_weights
from ubik_maya_tools.features.weight_color_proxy import _records,create_weight_color_proxy,clear_weight_color_proxy
from ubik_maya_tools.host.vertex_priority import VertexPriority
window=None;report=dict(status='running',passed=[],legacy_executed=False);ui=dict(status='running',passed=[],legacy_executed=False)
def wait(ms=220):QTest.qWait(ms)
def ids():return set(cmds.ls(cmds.ls(long=True),uuid=True))
def equal(a,b):assert len(a)==len(b) and all(abs(x-y)<1e-8 for x,y in zip(a,b)),(a,b)
def priorities():return {flag:cmds.selectPriority(q=True,**{flag:True}) for flag in VertexPriority.wanted}
def fixture():
 cmds.file(new=True,f=True);j=[]
 for i in range(4):cmds.select(clear=True);j.append(cmds.joint(n='bone'+str(i),p=(i,0,0)))
 m=cmds.polyPlane(n='body',sx=2,sy=2,ch=False)[0];s=cmds.listRelatives(m,s=True,f=True)[0];k=cmds.skinCluster(j,m,tsb=True,nw=0,sm=2,omi=False)[0];data=[]
 for i in range(9):data.extend([.2+i*.01,.8-i*.01,0.,0.])
 write_weights(k,s,data,blend_weights=[.42]*9);cmds.select(s+'.vtx[0]');return m,s,k,cmds.ls(j,long=True)
def read(k,s):return skin_data(k,s)[-1]
def page():window.choose_tool('kk.slider');window.choose_tool('weight.inspect');wait();return window.inspector
def row(joint,vertex=0):
 root=window.result.topLevelItem(vertex)
 return next(root.child(i) for i in range(root.childCount()) if root.child(i).data(0,QtCore.Qt.ItemDataRole.UserRole)[1]==joint)
def pick(joint,vertex=0):window.result.setCurrentItem(row(joint,vertex));wait()
def finish(error=None):
 from ubik_maya_tools.host.ikfk_events import stop_service
 if window:window.close()
 stop_service();report['status']=ui['status']='failed' if error else 'passed'
 if error:report['error']=ui['error']=error
 for name,data in [('batch015-interaction-gui.json',report),('ui015-interaction.json',ui)]: (ROOT/'reports/validation'/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
 cmds.quit(force=True)
def run():
 global window
 try:
  from ubik_maya_tools.ui.window import ToolWindow
  from ubik_maya_tools.ui.forms import FORMS,HELP,SOURCES
  app=QtWidgets.QApplication.instance();wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide();secondary=next((s for s in app.screens() if s!=app.primaryScreen()),None);area=(secondary or app.primaryScreen()).availableGeometry();window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
  if not secondary:window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
  ui['display_mode']='secondary-monitor' if secondary else 'hidden-widget-rendering-no-secondary-monitor';window.move(area.x(),area.y()+area.height()//2);window.resize(min(1100,area.width()),min(1000,area.height()//2));window.show()
  for spec in window.registry.list_tools():window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={r[0] for r in FORMS[spec.id]} and spec.id in HELP and spec.id in SOURCES
  ui['passed'].append('all176-native-form-entry-help-source-and-extra-interaction-controls')
  m,s,k,j=fixture();p=page();before=ids();old=read(k,s);cmds.flushUndo();cmds.file(modified=False);window.refresh_selection();assert ids()==before and read(k,s)==old and cmds.undoInfo(q=True,undoQueueEmpty=True) and not cmds.file(q=True,modified=True)
  assert window.result.topLevelItemCount()==1;cmds.select(s+'.vtx[1]');wait();assert window.result.topLevelItem(0).toolTip(0)==s+'.vtx[1]';assert abs(float(row(j[0]).text(1))-.21)<1e-8
  cmds.skinPercent(k,s+'.vtx[1]',transformValue=[(j[0],.33),(j[1],.67)],normalize=False);wait(950);assert abs(float(row(j[0]).text(1))-.33)<1e-8
  cmds.undo();wait();assert abs(float(row(j[0]).text(1))-.21)<1e-8;cmds.redo();wait();assert abs(float(row(j[0]).text(1))-.33)<1e-8
  report['passed'].append('readonly-full-precision-component-change-native-weight-change-undo-redo-no-scene-dirty-or-undo-entry')
  ui['passed'].append('native-selection-and-weight-following-live-tree')
  p.auto.setChecked(False);cmds.select(s+'.vtx[2]');wait();assert window.result.topLevelItem(0).toolTip(0)==s+'.vtx[1]';p.value.setValue(.6);p.apply.click();assert '选择已改变' in window.status.text();window.apply.click();assert window.result.topLevelItem(0).toolTip(0)==s+'.vtx[2]';p.auto.setChecked(True);cmds.select([s+'.vtx[2]',s+'.vtx[3]']);wait();pick(j[0]);old=read(k,s);before=ids();cmds.flushUndo();p.value.setValue(.4);p.apply.click();equal(read(k,s)[8:12],[.4,.78,0.,0.]);equal(read(k,s)[12:16],[.4,.77,0.,0.]);assert ids()==before;cmds.undo();wait();equal(read(k,s),old);cmds.redo();wait();assert abs(read(k,s)[8]-.4)<1e-8
  p.mode.setCurrentIndex(p.mode.findData('add'));p.value.setValue(.1);p.apply.click();assert abs(read(k,s)[8]-.5)<1e-8;p.mode.setCurrentIndex(p.mode.findData('subtract'));p.apply.click();assert abs(read(k,s)[8]-.4)<1e-8
  p.mode.setCurrentIndex(p.mode.findData('set'));p.normalized.setChecked(True);p.value.setValue(.5);old=read(k,s);cmds.flushUndo();p.apply.click();assert abs(sum(read(k,s)[8:12])-1)<1e-8;cmds.undo();wait();equal(read(k,s),old);cmds.redo();wait();assert abs(sum(read(k,s)[8:12])-1)<1e-8
  cmds.setAttr(j[0]+'.liw',True);old=read(k,s);p.value.setValue(.9);p.apply.click();equal(read(k,s),old);assert '锁定' in window.status.text();cmds.setAttr(j[0]+'.liw',False)
  report['passed'].append('integrated-set-add-subtract-normalize-multivertex-single-undo-redo-locked-influence-and-stale-selection-preflight')
  ui['passed'].append('manual-refresh-auto-toggle-edit-mode-value-normalize-and-lock-feedback')
  p.normalized.setChecked(False);p.sync.setChecked(True);pick(j[1]);selected=cmds.ls(sl=True,long=True,flatten=True);assert p.selection_nodes()==[s+'.vtx[2]',s+'.vtx[3]'] and selected[-1]==j[1],selected;assert len(p.nodes)==2 and p.joint()==j[1];pick(j[0]);assert p.selection_nodes()==[s+'.vtx[2]',s+'.vtx[3]'] and cmds.ls(sl=True,long=True,flatten=True)[-1]==j[0];assert p.joint()==j[0]
  report['passed'].append('influence-row-viewport-sync-retains-components-and-replaces-only-selected-joint')
  ui['passed'].append('native-bone-row-selection-sync-and-selected-bone-edit-target')
  olddisplay=[cmds.getAttr(s+'.'+a) for a in ('overrideEnabled','overrideShading')];before=ids();p.color.setChecked(True);wait();assert len(_records())==1 and len(p.owned)==1;record,data=_records()[0];compute=next(cmds.ls(uid,long=True)[0] for uid in data['owned'] if cmds.nodeType(cmds.ls(uid,long=True)[0])=='ubikWeightColorProxy');assert cmds.ls(cmds.listConnections(compute+'.sourceInfluence',s=True,d=False),long=True)==[j[0]]
  pick(j[1]);assert cmds.ls(cmds.listConnections(compute+'.sourceInfluence',s=True,d=False),long=True)==[j[1]];p.value.setValue(.61);p.apply.click();assert abs(read(k,s)[9]-.61)<1e-8
  from maya.api import OpenMaya as om
  shape=next(cmds.ls(uid,long=True)[0] for uid in data['owned'] if cmds.nodeType(cmds.ls(uid,long=True)[0])=='mesh');selection=om.MSelectionList();selection.add(shape);fn=om.MFnMesh(selection.getDagPath(0));colors=fn.getVertexColors();assert colors;assert all(abs(a-b)<1e-5 for a,b in zip((colors[2].r,colors[2].g,colors[2].b),(1.,.2,0.)))
  p.color.setChecked(False);wait();assert not _records() and ids()==before and [cmds.getAttr(s+'.'+a) for a in ('overrideEnabled','overrideShading')]==olddisplay
  report['passed'].append('row-linked-owned-color-proxy-real-dg-vertex-colors-after-weight-edit-and-display-restoration')
  ui['passed'].append('native-color-checkbox-influence-row-and-live-weight-display')
  create_weight_color_proxy(j[0],nodes=[m]);record=_records()[0][0];identity=cmds.ls(record,uuid=True)[0];p.color.setChecked(True);assert not p.owned;window.choose_tool('kk.slider');wait();assert cmds.ls(identity);clear_weight_color_proxy(nodes=[m]);p=page();p.color.setChecked(True);assert p.owned;cmds.delete(m);wait();window.choose_tool('kk.slider');wait();assert not _records()
  report['passed'].append('preexisting-color-proxy-retained-on-page-close-and-owned-orphan-proxy-cleaned-after-source-deletion')
  baseline=priorities();lease=VertexPriority();lease.enable();p=page();assert priorities()==VertexPriority.wanted;window.choose_tool('kk.slider');assert priorities()==VertexPriority.wanted;lease.close();assert priorities()==baseline
  p=page();cmds.selectPriority(joint=13);window.choose_tool('kk.slider');assert priorities()['joint']==13;cmds.selectPriority(joint=baseline['joint']);assert priorities()==baseline
  report['passed'].append('native-priority-lease-multiple-owners-external-user-change-retention-and-page-close-restore')
  ui['passed'].append('native-priority-checkbox-and-restored-preference-lifecycle')
  m,s,k,j=fixture();p=page();cmds.select(s+'.vtx[4]');wait();pick(j[1]);file=ROOT/'work/inspection-interaction-scene.ma';cmds.file(rename=str(file));cmds.file(save=True,type='mayaAscii',f=True);old=read(k,s);cmds.file(new=True,f=True);wait();assert not p.nodes and not p.weights and p.joint_uuid is None and not p.color.isChecked();cmds.file(str(file),open=True,f=True);wait();assert not p.nodes;cmds.select(s+'.vtx[5]');wait();assert window.result.topLevelItem(0).toolTip(0)==s+'.vtx[5]';equal(read(k,s),old);assert len(window.events.callbacks)==7
  report['passed'].append('native-new-and-file-open-reset-stale-selection-influence-proxy-ownership-and-rebind-live-events')
  ui['passed'].append('native-scene-new-open-empty-state-and-fresh-selection-refresh')
  cmds.file(new=True,f=True);a=cmds.createNode('transform',n='itemA');b=cmds.createNode('transform',n='itemB');cmds.select(a);window.choose_tool('name.rename');window.widgets['text'][1].setText('control');wait();assert window.rename_plan and len(window.rename_plan.items)==1 and window.rename_plan.items[0].original=='|itemA';assert window.apply.isEnabled();cmds.select(b);wait();assert window.rename_plan.items[0].original=='|itemB';window.widgets['mode'][1].setCurrentIndex(window.widgets['mode'][1].findData('template'));window.widgets['text'][1].setText('joint_#_Ctrl');wait();assert window.result.topLevelItem(0).text(1)=='joint_1_Ctrl';before=ids();cmds.flushUndo();cmds.file(modified=False);window.invalidate_preview();wait();assert ids()==before and cmds.undoInfo(q=True,undoQueueEmpty=True) and not cmds.file(q=True,modified=True);window.apply.click();assert cmds.objExists('joint_1_Ctrl');cmds.undo();wait();assert cmds.objExists(b) and window.rename_plan.items[0].original=='|itemB';window.widgets['text'][1].setText('bad name');wait();assert not window.apply.isEnabled();window.widgets['text'][1].setText('joint_#');wait();assert window.apply.isEnabled();window.rename_auto.setChecked(False);window.widgets['text'][1].setText('manual_#');wait();assert window.rename_plan is None;window.preview.click();assert window.rename_plan.items[0].requested=='manual_1'
  report['passed'].append('automatic-rename-selection-parameter-history-invalid-input-and-manual-mode-readonly-preview-and-real-apply')
  ui['passed'].append('native-auto-rename-checkbox-selection-and-field-refresh-manual-preview-and-error-recovery')
  m,s,k,j=fixture();p=page();p.color.setChecked(True);wait();assert p.owned;original_priority=dict(VertexPriority.original);callbacks=list(window.events.callbacks);window.close();wait();assert not window.events.callbacks and window.weight_undo_callback is None and not window.selection_timer.isActive() and not window.refresh_timer.isActive() and not window.rename_timer.isActive();assert not _records() and not VertexPriority.owners and priorities()==original_priority
  report['passed'].append('window-close-owned-overlay-priority-timers-and-all-native-callback-cleanup')
  ui['passed'].append('native-window-close-cleanup-and-reopen-without-duplicate-live-handlers')
  window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen);window.show();cmds.select(s+'.vtx[6]');p=page();wait();assert p.nodes==[s+'.vtx[6]'];app.processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-live-inspection.png'))
  ui['passed'].append('native-reopened-live-weight-page-render')
  from ubik_maya_tools.features.skin_lod import add_lod_bones
  cmds.parent(j[1],j[0]);child=cmds.ls('bone1',long=True)[0];add_lod_bones(source=m,bones=[child]);window.choose_tool('weight.lod_inspect');window.apply.click();item=window.result.topLevelItem(0);assert item.text(0)=='bone1' and j[0] in item.text(1);before=ids();selected=cmds.ls(sl=True,long=True,flatten=True);window.result.setCurrentItem(item);wait();assert window.result.currentItem().text(0)=='bone1' and j[0] in window.result.currentItem().text(1) and ids()==before and cmds.ls(sl=True,long=True,flatten=True)==selected
  ui['passed'].append('native-paired-lod-source-receiver-row-selection-without-weight-page-side-effects')
  finish()
 except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
