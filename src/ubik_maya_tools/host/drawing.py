"""Owned pencil session with deferred conversion and event cleanup."""
from .qt import QtCore, QtWidgets
from .scene import atomic_undo_group, commands
from ..features.joints import count_value, joints_from_curve, name_value, positive


def remove_job(job,attempt=0):
    cmds=commands()
    if not cmds.scriptJob(exists=job): return
    try:
        cmds.scriptJob(kill=job,force=True)
    except RuntimeError:
        # Maya cannot remove the scriptJob that is currently executing.
        # This callback captures only an ID, so it also survives window deletion.
        if attempt>=5: raise
        QtCore.QTimer.singleShot(50,lambda:remove_job(job,attempt+1))


class DrawJointSession(QtCore.QObject):
    def __init__(self,parent=None,segments=10,prefix='draw_joint',radius=1.0,delete_curve=True,on_result=None,on_error=None,options_provider=None):
        super().__init__(parent)
        count_value(segments); name_value(prefix); positive(radius,'关节半径')
        self.segments=segments; self.prefix=prefix; self.radius=radius; self.delete_curve=delete_curve
        self.on_result=on_result; self.on_error=on_error
        self.options_provider=options_provider
        self.jobs=[]; self.seen=set(); self.stable={}; self.active=False; self.busy=False
        self.previous_context=None; self.drawing_context=None
        self.timer=QtCore.QTimer(self); self.timer.setInterval(120); self.timer.timeout.connect(self.poll)

    def start(self):
        from maya import OpenMayaUI,mel
        cmds=commands()
        if not OpenMayaUI.MQtUtil.mainWindow(): raise RuntimeError('绘制会话需要 Maya 图形界面。')
        if self.active: return
        self.seen={cmds.ls(shape,uuid=True)[0] for shape in cmds.ls(type='nurbsCurve',long=True) or []}
        self.previous_context=cmds.currentCtx()
        try:
            mel.eval('PencilCurveTool;')
            self.drawing_context=cmds.currentCtx()
            self.active=True
            self.jobs.append(cmds.scriptJob(event=['ToolChanged',self.context_changed]))
            self.jobs.append(cmds.scriptJob(event=['deleteAll',self.stop]))
            self.jobs.append(cmds.scriptJob(event=['SceneOpened',self.stop]))
            self.timer.start()
        except Exception:
            self.stop(); raise

    def context_changed(self):
        if self.active and commands().currentCtx()!=self.drawing_context: self.stop(restore_context=False)

    def poll(self):
        cmds=commands()
        if not self.active or self.busy: return
        if cmds.currentCtx()!=self.drawing_context:
            self.stop(restore_context=False); return
        if QtWidgets.QApplication.mouseButtons()!=QtCore.Qt.MouseButton.NoButton: return
        if not cmds.undoInfo(query=True,state=True): return
        live=set()
        for shape in cmds.ls(type='nurbsCurve',long=True) or []:
            uid=cmds.ls(shape,uuid=True)[0]; live.add(uid)
            if uid in self.seen or cmds.getAttr(shape+'.intermediateObject'): continue
            cvs=cmds.xform(shape+'.cv[*]',query=True,objectSpace=True,translation=True) or []
            if len(cvs)<6: continue
            signature=tuple(round(x,7) for x in cvs)
            old,count=self.stable.get(uid,(None,0))
            count=count+1 if old==signature else 0
            self.stable[uid]=(signature,count)
            if count<2: continue
            self.seen.add(uid); self.busy=True
            try:
                owner=cmds.listRelatives(shape,parent=True,fullPath=True)[0]
                options=self.options_provider() if self.options_provider else dict(segments=self.segments,prefix=self.prefix,radius=self.radius,delete_curve=self.delete_curve)
                with atomic_undo_group('绘制曲线生成关节'):
                    result=joints_from_curve(mode='parameter',segments=options['segments'],prefix=options['prefix'],radius=options['radius'],nodes=[shape])
                    if options['delete_curve']:
                        other=cmds.listRelatives(owner,shapes=True,noIntermediate=True,fullPath=True) or []
                        if len(other)==1 and not cmds.listRelatives(owner,children=True,type='transform'): cmds.delete(owner)
                        else: cmds.delete(shape)
                if self.on_result: self.on_result(result)
            except Exception as exc:
                if self.on_error: self.on_error(str(exc))
            finally:
                self.busy=False
        self.stable={uid:state for uid,state in self.stable.items() if uid in live and uid not in self.seen}

    def stop(self,restore_context=True):
        cmds=commands(); self.active=False; self.timer.stop()
        for job in self.jobs:
            remove_job(job)
        self.jobs=[]; self.stable={}
        if restore_context and self.previous_context and cmds.currentCtx()==self.drawing_context:
            cmds.setToolTo(self.previous_context)
