"""Minimal native callback histories, independent of any IK solver."""
import json,sys,traceback
from pathlib import Path
from maya import cmds,OpenMayaUI
from maya.api import OpenMaya as om
from PySide6 import QtCore,QtWidgets
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
report={'status':'running','cases':[]}; window=None; job=None; busy=False
variants=iter(['none','empty','write-other','warning','caught-error','restore-cmds','restore-api'])

def finish(error=None):
    report['status']='failed' if error else 'completed'
    if error: report['error']=error
    if job and cmds.scriptJob(exists=job): cmds.scriptJob(kill=job,force=True)
    if window: window.close()
    (ROOT/'reports/validation/ui009-callback-history.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    cmds.quit(force=True)

def next_case():
    global job,busy
    try:
        mode=next(variants)
    except StopIteration: finish(); return
    try:
        cmds.file(new=True,force=True)
        cmds.createNode('transform',name='callbackInput'); cmds.addAttr('callbackInput',longName='mode',attributeType='enum',enumName='A:B',keyable=True)
        cmds.createNode('transform',name='previousEdit'); cmds.createNode('transform',name='callbackOutput')
        case={'mode':mode,'callback_entries':[]}; report['cases'].append(case)
        def callback():
            global busy
            if busy: return
            busy=True
            try:
                if len(case['callback_entries'])<4: case['callback_entries'].append(dict(name=cmds.undoInfo(q=True,undoName=True),state=cmds.undoInfo(q=True,state=True)))
                if mode=='write-other': cmds.setAttr('callbackOutput.translateX',5)
                elif mode=='warning': om.MGlobal.displayWarning('测试回调警告。')
                elif mode=='caught-error':
                    try: raise ValueError('测试异常。')
                    except ValueError: om.MGlobal.displayWarning('测试回调捕获异常。')
                elif mode=='restore-cmds' and cmds.getAttr('callbackInput.mode')!=0: cmds.setAttr('callbackInput.mode',0)
                elif mode=='restore-api':
                    if cmds.getAttr('callbackInput.mode')!=0:
                        selection=om.MSelectionList(); selection.add('callbackInput.mode'); selection.getPlug(0).setInt(0)
            finally: busy=False
        def inspect():
            global job
            try:
                case['after_idle']=cmds.undoInfo(q=True,undoName=True)
                case['input_value']=cmds.getAttr('callbackInput.mode')
                case['previous_value']=cmds.getAttr('previousEdit.translateX')
                if job: cmds.scriptJob(kill=job,force=True)
                job=None
                case['undo_states']=[]
                for _ in range(3):
                    if cmds.undoInfo(query=True,undoQueueEmpty=True): break
                    cmds.undo()
                    case['undo_states'].append(dict(input=cmds.getAttr('callbackInput.mode'),previous=cmds.getAttr('previousEdit.translateX'),output=cmds.getAttr('callbackOutput.translateX')))
                QtCore.QTimer.singleShot(100,next_case)
            except Exception: finish(traceback.format_exc())
        def exercise():
            global job
            try:
                if mode!='none': job=cmds.scriptJob(attributeChange=['callbackInput.mode',callback],compressUndo=True)
                cmds.flushUndo(); cmds.undoInfo(openChunk=True,chunkName='PreviousIndependentEdit')
                cmds.setAttr('previousEdit.translateX',2); cmds.undoInfo(closeChunk=True)
                case['before']=cmds.undoInfo(q=True,undoName=True)
                cmds.setAttr('callbackInput.mode',1)
                case['after_input']=cmds.undoInfo(q=True,undoName=True)
                QtCore.QTimer.singleShot(200,inspect)
            except Exception: finish(traceback.format_exc())
        cmds.evalDeferred(exercise,lowestPriority=True)
    except Exception: finish(traceback.format_exc())

def run():
    global window
    try:
        from ubik_maya_tools.host.qt import wrap_instance
        app=QtWidgets.QApplication.instance(); wrap_instance(OpenMayaUI.MQtUtil.mainWindow()).hide()
        area=next(s for s in app.screens() if s!=app.primaryScreen()).availableGeometry()
        window=QtWidgets.QWidget(); window.setWindowTitle('自动回调撤销历史调研')
        window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        window.setGeometry(area.x(),area.y()+area.height()//2,700,300); window.show()
        QtCore.QTimer.singleShot(700,next_case)
    except Exception: finish(traceback.format_exc())
QtCore.QTimer.singleShot(1800,run)
