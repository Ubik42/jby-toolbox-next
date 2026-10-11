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
    (ROOT/'reports/validation/ui014-jt.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');cmds.quit(force=True)
def click():window.apply.click();assert window.status.text().startswith('执行完成'),window.status.text()
def equal(a,b):assert max(abs(x-y) for x,y in zip(a,b))<1e-5,(a,b)
def choice(key,value):w=window.widgets[key][1];i=w.findData(value);assert i>=0;w.setCurrentIndex(i)
def select(key,node=None):window.choose_tool(key);cmds.select(node,replace=True) if node else cmds.select(clear=True)
def load(field,node):cmds.select(node);window.source_loaders[field].click()
def run():
    global window
    try:
        from ubik_maya_tools.ui.window import ToolWindow
        from ubik_maya_tools.ui.forms import FORMS
        from ubik_maya_tools.host.qt import wrap_instance
        from ubik_maya_tools.features.deformer_rigs import _role
        from ubik_maya_tools.features.controller_library import _uid,_byid
        app=QtWidgets.QApplication.instance();wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide()
        secondary=next((s for s in app.screens() if s!=app.primaryScreen()),None);area=(secondary or app.primaryScreen()).availableGeometry();window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        if not secondary:window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
        report['display_mode']='secondary-monitor' if secondary else 'hidden-widget-rendering-no-secondary-monitor';window.move(area.x(),area.y()+area.height()//2);window.resize(min(1100,area.width()),min(1000,area.height()//2));window.show()
        assert len(window.registry.list_tools())==98
        for spec in window.registry.list_tools():window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={r[0] for r in FORMS[spec.id]}
        report['passed'].append('all-98-forms-default-parameter-parsing')
        for style in ('circle','surface_sphere'):
            cmds.file(new=True,force=True);target=cmds.createNode('transform',name='jt_face_bind');cmds.setAttr(target+'.translate',2,3,4);select('jt.create',target);choice('style',style);before=set(cmds.ls(uuid=True));click();meta=next(n for n in cmds.ls(type='network') if cmds.getAttr(n+'.ubikRigType')=='jt-control-v1');ctrl=_role(meta,'control')[0];assert cmds.xform(ctrl,q=True,ws=True,t=True)==[2,3,4];assert cmds.nodeType(cmds.listRelatives(ctrl,shapes=True)[0])==('nurbsCurve' if style=='circle' else 'nurbsSurface');window.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo()
        report['passed'].append('circle-and-nurbs-sphere-create-buttons-pose-native-geometry-and-full-undo-redo')
        select('jt.color',ctrl);choice('index',17);click();assert cmds.getAttr(cmds.listRelatives(ctrl,shapes=True)[0]+'.overrideColor')==17;select('jt.joints',ctrl);before=set(cmds.ls(uuid=True));click();meta=next(n for n in cmds.ls(type='network') if cmds.getAttr(n+'.ubikRigType')=='jt-joint-v1');bone=_role(meta,'joint')[0];cmds.setAttr(ctrl+'.translateX',1);assert cmds.getAttr(_role(meta,'locator')[0]+'.translateX')==1;cmds.undo();window.undo();assert set(cmds.ls(uuid=True))==before
        report['passed'].append('surface-color-and-independent-joint-buttons-real-channel-output-full-undo')
        cmds.file(new=True,force=True);a=cmds.createNode('transform',name='source');b=cmds.createNode('transform',name='target');select('jt.connect',[a,b]);window.widgets['channels'][1].setText('translateX visibility');click();cmds.setAttr(a+'.translateX',2);assert cmds.getAttr(b+'.translateX')==2;select('jt.split_connect');window.widgets['source'][1].setText(a+'.translateX');window.widgets['target'][1].setText(b+'.translateY');choice('direction','negative');window.widgets['factor'][1].setValue(2);click();cmds.setAttr(a+'.translateX',-3);assert cmds.getAttr(b+'.translateY')==6;cmds.undo();window.undo();assert not cmds.listConnections(b+'.translateY',s=True,d=False)
        report['passed'].append('direct-channel-and-negative-clamp-factor-buttons-real-output-and-undo')
        curve=cmds.curve(d=1,p=[(0,0,0),(1,0,0),(1,0,3)]);select('jt.curve_joints');load('curve',curve);before=set(cmds.ls(uuid=True));click();joints=cmds.ls('jt_curve*',type='joint',long=True);assert len(joints)==3;middle=next(n for n in joints if n.endswith('jt_curve_01_02'));equal(cmds.xform(middle,q=True,ws=True,t=True),[1,0,1]);cmds.xform(curve+'.cv[2]',os=True,t=(1,0,7));equal(cmds.xform(middle,q=True,ws=True,t=True),[1,0,3]);cmds.undo();window.undo();assert set(cmds.ls(uuid=True))==before
        report['passed'].append('curve-loader-live-motion-path-joint-button-and-full-undo')
        cmds.file(new=True,force=True);mesh=cmds.polyPlane(w=4,h=4,sx=4,sy=4,ch=False)[0];ctrl=cmds.circle(ch=False,name='ac_face')[0];select('jt.joints',ctrl);click();meta=next(n for n in cmds.ls(type='network') if cmds.getAttr(n+'.ubikRigType')=='jt-joint-v1');bone=_role(meta,'joint')[0];cmds.skinCluster(bone,mesh,toSelectedBones=True);uid=_uid(ctrl);select('jt.follow_skin');load('surface',mesh);cmds.select(ctrl);before=set(cmds.ls(uuid=True));click();ctrl=_byid(uid);window.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo();ctrl=_byid(uid);cmds.setAttr(ctrl+'.translateY',2);equal(cmds.xform(mesh+'.vtx[12]',q=True,ws=True,t=True),[0,2,0]);equal(cmds.xform(ctrl,q=True,ws=True,t=True),[0,2,0]);assert not cmds.cycleCheck(all=True,list=True)
        report['passed'].append('surface-loader-local-joint-real-skin-follow-compensation-button-and-undo-redo-without-cycle')
        cmds.file(new=True,force=True);a=cmds.circle(ch=False)[0];b=cmds.sphere(ch=False)[0];select('jt.edit_start',[a,b]);click();assert cmds.selectMode(q=True,component=True);record=next(n for n in cmds.ls(type='network') if cmds.getAttr(n+'.ubikRigType')=='jt-shape-edit-v1');assert '.cv[' in cmds.ls(sl=True,flatten=True)[0];window.choose_tool('jt.edit_step');window.widgets['record'][1].setText(record);click();assert cmds.getAttr(record+'.currentIndex')==1 and cmds.selectMode(q=True,component=True);choice('direction','previous');click();assert cmds.getAttr(record+'.currentIndex')==0;window.choose_tool('jt.edit_finish');window.widgets['record'][1].setText(record);click();assert cmds.selectMode(q=True,object=True) and not cmds.objExists(record);assert len(cmds.ls(sl=True,objectsOnly=True))==2
        report['passed'].append('native-gui-component-mode-cv-selection-start-next-previous-finish-object-mode-and-record-removal')
        select('jt.create');before=set(cmds.ls(uuid=True));window.apply.click();assert window.status.text().startswith('工具未完成') and set(cmds.ls(uuid=True))==before;select('jt.follow_skin');window.resize(640,min(750,area.height()//2));app.processEvents();assert window.scroll.widget().minimumWidth()<=window.scroll.viewport().width();window.resize(min(1100,area.width()),min(1000,area.height()//2));app.processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-jt-controllers.png'))
        report['passed'].append('empty-selection-error-and-narrow-layout-render')
        finish()
    except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
