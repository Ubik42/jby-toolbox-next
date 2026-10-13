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
    (ROOT/'reports/validation/ui017-reparent-proxy.json').write_text(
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
        assert len(window.registry.list_tools()) == 206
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
        root = cmds.createNode('transform', name='root')
        cmds.setAttr(root+'.scale', -1, 1.2, .8)
        cmds.setKeyframe(root+'.rotateY', time=1, value=0)
        cmds.setKeyframe(root+'.rotateY', time=20, value=35)
        control = cmds.createNode('joint', name='control', parent=root)
        cmds.setAttr(control+'.jointOrient', 10, 25, 3)
        cmds.setKeyframe(control+'.translateX', time=1, value=2)
        cmds.setKeyframe(control+'.translateX', time=20, value=5)
        cmds.currentTime(10)
        cmds.select(control)
        window.choose_tool('animation.reparent_create')
        QTest.qWait(50)
        report['last_error'] = None
        window.apply.click()
        QTest.qWait(200)
        assert report['last_error'] is None, report['last_error']
        control = cmds.ls('control', long=True)[0]
        proxy = tool._existing_proxy(control)[0]
        assert cmds.objExists(proxy) and window.result.topLevelItemCount() == 1
        report['passed'].append('native-create-button-builds-editable-proxy')
        cmds.select(control)
        window.choose_tool('animation.reparent_inspect')
        report['last_error'] = None
        window.apply.click()
        QTest.qWait(80)
        assert report['last_error'] is None and window.result.topLevelItemCount() == 1
        report['passed'].append('native-inspect-button-shows-proxy')
        cmds.currentTime(10)
        cmds.setKeyframe(proxy+'.translateY', time=10, value=cmds.getAttr(proxy+'.translateY')+2)
        cmds.select(control)
        window.choose_tool('animation.reparent_bake_delete')
        report['last_error'] = None
        window.apply.click()
        QTest.qWait(200)
        assert report['last_error'] is None, report['last_error']
        assert tool._existing_proxy(control) is None and not cmds.objExists(proxy)
        assert window.result.topLevelItemCount() == 1
        report['passed'].append('native-bake-button-returns-edited-motion-to-control')
        assert window.grab().save(str(ROOT/'reports/images/workbench-reparent-proxy.png'))
        report['passed'].append('reparent-proxy-result-render')
        cmds.undo()
        assert tool._existing_proxy(control) is not None
        cmds.redo()
        assert tool._existing_proxy(control) is None
        report['passed'].append('native-reparent-bake-undo-redo')
        finish()
    except Exception:
        finish(traceback.format_exc())

QtCore.QTimer.singleShot(2000, run)
