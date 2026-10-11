"""Owned native Maya GUI probe for selection/enum jobs and Undo grouping."""
import json,sys,traceback
from pathlib import Path
from maya import cmds,OpenMayaUI
from PySide6 import QtCore,QtWidgets
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
report={'status':'running','passed':[]}; manager=None; window=None; result=None; before=None; unrelated=None

def finish(error=None):
    report['status']='failed' if error else 'passed'
    if error: report['error']=error
    if manager: manager.close()
    if unrelated and cmds.scriptJob(exists=unrelated): cmds.scriptJob(kill=unrelated,force=True)
    if window: window.close()
    (ROOT/'reports/validation/ui009-events.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    cmds.quit(force=True)

def near_pose():
    for joint,matrix in zip(result.bind_joints[0],before):
        assert max(abs(a-b) for a,b in zip(cmds.xform(joint,q=True,ws=True,matrix=True),matrix))<1e-4

def enum_check():
    try:
        assert cmds.getAttr(result.switch_controls[0]+'.ikfk')==0; near_pose()
        report['passed'].append('enum-change-auto-matches-FK-pose')
        cmds.undo(); QtCore.QTimer.singleShot(200,undo_check)
    except Exception: finish(traceback.format_exc())

def undo_check():
    try:
        assert cmds.getAttr(result.switch_controls[0]+'.ikfk')==10; near_pose()
        report['passed'].append('enum-input-and-match-compress-to-one-undo')
        from ubik_maya_tools.features.ikfk import role_nodes
        cmds.select(role_nodes(result.metadata[0],'autoControl')[0]); QtCore.QTimer.singleShot(250,selection_check)
    except Exception: finish(traceback.format_exc())

def selection_check():
    try:
        assert cmds.getAttr(result.switch_controls[0]+'.ikfk')==0; near_pose()
        from ubik_maya_tools.features.ikfk import role_nodes
        assert cmds.ls(selection=True,long=True)==role_nodes(result.metadata[0],'autoControl')
        report['passed'].append('dedicated-control-selection-auto-toggles-and-matches')
        owned=manager.jobs+[v[0] for v in manager.attribute_jobs.values()]; manager.close()
        assert all(not cmds.scriptJob(exists=j) for j in owned); assert cmds.scriptJob(exists=unrelated)
        report['passed'].append('close-removes-only-owned-jobs')
        finish()
    except Exception: finish(traceback.format_exc())

def run():
    global manager,window,result,before,unrelated
    try:
        from ubik_maya_tools.host.qt import wrap_instance
        from ubik_maya_tools.host.ikfk_events import IKFKEvents
        from ubik_maya_tools.features.ikfk import create_ikfk_rig
        from ubik_maya_tools.features.ikfk_match import configure_ikfk_matching
        app=QtWidgets.QApplication.instance(); wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide()
        area=next(s for s in app.screens() if s!=app.primaryScreen()).availableGeometry()
        window=QtWidgets.QWidget(); window.setWindowTitle('IK/FK 自动匹配验证'); window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        window.setGeometry(area.x(),area.y()+area.height()//2,700,300); window.show()
        cmds.file(new=True,force=True); cmds.select(clear=True)
        joints=[cmds.joint(name='arm_l_'+str(i),position=p) for i,p in enumerate([(0,0,0),(3,1,0),(6,0,0)])]
        cmds.joint(joints[0],edit=True,orientJoint='xyz',secondaryAxisOrient='yup',children=True,zeroScaleOrient=True)
        result=create_ikfk_rig(nodes=[joints[0]]); configure_ikfk_matching(result.metadata[0]); cmds.setAttr(result.ik_controls[0]+'.translateY',1)
        before=[cmds.xform(j,q=True,ws=True,matrix=True) for j in result.bind_joints[0]]
        unrelated=cmds.scriptJob(event=['timeChanged',lambda:None]); manager=IKFKEvents().start()
        cmds.setAttr(result.switch_controls[0]+'.ikfkSwitch',1); QtCore.QTimer.singleShot(250,enum_check)
    except Exception: finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
