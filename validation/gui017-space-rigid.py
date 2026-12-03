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
quiet=None

def finish(error=None):
    if window:window.close()
    from ubik_maya_tools.host.ikfk_events import stop_service
    stop_service()
    report['status']='failed' if error else 'passed'
    if error:report['error']=error
    (ROOT/'reports/validation/ui017-space-rigid.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    cmds.quit(force=True)

def run():
    global window,quiet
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
        window=ToolWindow()
        window.show_error=lambda message:report.update(last_error=message)
        window.show()
        assert len(window.registry.list_tools())>=203
        cmds.file(new=True,force=True)
        cmds.undoInfo(state=True,infinity=True)
        utils.processIdleEvents()
        QtCore.QTimer.singleShot(800,checks)
    except Exception:finish(traceback.format_exc())

def click(tool):
    window.choose_tool(tool)
    QTest.qWait(50)
    report['last_error']=None
    window.apply.click()
    QTest.qWait(140)
    assert report['last_error'] is None,report['last_error']

def checks():
    try:
        from ubik_maya_tools.features import space_switch as feature
        control=cmds.polyCube(name='rigidControl')[0]
        driver=cmds.createNode('transform',name='driver')
        rb=cmds.rigidBody(control,active=True)
        cmds.playbackOptions(animationStartTime=1,animationEndTime=20)
        cmds.currentTime(5)
        cmds.select(control)
        window.choose_tool('animation.space_attach')
        cmds.select(driver)
        window.source_loaders['target'].click()
        cmds.select(control)
        report['last_error']=None
        window.apply.click();QTest.qWait(140)
        assert report['last_error'] is None,report['last_error']
        control=cmds.ls('rigidControl',long=True)[0]
        assert cmds.getAttr(rb+'.active') is False and feature._control_nodes(control)
        report['passed'].append('native-attach-button-makes-rigid-passive')
        cmds.select(control)
        click('animation.space_keys_select')
        assert len(cmds.ls(selection=True,long=True))==9
        report['passed'].append('native-key-selection-includes-rigid-curves')
        cmds.currentTime(10)
        cmds.select(control)
        click('animation.space_detach')
        assert cmds.getAttr(rb+'.active') is True
        report['passed'].append('native-detach-button-makes-rigid-active')
        cmds.select(control)
        click('animation.space_destroy')
        control=cmds.ls('rigidControl',long=True)[0]
        assert feature._control_nodes(control) is None
        assert not cmds.keyframe(rb+'.active',query=True,timeChange=True)
        report['passed'].append('native-revert-button-resets-rigid-curves')
        assert window.grab().save(str(ROOT/'reports/images/workbench-space-rigid.png'))
        report['passed'].append('rigid-result-render')
        finish()
    except Exception:finish(traceback.format_exc())

QtCore.QTimer.singleShot(2000,run)
