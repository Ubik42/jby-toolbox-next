"""Actual workbench buttons, native poses and Maya-session service lifecycle."""
import json,sys,traceback
from pathlib import Path
from maya import cmds,OpenMayaUI
from PySide6 import QtCore,QtWidgets
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
report={'status':'running','passed':[]};window=None;state={}

def finish(error=None):
    from ubik_maya_tools.host.ikfk_events import stop_service
    stop_service()
    if window: window.close()
    report['status']='failed' if error else 'passed'
    if error: report['error']=error
    (ROOT/'reports/validation/ui009.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    cmds.quit(force=True)

def click(tool=None):
    if tool: window.choose_tool(tool)
    window.apply.click()
    assert window.status.text().startswith('执行完成'),window.status.text()

def pose(joints): return [cmds.xform(j,q=True,ws=True,matrix=True) for j in joints]
def near(joints,before):
    assert max(abs(a-b) for j,m in zip(joints,before) for a,b in zip(cmds.xform(j,q=True,ws=True,matrix=True),m))<1e-4

def build_external():
    cmds.file(new=True,force=True); cmds.select(clear=True)
    bind=[cmds.joint(name='externalBind'+str(i),position=p) for i,p in enumerate([(0,0,0),(3,1,0),(6,0,0)])]
    cmds.joint(bind[0],edit=True,orientJoint='xyz',secondaryAxisOrient='yup',children=True,zeroScaleOrient=True)
    def duplicate_chain(prefix):
        root=cmds.duplicate(bind[0],renameChildren=True)[0]
        chain=[root]; chain.append(cmds.listRelatives(root,children=True,type='joint',fullPath=True)[0])
        chain.append(cmds.listRelatives(chain[-1],children=True,type='joint',fullPath=True)[0])
        ids=[cmds.ls(j,uuid=True)[0] for j in chain]
        for i,uid in enumerate(ids): cmds.rename(cmds.ls(uid,long=True)[0],prefix+str(i))
        return [cmds.ls(uid,long=True)[0] for uid in ids]
    fk=duplicate_chain('externalFK'); ik=duplicate_chain('externalIK')
    controls=[]; previous=None
    for i,joint in enumerate(fk):
        c=cmds.circle(name='externalFKControl'+str(i),normal=(1,0,0),constructionHistory=False)[0]
        uid=cmds.ls(c,uuid=True)[0]; group=cmds.group(c,name=c+'Group')
        cmds.delete(cmds.parentConstraint(joint,group))
        if previous: cmds.parent(group,previous,absolute=True)
        c=cmds.ls(uid,long=True)[0]; cmds.parentConstraint(c,joint,maintainOffset=True)
        cmds.addAttr(c,longName='length',attributeType='double',defaultValue=5,keyable=True)
        controls.append(uid); previous=c
    controls=[cmds.ls(uid,long=True)[0] for uid in controls]
    ik_control=cmds.circle(name='externalIKControl',constructionHistory=False)[0]
    cmds.xform(ik_control,worldSpace=True,translation=(6,0,0),rotation=(0,0,25))
    pole=cmds.circle(name='externalPole',constructionHistory=False)[0]; cmds.xform(pole,worldSpace=True,translation=(3,4,0))
    handle=cmds.ikHandle(startJoint=ik[0],endEffector=ik[-1],solver='ikRPsolver')[0]
    cmds.parentConstraint(ik_control,handle,maintainOffset=True); cmds.orientConstraint(ik_control,ik[-1],maintainOffset=True)
    cmds.poleVectorConstraint(pole,handle)
    switch=cmds.circle(name='externalSwitch',constructionHistory=False)[0]
    cmds.addAttr(switch,longName='blend',attributeType='double',minValue=0,maxValue=10,keyable=True)
    ratio=cmds.createNode('multDoubleLinear'); cmds.setAttr(ratio+'.input2',.1); cmds.connectAttr(switch+'.blend',ratio+'.input1')
    inverse=cmds.createNode('reverse'); cmds.connectAttr(ratio+'.output',inverse+'.inputX')
    for a,b,c in zip(fk,ik,bind):
        constraint=cmds.parentConstraint(a,b,c,maintainOffset=False)[0]; cmds.setAttr(constraint+'.interpType',2)
        weights=cmds.parentConstraint(constraint,q=True,weightAliasList=True)
        cmds.connectAttr(inverse+'.outputX',constraint+'.'+weights[0]); cmds.connectAttr(ratio+'.output',constraint+'.'+weights[1])
    return dict(controller=switch,ik_control=ik_control,pole_control=pole,fk_controls=controls,joints=bind,attribute='blend')

def run():
    global window
    try:
        from ubik_maya_tools.ui.window import ToolWindow
        from ubik_maya_tools.ui.forms import FORMS
        from ubik_maya_tools.host.qt import wrap_instance
        from ubik_maya_tools.features.ikfk import role_nodes
        from ubik_maya_tools.features.ikfk_match import resolve_rig
        from ubik_maya_tools.host.ikfk_events import start_service,stop_service,service_running
        app=QtWidgets.QApplication.instance();wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide()
        area=next(s for s in app.screens() if s!=app.primaryScreen()).availableGeometry()
        window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        window.move(area.x(),area.y()+area.height()//2);window.resize(min(1000,area.width()),min(950,area.height()//2));window.show()
        assert len(window.registry.list_tools())==39
        for spec in window.registry.list_tools():
            window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={r[0] for r in FORMS[spec.id]}
        report['passed'].append('all-39-forms-and-default-values')
        for segments,spring,create_fk in [(2,False,True),(4,True,False)]:
            cmds.file(new=True,force=True);cmds.select(clear=True)
            joints=[cmds.joint(name='arm_l_'+str(i),position=(i*3,(i%2)*.8,0)) for i in range(segments+1)]
            cmds.joint(joints[0],edit=True,orientJoint='xyz',secondaryAxisOrient='yup',children=True,zeroScaleOrient=True)
            cmds.select(joints[0]);before=set(cmds.ls(uuid=True));window.choose_tool('rig.ikfk')
            window.widgets['segments'][1].setValue(segments);window.widgets['spring'][1].setChecked(spring);window.widgets['create_fk'][1].setChecked(create_fk)
            click();meta=[n for n in cmds.ls(type='network') if cmds.attributeQuery('ubikRigType',node=n,exists=True)][0]
            assert len(role_nodes(meta,'bind'))==segments+1
            assert bool(role_nodes(meta,'fkControls'))==create_fk
            window.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo()
        report['passed'].append('generation-buttons-RP-with-FK-and-spring-IK-only-with-undo-redo')
        cmds.file(new=True,force=True);cmds.select(clear=True)
        joints=[cmds.joint(name='match_l_'+str(i),position=p) for i,p in enumerate([(0,0,0),(3,1,0),(6,0,0)])]
        cmds.joint(joints[0],edit=True,orientJoint='xyz',secondaryAxisOrient='yup',children=True,zeroScaleOrient=True);cmds.select(joints[0]);window.choose_tool('rig.ikfk');window.widgets['segments'][1].setValue(2);window.widgets['spring'][1].setChecked(False);window.widgets['create_fk'][1].setChecked(True);click()
        meta=resolve_rig();ik=role_nodes(meta,'ikControl')[0];controller=role_nodes(meta,'switch')[0]
        cmds.select(ik);config_nodes=set(cmds.ls(uuid=True));click('rig.ikfk_match');assert cmds.objExists(controller+'.ikfkSwitch')
        window.undo();assert not cmds.objExists(controller+'.ikfkSwitch');assert set(cmds.ls(uuid=True))==config_nodes
        cmds.redo();assert cmds.objExists(controller+'.ikfkSwitch')
        report['passed'].append('matching-configuration-button-undo-restores-node-set-and-redo-restores-guides')
        assert service_running();assert start_service() is start_service()
        cmds.setAttr(ik+'.translateY',.7);before=pose(joints);window.choose_tool('rig.ikfk_switch')
        window.widgets['controller'][1].setText(ik);window.widgets['mode'][1].setCurrentIndex(window.widgets['mode'][1].findData('fk'));window.widgets['key'][1].setChecked(True);click()
        near(joints,before);assert cmds.getAttr(controller+'.ikfk')==0;assert cmds.keyframe(controller+'.ikfk',q=True,timeChange=True)==[1.]
        window.undo();assert cmds.getAttr(controller+'.ikfk')==10;near(joints,before);cmds.redo();near(joints,before)
        report['passed'].append('internal-configuration-keyed-match-buttons-and-undo-redo')
        app.processEvents();window.grab().save(str(ROOT/'reports/images/workbench-ikfk.png'))
        cmds.file(new=True,force=True);external=build_external();window.choose_tool('rig.ikfk_match')
        window.widgets['configuration'][1].setCurrentIndex(1)
        for key,value in external.items():
            if key in ('fk_controls','joints'):
                cmds.select(value);window.load_source(window.widgets[key][1],multiple=True)
                assert window.parameters()[key]==cmds.ls(value,long=True)
            else: window.widgets[key][1].setText(value)
        click()
        for text,expected in [('停止自动切换',False),('启动自动切换',True)]:
            next(b for b in window.findChildren(QtWidgets.QPushButton) if b.text()==text).click();assert service_running()==expected
        report['passed'].append('start-and-stop-service-buttons')
        cmds.setAttr(external['ik_control']+'.translateY',.5);cmds.setAttr(external['controller']+'.blend',10)
        before=pose(external['joints']);window.choose_tool('rig.ikfk_switch');window.widgets['controller'][1].setText(external['controller']);window.widgets['mode'][1].setCurrentIndex(2);click();near(external['joints'],before)
        report['passed'].append('external-ordered-source-loading-custom-attribute-and-match-buttons')
        # Service survives a closed workbench and scans a saved scene on reopen.
        state.update(controller=external['controller'],joints=external['joints'],before=before)
        path=ROOT/'local/maya2025-gui-validation/ui009-service.ma';cmds.file(rename=str(path));cmds.file(save=True,type='mayaAscii',force=True)
        window.close();assert service_running();cmds.file(new=True,force=True);assert not start_service().attribute_jobs
        cmds.file(str(path),open=True,force=True);assert len(start_service().attribute_jobs)==1
        cmds.setAttr(state['controller']+'.ikfkSwitch',0);QtCore.QTimer.singleShot(350,check_reopen)
    except Exception: finish(traceback.format_exc())

def check_reopen():
    try:
        from ubik_maya_tools.host.ikfk_events import start_service,stop_service,service_running
        near(state['joints'],state['before']);assert cmds.getAttr(state['controller']+'.blend')==10
        report['passed'].append('automatic-service-survives-window-close-and-scene-reopen')
        service=start_service();owned=service.jobs+[v[0] for v in service.attribute_jobs.values()];foreign=cmds.scriptJob(event=['timeChanged',lambda:None])
        stop_service();assert not service_running();assert all(not cmds.scriptJob(exists=j) for j in owned);assert cmds.scriptJob(exists=foreign)
        cmds.setAttr(state['controller']+'.ikfkSwitch',1);assert cmds.getAttr(state['controller']+'.blend')==10;cmds.scriptJob(kill=foreign,force=True)
        report['passed'].append('stop-service-keeps-foreign-jobs-and-disables-automatic-match')
        finish()
    except Exception: finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
