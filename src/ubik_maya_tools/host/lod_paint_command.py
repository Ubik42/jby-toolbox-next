"""Restore a live paint target after LoD changes and native Undo/Redo."""
from maya.api import OpenMaya as om
from maya import OpenMaya as maya_om
import json


def maya_useNewAPI():pass


class LodPaintState(om.MPxCommand):
    suspended={}
    def doIt(self,args):
        self.phase=args.asString(0);self.skin=args.asString(1);self.shape=args.asString(2);self.context=args.asString(3);self.joint=args.asString(4);self.redoIt()

    def apply(self):
        highlight=om.MGlobal.getHiliteList()
        try:
            from maya import cmds
            from ubik_maya_tools.host.skin_weights import skin_data
            skin=cmds.ls(self.skin,long=True) or [];shape=cmds.ls(self.shape,long=True) or [];joint=cmds.ls(self.joint,long=True) or []
            if not skin or not shape or not joint:return
            fn,path,component,joints,values=skin_data(skin[0],shape[0])
            if joint[0] not in joints:return
            s=om.MSelectionList();s.add(joint[0]);message=om.MFnDependencyNode(s.getDependNode(0)).findPlug('message',False);paint=fn.findPlug('paintTrans',False);modifier=om.MDGModifier()
            for old in paint.connectedTo(True,False):modifier.disconnect(old,paint)
            modifier.connect(message,paint);modifier.doIt()
            fn.findPlug('paintWeights',False).setMObject(om.MFnDoubleArrayData().create(values[joints.index(joint[0])::len(joints)]))
            if cmds.contextInfo(self.context,exists=True) and cmds.contextInfo(self.context,c=True) in {'artAttr','artAttrSkin'}:
                command='artAttrSkinPaintCtx -edit -paintattrselected '+json.dumps('skinCluster.'+skin[0]+'.paintWeights',ensure_ascii=False)+' -influence '+json.dumps(joint[0],ensure_ascii=False)+' '+json.dumps(self.context,ensure_ascii=False)
                maya_om.MGlobal.executeCommand(command,False,False)
        finally:om.MGlobal.setHiliteList(highlight)

    def suspend(self):
        from maya import cmds
        active=cmds.currentCtx()==self.context
        self.suspended.setdefault((self.skin,self.context),[]).append(active)
        # The native paint context must release its influence list before edits.
        if active:maya_om.MGlobal.executeCommand('setToolTo "selectSuperContext"',False,False)

    def restore(self):
        from maya import cmds
        key=(self.skin,self.context);stack=self.suspended.get(key,[]);active=stack.pop() if stack else False
        if not stack:self.suspended.pop(key,None)
        highlight=om.MGlobal.getHiliteList()
        try:
            self.apply()
            # An unrecorded command preserves the caller's Undo/Redo queue.
            if active and cmds.contextInfo(self.context,exists=True):maya_om.MGlobal.executeCommand('setToolTo '+json.dumps(self.context,ensure_ascii=False),False,False)
        finally:om.MGlobal.setHiliteList(highlight)

    def redoIt(self):
        if self.phase=='begin':self.suspend()
        else:self.restore()

    def undoIt(self):
        if self.phase=='begin':self.restore()
        else:self.suspend()

    def isUndoable(self):return True


def initializePlugin(obj):om.MFnPlugin(obj,'Ubik','1.0','Any').registerCommand('ubikLodPaintState',LodPaintState)


def uninitializePlugin(obj):om.MFnPlugin(obj).deregisterCommand('ubikLodPaintState')
