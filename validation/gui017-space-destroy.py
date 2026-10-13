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
    (ROOT/'reports/validation/ui017-space-destroy.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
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
        assert len(window.registry.list_tools())==202
        for tool in window.registry.list_tools():
            window.choose_tool(tool.id)
            assert callable(window.registry.resolve(tool.id))
            assert all(tool.id in source for source in (FORMS,HELP,SOURCES))
            window.parameters()
        report['passed'].append('all202-registered-forms-help-sources-callables')
        cmds.file(new=True,force=True)
        utils.processIdleEvents()
        QtCore.QTimer.singleShot(800,checks)
    except Exception:finish(traceback.format_exc())

def checks():
    try:
        from ubik_maya_tools.features.space_switch import switch_parent_space
        def click():
            report['last_error']=None
            assert window.apply.isEnabled()
            window.apply.click()
            QTest.qWait(100)
            assert report['last_error'] is None,report['last_error']
        control=cmds.createNode('transform',name='handControl')
        driver=cmds.createNode('transform',name='platform')
        cmds.playbackOptions(animationStartTime=1,animationEndTime=20)
        for time,x in ((1,0),(20,10)):
            cmds.setKeyframe(driver+'.translateX',time=time,value=x)
        cmds.currentTime(5)
        switch_parent_space(target=driver,nodes=[control])
        control=cmds.ls('handControl',long=True)[0]
        cmds.select(control)
        window.choose_tool('animation.space_destroy')
        QTest.qWait(50)
        click()
        assert cmds.ls('handControl',long=True)==['|handControl'] and not cmds.ls('handControl_PH')
        report['passed'].append('native-revert-button-removes-owned-hierarchy')
        cmds.undo()
        control=cmds.ls('handControl',long=True)[0]
        cmds.select(control)
        window.choose_tool('animation.space_destroy')
        mode=window.widgets['mode'][1]
        mode.setCurrentIndex(mode.findData('bake'))
        QTest.qWait(50)
        assert window.current_tool_id=='animation.space_destroy'
        assert window.parameters()['mode']=='bake' and isinstance(window.parameters()['sample'],float)
        report['bake_parameters']=window.parameters()
        report['last_error']=None
        click()
        assert cmds.ls('handControl',long=True)==['|handControl'] and not cmds.ls('handControl_PH')
        assert cmds.keyframe('handControl.translateX',query=True,keyframeCount=True)>=20
        report['passed'].append('native-bake-button-writes-world-animation')
        window.scroll.widget().repaint()
        window.scroll.viewport().repaint()
        window.repaint()
        QTest.qWait(300)
        assert window.scroll.widget().grab().save(str(ROOT/'work/space-destroy-form.png'))
        assert window.grab().save(str(ROOT/'reports/images/workbench-space-destroy.png'))
        report['passed'].append('chinese-pyside6-destroy-form-render')
        finish()
    except Exception:finish(traceback.format_exc())

QtCore.QTimer.singleShot(2000,run)
