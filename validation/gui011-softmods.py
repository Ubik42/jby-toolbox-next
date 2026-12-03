"""Actual Maya workbench softMod buttons and native Undo."""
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
    (ROOT/'reports/validation/ui011-softmods.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    cmds.quit(force=True)
def data(kind):return [n for n in cmds.ls(type='network') if cmds.attributeQuery('ubikRigType',node=n,exists=True) and cmds.getAttr(n+'.ubikRigType')==kind]
def plane():return cmds.polyPlane(width=4,height=4,subdivisionsX=4,subdivisionsY=4)[0]
def point(mesh):return cmds.pointPosition(mesh+'.vtx[12]',world=True)
def click():
    window.apply.click();assert window.status.text().startswith('执行完成'),window.status.text()
def run():
    global window
    try:
        from ubik_maya_tools.ui.window import ToolWindow
        from ubik_maya_tools.ui.forms import FORMS
        from ubik_maya_tools.host.qt import wrap_instance
        from ubik_maya_tools.features.deformer_rigs import _role
        app=QtWidgets.QApplication.instance();wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide()
        secondary=next((s for s in app.screens() if s!=app.primaryScreen()),None)
        area=(secondary or app.primaryScreen()).availableGeometry()
        window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        if not secondary:window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
        report['display_mode']='secondary-monitor' if secondary else 'hidden-widget-rendering-no-secondary-monitor'
        window.move(area.x(),area.y()+area.height()//2);window.resize(min(1100,area.width()),min(1000,area.height()//2));window.show()
        assert len(window.registry.list_tools())>=52
        for spec in window.registry.list_tools():
            window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={r[0] for r in FORMS[spec.id]}
        report['passed'].append('all-52-forms-and-defaults')
        cmds.file(new=True,force=True);mesh=plane();window.choose_tool('softmod.movable');window.widgets['radius'][1].setValue(2)
        cmds.select(mesh+'.vtx[12]');before=set(cmds.ls(uuid=True));click();meta=data('softmod-movable-v1')[0]
        control=_role(meta,'control')[0];center=_role(meta,'centerControl')[0]
        cmds.setAttr(control+'.translateZ',1);assert abs(point(mesh)[1]-1)<1e-5;window.undo()
        cmds.setAttr(center+'.translateX',.4);assert max(abs(v) for v in point(mesh))<1e-5;window.undo()
        window.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo()
        report['passed'].append('movable-button-radius-real-deformation-independent-center-and-creation-undo')
        cmds.file(new=True,force=True);a=plane();b=plane();window.choose_tool('softmod.surface');cmds.select([a,b]);window.source_loaders['geometries'].click()
        assert window.parameters()['geometries']==['|'+a,'|'+b],window.parameters()
        window.widgets['radius'][1].setValue(3);cmds.select(a+'.vtx[12]');before=set(cmds.ls(uuid=True));click()
        meta=data('softmod-surface-v1')[0];control=_role(meta,'control')[0];center=_role(meta,'centerControl')[0]
        assert len(cmds.ls(type='softMod'))==1
        cmds.setAttr(control+'.translateY',1)
        assert point(a)[1]>.99 and point(b)[1]>.99,(point(a),point(b));window.undo()
        cmds.setAttr(control+'.showCenterPivLoc',True);assert cmds.getAttr(center+'.visibility');window.undo()
        cmds.setAttr(control+'.centerPivX',2);assert max(abs(v) for v in point(a))<1e-5;window.undo()
        app.processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-softmod.png'))
        window.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo()
        report['passed'].append('multi-model-loader-single-native-deformer-button-center-visibility-and-undo')
        reference=data('softmod-reference-v1')[0];master=_role(reference,'master')[0]
        cmds.setAttr(master+'.translateX',.5);assert max(abs(v) for v in point(a))<1e-5;window.undo()
        cmds.select(a+'.vtx[13]');click();assert len(data('softmod-reference-v1'))==1;assert len(cmds.ls(type='softMod'))==2
        report['passed'].append('reference-master-keeps-rest-model-and-second-button-creation-reuses-reference')
        cmds.select(clear=True);before=set(cmds.ls(uuid=True));window.apply.click();assert window.status.text().startswith('工具未完成');assert set(cmds.ls(uuid=True))==before
        window.resize(640,min(750,area.height()//2));app.processEvents();assert window.apply.isEnabled();assert window.scroll.widget().minimumWidth()<=window.scroll.viewport().width()
        report['passed'].append('empty-selection-feedback-and-narrow-workbench-scroll')
        finish()
    except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
