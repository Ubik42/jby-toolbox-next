import json
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from maya import cmds, OpenMayaUI, utils
from ubik_maya_tools.host.qt import QtCore, QtWidgets, wrap_instance
from PySide6.QtTest import QTest

report = {'status':'running', 'passed':[], 'host':'Maya2025-GUI', 'legacy_executed':False}
window = None
quiet = None

def finish(error=None):
    if window:
        window.close()
    from ubik_maya_tools.host.ikfk_events import stop_service
    stop_service()
    report['status'] = 'failed' if error else 'passed'
    if error:
        report['error'] = error
    (ROOT/'reports/validation/ui017-reparent-relative-manual.json').write_text(
        json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    cmds.quit(force=True)

def run():
    global window, quiet
    try:
        app = QtWidgets.QApplication.instance()
        screen = next((item for item in app.screens() if item != app.primaryScreen()), None)
        area = screen.availableGeometry() if screen else None
        if area:
            area.setTop(area.top()+area.height()//2)
        report['display_mode'] = 'secondary-lower-half-nonactivating' if area else 'hidden-qt'
        class Quiet(QtCore.QObject):
            def eventFilter(self, obj, event):
                if event.type() in (QtCore.QEvent.Type.Polish, QtCore.QEvent.Type.Show) and isinstance(obj, QtWidgets.QWidget) and obj.isWindow():
                    obj.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
                    if area:
                        obj.setGeometry(area)
                    else:
                        obj.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
                return False
        quiet = Quiet()
        app.installEventFilter(quiet)
        main = wrap_instance(OpenMayaUI.MQtUtil.mainWindow())
        main.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        if area:
            main.setGeometry(area)
        else:
            main.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
        main.show()
        from ubik_maya_tools.ui.window import ToolWindow
        window = ToolWindow()
        window.show_error = lambda message: report.update(last_error=message)
        window.show()
        assert len(window.registry.list_tools()) == 210
        cmds.file(new=True, force=True)
        cmds.undoInfo(state=True, infinity=True)
        utils.processIdleEvents()
        QtCore.QTimer.singleShot(800, checks)
    except Exception:
        finish(traceback.format_exc())

def checks():
    try:
        from ubik_maya_tools.features import reparent_proxy as tool
        cmds.playbackOptions(animationStartTime=1, animationEndTime=20)
        control=cmds.createNode('transform',name='relativeControl')
        target=cmds.createNode('transform',name='relativeTarget')
        cmds.setKeyframe(control+'.translateX',time=1,value=1)
        cmds.setKeyframe(control+'.translateX',time=20,value=4)
        cmds.setKeyframe(target+'.translateY',time=1,value=0)
        cmds.setKeyframe(target+'.translateY',time=20,value=3)
        cmds.currentTime(10)
        cmds.select(control,target,replace=True)
        window.choose_tool('animation.reparent_relative')
        QTest.qWait(50)
        report['last_error']=None
        window.apply.click();QTest.qWait(180)
        assert report['last_error'] is None,report['last_error']
        proxy=tool._existing_proxy(control)[0]
        assert (cmds.listRelatives(proxy,parent=True,fullPath=True) or [None])[0]==cmds.ls(target,long=True)[0]
        report['passed'].append('native-relative-button-uses-last-selected-target')
        cmds.file(new=True,force=True)
        cmds.playbackOptions(animationStartTime=1,animationEndTime=20)
        control=cmds.createNode('transform',name='manualControl')
        cmds.setKeyframe(control+'.translateX',time=1,value=1)
        cmds.setKeyframe(control+'.translateX',time=20,value=5)
        cmds.currentTime(10)
        cmds.select(control)
        window.choose_tool('animation.reparent_manual_prepare')
        report['last_error']=None
        window.apply.click();QTest.qWait(130)
        assert report['last_error'] is None,report['last_error']
        proxy=tool._pending_proxy(control)
        assert proxy and cmds.ls(selection=True,long=True)==[proxy]
        report['passed'].append('native-manual-prepare-selects-pivot-locator')
        cmds.move(2,1,0,proxy,relative=True,worldSpace=True)
        window.choose_tool('animation.reparent_manual_complete')
        report['last_error']=None
        window.apply.click();QTest.qWait(180)
        assert report['last_error'] is None,report['last_error']
        assert tool._existing_proxy(control)[0]==proxy and tool._pending_proxy(control) is None
        report['passed'].append('native-manual-complete-accepts-selected-locator')
        assert window.grab().save(str(ROOT/'reports/images/workbench-reparent-manual.png'))
        report['passed'].append('manual-pivot-result-render')
        cmds.undo()
        assert tool._pending_proxy(control)==proxy and tool._existing_proxy(control) is None
        cmds.redo()
        assert tool._existing_proxy(control)[0]==proxy
        report['passed'].append('native-manual-complete-undo-redo')
        cmds.file(new=True,force=True)
        control=cmds.createNode('transform',name='cancelControl')
        cmds.setKeyframe(control+'.translateX',time=1,value=2)
        cmds.select(control)
        window.choose_tool('animation.reparent_manual_prepare')
        report['last_error']=None
        window.apply.click();QTest.qWait(100)
        assert report['last_error'] is None,report['last_error']
        proxy=tool._pending_proxy(control)
        window.choose_tool('animation.reparent_manual_cancel')
        report['last_error']=None
        window.apply.click();QTest.qWait(120)
        assert report['last_error'] is None,report['last_error']
        assert tool._pending_proxy(control) is None and not cmds.objExists(proxy)
        assert cmds.keyframe(control+'.translateX',query=True,keyframeCount=True)
        report['passed'].append('native-manual-cancel-preserves-source-animation')
        finish()
    except Exception:
        finish(traceback.format_exc())

QtCore.QTimer.singleShot(2000, run)
