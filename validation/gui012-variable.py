"""Actual Maya GUI buttons for variable FK and IK."""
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
    (ROOT/'reports/validation/ui012-variable.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');cmds.quit(force=True)
def path():return cmds.curve(degree=3,point=[(0,0,0),(3,0,0),(6,0,0),(10,0,0)])
def data():return [n for n in cmds.ls(type='network') if cmds.attributeQuery('ubikRigType',node=n,exists=True) and cmds.getAttr(n+'.ubikRigType')=='variable-kinematics-v1']
def click():window.apply.click();assert window.status.text().startswith('执行完成'),window.status.text()
def run():
    global window
    try:
        from ubik_maya_tools.ui.window import ToolWindow
        from ubik_maya_tools.ui.forms import FORMS
        from ubik_maya_tools.host.qt import wrap_instance
        from ubik_maya_tools.features.deformer_rigs import _role
        app=QtWidgets.QApplication.instance();wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide()
        secondary=next((s for s in app.screens() if s!=app.primaryScreen()),None);area=(secondary or app.primaryScreen()).availableGeometry()
        window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        if not secondary:window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
        report['display_mode']='secondary-monitor' if secondary else 'hidden-widget-rendering-no-secondary-monitor'
        window.move(area.x(),area.y()+area.height()//2);window.resize(min(1100,area.width()),min(1000,area.height()//2));window.show()
        assert len(window.registry.list_tools())==54
        for spec in window.registry.list_tools():
            window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={r[0] for r in FORMS[spec.id]}
        report['passed'].append('all-54-forms-and-defaults')
        cmds.file(new=True,force=True);curve=path();cmds.select(curve);window.choose_tool('rig.variable_fk');window.widgets['segments'][1].setValue(8);window.widgets['control_count'][1].setValue(2)
        before=set(cmds.ls(uuid=True));click();meta=data()[0];control=_role(meta,'controls')[0];joint=_role(meta,'joints')[-1]
        cmds.setAttr(control+'.position',5);cmds.setAttr(control+'.falloff',4);cmds.setAttr(control+'.rotateZ',25);assert cmds.xform(joint,q=True,ws=True,t=True)[1]>.1
        window.undo();window.undo();window.undo();window.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo()
        report['passed'].append('FK-button-count-parameters-actual-bending-and-full-creation-undo')
        cmds.file(new=True,force=True);curve=path();cmds.select(curve);window.choose_tool('rig.variable_ik');window.widgets['segments'][1].setValue(8);before=set(cmds.ls(uuid=True));click();meta=data()[0]
        control=_role(meta,'curveControls')[-1];master=_role(meta,'master')[0];joint=_role(meta,'joints')[-1]
        cmds.setAttr(control+'.translateX',5);assert cmds.xform(joint,q=True,ws=True,t=True)[0]>14.9
        cmds.setAttr(master+'.stretch',0);assert cmds.xform(joint,q=True,ws=True,t=True)[0]<11;window.undo();window.undo()
        app.processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-variable-ik.png'))
        window.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo()
        report['passed'].append('IK-button-per-CV-control-actual-stretch-setting-and-creation-undo')
        cmds.select(clear=True);before=set(cmds.ls(uuid=True));window.apply.click();assert window.status.text().startswith('工具未完成');assert set(cmds.ls(uuid=True))==before
        window.resize(640,min(750,area.height()//2));app.processEvents();assert window.apply.isEnabled();assert window.scroll.widget().minimumWidth()<=window.scroll.viewport().width()
        report['passed'].append('empty-selection-error-and-narrow-window-scroll')
        finish()
    except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
