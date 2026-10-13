import json
import sys
import traceback
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from maya import cmds,OpenMayaUI,utils
from ubik_maya_tools.host.qt import QtCore,QtGui,QtWidgets,wrap_instance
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
    (ROOT/'reports/validation/ui017-space-live-timeline.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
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
        window=ToolWindow()
        window.show_error=lambda message:report.update(last_error=message)
        window.show()
        cmds.file(new=True,force=True)
        cmds.undoInfo(state=True,infinity=True)
        utils.processIdleEvents()
        QtCore.QTimer.singleShot(800,checks)
    except Exception:finish(traceback.format_exc())

def checks():
    try:
        from ubik_maya_tools.features import space_switch as tool
        control=cmds.createNode('transform',name='handControl')
        first=cmds.createNode('transform',name='platformA')
        second=cmds.createNode('transform',name='platformB')
        cmds.playbackOptions(minTime=1,maxTime=20,animationStartTime=1,animationEndTime=20)
        cmds.currentTime(5)
        tool.switch_parent_space(target=first,nodes=[control])
        control=cmds.ls('handControl',long=True)[0]
        cmds.currentTime(10)
        tool.switch_parent_space(target=second,nodes=[control])
        constraint=tool.inspect_parent_space(nodes=[control]).details[0]['constraint']
        cmds.select(control)
        window.choose_tool('animation.space_intervals')
        window.apply.click();QTest.qWait(100)
        assert window.space_timeline.records[0]['intervals'][2]['start']==10
        assert window.space_timer.isActive()
        report['passed'].append('initial-intervals-and-owned-refresh-timer')
        cmds.currentTime(12)
        QTest.qWait(650)
        assert window.space_timeline.current_time==12
        report['passed'].append('current-time-marker-follows-native-time')
        cmds.undoInfo(openChunk=True,chunkName='retime-switch')
        for _,alias in tool._target_data(constraint):
            cmds.keyframe(constraint+'.'+alias,edit=True,time=(10,10),timeChange=14)
        cmds.undoInfo(closeChunk=True)
        QTest.qWait(700)
        assert window.space_timeline.records[0]['intervals'][2]['start']==14
        assert window.result.topLevelItem(0).child(2).text(0).startswith('14–')
        report['passed'].append('native-key-retime-refreshes-colored-bar-and-table')
        cmds.undo()
        QTest.qWait(700)
        assert window.space_timeline.records[0]['intervals'][2]['start']==10
        report['passed'].append('undo-refreshes-parent-intervals')
        window.widgets['end'][1].setText('16')
        QTest.qWait(700)
        assert window.space_timeline.records[0]['intervals'][-1]['end_exclusive']==17
        report['passed'].append('range-field-refreshes-parent-intervals')
        rect,item,_=window.space_timeline._segments()[1]
        assert item['targets']==[first]
        def choose_popup():
            menu=QtWidgets.QApplication.activePopupWidget()
            assert isinstance(menu,QtWidgets.QMenu)
            report['popup_actions']=[action.text() for action in menu.actions()]
            action=next(action for action in menu.actions() if action.text()=='选择驱动物体')
            menu.triggered.connect(lambda chosen:report.update(popup_triggered=chosen.text()))
            QTest.mouseClick(menu,QtCore.Qt.MouseButton.LeftButton,pos=menu.actionGeometry(action).center())
        QtCore.QTimer.singleShot(100,choose_popup)
        point=rect.center().toPoint()
        event=QtGui.QContextMenuEvent(QtGui.QContextMenuEvent.Reason.Mouse,point,window.space_timeline.mapToGlobal(point))
        QtWidgets.QApplication.sendEvent(window.space_timeline,event)
        QTest.qWait(100)
        report['context_selection']=cmds.ls(selection=True,long=True)
        assert report['context_selection']==cmds.ls(first,long=True)
        report['passed'].append('colored-interval-context-menu-selects-driver')
        window.repaint();QTest.qWait(250)
        assert window.grab().save(str(ROOT/'reports/images/workbench-space-live-timeline.png'))
        window.choose_tool('animation.space_inspect')
        assert not window.space_timer.isActive()
        report['passed'].append('refresh-timer-stops-after-tool-switch')
        finish()
    except Exception:finish(traceback.format_exc())

QtCore.QTimer.singleShot(2000,run)
