"""Real workbench forms, buttons, source loading and native rig Undo."""
import json,sys,traceback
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
    (ROOT/'reports/validation/ui010.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    cmds.quit(force=True)

def click():
    window.apply.click();assert window.status.text().startswith('执行完成'),window.status.text()

def run():
    global window
    try:
        from ubik_maya_tools.ui.window import ToolWindow
        from ubik_maya_tools.ui.forms import FORMS
        from ubik_maya_tools.host.qt import wrap_instance
        from ubik_maya_tools.features.ikfk import role_nodes
        app=QtWidgets.QApplication.instance();wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide()
        area=next(s for s in app.screens() if s!=app.primaryScreen()).availableGeometry()
        window=ToolWindow();window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        window.move(area.x(),area.y()+area.height()//2);window.resize(min(1100,area.width()),min(1000,area.height()//2));window.show()
        assert len(window.registry.list_tools())>=42
        for spec in window.registry.list_tools():
            window.choose_tool(spec.id);window.parameters();assert set(window.widgets)=={r[0] for r in FORMS[spec.id]}
        report['passed'].append('all-42-forms-and-defaults')
        def chain():
            cmds.file(new=True,force=True);cmds.select(clear=True)
            joints=[cmds.joint(name='chain_l_'+str(i),position=(i*3,0,0)) for i in range(4)]
            cmds.joint(joints[0],edit=True,orientJoint='xyz',secondaryAxisOrient='yup',children=True,zeroScaleOrient=True)
            return cmds.ls(joints,long=True)
        joints=chain();before=set(cmds.ls(uuid=True));cmds.select(joints[0]);window.choose_tool('rig.segment_ik')
        window.widgets['segments'][1].setValue(3);window.widgets['stretch_segments'][1].setText('1 3');click()
        meta=[n for n in cmds.ls(type='network') if cmds.attributeQuery('ubikRigType',node=n,exists=True)][0];ik=role_nodes(meta,'ikControl')[0]
        cmds.setAttr(ik+'.translateX',3);scales=[cmds.getAttr(j+'.scaleX') for j in joints[:-1]]
        assert max(abs(a-b) for a,b in zip(scales,[1.5,1,1.5]))<1e-5
        window.undo();window.undo();assert set(cmds.ls(uuid=True))==before
        window.widgets['stretch_segments'][1].setText('4');window.apply.click();assert window.status.text().startswith('工具未完成');assert set(cmds.ls(uuid=True))==before
        report['passed'].append('segment-button-selective-stretch-undo-and-invalid-number-feedback')
        for tool,count in [('rig.simple_spline_ik',2),('rig.simple_spline_ik',5),('rig.spline_ik',4)]:
            joints=chain();cmds.select(joints[0]);before=set(cmds.ls(uuid=True));window.choose_tool(tool);window.widgets['control_count'][1].setValue(count);click()
            meta=[n for n in cmds.ls(type='network') if cmds.attributeQuery('ubikRigType',node=n,exists=True)][0];controls=role_nodes(meta,'controls')
            assert len(controls)==count;assert len(cmds.ls(type='cluster'))==count
            old=cmds.xform(joints[1],q=True,ws=True,matrix=True);cmds.setAttr(controls[-1]+'.translateY',2)
            assert max(abs(a-b) for a,b in zip(cmds.xform(joints[1],q=True,ws=True,matrix=True),old))>.05
            window.undo();assert max(abs(a-b) for a,b in zip(cmds.xform(joints[1],q=True,ws=True,matrix=True),old))<1e-5
            app.processEvents();window.grab().save(str(ROOT/'reports/images/workbench-spline-ik.png'))
            window.undo();assert set(cmds.ls(uuid=True))==before;cmds.redo();assert len(cmds.ls(type='ikHandle'))==1
        report['passed'].append('simple-two-and-five-and-independent-four-buttons-deformation-undo-redo')
        joints=chain();master=cmds.createNode('transform',name='master');cmds.parent(joints[0],master,absolute=True);joints=cmds.ls([j.rsplit('|',1)[-1] for j in joints],long=True)
        window.choose_tool('rig.spline_ik');window.widgets['create_fk'][1].setChecked(False);cmds.select(master);window.source_loaders['master'].click();assert window.parameters()['master']=='|master'
        cmds.select(joints[0]);click();meta=[n for n in cmds.ls(type='network') if cmds.attributeQuery('ubikRigType',node=n,exists=True)][0];assert not role_nodes(meta,'fkControls')
        for axis in 'XYZ':cmds.setAttr(master+'.scale'+axis,2)
        assert max(abs(cmds.getAttr(j+'.scaleX')-1) for j in joints)<1e-5
        report['passed'].append('master-source-load-button-IK-only-option-and-scale-compensation')
        window.choose_tool('rig.simple_spline_ik');window.widgets['control_count'][1].setValue(5);window.resize(640,min(750,area.height()//2));app.processEvents()
        assert window.apply.isEnabled();assert window.scroll.widget().minimumWidth()<=window.scroll.viewport().width()
        report['passed'].append('narrow-workbench-parameter-scroll-and-available-execute-button')
        finish()
    except Exception:finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
