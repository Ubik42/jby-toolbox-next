import sys,json,traceback
from pathlib import Path
from maya import cmds,OpenMayaUI
from PySide6 import QtCore,QtWidgets,QtTest
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
report={'status':'running','passed':[]};window=None
def finish(error=None):
    from ubik_maya_tools.host.ikfk_events import stop_service
    stop_service()
    if window:window.close()
    report['status']='failed' if error else 'passed'
    if error:report['error']=error
    (ROOT/'reports/validation/ui013-expression.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');cmds.quit(force=True)
def click():window.apply.click();assert window.status.text().startswith('执行完成'),window.status.text()
def run():
    global window
    try:
        from ubik_maya_tools.ui.window import ToolWindow
        from ubik_maya_tools.ui.forms import FORMS
        from ubik_maya_tools.host.qt import wrap_instance
        from ubik_maya_tools.features.target_symmetry import create_symmetry_map
        app=QtWidgets.QApplication.instance();wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide()
        secondary=next((s for s in app.screens() if s!=app.primaryScreen()),None);area=(secondary or app.primaryScreen()).availableGeometry()
        window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        if not secondary:window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
        report['display_mode']='secondary-monitor' if secondary else 'hidden-widget-rendering-no-secondary-monitor'
        window.move(area.x(),area.y()+area.height()//2);window.resize(min(1100,area.width()),min(1000,area.height()//2));window.show()
        assert len(window.registry.list_tools())>=69
        for spec in window.registry.list_tools():
            window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={r[0] for r in FORMS[spec.id]}
        report['passed'].append('all-69-forms-and-defaults')
        cmds.file(new=True,force=True);base=cmds.polyPlane(width=4,height=4,subdivisionsX=4,subdivisionsY=4)[0];a=cmds.duplicate(base,name='source')[0];b=cmds.duplicate(base,name='target')[0];create_symmetry_map(base=base)
        cmds.move(0,2,0,a+'.vtx[10]',relative=True);cmds.move(0,3,0,b+'.vtx[10]',relative=True)
        def y():return cmds.pointPosition(b+'.vtx[10]',local=True)[1]
        def near(v):assert abs(y()-v)<1e-5,(y(),v)
        def choose(key):
            window.choose_tool(key);cmds.select(base);window.source_loaders['base'].click();cmds.select(b+'.vtx[10]')
        for key,wanted in [('target.copy',2),('target.add',5),('target.subtract',1)]:
            choose(key)
            for field,node in [('source',a),('target',b)]:cmds.select(node);window.source_loaders[field].click()
            click();near(wanted);window.undo();near(3)
        report['passed'].append('copy-add-subtract-model-loaders-buttons-real-points-and-native-undo')
        choose('target.revert');slider=window.widgets['retention'][1];window.widgets['live'][1].setChecked(True);QtTest.QTest.qWait(180)
        for value,wanted in [(500,1.5),(1500,4.5),(-500,-1.5),(1000,3)]:
            slider.slider.setValue(value);QtTest.QTest.qWait(180);near(wanted);assert window.revert_plan
        before=cmds.undoInfo(q=True,undoName=True);QtTest.QTest.qWait(500);assert cmds.undoInfo(q=True,undoName=True)==before and not window.revert_timer.isActive()
        slider.slider.setValue(500);QtTest.QTest.qWait(180);near(1.5);window.revert_commit.click();slider.slider.setValue(500);QtTest.QTest.qWait(180);near(.75)
        app.processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-expression.png'))
        window.undo();near(1.5);assert not window.widgets['live'][1].isChecked() and window.revert_plan is None
        report['passed'].append('live-slider-initial-snapshot-overshoot-no-idle-repeat-commit-new-origin-and-undo-stops-live')
        slider.slider.setValue(1000);window.widgets['live'][1].setChecked(True);QtTest.QTest.qWait(180);cmds.move(0,1,0,b+'.vtx[10]',relative=True);slider.slider.setValue(250);QtTest.QTest.qWait(180);near(2.5);assert window.status.text().startswith('工具未完成') and not window.widgets['live'][1].isChecked()
        slider.slider.setValue(1000);window.widgets['live'][1].setChecked(True);QtTest.QTest.qWait(180);cmds.select(b+'.vtx[14]');window.refresh_selection();assert not window.widgets['live'][1].isChecked()
        report['passed'].append('external-model-edit-and-component-selection-change-stop-live-without-overwrite')
        choose('target.revert_base');cmds.select(a);window.source_loaders['alternate'].click();click()
        choose('target.reset');cmds.select(b);click();near(2);window.undo();near(2.5)
        cmds.move(0,-.5,0,b+'.vtx[10]',relative=True)
        choose('target.select_moved');cmds.select(b);click();assert not cmds.ls(sl=True)
        window.widgets['use_alternate'][1].setChecked(False);cmds.select(b);click();assert len(cmds.ls(sl=True,flatten=True))==1
        cmds.move(0,.5,0,b+'.vtx[10]',relative=True);near(2.5)
        choose('target.select_moved');cmds.select(b);click();assert len(cmds.ls(sl=True,flatten=True))==1
        choose('target.revert_base');window.widgets['clear'][1].setChecked(True);click();window.undo()
        report['passed'].append('alternate-reference-configure-reset-moved-check-clear-and-undo-buttons')
        choose('target.select_side');cmds.select(b);click();assert len(cmds.ls(sl=True,flatten=True))==15;window.undo()
        choose('target.add');window.widgets['source'][1].setText(base);window.widgets['target'][1].setText(b);window.apply.click();assert window.status.text().startswith('工具未完成');near(2.5)
        window.resize(640,min(750,area.height()//2));app.processEvents();assert window.scroll.widget().minimumWidth()<=window.scroll.viewport().width()
        report['passed'].append('side-selection-button-invalid-base-as-source-feedback-and-narrow-form-layout')
        finish()
    except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
