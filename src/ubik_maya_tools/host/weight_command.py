"""Session-only Maya Python API 2 command; captures complete before/after arrays."""
from maya.api import OpenMaya as om

def maya_useNewAPI(): pass

class SetSkinWeights(om.MPxCommand):
    def doIt(self,args):
        from ubik_maya_tools.host.skin_weights import take_request,skin_data
        skin,shape,values,self.vertices,blend=take_request(args.asString(0))
        self.fn,self.path,self.component,influences,old=skin_data(skin,shape,self.vertices)
        if len(old)!=len(values): raise ValueError('权重数组与当前模型不匹配。')
        self.indices=om.MIntArray(range(len(influences))); self.old=om.MDoubleArray(old); self.new=om.MDoubleArray(values)
        self.old_blend=self.new_blend=None
        if blend is not None:
            self.old_blend=self.fn.getBlendWeights(self.path,self.component)
            if len(blend)!=len(self.old_blend):raise ValueError('双四元数混合权重数组与模型顶点不匹配。')
            self.new_blend=om.MDoubleArray(blend)
        try: self.redoIt()
        except Exception:
            self.undoIt()
            raise
    def apply(self,values):
        hilite=om.MGlobal.getHiliteList()
        try:
            from maya import cmds
            joints=[p.fullPathName() for p in self.fn.influenceObjects()]
            painted=cmds.ls(cmds.listConnections(self.fn.name()+'.paintTrans',source=True,destination=False) or [],long=True) or []
            if len(painted)==1 and painted[0] in joints:
                index=joints.index(painted[0]); weights=[values[i] for i in range(index,len(values),len(joints))]
                if self.vertices is not None:
                    from ubik_maya_tools.host.skin_weights import skin_data
                    full=skin_data(self.fn.name(),self.path.fullPathName())[-1]
                    column=[full[i] for i in range(index,len(full),len(joints))]
                    for vertex,value in zip(self.vertices,weights): column[vertex]=value
                    weights=column
                data=om.MFnDoubleArrayData().create(weights)
                self.fn.findPlug('paintWeights',False).setMObject(data)
            self.fn.setWeights(self.path,self.component,self.indices,values,False)
        finally:om.MGlobal.setHiliteList(hilite)
    def redoIt(self):
        self.apply(self.new)
        if self.new_blend is not None:self.fn.setBlendWeights(self.path,self.component,self.new_blend)
    def undoIt(self):
        self.apply(self.old)
        if self.old_blend is not None:self.fn.setBlendWeights(self.path,self.component,self.old_blend)
    def isUndoable(self): return True

def initializePlugin(obj): om.MFnPlugin(obj,'Ubik','1.0','Any').registerCommand('ubikSetSkinWeights',SetSkinWeights)
def uninitializePlugin(obj): om.MFnPlugin(obj).deregisterCommand('ubikSetSkinWeights')
