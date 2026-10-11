"""Owned Maya GUI checks for the full FK skin action and its parameters."""
import json,sys,traceback
from pathlib import Path
from maya import cmds,OpenMayaUI
from PySide6 import QtCore
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
report={'mode':'Maya 2025 GUI','status':'running','passed':[]}; window=None; panel_window=None
def finish(error=None):
    report['status']='failed' if error else 'passed'
    if error: report['error']=error
    if window: window.close()
    if panel_window: cmds.deleteUI(panel_window,window=True)
    (ROOT/'reports/validation/ui006.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    cmds.quit(force=True)
def run():
    global window,panel_window
    try:
        from ubik_maya_tools.host.qt import QtWidgets,wrap_instance
        from ubik_maya_tools.ui.window import ToolWindow
        from ubik_maya_tools.ui.forms import FORMS
        app=QtWidgets.QApplication.instance(); wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide()
        area=next(s for s in app.screens() if s!=app.primaryScreen()).availableGeometry()
        window=ToolWindow(); window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        window.move(area.x(),area.y()+area.height()//2); window.resize(1000,850); window.show()
        for spec in window.registry.list_tools():
            window.choose_tool(spec.id); window.parameters()
            assert set(window.widgets)=={r[0] for r in FORMS[spec.id]}
        report['passed'].append('all-27-forms-and-defaults')
        cmds.file(new=True,force=True); cmds.select(clear=True)
        joints=[cmds.joint(name='test_l_'+str(i),position=p) for i,p in enumerate([(0,0,0),(3,1,0),(6,0,0)])]
        cmds.joint(joints[0],edit=True,orientJoint='xyz',secondaryAxisOrient='yup',children=True,zeroScaleOrient=True)
        before=set(cmds.ls(uuid=True)); cmds.select(joints[0]); window.refresh_selection(); window.choose_tool('rig.fk_skin'); window.apply.click()
        assert window.status.text().startswith('执行完成'),window.status.text()
        assert len(cmds.ls(type='tangentConstraint'))==3 and len(cmds.ls(type='cluster'))==3
        assert all(cmds.objExists(j+'BJTA') for j in joints)
        app.processEvents(); window.grab().save(str(ROOT/'reports/images/workbench-fk-skin.png'))
        window.undo(); assert set(cmds.ls(uuid=True))==before
        assert cmds.ls(selection=True)==[joints[0]]
        report['passed'].append('fk-skin-button-full-network-original-selection-and-one-undo')
        window.widgets['align_end'][1].setChecked(False); window.widgets['master_rotation'][1].setChecked(False); window.widgets['radius'][1].setValue(.6)
        window.apply.click(); assert window.status.text().startswith('执行完成'),window.status.text()
        assert not cmds.attributeQuery('rotx',node=joints[-1]+'Con',exists=True)
        cmds.setAttr(joints[1]+'Con.translateY',1)
        skin=joints[1]+'BJTA'; mesh=cmds.polyCube(name='posedMesh',width=.6,height=1.2,depth=.6,constructionHistory=False)[0]
        cmds.xform(mesh,worldSpace=True,translation=cmds.xform(skin,query=True,worldSpace=True,translation=True))
        cmds.skinCluster(skin,mesh,toSelectedBones=True); cmds.setAttr(joints[0]+'Con.rotateZ',20)
        panel_window=cmds.window(title='FK 蒙皮姿态检查',visible=False,widthHeight=(700,500)); cmds.paneLayout()
        panel=cmds.modelPanel(camera='persp'); panel_qt=wrap_instance(OpenMayaUI.MQtUtil.findWindow(panel_window))
        panel_qt.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        panel_qt.setGeometry(area.x()+700,area.y()+area.height()//2,700,500); panel_qt.show()
        cmds.setFocus(panel); cmds.select(joints[0]+'Con',mesh); cmds.viewFit(); app.processEvents(); cmds.refresh(force=True)
        from maya.api import OpenMaya as om,OpenMayaUI as omui
        view=omui.M3dView.getM3dViewFromModelPanel(panel); snapshot=om.MImage(); view.readColorBuffer(snapshot,True)
        snapshot.writeToFile(str(ROOT/'reports/images/fk-skin-posed-scene.png'),'png')
        report['passed'].append('optional-end-master-radius-parameters-and-posed-skin-mesh-viewport')
        finish()
    except Exception: finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
