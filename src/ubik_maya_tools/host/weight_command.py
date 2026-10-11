"""Session-only Maya Python API 2 command; captures complete before/after arrays."""
from maya.api import OpenMaya as om

def maya_useNewAPI(): pass

class SetSkinWeights(om.MPxCommand):
    def doIt(self,args):
        from ubik_maya_tools.host.skin_weights import take_request,skin_data
        skin,shape,values=take_request(args.asString(0))
        self.fn,self.path,self.component,influences,old=skin_data(skin,shape)
        if len(old)!=len(values): raise ValueError('权重数组与当前模型不匹配。')
        self.indices=om.MIntArray(range(len(influences))); self.old=om.MDoubleArray(old); self.new=om.MDoubleArray(values)
        try: self.redoIt()
        except Exception:
            self.undoIt()
            raise
    def apply(self,values):
        from maya import cmds
        joints=[p.fullPathName() for p in self.fn.influenceObjects()]
        painted=cmds.ls(cmds.listConnections(self.fn.name()+'.paintTrans',source=True,destination=False) or [],long=True) or []
        if len(painted)==1 and painted[0] in joints:
            index=joints.index(painted[0]); weights=[values[i] for i in range(index,len(values),len(joints))]
            data=om.MFnDoubleArrayData().create(weights)
            self.fn.findPlug('paintWeights',False).setMObject(data)
        self.fn.setWeights(self.path,self.component,self.indices,values,False)
    def redoIt(self): self.apply(self.new)
    def undoIt(self): self.apply(self.old)
    def isUndoable(self): return True

def initializePlugin(obj): om.MFnPlugin(obj,'Ubik','1.0','Any').registerCommand('ubikSetSkinWeights',SetSkinWeights)
def uninitializePlugin(obj): om.MFnPlugin(obj).deregisterCommand('ubikSetSkinWeights')
