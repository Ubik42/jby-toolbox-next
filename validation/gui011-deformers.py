"""Workbench model loading, new deformer actions and native paint entry."""
import sys,json,math,traceback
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
    (ROOT/'reports/validation/ui011-deformers.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    cmds.quit(force=True)
def click():
    window.apply.click();assert window.status.text().startswith('执行完成'),window.status.text()
def plane():return cmds.polyPlane(width=4,height=4,subdivisionsX=4,subdivisionsY=4)[0]
def data(kind):return [n for n in cmds.ls(type='network') if cmds.attributeQuery('ubikRigType',node=n,exists=True) and cmds.getAttr(n+'.ubikRigType')==kind]
def point(mesh,index=12):return cmds.pointPosition(mesh+f'.vtx[{index}]',world=True)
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
        assert len(window.registry.list_tools())==50
        for spec in window.registry.list_tools():
            window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={r[0] for r in FORMS[spec.id]}
        report['passed'].append('all-50-forms-and-defaults')
        cmds.file(new=True,force=True);mesh=plane();window.choose_tool('cluster.create_bound');cmds.select(mesh);window.source_loaders['mesh'].click();assert window.parameters()['mesh']=='|'+mesh
        window.widgets['radius'][1].setValue(2);cmds.select(mesh+'.vtx[12]');before=set(cmds.ls(uuid=True));click();meta=data('cluster-control-v1')[0];control=_role(meta,'control')[0];cluster=_role(meta,'deformer')[0]
        cmds.setAttr(control+'.translateY',1);assert abs(point(mesh)[1]-1)<1e-5;window.undo();window.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo()
        cmds.setAttr(control+'.clusterRadius',1);cmds.select(control);window.choose_tool('cluster.refresh_bound');click();assert (cmds.percent(cluster,mesh+'.vtx[13]',q=True,value=True) or [0])[0]==0;window.undo();assert cmds.percent(cluster,mesh+'.vtx[13]',q=True,value=True)[0]>.6
        report['passed'].append('cluster-model-loader-create-refresh-buttons-and-real-deformation-undo')
        cmds.setAttr(control+'.translateY',1);window.choose_tool('cluster.reset_bound');cmds.select(mesh);window.source_loaders['mesh'].click();click();assert abs(point(mesh)[1])<1e-5;window.undo();assert abs(point(mesh)[1]-1)<1e-5
        window.choose_tool('cluster.paint');cmds.select(mesh);window.source_loaders['mesh'].click();cmds.select(control);click();context=cmds.currentCtx();assert cmds.contextInfo(context,c=True)=='artAttr'
        token=cmds.artAttrCtx(context,q=True,attrSelected=True);assert cluster+'.weights' in token,token
        before_weights=cmds.percent(cluster,mesh+'.vtx[*]',q=True,value=True);cmds.artAttrCtx(context,e=True,selectedattroper='absolute',value=.35);cmds.artAttrCtx(context,e=True,clear=True)
        assert all(abs(w-.35)<1e-5 for w in cmds.percent(cluster,mesh+'.vtx[*]',q=True,value=True));window.undo();assert max(abs(a-b) for a,b in zip(before_weights,cmds.percent(cluster,mesh+'.vtx[*]',q=True,value=True)))<1e-5;cmds.setToolTo('selectSuperContext')
        report['passed'].append('model-wide-reset-button-and-cluster-controller-native-weight-paint')
        cmds.file(new=True,force=True);curve=cmds.curve(degree=1,point=[(0,0,0),(2,0,0),(4,1,0)]);cmds.select(curve);window.choose_tool('curve.cv_controls');before=set(cmds.ls(uuid=True));click();meta=data('curve-cv-controls-v1')[0];controls=_role(meta,'controls');assert len(controls)==3
        cmds.setAttr(controls[1]+'.translateZ',1);assert abs(cmds.pointPosition(curve+'.cv[1]',world=True)[2]-1)<1e-5;window.undo();window.undo();assert set(cmds.ls(uuid=True))==before
        report['passed'].append('per-CV-control-button-changes-real-curve-point-and-full-undo')
        cmds.file(new=True,force=True);mesh=plane();curve=cmds.curve(degree=1,point=[(-2,0,0),(0,0,0),(2,0,0)]);window.choose_tool('wire.create_rig');cmds.select(mesh);window.source_loaders['mesh'].click();window.widgets['dropoff'][1].setValue(4);cmds.select(curve);before=set(cmds.ls(uuid=True));click();meta=data('wire-rig-v1')[0];wire=_role(meta,'wire')[0];controls=_role(meta,'controls');assert len(controls)==3
        cmds.setAttr(controls[1]+'.translateY',1);assert abs(point(mesh)[1]-1)<1e-5;window.undo()
        app.processEvents();window.grab().save(str(ROOT/'reports/images/workbench-wire-rig.png'));window.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo()
        window.choose_tool('wire.paint');cmds.select(mesh);window.source_loaders['mesh'].click();cmds.select(controls[1]);click();context=cmds.currentCtx();assert cmds.contextInfo(context,c=True)=='artAttr'
        token=cmds.artAttrCtx(context,q=True,attrSelected=True);assert wire+'.weights' in token,token
        before_weights=cmds.percent(wire,mesh+'.vtx[*]',q=True,value=True);cmds.artAttrCtx(context,e=True,selectedattroper='absolute',value=.25);cmds.artAttrCtx(context,e=True,clear=True)
        assert all(abs(w-.25)<1e-5 for w in cmds.percent(wire,mesh+'.vtx[*]',q=True,value=True));window.undo();assert max(abs(a-b) for a,b in zip(before_weights,cmds.percent(wire,mesh+'.vtx[*]',q=True,value=True)))<1e-5;cmds.setToolTo('selectSuperContext')
        report['passed'].append('wire-loader-create-distance-deformation-undo-and-any-control-native-paint')
        window.choose_tool('cluster.create_bound');cmds.select(mesh);before=set(cmds.ls(uuid=True));window.apply.click();assert window.status.text().startswith('工具未完成');assert set(cmds.ls(uuid=True))==before
        window.choose_tool('wire.create_rig');window.resize(640,min(750,area.height()//2));app.processEvents();assert window.apply.isEnabled();assert window.scroll.widget().minimumWidth()<=window.scroll.viewport().width()
        report['passed'].append('invalid-component-feedback-and-narrow-workbench-scroll')
        finish()
    except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
