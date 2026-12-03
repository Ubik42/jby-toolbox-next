import sys,json,traceback
from pathlib import Path
from maya import cmds,OpenMayaUI
from PySide6 import QtCore,QtWidgets
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
report={'status':'running','passed':[]};window=None

def finish(error=None):
    from ubik_maya_tools.host.ikfk_events import stop_service
    stop_service()
    if window:window.close()
    report['status']='failed' if error else 'passed'
    if error:report['error']=error
    (ROOT/'reports/validation/ui013-symmetry.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');cmds.quit(force=True)

def click():
    window.apply.click();assert window.status.text().startswith('执行完成'),window.status.text()

def run():
    global window
    try:
        from ubik_maya_tools.ui.window import ToolWindow
        from ubik_maya_tools.ui.forms import FORMS
        from ubik_maya_tools.host.qt import wrap_instance
        app=QtWidgets.QApplication.instance();wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide()
        secondary=next((s for s in app.screens() if s!=app.primaryScreen()),None);area=(secondary or app.primaryScreen()).availableGeometry()
        window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        if not secondary:window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
        report['display_mode']='secondary-monitor' if secondary else 'hidden-widget-rendering-no-secondary-monitor'
        window.move(area.x(),area.y()+area.height()//2);window.resize(min(1100,area.width()),min(1000,area.height()//2));window.show()
        assert len(window.registry.list_tools())>=63
        for spec in window.registry.list_tools():
            window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={r[0] for r in FORMS[spec.id]}
        report['passed'].append('all-63-forms-defaults-and-registered-parameters')
        cmds.file(new=True,force=True);base=cmds.polyPlane(width=4,height=4,subdivisionsX=4,subdivisionsY=4)[0];target=cmds.duplicate(base,name='target')[0]
        cmds.select(base);before=set(cmds.ls(uuid=True));window.choose_tool('target.symmetry_map');window.source_loaders['base'].click();click()
        assert len(set(cmds.ls(uuid=True))-before)==1;window.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo()
        report['passed'].append('load-base-create-scene-record-button-native-undo-redo')
        def choose(key,selection):
            window.choose_tool(key);cmds.select(base);window.source_loaders['base'].click();cmds.select(selection)
        def y(i):return cmds.pointPosition(target+f'.vtx[{i}]',world=True)[1]
        cmds.move(0,1,0,target+'.vtx[10]',relative=True);choose('target.mirror',target);click();assert abs(y(14)-1)<1e-5;window.undo();assert abs(y(14))<1e-5
        cmds.move(0,2,0,target+'.vtx[14]',relative=True);choose('target.flip',target);click();assert abs(y(10)-2)<1e-5 and abs(y(14)-1)<1e-5;window.undo()
        choose('target.mirror',target);app.processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-target-symmetry.png'))
        report['passed'].append('mirror-and-flip-buttons-real-target-points-and-whole-operation-undo')
        choose('target.mirror_selection',target+'.vtx[10]');click();assert all(v.endswith('.vtx[14]') for v in cmds.ls(sl=True,flatten=True));window.undo();assert cmds.ls(sl=True,flatten=True)==[target+'.vtx[10]']
        choose('target.select_moved',target);click();assert len(cmds.ls(sl=True,flatten=True))==2
        choose('target.reset',target+'.vtx[10]');click();assert abs(y(10))<1e-5 and abs(y(14)-2)<1e-5;window.undo();assert abs(y(10)-1)<1e-5
        choose('target.reset',target);click();assert abs(y(10))<1e-5 and abs(y(14))<1e-5;window.undo()
        window.choose_tool('target.check_symmetry');cmds.select(target);click();assert len(cmds.ls(sl=True,flatten=True))==2
        report['passed'].append('mirrored-selection-moved-selection-partial-full-reset-and-asymmetry-check-buttons-undo')
        cmds.select(clear=True);window.choose_tool('target.symmetry_map');before=set(cmds.ls(uuid=True));window.apply.click();assert window.status.text().startswith('工具未完成');assert set(cmds.ls(uuid=True))==before
        window.resize(640,min(750,area.height()//2));app.processEvents();assert window.apply.isEnabled();assert window.scroll.widget().minimumWidth()<=window.scroll.viewport().width()
        report['passed'].append('empty-base-error-feedback-and-narrow-layout')
        finish()
    except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
