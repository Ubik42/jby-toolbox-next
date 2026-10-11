"""Disposable native computations; original scene edits remain outside this scope."""
from contextlib import contextmanager
import uuid
from .scene import commands
from .skin_weights import skin_data


@contextmanager
def temporary_skin_workspace(skin,shape,prefix='ubikSkin'):
    from maya.api import OpenMaya as om
    cmds=commands()
    if not cmds.undoInfo(query=True,state=True):raise ValueError('用户需要启用 Maya 撤销后再计算权重。')
    gui=not cmds.about(batch=True);previous=cmds.currentCtx() if gui else None
    namespace_before=cmds.namespaceInfo(currentNamespace=True,absoluteName=True)
    selection=cmds.ls(selection=True,long=True) or [];hilite=om.MGlobal.getHiliteList();modified=cmds.file(query=True,modified=True)
    modes={flag:cmds.selectMode(query=True,**{flag:True}) for flag in ('object','component','hierarchical')} if gui else {}
    fn=skin_data(skin,shape)[0];paint=fn.findPlug('paintWeights',False);cache=list(om.MFnDoubleArrayData(paint.asMObject()).array())
    source=cmds.listConnections(skin+'.paintTrans',source=True,destination=False,plugs=True) or []
    namespace=prefix+'_'+uuid.uuid4().hex;created=False
    cmds.undoInfo(stateWithoutFlush=False)
    try:
        cmds.namespace(add=namespace,parent=':');created=True;cmds.namespace(setNamespace=':'+namespace)
        root=cmds.createNode('transform',name='workspace',skipSelect=True);cmds.setAttr(root+'.visibility',False)
        yield namespace,root
    finally:
        try:
            cmds.select(selection,replace=True) if selection else cmds.select(clear=True)
            if gui:cmds.setToolTo(previous)
        finally:
            try:
                current=cmds.listConnections(skin+'.paintTrans',source=True,destination=False,plugs=True) or []
                if current!=source:
                    for plug in current:cmds.disconnectAttr(plug,skin+'.paintTrans')
                    for plug in source:cmds.connectAttr(plug,skin+'.paintTrans')
                paint.setMObject(om.MFnDoubleArrayData().create(cache))
            finally:
                try:
                    cmds.namespace(setNamespace=namespace_before)
                    if created:
                        owned=cmds.namespaceInfo(':'+namespace,listOnlyDependencyNodes=True,dagPath=True,recurse=True) or []
                        if owned:cmds.delete(owned)
                        if cmds.namespace(exists=':'+namespace):cmds.namespace(removeNamespace=':'+namespace)
                    for flag,enabled in modes.items():
                        if enabled:cmds.selectMode(**{flag:True})
                    cmds.select(selection,replace=True) if selection else cmds.select(clear=True)
                finally:
                    cmds.undoInfo(stateWithoutFlush=True);cmds.file(modified=modified);om.MGlobal.setHiliteList(hilite)
