import sys,json,traceback
from pathlib import Path
from maya import cmds,OpenMayaUI
from PySide6 import QtCore,QtWidgets
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
report={'status':'running','passed':[],'source_contour_parity':'exact-data-validated-in-batch014-kk-source-data','procedural_contour_parity':'optional-independent-variant-differs'};window=None
def finish(error=None):
    from ubik_maya_tools.host.ikfk_events import stop_service
    stop_service()
    if window:window.close()
    report['status']='failed' if error else 'passed'
    if error:report['error']=error
    (ROOT/'reports/validation/ui014-kk-create.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');cmds.quit(force=True)
def tool():window.choose_tool('kk.slider');window.choose_tool('kk.create')
def choice(key,value):w=window.widgets[key][1];w.setCurrentIndex(w.findData(value))
def click():window.apply.click();assert window.status.text().startswith('执行完成'),window.status.text()
def ids():return set(cmds.ls(long=True,uuid=True))
def equal(a,b):assert max(abs(x-y) for x,y in zip(a,b))<1e-4,(a,b)
def run():
    global window
    try:
        from ubik_maya_tools.ui.window import ToolWindow
        from ubik_maya_tools.ui.forms import FORMS
        from ubik_maya_tools.host.qt import wrap_instance
        app=QtWidgets.QApplication.instance();wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide()
        secondary=next((s for s in app.screens() if s!=app.primaryScreen()),None);area=(secondary or app.primaryScreen()).availableGeometry();window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        if not secondary:window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
        report['display_mode']='secondary-monitor' if secondary else 'hidden-widget-rendering-no-secondary-monitor';window.move(area.x(),area.y()+area.height()//2);window.resize(min(1100,area.width()),min(1000,area.height()//2));window.show()
        assert len(window.registry.list_tools())==108
        for spec in window.registry.list_tools():window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={r[0] for r in FORMS[spec.id]}
        report['passed'].append('all-108-form-registration-defaults-source-help')
        for number in range(1,29):
            for grouped in (True,False):
                cmds.file(new=True,force=True);tool();choice('shape',number);assert window.widgets['shape'][1].count()==28;window.widgets['upper_group'][1].setChecked(grouped);before=ids();click();name='|kk_control_grp|kk_control' if grouped else '|kk_control';assert cmds.objExists(name) and len(cmds.listRelatives(name,shapes=True))==1;window.undo();assert ids()==before
        report['passed'].append('28-shape-choice-values-both-upper-group-checkbox-modes-56-real-create-button-and-undo')
        from ubik_maya_tools.features.kk_shapes import preset
        for number in (1,8,15,16,26):
            cmds.file(new=True,force=True);tool();choice('shape',number);choice('geometry','procedural');choice('path_mode','multiple_shapes');before=ids();click();assert len(cmds.listRelatives('|kk_control_grp|kk_control',shapes=True))==len(preset(number));window.undo();assert ids()==before
        report['passed'].append('source-data-default-and-explicit-procedural-multiple-shape-choice-five-cases-and-undo')
        from ubik_maya_tools.features.kk_geometry_data import source_path, read_shapes
        cmds.file(new=True,force=True);tool();assert window.widgets['source_file'][1].isEnabled() and not window.widgets['path_mode'][1].isEnabled();choice('shape',10);window.widgets['source_file'][1].setText(str(source_path()));before=ids();click();shape=cmds.listRelatives('|kk_control_grp|kk_control',shapes=True,fullPath=True)[0];points=cmds.ls(shape+'.cv[*]',flatten=True);data,_=read_shapes();assert len(points)==len(data[10].points)
        for cv,p in zip(points,data[10].points):equal(cmds.xform(cv,q=True,os=True,t=True),p)
        window.undo();assert ids()==before
        window.widgets['source_file'][1].setText(str(ROOT/'local/missing-kk.mel'));window.apply.click();assert window.status.text().startswith('工具未完成') and ids()==before;choice('geometry','procedural');assert not window.widgets['source_file'][1].isEnabled() and window.widgets['path_mode'][1].isEnabled();click();window.undo();assert ids()==before
        report['passed'].append('explicit-original-data-path-exact-hand-cvs-missing-data-no-write-geometry-choice-field-enabling-independent-mode')
        cmds.file(new=True,force=True);a=cmds.createNode('transform',name='target_one');b=cmds.createNode('transform',name='target_two');cmds.xform(a,t=(2,4,6));cmds.xform(b,t=(8,-2,10));cmds.select([a,b]);tool();choice('shape',17);window.widgets['name'][1].setText('average_dome');window.widgets['size'][1].setValue(2);window.widgets['color'][1].setValue(13);window.widgets['locked_channels'][1].setText('tx sy v');before=ids();click();root='|average_dome_grp';control=root+'|average_dome';equal(cmds.xform(root,q=True,ws=True,t=True),(5,1,8));equal(cmds.getAttr(control+'.translate')[0],(0,0,0));assert cmds.getAttr(root+'.overrideColor')==13 and cmds.getAttr(root+'.translateX',lock=True);assert cmds.ls(sl=True,long=True)==['|target_one','|target_two'];window.undo();assert ids()==before
        report['passed'].append('multiple-target-selection-average-pose-custom-name-size-root-color-channel-fields-and-undo')
        cmds.file(new=True,force=True);tool();choice('shape',10);window.widgets['name'][1].setText('hand');click();first='|hand_grp|hand';cmds.select(first);window.choose_tool('kk.freeze');click();window.choose_tool('kk.mirror');click();mirrored='|hand_grp|hand_mirror';assert cmds.objExists(mirrored);cmds.select([first,mirrored]);window.choose_tool('kk.combine');click();assert not cmds.objExists(first) and len(cmds.listRelatives(mirrored,shapes=True))==2;window.undo();assert cmds.objExists(first)
        report['passed'].append('created-hand-real-freeze-mirror-combine-buttons-chained-workflow-and-undo')
        cmds.file(new=True,force=True);tool();window.widgets['name'][1].setText('invalid name');before=ids();window.apply.click();assert window.status.text().startswith('工具未完成') and ids()==before;tool();choice('shape',17);window.widgets['color'][1].setValue(31);click();window.refresh_selection();window.resize(640,min(750,area.height()//2));app.processEvents();assert window.scroll.widget().minimumWidth()<=window.scroll.viewport().width();window.resize(min(1100,area.width()),min(1000,area.height()//2));app.processEvents()
        spin=window.widgets['color'][1];line=spin.findChild(QtWidgets.QLineEdit);assert line.contentsRect().width()>=line.fontMetrics().horizontalAdvance(line.text())+8
        assert window.grab().save(str(ROOT/'reports/images/workbench-kk-create.png'))
        report['passed'].append('invalid-name-error-no-write-narrow-layout-two-digit-numeric-text-visible-native-widget-render')
        finish()
    except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
