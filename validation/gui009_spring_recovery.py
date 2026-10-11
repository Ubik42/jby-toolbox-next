"""Owned Maya GUI: failed callback recovery, scene reopen and rebuilt jobs."""
import json,sys,traceback
from pathlib import Path
from maya import cmds,OpenMayaUI
from PySide6 import QtCore,QtWidgets
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
report={'status':'running','passed':[]}; manager=None; window=None; result=None
before=None; values=None; old_jobs=None

def finish(error=None):
    if not error and report.get('history_preserved') is False:
        error='自动失败恢复清空了此前的独立撤销历史。'
    report['status']='failed' if error else 'passed'
    if error: report['error']=error
    if manager: manager.close()
    if window: window.close()
    (ROOT/'reports/validation/ui009-spring-recovery.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    cmds.quit(force=True)

def pose():
    return [cmds.xform(j,q=True,ws=True,matrix=True) for j in result.bind_joints[0]]

def unchanged():
    assert max(abs(a-b) for old,new in zip(before,pose()) for a,b in zip(old,new))<1e-4

def failure_check():
    global old_jobs
    try:
        unchanged()
        switch=result.switch_controls[0]
        assert cmds.getAttr(switch+'.ikfk')==0
        assert cmds.getAttr(switch+'.ikfkSwitch')==1
        assert all(cmds.getAttr(p)==v for p,v in values.items())
        report['passed'].append('failed-auto-match-restores-pose-controls-and-enum')
        report['failure_undo_name']=cmds.undoInfo(query=True,undoName=True)
        report['undo_steps']=[]
        for _ in range(2):
            if cmds.undoInfo(query=True,undoQueueEmpty=True): break
            cmds.undo(); unchanged()
            value=cmds.getAttr('recoveryUndoMarker.translateX')
            report['undo_steps'].append(value)
            assert cmds.getAttr(switch+'.ikfk')==0 and cmds.getAttr(switch+'.ikfkSwitch')==1
            if value==0: break
        report['history_preserved']=cmds.getAttr('recoveryUndoMarker.translateX')==0
        assert report['history_preserved']
        report['after_failure_undo']={'blend':cmds.getAttr(switch+'.ikfk'),'enum':cmds.getAttr(switch+'.ikfkSwitch'),'next_undo':cmds.undoInfo(query=True,undoName=True)}
        assert cmds.getAttr(switch+'.ikfk')==0 and cmds.getAttr(switch+'.ikfkSwitch')==1
        if report['history_preserved']: report['passed'].append('failed-auto-match-preserves-prior-independent-undo')
        for _ in report['undo_steps']:
            cmds.redo(); unchanged()
            assert cmds.getAttr(switch+'.ikfk')==0 and cmds.getAttr(switch+'.ikfkSwitch')==1
        assert cmds.getAttr('recoveryUndoMarker.translateX')==2
        report['passed'].append('prior-edit-and-failed-input-redo-retain-pose')
        old_jobs=[v[0] for v in manager.attribute_jobs.values()]
        cmds.file(rename=str(ROOT/'local/maya2025-gui-validation/ikfk-spring-recovery.ma'))
        cmds.file(save=True,type='mayaAscii',force=True)
        cmds.file(new=True,force=True)
        cmds.file(str(ROOT/'local/maya2025-gui-validation/ikfk-spring-recovery.ma'),open=True,force=True)
        QtCore.QTimer.singleShot(300,reopen_check)
    except Exception: finish(traceback.format_exc())

def reopen_check():
    try:
        manager.scan(); assert len(manager.attribute_jobs)==1
        jobs=[v[0] for v in manager.attribute_jobs.values()]
        assert all(not cmds.scriptJob(exists=j) for j in old_jobs)
        assert all(cmds.scriptJob(exists=j) for j in jobs)
        report['passed'].append('scene-reopen-rebuilds-owned-enum-job')
        cmds.setAttr(result.switch_controls[0]+'.ikfkSwitch',0)
        QtCore.QTimer.singleShot(250,reopened_failure_check)
    except Exception: finish(traceback.format_exc())

def reopened_failure_check():
    try:
        unchanged(); assert cmds.getAttr(result.switch_controls[0]+'.ikfkSwitch')==1
        assert all(cmds.getAttr(p)==v for p,v in values.items())
        report['passed'].append('reopened-scene-callback-restores-failed-match')
        finish()
    except Exception: finish(traceback.format_exc())

def trigger_failure():
    try:
        report['history_before_input']={'name':cmds.undoInfo(query=True,undoName=True),'state':cmds.undoInfo(query=True,state=True)}
        cmds.setAttr(result.switch_controls[0]+'.ikfkSwitch',0)
        report['history_after_input']={'name':cmds.undoInfo(query=True,undoName=True),'state':cmds.undoInfo(query=True,state=True)}
        QtCore.QTimer.singleShot(250,failure_check)
    except Exception: finish(traceback.format_exc())

def previous_edit():
    try:
        cmds.setAttr('recoveryUndoMarker.translateX',2)
        QtCore.QTimer.singleShot(250,lambda:cmds.evalDeferred(trigger_failure,lowestPriority=True))
    except Exception: finish(traceback.format_exc())

def begin_history_check():
    cmds.flushUndo()
    cmds.evalDeferred(previous_edit,lowestPriority=True)

def run():
    global manager,window,result,before,values
    try:
        from ubik_maya_tools.host.qt import wrap_instance
        from ubik_maya_tools.host.ikfk_events import IKFKEvents
        from ubik_maya_tools.features.ikfk import create_ikfk_rig
        from ubik_maya_tools.features.ikfk_match import configure_ikfk_matching,switch_ikfk
        app=QtWidgets.QApplication.instance(); wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide()
        area=next(s for s in app.screens() if s!=app.primaryScreen()).availableGeometry()
        window=QtWidgets.QWidget(); window.setWindowTitle('IK/FK 自动失败恢复验证')
        window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        window.setGeometry(area.x(),area.y()+area.height()//2,700,300); window.show()
        cmds.file(new=True,force=True); cmds.select(clear=True)
        joints=[cmds.joint(name='arm_l_'+str(i),position=p) for i,p in enumerate([(0,0,0),(3,1,0),(6,0,0),(9,1,0)])]
        cmds.joint(joints[0],edit=True,orientJoint='xyz',secondaryAxisOrient='yup',children=True,zeroScaleOrient=True)
        result=create_ikfk_rig(segments=3,spring=True,nodes=[joints[0]])
        configure_ikfk_matching(result.metadata[0]); switch_ikfk(result.metadata[0],'fk')
        for i,c in enumerate(result.fk_controls[0]):
            cmds.setAttr(c+'.rotate',25 if i%2==0 else 0,15 if i%2==1 else 0,[15,-20,10,5][i],type='double3')
            if i<3: cmds.setAttr(c+'.length',[1.3,.8,1.1][i])
        root=result.bind_joints[0][0]; rotation=cmds.getAttr(root+'.rotate')[0]
        for src in cmds.listConnections(root+'.rotate',source=True,destination=False,plugs=True) or []: cmds.disconnectAttr(src,root+'.rotate')
        compose=cmds.createNode('composeMatrix',name='foreignRotation'); cmds.setAttr(compose+'.inputRotate',*rotation,type='double3')
        decompose=cmds.createNode('decomposeMatrix',name='foreignRotationResult'); cmds.connectAttr(compose+'.outputMatrix',decompose+'.inputMatrix')
        cmds.connectAttr(decompose+'.outputRotate',root+'.rotate')
        report['fixture']='bind-root-rotation-overridden-by-foreign-driver'
        before=pose(); controls=result.fk_controls[0]+result.ik_controls+result.pole_controls+result.ik_joints[0]+result.handles
        attrs=['translate','rotate','length','length0','length1','length2','strech','shortLimit','preferredAngle','ikBlend','springRestPoleVector']
        values={c+'.'+a:cmds.getAttr(c+'.'+a) for c in controls for a in attrs if cmds.objExists(c+'.'+a)}
        manager=IKFKEvents().start()
        cmds.createNode('transform',name='recoveryUndoMarker')
        QtCore.QTimer.singleShot(700,begin_history_check)
    except Exception: finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)



