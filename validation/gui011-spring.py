"""Actual workbench spring creation, source loading, freeze and Undo."""
import sys,json,traceback,math
from pathlib import Path
from maya import cmds,OpenMayaUI
from PySide6 import QtCore,QtWidgets
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
report={'status':'running','passed':[]};window=None
def finish(error=None):
    from ubik_maya_tools.host.ikfk_events import stop_service
    stop_service()
    if window:window.close()
    report['status']='failed' if error else 'passed'
    if error:report['error']=error
    (ROOT/'reports/validation/ui011-spring.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    cmds.quit(force=True)
def click():
    window.apply.click();assert window.status.text().startswith('执行完成'),window.status.text()
def nodes():
    meta=next(n for n in cmds.ls(type='network') if cmds.attributeQuery('ubikRigType',node=n,exists=True) and cmds.getAttr(n+'.ubikRigType')=='spring-curve-v1')
    return cmds.listConnections(meta+'.controller')[0],cmds.listConnections(meta+'.curve')[0]
def points(curve):return [cmds.pointPosition(cv,world=True) for cv in cmds.ls(curve+'.cv[*]',flatten=True)]
def run():
    global window
    try:
        from ubik_maya_tools.ui.window import ToolWindow
        from ubik_maya_tools.ui.forms import FORMS
        from ubik_maya_tools.host.qt import wrap_instance
        app=QtWidgets.QApplication.instance();wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide()
        area=next(s for s in app.screens() if s!=app.primaryScreen()).availableGeometry()
        window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        window.move(area.x(),area.y()+area.height()//2);window.resize(min(1100,area.width()),min(1000,area.height()//2));window.show()
        assert len(window.registry.list_tools())==45
        for spec in window.registry.list_tools():
            window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={r[0] for r in FORMS[spec.id]}
        report['passed'].append('all-45-forms-and-defaults')
        cmds.file(new=True,force=True);cmds.currentTime(80);before=set(cmds.ls(uuid=True))
        window.choose_tool('curve.spring_vertical');window.widgets['samples'][1].setValue(40);click();root,curve=nodes()
        tip=points(curve)[-1];assert abs(tip[1]-80/24*.5)<1e-5
        window.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo();assert len(points(curve))==40
        report['passed'].append('vertical-create-button-current-frame-shape-and-undo-redo')
        cmds.file(new=True,force=True);cmds.currentTime(160);source=cmds.curve(degree=1,point=[(0,0,0),(10,0,0)])
        window.choose_tool('curve.spring_path');cmds.select(source);window.source_loaders['source'].click();assert window.parameters()['source']=='|'+source
        window.widgets['samples'][1].setValue(40);window.widgets['speed'][1].setValue(.5);before=set(cmds.ls(uuid=True));click();root,curve=nodes();p=points(curve)
        assert abs(p[-1][0]-10*159/199)<1e-5
        app.processEvents();window.grab().save(str(ROOT/'reports/images/workbench-spring-curves.png'))
        window.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo();cmds.select(curve)
        window.choose_tool('curve.spring_freeze');click();assert not cmds.getAttr(root+'.liveSpring');window.undo();assert cmds.getAttr(root+'.liveSpring')
        click();cmds.currentTime(200);assert max(math.dist(a,b) for a,b in zip(p,points(curve)))<1e-5
        report['passed'].append('path-source-loader-live-shape-freeze-button-and-undo')
        cmds.select(source);window.apply.click();assert window.status.text().startswith('工具未完成');assert cmds.objExists(source)
        window.choose_tool('curve.spring_vertical');window.widgets['end_frame'][1].setValue(0);before=set(cmds.ls(uuid=True));window.apply.click();assert window.status.text().startswith('工具未完成');assert set(cmds.ls(uuid=True))==before
        report['passed'].append('unowned-curve-and-invalid-frame-feedback-without-scene-edits')
        window.choose_tool('curve.spring_path');window.resize(640,min(750,area.height()//2));app.processEvents();assert window.apply.isEnabled();assert window.scroll.widget().minimumWidth()<=window.scroll.viewport().width()
        report['passed'].append('narrow-window-scroll-and-execute-button')
        finish()
    except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
