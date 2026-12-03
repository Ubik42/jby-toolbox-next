import sys,json,traceback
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
    (ROOT/'reports/validation/ui012-overlap.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');cmds.quit(force=True)
def click():window.apply.click();assert window.status.text().startswith('执行完成'),window.status.text()
def run():
    global window
    try:
        from ubik_maya_tools.ui.window import ToolWindow
        from ubik_maya_tools.ui.forms import FORMS
        from ubik_maya_tools.host.qt import wrap_instance
        from ubik_maya_tools.features.deformer_rigs import _role
        app=QtWidgets.QApplication.instance();wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide()
        secondary=next((s for s in app.screens() if s!=app.primaryScreen()),None);area=(secondary or app.primaryScreen()).availableGeometry()
        window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        if not secondary:window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
        report['display_mode']='secondary-monitor' if secondary else 'hidden-widget-rendering-no-secondary-monitor'
        window.move(area.x(),area.y()+area.height()//2);window.resize(min(1100,area.width()),min(1000,area.height()//2));window.show()
        assert len(window.registry.list_tools())>=56
        for spec in window.registry.list_tools():
            window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={r[0] for r in FORMS[spec.id]}
        report['passed'].append('all-56-forms-and-defaults')
        cmds.file(new=True,force=True);controls=[]
        for i in range(3):
            node=cmds.circle(name='control'+str(i),normal=(1,0,0),constructionHistory=False)[0]
            if controls:node=cmds.parent(node,controls[-1],relative=True)[0]
            cmds.setAttr(node+'.translateX',0 if i==0 else 3);controls.append(cmds.ls(node,long=True)[0])
        cmds.select(controls);cmds.currentTime(8);before=set(cmds.ls(uuid=True));window.choose_tool('animation.overlap')
        window.widgets['start_frame'][1].setText('1');window.widgets['end_frame'][1].setText('40')
        for field in ('wind','on_layer','keep_debug'):window.widgets[field][1].setChecked(True)
        click();assert cmds.currentTime(q=True)==8;assert max(cmds.getAttr(controls[0]+'.rotateZ',time=t) for t in range(1,41))-min(cmds.getAttr(controls[0]+'.rotateZ',time=t) for t in range(1,41))>1
        meta=next(n for n in cmds.ls(type='network') if cmds.attributeQuery('ubikRigType',node=n,exists=True) and cmds.getAttr(n+'.ubikRigType')=='overlap-animation-v1')
        root=_role(meta,'debugRoot')[0];assert cmds.ls(type='animLayer');app.processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-overlap.png'))
        window.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo()
        report['passed'].append('wind-delay-layer-debug-button-real-static-chain-motion-time-restore-full-undo-redo')
        old=cmds.getAttr(controls[0]+'.rotateZ',time=20);cmds.select(meta);window.choose_tool('animation.overlap_cleanup');click();assert not cmds.objExists(meta) and not cmds.objExists(root)
        assert abs(cmds.getAttr(controls[0]+'.rotateZ',time=20)-old)<1e-5;window.undo();assert cmds.objExists(meta) and cmds.objExists(root)
        report['passed'].append('cleanup-button-preserves-baked-animation-and-restores-debug-with-undo')
        cmds.select(clear=True);window.choose_tool('animation.overlap');before=set(cmds.ls(uuid=True));window.apply.click();assert window.status.text().startswith('工具未完成');assert set(cmds.ls(uuid=True))==before
        window.resize(640,min(750,area.height()//2));app.processEvents();assert window.apply.isEnabled();assert window.scroll.widget().minimumWidth()<=window.scroll.viewport().width()
        report['passed'].append('empty-selection-error-and-many-options-narrow-scroll')
        finish()
    except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
