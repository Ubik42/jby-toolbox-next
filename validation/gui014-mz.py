import sys,json,traceback
from pathlib import Path
from maya import cmds,OpenMayaUI
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from ubik_maya_tools.host.qt import QtCore,QtWidgets,wrap_instance
report={'status':'running','passed':[],'source_executed':False};window=None
def finish(error=None):
    from ubik_maya_tools.host.ikfk_events import stop_service
    stop_service()
    if window:window.close()
    report['status']='failed' if error else 'passed'
    if error:report['error']=error
    (ROOT/'reports/validation/ui014-mz.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');cmds.quit(force=True)
def tool(key):window.choose_tool('kk.slider');window.choose_tool(key)
def choice(key,value):w=window.widgets[key][1];w.setCurrentIndex(w.findData(value))
def click():window.apply.click();assert window.status.text().startswith('执行完成'),window.status.text()
def ids():return set(cmds.ls(long=True,uuid=True))
def equal(a,b):assert max(abs(x-y) for x,y in zip(a,b))<1e-5,(a,b)
def run():
    global window
    try:
        from ubik_maya_tools.ui.window import ToolWindow
        from ubik_maya_tools.ui.forms import FORMS
        from ubik_maya_tools.features.mz_geometry_data import read_shapes,source_path
        app=QtWidgets.QApplication.instance();wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide()
        secondary=next((s for s in app.screens() if s!=app.primaryScreen()),None);area=(secondary or app.primaryScreen()).availableGeometry();window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        if not secondary:window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DontShowOnScreen)
        report['display_mode']='secondary-monitor' if secondary else 'hidden-widget-rendering-no-secondary-monitor';window.move(area.x(),area.y()+area.height()//2);window.resize(min(1100,area.width()),min(1000,area.height()//2));window.show()
        assert len(window.registry.list_tools())==116
        for spec in window.registry.list_tools():window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={r[0] for r in FORMS[spec.id]}
        report['passed'].append('all116-native-forms-parameters-source-help-registration')
        data,_=read_shapes()
        for number in range(1,46):
            for groups in (0,2):
                cmds.file(new=True,force=True);tool('mz.create');choice('shape',number);assert window.widgets['shape'][1].count()==45;window.widgets['groups'][1].setValue(groups);before=ids();click();root='|mz_control_grp2|mz_control_grp1|mz_control' if groups else '|mz_control';assert cmds.objExists(root)
                all_controls=[root]+(cmds.listRelatives(root,children=True,type='transform',fullPath=True) or []);assert len(all_controls)==len(data[number]);window.undo();assert ids()==before
        report['passed'].append('all45-choice-values-zero-two-upper-group-fields-90-create-button-hierarchies-and-undo')
        cmds.file(new=True,force=True);a=cmds.createNode('transform',name='one');b=cmds.createNode('transform',name='two');cmds.xform(a,t=(2,4,6));cmds.xform(b,t=(8,-2,10));cmds.select([a,b]);tool('mz.create');choice('shape',11);window.widgets['name'][1].setText('hand');window.widgets['groups'][1].setValue(3);window.widgets['size'][1].setValue(2.5);window.widgets['source_file'][1].setText(str(source_path()));before=ids();click();root='|hand_grp3';equal(cmds.xform(root,q=True,ws=True,t=True),(5,1,8));assert len(cmds.listRelatives(root,allDescendents=True,type='nurbsCurve'))==6;window.undo();assert ids()==before
        report['passed'].append('average-selected-targets-name-size-explicit-source-three-group-fields-compound-hand-undo')
        cmds.file(new=True,force=True);cmds.select(clear=True);tool('mz.groups');window.widgets['groups'][1].setValue(4);window.widgets['name'][1].setText('empty');before=ids();click();assert cmds.objExists('|empty_grp4|empty_grp3|empty_grp2|empty_grp1');window.undo();assert ids()==before
        a=cmds.circle(name='one',ch=False)[0];b=cmds.circle(name='two',ch=False)[0];cmds.xform(a,t=(2,3,4));cmds.xform(b,t=(5,7,9));cmds.select([a,b]);tool('mz.groups');window.widgets['groups'][1].setValue(3);before=ids();click();assert cmds.objExists('|one_grp3|one_grp2|one_grp1|one') and cmds.objExists('|two_grp3|two_grp2|two_grp1|two');window.undo();assert ids()==before
        report['passed'].append('four-empty-groups-and-three-groups-per-selected-object-real-button-and-undo')
        for plane,axis in [('YZ',0),('XZ',1),('XY',2)]:
            cmds.file(new=True,force=True);tool('mz.create');choice('shape',36);click();a='|mz_control';cmds.xform(a,t=(2,3,4));shape=cmds.listRelatives(a,shapes=True,fullPath=True)[0];cv=cmds.ls(shape+'.cv[*]',flatten=True)[0];point=cmds.xform(cv,q=True,ws=True,t=True);cmds.select(a);tool('mz.mirror');choice('plane',plane);before=ids();click();expected=list(point);expected[axis]*=-1;equal(cmds.xform(cv,q=True,ws=True,t=True),expected);assert ids()==before;window.undo();equal(cmds.xform(cv,q=True,ws=True,t=True),point)
        report['passed'].append('three-native-mirror-plane-choices-compound-eyes-world-cv-and-undo')
        cmds.file(new=True,force=True);tool('mz.create');click();a='|mz_control';cmds.xform(a,t=(2,3,4));cmds.setAttr(a+'.visibility',lock=True,keyable=False);cmds.setAttr(a+'.scaleY',lock=True,keyable=False);cmds.select(a);tool('mz.freeze');click();equal(cmds.getAttr(a+'.translate')[0],(0,0,0));assert not cmds.getAttr(a+'.scaleY',lock=True) and cmds.getAttr(a+'.visibility',lock=True);window.undo();assert cmds.getAttr(a+'.scaleY',lock=True);tool('mz.unlock');click();assert not cmds.getAttr(a+'.scaleY',lock=True);window.undo();tool('mz.color');window.widgets['color'][1].setValue(31);click();assert cmds.getAttr(a+'.overrideColor')==31;window.undo();tool('mz.center_pivot');click();window.undo()
        report['passed'].append('freeze-unlock-color31-center-pivot-four-native-buttons-and-undo')
        cmds.file(new=True,force=True);controls=[]
        for i in range(3):
            cmds.select(clear=True);tool('mz.create');window.widgets['name'][1].setText('control'+str(i));click();a='|control'+str(i);cmds.xform(a,t=(i*3,2*i,0));controls.append(a)
        cmds.select(controls);tool('mz.combine');before=ids();click();assert not cmds.objExists(controls[0]) and not cmds.objExists(controls[1]) and len(cmds.listRelatives(controls[-1],shapes=True))==3;window.undo();assert ids()==before
        report['passed'].append('create-three-controls-ordered-last-target-combine-button-selection-and-undo')
        cmds.file(new=True,force=True);tool('mz.create');window.widgets['source_file'][1].setText(str(ROOT/'local/missing-mz.py'));before=ids();window.apply.click();assert window.status.text().startswith('工具未完成') and ids()==before;tool('mz.create');window.widgets['name'][1].setText('invalid name');window.apply.click();assert window.status.text().startswith('工具未完成') and ids()==before
        tool('mz.create');choice('shape',45);window.widgets['groups'][1].setValue(3);click();window.refresh_selection();window.resize(640,min(750,area.height()//2));app.processEvents();assert window.scroll.widget().minimumWidth()<=window.scroll.viewport().width();window.resize(min(1100,area.width()),min(1000,area.height()//2));app.processEvents();assert window.grab().save(str(ROOT/'reports/images/workbench-mz-create.png'))
        report['passed'].append('missing-source-invalid-name-no-write-narrow-layout-compound-paw-final-native-widget-render')
        finish()
    except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
