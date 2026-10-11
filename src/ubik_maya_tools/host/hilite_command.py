"""Bookend native operations that discard component highlights on Undo."""
from maya.api import OpenMaya as om


def maya_useNewAPI():pass


class PreserveHilite(om.MPxCommand):
    def doIt(self,args):
        self.highlight=om.MSelectionList()
        for i in range(len(args)):self.highlight.add(args.asString(i))
        self.redoIt()

    def redoIt(self):om.MGlobal.setHiliteList(self.highlight)

    def undoIt(self):om.MGlobal.setHiliteList(self.highlight)

    def isUndoable(self):return True


def initializePlugin(obj):om.MFnPlugin(obj,'Ubik','1.0','Any').registerCommand('ubikPreserveHilite',PreserveHilite)


def uninitializePlugin(obj):om.MFnPlugin(obj).deregisterCommand('ubikPreserveHilite')
