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
    (ROOT/'reports/validation/ui017-space-events.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    cmds.quit(force=True)

def choose(tool):
    window.choose_tool(tool)
    QTest.qWait(35)

def click():
    report['last_error']=None
    assert window.apply.isEnabled()
    window.apply.click()
    QTest.qWait(90)
    assert report['last_error'] is None,report['last_error']

def position(node,time):
    return cmds.getAttr(node+'.worldMatrix[0]',time=time)[12:15]

def separation(a,b):
    return max(abs(x-y) for x,y in zip(a,b))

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
        assert len(window.registry.list_tools())==201
        for tool in window.registry.list_tools():
            choose(tool.id)
            assert callable(window.registry.resolve(tool.id))
            assert all(tool.id in source for source in (FORMS,HELP,SOURCES))
            window.parameters()
        report['passed'].append('all201-registered-forms-help-sources-and-callables')
        cmds.file(new=True,force=True)
        utils.processIdleEvents()
        QtCore.QTimer.singleShot(800,checks)
    except Exception:finish(traceback.format_exc())

def checks():
    try:
        from ubik_maya_tools.features import space_switch as tool
        control=cmds.createNode('transform',name='handControl')
        first=cmds.createNode('transform',name='platformA')
        second=cmds.createNode('transform',name='platformB')
        for t,x in [(1,5),(20,15)]:cmds.setKeyframe(first+'.tx',time=t,value=x)
        for t,x in [(1,-20),(20,-20)]:cmds.setKeyframe(second+'.tx',time=t,value=x)
        cmds.playbackOptions(minTime=1,maxTime=20,animationStartTime=1,animationEndTime=20)
        cmds.currentTime(5)
        tool.switch_parent_space(target=first,nodes=[control])
        control=cmds.ls('handControl',long=True)[0]
        cmds.currentTime(10)
        tool.switch_parent_space(target=second,nodes=[control])
        record=tool.inspect_parent_space(nodes=[control]).details[0]
        constraint,snap=record['constraint'],record['snap']

        cmds.currentTime(7)
        cmds.select(control)
        choose('animation.space_key_jump')
        click()
        assert cmds.currentTime(query=True)==10
        widget=window.widgets['direction'][1]
        widget.setCurrentIndex(widget.findData('previous'))
        click()
        assert cmds.currentTime(query=True)==5
        report['passed'].append('native-next-and-previous-switch-frame-buttons')

        choose('animation.space_keys_select')
        click()
        assert set(cmds.ls(selection=True,long=True))=={snap,constraint}
        report['passed'].append('native-select-both-constraint-and-snap')
        cmds.select(control)

        choose('animation.space_intervals')
        click()
        assert window.space_timeline is not None
        assert len(window.space_timeline.records)==1
        assert len(window.space_timeline._segments())==3
        assert window.result.topLevelItem(0).childCount()==3
        report['timeline_geometry']=[window.space_timeline.width(),window.space_timeline.height(),window.space_timeline.isVisible()]
        assert window.space_timeline.grab().save(str(ROOT/'work/space-timeline-widget.png'))
        report['passed'].append('interval-table-and-proportional-colored-bar-data')
        assert window.grab().save(str(ROOT/'reports/images/workbench-space-intervals.png'))
        report['passed'].append('chinese-pyside6-colored-parent-timeline-render')

        for _,alias in tool._target_data(constraint):
            cmds.keyframe(constraint+'.'+alias,edit=True,time=(10,10),timeChange=12)
        for attr in tool.CHANNELS:
            cmds.keyframe(snap+'.'+attr,edit=True,time=(10,10),timeChange=12)
        before=position(control,11.999)
        popped=position(control,12)
        assert separation(before,popped)>.5
        cmds.currentTime(12)
        cmds.select(control)
        choose('animation.space_repair')
        click()
        after=position(control,12)
        assert separation(before,after)<.01
        report['passed'].append('native-repair-button-removes-retimed-switch-pop')
        finish()
    except Exception:finish(traceback.format_exc())

QtCore.QTimer.singleShot(2000,run)
