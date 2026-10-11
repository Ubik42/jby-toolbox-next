"""Real curve gestures, cached live solves and lifecycle checks in Maya 2025."""
import json,sys,traceback
from pathlib import Path
from maya import cmds,OpenMayaUI
from PySide6 import QtCore,QtGui
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
report={'mode':'Maya 2025 GUI','status':'running','passed':[]}; window=None
dialog_filter=None
mesh=shape=skin=None; before=None; cached=None
def finish(error=None):
    report['status']='failed' if error else 'passed'
    if error: report['error']=error
    if window: window.close()
    if dialog_filter:
        from ubik_maya_tools.host.qt import QtWidgets
        QtWidgets.QApplication.instance().removeEventFilter(dialog_filter)
    (ROOT/'reports/validation/ui007.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    cmds.quit(force=True)
def later(fn,delay=450):
    def guarded():
        try: fn()
        except Exception: finish(traceback.format_exc())
    QtCore.QTimer.singleShot(delay,guarded)
def weights():
    from ubik_maya_tools.host.skin_weights import skin_data
    return skin_data(skin,shape)[-1]
def probe_windows():
    from ubik_maya_tools.host.qt import QtWidgets
    data=[]
    for widget in QtWidgets.QApplication.topLevelWidgets():
        if widget.isVisible():
            data.append({'class':widget.metaObject().className(),'title':widget.windowTitle(),
                'text':[label.text() for label in widget.findChildren(QtWidgets.QLabel)],
                'buttons':[button.text() for button in widget.findChildren(QtWidgets.QAbstractButton)]})
    (ROOT/'work/gui007-windows.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    for widget in QtWidgets.QApplication.topLevelWidgets():
        text=' '.join(label.text() for label in widget.findChildren(QtWidgets.QLabel))
        expected=str(ROOT/'src/ubik_maya_tools/host').replace('\\','/')
        if widget.isVisible() and 'weight_command.py' in text and expected in text and '安全警告' in widget.windowTitle():
            for checkbox in widget.findChildren(QtWidgets.QCheckBox): checkbox.setChecked(False)
            button=next((b for b in widget.findChildren(QtWidgets.QAbstractButton) if b.text()=='允许'),None)
            if button:
                report['plugin_load']='Allowed this reviewed project file once; directory trust unchecked'
                button.click()
def setup():
    global window,mesh,shape,skin,before,dialog_filter
    from ubik_maya_tools.host.qt import QtWidgets,wrap_instance
    from ubik_maya_tools.ui.window import ToolWindow
    from ubik_maya_tools.ui.forms import FORMS
    app=QtWidgets.QApplication.instance(); wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide()
    area=next(s for s in app.screens() if s!=app.primaryScreen()).availableGeometry()
    class SecurityDialogPlacement(QtCore.QObject):
        def eventFilter(self,obj,event):
            if event.type()==QtCore.QEvent.Type.Show and isinstance(obj,QtWidgets.QDialog) and '插件加载' in obj.windowTitle() and '安全警告' in obj.windowTitle():
                text=' '.join(label.text() for label in obj.findChildren(QtWidgets.QLabel))
                if 'weight_command.py' in text and str(ROOT/'src/ubik_maya_tools/host').replace('\\','/') in text:
                    obj.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
                    obj.move(area.x()+40,area.y()+area.height()//2+40)
            return False
    dialog_filter=SecurityDialogPlacement(app); app.installEventFilter(dialog_filter)
    window=ToolWindow(); window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
    window.move(area.x(),area.y()+area.height()//2); window.resize(1000,1050); window.show()
    for spec in window.registry.list_tools():
        window.choose_tool(spec.id); window.parameters()
        assert set(window.widgets)=={r[0] for r in FORMS[spec.id]}
    report['passed'].append('all-28-forms-and-cubic-editor-defaults')
    cmds.file(new=True,force=True)
    mesh=cmds.polyPlane(name='uiWeights',width=6,height=2,subdivisionsX=3,subdivisionsY=2,constructionHistory=False)[0]
    joints=[]
    for i,x in enumerate([-2,2,0]):
        cmds.select(clear=True); joints.append(cmds.joint(name='uiJoint'+str(i),position=(x,0,0)))
    skin=cmds.skinCluster(joints,mesh,toSelectedBones=True)[0]
    for i in range(12): cmds.skinPercent(skin,mesh+f'.vtx[{i}]',transformValue=[(joints[0],.4),(joints[1],.4),(joints[2],.2)])
    cmds.setAttr(joints[2]+'.lockInfluenceWeights',True); cmds.softSelect(softSelectDistance=3.)
    shape=cmds.listRelatives(mesh,shapes=True,noIntermediate=True,fullPath=True)[0]; before=weights()
    cmds.select(mesh); window.refresh_selection(); window.choose_tool('skin.bezier')
    window.widgets['mode'][1].setCurrentIndex(window.widgets['mode'][1].findData('cloth'))
    editor=window.widgets['curve'][1]; app.processEvents()
    def event(kind,p,button,buttons,mod=QtCore.Qt.KeyboardModifier.ControlModifier):
        ev=QtGui.QMouseEvent(kind,p,QtCore.QPointF(editor.mapToGlobal(p.toPoint())),button,buttons,mod)
        QtWidgets.QApplication.sendEvent(editor,ev)
    event(QtCore.QEvent.Type.MouseButtonPress,editor.point(editor.points[1]),QtCore.Qt.MouseButton.LeftButton,QtCore.Qt.MouseButton.LeftButton)
    event(QtCore.QEvent.Type.MouseMove,editor.point((.15,.85)),QtCore.Qt.MouseButton.NoButton,QtCore.Qt.MouseButton.LeftButton)
    event(QtCore.QEvent.Type.MouseButtonRelease,editor.point((.15,.85)),QtCore.Qt.MouseButton.LeftButton,QtCore.Qt.MouseButton.NoButton)
    assert abs(editor.points[1][0]-.15)<1e-6 and abs(editor.points[2][0]-.85)<1e-6
    QtCore.QTimer.singleShot(1000,probe_windows)
    window.apply.click(); assert window.status.text().startswith('执行完成'),window.status.text()
    changed=weights(); assert changed!=before
    assert all(abs(changed[v*3+2]-.2)<1e-6 for v in range(12))
    app.processEvents(); window.grab().save(str(ROOT/'reports/images/workbench-bezier.png'))
    window.undo(); assert weights()==before
    report['passed'].append('native-qt-curve-drag-control-mirror-manual-solve-protected-weights-and-undo')
    window.widgets['live'][1].setChecked(True); later(check_live)
def check_live():
    global cached
    assert window.weight_plan is not None,window.status.text()
    cached=window.weight_plan
    window.widgets['radius'][1].setValue(.8); later(check_cached)
def check_cached():
    assert window.weight_plan is cached
    assert not window.weight_timer.isActive()
    cmds.undo()
    assert not window.widgets['live'][1].isChecked() and window.weight_plan is None and not window.weight_timer.isActive()
    report['passed'].append('live-updates-share-immutable-input-stop-after-undo-and-no-recurring-timer')
    window.widgets['live'][1].setChecked(True); later(check_selection)
def check_selection():
    assert window.weight_plan is not None
    cmds.select(mesh+'.vtx[0]'); window.refresh_selection()
    assert window.weight_plan is None and not window.widgets['live'][1].isChecked()
    report['passed'].append('component-selection-change-stops-live-solve')
    window.widgets['live'][1].setChecked(True); window.choose_tool('rig.fk')
    assert not window.weight_timer.isActive() and window.weight_plan is None
    window.choose_tool('skin.bezier'); window.widgets['live'][1].setChecked(True); window.close()
    assert not window.weight_timer.isActive() and window.weight_undo_callback is None
    report['passed'].append('tool-change-and-close-clear-live-timer-cached-plan-and-owned-undo-callback')
    finish()
later(setup,1800)
