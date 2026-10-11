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
    (ROOT/'reports/validation/ui014-mirror.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');cmds.quit(force=True)
def reset():window.choose_tool('jt.create');window.choose_tool('jt.mirror');cmds.select(clear=True)
def choice(key,value):w=window.widgets[key][1];i=w.findData(value);assert i>=0;w.setCurrentIndex(i)
def load(key,node):cmds.select(node,replace=True);window.source_loaders[key].click()
def click():window.apply.click();assert window.status.text().startswith('执行完成'),window.status.text()
def equal(a,b):assert max(abs(x-y) for x,y in zip(a,b))<1e-4,(a,b)
def pos(n):return cmds.xform(n,q=True,ws=True,t=True)
def snapshot():return set(cmds.ls(long=True,uuid=True))
def meta():return next(n for n in cmds.ls(type='network') if cmds.attributeQuery('ubikRigType',node=n,exists=True) and cmds.getAttr(n+'.ubikRigType')=='jt-rig-mirror-v1')
def run():
    global window
    try:
        from ubik_maya_tools.ui.window import ToolWindow
        from ubik_maya_tools.ui.forms import FORMS
        from ubik_maya_tools.host.qt import wrap_instance
        from ubik_maya_tools.features.deformer_rigs import _role
        app=QtWidgets.QApplication.instance();wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide()
        secondary=next((s for s in app.screens() if s!=app.primaryScreen()),None);area=(secondary or app.primaryScreen()).availableGeometry();window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        if not secondary:window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
        report['display_mode']='secondary-monitor' if secondary else 'hidden-widget-rendering-no-secondary-monitor';window.move(area.x(),area.y()+area.height()//2);window.resize(min(1100,area.width()),min(1000,area.height()//2));window.show()
        assert len(window.registry.list_tools())==100
        for spec in window.registry.list_tools():window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={r[0] for r in FORMS[spec.id]}
        report['passed'].append('all-100-forms-default-parameters-mirror-registration-source-help')
        for plane,expected in [('YZ',(-2,3,4)),('XZ',(2,-3,4)),('XY',(2,3,-4))]:
            cmds.file(new=True,force=True);root=cmds.createNode('transform',name='l_face');cmds.xform(root,t=(2,3,4));reset();load('roots',root);choice('plane',plane);before=snapshot();click();copy=_role(meta(),'copiedRoots')[0];equal(pos(copy),expected);assert copy.endswith('r_face');window.undo();assert snapshot()==before;cmds.redo()
        report['passed'].append('root-loader-three-plane-buttons-world-reflection-full-undo-redo')
        cmds.file(new=True,force=True);a=cmds.createNode('transform',name='right_a');b=cmds.createNode('transform',name='right_b');cmds.setAttr(a+'.translateX',-2);cmds.setAttr(b+'.translateX',-3);reset();load('roots',[a,b]);choice('direction','negative_to_positive');window.widgets['search'][1].setText('right');window.widgets['replacement'][1].setText('left');click();copies=_role(meta(),'copiedRoots');assert len(copies)==2 and all(n.rsplit('|',1)[-1].startswith('left') for n in copies);equal(sorted(pos(n)[0] for n in copies),[2,3])
        report['passed'].append('multiple-root-loader-reverse-direction-custom-name-replacement-button')
        cmds.file(new=True,force=True);root=cmds.createNode('transform',name='l_face');cmds.setAttr(root+'.translateX',2);bone=cmds.createNode('joint',name='jt_l_bind',parent=root);bone='|'+root+'|'+bone;center=cmds.createNode('joint',name='center');mesh=cmds.polyCube(w=4,h=4,d=4,ch=False)[0];skin=cmds.skinCluster(bone,center,mesh,toSelectedBones=True)[0];cvs=cmds.ls(mesh+'.vtx[*]',flatten=True);left=[v for v in cvs if pos(v)[0]>0];right=[v for v in cvs if pos(v)[0]<0]
        for v in cvs:cmds.skinPercent(skin,v,transformValue=[(bone,1 if v in left else 0),(center,0 if v in left else 1)])
        reset();load('roots',root);load('skin',mesh);load('bind_joints',bone);before=snapshot();click();newbone=_role(meta(),'bindJoints')[0]
        for v in right:assert cmds.skinPercent(skin,v,q=True,transform=newbone)>.999
        for v in left:assert cmds.skinPercent(skin,v,q=True,transform=bone)>.999
        old=pos(right[0]);cmds.move(0,1,0,newbone,r=True,ws=True);equal(pos(right[0]),[old[0],old[1]+1,old[2]]);cmds.undo();window.undo();assert snapshot()==before
        report['passed'].append('skin-and-explicit-bind-loaders-influence-addition-actual-weight-mirror-real-deformation-source-side-preserved-full-undo')
        cmds.file(new=True,force=True);window.choose_tool('jt.ribbon');choice('mode','empty');cmds.select(clear=True);click()
        ribbon=next(n for n in cmds.ls(type='network') if cmds.attributeQuery('ubikRigType',node=n,exists=True) and cmds.getAttr(n+'.ubikRigType')=='jt-ribbon-v1');root=_role(ribbon,'root')[0];bone=_role(ribbon,'bindJoints')[3];cmds.setAttr(root+'.translateX',5)
        mesh=cmds.polyCube(w=.3,h=.4,d=.5,ch=False,name='l_boundMesh')[0];cmds.xform(mesh,ws=True,t=pos(bone));mesh=cmds.ls(cmds.parent(mesh,root,absolute=True)[0],long=True)[0];cmds.skinCluster(bone,mesh,toSelectedBones=True)
        old=[pos(v) for v in cmds.ls(mesh+'.vtx[*]',flatten=True)];reset();load('roots',root);choice('plane','XZ');before=snapshot();click();copy=_role(meta(),'copiedRoots')[0];newmesh=copy+'|r_boundMesh'
        for p,v in zip(old,cmds.ls(newmesh+'.vtx[*]',flatten=True)):equal(pos(v),[p[0],-p[1],p[2]])
        window.undo();assert snapshot()==before
        report['passed'].append('ribbon-create-then-whole-rig-mirror-buttons-real-skinned-mesh-all-vertex-reflection-and-full-undo')
        cmds.file(new=True,force=True);reset();before=snapshot();window.apply.click();assert window.status.text().startswith('工具未完成') and snapshot()==before
        root=cmds.createNode('transform',name='ac_l_brow');cmds.setAttr(root+'.translateX',2);load('roots',root);click();window.refresh_selection();window.resize(640,min(750,area.height()//2));app.processEvents();assert window.scroll.widget().minimumWidth()<=window.scroll.viewport().width();window.resize(min(1100,area.width()),min(1000,area.height()//2));app.processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-jt-mirror.png'))
        report['passed'].append('empty-selection-error-no-scene-write-narrow-layout-native-widget-success-render')
        finish()
    except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
