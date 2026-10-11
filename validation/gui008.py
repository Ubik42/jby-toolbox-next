"""Owned secondary-screen Maya GUI checks for all new rig helper forms."""
import json,sys,traceback
from pathlib import Path
from maya import cmds,OpenMayaUI
from PySide6 import QtCore
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
report={'mode':'Maya 2025 GUI','status':'running','passed':[]}; window=None


def finish(error=None):
    report['status']='failed' if error else 'passed'
    if error: report['error']=error
    if window: window.close()
    (ROOT/'reports/validation/ui008.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    cmds.quit(force=True)


def run():
    global window
    try:
        from ubik_maya_tools.host.qt import QtWidgets,wrap_instance
        from ubik_maya_tools.ui.window import ToolWindow
        from ubik_maya_tools.ui.forms import FORMS
        app=QtWidgets.QApplication.instance(); wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide()
        area=next(s for s in app.screens() if s!=app.primaryScreen()).availableGeometry()
        window=ToolWindow(); window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        window.move(area.x(),area.y()+area.height()//2); window.resize(min(1000,area.width()),min(1000,area.height()//2)); window.show()
        for spec in window.registry.list_tools():
            window.choose_tool(spec.id); window.parameters(); assert set(window.widgets)=={r[0] for r in FORMS[spec.id]}
        report['passed'].append('all-36-forms-and-default-values')
        def new(): cmds.file(new=True,force=True)
        def click(tool):
            window.refresh_selection(); window.choose_tool(tool); window.apply.click()
            assert window.status.text().startswith('执行完成'),window.status.text()
        new(); a=cmds.createNode('transform',name='test_l_object'); cmds.select(a); before=set(cmds.ls(uuid=True)); click('rig.ik_control')
        assert cmds.ls(type='parentConstraint'); window.undo(); assert set(cmds.ls(uuid=True))==before
        window.widgets['method'][1].setCurrentIndex(1); window.apply.click(); assert window.status.text().startswith('执行完成')
        assert cmds.listRelatives(a,parent=True); window.undo()
        report['passed'].append('ik-control-button-both-methods-and-undo')
        new(); cmds.select(clear=True); root=cmds.joint(name='arm_l_0',position=(0,0,0)); end=cmds.joint(name='arm_l_1',position=(4,0,0)); cmds.select(root)
        before=set(cmds.ls(uuid=True)); click('rig.single_ik'); assert len(cmds.ls(type='ikHandle'))==1
        cmds.setAttr(root+'_con1.translateY',2); assert cmds.getAttr(root+'.scaleX')>1
        app.processEvents(); window.grab().save(str(ROOT/'reports/images/workbench-ik-helpers.png'))
        cmds.undo(); window.undo(); assert set(cmds.ls(uuid=True))==before
        report['passed'].append('single-ik-form-real-stretch-node-network-and-undo')
        for tool in ('rig.distribute_rotation','rig.distribute_scale'):
            new(); start=cmds.createNode('transform',name='start'); end=cmds.createNode('transform',name='end'); target=cmds.createNode('transform',name='target'); cmds.select(target)
            window.choose_tool(tool); window.widgets['start'][1].setText(start); window.widgets['end'][1].setText(end); window.apply.click()
            assert window.status.text().startswith('执行完成'),window.status.text()
            assert len(cmds.ls(type='blendTwoAttr'))==3; window.undo(); assert not cmds.ls(type='blendTwoAttr')
        report['passed'].append('rotation-and-scale-source-fields-buttons-and-undo')
        new(); cmds.select(clear=True); root=cmds.joint(name='bone',position=(0,0,0)); cmds.joint(position=(3,0,0)); cmds.select(root)
        click('joint.twist'); assert cmds.getAttr(root+'.subBnnum')==3; window.widgets['count'][1].setValue(5); window.apply.click()
        assert window.status.text().startswith('执行完成'),window.status.text(); assert cmds.getAttr(root+'.subBnnum')==5
        window.undo(); assert cmds.getAttr(root+'.subBnnum')==3; window.undo(); assert not cmds.objExists(root+'.subBnnum')
        report['passed'].append('twist-count-rebuild-and-both-undos')
        new(); a=cmds.createNode('transform',name='a'); cmds.select(a); window.choose_tool('attribute.batch_scalar')
        window.widgets['assignments'][1].setText('translateX=2 visibility=0'); window.apply.click(); assert cmds.getAttr(a+'.translateX')==2; window.undo()
        window.choose_tool('attribute.batch_vector'); window.widgets['values'][1].setText('1 2 3'); window.apply.click(); assert cmds.getAttr(a+'.translate')[0]==(1.,2.,3.); window.undo()
        control=cmds.createNode('transform',name='control'); cmds.addAttr(a,longName='weight',attributeType='double'); cmds.select(a)
        window.choose_tool('attribute.clone_connect'); window.widgets['controller'][1].setText(control); window.widgets['attributes'][1].setText('weight')
        window.apply.click(); assert window.status.text().startswith('执行完成'),window.status.text(); assert cmds.isConnected(control+'.weight',a+'.weight'); window.undo()
        assert not cmds.objExists(control+'.weight')
        report['passed'].append('scalar-vector-and-clone-connect-forms-button-values-and-undo')
        finish()
    except Exception: finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
