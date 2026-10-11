import sys,json,traceback
from pathlib import Path
from maya import cmds,OpenMayaUI
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from ubik_maya_tools.host.qt import QtCore,QtWidgets,wrap_instance
from ubik_maya_tools.host.skin_weights import skin_data,write_weights
report=dict(status='running',passed=[],source_executed=False);window=None
def finish(error=None):
    from ubik_maya_tools.host.ikfk_events import stop_service
    stop_service()
    if window:window.close()
    report['status']='failed' if error else 'passed'
    if error:report['error']=error
    (ROOT/'reports/validation/ui015-weights.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');cmds.quit(force=True)
def tool(key):window.choose_tool('kk.slider');window.choose_tool(key)
def click():window.apply.click();assert not window.status.text().startswith('工具未完成'),window.status.text()
def equal(a,b):assert len(a)==len(b) and all(abs(x-y)<1e-9 for x,y in zip(a,b)),(a,b)
def run():
    global window
    try:
        from ubik_maya_tools.ui.window import ToolWindow
        from ubik_maya_tools.ui.forms import FORMS,HELP,SOURCES
        app=QtWidgets.QApplication.instance();wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide()
        # Trust only this project's owned undo command in the isolated test profile.
        trusted=cmds.optionVar(query='SafeModeAllowedlistPaths') or []
        assert str(ROOT/'src/ubik_maya_tools/host').replace('\\','/') in trusted,'Owned test profile must trust the project host directory before Maya starts.'
        report['trusted_plugin_location']=str(ROOT/'src/ubik_maya_tools/host')
        secondary=next((s for s in app.screens() if s!=app.primaryScreen()),None);area=(secondary or app.primaryScreen()).availableGeometry();window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        if not secondary:window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
        report['display_mode']='secondary-monitor' if secondary else 'hidden-widget-rendering-no-secondary-monitor';window.move(area.x(),area.y()+area.height()//2);window.resize(min(1100,area.width()),min(1000,area.height()//2));window.show()
        assert len(window.registry.list_tools())==124
        for spec in window.registry.list_tools():
            window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={r[0] for r in FORMS[spec.id]} and spec.id in HELP and spec.id in SOURCES
        report['passed'].append('all124-native-forms-parameters-help-and-source-registration')
        cmds.file(new=True,force=True);j=[]
        for i in range(4):cmds.select(clear=True);j.append(cmds.joint(name='bone'+str(i),p=(i,0,0)))
        m=cmds.polyPlane(name='mesh',sx=2,sy=2,ch=False)[0];s=cmds.listRelatives(m,shapes=True,fullPath=True)[0];k=cmds.skinCluster(j,m,toSelectedBones=True,normalizeWeights=0)[0];j=skin_data(k,s)[3];write_weights(k,s,[.1,.2,.3,.4]*9)
        def row(v=0):return skin_data(k,s,[v])[-1]
        cmds.select(m+'.vtx[0]');tool('weight.inspect');click();item=window.result.topLevelItem(0);assert item.childCount()==4 and item.child(0).text(1)==format(.1,'.17g') and '总和' in item.text(1)
        report['passed'].append('native-inspect-button-numeric-influence-tree-total-and-full-precision')
        tool('weight.set');window.widgets['joint'][1].setText(j[0]);window.widgets['value'][1].setValue(.6);click();equal(row(),[.6,.2,.3,.4]);window.undo();equal(row(),[.1,.2,.3,.4]);assert window.result.topLevelItem(0).child(0).text(1)==format(.1,'.17g')
        w=window.widgets['mode'][1];w.setCurrentIndex(w.findData('add'));window.widgets['value'][1].setValue(.05);click();equal(row(),[.15,.2,.3,.4]);w.setCurrentIndex(w.findData('subtract'));click();equal(row(),[.1,.2,.3,.4])
        report['passed'].append('native-set-add-subtract-mode-choices-and-undo-button')
        tool('weight.set');window.widgets['joint'][1].setText(j[0]);window.widgets['value'][1].setValue(.6);click();tool('weight.normalize');click();equal(row(),[.6/1.5,.2/1.5,.3/1.5,.4/1.5]);window.undo();equal(row(),[.6,.2,.3,.4]);window.undo()
        tool('weight.prune');window.widgets['threshold'][1].setValue(.21);click();equal(row(),[0.,0.,3/7,4/7]);window.undo();tool('weight.swap');window.widgets['first'][1].setText(j[0]);window.widgets['second'][1].setText(j[3]);click();equal(row(),[.4,.2,.3,.1]);window.undo()
        report['passed'].append('normalize-prune-swap-three-native-buttons-numeric-results-and-undo')
        tool('weight.copy_vertex');click();cmds.select(m+'.vtx[1]');tool('weight.set');window.widgets['joint'][1].setText(j[0]);window.widgets['value'][1].setValue(.8);click();tool('weight.paste_vertex');click();equal(row(1),[.1,.2,.3,.4]);window.undo();equal(row(1),[.8,.2,.3,.4])
        tool('weight.paste_vertex');window.widgets['normalized'][1].setChecked(True);click();assert abs(sum(row(1))-1)<1e-12
        report['passed'].append('copy-paste-native-buttons-scene-clipboard-normalize-option-and-undo')
        cmds.select(m);tool('weight.check_count');window.widgets['maximum'][1].setValue(3);click();assert len(cmds.ls(cmds.sets('ubikOverInfluenceVertices',q=True),flatten=True))==9;assert '9 个顶点超过' in window.status.text();window.undo();assert not cmds.objExists('ubikOverInfluenceVertices')
        report['passed'].append('native-influence-limit-button-result-count-selection-set-and-undo')
        tool('weight.copy_vertex');before=row();window.apply.click();assert window.status.text().startswith('工具未完成');equal(row(),before);cmds.select(m+'.vtx[0]');tool('weight.set');window.widgets['joint'][1].setText('missingBone');window.apply.click();assert window.status.text().startswith('工具未完成');equal(row(),before)
        report['passed'].append('multi-source-copy-and-missing-influence-native-ui-errors-no-weight-write')
        cmds.setAttr(j[0]+'.liw',True);cmds.select(m+'.vtx[0:2]');tool('weight.inspect');click();assert '已锁定' in window.result.topLevelItem(0).child(0).text(1);window.refresh_selection();app.processEvents();window.resize(640,min(750,area.height()//2));app.processEvents();window.resize(min(1100,area.width()),min(1000,area.height()//2));app.processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-weight-inspection.png'))
        report['passed'].append('locked-influence-label-multiple-vertex-tree-narrow-layout-and-native-widget-render')
        finish()
    except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
