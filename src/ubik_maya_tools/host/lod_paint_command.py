"""Restore a live paint target after LoD changes and native Undo/Redo."""
from maya.api import OpenMaya as om


def maya_useNewAPI():pass


class LodPaintState(om.MPxCommand):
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
            if cmds.contextInfo(self.context,exists=True) and cmds.contextInfo(self.context,c=True)=='artAttrSkin':cmds.artAttrSkinPaintCtx(self.context,e=True,paintattrselected='skinCluster.'+skin[0]+'.paintWeights',influence=joint[0])
        finally:om.MGlobal.setHiliteList(highlight)

    def redoIt(self):
        if self.phase=='end':self.apply()

    def undoIt(self):
        if self.phase=='begin':self.apply()

    def isUndoable(self):return True


def initializePlugin(obj):om.MFnPlugin(obj,'Ubik','1.0','Any').registerCommand('ubikLodPaintState',LodPaintState)


def uninitializePlugin(obj):om.MFnPlugin(obj).deregisterCommand('ubikLodPaintState')
