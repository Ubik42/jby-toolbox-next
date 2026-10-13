import json
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from maya import cmds, OpenMayaUI, utils
from ubik_maya_tools.host.qt import QtCore, QtWidgets, wrap_instance
from PySide6.QtTest import QTest

report = {'status': 'running', 'passed': [], 'host': 'Maya2025-GUI', 'legacy_executed': False}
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
    (ROOT / 'reports/validation/ui017-space-reference-bake.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    cmds.quit(force=True)

def run():
    global window, quiet
    try:
        app = QtWidgets.QApplication.instance()
        screen = next((item for item in app.screens() if item != app.primaryScreen()), None)
        area = screen.availableGeometry() if screen else None
        if area:
            area.setTop(area.top() + area.height() // 2)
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
        assert len(window.registry.list_tools()) == 203
        cmds.file(new=True, force=True)
        cmds.undoInfo(state=True, infinity=True)
        utils.processIdleEvents()
        QtCore.QTimer.singleShot(800, checks)
    except Exception:
        finish(traceback.format_exc())

def checks():
    try:
        from ubik_maya_tools.features import space_switch as tool
        control = cmds.createNode('transform', name='handControl')
        cmds.setKeyframe(control + '.translateX', time=1, value=2)
        cmds.setKeyframe(control + '.translateX', time=20, value=5)
        tool.prepare_space_controls(nodes=[control])
        source = ROOT / 'local/space-reference-gui-source.ma'
        cmds.file(rename=str(source))
        cmds.file(save=True, type='mayaAscii', force=True)
        cmds.file(new=True, force=True)
        cmds.file(str(source), reference=True, namespace='hero')
        control = cmds.ls('hero:handControl', long=True)[0]
        handle, snap = tool._control_nodes(control)
        driver = cmds.createNode('transform', name='driver')
        cmds.setAttr(driver + '.translateX', 8)
        cmds.currentTime(5)
        tool.switch_parent_space(target=driver, nodes=[control])
        constraint = tool._constraint(handle)
        cmds.select(snap)
        window.choose_tool('animation.space_keys_select')
        QTest.qWait(50)
        report['last_error'] = None
        window.apply.click()
        QTest.qWait(100)
        assert report['last_error'] is None, report['last_error']
        selected = cmds.ls(selection=True, long=True) or []
        assert snap in selected and constraint in selected
        report['passed'].append('native-snap-selection-resolves-control-for-switch-keys')
        cmds.select(control)
        window.choose_tool('animation.space_destroy')
        mode = window.widgets['mode'][1]
        mode.setCurrentIndex(mode.findData('bake'))
        assert window.parameters()['mode'] == 'bake'
        QTest.qWait(50)
        report['last_error'] = None
        window.apply.click()
        QTest.qWait(150)
        assert report['last_error'] is None, report['last_error']
        assert cmds.objExists(handle) and cmds.objExists(snap)
        assert tool._constraint(handle) is None
        assert window.result.topLevelItemCount() == 1
        layers = cmds.ls('ubikSpaceReferenceBake*', type='animLayer')
        assert len(layers) == 1 and cmds.animLayer(layers[0], query=True, override=True)
        report['passed'].append('native-bake-button-preserves-reference-groups-and-writes-layer')
        assert window.grab().save(str(ROOT / 'reports/images/workbench-space-reference-bake.png'))
        report['passed'].append('reference-bake-result-render')
        cmds.undo()
        assert tool._constraint(handle) is not None and not cmds.objExists(layers[0])
        cmds.redo()
        assert tool._constraint(handle) is None and cmds.objExists(layers[0])
        report['passed'].append('native-reference-bake-undo-redo')
        finish()
    except Exception:
        finish(traceback.format_exc())

QtCore.QTimer.singleShot(2000, run)
