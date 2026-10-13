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
    (ROOT/'reports/validation/ui017-space-switch.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    cmds.quit(force=True)

def choose(tool):
    window.choose_tool(tool)
    QTest.qWait(40)

def click():
    report['last_error']=None
    assert window.apply.isEnabled()
    window.apply.click()
    QTest.qWait(100)
    assert report['last_error'] is None,report['last_error']

def matrix(node):
    return cmds.xform(node,query=True,worldSpace=True,matrix=True)

def close(left,right):
    assert max(abs(a-b) for a,b in zip(left,right))<1e-5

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
        quiet=Quiet()
        app.installEventFilter(quiet)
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
        assert len(window.registry.list_tools())==197
        for tool in window.registry.list_tools():
            choose(tool.id)
            assert callable(window.registry.resolve(tool.id))
            assert all(tool.id in source for source in (FORMS,HELP,SOURCES))
            window.parameters()
        report['passed'].append('all197-registered-tools-form-help-provenance-callable')
        cmds.file(new=True,force=True)
        utils.processIdleEvents()
        QtCore.QTimer.singleShot(800,checks)
    except Exception:finish(traceback.format_exc())

def checks():
    try:
        control=cmds.createNode('transform',name='handControl')
        driver=cmds.createNode('transform',name='movingPlatform')
        cmds.setAttr(control+'.translate',2,1,3)
        cmds.setAttr(driver+'.translate',10,0,0)
        cmds.playbackOptions(animationStartTime=1,animationEndTime=20)
        cmds.currentTime(5)
        control_id=cmds.ls(control,uuid=True)[0]
        pose=matrix(control)
        cmds.select(control)
        choose('animation.space_prepare')
        assert window.widgets['translation'][1].isChecked()
        click()
        control=cmds.ls(control_id,long=True)[0]
        assert control.count('|')==3
        close(matrix(control),pose)
        cmds.undo()
        assert cmds.ls(control_id,long=True)==['|handControl']
        report['passed'].append('prepare-form-click-native-hierarchy-and-undo')

        cmds.currentTime(5)
        choose('animation.space_attach')
        cmds.select(driver)
        window.source_loaders['target'].click()
        assert window.widgets['target'][1].text() in ('movingPlatform','|movingPlatform')
        control=cmds.ls(control_id,long=True)[0]
        cmds.select(control)
        click()
        control=cmds.ls(control_id,long=True)[0]
        close(matrix(control),pose)
        report['passed'].append('target-loader-attach-button-world-pose')

        choose('animation.space_inspect')
        cmds.select(control)
        click()
        assert window.result.topLevelItemCount()==1
        assert window.result.topLevelItem(0).childCount()==1
        assert 'movingPlatform' in window.result.topLevelItem(0).text(1)
        report['passed'].append('inspection-displays-active-target-and-keyframes')

        choose('animation.space_detach')
        click()
        close(matrix(control),pose)
        from ubik_maya_tools.features.space_switch import inspect_parent_space
        report['detach_status']=window.status.text()
        report['detach_native']=inspect_parent_space(nodes=[control]).details[0]
        choose('animation.space_inspect')
        click()
        report['detach_inspection']=[window.result.topLevelItem(i).text(1) for i in range(window.result.topLevelItemCount())]
        assert '自由状态' in window.result.topLevelItem(0).text(1),report['detach_inspection']
        report['passed'].append('detach-button-shows-free-space')
        choose('animation.space_attach')
        assert window.grab().save(str(ROOT/'reports/images/workbench-space-switch.png'))
        report['passed'].append('chinese-pyside6-space-switch-render')
        finish()
    except Exception:finish(traceback.format_exc())

QtCore.QTimer.singleShot(2000,run)
