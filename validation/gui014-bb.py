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
    (ROOT/'reports/validation/ui014-bb.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');cmds.quit(force=True)
def click():window.apply.click();assert window.status.text().startswith('执行完成'),window.status.text()
def choice(key,value):w=window.widgets[key][1];i=w.findData(value);assert i>=0;w.setCurrentIndex(i)
def select(key,node=None):window.choose_tool(key);cmds.select(node,replace=True) if node else cmds.select(clear=True)
def run():
    global window
    try:
        from ubik_maya_tools.ui.window import ToolWindow
        from ubik_maya_tools.ui.forms import FORMS
        from ubik_maya_tools.host.qt import wrap_instance
        from ubik_maya_tools.features.controller_shapes import STYLES
        from ubik_maya_tools.features.controller_library import _record
        from ubik_maya_tools.features.general import _curve_shapes
        from ubik_maya_tools.features.deformer_rigs import _role
        app=QtWidgets.QApplication.instance();wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide()
        secondary=next((s for s in app.screens() if s!=app.primaryScreen()),None);area=(secondary or app.primaryScreen()).availableGeometry()
        window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        if not secondary:window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
        report['display_mode']='secondary-monitor' if secondary else 'hidden-widget-rendering-no-secondary-monitor'
        window.move(area.x(),area.y()+area.height()//2);window.resize(min(1100,area.width()),min(1000,area.height()//2));window.show()
        assert len(window.registry.list_tools())>=88
        for spec in window.registry.list_tools():window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={r[0] for r in FORMS[spec.id]}
        report['passed'].append('all-88-forms-default-parsing-and-registered-controls')
        cmds.file(new=True,force=True);guide=cmds.createNode('transform',name='guide');cmds.setAttr(guide+'.translate',2,3,4);select('controller.create_library',guide);window.widgets['pivots'][1].setChecked(False);before=set(cmds.ls(uuid=True));click();meta=cmds.ls(type='network')[0];control=_role(meta,'control')[0];assert cmds.xform(control,q=True,ws=True,t=True)==[2,3,4];window.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo()
        report['passed'].append('create-selected-aligned-six-layer-rig-button-and-complete-undo-redo')
        select('controller.preset_shape',control)
        for style in STYLES:choice('style',style);click();assert _curve_shapes(control)
        select('controller.transform_shape',control);window.widgets['size'][1].setValue(2);window.widgets['angle'][1].setValue(90);before=cmds.xform(control,q=True,ws=True,matrix=True);click();assert cmds.xform(control,q=True,ws=True,matrix=True)==before;window.undo();select('controller.color',control);window.widgets['index'][1].setValue(17);click();assert all(cmds.getAttr(s+'.overrideColor')==17 for s in _curve_shapes(control))
        report['passed'].append('all-sixteen-preset-replacement-buttons-local-shape-transform-and-reused-color-button')
        select('controller.add_pivots',control);click();pivot=cmds.listConnections(control+'.ubikPivotControl',s=True,d=False)[0];cmds.setAttr(pivot+'.translate',1,2,3);assert cmds.getAttr(control+'.rotatePivot')[0]==(1.,2.,3.);select('controller.pivot_visibility',control);window.widgets['visible'][1].setChecked(False);click();assert not cmds.getAttr(pivot+'.visibility');window.undo();assert cmds.getAttr(pivot+'.visibility')
        report['passed'].append('pivot-add-and-visibility-buttons-real-pivot-connection-and-undo')
        select('controller.add_joint',control);choice('mode','constraint');click();joint=_role(meta,'joint')[0];select('controller.driver_group',control);click();driver=_role(meta,'driverGroup')[0];cmds.setAttr(control+'.translateX',3);assert cmds.xform(joint,q=True,ws=True,t=True)==cmds.xform(driver,q=True,ws=True,t=True);select('controller.rotate_order',control);choice('rotate_order','zyx');click();assert all(cmds.getAttr(n+'.rotateOrder')==5 for n in _role(meta,'layers'));window.undo();assert cmds.getAttr(control+'.rotateOrder')==0
        report['passed'].append('independent-joint-driver-group-real-follow-and-all-layer-rotate-order-buttons-undo')
        select('controller.offset_group',control);before=cmds.xform(control,q=True,ws=True,matrix=True);uid=cmds.ls(control,uuid=True)[0];click();control=cmds.ls(uid,long=True)[0];assert cmds.xform(control,q=True,ws=True,matrix=True)==before;window.undo();control=cmds.ls(uid,long=True)[0]
        a=cmds.circle(ch=False)[0];b=cmds.circle(ch=False)[0];select('controller.combine_shapes',[a,b]);before=set(cmds.ls(uuid=True));click();assert len(_curve_shapes(a))==2 and not cmds.objExists(b);window.undo();assert set(cmds.ls(uuid=True))==before
        report['passed'].append('offset-group-and-local-shape-combine-buttons-world-transform-source-deletion-and-full-undo')
        select('controller.basic');before=set(cmds.ls(uuid=True));click();assert cmds.objExists('asset_Geometry');window.undo();assert set(cmds.ls(uuid=True))==before;select('controller.reference');click();assert cmds.nodeType(cmds.listRelatives('Reference',shapes=True)[0])=='locator';window.undo();assert not cmds.objExists('Reference')
        b=cmds.polyPlane(ch=False)[0];select('controller.create_library',b);window.widgets['pivots'][1].setChecked(False);choice('process','skin');click();skin=cmds.ls(type='skinCluster')[0];j=cmds.skinCluster(skin,q=True,influence=True)[0];rig=next(n for n in cmds.listConnections(j+'.message',s=False,d=True,type='network') or [] if cmds.attributeQuery('ubikRigType',node=n,exists=True));ctrl=_role(rig,'control')[0];baseline=cmds.xform(b+'.vtx[0]',q=True,ws=True,t=True);cmds.setAttr(ctrl+'.translateY',2);actual=cmds.xform(b+'.vtx[0]',q=True,ws=True,t=True);assert abs(actual[1]-baseline[1]-2)<1e-6
        report['passed'].append('basic-hierarchy-reference-locator-buttons-and-single-joint-skin-button-real-model-deformation')
        select('controller.driver_group');before=set(cmds.ls(uuid=True));window.apply.click();assert window.status.text().startswith('工具未完成') and set(cmds.ls(uuid=True))==before
        select('controller.create_library');window.widgets['layers'][1].setText('Ctrl bad');window.apply.click();assert window.status.text().startswith('工具未完成');select('controller.reference');select('controller.create_library');window.resize(640,min(750,area.height()//2));app.processEvents();assert window.scroll.widget().minimumWidth()<=window.scroll.viewport().width();window.resize(min(1100,area.width()),min(1000,area.height()//2));click();app.processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-controller-library.png'))
        report['passed'].append('empty-selection-and-invalid-layer-error-feedback-narrow-layout-and-workbench-render')
        finish()
    except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
