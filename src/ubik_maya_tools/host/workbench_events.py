"""Window-owned Maya notifications; callbacks only schedule UI work."""
class WorkbenchEvents:
    def __init__(self,window):
        from maya.api import OpenMaya as om
        self.callbacks=[]
        for event in ('SelectionChanged','Undo','Redo'):
            callback=window.history_changed if event in ('Undo','Redo') else window.request_refresh
            self.callbacks.append(om.MEventMessage.addEventCallback(event,callback))
        for event in (om.MSceneMessage.kBeforeNew,om.MSceneMessage.kBeforeOpen):
            self.callbacks.append(om.MSceneMessage.addCallback(event,window.before_scene_change))
        for event in (om.MSceneMessage.kAfterNew,om.MSceneMessage.kAfterOpen):
            self.callbacks.append(om.MSceneMessage.addCallback(event,window.after_scene_change))

    def close(self):
        from maya.api import OpenMaya as om
        for callback in self.callbacks:om.MMessage.removeCallback(callback)
        self.callbacks.clear()
