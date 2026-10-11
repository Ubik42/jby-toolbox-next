"""Validate the current 16 forms and batch 003 buttons in the real host GUI."""
import json
import sys
import traceback
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))


def run():
    from maya import cmds,OpenMayaUI
    from ubik_maya_tools.host.qt import QtCore,QtWidgets,wrap_instance
    from ubik_maya_tools.ui.window import ToolWindow
    from ubik_maya_tools.ui.forms import FORMS
    report={'mode':'Maya 2025 GUI','status':'failed'}
    window=None
    try:
        assert cmds.about(version=True)=='2025'
        app=QtWidgets.QApplication.instance()
        host=wrap_instance(OpenMayaUI.MQtUtil.mainWindow()); host.hide()
        secondary=next(s for s in app.screens() if s!=app.primaryScreen())
        area=secondary.availableGeometry()
        window=ToolWindow()
        window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        window.move(area.x(),area.y()+area.height()//2)
        window.show(); app.processEvents()
        checks=[]
        for spec in window.registry.list_tools():
            window.choose_tool(spec.id)
            assert set(window.widgets)=={row[0] for row in FORMS[spec.id]}
            window.parameters()
        checks.append('all-16-form-defaults-and-labels')
        cmds.file(new=True,force=True)
        cmds.select(clear=True)
        a=cmds.joint(name='leg_l_root',position=(0,3,0))
        b=cmds.joint(name='leg_l_mid',position=(4,3,0))
        cmds.joint(name='leg_l_end',position=(8,3,0))
        cmds.select(a); window.refresh_selection(); window.choose_tool('rig.fk')
        window.widgets['hierarchy'][1].setChecked(True)
        window.apply.click(); assert cmds.objExists(a+'Con'),window.status.text()
        assert '2 项已处理' in window.status.text()
        folder=ROOT/'reports/images'; folder.mkdir(exist_ok=True)
        for name,size in [('wide',(1000,850)),('narrow',(660,650))]:
            window.resize(*size); app.processEvents()
            window.grab().save(str(folder/f'workbench-fk-{name}.png'))
        window.undo(); assert not cmds.objExists(a+'Con')
        checks.append('fk-hierarchy-button-result-and-undo')
        cmds.select(a); window.refresh_selection(); window.choose_tool('joint.insert')
        window.widgets['count'][1].setValue(2); window.apply.click()
        assert cmds.objExists(a+'_insert_1'),window.status.text()
        window.undo(); assert not cmds.objExists(a+'_insert_1')
        window.choose_tool('joint.mirror'); window.apply.click()
        assert cmds.objExists('leg_r_root'),window.status.text()
        window.undo(); assert not cmds.objExists('leg_r_root')
        checks.append('insert-and-mirror-buttons-and-undo')
        curve=cmds.curve(name='drawPath',degree=1,point=[(0,0,0),(2,1,0),(5,0,0)])
        cmds.select(curve); window.refresh_selection(); window.choose_tool('joint.from_curve')
        window.widgets['segments'][1].setValue(3); window.apply.click()
        assert cmds.objExists('curve_joint_04'),window.status.text()
        window.undo(); assert not cmds.objExists('curve_joint_01')
        window.choose_tool('curve.rebuild_joints'); window.widgets['linear'][1].setChecked(True)
        window.widgets['create_joints'][1].setChecked(True); window.apply.click()
        assert cmds.objExists('curve_joint_01'),window.status.text()
        window.undo(); assert not cmds.objExists('curve_joint_01')
        checks.append('curve-generation-and-rebuild-buttons-and-undo')
        report.update(status='passed',maya_version='2025',passed=checks)
    except Exception:
        report['error']=traceback.format_exc()
        raise
    finally:
        if window: window.close()
        (ROOT/'reports/validation/ui003.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__': run()
