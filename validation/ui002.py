"""Exercise actual Qt callbacks against Maya 2025 scene commands."""
import json
import os
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))


def main():
    gui = os.environ.get('UBIK_GUI_VALIDATION') == '1'
    if not gui:
        import maya.standalone
        print('Initializing Maya for Qt callbacks', flush=True)
        maya.standalone.initialize(name='python')
    report = {'status': 'failed', 'mode': 'Maya 2025 GUI' if gui else 'Maya 2025 standalone / Qt'}
    window = None
    try:
        from maya import cmds
        from ubik_maya_tools.host.qt import QtWidgets
        from ubik_maya_tools.ui.window import ToolWindow
        from ubik_maya_tools.ui.forms import FORMS
        app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        window = ToolWindow()
        if gui:
            from maya import OpenMayaUI
            from ubik_maya_tools.host.qt import QtCore, wrap_instance
            pointer = OpenMayaUI.MQtUtil.mainWindow()
            assert pointer, 'GUI host window is required'
            host = wrap_instance(pointer)
            host.hide()
            screens = app.screens()
            screen = next((s for s in screens if s != app.primaryScreen()), None)
            assert screen, 'Secondary monitor is required for this GUI test'
            area = screen.availableGeometry()
            window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
            window.move(area.x(), area.y() + area.height() // 2)
        window.show()
        app.processEvents()
        passed = []
        total_tools = len(window.registry.list_tools())
        for spec in window.registry.list_tools():
            window.choose_tool(spec.id)
            assert set(window.widgets) == {row[0] for row in FORMS[spec.id]}
            window.parameters()
        passed.append(f'all-{total_tools}-tool-forms-and-default-parameters')
        cmds.file(new=True, force=True)
        control = cmds.circle(name='body_control', constructionHistory=False)[0]
        shape = cmds.listRelatives(control, shapes=True, fullPath=True)[0]
        cmds.select(control)
        window.refresh_selection()
        window.choose_tool('controller.color')
        window.widgets['index'][1].setValue(13)
        window.apply.click()
        assert cmds.getAttr(shape + '.overrideColor') == 13
        assert '1 项已处理' in window.status.text(), window.status.text()
        window.undo()
        assert cmds.getAttr(shape + '.overrideColor') == 0
        passed.append('color-button-scene-write-result-and-undo')
        window.choose_tool('name.rename')
        window.widgets['mode'][1].setCurrentIndex(window.widgets['mode'][1].findData('prefix'))
        window.widgets['text'][1].setText('rig_')
        window.preview.click()
        assert window.apply.isEnabled() and window.result.topLevelItemCount() == 1
        window.widgets['text'][1].setText('anim_')
        assert not window.apply.isEnabled()
        window.preview.click()
        window.apply.click()
        assert cmds.objExists('anim_body_control'), window.status.text()
        assert cmds.ls(selection=True) == ['anim_body_control']
        window.undo()
        assert cmds.objExists('body_control')
        window.preview.click()
        cmds.select(clear=True)
        window.refresh_selection()
        assert not window.apply.isEnabled()
        passed.append('rename-preview-invalidation-apply-selection-and-undo')
        window.choose_tool('attribute.add_numeric')
        window.widgets['names'][1].setText('bad name!')
        window.apply.click()
        assert '工具未完成' in window.status.text()
        window.search.setText('不存在的工具')
        assert window.tools.count() == 0 and not window.apply.isEnabled()
        window.search.clear()
        assert window.tools.count() == total_tools and window.current_tool_id
        passed.append('invalid-input-and-empty-search-recovery')
        cmds.select(control)
        window.refresh_selection()
        window.choose_tool('controller.replace_shape')
        window.load_source(window.widgets['source'][1])
        assert window.widgets['source'][1].text() == '|body_control'
        passed.append('load-current-selection-as-source')
        window.choose_tool('name.rename')
        window.widgets['mode'][1].setCurrentIndex(window.widgets['mode'][1].findData('prefix'))
        window.widgets['text'][1].setText('rig_')
        window.preview.click()
        folder = ROOT / 'reports/images'
        folder.mkdir(parents=True, exist_ok=True)
        for label, size in [('wide', (1000, 850)), ('narrow', (660, 650))]:
            window.resize(*size)
            app.processEvents()
            assert window.grab().save(str(folder / f'workbench-{label}.png'))
        report.update(status='passed', maya_version=cmds.about(version=True), passed=passed)
    except Exception:
        report['error'] = traceback.format_exc()
        raise
    finally:
        if window:
            window.close()
        (ROOT / 'reports/validation/ui002.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
        if not gui:
            maya.standalone.uninitialize()


if __name__ == '__main__':
    main()
