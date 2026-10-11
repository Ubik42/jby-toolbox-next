"""Leased native selection preferences, independent of the scene undo queue."""
from .scene import commands
from maya import OpenMaya as maya_om

class VertexPriority:
    owners=set()
    original={}
    wanted={'polymeshVertex':10,'polymesh':1,'joint':9}

    def __init__(self):self.active=False

    def enable(self,enabled=True):
        cmds=commands()
        if enabled and not self.active:
            if not self.owners:
                self.original.update({flag:cmds.selectPriority(q=True,**{flag:True}) for flag in self.wanted})
                for flag,value in self.wanted.items():maya_om.MGlobal.executeCommand(f'selectPriority -{flag} {value}',False,False)
            self.owners.add(self);self.active=True
        elif not enabled and self.active:
            self.owners.discard(self);self.active=False
            if not self.owners:
                for flag,value in self.original.items():
                    if cmds.selectPriority(q=True,**{flag:True})==self.wanted[flag]:maya_om.MGlobal.executeCommand(f'selectPriority -{flag} {value}',False,False)
                self.original.clear()

    def close(self):self.enable(False)
