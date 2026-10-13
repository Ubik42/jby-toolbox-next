import json
import sys
import traceback
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from maya import cmds,OpenMayaUI,utils
from ubik_maya_tools.host.qt import QtCore,QtWidgets,wrap_instance
from PySide6.QtTest import QTest

report={'status':'running','passed':[],'host':'Maya2025-GUI','legacy_executed':False}
window=None
main=None
quiet=None

def finish(error=None):
    if window:window.close()
    from ubik_maya_tools.host.ikfk_events import stop_service
    stop_service()
    report['status']='failed' if error else 'passed'
    if error:report['error']=error
    (ROOT/'reports/validation/ui017-space-legacy.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    cmds.quit(force=True)

def run():
    global window,main,quiet
    try:
        app=QtWidgets.QApplication.instance()
        screen=next((item for item in app.screens() if item!=app.primaryScreen()),None)
        area=screen.availableGeometry() if screen else None
        if area:area.setTop(area.top()+area.height()//2)
        report['display_mode']='secondary-lower-half-nonactivating' if area else 'hidden-qt'
        class Quiet(QtCore.QObject):
            def eventFilter(self,obj,event):
                if event.type() in (QtCore.QEvent.Type.Polish,QtCore.QEvent.Type.Show) and isinstance(obj,QtWidgets.QWidget) and obj.isWindow():
                    obj.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
                    if area:obj.setGeometry(area)
                    else:obj.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
                return False
        quiet=Quiet();app.installEventFilter(quiet)
        main=wrap_instance(OpenMayaUI.MQtUtil.mainWindow())
        main.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        if area:main.setGeometry(area)
        else:main.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
        main.show()
        from ubik_maya_tools.ui.window import ToolWindow
        from ubik_maya_tools.ui.forms import FORMS,HELP,SOURCES
        window=ToolWindow()
        window.show_error=lambda message:report.update(last_error=message)
        window.show()
        assert len(window.registry.list_tools())==203
        for spec in window.registry.list_tools():
            window.choose_tool(spec.id)
            assert callable(window.registry.resolve(spec.id))
            assert all(spec.id in mapping for mapping in (FORMS,HELP,SOURCES))
            window.parameters()
        report['passed'].append('all203-registered-forms-help-sources-callables')
        cmds.file(new=True,force=True)
        cmds.undoInfo(state=True,infinity=True)
        utils.processIdleEvents()
        QtCore.QTimer.singleShot(800,checks)
    except Exception:finish(traceback.format_exc())

def checks():
    try:
        from ubik_maya_tools.features import space_switch as tool
        control=cmds.createNode('transform',name='handControl')
        snap=cmds.group(control,name='handControl_SN')
        handle=cmds.group(snap,name='handControl_PH')
        driver=cmds.createNode('transform',name='platform')
        constraint=cmds.parentConstraint(driver,handle,maintainOffset=False,name='handControl_PH_PC')[0]
        control=cmds.ls('handControl',long=True)[0]
        cmds.select(control)
        window.choose_tool('animation.space_adopt_legacy')
        QTest.qWait(50)
        report['last_error']=None
        window.apply.click();QTest.qWait(100)
        assert report['last_error'] is None,report['last_error']
        assert tool._control_nodes(control) is not None
        assert tool._constraint(tool._control_nodes(control)[0])==cmds.ls(constraint,long=True)[0]
        assert window.result.topLevelItemCount()==1
        report['passed'].append('native-adopt-button-adds-identity-and-message')
        assert window.grab().save(str(ROOT/'reports/images/workbench-space-legacy.png'))
        report['passed'].append('chinese-pyside6-legacy-adoption-result-render')
        cmds.undo()
        assert not cmds.attributeQuery('ubikSpaceHandle',node=handle,exists=True)
        assert cmds.objExists(constraint)
        cmds.redo()
        assert tool._control_nodes(control) is not None
        report['passed'].append('native-adoption-undo-redo-preserves-old-constraint')
        cmds.file(new=True,force=True)
        reference_path=ROOT/'local/legacy-space-gui-reference.ma'
        source_control=cmds.createNode('transform',name='handControl')
        source_snap=cmds.group(source_control,name='handControl_SN')
        cmds.group(source_snap,name='handControl_PH')
        cmds.file(rename=str(reference_path))
        cmds.file(save=True,type='mayaAscii',force=True)
        cmds.file(new=True,force=True)
        cmds.file(str(reference_path),reference=True,namespace='hero')
        handle=cmds.ls('hero:handControl_PH',long=True)[0]
        control=cmds.ls('hero:handControl',long=True)[0]
        driver=cmds.createNode('transform',name='driver')
        cmds.parentConstraint(driver,handle,maintainOffset=False,name='hero:handControl_PH_PC')
        cmds.select(control)
        window.choose_tool('animation.space_adopt_legacy')
        report['last_error']=None
        window.apply.click();QTest.qWait(100)
        assert report['last_error'] is None,report['last_error']
        assert tool._control_nodes(control) is not None and tool._constraint(handle) is not None
        report['passed'].append('native-button-adopts-referenced-prepared-hierarchy')
        finish()
    except Exception:finish(traceback.format_exc())

QtCore.QTimer.singleShot(2000,run)
