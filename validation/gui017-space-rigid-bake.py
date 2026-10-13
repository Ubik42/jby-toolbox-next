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
    (ROOT/'reports/validation/ui017-space-rigid-bake.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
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
        assert len(window.registry.list_tools())==203
        cmds.file(new=True,force=True)
        cmds.undoInfo(state=True,infinity=True)
        utils.processIdleEvents()
        QtCore.QTimer.singleShot(800,checks)
    except Exception:finish(traceback.format_exc())

def checks():
    try:
        from ubik_maya_tools.features import space_switch as tool
        control=cmds.polyCube(name='rigidControl')[0]
        rb=cmds.rigidBody(control,active=True)
        driver=cmds.createNode('transform',name='driver')
        cmds.playbackOptions(animationStartTime=1,animationEndTime=20)
        for time,x in ((1,0),(20,8)):cmds.setKeyframe(driver+'.translateX',time=time,value=x)
        cmds.currentTime(5)
        tool.switch_parent_space(target=driver,nodes=[control])
        control=cmds.ls('rigidControl',long=True)[0]
        cmds.select(control)
        window.choose_tool('animation.space_destroy')
        mode=window.widgets['mode'][1]
        mode.setCurrentIndex(mode.findData('bake'))
        assert window.parameters()['mode']=='bake'
        QTest.qWait(70)
        report['last_error']=None
        window.apply.click();QTest.qWait(200)
        assert report['last_error'] is None,report['last_error']
        control=cmds.ls('rigidControl',long=True)[0]
        assert not cmds.objExists(rb) and tool._control_nodes(control) is None
        report['passed'].append('native-bake-button-removes-rigid-and-space-hierarchy')
        assert all(cmds.listConnections(control+'.'+attr,source=True,destination=False,type='animCurve') for attr in tool.CHANNELS)
        report['passed'].append('native-bake-button-writes-six-direct-curves')
        assert window.result.topLevelItemCount()==1
        assert window.grab().save(str(ROOT/'reports/images/workbench-space-rigid-bake.png'))
        report['passed'].append('rigid-bake-result-render')
        cmds.undo()
        control=cmds.ls('rigidControl',long=True)[0]
        assert cmds.objExists(rb) and tool._control_nodes(control) is not None
        report['passed'].append('native-rigid-bake-undo-restores-network')
        finish()
    except Exception:finish(traceback.format_exc())

QtCore.QTimer.singleShot(2000,run)
