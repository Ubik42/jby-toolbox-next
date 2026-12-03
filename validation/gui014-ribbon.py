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
    (ROOT/'reports/validation/ui014-ribbon.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    cmds.quit(force=True)
def choice(key,value):
    w=window.widgets[key][1];i=w.findData(value);assert i>=0;w.setCurrentIndex(i)
def reset():window.choose_tool('jt.create');window.choose_tool('jt.ribbon');cmds.select(clear=True)
def click():window.apply.click();assert window.status.text().startswith('执行完成'),window.status.text()
def load(key,node):cmds.select(node);window.source_loaders[key].click()
def meta():return next(n for n in cmds.ls(type='network') if cmds.attributeQuery('ubikRigType',node=n,exists=True) and cmds.getAttr(n+'.ubikRigType')=='jt-ribbon-v1')
def equal(a,b):assert max(abs(x-y) for x,y in zip(a,b))<1e-4,(a,b)
def pos(n):return cmds.xform(n,q=True,ws=True,t=True)
def run():
    global window
    try:
        from ubik_maya_tools.ui.window import ToolWindow
        from ubik_maya_tools.ui.forms import FORMS
        from ubik_maya_tools.host.qt import wrap_instance
        from ubik_maya_tools.features.deformer_rigs import _role
        app=QtWidgets.QApplication.instance();wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide()
        secondary=next((s for s in app.screens() if s!=app.primaryScreen()),None)
        area=(secondary or app.primaryScreen()).availableGeometry();window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        if not secondary:window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
        report['display_mode']='secondary-monitor' if secondary else 'hidden-widget-rendering-no-secondary-monitor'
        window.move(area.x(),area.y()+area.height()//2);window.resize(min(1100,area.width()),min(1000,area.height()//2));window.show()
        assert len(window.registry.list_tools())>=99
        for spec in window.registry.list_tools():window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={r[0] for r in FORMS[spec.id]}
        report['passed'].append('all-99-forms-default-parameters-source-help-and-ribbon-registration')
        cmds.file(new=True,force=True);reset();choice('mode','empty');window.widgets['bind_count'][1].setValue(8);window.widgets['driver_count'][1].setValue(4);window.widgets['length'][1].setValue(10)
        before=set(cmds.ls(uuid=True));click();m=meta();bones=_role(m,'bindJoints');assert len(bones)==8 and len(_role(m,'driverJoints'))==4;assert abs(pos(bones[-1])[0]-pos(bones[0])[0])>9.9
        window.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo();assert len(_role(meta(),'controls'))==4
        report['passed'].append('empty-mode-custom-count-length-create-button-complete-undo-redo')
        cmds.file(new=True,force=True);curve=cmds.curve(d=1,p=[(0,0,0),(6,0,0)]);reset();choice('mode','curve');load('source',curve);choice('control_style','surface_sphere');click();m=meta();controls=_role(m,'controls');assert len(controls)==3 and cmds.nodeType(cmds.listRelatives(controls[0],shapes=True)[0])=='nurbsSurface'
        bone=_role(m,'bindJoints')[3];old=pos(bone);cmds.setAttr(controls[1]+'.translateX',1);assert max(abs(a-b) for a,b in zip(old,pos(bone)))>.1
        report['passed'].append('curve-source-loader-sphere-control-create-button-real-follicle-skin-motion')
        cmds.file(new=True,force=True);surface=cmds.nurbsPlane(w=8,lr=.1,u=8,v=1,ch=False)[0];parent=cmds.createNode('joint',name='skeleton');reset();choice('mode','surface');load('source',surface);load('parent_joint',parent);window.widgets['create_controls'][1].setChecked(False);window.widgets['keep_curve'][1].setChecked(False);before=set(cmds.ls(uuid=True));click();m=meta();bones=_role(m,'bindJoints');assert not cmds.attributeQuery('controls',node=m,exists=True) and not cmds.attributeQuery('baseCurve',node=m,exists=True)
        old=[pos(n) for n in bones];cmds.move(2,3,4,parent,r=True,ws=True)
        for p,n in zip(old,bones):equal(pos(n),[p[0]+2,p[1]+3,p[2]+4])
        cmds.undo();window.undo();assert set(cmds.ls(uuid=True))==before
        report['passed'].append('surface-and-parent-joint-loaders-no-controls-no-centerline-parent-motion-full-undo')
        cmds.file(new=True,force=True);reset();choice('mode','surface');before=set(cmds.ls(uuid=True));window.apply.click();assert window.status.text().startswith('工具未完成') and set(cmds.ls(uuid=True))==before
        choice('mode','empty');window.resize(640,min(750,area.height()//2));app.processEvents();assert window.scroll.widget().minimumWidth()<=window.scroll.viewport().width()
        window.resize(min(1100,area.width()),min(1000,area.height()//2));app.processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-jt-ribbon.png'))
        report['passed'].append('missing-surface-user-error-no-scene-write-narrow-scroll-layout-native-widget-render')
        finish()
    except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
