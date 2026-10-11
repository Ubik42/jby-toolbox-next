"""Owned Maya-session jobs for selectable and enum-driven seamless switches."""
from .scene import commands


class IKFKEvents:
    def __init__(self):
        self.jobs=[]; self.attribute_jobs={}; self.callbacks=[]; self.running=False; self.last_auto=None; self.suspended=False

    def start(self):
        if self.jobs: return self
        cmds=commands()
        self.jobs=[cmds.scriptJob(event=['SelectionChanged',self.selection_changed],compressUndo=True),
                   cmds.scriptJob(event=['SceneOpened',self.scene_changed]),cmds.scriptJob(event=['NewSceneOpened',self.scene_changed])]
        from maya.api import OpenMaya as om
        self.callbacks=[om.MEventMessage.addEventCallback(event,self.undo_redo) for event in ['Undo','Redo']]
        self.scan(); return self

    def undo_redo(self,*args):
        self.suspended=True
        commands().evalDeferred(self.resume,lowestPriority=True)

    def resume(self):
        self.suspended=False
        if self.jobs: self.scan()

    def scene_changed(self,*args):
        self.suspended=False; self.last_auto=None
        self.scan()

    def scan(self,*args):
        cmds=commands()
        for uid,(job,controller) in list(self.attribute_jobs.items()):
            if not cmds.scriptJob(exists=job) or not cmds.objExists(controller):
                if cmds.scriptJob(exists=job): cmds.scriptJob(kill=job,force=True)
                del self.attribute_jobs[uid]
        from ..features.ikfk import role_nodes
        for meta in cmds.ls(type='network') or []:
            if not cmds.attributeQuery('matchSettings',node=meta,exists=True): continue
            if not cmds.attributeQuery('ubikRigType',node=meta,exists=True): continue
            uid=cmds.ls(meta,uuid=True)[0]
            if uid in self.attribute_jobs: continue
            try:
                controller=role_nodes(meta,'switch')[0]
                job=cmds.scriptJob(attributeChange=[controller+'.ikfkSwitch',lambda identity=uid:self.enum_changed(identity)],killWithScene=True,compressUndo=True)
                self.attribute_jobs[uid]=(job,controller)
            except (ValueError,IndexError,RuntimeError): continue

    def _meta(self,uid):
        nodes=commands().ls(uid,long=True) or []
        return nodes[0] if len(nodes)==1 else None

    def _execute(self,meta,mode):
        if self.running or not meta: return
        self.running=True
        try:
            from ..features.ikfk_match import switch_ikfk
            switch_ikfk(meta,mode,_compress_job=True)
        except Exception as exc:
            import json
            from ..features.ikfk import role_nodes
            from maya.api import OpenMaya as om
            cmds=commands(); controller=role_nodes(meta,'switch')[0]
            settings=json.loads(cmds.getAttr(meta+'.matchSettings'))
            restored=0 if cmds.getAttr(controller+'.'+settings['attribute'])>=5 else 1
            if cmds.getAttr(controller+'.ikfkSwitch')!=restored:
                cmds.setAttr(controller+'.ikfkSwitch',restored)
            om.MGlobal.displayWarning('IK/FK 自动匹配失败：'+str(exc))
        finally: self.running=False

    def enum_changed(self,uid):
        from maya.api import OpenMaya as om
        if self.running or self.suspended or om.MGlobal.isUndoing(): return
        cmds=commands(); meta=self._meta(uid)
        if not meta: return
        import json
        from ..features.ikfk import role_nodes
        controller=role_nodes(meta,'switch')[0]; settings=json.loads(cmds.getAttr(meta+'.matchSettings'))
        mode='ik' if cmds.getAttr(controller+'.ikfkSwitch')==0 else 'fk'
        value=cmds.getAttr(controller+'.'+settings['attribute'])
        expected=settings['ik_value'] if mode=='ik' else settings['fk_value']
        if abs(value-expected)>1e-8: self._execute(meta,mode)

    def selection_changed(self,*args):
        from maya.api import OpenMaya as om
        if self.running or self.suspended or om.MGlobal.isUndoing(): return
        self.scan(); cmds=commands(); selection=cmds.ls(selection=True,long=True,objectsOnly=True) or []
        if len(selection)!=1 or not cmds.attributeQuery('ubikIKFKAuto',node=selection[0],exists=True):
            self.last_auto=None; return
        uid=cmds.ls(selection[0],uuid=True)[0]
        if uid==self.last_auto: return
        self.last_auto=uid; metas=cmds.listConnections(selection[0]+'.ubikIKFKAuto',source=True,destination=False,type='network') or []
        if len(metas)==1: self._execute(metas[0],'toggle')

    def close(self):
        cmds=commands()
        for job in self.jobs+[item[0] for item in self.attribute_jobs.values()]:
            if cmds.scriptJob(exists=job): cmds.scriptJob(kill=job,force=True)
        from maya.api import OpenMaya as om
        for callback in self.callbacks: om.MMessage.removeCallback(callback)
        self.callbacks=[]; self.suspended=False
        self.jobs=[]; self.attribute_jobs={}; self.last_auto=None


_service=None


def start_service():
    """Start explicitly; retain automatic matching after the workbench closes."""
    global _service
    if _service is None:
        _service=IKFKEvents()
    _service.start(); _service.scan()
    return _service


def stop_service():
    """Remove only this package's event jobs and callbacks."""
    global _service
    if _service is not None:
        _service.close(); _service=None


def service_running():
    return _service is not None and bool(_service.jobs)
