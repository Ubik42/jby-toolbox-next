"""Asynchronous real-GUI pencil session and attachment button verification."""
import json
import sys
import traceback
from pathlib import Path
from maya import cmds,OpenMayaUI
from PySide6 import QtCore

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
report={'mode':'Maya 2025 GUI','status':'running','passed':[]}
window=None
job_ids=[]


def finish(error=None):
    global window
    if error: report.update(status='failed',error=error)
    else: report['status']='passed'
    if window: window.close()
    (ROOT/'reports/validation/ui004.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    cmds.quit(force=True)


def later(fn,delay=700):
    def guarded():
        try: fn()
        except Exception: finish(traceback.format_exc())
    QtCore.QTimer.singleShot(delay,guarded)


def setup():
    global window
    from ubik_maya_tools.host.qt import QtWidgets,wrap_instance
    from ubik_maya_tools.ui.window import ToolWindow
    from ubik_maya_tools.ui.forms import FORMS
    assert cmds.about(version=True)=='2025'
    app=QtWidgets.QApplication.instance(); host=wrap_instance(OpenMayaUI.MQtUtil.mainWindow()); host.hide()
    area=next(s for s in app.screens() if s!=app.primaryScreen()).availableGeometry()
    window=ToolWindow(); window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
    window.move(area.x(),area.y()+area.height()//2); window.resize(1000,850); window.show()
    for spec in window.registry.list_tools():
        window.choose_tool(spec.id); window.parameters()
        assert set(window.widgets)=={r[0] for r in FORMS[spec.id]}
    report['passed'].append('all-20-form-defaults-and-labels')
    cmds.file(new=True,force=True)
    plane=cmds.polyPlane(name='testSurface',width=8,height=8,subdivisionsX=1,subdivisionsY=1,constructionHistory=False)[0]
    cmds.select(plane+'.e[0]',plane+'.e[2]'); window.refresh_selection(); window.choose_tool('attachment.rivet'); window.apply.click()
    assert cmds.objExists('rivet'),window.status.text(); window.undo(); assert not cmds.objExists('rivet')
    cmds.select(plane+'.vtx[0]'); window.refresh_selection(); window.choose_tool('attachment.tracking_joints'); window.apply.click()
    assert cmds.objExists('track_joint_01'),window.status.text(); window.undo(); assert not cmds.objExists('track_joint_01')
    target=cmds.createNode('transform',name='testTarget'); cmds.setAttr(target+'.translateY',1)
    cmds.select(target); window.refresh_selection(); window.choose_tool('attachment.follicle'); window.widgets['source'][1].setText(plane)
    window.apply.click(); assert cmds.objExists('testTarget_attachment'),window.status.text()
    app.processEvents(); window.grab().save(str(ROOT/'reports/images/workbench-attachments.png'))
    window.undo(); assert not cmds.objExists('testTarget_attachment')
    report['passed'].append('rivet-tracking-follicle-buttons-and-undo')
    cmds.curve(name='existingCurve',degree=1,point=[(0,0,0),(2,0,0)])
    window.choose_tool('joint.draw'); window.widgets['segments'][1].setValue(3)
    window.apply.click()
    assert window.drawing_session.active,window.status.text()
    assert len(window.drawing_session.jobs)==3
    cmds.curve(name='pencilStroke',degree=1,point=[(0,0,0),(3,2,0),(6,1,0)])
    later(check_generated,1000)


def check_generated():
    assert cmds.objExists('draw_joint_04'),window.status.text()
    assert not cmds.objExists('pencilStroke')
    assert cmds.objExists('existingCurve')
    actual=cmds.xform('draw_joint_04',query=True,worldSpace=True,translation=True)
    assert max(abs(a-b) for a,b in zip(actual,[6,1,0]))<1e-5,actual
    assert window.drawing_session.active
    window.grab().save(str(ROOT/'reports/images/workbench-drawing.png'))
    report['passed'].append('pencil-context-deferred-curve-conversion-joint-endpoints-source-deletion-existing-curves-preserved')
    window.undo()
    later(check_undo)


def check_undo():
    assert cmds.objExists('pencilStroke') and not cmds.objExists('draw_joint_01')
    report['passed'].append('drawing-one-undo-restores-source-without-repeat-conversion')
    job_ids[:]=window.drawing_session.jobs[:]
    window.drawing_stop.click()
    assert window.drawing_session is None
    assert all(not cmds.scriptJob(exists=j) for j in job_ids)
    window.widgets['delete_curve'][1].setChecked(False)
    window.apply.click()
    window.widgets['segments'][1].setValue(5)
    cmds.curve(name='retainedStroke',degree=1,point=[(0,0,0),(4,2,0)])
    later(check_retained)


def check_retained():
    assert cmds.objExists('retainedStroke') and cmds.objExists('draw_joint_06'),window.status.text()
    job_ids[:]=window.drawing_session.jobs[:]
    cmds.setToolTo('selectSuperContext')
    later(check_context_stop)


def check_context_stop():
    assert not window.drawing_session.active
    assert all(not cmds.scriptJob(exists=j) for j in job_ids)
    report['passed'].append('optional-source-retention-explicit-stop-and-tool-change-job-cleanup')
    window.refresh_selection()
    window.apply.click(); assert window.drawing_session.active
    job_ids[:]=window.drawing_session.jobs[:]
    cmds.file(new=True,force=True)
    later(check_scene_stop)


def check_scene_stop():
    assert not window.drawing_session.active
    assert all(not cmds.scriptJob(exists=j) for j in job_ids)
    report['passed'].append('new-scene-stops-owned-drawing-session')
    window.refresh_selection()
    window.apply.click(); assert window.drawing_session.active
    job_ids[:]=window.drawing_session.jobs[:]
    window.close()
    assert all(not cmds.scriptJob(exists=j) for j in job_ids)
    cmds.curve(name='afterClose',degree=1,point=[(0,0,0),(3,0,0)])
    later(check_close)


def check_close():
    assert cmds.objExists('afterClose') and not cmds.objExists('draw_joint_01')
    report['passed'].append('window-close-clears-jobs-and-leaves-later-curves-untouched')
    finish()


later(setup,1500)
