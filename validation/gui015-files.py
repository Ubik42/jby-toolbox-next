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
    (ROOT/'reports/validation/ui015-files.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');cmds.quit(force=True)
def tool(key):window.choose_tool('kk.slider');window.choose_tool(key)
def click():window.apply.click();assert not window.status.text().startswith('工具未完成'),window.status.text()
def equal(a,b):assert len(a)==len(b) and all(abs(x-y)<1e-9 for x,y in zip(a,b)),(a,b)
def run():
    global window
    try:
        from ubik_maya_tools.ui.window import ToolWindow
        from ubik_maya_tools.ui.forms import FORMS,HELP,SOURCES
        from ubik_maya_tools.features.weight_files import read_weight_file
        from ubik_maya_tools.features.skin_editing import set_weight
        app=QtWidgets.QApplication.instance();wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide();trusted=cmds.optionVar(q='SafeModeAllowedlistPaths') or [];assert str(ROOT/'src/ubik_maya_tools/host').replace('\\','/') in trusted
        secondary=next((s for s in app.screens() if s!=app.primaryScreen()),None);area=(secondary or app.primaryScreen()).availableGeometry();window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        if not secondary:window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
        report['display_mode']='secondary-monitor' if secondary else 'hidden-widget-rendering-no-secondary-monitor';window.move(area.x(),area.y()+area.height()//2);window.resize(min(1100,area.width()),min(1000,area.height()//2));window.show()
        assert len(window.registry.list_tools())==132
        for spec in window.registry.list_tools():window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={r[0] for r in FORMS[spec.id]} and spec.id in HELP and spec.id in SOURCES
        report['passed'].append('all132-native-forms-parameters-help-and-source-registration')
        cmds.file(new=True,force=True);j=[]
        for i in range(4):cmds.select(clear=True);j.append(cmds.joint(name='bone'+str(i),p=(i,0,0)))
        m=cmds.polyPlane(name='mesh',sx=2,sy=2,ch=False)[0];s=cmds.listRelatives(m,shapes=True,fullPath=True)[0];k=cmds.skinCluster(j,m,toSelectedBones=True,normalizeWeights=0)[0];j=skin_data(k,s)[3];write_weights(k,s,[.123456789123,.2,.3,.4]*9)
        def row(v=0):return skin_data(k,s,[v])[-1]
        path=ROOT/'local/weight-files/gui-完整权重.json';cmds.select(m+'.vtx[0:2]');tool('weight.export');window.widgets['overwrite'][1].setChecked(True)
        original_save=QtWidgets.QFileDialog.getSaveFileName;calls=[]
        QtWidgets.QFileDialog.getSaveFileName=lambda *args:(calls.append(args) or str(path),'')
        try:window.source_loaders['path'].click();assert window.widgets['path'][1].text()==str(path) and calls
        finally:QtWidgets.QFileDialog.getSaveFileName=original_save
        click();assert len(read_weight_file(path)['meshes'][0]['rows'])==3;before=path.read_bytes();window.widgets['overwrite'][1].setChecked(False);window.apply.click();assert window.status.text().startswith('工具未完成') and path.read_bytes()==before
        report['passed'].append('native-save-path-button-dialog-route-json-export-full-precision-and-overwrite-error')
        cmds.select(clear=True);tool('weight.file_info');original_open=QtWidgets.QFileDialog.getOpenFileName;QtWidgets.QFileDialog.getOpenFileName=lambda *args:(str(path),'')
        try:window.source_loaders['path'].click()
        finally:QtWidgets.QFileDialog.getOpenFileName=original_open
        click();assert window.result.topLevelItemCount()==3 and '记录 0' in window.result.topLevelItem(0).text(0);assert window.result.topLevelItem(0).child(0).text(1)==format(.123456789123,'.17g')
        report['passed'].append('native-open-path-button-file-model-index-and-full-precision-tree-without-selection')
        set_weight(j[0],.8,nodes=[m]);cmds.select(m);tool('weight.import');window.widgets['path'][1].setText(str(path));click();equal(row(),[.123456789123,.2,.3,.4]);assert row(8)[0]==.8 and '跳过 6' in window.status.text();window.undo();assert row()[0]==.8
        window.widgets['normalized'][1].setChecked(True);click();assert abs(sum(row())-1)<1e-12;window.undo();window.widgets['mesh_index'][1].setValue(4);before=row();window.apply.click();assert window.status.text().startswith('工具未完成');equal(row(),before)
        report['passed'].append('native-indexed-file-import-missing-row-feedback-normalize-option-undo-and-invalid-record')
        cmds.select(m+'.vtx[0]',m+'.vtx[8]');tool('weight.hold_sources');w=window.widgets['space'][1];w.setCurrentIndex(w.findData('world'));click();assert json.loads(cmds.getAttr('ubikHeldWeightSources.data'))['space']=='world';window.undo();assert not cmds.objExists('ubikHeldWeightSources');w.setCurrentIndex(w.findData('object'));click();set_weight(j[0],.9,nodes=[m+'.vtx[8]'])
        target=cmds.polyPlane(name='target',sx=2,sy=2,ch=False)[0];ts=cmds.listRelatives(target,shapes=True,fullPath=True)[0];tk=cmds.skinCluster(j,target,toSelectedBones=True,normalizeWeights=0)[0];cmds.select(target+'.vtx[8]');tool('weight.nearest');window.widgets['keep_sources'][1].setChecked(False);click();equal(skin_data(tk,ts,[8])[-1],[.9,.2,.3,.4]);assert not cmds.objExists('ubikHeldWeightSources');window.undo();assert cmds.objExists('ubikHeldWeightSources')
        report['passed'].append('native-held-source-two-spaces-live-nearest-copy-clear-toggle-and-single-undo')
        tool('weight.clear_sources');click();assert not cmds.objExists('ubikHeldWeightSources');window.undo();assert cmds.objExists('ubikHeldWeightSources');cmds.select(target+'.vtx[4]');tool('weight.nearest');window.widgets['max_distance'][1].setValue(.0001);before=skin_data(tk,ts,[4])[-1];click();assert '跳过 1' in window.status.text();equal(skin_data(tk,ts,[4])[-1],before)
        report['passed'].append('native-clear-record-undo-and-nearest-distance-limit-feedback-no-write')
        cmds.select(target+'.vtx[4]');tool('weight.select_vertices');w=window.widgets['mode'][1];click();assert len(cmds.ls(sl=True,flatten=True))==9;window.undo();assert len(cmds.ls(sl=True,flatten=True))==1;click();w.setCurrentIndex(w.findData('shrink'));click();assert len(cmds.ls(sl=True,flatten=True))==1
        w.setCurrentIndex(w.findData('wave'));click();first=set(cmds.ls(sl=True,flatten=True));assert len(first)==8;click();assert not cmds.ls(sl=True);window.undo();assert set(cmds.ls(sl=True,flatten=True))==first;w.setCurrentIndex(w.findData('reset_wave'));click();assert not cmds.objExists('ubikWeightWave');window.undo();assert cmds.objExists('ubikWeightWave')
        report['passed'].append('grow-shrink-wave-reset-four-native-mode-choices-selection-history-and-undo')
        cmds.select(target+'.vtx[0]');w.setCurrentIndex(w.findData('element'));click();assert len(cmds.ls(sl=True,flatten=True))==9;w.setCurrentIndex(w.findData('ring'));click();assert cmds.ls(sl=True,flatten=True)
        tool('weight.select_influences');click();assert set(cmds.ls(sl=True,long=True))==set(j);window.undo();cmds.select(target+'.vtx[0]');window.widgets['nonzero_only'][1].setChecked(True);click();assert cmds.ls(sl=True,type='joint')
        report['passed'].append('native-element-ring-and-registered-positive-influence-selection-buttons')
        tool('weight.file_info');window.widgets['path'][1].setText(str(path));click();window.refresh_selection();app.processEvents();window.resize(640,min(750,area.height()//2));app.processEvents();window.resize(min(1100,area.width()),min(1000,area.height()//2));app.processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-weight-file.png'))
        report['passed'].append('file-picker-form-narrow-layout-and-final-native-numeric-result-render')
        finish()
    except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
